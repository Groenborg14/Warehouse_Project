from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QGraphicsItem, QStyleOptionGraphicsItem, QWidget

from ..Services.Models import Placement, ShelfLocation
from ..Theme.Tokens import LIGHT_THEME

# Zoom levels at which text is still readable.
FULL_LABEL_ZOOM = 0.75
SHORT_LABEL_ZOOM = 0.35

DIMMED_OPACITY = 0.4
MATCH_MARKER_SIZE = 18


class ShelfItem(QGraphicsItem):
    """One shelf location on the map.

    States differ in shape as well as colour: empty shelves have a dashed
    outline, the selected shelf a thick one, and matches a folded corner.
    """

    def __init__(self, location: ShelfLocation, placement: Placement | None) -> None:
        super().__init__()
        self.location = location
        self.placement = placement
        self.is_selected_shelf = False
        self.is_match = False
        self._is_dimmed = False
        self.setPos(location.x, location.y)
        self.setToolTip(self._tooltip())

    def set_selected_shelf(self, selected: bool) -> None:
        self.is_selected_shelf = selected
        self._update_appearance()

    def set_search_state(self, is_searching: bool, is_match: bool) -> None:
        self.is_match = is_searching and is_match
        self._is_dimmed = is_searching and not is_match
        self._update_appearance()

    def matches(self, search_text: str) -> bool:
        ware_id = self.placement.ware_id if self.placement else ""
        text = f"{ware_id}\n{self.location.location_id}"
        return search_text.casefold() in text.casefold()

    def boundingRect(self) -> QRectF:
        return QRectF(0, 0, self.location.width, self.location.height)

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionGraphicsItem,
        widget: QWidget | None = None,
    ) -> None:
        zoom = option.levelOfDetailFromTransform(painter.worldTransform())
        rect = self.boundingRect()
        painter.setClipRect(rect)
        self._draw_box(painter, rect, zoom)
        if self.is_match:
            self._draw_match_marker(painter, rect)
        self._draw_label(painter, rect, zoom)

    def _update_appearance(self) -> None:
        # The selected shelf stays clear even when it does not match the search.
        dimmed = self._is_dimmed and not self.is_selected_shelf
        self.setOpacity(DIMMED_OPACITY if dimmed else 1.0)
        self.update()

    def _draw_box(self, painter: QPainter, rect: QRectF, zoom: float) -> None:
        theme = LIGHT_THEME
        occupied = self.placement is not None
        color = theme.map_occupied_border if occupied else theme.map_empty_border
        pixels = 1.0
        style = Qt.PenStyle.SolidLine if occupied else Qt.PenStyle.DashLine
        if self.is_match:
            color, pixels = theme.map_match, 2.0
        if self.is_selected_shelf:
            color, pixels, style = theme.accent, 4.0, Qt.PenStyle.SolidLine

        # Outlines keep their width on screen, and stay inside the shelf.
        width = min(pixels / zoom, rect.height() / 5)
        pen = QPen(QColor(color), width, style)
        pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
        painter.setPen(pen)
        painter.setBrush(QColor(theme.map_occupied if occupied else theme.map_empty))
        inset = width / 2
        painter.drawRect(rect.adjusted(inset, inset, -inset, -inset))

    def _draw_match_marker(self, painter: QPainter, rect: QRectF) -> None:
        corner = rect.topRight()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(LIGHT_THEME.map_match))
        left, below = corner.toPoint(), corner.toPoint()
        left.setX(left.x() - MATCH_MARKER_SIZE)
        below.setY(below.y() + MATCH_MARKER_SIZE)
        painter.drawPolygon(QPolygonF([left, corner, below]))

    def _draw_label(self, painter: QPainter, rect: QRectF, zoom: float) -> None:
        if zoom < SHORT_LABEL_ZOOM:
            return
        painter.setPen(QColor(LIGHT_THEME.text))
        if zoom < FULL_LABEL_ZOOM:
            # Zoomed out there is only room for the location, in larger text.
            self._draw_text(painter, rect, self.location.location_id, 22, bold=False)
            return
        half = rect.height() / 2
        text_rect = rect.adjusted(5, 4, -5, -4)
        upper = QRectF(text_rect.left(), text_rect.top(), text_rect.width(), half - 4)
        lower = QRectF(text_rect.left(), half, text_rect.width(), half - 4)
        self._draw_text(painter, upper, self.location.location_id, 13, bold=True, centered=False)
        if self.placement:
            self._draw_text(painter, lower, self.placement.ware_id, 12, bold=False, centered=False)

    @staticmethod
    def _draw_text(
        painter: QPainter,
        rect: QRectF,
        text: str,
        size: int,
        bold: bool,
        centered: bool = True,
    ) -> None:
        font = QFont(painter.font())
        font.setPixelSize(size)
        font.setBold(bold)
        painter.setFont(font)
        text = QFontMetricsF(font).elidedText(text, Qt.TextElideMode.ElideRight, rect.width())
        side = Qt.AlignmentFlag.AlignHCenter if centered else Qt.AlignmentFlag.AlignLeft
        painter.drawText(rect, side | Qt.AlignmentFlag.AlignVCenter, text)

    def _tooltip(self) -> str:
        if self.placement is None:
            return f"Shelf {self.location.location_id}\nEmpty"
        return f"Shelf {self.location.location_id}\nProduct {self.placement.ware_id}"
