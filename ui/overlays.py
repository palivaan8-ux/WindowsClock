"""Flyout cards shown inside the OverlayHost (editors, confirmations, alerts)."""
from __future__ import annotations

from datetime import datetime, timezone

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QIntValidator
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QSizePolicy,
    QVBoxLayout,
)

from services import time_service as ts
from services.alarm_service import ALARM_SOUNDS, SHORT_DAYS_ORDERED, snooze_text
from services.focus_service import AMBIENT_OPTIONS, goal_display
from services.timer_service import MAX_TIMER_SECONDS

from .widgets import (
    DayChip,
    FluentButton,
    FluentCheckBox,
    FlyoutCard,
    IconButton,
    SelectBox,
    WheelPicker,
    alarm_indices,
    alarm_values,
    label,
    make_line_edit,
)


def _buttons_row(card_width_inner: int, *buttons, gap: int = 8) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(gap)
    n = len(buttons)
    each = (card_width_inner - gap * (n - 1)) // n
    for b in buttons:
        b.setFixedWidth(each)
        row.addWidget(b)
    return row


class _EditorCard(FlyoutCard):
    """Common sizing / recentre behaviour for editor flyouts."""

    def _refresh_size(self) -> None:
        layout = self.layout()
        if layout is not None:
            layout.activate()
        self.adjustSize()
        if self.overlay_host is not None:
            self.overlay_host.recenter()


