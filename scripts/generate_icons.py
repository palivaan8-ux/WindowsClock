"""Generate the Fluent-style SVG icon set used by the Clock application.

Run from the project root:  python scripts/generate_icons.py
The icons are original vector drawings; ``{color}`` is replaced at runtime
by the icon loader so every icon can be tinted for dark/light themes.
"""
from __future__ import annotations

import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "icons"
OUT.mkdir(parents=True, exist_ok=True)

HEAD = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24" '
    'fill="none" stroke="{color}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">'
)


def gear_path() -> str:
    """Eight-tooth cog drawn as a closed path."""
    pts = []
    teeth = 8
    for i in range(teeth):
        a = 2 * math.pi * i / teeth
        half = 2 * math.pi / teeth / 2
        for da, r in ((-half * 0.62, 7.3), (-half * 0.42, 9.4), (half * 0.42, 9.4), (half * 0.62, 7.3)):
            ang = a + da
            pts.append((12 + r * math.cos(ang), 12 + r * math.sin(ang)))
    d = "M" + " L".join(f"{x:.2f} {y:.2f}" for x, y in pts) + " Z"
    return d


def sun_rays() -> str:
    parts = []
    for i in range(8):
        a = 2 * math.pi * i / 8
        r1, r2 = 6.6, 9.2
        parts.append(
            f'M{12 + r1 * math.cos(a):.2f} {12 + r1 * math.sin(a):.2f} '
            f'L{12 + r2 * math.cos(a):.2f} {12 + r2 * math.sin(a):.2f}'
        )
    return " ".join(parts)


