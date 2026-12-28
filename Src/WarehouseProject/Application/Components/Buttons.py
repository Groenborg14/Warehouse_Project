from enum import Enum

from PySide6.QtWidgets import QPushButton, QWidget


class ButtonVariant(Enum):
    """Button roles. Each value matches a variant selector in Style.qss."""

    SECONDARY = "secondary"
    PRIMARY = "primary"
    DANGER = "danger"


def create_button(
    text: str,
    variant: ButtonVariant = ButtonVariant.SECONDARY,
    parent: QWidget | None = None,
) -> QPushButton:
    """Create a button that takes its look from the central stylesheet."""
    button = QPushButton(text, parent)
    button.setProperty("variant", variant.value)
    return button
