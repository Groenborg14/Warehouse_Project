from pathlib import Path
from typing import Protocol

import pandas as pd

from WarehouseProject.Paths import ASSIGNMENTS_PATH, PRODUCTS_PATH, WAREHOUSE_LAYOUT_PATH

from .Models import Placement, Product, ShelfLocation, WarehouseData

SHELF_WIDTH = 60
SHELF_HEIGHT = 50
HORIZONTAL_SPACING = 5
VERTICAL_SPACING = 30


class WarehouseDataError(Exception):
    """Data could not be loaded. The message is written for the user."""


class WarehouseService(Protocol):
    """What the interface needs from a data source, whether CSV, database or WMS.

    Methods run on a background thread and raise WarehouseDataError on failure.
    """

    def load_products(self) -> list[Product]: ...

    def load_layout(self) -> list[ShelfLocation]: ...

    def load_placements(self) -> list[Placement]: ...


def load_warehouse_data(service: WarehouseService) -> WarehouseData:
    return WarehouseData(
        products=tuple(service.load_products()),
        locations=tuple(service.load_layout()),
        placements=tuple(service.load_placements()),
    )


class CsvWarehouseService:
    """Reads the generated sample data files."""

    def __init__(
        self,
        products_path: Path = PRODUCTS_PATH,
        layout_path: Path = WAREHOUSE_LAYOUT_PATH,
        placements_path: Path = ASSIGNMENTS_PATH,
    ) -> None:
        self._products_path = products_path
        self._layout_path = layout_path
        self._placements_path = placements_path

    def load_products(self) -> list[Product]:
        table = _read_table(
            self._products_path,
            text_columns=("ware_id",),
            number_columns=("weight_kg",),
            optional_number_columns=("picks_per_month", "length_cm", "width_cm", "height_cm"),
        )
        return [
            Product(
                ware_id=row.ware_id,
                weight_kg=float(row.weight_kg),
                picks_per_month=_optional_int(row.picks_per_month),
                length_cm=_optional_float(row.length_cm),
                width_cm=_optional_float(row.width_cm),
                height_cm=_optional_float(row.height_cm),
            )
            for row in table.itertuples(index=False)
        ]

    def load_layout(self) -> list[ShelfLocation]:
        table = _read_table(
            self._layout_path,
            text_columns=("identifier",),
            number_columns=("locals",),
        )
        return [
            ShelfLocation(
                location_id=f"{row.identifier}{position}",
                row=row.identifier,
                position=position,
                x=position * (SHELF_WIDTH + HORIZONTAL_SPACING),
                y=row_index * (SHELF_HEIGHT + VERTICAL_SPACING),
                width=SHELF_WIDTH,
                height=SHELF_HEIGHT,
            )
            for row_index, row in enumerate(table.itertuples(index=False))
            for position in range(int(row.locals))
        ]

    def load_placements(self) -> list[Placement]:
        table = _read_table(
            self._placements_path,
            text_columns=("ware_id", "location"),
            number_columns=("cost",),
        )
        return [
            Placement(ware_id=row.ware_id, location_id=row.location, cost=float(row.cost))
            for row in table.itertuples(index=False)
        ]


def _read_table(
    path: Path,
    text_columns: tuple[str, ...],
    number_columns: tuple[str, ...],
    optional_number_columns: tuple[str, ...] = (),
) -> pd.DataFrame:
    """Read the named columns and check that required values are present."""
    try:
        table = pd.read_csv(path, dtype={name: str for name in text_columns})
    except FileNotFoundError as error:
        raise WarehouseDataError(f"The file {path.name} was not found.") from error
    except OSError as error:
        raise WarehouseDataError(f"The file {path.name} could not be opened.") from error
    except ValueError as error:  # pandas parsing and text decoding errors
        raise WarehouseDataError(f"The file {path.name} is not a valid CSV file.") from error

    required = [*text_columns, *number_columns]
    missing = [name for name in required if name not in table.columns]
    if missing:
        raise WarehouseDataError(f"The file {path.name} has no column named {missing[0]}.")

    table = table.reindex(columns=[*required, *optional_number_columns])
    for name in (*number_columns, *optional_number_columns):
        table[name] = pd.to_numeric(table[name], errors="coerce")
    for name in required:
        if table[name].isna().any():
            raise WarehouseDataError(
                f"The file {path.name} has a missing or invalid value in the column {name}."
            )
    return table


def _optional_int(value: float) -> int | None:
    return None if pd.isna(value) else int(value)


def _optional_float(value: float) -> float | None:
    return None if pd.isna(value) else float(value)
