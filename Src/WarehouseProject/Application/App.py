import sys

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
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
