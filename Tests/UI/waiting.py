"""Shared helper for tests that depend on background loading."""

import time
from collections.abc import Callable

from PySide6.QtTest import QTest


def wait_until(condition: Callable[[], object], timeout: float = 5.0) -> bool:
    """Run the event loop until the condition holds. Returns False on timeout."""
    deadline = time.monotonic() + timeout
    while not condition():
        if time.monotonic() > deadline:
            return False
        QTest.qWait(5)
    return True