# --------------------------------------------------------------------------- alarm editor
class AlarmEditorCard(_EditorCard):
    def __init__(self, theme, alarm_service, sound, alarm=None, *, on_saved=None, on_close=None, parent=None) -> None:
        super().__init__(theme, parent, "alarm-editor")
        self.alarm_service = alarm_service
        self.sound = sound
        self.alarm = alarm
        self.on_saved = on_saved
        self.on_close_cb = on_close
        self._done = False
        self.setFixedWidth(372)
        inner = 372 - 48
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 24)
        layout.setSpacing(0)
        self.title_label = label("Edit alarm" if alarm else "Add new alarm", "h2")
        layout.addWidget(self.title_label)
        layout.addSpacing(8)

        if alarm is not None:
            hour24, minute = alarm.hour, alarm.minute
        else:
            nxt = datetime.now().astimezone().replace(minute=0, second=0, microsecond=0)
            from datetime import timedelta

            hour24, minute = (nxt + timedelta(hours=1)).hour, 0
        columns = [[f"{h:02d}" for h in range(1, 13)], [f"{m:02d}" for m in range(60)], ["AM", "PM"]]
        self.picker = WheelPicker(
            columns,
            theme,
            values=alarm_indices(hour24, minute),
            accessible_name="Alarm time",
            object_name="alarm-picker",
        )
        self.picker.value_changed.connect(self._on_time_changed)
        layout.addWidget(self.picker)
        layout.addSpacing(10)

        if alarm is not None:
            default_name = alarm.label
        else:
            used = {a.label for a in alarm_service.alarms}
            n = 1
            while f"Alarm ({n})" in used:
                n += 1
            default_name = f"Alarm ({n})"
        self.name_edit = make_line_edit(
            theme,
            "Alarm name",
            icon_name="pencil",
            accessible_name="Alarm name",
            object_name="alarm-name",
            text=default_name,
            max_length=60,
        )
        self.name_edit.setFixedHeight(32)
        self.name_edit.returnPressed.connect(self.save)
        layout.addWidget(self.name_edit)
        layout.addSpacing(12)

        self.repeat_check = FluentCheckBox(
            "Repeat alarm",
            theme,
            checked=bool(alarm.repeat) if alarm else False,
            accessible_name="Repeat alarm",
            object_name="alarm-repeat",
        )
        self.repeat_check.toggled.connect(self._on_repeat_toggled)
        layout.addWidget(self.repeat_check, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addSpacing(6)

        self.days_row = QHBoxLayout()
        self.days_row.setContentsMargins(6, 0, 0, 0)
        self.days_row.setSpacing(6)
        self.day_chips: list[DayChip] = []
        full_names = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
        selected_days = set(alarm.active_days()) if alarm is not None and alarm.repeat else set()
        for idx, (weekday, short) in enumerate(SHORT_DAYS_ORDERED):
            chip = DayChip(
                short,
                theme,
                accessible_name=f"Repeat on {full_names[weekday]}",
                object_name=f"day-chip-{weekday}",
            )
            chip.weekday = weekday  # type: ignore[attr-defined]
            chip.setChecked(weekday in selected_days)
            chip.clicked.connect(lambda checked=False, c=chip: self._on_chip_clicked(c))
            self.days_row.addWidget(chip)
            self.day_chips.append(chip)
        self.days_row.addStretch(1)
        layout.addLayout(self.days_row)
        layout.addSpacing(14)

        # sound
        sound_row = QHBoxLayout()
        sound_row.setContentsMargins(0, 0, 0, 0)
        sound_row.setSpacing(8)
        self.sound_select = SelectBox(
            list(ALARM_SOUNDS.keys()),
            theme,
            value=alarm.sound if alarm else "Chimes",
            leading_icon="music",
            accessible_name="Alarm sound",
            object_name="alarm-sound-select",
        )
        self.sound_select.value_changed.connect(self._on_sound_changed)
        sound_row.addWidget(self.sound_select, 1)
        self.preview_btn = FluentButton(
            "",
            theme,
            icon_name="play",
            variant="secondary",
            height=32,
            icon_size=13,
            parent=self,
            object_name="alarm-preview",
        )
        self.preview_btn.setFixedWidth(36)
        self.preview_btn.setAccessibleName("Preview alarm sound")
        self.preview_btn.setToolTip("Preview alarm sound")
        self.preview_btn.clicked.connect(self.preview_sound)
        sound_row.addWidget(self.preview_btn)
        layout.addLayout(sound_row)
        layout.addSpacing(8)

        # snooze
        snooze_row = QHBoxLayout()
        snooze_row.setContentsMargins(0, 0, 0, 0)
        snooze_row.setSpacing(8)
        self._snooze_values = [5, 10, 15, 20, 30, 60]
        self._snooze_labels = [snooze_text(m) for m in self._snooze_values]
        current_snooze = alarm.snooze_minutes if alarm else 10
        if current_snooze not in self._snooze_values:
            self._snooze_values.append(current_snooze)
            self._snooze_labels.append(snooze_text(current_snooze))
        self.snooze_select = SelectBox(
            self._snooze_labels,
            theme,
            value=snooze_text(current_snooze),
            leading_icon="snooze",
            accessible_name="Snooze duration",
            object_name="alarm-snooze-select",
        )
        snooze_row.addWidget(self.snooze_select, 1)
        snooze_row.addSpacing(44)
        layout.addLayout(snooze_row)
        layout.addSpacing(8)

        self.error_label = label("", "error", wrap=True, parent=self)
        self.error_label.setObjectName("alarm-error")
        self.error_label.hide()
        layout.addWidget(self.error_label)
        layout.addSpacing(10)

        self.save_btn = FluentButton("Save", theme, icon_name="save", variant="accent", object_name="alarm-save")
        self.cancel_btn = FluentButton("Cancel", theme, icon_name="close", variant="secondary", object_name="alarm-cancel")
        self.save_btn.clicked.connect(self.save)
        self.cancel_btn.clicked.connect(self.cancel)
        layout.addLayout(_buttons_row(inner, self.save_btn, self.cancel_btn))
        self.adjustSize()
        self._on_time_changed()

    def _on_time_changed(self) -> None:
        hour, minute = alarm_values(self.picker.values)
        hour12 = hour % 12 or 12
        period = "AM" if hour < 12 else "PM"
        self.picker.setAccessibleName(f"Alarm time {hour12}:{minute:02d} {period}")

    def _on_repeat_toggled(self, checked: bool) -> None:
        if checked:
            if not any(c.isChecked() for c in self.day_chips):
                for c in self.day_chips:
                    c.setChecked(True)
        else:
            for c in self.day_chips:
                c.setChecked(False)

    def _on_chip_clicked(self, chip: DayChip) -> None:
        if not self.repeat_check.isChecked():
            self.repeat_check.setChecked(True)
            if not any(c.isChecked() for c in self.day_chips):
                for c in self.day_chips:
                    c.setChecked(True)
        elif not any(c.isChecked() for c in self.day_chips):
            # At least one weekday must stay selected; treat an empty set as every day.
            for c in self.day_chips:
                c.setChecked(True)

    def _on_sound_changed(self, value: str) -> None:
        self.preview_sound()

    def preview_sound(self) -> None:
        filename = ALARM_SOUNDS.get(self.sound_select.value)
        if filename and self.sound is not None:
            self.sound.play_chime(filename)

    def _show_error(self, message: str) -> None:
        self.error_label.setText(message)
        self.error_label.show()
        self._refresh_size()

    def _finish_preview(self) -> None:
        if self.sound is not None:
            self.sound.stop_chime()

    def save(self) -> None:
        if self._done:
            return
        hour, minute = alarm_values(self.picker.values)
        label_text = self.name_edit.text().strip() or (self.alarm.label if self.alarm else "Alarm")
        repeat = self.repeat_check.isChecked()
        days = [c.weekday for c in self.day_chips if c.isChecked()]  # type: ignore[attr-defined]
        if repeat and not days:
            days = [0, 1, 2, 3, 4, 5, 6]
        sound_name = self.sound_select.value
        snooze_minutes = self._snooze_values[self._snooze_labels.index(self.snooze_select.value)]
        try:
            if self.alarm is None:
                saved = self.alarm_service.add_alarm(
                    hour, minute, label_text, enabled=True, repeat=repeat, repeat_days=days, sound=sound_name, snooze_minutes=snooze_minutes
                )
            else:
                saved = self.alarm_service.update_alarm(
                    self.alarm.id, hour=hour, minute=minute, label=label_text, repeat=repeat, repeat_days=days, sound=sound_name, snooze_minutes=snooze_minutes
                )
        except (ValueError, KeyError) as exc:
            self._show_error(str(exc))
            return
        self._done = True
        self._finish_preview()
        if self.on_saved is not None:
            self.on_saved(saved)
        if self.overlay_host is not None:
            self.overlay_host.close_overlay()

    def cancel(self) -> None:
        if self._done:
            return
        self._done = True
        self._finish_preview()
        if self.overlay_host is not None:
            self.overlay_host.close_overlay()
        elif self.on_close_cb is not None:
            self.on_close_cb()


# --------------------------------------------------------------------------- timer editor
class TimerEditorCard(_EditorCard):
    def __init__(self, theme, timer_service, timer=None, *, on_saved=None, parent=None) -> None:
        super().__init__(theme, parent, "timer-editor")
        self.timer_service = timer_service
        self.timer = timer
        self.on_saved = on_saved
        self._done = False
        self.setFixedWidth(372)
        inner = 372 - 48
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 24)
        layout.setSpacing(0)
        layout.addWidget(label("Edit timer" if timer else "Add new timer", "h2"))
        layout.addSpacing(8)
        columns = [[f"{h:02d}" for h in range(100)], [f"{m:02d}" for m in range(60)], [f"{s:02d}" for s in range(60)]]
        if timer is not None:
            total_s = max(0, timer.total_ms // 1000)
            values = [min(99, total_s // 3600), (total_s % 3600) // 60, total_s % 60]
        else:
            values = [0, 5, 0]
        self.picker = WheelPicker(columns, theme, values=values, accessible_name="Timer duration", object_name="timer-picker")
        self.picker.setAccessibleDescription("Hours, minutes and seconds")
        layout.addWidget(self.picker)
        layout.addSpacing(10)
        default_name = timer.name if timer is not None else timer_service.next_default_name()
        self.name_edit = make_line_edit(
            theme,
            "Timer name",
            icon_name="pencil",
            accessible_name="Timer name",
            object_name="timer-name",
            text=default_name,
            max_length=60,
        )
        self.name_edit.setFixedHeight(32)
        self.name_edit.returnPressed.connect(self.save)
        layout.addWidget(self.name_edit)
        layout.addSpacing(8)
        self.error_label = label("", "error", wrap=True, parent=self)
        self.error_label.setObjectName("timer-error")
        self.error_label.hide()
        layout.addWidget(self.error_label)
        layout.addSpacing(10)
        self.save_btn = FluentButton("Save", theme, icon_name="save", variant="accent", object_name="timer-save")
        self.cancel_btn = FluentButton("Cancel", theme, icon_name="close", variant="secondary", object_name="timer-cancel")
        self.save_btn.clicked.connect(self.save)
        self.cancel_btn.clicked.connect(self.cancel)
        layout.addLayout(_buttons_row(inner, self.save_btn, self.cancel_btn))
        self.adjustSize()

    def _show_error(self, message: str) -> None:
        self.error_label.setText(message)
        self.error_label.show()
        self._refresh_size()

    def duration_seconds(self) -> int:
        h, m, s = self.picker.values
        return h * 3600 + m * 60 + s

    def save(self) -> None:
        if self._done:
            return
        seconds = self.duration_seconds()
        if seconds < 1:
            self._show_error("Choose a duration longer than zero seconds.")
            return
        if seconds > MAX_TIMER_SECONDS:
            self._show_error("Timers can be at most 99:59:59 long.")
            return
        name = self.name_edit.text().strip() or (self.timer.name if self.timer else self.timer_service.next_default_name())
        try:
            if self.timer is None:
                saved = self.timer_service.add_timer(name, seconds)
            else:
                saved = self.timer_service.update_timer(self.timer.id, name, seconds)
        except (ValueError, KeyError) as exc:
            self._show_error(str(exc))
            return
        self._done = True
        if self.on_saved is not None:
            self.on_saved(saved)
        if self.overlay_host is not None:
            self.overlay_host.close_overlay()

    def cancel(self) -> None:
        if self._done:
            return
        self._done = True
        if self.overlay_host is not None:
            self.overlay_host.close_overlay()


# --------------------------------------------------------------------------- confirmation
class ConfirmCard(_EditorCard):
    def __init__(
        self,
        theme,
        title: str,
        message: str,
        *,
        confirm_text: str = "Delete",
        cancel_text: str = "Cancel",
        icon_name: str = "trash",
        on_confirm=None,
        parent=None,
    ) -> None:
        super().__init__(theme, parent, "confirm-card")
        self.on_confirm = on_confirm
        self._done = False
        self.setFixedWidth(390)
        inner = 390 - 48
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 24)
        layout.setSpacing(0)
        layout.addWidget(label(title, "h2"))
        layout.addSpacing(8)
        msg = label(message, "secondary", wrap=True)
        msg.setObjectName("confirm-message")
        layout.addWidget(msg)
        layout.addSpacing(20)
        self.confirm_btn = FluentButton(confirm_text, theme, icon_name=icon_name, variant="accent", object_name="confirm-ok")
        self.cancel_btn = FluentButton(cancel_text, theme, icon_name="close", variant="secondary", object_name="confirm-cancel")
        self.confirm_btn.clicked.connect(self.accept)
        self.cancel_btn.clicked.connect(self.cancel)
        layout.addLayout(_buttons_row(inner, self.confirm_btn, self.cancel_btn))
        self.adjustSize()

    def accept(self) -> None:
        if self._done:
            return
        self._done = True
        try:
            if self.on_confirm is not None:
                self.on_confirm()
        finally:
            if self.overlay_host is not None:
                self.overlay_host.close_overlay()

    def cancel(self) -> None:
        if self._done:
            return
        self._done = True
        if self.overlay_host is not None:
            self.overlay_host.close_overlay()


# --------------------------------------------------------------------------- goal editor
class GoalEditorCard(_EditorCard):
    def __init__(self, theme, focus_service, *, on_saved=None, parent=None) -> None:
        super().__init__(theme, parent, "goal-editor")
        self.focus_service = focus_service
        self.on_saved = on_saved
        self._done = False
        self.setFixedWidth(372)
        inner = 372 - 48
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 24)
        layout.setSpacing(0)
        layout.addWidget(label("Edit daily goal", "h2"))
        layout.addSpacing(6)
        layout.addWidget(label("How many focused minutes do you want to complete each day? Choose between 5 and 720.", "secondary", wrap=True))
        layout.addSpacing(16)
        self.input = make_line_edit(theme, "Minutes", icon_name="focus", accessible_name="Daily goal in minutes", object_name="goal-input", text=str(focus_service.settings["daily_goal_minutes"]))
        self.input.setValidator(QIntValidator(1, 100000, self.input))
        self.input.setFixedHeight(36)
        self.input.returnPressed.connect(self.save)
        layout.addWidget(self.input)
        layout.addSpacing(6)
        self.error_label = label("", "error", wrap=True, parent=self)
        self.error_label.setObjectName("goal-error")
        self.error_label.hide()
        layout.addWidget(self.error_label)
        layout.addSpacing(14)
        self.save_btn = FluentButton("Save", theme, icon_name="save", variant="accent", object_name="goal-save")
        self.cancel_btn = FluentButton("Cancel", theme, icon_name="close", variant="secondary", object_name="goal-cancel")
        self.save_btn.clicked.connect(self.save)
        self.cancel_btn.clicked.connect(self.cancel)
        layout.addLayout(_buttons_row(inner, self.save_btn, self.cancel_btn))
        self.adjustSize()

    def save(self) -> None:
        if self._done:
            return
        try:
            value = int(self.input.text().strip())
        except ValueError:
            value = -1
        if not 5 <= value <= 720:
            self.error_label.setText("Enter a whole number of minutes between 5 and 720.")
            self.error_label.show()
            self._refresh_size()
            return
        try:
            self.focus_service.update_settings(daily_goal_minutes=value)
        except ValueError as exc:
            self.error_label.setText(str(exc))
            self.error_label.show()
            self._refresh_size()
            return
        self._done = True
        if self.on_saved is not None:
            self.on_saved(value)
        if self.overlay_host is not None:
            self.overlay_host.close_overlay()

    def cancel(self) -> None:
        if self._done:
            return
        self._done = True
        if self.overlay_host is not None:
            self.overlay_host.close_overlay()


# --------------------------------------------------------------------------- world clock: add location
class WorldAddCard(_EditorCard):
    def __init__(self, theme, on_add, *, existing_ids=None, parent=None) -> None:
        super().__init__(theme, parent, "world-add")
        self.on_add = on_add
        self.existing_ids = set(existing_ids or [])
        self._selected_city: ts.City | None = None
        self._results: list[ts.City] = []
        self._done = False
        self.setFixedWidth(408)
        inner = 408 - 48
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 24)
        layout.setSpacing(0)
        layout.addWidget(label("Add new location", "h2"))
        layout.addSpacing(14)
        self.search = make_line_edit(
            theme,
            "Enter a location",
            icon_name="search",
            icon_side="trailing",
            accessible_name="Search for a city",
            object_name="world-search",
            max_length=60,
        )
        self.search.setFixedHeight(34)
        self.search.textChanged.connect(self._on_query_changed)
        self.search.returnPressed.connect(self._on_return)
        layout.addWidget(self.search)
        layout.addSpacing(4)
        self.suggestions = QListWidget(self)
        self.suggestions.setObjectName("world-suggestions")
        self.suggestions.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.suggestions.setUniformItemSizes(True)
        self.suggestions.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.suggestions.setCursor(Qt.CursorShape.PointingHandCursor)
        self.suggestions.itemClicked.connect(self._on_item_clicked)
        self.suggestions.hide()
        layout.addWidget(self.suggestions)
        self.error_label = label("", "error", wrap=True, parent=self)
        self.error_label.setObjectName("world-error")
        self.error_label.hide()
        layout.addWidget(self.error_label)
        layout.addSpacing(14)
        self.add_btn = FluentButton("Add", theme, icon_name="plus", variant="accent", object_name="world-add")
        self.cancel_btn = FluentButton("Cancel", theme, icon_name="close", variant="secondary", object_name="world-cancel")
        self.add_btn.clicked.connect(self.add)
        self.cancel_btn.clicked.connect(self.cancel)
        layout.addLayout(_buttons_row(inner, self.add_btn, self.cancel_btn))
        self.adjustSize()

    @property
    def selected_city(self) -> ts.City | None:
        return self._selected_city

    def _on_query_changed(self, text: str) -> None:
        self._selected_city = None
        query = text.strip()
        self._results = ts.search_cities(query, limit=6) if query else []
        self.suggestions.clear()
        for city in self._results:
            zone_label = city.tz.split("/")[-1].replace("_", " ")
            item = QListWidgetItem(f"{city.display_name}  \u00b7  {zone_label}")
            item.setSizeHint(QSize(0, 32))
            item.setToolTip(city.tz)
            self.suggestions.addItem(item)
        if self._results:
            self.suggestions.setFixedHeight(min(len(self._results), 5) * 32 + 8)
            self.suggestions.show()
            self.error_label.hide()
        else:
            self.suggestions.hide()
            if query:
                self.error_label.setText("No matching locations. Try a city or country name.")
                self.error_label.show()
            else:
                self.error_label.hide()
        self._refresh_size()

    def _on_item_clicked(self, item: QListWidgetItem) -> None:
        row = self.suggestions.row(item)
        if 0 <= row < len(self._results):
            self._pick(self._results[row])

    def _pick(self, city: ts.City) -> None:
        self._selected_city = city
        self.search.blockSignals(True)
        self.search.setText(city.display_name)
        self.search.blockSignals(False)
        self.search.setFocus(Qt.FocusReason.OtherFocusReason)
        self.search.setCursorPosition(len(self.search.text()))
        self.suggestions.hide()
        self.error_label.hide()
        self._refresh_size()

    def _on_return(self) -> None:
        self.add()

    def _show_error(self, message: str) -> None:
        self.error_label.setText(message)
        self.error_label.show()
        self._refresh_size()

    def add(self) -> None:
        if self._done:
            return
        city = self._selected_city
        if city is None and self._results:
            city = self._results[0]
        if city is None:
            city = ts.find_city_by_exact_name(self.search.text())
        if city is None:
            self._show_error("Choose a location from the list." if self.search.text().strip() else "Type a city or country to search.")
            self.search.setFocus()
            return
        result = self.on_add(city)
        if isinstance(result, tuple):
            ok, message = result
        else:
            ok, message = bool(result), ""
        if not ok:
            self._show_error(message or f"{city.display_name} could not be added.")
            self.search.setFocus()
            return
        self._done = True
        if self.overlay_host is not None:
            self.overlay_host.close_overlay()

    def cancel(self) -> None:
        if self._done:
            return
        self._done = True
        if self.overlay_host is not None:
            self.overlay_host.close_overlay()


