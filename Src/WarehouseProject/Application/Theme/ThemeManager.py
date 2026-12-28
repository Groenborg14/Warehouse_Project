from dataclasses import asdict
from string import Template

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

from WarehouseProject.Paths import ICONS_DIR, STYLE_PATH

from .Tokens import LIGHT_THEME, ThemeTokens

# Icons are drawn larger than shown so they stay sharp on high-DPI screens.
ICON_RENDER_SCALE = 3


def apply_theme(app: QApplication, tokens: ThemeTokens = LIGHT_THEME) -> None:
    """Give the whole application its style, palette and stylesheet."""
    # Fusion looks the same on every platform and works predictably with QSS.
    app.setStyle("Fusion")
    app.setPalette(build_palette(tokens))
    app.setStyleSheet(build_stylesheet(tokens))


def build_stylesheet(tokens: ThemeTokens) -> str:
    """Fill the QSS template. An unknown token name raises KeyError."""
    template = Template(STYLE_PATH.read_text(encoding="utf-8"))
    return template.substitute(asdict(tokens), icons_dir=ICONS_DIR.as_posix())


def build_palette(tokens: ThemeTokens) -> QPalette:
    """Set explicit colours so a dark system theme cannot make text unreadable."""
    palette = QPalette()
    roles = {
        QPalette.ColorRole.Window: tokens.background,
        QPalette.ColorRole.WindowText: tokens.text,
        QPalette.ColorRole.Base: tokens.surface,
        QPalette.ColorRole.AlternateBase: tokens.background,
        QPalette.ColorRole.Text: tokens.text,
        QPalette.ColorRole.PlaceholderText: tokens.text_muted,
        QPalette.ColorRole.Button: tokens.surface,
        QPalette.ColorRole.ButtonText: tokens.text,
        QPalette.ColorRole.ToolTipBase: tokens.surface,
        QPalette.ColorRole.ToolTipText: tokens.text,
        QPalette.ColorRole.Highlight: tokens.accent,
        QPalette.ColorRole.HighlightedText: tokens.text_on_accent,
    }
    for role, color in roles.items():
        palette.setColor(role, QColor(color))

    for role in (
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.Text,
        QPalette.ColorRole.ButtonText,
    ):
        palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(tokens.text_disabled))
    return palette


def load_navigation_icon(name: str, tokens: ThemeTokens = LIGHT_THEME) -> QIcon:
    """Load an icon that is muted normally and accented when checked."""
    icon = QIcon()
    icon.addPixmap(
        _render_icon(name, tokens.text_muted, tokens.icon_size),
        QIcon.Mode.Normal,
        QIcon.State.Off,
    )
    icon.addPixmap(
        _render_icon(name, tokens.accent, tokens.icon_size),
        QIcon.Mode.Normal,
        QIcon.State.On,
    )
    return icon


def _render_icon(name: str, color: str, size: int) -> QPixmap:
    svg = (ICONS_DIR / f"{name}.svg").read_text(encoding="utf-8")
    renderer = QSvgRenderer(QByteArray(svg.replace("currentColor", color).encode("utf-8")))

    pixmap = QPixmap(size * ICON_RENDER_SCALE, size * ICON_RENDER_SCALE)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(ICON_RENDER_SCALE)
    return pixmap
