import logging
from functools import partial

from PySide6.QtCore import QObject, QThreadPool, Signal, Slot

from .Models import WarehouseData
from .WarehouseService import WarehouseDataError, WarehouseService, load_warehouse_data

logger = logging.getLogger(__name__)


class _WorkerSignals(QObject):
    """Carries results to the UI thread. The worker keeps it alive while it runs."""

    succeeded = Signal(int, object)
    failed = Signal(int, str)


class WarehouseLoader(QObject):
    """Loads warehouse data on a background thread.

    Signals arrive on the UI thread. Only the newest request is reported, and
    nothing is delivered once this object has been destroyed.
    """

    loaded = Signal(object)
    failed = Signal(str)

    def __init__(self, service: WarehouseService, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._service = service
        self._request_id = 0
        self._worker_signals = _WorkerSignals()
        self._worker_signals.succeeded.connect(self._on_succeeded)
        self._worker_signals.failed.connect(self._on_failed)

    def load(self) -> None:
        self._request_id += 1
        work = partial(_run, self._service, self._request_id, self._worker_signals)
        QThreadPool.globalInstance().start(work)

    @Slot(int, object)
    def _on_succeeded(self, request_id: int, data: WarehouseData) -> None:
        if request_id == self._request_id:
            self.loaded.emit(data)

    @Slot(int, str)
    def _on_failed(self, request_id: int, message: str) -> None:
        if request_id == self._request_id:
            self.failed.emit(message)


def _run(service: WarehouseService, request_id: int, signals: _WorkerSignals) -> None:
    """Runs on a worker thread, so it must not touch widgets."""
    try:
        data = load_warehouse_data(service)
    except WarehouseDataError as error:
        signals.failed.emit(request_id, str(error))
    except Exception:
        logger.exception("Unexpected error while loading warehouse data")
        signals.failed.emit(request_id, "An unexpected error occurred while reading the data.")
    else:
        signals.succeeded.emit(request_id, data)