# --------------------------------------------------------------------------- world clock: compare
class CompareCard(_EditorCard):
    def __init__(self, theme, cities: list[ts.City], *, parent=None) -> None:
        super().__init__(theme, parent, "compare-card")
        self.cities = list(cities)
        self.setFixedWidth(452)
        inner = 452 - 48
        options = [c.display_name for c in self.cities] + ["Local time"]
        self._by_label = {c.display_name: c for c in self.cities}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 24)
        layout.setSpacing(0)
        layout.addWidget(label("Compare clocks", "h2"))
        layout.addSpacing(14)
        cols = QHBoxLayout()
        cols.setSpacing(14)
        self.select_a = SelectBox(options, theme, value=options[0], accessible_name="First location", object_name="compare-a")
        self.select_b = SelectBox(options, theme, value=options[-1] if len(options) > 1 else options[0], accessible_name="Second location", object_name="compare-b")
        if self.select_a.value == self.select_b.value and len(options) > 1:
            self.select_b.set_value(options[1])
        left = QVBoxLayout()
        left.setSpacing(6)
        left.addWidget(self.select_a)
        self.time_a = label("", "compareTime", align=Qt.AlignmentFlag.AlignCenter)
        self.date_a = label("", "secondary", align=Qt.AlignmentFlag.AlignCenter)
        left.addWidget(self.time_a)
        left.addWidget(self.date_a)
        right = QVBoxLayout()
        right.setSpacing(6)
        right.addWidget(self.select_b)
        self.time_b = label("", "compareTime", align=Qt.AlignmentFlag.AlignCenter)
        self.date_b = label("", "secondary", align=Qt.AlignmentFlag.AlignCenter)
        right.addWidget(self.time_b)
        right.addWidget(self.date_b)
        cols.addLayout(left, 1)
        cols.addLayout(right, 1)
        layout.addLayout(cols)
        layout.addSpacing(10)
        self.diff_label = label("", "accent", wrap=True, align=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.diff_label)
        layout.addSpacing(18)
        self.close_btn = FluentButton("Close", theme, icon_name="close", variant="secondary", object_name="compare-close")
        self.close_btn.clicked.connect(self.cancel)
        row = QHBoxLayout()
        row.addStretch(1)
        self.close_btn.setFixedWidth(140)
        row.addWidget(self.close_btn)
        layout.addLayout(row)
        self.select_a.value_changed.connect(self._on_changed)
        self.select_b.value_changed.connect(self._on_changed)
        self.refresh()
        self.adjustSize()

    def _on_changed(self, _value: str) -> None:
        self.refresh()

    def _now(self) -> tuple[datetime, dict]:
        now_utc = datetime.now(timezone.utc)
        cache: dict = {}

        def dt_for(name: str) -> datetime:
            if name not in cache:
                city = self._by_label.get(name)
                cache[name] = ts.local_datetime(now_utc) if city is None else (ts.city_datetime(city, now_utc) or ts.local_datetime(now_utc))
            return cache[name]

        return now_utc, {"dt_for": dt_for}

    def refresh(self) -> None:
        now_utc, info = self._now()
        dt_for = info["dt_for"]
        a, b = self.select_a.value, self.select_b.value
        dt_a, dt_b = dt_for(a), dt_for(b)
        self.time_a.setText(ts.format_time(dt_a))
        self.time_b.setText(ts.format_time(dt_b))
        self.date_a.setText(ts.format_date(dt_a))
        self.date_b.setText(ts.format_date(dt_b))
        diff = ts.difference_minutes(dt_a, dt_b)
        if diff == 0:
            text = f"{a} and {b} show the same time."
        elif diff > 0:
            desc = ts.describe_difference(dt_a, dt_b).replace(" ahead", " ahead of")
            text = f"{a} is {desc} {b}."
        else:
            text = f"{a} is {ts.describe_difference(dt_a, dt_b)} {b}."
        # e.g. "Redmond is 13 hours 30 minutes behind Local time."
        self.diff_label.setText(text)
        self.diff_label.setAccessibleName(text)

    def cancel(self) -> None:
        if self.overlay_host is not None:
            self.overlay_host.close_overlay()


