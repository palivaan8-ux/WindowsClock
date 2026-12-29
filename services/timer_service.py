"""Countdown timer state machine and persistence (no Qt imports)."""
from __future__ import annotations

import math
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable

from .storage import Storage

MAX_TIMER_SECONDS = 99 * 3600 + 59 * 60 + 59
DEFAULT_TIMERS: list[tuple[str, int]] = [
    ("1 min", 60),
    ("3 min", 3 * 60),
    ("5 min", 5 * 60),
    ("10 min", 10 * 60),
]

IDLE = "idle"
RUNNING = "running"
PAUSED = "paused"
FINISHED = "finished"


@dataclass
class TimerItem:
    id: str
    name: str
    total_ms: int
    remaining_ms: int
    state: str = IDLE
    end_monotonic: float | None = field(default=None, repr=False, compare=False)

    @property
    def total_seconds(self) -> float:
        return self.total_ms / 1000.0

    def progress(self) -> float:
        """Fraction elapsed in [0, 1]."""
        if self.total_ms <= 0:
            return 0.0
        return max(0.0, min(1.0, 1.0 - self.remaining_ms / self.total_ms))

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "name": self.name, "total_ms": self.total_ms}

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "TimerItem":
        total = max(1000, min(MAX_TIMER_SECONDS * 1000, int(raw["total_ms"])))
        return cls(
            id=str(raw.get("id") or uuid.uuid4().hex[:10]),
            name=str(raw.get("name") or "Timer")[:60],
            total_ms=total,
            remaining_ms=total,
        )


def format_clock(total_seconds: int) -> str:
    """Format seconds as HH:MM:SS (clamped to 99:59:59)."""
    total_seconds = max(0, min(MAX_TIMER_SECONDS, int(total_seconds)))
    hours, rem = divmod(total_seconds, 3600)
    minutes, seconds = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def display_seconds(remaining_ms: int) -> int:
    """Countdown display rounds partial seconds up so a new timer shows its full duration."""
    if remaining_ms <= 0:
        return 0
    return max(0, int(math.ceil(remaining_ms / 1000.0 - 1e-9)))


