"""Alarm model, scheduling logic and JSON persistence (no Qt imports)."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Callable

from .storage import Storage

WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
# Short labels in the order the Windows Clock UI displays them (Sunday first).
SHORT_DAYS_ORDERED: list[tuple[int, str]] = [(6, "Su"), (0, "M"), (1, "Tu"), (2, "We"), (3, "Th"), (4, "Fr"), (5, "Sa")]
SHORT_DAY_BY_WEEKDAY = {wd: label for wd, label in SHORT_DAYS_ORDERED}

ALARM_SOUNDS: dict[str, str] = {
    "Chimes": "alarm_chimes.wav",
    "Sunrise": "alarm_sunrise.wav",
    "Classic": "alarm_classic.wav",
}
SNOOZE_OPTIONS = [5, 10, 15, 20, 30, 60]
DEFAULT_LABEL = "Alarm"


def _local_now() -> datetime:
    return datetime.now().astimezone()


def snooze_text(minutes: int) -> str:
    return f"{minutes} minute" + ("" if minutes == 1 else "s")


@dataclass
class Alarm:
    id: str
    hour: int
    minute: int
    label: str = DEFAULT_LABEL
    enabled: bool = True
    repeat: bool = False
    repeat_days: list[int] = field(default_factory=list)
    sound: str = "Chimes"
    snooze_minutes: int = 10
    snooze_until: float | None = None  # epoch seconds while snoozed
    next_fire: datetime | None = field(default=None, repr=False, compare=False)

    def display_time(self) -> str:
        hour12 = self.hour % 12 or 12
        return f"{hour12}:{self.minute:02d}"

    def period(self) -> str:
        return "AM" if self.hour < 12 else "PM"

    def active_days(self) -> list[int]:
        """Weekdays (Mon=0) the alarm rings on; an empty repeat set means every day."""
        if not self.repeat:
            return []
        return sorted(set(self.repeat_days)) if self.repeat_days else [0, 1, 2, 3, 4, 5, 6]

    def repeat_text(self) -> str:
        if not self.repeat:
            return "Once"
        days = self.active_days()
        if len(days) == 7:
            return "Every day"
        if days == [0, 1, 2, 3, 4]:
            return "Weekdays"
        if days == [5, 6]:
            return "Weekends"
        ordered = [SHORT_DAY_BY_WEEKDAY[d] for d in days]
        return ", ".join(ordered)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "hour": self.hour,
            "minute": self.minute,
            "label": self.label,
            "enabled": self.enabled,
            "repeat": self.repeat,
            "repeat_days": sorted(set(self.repeat_days)),
            "sound": self.sound,
            "snooze_minutes": self.snooze_minutes,
            "snooze_until": self.snooze_until,
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "Alarm":
        hour = int(raw["hour"])
        minute = int(raw["minute"])
        if not 0 <= hour <= 23 or not 0 <= minute <= 59:
            raise ValueError("alarm time out of range")
        return cls(
            id=str(raw.get("id") or uuid.uuid4().hex[:10]),
            hour=hour,
            minute=minute,
            label=str(raw.get("label") or DEFAULT_LABEL),
            enabled=bool(raw.get("enabled", True)),
            repeat=bool(raw.get("repeat", False)),
            repeat_days=[int(d) for d in raw.get("repeat_days", []) if 0 <= int(d) <= 6],
            sound=str(raw.get("sound", "Chimes")) if raw.get("sound", "Chimes") in ALARM_SOUNDS else "Chimes",
            snooze_minutes=int(raw.get("snooze_minutes", 10)),
            snooze_until=float(raw["snooze_until"]) if raw.get("snooze_until") is not None else None,
        )


class AlarmService:
    """Owns alarms and decides when they ring.

    * One-time alarms (repeat off) ring at the next occurrence and switch off.
    * Repeating alarms ring on the selected weekdays and reschedule themselves.
    * Snoozed alarms ring again after the chosen number of minutes.
    """

    def __init__(self, storage: Storage | None = None, now_fn: Callable[[], datetime] = _local_now) -> None:
        self.storage = storage
        self._now = now_fn
        self.alarms: list[Alarm] = []
        self.ringing: list[str] = []
        self._load()

    # ------------------------------------------------------------- persistence
    def _load(self) -> None:
        raw = self.storage.get("alarms") if self.storage else None
        loaded: list[Alarm] = []
        if isinstance(raw, list):
            for item in raw:
                try:
                    alarm = Alarm.from_dict(item)
                except (KeyError, TypeError, ValueError):
                    continue  # skip malformed entry, keep the rest
                now = self._now()
                try:
                    if not alarm.enabled:
                        alarm.next_fire = None
                        alarm.snooze_until = None
                    elif alarm.snooze_until and alarm.snooze_until > now.timestamp():
                        alarm.next_fire = datetime.fromtimestamp(alarm.snooze_until, tz=now.tzinfo)
                    else:
                        if alarm.snooze_until is not None and alarm.snooze_until <= now.timestamp():
                            # A snooze expired while the app was closed: fall back to the regular schedule.
                            alarm.snooze_until = None
                        alarm.next_fire = self.next_trigger(alarm, now)
                except (ValueError, OverflowError, OSError):
                    continue
                loaded.append(alarm)
        self.alarms = loaded
        self._sort()

    def _save(self) -> None:
        if self.storage:
            self.storage.set("alarms", [a.to_dict() for a in self.alarms])

    def _sort(self) -> None:
        self.alarms.sort(key=lambda a: (a.hour, a.minute, a.label.casefold(), a.id))

    # -------------------------------------------------------------- validation
    @staticmethod
    def _clean_fields(hour: int, minute: int, label: str, repeat: bool, repeat_days: list[int], sound: str, snooze_minutes: int) -> dict[str, Any]:
        hour, minute = int(hour), int(minute)
        if not 0 <= hour <= 23:
            raise ValueError("Hour must be between 0 and 23")
        if not 0 <= minute <= 59:
            raise ValueError("Minute must be between 0 and 59")
        if sound not in ALARM_SOUNDS:
            raise ValueError(f"Unknown alarm sound: {sound}")
        snooze_minutes = int(snooze_minutes)
        if not 1 <= snooze_minutes <= 120:
            raise ValueError("Snooze must be between 1 and 120 minutes")
        label = " ".join(str(label).split())[:60] or DEFAULT_LABEL
        days = sorted({int(d) for d in repeat_days if 0 <= int(d) <= 6})
        return dict(hour=hour, minute=minute, label=label, repeat=bool(repeat), repeat_days=days if repeat else [], sound=sound, snooze_minutes=snooze_minutes)

    # --------------------------------------------------------------- scheduling
    def next_trigger(self, alarm: Alarm, after: datetime) -> datetime | None:
        """First ringing time strictly after ``after`` (local aware datetime)."""
        if not alarm.enabled:
            return None
        if alarm.snooze_until is not None:
            snooze_dt = datetime.fromtimestamp(alarm.snooze_until, tz=after.tzinfo)
            if snooze_dt > after:
                return snooze_dt
        active_days = set(alarm.active_days()) if alarm.repeat else set(range(7))
        start_date = after.date()
        # Search 8 days to cover a matching weekday in the next week.
        for offset in range(0, 9):
            day = start_date + timedelta(days=offset)
            if day.weekday() not in active_days:
                continue
            candidate = datetime(day.year, day.month, day.day, alarm.hour, alarm.minute, tzinfo=after.tzinfo)
            if candidate > after:
                return candidate
        return None

    # ------------------------------------------------------------------- CRUD
    def add_alarm(
        self,
        hour: int,
        minute: int,
        label: str = DEFAULT_LABEL,
        *,
        enabled: bool = True,
        repeat: bool = False,
        repeat_days: list[int] | None = None,
        sound: str = "Chimes",
        snooze_minutes: int = 10,
    ) -> Alarm:
        fields = self._clean_fields(hour, minute, label, repeat, repeat_days or [], sound, snooze_minutes)
        alarm = Alarm(id=uuid.uuid4().hex[:10], enabled=bool(enabled), **fields)
        now = self._now()
        alarm.next_fire = self.next_trigger(alarm, now) if alarm.enabled else None
        self.alarms.append(alarm)
        self._sort()
        self._save()
        return alarm

    def get(self, alarm_id: str) -> Alarm | None:
        return next((a for a in self.alarms if a.id == alarm_id), None)

    def update_alarm(self, alarm_id: str, **changes: Any) -> Alarm:
        alarm = self.get(alarm_id)
        if alarm is None:
            raise KeyError(f"Alarm not found: {alarm_id}")
        current = dict(
            hour=alarm.hour,
            minute=alarm.minute,
            label=alarm.label,
            repeat=alarm.repeat,
            repeat_days=list(alarm.repeat_days),
            sound=alarm.sound,
            snooze_minutes=alarm.snooze_minutes,
        )
        allowed = {"hour", "minute", "label", "repeat", "repeat_days", "sound", "snooze_minutes", "enabled"}
        unknown = set(changes) - allowed
        if unknown:
            raise ValueError(f"Unknown alarm fields: {', '.join(sorted(unknown))}")
        for key in current:
            if key in changes:
                current[key] = changes[key]
        fields = self._clean_fields(**current)
        for key, value in fields.items():
            setattr(alarm, key, value)
        if "enabled" in changes:
            alarm.enabled = bool(changes["enabled"])
        alarm.snooze_until = None
        if alarm_id in self.ringing:
            self.ringing.remove(alarm_id)
        alarm.next_fire = self.next_trigger(alarm, self._now()) if alarm.enabled else None
        self._sort()
        self._save()
        return alarm

    def delete_alarm(self, alarm_id: str) -> bool:
        alarm = self.get(alarm_id)
        if alarm is None:
            return False
        self.alarms.remove(alarm)
        if alarm_id in self.ringing:
            self.ringing.remove(alarm_id)
        self._save()
        return True

    def set_enabled(self, alarm_id: str, enabled: bool) -> Alarm:
        alarm = self.get(alarm_id)
        if alarm is None:
            raise KeyError(f"Alarm not found: {alarm_id}")
        alarm.enabled = bool(enabled)
        alarm.snooze_until = None
        if alarm_id in self.ringing:
            self.ringing.remove(alarm_id)
        alarm.next_fire = self.next_trigger(alarm, self._now()) if alarm.enabled else None
        self._save()
        return alarm

    # ------------------------------------------------------------------ ringing
    def tick(self, now: datetime | None = None) -> list[Alarm]:
        """Return alarms that start ringing at/before ``now``. Safe to call repeatedly."""
        now = now or self._now()
        if now.tzinfo is None:
            now = now.astimezone()
        due: list[Alarm] = []
        changed = False
        for alarm in list(self.alarms):
            if not alarm.enabled or alarm.next_fire is None or alarm.next_fire > now:
                continue
            if alarm.id in self.ringing:
                continue
            due.append(alarm)
            self.ringing.append(alarm.id)
            changed = True
            was_snooze = alarm.snooze_until is not None
            alarm.snooze_until = None
            if alarm.repeat:
                # Repeating alarms stay enabled and are rescheduled immediately.
                alarm.next_fire = self.next_trigger(alarm, now)
            else:
                # One-time alarms (including a snoozed one) switch off once they ring.
                alarm.enabled = False
                alarm.next_fire = None
            _ = was_snooze
        if changed:
            self._save()
        return due

    def dismiss(self, alarm_id: str) -> bool:
        if alarm_id in self.ringing:
            self.ringing.remove(alarm_id)
            return True
        return False

    def snooze(self, alarm_id: str, minutes: int | None = None, now: datetime | None = None) -> Alarm:
        alarm = self.get(alarm_id)
        if alarm is None:
            raise KeyError(f"Alarm not found: {alarm_id}")
        now = now or self._now()
        minutes = int(alarm.snooze_minutes if minutes is None else minutes)
        if not 1 <= minutes <= 120:
            raise ValueError("Snooze must be between 1 and 120 minutes")
        if alarm_id in self.ringing:
            self.ringing.remove(alarm_id)
        alarm.snooze_until = now.timestamp() + minutes * 60
        alarm.enabled = True
        alarm.next_fire = datetime.fromtimestamp(alarm.snooze_until, tz=now.tzinfo)
        self._save()
        return alarm

    def is_ringing(self, alarm_id: str) -> bool:
        return alarm_id in self.ringing

    # ---------------------------------------------------------------- status text
    def time_until_text(self, alarm: Alarm, now: datetime | None = None) -> str:
        if not alarm.enabled:
            return "Off"
        now = now or self._now()
        fire = alarm.next_fire
        if fire is None or fire <= now:
            fire = self.next_trigger(alarm, now)
        if fire is None:
            return "Off"
        total_minutes = max(0, int((fire - now).total_seconds() // 60))
        if total_minutes < 1:
            rel = "in less than a minute"
        else:
            days, rem = divmod(total_minutes, 24 * 60)
            hours, minutes = divmod(rem, 60)
            pieces: list[str] = []
            if days:
                pieces.append(f"{days} day" + ("" if days == 1 else "s"))
                if hours:
                    pieces.append(f"{hours} hour" + ("" if hours == 1 else "s"))
            elif hours:
                pieces.append(f"{hours} hour" + ("" if hours == 1 else "s"))
                if minutes:
                    pieces.append(f"{minutes} minute" + ("" if minutes == 1 else "s"))
            else:
                pieces.append(f"{minutes} minute" + ("" if minutes == 1 else "s"))
            rel = "in " + ", ".join(pieces)
        if alarm.snooze_until is not None:
            return "Snoozed · " + rel
        return rel

    def summary(self, alarm: Alarm, now: datetime | None = None) -> str:
        """Accessible one-line description, e.g. 'Edit alarm Good morning, 7:00 AM, Every day, in 14 hours'."""
        return f"Edit alarm {alarm.label}, {alarm.display_time()} {alarm.period()}, {alarm.repeat_text()}, {self.time_until_text(alarm, now)}"
