"""End-to-end GUI tests for the Clock desktop app.

These tests drive the real PySide6 widgets with QTest mouse/key events on the
offscreen platform (no physical display or audio device required).  A dummy
sound backend records what *would* be played so alert loops and chimes can be
asserted deterministically.  The global 33 ms ticker is stopped after startup;
tests call ``MainWindow._main_tick()`` / ``_check_focus()`` explicitly so no
test depends on wall-clock timing races.

Run with:  .venv\\Scripts\\python.exe -m unittest tests.test_gui -v
"""
from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

# Deterministic, headless test environment.  Must be set before importing Qt.
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["WINDOWSCLOCK_REDUCE_MOTION"] = "1"
os.environ["WINDOWSCLOCK_SOUND_BACKEND"] = "dummy"

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtGui import QPalette  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QAbstractButton, QApplication, QLabel, QLineEdit, QWidget  # noqa: E402

from services import time_service as ts  # noqa: E402
from services.alarm_service import ALARM_SOUNDS  # noqa: E402
from services.focus_service import PHASE_FOCUS, PHASE_LONG_BREAK, PHASE_SHORT_BREAK, format_remaining  # noqa: E402
from services.sound_service import SoundService  # noqa: E402
from services.storage import Storage  # noqa: E402
from services.timer_service import FINISHED, IDLE, PAUSED, RUNNING, display_seconds, format_clock  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402
from ui.overlays import (  # noqa: E402
    AlarmEditorCard,
    CompareCard,
    ConfirmCard,
    GoalEditorCard,
    RingingAlarmCard,
    TimerEditorCard,
    TimerFinishedCard,
    WorldAddCard,
)
from ui.pages.world import WorldClockPage  # noqa: E402
from ui.theme import DARK, LIGHT, app_font  # noqa: E402


class ClockGuiTestCase(unittest.TestCase):
    """Fresh window + temporary state file for every test."""

    app: QApplication

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setFont(app_font())

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="wc_gui_")
        self.storage = Storage(Path(self._tmp.name) / "state.json")
        self.sound = SoundService("dummy")
        self.w = MainWindow(storage=self.storage, sound=self.sound)
        self.w.resize(1500, 900)
        self.w.show()
        self.pump(40)
        self.w._ticker.stop()  # manual ticking keeps the tests deterministic
        self.pump(10)

    def tearDown(self) -> None:
        try:
            self.w.close()
            self.w.deleteLater()
            self.pump(20)
        finally:
            self._tmp.cleanup()

    # ------------------------------------------------------------------ helpers
    def pump(self, ms: float = 0) -> None:
        end = time.perf_counter() + ms / 1000.0
        self.app.processEvents()
        while time.perf_counter() < end:
            time.sleep(0.004)
            self.app.processEvents()

    def widget(self, name: str, cls=QWidget, *, root: QWidget | None = None, visible: bool = True):
        parent = root if root is not None else self.w
        matches = parent.findChildren(cls, name)
        if visible:
            matches = [m for m in matches if m.isVisible()]
        self.assertTrue(matches, f"no {'visible ' if visible else ''}{cls.__name__} named {name!r}")
        return matches[0]

    def click(self, target, cls=QAbstractButton) -> None:
        button = target if isinstance(target, QWidget) else self.widget(target, cls)
        self.assertTrue(button.isVisible(), f"{button.objectName()} is not visible")
        self.assertTrue(button.isEnabled(), f"{button.objectName()} is disabled")
        QTest.mouseClick(button, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, button.rect().center())
        self.pump()

    def type_text(self, edit: QLineEdit, text: str) -> None:
        edit.setFocus()
        edit.selectAll()
        QTest.keyClicks(edit, text)
        self.pump()

    def goto(self, key: str) -> None:
        self.w.set_page(key, animate=False)
        self.pump(20)

    def card(self, cls):
        card = self.w.overlay.card
        self.assertIsInstance(card, cls)
        return card

    def force_timer_finish(self, timer_id: str) -> None:
        """Move a running timer's deadline into the past and run one tick."""
        timer = self.w.timer_service.get(timer_id)
        self.assertIsNotNone(timer)
        self.assertEqual(timer.state, RUNNING)
        timer.end_monotonic = time.monotonic() - 0.01
        self.w._main_tick()
        self.pump(5)


# ============================================================================ timers
class TimerGuiTests(ClockGuiTestCase):
    def test_add_edit_delete_and_validation(self):
        w, ts_service = self.w, self.w.timer_service
        overlay = w.overlay
        self.assertEqual(w.current_page_key, "timer")
        self.assertEqual([t.name for t in ts_service.timers], ["1 min", "3 min", "5 min", "10 min"])
        self.assertEqual(len(w.timer_page.cards), 4)
        self.assertIn("Ready", w.timer_page.cards[0].accessibleName())

        # ---- add: custom H/M/S + zero-duration validation
        self.click("add-fab")
        self.assertTrue(overlay.is_open)
        editor = self.card(TimerEditorCard)
        self.assertEqual(editor.name_edit.text(), "Timer (1)")
        self.assertEqual(editor.picker.values, [0, 5, 0])
        editor.picker.set_values([0, 0, 0])
        editor.name_edit.setText("Zero length")
        self.click("timer-save")
        self.assertTrue(overlay.is_open, "invalid timer must not close the editor")
        self.assertEqual(len(ts_service.timers), 4)
        self.assertTrue(editor.error_label.isVisible())
        self.assertIn("longer than zero", editor.error_label.text())

        editor.picker.set_values([1, 2, 3])
        self.assertEqual(editor.duration_seconds(), 3723)
        self.type_text(editor.name_edit, "Tea steep")
        self.assertEqual(editor.name_edit.text(), "Tea steep")
        self.click("timer-save")
        self.assertFalse(overlay.is_open)
        self.assertIsNone(overlay.card)
        self.assertEqual(len(ts_service.timers), 5)
        tea = ts_service.timers[-1]
        self.assertEqual((tea.name, tea.total_ms, tea.remaining_ms, tea.state), ("Tea steep", 3723000, 3723000, IDLE))
        saved = [t for t in self.storage.get("timers") if t["id"] == tea.id]
        self.assertEqual(saved, [{"id": tea.id, "name": "Tea steep", "total_ms": 3723000}])
        self.assertEqual([c.timer_id for c in w.timer_page.cards], [t.id for t in ts_service.timers])
        tea_card = next(c for c in w.timer_page.cards if c.timer_id == tea.id)
        self.assertEqual(tea_card.accessibleName(), "Tea steep, 01:02:03, Ready")

        # ---- edit mode -> pencil opens a prefilled editor
        self.click("edit-fab")
        self.assertTrue(w.timer_page.editing)
        self.assertFalse(tea_card.expand_btn.isVisible())
        self.assertTrue(tea_card.edit_btn.isVisible())
        self.assertTrue(tea_card.delete_btn.isVisible())
        self.click(f"timer-edit-{tea.id}")
        self.assertTrue(overlay.is_open)
        editor = self.card(TimerEditorCard)
        self.assertEqual(editor.name_edit.text(), "Tea steep")
        self.assertEqual(editor.picker.values, [1, 2, 3])
        editor.picker.set_values([0, 10, 0])
        self.type_text(editor.name_edit, "Green tea")
        self.click("timer-save")
        self.assertFalse(overlay.is_open)
        self.assertEqual(len(ts_service.timers), 5, "editing updates a timer instead of adding one")
        self.assertEqual((tea.name, tea.total_ms, tea.remaining_ms, tea.state), ("Green tea", 600000, 600000, IDLE))
        self.assertTrue(w.timer_page.editing, "edit mode stays on after saving")
        tea_card = next(c for c in w.timer_page.cards if c.timer_id == tea.id)
        self.assertEqual(tea_card.accessibleName(), "Green tea, 00:10:00, Ready")
        self.assertTrue(tea_card.edit_btn.isVisible())
        self.assertFalse(tea_card.expand_btn.isVisible())

        # ---- delete from edit mode
        self.click(f"timer-delete-{tea.id}")
        self.assertIsNone(ts_service.get(tea.id))
        self.assertEqual(len(ts_service.timers), 4)
        self.assertEqual([c.timer_id for c in w.timer_page.cards], [t.id for t in ts_service.timers])
        self.assertTrue(w.timer_page.editing)
        self.click("edit-fab")
        self.assertFalse(w.timer_page.editing)
        for card in w.timer_page.cards:
            self.assertTrue(card.expand_btn.isVisible())
            self.assertFalse(card.edit_btn.isVisible())
            self.assertFalse(card.delete_btn.isVisible())

        # ---- cancel discards a new timer
        self.click("add-fab")
        editor = self.card(TimerEditorCard)
        self.type_text(editor.name_edit, "Abandoned")
        editor.picker.set_values([2, 0, 0])
        self.click("timer-cancel")
        self.assertFalse(overlay.is_open)
        self.assertEqual(len(ts_service.timers), 4)
        self.assertNotIn("Abandoned", [t.name for t in ts_service.timers])

    def test_start_pause_resume_reset_and_finished_alert(self):
        w, snd, overlay = self.w, self.sound, self.w.overlay
        ts_service = w.timer_service
        first = ts_service.timers[0]
        second = ts_service.timers[1]

        # ---- start / pause / resume / reset on the card's real hit buttons
        self.click(f"timer-play-{first.id}")
        self.assertEqual(first.state, RUNNING)
        self.assertEqual(self.widget(f"timer-play-{first.id}").accessibleName(), "Pause timer")
        self.pump(80)
        w._main_tick()
        self.assertLess(first.remaining_ms, first.total_ms)
        self.assertGreater(first.remaining_ms, 0)
        card = next(c for c in w.timer_page.cards if c.timer_id == first.id)
        self.assertEqual(card.accessibleName(), f"1 min, {format_clock(display_seconds(first.remaining_ms))}, Running")

        self.click(f"timer-play-{first.id}")
        self.assertEqual(first.state, PAUSED)
        frozen = first.remaining_ms
        self.pump(70)
        w._main_tick()
        self.assertEqual(first.remaining_ms, frozen, "paused timer must not lose time")
        self.assertTrue(card.reset_btn.isEnabled())
        self.assertEqual(card.accessibleName(), f"1 min, {format_clock(display_seconds(frozen))}, Paused")

        self.click(f"timer-play-{first.id}")
        self.assertEqual(first.state, RUNNING)
        self.pump(60)
        w._main_tick()
        self.assertLess(first.remaining_ms, frozen, "resumed timer continues from where it paused")
        self.assertGreater(first.remaining_ms, 0)

        self.click(f"timer-reset-{first.id}")
        self.assertEqual((first.state, first.remaining_ms), (IDLE, first.total_ms))
        self.assertFalse(card.reset_btn.isEnabled())
        self.assertEqual(card.accessibleName(), "1 min, 00:01:00, Ready")

        # ---- forced finish -> looping bell + non-dismissible alert
        self.click(f"timer-play-{second.id}")
        self.force_timer_finish(second.id)
        self.assertEqual((second.state, second.remaining_ms), (FINISHED, 0))
        self.assertEqual(w._current_alert, ("timer", second.id))
        self.assertTrue(overlay.is_open)
        self.assertFalse(overlay.dismissible)
        finished = self.card(TimerFinishedCard)
        self.assertEqual(finished.name_label.text(), "3 min")
        self.assertEqual(finished.time_label.text(), "00:00:00")
        self.assertEqual(snd.current_alert, "timer_bell.wav")
        self.assertEqual(snd.alert_history[-1], ("timer_bell.wav", True))
        self.assertEqual(snd.debug_status()["alert"], "playing")

        # A ringing timer cannot be dismissed with Esc, a scrim click or cancel().
        QTest.keyClick(overlay, Qt.Key.Key_Escape)
        QTest.mouseClick(overlay, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(6, 6))
        self.pump(20)
        self.assertFalse(overlay.cancel())
        w._pump_alerts()
        self.assertTrue(overlay.is_open)
        self.assertEqual(w._current_alert, ("timer", second.id))
        self.assertIs(overlay.card, finished)

        # ---- Restart: sound stops, timer runs again from full duration
        self.click("timer-restart-btn")
        self.assertFalse(overlay.is_open)
        self.assertIsNone(w._current_alert)
        self.assertEqual(second.state, RUNNING)
        self.assertEqual(second.remaining_ms, second.total_ms)
        self.assertIsNone(snd.current_alert)
        self.assertEqual(snd.debug_status()["alert"], "stopped")

        # ---- second finish, then Dismiss: timer resets to idle
        self.force_timer_finish(second.id)
        self.assertEqual(w._current_alert, ("timer", second.id))
        self.assertIsInstance(overlay.card, TimerFinishedCard)
        self.assertEqual(snd.alert_history, [("timer_bell.wav", True), ("timer_bell.wav", True)])
        self.assertEqual(snd.debug_status()["alert"], "playing")
        self.click("timer-dismiss-btn")
        self.assertFalse(overlay.is_open)
        self.assertIsNone(w._current_alert)
        self.assertEqual((second.state, second.remaining_ms), (IDLE, second.total_ms))
        self.assertEqual(snd.debug_status()["alert"], "stopped")
        self.assertEqual(snd.alert_history, [("timer_bell.wav", True), ("timer_bell.wav", True)])

        # A finished timer left alone does not re-alert on later ticks.
        w._main_tick()
        w._main_tick()
        self.assertIsNone(w._current_alert)
        self.assertFalse(overlay.is_open)

    def test_simultaneous_timer_alerts_queue(self):
        w, snd, overlay = self.w, self.sound, self.w.overlay
        first, second = w.timer_service.timers[0], w.timer_service.timers[1]
        for timer in (first, second):
            self.click(f"timer-play-{timer.id}")
        now = time.monotonic()
        first.end_monotonic = now - 0.02
        second.end_monotonic = now - 0.02
        w._main_tick()
        # The first finished timer is shown immediately, the second waits.
        self.assertEqual(w._current_alert, ("timer", first.id))
        self.assertEqual([t.id for t in (first, second) if t.state == FINISHED], [first.id, second.id])
        finished = self.card(TimerFinishedCard)
        self.assertEqual(finished.name_label.text(), "1 min")

        self.click("timer-dismiss-btn")
        self.assertEqual(w._current_alert, ("timer", second.id))
        self.assertTrue(overlay.is_open)
        self.assertIsInstance(overlay.card, TimerFinishedCard)
        self.assertEqual(overlay.card.name_label.text(), "3 min")
        self.assertEqual((first.state, first.remaining_ms), (IDLE, first.total_ms))
        self.assertEqual(snd.debug_status()["alert"], "playing")

        self.click("timer-dismiss-btn")
        self.assertIsNone(w._current_alert)
        self.assertFalse(overlay.is_open)
        self.assertEqual((second.state, second.remaining_ms), (IDLE, second.total_ms))
        self.assertEqual(snd.debug_status()["alert"], "stopped")
        self.assertEqual([entry for entry in snd.alert_history if entry == ("timer_bell.wav", True)], [("timer_bell.wav", True)] * 2)

    def test_expanded_timer_view(self):
        w = self.w
        timer = w.timer_service.timers[2]
        overlay = w.overlay

        self.click(f"timer-expand-{timer.id}")
        view = w._expanded_view
        self.assertIsNotNone(view)
        self.assertTrue(view.isVisible())
        self.assertTrue(w.titlebar.expanded)
        self.assertEqual(view.toggle_btn.accessibleName(), "Start timer")
        self.assertFalse(view.reset_btn.isEnabled())
        self.assertEqual((view.toggle_btn.objectName(), view.reset_btn.objectName(), view.restore_btn.objectName()), ("expanded-toggle", "expanded-reset", "expanded-restore"))

        # Start from the expanded controls.
        self.click("expanded-toggle")
        self.assertEqual(timer.state, RUNNING)
        self.assertEqual(view.toggle_btn.accessibleName(), "Pause timer")
        self.assertTrue(view.reset_btn.isEnabled())
        self.pump(70)
        w._main_tick()
        self.assertLess(timer.remaining_ms, timer.total_ms)
        self.assertFalse(overlay.is_open)

        # Reset returns the timer to idle without leaving expanded view.
        self.click("expanded-reset")
        self.assertEqual((timer.state, timer.remaining_ms), (IDLE, timer.total_ms))
        self.assertEqual(view.toggle_btn.accessibleName(), "Start timer")
        self.assertFalse(view.reset_btn.isEnabled())
        self.assertIs(w._expanded_view, view)

        # Start again and leave with the restore button; timer keeps running.
        self.click("expanded-toggle")
        self.assertEqual(timer.state, RUNNING)
        self.click("expanded-restore")
        self.assertIsNone(w._expanded_view)
        self.assertFalse(w.titlebar.expanded)
        self.assertEqual(timer.state, RUNNING)
        card = next(c for c in w.timer_page.cards if c.timer_id == timer.id)
        self.assertEqual(self.widget(f"timer-play-{timer.id}").accessibleName(), "Pause timer")
        self.assertTrue(card.reset_btn.isEnabled())

        # Reset from the card while the (removed) expanded view is closed.
        self.click(f"timer-reset-{timer.id}")
        self.assertEqual((timer.state, timer.remaining_ms), (IDLE, timer.total_ms))

        # Esc on the expanded view closes it as well.
        self.click(f"timer-expand-{timer.id}")
        view = w._expanded_view
        self.assertIsNotNone(view)
        QTest.keyClick(view, Qt.Key.Key_Escape)
        self.pump(20)
        self.assertIsNone(w._expanded_view)
        self.assertFalse(w.titlebar.expanded)

        # Changing pages closes an open expanded view.
        self.click(f"timer-expand-{timer.id}")
        self.assertIsNotNone(w._expanded_view)
        self.goto("alarm")
        self.assertIsNone(w._expanded_view)
        self.assertFalse(w.titlebar.expanded)
        self.assertEqual(w.current_page_key, "alarm")


