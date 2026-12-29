from PySide6.QtWidgets import QWidget

from ..Components.ProductTable import ProductTable
from ..Components.ProductTableModel import (
    PICKS_COLUMN,
    PRODUCT_COLUMN,
    SHELF_COLUMN,
    WEIGHT_COLUMN,
)


class WareList(ProductTable):
    """The compact product table beside the warehouse map."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__((PRODUCT_COLUMN, SHELF_COLUMN, WEIGHT_COLUMN, PICKS_COLUMN), parent)
        self.setMinimumWidth(200)
