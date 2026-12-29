import re
from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum

from .Models import Product

MAX_NUMBER = 1_000_000_000


class FieldKind(Enum):
    TEXT = "text"
    DECIMAL = "decimal"
    WHOLE = "whole"


@dataclass(frozen=True)
class ProductField:
    """Describes a Product attribute for forms and imported files."""

    name: str
    label: str
    kind: FieldKind
    is_required: bool = False


PRODUCT_FIELDS = (
    ProductField("ware_id", "Product ID", FieldKind.TEXT, is_required=True),
    ProductField("weight_kg", "Weight (kg)", FieldKind.DECIMAL, is_required=True),
    ProductField("picks_per_month", "Picks per month", FieldKind.WHOLE),
    ProductField("length_cm", "Length (cm)", FieldKind.DECIMAL),
    ProductField("width_cm", "Width (cm)", FieldKind.DECIMAL),
    ProductField("height_cm", "Height (cm)", FieldKind.DECIMAL),
)


def parse_product(texts: Mapping[str, str]) -> tuple[Product | None, dict[str, str]]:
    """Turn text into a product. Returns no product if any field has an error.

    Errors are keyed by field name. Blank optional fields become None.
    """
    values: dict[str, str | int | float | None] = {}
    errors: dict[str, str] = {}
    for field in PRODUCT_FIELDS:
        text = texts.get(field.name, "").strip()
        try:
            values[field.name] = _parse_value(field, text)
        except ValueError as error:
            errors[field.name] = str(error)
    return (None if errors else Product(**values)), errors


def _parse_value(field: ProductField, text: str) -> str | int | float | None:
    if not text:
        if field.is_required:
            raise ValueError("Required")
        return None
    if field.kind is FieldKind.TEXT:
        return text
    if re.fullmatch(r"-\d*[.,]?\d+", text):
        raise ValueError("Cannot be negative")

    if field.kind is FieldKind.WHOLE:
        # 1.000 could mean one or one thousand, so only 12, 12.0 and 12,00 pass.
        match = re.fullmatch(r"(\d+)(?:[.,]0{1,2})?", text)
        if match is None:
            raise ValueError("Enter a whole number, for example 1200")
        number: int | float = int(match[1])
    else:
        if re.fullmatch(r"\d*[.,]?\d+", text) is None:
            raise ValueError("Enter a number, for example 12.5 or 12,5")
        number = float(text.replace(",", "."))
    if number > MAX_NUMBER:
        raise ValueError("The number is too large")
    return number
