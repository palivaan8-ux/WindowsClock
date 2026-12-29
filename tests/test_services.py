"""Unit tests for the Qt-free clock services. Run: python -m unittest discover -s tests -v"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.alarm_service import ALARM_SOUNDS, AlarmService, snooze_text
from services.focus_service import (
    DEFAULT_SETTINGS,
    PHASE_FOCUS,
    PHASE_LONG_BREAK,
    PHASE_SHORT_BREAK,
    FocusService,
    format_remaining,
    goal_display,
)
from services.storage import Storage, default_state_path
from services.stopwatch_service import StopwatchService, format_elapsed
from services.timer_service import (
    DEFAULT_TIMERS,
    FINISHED,
    IDLE,
    PAUSED,
    RUNNING,
    TimerService,
    display_seconds,
    format_clock,
)
from services import time_service as ts
from services.sound_service import AMBIENT, ALERT, CHIME, SoundService, _QtBackend


class TempStorageMixin:
    def make_storage(self) -> Storage:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        return Storage(Path(self._tmp.name) / "state.json")


class StorageTests(TempStorageMixin, unittest.TestCase):
    def test_roundtrip_and_atomic_save(self):
        s = self.make_storage()
        self.assertTrue(s.set("a", {"b": [1, 2, 3]}))
        self.assertIsNone(s.last_error)
        again = Storage(s.path)
        self.assertEqual(again.get("a"), {"b": [1, 2, 3]})
        self.assertFalse(list(s.path.parent.glob("*.tmp")))

    def test_corrupt_file_is_backed_up(self):
        s = self.make_storage()
        s.path.write_text("{not valid json", encoding="utf-8")
        recovered = Storage(s.path)
        self.assertTrue(recovered.recovered_from_corruption)
        self.assertEqual(recovered.as_dict(), {})
        backups = list(s.path.parent.glob("state.json.corrupt-*"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_text(encoding="utf-8"), "{not valid json")
        self.assertTrue(recovered.set("x", 1))

    def test_default_state_path_env_override(self):
        import os

        old = os.environ.get("WINDOWSCLOCK_DATA_DIR")
        try:
            os.environ["WINDOWSCLOCK_DATA_DIR"] = r"C:\temp\clock-test"
            self.assertEqual(default_state_path(), Path(r"C:\temp\clock-test") / "state.json")
        finally:
            if old is None:
                os.environ.pop("WINDOWSCLOCK_DATA_DIR", None)
            else:
                os.environ["WINDOWSCLOCK_DATA_DIR"] = old


class TimeServiceTests(unittest.TestCase):
    def test_city_database_valid(self):
        self.assertEqual(ts.validate_city_database(), [])
        self.assertGreaterEqual(len(ts.CITIES), 150)

    def test_search(self):
        self.assertEqual(ts.search_cities("tokyo")[0].id, "tokyo")
        self.assertEqual(ts.search_cities("new york")[0].id, "new_york")
        self.assertEqual(ts.search_cities("mumbai")[0].name, "Mumbai")
        self.assertEqual(ts.search_cities("zzzzzz"), [])
        self.assertEqual(ts.find_city_by_exact_name("London").id, "london")
        self.assertIsNone(ts.find_city_by_exact_name(""))

    def test_times_and_differences(self):
        now = datetime(2026, 12, 29, 11, 0, tzinfo=timezone.utc)
        redmond = ts.city_datetime(ts.get_city("redmond"), now)
        kolkata = ts.city_datetime(ts.get_city("kolkata"), now)
        self.assertEqual(redmond.strftime("%H:%M"), "03:00")
        self.assertIn(kolkata.strftime("%H:%M"), {"16:30"})
        self.assertEqual(ts.format_time(redmond), "3:00 AM")
        self.assertEqual(ts.format_date(redmond), "12/29/2026")
        self.assertFalse(ts.is_daytime(redmond))
        self.assertTrue(ts.is_daytime(redmond.replace(hour=12)))
        # IST is UTC+5:30, PST is UTC-8 → Kolkata is 13h30 ahead.
        self.assertEqual(ts.difference_minutes(kolkata, redmond), 13 * 60 + 30)
        self.assertEqual(ts.narrow_difference(redmond, kolkata), "-13 hours 30 minutes")
        self.assertEqual(ts.describe_difference(kolkata, redmond), "13 hours 30 minutes ahead")
        self.assertEqual(ts.narrow_difference(kolkata, kolkata), "same time")
        self.assertEqual(ts.time_parts(redmond), ("3", "00", "AM"))

    def test_dst_transition(self):
        # New York is UTC-4 in July and UTC-5 in January.
        london = ts.get_city("london")
        ny = ts.get_city("new_york")
        summer = datetime(2026, 7, 1, 12, 0, tzinfo=timezone.utc)
        winter = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
        self.assertEqual(ts.difference_minutes(ts.city_datetime(ny, summer), ts.city_datetime(london, summer)), -5 * 60)
        self.assertEqual(ts.difference_minutes(ts.city_datetime(ny, winter), ts.city_datetime(london, winter)), -5 * 60)
        self.assertEqual(ts.difference_minutes(ts.city_datetime(london, summer), ts.city_datetime(ny, summer)), 5 * 60)


class AlarmServiceTests(TempStorageMixin, unittest.TestCase):
    def setUp(self):
        self.storage = self.make_storage()
        self.now = datetime(2026, 12, 29, 16, 30, tzinfo=timezone(timedelta(hours=5, minutes=30)))
        self.svc = AlarmService(self.storage, now_fn=lambda: self.now)

    def test_one_time_alarm_rings_and_disables(self):
        a = self.svc.add_alarm(16, 31, "Tea", enabled=True, snooze_minutes=10)
        self.assertEqual(a.next_fire, datetime(2026, 12, 29, 16, 31, tzinfo=self.now.tzinfo))
        self.assertEqual(self.svc.time_until_text(a), "in 1 minute")
        self.assertEqual(self.svc.tick(self.now), [])
        self.now = datetime(2026, 12, 29, 16, 31, 0, 100000, tzinfo=self.now.tzinfo)
        due = self.svc.tick()
        self.assertEqual([d.id for d in due], [a.id])
        self.assertTrue(self.svc.is_ringing(a.id))
        self.assertFalse(a.enabled)
        self.assertIsNone(a.next_fire)
        # ticking again does not double-ring
        self.assertEqual(self.svc.tick(), [])
        self.assertFalse(a.enabled)
        self.assertEqual(AlarmService(Storage(self.storage.path), now_fn=lambda: self.now).get(a.id).enabled, False)
        self.assertTrue(self.svc.dismiss(a.id))
        self.assertFalse(self.svc.is_ringing(a.id))

    def test_alarm_tomorrow_when_time_passed(self):
        a = self.svc.add_alarm(7, 0, "Morning")
        self.assertEqual(a.next_fire.date(), date(2026, 12, 30))

    def test_repeat_days_and_reschedule(self):
        # 2026-12-29 is a Tuesday (weekday 1). Repeat Mondays & Wednesdays.
        a = self.svc.add_alarm(8, 0, "Gym", repeat=True, repeat_days=[0, 2])
        self.assertEqual(a.repeat_text(), "M, We")
        self.assertEqual(a.next_fire.date(), date(2026, 12, 30))  # Wednesday
        self.now = datetime(2026, 12, 30, 8, 0, tzinfo=self.now.tzinfo)
        due = self.svc.tick()
        self.assertEqual([d.id for d in due], [a.id])
        self.assertTrue(a.enabled)
        self.assertEqual(a.next_fire.date(), date(2027, 1, 4))  # next Monday
        self.svc.dismiss(a.id)

    def test_repeat_shortcuts(self):
        self.assertEqual(self.svc.add_alarm(1, 0, repeat=True, repeat_days=[0, 1, 2, 3, 4]).repeat_text(), "Weekdays")
        self.assertEqual(self.svc.add_alarm(2, 0, repeat=True, repeat_days=[5, 6]).repeat_text(), "Weekends")
        self.assertEqual(self.svc.add_alarm(3, 0, repeat=True, repeat_days=[]).repeat_text(), "Every day")
        self.assertEqual(self.svc.add_alarm(4, 0, repeat=False).repeat_text(), "Once")

    def test_snooze_and_rerring(self):
        a = self.svc.add_alarm(16, 31, "Call")
        self.now = datetime(2026, 12, 29, 16, 31, 0, 600000, tzinfo=self.now.tzinfo)
        self.assertEqual(len(self.svc.tick()), 1)
        self.svc.snooze(a.id)
        self.assertNotIn(a.id, self.svc.ringing)
        self.assertIn("Snoozed", self.svc.time_until_text(a))
        self.assertEqual(a.snooze_until, self.now.timestamp() + 600)
        self.assertFalse(a.enabled is False and a.next_fire is None)
        # Not yet due
        self.now += timedelta(minutes=9)
        self.assertEqual(self.svc.tick(), [])
        self.now += timedelta(minutes=1)
        due = self.svc.tick()
        self.assertEqual([d.id for d in due], [a.id])
        self.assertFalse(a.enabled)  # one-time alarm switches off after final ring
        self.svc.dismiss(a.id)

    def test_snooze_survives_restart(self):
        a = self.svc.add_alarm(16, 31, "Call")
        self.now = datetime(2026, 12, 29, 16, 31, 0, 600000, tzinfo=self.now.tzinfo)
        self.svc.tick()
        self.svc.snooze(a.id, 15)
        self.now += timedelta(minutes=5)
        restarted = AlarmService(Storage(self.storage.path), now_fn=lambda: self.now)
        b = restarted.get(a.id)
        self.assertTrue(b.enabled)
        self.assertEqual(b.snooze_until, a.snooze_until)
        self.assertEqual(restarted.tick(), [])
        self.now += timedelta(minutes=10)
        self.assertEqual([x.id for x in restarted.tick()], [a.id])

    def test_edit_toggle_delete(self):
        a = self.svc.add_alarm(9, 15, "Standup", repeat=True, repeat_days=[0, 1, 2, 3, 4], sound="Sunrise", snooze_minutes=15)
        self.svc.update_alarm(a.id, hour=10, minute=5, label="  Daily   standup  ", sound="Classic", snooze_minutes=30)
        self.assertEqual((a.hour, a.minute, a.label, a.sound, a.snooze_minutes), (10, 5, "Daily standup", "Classic", 30))
        self.svc.set_enabled(a.id, False)
        self.assertIsNone(a.next_fire)
        self.assertEqual(self.svc.time_until_text(a), "Off")
        self.svc.set_enabled(a.id, True)
        self.assertIsNotNone(a.next_fire)
        with self.assertRaises(ValueError):
            self.svc.update_alarm(a.id, hour=24)
        with self.assertRaises(ValueError):
            self.svc.add_alarm(1, 0, sound="Nope")
        with self.assertRaises(KeyError):
            self.svc.update_alarm("missing", hour=1)
        self.assertTrue(self.svc.delete_alarm(a.id))
        self.assertFalse(self.svc.delete_alarm(a.id))
        self.assertEqual(AlarmService(Storage(self.storage.path)).alarms, [])

    def test_default_label_and_constants(self):
        a = self.svc.add_alarm(5, 0, "   ")
        self.assertEqual(a.label, "Alarm")
        self.assertEqual(set(ALARM_SOUNDS), {"Chimes", "Sunrise", "Classic"})
        self.assertEqual(snooze_text(1), "1 minute")

    def test_malformed_entries_skipped(self):
        self.storage.set("alarms", [{"hour": 7}, {"id": "bad", "hour": 99, "minute": 0}, {"id": "ok", "hour": 7, "minute": 0}])
        svc = AlarmService(self.storage, now_fn=lambda: self.now)
        self.assertEqual([a.id for a in svc.alarms], ["ok"])


class TimerServiceTests(TempStorageMixin, unittest.TestCase):
    def setUp(self):
        self.storage = self.make_storage()
        self.now = 1000.0
        self.svc = TimerService(self.storage, clock=lambda: self.now)

    def test_formatters(self):
        self.assertEqual(format_clock(3661), "01:01:01")
        self.assertEqual(format_clock(99 * 3600 + 59 * 60 + 59), "99:59:59")
        self.assertEqual(format_clock(10**9), "99:59:59")
        self.assertEqual(display_seconds(1001), 2)
        self.assertEqual(display_seconds(0), 0)

    def test_defaults_and_persistence(self):
        self.assertEqual([(t.name, t.total_ms) for t in self.svc.timers], [(n, s * 1000) for n, s in DEFAULT_TIMERS])
        self.assertEqual(self.svc.next_default_name(), "Timer (1)")
        t = self.svc.add_timer("Tea", 90)
        self.assertEqual(self.svc.next_default_name(), "Timer (1)")
        self.assertEqual(t.state, IDLE)
        self.assertEqual(t.total_ms, 90000)
        reloaded = TimerService(Storage(self.storage.path))
        self.assertEqual([x.name for x in reloaded.timers], ["1 min", "3 min", "5 min", "10 min", "Tea"])
        self.assertEqual(reloaded.timers[-1].state, IDLE)

    def test_countdown_pause_resume_finish(self):
        t = self.svc.add_timer("One", 2)
        self.svc.start(t.id)
        self.assertEqual(t.state, RUNNING)
        self.now += 0.4
        display, state, progress = self.svc.snapshot(t.id)
        self.assertEqual((display, state), (2, RUNNING))
        self.assertAlmostEqual(progress, 0.2, places=6)
        self.now += 0.7  # 1.1s elapsed
        self.assertAlmostEqual(self.svc.snapshot(t.id)[2], 0.55, places=6)
        self.svc.pause(t.id)
        self.assertEqual(t.state, PAUSED)
        paused_remaining = t.remaining_ms
        self.now += 50
        self.assertEqual(t.remaining_ms, paused_remaining)
        self.svc.toggle(t.id)
        self.assertEqual(t.state, RUNNING)
        self.now += 0.95
        self.assertNotEqual(t.state, FINISHED)
        finished = self.svc.tick()
        self.assertEqual([x.id for x in finished], [t.id])
        self.assertEqual(t.state, FINISHED)
        self.assertEqual(self.svc.tick(), [])  # reported once
        self.assertEqual(t.remaining_ms, 0)
        self.svc.restart(t.id)
        self.assertEqual(t.state, RUNNING)
        self.assertEqual(t.remaining_ms, 2000)
        self.svc.dismiss(t.id) if t.state == FINISHED else self.svc.reset(t.id)
        self.assertEqual(t.state, IDLE)
        self.svc.dismiss(t.id)
        self.assertEqual(t.remaining_ms, 2000)

    def test_multiple_running_timers(self):
        a = self.svc.add_timer("A", 1)
        b = self.svc.add_timer("B", 3)
        self.svc.start(a.id)
        self.svc.start(b.id)
        self.now += 1.0
        self.assertEqual([x.id for x in self.svc.tick()], [a.id])
        self.assertEqual(b.state, RUNNING)
        self.now += 2.0
        self.assertEqual([x.id for x in self.svc.tick()], [b.id])

    def test_edit_delete_validation(self):
        t = self.svc.add_timer("Old", 60)
        self.svc.update_timer(t.id, "New", 75)
        self.assertEqual((t.name, t.total_ms, t.remaining_ms, t.state), ("New", 75000, 75000, IDLE))
        self.assertEqual(self.svc.next_default_name(), "Timer (1)")
        with self.assertRaises(ValueError):
            self.svc.add_timer("Zero", 0)
        with self.assertRaises(ValueError):
            self.svc.add_timer("Too long", 100 * 3600)
        self.assertTrue(self.svc.delete_timer(t.id))
        self.assertIsNone(self.svc.get(t.id))

    def test_delete_all_persists_empty(self):
        for t in list(self.svc.timers):
            self.svc.delete_timer(t.id)
        again = TimerService(Storage(self.storage.path))
        self.assertEqual(again.timers, [])


class StopwatchTests(unittest.TestCase):
    def test_format(self):
        self.assertEqual(format_elapsed(0), "00:00:00.00")
        self.assertEqual(format_elapsed(1.239), "00:00:01.23")  # truncates
        self.assertEqual(format_elapsed(3661.999), "01:01:01.99")

    def test_start_stop_laps(self):
        now = [10.0]
        s = StopwatchService(clock=lambda: now[0])
        self.assertEqual(s.elapsed(), 0)
        self.assertIsNone(s.lap())
        s.start()
        now[0] = 11.25
        lap1 = s.lap()
        self.assertEqual((lap1.number, round(lap1.lap_time, 2), round(lap1.total, 2)), (1, 1.25, 1.25))
        now[0] = 13.5
        lap2 = s.lap()
        self.assertEqual((lap2.number, round(lap2.lap_time, 2), round(lap2.total, 2)), (2, 2.25, 3.5))
        now[0] = 14.0
        s.stop()
        self.assertFalse(s.running)
        self.assertAlmostEqual(s.elapsed(), 4.0)
        now[0] = 100.0
        self.assertAlmostEqual(s.elapsed(), 4.0)
        s.start()
        now[0] = 102.0
        self.assertAlmostEqual(s.elapsed(), 6.0)
        s.reset()
        self.assertEqual((s.running, s.elapsed(), s.laps), (False, 0.0, []))
        self.assertEqual(format_elapsed(6.0), "00:00:06.00")

    def test_best_worst(self):
        now = [0.0]
        s = StopwatchService(clock=lambda: now[0])
        s.start()
        for dt in (2.0, 1.0, 3.0):
            now[0] += dt
            s.lap()
        self.assertEqual(s.best_worst_numbers(), (2, 3))


class FocusServiceTests(unittest.TestCase):
    def make(self, clock, today=lambda: date(2026, 12, 29)):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        storage = Storage(Path(self._tmp.name) / "state.json")
        return FocusService(storage, clock=lambda: clock[0], today_fn=today), storage

    def test_goal_display_and_format(self):
        self.assertEqual(goal_display(60), ("1", "hour"))
        self.assertEqual(goal_display(120), ("2", "hours"))
        self.assertEqual(goal_display(90), ("90", "minutes"))
        self.assertEqual(format_remaining(0), "00:00")
        self.assertEqual(format_remaining(59.2), "01:00")
        self.assertEqual(format_remaining(3599), "59:59")
        self.assertEqual(format_remaining(3600), "1:00:00")

    def test_cycle_focus_short_break_long_break(self):
        clock = [0.0]
        today = [date(2026, 12, 29)]
        svc, storage = self.make(clock, lambda: today[0])
        svc.update_settings(focus_minutes=30, short_break_minutes=2, long_break_minutes=5, periods_before_long_break=2)
        self.assertEqual(svc.phase, None)
        self.assertTrue(svc.start())
        self.assertFalse(svc.start())
        self.assertEqual(svc.phase, PHASE_FOCUS)
        self.assertEqual(svc.phase_label(), "Focusing")
        self.assertEqual(svc.remaining_seconds(), 1800)
        clock[0] = 900
        self.assertEqual(svc.tick(), [])
        self.assertEqual(svc.today_minutes(), 15)
        self.assertAlmostEqual(svc.progress(), 0.5)
        clock[0] = 1800
        events = svc.tick()
        self.assertEqual(events[0]["type"], "focus_complete")
        self.assertEqual(events[0]["next"], PHASE_SHORT_BREAK)
        self.assertEqual(events[0]["break_minutes"], 2)
        self.assertEqual(svc.phase, PHASE_SHORT_BREAK)
        self.assertEqual(svc.phase_label(), "Short break")
        self.assertEqual(svc.today_minutes(), 30)
        self.assertEqual(svc.remaining_seconds(), 120)
        # break time does not add focus minutes
        clock[0] = 1860
        self.assertEqual(svc.today_minutes(), 30)
        clock[0] = 1920
        events = svc.tick()
        self.assertEqual(events[0]["type"], "break_complete")
        self.assertEqual(svc.phase, PHASE_FOCUS)
        self.assertEqual(svc.session_breaks_completed, 1)
        # second focus period ends -> long break
        clock[0] = 3720
        events = svc.tick()
        self.assertEqual(events[0]["next"], PHASE_LONG_BREAK)
        self.assertEqual(events[0]["break_minutes"], 5)
        self.assertEqual(svc.session_focus_completed, 2)
        self.assertEqual(svc.today_minutes(), 60)
        # skip break starts focus immediately
        clock[0] = 3800
        self.assertTrue(svc.skip_break())
        self.assertEqual(svc.phase, PHASE_FOCUS)
        self.assertEqual(svc.remaining_seconds(), 1800)
        self.assertEqual(svc.session_breaks_completed, 2)
        summary = svc.end_session()
        self.assertEqual(summary, {"focus_completed": 2, "breaks_completed": 2})
        self.assertFalse(svc.active)
        self.assertEqual(svc.phase, None)
        self.assertEqual(svc.today_minutes(), 60)
        # history persisted
        again = FocusService(Storage(storage.path), clock=lambda: clock[0], today_fn=lambda: today[0])
        self.assertEqual(again.today_minutes(), 60)
        self.assertEqual(again.settings["focus_minutes"], 30)

    def test_legacy_short_focus_loads_as_30_and_breaks_at_30_minutes(self):
        clock = [0.0]
        with tempfile.TemporaryDirectory() as tmp:
            storage = Storage(Path(tmp) / "state.json")
            storage.set("focus_settings", {"focus_minutes": 25})
            svc = FocusService(storage, clock=lambda: clock[0])
            self.assertEqual(svc.settings["focus_minutes"], 30)
            self.assertTrue(svc.start())
            self.assertEqual(svc.remaining_seconds(), 1800)
            clock[0] = 1799
            self.assertEqual(svc.tick(), [])
            self.assertEqual(svc.phase, PHASE_FOCUS)
            clock[0] = 1800
            events = svc.tick()
            self.assertEqual(
                events[0],
                {
                    "type": "focus_complete",
                    "next": PHASE_SHORT_BREAK,
                    "break_minutes": 5,
                    "focus_completed": 1,
                },
            )
            self.assertEqual(svc.phase, PHASE_SHORT_BREAK)
            self.assertEqual(svc.today_minutes(), 30)
            self.assertEqual(svc.remaining_seconds(), 300)
            svc.end_session()

    def test_pause_resume_does_not_count_paused_time(self):
        clock = [0.0]
        svc, _ = self.make(clock)
        svc.start()
        clock[0] = 60
        svc.tick()
        self.assertEqual(svc.today_minutes(), 1)
        self.assertTrue(svc.pause())
        self.assertFalse(svc.pause())
        self.assertEqual(svc.phase_label(), "Paused")
        clock[0] = 600
        self.assertEqual(svc.tick(), [])
        self.assertEqual(svc.today_minutes(), 1)
        self.assertEqual(svc.remaining_seconds(), 1740)
        self.assertTrue(svc.paused)
        self.assertTrue(svc.active)
        svc.resume()
        self.assertFalse(svc.paused)
        clock[0] = 660
        svc.tick()
        self.assertEqual(svc.today_minutes(), 2)
        self.assertEqual(svc.remaining_seconds(), 1680)
        svc.end_session()

    def test_skip_breaks_setting(self):
        clock = [0.0]
        svc, _ = self.make(clock)
        svc.update_settings(focus_minutes=30, skip_breaks=True)
        svc.start()
        clock[0] = 1800
        events = svc.tick()
        self.assertEqual(events[0]["type"], "focus_complete")
        self.assertEqual(events[0]["next"], PHASE_FOCUS)
        self.assertTrue(events[0]["skipped_breaks"])
        self.assertEqual(svc.phase, PHASE_FOCUS)
        self.assertEqual(svc.today_minutes(), 30)
        svc.end_session()

    def test_settings_validation(self):
        svc, _ = self.make([0.0])
        self.assertEqual(svc.settings, DEFAULT_SETTINGS)
        self.assertEqual(svc.settings["focus_minutes"], 30)
        for invalid in (0, 29, -5, 241):
            with self.subTest(focus_minutes=invalid), self.assertRaises(ValueError):
                svc.update_settings(focus_minutes=invalid)
        self.assertEqual(svc.settings["focus_minutes"], 30, "rejected values leave settings unchanged")
        svc.update_settings(focus_minutes=30)
        self.assertEqual(svc.settings["focus_minutes"], 30)
        svc.update_settings(focus_minutes=240)
        self.assertEqual(svc.settings["focus_minutes"], 240)
        svc.update_settings(focus_minutes=30)
        with self.assertRaises(ValueError):
            svc.update_settings(long_break_minutes=1)  # shorter than default short break 5
        with self.assertRaises(ValueError):
            svc.update_settings(ambient_sound="Thunder")
        with self.assertRaises(ValueError):
            svc.update_settings(nope=1)
        svc.update_settings(short_break_minutes=10, long_break_minutes=20, periods_before_long_break=3)
        self.assertEqual(svc.settings["periods_before_long_break"], 3)
        with self.assertRaises(ValueError):
            svc.update_settings(short_break_minutes=30)  # longer than long break 20

    def test_statistics_streak_and_clear(self):
        clock = [0.0]
        today = [date(2026, 12, 29)]
        svc, storage = self.make(clock, lambda: today[0])
        svc.update_settings(focus_minutes=30, skip_breaks=True, daily_goal_minutes=120)
        # Focus 30 minutes yesterday (one complete period)
        today[0] = date(2026, 12, 28)
        svc.start()
        clock[0] = 1800
        events = svc.tick()
        self.assertEqual(events[0]["next"], PHASE_FOCUS)  # breaks skipped
        svc.end_session()
        # Two complete focus periods today (60 minutes)
        today[0] = date(2026, 12, 29)
        for _ in range(2):
            svc.start()
            clock[0] += 1800
            svc.tick()
            svc.end_session()
        self.assertEqual(svc.yesterday_minutes(), 30)
        self.assertEqual(svc.today_minutes(), 60)
        self.assertEqual(svc.streak_days(), 2)
        self.assertAlmostEqual(svc.goal_progress(), 0.5, places=6)
        # A gap yesterday breaks the streak unless today still counts.
        today[0] = date(2026, 12, 31)
        self.assertEqual(svc.streak_days(), 0)
        today[0] = date(2026, 12, 30)  # yesterday and the day before still count
        self.assertEqual(svc.streak_days(), 2)
        svc.clear_history()
        self.assertEqual((svc.today_minutes(), svc.yesterday_minutes(), svc.streak_days()), (0, 0, 0))
        self.assertEqual(Storage(storage.path).get("focus_history"), {})

    def test_large_time_jump_handled(self):
        clock = [0.0]
        svc, _ = self.make(clock)
        svc.update_settings(focus_minutes=30, short_break_minutes=1)
        svc.start()
        clock[0] = 24 * 3600  # even if the machine sleeps for a day
        start = __import__("time").perf_counter()
        events = svc.tick()
        self.assertLess(__import__("time").perf_counter() - start, 1.0)
        self.assertGreater(len(events), 10)
        svc.end_session()


class SoundServiceTests(unittest.TestCase):
    def test_dummy_channels(self):
        s = SoundService(backend="dummy")
        self.assertEqual(s.backend_name, "dummy")
        s.play_alert("alarm_chimes.wav", loop=True)
        self.assertEqual(s.current_alert, "alarm_chimes.wav")
        self.assertEqual(s.channel_state(ALERT), "playing")
        self.assertEqual(SoundService(backend="dummy").backend.name, "dummy")
        s.play_chime("focus_chime.wav")
        self.assertEqual(s.chime_history, ["focus_chime.wav"])
        s.set_ambient("ambient_soft_rain.wav")
        self.assertEqual(s.current_ambient, "ambient_soft_rain.wav")
        s.set_ambient("ambient_soft_rain.wav")
        self.assertEqual(s.ambient_history, ["ambient_soft_rain.wav"])
        s.stop_alert()
        self.assertIsNone(s.current_alert)
        s.stop_ambient()
        self.assertIsNone(s.current_ambient)
        self.assertEqual(s.ambient_history, ["ambient_soft_rain.wav", None])

    def test_qt_backend_passes_plain_integer_loop_counts(self):
        """Regression: PySide6 6.12 rejects QSoundEffect.Infinite where an int is required."""
        from enum import IntEnum
        from types import ModuleType
        from unittest.mock import patch

        class FakeStatus(IntEnum):
            Null = 0
            Loading = 1
            Ready = 2
            Error = 3

        class FakeLoop(IntEnum):
            Infinite = -2

        class FakeSoundEffect:
            Status = FakeStatus
            Loop = FakeLoop
            Infinite = FakeLoop.Infinite

            def __init__(self):
                self._status = FakeStatus.Null
                self._playing = False
                self._loops = 1
                self._source = None
                self._volume = 1.0

                class Signal:
                    def connect(self, _slot):
                        pass

                self.statusChanged = Signal()

            def stop(self):
                self._playing = False

            def setSource(self, url):
                self._source = url
                self._status = FakeStatus.Ready

            def source(self):
                return self._source

            def setLoopCount(self, count):
                # The real binding only accepts a Python int here, not the enum.
                if type(count) is not int:
                    raise TypeError("setLoopCount expects an int")
                self._loops = count

            def loopCount(self):
                return self._loops

            def setVolume(self, volume):
                self._volume = float(volume)

            def play(self):
                self._playing = True

            def isPlaying(self):
                return self._playing

            def status(self):
                return self._status

        fake_module = ModuleType("PySide6.QtMultimedia")
        fake_module.QSoundEffect = FakeSoundEffect
        with patch.dict(sys.modules, {"PySide6.QtMultimedia": fake_module}):
            backend = _QtBackend()
            self.assertEqual(backend.state(ALERT), "stopped")
            backend.play(ALERT, ROOT / "assets" / "sounds" / "alarm_chimes.wav", True, 0.9)
            backend.play(CHIME, ROOT / "assets" / "sounds" / "focus_chime.wav", False, 0.85)
            alert, chime = backend._effects[ALERT], backend._effects[CHIME]
            self.assertEqual(alert.loopCount(), -2)
            self.assertIs(type(alert.loopCount()), int)
            self.assertEqual(chime.loopCount(), 1)
            self.assertEqual(backend.state(ALERT), "playing")
            self.assertEqual(backend.state(CHIME), "playing")
            backend.stop(ALERT)
            self.assertEqual(backend.state(ALERT), "ready")
            # Qt 6 has no QSoundEffect.error(); the adapter reports the failed source itself.
            alert._status = FakeStatus.Error
            self.assertEqual(backend.error(ALERT), "could not load alarm_chimes.wav")


if __name__ == "__main__":
    unittest.main(verbosity=2)
