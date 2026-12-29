"""Checks for warehouse data loading and the warehouse page.

Run from the project folder: python -m unittest discover -s Tests/UI -v
"""

import os
import sys
import tempfile
import threading
import unittest
from collections.abc import Callable
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "Src"))

import shiboken6  # noqa: E402
from PySide6.QtCore import QPoint, QPointF, Qt, QThreadPool  # noqa: E402
from PySide6.QtGui import QWheelEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QPushButton  # noqa: E402
from waiting import wait_until  # noqa: E402

from WarehouseProject.Application.Services.Models import (  # noqa: E402
    Placement,
    Product,
    ShelfLocation,
)
from WarehouseProject.Application.Services.WarehouseService import (  # noqa: E402
    CsvWarehouseService,
    WarehouseDataError,
)
from WarehouseProject.Application.Theme.ThemeManager import apply_theme  # noqa: E402
from WarehouseProject.Application.Components.ProductTableModel import (  # noqa: E402
    PICKS_COLUMN,
    SHELF_COLUMN,
    WEIGHT_COLUMN,
)
from WarehouseProject.Application.WarehousePages.WarehousePage import WarehousePage  # noqa: E402
from WarehouseProject.Application.WarehousePages.WarehouseView import (  # noqa: E402
    MAX_ZOOM,
    MIN_ZOOM,
)


class FakeService:
    """Four shelves and three products, one of them not placed."""

    def __init__(self) -> None:
        self.error: Exception | None = None
        self.locations = [ShelfLocation(f"A{i}", "A", i, i * 65, 0, 60, 50) for i in (0, 1, 2, 10)]
        self.gate: threading.Event | None = None

    def load_products(self) -> list[Product]:
        if self.gate:
            self.gate.wait(5)
        if self.error:
            raise self.error
        return [
            Product("P1", 9.5, 1000, 10, 20, 30),
            Product("P2", 10.25, 200),
            Product("P3", 100.0, 30),
        ]

    def load_layout(self) -> list[ShelfLocation]:
        return self.locations

    def load_placements(self) -> list[Placement]:
        return [Placement("P1", "A10", 0.5), Placement("P2", "A2", 0.25)]