# --------------------------------------------------------------------------- ringing alerts
class RingingAlarmCard(FlyoutCard):
    def __init__(self, theme, alarm, *, on_snooze, on_dismiss, parent=None) -> None:
        super().__init__(theme, parent, "ringing-alarm")
        self.alarm = alarm
        self.on_snooze = on_snooze
        self.on_dismiss = on_dismiss
        self._acted = False
        self.setFixedWidth(408)
        inner = 408 - 56
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 28, 28, 26)
        layout.setSpacing(0)
        layout.addWidget(label("Alarm", "h2", align=Qt.AlignmentFlag.AlignHCenter))
        layout.addSpacing(4)
        self.time_label = label(f"{alarm.display_time()} {alarm.period()}", "alertTime", align=Qt.AlignmentFlag.AlignHCenter)
        self.time_label.setObjectName("ringing-time")
        layout.addWidget(self.time_label)
        self.label_widget = label(alarm.label, "alertTitle", align=Qt.AlignmentFlag.AlignHCenter, wrap=True)
        self.label_widget.setObjectName("ringing-label")
        layout.addWidget(self.label_widget)
        layout.addSpacing(6)
        self.info_label = label(f"{alarm.repeat_text()}  \u00b7  {alarm.sound} sound", "secondary", align=Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self.info_label)
        layout.addSpacing(24)
        self.snooze_btn = FluentButton(f"Snooze {alarm.snooze_minutes} min", theme, icon_name="snooze", variant="secondary", height=36, object_name="alarm-snooze-btn")
        self.dismiss_btn = FluentButton("Dismiss", theme, icon_name="check", variant="accent", height=36, object_name="alarm-dismiss-btn")
        self.snooze_btn.clicked.connect(self._snooze)
        self.dismiss_btn.clicked.connect(self._dismiss)
        layout.addLayout(_buttons_row(inner, self.snooze_btn, self.dismiss_btn))
        self.adjustSize()

    def _snooze(self) -> None:
        if self._acted:
            return
        self._acted = True
        self.snooze_btn.setEnabled(False)
        self.dismiss_btn.setEnabled(False)
        if self.on_snooze is not None:
            self.on_snooze(self.alarm)
        if self.overlay_host is not None:
            self.overlay_host.close_overlay()

    def _dismiss(self) -> None:
        if self._acted:
            return
        self._acted = True
        self.snooze_btn.setEnabled(False)
        self.dismiss_btn.setEnabled(False)
        if self.on_dismiss is not None:
            self.on_dismiss(self.alarm)
        if self.overlay_host is not None:
            self.overlay_host.close_overlay()


