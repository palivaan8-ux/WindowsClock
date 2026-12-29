"""Fluent-inspired dark / light themes for the Clock application."""
from __future__ import annotations

import os
import sys
from string import Template

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPalette

MODE_LABELS = {"system": "Use system setting", "light": "Light", "dark": "Dark"}
MODE_ORDER = ["system", "light", "dark"]

DARK: dict[str, object] = {
    "sidebar": "#1f221a",
    "main": "#252a23",
    "card": "#32332e",
    "card_hover": "#3a3b35",
    "card_pressed": "#2c2d29",
    "control": "#3e3f3a",
    "control_hover": "#4a4b45",
    "control_pressed": "#343531",
    "subtle_hover": "#3a3c36",
    "subtle_pressed": "#30322d",
    "input_bg": "#2d2e29",
    "input_border": "#5b5d56",
    "flyout": "#2c2d2a",
    "flyout_border": "#44453f",
    "text": "#f2f2f0",
    "text_strong": "#ffffff",
    "secondary": "#b9bbb6",
    "tertiary": "#969992",
    "disabled": "#7c7e78",
    "accent": "#f46762",
    "accent_hover": "#ff827c",
    "accent_pressed": "#de5550",
    "accent_text": "#ff8b85",
    "on_accent": "#1b1c18",
    "accent_soft": "#4a302d",
    "error": "#ff9b95",
    "success": "#8ed69b",
    "good": "#8ed69b",
    "ring_track": "#3e3f3a",
    "timer_text": "#d0d1cf",
    "timer_active": "#f4f4f2",
    "reset_bg": "#3b3d37",
    "reset_hover": "#4a4c45",
    "reset_icon": "#a8aba4",
    "reset_disabled": "#6b6d67",
    "toggle_off_border": "#8c8e89",
    "toggle_off_knob": "#c5c7c1",
    "toggle_on": "#f46762",
    "toggle_on_knob": "#1b1c18",
    "chip_bg": "#54564f",
    "chip_text": "#e8e9e5",
    "chip_off_bg": "#3d3f39",
    "nav_selected": "#2d2f28",
    "nav_hover": "#282b24",
    "nav_accent": "#f46762",
    "fab_bg": "#2b2f29",
    "fab_border": "#3a3d37",
    "fab_hover": "#3b3f38",
    "break_accent": "#79c0d4",
    "expanded_bg": "#1c211a",
    "expanded_track": "#2a3027",
    "expanded_text": "#d0d1cf",
    "expanded_pressed": "#161a15",
    "expanded_reset_bg": "#262b24",
    "expanded_reset_icon": "#9ea19b",
    "map_ocean": "#2a2f29",
    "map_land": "#8b9188",
    "map_night": "#0d120e",
    "map_night_alpha": 108,
    "map_pin": "#ffffff",
    "map_pin_inner": "#252a23",
    "menu_bg": "#2c2d2a",
    "menu_selected": "#3f413b",
    "menu_border": "#454740",
    "scroll_handle": "#5a5d55",
    "scroll_handle_hover": "#7a7d75",
    "date_text": "#c9cbc5",
    "toast_bg": "#3a3c36",
}

