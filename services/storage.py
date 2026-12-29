"""Small JSON state store with atomic writes and corruption recovery.

State lives outside the project folder, per user:
    %LOCALAPPDATA%\\WindowsClock\\state.json   (Windows)
    ~/.windowsclock/state.json                (other platforms)
Set WINDOWSCLOCK_DATA_DIR to relocate it (used by the test-suite).
"""
from __future__ import annotations

import copy
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

STATE_VERSION = 1


def default_state_path() -> Path:
    override = os.environ.get("WINDOWSCLOCK_DATA_DIR")
    if override:
        return Path(override) / "state.json"
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "WindowsClock" / "state.json"
    return Path.home() / ".windowsclock" / "state.json"


class Storage:
    """Tiny key/value store persisted as pretty-printed JSON."""

    def __init__(self, path: str | os.PathLike[str] | None = None) -> None:
        self.path = Path(path) if path is not None else default_state_path()
        self.recovered_from_corruption = False
        self.last_error: str | None = None
        self._data: dict[str, Any] = {}
        self.load()

    # ------------------------------------------------------------------ io
    def load(self) -> None:
        self._data = {}
        if not self.path.exists():
            return
        try:
            raw = self.path.read_text(encoding="utf-8")
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise ValueError("state root is not an object")
            self._data = data
        except (OSError, ValueError, UnicodeDecodeError) as exc:
            self.last_error = str(exc)
            self.recovered_from_corruption = True
            try:
                backup = self.path.with_name(f"{self.path.name}.corrupt-{int(time.time())}")
                self.path.replace(backup)
            except OSError:
                pass
            self._data = {}

    def save(self) -> bool:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(self.path.name + ".tmp")
            tmp.write_text(json.dumps(self._data, indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.path)
            self.last_error = None
            return True
        except OSError as exc:  # disk full, permissions, ...
            self.last_error = str(exc)
            return False

    # ------------------------------------------------------------- accessors
    def get(self, key: str, default: Any = None) -> Any:
        value = self._data.get(key, default)
        return copy.deepcopy(value)

    def set(self, key: str, value: Any) -> bool:
        self._data[key] = copy.deepcopy(value)
        self._data.setdefault("version", STATE_VERSION)
        return self.save()

    def delete(self, key: str) -> bool:
        self._data.pop(key, None)
        return self.save()

    def as_dict(self) -> dict[str, Any]:
        return copy.deepcopy(self._data)
