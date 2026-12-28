from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QStandardItemModel
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QStyledItemDelegate,
    QWidget,
)

from ..Components.Buttons import create_button
from ..Theme.Tokens import LIGHT_THEME

# Placeholders until warehouses come from the backend. Only the first has data.
AVAILABLE_WAREHOUSE = "Warehouse 1 (sample data)"
UNAVAILABLE_WAREHOUSES = ("Warehouse 2 (no layout yet)", "Warehouse 3 (no layout yet)")


class WarehouseToolbar(QWidget):
    """Warehouse selector, search and map controls."""

    search_changed = Signal(str)
    search_submitted = Signal()
    zoom_in_requested = Signal()
    zoom_out_requested = Signal()
    fit_requested = Signal()
    refresh_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.warehouse_selector = QComboBox()
        self.warehouse_selector.setAccessibleName("Warehouse")
        self.warehouse_selector.setToolTip("Only Warehouse 1 has a layout at the moment")
        # The default popup delegate ignores the stylesheet for disabled entries.
        self.warehouse_selector.setItemDelegate(QStyledItemDelegate(self.warehouse_selector))
        self._fill_warehouse_selector()

        self.search = QLineEdit()
        self.search.setPlaceholderText("Find a shelf or product")
        self.search.setAccessibleName("Find a shelf or product")
        self.search.setToolTip("Ctrl+F. Press Enter to go to the first match.")
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(140)
        self.search.setMaximumWidth(360)
        self.search.textChanged.connect(lambda text: self.search_changed.emit(text.strip()))
        self.search.returnPressed.connect(self.search_submitted)

        self.zoom_out_button = self._map_button("\N{MINUS SIGN}", "Zoom out", "Ctrl+-")
        self.zoom_in_button = self._map_button("+", "Zoom in", "Ctrl++")
        self.fit_button = self._map_button("Fit map", "Show the whole map", "Ctrl+0")
        self.refresh_button = self._map_button("Refresh", "Load the data again", "F5")
        self.zoom_out_button.clicked.connect(lambda: self.zoom_out_requested.emit())
        self.zoom_in_button.clicked.connect(lambda: self.zoom_in_requested.emit())
        self.fit_button.clicked.connect(lambda: self.fit_requested.emit())
        self.refresh_button.clicked.connect(lambda: self.refresh_requested.emit())

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(LIGHT_THEME.space_s)
        layout.addWidget(self.warehouse_selector)
        layout.addWidget(self.search, 1)
        layout.addStretch()
        layout.addWidget(self.zoom_out_button)
        layout.addWidget(self.zoom_in_button)
        layout.addWidget(self.fit_button)
        layout.addWidget(self.refresh_button)

    def set_map_controls_enabled(self, enabled: bool) -> None:
        """Controls that need a map are off while there is none."""
        for widget in (self.search, self.zoom_out_button, self.zoom_in_button, self.fit_button):
            widget.setEnabled(enabled)

    def focus_search(self) -> None:
        self.search.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self.search.selectAll()

    def _fill_warehouse_selector(self) -> None:
        self.warehouse_selector.addItems([AVAILABLE_WAREHOUSE, *UNAVAILABLE_WAREHOUSES])
        model = self.warehouse_selector.model()
        assert isinstance(model, QStandardItemModel)
        for row in range(1, model.rowCount()):
            model.item(row).setEnabled(False)

    @staticmethod
    def _map_button(text: str, description: str, shortcut: str) -> QPushButton:
        button = create_button(text)
        button.setAccessibleName(description)
        button.setToolTip(f"{description} ({shortcut})")
        return button
