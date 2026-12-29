"""Capture the curated dark/light gallery used by the README.

Run from the repository root on Windows::

    .\\.venv\\Scripts\\python.exe scripts\\capture_screenshots.py

Requires an interactive desktop session (this deliberately uses the real Qt
platform plugin, not ``offscreen``) and the project requirements installed.
The script opens the real Clock window for roughly 40 seconds, stages demo
data in a throw-away Storage profile, and uses the silent ``dummy`` sound
backend. It never reads or writes the user's saved Clock state and makes no
sound. The staged sample data is not the first-run default.

It overwrites 22 PNGs under ``<repo>/docs/screenshots/{dark,light}/`` and prints
``GALLERY_OK`` when every view was captured. Clock faces show the real local
time at capture, so expect harmless pixel differences between runs. Review the
images before committing them. The temporary profile is removed on exit.
"""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
import traceback
from datetime import date, datetime, timedelta

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / "docs" / "screenshots"


def main() -> int:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QAbstractButton, QApplication, QWidget

    from services import time_service as ts
    from services.sound_service import SoundService
    from services.storage import Storage

    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication([])
    app.setStyle("Fusion")
    from ui.theme import app_font

    app.setFont(app_font())

    from ui.main_window import MainWindow

    os.makedirs(OUT, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="wc_gallery_")
    snd = None
    w = None

    try:
        storage = Storage(os.path.join(tmp, "state.json"))
        snd = SoundService("dummy")
        w = MainWindow(storage=storage, sound=snd)
        w.resize(1500, 900)
        w.show()

        def pump(ms: float = 160) -> None:
            end = time.time() + ms / 1000.0
            while time.time() < end:
                app.processEvents()
                time.sleep(0.006)

        def widget(name: str, cls=QWidget):
            for obj in w.findChildren(cls, name):
                if obj.isVisible():
                    return obj
            raise RuntimeError("not found or not visible: " + name)

        def click(name: str, cls=QAbstractButton, wait: float = 160):
            obj = widget(name, cls)
            QTest.mouseClick(obj, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, obj.rect().center())
            pump(wait)
            return obj

        def shot(mode: str, name: str, settle: float = 260) -> None:
            pump(settle)
            folder = os.path.join(OUT, mode)
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, name + ".png")
            pm = w.grab()
            ok = pm.save(path)
            print(f"[{mode}] saved {name}: {ok} {pm.width()}x{pm.height()} size={os.path.getsize(path) if ok else 0}", flush=True)
            if not ok:
                raise RuntimeError("failed to save " + path)

        def apply_theme(mode: str) -> None:
            w.theme.set_preference(mode)
            # Also repaint explicitly in case the resolved scheme was already `mode`
            # (ThemeManager then emits no change signal).
            w.titlebar.update()
            w.sidebar.update()
            w.overlay.update()
            for page in w.pages.values():
                try:
                    page.on_theme_changed()
                except Exception:
                    pass
            w.settings_page.refresh_from_settings()
            pump(360)
            print(f"theme -> {mode} (resolved {w.theme.resolved})", flush=True)

        pump(450)
        print("window", w.size().width(), "x", w.size().height(), "initial page", w.current_page_key, flush=True)

        # ============================================================ seed data
        # ---- world clock: add Paris to the four starter cities
        ok, msg = w.world_page.add_city(ts.CITY_BY_ID["paris"])
        print("world add paris:", ok, msg, [c.id for c in w.world_page.cities], flush=True)

        # ---- alarms
        asvc = w.alarm_service
        asvc.add_alarm(6, 0, "Meditation", repeat=True, repeat_days=[0, 1, 2, 3, 4, 5, 6], sound="Sunrise", snooze_minutes=15)
        asvc.add_alarm(7, 30, "Morning walk", repeat=True, repeat_days=[0, 1, 2, 3, 4], sound="Sunrise", snooze_minutes=15)
        asvc.add_alarm(9, 0, "Weekend hike", repeat=True, repeat_days=[5, 6], sound="Classic", snooze_minutes=20)
        asvc.add_alarm(18, 45, "Evening tea", repeat=False, sound="Chimes", snooze_minutes=10)
        asvc.add_alarm(20, 0, "Call family", repeat=True, repeat_days=[6], sound="Chimes", snooze_minutes=10)
        asvc.add_alarm(22, 15, "Wind down", enabled=False, repeat=False, sound="Classic", snooze_minutes=10)
        w.alarm_page.build_cards()
        w.alarm_page.refresh_from_service()
        print("alarms:", [(a.display_time(), a.period(), a.label, a.enabled, a.repeat_days) for a in asvc.alarms], flush=True)

        # ---- timers: replace the starter presets with a staged, deterministic set
        for item in list(w.timer_service.timers):
            w.timer_service.delete_timer(item.id)
        tc = [5000.0]
        w.timer_service._clock = lambda: tc[0]
        tea = w.timer_service.add_timer("Steep green tea", 240)
        pizza = w.timer_service.add_timer("Pizza in the oven", 900)
        bread = w.timer_service.add_timer("Bread proof", 2700)
        w.timer_service.add_timer("French press", 180)
        w.timer_service.add_timer("Laundry", 2400)
        w.timer_service.add_timer("Evening wind-down", 600)
        w.timer_page.build_cards()
        for it in (tea, pizza, bread):
            w.timer_service.start(it.id)
        tc[0] = 5124.0
        w.timer_service.pause(bread.id)
        w.timer_service.tick()
        w.timer_page.refresh_cards()
        pump(150)
        print("timers:", [(t.name, t.state, t.remaining_ms) for t in w.timer_service.timers], flush=True)

        # ---- focus: history + a live 25-minute session paused at the 10-minute mark
        fs = w.focus_service
        today = date.today()
        fs._credit(2400, today)                      # 40 min earlier today
        fs._credit(3600, today - timedelta(days=1))  # 60 min yesterday
        fs._credit(1800, today - timedelta(days=2))  # 30 min two days ago
        fs._save_history()
        fs.update_settings(focus_minutes=25, ambient_sound="Soft rain")
        w.focus_page.refresh_from_settings()
        fnow = [1000.0]
        fs._clock = lambda: fnow[0]
        w.focus_page._start()
        fnow[0] = 1600.0  # 10 minutes elapsed -> 15:00 remaining, 50 focus minutes today
        pump(350)
        print(
            "focus:",
            fs.phase,
            "paused", fs.paused,
            "remaining", round(fs.remaining_seconds(), 1),
            "today_min", fs.today_minutes(),
            "yesterday_min", fs.yesterday_minutes(),
            "streak", fs.streak_days(),
            "goal%", round(fs.goal_progress() * 100, 1),
            "ring_time", w.focus_page.ring_time.text(),
            "completed", w.focus_page.completed_label.text(),
            "ring_a11y", w.focus_page.goal_ring.accessibleName(),
            "sound", snd.debug_status(),
            flush=True,
        )

        sw_done = False

        for mode in ("dark", "light"):
            apply_theme(mode)

            # ===================================================== world clock
            w.set_page("world", animate=False)
            pump(600)
            shot(mode, "world-clock")

            w.world_page.open_compare()
            pump(480)
            card = w.overlay.card
            print(f"[{mode}] compare card:", type(card).__name__, [o for o in [card.select_a.value, card.select_b.value]], flush=True)
            card.select_a.set_value("London, UK", emit=True)
            card.select_b.set_value("Tokyo, Japan", emit=True)
            pump(240)
            print(f"[{mode}] compare text:", card.time_a.text(), "|", card.time_b.text(), "|", card.diff_label.text(), flush=True)
            shot(mode, "world-compare")
            click("compare-close")
            pump(480)
            assert not w.overlay.is_open, "compare overlay should be closed"

            # ========================================================= alarms
            w.set_page("alarm", animate=False)
            pump(400)
            shot(mode, "alarms")

            w.alarm_page.open_add()
            pump(500)
            card = w.overlay.card
            assert type(card).__name__ == "AlarmEditorCard", type(card).__name__
            card.picker.set_values([5, 45, 1], emit=True)  # 6:45 PM
            card.name_edit.setText("Evening walk")
            pump(120)
            click("alarm-repeat")
            click("day-chip-6")  # Sunday off
            click("day-chip-5")  # Saturday off -> Monday..Friday remain
            card.sound_select.set_value("Sunrise", emit=True)
            card.snooze_select.set_value("15 minutes", emit=True)
            pump(260)
            print(
                f"[{mode}] editor:",
                card.picker.values,
                card.picker.value_text(),
                card.picker.accessibleName(),
                "| name:", card.name_edit.text(),
                "| repeat:", card.repeat_check.isChecked(),
                "| days:", [(c.weekday, c.isChecked()) for c in card.day_chips],
                "| sound:", card.sound_select.value,
                "snooze:", card.snooze_select.value,
                "| preview btn:", card.preview_btn.objectName(), card.preview_btn.size().width(), card.preview_btn.size().height(),
                flush=True,
            )
            shot(mode, "alarm-editor")
            click("alarm-cancel")
            pump(520)
            assert not w.overlay.is_open, "alarm editor should be closed"
            print(f"[{mode}] alarms after cancel:", [a.label for a in asvc.alarms], flush=True)

            # ========================================================= timers
            w.set_page("timer", animate=False)
            pump(400)
            w.timer_page.refresh_cards()
            shot(mode, "timers")

            w.open_expanded_timer(tea.id)
            pump(480)
            shot(mode, "timer-expanded")
            click("expanded-restore")
            pump(480)
            assert w._expanded_view is None, "expanded timer should be closed"

            # ====================================================== stopwatch
            w.set_page("stopwatch", animate=False)
            pump(350)
            if not sw_done:
                page = w.stopwatch_page
                sclock = [500.0]
                page.service._clock = lambda: sclock[0]
                click("stopwatch-toggle", wait=140)
                for moment in (512.4, 528.2, 539.75):
                    sclock[0] = moment
                    click("stopwatch-lap", wait=160)
                sclock[0] = 546.1
                pump(140)
                print(
                    "stopwatch:",
                    page.face.accessibleName(),
                    [(l.number, round(l.lap_time, 3), round(l.total, 3)) for l in page.service.laps],
                    "best/worst", page.service.best_worst_numbers(),
                    "controls", page.toggle_btn.accessibleName(), page.toggle_btn.icon_name,
                    "reset_enabled", page.reset_btn.isEnabled(), "lap_enabled", page.lap_btn.isEnabled(),
                    flush=True,
                )
                sw_done = True
            else:
                pump(160)
            # Keep keyboard focus off the round buttons so the palette matches across themes.
            w.stack.setFocus(Qt.FocusReason.OtherFocusReason)
            pump(80)
            shot(mode, "stopwatch")

            # ========================================================== focus
            w.set_page("focus", animate=False)
            pump(550)
            fp = w.focus_page
            print(
                f"[{mode}] focus page:",
                fp.active_title.text(),
                fp.ring_time.text(),
                fp.ring_sub.text(),
                fp.phase_note.text(),
                "| ring", round(fp.ring.progress(), 3), fp.ring.color_key,
                "|", fp.completed_label.text(),
                "yesterday", fp.yesterday_value.text(),
                "streak", fp.streak_value.text(),
                "| goal", fp.goal_ring.accessibleName(),
                "| ambient", fp.ambient_select.value,
                "| sound", snd.debug_status(),
                flush=True,
            )
            shot(mode, "focus")

            # ======================================================= settings
            w.set_page("settings", animate=False)
            pump(400)
            if not w.settings_page.periods_panel.isVisible():
                click("focus-periods-toggle")
                pump(320)
            print(
                f"[{mode}] settings:",
                "theme_select", w.settings_page.theme_select.value,
                "| expanded", w.settings_page.periods_panel.isVisible(),
                "| short/long/periods", w.settings_page.short_stepper.value(), w.settings_page.long_stepper.value(), w.settings_page.periods_stepper.value(),
                flush=True,
            )
            shot(mode, "settings")
            click("focus-periods-toggle")
            pump(260)

            # ============================================== timer finished alert
            # Let the running "Steep green tea" timer reach zero; the other staged
            # timers keep running so the page behind the alert stays tidy.
            w.set_page("timer", animate=False)
            pump(380)
            tc[0] = 5241.0
            w._main_tick()
            pump(560)
            card = w.overlay.card
            print(f"[{mode}] timer alert:", w._current_alert, type(card).__name__ if card is not None else None, "tea state:", tea.state, "card timer:", getattr(card, "timer", None) and card.timer.name, snd.debug_status(), flush=True)
            assert w._current_alert is not None and w._current_alert[0] == "timer", w._current_alert
            assert tea.state == "finished", tea.state
            shot(mode, "timer-finished")
            click("timer-dismiss-btn")
            pump(560)
            print(f"[{mode}] after timer dismiss:", w._current_alert, tea.state, "overlay_open", w.overlay.is_open, snd.debug_status(), flush=True)
            assert w._current_alert is None and not w.overlay.is_open, (w._current_alert, w.overlay.is_open)
            assert tea.state == "idle", tea.state
            # Put the timer board back into the exact staged state for the next pass.
            tc[0] = 5000.0
            for it in (tea, pizza, bread):
                w.timer_service.reset(it.id)
            for it in (tea, pizza, bread):
                w.timer_service.start(it.id)
            tc[0] = 5124.0
            w.timer_service.pause(bread.id)
            w.timer_service.tick()
            w.timer_page.refresh_cards()
            pump(200)
            print(f"[{mode}] timers restored:", [(t.name, t.state, t.remaining_ms) for t in w.timer_service.timers], flush=True)

            # ================================================ ringing alarm alert
            w.set_page("alarm", animate=False)
            pump(380)
            alarm = next(a for a in asvc.alarms if a.label == "Morning walk")
            alarm.next_fire = datetime.now().astimezone() - timedelta(seconds=1)
            w._check_alarms()
            w._pump_alerts()
            pump(600)
            card = w.overlay.card
            print(
                f"[{mode}] alarm alert:", w._current_alert,
                type(card).__name__ if card is not None else None,
                "| title", card.label_widget.text() if card is not None else None,
                "| time", card.time_label.text() if card is not None else None,
                "| info", card.info_label.text() if card is not None else None,
                "| snooze", card.snooze_btn.text() if card is not None else None,
                "| sound", snd.debug_status(),
                flush=True,
            )
            assert w._current_alert is not None and w._current_alert[0] == "alarm", w._current_alert
            shot(mode, "alarm-ringing")
            click("alarm-dismiss-btn")
            pump(650)
            print(
                f"[{mode}] after alarm dismiss:", w._current_alert,
                "overlay_open", w.overlay.is_open,
                "enabled", alarm.enabled, "ringing", asvc.is_ringing(alarm.id),
                "next_fire", alarm.next_fire.isoformat() if alarm.next_fire else None,
                "sound", snd.debug_status(),
                flush=True,
            )

        print("sound status:", snd.debug_status(), flush=True)
        print("alert history:", snd.alert_history, flush=True)
        print("chime history:", snd.chime_history, flush=True)
        print("ambient history:", snd.ambient_history, flush=True)
        print("final focus sound:", snd.debug_status(), "focus remaining", round(fs.remaining_seconds(), 1), flush=True)
        print("GALLERY_OK", flush=True)
        return 0
    except Exception:
        traceback.print_exc()
        return 1
    finally:
        if w is not None:
            try:
                w._ticker.stop()
            except Exception:
                pass
        if snd is not None:
            try:
                snd.stop_all()
            except Exception:
                pass
        if w is not None:
            try:
                w.close()
                pump(120)
            except Exception:
                pass
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
