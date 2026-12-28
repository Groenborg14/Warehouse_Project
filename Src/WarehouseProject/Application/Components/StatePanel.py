from enum import Enum

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QLabel, QProgressBar, QVBoxLayout, QWidget

from ..Theme.Tokens import LIGHT_THEME
from .Buttons import ButtonVariant, create_button


class PanelState(Enum):
    """Panel states. Each value can be used as a state selector in Style.qss."""

    EMPTY = "empty"
    LOADING = "loading"
    ERROR = "error"


class StatePanel(QFrame):
    """Shown in place of page content that is loading, empty or failed."""

    action_requested = Signal()

    def __init__(
        self,
        title: str,
        message: str,
        state: PanelState = PanelState.EMPTY,
        action_text: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("statePanel")

        self._title = QLabel()
        self._title.setObjectName("stateTitle")
        self._title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._message = QLabel()
        self._message.setObjectName("stateMessage")
        self._message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._message.setWordWrap(True)

        self._progress = QProgressBar()
        self._progress.setRange(0, 0)
        self._progress.setTextVisible(False)
        self._progress.setFixedWidth(200)

        self._action = create_button("", ButtonVariant.PRIMARY)
        self._action.clicked.connect(lambda _checked=False: self.action_requested.emit())

        layout = QVBoxLayout(self)
        layout.setSpacing(LIGHT_THEME.space_s)
        layout.addStretch(1)
        layout.addWidget(self._title)
        layout.addWidget(self._message)
        layout.addWidget(self._progress, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self._action, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch(1)

        self.set_state(title, message, state, action_text)

    def set_state(
        self,
        title: str,
        message: str,
        state: PanelState = PanelState.EMPTY,
        action_text: str = "",
    ) -> None:
        self._title.setText(title)
        self._message.setText(message)
        self._progress.setVisible(state is PanelState.LOADING)
        self._action.setText(action_text)
        self._action.setVisible(bool(action_text))

        # Qt re-reads property selectors only when the style is applied again.
        self.setProperty("state", state.value)
        for widget in (self, self._title):
            widget.style().unpolish(widget)
            widget.style().polish(widget)
