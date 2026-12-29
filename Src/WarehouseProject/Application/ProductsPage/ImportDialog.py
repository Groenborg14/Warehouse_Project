from collections.abc import Mapping
from functools import partial
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..Components.Buttons import ButtonVariant, create_button
from ..Components.StatePanel import PanelState, StatePanel
from ..Services.BackgroundTask import BackgroundTask
from ..Services.Models import Product
from ..Services.ProductImport import SALES_COLUMN_NAME, ImportPreview, read_product_file
from ..Theme.Tokens import LIGHT_THEME


class ImportDialog(QDialog):
    """Shows what a CSV import would change. Emits the products once confirmed."""

    confirmed = Signal(object)

    def __init__(
        self, path: Path, existing: Mapping[str, Product], parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Import products")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setMinimumSize(480, 360)
        self.resize(640, 480)
        self._preview: ImportPreview | None = None

        self.state_panel = StatePanel("Reading file", path.name, PanelState.LOADING)
        self.summary = QLabel()
        self.summary.setObjectName("detailsTitle")
        self.summary.setWordWrap(True)
        self.notes = QLabel()
        self.notes.setObjectName("mutedText")
        self.notes.setWordWrap(True)
        self.invalid_title = QLabel()
        self.invalid_title.setObjectName("fieldError")
        self.invalid_title.setWordWrap(True)
        self.invalid_table = QTableWidget(0, 2)
        self.invalid_table.setAccessibleName("Rows that cannot be imported")
        self.invalid_table.setHorizontalHeaderLabels(["Row", "Problem"])
        header = self.invalid_table.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setHighlightSections(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        # Long problems wrap instead of being cut off.
        rows = self.invalid_table.verticalHeader()
        rows.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        rows.hide()
        self.invalid_table.setShowGrid(False)
        self.invalid_table.setTabKeyNavigation(False)
        self.invalid_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.invalid_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)

        self.preview_panel = QWidget()
        preview_layout = QVBoxLayout(self.preview_panel)
        preview_layout.setContentsMargins(0, 0, 0, 0)
        preview_layout.setSpacing(LIGHT_THEME.space_m)
        preview_layout.addWidget(self.summary)
        preview_layout.addWidget(self.notes)
        preview_layout.addWidget(self.invalid_title)
        preview_layout.addWidget(self.invalid_table, 1)
        preview_layout.addStretch()

        self.content = QStackedWidget()
        self.content.addWidget(self.state_panel)
        self.content.addWidget(self.preview_panel)

        self.import_button = create_button("Import", ButtonVariant.PRIMARY)
        self.import_button.setEnabled(False)
        self.import_button.clicked.connect(lambda: self._confirm())
        self.cancel_button = create_button("Cancel")
        self.cancel_button.clicked.connect(lambda: self.reject())
        buttons = QHBoxLayout()
        buttons.setSpacing(LIGHT_THEME.space_s)
        buttons.addStretch(1)
        buttons.addWidget(self.import_button)
        buttons.addWidget(self.cancel_button)

        layout = QVBoxLayout(self)
        margin = LIGHT_THEME.space_l
        layout.setContentsMargins(margin, margin, margin, margin)
        layout.setSpacing(LIGHT_THEME.space_m)
        layout.addWidget(self.content, 1)
        layout.addLayout(buttons)

        self._task = BackgroundTask(self)
        self._task.succeeded.connect(self._show_preview)
        self._task.failed.connect(self._show_error)
        self._task.start(partial(read_product_file, path, dict(existing)))

    def _show_error(self, message: str) -> None:
        self.state_panel.set_state("The file cannot be imported", message, PanelState.ERROR)
        self.cancel_button.setText("Close")

    def _show_preview(self, preview: ImportPreview) -> None:
        self._preview = preview
        store_count, invalid_count = len(preview.to_store), len(preview.invalid)
        self.summary.setText(
            f"{len(preview.new)} new, {len(preview.updated)} updated, "
            f"{preview.unchanged_count} unchanged, {invalid_count} invalid"
        )
        self.notes.setText(_notes_text(preview))

        self.invalid_title.setVisible(invalid_count > 0)
        self.invalid_table.setVisible(invalid_count > 0)
        self.invalid_title.setText(
            f"{_count(invalid_count, 'row')} cannot be imported and will be skipped:"
        )
        self.invalid_table.setRowCount(invalid_count)
        for index, row in enumerate(preview.invalid):
            self.invalid_table.setItem(index, 0, QTableWidgetItem(str(row.row_number)))
            self.invalid_table.setItem(index, 1, QTableWidgetItem(row.reason))

        text = f"Import {_count(store_count, 'product')}" if store_count else "Nothing to import"
        if store_count and invalid_count:
            text += f", skip {invalid_count}"
        self.import_button.setText(text)
        self.import_button.setEnabled(store_count > 0)
        self.content.setCurrentWidget(self.preview_panel)
        (self.import_button if store_count else self.cancel_button).setFocus()

    def _confirm(self) -> None:
        if self._preview is not None:
            self.confirmed.emit(self._preview.to_store)
        self.accept()


def _notes_text(preview: ImportPreview) -> str:
    notes = ["Nothing has been changed yet."]
    if preview.updated or preview.unchanged_count:
        notes.append(
            "Where picks, length, width or height is blank or missing in the file, "
            "existing products keep their current value."
        )
    if any(product.picks_per_month is None for product in preview.new):
        notes.append('New products without picks are shown as "Not set".')
    if preview.ignored_columns:
        notes.append(f"Columns that are not used: {', '.join(preview.ignored_columns)}.")
    if SALES_COLUMN_NAME in preview.ignored_columns:
        notes.append("Sales are not used as picks.")
    return "\n".join(notes)


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"
