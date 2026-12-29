"""World clock: equirectangular map with day/night shading and live city rows."""
from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from functools import lru_cache

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPixmap, QRadialGradient
from PySide6.QtWidgets import QFrame, QScrollArea, QSizePolicy, QVBoxLayout, QWidget

from services import time_service as ts
from services.paths import MAPS_DIR
from ..icons import draw_icon
from ..overlays import CompareCard, WorldAddCard
from ..theme import display_font
from ..widgets import FabBar, IconButton

__all__ = ["WorldClockPage", "WorldMap", "WorldRow"]


@lru_cache(maxsize=1)
def _land_polygons() -> tuple:
    """Load Natural Earth land polygons (list of polygons, each a list of rings of [lon, lat])."""
    path = MAPS_DIR / "ne_110m_land.geojson"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return tuple()
    polygons: list = []
    for feature in data.get("features", []):
        geom = feature.get("geometry") or {}
        kind = geom.get("type")
        coords = geom.get("coordinates") or []
        if kind == "Polygon":
            polygons.append(coords)
        elif kind == "MultiPolygon":
            polygons.extend(coords)
    return tuple(polygons)


class WorldMap(QWidget):
    def __init__(self, theme, parent=None) -> None:
        super().__init__(parent)
        self.theme = theme
        self._pins: list[tuple[float, float]] = []
        self._now_utc = datetime.now(timezone.utc)
        self._cache_key = None
        self._base: QPixmap | None = None
        self.setMinimumSize(220, 110)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAccessibleName("World map showing day and night across the globe")
        theme.changed.connect(self._theme_changed)

    def _theme_changed(self, *_args) -> None:
        self._cache_key = None
        self._base = None
        self.update()

    def set_pins(self, cities) -> None:
        self._pins = [(float(c.lat), float(c.lon)) for c in cities]
        self.update()

    def update_time(self, now_utc: datetime) -> None:
        if now_utc.tzinfo is None:
            now_utc = now_utc.replace(tzinfo=timezone.utc)
        self._now_utc = now_utc.astimezone(timezone.utc)
        self.update()

    # ----------------------------------------------------------------- raster
    def _ensure_base(self) -> None:
        w, h = max(1, self.width()), max(1, self.height())
        dpr = max(1.0, float(self.devicePixelRatioF() or 1.0))
        key = (self.theme.resolved, w, h, round(dpr, 2))
        if key == self._cache_key and self._base is not None:
            return
        pix = QPixmap(int(round(w * dpr)), int(round(h * dpr)))
        pix.setDevicePixelRatio(dpr)
        pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0, 0, w, h)
        clip = QPainterPath()
        clip.addRoundedRect(rect, 8, 8)
        p.setClipPath(clip)
        t = self.theme.tokens
        p.fillRect(rect, QColor(str(t["map_ocean"])))
        land = QColor(str(t["map_land"]))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(land)
        for polygon in _land_polygons():
            path = QPainterPath()
            path.setFillRule(Qt.FillRule.OddEvenFill)
            for ring in polygon:
                if not ring:
                    continue
                for i, coord in enumerate(ring):
                    try:
                        lon, lat = float(coord[0]), float(coord[1])
                    except (TypeError, ValueError, IndexError):
                        continue
                    x = (lon + 180.0) / 360.0 * w
                    y = (90.0 - lat) / 180.0 * h
                    if i == 0:
                        path.moveTo(x, y)
                    else:
                        path.lineTo(x, y)
                path.closeSubpath()
            p.drawPath(path)
        p.end()
        self._cache_key = key
        self._base = pix

    def paintEvent(self, event) -> None:
        self._ensure_base()
        t = self.theme.tokens
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        rect = QRectF(0, 0, w, h)
        clip = QPainterPath()
        clip.addRoundedRect(rect, 8, 8)
        p.setClipPath(clip)
        if self._base is not None:
            p.drawPixmap(0, 0, self._base)

        # Day / night terminator approximation from the solar declination and UTC hour.
        now = self._now_utc
        day_of_year = now.timetuple().tm_yday
        utc_hours = now.hour + now.minute / 60.0 + now.second / 3600.0
        declination = -23.44 * math.cos(math.radians(360.0 * (day_of_year + 10) / 365.0))
        subsolar_lon = -15.0 * (utc_hours - 12.0)
        sx = (subsolar_lon + 180.0) / 360.0 * w
        sy = (90.0 - declination) / 180.0 * h
        night = QColor(str(t["map_night"]))
        base_alpha = int(t["map_night_alpha"])
        radius = max(40.0, w * 0.34)
        p.setPen(Qt.PenStyle.NoPen)
        for offset in (-w, 0.0, w):
            grad = QRadialGradient(QPointF(sx + offset, sy), radius)
            for pos, a in ((0.0, 0.0), (0.40, 0.0), (0.52, 0.10), (0.64, 0.50), (0.76, 0.88), (0.86, 1.0), (1.0, 1.0)):
                col = QColor(night)
                col.setAlpha(int(base_alpha * a))
                grad.setColorAt(pos, col)
            p.fillRect(rect, QBrush(grad))

        # City pins (drawn above the shading so they stay crisp).
        pin = QColor(str(t["map_pin"]))
        pin_inner = QColor(str(t["map_pin_inner"]))
        for lat, lon in self._pins:
            x = (lon + 180.0) / 360.0 * w
            y = (90.0 - lat) / 180.0 * h
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(pin)
            p.drawEllipse(QPointF(x, y), 4.8, 4.8)
            p.setBrush(pin_inner)
            p.drawEllipse(QPointF(x, y), 2.2, 2.2)
        p.end()


