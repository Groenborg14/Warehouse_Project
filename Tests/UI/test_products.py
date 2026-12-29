"""Checks for product validation, CSV import and the products page.

Run from the project folder: python -m unittest discover -s Tests/UI -v
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "Src"))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QLabel,
    QLineEdit,
    QPushButton,
    QWidget,
)
from waiting import wait_until  # noqa: E402

from WarehouseProject.Application.Components.ProductTableModel import (  # noqa: E402
    PICKS_COLUMN,
    WEIGHT_COLUMN,
)
from WarehouseProject.Application.MainWindow import MainWindow  # noqa: E402
from WarehouseProject.Application.ProductsPage.ImportDialog import ImportDialog  # noqa: E402
from WarehouseProject.Application.ProductsPage.ProductsPage import ProductsPage  # noqa: E402
from WarehouseProject.Application.Services.Mock.SampleServices import (  # noqa: E402
    SampleProductService,
)
from WarehouseProject.Application.Services.Models import Product  # noqa: E402
from WarehouseProject.Application.Services.ProductImport import (  # noqa: E402
    ImportPreview,
    read_product_file,
)
from WarehouseProject.Application.Services.ProductValidation import parse_product  # noqa: E402
from WarehouseProject.Application.Services.WarehouseService import (  # noqa: E402
    CsvWarehouseService,
    WarehouseDataError,
)
from WarehouseProject.Application.Theme.ThemeManager import apply_theme  # noqa: E402

HEADER = "ware_id,weight_kg,picks_per_month,length_cm,width_cm,height_cm"


class ValidationTest(unittest.TestCase):
    def errors(self, **texts: str) -> dict[str, str]:
        return parse_product({"ware_id": "P1", "weight_kg": "1"} | texts)[1]

    def test_accepts_comma_and_point(self) -> None:
        texts = {"ware_id": " P1 ", "weight_kg": "12,5", "picks_per_month": "3", "length_cm": ".5"}
        product, errors = parse_product(texts)
        self.assertEqual(errors, {})
        self.assertEqual(product, Product("P1", 12.5, 3, length_cm=0.5))

    def test_required_fields(self) -> None:
        errors = parse_product({"weight_kg": "  "})[1]
        self.assertEqual(set(errors), {"ware_id", "weight_kg"})

    def test_rejects_bad_numbers(self) -> None:
        for name, text in (
            ("weight_kg", "-1"),
            ("weight_kg", "-0,5"),
            ("weight_kg", "abc"),
            ("weight_kg", "nan"),
            ("weight_kg", "1.234,5"),
            ("weight_kg", "9999999999"),
            ("picks_per_month", "1.5"),
            ("picks_per_month", "1.000"),
            ("picks_per_month", "-3"),
            ("picks_per_month", "2,5"),
        ):
            with self.subTest(name=name, text=text):
                self.assertEqual(list(self.errors(**{name: text})), [name])

    def test_accepts_whole_numbers_written_with_zero_decimals(self) -> None:
        for text in ("0", "12", "12.0", "7,00"):
            with self.subTest(text=text):
                self.assertEqual(self.errors(picks_per_month=text), {})


class ImportFileTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "import.csv"
        self.existing = {"P1": Product("P1", 1.0, 5, 20.0, 30.0, 40.0)}

    def read(self, content: str | bytes) -> ImportPreview:
        data = content if isinstance(content, bytes) else content.encode("utf-8")
        self.path.write_bytes(data)
        return read_product_file(self.path, self.existing)

    def test_new_updated_unchanged_and_invalid(self) -> None:
        preview = self.read(
            f"{HEADER}\nP1,2,5,20,30,40\nP2,1.5,,,,\n\nP3,heavy,-1,,,\nP4,1\n,1,1,,,\n"
        )
        self.assertEqual([p.ware_id for p in preview.new], ["P2"])
        self.assertEqual([p.weight_kg for p in preview.updated], [2.0])
        # The blank line is row 4, as a spreadsheet would show it.
        self.assertEqual([row.row_number for row in preview.invalid], [5, 6, 7])
        self.assertIn("Weight (kg)", preview.invalid[0].reason)
        self.assertIn("Cannot be negative", preview.invalid[0].reason)
        self.assertIn("2 values", preview.invalid[1].reason)
        self.assertIn("Product ID: Required", preview.invalid[2].reason)

    def test_semicolons_decimal_commas_and_byte_order_mark(self) -> None:
        content = "ware_id;weight_kg;picks_per_month\r\nÆ1;2,5;7\r\n"
        preview = self.read(content.encode("utf-8-sig"))
        self.assertEqual(preview.new, (Product("Æ1", 2.5, 7),))

    def test_blank_and_missing_optional_values_are_kept(self) -> None:
        for content in (f"{HEADER}\nP1,2,,,,\n", "ware_id,weight_kg\nP1,2\n"):
            with self.subTest(content=content):
                product = self.read(content).updated[0]
                self.assertEqual(product.weight_kg, 2.0)
                self.assertEqual((product.picks_per_month, product.length_cm), (5, 20.0))

    def test_identical_product_is_unchanged(self) -> None:
        preview = self.read(f"{HEADER}\nP1,1,5,20,30,40\n")
        self.assertEqual((preview.unchanged_count, preview.to_store), (1, ()))

    def test_repeated_id_is_invalid(self) -> None:
        preview = self.read(f"{HEADER}\nP2,1,1,,,\nP2,9,9,,,\n")
        self.assertEqual([p.weight_kg for p in preview.new], [1.0])
        self.assertEqual(preview.invalid[0].reason, "Product P2 is already in row 2")

    def test_unused_columns_are_reported(self) -> None:
        preview = self.read("ware_id,weight_kg,colour\nP2,1,red\n")
        self.assertEqual(preview.ignored_columns, ("colour",))

    def test_sales_are_never_used_as_picks(self) -> None:
        preview = self.read("ware_id,weight_kg,sales_per_month\nP1,2,900\nP2,1,800\n")
        self.assertEqual(preview.ignored_columns, ("sales_per_month",))
        self.assertEqual(preview.updated[0].picks_per_month, 5)
        self.assertIsNone(preview.new[0].picks_per_month)

    def test_unusable_files_give_clear_errors(self) -> None:
        cases: dict[str, str | bytes] = {
            "is empty": "",
            "has no product rows": f"{HEADER}\n",
            "missing these columns: weight_kg": "ware_id,name\nP2,x\n",
            "has the column weight_kg twice": f"{HEADER},weight_kg\nP2,1,1,,,,1\n",
            "is not a CSV file": b"PK\x03\x04\x00\x00binary",
            "must contain the column names": f"\n{HEADER}\nP2,1,1,,,\n",
            "save it as CSV UTF-8": "ware_id;weight_kg\nÆ;1\n".encode("cp1252"),
        }
        for message, content in cases.items():
            with self.subTest(message=message):
                with self.assertRaisesRegex(WarehouseDataError, message):
                    self.read(content)

    def test_missing_file(self) -> None:
        with self.assertRaisesRegex(WarehouseDataError, "was not found"):
            read_product_file(self.path, {})


class FakeProductService:
    def __init__(self) -> None:
        self.products = {
            "P1": Product("P1", 1.0, 5),
            "P2": Product("P2", 20.0),
            "P3": Product("P3", 3.0, 0),
        }
        self.error: Exception | None = None

    def load_products(self) -> list[Product]:
        if self.error:
            raise self.error
        return list(self.products.values())

    def save_product(self, product: Product) -> None:
        self.import_products([product])

    def import_products(self, products: list[Product]) -> None:
        if self.error:
            raise self.error
        self.products.update({p.ware_id: p for p in products})


class QtTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])
        apply_theme(cls.app)

    def setUp(self) -> None:
        # Stands in for the question about unsaved changes.
        self.questions = 0
        self.may_discard = True

    def answer(self, _parent: QWidget) -> bool:
        self.questions += 1
        return self.may_discard

    def wait(self, condition) -> None:
        self.assertTrue(wait_until(condition), "Timed out")

    def fill(self, page: ProductsPage, **texts: str) -> None:
        for name, text in texts.items():
            field = page.form.editors[name].input
            field.selectAll()
            QTest.keyClicks(field, text) if text else field.clear()

    def open_product(self, page: ProductsPage, ware_id: str) -> None:
        table = page.table
        source = table.model.index(table.model.row_of(ware_id), 0)
        index = table.proxy.mapFromSource(source)
        table.table.scrollTo(index)
        point = table.table.visualRect(index).center()
        QTest.mouseClick(table.table.viewport(), Qt.MouseButton.LeftButton, pos=point)
        self.app.processEvents()


class ProductsPageTest(QtTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.service = FakeProductService()
        self.page = ProductsPage(self.service, confirm_discard=self.answer)
        self.page.resize(1100, 700)
        self.page.show()
        self.addCleanup(self.page.close)
        self.wait(lambda: self.page.content.currentWidget() is self.page.splitter)
        self.form = self.page.form

    def is_editing(self) -> bool:
        return self.page.side_panel.currentWidget() is self.form

    def selected(self) -> str | None:
        rows = self.page.table.table.selectionModel().selectedRows()
        return rows[0].data() if rows else None

    def error(self, name: str) -> str:
        return self.form.editors[name].error_label.text()

    def save_and_wait(self) -> None:
        self.form.save_button.click()
        self.wait(self.form.isEnabled)

    # Table

    def test_missing_picks_are_not_shown_as_zero(self) -> None:
        model = self.page.table.model
        column = model.columns.index(PICKS_COLUMN)
        texts = [model.index(row, column).data() for row in range(3)]
        self.assertEqual(texts, ["5", "Not set", "0"])

    def test_numeric_sorting(self) -> None:
        table = self.page.table
        ascending, descending = Qt.SortOrder.AscendingOrder, Qt.SortOrder.DescendingOrder
        # P2 has no picks, so it comes last in both directions.
        for column, order, expected in (
            (WEIGHT_COLUMN, ascending, ["P1", "P3", "P2"]),
            (WEIGHT_COLUMN, descending, ["P2", "P3", "P1"]),
            (PICKS_COLUMN, ascending, ["P3", "P1", "P2"]),
            (PICKS_COLUMN, descending, ["P1", "P3", "P2"]),
        ):
            with self.subTest(column=column.title, order=order):
                table.table.sortByColumn(table.model.columns.index(column), order)
                shown = [table.proxy.index(row, 0).data() for row in range(3)]
                self.assertEqual(shown, expected)

    def test_search_without_results(self) -> None:
        self.page.search.setText("zzz")
        self.assertIs(self.page.table_area.currentWidget(), self.page.no_results)
        self.page.no_results.findChild(QPushButton).click()
        self.assertIs(self.page.table_area.currentWidget(), self.page.table)
        self.assertEqual(self.page.table.count_label.text(), "3 products")

    def test_load_error_and_retry(self) -> None:
        self.service.error = WarehouseDataError("Offline")
        self.page.reload()
        self.wait(lambda: self.page.state_panel.property("state") == "error")
        self.assertFalse(self.page.add_button.isEnabled())
        self.service.error = None
        self.page.state_panel.findChild(QPushButton).click()
        self.wait(lambda: self.page.content.currentWidget() is self.page.splitter)

    # Adding and editing

    def test_edit_product(self) -> None:
        self.open_product(self.page, "P1")
        self.assertTrue(self.form.editors["ware_id"].input.isReadOnly())
        self.fill(self.page, weight_kg="2,75", picks_per_month="")
        changed = []
        self.page.products_changed.connect(lambda: changed.append(True))
        self.save_and_wait()
        self.assertEqual(self.service.products["P1"], Product("P1", 2.75))
        self.assertEqual(changed, [True])
        self.assertFalse(self.form.is_dirty)
        self.assertTrue(self.page.table.table.hasFocus())
        self.assertIn("until you close the application", self.page.status.text())

    def test_add_product(self) -> None:
        self.page.search.setText("P1")
        self.page.add_button.click()
        self.fill(self.page, ware_id="N1", weight_kg="1", picks_per_month="2")
        self.save_and_wait()
        self.assertEqual(self.service.products["N1"], Product("N1", 1.0, 2))
        self.assertEqual(self.selected(), "N1")
        self.assertEqual(self.page.search.text(), "")

    def test_duplicate_id_is_rejected(self) -> None:
        self.page.add_button.click()
        self.fill(self.page, ware_id="P1", weight_kg="9", picks_per_month="9")
        self.form.save_button.click()
        self.assertEqual(self.error("ware_id"), "This product ID already exists")
        self.assertEqual(self.service.products["P1"].weight_kg, 1.0)

    def test_errors_are_shown_beside_the_fields(self) -> None:
        self.open_product(self.page, "P1")
        self.fill(self.page, weight_kg="-1", picks_per_month="1.5")
        self.form.save_button.click()
        self.assertEqual(self.error("weight_kg"), "Cannot be negative")
        self.assertIn("whole number", self.error("picks_per_month"))
        self.assertEqual(self.service.products["P1"].weight_kg, 1.0)
        self.fill(self.page, weight_kg="1")
        self.assertEqual(self.error("weight_kg"), "")

    def test_failed_save_keeps_the_edits(self) -> None:
        self.open_product(self.page, "P1")
        self.fill(self.page, weight_kg="4")
        self.service.error = WarehouseDataError("Disk full.")
        self.save_and_wait()
        self.assertEqual(self.page.status.text(), "Not saved. Disk full.")
        self.assertTrue(self.form.is_dirty)

    # Unsaved changes

    def test_keep_editing_restores_the_selection(self) -> None:
        self.open_product(self.page, "P1")
        self.fill(self.page, weight_kg="7")
        self.may_discard = False
        self.open_product(self.page, "P2")
        self.assertEqual(self.questions, 1)
        self.assertEqual(self.selected(), "P1")
        self.assertEqual(self.form.editors["weight_kg"].input.text(), "7")
        self.form.cancel_button.click()
        self.page.add_button.click()
        self.assertEqual(self.questions, 3)
        self.assertTrue(self.form.is_dirty)

    def test_discarding_opens_the_other_product(self) -> None:
        self.open_product(self.page, "P1")
        self.fill(self.page, weight_kg="7")
        self.open_product(self.page, "P2")
        self.assertEqual(self.questions, 1)
        self.assertEqual(self.form.title.text(), "Edit P2")

    def test_no_question_without_changes(self) -> None:
        self.open_product(self.page, "P1")
        self.open_product(self.page, "P2")
        self.form.cancel_button.click()
        self.assertEqual(self.questions, 0)
        self.assertFalse(self.is_editing())
        self.assertIsNone(self.selected())

    # Import

    def open_import(self, content: str) -> ImportDialog:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "import.csv"
        path.write_text(content, encoding="utf-8")
        dialog = self.page.import_file(path)
        self.wait(lambda: dialog.state_panel.property("state") != "loading"
                  or dialog.content.currentWidget() is dialog.preview_panel)
        return dialog

    def test_import_applies_only_after_confirming(self) -> None:
        dialog = self.open_import(f"{HEADER}\nP1,8,,,,\nN1,1,1,,,\nN2,x,1,,,\n")
        self.assertEqual(dialog.summary.text(), "1 new, 1 updated, 0 unchanged, 1 invalid")
        self.assertIn("keep their current value", dialog.notes.text())
        self.assertEqual(dialog.invalid_table.item(0, 0).text(), "4")
        self.assertEqual(dialog.import_button.text(), "Import 2 products, skip 1")
        self.assertNotIn("N1", self.service.products)

        dialog.import_button.click()
        self.wait(lambda: "imported" in self.page.status.text())
        self.assertEqual(set(self.service.products), {"P1", "P2", "P3", "N1"})
        self.assertEqual(self.service.products["P1"].picks_per_month, 5)

    def test_cancelled_import_changes_nothing(self) -> None:
        before = dict(self.service.products)
        dialog = self.open_import(f"{HEADER}\nP1,8,,,,\n")
        dialog.cancel_button.click()
        self.app.processEvents()
        self.assertEqual(self.service.products, before)
        self.assertEqual(self.page.status.text(), "")

    def test_import_preview_explains_that_sales_are_ignored(self) -> None:
        dialog = self.open_import("ware_id,weight_kg,sales_per_month\nP1,8,900\nN1,1,800\n")
        self.assertIn("not used: sales_per_month", dialog.notes.text())
        self.assertIn("Sales are not used as picks", dialog.notes.text())
        dialog.import_button.click()
        self.wait(lambda: "imported" in self.page.status.text())
        self.assertEqual(self.service.products["P1"], Product("P1", 8.0, 5))
        self.assertEqual(self.service.products["N1"], Product("N1", 1.0))

    def test_unusable_file_cannot_be_imported(self) -> None:
        dialog = self.open_import("")
        self.assertEqual(dialog.state_panel.property("state"), "error")
        self.assertFalse(dialog.import_button.isEnabled())
        dialog.reject()


class SharedProductsTest(QtTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.window = MainWindow()
        self.products = self.window._products_page
        self.warehouse = self.window._warehouse_page
        self.products._confirm_discard = self.answer
        self.window.show()
        self.addCleanup(self.close_window)
        self.wait(lambda: self.warehouse.warehouse_view.locations)
        self.wait(self.products.add_button.isEnabled)

    def close_window(self) -> None:
        self.may_discard = True
        self.window.close()

    def test_edit_reaches_the_warehouse_and_keeps_zoom_and_selection(self) -> None:
        self.window.show_page("warehouse")
        self.app.processEvents()
        view = self.warehouse.warehouse_view
        self.warehouse._select_location("D7", center=True)
        for _ in range(4):
            view.zoom_in()
        view.horizontalScrollBar().setValue(view.horizontalScrollBar().value() + 30)
        ware_id = view.locations["D7"].placement.ware_id
        before = (view.zoom, view.horizontalScrollBar().value(), view.verticalScrollBar().value())

        self.window.show_page("products")
        self.app.processEvents()
        self.open_product(self.products, ware_id)
        self.fill(self.products, weight_kg="3,25", picks_per_month="44")
        self.products.form.save_button.click()
        self.wait(lambda: self.warehouse.details.value("Weight") == "3.25 kg")
        self.assertEqual(self.warehouse.details.value("Picks"), "44 per month")
        self.assertEqual(view.selected_id, "D7")
        after = (view.zoom, view.horizontalScrollBar().value(), view.verticalScrollBar().value())
        self.assertEqual(after, before)

    def test_sample_products_have_no_picks_and_the_page_says_so(self) -> None:
        self.assertTrue(all(p.picks_per_month is None for p in self.products._products.values()))
        self.assertIn("no pick data", self.products.notice.text())

    def test_no_sales_text_is_shown(self) -> None:
        self.products._open_product("INT125")
        self.warehouse._select_location("D7")
        texts = [label.text() for label in self.window.findChildren(QLabel)]
        for field in self.window.findChildren(QLineEdit):
            texts += [field.placeholderText(), field.accessibleName(), field.toolTip()]
        for table in (self.products.table, self.warehouse.ware_list_viewer):
            texts += [column.title for column in table.model.columns]
        self.assertGreater(len(texts), 30)
        self.assertEqual([text for text in texts if "sales" in text.lower()], [])

    def test_page_change_and_close_ask_about_unsaved_changes(self) -> None:
        self.window.show_page("products")
        self.app.processEvents()
        self.products.add_button.click()
        self.fill(self.products, ware_id="N1")
        self.may_discard = False
        warehouse_button = self.window.sidebar._buttons["warehouse"]

        warehouse_button.click()
        self.assertIs(self.window.pages.currentWidget(), self.products)
        self.assertFalse(warehouse_button.isChecked())
        self.assertFalse(self.window.close())
        self.assertTrue(self.window.isVisible())

        self.may_discard = True
        warehouse_button.click()
        self.assertIs(self.window.pages.currentWidget(), self.warehouse)
        self.assertEqual(self.questions, 3)
        self.assertTrue(self.window.close())

    def test_sample_changes_are_not_written_to_the_file(self) -> None:
        service = SampleProductService()
        before = CsvWarehouseService().load_products()
        service.save_product(Product("N1", 1.0, 1))
        self.assertEqual(len(service.load_products()), 101)
        self.assertEqual(CsvWarehouseService().load_products(), before)


if __name__ == "__main__":
    unittest.main()