ICONS: dict[str, str] = {
    "focus": '<circle cx="11" cy="12" r="8.2"/><circle cx="11" cy="12" r="4.3"/><circle cx="11" cy="12" r="1.1" fill="{color}" stroke="none"/><circle cx="20.1" cy="12" r="1.3" fill="{color}" stroke="none"/>',
    "timer": '<path d="M6.5 3h11M6.5 21h11"/><path d="M7.5 3c0 4 2.8 5.6 4.5 7 1.7-1.4 4.5-3 4.5-7"/><path d="M7.5 21c0-4 2.8-5.6 4.5-7 1.7 1.4 4.5 3 4.5 7"/>',
    "alarm": '<path d="M18 8.5a6 6 0 0 0-12 0c0 6.5-2.8 7.5-2.8 7.5h17.6S18 15 18 8.5z"/><path d="M10.2 19.6a2 2 0 0 0 3.6 0"/><path d="M12 2.3v1.4"/>',
    "stopwatch": '<circle cx="12" cy="13.4" r="7.6"/><path d="M9.6 2.6h4.8M12 2.6v3.2M18.4 6l1.5-1.5M12 13.4V9.2"/><circle cx="12" cy="13.4" r="1" fill="{color}" stroke="none"/>',
    "world": '<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3.2 9h17.6M3.2 15h17.6"/>',
    "settings": f'<path d="{gear_path()}"/><circle cx="12" cy="12" r="3.1"/>',
    "user": '<circle cx="12" cy="8.4" r="3.6"/><path d="M5 20.2c0-3.7 3.1-5.6 7-5.6s7 1.9 7 5.6"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "minus": '<path d="M5 12h14"/>',
    "pencil": '<path d="M4 20l1-4.2L16.2 4.6a2 2 0 0 1 2.8 0l.4.4a2 2 0 0 1 0 2.8L8.2 19 4 20z"/><path d="M14.8 6l3.2 3.2"/>',
    "save": '<path d="M5 3.5h11l3.8 3.8V19a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 3.8 19V5A1.5 1.5 0 0 1 5.3 3.5z"/><path d="M8 3.5v5.2h7V3.5"/><rect x="7.2" y="13.2" width="9.6" height="7" rx=".6"/>',
    "close": '<path d="M6 6l12 12M18 6L6 18"/>',
    "check": '<path d="M5 12.6l4.4 4.4L19 7.4"/>',
    "chevron_up": '<path d="M6 15l6-6 6 6"/>',
    "chevron_down": '<path d="M6 9l6 6 6-6"/>',
    "chevron_right": '<path d="M9 6l6 6-6 6"/>',
    "expand": '<path d="M14 4h6v6M20 4l-7 7M10 20H4v-6M4 20l7-7"/>',
    "restore": '<path d="M4 10V4h6M4 4l7 7M20 14v6h-6M20 20l-7-7"/>',
    "play": '<path d="M8.2 5.1v13.8a.5.5 0 0 0 .76.43l11.1-6.9a.5.5 0 0 0 0-.86L8.96 4.67a.5.5 0 0 0-.76.43z" fill="{color}" stroke="none"/>',
    "pause": '<rect x="6.8" y="5" width="3.8" height="14" rx="1.3" fill="{color}" stroke="none"/><rect x="13.4" y="5" width="3.8" height="14" rx="1.3" fill="{color}" stroke="none"/>',
    "reset": '<path d="M3.2 12a8.8 8.8 0 1 0 2.9-6.5"/><path d="M3 3.6v5.2h5.2"/>',
    "flag": '<path d="M5.2 3.4v17.4" stroke-width="1.9"/><path d="M5.2 4.6h11.6l-2.5 3.8 2.5 3.8H5.2z" fill="{color}"/>',
    "trash": '<path d="M4 7h16M9.5 7V4.8h5V7M6.5 7l.9 12.4h9.2L17.5 7M10 11v5M14 11v5"/>',
    "search": '<circle cx="10.8" cy="10.8" r="6.6"/><path d="M15.7 15.7l4.6 4.6"/>',
    "sun": f'<circle cx="12" cy="12" r="4"/><path d="{sun_rays()}"/>',
    "moon": '<path d="M20.4 14.7A8.7 8.7 0 0 1 9.3 3.6 8.7 8.7 0 1 0 20.4 14.7z"/>',
    "music": '<path d="M9 18V5l10-2v13"/><circle cx="6.4" cy="18" r="2.6"/><circle cx="16.4" cy="16" r="2.6"/>',
    "snooze": '<circle cx="12" cy="13.2" r="7.2"/><path d="M12 9v4.2l2.8 1.7M5.2 3.4L2.8 5.8M18.8 3.4l2.4 2.4M8 2.6h8"/>',
    "skip": '<path d="M5.5 5.3v13.4a.5.5 0 0 0 .76.43l10.2-6.7a.5.5 0 0 0 0-.86L6.26 4.87a.5.5 0 0 0-.76.43z" fill="{color}" stroke="none"/><path d="M19 5v14" stroke-width="2"/>',
    "stop": '<rect x="6.2" y="6.2" width="11.6" height="11.6" rx="2.2" fill="{color}" stroke="none"/>',
    "clock": '<circle cx="12" cy="12" r="8.8"/><path d="M12 7.2V12l3.3 2"/>',
    "location": '<path d="M12 21.2s6.8-6.1 6.8-11.3a6.8 6.8 0 1 0-13.6 0c0 5.2 6.8 11.3 6.8 11.3z"/><circle cx="12" cy="9.6" r="2.5"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.2"/><circle cx="12" cy="7.7" r="1" fill="{color}" stroke="none"/>',
    "compare": '<circle cx="8.2" cy="12" r="5.6"/><path d="M8.2 9.2V12l1.9 1.2"/><path d="M13.8 6.9a5.6 5.6 0 1 1 0 10.2"/><path d="M13.8 9.4V12l1.7 1.1"/>',
}

APP_ICON = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24">
<rect x="1.8" y="1.8" width="20.4" height="20.4" rx="6" fill="#bfc4c1"/>
<rect x="3.1" y="3.1" width="17.8" height="17.8" rx="4.8" fill="#8f9592"/>
<circle cx="12" cy="12" r="7.7" fill="#fbfbf9"/>
<path d="M12 12L8.6 9.3M12 12l3.9-3.8" stroke="#3a3e3b" stroke-width="1.9" stroke-linecap="round" fill="none"/>
<path d="M12 12v5.1" stroke="#f46762" stroke-width="1.7" stroke-linecap="round" fill="none"/>
<circle cx="12" cy="12" r="1.15" fill="#3a3e3b"/>
</svg>
'''


def main() -> None:
    for name, body in ICONS.items():
        (OUT / f"{name}.svg").write_text(HEAD + body + "</svg>\n", encoding="utf-8")
    (OUT / "app_clock.svg").write_text(APP_ICON, encoding="utf-8")
    print(f"Wrote {len(ICONS) + 1} icons to {OUT}")


if __name__ == "__main__":
    main()