# ============================================================================ alarms
class AlarmGuiTests(ClockGuiTestCase):
    def test_add_edit_toggle_delete_and_day_chips(self):
        w, snd = self.w, self.sound
        overlay = w.overlay
        asvc = w.alarm_service
        self.goto("alarm")
        page = w.alarm_page
        self.assertEqual(asvc.alarms, [])
        self.assertEqual(page.cards, {})
        self.assertTrue(page.empty.isVisible(), "empty state should greet a first-time user")

        # ---- add through the real editor widgets
        self.click("add-fab")
        self.assertTrue(overlay.is_open)
        editor = self.card(AlarmEditorCard)
        self.assertEqual(editor.name_edit.text(), "Alarm (1)")
        self.assertFalse(editor.repeat_check.isChecked())
        self.assertFalse(any(c.isChecked() for c in editor.day_chips))
        self.assertEqual(editor.sound_select.value, "Chimes")
        self.assertEqual(editor.sound_select.options, list(ALARM_SOUNDS))
        self.assertEqual(editor.preview_btn.objectName(), "alarm-preview")
        self.assertEqual(editor.preview_btn.accessibleName(), "Preview alarm sound")

        # Picker columns are zero-based indices: hour 1..12 -> 0..11, minutes, AM=0 / PM=1.
        editor.picker.set_values([5, 45, 1], emit=True)
        self.type_text(editor.name_edit, "Evening walk")
        self.assertEqual(editor.picker.value_text(), "06:45 PM")
        self.assertEqual(editor.picker.accessibleName(), "Alarm time 6:45 PM")

        # Repeat selects every day; chips toggle individually.
        self.click("alarm-repeat")
        self.assertTrue(editor.repeat_check.isChecked())
        self.assertEqual(len(editor.day_chips), 7)
        self.assertTrue(all(c.isChecked() for c in editor.day_chips))
        self.click("day-chip-6")  # Sunday
        self.click("day-chip-5")  # Saturday
        self.assertFalse(editor.day_chips[0].isChecked())
        self.assertFalse(editor.day_chips[6].isChecked())
        self.assertEqual([c.weekday for c in editor.day_chips if c.isChecked()], [0, 1, 2, 3, 4])

        # Sound selection previews, explicit preview plays, saving stops it.
        editor.sound_select.set_value("Sunrise", emit=True)
        self.pump()
        self.assertEqual(snd.chime_history[-1], "alarm_sunrise.wav")
        self.assertEqual(snd.debug_status()["chime"], "playing")
        self.click("alarm-preview")
        self.assertEqual(len(snd.chime_history), 2)
        self.assertEqual(snd.chime_history, ["alarm_sunrise.wav", "alarm_sunrise.wav"])
        editor.snooze_select.set_value("15 minutes", emit=True)

        self.click("alarm-save")
        self.assertFalse(overlay.is_open)
        self.assertEqual(snd.debug_status()["chime"], "stopped", "closing the editor stops preview audio")
        self.assertEqual(len(asvc.alarms), 1)
        alarm = asvc.alarms[0]
        self.assertEqual((alarm.hour, alarm.minute, alarm.label), (18, 45, "Evening walk"))
        self.assertTrue(alarm.enabled and alarm.repeat)
        self.assertEqual(alarm.active_days(), [0, 1, 2, 3, 4])
        self.assertEqual(alarm.repeat_text(), "Weekdays")
        self.assertEqual((alarm.sound, alarm.snooze_minutes), ("Sunrise", 15))
        self.assertIsNotNone(alarm.next_fire)
        self.assertEqual(list(page.cards), [alarm.id])
        self.assertFalse(page.empty.isVisible())
        card = page.cards[alarm.id]
        self.assertIn("Evening walk", card.accessibleName())
        self.assertIn("6:45 PM", card.accessibleName())
        self.assertIn("Weekdays", card.accessibleName())
        self.assertEqual(card.status_text, asvc.time_until_text(alarm))
        saved = self.storage.get("alarms")
        self.assertEqual(len(saved), 1)
        self.assertEqual((saved[0]["label"], saved[0]["repeat_days"], saved[0]["sound"], saved[0]["snooze_minutes"]), ("Evening walk", [0, 1, 2, 3, 4], "Sunrise", 15))

        # ---- clicking the card (not its switch) opens a prefilled editor
        QTest.mouseClick(card, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(80, 150))
        self.pump()
        self.assertTrue(overlay.is_open, "pressing an alarm card should open it for editing")
        editor = self.card(AlarmEditorCard)
        self.assertEqual(editor.name_edit.text(), "Evening walk")
        self.assertEqual(editor.picker.values, [5, 45, 1])
        self.assertEqual(editor.picker.value_text(), "06:45 PM")
        self.assertTrue(editor.repeat_check.isChecked())
        self.assertEqual([c.weekday for c in editor.day_chips if c.isChecked()], [0, 1, 2, 3, 4])
        self.assertEqual(editor.sound_select.value, "Sunrise")
        self.assertEqual(editor.snooze_select.value, "15 minutes")

        # Edit time/name, turn repeat off, change sound + snooze.
        editor.picker.set_values([6, 30, 0])
        self.assertEqual(editor.picker.value_text(), "07:30 AM")
        self.type_text(editor.name_edit, "Morning walk")
        self.click("alarm-repeat")
        self.assertFalse(editor.repeat_check.isChecked())
        self.assertFalse(any(c.isChecked() for c in editor.day_chips), "turning repeat off clears every day")
        editor.sound_select.set_value("Classic", emit=True)
        editor.snooze_select.set_value("10 minutes", emit=True)
        self.click("alarm-save")
        self.assertFalse(overlay.is_open)
        self.assertEqual(len(asvc.alarms), 1, "editing updates the existing alarm")
        self.assertEqual((alarm.hour, alarm.minute, alarm.label), (7, 30, "Morning walk"))
        self.assertFalse(alarm.repeat)
        self.assertEqual(alarm.repeat_days, [])
        self.assertEqual(alarm.repeat_text(), "Once")
        self.assertEqual((alarm.sound, alarm.snooze_minutes), ("Classic", 10))
        self.assertEqual(alarm.display_time() + " " + alarm.period(), "7:30 AM")
        self.assertEqual(list(page.cards), [alarm.id])
        card = page.cards[alarm.id]
        self.assertEqual(card.status_text, asvc.time_until_text(alarm))

        # ---- enable / disable with the painted switch
        self.assertTrue(card.toggle.isChecked())
        self.click(f"alarm-toggle-{alarm.id}")
        self.assertFalse(alarm.enabled)
        self.assertIsNone(alarm.next_fire)
        self.assertFalse(card.toggle.isChecked())
        self.assertEqual(card.status_text, "Off")
        self.assertIn("Disable" if alarm.enabled else "Enable", card.toggle.accessibleName())
        self.assertEqual(self.storage.get("alarms")[0]["enabled"], False)

        self.click(f"alarm-toggle-{alarm.id}")
        self.assertTrue(alarm.enabled)
        self.assertIsNotNone(alarm.next_fire)
        self.assertTrue(card.toggle.isChecked())
        self.assertEqual(card.status_text, asvc.time_until_text(alarm))
        self.assertTrue(card.toggle.accessibleName().startswith("Disable alarm Morning walk"))

        # ---- delete through edit mode -> confirmation dialog
        self.click("edit-fab")
        self.assertTrue(page.editing)
        self.assertTrue(card.delete_btn.isVisible())
        self.click(f"alarm-delete-{alarm.id}")
        self.assertTrue(overlay.is_open)
        confirm = self.card(ConfirmCard)
        self.assertEqual(confirm.confirm_btn.text(), "Delete")
        self.assertIsNotNone(asvc.get(alarm.id), "nothing is deleted until confirmed")
        self.click("confirm-cancel")
        self.assertFalse(overlay.is_open)
        self.assertIsNotNone(asvc.get(alarm.id))
        self.assertTrue(card.delete_btn.isVisible(), "edit mode persists after cancelling the dialog")

        self.click(f"alarm-delete-{alarm.id}")
        self.assertIsInstance(overlay.card, ConfirmCard)
        self.click("confirm-ok")
        self.assertFalse(overlay.is_open)
        self.assertIsNone(asvc.get(alarm.id))
        self.assertEqual(asvc.alarms, [])
        self.assertEqual(page.cards, {})
        self.assertTrue(page.empty.isVisible())
        self.assertEqual(self.storage.get("alarms"), [])
        self.assertTrue(page.editing, "edit mode remains active for the rebuilt grid")
        self.click("edit-fab")
        self.assertFalse(page.editing)

    def test_ringing_alarm_snooze_dismiss_and_preemption(self):
        w, snd = self.w, self.sound
        overlay = w.overlay
        asvc = w.alarm_service
        self.goto("alarm")
        page = w.alarm_page
        repeating = asvc.add_alarm(6, 0, "Morning stretch", repeat=True, repeat_days=[0, 1, 2, 3, 4, 5, 6], sound="Sunrise", snooze_minutes=15)
        one_time = asvc.add_alarm(8, 0, "Take medicine", repeat=False, sound="Classic", snooze_minutes=5)
        page.build_cards()
        page.refresh_from_service()
        self.assertEqual(set(page.cards), {repeating.id, one_time.id})

        # ---- repeating alarm rings: looping Sunrise sound, Snooze 15 min
        repeating.next_fire = datetime.now().astimezone() - timedelta(seconds=1)
        w._check_alarms()
        self.assertIn(repeating.id, asvc.ringing)
        self.assertEqual(w._current_alert, None, "alarm is queued until alerts are pumped")
        w._pump_alerts()
        self.pump(10)
        self.assertEqual(w._current_alert, ("alarm", repeating.id))
        self.assertTrue(overlay.is_open)
        self.assertFalse(overlay.dismissible)
        ring = self.card(RingingAlarmCard)
        self.assertEqual(ring.time_label.text(), "6:00 AM")
        self.assertEqual(ring.label_widget.text(), "Morning stretch")
        self.assertIn("Every day", ring.info_label.text())
        self.assertIn("Sunrise sound", ring.info_label.text())
        self.assertEqual(ring.snooze_btn.text(), "Snooze 15 min")
        self.assertEqual(snd.current_alert, "alarm_sunrise.wav")
        self.assertEqual(snd.alert_history[-1], ("alarm_sunrise.wav", True))
        self.assertEqual(snd.debug_status()["alert"], "playing")
        self.assertTrue(repeating.enabled, "a repeating alarm stays enabled while ringing")
        self.assertGreater(repeating.next_fire, datetime.now().astimezone())
        self.assertEqual(page.cards[repeating.id].status_text, "Ringing")
        # Non-dismissible: keyboard / scrim cannot silence an alarm.
        QTest.keyClick(overlay, Qt.Key.Key_Escape)
        QTest.mouseClick(overlay, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(4, 4))
        self.pump(20)
        self.assertFalse(overlay.cancel())
        self.assertEqual(w._current_alert, ("alarm", repeating.id))
        self.assertTrue(overlay.is_open)

        # ---- Snooze: sound stops, alarm is re-armed for +15 minutes
        before = time.time()
        self.click("alarm-snooze-btn")
        self.assertFalse(overlay.is_open)
        self.assertIsNone(w._current_alert)
        self.assertEqual(snd.debug_status()["alert"], "stopped")
        self.assertIsNone(snd.current_alert)
        self.assertNotIn(repeating.id, asvc.ringing)
        self.assertTrue(repeating.enabled)
        self.assertIsNotNone(repeating.snooze_until)
        self.assertGreaterEqual(repeating.snooze_until, before + 15 * 60 - 1)
        self.assertLessEqual(repeating.snooze_until, time.time() + 15 * 60 + 1)
        self.assertEqual(repeating.next_fire, datetime.fromtimestamp(repeating.snooze_until, tz=repeating.next_fire.tzinfo))
        self.assertTrue(page.cards[repeating.id].status_text.startswith("Snoozed"))
        self.assertEqual(self.storage.get("alarms")[0]["snooze_until"], repeating.snooze_until)

        # ---- snoozed alarm rings again; Dismiss leaves a repeating alarm armed
        repeating.next_fire = datetime.now().astimezone() - timedelta(seconds=1)
        w._check_alarms()
        w._pump_alerts()
        self.assertEqual(w._current_alert, ("alarm", repeating.id))
        self.assertIsNone(repeating.snooze_until, "snooze marker clears when it rings again")
        self.assertTrue(repeating.enabled)
        self.assertEqual(snd.debug_status()["alert"], "playing")
        self.click("alarm-dismiss-btn")
        self.assertFalse(overlay.is_open)
        self.assertIsNone(w._current_alert)
        self.assertEqual(snd.debug_status()["alert"], "stopped")
        self.assertNotIn(repeating.id, asvc.ringing)
        self.assertTrue(repeating.enabled)
        self.assertEqual(repeating.snooze_until, None)
        self.assertGreater(repeating.next_fire, datetime.now().astimezone())
        self.assertNotEqual(page.cards[repeating.id].status_text, "Ringing")

        # ---- one-time alarm rings with its own sound and turns itself off
        one_time.next_fire = datetime.now().astimezone() - timedelta(seconds=1)
        w._check_alarms()
        w._pump_alerts()
        self.assertEqual(w._current_alert, ("alarm", one_time.id))
        ring = self.card(RingingAlarmCard)
        self.assertEqual(ring.time_label.text(), "8:00 AM")
        self.assertEqual(ring.label_widget.text(), "Take medicine")
        self.assertIn("Once", ring.info_label.text())
        self.assertIn("Classic sound", ring.info_label.text())
        self.assertEqual(ring.snooze_btn.text(), "Snooze 5 min")
        self.assertEqual(snd.current_alert, "alarm_classic.wav")
        self.assertFalse(one_time.enabled, "a fired one-time alarm switches off")
        self.assertIsNone(one_time.next_fire)
        self.assertFalse(page.cards[one_time.id].toggle.isChecked())
        self.assertEqual(page.cards[one_time.id].status_text, "Ringing")
        self.click("alarm-dismiss-btn")
        self.assertFalse(overlay.is_open)
        self.assertIsNone(w._current_alert)
        self.assertEqual(snd.debug_status()["alert"], "stopped")
        self.assertNotIn(one_time.id, asvc.ringing)
        self.assertFalse(one_time.enabled)
        self.assertIsNone(one_time.next_fire)
        self.assertEqual(page.cards[one_time.id].status_text, "Off")

        # ---- an alert pre-empts an open dismissible editor on the next tick
        self.click("add-fab")
        self.assertIsInstance(overlay.card, AlarmEditorCard)
        self.assertTrue(overlay.is_open)
        repeating.next_fire = datetime.now().astimezone() - timedelta(seconds=1)
        w._check_alarms()
        w._pump_alerts()  # closes the dismissible editor first
        self.assertFalse(overlay.is_open, "editor is dismissed so the ringing alert can take over")
        self.assertIsNone(w._current_alert)
        self.assertIsNone(page._editor)
        w._pump_alerts()  # next pump shows the alarm
        self.assertEqual(w._current_alert, ("alarm", repeating.id))
        self.assertIsInstance(overlay.card, RingingAlarmCard)
        self.assertFalse(overlay.dismissible)
        self.assertEqual(snd.debug_status()["alert"], "playing")
        self.assertEqual(len(asvc.alarms), 2, "the abandoned add-alarm editor did not create an alarm")

        # Last ringing alarm can be dismissed once more; nothing stays looping.
        self.click("alarm-dismiss-btn")
        self.assertIsNone(w._current_alert)
        self.assertEqual(snd.debug_status()["alert"], "stopped")
        # Sunrise rang three times (first ring, post-snooze ring, and after pre-empting the editor).
        self.assertEqual(len([h for h in snd.alert_history if h == ("alarm_sunrise.wav", True)]), 3)
        self.assertEqual([h for h in snd.alert_history if h == ("alarm_classic.wav", True)], [("alarm_classic.wav", True)])


