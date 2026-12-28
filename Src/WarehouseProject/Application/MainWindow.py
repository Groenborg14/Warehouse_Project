from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtWidgets import QHBoxLayout, QMainWindow, QStackedWidget, QVBoxLayout, QWidget

from .Components.PageHeader import PageHeader
from .Components.Sidebar import Sidebar
from .Components.StatePanel import StatePanel
from .Services.WarehouseService import CsvWarehouseService
from .SettingsPage.Settings import SettingsPage
from .Theme.Tokens import LIGHT_THEME
from .WarehousePages.WarehousePage import WarehousePage


@dataclass(frozen=True)
class PageDefinition:
    """Describes one entry in the sidebar and the page it opens."""

    key: str
    title: str
    subtitle: str
    icon_name: str
    create: Callable[[], QWidget]


class MainWindow(QMainWindow):
    """Application shell: sidebar, page header and the current page."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Warehouse Optimizer")
        self.setMinimumSize(1024, 640)
        self.resize(1400, 900)

        self._definitions: dict[str, PageDefinition] = {}
        self._page_widgets: dict[str, QWidget] = {}

        self.sidebar = Sidebar("Warehouse Optimizer")
        self.header = PageHeader()
        self.pages = QStackedWidget()

        self._build_layout()

        for definition in self._page_definitions():
            self._add_page(definition)

        self.sidebar.page_selected.connect(self.show_page)
        self.show_page("dashboard")

    def show_page(self, key: str) -> None:
        """Show a page and keep the sidebar and header in step with it."""
        definition = self._definitions[key]
        self.pages.setCurrentWidget(self._page_widgets[key])
        self.header.set_text(definition.title, definition.subtitle)
        self.sidebar.set_current(key)

    def _build_layout(self) -> None:
        spacing = LIGHT_THEME.space_l

        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(spacing, spacing, spacing, spacing)
        body_layout.setSpacing(LIGHT_THEME.space_m)
        body_layout.addWidget(self.header)
        body_layout.addWidget(self.pages, 1)

        central_widget = QWidget()
        layout = QHBoxLayout(central_widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.sidebar)
        layout.addWidget(body, 1)
        self.setCentralWidget(central_widget)

    def _add_page(self, definition: PageDefinition) -> None:
        page = definition.create()
        self._definitions[definition.key] = definition
        self._page_widgets[definition.key] = page
        self.pages.addWidget(page)
        self.sidebar.add_page(definition.key, definition.title, definition.icon_name)

    def _page_definitions(self) -> list[PageDefinition]:
        return [
            PageDefinition(
                "dashboard", "Dashboard", "Overview of your warehouse",
                "dashboard", self._create_dashboard_placeholder,
            ),
            PageDefinition(
                "warehouse", "Warehouse", "Layout and product placement",
                "warehouse", self._create_warehouse_page,
            ),
            PageDefinition(
                "optimization", "Optimization", "Find better product placements",
                "optimization", self._create_optimization_placeholder,
            ),
            PageDefinition(
                "settings", "Settings", "Preferences and WMS connection",
                "settings", SettingsPage,
            ),
        ]

    def _create_warehouse_page(self) -> WarehousePage:
        return WarehousePage(CsvWarehouseService())

    def _create_dashboard_placeholder(self) -> StatePanel:
        panel = StatePanel(
            "The dashboard is not available yet",
            "Open the warehouse to see where products are placed.",
            action_text="Open warehouse",
        )
        panel.action_requested.connect(lambda: self.show_page("warehouse"))
        return panel

    def _create_optimization_placeholder(self) -> StatePanel:
        return StatePanel(
            "Optimization is not available yet",
            "You will be able to set priorities and run an optimization here.",
        )