class CsvServiceTest(unittest.TestCase):
    def test_reads_sample_data(self) -> None:
        service = CsvWarehouseService()
        locations = service.load_layout()
        self.assertEqual(len(locations), 216)
        self.assertEqual((locations[0].location_id, locations[-1].location_id), ("A0", "L17"))
        self.assertEqual((locations[-1].x, locations[-1].y), (17 * 65, 11 * 80))
        self.assertEqual(len(service.load_products()), 100)
        self.assertEqual(len(service.load_placements()), 100)

    def test_missing_file_names_the_file(self) -> None:
        service = CsvWarehouseService(products_path=Path("does_not_exist.csv"))
        with self.assertRaisesRegex(WarehouseDataError, "does_not_exist.csv was not found"):
            service.load_products()

    def test_invalid_files_give_clear_errors(self) -> None:
        cases = {
            "": "not a valid CSV",
            "ware_id,name\nP1,x\n": "no column named weight_kg",
            "ware_id,weight_kg\nP1,heavy\n": "invalid value in the column weight_kg",
        }
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "products.csv"
            for content, message in cases.items():
                with self.subTest(message=message):
                    path.write_text(content, encoding="utf-8")
                    with self.assertRaisesRegex(WarehouseDataError, message):
                        CsvWarehouseService(products_path=path).load_products()

    def test_picks_and_dimensions_are_optional(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "products.csv"
            path.write_text("ware_id,weight_kg\nP1,2\n", encoding="utf-8")
            product = CsvWarehouseService(products_path=path).load_products()[0]
        self.assertIsNone(product.length_cm)
        self.assertIsNone(product.picks_per_month)


class WarehousePageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])
        apply_theme(cls.app)

    def setUp(self) -> None:
        self.service = FakeService()
        self.page = self.open_page()
        self.wait_until(lambda: self.page.content.currentWidget() is self.page.splitter)
        self.map = self.page.warehouse_view
        self.list = self.page.ware_list_viewer
        self.details = self.page.details

    def open_page(self) -> WarehousePage:
        page = WarehousePage(self.service)
        page.resize(1100, 700)
        page.show()
        self.addCleanup(lambda: shiboken6.isValid(page) and page.close())
        return page

    def wait_until(self, condition: Callable[[], bool]) -> None:
        self.assertTrue(wait_until(condition), "Timed out")

    def click_shelf(self, location_id: str) -> None:
        item = self.map.locations[location_id]
        point = self.map.mapFromScene(item.sceneBoundingRect().center())
        QTest.mouseClick(self.map.viewport(), Qt.MouseButton.LeftButton, pos=point)

    def click_product(self, ware_id: str) -> None:
        source = self.list.model.index(self.list.model.row_of(ware_id), 0)
        point = self.list.table.visualRect(self.list.proxy.mapFromSource(source)).center()
        QTest.mouseClick(self.list.table.viewport(), Qt.MouseButton.LeftButton, pos=point)

    def selected_product(self) -> str | None:
        rows = self.list.table.selectionModel().selectedRows()
        return rows[0].data() if rows else None

    def shown_products(self) -> list[str]:
        proxy = self.list.proxy
        return [proxy.index(row, 0).data() for row in range(proxy.rowCount())]

    # Selection

    def test_selecting_a_shelf_selects_its_product(self) -> None:
        self.click_shelf("A2")
        self.assertEqual(self.selected_product(), "P2")
        self.assertEqual(self.details.value("Shelf"), "A2")
        self.assertEqual(self.details.value("Weight"), "10.25 kg")
        self.assertEqual(self.details.value("Size"), "Not available")

    def test_selecting_a_product_selects_and_centres_its_shelf(self) -> None:
        for _ in range(8):
            self.map.zoom_in()
        self.click_product("P1")
        self.assertEqual(self.map.selected_id, "A10")
        self.assertEqual(self.details.value("Size"), "10 x 20 x 30 cm")
        self.assertEqual(self.details.value("Cost"), "0.500")
        position = self.map.mapFromScene(self.map.locations["A10"].sceneBoundingRect().center())
        self.assertTrue(self.map.viewport().rect().contains(position))

    def test_empty_shelf_and_unplaced_product(self) -> None:
        self.click_shelf("A0")
        self.assertIsNone(self.selected_product())
        self.assertEqual(self.details.value("Status"), "Empty")
        self.assertIsNone(self.details.value("Weight"))

        self.click_product("P3")
        self.assertIsNone(self.map.selected_id)
        self.assertEqual(self.details.value("Shelf"), "Not placed")

    def test_clicking_empty_space_clears_the_selection(self) -> None:
        self.click_shelf("A2")
        QTest.mouseClick(self.map.viewport(), Qt.MouseButton.LeftButton, pos=QPoint(3, 3))
        self.assertIsNone(self.map.selected_id)
        self.assertIsNone(self.selected_product())

    # Product list

    def test_columns_sort_by_value(self) -> None:
        table = self.list.table
        for column, expected in (
            (WEIGHT_COLUMN, ["P1", "P2", "P3"]),
            (PICKS_COLUMN, ["P3", "P2", "P1"]),
            (SHELF_COLUMN, ["P2", "P1", "P3"]),
        ):
            with self.subTest(column=column.title):
                table.sortByColumn(self.list.model.columns.index(column), Qt.SortOrder.AscendingOrder)
                self.assertEqual(self.shown_products(), expected)

    # Search

    def test_search_filters_products_and_marks_shelves(self) -> None:
        self.page.toolbar.search.setText(" p2 ")
        self.assertEqual(self.shown_products(), ["P2"])
        matches = [key for key, item in self.map.locations.items() if item.is_match]
        self.assertEqual(matches, ["A2"])

        self.page.toolbar.search.setText("a1")
        self.assertEqual(self.shown_products(), ["P1"])
        QTest.keyClick(self.page.toolbar.search, Qt.Key.Key_Return)
        self.assertEqual(self.map.selected_id, "A1")

        self.page.toolbar.search.clear()
        self.assertEqual(len(self.shown_products()), 3)
        self.assertFalse(any(item.is_match for item in self.map.locations.values()))

    def test_search_that_hides_the_selected_product_keeps_the_selection(self) -> None:
        self.click_product("P1")
        self.page.toolbar.search.setText("P2")
        self.assertIsNone(self.selected_product())
        self.assertEqual(self.map.selected_id, "A10")
        self.assertEqual(self.map.locations["A10"].opacity(), 1.0)
        self.page.toolbar.search.clear()
        self.assertEqual(self.selected_product(), "P1")

    def test_selected_product_is_scrolled_into_view_after_a_search(self) -> None:
        products = [Product(f"P{number:03d}", 1.0, 1) for number in range(200)]
        self.list.set_products(products, {})
        self.list.select_product("P190")
        self.page.toolbar.search.setText("P19")
        self.page.toolbar.search.clear()
        self.app.processEvents()
        index = self.list.table.selectionModel().selectedRows()[0]
        visible = self.list.table.viewport().rect()
        self.assertTrue(visible.contains(self.list.table.visualRect(index).center()))

    # Map

    def test_zoom_stays_within_limits(self) -> None:
        for _ in range(40):
            self.map.zoom_in()
        self.assertAlmostEqual(self.map.zoom, MAX_ZOOM)
        for _ in range(40):
            self.map.zoom_out()
        self.assertAlmostEqual(self.map.zoom, MIN_ZOOM)

    def test_wheel_zoom_keeps_the_point_under_the_cursor(self) -> None:
        # Qt centres a map that is smaller than the view, so use the full layout.
        self.map.set_layout(CsvWarehouseService().load_layout(), {})
        for _ in range(6):
            self.map.zoom_in()
        cursor = QPoint(120, 200)
        before, zoom = self.map.mapToScene(cursor), self.map.zoom
        event = QWheelEvent(
            QPointF(cursor),
            QPointF(self.map.viewport().mapToGlobal(cursor)),
            QPoint(),
            QPoint(0, 120),
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.NoScrollPhase,
            False,
        )
        QApplication.sendEvent(self.map.viewport(), event)
        after = self.map.mapToScene(cursor)
        self.assertGreater(self.map.zoom, zoom)
        self.assertLess((after - before).manhattanLength(), 2)

    def test_fit_shows_everything_and_user_zoom_survives_resizing(self) -> None:
        fitted = self.map.zoom
        self.page.resize(900, 600)
        self.app.processEvents()
        self.assertLess(self.map.zoom, fitted)

        self.map.zoom_in()
        chosen = self.map.zoom
        self.page.resize(1100, 700)
        self.app.processEvents()
        self.assertEqual(self.map.zoom, chosen)

        self.map.fit_to_window()
        self.assertAlmostEqual(self.map.zoom, fitted)
        visible = self.map.mapToScene(self.map.viewport().rect()).boundingRect()
        self.assertTrue(visible.contains(self.map.scene().itemsBoundingRect()))

    def test_dragging_pans_with_left_and_middle_button(self) -> None:
        for _ in range(8):
            self.map.zoom_in()
        viewport = self.map.viewport()
        # Below the single row of shelves, so the drag starts on empty space.
        bottom = self.map.mapFromScene(self.map.scene().itemsBoundingRect().bottomLeft()).y()
        start = QPoint(viewport.width() // 2, bottom + 5)
        for button in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton):
            with self.subTest(button=button):
                before = self.map.horizontalScrollBar().value()
                end = start - QPoint(60, 0)
                QTest.mousePress(viewport, button, pos=start)
                QTest.mouseMove(viewport, end)
                QTest.mouseRelease(viewport, button, pos=end)
                self.assertEqual(self.map.horizontalScrollBar().value(), before + 60)

    def test_keyboard_shortcuts(self) -> None:
        self.page.activateWindow()
        self.wait_until(self.page.isActiveWindow)
        fitted = self.map.zoom
        control = Qt.KeyboardModifier.ControlModifier
        QTest.keyClick(self.page, Qt.Key.Key_Plus, control)
        self.assertGreater(self.map.zoom, fitted)
        QTest.keyClick(self.page, Qt.Key.Key_Minus, control)
        self.assertAlmostEqual(self.map.zoom, fitted)
        QTest.keyClick(self.page, Qt.Key.Key_Plus, control)
        QTest.keyClick(self.page, Qt.Key.Key_0, control)
        self.assertAlmostEqual(self.map.zoom, fitted)
        QTest.keyClick(self.page, Qt.Key.Key_F, control)
        self.assertTrue(self.page.toolbar.search.hasFocus())

    # Loading

    def test_error_state_and_retry(self) -> None:
        self.service.error = WarehouseDataError("The file x.csv was not found.")
        self.page.toolbar.refresh_button.click()
        panel = self.page.state_panel
        self.wait_until(lambda: self.page.content.currentWidget() is panel)
        self.assertEqual(panel.property("state"), "error")
        self.assertFalse(self.page.toolbar.search.isEnabled())

        self.service.error = None
        panel.findChild(QPushButton).click()
        self.wait_until(lambda: self.page.content.currentWidget() is self.page.splitter)
        self.assertTrue(self.page.toolbar.search.isEnabled())

    def test_unexpected_error_is_shown_and_logged(self) -> None:
        self.service.error = RuntimeError("boom")
        with self.assertLogs("WarehouseProject", "ERROR"):
            self.page.reload()
            self.wait_until(lambda: self.page.content.currentWidget() is self.page.state_panel)

    def test_empty_layout_shows_empty_state(self) -> None:
        self.service.locations = []
        self.page.reload()
        self.wait_until(lambda: self.page.content.currentWidget() is self.page.state_panel)
        self.assertEqual(self.page.state_panel.property("state"), "empty")

    def test_refresh_keeps_selection_and_zoom(self) -> None:
        self.click_product("P1")
        self.map.zoom_in()
        zoom = self.map.zoom
        self.page.reload()
        self.wait_until(self.page.toolbar.refresh_button.isEnabled)
        self.assertEqual(self.map.selected_id, "A10")
        self.assertEqual(self.selected_product(), "P1")
        self.assertEqual(self.map.zoom, zoom)

    def test_page_destroyed_while_loading(self) -> None:
        self.service.gate = threading.Event()
        page = self.open_page()
        self.assertEqual(page.state_panel.property("state"), "loading")
        shiboken6.delete(page)
        self.service.gate.set()
        self.assertTrue(QThreadPool.globalInstance().waitForDone(5000))
        self.app.processEvents()


if __name__ == "__main__":
    unittest.main()
