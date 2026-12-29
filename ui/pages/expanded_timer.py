"""Full-window focus view for a running timer (expanded timer)."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import QWidget

from services.timer_service import IDLE, PAUSED, RUNNING, display_seconds, format_clock
from ..icons import draw_icon
from ..theme import display_font
from ..widgets import IconButton, RoundButton

__all__ = ["ExpandedTimerView"]


class ExpandedTimerView(QWidget):
    def __init__(self, theme, timer_service, timer_id: str, on_close, on_changed=None, parent=None) -> None:
        super().__init__(parent)
        self.theme = theme
        self.timer_service = timer_service
        self.timer_id = timer_id
        self._on_close = on_close
        self._on_changed = on_changed
        self._diameter = 400.0
        self._cx = 0.0
        self._cy = 0.0
        self._controls_y = 0.0
        self.setAutoFillBackground(False)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self.toggle_btn = RoundButton(
            "play",
            theme,
            diameter=68,
            variant="accent",
            icon_size=26,
            focus_outline=True,
            parent=self,
            object_name="expanded-toggle",
            accessible_name="Start timer",
        )
        self.reset_btn = RoundButton(
            "reset",
            theme,
            diameter=68,
            variant="subtle",
            icon_size=24,
            parent=self,
            object_name="expanded-reset",
            accessible_name="Reset timer",
        )
        self.restore_btn = IconButton(
            "restore",
            theme,
            size=36,
            icon_size=18,
            parent=self,
            object_name="expanded-restore",
            accessible_name="Exit expanded view",
            tooltip="Exit expanded view (Esc)",
            color_role="secondary",
        )
        self.toggle_btn.clicked.connect(self._toggle)
        self.reset_btn.clicked.connect(self._reset)
        self.restore_btn.clicked.connect(self.request_close)
        self.refresh()

    # ------------------------------------------------------------------ state
    @property
    def timer(self):
        return self.timer_service.get(self.timer_id)

    def refresh(self) -> None:
        item = self.timer
        if item is None:
            self.request_close()
            return
        self.toggle_btn.set_icon_name("pause" if item.state == RUNNING else "play")
        name = "Pause timer" if item.state == RUNNING else ("Restart timer" if item.state == "finished" else "Start timer")
        self.toggle_btn.setAccessibleName(name)
        self.toggle_btn.setToolTip(name)
        self.reset_btn.setEnabled(item.state != IDLE)
        self.update()

    def _toggle(self) -> None:
        if self.timer is None:
            return
        self.timer_service.toggle(self.timer_id)
        self.refresh()
        if self._on_changed is not None:
            self._on_changed()

    def _reset(self) -> None:
        if self.timer is None:
            return
        self.timer_service.reset(self.timer_id)
        self.refresh()
        if self._on_changed is not None:
            self._on_changed()

    def request_close(self) -> None:
        self._on_close()

    # --------------------------------------------------------------- geometry
    def _layout_controls(self) -> None:
        w, h = float(self.width()), float(self.height())
        d = max(220.0, min(486.0, h * 0.50, w * 0.42))
        self._diameter = d
        self._cx = w / 2.0
        gap = 30.0
        total = d + gap + 68.0
        top = max(56.0, (h - total) / 2.0)
        self._cy = top + d / 2.0
        self._controls_y = top + d + gap
        self.toggle_btn.move(int(round(self._cx - 48.0 - 34.0)), int(round(self._controls_y)))
        self.reset_btn.move(int(round(self._cx + 48.0 - 34.0)), int(round(self._controls_y)))
        rx = int(round(self._cx + d * 0.455 - 18.0))
        ry = int(round(self._cy - d * 0.465 - 18.0))
        self.restore_btn.move(max(8, min(self.width() - 44, rx)), max(8, ry))
        self.toggle_btn.raise_()
        self.reset_btn.raise_()
        self.restore_btn.raise_()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._layout_controls()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._layout_controls()
        self.setFocus(Qt.FocusReason.OtherFocusReason)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.request_close()
            event.accept()
            return
        super().keyPressEvent(event)

    # ------------------------------------------------------------------ paint
    def paintEvent(self, event) -> None:
        item = self.timer
        t = self.theme.tokens
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        p.fillRect(self.rect(), QColor(str(t["expanded_bg"])))
        if item is None:
            p.end()
            return

        # timer name, top-left
        name_font = QFont()
        name_font.setFamilies(["Segoe UI Variable Display", "Segoe UI", "Arial"])
        name_font.setPixelSize(20)
        name_font.setWeight(QFont.Weight.DemiBold)
        p.setFont(name_font)
        p.setPen(QColor(str(t["expanded_text"])))
        name_rect = QRectF(32, 24, max(60, w - 140), 30)
        p.drawText(name_rect, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), QFontMetricsF(name_font).elidedText(item.name, Qt.TextElideMode.ElideRight, name_rect.width()))

        cx, cy, d = self._cx, self._cy, self._diameter
        thickness = 18.0
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(str(t["expanded_track"])), thickness, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        p.drawEllipse(QRectF(cx - d / 2.0, cy - d / 2.0, d, d))
        prog = max(0.0, min(1.0, item.progress()))
        if prog > 0.0005:
            p.setPen(QPen(QColor(str(t["accent"])), thickness, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap if prog < 0.999 else Qt.PenCapStyle.FlatCap))
            ring_rect = QRectF(cx - d / 2.0, cy - d / 2.0, d, d)
            if prog >= 0.999:
                p.drawEllipse(ring_rect)
            else:
                p.drawArc(ring_rect, 90 * 16, int(-round(prog * 360 * 16)))

        time_font = display_font(64, QFont.Weight.Light)
        p.setFont(time_font)
        p.setPen(QColor(str(t["expanded_text"])))
        clock = format_clock(display_seconds(item.remaining_ms))
        p.drawText(QRectF(cx - d / 2.0, cy - 42, d, 84), Qt.AlignmentFlag.AlignCenter, clock)
        if item.state == PAUSED:
            small = QFont()
            small.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Arial"])
            small.setPixelSize(13)
            p.setFont(small)
            p.setPen(QColor(str(t["secondary"])))
            p.drawText(QRectF(cx - d / 2.0, cy + 46, d, 22), Qt.AlignmentFlag.AlignCenter, "Paused")
        p.end()
