from collections.abc import Mapping, Sequence

from PySide6.QtCore import QItemSelectionModel, QSortFilterProxyModel, Qt, Signal
from PySide6.QtWidgets import QAbstractItemView, QLabel, QTableView, QVBoxLayout, QWidget

from ..Services.Models import Product, ShelfLocation
from ..Theme.Tokens import LIGHT_THEME
from .ProductTableModel import PRODUCT_COLUMN, SEARCH_ROLE, SORT_ROLE, ProductTableModel


class WareList(QWidget):
    """Sortable product table.

    product_selected is emitted only when the user changes the selection,
    never when select_product, set_filter or set_products is called.
    """

    product_selected = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumWidth(200)
        self._selected_ware_id: str | None = None
        self._is_updating = False

        self.model = ProductTableModel(self)
        self.proxy = QSortFilterProxyModel(self)
        self.proxy.setSourceModel(self.model)
        self.proxy.setSortRole(SORT_ROLE)
        self.proxy.setFilterRole(SEARCH_ROLE)
        self.proxy.setFilterKeyColumn(PRODUCT_COLUMN)
        self.proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)

        self.table = QTableView()
        self.table.setAccessibleName("Products")
        self.table.setModel(self.proxy)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setShowGrid(False)
        self.table.setTabKeyNavigation(False)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setHighlightSections(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSortingEnabled(True)
        self.table.sortByColumn(PRODUCT_COLUMN, Qt.SortOrder.AscendingOrder)
        self.table.selectionModel().selectionChanged.connect(self._on_selection_changed)

        self.count_label = QLabel()
        self.count_label.setObjectName("mutedText")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(LIGHT_THEME.space_s)
        layout.addWidget(self.table, 1)
        layout.addWidget(self.count_label)

    def set_products(
        self, products: Sequence[Product], shelves: Mapping[str, ShelfLocation]
    ) -> None:
        self._is_updating = True
        self.model.set_products(products, shelves)
        self._is_updating = False
        self._selected_ware_id = None
        self.table.resizeColumnsToContents()
        self._update_count()

    def set_filter(self, text: str) -> None:
        # Qt selects a neighbouring row when the selected one is filtered out,
        # so the selection is restored afterwards.
        self._is_updating = True
        self.proxy.setFilterFixedString(text)
        self._is_updating = False
        self.select_product(self._selected_ware_id)
        self._update_count()

    def select_product(self, ware_id: str | None) -> None:
        """Show a product as selected, or nothing if it is absent or filtered out."""
        self._selected_ware_id = ware_id
        row = None if ware_id is None else self.model.row_of(ware_id)
        self._is_updating = True
        selection = self.table.selectionModel()
        index = (
            self.proxy.mapFromSource(self.model.index(row, PRODUCT_COLUMN))
            if row is not None
            else None
        )
        if index is not None and index.isValid():
            selection.setCurrentIndex(
                index,
                QItemSelectionModel.SelectionFlag.ClearAndSelect
                | QItemSelectionModel.SelectionFlag.Rows,
            )
            # Rows may have just changed, so update the scroll range first.
            self.table.executeDelayedItemsLayout()
            self.table.scrollTo(index)
        else:
            selection.clear()
        self._is_updating = False

    def _on_selection_changed(self) -> None:
        if self._is_updating:
            return
        rows = self.table.selectionModel().selectedRows()
        if rows:
            ware_id = self.model.ware_id_at(self.proxy.mapToSource(rows[0]).row())
            self._selected_ware_id = ware_id
            self.product_selected.emit(ware_id)

    def _update_count(self) -> None:
        shown, total = self.proxy.rowCount(), self.model.rowCount()
        self.count_label.setText(
            f"{total} products" if shown == total else f"{shown} of {total} products"
        )
