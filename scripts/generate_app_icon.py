"""Generate the multi-resolution Windows icon from the original Clock SVG.

Build-time only: requires Pillow in addition to the runtime requirements.
Run from any directory with:

    .venv\\Scripts\\python.exe scripts\\generate_app_icon.py
"""
from __future__ import annotations

import os
import sys
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "assets" / "icons" / "app_clock.svg"
OUTPUT = ROOT / "assets" / "icons" / "app_clock.ico"
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)


def main() -> int:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    try:
        from PIL import Image
    except ImportError:
        print("Pillow is required to generate the .ico file: pip install -r requirements-build.txt", file=sys.stderr)
        return 1
    from PySide6.QtCore import QBuffer, QIODevice, QRectF, Qt
    from PySide6.QtGui import QGuiApplication, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    _app = QGuiApplication.instance() or QGuiApplication([])  # kept alive for Qt rendering
    renderer = QSvgRenderer(str(SOURCE))
    if not renderer.isValid():
        print(f"Could not render {SOURCE}", file=sys.stderr)
        return 1

    source_size = max(ICO_SIZES)
    image = QImage(source_size, source_size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    renderer.render(painter, QRectF(0, 0, source_size, source_size))
    painter.end()

    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.save(buffer, "PNG"):
        print("Could not encode rendered icon", file=sys.stderr)
        return 1
    icon = Image.open(BytesIO(bytes(buffer.data()))).convert("RGBA")
    icon.save(OUTPUT, format="ICO", sizes=[(size, size) for size in ICO_SIZES])
    print(f"Wrote {OUTPUT.relative_to(ROOT)} ({', '.join(f'{size}px' for size in ICO_SIZES)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
