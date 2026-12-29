from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFormLayout, QFrame, QLabel, QStackedWidget, QVBoxLayout, QWidget

from ..Components.StatePanel import StatePanel
from ..Services.Models import Placement, Product
from ..Theme.Tokens import LIGHT_THEME

NOT_AVAILABLE = "Not available"


class DetailsPanel(QStackedWidget):
    """Facts about the selected shelf and the product on it."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumWidth(200)
        self._empty = StatePanel(
            "Nothing selected", "Select a shelf or a product to see its details."
        )

        self._content = QFrame()
        self._content.setObjectName("detailsPanel")
        self._title = QLabel()
        self._title.setObjectName("detailsTitle")
        self._form = QFormLayout()
        self._form.setHorizontalSpacing(LIGHT_THEME.space_m)
        self._form.setVerticalSpacing(LIGHT_THEME.space_s)
        self._values = {
            name: self._add_row(name)
            for name in ("Shelf", "Status", "Product", "Weight", "Picks", "Size", "Cost")
        }
        self._values["Size"].setToolTip("Length x width x height")
        self._values["Cost"].setToolTip("Cost of this product on this shelf")

        layout = QVBoxLayout(self._content)
        margin = LIGHT_THEME.space_m
        layout.setContentsMargins(margin, margin, margin, margin)
        layout.setSpacing(LIGHT_THEME.space_m)
        layout.addWidget(self._title)
        layout.addLayout(self._form)
        layout.addStretch(1)

        self.addWidget(self._empty)
        self.addWidget(self._content)

    def clear(self) -> None:
        self.setCurrentWidget(self._empty)

    def show_details(
        self,
        location_id: str | None,
        placement: Placement | None,
        product: Product | None,
    ) -> None:
        """Show a shelf, a product, or both. An unplaced product has no location."""
        ware_id = product.ware_id if product else placement.ware_id if placement else None
        self._title.setText(f"Shelf {location_id}" if location_id else f"Product {ware_id}")
        self._set("Shelf", location_id or "Not placed")
        self._set("Status", ("Occupied" if placement else "Empty") if location_id else None)
        self._set("Product", ware_id)

        has_product = ware_id is not None
        self._set("Weight", _weight(product) if has_product else None)
        self._set("Picks", _picks(product) if has_product else None)
        self._set("Size", _size(product) if has_product else None)
        self._set("Cost", f"{placement.cost:.3f}" if placement else None)
        self.setCurrentWidget(self._content)

    def value(self, name: str) -> str | None:
        """Text shown for a row, or None if the row is hidden."""
        label = self._values[name]
        return label.text() if self._form.isRowVisible(label) else None

    def _add_row(self, name: str) -> QLabel:
        caption = QLabel(name)
        caption.setObjectName("mutedText")
        value = QLabel()
        value.setWordWrap(True)
        value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._form.addRow(caption, value)
        return value

    def _set(self, name: str, text: str | None) -> None:
        """Rows that do not apply are hidden."""
        self._values[name].setText(text or "")
        self._form.setRowVisible(self._values[name], text is not None)


def _weight(product: Product | None) -> str:
    return f"{product.weight_kg:.2f} kg" if product else NOT_AVAILABLE


def _picks(product: Product | None) -> str:
    if product is None:
        return NOT_AVAILABLE
    if product.picks_per_month is None:
        return "Not set"
    return f"{product.picks_per_month} per month"


def _size(product: Product | None) -> str:
    if product is None:
        return NOT_AVAILABLE
    sides = (product.length_cm, product.width_cm, product.height_cm)
    if any(side is None for side in sides):
        return NOT_AVAILABLE
    return " x ".join(f"{side:g}" for side in sides) + " cm"
