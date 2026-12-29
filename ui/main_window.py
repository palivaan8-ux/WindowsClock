"""Main application window: chrome, pages, global ticker and alert coordinator."""
from __future__ import annotations

import sys
from datetime import datetime

from PySide6.QtCore import QEasingCurve, QEvent, QPoint, QPropertyAnimation, QRect, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication
from PySide6.QtWidgets import (
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QMainWindow,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from services.alarm_service import ALARM_SOUNDS
from services.alarm_service import AlarmService
from services.focus_service import FocusService
from services.sound_service import SoundService
from services.storage import Storage
from services.timer_service import FINISHED, TimerService

from .chrome import SIDEBAR_WIDTH, TITLE_HEIGHT, Sidebar, TitleBar
from .icons import app_icon
from .overlays import RingingAlarmCard, TimerFinishedCard
from .pages.alarm import AlarmPage
from .pages.expanded_timer import ExpandedTimerView
from .pages.focus import FocusPage
from .pages.settings import SettingsPage
from .pages.stopwatch import StopwatchPage
from .pages.timer import TimerPage
from .pages.world import WorldClockPage
from .theme import ThemeManager, motion_enabled
from .widgets import OverlayHost

__all__ = ["MainWindow"]

# Windows hit-test result codes
HT_CLIENT = 1
HT_CAPTION = 2
HT_LEFT = 10
HT_RIGHT = 11
HT_TOP = 12
HT_TOPLEFT = 13
HT_TOPRIGHT = 14
HT_BOTTOM = 15
HT_BOTTOMLEFT = 16
HT_BOTTOMRIGHT = 17


class MainWindow(QMainWindow):
    def __init__(self, storage: Storage | None = None, sound: SoundService | None = None, theme: ThemeManager | None = None, start_page: str | None = None) -> None:
        super().__init__()
        self.storage = storage if storage is not None else Storage()
        self.timer_service = TimerService(self.storage)
        self.alarm_service = AlarmService(self.storage)
        self.focus_service = FocusService(self.storage)
        self.sound = sound if sound is not None else SoundService()
        app = QGuiApplication.instance()
        self.theme = theme if theme is not None else ThemeManager(self.storage, app)
        self.theme.apply_stylesheet()

        self.setWindowTitle("Clock")
        self.setWindowIcon(app_icon())
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowSystemMenuHint | Qt.WindowType.WindowMinMaxButtonsHint)
        self.setMinimumSize(1120, 700)
        self.setMouseTracking(True)
        self._dwm_applied = False

        # ---- alert bookkeeping
        self._pending_alarms: list[str] = []
        self._pending_timers: list[str] = []
        self._handled_finished_timers: set[str] = set()
        self._current_alert: tuple[str, str] | None = None
        self._tick_count = 0
        self._expanded_view: ExpandedTimerView | None = None
        self._expanded_timer_id: str | None = None
        self._page_anim: QPropertyAnimation | None = None
        self._page_effect_page: QWidget | None = None
        self.current_page_key: str | None = None

        # ---- chrome
        self.root = QWidget(self)
        self.root.setObjectName("Root")
        self.setCentralWidget(self.root)
        root_layout = QVBoxLayout(self.root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        self.titlebar = TitleBar(self.theme, self.root)
        root_layout.addWidget(self.titlebar)
        self.body = QWidget(self.root)
        self.body.setObjectName("Body")
        root_layout.addWidget(self.body, 1)
        body_layout = QHBoxLayout(self.body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)
        self.sidebar = Sidebar(self.theme, self.body)
        body_layout.addWidget(self.sidebar)
        self.stack = QStackedWidget(self.body)
        self.stack.setObjectName("PageStack")
        self.stack.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        body_layout.addWidget(self.stack, 1)

        # ---- pages
        self.timer_page = TimerPage(self, self.theme, self.timer_service)
        self.alarm_page = AlarmPage(self, self.theme, self.alarm_service, self.sound)
        self.stopwatch_page = StopwatchPage(self, self.theme)
        self.world_page = WorldClockPage(self, self.theme, self.storage)
        self.focus_page = FocusPage(self, self.theme, self.focus_service, self.sound)
        self.settings_page = SettingsPage(self, self.theme, self.focus_service)
        self.pages: dict[str, QWidget] = {
            "timer": self.timer_page,
            "alarm": self.alarm_page,
            "stopwatch": self.stopwatch_page,
            "world": self.world_page,
            "focus": self.focus_page,
            "settings": self.settings_page,
        }
        for key in ("timer", "alarm", "stopwatch", "world", "focus", "settings"):
            self.stack.addWidget(self.pages[key])

        # ---- overlay host sits above the pages but below the title bar
        self.overlay = OverlayHost(self.body, self.theme)
        self.overlay.setGeometry(self.body.rect())

        # ---- signals
        self.sidebar.navigate.connect(self.set_page)
        self.titlebar.minimize_clicked.connect(self.showMinimized)
        self.titlebar.maximize_clicked.connect(self.toggle_maximize)
        self.titlebar.close_clicked.connect(self.close)
        self.theme.changed.connect(self._on_theme_changed)

        # ---- size and position
        screen = QGuiApplication.primaryScreen()
        avail = screen.availableGeometry() if screen is not None else QRect(0, 0, 1500, 900)
        w = min(1500, max(1120, avail.width() - 60))
        h = min(900, max(700, avail.height() - 100))
        self.resize(w, h)
        self.move(avail.x() + max(0, (avail.width() - w) // 2), avail.y() + max(0, (avail.height() - h) // 2))

        # ---- initial page
        initial = start_page
        if initial not in self.pages:
            saved = self.storage.get("last_page")
            initial = saved if saved in self.pages else "timer"
        self.set_page(initial, persist=start_page is None, animate=False)

        # ---- global ticker
        self._ticker = QTimer(self)
        self._ticker.setTimerType(Qt.TimerType.PreciseTimer)
        self._ticker.setInterval(33)
        self._ticker.timeout.connect(self._main_tick)
        self._ticker.start()

    # ================================================================== pages
    def set_page(self, key: str, *, persist: bool = True, animate: bool = True) -> None:
        if key not in self.pages:
            return
        if key == self.current_page_key:
            return
        if self._expanded_view is not None:
            self.close_expanded_timer()
        prev = self.current_page_key
        if prev is not None:
            try:
                self.pages[prev].on_hide()
            except Exception:
                pass
        self.current_page_key = key
        page = self.pages[key]
        self.stack.setCurrentWidget(page)
        self.sidebar.set_active(key)
        self.titlebar.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        # Keep keyboard focus on the page area (and the focus ring off the
        # sidebar) after navigation; Tab still reaches the sidebar controls.
        self.stack.setFocus(Qt.FocusReason.OtherFocusReason)
        try:
            page.on_show()
        except Exception:
            pass
        if persist:
            self.storage.set("last_page", key)
        if animate and motion_enabled():
            self._start_page_fade(page)

    def _clear_page_effect(self) -> None:
        if self._page_anim is not None:
            self._page_anim.stop()
            self._page_anim = None
        if self._page_effect_page is not None:
            try:
                self._page_effect_page.setGraphicsEffect(None)
            except RuntimeError:
                pass
            self._page_effect_page = None
        for page in self.pages.values():
            if page.graphicsEffect() is not None:
                page.setGraphicsEffect(None)

    def _start_page_fade(self, page: QWidget) -> None:
        self._clear_page_effect()
        effect = QGraphicsOpacityEffect(page)
        effect.setOpacity(0.0)
        page.setGraphicsEffect(effect)
        anim = QPropertyAnimation(effect, b"opacity", self)
        anim.setDuration(170)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.finished.connect(lambda p=page: self._finish_page_fade(p))
        self._page_anim = anim
        self._page_effect_page = page
        anim.start()

    def _finish_page_fade(self, page: QWidget) -> None:
        if self._page_effect_page is page:
            try:
                page.setGraphicsEffect(None)
            except RuntimeError:
                pass
            self._page_effect_page = None
            self._page_anim = None

    # ============================================================ focus hooks
    def on_focus_settings_changed(self) -> None:
        self.focus_page.refresh_from_settings()
        self.settings_page.refresh_from_settings()

    def on_focus_state_changed(self) -> None:
        self.settings_page.refresh_theme()

    def on_focus_history_cleared(self) -> None:
        self.focus_page.refresh_stats()

    # ============================================================ alarm hooks
    def notify_alarm_changed(self, alarm) -> None:
        if self.current_page_key == "alarm":
            self.alarm_page.refresh_from_service()

    def notify_alarm_deleted(self, alarm_id: str) -> None:
        # Drop queued references; a running alert for a deleted alarm is dismissed by its card callbacks.
        if alarm_id in self._pending_alarms:
            self._pending_alarms = [a for a in self._pending_alarms if a != alarm_id]

    # ============================================================== expanded
    def open_expanded_timer(self, timer_id: str) -> None:
        if self.timer_service.get(timer_id) is None:
            return
        if self._expanded_view is not None:
            self._expanded_view.hide()
            self._expanded_view.deleteLater()
            self._expanded_view = None
        view = ExpandedTimerView(
            self.theme,
            self.timer_service,
            timer_id,
            on_close=self.close_expanded_timer,
            on_changed=self.timer_page.refresh_cards,
            parent=self.body,
        )
        self._expanded_view = view
        self._expanded_timer_id = timer_id
        view.setGeometry(self.body.rect())
        self.titlebar.set_expanded(True)
        view.show()
        view.raise_()
        if self.overlay.isVisible():
            self.overlay.raise_()
        view.setFocus(Qt.FocusReason.OtherFocusReason)
        self.timer_page.refresh_cards()

    def close_expanded_timer(self) -> None:
        if self._expanded_view is None:
            return
        view = self._expanded_view
        self._expanded_view = None
        self._expanded_timer_id = None
        view.hide()
        view.deleteLater()
        self.titlebar.set_expanded(False)
        self.timer_page.refresh_cards()
        if self.current_page_key == "timer":
            try:
                self.timer_page.on_show()
            except Exception:
                pass
        self.setFocus(Qt.FocusReason.OtherFocusReason)

    # ================================================================ ticking
    def _main_tick(self) -> None:
        self._tick_count += 1
        finished = self.timer_service.tick()
        for t in finished:
            if t.id not in self._handled_finished_timers:
                self._handled_finished_timers.add(t.id)
                if t.id not in self._pending_timers:
                    self._pending_timers.append(t.id)
        if self._tick_count % 4 == 0:
            self._check_alarms()
        if self._tick_count % 3 == 0:
            self._check_focus()
        if self.current_page_key == "timer":
            self.timer_page.on_service_tick()
        if self._expanded_view is not None:
            self._expanded_view.refresh()
        self._pump_alerts()

    def _check_alarms(self) -> None:
        due = self.alarm_service.tick()
        for alarm in due:
            if alarm.id not in self._pending_alarms:
                self._pending_alarms.append(alarm.id)
        if due or self.current_page_key == "alarm":
            self.alarm_page.refresh_from_service(datetime.now().astimezone())

    def _check_focus(self) -> None:
        fs = self.focus_service
        if not fs.active:
            return
        events = fs.tick()
        if events:
            self.focus_page.handle_events(events)
        self.focus_page.on_service_tick()

    # ================================================================= alerts
    def _restore_for_alert(self) -> None:
        if self.isMinimized():
            self.showNormal()
        if not self.isVisible():
            self.show()
        self.raise_()
        self.activateWindow()

    def _cleanup_handled_timers(self) -> None:
        current_timer = self._current_alert[1] if self._current_alert and self._current_alert[0] == "timer" else None
        for tid in list(self._handled_finished_timers):
            if tid in self._pending_timers or tid == current_timer:
                continue
            item = self.timer_service.get(tid)
            if item is None or item.state != FINISHED:
                self._handled_finished_timers.discard(tid)

    def _pump_alerts(self) -> None:
        self._cleanup_handled_timers()
        if self._current_alert is not None:
            return
        if self.overlay.is_open:
            if self._pending_alarms or self._pending_timers:
                if self.overlay.dismissible:
                    # Alerts take precedence over open editors; the next tick picks up once it closed.
                    self.overlay.close_overlay()
            return
        if getattr(self.overlay, "_closing", False):
            return
        while self._pending_alarms:
            alarm_id = self._pending_alarms.pop(0)
            alarm = self.alarm_service.get(alarm_id)
            if alarm is not None and self.alarm_service.is_ringing(alarm_id):
                self._show_alarm_alert(alarm)
                return
        while self._pending_timers:
            timer_id = self._pending_timers.pop(0)
            timer = self.timer_service.get(timer_id)
            if timer is not None and timer.state == FINISHED:
                self._show_timer_alert(timer)
                return

    def _show_alarm_alert(self, alarm) -> None:
        self._current_alert = ("alarm", alarm.id)
        card = RingingAlarmCard(
            self.theme,
            alarm,
            on_snooze=self._alert_alarm_snooze,
            on_dismiss=self._alert_alarm_dismiss,
        )
        self._restore_for_alert()
        self.overlay.show_overlay(card, dismissible=False, on_close=self._on_alert_closed)
        self.sound.play_alert(ALARM_SOUNDS.get(alarm.sound, "alarm_chimes.wav"), loop=True)

    def _alert_alarm_snooze(self, alarm) -> None:
        self.sound.stop_alert()
        try:
            self.alarm_service.snooze(alarm.id)
        except (KeyError, ValueError):
            pass
        self.alarm_page.refresh_from_service()

    def _alert_alarm_dismiss(self, alarm) -> None:
        self.sound.stop_alert()
        self.alarm_service.dismiss(alarm.id)
        self.alarm_page.refresh_from_service()

    def _show_timer_alert(self, timer) -> None:
        self._current_alert = ("timer", timer.id)
        card = TimerFinishedCard(
            self.theme,
            timer,
            on_restart=self._alert_timer_restart,
            on_dismiss=self._alert_timer_dismiss,
        )
        self._restore_for_alert()
        self.overlay.show_overlay(card, dismissible=False, on_close=self._on_alert_closed)
        self.sound.play_alert("timer_bell.wav", loop=True)

    def _alert_timer_restart(self, timer) -> None:
        self.sound.stop_alert()
        try:
            self.timer_service.restart(timer.id)
        except KeyError:
            pass
        self._handled_finished_timers.discard(timer.id)
        self.timer_page.refresh_cards()
        if self._expanded_view is not None:
            self._expanded_view.refresh()

    def _alert_timer_dismiss(self, timer) -> None:
        self.sound.stop_alert()
        try:
            self.timer_service.dismiss(timer.id)
        except KeyError:
            pass
        self._handled_finished_timers.discard(timer.id)
        self.timer_page.refresh_cards()
        if self._expanded_view is not None:
            self._expanded_view.refresh()

    def _on_alert_closed(self) -> None:
        self.sound.stop_alert()
        self._current_alert = None
        self.timer_page.refresh_cards()
        self.alarm_page.refresh_from_service()
        if self._expanded_view is not None:
            self._expanded_view.refresh()
        self._pump_alerts()

    # ================================================================ theming
    def _on_theme_changed(self, _resolved: str) -> None:
        self.titlebar.update()
        self.sidebar.update()
        self.overlay.update()
        for page in self.pages.values():
            try:
                page.on_theme_changed()
            except Exception:
                pass
        self.root.update()

    # ================================================================ window
    def toggle_maximize(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            self.titlebar.set_maximized(self.isMaximized())
            self.overlay.setGeometry(self.body.rect())
            if self._expanded_view is not None:
                self._expanded_view.setGeometry(self.body.rect())

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "overlay"):
            self.overlay.setGeometry(self.body.rect())
            if self._expanded_view is not None:
                self._expanded_view.setGeometry(self.body.rect())

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self.overlay is None or not self.overlay.is_open:
            self.stack.setFocus(Qt.FocusReason.OtherFocusReason)
        if not self._dwm_applied:
            self._dwm_applied = True
            QTimer.singleShot(0, self._apply_window_preferences)

    def _apply_window_preferences(self) -> None:
        """Ask DWM for rounded window corners on Windows 11 (harmless elsewhere)."""
        if sys.platform != "win32":
            return
        try:
            import ctypes

            hwnd = int(self.winId())
            preference = ctypes.c_int(2)  # DWMWCP_ROUND
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(preference), ctypes.sizeof(preference))
        except Exception:
            pass

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape and self._expanded_view is not None:
            self.close_expanded_timer()
            event.accept()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event) -> None:
        try:
            self._ticker.stop()
            if self._expanded_view is not None:
                self._expanded_view.hide()
            self.sound.stop_all()
        finally:
            super().closeEvent(event)

    # ------------------------------------------------------- native hit test
    def _hit_test(self, local_pos: QPoint) -> int | None:
        w, h = self.width(), self.height()
        if not self.isMaximized() and not self.isFullScreen():
            border = 6
            x, y = local_pos.x(), local_pos.y()
            left, right = x < border, x >= w - border
            top, bottom = y < border, y >= h - border
            if top and left:
                return HT_TOPLEFT
            if top and right:
                return HT_TOPRIGHT
            if bottom and left:
                return HT_BOTTOMLEFT
            if bottom and right:
                return HT_BOTTOMRIGHT
            if left:
                return HT_LEFT
            if right:
                return HT_RIGHT
            if top:
                return HT_TOP
            if bottom:
                return HT_BOTTOM
        if local_pos.y() < TITLE_HEIGHT:
            global_pos = self.mapToGlobal(local_pos)
            if not self.titlebar.caption_contains(global_pos):
                return HT_CAPTION
        return None

    def nativeEvent(self, eventType, message):
        if sys.platform == "win32":
            try:
                if eventType in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
                    import ctypes
                    import ctypes.wintypes

                    msg = ctypes.wintypes.MSG.from_address(int(message))
                    if msg.message == 0x0084:  # WM_NCHITTEST
                        x = ctypes.c_short(msg.lParam & 0xFFFF).value
                        y = ctypes.c_short((msg.lParam >> 16) & 0xFFFF).value
                        global_pos = QPoint(int(x), int(y))
                        result = self._hit_test(self.mapFromGlobal(global_pos))
                        if result is not None:
                            return True, result
            except Exception:
                pass
        return super().nativeEvent(eventType, message)
