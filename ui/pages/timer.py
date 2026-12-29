"""Timer page: preset cards with a ring countdown, edit mode and add/edit flyout."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from services.timer_service import (
    FINISHED,
    IDLE,
    PAUSED,
    RUNNING,
    format_clock,
    display_seconds,
)

from ..icons import draw_icon
from ..overlays import TimerEditorCard
from ..theme import display_font
from ..widgets import EmptyState, FabBar, IconButton, ResponsiveGrid

__all__ = ["TimerPage", "TimerCard"]


class _HitButton(QAbstractButton):
    """Transparent hit target; the parent card paints the visible button."""

    def __init__(self, parent: "TimerCard", object_name: str, accessible_name: str) -> None:
        super().__init__(parent)
        self.setObjectName(object_name)
        self.setAccessibleName(accessible_name)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.installEventFilter(parent)
        self.setToolTip(accessible_name)

    def paintEvent(self, event) -> None:  # pragma: no cover - painted by TimerCard
        return

    def enterEvent(self, event) -> None:
        self.parentWidget().update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self.parentWidget().update()
        super().leaveEvent(event)


class TimerCard(QWidget):
    """One timer card (372x324 at the reference size)."""

    changed = Signal()
    delete_requested = Signal(str)
    edit_requested = Signal(str)
    expand_requested = Signal(str)

    RING_DIAMETER = 206
    RING_THICKNESS = 13

    def __init__(self, theme, timer_service, timer_id: str, *, parent=None) -> None:
        super().__init__(parent)
        self.theme = theme
        self.timer_service = timer_service
        self.timer_id = timer_id
        self.editing = False
        self._hovered = False
        self._hover_kind: str | None = None
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

        # Placeholders: the hit buttons install this card as an event filter
        # while they are being constructed, before the attributes exist.
        self.play_btn = None
        self.reset_btn = None
        self.play_btn = _HitButton(self, f"timer-play-{timer_id}", "Start timer")
        self.reset_btn = _HitButton(self, f"timer-reset-{timer_id}", "Reset timer")
        self.play_btn.clicked.connect(self._toggle)
        self.reset_btn.clicked.connect(self._reset)
        self.expand_btn = IconButton(
            "expand",
            theme,
            size=32,
            icon_size=16,
            parent=self,
            object_name=f"timer-expand-{timer_id}",
            accessible_name="Expand timer",
            tooltip="Expand timer",
            color_role="secondary",
        )
        self.expand_btn.clicked.connect(lambda: self.expand_requested.emit(self.timer_id))
        self.edit_btn = IconButton(
            "pencil",
            theme,
            size=32,
            icon_size=17,
            parent=self,
            object_name=f"timer-edit-{timer_id}",
            accessible_name="Edit timer",
            tooltip="Edit timer",
            color_role="secondary",
        )
        self.edit_btn.clicked.connect(lambda: self.edit_requested.emit(self.timer_id))
        self.edit_btn.hide()
        self.delete_btn = IconButton(
            "trash",
            theme,
            size=32,
            icon_size=17,
            parent=self,
            object_name=f"timer-delete-{timer_id}",
            accessible_name="Delete timer",
            tooltip="Delete timer",
            color_role="secondary",
        )
        self.delete_btn.clicked.connect(lambda: self.delete_requested.emit(self.timer_id))
        self.delete_btn.hide()
        self._layout_controls()
        self.refresh()

    # ------------------------------------------------------------------ state
    @property
    def timer(self):
        return self.timer_service.get(self.timer_id)

    def _layout_controls(self) -> None:
        w, h = self.width(), self.height()
        cx = w // 2
        py = h - 38
        self.play_btn.setGeometry(cx - 21 - 15, py - 15, 30, 30)
        self.reset_btn.setGeometry(cx + 21 - 15, py - 15, 30, 30)
        self.expand_btn.move(w - 44, 12)
        self.edit_btn.move(w - 44, 12)
        self.delete_btn.move(w - 86, 12)
        for b in (self.expand_btn, self.edit_btn, self.delete_btn, self.play_btn, self.reset_btn):
            b.raise_()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._layout_controls()

    def set_editing(self, editing: bool) -> None:
        self.editing = editing
        self.expand_btn.setVisible(not editing)
        self.edit_btn.setVisible(editing)
        self.delete_btn.setVisible(editing)
        self.update()

    # ---------------------------------------------------------------- actions
    def _toggle(self) -> None:
        if self.timer is None:
            return
        self.timer_service.toggle(self.timer_id)
        self.refresh()
        self.changed.emit()

    def _reset(self) -> None:
        if self.timer is None:
            return
        self.timer_service.reset(self.timer_id)
        self.refresh()
        self.changed.emit()

    # ------------------------------------------------------------------ paint
    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def eventFilter(self, obj, event) -> bool:
        if obj in (self.play_btn, self.reset_btn):
            if event.type() in (QEvent.Type.Enter, QEvent.Type.Leave, QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease):
                self.update()
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not self.play_btn.hasFocus() and not self.reset_btn.hasFocus():
            self._toggle()
            event.accept()
            return
        super().keyPressEvent(event)

    def refresh(self) -> None:
        item = self.timer
        if item is None:
            return
        clock = format_clock(display_seconds(item.remaining_ms))
        state_word = {IDLE: "Ready", RUNNING: "Running", PAUSED: "Paused", FINISHED: "Finished"}.get(item.state, item.state)
        self.setAccessibleName(f"{item.name}, {clock}, {state_word}")
        self.setAccessibleDescription("Timer card. Use the play button to start or pause and reset to restore the full duration.")
        self.play_btn.setAccessibleName("Pause timer" if item.state == RUNNING else "Start timer")
        self.play_btn.setToolTip("Pause" if item.state == RUNNING else "Start")
        self.reset_btn.setEnabled(item.state != IDLE)
        self.reset_btn.setAccessibleName("Reset timer")
        self.reset_btn.setToolTip("Reset")
        self.expand_btn.setAccessibleName(f"Expand timer {item.name}")
        self.edit_btn.setAccessibleName(f"Edit timer {item.name}")
        self.edit_btn.setToolTip(f"Edit {item.name}")
        self.delete_btn.setAccessibleName(f"Delete timer {item.name}")
        self.delete_btn.setToolTip(f"Delete {item.name}")
        self.update()

    def _control_circle(self, p: QPainter, center_x: float, center_y: float, radius: float, fill: QColor) -> None:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(fill)
        p.drawEllipse(QRectF(center_x - radius, center_y - radius, radius * 2, radius * 2))

    def paintEvent(self, event) -> None:
        item = self.timer
        if item is None:
            return
        t = self.theme.tokens
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())

        # card surface
        bg_key = "card_hover" if self._hovered and not self.editing else "card"
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(str(t[bg_key])))
        p.drawRoundedRect(QRectF(0, 0, w, h), 8, 8)

        # title
        title_font = QFont()
        title_font.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Arial"])
        title_font.setPixelSize(15)
        title_font.setWeight(QFont.Weight.DemiBold)
        p.setFont(title_font)
        p.setPen(QColor(str(t["text"])))
        title_rect = QRectF(22, 17, max(40, w - 22 - 88), 24)
        title = QFontMetricsF(title_font).elidedText(item.name, Qt.TextElideMode.ElideRight, title_rect.width())
        p.drawText(title_rect, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), title)

        # ring
        cx = w / 2.0
        cy = 160.0
        ring_r = self.RING_DIAMETER / 2.0
        ring_rect = QRectF(cx - ring_r, cy - ring_r, ring_r * 2, ring_r * 2)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(str(t["ring_track"])), self.RING_THICKNESS, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        p.drawEllipse(ring_rect)
        prog = max(0.0, min(1.0, item.progress()))
        if prog > 0.0005:
            accent = QColor(str(t["accent"]))
            p.setPen(QPen(accent, self.RING_THICKNESS, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap if prog < 0.999 else Qt.PenCapStyle.FlatCap))
            if prog >= 0.999:
                p.drawEllipse(ring_rect)
            else:
                p.drawArc(ring_rect, 90 * 16, int(-round(prog * 360 * 16)))

        # remaining time
        time_font = display_font(31, QFont.Weight.DemiBold)
        p.setFont(time_font)
        p.setPen(QColor(str(t["timer_active"] if item.state != IDLE else t["timer_text"])))
        clock = format_clock(display_seconds(item.remaining_ms))
        p.drawText(QRectF(cx - ring_r, cy - 26, ring_r * 2, 52), Qt.AlignmentFlag.AlignCenter, clock)

        # round controls
        press_y = 1.0 if self.play_btn.isDown() else 0.0
        play_hover = self.play_btn.underMouse()
        play_fill = QColor(str(t["accent_pressed"] if self.play_btn.isDown() else (t["accent_hover"] if play_hover else t["accent"])))
        play_rect = QRectF(self.play_btn.geometry())
        self._control_circle(p, play_rect.center().x(), play_rect.center().y(), 15.0, play_fill)
        icon = "pause" if item.state == RUNNING else "play"
        dx = 1.25 if icon == "play" else 0.0
        draw_icon(p, icon, QRectF(play_rect.center().x() - 7.0 + dx, play_rect.center().y() - 7.0, 14.0, 14.0), QColor(str(t["on_accent"])))

        reset_rect = QRectF(self.reset_btn.geometry())
        reset_enabled = item.state != IDLE
        reset_hover = self.reset_btn.underMouse() and reset_enabled
        reset_down = self.reset_btn.isDown() and reset_enabled
        reset_fill = QColor(str(t["reset_hover"] if reset_down else (t["reset_hover"] if reset_hover else t["reset_bg"])))
        self._control_circle(p, reset_rect.center().x(), reset_rect.center().y(), 15.0, reset_fill)
        reset_color = QColor(str((t["text"] if reset_hover else t["reset_icon"]) if reset_enabled else t["reset_disabled"]))
        draw_icon(p, "reset", QRectF(reset_rect.center().x() - 7.5, reset_rect.center().y() - 7.5, 15.0, 15.0), reset_color)

        # keyboard focus indication
        for btn, rect in ((self.play_btn, play_rect), (self.reset_btn, reset_rect)):
            if btn.hasFocus():
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor(str(t["accent_text"])), 1.6))
                p.drawEllipse(rect.adjusted(-2.5, -2.5, 2.5, 2.5))

        if self.hasFocus() and not (self.play_btn.hasFocus() or self.reset_btn.hasFocus()):
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(str(t["accent_text"])), 1.5))
            p.drawRoundedRect(QRectF(1.5, 1.5, w - 3, h - 3), 7, 7)
        p.end()


class TimerPage(QWidget):
    def __init__(self, controller, theme, timer_service, parent=None) -> None:
        super().__init__(parent)
        self.controller = controller
        self.theme = theme
        self.timer_service = timer_service
        self.editing = False
        self.cards: list[TimerCard] = []
        self._editor = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.empty = EmptyState(
            theme,
            "timer",
            "No timers yet",
            "Select the + button to add a timer and start a countdown.",
        )
        self.grid = ResponsiveGrid(
            min_col=340,
            max_col=372,
            card_height=324,
            h_gap=12,
            v_gap=12,
            margins=(28, 20, 28, 96),
            empty=self.empty,
            empty_height=300,
        )
        self.scroll.setWidget(self.grid)
        outer.addWidget(self.scroll)

        self.fab = FabBar(
            theme,
            [("edit", "pencil", "Edit timers", True), ("add", "plus", "Add timer", False)],
            self,
        )
        self.fab.buttons["add"].clicked.connect(self.open_add)
        self.fab.edit_clicked.connect(self._on_edit_toggled)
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
        cards: list[TimerCard] = []
        for item in self.timer_service.timers:
            card = TimerCard(self.theme, self.timer_service, item.id)
            card.changed.connect(self._on_card_changed)
            card.delete_requested.connect(self.delete_timer)
            card.edit_requested.connect(self.open_edit)
            card.expand_requested.connect(self._on_expand)
            card.set_editing(self.editing)
            cards.append(card)
        self.cards = cards
        self.grid.set_cards(cards)
        self._place_fab()

    def _on_card_changed(self) -> None:
        # State changed from a card's own hit button: refresh every card view.
        self.refresh_cards()

    def refresh_cards(self) -> None:
        ids = [t.id for t in self.timer_service.timers]
        if ids != [c.timer_id for c in self.cards]:
            self.build_cards()
            return
        for card in self.cards:
            card.refresh()

    def on_service_tick(self) -> None:
        for card in self.cards:
            if card.timer is not None and card.timer.state == RUNNING:
                card.update()
            elif card.timer is None or card.timer.state == FINISHED:
                card.refresh()

    # ------------------------------------------------------------------ editing
    def _on_edit_toggled(self, checked: bool) -> None:
        self.set_editing(checked)

    def set_editing(self, editing: bool) -> None:
        self.editing = bool(editing)
        btn = self.fab.buttons["edit"]
        if btn.isChecked() != self.editing:
            btn.blockSignals(True)
            btn.setChecked(self.editing)
            btn.blockSignals(False)
        self.fab.set_editing(self.editing)
        for card in self.cards:
            card.set_editing(self.editing)

    def delete_timer(self, timer_id: str) -> None:
        self.timer_service.delete_timer(timer_id)
        self.build_cards()

    def _on_expand(self, timer_id: str) -> None:
        self.controller.open_expanded_timer(timer_id)

    # ------------------------------------------------------------------ editor
    def open_add(self) -> None:
        if self.controller.overlay.is_open:
            return
        card = TimerEditorCard(self.theme, self.timer_service, None, on_saved=self._on_saved)

        def closed() -> None:
            self._editor = None

        self._editor = card
        self.controller.overlay.show_overlay(card, on_close=closed)

    def open_edit(self, timer_id: str) -> None:
        if self.controller.overlay.is_open:
            return
        timer = self.timer_service.get(timer_id)
        if timer is None:
            self.build_cards()
            return
        card = TimerEditorCard(self.theme, self.timer_service, timer, on_saved=self._on_saved)

        def closed() -> None:
            self._editor = None

        self._editor = card
        self.controller.overlay.show_overlay(card, on_close=closed)

    def _on_saved(self, timer) -> None:
        self.build_cards()

    # --------------------------------------------------------------- lifecycle
    def on_show(self) -> None:
        self.refresh_cards()
        self._place_fab()

    def on_hide(self) -> None:
        pass

    def on_theme_changed(self) -> None:
        self.update()
        for card in self.cards:
            card.update()
