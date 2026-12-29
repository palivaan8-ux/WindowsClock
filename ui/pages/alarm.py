"""Alarm page: painted alarm cards with toggles, repeat chips and editor flyouts."""
from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import QFrame, QScrollArea, QVBoxLayout, QWidget

from services.alarm_service import SHORT_DAYS_ORDERED
from ..icons import draw_icon
from ..overlays import AlarmEditorCard, ConfirmCard
from ..theme import display_font
from ..widgets import EmptyState, FabBar, FluentToggle, IconButton, ResponsiveGrid

__all__ = ["AlarmPage", "AlarmCard"]


class AlarmCard(QWidget):
    def __init__(self, theme, alarm_service, alarm_id: str, *, on_open, on_toggle, on_delete, parent=None) -> None:
        super().__init__(parent)
        self.theme = theme
        self.alarm_service = alarm_service
        self.alarm_id = alarm_id
        self._on_open = on_open
        self._on_toggle = on_toggle
        self._on_delete = on_delete
        self.editing = False
        self._hovered = False
        self.status_text = ""
        self._ringing = False
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setToolTip("")

        self.toggle = FluentToggle(theme, False, accessible_name="Enable alarm", parent=self, object_name=f"alarm-toggle-{alarm_id}")
        self.toggle.clicked.connect(lambda checked=False: self._on_toggle(self.alarm_id, self.toggle.isChecked()))
        self.delete_btn = IconButton(
            "trash",
            theme,
            size=32,
            icon_size=17,
            parent=self,
            object_name=f"alarm-delete-{alarm_id}",
            accessible_name="Delete alarm",
            tooltip="Delete alarm",
            color_role="secondary",
        )
        self.delete_btn.clicked.connect(lambda: self._on_delete(self.alarm_id))
        self.delete_btn.hide()
        self._layout_controls()
        self.refresh_from_service()

    @property
    def alarm(self):
        return self.alarm_service.get(self.alarm_id)

    def _layout_controls(self) -> None:
        w = self.width()
        self.toggle.move(w - 66, 20)
        self.delete_btn.move(w - 106, 16)
        self.toggle.raise_()
        self.delete_btn.raise_()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._layout_controls()

    def set_editing(self, editing: bool) -> None:
        self.editing = editing
        self.delete_btn.setVisible(editing)
        self.update()

    # ------------------------------------------------------------------ state
    def refresh_from_service(self, now: datetime | None = None) -> None:
        alarm = self.alarm
        if alarm is None:
            return
        now = now or datetime.now().astimezone()
        ringing = self.alarm_service.is_ringing(alarm.id)
        status = "Ringing" if ringing else self.alarm_service.time_until_text(alarm, now)
        changed = (
            status != self.status_text
            or ringing != self._ringing
            or self.toggle.isChecked() != alarm.enabled
            or self._cached_label != alarm.label
        )
        self.status_text = status
        self._ringing = ringing
        self._cached_label = alarm.label
        if self.toggle.isChecked() != alarm.enabled:
            self.toggle.setChecked(alarm.enabled)
        self.toggle.setAccessibleName(f"{'Disable' if alarm.enabled else 'Enable'} alarm {alarm.label}")
        self.toggle.setToolTip(f"{'Disable' if alarm.enabled else 'Enable'} alarm")
        self.delete_btn.setAccessibleName(f"Delete alarm {alarm.label}")
        self.delete_btn.setToolTip(f"Delete {alarm.label}")
        self.setAccessibleName(self.alarm_service.summary(alarm, now))
        self.setAccessibleDescription("Press Enter to edit this alarm, or use the switch to turn it on or off.")
        if changed or not hasattr(self, "_painted_once"):
            self._painted_once = True
            self.update()

    _cached_label = ""

    # ----------------------------------------------------------------- events
    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.childAt(event.position().toPoint()) is None and self.rect().contains(event.position().toPoint()):
            self._on_open(self.alarm_id)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self._on_open(self.alarm_id)
            event.accept()
            return
        super().keyPressEvent(event)

    # ------------------------------------------------------------------ paint
    def paintEvent(self, event) -> None:
        alarm = self.alarm
        if alarm is None:
            return
        t = self.theme.tokens
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        enabled = alarm.enabled

        bg_key = "card_hover" if self._hovered and not self.editing else "card"
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(str(t[bg_key])))
        p.drawRoundedRect(QRectF(0, 0, w, h), 8, 8)

        time_color = QColor(str(t["timer_active"] if enabled else t["disabled"]))
        time_font = display_font(46, QFont.Weight.Light)
        p.setFont(time_font)
        p.setPen(time_color)
        time_str = alarm.display_time()
        baseline = 57.0
        p.drawText(QRectF(22, baseline - 50, 220, 62), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), time_str)
        tw = QFontMetricsF(time_font).horizontalAdvance(time_str)
        period_font = QFont()
        period_font.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Arial"])
        period_font.setPixelSize(12)
        period_font.setWeight(QFont.Weight.DemiBold)
        p.setFont(period_font)
        p.setPen(QColor(str(t["secondary"] if enabled else t["disabled"])))
        p.drawText(QRectF(22 + tw + 6, baseline - 22, 40, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), alarm.period())

        # bell + relative status
        status_color = QColor(str(t["accent_text"] if self._ringing else (t["secondary"] if enabled else t["disabled"])))
        draw_icon(p, "alarm", QRectF(24, 68, 13, 13), status_color)
        status_font = QFont()
        status_font.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Arial"])
        status_font.setPixelSize(12)
        status_font.setWeight(QFont.Weight.DemiBold if self._ringing else QFont.Weight.Normal)
        p.setFont(status_font)
        p.setPen(status_color)
        status_rect = QRectF(43, 64, max(40, w - 43 - 22), 21)
        status_text = QFontMetricsF(status_font).elidedText(self.status_text, Qt.TextElideMode.ElideRight, status_rect.width())
        p.drawText(status_rect, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), status_text)

        # label
        label_font = QFont()
        label_font.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Arial"])
        label_font.setPixelSize(17)
        label_font.setWeight(QFont.Weight.Normal)
        p.setFont(label_font)
        p.setPen(QColor(str(t["text"] if enabled else t["disabled"])))
        label_rect = QRectF(24, 92, max(40, w - 48), 27)
        label_text = QFontMetricsF(label_font).elidedText(alarm.label, Qt.TextElideMode.ElideRight, label_rect.width())
        p.drawText(label_rect, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), label_text)

        # repeat day chips
        active_days = set(alarm.active_days()) if alarm.repeat else set()
        chip_font = QFont()
        chip_font.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Arial"])
        chip_font.setPixelSize(10)
        chip_font.setWeight(QFont.Weight.DemiBold)
        p.setFont(chip_font)
        d = 22.0
        step = 23.0
        x0 = 22.0
        y0 = 131.0
        for i, (weekday, short) in enumerate(SHORT_DAYS_ORDERED):
            rect = QRectF(x0 + i * step, y0, d, d)
            active = enabled and weekday in active_days
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(str(t["accent"] if active else t["chip_off_bg"])))
            p.drawEllipse(rect)
            if active:
                p.setPen(QColor(str(t["on_accent"])))
            else:
                p.setPen(QColor(str(t["secondary"] if enabled else t["disabled"])))
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, short)

        if self.editing:
            p.setPen(QPen(QColor(str(t["accent_text"])), 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(1.5, 1.5, w - 3, h - 3), 7, 7)
        elif self.hasFocus() and not self.toggle.hasFocus() and not self.delete_btn.hasFocus():
            p.setPen(QPen(QColor(str(t["accent_text"])), 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(1.5, 1.5, w - 3, h - 3), 7, 7)
        p.end()


class AlarmPage(QWidget):
    def __init__(self, controller, theme, alarm_service, sound, parent=None) -> None:
        super().__init__(parent)
        self.controller = controller
        self.theme = theme
        self.alarm_service = alarm_service
        self.sound = sound
        self.editing = False
        self.cards: dict[str, AlarmCard] = {}
        self._editor = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.empty = EmptyState(
            theme,
            "alarm",
            "No alarms yet",
            "Select the + button to add an alarm. You can repeat it, pick a sound and choose a snooze time.",
        )
        self.grid = ResponsiveGrid(
            min_col=340,
            max_col=372,
            card_height=182,
            h_gap=12,
            v_gap=12,
            margins=(28, 20, 28, 96),
            empty=self.empty,
            empty_height=280,
        )
        self.scroll.setWidget(self.grid)
        outer.addWidget(self.scroll)

        self.fab = FabBar(theme, [("edit", "pencil", "Edit alarms", True), ("add", "plus", "Add alarm", False)], self)
        self.fab.buttons["add"].clicked.connect(self.open_add)
        self.fab.edit_clicked.connect(self.set_editing)
        self.fab.raise_()
        self.build_cards()

    # --------------------------------------------------------------- geometry
    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._place_fab()

    def _place_fab(self) -> None:
        self.fab.move(self.width() - self.fab.width() - 26, self.height() - self.fab.height() - 20)
        self.fab.raise_()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._place_fab()

    # ------------------------------------------------------------------ cards
    def build_cards(self) -> None:
        old = self.cards
        self.cards = {}
        for item in self.alarm_service.alarms:
            card = AlarmCard(
                self.theme,
                self.alarm_service,
                item.id,
                on_open=self.open_edit,
                on_toggle=self._toggle_alarm,
                on_delete=self.confirm_delete,
            )
            card.set_editing(self.editing)
            self.cards[item.id] = card
        _ = old
        self.grid.set_cards(list(self.cards.values()))
        self._place_fab()

    def _find_card(self, alarm_id: str) -> AlarmCard | None:
        return self.cards.get(alarm_id)

    # ------------------------------------------------------------------ actions
    def _toggle_alarm(self, alarm_id: str, enabled: bool) -> None:
        try:
            alarm = self.alarm_service.set_enabled(alarm_id, enabled)
        except KeyError:
            self.build_cards()
            return
        card = self._find_card(alarm_id)
        if card is not None:
            card.refresh_from_service()
        self.controller.notify_alarm_changed(alarm)

    def _on_saved(self, alarm) -> None:
        self.build_cards()

    def open_add(self) -> None:
        if self.controller.overlay.is_open:
            return
        card = AlarmEditorCard(self.theme, self.alarm_service, self.sound, None, on_saved=self._on_saved)
        self._editor = card

        def closed() -> None:
            self.sound.stop_chime()
            self._editor = None
            self.refresh_from_service()

        self.controller.overlay.show_overlay(card, on_close=closed)

    def open_edit(self, alarm_id: str) -> None:
        if self.controller.overlay.is_open:
            return
        alarm = self.alarm_service.get(alarm_id)
        if alarm is None:
            self.build_cards()
            return
        card = AlarmEditorCard(self.theme, self.alarm_service, self.sound, alarm, on_saved=self._on_saved)
        self._editor = card

        def closed() -> None:
            self.sound.stop_chime()
            self._editor = None
            self.refresh_from_service()

        self.controller.overlay.show_overlay(card, on_close=closed)

    def confirm_delete(self, alarm_id: str) -> None:
        if self.controller.overlay.is_open:
            return
        alarm = self.alarm_service.get(alarm_id)
        if alarm is None:
            self.build_cards()
            return
        card = ConfirmCard(
            self.theme,
            "Delete alarm?",
            f"\u201c{alarm.label}\u201d at {alarm.display_time()} {alarm.period()} will be permanently deleted.",
            confirm_text="Delete",
            icon_name="trash",
            on_confirm=lambda: self._delete_confirmed(alarm_id),
        )
        self.controller.overlay.show_overlay(card)

    def _delete_confirmed(self, alarm_id: str) -> None:
        self.alarm_service.delete_alarm(alarm_id)
        self.build_cards()
        self.controller.notify_alarm_deleted(alarm_id)

    # ------------------------------------------------------------------ editing
    def set_editing(self, editing: bool) -> None:
        self.editing = bool(editing)
        btn = self.fab.buttons["edit"]
        if btn.isChecked() != self.editing:
            btn.blockSignals(True)
            btn.setChecked(self.editing)
            btn.blockSignals(False)
        self.fab.set_editing(self.editing)
        for card in self.cards.values():
            card.set_editing(self.editing)

    # -------------------------------------------------------------------- ticks
    def refresh_from_service(self, now: datetime | None = None) -> None:
        now = now or datetime.now().astimezone()
        for card in self.cards.values():
            card.refresh_from_service(now)

    def on_show(self) -> None:
        self.refresh_from_service()
        self._place_fab()

    def on_hide(self) -> None:
        pass

    def on_theme_changed(self) -> None:
        self.update()
        for card in self.cards.values():
            card.update()
