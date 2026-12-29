from collections.abc import Collection

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..Components.Buttons import ButtonVariant, create_button
from ..Components.ProductTableModel import format_number
from ..Services.Models import Product
from ..Services.ProductValidation import PRODUCT_FIELDS, ProductField, parse_product
from ..Theme.Tokens import LIGHT_THEME


class FieldEditor(QWidget):
    """A labelled input with room for an error message below it."""

    def __init__(self, field: ProductField, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        caption = field.label if field.is_required else f"{field.label}, optional"
        label = QLabel(caption)
        self.input = QLineEdit()
        self.input.setAccessibleName(caption)
        label.setBuddy(self.input)
        self.error_label = QLabel()
        self.error_label.setObjectName("fieldError")
        self.error_label.setWordWrap(True)
        self.error_label.hide()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(LIGHT_THEME.space_xs)
        layout.addWidget(label)
        layout.addWidget(self.input)
        layout.addWidget(self.error_label)

        self.input.textEdited.connect(lambda _text: self.set_error(""))

    def set_error(self, message: str) -> None:
        self.error_label.setText(message)
        self.error_label.setVisible(bool(message))
        self.input.setAccessibleDescription(message)
        self.input.setProperty("invalid", bool(message))
        # Qt re-reads property selectors only when the style is applied again.
        self.input.style().unpolish(self.input)
        self.input.style().polish(self.input)


class ProductForm(QFrame):
    """Adds or edits one product. It checks input but does not store anything."""

    submitted = Signal(object)
    cancelled = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("detailsPanel")
        self._existing_ids: Collection[str] = ()
        self._is_new = True
        self._saved_texts: dict[str, str] = {}

        self.title = QLabel()
        self.title.setObjectName("detailsTitle")
        self.editors = {field.name: FieldEditor(field) for field in PRODUCT_FIELDS}

        fields = QWidget()
        fields.setObjectName("formFields")
        fields_layout = QVBoxLayout(fields)
        fields_layout.setContentsMargins(0, 0, LIGHT_THEME.space_s, 0)
        fields_layout.setSpacing(LIGHT_THEME.space_s)
        for editor in self.editors.values():
            fields_layout.addWidget(editor)
            editor.input.returnPressed.connect(self.submit)
        fields_layout.addStretch(1)

        self._scroll_area = QScrollArea()
        self._scroll_area.setObjectName("formArea")
        self._scroll_area.setWidgetResizable(True)
        self._scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll_area.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._scroll_area.setWidget(fields)

        self.save_button = create_button("Save", ButtonVariant.PRIMARY)
        self.save_button.setToolTip("Save (Ctrl+S)")
        self.cancel_button = create_button("Cancel")
        self.save_button.clicked.connect(lambda: self.submit())
        self.cancel_button.clicked.connect(lambda: self.cancelled.emit())
        buttons = QHBoxLayout()
        buttons.setSpacing(LIGHT_THEME.space_s)
        buttons.addWidget(self.save_button)
        buttons.addWidget(self.cancel_button)
        buttons.addStretch(1)

        layout = QVBoxLayout(self)
        margin = LIGHT_THEME.space_m
        layout.setContentsMargins(margin, margin, margin, margin)
        layout.setSpacing(LIGHT_THEME.space_m)
        layout.addWidget(self.title)
        layout.addWidget(self._scroll_area, 1)
        layout.addLayout(buttons)

    @property
    def is_dirty(self) -> bool:
        return self._texts() != self._saved_texts

    def add_product(self, existing_ids: Collection[str]) -> None:
        self._is_new = True
        self._existing_ids = existing_ids
        self.title.setText("Add product")
        self._fill({name: "" for name in self.editors})
        self.editors["ware_id"].input.setFocus()

    def edit_product(self, product: Product) -> None:
        self._is_new = False
        self.title.setText(f"Edit {product.ware_id}")
        self._fill({name: _field_text(getattr(product, name)) for name in self.editors})

    def discard_changes(self) -> None:
        self._fill(self._saved_texts)

    def set_saving(self, is_saving: bool) -> None:
        self.setEnabled(not is_saving)

    def submit(self) -> None:
        """Emit the product, or show what has to be corrected."""
        product, errors = parse_product(self._texts())
        ware_id = self._texts()["ware_id"].strip()
        if self._is_new and ware_id in self._existing_ids:
            errors["ware_id"] = "This product ID already exists"

        for name, editor in self.editors.items():
            editor.set_error(errors.get(name, ""))
        if errors:
            first = next(self.editors[name] for name in self.editors if name in errors)
            first.input.setFocus()
            self._scroll_area.ensureWidgetVisible(first)
        elif product is not None:
            self.submitted.emit(product)

    def _texts(self) -> dict[str, str]:
        return {name: editor.input.text() for name, editor in self.editors.items()}

    def _fill(self, texts: dict[str, str]) -> None:
        self._saved_texts = dict(texts)
        for name, editor in self.editors.items():
            editor.input.setText(texts[name])
            editor.input.setCursorPosition(0)
            editor.set_error("")
        id_input = self.editors["ware_id"].input
        id_input.setReadOnly(not self._is_new)
        id_input.setToolTip("" if self._is_new else "The ID of an existing product is fixed")
        self._scroll_area.verticalScrollBar().setValue(0)


def _field_text(value: str | float | None) -> str:
    if value is None:
        return ""
    return value if isinstance(value, str) else format_number(value)
