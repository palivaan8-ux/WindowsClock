"""Filesystem locations used by the application."""
from __future__ import annotations

from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = APP_ROOT / "assets"
ICONS_DIR = ASSETS_DIR / "icons"
SOUNDS_DIR = ASSETS_DIR / "sounds"
MAPS_DIR = ASSETS_DIR / "maps"

APP_NAME = "Clock"
APP_VERSION = "1.0.0"


def asset(*parts: str) -> Path:
    """Return an absolute path inside the bundled assets folder."""
    return ASSETS_DIR.joinpath(*parts)
