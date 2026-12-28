import sys

from PySide6.QtCore import QThreadPool
from PySide6.QtWidgets import QApplication

from .MainWindow import MainWindow
from .Theme.ThemeManager import apply_theme


def main() -> int:
    """Start the application and return its exit code."""
    app = QApplication(sys.argv)
    app.setApplicationName("Warehouse Optimizer")
    apply_theme(app)

    window = MainWindow()
    window.show()
    exit_code = app.exec()
    # Let background loading finish before Qt and Python shut down.
    QThreadPool.globalInstance().waitForDone()
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