LIGHT: dict[str, object] = {
    "sidebar": "#f1f1ee",
    "main": "#f8f8f6",
    "card": "#ffffff",
    "card_hover": "#f4f4f1",
    "card_pressed": "#ecece8",
    "control": "#efefeb",
    "control_hover": "#e4e4df",
    "control_pressed": "#d8d8d2",
    "subtle_hover": "#e8e8e3",
    "subtle_pressed": "#ddddd7",
    "input_bg": "#ffffff",
    "input_border": "#c9cac4",
    "flyout": "#fbfbf9",
    "flyout_border": "#d9dad4",
    "text": "#1b1d19",
    "text_strong": "#10120e",
    "secondary": "#585c55",
    "tertiary": "#6d7169",
    "disabled": "#9a9d96",
    "accent": "#d8524d",
    "accent_hover": "#e46560",
    "accent_pressed": "#c0443f",
    "accent_text": "#c23e3a",
    "on_accent": "#ffffff",
    "accent_soft": "#f9e6e4",
    "error": "#b3261e",
    "success": "#1c7c3a",
    "good": "#1c7c3a",
    "ring_track": "#e1e3dc",
    "timer_text": "#2b2e28",
    "timer_active": "#11130f",
    "reset_bg": "#eaeae5",
    "reset_hover": "#deded8",
    "reset_icon": "#565a53",
    "reset_disabled": "#b4b6b0",
    "toggle_off_border": "#8a8d86",
    "toggle_off_knob": "#6f736c",
    "toggle_on": "#d8524d",
    "toggle_on_knob": "#ffffff",
    "chip_bg": "#e2e3dd",
    "chip_text": "#4f534c",
    "chip_off_bg": "#ecece7",
    "nav_selected": "#e3e3de",
    "nav_hover": "#e9e9e4",
    "nav_accent": "#d8524d",
    "fab_bg": "#ffffff",
    "fab_border": "#dcddd7",
    "fab_hover": "#efefea",
    "break_accent": "#23839c",
    "expanded_bg": "#f0f1ed",
    "expanded_track": "#dedfd9",
    "expanded_text": "#2a2d27",
    "expanded_pressed": "#e7e7e2",
    "expanded_reset_bg": "#e4e4de",
    "expanded_reset_icon": "#565a53",
    "map_ocean": "#edf3f0",
    "map_land": "#b3c5be",
    "map_night": "#7d9bb5",
    "map_night_alpha": 76,
    "map_pin": "#1d211b",
    "map_pin_inner": "#ffffff",
    "menu_bg": "#fbfbf9",
    "menu_selected": "#ecece8",
    "menu_border": "#d6d7d1",
    "scroll_handle": "#c4c6c0",
    "scroll_handle_hover": "#a8aba4",
    "date_text": "#434740",
    "toast_bg": "#33352f",
}

TOKENS = {"dark": DARK, "light": LIGHT}

