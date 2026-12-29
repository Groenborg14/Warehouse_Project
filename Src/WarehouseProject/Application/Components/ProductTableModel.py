from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from PySide6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    QSortFilterProxyModel,
    Qt,
)
from PySide6.QtGui import QColor

from ..Services.Models import Product, ShelfLocation
from ..Theme.Tokens import LIGHT_THEME

SORT_ROLE = Qt.ItemDataRole.UserRole
SEARCH_ROLE = Qt.ItemDataRole.UserRole + 1
NOT_SET = "Not set"


@dataclass(frozen=True)
class ProductColumn:
    """A table column. A value of None is shown as missing_text."""

    title: str
    value: Callable[[Product, ShelfLocation | None], str | float | None]
    is_number: bool = False
    decimals: int | None = None
    missing_text: str = NOT_SET
    sort_value: Callable[[Product, ShelfLocation | None], str | None] | None = None


def _shelf_sort_value(product: Product, shelf: ShelfLocation | None) -> str | None:
    # Zero padding puts A2 before A10.
    return f"{shelf.row}{shelf.position:05d}" if shelf else None


PRODUCT_COLUMN = ProductColumn("Product", lambda product, shelf: product.ware_id)
SHELF_COLUMN = ProductColumn(
    "Shelf",
    lambda product, shelf: shelf.location_id if shelf else None,
    missing_text="Not placed",
    sort_value=_shelf_sort_value,
)
WEIGHT_COLUMN = ProductColumn(
    "Weight (kg)", lambda product, shelf: product.weight_kg, is_number=True, decimals=2
)
PICKS_COLUMN = ProductColumn(
    "Picks/mo.", lambda product, shelf: product.picks_per_month, is_number=True
)
LENGTH_COLUMN = ProductColumn(
    "Length (cm)", lambda product, shelf: product.length_cm, is_number=True
)
WIDTH_COLUMN = ProductColumn("Width (cm)", lambda product, shelf: product.width_cm, is_number=True)
HEIGHT_COLUMN = ProductColumn(
    "Height (cm)", lambda product, shelf: product.height_cm, is_number=True
)


class ProductTableModel(QAbstractTableModel):
    """Products, optionally with the shelf each one is placed on."""

    def __init__(self, columns: Sequence[ProductColumn], parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.columns = tuple(columns)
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
        return 0 if parent.isValid() else len(self.columns)

    def headerData(
        self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole
    ) -> Any:
        if orientation is not Qt.Orientation.Horizontal:
            return None
        if role == Qt.ItemDataRole.DisplayRole:
            return self.columns[section].title
        if role == Qt.ItemDataRole.TextAlignmentRole:
            return _alignment(self.columns[section])
        return None

    def data(
        self, index: QModelIndex | QPersistentModelIndex, role: int = Qt.ItemDataRole.DisplayRole
    ) -> Any:
        if not index.isValid():
            return None
        product = self._products[index.row()]
        shelf = self._shelves.get(product.ware_id)
        column = self.columns[index.column()]

        if role == Qt.ItemDataRole.DisplayRole:
            return _display_text(column, column.value(product, shelf))
        if role == SORT_ROLE:
            return (column.sort_value or column.value)(product, shelf)
        if role == SEARCH_ROLE:
            return f"{product.ware_id}\n{shelf.location_id if shelf else ''}"
        if role == Qt.ItemDataRole.TextAlignmentRole:
            return _alignment(column)
        if role == Qt.ItemDataRole.ForegroundRole and column.value(product, shelf) is None:
            return QColor(LIGHT_THEME.text_muted)
        return None


class ProductSortFilter(QSortFilterProxyModel):
    """Sorts and searches products. Missing values come last in either direction."""

    def __init__(self, model: ProductTableModel, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.setSourceModel(model)
        self.setSortRole(SORT_ROLE)
        self.setFilterRole(SEARCH_ROLE)
        self.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)

    def lessThan(
        self,
        left: QModelIndex | QPersistentModelIndex,
        right: QModelIndex | QPersistentModelIndex,
    ) -> bool:
        left_value, right_value = left.data(SORT_ROLE), right.data(SORT_ROLE)
        if left_value is not None and right_value is not None:
            return left_value < right_value
        if left_value is None and right_value is None:
            return False
        # Qt swaps the arguments when sorting in descending order.
        is_ascending = self.sortOrder() == Qt.SortOrder.AscendingOrder
        return (right_value is None) == is_ascending


def _display_text(column: ProductColumn, value: str | float | None) -> str:
    if value is None:
        return column.missing_text
    if column.decimals is not None:
        return f"{value:.{column.decimals}f}"
    return format_number(value) if column.is_number else str(value)


def format_number(value: float) -> str:
    """Shortest exact text, without a trailing .0."""
    return str(int(value)) if value == int(value) else str(value)


def _alignment(column: ProductColumn) -> Qt.AlignmentFlag:
    side = Qt.AlignmentFlag.AlignRight if column.is_number else Qt.AlignmentFlag.AlignLeft
    return side | Qt.AlignmentFlag.AlignVCenter
