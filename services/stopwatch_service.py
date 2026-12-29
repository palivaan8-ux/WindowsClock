"""High-precision stopwatch with lap recording (no Qt imports)."""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Lap:
    number: int
    lap_time: float  # seconds since the previous lap
    total: float     # seconds since the stopwatch started (excluding pauses)


def format_elapsed(seconds: float) -> str:
    """Format as HH:MM:SS.cc (centiseconds are truncated, never rounded up)."""
    if seconds < 0:
        seconds = 0.0
    centis = int(seconds * 100 + 1e-7)
    cs = centis % 100
    total_seconds = centis // 100
    s = total_seconds % 60
    total_minutes = total_seconds // 60
    m = total_minutes % 60
    h = total_minutes // 60
    return f"{h:02d}:{m:02d}:{s:02d}.{cs:02d}"


class StopwatchService:
    def __init__(self, clock: Callable[[], float] = time.perf_counter) -> None:
        self._clock = clock
        self._accumulated = 0.0
        self._started_at: float | None = None
        self.laps: list[Lap] = []

    @property
    def running(self) -> bool:
        return self._started_at is not None

    def elapsed(self) -> float:
        if self._started_at is not None:
            return self._accumulated + max(0.0, self._clock() - self._started_at)
        return self._accumulated

    def start(self) -> None:
        if self._started_at is None:
            self._started_at = self._clock()

    def stop(self) -> None:
        if self._started_at is not None:
            self._accumulated += max(0.0, self._clock() - self._started_at)
            self._started_at = None
            if self._accumulated < 0:
                self._accumulated = 0.0

    def toggle(self) -> bool:
        """Toggle running state; returns True when now running."""
        if self.running:
            self.stop()
            return False
        self.start()
        return True

    def reset(self) -> None:
        self._accumulated = 0.0
        self._started_at = None
        self.laps.clear()

    def lap(self) -> Lap | None:
        """Record a lap while running. Returns the new lap or None when not running."""
        if not self.running:
            return None
        total = self.elapsed()
        previous = self.laps[-1].total if self.laps else 0.0
        lap = Lap(number=len(self.laps) + 1, lap_time=max(0.0, total - previous), total=total)
        self.laps.append(lap)
        return lap

    def best_worst_numbers(self) -> tuple[int | None, int | None]:
        """(fastest, slowest) lap numbers. Only meaningful once at least two laps exist."""
        if len(self.laps) < 2:
            return None, None
        fastest = min(self.laps, key=lambda l: l.lap_time)
        slowest = max(self.laps, key=lambda l: l.lap_time)
        if fastest.lap_time == slowest.lap_time:
            return fastest.number, None
        return fastest.number, slowest.number
