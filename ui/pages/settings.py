"""Settings page: focus periods, sounds, theme, history and about."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

from services.focus_service import FocusService
from services.paths import APP_VERSION
from ..overlays import ConfirmCard
from ..theme import MODE_LABELS, MODE_ORDER
from ..widgets import (
    FluentButton,
    FluentToggle,
    IconButton,
    SelectBox,
    Stepper,
    icon_label,
    label,
)

__all__ = ["SettingsPage", "SettingRow"]


class SettingRow(QFrame):
    def __init__(self, theme, icon_name: str, title: str, subtitle: str, trailing: list[QWidget] | None = None, parent=None) -> None:
        super().__init__(parent)
        self.theme = theme
        self.setProperty("role", "settingRow")
        self.setMinimumHeight(68)
        self.setSizePolicy(self.sizePolicy().horizontalPolicy(), self.sizePolicy().verticalPolicy())
        row = QHBoxLayout(self)
        row.setContentsMargins(24, 8, 24, 8)
        row.setSpacing(16)
        self.icon = icon_label(theme, icon_name, 20, "text", self)
        row.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignVCenter)
        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(0)
        text_col.addStretch(1)
        self.title_label = label(title, "rowTitle")
        self.subtitle_label = label(subtitle, "rowSubtitle", wrap=True)
        text_col.addWidget(self.title_label)
        text_col.addWidget(self.subtitle_label)
        text_col.addStretch(1)
        row.addLayout(text_col, 1)
        for widget in trailing or []:
            row.addWidget(widget, 0, Qt.AlignmentFlag.AlignVCenter)
        self.setAccessibleName(f"{title}. {subtitle}")


class SettingsPage(QWidget):
    def __init__(self, controller, theme, focus_service: FocusService, parent=None) -> None:
        super().__init__(parent)
        self.controller = controller
        self.theme = theme
        self.fs = focus_service
        self._periods_expanded = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        self.content = QWidget()
        self.content.setObjectName("settingsContent")
        self.content.setStyleSheet("QWidget#settingsContent { background: transparent; }")
        lay = QVBoxLayout(self.content)
        lay.setContentsMargins(56, 22, 48, 36)
        lay.setSpacing(0)

        lay.addWidget(label("Settings", "h1"))
        lay.addSpacing(18)

        # ------------------------------------------------------------ focus
        lay.addWidget(self._section("Focus sessions"))
        lay.addSpacing(8)
        self.periods_btn = IconButton(
            "chevron_down",
            theme,
            size=32,
            icon_size=16,
            parent=self.content,
            object_name="focus-periods-toggle",
            accessible_name="Show focus period settings",
            tooltip="Show focus period settings",
            color_role="text",
        )
        self.periods_btn.clicked.connect(self.toggle_periods)
        self.periods_row = SettingRow(
            theme,
            "focus",
            "Focus periods",
            "Adjust the lengths of your focus time and breaks to fit your needs.",
            [self.periods_btn],
            self.content,
        )
        self.periods_row.setObjectName("row-focus-periods")
        lay.addWidget(self.periods_row)
        lay.addSpacing(2)

        # expandable panel
        self.periods_panel = QFrame(self.content)
        self.periods_panel.setProperty("role", "expandPanel")
        self.periods_panel.setObjectName("periods-panel")
        panel_lay = QVBoxLayout(self.periods_panel)
        panel_lay.setContentsMargins(60, 10, 20, 14)
        panel_lay.setSpacing(4)
        s = self.fs.settings
        self.short_stepper = Stepper(
            theme,
            1,
            int(s["long_break_minutes"]),
            int(s["short_break_minutes"]),
            suffix="min",
            value_width=68,
            accessible_name="Short break minutes",
            object_name="short-break-stepper",
            parent=self.periods_panel,
        )
        self.long_stepper = Stepper(
            theme,
            int(s["short_break_minutes"]),
            240,
            int(s["long_break_minutes"]),
            suffix="min",
            value_width=68,
            accessible_name="Long break minutes",
            object_name="long-break-stepper",
            parent=self.periods_panel,
        )
        self.periods_stepper = Stepper(
            theme,
            2,
            12,
            int(s["periods_before_long_break"]),
            suffix=" periods",
            value_width=96,
            accessible_name="Focus periods before a long break",
            object_name="periods-stepper",
            parent=self.periods_panel,
        )
        self.short_stepper.value_changed.connect(self._on_short_changed)
        self.long_stepper.value_changed.connect(self._on_long_changed)
        self.periods_stepper.value_changed.connect(self._on_periods_changed)
        panel_lay.addWidget(self._stepper_row("Short break length", self.short_stepper))
        panel_lay.addWidget(self._stepper_row("Long break length", self.long_stepper))
        panel_lay.addWidget(self._stepper_row("Long break after this many focus periods", self.periods_stepper))
        self.period_error = label("", "error", wrap=True)
        self.period_error.setObjectName("period-error")
        self.period_error.hide()
        panel_lay.addWidget(self.period_error)
        self.periods_panel.hide()
        lay.addWidget(self.periods_panel)
        lay.addSpacing(2)

        self.end_session_toggle = FluentToggle(
            theme,
            checked=bool(s["end_of_session_sound"]),
            accessible_name="End of session sound",
            object_name="end-session-toggle",
            parent=self.content,
        )
        self.end_session_toggle.toggled.connect(lambda checked: self._on_toggle("end_of_session_sound", checked, self.end_session_toggle))
        self.end_session_row = SettingRow(
            theme,
            "alarm",
            "End of session sound",
            "Play a chime when a focus period ends.",
            [self.end_session_toggle],
            self.content,
        )
        self.end_session_row.setObjectName("row-end-session-sound")
        lay.addWidget(self.end_session_row)
        lay.addSpacing(2)

        self.end_break_toggle = FluentToggle(
            theme,
            checked=bool(s["end_of_break_sound"]),
            accessible_name="End of break sound",
            object_name="end-break-toggle",
            parent=self.content,
        )
        self.end_break_toggle.toggled.connect(lambda checked: self._on_toggle("end_of_break_sound", checked, self.end_break_toggle))
        self.end_break_row = SettingRow(
            theme,
            "alarm",
            "End of break sound",
            "Play a chime when a break ends and it\u2019s time to focus again.",
            [self.end_break_toggle],
            self.content,
        )
        self.end_break_row.setObjectName("row-end-break-sound")
        lay.addWidget(self.end_break_row)
        lay.addSpacing(24)

        # ---------------------------------------------------------- general
        lay.addWidget(self._section("General"))
        lay.addSpacing(8)

        self.theme_select = SelectBox(
            [MODE_LABELS[m] for m in MODE_ORDER],
            theme,
            value=MODE_LABELS[self.theme.preference],
            accessible_name="App theme",
            object_name="theme-select",
            parent=self.content,
        )
        self.theme_select.setFixedWidth(216)
        self.theme_select.value_changed.connect(self._on_theme_selected)
        self.theme_row = SettingRow(
            theme,
            "app_clock",
            "App theme",
            "Choose your preferred app theme.",
            [self.theme_select],
            self.content,
        )
        self.theme_row.setObjectName("row-theme")
        lay.addWidget(self.theme_row)
        lay.addSpacing(2)

        self.clear_btn = FluentButton(
            "Clear history",
            theme,
            icon_name="trash",
            variant="secondary",
            height=32,
            object_name="clear-history-btn",
            parent=self.content,
        )
        self.clear_btn.setFixedWidth(146)
        self.clear_btn.clicked.connect(self.open_clear_history)
        self.clear_row = SettingRow(
            theme,
            "clock",
            "Clear focus history",
            "Remove completed focus minutes and streak data. Alarms, timers and cities are kept.",
            [self.clear_btn],
            self.content,
        )
        self.clear_row.setObjectName("row-clear-history")
        lay.addWidget(self.clear_row)
        lay.addSpacing(6)
        self.status_label = label("", "success", align=Qt.AlignmentFlag.AlignRight)
        self.status_label.setObjectName("settings-status")
        self.status_label.hide()
        lay.addWidget(self.status_label)
        lay.addSpacing(18)

        # ------------------------------------------------------------ about
        lay.addWidget(self._section("About app"))
        lay.addSpacing(8)
        self.about_row = SettingRow(
            theme,
            "app_clock",
            "Clock",
            f"Version {APP_VERSION} \u00b7 Local-only Windows Clock built with Python and PySide6.",
            [label(APP_VERSION, "caption")],
            self.content,
        )
        self.about_row.setObjectName("row-about")
        lay.addWidget(self.about_row)
        lay.addStretch(1)

        self.scroll.setWidget(self.content)
        outer.addWidget(self.scroll)

        self.theme.changed.connect(self._on_theme_changed)
        self.refresh_from_settings()

    # ------------------------------------------------------------------ build
    def _section(self, text: str):
        lab = label(text, "section")
        lab.setContentsMargins(0, 0, 0, 0)
        return lab

    def _stepper_row(self, title: str, stepper: Stepper) -> QWidget:
        w = QWidget(self.periods_panel)
        w.setFixedHeight(42)
        row = QHBoxLayout(w)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        row.addWidget(label(title, "body"))
        row.addStretch(1)
        row.addWidget(stepper)
        return w

    # --------------------------------------------------------------- handlers
    def toggle_periods(self) -> None:
        self._periods_expanded = not self._periods_expanded
        self.periods_panel.setVisible(self._periods_expanded)
        expanded = self._periods_expanded
        self.periods_btn.set_icon_name("chevron_up" if expanded else "chevron_down")
        text = "Hide focus period settings" if expanded else "Show focus period settings"
        self.periods_btn.setAccessibleName(text)
        self.periods_btn.setToolTip(text)
        self.content.adjustSize()
        self.content.updateGeometry()

    def _show_period_error(self, message: str) -> None:
        self.period_error.setText(message)
        self.period_error.show()

    def _clear_period_error(self) -> None:
        self.period_error.setText("")
        self.period_error.hide()

    def _on_short_changed(self, value: int) -> None:
        try:
            self.fs.update_settings(short_break_minutes=int(value))
        except ValueError as exc:
            self.short_stepper.set_value(int(self.fs.settings["short_break_minutes"]), emit=False)
            self._show_period_error(str(exc))
            return
        s = self.fs.settings
        self.short_stepper.set_range(1, int(s["long_break_minutes"]))
        self.long_stepper.set_range(int(s["short_break_minutes"]), 240)
        self._clear_period_error()
        self._notify()

    def _on_long_changed(self, value: int) -> None:
        try:
            self.fs.update_settings(long_break_minutes=int(value))
        except ValueError as exc:
            self.long_stepper.set_value(int(self.fs.settings["long_break_minutes"]), emit=False)
            self._show_period_error(str(exc))
            return
        s = self.fs.settings
        self.short_stepper.set_range(1, int(s["long_break_minutes"]))
        self.long_stepper.set_range(int(s["short_break_minutes"]), 240)
        self._clear_period_error()
        self._notify()

    def _on_periods_changed(self, value: int) -> None:
        try:
            self.fs.update_settings(periods_before_long_break=int(value))
        except ValueError as exc:
            self.periods_stepper.set_value(int(self.fs.settings["periods_before_long_break"]), emit=False)
            self._show_period_error(str(exc))
            return
        self._clear_period_error()
        self._notify()

    def _on_toggle(self, key: str, checked: bool, toggle: FluentToggle) -> None:
        try:
            self.fs.update_settings(**{key: bool(checked)})
        except ValueError:
            toggle.blockSignals(True)
            toggle.setChecked(not checked)
            toggle.blockSignals(False)
            toggle.update()
            return
        self._notify()

    def _on_theme_selected(self, label_text: str) -> None:
        for mode, text in MODE_LABELS.items():
            if text == label_text:
                self.theme.set_preference(mode)
                break

    def _on_theme_changed(self, _resolved: str) -> None:
        self.theme_select.set_value(MODE_LABELS[self.theme.preference])

    def open_clear_history(self) -> None:
        if self.controller.overlay.is_open:
            return
        card = ConfirmCard(
            self.theme,
            "Clear focus history?",
            "This permanently removes your completed focus minutes and streak data. Alarms, timers and world clock cities are kept.",
            confirm_text="Clear history",
            icon_name="trash",
            on_confirm=self._clear_confirmed,
        )
        self.controller.overlay.show_overlay(card)

    def _clear_confirmed(self) -> None:
        self.fs.clear_history()
        cb = getattr(self.controller, "on_focus_history_cleared", None)
        if callable(cb):
            cb()
        self.status_label.setText("Focus history cleared.")
        self.status_label.show()

    def _notify(self) -> None:
        cb = getattr(self.controller, "on_focus_settings_changed", None)
        if callable(cb):
            cb()

    # -------------------------------------------------------------- refresh
    def refresh_from_settings(self) -> None:
        s = self.fs.settings
        short = int(s["short_break_minutes"])
        long = int(s["long_break_minutes"])
        periods = int(s["periods_before_long_break"])
        self.short_stepper.set_range(1, long)
        self.short_stepper.set_value(short, emit=False)
        self.long_stepper.set_range(short, 240)
        self.long_stepper.set_value(long, emit=False)
        self.periods_stepper.set_range(2, 12)
        self.periods_stepper.set_value(periods, emit=False)
        for key, toggle in (("end_of_session_sound", self.end_session_toggle), ("end_of_break_sound", self.end_break_toggle)):
            toggle.blockSignals(True)
            toggle.setChecked(bool(s[key]))
            toggle.blockSignals(False)
            toggle.update()
        self.theme_select.set_value(MODE_LABELS[self.theme.preference])
        self._clear_period_error()

    def refresh_theme(self) -> None:
        self.theme_select.set_value(MODE_LABELS[self.theme.preference])

    # ------------------------------------------------------------ lifecycle
    def on_show(self) -> None:
        self.refresh_from_settings()

    def on_hide(self) -> None:
        pass

    def on_theme_changed(self) -> None:
        self.update()
