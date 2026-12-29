from collections.abc import Callable, Sequence
from functools import partial
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..Components.Buttons import ButtonVariant, create_button
from ..Components.ProductTable import ProductTable
from ..Components.ProductTableModel import (
    HEIGHT_COLUMN,
    LENGTH_COLUMN,
    PICKS_COLUMN,
    PRODUCT_COLUMN,
    WEIGHT_COLUMN,
    WIDTH_COLUMN,
)
from ..Components.StatePanel import PanelState, StatePanel
from ..Services.BackgroundTask import BackgroundTask
from ..Services.Models import Product
from ..Services.ProductService import ProductService
from ..Theme.Tokens import LIGHT_THEME
from .ImportDialog import ImportDialog
from .ProductForm import ProductForm


def ask_to_discard(parent: QWidget) -> bool:
    """Ask whether unsaved edits may be lost."""
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Warning)
    box.setWindowTitle("Unsaved changes")
    box.setText("This product has unsaved changes.")
    discard = box.addButton("Discard changes", QMessageBox.ButtonRole.DestructiveRole)
    keep = box.addButton("Keep editing", QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(keep)
    box.setEscapeButton(keep)
    box.exec()
    return box.clickedButton() is discard


class ProductsPage(QWidget):
    """Product table with a side panel for adding and editing, and CSV import."""

    products_changed = Signal()

    def __init__(
        self,
        service: ProductService,
        confirm_discard: Callable[[QWidget], bool] = ask_to_discard,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._service = service
        self._confirm_discard = confirm_discard
        self._products: dict[str, Product] = {}
        # The product open in the form, or None when adding or idle.
        self._open_id: str | None = None
        self._stored_product: Product | None = None
        self._stored_message = ""

        self._build_widgets()
        self._build_layout()

        self._loader = BackgroundTask(self)
        self._loader.succeeded.connect(self._on_loaded)
        self._loader.failed.connect(self._on_load_failed)
        self._writer = BackgroundTask(self)
        self._writer.succeeded.connect(self._on_stored)
        self._writer.failed.connect(self._on_store_failed)
        self._connect_signals()
        self._add_shortcuts()
        self.reload()

    def reload(self) -> None:
        self._show_state("Loading products", "Reading the product list.", PanelState.LOADING)
        self._loader.start(self._service.load_products)

    def confirm_leave(self) -> bool:
        """Return whether the page may be left, discarding edits if the user agrees."""
        if self.side_panel.currentWidget() is not self.form or not self.form.is_dirty:
            return True
        if not self._confirm_discard(self):
            return False
        self.form.discard_changes()
        return True

    def import_file(self, path: Path) -> ImportDialog:
        """Open a preview of the file. Nothing is stored until it is confirmed."""
        dialog = ImportDialog(path, self._products, self)
        dialog.confirmed.connect(self._store_import)
        dialog.open()
        return dialog

    def _build_widgets(self) -> None:
        self.badge = QLabel("Sample data")
        self.badge.setObjectName("sampleBadge")
        self.notice = QLabel(
            "Changes are kept only until you close the application.\n"
            "The sample file has no pick data, so picks start as \"Not set\"."
        )
        self.notice.setObjectName("mutedText")

        self.search = QLineEdit()
        self.search.setPlaceholderText("Find a product")
        self.search.setAccessibleName("Find a product")
        self.search.setToolTip("Ctrl+F")
        self.search.setClearButtonEnabled(True)
        self.search.setMaximumWidth(360)
        self.import_button = create_button("Import CSV")
        self.add_button = create_button("Add product", ButtonVariant.PRIMARY)
        self.add_button.setToolTip("Add product (Ctrl+N)")

        self.table = ProductTable(
            (
                PRODUCT_COLUMN,
                WEIGHT_COLUMN,
                PICKS_COLUMN,
                LENGTH_COLUMN,
                WIDTH_COLUMN,
                HEIGHT_COLUMN,
            )
        )
        self.no_results = StatePanel("No matching products", "", action_text="Clear search")
        self.table_area = QStackedWidget()
        self.table_area.setMinimumWidth(380)
        self.table_area.addWidget(self.table)
        self.table_area.addWidget(self.no_results)

        self.form = ProductForm()
        self.nothing_selected = StatePanel(
            "No product selected", "Select a product to edit it, or add a new one."
        )
        self.side_panel = QStackedWidget()
        self.side_panel.setMinimumWidth(260)
        self.side_panel.addWidget(self.nothing_selected)
        self.side_panel.addWidget(self.form)

        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.state_panel = StatePanel("", "")

    def _build_layout(self) -> None:
        notice_row = QHBoxLayout()
        notice_row.setSpacing(LIGHT_THEME.space_s)
        notice_row.addWidget(self.badge)
        notice_row.addWidget(self.notice)
        notice_row.addWidget(self.status, 1)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(LIGHT_THEME.space_s)
        toolbar.addWidget(self.search, 1)
        toolbar.addStretch()
        toolbar.addWidget(self.import_button)
        toolbar.addWidget(self.add_button)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setHandleWidth(LIGHT_THEME.space_m)
        self.splitter.addWidget(self.table_area)
        self.splitter.addWidget(self.side_panel)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setSizes([800, 300])

        self.content = QStackedWidget()
        self.content.addWidget(self.state_panel)
        self.content.addWidget(self.splitter)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(LIGHT_THEME.space_m)
        layout.addLayout(notice_row)
        layout.addLayout(toolbar)
        layout.addWidget(self.content, 1)

    def _connect_signals(self) -> None:
        self.search.textChanged.connect(self._on_search_changed)
        self.no_results.action_requested.connect(self.search.clear)
        self.state_panel.action_requested.connect(self.reload)
        self.add_button.clicked.connect(lambda: self._start_adding())
        self.import_button.clicked.connect(lambda: self._choose_import_file())
        # Queued, so that a question about unsaved changes does not open while
        # the table is still handling the mouse click.
        self.table.product_selected.connect(
            self._on_product_selected, Qt.ConnectionType.QueuedConnection
        )
        self.form.submitted.connect(self._store_product)
        self.form.cancelled.connect(self._on_cancelled)

    def _add_shortcuts(self) -> None:
        shortcuts: tuple[tuple[str, Callable[[], None]], ...] = (
            ("Ctrl+F", self._focus_search),
            ("Ctrl+N", self.add_button.click),
            ("Ctrl+S", self._save_from_shortcut),
        )
        for keys, action in shortcuts:
            QShortcut(QKeySequence(keys), self).activated.connect(action)

    # Loading

    def _on_loaded(self, products: Sequence[Product]) -> None:
        self._set_products(products)
        self._set_controls_enabled(True)
        self.content.setCurrentWidget(self.splitter)

    def _on_load_failed(self, message: str) -> None:
        self._show_state(
            "The products could not be loaded", message, PanelState.ERROR, "Try again"
        )

    def _show_state(
        self, title: str, message: str, state: PanelState, action_text: str = ""
    ) -> None:
        self._set_controls_enabled(False)
        self.state_panel.set_state(title, message, state, action_text)
        self.content.setCurrentWidget(self.state_panel)

    def _set_controls_enabled(self, enabled: bool) -> None:
        for widget in (self.search, self.import_button, self.add_button):
            widget.setEnabled(enabled)

    def _set_products(self, products: Sequence[Product]) -> None:
        self._products = {product.ware_id: product for product in products}
        self.table.set_products(products)
        self._update_table_area()

    # Search

    def _on_search_changed(self) -> None:
        self.table.set_filter(self.search.text().strip())
        self._update_table_area()

    def _update_table_area(self) -> None:
        text = self.search.text().strip()
        if self.table.shown_count:
            self.table_area.setCurrentWidget(self.table)
            return
        if text:
            self.no_results.set_state(
                "No matching products", f'Nothing matches "{text}".', action_text="Clear search"
            )
        else:
            self.no_results.set_state("No products yet", "Add a product or import a CSV file.")
        self.table_area.setCurrentWidget(self.no_results)

    def _focus_search(self) -> None:
        self.search.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self.search.selectAll()

    # Adding and editing

    def _on_product_selected(self, ware_id: str) -> None:
        if ware_id == self._open_id:
            return
        if self.confirm_leave():
            self._open_product(ware_id)
        else:
            self.table.select_product(self._open_id)

    def _open_product(self, ware_id: str) -> None:
        self._open_id = ware_id
        self.form.edit_product(self._products[ware_id])
        self.side_panel.setCurrentWidget(self.form)
        self.table.select_product(ware_id)
        self.status.clear()

    def _start_adding(self) -> None:
        if not self.confirm_leave():
            return
        self._open_id = None
        self.table.select_product(None)
        self.side_panel.setCurrentWidget(self.form)
        self.form.add_product(self._products.keys())
        self.status.clear()

    def _on_cancelled(self) -> None:
        if self.confirm_leave():
            self._close_form()

    def _close_form(self) -> None:
        self._open_id = None
        self.table.select_product(None)
        self.side_panel.setCurrentWidget(self.nothing_selected)

    def _save_from_shortcut(self) -> None:
        if self.side_panel.currentWidget() is self.form and self.form.isEnabled():
            self.form.submit()

    def _store_product(self, product: Product) -> None:
        verb = "updated" if product.ware_id in self._products else "added"
        self._store([product], f"{product.ware_id} {verb}", product)

    # Import

    def _choose_import_file(self) -> None:
        if not self.confirm_leave():
            return
        name, _filter = QFileDialog.getOpenFileName(
            self, "Import products", "", "CSV files (*.csv);;All files (*)"
        )
        if name:
            self.import_file(Path(name))

    def _store_import(self, products: Sequence[Product]) -> None:
        self._close_form()
        noun = "product" if len(products) == 1 else "products"
        self._store(products, f"{len(products)} {noun} imported", None)

    # Storing

    def _store(
        self, products: Sequence[Product], message: str, open_after: Product | None
    ) -> None:
        self._stored_product = open_after
        self._stored_message = f"{message}. Kept until you close the application."
        self._set_busy(True)
        self._writer.start(partial(_store_and_reload, self._service, tuple(products)))

    def _on_stored(self, products: Sequence[Product]) -> None:
        self._set_busy(False)
        self._set_products(products)
        if self._stored_product is not None:
            ware_id = self._stored_product.ware_id
            if self.search.text().strip().casefold() not in ware_id.casefold():
                self.search.clear()
            self._open_product(ware_id)
        # The controls were disabled while storing, which drops keyboard focus.
        self.table.table.setFocus()
        self.status.setText(self._stored_message)
        self.products_changed.emit()

    def _on_store_failed(self, message: str) -> None:
        self._set_busy(False)
        self.status.setText(f"Not saved. {message}")

    def _set_busy(self, is_busy: bool) -> None:
        self.form.set_saving(is_busy)
        self.table.setEnabled(not is_busy)
        self._set_controls_enabled(not is_busy)


def _store_and_reload(service: ProductService, products: Sequence[Product]) -> list[Product]:
    """Runs on a worker thread."""
    if len(products) == 1:
        service.save_product(products[0])
    else:
        service.import_products(products)
    return service.load_products()
