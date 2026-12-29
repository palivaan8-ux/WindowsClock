"""Focus-session state machine, daily progress and statistics (no Qt imports)."""
from __future__ import annotations

import math
import time
from datetime import date, timedelta
from typing import Any, Callable

from .storage import Storage

PHASE_FOCUS = "focus"
PHASE_SHORT_BREAK = "short_break"
PHASE_LONG_BREAK = "long_break"
BREAK_PHASES = (PHASE_SHORT_BREAK, PHASE_LONG_BREAK)
AMBIENT_OPTIONS = ["None", "Soft rain", "Brown noise"]
MIN_FOCUS_MINUTES = 30
MAX_FOCUS_MINUTES = 240

DEFAULT_SETTINGS: dict[str, Any] = {
    "focus_minutes": MIN_FOCUS_MINUTES,
    "skip_breaks": False,
    "short_break_minutes": 5,
    "long_break_minutes": 15,
    "periods_before_long_break": 4,
    "daily_goal_minutes": 60,
    "end_of_session_sound": True,
    "end_of_break_sound": True,
    "ambient_sound": "None",
}

_INT_RANGES = {
    "focus_minutes": (MIN_FOCUS_MINUTES, MAX_FOCUS_MINUTES),
    "short_break_minutes": (1, 60),
    "long_break_minutes": (1, 240),
    "periods_before_long_break": (2, 12),
    "daily_goal_minutes": (5, 720),
}
_BOOL_KEYS = ("skip_breaks", "end_of_session_sound", "end_of_break_sound")


def goal_display(goal_minutes: int) -> tuple[str, str]:
    """Return (big value, unit) for the daily-goal ring, e.g. (1, 'hour')."""
    if goal_minutes >= 60 and goal_minutes % 60 == 0:
        hours = goal_minutes // 60
        return str(hours), "hour" if hours == 1 else "hours"
    return str(goal_minutes), "min" if goal_minutes == 60 else "minutes"


