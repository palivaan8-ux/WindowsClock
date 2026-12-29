"""Shared Fluent-style controls, layouts and overlay host."""
from __future__ import annotations

import math
from typing import Callable, Iterable

from PySide6.QtCore import (
    Property,
    QEasingCurve,
    QEvent,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRect,
    QRectF,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QIntValidator,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .icons import draw_icon, make_icon, pixmap
from .theme import display_font, motion_enabled

__all__ = [
    "FluentButton",
    "IconButton",
    "FluentToggle",
    "FluentCheckBox",
    "DayChip",
    "SelectBox",
    "WheelPicker",
    "NumberBox",
    "Stepper",
    "ProgressRing",
    "GoalRing",
    "ResponsiveGrid",
    "EmptyState",
    "FabBar",
    "RoundButton",
    "OverlayHost",
    "FlyoutCard",
    "label",
    "icon_label",
    "make_line_edit",
    "add_line_icon",
    "refresh_line_icons",
    "alarm_indices",
    "alarm_values",
]


# --------------------------------------------------------------------------- helpers
def label(text: str = "", role: str = "body", *, wrap: bool = False, align=None, parent=None) -> QLabel:
    lab = QLabel(text, parent)
    lab.setProperty("role", role)
    lab.setWordWrap(wrap)
    lab.setTextFormat(Qt.TextFormat.PlainText)
    if align is not None:
        lab.setAlignment(align)
    return lab


def icon_label(theme, name: str, size: int = 20, color_role: str = "text", parent=None) -> QLabel:
    lab = QLabel(parent)
    lab.setFixedSize(size, size)
    lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lab.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def refresh(_=None):
        lab.setPixmap(pixmap(name, str(theme.tokens[color_role]), size, 2.0))

    refresh()
    theme.changed.connect(refresh)
    return lab


def add_line_icon(edit: QLineEdit, theme, name: str, side: str = "leading"):
    from PySide6.QtGui import QAction

    pos = QLineEdit.ActionPosition.LeadingPosition if side == "leading" else QLineEdit.ActionPosition.TrailingPosition
    icon = make_icon(name, str(theme.tokens["secondary"]), 16)
    action = edit.addAction(icon, pos)
    if not hasattr(edit, "_theme_actions"):
        edit._theme_actions = []
    edit._theme_actions.append((action, name))
    return action


def refresh_line_icons(edit: QLineEdit, theme) -> None:
    for action, name in getattr(edit, "_theme_actions", []):
        action.setIcon(make_icon(name, str(theme.tokens["secondary"]), 16))


def make_line_edit(
    theme,
    placeholder: str = "",
    *,
    icon_name: str | None = None,
    icon_side: str = "leading",
    accessible_name: str = "",
    object_name: str = "",
    text: str = "",
    max_length: int | None = None,
) -> QLineEdit:
    edit = QLineEdit()
    edit.setPlaceholderText(placeholder)
    if text:
        edit.setText(text)
    if accessible_name:
        edit.setAccessibleName(accessible_name)
    if object_name:
        edit.setObjectName(object_name)
    if max_length:
        edit.setMaxLength(max_length)
    if icon_name:
        add_line_icon(edit, theme, icon_name, icon_side)
    return edit


def alarm_indices(hour24: int, minute: int) -> list[int]:
    hour12 = hour24 % 12 or 12
    return [hour12 - 1, minute, 1 if hour24 >= 12 else 0]


def alarm_values(indices: list[int]) -> tuple[int, int]:
    hour12 = indices[0] + 1
    hour24 = (hour12 % 12) + (12 if indices[2] == 1 else 0)
    return hour24, indices[1]


# --------------------------------------------------------------------------- buttons
class FluentButton(QAbstractButton):
    """Accent / secondary button with an optional leading icon."""

    def __init__(
        self,
        text: str = "",
        theme=None,
        *,
        icon_name: str | None = None,
        variant: str = "accent",
        height: int = 34,
        icon_size: int = 16,
        parent=None,
        object_name: str = "",
    ) -> None:
        super().__init__(parent)
        self.theme = theme
        self.icon_name = icon_name
        self.variant = variant
        self._height = height
        self._icon_size = icon_size
        self._hovered = False
        self._down = False
        self._hpad = 18
        self.setText(text)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        if object_name:
            self.setObjectName(object_name)
        self.setAccessibleName(text)
        self.setFixedHeight(height)

    def set_icon_name(self, name: str | None) -> None:
        self.icon_name = name
        self.updateGeometry()
        self.update()

    def _font(self) -> QFont:
        f = QFont()
        f.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Arial"])
        f.setPixelSize(14)
        f.setWeight(QFont.Weight.DemiBold)
        return f

    def sizeHint(self) -> QSize:
        fm = QFontMetricsF(self._font())
        width = int(math.ceil(fm.horizontalAdvance(self.text()))) + self._hpad * 2
        if self.icon_name:
            width += self._icon_size + 8
        return QSize(max(width, 76), self._height)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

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
            if self.isEnabled():
                self.click()
            event.accept()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event) -> None:
        t = self.theme.tokens
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect())
        enabled = self.isEnabled()
        if self.variant == "accent":
            if not enabled:
                bg = QColor(str(t["control"]))
                fg = QColor(str(t["disabled"]))
            else:
                bg = QColor(str(t["accent_pressed"] if self._down else (t["accent_hover"] if self._hovered else t["accent"])))
                fg = QColor(str(t["on_accent"]))
        elif self.variant == "subtle":
            bg = QColor(str(t["subtle_pressed"] if self._down else (t["subtle_hover"] if self._hovered else "#00000000")))
            fg = QColor(str(t["text"] if enabled else t["disabled"]))
        else:  # secondary
            if not enabled:
                bg = QColor(str(t["control"]))
                fg = QColor(str(t["disabled"]))
            else:
                bg = QColor(str(t["control_pressed"] if self._down else (t["control_hover"] if self._hovered else t["control"])))
                fg = QColor(str(t["text"]))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(rect, 4, 4)
        font = self._font()
        p.setFont(font)
        fm = QFontMetricsF(font)
        tw = fm.horizontalAdvance(self.text())
        iw = (self._icon_size + (8 if self.text() else 0)) if self.icon_name else 0
        total = tw + iw
        x = rect.x() + (rect.width() - total) / 2.0
        cy = rect.center().y()
        if self.icon_name:
            draw_icon(p, self.icon_name, QRectF(x, cy - self._icon_size / 2.0, self._icon_size, self._icon_size), fg)
            x += iw
        p.setPen(fg)
        p.drawText(QRectF(x, 0, tw + 4, rect.height()), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.text())
        if self.hasFocus():
            ring = QColor(str(t["on_accent"])) if self.variant == "accent" and enabled else QColor(str(t["accent_text"]))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(ring, 1.5))
            p.drawRoundedRect(rect.adjusted(1.25, 1.25, -1.25, -1.25), 3, 3)
        p.end()