# ============================================================================ stopwatch
class StopwatchGuiTests(ClockGuiTestCase):
    def test_start_laps_stop_resume_reset(self):
        w, snd = self.w, self.sound
        self.goto("stopwatch")
        page = w.stopwatch_page
        # Deterministic millisecond clock for the stopwatch service.
        now = [100.0]
        page.service._clock = lambda: now[0]
        self.assertFalse(page.service.running)
        self.assertEqual(page.face.accessibleName(), "Elapsed time 00:00:00.00")
        self.assertEqual(self.widget("stopwatch-toggle").accessibleName(), "Start stopwatch")
        self.assertFalse(self.widget("stopwatch-lap").isEnabled())
        self.assertFalse(self.widget("stopwatch-reset").isEnabled())
        self.assertFalse(page.laps_scroll.isVisible())

        self.click("stopwatch-toggle")
        self.assertTrue(page.service.running)
        self.assertEqual(page.toggle_btn.icon_name, "pause")
        self.assertEqual(page.toggle_btn.accessibleName(), "Stop stopwatch")
        self.assertTrue(page.lap_btn.isEnabled())
        self.assertTrue(page.reset_btn.isEnabled(), "Reset is available immediately after starting")
        self.assertTrue(self.widget("stopwatch-lap").isEnabled())  # lap enabled while running

        # Elapsed time advances continuously and the face follows it.
        now[0] = 101.2
        self.pump(45)
        self.assertAlmostEqual(page.service.elapsed(), 1.2, places=6)
        self.assertEqual(page.face.accessibleName(), "Elapsed time 00:00:01.20")

        # Lap 1 = 1.20 s
        self.click("stopwatch-lap")
        self.assertEqual(len(page.service.laps), 1)
        first_lap = page.service.laps[0]
        self.assertEqual(first_lap.number, 1)
        self.assertAlmostEqual(first_lap.lap_time, 1.2)
        self.assertAlmostEqual(first_lap.total, 1.2)
        self.assertEqual(page.service.best_worst_numbers(), (None, None))
        self.assertTrue(page.laps_scroll.isVisible())
        self.assertIn("Lap 1, lap time 00:00:01.20, total time 00:00:01.20", page.lap_list.accessibleName())

        # Lap 2 is slower -> lap 1 fastest (green), lap 2 slowest (red) in newest-first order.
        now[0] = 103.0
        self.pump(30)
        self.click("stopwatch-lap")
        self.assertEqual(page.service.best_worst_numbers(), (1, 2))
        self.assertEqual(len(page.service.laps), 2)
        second_lap = page.service.laps[1]
        self.assertEqual(second_lap.number, 2)
        self.assertAlmostEqual(second_lap.lap_time, 1.8)
        self.assertAlmostEqual(second_lap.total, 3.0)
        self.assertEqual([lap.number for lap in page.lap_list._laps], [2, 1])
        self.assertEqual((page.lap_list._fastest, page.lap_list._slowest), (1, 2))
        self.assertIn("Lap 2, lap time 00:00:01.80, total time 00:00:03.00", page.lap_list.accessibleName())
        self.assertIn("Lap 1, lap time 00:00:01.20, total time 00:00:01.20", page.lap_list.accessibleName())

        # Stop freezes elapsed time even while the fake clock advances.
        now[0] = 103.5
        self.pump(25)
        self.click("stopwatch-toggle")
        self.assertFalse(page.service.running)
        self.assertFalse(page._runner.isActive())
        frozen = page.service.elapsed()
        self.assertAlmostEqual(frozen, 3.5)
        self.assertEqual(page.toggle_btn.icon_name, "play")
        self.assertEqual(page.toggle_btn.accessibleName(), "Resume stopwatch")
        now[0] = 109.0
        self.pump(45)
        self.assertAlmostEqual(page.service.elapsed(), frozen, places=6)
        self.assertEqual(page.face.accessibleName(), "Elapsed time 00:00:03.50")
        self.assertFalse(page.lap_btn.isEnabled())
        self.assertTrue(page.reset_btn.isEnabled())

        # Resume continues from the frozen value.
        self.click("stopwatch-toggle")
        self.assertTrue(page.service.running)
        self.assertTrue(page._runner.isActive())
        self.assertEqual(page.toggle_btn.accessibleName(), "Stop stopwatch")
        # Resume restarts from the frozen value at the fake clock's current reading (109.0).
        now[0] = 109.4
        self.pump(35)
        self.assertAlmostEqual(page.service.elapsed(), frozen + 0.4)
        self.assertEqual(page.face.accessibleName(), "Elapsed time 00:00:03.90")
        now[0] = 111.0
        self.pump(35)
        self.assertEqual(page.service.elapsed(), 5.5)
        self.assertEqual(page.face.accessibleName(), "Elapsed time 00:00:05.50")

        # Reset while running clears laps, elapsed time and hides the lap table.
        self.click("stopwatch-reset")
        self.assertFalse(page.service.running)
        self.assertFalse(page._runner.isActive())
        self.assertEqual(page.service.elapsed(), 0.0)
        self.assertEqual(page.service.laps, [])
        self.assertFalse(page.laps_scroll.isVisible())
        self.assertEqual(page.lap_list.accessibleName(), "No laps recorded")
        self.assertEqual(page.toggle_btn.accessibleName(), "Start stopwatch")
        self.assertEqual(page.face.accessibleName(), "Elapsed time 00:00:00.00")
        self.assertFalse(page.lap_btn.isEnabled())
        self.assertFalse(page.reset_btn.isEnabled())
        # No audio was involved in stopwatch operation.
        self.assertEqual(snd.debug_status()["alert"], "stopped")


