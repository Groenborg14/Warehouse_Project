from collections.abc import Callable
from functools import partial

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QSplitter, QStackedWidget, QVBoxLayout, QWidget

from ..Components.StatePanel import PanelState, StatePanel
from ..Services.BackgroundTask import BackgroundTask
from ..Services.Models import Placement, Product, WarehouseData
from ..Services.WarehouseService import WarehouseService, load_warehouse_data
from ..Theme.Tokens import LIGHT_THEME
from .DetailsPanel import DetailsPanel
from .WarehouseToolbar import WarehouseToolbar
from .WarehouseView import WarehouseViewer
from .WareListViewer import WareList


class WarehousePage(QWidget):
    """Product list, map and details, kept in step with one selection.

    The list and the map report only what the user does. This page then updates
    both, so a selection cannot travel in circles.
    """

    def __init__(self, service: WarehouseService, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._products: dict[str, Product] = {}
        self._placement_by_location: dict[str, Placement] = {}
        self._placement_by_product: dict[str, Placement] = {}
        self._selected_ware_id: str | None = None
        self._search_matches: list[str] = []

        self.toolbar = WarehouseToolbar()
        self.ware_list_viewer = WareList()
        self.warehouse_view = WarehouseViewer()
        self.details = DetailsPanel()
        self.state_panel = StatePanel("", "")

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setHandleWidth(LIGHT_THEME.space_m)
        for widget in (self.ware_list_viewer, self.warehouse_view, self.details):
            self.splitter.addWidget(widget)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes([380, 510, 220])

        self.content = QStackedWidget()
        self.content.addWidget(self.state_panel)
        self.content.addWidget(self.splitter)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(LIGHT_THEME.space_m)
        layout.addWidget(self.toolbar)
        layout.addWidget(self.content, 1)

        self._service = service
        self._loader = BackgroundTask(self)
        self._connect_signals()
        self._add_shortcuts()
        self.reload()

    def reload(self) -> None:
        """Load in the background. Data already on screen stays until it is replaced."""
        self.toolbar.refresh_button.setEnabled(False)
        if self.content.currentWidget() is not self.splitter:
            self._show_state("Loading warehouse", "Reading layout and products.", PanelState.LOADING)
        self._loader.start(partial(load_warehouse_data, self._service))

    def _connect_signals(self) -> None:
        self._loader.succeeded.connect(self._on_loaded)
        self._loader.failed.connect(self._on_failed)
        self.state_panel.action_requested.connect(self.reload)
        self.ware_list_viewer.product_selected.connect(self._on_product_selected)
        self.warehouse_view.location_clicked.connect(self._on_location_clicked)

        self.toolbar.search_changed.connect(self._on_search_changed)
        self.toolbar.search_submitted.connect(self._go_to_first_match)
        self.toolbar.zoom_in_requested.connect(self.warehouse_view.zoom_in)
        self.toolbar.zoom_out_requested.connect(self.warehouse_view.zoom_out)
        self.toolbar.fit_requested.connect(self.warehouse_view.fit_to_window)
        self.toolbar.refresh_requested.connect(self.reload)

    def _add_shortcuts(self) -> None:
        # Clicking the button respects its disabled state. Qt ignores the
        # shortcuts while another page is shown.
        toolbar = self.toolbar
        shortcuts: tuple[tuple[str, Callable[[], None]], ...] = (
            ("Ctrl+F", toolbar.focus_search),
            ("Ctrl++", toolbar.zoom_in_button.click),
            ("Ctrl+=", toolbar.zoom_in_button.click),
            ("Ctrl+-", toolbar.zoom_out_button.click),
            ("Ctrl+0", toolbar.fit_button.click),
            ("F5", toolbar.refresh_button.click),
        )
        for keys, action in shortcuts:
            QShortcut(QKeySequence(keys), self).activated.connect(action)

    def _on_loaded(self, data: WarehouseData) -> None:
        self.toolbar.refresh_button.setEnabled(True)
        if not data.locations:
            self._show_state(
                "No shelves to show", "The warehouse layout is empty.", PanelState.EMPTY, "Try again"
            )
            return

        previous_location, previous_product = self.warehouse_view.selected_id, self._selected_ware_id
        locations = {location.location_id: location for location in data.locations}
        placements = [p for p in data.placements if p.location_id in locations]
        self._products = {product.ware_id: product for product in data.products}
        self._placement_by_location = {p.location_id: p for p in placements}
        self._placement_by_product = {p.ware_id: p for p in placements}

        shelves = {p.ware_id: locations[p.location_id] for p in placements}
        self.ware_list_viewer.set_products(data.products, shelves)
        self.warehouse_view.set_layout(data.locations, self._placement_by_location)
        self.toolbar.set_map_controls_enabled(True)
        self.content.setCurrentWidget(self.splitter)

        self._on_search_changed(self.toolbar.search.text().strip())
        if previous_product in self._products:
            self._select_product(previous_product, center=False)
        elif previous_location in locations:
            self._select_location(previous_location)
        else:
            self._clear_selection()

    def _on_failed(self, message: str) -> None:
        self.toolbar.refresh_button.setEnabled(True)
        self._show_state("The warehouse could not be loaded", message, PanelState.ERROR, "Try again")

    def _show_state(
        self, title: str, message: str, state: PanelState, action_text: str = ""
    ) -> None:
        self.toolbar.set_map_controls_enabled(False)
        self.state_panel.set_state(title, message, state, action_text)
        self.content.setCurrentWidget(self.state_panel)

    def _on_product_selected(self, ware_id: str) -> None:
        self._select_product(ware_id, center=True)

    def _on_location_clicked(self, location_id: str) -> None:
        if location_id:
            self._select_location(location_id)
        else:
            self._clear_selection()

    def _on_search_changed(self, text: str) -> None:
        self.ware_list_viewer.set_filter(text)
        self._search_matches = self.warehouse_view.set_search(text)

    def _go_to_first_match(self) -> None:
        if self._search_matches:
            self._select_location(self._search_matches[0], center=True)

    def _select_product(self, ware_id: str, center: bool) -> None:
        placement = self._placement_by_product.get(ware_id)
        location_id = placement.location_id if placement else None
        self._show_selection(location_id, ware_id, placement, center)

    def _select_location(self, location_id: str, center: bool = False) -> None:
        placement = self._placement_by_location.get(location_id)
        ware_id = placement.ware_id if placement else None
        self._show_selection(location_id, ware_id, placement, center)

    def _show_selection(
        self,
        location_id: str | None,
        ware_id: str | None,
        placement: Placement | None,
        center: bool,
    ) -> None:
        self._selected_ware_id = ware_id
        self.ware_list_viewer.select_product(ware_id)
        self.warehouse_view.select_location(location_id, center)
        self.details.show_details(location_id, placement, self._products.get(ware_id))

    def _clear_selection(self) -> None:
        self._selected_ware_id = None
        self.ware_list_viewer.select_product(None)
        self.warehouse_view.select_location(None)
        self.details.clear()
