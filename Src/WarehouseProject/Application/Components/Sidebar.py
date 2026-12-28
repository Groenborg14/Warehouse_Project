from PySide6.QtCore import QSize, Signal
from PySide6.QtWidgets import QButtonGroup, QFrame, QLabel, QPushButton, QVBoxLayout, QWidget

from ..Theme.ThemeManager import load_navigation_icon
from ..Theme.Tokens import LIGHT_THEME


class Sidebar(QFrame):
    """Vertical navigation. Emits the key of the page the user picks."""

    page_selected = Signal(str)

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setFixedWidth(LIGHT_THEME.sidebar_width)

        self._buttons: dict[str, QPushButton] = {}
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)

        title_label = QLabel(title)
        title_label.setObjectName("sidebarTitle")

        self._button_layout = QVBoxLayout()
        self._button_layout.setSpacing(LIGHT_THEME.space_xs)

        layout = QVBoxLayout(self)
        margin = LIGHT_THEME.space_m
        layout.setContentsMargins(margin, margin, margin, margin)
        layout.setSpacing(LIGHT_THEME.space_m)
        layout.addWidget(title_label)
        layout.addLayout(self._button_layout)
        layout.addStretch(1)

    def add_page(self, key: str, title: str, icon_name: str) -> None:
        button = QPushButton(title)
        button.setCheckable(True)
        button.setIcon(load_navigation_icon(icon_name))
        button.setIconSize(QSize(LIGHT_THEME.icon_size, LIGHT_THEME.icon_size))
        button.clicked.connect(lambda _checked=False: self.page_selected.emit(key))

        self._buttons[key] = button
        self._group.addButton(button)
        self._button_layout.addWidget(button)

    def set_current(self, key: str) -> None:
        button = self._buttons[key]
        button.setChecked(True)
        # Otherwise focus can land on another entry when the old page is hidden.
        button.setFocus()
