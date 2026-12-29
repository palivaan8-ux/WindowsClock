"""Focus sessions page: focus timer, breaks, daily goal ring and ambient sound."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QSizePolicy, QStackedLayout, QVBoxLayout, QWidget

from services.focus_service import (
    AMBIENT_OPTIONS,
    MAX_FOCUS_MINUTES,
    MIN_FOCUS_MINUTES,
    PHASE_FOCUS,
    FocusService,
    format_remaining,
)
from services.sound_service import AMBIENT_FILES
from ..overlays import GoalEditorCard
from ..widgets import (
    FluentButton,
    FluentCheckBox,
    GoalRing,
    IconButton,
    NumberBox,
    ProgressRing,
    SelectBox,
    label,
)

__all__ = ["FocusPage"]


class FocusPage(QWidget):
    def __init__(self, controller, theme, focus_service: FocusService, sound, parent=None) -> None:
        super().__init__(parent)
        self.controller = controller
        self.theme = theme
        self.fs = focus_service
        self.sound = sound
        self._content = QWidget(self)

        columns = QHBoxLayout(self._content)
        columns.setContentsMargins(0, 0, 0, 0)
        columns.setSpacing(22)
        left = QVBoxLayout()
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(12)
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(12)
        columns.addLayout(left, 1)
        columns.addLayout(right, 1)

        # ---- left: focus card + how it works
        self.focus_card = QFrame(self._content)
        self.focus_card.setProperty("role", "card")
        self.focus_card.setFixedHeight(408)
        self.stack = QStackedLayout(self.focus_card)
        self.idle_widget = QWidget(self.focus_card)
        self.active_widget = QWidget(self.focus_card)
        self.stack.addWidget(self.idle_widget)
        self.stack.addWidget(self.active_widget)
        self._build_idle()
        self._build_active()
        left.addWidget(self.focus_card)

        self.info_card = QFrame(self._content)
        self.info_card.setProperty("role", "card")
        self.info_card.setFixedHeight(172)
        self._build_info_card()
        left.addWidget(self.info_card)
        left.addStretch(1)

        # ---- right: daily progress + ambient sound
        self.daily_card = QFrame(self._content)
        self.daily_card.setProperty("role", "card")
        self.daily_card.setFixedHeight(320)
        self._build_daily_card()
        right.addWidget(self.daily_card)

        self.ambient_card = QFrame(self._content)
        self.ambient_card.setProperty("role", "card")
        self.ambient_card.setFixedHeight(158)
        self._build_ambient_card()
        right.addWidget(self.ambient_card)
        right.addStretch(1)

        self.refresh_from_settings()
        if self.fs.active:
            self._update_active_view()
        else:
            self.stack.setCurrentWidget(self.idle_widget)

    # ------------------------------------------------------------------ build
    def _build_idle(self) -> None:
        lay = QVBoxLayout(self.idle_widget)
        lay.setContentsMargins(28, 20, 28, 20)
        lay.setSpacing(0)
        lay.addStretch(1)
        title = label("Get ready to focus", "h2", align=Qt.AlignmentFlag.AlignHCenter)
        lay.addWidget(title)
        lay.addSpacing(4)
        sub = label(
            "Stay with one task for the whole session. A chime will let you know when it\u2019s time to take a break.",
            "secondary",
            wrap=True,
            align=Qt.AlignmentFlag.AlignHCenter,
        )
        lay.addWidget(sub)
        lay.addSpacing(12)
        self.duration_box = NumberBox(
            self.theme,
            MIN_FOCUS_MINUTES,
            MAX_FOCUS_MINUTES,
            int(self.fs.settings["focus_minutes"]),
            unit="mins",
            accessible_name="Focus duration in minutes",
            object_name="focus-duration",
            parent=self.idle_widget,
        )
        self.duration_box.value_changed.connect(self._on_duration_changed)
        lay.addWidget(self.duration_box, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addSpacing(4)
        self.break_hint = label("", "secondary", align=Qt.AlignmentFlag.AlignHCenter)
        self.break_hint.setObjectName("focus-break-hint")
        lay.addWidget(self.break_hint)
        lay.addSpacing(8)
        self.skip_check = FluentCheckBox(
            "Skip breaks",
            self.theme,
            checked=bool(self.fs.settings["skip_breaks"]),
            accessible_name="Skip breaks",
            object_name="focus-skip-breaks",
            parent=self.idle_widget,
        )
        self.skip_check.toggled.connect(self._on_skip_toggled)
        lay.addWidget(self.skip_check, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addSpacing(12)
        self.start_btn = FluentButton(
            "Start focus session",
            self.theme,
            icon_name="play",
            variant="accent",
            height=36,
            object_name="focus-start",
            parent=self.idle_widget,
        )
        self.start_btn.setFixedWidth(204)
        self.start_btn.clicked.connect(self._start)
        lay.addWidget(self.start_btn, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addStretch(1)

    def _build_active(self) -> None:
        lay = QVBoxLayout(self.active_widget)
        lay.setContentsMargins(24, 16, 24, 16)
        lay.setSpacing(0)
        lay.addStretch(1)
        self.active_title = label("Focusing", "h2", align=Qt.AlignmentFlag.AlignHCenter)
        self.active_title.setObjectName("focus-active-title")
        lay.addWidget(self.active_title)
        lay.addSpacing(6)

        self.ring_holder = QWidget(self.active_widget)
        self.ring_holder.setFixedSize(224, 224)
        self.ring = ProgressRing(self.theme, diameter=224, thickness=14, color_key="accent", parent=self.ring_holder)
        self.ring.move(0, 0)
        ring_lay = QVBoxLayout(self.ring_holder)
        ring_lay.setContentsMargins(0, 0, 0, 0)
        ring_lay.setSpacing(0)
        ring_lay.addStretch(1)
        self.ring_time = label("00:00", "ringTime", align=Qt.AlignmentFlag.AlignHCenter)
        self.ring_time.setObjectName("focus-remaining")
        ring_lay.addWidget(self.ring_time)
        self.ring_sub = label("remaining", "ringSub", align=Qt.AlignmentFlag.AlignHCenter)
        ring_lay.addWidget(self.ring_sub)
        ring_lay.addStretch(1)
        self.ring.lower()
        lay.addWidget(self.ring_holder, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addSpacing(8)
        self.phase_note = label("", "secondary", align=Qt.AlignmentFlag.AlignHCenter)
        self.phase_note.setObjectName("focus-phase-note")
        lay.addWidget(self.phase_note)
        lay.addSpacing(10)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        row.addStretch(1)
        self.btn_pause = FluentButton("Pause", self.theme, icon_name="pause", variant="accent", height=36, object_name="focus-pause", parent=self.active_widget)
        self.btn_skip = FluentButton("Skip break", self.theme, icon_name="skip", variant="accent", height=36, object_name="focus-skip-break", parent=self.active_widget)
        self.btn_end = FluentButton("End session", self.theme, icon_name="close", variant="secondary", height=36, object_name="focus-end", parent=self.active_widget)
        self.btn_pause.clicked.connect(self._pause_resume)
        self.btn_skip.clicked.connect(self._skip_break)
        self.btn_end.clicked.connect(self._end_session)
        row.addWidget(self.btn_pause)
        row.addWidget(self.btn_skip)
        row.addWidget(self.btn_end)
        row.addStretch(1)
        lay.addLayout(row)
        lay.addStretch(1)

    def _build_info_card(self) -> None:
        lay = QVBoxLayout(self.info_card)
        lay.setContentsMargins(24, 16, 24, 16)
        lay.setSpacing(6)
        lay.addWidget(label("How it works", "cardTitle"))
        self.info_body = label("", "secondary", wrap=True)
        self.info_body.setObjectName("focus-info-body")
        lay.addWidget(self.info_body, 1)

    def _build_daily_card(self) -> None:
        lay = QVBoxLayout(self.daily_card)
        lay.setContentsMargins(22, 14, 22, 12)
        lay.setSpacing(0)
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.addWidget(label("Daily progress", "cardTitle"))
        header.addStretch(1)
        self.goal_btn = IconButton(
            "pencil",
            self.theme,
            size=32,
            icon_size=16,
            parent=self.daily_card,
            object_name="goal-edit",
            accessible_name="Edit daily goal",
            tooltip="Edit daily goal",
            color_role="secondary",
        )
        self.goal_btn.clicked.connect(self.open_goal_editor)
        header.addWidget(self.goal_btn)
        lay.addLayout(header)
        lay.addSpacing(2)

        stats = QHBoxLayout()
        stats.setContentsMargins(0, 0, 0, 0)
        stats.setSpacing(0)

        def side_column(caption: str, unit: str, value_name: str) -> tuple[QVBoxLayout, object]:
            col = QVBoxLayout()
            col.setContentsMargins(0, 0, 0, 0)
            col.setSpacing(0)
            col.addStretch(1)
            col.addWidget(label(caption, "caption", align=Qt.AlignmentFlag.AlignHCenter))
            value = label("0", "statValue", align=Qt.AlignmentFlag.AlignHCenter)
            value.setObjectName(value_name)
            col.addWidget(value)
            col.addWidget(label(unit, "caption", align=Qt.AlignmentFlag.AlignHCenter))
            col.addStretch(1)
            return col, value

        left_col, self.yesterday_value = side_column("Yesterday", "minutes", "focus-yesterday")
        right_col, self.streak_value = side_column("Streak", "days", "focus-streak")
        self.goal_ring = GoalRing(self.theme, self.daily_card)
        stats.addLayout(left_col, 1)
        stats.addWidget(self.goal_ring, 0, Qt.AlignmentFlag.AlignVCenter)
        stats.addLayout(right_col, 1)
        lay.addLayout(stats, 1)
        lay.addSpacing(2)
        self.completed_label = label("Completed: 0 minutes", "secondary", align=Qt.AlignmentFlag.AlignHCenter)
        self.completed_label.setObjectName("focus-completed")
        lay.addWidget(self.completed_label)

    def _build_ambient_card(self) -> None:
        lay = QVBoxLayout(self.ambient_card)
        lay.setContentsMargins(22, 14, 22, 14)
        lay.setSpacing(0)
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(8)
        from ..icons import make_icon
        from PySide6.QtWidgets import QLabel

        self._ambient_icon = QLabel(self.ambient_card)
        self._ambient_icon.setFixedSize(18, 18)
        self._ambient_icon.setPixmap(make_icon("music", str(self.theme.tokens["text"]), 18).pixmap(18, 18))
        header.addWidget(self._ambient_icon)
        header.addWidget(label("Ambient sound", "cardTitle"))
        header.addStretch(1)
        lay.addLayout(header)
        lay.addSpacing(4)
        lay.addWidget(label("Play a calming loop while you focus.", "secondary", wrap=True))
        lay.addSpacing(8)
        self.ambient_select = SelectBox(
            AMBIENT_OPTIONS,
            self.theme,
            value=str(self.fs.settings["ambient_sound"]),
            accessible_name="Ambient sound",
            object_name="ambient-select",
            parent=self.ambient_card,
        )
        self.ambient_select.value_changed.connect(self._ambient_changed)
        lay.addWidget(self.ambient_select)
        lay.addStretch(1)

    # ---------------------------------------------------------------- geometry
    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        cw = int(min(948, max(320, self.width() - 64)))
        self._content.setGeometry(32, 20, cw, max(120, self.height() - 40))

    # ----------------------------------------------------------------- helpers
    def _notify_settings(self) -> None:
        cb = getattr(self.controller, "on_focus_settings_changed", None)
        if callable(cb):
            cb()

    def _notify_state(self) -> None:
        cb = getattr(self.controller, "on_focus_state_changed", None)
        if callable(cb):
            cb()

    def _update_idle_texts(self) -> None:
        s = self.fs.settings
        if s["skip_breaks"]:
            hint = "Breaks are skipped between focus periods."
        else:
            k = int(s["periods_before_long_break"])
            break_len = int(s["long_break_minutes"]) if k <= 1 else int(s["short_break_minutes"])
            hint = f"You\u2019ll get a {break_len}-minute break after this session."
        self.break_hint.setText(hint)

    def _update_info_card(self) -> None:
        s = self.fs.settings
        focus = int(s["focus_minutes"])
        if s["skip_breaks"]:
            text = (
                f"Focus periods last {focus} minutes and run back-to-back; breaks are skipped.\n"
                "Pause or end a session at any time. Focus minutes you\u2019ve already completed are saved to your daily progress."
            )
        else:
            text = (
                f"Focus periods last {focus} minutes, followed by a {int(s['short_break_minutes'])}-minute break. "
                f"After every {int(s['periods_before_long_break'])} focus periods you\u2019ll take a {int(s['long_break_minutes'])}-minute long break.\n"
                "Pause or end a session at any time. Focus minutes you\u2019ve already completed are saved to your daily progress."
            )
        self.info_body.setText(text)

    def refresh_from_settings(self) -> None:
        s = self.fs.settings
        self.duration_box.set_value(int(s["focus_minutes"]), emit=False)
        self.skip_check.blockSignals(True)
        self.skip_check.setChecked(bool(s["skip_breaks"]))
        self.skip_check.blockSignals(False)
        self.skip_check.update()
        self.ambient_select.set_value(str(s["ambient_sound"]))
        self._update_idle_texts()
        self._update_info_card()
        self.refresh_stats()
        if self.fs.active:
            self._update_active_view()
        else:
            self.stack.setCurrentWidget(self.idle_widget)

    def refresh_stats(self) -> None:
        fs = self.fs
        self.yesterday_value.setText(str(fs.yesterday_minutes()))
        self.streak_value.setText(str(fs.streak_days()))
        goal = int(fs.settings["daily_goal_minutes"])
        self.goal_ring.update_stats(goal, fs.goal_progress())
        today = fs.today_minutes()
        self.completed_label.setText(f"Completed: {today} minute" + ("s" if today != 1 else ""))

    # -------------------------------------------------------------- idle events
    def _on_duration_changed(self, value: int) -> None:
        old = int(self.fs.settings["focus_minutes"])
        try:
            self.fs.update_settings(focus_minutes=int(value))
        except ValueError:
            self.duration_box.set_value(old, emit=False)
            return
        self._update_idle_texts()
        self._update_info_card()
        self._notify_settings()

    def _on_skip_toggled(self, checked: bool) -> None:
        old = bool(self.fs.settings["skip_breaks"])
        try:
            self.fs.update_settings(skip_breaks=bool(checked))
        except ValueError:
            self.skip_check.blockSignals(True)
            self.skip_check.setChecked(old)
            self.skip_check.blockSignals(False)
            self.skip_check.update()
            return
        self._update_idle_texts()
        self._update_info_card()
        self._notify_settings()

    def _ambient_changed(self, value: str) -> None:
        old = str(self.fs.settings["ambient_sound"])
        try:
            self.fs.update_settings(ambient_sound=value)
        except ValueError:
            self.ambient_select.set_value(old)
            return
        self._sync_ambient()
        self._notify_settings()

    def open_goal_editor(self) -> None:
        if self.controller.overlay.is_open:
            return
        card = GoalEditorCard(self.theme, self.fs, on_saved=self._goal_saved)
        self.controller.overlay.show_overlay(card)

    def _goal_saved(self, _value: int) -> None:
        self.refresh_stats()
        self._notify_settings()

    # ------------------------------------------------------------- active events
    def _start(self) -> None:
        if self.fs.start():
            self._sync_ambient()
            self._update_active_view()
            self.refresh_stats()
            self._notify_state()

    def _pause_resume(self) -> None:
        if not self.fs.active:
            return
        self.fs.toggle_pause()
        self._sync_ambient()
        self._update_active_view()
        self._notify_state()

    def _skip_break(self) -> None:
        if self.fs.skip_break():
            self._sync_ambient()
            self._update_active_view()
            self._notify_state()

    def _end_session(self) -> None:
        if not self.fs.active:
            return
        self.fs.end_session()
        self._sync_ambient()
        self.stack.setCurrentWidget(self.idle_widget)
        self.refresh_stats()
        self._notify_state()

    def _sync_ambient(self) -> None:
        fs = self.fs
        desired: str | None = None
        if fs.phase == PHASE_FOCUS and not fs.paused:
            desired = AMBIENT_FILES.get(str(fs.settings["ambient_sound"]))
        self.sound.set_ambient(desired)

    def _style_button(self, button: FluentButton, text: str, icon: str, width: int, variant: str) -> None:
        button.setText(text)
        button.set_icon_name(icon)
        button.variant = variant
        button.setFixedWidth(width)
        button.setAccessibleName(text)
        button.update()

    def _update_active_view(self) -> None:
        fs = self.fs
        if not fs.active:
            self.stack.setCurrentWidget(self.idle_widget)
            return
        self.stack.setCurrentWidget(self.active_widget)
        paused = fs.paused
        in_break = fs.in_break
        if paused:
            title = "Paused"
        elif in_break:
            title = "Long break" if fs.phase == "long_break" else "Short break"
        else:
            title = "Focusing"
        if self.active_title.text() != title:
            self.active_title.setText(title)

        remaining = fs.remaining_seconds()
        self.ring_time.setText(format_remaining(remaining))
        self.ring_sub.setText("paused" if paused else "remaining")
        self.ring.set_progress(max(0.0, min(1.0, 1.0 - fs.progress())))
        self.ring.set_color_key("tertiary" if paused else ("break_accent" if in_break else "accent"))

        if paused:
            note = "Break paused. Resume whenever you\u2019re ready." if in_break else "Focus paused. Resume whenever you\u2019re ready."
        elif in_break:
            if fs.phase == "long_break":
                note = "Long break \u2014 you\u2019ve earned it. Recharge and come back refreshed."
            else:
                note = "Short break \u2014 step away, stretch and rest your eyes."
        else:
            mode = "off" if fs.settings["skip_breaks"] else "on"
            note = f"{int(fs.settings['focus_minutes'])}-minute focus session \u00b7 breaks {mode}"
        if self.phase_note.text() != note:
            self.phase_note.setText(note)

        if paused:
            self._style_button(self.btn_pause, "Resume", "play", 130, "accent")
            self.btn_pause.show()
            self.btn_skip.hide()
            self._style_button(self.btn_end, "End session", "close", 144, "secondary")
            self.btn_end.show()
        elif in_break:
            self._style_button(self.btn_skip, "Skip break", "skip", 144, "accent")
            self.btn_skip.show()
            self._style_button(self.btn_pause, "Pause", "pause", 124, "secondary")
            self.btn_pause.show()
            self.btn_end.hide()
        else:
            self._style_button(self.btn_pause, "Pause", "pause", 130, "accent")
            self.btn_pause.show()
            self.btn_skip.hide()
            self._style_button(self.btn_end, "End session", "close", 144, "secondary")
            self.btn_end.show()

    # --------------------------------------------------------------- main hooks
    def on_service_tick(self) -> None:
        if self.fs.active:
            self._update_active_view()
            self.refresh_stats()
        elif self.stack.currentWidget() is not self.idle_widget:
            self.stack.setCurrentWidget(self.idle_widget)
            self.refresh_stats()

    def handle_events(self, events: list[dict]) -> None:
        if not events:
            return
        for ev in events:
            kind = ev.get("type")
            if kind == "focus_complete":
                if self.fs.settings.get("end_of_session_sound", True):
                    self.sound.play_chime("focus_chime.wav")
            elif kind == "break_complete":
                if self.fs.settings.get("end_of_break_sound", True):
                    self.sound.play_chime("break_chime.wav")
        self._sync_ambient()

    def on_show(self) -> None:
        self.refresh_from_settings()

    def on_hide(self) -> None:
        pass

    def on_theme_changed(self) -> None:
        from ..icons import make_icon

        self._ambient_icon.setPixmap(make_icon("music", str(self.theme.tokens["text"]), 18).pixmap(18, 18))
        self.update()
