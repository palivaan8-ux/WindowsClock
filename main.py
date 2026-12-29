"""Clock for Windows - application entry point.

Run with:  .venv\\Scripts\\python.exe main.py
"""
from __future__ import annotations

import os
import sys

# Make sure the project root (this file's folder) is importable even when the
# app is launched from another working directory, e.g. via a shortcut.
ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def _set_windows_app_id() -> None:
    """Give the process its own taskbar identity so it groups separately."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("WindowsClock.Desktop.1")
    except Exception:
        pass


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    from services.paths import APP_NAME, APP_VERSION

    if "--version" in args:
        print(f"{APP_NAME} {APP_VERSION}")
        return 0

    _set_windows_app_id()

    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtWidgets import QApplication

    from ui.icons import app_icon
    from ui.main_window import MainWindow
    from ui.theme import ThemeManager, app_font

    # Crisp fractional scaling and per-monitor DPI awareness on Windows.
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)

    app = QApplication([sys.argv[0], *args])
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName("WindowsClock")
    app.setDesktopFileName("WindowsClock")
    app.setStyle("Fusion")
    app.setFont(app_font())
    app.setWindowIcon(app_icon())

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