def format_remaining(remaining_seconds: float) -> str:
    """Countdown text: MM:SS under an hour, H:MM:SS otherwise (rounds up partial seconds)."""
    total = 0 if remaining_seconds <= 0 else int(math.ceil(remaining_seconds - 1e-9))
    hours, rem = divmod(total, 3600)
    minutes, seconds = divmod(rem, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"


class FocusService:
    def __init__(
        self,
        storage: Storage | None = None,
        clock: Callable[[], float] = time.monotonic,
        today_fn: Callable[[], date] = date.today,
        persist: bool = True,
    ) -> None:
        self.storage = storage
        self._clock = clock
        self._today_fn = today_fn
        self.persist = persist
        self.settings: dict[str, Any] = dict(DEFAULT_SETTINGS)
        self.history: dict[str, float] = {}  # ISO date -> focused seconds
        self._unsaved_seconds = 0.0

        # runtime state
        self.phase: str | None = None
        self.paused: bool = False
        self._phase_total_seconds: float = 0.0
        self._end_at: float | None = None
        self._remaining_at_pause: float = 0.0
        self._last_accrual: float | None = None
        self.periods_since_long_break: int = 0
        self.session_focus_completed: int = 0
        self.session_breaks_completed: int = 0
        self._load()

    # ------------------------------------------------------------- persistence
    def _load(self) -> None:
        if not (self.storage and self.persist):
            return
        raw_settings = self.storage.get("focus_settings")
        if isinstance(raw_settings, dict):
            for key in DEFAULT_SETTINGS:
                if key in raw_settings:
                    try:
                        self._assign_setting(key, raw_settings[key])
                    except ValueError:
                        continue
        raw_history = self.storage.get("focus_history")
        if isinstance(raw_history, dict):
            for key, value in raw_history.items():
                try:
                    date.fromisoformat(key)
                    seconds = float(value)
                except (ValueError, TypeError):
                    continue
                if seconds > 0:
                    self.history[key] = seconds

    def _assign_setting(self, key: str, value: Any) -> None:
        if key in _INT_RANGES:
            lo, hi = _INT_RANGES[key]
            try:
                number = int(value)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"{key} must be a whole number") from exc
            if not lo <= number <= hi:
                raise ValueError(f"{key} must be between {lo} and {hi}")
            self.settings[key] = number
        elif key in _BOOL_KEYS:
            self.settings[key] = bool(value)
        elif key == "ambient_sound":
            if value not in AMBIENT_OPTIONS:
                raise ValueError(f"Unknown ambient sound: {value}")
            self.settings[key] = value
        else:
            raise ValueError(f"Unknown focus setting: {key}")

    def save_settings(self) -> None:
        if self.storage and self.persist:
            self.storage.set("focus_settings", dict(self.settings))

    def update_settings(self, **changes: Any) -> dict[str, Any]:
        """Validate and apply settings. Raises ValueError on invalid keys or values (nothing applied)."""
        staged: dict[str, Any] = {}
        for key, value in changes.items():
            if key not in DEFAULT_SETTINGS:
                raise ValueError(f"Unknown focus setting: {key}")
            if key in _INT_RANGES:
                lo, hi = _INT_RANGES[key]
                try:
                    number = int(value)
                except (TypeError, ValueError) as exc:
                    raise ValueError(f"{key} must be a whole number") from exc
                if not lo <= number <= hi:
                    raise ValueError(f"{key} must be between {lo} and {hi}")
                staged[key] = number
            elif key in _BOOL_KEYS:
                staged[key] = bool(value)
            elif key == "ambient_sound":
                if value not in AMBIENT_OPTIONS:
                    raise ValueError(f"Unknown ambient sound: {value}")
                staged[key] = value
        effective_short = staged.get("short_break_minutes", self.settings["short_break_minutes"])
        effective_long = staged.get("long_break_minutes", self.settings["long_break_minutes"])
        if effective_long < effective_short:
            raise ValueError("The long break cannot be shorter than the short break")
        self.settings.update(staged)
        self.save_settings()
        return dict(self.settings)

    def _save_history(self) -> None:
        self._unsaved_seconds = 0.0
        if not (self.storage and self.persist):
            return
        # keep a bit more than a year so streaks around New Year stay intact
        cutoff = (self._today_fn() - timedelta(days=400)).isoformat()
        for key in [k for k in self.history if k < cutoff]:
            del self.history[key]
        self.storage.set("focus_history", {k: round(v, 3) for k, v in self.history.items() if v > 0})

    def clear_history(self) -> None:
        """Reset completed focus minutes and streaks (does not touch alarms or timers)."""
        self.history.clear()
        self._save_history()

    # ------------------------------------------------------------------ status
    @property
    def active(self) -> bool:
        return self.phase is not None

    @property
    def in_break(self) -> bool:
        return self.phase in BREAK_PHASES

    def phase_label(self) -> str:
        if self.phase is None:
            return "Ready"
        if self.paused:
            return "Paused"
        return {
            PHASE_FOCUS: "Focusing",
            PHASE_SHORT_BREAK: "Short break",
            PHASE_LONG_BREAK: "Long break",
        }[self.phase]

    def phase_total_seconds(self) -> float:
        return self._phase_total_seconds

    def remaining_seconds(self) -> float:
        if self.phase is None:
            return 0.0
        if self.paused:
            return max(0.0, self._remaining_at_pause)
        if self._end_at is None:
            return 0.0
        return max(0.0, self._end_at - self._clock())

    def progress(self) -> float:
        total = self._phase_total_seconds
        if total <= 0:
            return 0.0
        return max(0.0, min(1.0, 1.0 - self.remaining_seconds() / total))

    # ------------------------------------------------------------------ control
    def start(self) -> bool:
        """Begin a focus period with the configured duration."""
        if self.phase is not None:
            return False
        now = self._clock()
        self.phase = PHASE_FOCUS
        self.paused = False
        self._phase_total_seconds = float(self.settings["focus_minutes"] * 60)
        self._end_at = now + self._phase_total_seconds
        self._remaining_at_pause = 0.0
        self._last_accrual = now
        self.periods_since_long_break = 0
        self.session_focus_completed = 0
        self.session_breaks_completed = 0
        return True

    def _credit(self, seconds: float, day: date | None = None) -> None:
        if seconds <= 0:
            return
        key = (day or self._today_fn()).isoformat()
        self.history[key] = self.history.get(key, 0.0) + seconds
        self._unsaved_seconds += seconds

    def _accrue_focus(self, until: float) -> None:
        if self.phase == PHASE_FOCUS and not self.paused and self._last_accrual is not None:
            delta = until - self._last_accrual
            if delta > 0:
                self._credit(delta)
            self._last_accrual = until

    def pause(self) -> bool:
        if self.phase is None or self.paused:
            return False
        now = self._clock()
        self._accrue_focus(now)
        self._remaining_at_pause = max(0.0, (self._end_at or now) - now)
        self._end_at = None
        self.paused = True
        self._last_accrual = None
        self._save_history()
        return True

    def resume(self) -> bool:
        if self.phase is None or not self.paused:
            return False
        now = self._clock()
        self._end_at = now + self._remaining_at_pause
        self._last_accrual = now
        self.paused = False
        return True

    def toggle_pause(self) -> bool:
        """Returns True if the session is now paused, False if it resumed or was inactive."""
        if self.paused:
            self.resume()
            return False
        if self.phase is not None:
            self.pause()
            return True
        return False

    def _begin_next_focus(self, at: float) -> None:
        self.phase = PHASE_FOCUS
        self._phase_total_seconds = float(self.settings["focus_minutes"] * 60)
        self._end_at = at + self._phase_total_seconds
        self._last_accrual = at
        self._remaining_at_pause = 0.0

    def skip_break(self) -> bool:
        """End the current break early and start the next focus period right away."""
        if self.phase not in BREAK_PHASES or self.paused:
            return False
        now = self._clock()
        self.session_breaks_completed += 1
        self._begin_next_focus(now)
        return True

    def end_session(self) -> dict[str, int]:
        """Stop the session. Completed focus time already earned is kept."""
        if self.phase is None:
            return {"focus_completed": 0, "breaks_completed": 0}
        if self.phase == PHASE_FOCUS and not self.paused:
            self._accrue_focus(self._clock())
        summary = {"focus_completed": self.session_focus_completed, "breaks_completed": self.session_breaks_completed}
        self.phase = None
        self.paused = False
        self._end_at = None
        self._last_accrual = None
        self._remaining_at_pause = 0.0
        self._phase_total_seconds = 0.0
        self.periods_since_long_break = 0
        self._save_history()
        return summary

    # ------------------------------------------------------------------ ticking
    def tick(self, now: float | None = None) -> list[dict[str, Any]]:
        """Advance state. Returns events: focus_complete, break_complete (and skipped variants absent)."""
        events: list[dict[str, Any]] = []
        if self.phase is None or self.paused or self._end_at is None:
            return events
        now = self._clock() if now is None else float(now)
        guard = 0
        while self.phase is not None and self._end_at is not None and now >= self._end_at and guard < 10_000:
            guard += 1
            boundary = self._end_at
            if self.phase == PHASE_FOCUS:
                self._accrue_focus(boundary)
                self.session_focus_completed += 1
                self.periods_since_long_break += 1
                if self.settings["skip_breaks"]:
                    self._begin_next_focus(boundary)
                    events.append(
                        {
                            "type": "focus_complete",
                            "next": PHASE_FOCUS,
                            "focus_completed": self.session_focus_completed,
                            "skipped_breaks": True,
                        }
                    )
                else:
                    k = int(self.settings["periods_before_long_break"])
                    if self.periods_since_long_break >= k:
                        self.phase = PHASE_LONG_BREAK
                        self.periods_since_long_break = 0
                        break_minutes = int(self.settings["long_break_minutes"])
                    else:
                        self.phase = PHASE_SHORT_BREAK
                        break_minutes = int(self.settings["short_break_minutes"])
                    self._phase_total_seconds = float(break_minutes * 60)
                    self._end_at = boundary + self._phase_total_seconds
                    self._last_accrual = boundary
                    events.append(
                        {
                            "type": "focus_complete",
                            "next": self.phase,
                            "break_minutes": break_minutes,
                            "focus_completed": self.session_focus_completed,
                        }
                    )
            else:
                finished_kind = self.phase
                self.session_breaks_completed += 1
                self._begin_next_focus(boundary)
                events.append(
                    {
                        "type": "break_complete",
                        "kind": finished_kind,
                        "breaks_completed": self.session_breaks_completed,
                    }
                )
        # Still inside the current phase: accrue focus time up to now.
        if self.phase == PHASE_FOCUS and not self.paused and self._end_at is not None and now < self._end_at:
            self._accrue_focus(now)
        if self._unsaved_seconds >= 5.0 or events:
            self._save_history()
        return events

    # ------------------------------------------------------------- statistics
    def seconds_for_day(self, day: date | None = None) -> float:
        day = day or self._today_fn()
        return self.history.get(day.isoformat(), 0.0)

    def minutes_for_day(self, day: date | None = None) -> int:
        return int(self.seconds_for_day(day) // 60)

    def today_minutes(self) -> int:
        return self.minutes_for_day(self._today_fn())

    def yesterday_minutes(self) -> int:
        return self.minutes_for_day(self._today_fn() - timedelta(days=1))

    def streak_days(self) -> int:
        """Consecutive days (ending today or yesterday) with at least one focused minute."""
        today = self._today_fn()
        cursor = today if self.seconds_for_day(today) >= 60 else today - timedelta(days=1)
        count = 0
        while self.seconds_for_day(cursor) >= 60 and count < 10_000:
            count += 1
            cursor -= timedelta(days=1)
        return count

    def goal_progress(self) -> float:
        goal_seconds = max(1, int(self.settings["daily_goal_minutes"])) * 60.0
        return max(0.0, min(1.0, self.seconds_for_day() / goal_seconds))
