"""Checks for the application shell. Run from the project folder:

python -m unittest discover -s Tests/UI -v
"""

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "Src"))

from PySide6.QtWidgets import QApplication, QPushButton  # noqa: E402
from waiting import wait_until  # noqa: E402

from WarehouseProject.Application.Components.StatePanel import StatePanel  # noqa: E402
from WarehouseProject.Application.MainWindow import MainWindow  # noqa: E402
from WarehouseProject.Application.SettingsPage.Settings import SettingsPage  # noqa: E402
from WarehouseProject.Application.Theme.ThemeManager import apply_theme  # noqa: E402
from WarehouseProject.Application.WarehousePages.WarehousePage import WarehousePage  # noqa: E402


class ShellTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])
        apply_theme(cls.app)

    def setUp(self) -> None:
        self.window = MainWindow()
        self.window.show()
        self.addCleanup(self.window.close)

    def sidebar_button(self, text: str) -> QPushButton:
        buttons = self.window.sidebar.findChildren(QPushButton)
        return next(button for button in buttons if button.text() == text)

    def test_starts_on_dashboard(self) -> None:
        self.assertTrue(self.sidebar_button("Dashboard").isChecked())
        self.assertIsInstance(self.window.pages.currentWidget(), StatePanel)

    def test_sidebar_opens_existing_pages(self) -> None:
        for name, page_type in (("Warehouse", WarehousePage), ("Settings", SettingsPage)):
            with self.subTest(page=name):
                self.sidebar_button(name).click()
                self.assertIsInstance(self.window.pages.currentWidget(), page_type)
                self.assertTrue(self.sidebar_button(name).isChecked())

    def test_dashboard_action_opens_warehouse(self) -> None:
        panel = self.window.pages.currentWidget()
        panel.findChild(QPushButton).click()
        self.assertIsInstance(self.window.pages.currentWidget(), WarehousePage)
        self.assertTrue(self.sidebar_button("Warehouse").isChecked())

    def test_warehouse_still_shows_positions_and_products(self) -> None:
        page = self.window.findChild(WarehousePage)
        # The page loads its data in the background.
        self.assertTrue(wait_until(lambda: page.warehouse_view.locations))
        locations = page.warehouse_view.locations
        self.assertEqual(len(locations), 12 * 18)
        self.assertTrue(any(location.placement for location in locations.values()))

    def test_window_shrinks_to_its_minimum_size(self) -> None:
        self.window.resize(1024, 640)
        self.app.processEvents()
        self.assertEqual((self.window.width(), self.window.height()), (1024, 640))


if __name__ == "__main__":
    unittest.main()
