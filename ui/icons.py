"""Vector icon rendering from the original SVG icon set."""
from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QByteArray, QFile, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from services.paths import ICONS_DIR


@lru_cache(maxsize=256)
def _renderer(name: str, color: str) -> QSvgRenderer | None:
    path = ICONS_DIR / f"{name}.svg"
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return None
    svg = raw.replace("{color}", color)
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    if not renderer.isValid():
        return None
    return renderer


def draw_icon(painter: QPainter, name: str, rect: QRectF, color: QColor | str, opacity: float = 1.0) -> None:
    """Render an icon crisp at the painter's current transform/DPI."""
    color_str = color.name(QColor.NameFormat.HexRgb) if isinstance(color, QColor) else str(color)
    renderer = _renderer(name, color_str)
    if renderer is None:
        return
    old_opacity = painter.opacity()
    if opacity < 1.0:
        painter.setOpacity(old_opacity * opacity)
    renderer.render(painter, rect)
    if opacity < 1.0:
        painter.setOpacity(old_opacity)


@lru_cache(maxsize=256)
def pixmap(name: str, color_str: str, size: int, dpr: float = 2.0) -> QPixmap:
    px = max(1, int(round(size * dpr)))
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    draw_icon(painter, name, QRectF(0, 0, px, px), color_str)
    painter.end()
    pm.setDevicePixelRatio(dpr)
    return pm


def make_icon(name: str, color: str, size: int = 18, dpr: float = 2.0) -> QIcon:
    return QIcon(pixmap(name, color, size, dpr))


def app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 20, 24, 32, 48, 64):
        icon.addPixmap(pixmap("app_clock", "#000000", size, 1.0))
    return icon
