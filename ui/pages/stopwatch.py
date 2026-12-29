"""Stopwatch page with a large light-weight display and lap list."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QScrollArea, QSizePolicy, QVBoxLayout, QWidget

from services.stopwatch_service import StopwatchService, format_elapsed
from ..theme import display_font
from ..widgets import RoundButton

__all__ = ["StopwatchPage"]


class StopwatchFace(QWidget):
    def __init__(self, theme, service: StopwatchService, parent=None) -> None:
        super().__init__(parent)
        self.theme = theme
        self.service = service
        self.setFixedHeight(146)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def refresh(self) -> None:
        self.setAccessibleName(f"Elapsed time {format_elapsed(self.service.elapsed())}")
        self.update()

    def paintEvent(self, event) -> None:
        t = self.theme.tokens
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w = float(self.width())
        text = format_elapsed(self.service.elapsed())
        main_font = display_font(92, QFont.Weight.Light)
        p.setFont(main_font)
        p.setPen(QColor(str(t["timer_active"])))
        fm = QFontMetricsF(main_font)
        total_w = fm.horizontalAdvance(text)
        start = (w - total_w) / 2.0
        digit_h = fm.ascent()
        p.drawText(QRectF(0, 0, w, 108), Qt.AlignmentFlag.AlignCenter, text)

        # Labels underneath the hour, minute and second digit groups.
        label_font = QFont()
        label_font.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Arial"])
        label_font.setPixelSize(13)
        p.setFont(label_font)
        p.setPen(QColor(str(t["secondary"])))
        w_digits = fm.horizontalAdvance("00")
        w_colon = fm.horizontalAdvance(":")
        centers = [
            start + w_digits / 2.0,
            start + w_digits + w_colon + w_digits / 2.0,
            start + 2 * (w_digits + w_colon) + w_digits / 2.0,
        ]
        for cx, caption in zip(centers, ("hr", "min", "sec")):
            p.drawText(QRectF(cx - 30, digit_h - 4, 60, 20), Qt.AlignmentFlag.AlignCenter, caption)
        p.end()


class LapList(QWidget):
    ROW = 38
    HEADER = 36

    def __init__(self, theme, parent=None) -> None:
        super().__init__(parent)
        self.theme = theme
        self._laps = []
        self._fastest: int | None = None
        self._slowest: int | None = None
        self._laps_ref = None
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(self.HEADER + 6)

    def set_laps(self, laps, fastest: int | None, slowest: int | None) -> None:
        # newest first, like the reference Clock
        self._laps = list(reversed(list(laps)))
        self._fastest = fastest
        self._slowest = slowest
        self.setFixedHeight(self.HEADER + max(1, len(self._laps)) * self.ROW + 6)
        if self._laps:
            parts = []
            for lap in self._laps:
                parts.append(f"Lap {lap.number}, lap time {format_elapsed(lap.lap_time)}, total time {format_elapsed(lap.total)}")
            self.setAccessibleName("Laps. " + "; ".join(parts) + ".")
        else:
            self.setAccessibleName("No laps recorded")
        self.update()

    def paintEvent(self, event) -> None:
        t = self.theme.tokens
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        small = QFont()
        small.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Arial"])
        small.setPixelSize(12)
        p.setFont(small)
        p.setPen(QColor(str(t["secondary"])))
        cx1 = w * 0.56
        cx2 = w * 0.84
        header_h = self.HEADER
        fm_small = QFontMetricsF(small)
        p.drawText(QRectF(24, 2, 160, header_h - 6), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), "Lap")
        p.drawText(QRectF(cx1 - 100, 2, 200, header_h - 6), Qt.AlignmentFlag.AlignCenter, "Lap time")
        p.drawText(QRectF(cx2 - 100, 2, 200, header_h - 6), Qt.AlignmentFlag.AlignCenter, "Total time")
        p.setPen(QPen(QColor(str(t["ring_track"])), 1.0))
        p.drawLine(12, header_h + 1, int(w - 12), header_h + 1)

        row_font = QFont()
        row_font.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Arial"])
        row_font.setPixelSize(14)
        p.setFont(row_font)
        base = QColor(str(t["text"]))
        for i, lap in enumerate(self._laps):
            y = float(header_h + 4 + i * self.ROW)
            if i == 0 and i > 0:
                pass
            center = QRectF(0, y, w, float(self.ROW))
            color = QColor(base)
            weight = QFont.Weight.Normal
            if self._fastest is not None and lap.number == self._fastest:
                color = QColor(str(t["good"]))
                weight = QFont.Weight.DemiBold
            elif self._slowest is not None and lap.number == self._slowest:
                color = QColor(str(t["error"]))
            rf = QFont(row_font)
            rf.setWeight(weight)
            p.setFont(rf)
            p.setPen(color)
            p.drawText(QRectF(24, y, 160, float(self.ROW)), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), f"Lap {lap.number}")
            p.drawText(QRectF(cx1 - 100, y, 200, float(self.ROW)), Qt.AlignmentFlag.AlignCenter, format_elapsed(lap.lap_time))
            p.drawText(QRectF(cx2 - 100, y, 200, float(self.ROW)), Qt.AlignmentFlag.AlignCenter, format_elapsed(lap.total))
        p.end()


class StopwatchPage(QWidget):
    def __init__(self, controller, theme, parent=None) -> None:
        super().__init__(parent)
        self.controller = controller
        self.theme = theme
        self.service = StopwatchService()
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addSpacing(92)

        self.face = StopwatchFace(theme, self.service, self)
        root.addWidget(self.face)
        root.addSpacing(16)

        controls = QWidget(self)
        controls.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        row = QHBoxLayout(controls)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(24)
        row.addStretch(1)
        self.toggle_btn = RoundButton(
            "play",
            theme,
            diameter=64,
            variant="accent",
            icon_size=24,
            parent=controls,
            object_name="stopwatch-toggle",
            accessible_name="Start stopwatch",
        )
        self.lap_btn = RoundButton(
            "flag",
            theme,
            diameter=64,
            variant="subtle",
            icon_size=24,
            parent=controls,
            object_name="stopwatch-lap",
            accessible_name="Record lap",
        )
        self.reset_btn = RoundButton(
            "reset",
            theme,
            diameter=64,
            variant="subtle",
            icon_size=24,
            parent=controls,
            object_name="stopwatch-reset",
            accessible_name="Reset stopwatch",
        )
        self.toggle_btn.setToolTip("Start")
        self.lap_btn.setToolTip("Lap")
        self.reset_btn.setToolTip("Reset")
        self.toggle_btn.clicked.connect(self._toggle)
        self.lap_btn.clicked.connect(self._lap)
        self.reset_btn.clicked.connect(self._reset)
        row.addWidget(self.toggle_btn)
        row.addWidget(self.lap_btn)
        row.addWidget(self.reset_btn)
        row.addStretch(1)
        root.addWidget(controls)
        root.addSpacing(26)

        self._runner = QTimer(self)
        self._runner.setInterval(16)
        self._runner.timeout.connect(self._tick)

        self.lap_list = LapList(theme, self)
        self.laps_scroll = QScrollArea(self)
        self.laps_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.laps_scroll.setWidgetResizable(True)
        self.laps_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.laps_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.laps_scroll.setWidget(self.lap_list)
        self.laps_scroll.setFixedHeight(224)
        self.laps_scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self.laps_scroll.viewport().setStyleSheet("background: transparent;")
        self.laps_scroll.hide()
        root.addWidget(self.laps_scroll, 0, Qt.AlignmentFlag.AlignHCenter)
        root.addStretch(1)

        self._update_controls()
        self.face.refresh()
        self.lap_list.setAccessibleName("No laps recorded")
        self.resizeEvent(None)

    # --------------------------------------------------------------- geometry
    def resizeEvent(self, event) -> None:
        if event is not None:
            super().resizeEvent(event)
        if hasattr(self, "laps_scroll"):
            self.laps_scroll.setFixedWidth(max(360, min(760, self.width() - 100)))

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.refresh()
        if self.service.running and not self._runner.isActive():
            self._runner.start()

    def hideEvent(self, event) -> None:
        self._runner.stop()
        super().hideEvent(event)

    # ----------------------------------------------------------------- actions
    def _toggle(self) -> None:
        running = self.service.toggle()
        if running:
            self._runner.start()
        else:
            self._runner.stop()
        self.refresh()

    def _lap(self) -> None:
        lap = self.service.lap()
        if lap is not None:
            fastest, slowest = self.service.best_worst_numbers()
            self.lap_list.set_laps(self.service.laps, fastest, slowest)
            self.laps_scroll.show()
            self._sync_lap_height()
            self.refresh()

    def _reset(self) -> None:
        self._runner.stop()
        self.service.reset()
        self.lap_list.set_laps([], None, None)
        self.laps_scroll.hide()
        self.refresh()

    def _sync_lap_height(self) -> None:
        count = len(self.service.laps)
        self.laps_scroll.setFixedHeight(min(224, LapList.HEADER + max(1, count) * LapList.ROW + 20))

    def _tick(self) -> None:
        self.face.refresh()
        running = self.service.running
        self.lap_btn.setEnabled(running)
        # Reset must stay reachable the instant the stopwatch starts, even before the first tick.
        self.reset_btn.setEnabled(running or self.service.elapsed() > 0 or bool(self.service.laps))

    def _update_controls(self) -> None:
        running = self.service.running
        elapsed = self.service.elapsed()
        self.toggle_btn.set_icon_name("pause" if running else "play")
        name = "Stop stopwatch" if running else ("Resume stopwatch" if elapsed > 0 else "Start stopwatch")
        self.toggle_btn.setAccessibleName(name)
        self.toggle_btn.setToolTip("Stop" if running else ("Resume" if elapsed > 0 else "Start"))
        self.lap_btn.setEnabled(running)
        self.reset_btn.setEnabled(running or elapsed > 0 or bool(self.service.laps))

    def refresh(self) -> None:
        self._update_controls()
        self.face.refresh()
        self.lap_list.update()

    # --------------------------------------------------------------- lifecycle
    def on_show(self) -> None:
        self.resizeEvent(None)
        self.refresh()
        if self.service.running and not self._runner.isActive():
            self._runner.start()

    def on_hide(self) -> None:
        self._runner.stop()

    def on_theme_changed(self) -> None:
        self.update()
        self.face.update()
        self.lap_list.update()