class IconButton(QAbstractButton):
    """Square / custom-sized icon button with a subtle hover surface."""

    def __init__(
        self,
        icon_name: str,
        theme,
        *,
        tooltip: str = "",
        size: int = 32,
        width: int | None = None,
        height: int | None = None,
        icon_size: int = 18,
        checkable: bool = False,
        parent=None,
        object_name: str = "",
        accessible_name: str | None = None,
        color_role: str = "text",
        hover_role: str = "subtle_hover",
        radius: int = 4,
    ) -> None:
        super().__init__(parent)
        self.theme = theme
        self.icon_name = icon_name
        self._icon_size = icon_size
        self._hovered = False
        self._color_role = color_role
        self._hover_role = hover_role
        self._radius = radius
        self._down = False
        self.setFixedSize(width or size, height or size)
        self.setCheckable(checkable)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        if tooltip:
            self.setToolTip(tooltip)
        self.setAccessibleName(accessible_name or tooltip or icon_name)
        if object_name:
            self.setObjectName(object_name)

    def set_icon_name(self, name: str) -> None:
        self.icon_name = name
        self.update()

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self.update()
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
        enabled = self.isEnabled()
        rect = QRectF(self.rect())
        active = self._hovered or (self.isCheckable() and self.isChecked())
        if active and enabled:
            bg = QColor(str(t["control_pressed"] if self._down and self._hovered else t[self._hover_role]))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(bg)
            p.drawRoundedRect(rect.adjusted(1, 1, -1, -1), self._radius, self._radius)
        if not enabled:
            color = QColor(str(t["disabled"]))
        elif self.isCheckable() and self.isChecked():
            color = QColor(str(t["accent_text"]))
        else:
            color = QColor(str(t[self._color_role]))
        size = self._icon_size
        target = QRectF((rect.width() - size) / 2.0, (rect.height() - size) / 2.0, size, size)
        draw_icon(p, self.icon_name, target, color)
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(str(t["accent_text"])), 1.5))
            p.drawRoundedRect(rect.adjusted(1.5, 1.5, -1.5, -1.5), self._radius, self._radius)
        p.end()


class FluentToggle(QAbstractButton):
    def __init__(self, theme, checked: bool = False, *, accessible_name: str = "", parent=None, object_name: str = "") -> None:
        super().__init__(parent)
        self.theme = theme
        self._offset = 1.0 if checked else 0.0
        self._hovered = False
        self.setCheckable(True)
        self.setChecked(checked)
        self.setFixedSize(44, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setAccessibleName(accessible_name)
        if object_name:
            self.setObjectName(object_name)
        self._anim = QPropertyAnimation(self, b"offset", self)
        self._anim.setDuration(150)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._animate)

    def _get_offset(self) -> float:
        return self._offset

    def _set_offset(self, value: float) -> None:
        self._offset = float(value)
        self.update()

    offset = Property(float, _get_offset, _set_offset)

    def _animate(self, checked: bool) -> None:
        target = 1.0 if checked else 0.0
        self._anim.stop()
        if not motion_enabled():
            self._offset = target
            self.update()
            return
        self._anim.setStartValue(self._offset)
        self._anim.setEndValue(target)
        self._anim.start()

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:
        t = self.theme.tokens
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        enabled = self.isEnabled()
        pill = QRectF(2, 2, 40, 20)
        off_border = QColor(str(t["toggle_off_border"]))
        if self._hovered and enabled and self._offset < 0.5:
            off_border = QColor(str(t["text"]))
        if not enabled:
            off_border.setAlpha(120)
        off_opacity = max(0.0, 1.0 - self._offset)
        if off_opacity > 0.01:
            col = QColor(off_border)
            col.setAlpha(int(col.alpha() * off_opacity))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(col, 1.4))
            p.drawRoundedRect(pill.adjusted(0.7, 0.7, -0.7, -0.7), 9.2, 9.2)
        on_opacity = self._offset
        if on_opacity > 0.01:
            on_col = QColor(str(t["accent_hover"] if self._hovered and enabled else t["toggle_on"]))
            if not enabled:
                on_col = QColor(str(t["control"]))
            on_col.setAlpha(int(255 * on_opacity))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(on_col)
            p.drawRoundedRect(pill, 10, 10)
        # knob
        left_x = pill.left() + 10.0
        right_x = pill.right() - 10.0
        kx = left_x + (right_x - left_x) * self._offset
        ky = pill.center().y()
        kr = 5.6 + 0.6 * self._offset
        off_knob = QColor(str(t["toggle_off_knob"]))
        on_knob = QColor(str(t["on_accent"] if self.theme.is_dark else t["toggle_on_knob"]))
        mixed = QColor(
            int(off_knob.red() + (on_knob.red() - off_knob.red()) * self._offset),
            int(off_knob.green() + (on_knob.green() - off_knob.green()) * self._offset),
            int(off_knob.blue() + (on_knob.blue() - off_knob.blue()) * self._offset),
        )
        if not enabled:
            mixed.setAlpha(140)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(mixed)
        p.drawEllipse(QPointF(kx, ky), kr, kr)
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(str(t["accent_text"])), 1.5))
            p.drawRoundedRect(pill.adjusted(-1.2, -1.2, 1.2, 1.2), 11, 11)
        p.end()


class FluentCheckBox(QAbstractButton):
    def __init__(self, text: str, theme, checked: bool = False, *, accessible_name: str = "", parent=None, object_name: str = "") -> None:
        super().__init__(parent)
        self.theme = theme
        self._hovered = False
        self.setText(text)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setFixedHeight(28)
        self.setAccessibleName(accessible_name or text)
        if object_name:
            self.setObjectName(object_name)
        self._update_width()

    def _font(self) -> QFont:
        f = QFont()
        f.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Arial"])
        f.setPixelSize(14)
        return f

    def _update_width(self) -> None:
        fm = QFontMetricsF(self._font())
        self.setFixedWidth(int(math.ceil(fm.horizontalAdvance(self.text()))) + 32)

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:
        t = self.theme.tokens
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        enabled = self.isEnabled()
        box = QRectF(2, (self.height() - 20) / 2.0, 20, 20)
        if self.isChecked():
            fill = QColor(str(t["accent_hover"] if self._hovered and enabled else t["accent"]))
            if not enabled:
                fill = QColor(str(t["control"]))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(fill)
            p.drawRoundedRect(box, 4, 4)
            draw_icon(p, "check", box.adjusted(4, 4, -4, -4), QColor(str(t["on_accent"] if enabled else t["disabled"])))
        else:
            pen_col = QColor(str(t["secondary"]))
            if self._hovered and enabled:
                pen_col = QColor(str(t["text"]))
            if not enabled:
                pen_col = QColor(str(t["disabled"]))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(pen_col, 1.4))
            p.drawRoundedRect(box.adjusted(0.7, 0.7, -0.7, -0.7), 3.4, 3.4)
        f = self._font()
        p.setFont(f)
        p.setPen(QColor(str(t["text"] if enabled else t["disabled"])))
        p.drawText(QRectF(30, 0, self.width() - 30, self.height()), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.text())
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(str(t["accent_text"])), 1.5))
            p.drawRoundedRect(box.adjusted(-2.5, -2.5, 2.5, 2.5), 5, 5)
        p.end()


