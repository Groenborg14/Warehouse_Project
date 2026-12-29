import csv
import io
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path

from .Models import Product
from .ProductValidation import PRODUCT_FIELDS, parse_product
from .WarehouseService import WarehouseDataError

REQUIRED_COLUMNS = tuple(field.name for field in PRODUCT_FIELDS if field.is_required)
OPTIONAL_COLUMNS = tuple(field.name for field in PRODUCT_FIELDS if not field.is_required)
# Files made before picks replaced sales may still have this column.
SALES_COLUMN_NAME = "sales_per_month"
_LABELS = {field.name: field.label for field in PRODUCT_FIELDS}


@dataclass(frozen=True)
class InvalidRow:
    """Row number as a spreadsheet shows it, where the header is row 1."""

    row_number: int
    reason: str


@dataclass(frozen=True)
class ImportPreview:
    """What an import would do. Nothing has been stored yet."""

    new: tuple[Product, ...]
    updated: tuple[Product, ...]
    unchanged_count: int
    invalid: tuple[InvalidRow, ...]
    ignored_columns: tuple[str, ...]

    @property
    def to_store(self) -> tuple[Product, ...]:
        return self.new + self.updated


def read_product_file(path: Path, existing: Mapping[str, Product]) -> ImportPreview:
    """Compare a CSV file with the existing products, keyed by product id.

    Blank or missing optional values keep what the existing product has.
    """
    rows = _read_rows(path)
    header = [name.strip().lower() for name in rows[0]]
    _check_header(path, header)

    new: list[Product] = []
    updated: list[Product] = []
    invalid: list[InvalidRow] = []
    first_row_by_id: dict[str, int] = {}
    unchanged_count = 0

    for row_number, cells in enumerate(rows[1:], start=2):
        if not any(cell.strip() for cell in cells):
            continue
        if len(cells) != len(header):
            reason = f"Has {len(cells)} values, but the header has {len(header)}"
            invalid.append(InvalidRow(row_number, reason))
            continue

        texts = dict(zip(header, cells))
        ware_id = texts["ware_id"].strip()
        if ware_id in first_row_by_id:
            reason = f"Product {ware_id} is already in row {first_row_by_id[ware_id]}"
            invalid.append(InvalidRow(row_number, reason))
            continue
        if ware_id:
            first_row_by_id[ware_id] = row_number

        product, errors = parse_product(texts)
        if product is None:
            reason = "; ".join(f"{_LABELS[name]}: {text}" for name, text in errors.items())
            invalid.append(InvalidRow(row_number, reason))
            continue

        current = existing.get(ware_id)
        if current is None:
            new.append(product)
            continue
        product = _keep_blank_values(product, current)
        if product == current:
            unchanged_count += 1
        else:
            updated.append(product)

    if not (new or updated or invalid or unchanged_count):
        raise WarehouseDataError(f"The file {path.name} has no product rows.")
    known = {*REQUIRED_COLUMNS, *OPTIONAL_COLUMNS}
    ignored = tuple(name for name in header if name and name not in known)
    return ImportPreview(tuple(new), tuple(updated), unchanged_count, tuple(invalid), ignored)


def _read_rows(path: Path) -> list[list[str]]:
    try:
        content = path.read_bytes()
    except FileNotFoundError as error:
        raise WarehouseDataError(f"The file {path.name} was not found.") from error
    except OSError as error:
        raise WarehouseDataError(f"The file {path.name} could not be opened.") from error

    not_csv = f"The file {path.name} is not a CSV file. In Excel, save it as CSV UTF-8."
    if b"\0" in content or content.startswith(b"PK"):  # Excel, UTF-16 and other binary files
        raise WarehouseDataError(not_csv)
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise WarehouseDataError(not_csv) from error
    if not text.strip():
        raise WarehouseDataError(f"The file {path.name} is empty.")

    delimiter = ";" if ";" in text.lstrip().splitlines()[0] else ","
    try:
        rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True))
    except csv.Error as error:
        raise WarehouseDataError(not_csv) from error
    if not rows[0]:
        raise WarehouseDataError(f"The first row of {path.name} must contain the column names.")
    return rows


def _check_header(path: Path, header: list[str]) -> None:
    missing = [name for name in REQUIRED_COLUMNS if name not in header]
    if missing:
        raise WarehouseDataError(
            f"The file {path.name} is missing these columns: {', '.join(missing)}."
        )
    repeated = [name for name in _LABELS if header.count(name) > 1]
    if repeated:
        raise WarehouseDataError(f"The file {path.name} has the column {repeated[0]} twice.")


def _keep_blank_values(product: Product, current: Product) -> Product:
    kept = {
        name: getattr(current, name)
        for name in OPTIONAL_COLUMNS
        if getattr(product, name) is None
    }
    return replace(product, **kept)