# ============================================================================ world clock
class WorldClockGuiTests(ClockGuiTestCase):
    def test_defaults_add_compare_remove_and_persistence(self):
        w, overlay = self.w, self.w.overlay
        self.goto("world")
        page = w.world_page
        self.assertEqual([c.id for c in page.cities], list(ts.DEFAULT_CLOCK_IDS))
        self.assertEqual([c.display_name for c in page.cities], ["Redmond, WA, USA", "New York, NY, USA", "London, UK", "Tokyo, Japan"])
        self.assertEqual(len(page.rows), 5)
        self.assertTrue(page._timer.isActive())
        for city, row in zip(page.cities, page.rows[:4]):
            self.assertFalse(row.is_local)
            self.assertEqual(row.label_text, city.display_name)
            self.assertRegex(row.time_text, r"^\d{1,2}:\d{2} (AM|PM)$")
            self.assertEqual(row.time_text, ts.format_time(row._dt))
            self.assertRegex(row.detail_text, r"^\d{1,2}/\d{1,2}/\d{4}, ((\+|-)\d+ (hour|minute)s?( \d+ minutes?)?|same time)$")
            self.assertEqual(row.accessibleName(), f"{row.label_text}, {row.time_text}, {row.detail_text}")
            self.assertIsNotNone(row.remove_btn)
            self.assertFalse(row.remove_btn.isVisible())
        local = page.rows[-1]
        self.assertTrue(local.is_local)
        self.assertIsNone(local.remove_btn)
        self.assertEqual(local.label_text, "Local time")
        self.assertEqual(local.time_text, ts.format_time(ts.local_datetime()))
        self.assertRegex(local.detail_text, r"^\d{1,2}/\d{1,2}/\d{4}$")
        self.assertEqual(len(page.map._pins), 4)
        self.assertEqual(page.map._pins, [(float(c.lat), float(c.lon)) for c in page.cities])

        # ---- search dialog: validation, empty and no-match messages
        self.click("add-fab")
        self.assertTrue(overlay.is_open)
        add_card = self.card(WorldAddCard)
        self.assertEqual(add_card.search.text(), "")
        self.assertFalse(add_card.suggestions.isVisible())
        self.click("world-add")
        self.assertTrue(overlay.is_open)
        self.assertTrue(add_card.error_label.isVisible())
        self.assertIn("Type a city or country", add_card.error_label.text())
        QTest.keyClicks(add_card.search, "zzzz")
        self.pump(10)
        self.assertFalse(add_card.suggestions.isVisible())
        self.assertTrue(add_card.error_label.isVisible())
        self.assertIn("No matching locations", add_card.error_label.text())
        self.assertEqual(page.cities and len(page.cities), 4)
        add_card.search.clear()
        self.pump(10)
        self.assertFalse(add_card.error_label.isVisible())

        # ---- search results, duplicate rejection, picking with a real mouse click
        QTest.keyClicks(add_card.search, "Tokyo")
        self.pump(10)
        self.assertTrue(add_card.suggestions.isVisible())
        texts = [add_card.suggestions.item(i).text() for i in range(add_card.suggestions.count())]
        self.assertIn("Tokyo", texts[0])
        self.assertTrue(any("Osaka" in t for t in texts), texts)
        self.assertEqual(add_card._results[0].id, "tokyo")
        QTest.keyClick(add_card.search, Qt.Key.Key_Return)
        self.pump(20)
        self.assertTrue(overlay.is_open, "adding a duplicate keeps the dialog open")
        self.assertIn("already on your clock", add_card.error_label.text())
        self.assertEqual(len(page.cities), 4)
        osaka_index = next(i for i, c in enumerate(add_card._results) if c.id == "osaka")
        osaka_item = add_card.suggestions.item(osaka_index)
        rect = add_card.suggestions.visualItemRect(osaka_item)
        self.assertTrue(rect.isValid())
        QTest.mouseClick(add_card.suggestions.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, rect.center())
        self.pump(10)
        self.assertIs(add_card.selected_city, ts.get_city("osaka"))
        self.assertEqual(add_card.search.text(), "Osaka, Japan")
        self.assertFalse(add_card.suggestions.isVisible())
        self.assertFalse(add_card.error_label.isVisible())
        self.click("world-add")
        self.assertFalse(overlay.is_open)
        self.assertEqual([c.id for c in page.cities], ["redmond", "new_york", "london", "tokyo", "osaka"])
        self.assertEqual(self.storage.get("world_cities"), ["redmond", "new_york", "london", "tokyo", "osaka"])
        self.assertEqual(len(page.rows), 6)
        self.assertEqual(page.rows[4].label_text, "Osaka, Japan")
        self.assertRegex(page.rows[4].detail_text, r"^\d{1,2}/\d{1,2}/\d{4}, (\+|-)\d+ (hour|minute)")
        self.assertEqual(len(page.map._pins), 5)

        # ---- Enter on the search field adds the first result
        self.click("add-fab")
        add_card = self.card(WorldAddCard)
        QTest.keyClicks(add_card.search, "Paris")
        self.pump(10)
        self.assertEqual(add_card._results[0].id, "paris")
        QTest.keyClick(add_card.search, Qt.Key.Key_Return)
        self.pump(20)
        self.assertFalse(overlay.is_open)
        self.assertEqual([c.id for c in page.cities][-2:], ["osaka", "paris"])
        self.assertEqual(self.storage.get("world_cities"), ["redmond", "new_york", "london", "tokyo", "osaka", "paris"])
        self.assertEqual(len(page.rows), 7)
        self.assertEqual(page.rows[5].label_text, "Paris, France")
        self.assertEqual(page.rows[-1].label_text, "Local time")
        self.assertEqual(len(page.map._pins), 6)

        # ---- duplicate again, then cancel with the real button
        self.click("add-fab")
        add_card = self.card(WorldAddCard)
        self.type_text(add_card.search, "Paris")
        QTest.keyClick(add_card.search, Qt.Key.Key_Return)
        self.pump(10)
        self.assertTrue(overlay.is_open)
        self.assertEqual(add_card.error_label.text(), "Paris, France is already on your clock.")
        self.assertEqual(len(page.cities), 6)
        self.click("world-cancel")
        self.assertFalse(overlay.is_open)
        self.assertEqual(len(page.cities), 6)

        # ---- compare clocks dialog
        self.click("compare-fab")
        self.assertTrue(overlay.is_open)
        compare = self.card(CompareCard)
        labels = [c.display_name for c in page.cities] + ["Local time"]
        self.assertEqual(compare.select_a.options, labels)
        self.assertEqual(compare.select_b.options, labels)
        self.assertEqual(compare.select_a.value, "Redmond, WA, USA")
        self.assertEqual(compare.select_b.value, "Local time")
        self.assertRegex(compare.time_a.text(), r"^\d{1,2}:\d{2} (AM|PM)$")
        self.assertRegex(compare.time_b.text(), r"^\d{1,2}:\d{2} (AM|PM)$")
        self.assertRegex(compare.date_a.text(), r"^\d{1,2}/\d{1,2}/\d{4}$")
        now_utc = datetime.now(timezone.utc)
        redmond_dt = ts.city_datetime(ts.get_city("redmond"), now_utc)
        local_dt = ts.local_datetime(now_utc)
        self.assertEqual(compare.time_a.text(), ts.format_time(redmond_dt))
        self.assertEqual(compare.time_b.text(), ts.format_time(local_dt))

        def expected_text(a: str, b: str, dt_a: datetime, dt_b: datetime) -> str:
            diff = ts.difference_minutes(dt_a, dt_b)
            if diff == 0:
                return f"{a} and {b} show the same time."
            if diff > 0:
                return f"{a} is {ts.describe_difference(dt_a, dt_b).replace(' ahead', ' ahead of')} {b}."
            return f"{a} is {ts.describe_difference(dt_a, dt_b)} {b}."

        if ts.difference_minutes(redmond_dt, local_dt) == 0:
            self.assertEqual(compare.diff_label.text(), "Redmond, WA, USA and Local time show the same time.")
        else:
            self.assertEqual(compare.diff_label.text(), expected_text("Redmond, WA, USA", "Local time", redmond_dt, local_dt))
            self.assertIn("Redmond, WA, USA is ", compare.diff_label.text())
            self.assertTrue(compare.diff_label.text().endswith("Local time."))

        # Choose Tokyo for the right-hand side.
        compare.select_b.set_value("Tokyo, Japan", emit=True)
        self.pump(10)
        self.assertEqual(compare.time_b.text(), ts.format_time(ts.city_datetime(ts.get_city("tokyo"), now_utc)))
        self.assertEqual(compare.diff_label.text(), expected_text("Redmond, WA, USA", "Tokyo, Japan", redmond_dt, ts.city_datetime(ts.get_city("tokyo"), now_utc)))
        self.assertTrue(compare.diff_label.text().startswith("Redmond, WA, USA is "))
        self.assertTrue(compare.diff_label.text().endswith("Tokyo, Japan."))
        self.assertEqual(compare.diff_label.accessibleName(), compare.diff_label.text())

        # Comparing a city with itself reports the same time.
        compare.select_b.set_value("Redmond, WA, USA", emit=True)
        self.pump(10)
        self.assertEqual(compare.diff_label.text(), "Redmond, WA, USA and Redmond, WA, USA show the same time.")
        self.assertEqual(compare.time_a.text(), compare.time_b.text())
        self.click("compare-close")
        self.assertFalse(overlay.is_open)
        self.assertIsNone(page.compare_card)

        # ---- edit mode removes locations and persists the result
        self.click("edit-fab")
        self.assertTrue(page.editing)
        rows_by_city = {r.city.id: r for r in page.rows if r.city is not None}
        self.assertEqual(rows_by_city["paris"].remove_btn.objectName(), "world-remove-paris")
        self.assertTrue(rows_by_city["paris"].remove_btn.isVisible())
        self.click("world-remove-paris")
        self.assertNotIn("paris", [c.id for c in page.cities])
        self.assertNotIn("paris", self.storage.get("world_cities"))
        self.assertEqual(len(page.cities), 5)
        self.assertEqual(len(page.rows), 6)
        self.assertEqual(len(page.map._pins), 5)
        self.assertTrue(page.editing)
        for row in page.rows:
            if row.is_local:
                self.assertIsNone(row.remove_btn)
            else:
                self.assertTrue(row.remove_btn.isVisible(), f"remove button should stay visible for {row.city.id}")
        self.click("edit-fab")
        self.assertFalse(page.editing)
        for row in page.rows:
            if row.remove_btn is not None:
                self.assertFalse(row.remove_btn.isVisible())

        # ---- a fresh page instance reloads the saved selections
        reloaded = WorldClockPage(w, w.theme, self.storage)
        self.assertEqual([c.id for c in reloaded.cities], ["redmond", "new_york", "london", "tokyo", "osaka"])
        self.assertEqual(len(reloaded.rows), 6)
        reloaded.deleteLater()
        self.pump(10)

        # ---- world page stops its own second-timer while hidden
        self.assertTrue(page._timer.isActive())
        self.goto("timer")
        self.assertFalse(page._timer.isActive())
        self.goto("world")
        self.assertTrue(page._timer.isActive())


