import logging
from collections.abc import Callable
from functools import partial
from typing import Any

from PySide6.QtCore import QObject, QThreadPool, Signal, Slot

from .WarehouseService import WarehouseDataError

logger = logging.getLogger(__name__)


class _WorkerSignals(QObject):
    """Carries results to the UI thread. The worker keeps it alive while it runs."""

    succeeded = Signal(int, object)
    failed = Signal(int, str)


class BackgroundTask(QObject):
    """Runs a function on a worker thread and reports the outcome.

    Signals arrive on the UI thread. Only the newest call is reported, and
    nothing is delivered once this object has been destroyed. The function must
    not touch widgets. WarehouseDataError messages are passed on to the user.
    """

    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._call_id = 0
        self._worker_signals = _WorkerSignals()
        self._worker_signals.succeeded.connect(self._on_succeeded)
        self._worker_signals.failed.connect(self._on_failed)

    def start(self, function: Callable[[], Any]) -> None:
        self._call_id += 1
        QThreadPool.globalInstance().start(
            partial(_run, function, self._call_id, self._worker_signals)
        )

    @Slot(int, object)
    def _on_succeeded(self, call_id: int, result: object) -> None:
        if call_id == self._call_id:
            self.succeeded.emit(result)

    @Slot(int, str)
    def _on_failed(self, call_id: int, message: str) -> None:
        if call_id == self._call_id:
            self.failed.emit(message)


def _run(function: Callable[[], Any], call_id: int, signals: _WorkerSignals) -> None:
    try:
        result = function()
    except WarehouseDataError as error:
        signals.failed.emit(call_id, str(error))
    except Exception:
        logger.exception("Unexpected error in a background task")
        signals.failed.emit(call_id, "An unexpected error occurred.")
    else:
        signals.succeeded.emit(call_id, result)
