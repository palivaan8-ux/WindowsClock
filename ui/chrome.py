"""Custom title bar, sidebar and navigation controls."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QSizePolicy, QVBoxLayout, QWidget

from .icons import draw_icon
from .widgets import FluentButton  # noqa: F401  (re-export convenience)

TITLE_HEIGHT = 34
SIDEBAR_WIDTH = 280

NAV_ITEMS: list[tuple[str, str, str]] = [
    ("focus", "focus", "Focus sessions"),
    ("timer", "timer", "Timer"),
    ("alarm", "alarm", "Alarm"),
    ("stopwatch", "stopwatch", "Stopwatch"),
    ("world", "world", "World clock"),
]


class CaptionButton(QAbstractButton):
    def __init__(self, kind: str, theme, parent=None) -> None:
        super().__init__(parent)
        self.kind = kind
        self.theme = theme
        self._hovered = False
        self._down = False
        self.setFixedSize(46, TITLE_HEIGHT)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self._refresh_names()

    def _refresh_names(self) -> None:
        names = {"min": "Minimize", "max": "Maximize", "restore": "Restore", "close": "Close"}
        self.setAccessibleName(names.get(self.kind, self.kind))
        self.setObjectName({"min": "caption-min", "max": "caption-max", "restore": "caption-max", "close": "caption-close"}.get(self.kind, "caption-btn"))

    def set_kind(self, kind: str) -> None:
        self.kind = kind
        self._refresh_names()
        self.update()

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._down = True
            self.update()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._down = False
        super().mouseReleaseEvent(event)
        self.update()

    def paintEvent(self, event) -> None:
        t = self.theme.tokens
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        if self._hovered or self._down:
            if self.kind == "close":
                bg = QColor("#b3261b" if self._down else "#c42b1c")
                fg = QColor("#ffffff")
            else:
                bg = QColor(str(t["subtle_pressed"] if self._down else t["subtle_hover"]))
                fg = QColor(str(t["text"]))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(bg)
            p.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 4, 4)
        else:
            fg = QColor(str(t["text"]))
        cx, cy = w / 2.0, h / 2.0
        pen = QPen(fg, 1.1)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        if self.kind == "min":
            p.drawLine(QPoint(int(cx - 5), int(cy)), QPoint(int(cx + 5), int(cy)))
        elif self.kind == "max":
            p.drawRect(QRectF(cx - 4.5, cy - 4.5, 9, 9))
        elif self.kind == "restore":
            # two overlapping windows
            p.drawRoundedRect(QRectF(cx - 3.5, cy - 5.0, 8.5, 8.5), 1.0, 1.0)
            p.drawLine(QPoint(int(cx - 5.5), int(cy - 2.5)), QPoint(int(cx - 5.5), int(cy + 4.5)))
            p.drawLine(QPoint(int(cx - 5.5), int(cy + 4.5)), QPoint(int(cx + 1.0), int(cy + 4.5)))
            p.drawLine(QPoint(int(cx - 2.0), int(cy - 5.0)), QPoint(int(cx + 2.0), int(cy - 5.0)))
        else:  # close
            p.drawLine(QPoint(int(cx - 4.6), int(cy - 4.6)), QPoint(int(cx + 4.6), int(cy + 4.6)))
            p.drawLine(QPoint(int(cx + 4.6), int(cy - 4.6)), QPoint(int(cx - 4.6), int(cy + 4.6)))
        p.end()


class TitleBar(QWidget):
    minimize_clicked = Signal()
    maximize_clicked = Signal()
    close_clicked = Signal()

    def __init__(self, theme, parent=None) -> None:
        super().__init__(parent)
        self.theme = theme
        self.expanded = False
        self.is_maximized = False
        self._drag_offset = None
        self.setFixedHeight(TITLE_HEIGHT)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self.btn_min = CaptionButton("min", theme, self)
        self.btn_max = CaptionButton("max", theme, self)
        self.btn_close = CaptionButton("close", theme, self)
        self.btn_min.clicked.connect(self.minimize_clicked.emit)
        self.btn_max.clicked.connect(self.maximize_clicked.emit)
        self.btn_close.clicked.connect(self.close_clicked.emit)
        self._position_buttons()
        self.theme.changed.connect(self.update)

    def set_expanded(self, expanded: bool) -> None:
        if expanded != self.expanded:
            self.expanded = expanded
            self.update()

    def set_maximized(self, maximized: bool) -> None:
        self.is_maximized = maximized
        self.btn_max.set_kind("restore" if maximized else "max")

    def _position_buttons(self) -> None:
        w = self.width()
        self.btn_close.move(w - 46, 0)
        self.btn_max.move(w - 92, 0)
        self.btn_min.move(w - 138, 0)
        for b in (self.btn_min, self.btn_max, self.btn_close):
            b.raise_()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._position_buttons()

    def caption_contains(self, global_pos: QPoint) -> bool:
        for btn in (self.btn_min, self.btn_max, self.btn_close):
            if btn.isVisible() and btn.rect().contains(btn.mapFromGlobal(global_pos)):
                return True
        return False

    def mousePressEvent(self, event) -> None:
        # Fallback dragging for platforms where the native HTCAPTION hit test is unavailable.
        if event.button() == Qt.MouseButton.LeftButton and self.window() is not None and not self.caption_contains(event.globalPosition().toPoint()):
            window = self.window()
            if window.isMaximized():
                self._drag_offset = None
            else:
                self._drag_offset = event.globalPosition().toPoint() - window.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            window = self.window()
            if not window.isMaximized():
                window.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        self._drag_offset = None
        if event.button() == Qt.MouseButton.LeftButton and not self.caption_contains(event.globalPosition().toPoint()):
            self.maximize_clicked.emit()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def paintEvent(self, event) -> None:
        t = self.theme.tokens
        p = QPainter(self)
        w, h = self.width(), self.height()
        if self.expanded:
            p.fillRect(0, 0, w, h, QColor(str(t["expanded_bg"])))
        else:
            p.fillRect(0, 0, w, h, QColor(str(t["main"])))
            if self.theme.is_dark:
                p.fillRect(0, 0, min(SIDEBAR_WIDTH, w), h, QColor(str(t["sidebar"])))
            else:
                # Light sidebar flows into the titlebar with a subtle tint.
                p.fillRect(0, 0, min(SIDEBAR_WIDTH, w), h, QColor(str(t["sidebar"])))
                p.fillRect(min(SIDEBAR_WIDTH, w), 0, w, h, QColor(str(t["main"])))
        draw_icon(p, "app_clock", QRectF(13, (h - 18) / 2.0, 18, 18), QColor(str(t["text"])))
        f = QFont()
        f.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Arial"])
        f.setPixelSize(12)
        f.setWeight(QFont.Weight.Normal)
        p.setFont(f)
        p.setPen(QColor(str(t["text"])))
        p.drawText(QRectF(44, 0, 160, h), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), "Clock")
        p.end()


class NavButton(QAbstractButton):
    def __init__(self, key: str, icon_name: str, text: str, theme, parent=None) -> None:
        super().__init__(parent)
        self.key = key
        self.icon_name = icon_name
        self.theme = theme
        self.active = False
        self._hovered = False
        self._down = False
        self.setText(text)
        self.setFixedHeight(40)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setAccessibleName(text)
        self.setObjectName(f"nav-{key}")

    def set_active(self, active: bool) -> None:
        if active != self.active:
            self.active = active
            self.update()

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._down = True
            self.update()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._down = False
        super().mouseReleaseEvent(event)
        self.update()

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.click()
            event.accept()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event) -> None:
        t = self.theme.tokens
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        if self.active or self._hovered or self._down:
            if self.active:
                bg = QColor(str(t["nav_selected"]))
            elif self._down:
                bg = QColor(str(t["nav_selected"]))
            else:
                bg = QColor(str(t["nav_hover"]))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(bg)
            p.drawRoundedRect(QRectF(4, 1, w - 8, h - 2), 5, 5)
        if self.active:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(str(t["nav_accent"])))
            p.drawRoundedRect(QRectF(1, (h - 20) / 2.0, 3, 20), 1.5, 1.5)
        icon_color = QColor(str(t["text_strong"] if self.active else t["text"]))
        draw_icon(p, self.icon_name, QRectF(23, (h - 20) / 2.0, 20, 20), icon_color)
        f = QFont()
        f.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Arial"])
        f.setPixelSize(15)
        f.setWeight(QFont.Weight.DemiBold if self.active else QFont.Weight.Normal)
        p.setFont(f)
        p.setPen(QColor(str(t["text_strong"] if self.active else t["text"])))
        p.drawText(QRectF(56, 0, w - 64, h), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.text())
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(str(t["text_strong"])), 1.2))
            p.drawRoundedRect(QRectF(4.6, 1.6, w - 9.2, h - 3.2), 5, 5)
        p.end()


class Sidebar(QWidget):
    navigate = Signal(str)

    def __init__(self, theme, parent=None) -> None:
        super().__init__(parent)
        self.theme = theme
        self.setFixedWidth(SIDEBAR_WIDTH)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 14)
        layout.setSpacing(0)
        self.buttons: dict[str, NavButton] = {}
        for key, icon_name, text in NAV_ITEMS:
            btn = NavButton(key, icon_name, text, theme, self)
            btn.clicked.connect(lambda checked=False, k=key: self.navigate.emit(k))
            layout.addWidget(btn)
            self.buttons[key] = btn
        layout.addStretch(1)
        settings = NavButton("settings", "settings", "Settings", theme, self)
        settings.clicked.connect(lambda checked=False: self.navigate.emit("settings"))
        layout.addWidget(settings)
        self.buttons["settings"] = settings
        self._active = "timer"
        self.set_active("timer")

    def set_active(self, key: str) -> None:
        self._active = key
        for k, btn in self.buttons.items():
            btn.set_active(k == key)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(str(self.theme.tokens["sidebar"])))
        p.end()