# ============================================================================ focus
class FocusGuiTests(ClockGuiTestCase):
    def _use_fake_clock(self) -> list[float]:
        """Drive the focus state machine with a deterministic monotonic clock."""
        self._now = [1000.0]
        self.w.focus_service._clock = lambda: self._now[0]
        return self._now

    def _expire_phase(self) -> None:
        """Advance the fake clock just past the phase deadline and run the controller tick.

        The original deadline is kept as the phase boundary, so the full focus
        duration is credited exactly as it would be after real-time expiry.
        """
        fs = self.w.focus_service
        self.assertIsNotNone(fs._end_at)
        self._now[0] = fs._end_at + 0.02
        self.w._check_focus()
        self.pump(5)

    def test_duration_skip_breaks_start_pause_ambient_and_end(self):
        w, snd = self.w, self.sound
        fs = w.focus_service
        now = self._use_fake_clock()
        self.goto("focus")
        page = w.focus_page

        # ---- idle state mirrors the defaults
        self.assertFalse(fs.active)
        self.assertIs(page.stack.currentWidget(), page.idle_widget)
        self.assertEqual(page.duration_box.value(), 30)
        self.assertEqual(page.duration_box.edit.text(), "30")
        self.assertEqual((page.duration_box.minimum, page.duration_box.maximum), (30, 240))
        self.assertFalse(page.skip_check.isChecked())
        self.assertEqual(page.break_hint.text(), "You\u2019ll get a 5-minute break after this session.")
        info = page.info_body.text()
        for part in ("last 30 minutes", "5-minute break", "every 4 focus periods", "15-minute long break"):
            self.assertIn(part, info)
        self.assertEqual(page.yesterday_value.text(), "0")
        self.assertEqual(page.streak_value.text(), "0")
        self.assertEqual(page.completed_label.text(), "Completed: 0 minutes")
        self.assertEqual(page.goal_ring.accessibleName(), "Daily goal 1 hour: 0% complete")
        self.assertIsNone(snd.current_ambient)
        self.assertEqual(snd.debug_status(), {"alert": "stopped", "chime": "stopped", "ambient": "stopped", "backend": "dummy"})

        # ---- duration: 30-minute minimum, stepper buttons, typed entry, rejected values
        self.click("focus-duration-down")
        self.assertEqual(page.duration_box.value(), 30, "the focus period cannot be reduced below 30 minutes")
        self.assertEqual(fs.settings["focus_minutes"], 30)
        self.click("focus-duration-up")
        self.assertEqual(page.duration_box.value(), 31)
        self.assertEqual(fs.settings["focus_minutes"], 31)
        self.assertEqual(self.storage.get("focus_settings")["focus_minutes"], 31)
        self.assertIn("last 31 minutes", page.info_body.text())
        self.click("focus-duration-down")
        self.assertEqual(page.duration_box.value(), 30)
        self.type_text(page.duration_box.edit, "29")
        QTest.keyClick(page.duration_box.edit, Qt.Key.Key_Return)
        self.pump(10)
        self.assertEqual(page.duration_box.value(), 30, "typed values below 30 are clamped to the minimum")
        self.assertEqual((page.duration_box.edit.text(), fs.settings["focus_minutes"]), ("30", 30))
        self.type_text(page.duration_box.edit, "45")
        QTest.keyClick(page.duration_box.edit, Qt.Key.Key_Return)
        self.pump(10)
        self.assertEqual(page.duration_box.value(), 45)
        self.assertEqual(fs.settings["focus_minutes"], 45)
        self.assertEqual(self.storage.get("focus_settings")["focus_minutes"], 45)
        self.assertEqual(page.break_hint.text(), "You\u2019ll get a 5-minute break after this session.")
        self.assertIn("last 45 minutes", page.info_body.text())
        page._on_duration_changed(29)  # below 30 minutes -> rejected, UI rolls back
        self.assertEqual((page.duration_box.value(), fs.settings["focus_minutes"]), (45, 45))
        page._on_duration_changed(0)  # below 30 minutes -> rejected, UI rolls back
        self.assertEqual((page.duration_box.value(), fs.settings["focus_minutes"]), (45, 45))
        page._on_duration_changed(241)  # above 240 minutes -> rejected, UI rolls back
        self.assertEqual((page.duration_box.value(), fs.settings["focus_minutes"]), (45, 45))

        # ---- skip breaks checkbox updates hint, explanation and storage
        self.click("focus-skip-breaks")
        self.assertTrue(page.skip_check.isChecked())
        self.assertTrue(fs.settings["skip_breaks"])
        self.assertEqual(self.storage.get("focus_settings")["skip_breaks"], True)
        self.assertEqual(page.break_hint.text(), "Breaks are skipped between focus periods.")
        self.assertIn("Focus periods last 45 minutes and run back-to-back; breaks are skipped.", page.info_body.text())
        self.click("focus-skip-breaks")
        self.assertFalse(page.skip_check.isChecked())
        self.assertFalse(fs.settings["skip_breaks"])
        self.assertEqual(page.break_hint.text(), "You\u2019ll get a 5-minute break after this session.")

        # ---- choosing ambient noise while idle only stores the preference
        page.ambient_select.set_value("Soft rain", emit=True)
        self.pump(5)
        self.assertEqual(fs.settings["ambient_sound"], "Soft rain")
        self.assertEqual(self.storage.get("focus_settings")["ambient_sound"], "Soft rain")
        self.assertIsNone(snd.current_ambient, "ambient noise plays only during an active, unpaused focus period")

        # ---- start
        self.click("focus-start")
        self.assertTrue(fs.active)
        self.assertEqual(fs.phase, PHASE_FOCUS)
        self.assertFalse(fs.paused)
        self.assertIs(page.stack.currentWidget(), page.active_widget)
        self.assertEqual(page.active_title.text(), "Focusing")
        self.assertEqual(page.ring_time.text(), "45:00")
        self.assertEqual(page.ring_sub.text(), "remaining")
        self.assertEqual(page.phase_note.text(), "45-minute focus session \u00b7 breaks on")
        self.assertEqual((page.btn_pause.text(), page.btn_pause.icon_name), ("Pause", "pause"))
        self.assertTrue(page.btn_pause.isVisible())
        self.assertFalse(page.btn_skip.isVisible())
        self.assertTrue(page.btn_end.isVisible())
        self.assertEqual(page.btn_end.text(), "End session")
        self.assertEqual(page.ring.color_key, "accent")
        # The progress ring shows the *remaining* share, so a fresh session is almost full.
        self.assertGreater(page.ring.progress(), 0.99)
        self.assertEqual(fs.remaining_seconds(), 2700.0)
        self.assertEqual(snd.current_ambient, "ambient_soft_rain.wav")
        self.assertEqual(snd.debug_status()["ambient"], "playing")
        self.assertEqual(snd.chime_history, [])

        # ---- pause freezes the countdown and stops ambient noise
        self.click("focus-pause")
        self.assertTrue(fs.paused)
        self.assertEqual(page.active_title.text(), "Paused")
        self.assertEqual(page.ring_sub.text(), "paused")
        self.assertEqual(page.phase_note.text(), "Focus paused. Resume whenever you\u2019re ready.")
        self.assertEqual((page.btn_pause.text(), page.btn_pause.icon_name), ("Resume", "play"))
        self.assertTrue(page.btn_pause.isVisible())
        self.assertFalse(page.btn_skip.isVisible())
        self.assertTrue(page.btn_end.isVisible())
        self.assertEqual(page.ring.color_key, "tertiary")
        paused_text = page.ring_time.text()
        paused_remaining = fs.remaining_seconds()
        self.assertEqual(paused_text, format_remaining(paused_remaining))
        self.assertIsNone(snd.current_ambient)
        self.assertEqual(snd.debug_status()["ambient"], "stopped")
        # Even when wall time moves on, a paused session does not count down or accrue focus time.
        now[0] += 10.0
        self.pump(80)
        self.assertEqual(fs.remaining_seconds(), paused_remaining)
        w._check_focus()
        self.assertTrue(fs.paused)
        self.assertEqual(page.ring_time.text(), paused_text)
        self.assertEqual(fs.seconds_for_day(), 0.0)

        # ---- resume continues the remaining time and restarts ambient noise
        self.click("focus-pause")
        self.assertFalse(fs.paused)
        self.assertEqual(fs.phase, PHASE_FOCUS)
        self.assertEqual(page.active_title.text(), "Focusing")
        self.assertEqual((page.btn_pause.text(), page.btn_pause.icon_name), ("Pause", "pause"))
        self.assertEqual(page.phase_note.text(), "45-minute focus session \u00b7 breaks on")
        self.assertEqual(page.ring.color_key, "accent")
        self.assertEqual(snd.current_ambient, "ambient_soft_rain.wav")
        self.assertEqual(snd.debug_status()["ambient"], "playing")
        self.assertEqual(fs.remaining_seconds(), paused_remaining)
        now[0] += 1.0  # one second of resumed focus elapses
        w._check_focus()
        self.assertLess(fs.remaining_seconds(), paused_remaining)
        self.assertEqual(fs.seconds_for_day(), 1.0)

        # ---- switching ambient noise while focusing swaps the loop immediately
        page.ambient_select.set_value("Brown noise", emit=True)
        self.pump(5)
        self.assertEqual(fs.settings["ambient_sound"], "Brown noise")
        self.assertEqual(snd.current_ambient, "ambient_brown.wav")
        self.assertEqual(snd.debug_status()["ambient"], "playing")
        page.ambient_select.set_value("None", emit=True)
        self.pump(5)
        self.assertEqual(fs.settings["ambient_sound"], "None")
        self.assertIsNone(snd.current_ambient)
        self.assertEqual(snd.debug_status()["ambient"], "stopped")
        page.ambient_select.set_value("Soft rain", emit=True)
        self.pump(5)
        self.assertEqual(snd.current_ambient, "ambient_soft_rain.wav")
        self.assertEqual(
            snd.ambient_history,
            ["ambient_soft_rain.wav", None, "ambient_soft_rain.wav", "ambient_brown.wav", None, "ambient_soft_rain.wav"],
        )

        # ---- focus period completes -> chime, stats saved, short break begins
        self._expire_phase()
        self.assertEqual(fs.phase, PHASE_SHORT_BREAK)
        self.assertFalse(fs.paused)
        self.assertEqual(fs.session_focus_completed, 1)
        self.assertEqual(fs.session_breaks_completed, 0)
        self.assertEqual(fs.periods_since_long_break, 1)
        self.assertEqual(snd.chime_history, ["focus_chime.wav"])
        self.assertEqual(snd.debug_status()["chime"], "playing")
        self.assertIsNone(snd.current_ambient, "ambient noise pauses during breaks")
        self.assertEqual(snd.debug_status()["ambient"], "stopped")
        self.assertEqual(page.active_title.text(), "Short break")
        self.assertEqual(page.ring_sub.text(), "remaining")
        self.assertEqual(page.ring.color_key, "break_accent")
        self.assertEqual(page.ring_time.text(), format_remaining(fs.remaining_seconds()))
        self.assertGreater(fs.remaining_seconds(), 295.0)
        self.assertLessEqual(fs.remaining_seconds(), 300.0)
        self.assertEqual(page.phase_note.text(), "Short break \u2014 step away, stretch and rest your eyes.")
        self.assertEqual((page.btn_pause.text(), page.btn_pause.icon_name), ("Pause", "pause"))
        self.assertEqual((page.btn_skip.text(), page.btn_skip.icon_name), ("Skip break", "skip"))
        self.assertTrue(page.btn_pause.isVisible() and page.btn_skip.isVisible())
        self.assertFalse(page.btn_end.isVisible())
        self.assertEqual(fs.today_minutes(), 45)
        self.assertEqual(page.completed_label.text(), "Completed: 45 minutes")
        self.assertEqual(page.yesterday_value.text(), "0")
        self.assertEqual(page.streak_value.text(), "1")
        self.assertEqual(page.goal_ring.accessibleName(), "Daily goal 1 hour: 75% complete")
        self.assertAlmostEqual(page.goal_ring.progress(), 2700 / 3600, places=3)
        history = self.storage.get("focus_history")
        self.assertEqual(list(history), [date.today().isoformat()])
        self.assertAlmostEqual(history[date.today().isoformat()], 2700.0, delta=0.5)

        # ---- pausing and resuming during a break
        self.click("focus-pause")
        self.assertTrue(fs.paused)
        self.assertTrue(fs.in_break)
        self.assertEqual(page.active_title.text(), "Paused")
        self.assertEqual(page.ring_sub.text(), "paused")
        self.assertEqual(page.phase_note.text(), "Break paused. Resume whenever you\u2019re ready.")
        self.assertEqual((page.btn_pause.text(), page.btn_pause.icon_name), ("Resume", "play"))
        self.assertTrue(page.btn_pause.isVisible() and page.btn_end.isVisible())
        self.assertFalse(page.btn_skip.isVisible())
        self.assertEqual(page.ring.color_key, "tertiary")
        paused_break_text = page.ring_time.text()
        self.assertEqual(paused_break_text, format_remaining(fs.remaining_seconds()))
        self.pump(70)
        w._check_focus()
        self.assertTrue(fs.paused)
        self.assertEqual(page.ring_time.text(), paused_break_text)
        self.assertEqual(snd.chime_history, ["focus_chime.wav"])

        self.click("focus-pause")
        self.assertFalse(fs.paused)
        self.assertEqual(fs.phase, PHASE_SHORT_BREAK)
        self.assertEqual(page.active_title.text(), "Short break")
        self.assertEqual((page.btn_pause.text(), page.btn_pause.icon_name), ("Pause", "pause"))
        self.assertTrue(page.btn_pause.isVisible() and page.btn_skip.isVisible())
        self.assertFalse(page.btn_end.isVisible())
        self.assertEqual(page.ring.color_key, "break_accent")
        self.assertEqual(page.ring_sub.text(), "remaining")

        # ---- skipping the break jumps straight into the next focus period
        self.click("focus-skip-break")
        self.assertEqual(fs.phase, PHASE_FOCUS)
        self.assertFalse(fs.in_break)
        self.assertFalse(fs.paused)
        self.assertEqual(fs.session_breaks_completed, 1)
        self.assertEqual(fs.session_focus_completed, 1)
        self.assertEqual(fs.periods_since_long_break, 1)
        self.assertEqual(page.active_title.text(), "Focusing")
        self.assertEqual(page.phase_note.text(), "45-minute focus session \u00b7 breaks on")
        self.assertEqual(page.ring.color_key, "accent")
        self.assertGreater(fs.remaining_seconds(), 2697.0)
        self.assertEqual(page.ring_time.text(), format_remaining(fs.remaining_seconds()))
        self.assertEqual((page.btn_pause.text(), page.btn_skip.isVisible(), page.btn_end.isVisible()), ("Pause", False, True))
        self.assertEqual(snd.chime_history, ["focus_chime.wav"], "skipping a break plays no chime")
        self.assertEqual(snd.current_ambient, "ambient_soft_rain.wav")
        self.assertEqual(snd.debug_status()["ambient"], "playing")

        # ---- second focus period ends in another short break
        self._expire_phase()
        self.assertEqual(fs.phase, PHASE_SHORT_BREAK)
        self.assertEqual(fs.session_focus_completed, 2)
        self.assertEqual(fs.session_breaks_completed, 1)
        self.assertEqual(fs.periods_since_long_break, 2)
        self.assertEqual(snd.chime_history, ["focus_chime.wav", "focus_chime.wav"])
        self.assertEqual(page.active_title.text(), "Short break")
        self.assertIn(fs.today_minutes(), (89, 90))
        self.assertEqual(page.completed_label.text(), f"Completed: {fs.today_minutes()} minutes")
        self.assertIsNone(snd.current_ambient)

        # ---- letting a break run out chimes and starts focusing again
        self._expire_phase()
        self.assertEqual(fs.phase, PHASE_FOCUS)
        self.assertEqual(fs.session_focus_completed, 2)
        self.assertEqual(fs.session_breaks_completed, 2)
        self.assertEqual(fs.periods_since_long_break, 2)
        self.assertEqual(snd.chime_history, ["focus_chime.wav", "focus_chime.wav", "break_chime.wav"])
        self.assertEqual(snd.debug_status()["chime"], "playing")
        self.assertEqual(page.active_title.text(), "Focusing")
        self.assertEqual(page.ring.color_key, "accent")
        self.assertEqual(page.phase_note.text(), "45-minute focus session \u00b7 breaks on")
        self.assertEqual((page.btn_pause.text(), page.btn_pause.isVisible(), page.btn_skip.isVisible(), page.btn_end.isVisible()), ("Pause", True, False, True))
        self.assertEqual(snd.current_ambient, "ambient_soft_rain.wav")
        self.assertEqual(snd.debug_status()["ambient"], "playing")
        self.assertGreater(fs.remaining_seconds(), 2697.0)
        self.assertEqual(page.ring_time.text(), format_remaining(fs.remaining_seconds()))

        # ---- ending a session stops everything and keeps completed minutes
        self.click("focus-end")
        self.assertFalse(fs.active)
        self.assertIsNone(fs.phase)
        self.assertFalse(fs.paused)
        self.assertEqual(fs.remaining_seconds(), 0.0)
        self.assertIs(page.stack.currentWidget(), page.idle_widget)
        self.assertTrue(page.start_btn.isVisible())
        self.assertIsNone(snd.current_ambient)
        self.assertEqual(snd.debug_status()["ambient"], "stopped")
        self.assertEqual(snd.chime_history, ["focus_chime.wav", "focus_chime.wav", "break_chime.wav"], "ending a session plays no chime")
        self.assertIn(fs.today_minutes(), (89, 90))
        self.assertEqual(page.completed_label.text(), f"Completed: {fs.today_minutes()} minutes")
        self.assertEqual(page.yesterday_value.text(), "0")
        self.assertEqual(page.streak_value.text(), "1")
        self.assertEqual(page.goal_ring.accessibleName(), f"Daily goal 1 hour: {int(round(fs.goal_progress() * 100))}% complete")
        self.assertEqual(page.duration_box.value(), 45, "session preferences survive ending the session")
        self.assertEqual(page.ambient_select.value, "Soft rain")
        self.assertFalse(page.skip_check.isChecked())
        self.assertEqual(self.storage.get("focus_settings")["focus_minutes"], 45)
        history = self.storage.get("focus_history")
        self.assertIn(date.today().isoformat(), history)
        self.assertAlmostEqual(history[date.today().isoformat()], fs.seconds_for_day(), delta=0.01)
        self.assertEqual(
            snd.ambient_history,
            [
                "ambient_soft_rain.wav",
                None,
                "ambient_soft_rain.wav",
                "ambient_brown.wav",
                None,
                "ambient_soft_rain.wav",
                None,
                "ambient_soft_rain.wav",
                None,
                "ambient_soft_rain.wav",
                None,
            ],
        )

    def test_long_break_cycle_chime_suppression_and_skip_breaks(self):
        w, snd = self.w, self.sound
        fs = w.focus_service
        now = self._use_fake_clock()
        self.goto("focus")
        page = w.focus_page
        self.click("focus-start")
        self.assertEqual(fs.phase, PHASE_FOCUS)
        self.assertEqual(page.phase_note.text(), "30-minute focus session \u00b7 breaks on")
        self.assertEqual(page.ring_time.text(), "30:00")

        # Three completed focus periods, each followed by a short break that is skipped by hand.
        for n in (1, 2, 3):
            self._expire_phase()
            self.assertEqual(fs.phase, PHASE_SHORT_BREAK, f"focus period {n} should be followed by a short break")
            self.assertEqual(fs.session_focus_completed, n)
            self.assertEqual(fs.session_breaks_completed, n - 1)
            self.assertEqual(fs.periods_since_long_break, n)
            self.assertEqual(page.active_title.text(), "Short break")
            self.assertEqual(page.ring.color_key, "break_accent")
            self.assertEqual(page.phase_note.text(), "Short break \u2014 step away, stretch and rest your eyes.")
            self.assertTrue(page.btn_pause.isVisible() and page.btn_skip.isVisible())
            self.assertFalse(page.btn_end.isVisible())
            self.assertEqual(snd.chime_history, ["focus_chime.wav"] * n)
            self.assertIsNone(snd.current_ambient, "no ambient sound is configured by default")
            self.click("focus-skip-break")
            self.assertEqual(fs.phase, PHASE_FOCUS)
            self.assertFalse(fs.in_break)
            self.assertEqual(fs.session_breaks_completed, n)
            self.assertEqual(fs.periods_since_long_break, n)
            self.assertEqual(page.active_title.text(), "Focusing")
            self.assertEqual(page.ring.color_key, "accent")
            self.assertEqual(page.phase_note.text(), "30-minute focus session \u00b7 breaks on")
            self.assertEqual(page.ring_time.text(), "30:00")
            self.assertEqual(snd.chime_history, ["focus_chime.wav"] * n)

        # The fourth completed focus period earns a long break.
        self._expire_phase()
        self.assertEqual(fs.phase, PHASE_LONG_BREAK)
        self.assertEqual(fs.periods_since_long_break, 0)
        self.assertEqual(fs.session_focus_completed, 4)
        self.assertEqual(fs.session_breaks_completed, 3)
        self.assertEqual(page.active_title.text(), "Long break")
        self.assertEqual(page.phase_note.text(), "Long break \u2014 you\u2019ve earned it. Recharge and come back refreshed.")
        self.assertEqual(page.ring.color_key, "break_accent")
        self.assertEqual(page.ring_time.text(), "15:00")
        self.assertEqual((page.btn_pause.text(), page.btn_skip.text()), ("Pause", "Skip break"))
        self.assertTrue(page.btn_pause.isVisible() and page.btn_skip.isVisible())
        self.assertFalse(page.btn_end.isVisible())
        self.assertEqual(snd.chime_history, ["focus_chime.wav"] * 4)
        self.assertIn(fs.today_minutes(), (118, 119, 120))
        self.assertEqual(page.completed_label.text(), f"Completed: {fs.today_minutes()} minutes")
        self.assertEqual(page.streak_value.text(), "1")

        # Pausing a long break pauses the countdown too.
        self.click("focus-pause")
        self.assertTrue(fs.paused and fs.in_break)
        self.assertEqual(page.active_title.text(), "Paused")
        self.assertEqual(page.phase_note.text(), "Break paused. Resume whenever you\u2019re ready.")
        self.assertEqual((page.btn_pause.text(), page.btn_pause.icon_name), ("Resume", "play"))
        self.assertTrue(page.btn_pause.isVisible() and page.btn_end.isVisible())
        self.assertFalse(page.btn_skip.isVisible())
        self.assertEqual(page.ring.color_key, "tertiary")
        frozen_text = page.ring_time.text()
        self.assertEqual(frozen_text, format_remaining(fs.remaining_seconds()))
        now[0] += 5.0  # wall time moves on while the break is paused
        self.pump(60)
        w._check_focus()
        self.assertTrue(fs.paused)
        self.assertEqual(page.ring_time.text(), frozen_text)
        self.assertGreater(fs.remaining_seconds(), 895.0)
        self.click("focus-pause")
        self.assertFalse(fs.paused)
        self.assertEqual(fs.phase, PHASE_LONG_BREAK)
        self.assertEqual(page.active_title.text(), "Long break")
        self.assertEqual((page.btn_pause.text(), page.btn_skip.text()), ("Pause", "Skip break"))
        self.assertTrue(page.btn_pause.isVisible() and page.btn_skip.isVisible())
        self.assertFalse(page.btn_end.isVisible())
        self.assertEqual(page.ring.color_key, "break_accent")

        # ---- Settings toggles drive chime behaviour in a live session
        self.goto("settings")
        sp = w.settings_page
        self.assertTrue(sp.end_session_toggle.isChecked())
        self.assertTrue(sp.end_break_toggle.isChecked())
        self.click("end-break-toggle")
        self.assertFalse(sp.end_break_toggle.isChecked())
        self.assertFalse(fs.settings["end_of_break_sound"])
        self.assertEqual(self.storage.get("focus_settings")["end_of_break_sound"], False)
        self.assertTrue(fs.settings["end_of_session_sound"], "turning one chime off leaves the other alone")

        # Long break ends -> next focus starts, but its chime is suppressed.
        self._expire_phase()
        self.assertEqual(fs.phase, PHASE_FOCUS)
        self.assertEqual(fs.session_breaks_completed, 4)
        self.assertEqual(fs.session_focus_completed, 4)
        self.assertEqual(snd.chime_history, ["focus_chime.wav"] * 4, "end-of-break chime is suppressed")
        self.assertEqual(page.active_title.text(), "Focusing")
        self.assertEqual(page.ring_time.text(), "30:00")
        self.assertEqual(page.phase_note.text(), "30-minute focus session \u00b7 breaks on")

        self.click("end-session-toggle")
        self.assertFalse(sp.end_session_toggle.isChecked())
        self.assertFalse(fs.settings["end_of_session_sound"])
        self.assertEqual(self.storage.get("focus_settings")["end_of_session_sound"], False)

        # Focus period ends -> chime suppressed as well; the break itself still happens.
        self._expire_phase()
        self.assertEqual(fs.phase, PHASE_SHORT_BREAK)
        self.assertEqual(fs.session_focus_completed, 5)
        self.assertEqual(snd.chime_history, ["focus_chime.wav"] * 4, "end-of-session chime is suppressed too")
        self.assertEqual(page.active_title.text(), "Short break")

        self.goto("focus")
        self.assertTrue(page.btn_skip.isVisible())
        self.click("focus-skip-break")
        self.assertEqual(fs.phase, PHASE_FOCUS)
        self.assertEqual(fs.session_breaks_completed, 5)
        self.assertEqual(snd.chime_history, ["focus_chime.wav"] * 4)
        self.click("focus-end")
        self.assertFalse(fs.active)
        self.assertTrue(page.idle_widget.isVisible())

        # ---- Skip breaks: focus periods run back-to-back with no break phases
        self.assertFalse(page.skip_check.isChecked())
        self.click("focus-skip-breaks")
        self.assertTrue(page.skip_check.isChecked())
        self.assertTrue(fs.settings["skip_breaks"])
        self.assertEqual(self.storage.get("focus_settings")["skip_breaks"], True)
        self.assertEqual(page.break_hint.text(), "Breaks are skipped between focus periods.")
        self.assertIn("Focus periods last 30 minutes and run back-to-back; breaks are skipped.", page.info_body.text())
        self.click("focus-start")
        self.assertEqual(fs.phase, PHASE_FOCUS)
        self.assertEqual((fs.session_focus_completed, fs.session_breaks_completed, fs.periods_since_long_break), (0, 0, 0))
        self.assertEqual(page.phase_note.text(), "30-minute focus session \u00b7 breaks off")

        # Re-enable the end-of-session chime through Settings.
        self.goto("settings")
        self.click("end-session-toggle")
        self.assertTrue(sp.end_session_toggle.isChecked())
        self.assertTrue(fs.settings["end_of_session_sound"])
        self.assertFalse(fs.settings["end_of_break_sound"])
        self.goto("focus")

        # With skip breaks on, a completed focus period chimes and immediately starts the next one.
        self._expire_phase()
        self.assertEqual(fs.phase, PHASE_FOCUS)
        self.assertEqual(fs.session_focus_completed, 1)
        self.assertEqual(fs.session_breaks_completed, 0)
        self.assertEqual(fs.periods_since_long_break, 1)
        self.assertEqual(snd.chime_history, ["focus_chime.wav"] * 5)
        self.assertEqual(page.active_title.text(), "Focusing")
        self.assertEqual(page.phase_note.text(), "30-minute focus session \u00b7 breaks off")
        self.assertEqual(page.ring.color_key, "accent")
        self.assertEqual(page.ring_time.text(), "30:00")
        self.assertEqual((page.btn_pause.text(), page.btn_pause.isVisible(), page.btn_skip.isVisible(), page.btn_end.isVisible()), ("Pause", True, False, True))
        self.assertIsNone(snd.current_ambient)
        self.assertGreaterEqual(fs.today_minutes(), 179, "every completed focus period is credited")
        self.assertEqual(fs.settings["long_break_minutes"], 15, "long break preference is untouched")
        self.assertFalse(fs.paused)
        self.click("focus-end")
        self.assertFalse(fs.active)
        self.assertEqual(snd.chime_history, ["focus_chime.wav"] * 5)
        self.assertEqual(page.completed_label.text(), f"Completed: {fs.today_minutes()} minutes")

    def test_goal_editor_validation_save_cancel_and_ring(self):
        w, overlay = self.w, self.w.overlay
        fs = w.focus_service
        self.goto("focus")
        page = w.focus_page
        self.assertEqual(page.goal_ring.accessibleName(), "Daily goal 1 hour: 0% complete")
        self.assertEqual(page.goal_ring.progress(), 0.0)

        # Seed some history: today 30 focus minutes, yesterday 45, two days ago only 30 seconds.
        today = date.today()
        fs._credit(1800, today)
        fs._credit(2700, today - timedelta(days=1))
        fs._credit(30, today - timedelta(days=2))
        fs._save_history()
        page.refresh_stats()
        self.assertEqual(page.completed_label.text(), "Completed: 30 minutes")
        self.assertEqual(page.yesterday_value.text(), "45")
        self.assertEqual(page.streak_value.text(), "2", "a day with less than one focused minute ends the streak")
        self.assertEqual(page.goal_ring.accessibleName(), "Daily goal 1 hour: 50% complete")
        self.assertAlmostEqual(page.goal_ring.progress(), 0.5, places=5)

        # ---- open the editor and try invalid values
        self.click("goal-edit")
        self.assertTrue(overlay.is_open)
        card = self.card(GoalEditorCard)
        self.assertEqual(card.input.text(), "60")
        self.assertFalse(card.error_label.isVisible())
        self.assertEqual((card.save_btn.text(), card.cancel_btn.text()), ("Save", "Cancel"))

        self.type_text(card.input, "4")
        self.click("goal-save")
        self.assertTrue(overlay.is_open)
        self.assertTrue(card.error_label.isVisible())
        self.assertEqual(card.error_label.text(), "Enter a whole number of minutes between 5 and 720.")
        self.assertEqual(fs.settings["daily_goal_minutes"], 60)

        self.type_text(card.input, "721")
        self.click("goal-save")
        self.assertTrue(overlay.is_open)
        self.assertTrue(card.error_label.isVisible())
        self.assertEqual(card.error_label.text(), "Enter a whole number of minutes between 5 and 720.")
        self.assertEqual(fs.settings["daily_goal_minutes"], 60)

        card.input.selectAll()
        QTest.keyClick(card.input, Qt.Key.Key_Backspace)
        self.pump(5)
        self.assertEqual(card.input.text(), "")
        self.click("goal-save")
        self.assertTrue(overlay.is_open)
        self.assertTrue(card.error_label.isVisible())
        self.assertEqual(fs.settings["daily_goal_minutes"], 60)
        self.assertEqual(page.goal_ring.accessibleName(), "Daily goal 1 hour: 50% complete")

        # ---- valid value saved with Enter updates storage, ring and stats
        self.type_text(card.input, "120")
        QTest.keyClick(card.input, Qt.Key.Key_Return)
        self.pump(10)
        self.assertFalse(overlay.is_open)
        self.assertEqual(fs.settings["daily_goal_minutes"], 120)
        self.assertEqual(self.storage.get("focus_settings")["daily_goal_minutes"], 120)
        self.assertEqual(page.goal_ring.accessibleName(), "Daily goal 2 hours: 25% complete")
        self.assertAlmostEqual(page.goal_ring.progress(), 0.25, places=5)
        self.assertEqual(page.completed_label.text(), "Completed: 30 minutes")
        self.assertEqual(page.yesterday_value.text(), "45")
        self.assertEqual(page.streak_value.text(), "2")

        # ---- lower boundary (5) saved with the button; progress is capped at 100%
        self.click("goal-edit")
        card = self.card(GoalEditorCard)
        self.assertEqual(card.input.text(), "120")
        self.type_text(card.input, "5")
        self.click("goal-save")
        self.assertFalse(overlay.is_open)
        self.assertEqual(fs.settings["daily_goal_minutes"], 5)
        self.assertEqual(self.storage.get("focus_settings")["daily_goal_minutes"], 5)
        self.assertEqual(page.goal_ring.accessibleName(), "Daily goal 5 minutes: 100% complete")
        self.assertEqual(page.goal_ring.progress(), 1.0)

        # ---- Cancel discards edits
        self.click("goal-edit")
        card = self.card(GoalEditorCard)
        self.assertEqual(card.input.text(), "5")
        self.type_text(card.input, "90")
        self.click("goal-cancel")
        self.assertFalse(overlay.is_open)
        self.assertEqual(fs.settings["daily_goal_minutes"], 5)
        self.assertEqual(page.goal_ring.accessibleName(), "Daily goal 5 minutes: 100% complete")

        # ---- upper boundary (720 = 12 hours) via Enter
        self.click("goal-edit")
        card = self.card(GoalEditorCard)
        self.type_text(card.input, "720")
        QTest.keyClick(card.input, Qt.Key.Key_Return)
        self.pump(10)
        self.assertFalse(overlay.is_open)
        self.assertEqual(fs.settings["daily_goal_minutes"], 720)
        self.assertEqual(self.storage.get("focus_settings")["daily_goal_minutes"], 720)
        self.assertEqual(page.goal_ring.accessibleName(), "Daily goal 12 hours: 4% complete")
        self.assertAlmostEqual(page.goal_ring.progress(), 1800 / (720 * 60), places=5)


