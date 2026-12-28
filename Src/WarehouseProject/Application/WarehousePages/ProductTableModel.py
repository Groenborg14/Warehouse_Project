from collections.abc import Mapping, Sequence
from typing import Any

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QPersistentModelIndex, Qt

from ..Services.Models import Product, ShelfLocation

SORT_ROLE = Qt.ItemDataRole.UserRole
SEARCH_ROLE = Qt.ItemDataRole.UserRole + 1

COLUMN_TITLES = ("Product", "Shelf", "Weight (kg)", "Sales/mo.")
PRODUCT_COLUMN, SHELF_COLUMN, WEIGHT_COLUMN, SALES_COLUMN = range(len(COLUMN_TITLES))


class ProductTableModel(QAbstractTableModel):
    """Products and the shelf each one is placed on."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._products: list[Product] = []
        self._shelves: dict[str, ShelfLocation] = {}
        self._row_by_ware_id: dict[str, int] = {}

    def set_products(
        self, products: Sequence[Product], shelves: Mapping[str, ShelfLocation]
    ) -> None:
        """Replace the content. Shelves are keyed by product id."""
        self.beginResetModel()
        self._products = list(products)
        self._shelves = dict(shelves)
        self._row_by_ware_id = {p.ware_id: row for row, p in enumerate(self._products)}
        self.endResetModel()

    def ware_id_at(self, row: int) -> str:
        return self._products[row].ware_id

    def row_of(self, ware_id: str) -> int | None:
        return self._row_by_ware_id.get(ware_id)

    def rowCount(self, parent: QModelIndex | QPersistentModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._products)

    def columnCount(self, parent: QModelIndex | QPersistentModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(COLUMN_TITLES)

    def headerData(
        self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole
    ) -> Any:
        if orientation is not Qt.Orientation.Horizontal:
            return None
        if role == Qt.ItemDataRole.DisplayRole:
            return COLUMN_TITLES[section]
        if role == Qt.ItemDataRole.TextAlignmentRole:
            return self._alignment(section)
        return None

    def data(
        self, index: QModelIndex | QPersistentModelIndex, role: int = Qt.ItemDataRole.DisplayRole
    ) -> Any:
        if not index.isValid():
            return None
        product = self._products[index.row()]
        shelf = self._shelves.get(product.ware_id)

        if role == Qt.ItemDataRole.DisplayRole:
            return (
                product.ware_id,
                shelf.location_id if shelf else "Not placed",
                f"{product.weight_kg:.2f}",
                str(product.sales_per_month),
            )[index.column()]
        if role == SORT_ROLE:
            return (
                product.ware_id,
                # Zero padding puts A2 before A10.
                f"{shelf.row}{shelf.position:05d}" if shelf else "",
                product.weight_kg,
                product.sales_per_month,
            )[index.column()]
        if role == SEARCH_ROLE:
            return f"{product.ware_id}\n{shelf.location_id if shelf else ''}"
        if role == Qt.ItemDataRole.TextAlignmentRole:
            return self._alignment(index.column())
        return None

    @staticmethod
    def _alignment(column: int) -> Qt.AlignmentFlag:
        is_number = column in (WEIGHT_COLUMN, SALES_COLUMN)
        side = Qt.AlignmentFlag.AlignRight if is_number else Qt.AlignmentFlag.AlignLeft
        return side | Qt.AlignmentFlag.AlignVCenter
