from collections.abc import Sequence
from typing import Protocol

from .Models import Product


class ProductService(Protocol):
    """Reads and stores products.

    Methods run on a background thread and raise WarehouseDataError on failure.
    """

    def load_products(self) -> list[Product]: ...

    def save_product(self, product: Product) -> None:
        """Add the product, or replace the one with the same id."""

    def import_products(self, products: Sequence[Product]) -> None:
        """Add or replace several products. Either all are stored or none."""