_QSS = Template(
    """
* { font-family: "Segoe UI Variable Text", "Segoe UI", "Arial"; outline: none; }
QWidget { color: $text; font-size: 14px; }
QMainWindow, QWidget#Root { background-color: $main; }
QLabel { background: transparent; color: $text; font-size: 14px; }
QLabel[role="h1"] { font-size: 40px; font-weight: 600; color: $text_strong; }
QLabel[role="h2"] { font-size: 20px; font-weight: 600; color: $text; }
QLabel[role="section"] { font-size: 14px; font-weight: 600; color: $text; }
QLabel[role="cardTitle"] { font-size: 16px; font-weight: 600; color: $text; }
QLabel[role="rowTitle"] { font-size: 15px; color: $text; }
QLabel[role="rowSubtitle"] { font-size: 13px; color: $secondary; }
QLabel[role="bigNumber"] { font-size: 26px; font-weight: 600; color: $text; }
QLabel[role="mediumNumber"] { font-size: 22px; font-weight: 600; color: $text; }
QLabel[role="alertTitle"] { font-size: 24px; font-weight: 600; color: $text_strong; }
QLabel[role="alertTime"] { font-size: 46px; font-weight: 300; color: $text_strong; }
QLabel[role="compareTime"] { font-size: 28px; font-weight: 600; color: $text_strong; }
QLabel[role="ringTime"] { font-size: 38px; font-weight: 600; color: $text_strong; }
QLabel[role="ringSub"] { font-size: 13px; color: $secondary; }
QLabel[role="captionTitle"] { font-size: 13px; color: $secondary; }
QLabel[role="statValue"] { font-size: 28px; font-weight: 600; color: $text_strong; }
QLabel[role="secondary"] { font-size: 13px; color: $secondary; }
QLabel[role="caption"] { font-size: 12px; color: $secondary; }
QLabel[role="error"] { font-size: 13px; color: $error; }
QLabel[role="success"] { font-size: 13px; color: $success; }
QLabel[role="accent"] { font-size: 13px; color: $accent_text; }
QLabel[role="body"] { font-size: 14px; color: $text; }
QFrame[role="card"] { background-color: $card; border-radius: 8px; border: none; }
QFrame[role="panel"] { background-color: $card; border-radius: 8px; border: none; }
QFrame[role="settingRow"] { background-color: $card; border-radius: 4px; border: none; }
QFrame[role="settingRow"]:hover { background-color: $card_hover; }
QFrame[role="flyout"] { background-color: $flyout; border: 1px solid $flyout_border; border-radius: 8px; }
QFrame[role="innerCard"] { background-color: $main; border-radius: 6px; border: none; }
QFrame[role="expandPanel"] { background-color: $card; border-radius: 4px; border: none; }
QLineEdit {
    background-color: $input_bg; color: $text; border: 1px solid transparent;
    border-bottom: 1px solid $input_border; border-radius: 4px;
    padding: 6px 10px; font-size: 14px; min-height: 20px;
    selection-background-color: $accent; selection-color: $on_accent;
}
QLineEdit:hover { background-color: $control; border-bottom: 1px solid $tertiary; }
QLineEdit:focus { background-color: $input_bg; border: 1px solid transparent; border-bottom: 2px solid $accent; padding-bottom: 5px; }
QLineEdit:disabled { color: $disabled; }
QLineEdit[role="numberEdit"], QLineEdit[role="numberEdit"]:hover, QLineEdit[role="numberEdit"]:focus {
    background: transparent; border: none; padding: 0; color: $text; font-size: 36px; font-weight: 400;
}
QListWidget { background-color: $flyout; color: $text; border: 1px solid $menu_border; border-radius: 4px; outline: none; font-size: 14px; }
QListWidget::item { padding: 7px 10px; border-radius: 3px; color: $text; }
QListWidget::item:hover { background-color: $menu_selected; }
QListWidget::item:selected { background-color: $menu_selected; color: $text_strong; }
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget > QWidget { background: transparent; }
QAbstractScrollArea { background: transparent; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px 1px 2px 1px; }
QScrollBar::handle:vertical { background: $scroll_handle; min-height: 28px; border-radius: 4px; }
QScrollBar::handle:vertical:hover { background: $scroll_handle_hover; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; background: none; border: none; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QScrollBar:horizontal { height: 0px; background: transparent; }
QMenu { background-color: $menu_bg; color: $text; border: 1px solid $menu_border; border-radius: 6px; padding: 4px; font-size: 14px; }
QMenu::item { padding: 7px 26px 7px 12px; border-radius: 4px; background: transparent; }
QMenu::item:selected { background-color: $menu_selected; color: $text_strong; }
QMenu::item:disabled { color: $disabled; }
QMenu::separator { height: 1px; background: $menu_border; margin: 4px 8px; }
QToolTip { background-color: $menu_bg; color: $text; border: 1px solid $menu_border; padding: 4px 8px; font-size: 12px; }
"""
)


def _windows_system_scheme() -> str | None:
    if sys.platform != "win32":
        return None
    try:
        import winreg  # type: ignore[import-not-found]

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        ) as key:
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
        return "light" if int(value) == 1 else "dark"
    except Exception:
        return None


def detect_system_scheme() -> str:
    """Return 'dark' or 'light' from Qt's style hints, then the registry."""
    app = QGuiApplication.instance()
    if app is not None:
        try:
            scheme = app.styleHints().colorScheme()
            if scheme == Qt.ColorScheme.Dark:
                return "dark"
            if scheme == Qt.ColorScheme.Light:
                return "light"
        except Exception:
            pass
    return _windows_system_scheme() or "dark"


