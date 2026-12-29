"""Audio playback for alarms, timers, focus chimes and ambient loops.

The preferred backend is Qt Multimedia's ``QSoundEffect`` which mixes several
independent channels (alert loop, one-shot chime, ambient loop).  When Qt
Multimedia is unavailable the service falls back to the Windows ``winsound``
API.  A ``dummy`` backend is used by the automated tests.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Callable

from .paths import SOUNDS_DIR

ALERT = "alert"
CHIME = "chime"
AMBIENT = "ambient"

AMBIENT_FILES: dict[str, str] = {
    "Soft rain": "ambient_soft_rain.wav",
    "Brown noise": "ambient_brown.wav",
}


def sound_path(filename: str) -> Path:
    """Resolve a bundled sound name; absolute paths are accepted for tests."""
    candidate = Path(filename)
    if candidate.is_absolute():
        return candidate
    if not candidate.suffix:
        candidate = candidate.with_suffix(".wav")
    return SOUNDS_DIR / candidate.name


class _DummyBackend:
    name = "dummy"

    def __init__(self) -> None:
        self.channels: dict[str, dict] = {}

    def play(self, channel: str, path: Path, loop: bool, volume: float) -> None:
        self.channels[channel] = {"path": path, "loop": loop, "volume": volume, "state": "playing"}

    def stop(self, channel: str) -> None:
        if channel in self.channels:
            self.channels[channel]["state"] = "stopped"

    def state(self, channel: str) -> str:
        return self.channels.get(channel, {}).get("state", "stopped")

    def stop_all(self) -> None:
        for channel in list(self.channels):
            self.channels[channel]["state"] = "stopped"


class _QtBackend:
    name = "qt"

    def __init__(self) -> None:
        from PySide6.QtCore import QUrl
        from PySide6.QtMultimedia import QSoundEffect

        self._QUrl = QUrl
        self._effects: dict[str, object] = {}
        for channel in (ALERT, CHIME, AMBIENT):
            effect = QSoundEffect()
            self._effects[channel] = effect
            effect.statusChanged.connect(lambda ch=channel: self._status_changed(ch))

    def _status_changed(self, channel: str) -> None:
        # Nothing to do: Qt starts queued play() requests as soon as the
        # source reaches Ready, and exposes failures through state().
        pass

    def play(self, channel: str, path: Path, loop: bool, volume: float) -> None:
        from PySide6.QtMultimedia import QSoundEffect

        effect = self._effects[channel]
        effect.stop()
        effect.setSource(self._QUrl.fromLocalFile(str(path)))
        # PySide6 6.12 exposes QSoundEffect.Infinite as an enum member while
        # setLoopCount() only accepts a plain int.  -2 is Qt's documented
        # "loop forever" count; fall back to it if the enum has no value.
        infinite = getattr(QSoundEffect, "Infinite", None)
        loop_value = getattr(infinite, "value", infinite)
        if not isinstance(loop_value, int):
            loop_value = -2
        effect.setLoopCount(loop_value if loop else 1)
        effect.setVolume(float(volume))
        effect.play()

    def stop(self, channel: str) -> None:
        effect = self._effects.get(channel)
        if effect is not None:
            effect.stop()

    def state(self, channel: str) -> str:
        from PySide6.QtMultimedia import QSoundEffect

        effect = self._effects.get(channel)
        if effect is None:
            return "stopped"
        status = effect.status()
        if status == QSoundEffect.Status.Ready:
            return "playing" if effect.isPlaying() else "ready"
        if status == QSoundEffect.Status.Loading:
            return "loading"
        if status == QSoundEffect.Status.Error:
            return "error"
        return "stopped"

    def error(self, channel: str) -> str:
        # Qt 6's QSoundEffect has no error() accessor; it only reports the
        # Error status.  Mention the source so a failed load is diagnosable.
        from PySide6.QtMultimedia import QSoundEffect

        effect = self._effects.get(channel)
        if effect is None or effect.status() != QSoundEffect.Status.Error:
            return ""
        name = Path(effect.source().toLocalFile()).name or "audio source"
        return f"could not load {name}"

    def stop_all(self) -> None:
        for effect in self._effects.values():
            effect.stop()


class _WinsoundBackend:
    name = "winsound"

    def __init__(self) -> None:
        import winsound  # type: ignore[import-not-found]

        self._winsound = winsound
        self._active: dict[str, dict] = {}

    def play(self, channel: str, path: Path, loop: bool, volume: float) -> None:
        w = self._winsound
        flags = w.SND_FILENAME | w.SND_ASYNC | w.SND_NODEFAULT
        if loop:
            flags |= w.SND_LOOP
        w.PlaySound(str(path), flags)
        self._active[channel] = {"path": path, "loop": loop}

    def stop(self, channel: str) -> None:
        if channel in self._active:
            self._active.pop(channel, None)
            try:
                self._winsound.PlaySound(None, self._winsound.SND_PURGE)
            except RuntimeError:
                pass

    def state(self, channel: str) -> str:
        return "playing" if channel in self._active else "stopped"

    def stop_all(self) -> None:
        self._active.clear()
        try:
            self._winsound.PlaySound(None, self._winsound.SND_PURGE)
        except RuntimeError:
            pass


class SoundService:
    """Small facade around the audio backend with observable state."""

    def __init__(self, backend: str | None = None) -> None:
        self.backend_name = "dummy"
        self.backend_error: str | None = None
        self.backend = self._make_backend(backend)
        self.backend_name = self.backend.name
        self.current_alert: str | None = None
        self.alert_loop: bool = False
        self.current_ambient: str | None = None
        self.chime_history: list[str] = []
        self.alert_history: list[tuple[str, bool]] = []
        self.ambient_history: list[str | None] = []

    def _make_backend(self, requested: str | None):
        choice = (requested or os.environ.get("WINDOWSCLOCK_SOUND_BACKEND") or "auto").strip().lower()
        if choice == "dummy":
            return _DummyBackend()
        if choice == "winsound":
            try:
                return _WinsoundBackend()
            except Exception as exc:  # pragma: no cover - only non-Windows
                self.backend_error = str(exc)
                return _DummyBackend()
        if choice in ("auto", "qt"):
            from PySide6.QtCore import QCoreApplication

            if QCoreApplication.instance() is not None:
                try:
                    return _QtBackend()
                except Exception as exc:
                    self.backend_error = str(exc)
            if choice == "qt":
                return _DummyBackend()
        if sys.platform == "win32":
            try:
                return _WinsoundBackend()
            except Exception as exc:
                self.backend_error = str(exc)
        return _DummyBackend()

    # ----------------------------------------------------------------- alerts
    def play_alert(self, filename: str, loop: bool = True) -> None:
        path = sound_path(filename)
        self.current_alert = path.name
        self.alert_loop = loop
        self.alert_history.append((path.name, loop))
        self.backend.play(ALERT, path, loop, 0.9)

    def stop_alert(self) -> None:
        self.current_alert = None
        self.alert_loop = False
        self.backend.stop(ALERT)

    # ----------------------------------------------------------------- chimes
    def play_chime(self, filename: str) -> None:
        path = sound_path(filename)
        self.chime_history.append(path.name)
        self.backend.play(CHIME, path, False, 0.85)

    preview = play_chime

    def stop_chime(self) -> None:
        self.backend.stop(CHIME)

    # ---------------------------------------------------------------- ambient
    def set_ambient(self, filename: str | None) -> None:
        path = sound_path(filename) if filename else None
        name = path.name if path else None
        if name == self.current_ambient:
            return
        self.current_ambient = name
        self.ambient_history.append(name)
        if path is None:
            self.backend.stop(AMBIENT)
        else:
            self.backend.play(AMBIENT, path, True, 0.42)

    def stop_ambient(self) -> None:
        self.set_ambient(None)

    def stop_all(self) -> None:
        self.stop_alert()
        self.stop_ambient()
        self.backend.stop(CHIME)
        self.backend.stop_all()

    # ---------------------------------------------------------------- status
    def channel_state(self, channel: str) -> str:
        return self.backend.state(channel)

    def debug_status(self) -> dict[str, str]:
        data = {c: self.channel_state(c) for c in (ALERT, CHIME, AMBIENT)}
        if isinstance(self.backend, _QtBackend):
            for c in data:
                if data[c] == "error":
                    data[c] = f"error: {self.backend.error(c)}"
        data["backend"] = self.backend_name
        return data