# ============================================================================ settings
class SettingsGuiTests(ClockGuiTestCase):
    def test_focus_period_steppers_validation_and_toggles(self):
        w = self.w
        fs = w.focus_service
        self.goto("settings")
        page = w.settings_page
        focus = w.focus_page

        # ---- collapsed by default
        self.assertFalse(page.periods_panel.isVisible())
        self.assertEqual(page.periods_btn.icon_name, "chevron_down")
        self.assertEqual(page.periods_btn.accessibleName(), "Show focus period settings")
        self.assertIn("Adjust the lengths of your focus time and breaks", page.periods_row.accessibleName())
        self.assertTrue(page.end_session_toggle.isChecked())
        self.assertTrue(page.end_break_toggle.isChecked())
        self.assertEqual((page.short_stepper.value(), page.long_stepper.value(), page.periods_stepper.value()), (5, 15, 4))

        self.click("focus-periods-toggle")
        self.assertTrue(page.periods_panel.isVisible())
        self.assertEqual(page.periods_btn.icon_name, "chevron_up")
        self.assertEqual(page.periods_btn.accessibleName(), "Hide focus period settings")
        self.assertEqual(page.short_stepper.value_label.text(), "5 min")
        self.assertEqual(page.short_stepper.accessibleName(), "Short break minutes: 5 min")
        self.assertEqual(page.long_stepper.value_label.text(), "15 min")
        self.assertEqual(page.long_stepper.accessibleName(), "Long break minutes: 15 min")
        self.assertEqual(page.periods_stepper.value_label.text(), "4 periods")
        self.assertEqual(page.periods_stepper.accessibleName(), "Focus periods before a long break: 4 periods")
        self.assertFalse(page.period_error.isVisible())

        # ---- short break length: plus/minus buttons and live hints on the Focus page
        self.click("short-break-stepper-plus")
        self.click("short-break-stepper-plus")
        self.assertEqual(page.short_stepper.value(), 7)
        self.assertEqual(fs.settings["short_break_minutes"], 7)
        self.assertEqual(self.storage.get("focus_settings")["short_break_minutes"], 7)
        self.assertEqual(page.short_stepper.value_label.text(), "7 min")
        self.assertEqual(page.short_stepper.accessibleName(), "Short break minutes: 7 min")
        self.assertEqual(focus.break_hint.text(), "You\u2019ll get a 7-minute break after this session.")
        self.assertIn("followed by a 7-minute break.", focus.info_body.text())
        self.click("short-break-stepper-minus")
        self.assertEqual((page.short_stepper.value(), fs.settings["short_break_minutes"]), (6, 6))
        self.assertIn("followed by a 6-minute break.", focus.info_body.text())
        self.assertEqual(focus.break_hint.text(), "You\u2019ll get a 6-minute break after this session.")

        # ---- long break length
        self.click("long-break-stepper-plus")
        self.click("long-break-stepper-plus")
        self.assertEqual((page.long_stepper.value(), fs.settings["long_break_minutes"]), (17, 17))
        self.assertEqual(self.storage.get("focus_settings")["long_break_minutes"], 17)
        self.assertEqual(page.short_stepper.maximum, 17)
        self.assertIn("17-minute long break", focus.info_body.text())
        self.click("long-break-stepper-minus")
        self.assertEqual((page.long_stepper.value(), fs.settings["long_break_minutes"]), (16, 16))

        # ---- short break can reach (but not pass) the long break length
        page.short_stepper.set_value(16, emit=True)
        self.pump(5)
        self.assertEqual(fs.settings["short_break_minutes"], 16)
        self.assertEqual(page.short_stepper.value_label.text(), "16 min")
        self.assertFalse(page.short_stepper.plus.isEnabled())
        self.assertFalse(page.long_stepper.minus.isEnabled())
        self.assertEqual(page.long_stepper.minimum, 16)

        # ---- invalid long-break value is rejected, rolled back and explained
        page._on_long_changed(15)
        self.pump(5)
        self.assertEqual(fs.settings["long_break_minutes"], 16)
        self.assertEqual(page.long_stepper.value(), 16)
        self.assertEqual(self.storage.get("focus_settings")["long_break_minutes"], 16)
        self.assertTrue(page.period_error.isVisible())
        self.assertEqual(page.period_error.text(), "The long break cannot be shorter than the short break")

        # ---- focus periods stepper: a valid change clears the error
        self.click("periods-stepper-plus")
        self.assertEqual((page.periods_stepper.value(), fs.settings["periods_before_long_break"]), (5, 5))
        self.assertFalse(page.period_error.isVisible())
        self.assertEqual(
            focus.info_body.text(),
            "Focus periods last 30 minutes, followed by a 16-minute break. After every 5 focus periods you\u2019ll take a 16-minute long break.\n"
            "Pause or end a session at any time. Focus minutes you\u2019ve already completed are saved to your daily progress.",
        )
        self.click("periods-stepper-minus")
        self.click("periods-stepper-minus")
        self.assertEqual((page.periods_stepper.value(), fs.settings["periods_before_long_break"]), (3, 3))

        # ---- boundaries of the periods stepper (2..12)
        page.periods_stepper.set_value(2, emit=True)
        self.pump(5)
        self.assertEqual(fs.settings["periods_before_long_break"], 2)
        self.assertFalse(page.periods_stepper.minus.isEnabled())
        self.assertTrue(page.periods_stepper.plus.isEnabled())
        page.periods_stepper.set_value(12, emit=True)
        self.pump(5)
        self.assertEqual(fs.settings["periods_before_long_break"], 12)
        self.assertFalse(page.periods_stepper.plus.isEnabled())
        self.assertTrue(page.periods_stepper.minus.isEnabled())
        page.periods_stepper.set_value(3, emit=True)
        self.pump(5)
        self.assertEqual((page.periods_stepper.value(), fs.settings["periods_before_long_break"]), (3, 3))
        self.assertEqual(page.periods_stepper.value_label.text(), "3 periods")

        # ---- the Focus page reflects the saved schedule immediately
        self.assertEqual(focus.break_hint.text(), "You\u2019ll get a 16-minute break after this session.")
        self.assertEqual(
            focus.info_body.text(),
            "Focus periods last 30 minutes, followed by a 16-minute break. After every 3 focus periods you\u2019ll take a 16-minute long break.\n"
            "Pause or end a session at any time. Focus minutes you\u2019ve already completed are saved to your daily progress.",
        )
        saved = self.storage.get("focus_settings")
        self.assertEqual(
            {k: saved[k] for k in ("focus_minutes", "short_break_minutes", "long_break_minutes", "periods_before_long_break")},
            {"focus_minutes": 30, "short_break_minutes": 16, "long_break_minutes": 16, "periods_before_long_break": 3},
        )

        # ---- sound toggles persist immediately and independently
        self.click("end-session-toggle")
        self.assertFalse(page.end_session_toggle.isChecked())
        self.assertFalse(fs.settings["end_of_session_sound"])
        self.assertFalse(self.storage.get("focus_settings")["end_of_session_sound"])
        self.assertTrue(fs.settings["end_of_break_sound"])
        self.click("end-break-toggle")
        self.assertFalse(page.end_break_toggle.isChecked())
        self.assertFalse(fs.settings["end_of_break_sound"])
        self.assertFalse(self.storage.get("focus_settings")["end_of_break_sound"])
        self.assertFalse(fs.settings["end_of_session_sound"])
        self.click("end-session-toggle")
        self.assertTrue(page.end_session_toggle.isChecked())
        self.assertTrue(fs.settings["end_of_session_sound"])
        self.assertEqual(self.storage.get("focus_settings")["end_of_session_sound"], True)
        self.assertFalse(fs.settings["end_of_break_sound"])

        # ---- collapse and reopen: values survive
        self.click("focus-periods-toggle")
        self.assertFalse(page.periods_panel.isVisible())
        self.assertEqual(page.periods_btn.icon_name, "chevron_down")
        self.assertEqual(page.periods_btn.accessibleName(), "Show focus period settings")
        self.click("focus-periods-toggle")
        self.assertTrue(page.periods_panel.isVisible())
        self.assertEqual((page.short_stepper.value(), page.long_stepper.value(), page.periods_stepper.value()), (16, 16, 3))

    def test_theme_select_applies_repaints_persists_and_system_mode(self):
        w = self.w
        theme = w.theme
        self.goto("settings")
        page = w.settings_page
        self.assertEqual(page.theme_select.options, ["Use system setting", "Light", "Dark"])
        if self.storage.get("theme") is None:
            self.assertEqual(theme.preference, "system")
            self.assertEqual(page.theme_select.value, "Use system setting")

        # ---- Light
        page.theme_select.set_value("Light", emit=True)
        self.pump(10)
        self.assertEqual((theme.preference, theme.resolved), ("light", "light"))
        self.assertFalse(theme.is_dark)
        self.assertIs(theme.tokens, LIGHT)
        self.assertEqual(self.storage.get("theme"), "light")
        self.assertEqual(page.theme_select.value, "Light")
        self.assertEqual(self.app.styleSheet(), theme.qss())
        self.assertIn(str(LIGHT["main"]), self.app.styleSheet())
        self.assertEqual(self.app.palette().color(QPalette.ColorRole.Window).name().lower(), str(LIGHT["main"]).lower())

        # ---- Dark
        page.theme_select.set_value("Dark", emit=True)
        self.pump(10)
        self.assertEqual((theme.preference, theme.resolved), ("dark", "dark"))
        self.assertTrue(theme.is_dark)
        self.assertIs(theme.tokens, DARK)
        self.assertEqual(self.storage.get("theme"), "dark")
        self.assertEqual(page.theme_select.value, "Dark")
        self.assertEqual(self.app.styleSheet(), theme.qss())
        self.assertIn(str(DARK["main"]), self.app.styleSheet())
        self.assertEqual(self.app.palette().color(QPalette.ColorRole.Window).name().lower(), str(DARK["main"]).lower())

        # ---- back to Light, then prove persistence in a brand-new window
        page.theme_select.set_value("Light", emit=True)
        self.pump(10)
        self.assertEqual((self.storage.get("theme"), theme.resolved), ("light", "light"))
        w.close()
        reloaded = MainWindow(storage=self.storage, sound=self.sound)
        try:
            reloaded._ticker.stop()
            reloaded.show()
            self.pump(40)
            self.assertEqual((reloaded.theme.preference, reloaded.theme.resolved), ("light", "light"))
            self.assertIs(reloaded.theme.tokens, LIGHT)
            self.assertEqual(reloaded.settings_page.theme_select.value, "Light")
            self.assertIn(str(LIGHT["main"]), self.app.styleSheet())

            reloaded.settings_page.theme_select.set_value("Dark", emit=True)
            self.pump(10)
            self.assertEqual((reloaded.theme.preference, reloaded.theme.resolved), ("dark", "dark"))
            self.assertEqual(self.storage.get("theme"), "dark")
            self.assertIs(reloaded.theme.tokens, DARK)
            self.assertIn(str(DARK["main"]), self.app.styleSheet())

            # "Use system setting" persists the preference and resolves to a real scheme.
            reloaded.settings_page.theme_select.set_value("Use system setting", emit=True)
            self.pump(10)
            self.assertEqual(reloaded.theme.preference, "system")
            self.assertEqual(self.storage.get("theme"), "system")
            self.assertEqual(reloaded.settings_page.theme_select.value, "Use system setting")
            self.assertIn(reloaded.theme.resolved, ("dark", "light"))
            self.assertIs(reloaded.theme.tokens, DARK if reloaded.theme.resolved == "dark" else LIGHT)
            self.assertEqual(self.app.styleSheet(), reloaded.theme.qss())
        finally:
            reloaded.close()
            reloaded.deleteLater()
            self.pump(20)

    def test_clear_history_requires_confirmation_and_keeps_other_data(self):
        w, overlay = self.w, self.w.overlay
        fs = w.focus_service
        today = date.today()
        fs._credit(3000, today)  # 50 minutes today
        fs._credit(2700, today - timedelta(days=1))  # 45 minutes yesterday
        fs._credit(1800, today - timedelta(days=2))  # 30 minutes two days ago
        fs._save_history()
        fs.save_settings()
        alarm = w.alarm_service.add_alarm(7, 0, "Keep alarm")
        timer = w.timer_service.add_timer("Keep timer", 65)
        w.focus_page.refresh_stats()
        self.goto("settings")
        page = w.settings_page
        focus = w.focus_page

        self.assertEqual(focus.completed_label.text(), "Completed: 50 minutes")
        self.assertEqual(focus.yesterday_value.text(), "45")
        self.assertEqual(focus.streak_value.text(), "3")
        self.assertEqual(focus.goal_ring.accessibleName(), "Daily goal 1 hour: 83% complete")
        self.assertFalse(page.status_label.isVisible())

        # ---- dialog explains what is removed and what is kept
        self.click("clear-history-btn")
        self.assertTrue(overlay.is_open)
        confirm = self.card(ConfirmCard)
        texts = [lab.text() for lab in confirm.findChildren(QLabel)]
        self.assertIn("Clear focus history?", texts)
        self.assertTrue(any("permanently removes your completed focus minutes and streak data" in t for t in texts))
        self.assertTrue(any("Alarms, timers and world clock cities are kept." in t for t in texts))
        self.assertEqual(confirm.confirm_btn.text(), "Clear history")
        self.assertEqual(confirm.cancel_btn.text(), "Cancel")

        # ---- Cancel keeps everything and shows no success message
        self.click("confirm-cancel")
        self.assertFalse(overlay.is_open)
        self.assertFalse(page.status_label.isVisible())
        self.assertEqual(len(fs.history), 3)
        self.assertEqual(fs.today_minutes(), 50)
        self.assertEqual(focus.completed_label.text(), "Completed: 50 minutes")
        self.assertEqual(fs.streak_days(), 3)
        self.assertEqual(len(w.alarm_service.alarms), 1)
        self.assertIsNotNone(w.timer_service.get(timer.id))

        # ---- confirming clears only focus stats
        self.click("clear-history-btn")
        self.assertIsInstance(overlay.card, ConfirmCard)
        self.click("confirm-ok")
        self.pump(10)
        self.assertFalse(overlay.is_open)
        self.assertEqual(fs.history, {})
        self.assertEqual(self.storage.get("focus_history"), {})
        self.assertEqual(fs.today_minutes(), 0)
        self.assertEqual(fs.yesterday_minutes(), 0)
        self.assertEqual(fs.seconds_for_day(today - timedelta(days=2)), 0.0)
        self.assertEqual(fs.streak_days(), 0)
        self.assertTrue(page.status_label.isVisible())
        self.assertEqual(page.status_label.text(), "Focus history cleared.")
        self.assertEqual(focus.completed_label.text(), "Completed: 0 minutes")
        self.assertEqual(focus.yesterday_value.text(), "0")
        self.assertEqual(focus.streak_value.text(), "0")
        self.assertEqual(focus.goal_ring.accessibleName(), "Daily goal 1 hour: 0% complete")
        self.assertEqual(focus.goal_ring.progress(), 0.0)

        # ---- unrelated data is untouched
        self.assertEqual([a.label for a in w.alarm_service.alarms], ["Keep alarm"])
        self.assertIsNotNone(w.alarm_service.get(alarm.id))
        self.assertIsNotNone(w.alarm_service.get(alarm.id).next_fire)
        self.assertEqual([t.name for t in w.timer_service.timers if t.name == "Keep timer"], ["Keep timer"])
        self.assertEqual(w.timer_service.get(timer.id).total_ms, 65000)
        self.assertEqual([c.id for c in w.world_page.cities], list(ts.DEFAULT_CLOCK_IDS))
        self.assertEqual(fs.settings["focus_minutes"], 30, "focus preferences survive clearing history")
        self.assertEqual(self.storage.get("focus_settings")["focus_minutes"], 30)


