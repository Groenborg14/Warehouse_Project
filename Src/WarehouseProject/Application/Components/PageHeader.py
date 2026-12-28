from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from ..Theme.Tokens import LIGHT_THEME


class PageHeader(QWidget):
    """Title and one-line description shown above every page."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._title = QLabel()
        self._title.setObjectName("pageTitle")
        self._subtitle = QLabel()
        self._subtitle.setObjectName("pageSubtitle")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(LIGHT_THEME.space_xs)
        layout.addWidget(self._title)
        layout.addWidget(self._subtitle)

    def set_text(self, title: str, subtitle: str) -> None:
        self._title.setText(title)
        self._subtitle.setText(subtitle)