class TimerFinishedCard(FlyoutCard):
    def __init__(self, theme, timer, *, on_restart, on_dismiss, parent=None) -> None:
        super().__init__(theme, parent, "timer-finished")
        self.timer = timer
        self.on_restart = on_restart
        self.on_dismiss = on_dismiss
        self._acted = False
        self.setFixedWidth(408)
        inner = 408 - 56
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 28, 28, 26)
        layout.setSpacing(0)
        layout.addWidget(label("Timer finished", "h2", align=Qt.AlignmentFlag.AlignHCenter))
        layout.addSpacing(4)
        self.name_label = label(timer.name, "alertTitle", align=Qt.AlignmentFlag.AlignHCenter, wrap=True)
        self.name_label.setObjectName("finished-timer-name")
        layout.addWidget(self.name_label)
        layout.addSpacing(4)
        self.time_label = label("00:00:00", "alertTime", align=Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self.time_label)
        layout.addSpacing(6)
        layout.addWidget(label("Time's up. Your timer has finished.", "secondary", align=Qt.AlignmentFlag.AlignHCenter))
        layout.addSpacing(24)
        self.restart_btn = FluentButton("Restart", theme, icon_name="reset", variant="secondary", height=36, object_name="timer-restart-btn")
        self.dismiss_btn = FluentButton("Dismiss", theme, icon_name="check", variant="accent", height=36, object_name="timer-dismiss-btn")
        self.restart_btn.clicked.connect(self._restart)
        self.dismiss_btn.clicked.connect(self._dismiss)
        layout.addLayout(_buttons_row(inner, self.restart_btn, self.dismiss_btn))
        self.adjustSize()

    def _restart(self) -> None:
        if self._acted:
            return
        self._acted = True
        self.restart_btn.setEnabled(False)
        self.dismiss_btn.setEnabled(False)
        if self.on_restart is not None:
            self.on_restart(self.timer)
        if self.overlay_host is not None:
            self.overlay_host.close_overlay()

    def _dismiss(self) -> None:
        if self._acted:
            return
        self._acted = True
        self.restart_btn.setEnabled(False)
        self.dismiss_btn.setEnabled(False)
        if self.on_dismiss is not None:
            self.on_dismiss(self.timer)
        if self.overlay_host is not None:
            self.overlay_host.close_overlay()
