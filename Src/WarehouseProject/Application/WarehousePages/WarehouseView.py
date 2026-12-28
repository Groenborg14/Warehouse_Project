from collections.abc import Iterable, Mapping

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QMouseEvent, QPainter, QResizeEvent, QShowEvent, QTransform, QWheelEvent
from PySide6.QtWidgets import QApplication, QFrame, QGraphicsScene, QGraphicsView, QWidget

from ..Services.Models import Placement, ShelfLocation
from .ShelfItem import ShelfItem

MIN_ZOOM = 0.1
MAX_ZOOM = 4.0
ZOOM_STEP = 1.25
WHEEL_NOTCH = 120
SCENE_MARGIN = 20


class WarehouseViewer(QGraphicsView):
    """Map of the warehouse with zoom, pan and shelf selection.

    location_clicked is emitted for user clicks only. An empty string means
    that the user clicked an empty part of the map.
    """

    location_clicked = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.locations: dict[str, ShelfItem] = {}
        self._selected_id: str | None = None
        # The map follows the window size until the user zooms or pans.
        self._follows_window = True
        self._pan_start: QPoint | None = None
        self._last_pan_position = QPoint()
        self._has_panned = False

        self.setAccessibleName("Warehouse map")
        self.setScene(QGraphicsScene(self))
        self.setMinimumWidth(300)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.NoAnchor)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)

    @property
    def zoom(self) -> float:
        return self.transform().m11()

    @property
    def selected_id(self) -> str | None:
        return self._selected_id

    def set_layout(
        self, locations: Iterable[ShelfLocation], placements: Mapping[str, Placement]
    ) -> None:
        """Draw the shelves. Placements are keyed by location id."""
        scene = self.scene()
        scene.clear()
        self._selected_id = None
        self.locations = {
            location.location_id: ShelfItem(location, placements.get(location.location_id))
            for location in locations
        }
        for item in self.locations.values():
            scene.addItem(item)
        margin = SCENE_MARGIN
        scene.setSceneRect(scene.itemsBoundingRect().adjusted(-margin, -margin, margin, margin))
        if self._follows_window:
            self.fit_to_window()

    def select_location(self, location_id: str | None, center: bool = False) -> None:
        if self._selected_id in self.locations:
            self.locations[self._selected_id].set_selected_shelf(False)
        self._selected_id = location_id if location_id in self.locations else None
        if self._selected_id is None:
            return
        item = self.locations[self._selected_id]
        item.set_selected_shelf(True)
        if center:
            self.centerOn(item)

    def set_search(self, text: str) -> list[str]:
        """Highlight matching shelves and return their ids in map order."""
        matches = [key for key, item in self.locations.items() if text and item.matches(text)]
        matching = set(matches)
        for key, item in self.locations.items():
            item.set_search_state(bool(text), key in matching)
        return matches

    def zoom_in(self) -> None:
        self._zoom_by(ZOOM_STEP, self.viewport().rect().center())

    def zoom_out(self) -> None:
        self._zoom_by(1 / ZOOM_STEP, self.viewport().rect().center())

    def fit_to_window(self) -> None:
        self._follows_window = True
        area = self.sceneRect()
        if area.isEmpty():
            return
        size = self.viewport().size()
        scale = min(size.width() / area.width(), size.height() / area.height())
        scale = max(MIN_ZOOM, min(MAX_ZOOM, scale))
        self.setTransform(QTransform.fromScale(scale, scale))
        self.centerOn(area.center())

    def wheelEvent(self, event: QWheelEvent) -> None:
        notches = event.angleDelta().y() / WHEEL_NOTCH
        if notches:
            self._zoom_by(ZOOM_STEP**notches, event.position().toPoint())
        event.accept()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if self._follows_window:
            self.fit_to_window()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if self._follows_window:
            self.fit_to_window()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        position = event.position().toPoint()
        item = self.itemAt(position)
        if event.button() == Qt.MouseButton.LeftButton and isinstance(item, ShelfItem):
            self.location_clicked.emit(item.location.location_id)
        elif event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton):
            self._pan_start = position
            self._last_pan_position = position
            self._has_panned = False
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._pan_start is None:
            super().mouseMoveEvent(event)
            return
        position = event.position().toPoint()
        if not self._has_panned:
            distance = (position - self._pan_start).manhattanLength()
            if distance < QApplication.startDragDistance():
                return
            self._has_panned = True
            self._follows_window = False
            self.viewport().setCursor(Qt.CursorShape.ClosedHandCursor)
        self._scroll_by(self._last_pan_position - position)
        self._last_pan_position = position

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._pan_start is None:
            return
        self._pan_start = None
        self.viewport().unsetCursor()
        if not self._has_panned and event.button() == Qt.MouseButton.LeftButton:
            self.location_clicked.emit("")

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        # Quick repeated clicks and drags should behave like single ones.
        self.mousePressEvent(event)

    def _zoom_by(self, factor: float, anchor: QPoint) -> None:
        """Zoom while keeping the point under the anchor in place."""
        target = max(MIN_ZOOM, min(MAX_ZOOM, self.zoom * factor))
        if target == self.zoom:
            return
        self._follows_window = False
        scene_point = self.mapToScene(anchor)
        self.setTransform(QTransform.fromScale(target, target))
        self._scroll_by(self.mapFromScene(scene_point) - anchor)

    def _scroll_by(self, offset: QPoint) -> None:
        horizontal, vertical = self.horizontalScrollBar(), self.verticalScrollBar()
        horizontal.setValue(horizontal.value() + offset.x())
        vertical.setValue(vertical.value() + offset.y())