class WorldRow(QWidget):
    remove_requested = Signal(str)

    def __init__(self, theme, city: ts.City | None, *, on_remove=None, parent=None) -> None:
        super().__init__(parent)
        self.theme = theme
        self.city = city
        self.is_local = city is None
        self._on_remove = on_remove
        self.editing = False
        self._hovered = False
        self._dt: datetime = ts.local_datetime()
        self.label_text = "Local time" if self.is_local else city.display_name
        self.time_text = ""
        self.detail_text = ""
        self.setFixedHeight(66)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setMouseTracking(True)
        self.remove_btn: IconButton | None = None
        if not self.is_local:
            self.remove_btn = IconButton(
                "trash",
                theme,
                size=32,
                icon_size=17,
                parent=self,
                object_name=f"world-remove-{city.id}",
                accessible_name=f"Remove {city.name}",
                tooltip=f"Remove {city.name}",
                color_role="secondary",
            )
            self.remove_btn.clicked.connect(self._remove_clicked)
            self.remove_btn.hide()
        self.refresh(datetime.now(timezone.utc))

    def sizeHint(self) -> QSize:
        return QSize(320, 66)

    def _remove_clicked(self) -> None:
        if self.city is not None:
            if self._on_remove is not None:
                self._on_remove(self.city.id)
            self.remove_requested.emit(self.city.id)

    def set_editing(self, editing: bool) -> None:
        self.editing = editing
        if self.remove_btn is not None:
            self.remove_btn.setVisible(editing)
            self.remove_btn.raise_()
        self.update()

    def _place_button(self) -> None:
        if self.remove_btn is not None:
            self.remove_btn.move(self.width() - 40, (self.height() - 32) // 2)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._place_button()

    def refresh(self, now_utc: datetime) -> None:
        local_dt = ts.local_datetime(now_utc)
        if self.is_local:
            dt = local_dt
            detail = ts.format_date(local_dt)
        else:
            dt = ts.city_datetime(self.city, now_utc) or local_dt
            detail = f"{ts.format_date(dt)}, {ts.narrow_difference(dt, local_dt)}"
        self._dt = dt
        hour, minute, period = ts.time_parts(dt)
        self.time_text = f"{hour}:{minute} {period}"
        self.detail_text = detail
        self.label_text = "Local time" if self.is_local else self.city.display_name
        self.setAccessibleName(f"{self.label_text}, {ts.format_time(dt)}, {detail}")
        self.setAccessibleDescription("Local time" if self.is_local else "World clock entry. Double-click or use Edit locations to remove it.")
        self.update()

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:
        t = self.theme.tokens
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(str(t["card_hover" if self._hovered else "card"])))
        p.drawRoundedRect(QRectF(0, 0, w, h), 8, 8)

        dt = self._dt
        daytime = ts.is_daytime(dt)
        draw_icon(p, "sun" if daytime else "moon", QRectF(21, (h - 18) / 2.0, 18, 18), QColor(str(t["text"])))

        hour, minute, period = ts.time_parts(dt)
        main = f"{hour}:{minute}"
        time_font = display_font(20, QFont.Weight.DemiBold)
        p.setFont(time_font)
        p.setPen(QColor(str(t["text_strong"])))
        time_rect = QRectF(52, 11, 120, 28)
        p.drawText(time_rect, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), main)
        tw = QFontMetricsF(time_font).horizontalAdvance(main)
        period_font = QFont()
        period_font.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Arial"])
        period_font.setPixelSize(11)
        period_font.setWeight(QFont.Weight.DemiBold)
        p.setFont(period_font)
        p.setPen(QColor(str(t["secondary"])))
        p.drawText(QRectF(52 + tw + 5, 21, 40, 18), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), period)

        city_x = max(128.0, min(160.0, w * 0.32))
        right_pad = 52.0 if (self.editing and not self.is_local) else 20.0
        label_font = QFont()
        label_font.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Arial"])
        label_font.setPixelSize(14)
        label_font.setWeight(QFont.Weight.Normal)
        p.setFont(label_font)
        p.setPen(QColor(str(t["text"])))
        label_rect = QRectF(city_x, 11, max(30.0, w - city_x - right_pad), 22)
        p.drawText(label_rect, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), QFontMetricsF(label_font).elidedText(self.label_text, Qt.TextElideMode.ElideRight, label_rect.width()))

        detail_font = QFont()
        detail_font.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Arial"])
        detail_font.setPixelSize(12)
        p.setFont(detail_font)
        p.setPen(QColor(str(t["secondary"])))
        detail_rect = QRectF(city_x, 32, max(30.0, w - city_x - 16), 20)
        p.drawText(detail_rect, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), QFontMetricsF(detail_font).elidedText(self.detail_text, Qt.TextElideMode.ElideRight, detail_rect.width()))
        p.end()