class TimerService:
    def __init__(
        self,
        storage: Storage | None = None,
        clock: Callable[[], float] = time.monotonic,
        persist: bool = True,
    ) -> None:
        self.storage = storage
        self._clock = clock
        self.persist = persist
        self.timers: list[TimerItem] = []
        self._load()

    # ------------------------------------------------------------- persistence
    def _load(self) -> None:
        raw = self.storage.get("timers") if self.storage and self.persist else None
        loaded: list[TimerItem] = []
        if isinstance(raw, list):
            for item in raw:
                try:
                    loaded.append(TimerItem.from_dict(item))
                except (KeyError, TypeError, ValueError):
                    continue
        if not loaded and raw is None:
            # First launch: seed the friendly presets seen in Windows Clock.
            for name, seconds in DEFAULT_TIMERS:
                loaded.append(TimerItem(id=uuid.uuid4().hex[:10], name=name, total_ms=seconds * 1000, remaining_ms=seconds * 1000))
            self.timers = loaded
            self._save()
        else:
            self.timers = loaded

    def _save(self) -> None:
        if self.storage and self.persist:
            self.storage.set("timers", [t.to_dict() for t in self.timers])

    # ------------------------------------------------------------------- CRUD
    def get(self, timer_id: str) -> TimerItem | None:
        return next((t for t in self.timers if t.id == timer_id), None)

    def next_default_name(self) -> str:
        existing = {t.name for t in self.timers}
        n = 1
        while f"Timer ({n})" in existing:
            n += 1
        return f"Timer ({n})"

    def add_timer(self, name: str, total_seconds: int, *, timer_id: str | None = None) -> TimerItem:
        total_seconds = int(total_seconds)
        if total_seconds < 1:
            raise ValueError("A timer must be at least 1 second long")
        if total_seconds > MAX_TIMER_SECONDS:
            raise ValueError("Timers can be at most 99:59:59 long")
        clean = " ".join(str(name).split())[:60] or self.next_default_name()
        item = TimerItem(
            id=timer_id or uuid.uuid4().hex[:10],
            name=clean,
            total_ms=total_seconds * 1000,
            remaining_ms=total_seconds * 1000,
        )
        self.timers.append(item)
        self._save()
        return item

    def update_timer(self, timer_id: str, name: str, total_seconds: int) -> TimerItem:
        item = self.get(timer_id)
        if item is None:
            raise KeyError(f"Timer not found: {timer_id}")
        total_seconds = int(total_seconds)
        if total_seconds < 1:
            raise ValueError("A timer must be at least 1 second long")
        if total_seconds > MAX_TIMER_SECONDS:
            raise ValueError("Timers can be at most 99:59:59 long")
        clean = " ".join(str(name).split())[:60] or item.name
        item.name = clean
        item.total_ms = total_seconds * 1000
        item.remaining_ms = item.total_ms
        item.state = IDLE
        item.end_monotonic = None
        self._save()
        return item

    def delete_timer(self, timer_id: str) -> bool:
        item = self.get(timer_id)
        if item is None:
            return False
        self.timers.remove(item)
        self._save()
        return True

    # --------------------------------------------------------------- controls
    def start(self, timer_id: str) -> TimerItem:
        item = self._require(timer_id)
        if item.state == RUNNING:
            return item
        if item.state == FINISHED or item.remaining_ms <= 0:
            item.remaining_ms = item.total_ms
        item.state = RUNNING
        item.end_monotonic = self._clock() + item.remaining_ms / 1000.0
        return item

    def pause(self, timer_id: str) -> TimerItem:
        item = self._require(timer_id)
        if item.state == RUNNING:
            now = self._clock()
            remaining = 0 if item.end_monotonic is None else int(round((item.end_monotonic - now) * 1000))
            item.remaining_ms = max(0, remaining)
            item.end_monotonic = None
            if item.remaining_ms == 0:
                item.state = FINISHED
            else:
                item.state = PAUSED
        return item

    def toggle(self, timer_id: str) -> TimerItem:
        item = self._require(timer_id)
        if item.state == RUNNING:
            return self.pause(timer_id)
        return self.start(timer_id)

    def reset(self, timer_id: str) -> TimerItem:
        item = self._require(timer_id)
        item.remaining_ms = item.total_ms
        item.state = IDLE
        item.end_monotonic = None
        return item

    def dismiss(self, timer_id: str) -> TimerItem:
        """Acknowledge a finished timer; it returns to its full duration."""
        item = self._require(timer_id)
        if item.state == FINISHED:
            return self.reset(timer_id)
        return item

    def restart(self, timer_id: str) -> TimerItem:
        item = self.reset(timer_id)
        return self.start(item.id)

    def _require(self, timer_id: str) -> TimerItem:
        item = self.get(timer_id)
        if item is None:
            raise KeyError(f"Timer not found: {timer_id}")
        return item

    # ------------------------------------------------------------------ ticking
    def refresh(self, timer_id: str, now: float | None = None) -> TimerItem:
        """Update remaining time for a running timer; state becomes FINISHED at zero."""
        item = self._require(timer_id)
        if item.state == RUNNING and item.end_monotonic is not None:
            now = self._clock() if now is None else now
            remaining = int(round((item.end_monotonic - now) * 1000))
            item.remaining_ms = max(0, min(item.total_ms, remaining))
            if item.remaining_ms <= 0:
                item.remaining_ms = 0
                item.state = FINISHED
                item.end_monotonic = None
        return item

    def snapshot(self, timer_id: str) -> tuple[int, str, float]:
        """Return (display_seconds, state, progress) using live time."""
        item = self.refresh(timer_id)
        return display_seconds(item.remaining_ms), item.state, item.progress()

    def tick(self, now: float | None = None) -> list[TimerItem]:
        """Refresh every running timer and return the ones that just finished."""
        now = self._clock() if now is None else now
        finished: list[TimerItem] = []
        for item in self.timers:
            if item.state == RUNNING:
                was_running = True
                self.refresh(item.id, now)
                if was_running and item.state == FINISHED:
                    finished.append(item)
        return finished

    def finished_timers(self) -> list[TimerItem]:
        return [t for t in self.timers if t.state == FINISHED]
