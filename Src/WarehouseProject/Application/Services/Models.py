from dataclasses import dataclass


@dataclass(frozen=True)
class Product:
    ware_id: str
    weight_kg: float
    picks_per_month: int | None = None
    length_cm: float | None = None
    width_cm: float | None = None
    height_cm: float | None = None


@dataclass(frozen=True)
class ShelfLocation:
    """One place that can hold a product. Coordinates are map units."""

    location_id: str
    row: str
    position: int
    x: float
    y: float
    width: float
    height: float


@dataclass(frozen=True)
class Placement:
    ware_id: str
    location_id: str
    cost: float


@dataclass(frozen=True)
class WarehouseData:
    """Everything the warehouse page needs, loaded together."""

    products: tuple[Product, ...]
    locations: tuple[ShelfLocation, ...]
    placements: tuple[Placement, ...]