class DayChip(QAbstractButton):
    def __init__(self, text: str, theme, *, accessible_name: str = "", parent=None, object_name: str = "") -> None:
        super().__init__(parent)
        self.theme = theme
        self._hovered = False
        self.setText(text)
        self.setCheckable(True)
        self.setFixedSize(30, 30)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setAccessibleName(accessible_name or text)
        if object_name:
            self.setObjectName(object_name)

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:
        t = self.theme.tokens
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        circle = QRectF(1.5, 1.5, 27, 27)
        if self.isChecked():
            bg = QColor(str(t["accent_hover"] if self._hovered else t["accent"]))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(bg)
            p.drawEllipse(circle)
            fg = QColor(str(t["on_accent"]))
        else:
            if self._hovered:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(str(t["accent_soft"])))
                p.drawEllipse(circle)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(str(t["accent_text"])), 1.25))
            p.drawEllipse(circle.adjusted(0.6, 0.6, -0.6, -0.6))
            fg = QColor(str(t["accent_text"]))
        f = QFont()
        f.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Arial"])
        f.setPixelSize(11)
        f.setWeight(QFont.Weight.DemiBold if self.isChecked() else QFont.Weight.Medium)
        p.setFont(f)
        p.setPen(fg)
        p.drawText(QRectF(self.rect()), Qt.AlignmentFlag.AlignCenter, self.text())
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(str(t["text_strong"])), 1.2))
            p.drawEllipse(circle.adjusted(-0.4, -0.4, 0.4, 0.4))
        p.end()


# --------------------------------------------------------------------------- select
class SelectBox(QWidget):
    value_changed = Signal(str)

    def __init__(
        self,
        options: Iterable[str],
        theme,
        *,
        value: str | None = None,
        leading_icon: str | None = None,
        accessible_name: str = "",
        object_name: str = "",
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.theme = theme
        self.options = [str(o) for o in options]
        self.leading_icon = leading_icon
        self.value = value if value in self.options else (self.options[0] if self.options else "")
        self._hovered = False
        self._menu_open = False
        self._menu: QMenu | None = None
        self.setFixedHeight(32)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setAccessibleName(accessible_name or "Select option")
        if object_name:
            self.setObjectName(object_name)

    def sizeHint(self) -> QSize:
        f = QFont()
        f.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Arial"])
        f.setPixelSize(14)
        fm = QFontMetricsF(f)
        longest = max((fm.horizontalAdvance(o) for o in self.options), default=80)
        extra = 16 + (24 if self.leading_icon else 0) + 26 + 10
        return QSize(int(math.ceil(longest)) + extra, 32)

    def minimumSizeHint(self) -> QSize:
        return QSize(96, 32)

    def set_options(self, options: Iterable[str], value: str | None = None) -> None:
        self.options = [str(o) for o in options]
        if value is not None and value in self.options:
            self.value = value
        elif self.value not in self.options:
            self.value = self.options[0] if self.options else ""
        self.updateGeometry()
        self.update()

    def set_value(self, value: str, emit: bool = False) -> bool:
        if value not in self.options:
            return False
        changed = value != self.value
        self.value = value
        self.update()
        if changed and emit:
            self.value_changed.emit(value)
        return True

    def _step(self, delta: int) -> None:
        if not self.options:
            return
        idx = (self.options.index(self.value) + delta) % len(self.options)
        new = self.options[idx]
        if new != self.value:
            self.value = new
            self.update()
            self.value_changed.emit(new)

    def _choose(self, option: str) -> None:
        if option in self.options and option != self.value:
            self.value = option
            self.update()
            self.value_changed.emit(option)

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton) and self.rect().contains(event.position().toPoint()):
            self.open_menu()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def open_menu(self) -> QMenu:
        menu = QMenu(self)
        f = QFont()
        f.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Arial"])
        f.setPixelSize(14)
        menu.setFont(f)
        for opt in self.options:
            text = ("\u2713  " if opt == self.value else "    ") + opt
            action = menu.addAction(text)
            action.triggered.connect(lambda checked=False, o=opt: self._choose(o))
        menu.aboutToHide.connect(self._menu_hidden)
        self._menu = menu
        self._menu_open = True
        self.update()
        menu.popup(self.mapToGlobal(QPoint(0, self.height() + 2)))
        return menu

    def _menu_hidden(self) -> None:
        self._menu_open = False
        self.update()

    def keyPressEvent(self, event) -> None:
        key = event.key()
        if key in (Qt.Key.Key_Down, Qt.Key.Key_Up):
            self._step(1 if key == Qt.Key.Key_Down else -1)
            event.accept()
            return
        if key in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.open_menu()
            event.accept()
            return
        super().keyPressEvent(event)

    def wheelEvent(self, event) -> None:
        if event.angleDelta().y() != 0:
            self._step(1 if event.angleDelta().y() > 0 else -1)
        event.accept()

    def paintEvent(self, event) -> None:
        t = self.theme.tokens
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        enabled = self.isEnabled()
        rect = QRectF(self.rect())
        bg = QColor(str(t["control_pressed"] if self._menu_open else (t["control_hover"] if self._hovered and enabled else t["control"])))
        if not enabled:
            bg = QColor(str(t["control"]))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(rect, 4, 4)
        x = 12.0
        cy = rect.center().y()
        if self.leading_icon:
            draw_icon(p, self.leading_icon, QRectF(x, cy - 8, 16, 16), QColor(str(t["text"] if enabled else t["disabled"])))
            x += 24
        f = QFont()
        f.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Arial"])
        f.setPixelSize(14)
        p.setFont(f)
        p.setPen(QColor(str(t["text"] if enabled else t["disabled"])))
        text_rect = QRectF(x, 0, rect.width() - x - 34, rect.height())
        fm = QFontMetricsF(f)
        shown = fm.elidedText(self.value, Qt.TextElideMode.ElideRight, text_rect.width())
        p.drawText(text_rect, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), shown)
        draw_icon(p, "chevron_down", QRectF(rect.width() - 27, cy - 7, 14, 14), QColor(str(t["secondary"] if enabled else t["disabled"])))
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(str(t["accent_text"])), 1.3))
            p.drawRoundedRect(rect.adjusted(0.8, 0.8, -0.8, -0.8), 4, 4)
        p.end()