class WorldClockPage(QWidget):
    def __init__(self, controller, theme, storage, parent=None) -> None:
        super().__init__(parent)
        self.controller = controller
        self.theme = theme
        self.storage = storage
        self.editing = False
        self.cities: list[ts.City] = self._load_cities()
        self.rows: list[WorldRow] = []
        self._add_card: WorldAddCard | None = None
        self.compare_card: CompareCard | None = None
        self._last_second: int | None = None

        self.map = WorldMap(theme, self)
        self.panel_scroll = QScrollArea(self)
        self.panel_scroll.setWidgetResizable(True)
        self.panel_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.panel_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.panel_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.panel_scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self.panel = QWidget(self.panel_scroll)
        self.panel.setObjectName("worldPanel")
        self.panel.setStyleSheet("QWidget#worldPanel { background: transparent; }")
        self.panel_layout = QVBoxLayout(self.panel)
        self.panel_layout.setContentsMargins(0, 0, 4, 72)
        self.panel_layout.setSpacing(8)
        self.panel_scroll.setWidget(self.panel)

        self.fab = FabBar(
            theme,
            [
                ("compare", "compare", "Compare clocks", False),
                ("edit", "pencil", "Edit locations", True),
                ("add", "plus", "Add location", False),
            ],
            self,
        )
        self.fab.buttons["compare"].clicked.connect(self.open_compare)
        self.fab.buttons["add"].clicked.connect(self.open_add)
        self.fab.edit_clicked.connect(self.set_editing)
        self.fab.raise_()

        self._timer = QTimer(self)
        self._timer.setInterval(250)
        self._timer.timeout.connect(self._tick)
        self._build_rows()
        self._refresh_now()

    # ------------------------------------------------------------------ storage
    def _load_cities(self) -> list[ts.City]:
        raw = self.storage.get("world_cities") if self.storage is not None else None
        if not isinstance(raw, list):
            ids = list(ts.DEFAULT_CLOCK_IDS)
        else:
            ids = [str(x) for x in raw]
        cities: list[ts.City] = []
        seen: set[str] = set()
        for cid in ids:
            city = ts.get_city(cid)
            if city is not None and city.id not in seen:
                cities.append(city)
                seen.add(city.id)
        return cities

    def _save_cities(self) -> None:
        if self.storage is not None:
            self.storage.set("world_cities", [c.id for c in self.cities])

    # --------------------------------------------------------------------- rows
    def _build_rows(self) -> None:
        while self.panel_layout.count():
            item = self.panel_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self.rows = []
        for city in self.cities:
            row = WorldRow(self.theme, city, on_remove=self.remove_city, parent=self.panel)
            row.set_editing(self.editing)
            self.panel_layout.addWidget(row)
            self.rows.append(row)
        local_row = WorldRow(self.theme, None, parent=self.panel)
        local_row.set_editing(self.editing)
        self.panel_layout.addWidget(local_row)
        self.rows.append(local_row)
        self.panel_layout.addStretch(1)
        self.map.set_pins(self.cities)

    def add_city(self, city: ts.City) -> tuple[bool, str]:
        if any(c.id == city.id for c in self.cities):
            return False, f"{city.display_name} is already on your clock."
        self.cities.append(city)
        self._save_cities()
        self._build_rows()
        self._refresh_now()
        return True, ""

    def remove_city(self, city_id: str) -> bool:
        remaining = [c for c in self.cities if c.id != city_id]
        if len(remaining) == len(self.cities):
            return False
        self.cities = remaining
        self._save_cities()
        self._build_rows()
        self._refresh_now()
        return True

    # ---------------------------------------------------------------- overlays
    def open_add(self) -> None:
        if self.controller.overlay.is_open:
            return
        card = WorldAddCard(self.theme, self.add_city, existing_ids=[c.id for c in self.cities])
        self._add_card = card

        def closed() -> None:
            self._add_card = None
            self._refresh_now()

        self.controller.overlay.show_overlay(card, on_close=closed)

    def open_compare(self) -> None:
        if self.controller.overlay.is_open:
            return
        card = CompareCard(self.theme, self.cities)
        self.compare_card = card

        def closed() -> None:
            self.compare_card = None

        self.controller.overlay.show_overlay(card, on_close=closed)

    # ---------------------------------------------------------------- editing
    def set_editing(self, editing: bool) -> None:
        self.editing = bool(editing)
        btn = self.fab.buttons["edit"]
        if btn.isChecked() != self.editing:
            btn.blockSignals(True)
            btn.setChecked(self.editing)
            btn.blockSignals(False)
        self.fab.set_editing(self.editing)
        for row in self.rows:
            row.set_editing(self.editing)

    # ------------------------------------------------------------------ ticking
    def _refresh_now(self, now_utc: datetime | None = None) -> None:
        now_utc = now_utc or datetime.now(timezone.utc)
        if now_utc.tzinfo is None:
            now_utc = now_utc.replace(tzinfo=timezone.utc)
        for row in self.rows:
            row.refresh(now_utc)
        self.map.update_time(now_utc)
        if self.compare_card is not None:
            self.compare_card.refresh()

    def _tick(self) -> None:
        now = datetime.now(timezone.utc)
        second = int(now.timestamp())
        if second != self._last_second:
            self._last_second = second
            self._refresh_now(now)

    # --------------------------------------------------------------- geometry
    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        w, h = self.width(), self.height()
        right = 24
        # Right-hand clock list; the world map gets all remaining width and is
        # centred vertically, mirroring the proportions of the Windows Clock.
        panel_w = int(max(344, min(448, round(w * 0.33))))
        panel_x = w - right - panel_w
        panel_top = 26
        self.panel_scroll.setGeometry(panel_x, panel_top, panel_w, max(160, h - panel_top - 14))
        gap = 20
        map_w = max(200, panel_x - gap)
        map_h = int(round(map_w / 2.0))
        max_map_h = max(120, h - 64)
        if map_h > max_map_h:
            map_h = max_map_h
            map_w = int(round(map_h * 2.0))
        map_x = max(8, (panel_x - gap - map_w) // 2)
        self.map.setGeometry(map_x, max(16, (h - map_h) // 2), map_w, map_h)
        self.fab.move(w - right - self.fab.width() + 8, h - 20 - self.fab.height())
        self.fab.raise_()

    # -------------------------------------------------------------- lifecycle
    def on_show(self) -> None:
        self._last_second = None
        self._refresh_now()
        if not self._timer.isActive():
            self._timer.start()
        self.fab.raise_()

    def on_hide(self) -> None:
        self._timer.stop()

    def on_theme_changed(self) -> None:
        self.update()
        for row in self.rows:
            row.update()
        self.map.update()