class ThemeManager(QObject):
    """Holds the theme preference, resolves it and applies the global QSS."""

    changed = Signal(str)  # emits the resolved scheme: "dark" or "light"

    def __init__(self, storage=None, app=None) -> None:
        super().__init__()
        self._storage = storage
        self._app = app if app is not None else QGuiApplication.instance()
        self._preference = "system"
        if storage is not None:
            saved = storage.get("theme")
            if saved in MODE_ORDER:
                self._preference = saved
        self._system = detect_system_scheme()
        self.resolved = self._resolve()
        hints = self._app.styleHints() if self._app is not None else None
        if hints is not None:
            try:
                hints.colorSchemeChanged.connect(self._on_system_changed)
            except Exception:
                pass

    # ------------------------------------------------------------- properties
    @property
    def preference(self) -> str:
        return self._preference

    @property
    def is_dark(self) -> bool:
        return self.resolved == "dark"

    @property
    def tokens(self) -> dict:
        return TOKENS[self.resolved]

    def t(self, key: str):
        return self.tokens[key]

    def color(self, key: str, alpha: int | None = None) -> QColor:
        c = QColor(str(self.tokens[key]))
        if alpha is not None:
            c.setAlpha(alpha)
        return c

    def _resolve(self) -> str:
        if self._preference == "system":
            return self._system
        return self._preference

    # ---------------------------------------------------------------- changes
    def _on_system_changed(self, *_args) -> None:
        new = detect_system_scheme()
        if new != self._system:
            self._system = new
            if self._preference == "system" and new != self.resolved:
                self.resolved = new
                self.apply_stylesheet()
                self.changed.emit(self.resolved)

    def set_preference(self, preference: str, persist: bool = True) -> None:
        if preference not in MODE_ORDER:
            raise ValueError(f"Unknown theme preference: {preference}")
        self._preference = preference
        if preference == "system":
            self._system = detect_system_scheme()
        new_resolved = self._resolve()
        if persist and self._storage is not None:
            self._storage.set("theme", preference)
        changed = new_resolved != self.resolved
        self.resolved = new_resolved
        self.apply_stylesheet()
        if changed:
            self.changed.emit(self.resolved)
        elif self._app is not None:
            self._repaint_all()

    def toggle(self) -> None:
        self.set_preference("light" if self.is_dark else "dark")

    def _repaint_all(self) -> None:
        if self._app is None:
            return
        for widget in self._app.topLevelWidgets():
            widget.update()

    def qss(self) -> str:
        try:
            return _QSS.substitute(self.tokens)
        except (KeyError, ValueError) as exc:  # pragma: no cover - template error
            raise RuntimeError(f"Theme stylesheet error: {exc}") from exc

    def apply_stylesheet(self) -> None:
        app = self._app
        if app is None:
            return
        app.setStyleSheet(self.qss())
        pal = QPalette()
        pal.setColor(QPalette.ColorRole.Window, QColor(str(self.tokens["main"])))
        pal.setColor(QPalette.ColorRole.WindowText, QColor(str(self.tokens["text"])))
        pal.setColor(QPalette.ColorRole.Base, QColor(str(self.tokens["input_bg"])))
        pal.setColor(QPalette.ColorRole.AlternateBase, QColor(str(self.tokens["card"])))
        pal.setColor(QPalette.ColorRole.Text, QColor(str(self.tokens["text"])))
        pal.setColor(QPalette.ColorRole.Button, QColor(str(self.tokens["control"])))
        pal.setColor(QPalette.ColorRole.ButtonText, QColor(str(self.tokens["text"])))
        pal.setColor(QPalette.ColorRole.Highlight, QColor(str(self.tokens["accent"])))
        pal.setColor(QPalette.ColorRole.HighlightedText, QColor(str(self.tokens["on_accent"])))
        pal.setColor(QPalette.ColorRole.ToolTipBase, QColor(str(self.tokens["menu_bg"])))
        pal.setColor(QPalette.ColorRole.ToolTipText, QColor(str(self.tokens["text"])))
        pal.setColor(QPalette.ColorRole.PlaceholderText, QColor(str(self.tokens["tertiary"])))
        app.setPalette(pal)
        self._repaint_all()


def app_font() -> QFont:
    font = QFont()
    font.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Arial"])
    font.setPixelSize(14)
    return font


def display_font(pixel_size: int, weight=QFont.Weight.Normal) -> QFont:
    font = QFont()
    font.setFamilies(["Segoe UI Variable Display", "Segoe UI", "Arial"])
    font.setPixelSize(pixel_size)
    font.setWeight(weight)
    return font


def motion_enabled() -> bool:
    return os.environ.get("WINDOWSCLOCK_REDUCE_MOTION", "") not in ("1", "true", "yes")