# ============================================================================ navigation / overlays
class NavigationAndOverlayGuiTests(ClockGuiTestCase):
    def test_sidebar_navigation_switches_pages_and_persists_last_page(self):
        w = self.w
        labels = {
            "focus": "Focus sessions",
            "timer": "Timer",
            "alarm": "Alarm",
            "stopwatch": "Stopwatch",
            "world": "World clock",
            "settings": "Settings",
        }
        self.assertEqual(list(w.sidebar.buttons), ["focus", "timer", "alarm", "stopwatch", "world", "settings"])
        for key, btn in w.sidebar.buttons.items():
            self.assertEqual((btn.objectName(), btn.text(), btn.accessibleName()), (f"nav-{key}", labels[key], labels[key]))

        # ---- initial page comes from storage / default and is highlighted
        self.assertEqual(w.current_page_key, "timer")
        self.assertIs(w.stack.currentWidget(), w.timer_page)
        self.assertEqual(w.sidebar._active, "timer")
        self.assertEqual(self.storage.get("last_page"), "timer")
        for k, btn in w.sidebar.buttons.items():
            self.assertEqual(btn.active, k == "timer")

        # ---- clicking every real navigation button swaps the page, highlight and saved location
        for key in ("alarm", "stopwatch", "world", "focus", "settings", "timer", "world"):
            btn = w.sidebar.buttons[key]
            self.assertTrue(btn.isVisible())
            QTest.mouseClick(btn, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, btn.rect().center())
            self.pump(20)
            self.assertEqual(w.current_page_key, key)
            self.assertIs(w.stack.currentWidget(), w.pages[key])
            self.assertTrue(w.stack.currentWidget().isVisible())
            self.assertEqual(w.sidebar._active, key)
            for k, other in w.sidebar.buttons.items():
                self.assertEqual(other.active, k == key, f"nav highlight for {k} while {key} is active")
            self.assertEqual(self.storage.get("last_page"), key)
            if key == "world":
                self.assertTrue(w.world_page._timer.isActive())
            else:
                self.assertFalse(w.world_page._timer.isActive(), "the world clock's second-timer stops off-page")
        # Clicking the already-active item is harmless.
        active_btn = w.sidebar.buttons["world"]
        QTest.mouseClick(active_btn, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, active_btn.rect().center())
        self.pump(10)
        self.assertEqual((w.current_page_key, self.storage.get("last_page")), ("world", "world"))
        self.assertTrue(w.world_page._timer.isActive())

        # ---- keyboard activation (Enter on a focused nav button) also navigates
        alarm_btn = w.sidebar.buttons["alarm"]
        alarm_btn.setFocus()
        self.pump(5)
        QTest.keyClick(alarm_btn, Qt.Key.Key_Enter)
        self.pump(20)
        self.assertEqual(w.current_page_key, "alarm")
        self.assertIs(w.stack.currentWidget(), w.alarm_page)
        self.assertEqual(self.storage.get("last_page"), "alarm")
        # Return to World clock by mouse so the reload check starts there.
        QTest.mouseClick(w.sidebar.buttons["world"], Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, w.sidebar.buttons["world"].rect().center())
        self.pump(20)
        self.assertEqual(w.current_page_key, "world")

        # ---- a new window reopens the last visited page from the saved state
        w.close()
        second = MainWindow(storage=self.storage, sound=self.sound)
        try:
            second._ticker.stop()
            second.show()
            self.pump(30)
            self.assertEqual(second.current_page_key, "world")
            self.assertIs(second.stack.currentWidget(), second.world_page)
            self.assertEqual(second.sidebar._active, "world")
            self.assertTrue(second.sidebar.buttons["world"].active)
            self.assertTrue(second.world_page._timer.isActive())
        finally:
            second.close()
            second.deleteLater()
            self.pump(20)

    def test_overlays_dismiss_with_escape_scrim_and_buttons(self):
        w, overlay = self.w, self.w.overlay

        # ---- alarm editor: Esc cancels without saving
        self.goto("alarm")
        self.click("add-fab")
        editor = self.card(AlarmEditorCard)
        self.assertTrue(overlay.is_open and overlay.dismissible)
        self.assertIsNotNone(w.alarm_page._editor)
        QTest.keyClick(overlay, Qt.Key.Key_Escape)
        self.pump(20)
        self.assertFalse(overlay.is_open)
        self.assertIsNone(overlay.card)
        self.assertIsNone(w.alarm_page._editor)
        self.assertEqual(w.alarm_service.alarms, [])

        # Clicking inside a card never dismisses it; clicking the scrim outside does.
        self.click("add-fab")
        editor = self.card(AlarmEditorCard)
        QTest.mouseClick(editor, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(40, 40))
        self.pump(10)
        self.assertTrue(overlay.is_open)
        outside = QPoint(8, 8)
        self.assertFalse(editor.geometry().contains(outside))
        QTest.mouseClick(overlay, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, outside)
        self.pump(20)
        self.assertFalse(overlay.is_open)
        self.assertIsNone(w.alarm_page._editor)
        self.assertEqual(w.alarm_service.alarms, [])

        # ---- timer editor: Esc and scrim both leave the timer list untouched
        self.goto("timer")
        before = len(w.timer_service.timers)
        self.click("add-fab")
        self.card(TimerEditorCard)
        QTest.keyClick(overlay, Qt.Key.Key_Escape)
        self.pump(20)
        self.assertFalse(overlay.is_open)
        self.assertEqual(len(w.timer_service.timers), before)
        self.click("add-fab")
        self.card(TimerEditorCard)
        QTest.mouseClick(overlay, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, outside)
        self.pump(20)
        self.assertFalse(overlay.is_open)
        self.assertEqual(len(w.timer_service.timers), before)

        # ---- goal editor: Esc and scrim leave the goal unchanged
        self.goto("focus")
        self.click("goal-edit")
        self.card(GoalEditorCard)
        QTest.keyClick(overlay, Qt.Key.Key_Escape)
        self.pump(20)
        self.assertFalse(overlay.is_open)
        self.assertIsNone(overlay.card)
        self.assertEqual(w.focus_service.settings["daily_goal_minutes"], 60)
        self.click("goal-edit")
        self.card(GoalEditorCard)
        QTest.mouseClick(overlay, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, outside)
        self.pump(20)
        self.assertFalse(overlay.is_open)
        self.assertEqual(w.focus_service.settings["daily_goal_minutes"], 60)

        # ---- world add + compare dialogs dismiss from keyboard and scrim
        self.goto("world")
        world = w.world_page
        self.click("add-fab")
        self.card(WorldAddCard)
        QTest.keyClick(overlay, Qt.Key.Key_Escape)
        self.pump(20)
        self.assertFalse(overlay.is_open)
        self.assertEqual([c.id for c in world.cities], list(ts.DEFAULT_CLOCK_IDS))
        self.click("add-fab")
        self.card(WorldAddCard)
        QTest.mouseClick(overlay, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, outside)
        self.pump(20)
        self.assertFalse(overlay.is_open)
        self.assertEqual([c.id for c in world.cities], list(ts.DEFAULT_CLOCK_IDS))

        self.click("compare-fab")
        self.card(CompareCard)
        self.assertIsNotNone(world.compare_card)
        QTest.keyClick(overlay, Qt.Key.Key_Escape)
        self.pump(20)
        self.assertFalse(overlay.is_open)
        self.assertIsNone(world.compare_card, "closing the compare dialog releases its second-timer")
        self.click("compare-fab")
        self.card(CompareCard)
        self.assertIsNotNone(world.compare_card)
        QTest.mouseClick(overlay, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, outside)
        self.pump(20)
        self.assertFalse(overlay.is_open)
        self.assertIsNone(world.compare_card)

        # ---- confirmation dialog: Esc and scrim behave like Cancel
        self.goto("settings")
        page = w.settings_page
        fs = w.focus_service
        fs._credit(600)
        fs._save_history()
        w.focus_page.refresh_stats()
        self.click("clear-history-btn")
        confirm = self.card(ConfirmCard)
        self.assertEqual(confirm.cancel_btn.text(), "Cancel")
        QTest.keyClick(overlay, Qt.Key.Key_Escape)
        self.pump(20)
        self.assertFalse(overlay.is_open)
        self.assertEqual(fs.today_minutes(), 10)
        self.assertFalse(page.status_label.isVisible())
        self.assertIn(date.today().isoformat(), self.storage.get("focus_history"))
        self.click("clear-history-btn")
        self.card(ConfirmCard)
        QTest.mouseClick(overlay, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, outside)
        self.pump(20)
        self.assertFalse(overlay.is_open)
        self.assertEqual(fs.today_minutes(), 10)
        self.assertFalse(page.status_label.isVisible())
        # An explicit Cancel click from inside the card also closes it.
        self.click("clear-history-btn")
        self.card(ConfirmCard)
        QTest.mouseClick(overlay.card, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(30, 30))
        self.pump(10)
        self.assertTrue(overlay.is_open)
        self.click("confirm-cancel")
        self.assertFalse(overlay.is_open)
        self.assertEqual(fs.today_minutes(), 10)


if __name__ == "__main__":
    unittest.main(verbosity=2)
