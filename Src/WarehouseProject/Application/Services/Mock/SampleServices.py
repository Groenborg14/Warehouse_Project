from collections.abc import Sequence
from threading import Lock

from ..Models import Placement, Product, ShelfLocation
from ..ProductService import ProductService
from ..WarehouseService import CsvWarehouseService


class SampleProductService:
    """MOCK: products from the sample file, with changes kept in memory only.

    Nothing is written to disk, so changes are lost when the application closes.
    """

    def __init__(self) -> None:
        self._products: dict[str, Product] | None = None
        # Pages load on separate worker threads.
        self._lock = Lock()

    def load_products(self) -> list[Product]:
        with self._lock:
            return list(self._loaded_products().values())

    def save_product(self, product: Product) -> None:
        self.import_products([product])

    def import_products(self, products: Sequence[Product]) -> None:
        with self._lock:
            self._loaded_products().update({p.ware_id: p for p in products})

    def _loaded_products(self) -> dict[str, Product]:
        if self._products is None:
            self._products = {p.ware_id: p for p in CsvWarehouseService().load_products()}
        return self._products


class SampleWarehouseService:
    """MOCK: sample layout and placements, with products from a shared source."""

    def __init__(self, products: ProductService) -> None:
        self._product_service = products
        self._files = CsvWarehouseService()

    def load_products(self) -> list[Product]:
        return self._product_service.load_products()

    def load_layout(self) -> list[ShelfLocation]:
        return self._files.load_layout()

    def load_placements(self) -> list[Placement]:
        return self._files.load_placements()