# --------------------------------------------------------------------------- wheel picker
class WheelPicker(QWidget):
    """Three-column wheel time picker used by the alarm and timer editors."""

    value_changed = Signal()

    def __init__(
        self,
        columns: list[list[str]],
        theme,
        *,
        values: list[int] | None = None,
        accessible_name: str = "Time picker",
        object_name: str = "",
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.theme = theme
        self.columns = columns
        self.uniform = False
        if values is None:
            values = [0, 0, 0]
        self.values = [int(v) % len(self.columns[i]) for i, v in enumerate(values)]
        self.selected = 0
        self._hover_zone: tuple[str, int] | None = None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumSize(260, 152)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAccessibleName(accessible_name)
        self.setAccessibleDescription("Use the up and down arrow keys or the mouse wheel to change the selected value. Left and right switch columns.")
        if object_name:
            self.setObjectName(object_name)
        self._hold_delay = QTimer(self)
        self._hold_delay.setSingleShot(True)
        self._hold_delay.setInterval(380)
        self._hold_delay.timeout.connect(self._begin_repeat)
        self._repeat = QTimer(self)
        self._repeat.setInterval(70)
        self._repeat.timeout.connect(self._repeat_step)
        self._pending_hold: tuple[int, int] | None = None
        self._repeat_step_value: tuple[int, int] | None = None

    def sizeHint(self) -> QSize:
        return QSize(300, 152)

    @property
    def col_w(self) -> float:
        return self.width() / 3.0

    def col_at(self, x: float) -> int:
        return max(0, min(2, int(x // max(1.0, self.col_w))))

    def value_text(self) -> str:
        parts = [self.columns[i][self.values[i]] for i in range(3)]
        if len(parts) == 3 and parts[2] in ("AM", "PM"):
            return f"{parts[0]}:{parts[1]} {parts[2]}"
        return ":".join(parts)

    def set_values(self, values: list[int], emit: bool = False) -> None:
        changed = False
        for i, v in enumerate(values[:3]):
            nv = int(v) % len(self.columns[i])
            if nv != self.values[i]:
                self.values[i] = nv
                changed = True
        self.setAccessibleDescription(self.value_text())
        self.update()
        if changed and emit:
            self.value_changed.emit()

    def step_column(self, col: int, delta: int, emit: bool = True) -> None:
        col = max(0, min(2, col))
        self.selected = col
        self.values[col] = (self.values[col] + delta) % len(self.columns[col])
        self.update()
        if emit:
            self.value_changed.emit()

    def _hit(self, pos: QPointF) -> tuple[str, int] | None:
        col = self.col_at(pos.x())
        y = pos.y()
        if y <= 34:
            return ("up", col)
        if y >= 122:
            return ("down", col)
        if 34 < y < 118:
            return ("select", col)
        return None

    def _stop_hold(self) -> None:
        self._hold_delay.stop()
        self._repeat.stop()
        self._pending_hold = None
        self._repeat_step_value = None

    def _begin_repeat(self) -> None:
        if self._pending_hold is not None:
            self._repeat_step_value = self._pending_hold
            self._repeat.start()

    def _repeat_step(self) -> None:
        if self._repeat_step_value is not None:
            col, delta = self._repeat_step_value
            self.step_column(col, delta)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position()
            hit = self._hit(pos)
            self.setFocus(Qt.FocusReason.MouseFocusReason)
            if hit is not None:
                kind, col = hit
                if kind in ("up", "down"):
                    delta = -1 if kind == "up" else 1
                    self.step_column(col, delta)
                    self._pending_hold = (col, delta)
                    self._stop_hold()
                    self._pending_hold = (col, delta)
                    self._hold_delay.start()
                else:
                    self.selected = col
                    self.update()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._stop_hold()
        super().mouseReleaseEvent(event)

    def mouseMoveEvent(self, event) -> None:
        hit = self._hit(event.position())
        hover = hit if hit and hit[0] in ("up", "down") else None
        if hover != self._hover_zone:
            self._hover_zone = hover
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover_zone = None
        self.update()
        super().leaveEvent(event)

    def hideEvent(self, event) -> None:
        self._stop_hold()
        super().hideEvent(event)

    def focusOutEvent(self, event) -> None:
        self._stop_hold()
        super().focusOutEvent(event)

    def wheelEvent(self, event) -> None:
        dy = event.angleDelta().y()
        if dy != 0:
            col = self.col_at(event.position().x())
            self.step_column(col, 1 if dy > 0 else -1)
        event.accept()

    def keyPressEvent(self, event) -> None:
        key = event.key()
        if key in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            self.selected = (self.selected + (1 if key == Qt.Key.Key_Right else -1)) % 3
            self.update()
            event.accept()
            return
        if key == Qt.Key.Key_Up:
            self.step_column(self.selected, 1)
            event.accept()
            return
        if key == Qt.Key.Key_Down:
            self.step_column(self.selected, -1)
            event.accept()
            return
        if key in (Qt.Key.Key_PageUp, Qt.Key.Key_PageDown):
            self.step_column(self.selected, 5 if key == Qt.Key.Key_PageUp else -5)
            event.accept()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event) -> None:
        t = self.theme.tokens
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        col_w = w / 3.0
        cy_values = 67.0
        # separators
        sep_font = display_font(30, QFont.Weight.DemiBold)
        p.setFont(sep_font)
        p.setPen(QColor(str(t["secondary"])))
        for i in (1, 2):
            p.drawText(QRectF(col_w * i - 8, cy_values - 30, 16, 52), Qt.AlignmentFlag.AlignCenter, ":")
        # chevrons
        for i in range(3):
            cx = col_w * (i + 0.5)
            for kind, y0 in (("up", 8.0), ("down", 126.0)):
                hovered = self._hover_zone == (kind, i)
                color = QColor(str(t["accent_text"] if hovered else t["secondary"]))
                draw_icon(p, "chevron_up" if kind == "up" else "chevron_down", QRectF(cx - 8, y0, 16, 16), color)
        # selected outline
        sx = col_w * self.selected + 8
        sel_rect = QRectF(sx, 33, col_w - 16, 66)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(str(t["text_strong"])), 2.0))
        p.drawRoundedRect(sel_rect, 3, 3)
        # values
        for i in range(3):
            text = self.columns[i][self.values[i]]
            size = 32 if len(text) > 2 else 36
            f = display_font(size, QFont.Weight.DemiBold)
            p.setFont(f)
            p.setPen(QColor(str(t["text_strong"] if i == self.selected else t["tertiary"])))
            p.drawText(QRectF(col_w * i, 33, col_w, 66), Qt.AlignmentFlag.AlignCenter, text)
        # accent underline
        pen_w = 3.0 if self.hasFocus() else 2.0
        p.setPen(QPen(QColor(str(t["accent"])), pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(10, 115), QPointF(w - 10, 115))
        p.end()


# --------------------------------------------------------------------------- number box / stepper
class NumberBox(QWidget):
    value_changed = Signal(int)

    def __init__(
        self,
        theme,
        minimum: int,
        maximum: int,
        value: int,
        *,
        step: int = 1,
        unit: str = "mins",
        accessible_name: str = "Minutes",
        object_name: str = "number-box",
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.theme = theme
        self.minimum = int(minimum)
        self.maximum = int(maximum)
        self.step = int(step)
        self._value = max(self.minimum, min(self.maximum, int(value)))
        self._unit_text = unit
        self.setFixedSize(176, 88)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(accessible_name)
        if object_name:
            self.setObjectName(object_name)
        self.edit = QLineEdit(self)
        self.edit.setProperty("role", "numberEdit")
        self.edit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.edit.setValidator(QIntValidator(self.minimum, self.maximum, self.edit))
        self.edit.setMaxLength(len(str(self.maximum)))
        self.edit.setText(str(self._value))
        f = display_font(36, QFont.Weight.Normal)
        self.edit.setFont(f)
        self.edit.setAccessibleName(accessible_name)
        self.edit.setObjectName(f"{object_name}-edit")
        self.edit.setStyleSheet("background: transparent; border: none; padding: 0;")
        self.edit.installEventFilter(self)
        self.edit.editingFinished.connect(self._commit_text)
        self.unit_label = label(unit, "caption", align=Qt.AlignmentFlag.AlignCenter, parent=self)
        self.unit_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.up = IconButton("chevron_up", theme, size=40, height=44, icon_size=15, parent=self, object_name=f"{object_name}-up", accessible_name=f"Increase {accessible_name}", hover_role="control_hover")
        self.down = IconButton("chevron_down", theme, size=40, height=44, icon_size=15, parent=self, object_name=f"{object_name}-down", accessible_name=f"Decrease {accessible_name}", hover_role="control_hover")
        self.up.clicked.connect(lambda: self._nudge(1))
        self.down.clicked.connect(lambda: self._nudge(-1))
        self._layout_children()

    def _layout_children(self) -> None:
        w, h = self.width(), self.height()
        self.edit.setGeometry(0, 5, w - 40, 50)
        self.unit_label.setGeometry(0, 54, w - 40, 22)
        self.up.setGeometry(w - 40, 0, 40, 44)
        self.down.setGeometry(w - 40, 44, 40, 44)

    def resizeEvent(self, event) -> None:
        self._layout_children()
        super().resizeEvent(event)

    def value(self) -> int:
        return self._value

    def _set_internal(self, new: int) -> bool:
        new = max(self.minimum, min(self.maximum, int(new)))
        changed = new != self._value
        self._value = new
        self.edit.setText(str(new))
        self.update()
        return changed

    def set_value(self, value: int, emit: bool = False) -> None:
        if self._set_internal(value) and emit:
            self.value_changed.emit(self._value)

    def _parse_text(self) -> int | None:
        text = self.edit.text().strip()
        try:
            n = int(text)
        except ValueError:
            return None
        if n < self.minimum or n > self.maximum:
            return None
        return n

    def _commit_text(self) -> None:
        parsed = self._parse_text()
        if parsed is None:
            # clamp numeric out-of-range input, otherwise restore last valid value
            text = self.edit.text().strip()
            try:
                parsed = max(self.minimum, min(self.maximum, int(text)))
            except ValueError:
                parsed = self._value
        if self._set_internal(parsed):
            self.value_changed.emit(self._value)

    def _nudge(self, direction: int) -> None:
        parsed = self._parse_text()
        base = self._value if parsed is None else parsed
        if self._set_internal(base + direction * self.step):
            self.value_changed.emit(self._value)
        self.edit.setFocus(Qt.FocusReason.OtherFocusReason)

    def eventFilter(self, obj, event) -> bool:
        if obj is self.edit:
            if event.type() == QEvent.Type.FocusIn:
                QTimer.singleShot(0, self.edit.selectAll)
            elif event.type() == QEvent.Type.KeyPress:
                key = event.key()
                if key == Qt.Key.Key_Up:
                    self._nudge(1)
                    return True
                if key == Qt.Key.Key_Down:
                    self._nudge(-1)
                    return True
                if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                    # Commit even when the validator marks out-of-range text as
                    # intermediate; QLineEdit otherwise skips editingFinished.
                    self._commit_text()
                    return True
                if key == Qt.Key.Key_Escape:
                    self.edit.setText(str(self._value))
                    self.edit.deselect()
                    return True
        return super().eventFilter(obj, event)

    def mousePressEvent(self, event) -> None:
        self.edit.setFocus(Qt.FocusReason.MouseFocusReason)
        super().mousePressEvent(event)

    def wheelEvent(self, event) -> None:
        if self.edit.hasFocus():
            super().wheelEvent(event)
            return
        dy = event.angleDelta().y()
        if dy != 0:
            parsed = self._parse_text()
            base = self._value if parsed is None else parsed
            if self._set_internal(base + (self.step if dy > 0 else -self.step)):
                self.value_changed.emit(self._value)
        event.accept()

    def paintEvent(self, event) -> None:
        t = self.theme.tokens
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0, 0, self.width(), self.height() - 2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(str(t["control"])))
        p.drawRoundedRect(rect, 4, 4)
        focused = self.edit.hasFocus() or self.hasFocus()
        p.setPen(QPen(QColor(str(t["accent"] if focused else t["control_hover"])), 2.0))
        p.drawLine(QPointF(0, self.height() - 1), QPointF(self.width(), self.height() - 1))
        p.end()


class Stepper(QWidget):
    value_changed = Signal(int)

    def __init__(
        self,
        theme,
        minimum: int,
        maximum: int,
        value: int,
        *,
        step: int = 1,
        suffix: str = "",
        value_width: int = 64,
        accessible_name: str = "Value",
        object_name: str = "stepper",
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.theme = theme
        self.minimum = int(minimum)
        self.maximum = int(maximum)
        self.step = int(step)
        self.suffix = suffix
        self._value = max(self.minimum, min(self.maximum, int(value)))
        self._value_width = value_width
        self.setFixedSize(32 + value_width + 32, 34)
        self.setAccessibleName(accessible_name)
        if object_name:
            self.setObjectName(object_name)
        self.minus = IconButton("minus", theme, size=32, height=34, icon_size=14, parent=self, object_name=f"{object_name}-minus", accessible_name=f"Decrease {accessible_name}", hover_role="subtle_hover")
        self.plus = IconButton("plus", theme, size=32, height=34, icon_size=14, parent=self, object_name=f"{object_name}-plus", accessible_name=f"Increase {accessible_name}", hover_role="subtle_hover")
        self.value_label = label("", "body", align=Qt.AlignmentFlag.AlignCenter, parent=self)
        self.value_label.setGeometry(32, 0, value_width, 34)
        self.value_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.minus.move(0, 0)
        self.plus.move(32 + value_width, 0)
        self.minus.clicked.connect(lambda: self.step_by(-1))
        self.plus.clicked.connect(lambda: self.step_by(1))
        self._refresh()

    def value(self) -> int:
        return self._value

    def _display(self) -> str:
        if self.suffix == "min":
            return f"{self._value} min"
        return f"{self._value}{self.suffix}"

    def _refresh(self) -> None:
        self.value_label.setText(self._display())
        self.minus.setEnabled(self._value > self.minimum)
        self.plus.setEnabled(self._value < self.maximum)
        self.setAccessibleName(f"{self.accessibleName().split(':')[0]}: {self._display()}")
        self.update()

    def set_range(self, minimum: int, maximum: int) -> None:
        self.minimum = int(minimum)
        self.maximum = int(maximum)
        if self._value < self.minimum:
            self._value = self.minimum
        if self._value > self.maximum:
            self._value = self.maximum
        self._refresh()

    def set_value(self, value: int, emit: bool = False) -> None:
        value = max(self.minimum, min(self.maximum, int(value)))
        changed = value != self._value
        self._value = value
        self._refresh()
        if changed and emit:
            self.value_changed.emit(value)

    def step_by(self, delta: int) -> bool:
        new = max(self.minimum, min(self.maximum, self._value + delta * self.step))
        if new == self._value:
            return False
        self._value = new
        self._refresh()
        self.value_changed.emit(new)
        return True

    def paintEvent(self, event) -> None:
        t = self.theme.tokens
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(str(t["control"])))
        p.drawRoundedRect(QRectF(self.rect()), 4, 4)
        p.end()


# --------------------------------------------------------------------------- rings
class ProgressRing(QWidget):
    def __init__(self, theme, diameter: int = 224, thickness: int = 14, *, color_key: str = "accent", parent=None) -> None:
        super().__init__(parent)
        self.theme = theme
        self.thickness = thickness
        self.color_key = color_key
        self.track_key = "ring_track"
        self._progress = 0.0
        self.setFixedSize(diameter, diameter)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def set_progress(self, progress: float) -> None:
        progress = max(0.0, min(1.0, float(progress)))
        if abs(progress - self._progress) > 1e-5:
            self._progress = progress
            self.update()

    def progress(self) -> float:
        return self._progress

    def set_color_key(self, key: str) -> None:
        if key != self.color_key:
            self.color_key = key
            self.update()

    def _paint_ring(self, p: QPainter) -> None:
        t = self.theme.tokens
        m = self.thickness / 2.0 + 1.0
        rect = QRectF(m, m, self.width() - 2 * m, self.height() - 2 * m)
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(str(t[self.track_key])), self.thickness, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        p.drawEllipse(rect)
        prog = max(0.0, min(1.0, self._progress))
        if prog > 0.0005:
            p.setPen(QPen(QColor(str(t[self.color_key])), self.thickness, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap if prog < 0.999 else Qt.PenCapStyle.FlatCap))
            p.drawArc(rect, 90 * 16, int(-round(prog * 360 * 16)))
        p.restore()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        self._paint_ring(p)
        p.end()


class GoalRing(ProgressRing):
    def __init__(self, theme, parent=None) -> None:
        super().__init__(theme, diameter=208, thickness=14, parent=parent)
        self._value_text = "1"
        self._unit_text = "hour"
        self.setAccessibleName("Daily goal")

    def update_stats(self, goal_minutes: int, progress: float) -> None:
        from services.focus_service import goal_display

        value, unit = goal_display(goal_minutes)
        self._value_text, self._unit_text = value, unit
        self.setAccessibleName(f"Daily goal {value} {unit}: {int(round(progress * 100))}% complete")
        self.set_progress(progress)

    def paintEvent(self, event) -> None:
        t = self.theme.tokens
        p = QPainter(self)
        self._paint_ring(p)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        cx, cy = self.width() / 2.0, self.height() / 2.0
        f1 = QFont()
        f1.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Arial"])
        f1.setPixelSize(13)
        p.setFont(f1)
        p.setPen(QColor(str(t["text"])))
        p.drawText(QRectF(0, cy - 48, self.width(), 20), Qt.AlignmentFlag.AlignCenter, "Daily goal")
        size = 32 if len(self._value_text) <= 3 else 27
        p.setFont(display_font(size, QFont.Weight.DemiBold))
        p.setPen(QColor(str(t["text_strong"])))
        p.drawText(QRectF(0, cy - 24, self.width(), 42), Qt.AlignmentFlag.AlignCenter, self._value_text)
        f2 = QFont()
        f2.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Arial"])
        f2.setPixelSize(13)
        p.setFont(f2)
        p.setPen(QColor(str(t["secondary"])))
        p.drawText(QRectF(0, cy + 22, self.width(), 20), Qt.AlignmentFlag.AlignCenter, self._unit_text)
        p.end()


# --------------------------------------------------------------------------- layout helpers
class ResponsiveGrid(QWidget):
    """Flow-style grid with equal columns capped at ``max_col`` (like Windows Clock)."""

    def __init__(
        self,
        *,
        min_col: int = 340,
        max_col: int = 372,
        card_height: int = 324,
        h_gap: int = 12,
        v_gap: int = 12,
        margins: tuple[int, int, int, int] = (28, 20, 28, 96),
        empty: QWidget | None = None,
        empty_height: int = 280,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.min_col = min_col
        self.max_col = max_col
        self.card_height = card_height
        self.h_gap = h_gap
        self.v_gap = v_gap
        self.margins = margins
        self.empty_height = empty_height
        self._cards: list[QWidget] = []
        self._empty_widget = empty
        if empty is not None:
            empty.setParent(self)
            empty.hide()
        self._layout = QGridLayout(self)
        self._layout.setContentsMargins(*margins)
        self._layout.setHorizontalSpacing(h_gap)
        self._layout.setVerticalSpacing(v_gap)
        self._layout.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._last_key = None
        self._last_cols = 0
        self._mode: str | None = None
        self._content_height = 0

    def sizeHint(self) -> QSize:
        return QSize(800, max(self._content_height, 200))

    def _clear_grid(self) -> None:
        while self._layout.count():
            item = self._layout.takeAt(0)
            w = item.widget()
            if w is not None and w is not self._empty_widget and w not in self._cards:
                w.setParent(None)

    def set_cards(self, cards: list[QWidget]) -> None:
        self._clear_grid()
        old = list(self._cards)
        self._cards = []
        for w in old:
            w.hide()
            w.setParent(None)
            w.deleteLater()
        self._cards = list(cards)
        for c in self._cards:
            c.setParent(self)
            c.show()
        self._mode = None
        self._last_key = None
        self._relayout(True)

    def cards(self) -> list[QWidget]:
        return list(self._cards)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._relayout(False)

    def _relayout(self, force: bool) -> None:
        left, top, right, bottom = self.margins
        avail = max(80, self.width() - left - right)
        if not self._cards:
            if self._empty_widget is None:
                self._mode = None
                self._content_height = max(200, self.height())
                self.setMinimumHeight(200)
                return
            self._mode = "empty"
            # Fill the viewport so the illustration sits in the optical centre
            # of the page instead of hugging the top edge.
            empty_h = max(self.empty_height, self.height() - top - bottom)
            key = (avail, empty_h)
            if self._last_key == key and not force:
                return
            self._last_key = key
            self._clear_grid()
            self._layout.addWidget(self._empty_widget, 0, 0, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
            self._empty_widget.setFixedSize(avail, empty_h)
            self._empty_widget.show()
            self._content_height = top + empty_h + bottom
            self.setMinimumHeight(self._content_height)
            return
        n = len(self._cards)
        cols_raw = max(1, (avail + self.h_gap) // (self.min_col + self.h_gap))
        cols = min(cols_raw, n)
        col_w = min(self.max_col, max(120, (avail - self.h_gap * (cols - 1)) // cols))
        if col_w < 220 and cols > 1:
            cols = min(n, max(1, (avail + self.h_gap) // (self.min_col + self.h_gap)))
        rows = int(math.ceil(n / cols))
        key = (cols, col_w, n)
        if not force and key == self._last_key and self._mode == "cards":
            return
        was_mode = self._mode
        self._mode = "cards"
        self._last_key = key
        if self._empty_widget is not None:
            self._empty_widget.hide()
        if was_mode != "cards" or force or cols != self._last_cols:
            self._clear_grid()
            for i, card in enumerate(self._cards):
                self._layout.addWidget(card, i // cols, i % cols, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self._last_cols = cols
        for card in self._cards:
            card.setFixedSize(col_w, self.card_height)
        self._content_height = top + rows * self.card_height + (rows - 1) * self.v_gap + bottom
        self.setMinimumHeight(self._content_height)


class EmptyState(QWidget):
    def __init__(self, theme, icon_name: str, title: str, subtitle: str, height: int = 280, parent=None) -> None:
        super().__init__(parent)
        self.setAccessibleName(title)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 16, 24, 48)
        layout.setSpacing(6)
        layout.addStretch(5)
        icon = icon_label(theme, icon_name, 48, "tertiary", self)
        layout.addWidget(icon, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addSpacing(8)
        self.title = label(title, "h2", align=Qt.AlignmentFlag.AlignHCenter, parent=self)
        self.subtitle = label(subtitle, "secondary", wrap=True, align=Qt.AlignmentFlag.AlignHCenter, parent=self)
        layout.addWidget(self.title)
        layout.addWidget(self.subtitle)
        layout.addStretch(6)


class FabBar(QWidget):
    """Bottom-right grouped icon toolbar."""

    edit_clicked = Signal(bool)

    def __init__(self, theme, specs: list[tuple[str, str, str, bool]], parent=None) -> None:
        # specs: (key, icon_name, accessible_name, checkable)
        super().__init__(parent)
        self.theme = theme
        self._specs = specs
        self.buttons: dict[str, IconButton] = {}
        self.setFixedSize(40 * len(specs), 48)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        for i, (key, icon_name, accessible_name, checkable) in enumerate(specs):
            btn = IconButton(
                icon_name,
                theme,
                width=36,
                height=44,
                icon_size=18,
                checkable=checkable,
                parent=self,
                object_name=f"{key}-fab",
                accessible_name=accessible_name,
                hover_role="fab_hover",
                radius=5,
                tooltip=accessible_name,
            )
            btn.move(i * 40 + 2, 2)
            btn.setStyleSheet("background: transparent;")
            self.buttons[key] = btn
            if key == "edit":
                btn.toggled.connect(self.edit_clicked.emit)
        self.setAccessibleName("Actions")

    def set_editing(self, editing: bool) -> None:
        btn = self.buttons.get("edit")
        if btn is not None:
            btn.setChecked(editing)
            btn.set_icon_name("check" if editing else "pencil")
            btn.setToolTip("Done editing" if editing else "Edit")
            base = "Done editing" if editing else "Edit"
            btn.setAccessibleName(base)
            btn.update()

    def paintEvent(self, event) -> None:
        t = self.theme.tokens
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(str(t["fab_border"])), 1))
        p.setBrush(QColor(str(t["fab_bg"])))
        p.drawRoundedRect(rect, 8, 8)
        p.end()


# --------------------------------------------------------------------------- big round button
class RoundButton(QAbstractButton):
    def __init__(
        self,
        icon_name: str,
        theme,
        *,
        diameter: int = 64,
        variant: str = "accent",
        icon_size: int = 24,
        focus_outline: bool = False,
        parent=None,
        object_name: str = "",
        accessible_name: str = "",
    ) -> None:
        super().__init__(parent)
        self.theme = theme
        self.icon_name = icon_name
        self.diameter = diameter
        self.variant = variant
        self._icon_size = icon_size
        self._focus_outline = focus_outline
        self._hovered = False
        self._down = False
        self.setFixedSize(diameter, diameter)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        if object_name:
            self.setObjectName(object_name)
        self.setAccessibleName(accessible_name or icon_name)

    def set_icon_name(self, name: str) -> None:
        self.icon_name = name
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(self.diameter, self.diameter)

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self.update()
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
        enabled = self.isEnabled()
        outer = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        inset = 0.0
        if enabled and self.variant == "accent":
            if self._focus_outline:
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor(str(t["timer_active"])), 2.0))
                p.drawEllipse(outer)
                inset = 3.0
                bg = QColor(str(t["accent_pressed"] if self._down else (t["accent_hover"] if self._hovered else t["accent"])))
                fg = QColor(str(t["on_accent"]))
            else:
                bg = QColor(str(t["accent_pressed"] if self._down else (t["accent_hover"] if self._hovered else t["accent"])))
                fg = QColor(str(t["on_accent"]))
        elif enabled:
            bg = QColor(str(t["control_pressed"] if self._down else (t["control_hover"] if self._hovered else t["reset_bg"])))
            fg = QColor(str(t["text"] if self._hovered else t["reset_icon"]))
        else:
            bg = QColor(str(t["control"] if self.variant == "accent" and self.theme.is_dark else t["reset_bg"]))
            if self.variant == "accent":
                bg = QColor(str(t["control"]))
            fg = QColor(str(t["reset_disabled"]))
        circle = outer.adjusted(inset, inset, -inset, -inset)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawEllipse(circle)
        if enabled and self.variant != "accent":
            p.setBrush(Qt.BrushStyle.NoBrush)
            border = QColor(str(t["reset_hover"]))
            border.setAlpha(150 if self.theme.is_dark else 255)
            p.setPen(QPen(border, 1.0))
            p.drawEllipse(circle.adjusted(0.5, 0.5, -0.5, -0.5))
        ic = self._icon_size
        # Optically centre the play triangle (it leans right inside a 24px viewBox).
        dx = 1.5 if self.icon_name == "play" else 0.0
        target = QRectF(circle.center().x() - ic / 2.0 + dx, circle.center().y() - ic / 2.0, ic, ic)
        draw_icon(p, self.icon_name, target, fg)
        if self.hasFocus() and not (self.variant == "accent" and self._focus_outline):
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(str(t["accent_text"])), 1.6))
            p.drawEllipse(outer.adjusted(-0.5, -0.5, 0.5, 0.5))
        elif self.hasFocus() and self.variant == "accent" and enabled and not self._focus_outline:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(str(t["accent_text"])), 1.6))
            p.drawEllipse(outer)
        p.end()


# --------------------------------------------------------------------------- overlay host
class FlyoutCard(QFrame):
    """Base class for overlay cards; clicks inside the card never hit the scrim."""

    def __init__(self, theme, parent=None, object_name: str = "") -> None:
        super().__init__(parent)
        self.theme = theme
        self.setProperty("role", "flyout")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        if object_name:
            self.setObjectName(object_name)
        self.overlay_host: OverlayHost | None = None

    def mousePressEvent(self, event) -> None:
        event.accept()

    def mouseReleaseEvent(self, event) -> None:
        event.accept()

    def mouseDoubleClickEvent(self, event) -> None:
        event.accept()


class OverlayHost(QWidget):
    """In-window modal scrim + centred flyout with fade and slide animations."""

    def __init__(self, parent: QWidget, theme) -> None:
        super().__init__(parent)
        self.theme = theme
        self._card: QWidget | None = None
        self._dismissible = True
        self._on_close: Callable[[], None] | None = None
        self._closing = False
        self._active = False
        self._fade = 0.0
        self._target_pos = QPoint(0, 0)
        self._scrim_anim = QPropertyAnimation(self, b"fade", self)
        self._scrim_anim.setDuration(150)
        self._card_anim = QPropertyAnimation(self, b"cardPos", self)
        self._card_anim.setDuration(230)
        self._card_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._scrim_anim.finished.connect(self._on_anim_finished)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.hide()

    # properties for animation
    def _get_fade(self) -> float:
        return self._fade

    def _set_fade(self, value: float) -> None:
        self._fade = float(value)
        self.update()

    fade = Property(float, _get_fade, _set_fade)

    def _get_card_pos(self) -> QPoint:
        return self._card.pos() if self._card is not None else QPoint(0, 0)

    def _set_card_pos(self, pos: QPoint) -> None:
        if self._card is not None:
            self._card.move(pos)

    cardPos = Property(QPoint, _get_card_pos, _set_card_pos)

    @property
    def card(self) -> QWidget | None:
        return self._card

    @property
    def is_open(self) -> bool:
        return self._active and not self._closing

    @property
    def dismissible(self) -> bool:
        return self._dismissible

    def _center_for(self, card: QWidget) -> QPoint:
        w, h = card.width(), card.height()
        return QPoint(max(0, (self.width() - w) // 2), max(0, (self.height() - h) // 2))

    def show_overlay(self, card: QWidget, *, dismissible: bool = True, on_close: Callable[[], None] | None = None) -> None:
        if self._active and self._card is not None:
            # finish the previous overlay immediately (without invoking its callback twice)
            self._immediate_close(invoke=False)
        self._card = card
        self._dismissible = dismissible
        self._on_close = on_close
        self._closing = False
        self._active = True
        card.setParent(self)
        if hasattr(card, "overlay_host"):
            card.overlay_host = self
        if isinstance(card, FlyoutCard):
            shadow = QGraphicsDropShadowEffect(card)
            shadow.setBlurRadius(44)
            shadow.setOffset(0, 12)
            shadow.setColor(QColor(0, 0, 0, 150 if self.theme.is_dark else 95))
            card.setGraphicsEffect(shadow)
        card.show()
        card.raise_()
        card.adjustSize()
        self.setGeometry(self.parentWidget().rect())
        self.show()
        self.raise_()
        final = self._center_for(card)
        self._target_pos = final
        self._fade = 0.0
        if motion_enabled():
            card.move(final + QPoint(0, 12))
            self._scrim_anim.stop()
            self._scrim_anim.setDuration(140)
            self._scrim_anim.setStartValue(0.0)
            self._scrim_anim.setEndValue(1.0)
            self._scrim_anim.start()
            self._card_anim.stop()
            self._card_anim.setDuration(230)
            self._card_anim.setStartValue(final + QPoint(0, 12))
            self._card_anim.setEndValue(final)
            self._card_anim.start()
        else:
            self._fade = 1.0
            card.move(final)
        self.setFocus(Qt.FocusReason.OtherFocusReason)
        self._focus_initial(card)
        self.update()

    def _focus_initial(self, card: QWidget) -> None:
        for edit in card.findChildren(QLineEdit):
            if edit.isVisible() and edit.isEnabled():
                edit.setFocus(Qt.FocusReason.OtherFocusReason)
                QTimer.singleShot(0, edit.selectAll)
                return
        for btn in card.findChildren(QAbstractButton):
            if btn.isVisible() and btn.isEnabled() and not isinstance(btn, IconButton):
                btn.setFocus(Qt.FocusReason.OtherFocusReason)
                return
        card.setFocus(Qt.FocusReason.OtherFocusReason)

    def recenter(self) -> None:
        """Recompute the card size and keep it centred (used when a card grows)."""
        card = self._card
        if card is None or self._closing:
            return
        card.adjustSize()
        final = self._center_for(card)
        self._target_pos = final
        if not motion_enabled() or self._card_anim.state() != QPropertyAnimation.State.Running:
            card.move(final)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._card is not None and self._active:
            card = self._card
            card.adjustSize()
            final = self._center_for(card)
            self._target_pos = final
            if self._card_anim.state() != QPropertyAnimation.State.Running:
                card.move(final)

    def close_overlay(self) -> None:
        if not self._active or self._closing:
            return
        self._closing = True
        self._card_anim.stop()
        if motion_enabled():
            self._scrim_anim.stop()
            self._scrim_anim.setDuration(110)
            self._scrim_anim.setStartValue(self._fade)
            self._scrim_anim.setEndValue(0.0)
            self._scrim_anim.start()
        else:
            self._immediate_close(invoke=True)

    def _on_anim_finished(self) -> None:
        if self._closing:
            self._immediate_close(invoke=True)

    def cancel(self) -> bool:
        if self._active and self._dismissible and not self._closing:
            self.close_overlay()
            return True
        return False

    def _immediate_close(self, invoke: bool) -> None:
        self._scrim_anim.stop()
        self._card_anim.stop()
        card = self._card
        cb = self._on_close
        self._card = None
        self._on_close = None
        self._active = False
        self._closing = False
        self._fade = 0.0
        if card is not None:
            card.hide()
            card.setParent(None)
            card.deleteLater()
        self.hide()
        if invoke and cb is not None:
            cb()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            card = self._card
            if card is not None and card.geometry().contains(event.position().toPoint()):
                event.accept()
                return
            if self.is_open and self._dismissible:
                self.close_overlay()
                event.accept()
                return
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        event.accept()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            if not self.cancel():
                event.accept()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        alpha = int((124 if self.theme.is_dark else 96) * max(0.0, min(1.0, self._fade)))
        p.fillRect(self.rect(), QColor(0, 0, 0, alpha))
        p.end()
