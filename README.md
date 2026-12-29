# Clock for Windows

[![Tests](https://github.com/palivaan8-ux/WindowsClock/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/palivaan8-ux/WindowsClock/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/palivaan8-ux/WindowsClock?display_name=tag&sort=semver)](https://github.com/palivaan8-ux/WindowsClock/releases/latest)
[![License: MIT](https://img.shields.io/github/license/palivaan8-ux/WindowsClock)](LICENSE)
[![Platform: Windows 10/11](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0078D4)](#requirements)
[![Python 3.15](https://img.shields.io/badge/Python-3.15-3776AB)](.github/workflows/tests.yml)

A local-first Windows desktop Clock built with **Python and PySide6** — no HTML, CSS, JavaScript, Electron or embedded browser. It is inspired by the Windows 11 Clock app, with a custom frameless Fluent interface, live World Clock map, Alarms, Timers, a Stopwatch, Focus sessions, and light/dark themes. Every control in the interface is connected to working behavior.

**Version 1.0.1** · Windows 10/11 · CPython + PySide6 6.12.1 · Open source under the [MIT License](LICENSE)

**[Download installer for Windows](https://github.com/palivaan8-ux/WindowsClock/releases/download/v1.0.1/Clock-Setup-1.0.1.exe)** · [Portable Clock.exe](https://github.com/palivaan8-ux/WindowsClock/releases/download/v1.0.1/Clock.exe) · [SHA-256 checksums](https://github.com/palivaan8-ux/WindowsClock/releases/download/v1.0.1/SHA256SUMS.txt)

[Highlights](#highlights) · [Screenshots](#screenshot-gallery) · [Install and launch](#install-and-launch) · [Contributing](CONTRIBUTING.md)

> **If Clock is useful to you, please [star the repository](https://github.com/palivaan8-ux/WindowsClock/stargazers).** It helps other Windows users discover the project.

![Clock focus page in the dark theme](docs/screenshots/dark/focus.png)

## Highlights

| | |
| --- | --- |
| **World Clock** | 177 built-in locations, live times and dates, day/night map, local-time row, add/remove locations, and a two-clock comparison flyout with UTC offsets and hour/minute differences. |
| **Alarms** | Create, edit, enable/disable and delete alarms; one-time or repeat on chosen weekdays; three sounds with preview; configurable snooze; looping full-window ring alert with Snooze and Dismiss. |
| **Timers** | Multiple timers running at once, pause/resume, reset, edit, delete, a distraction-free expanded timer, and a looping finish alert with Restart and Dismiss. |
| **Stopwatch** | Monotonic timing to centiseconds, pause/resume without counting paused time, laps with cumulative totals, fastest/slowest lap highlighting, reset. |
| **Focus sessions** | 30–240 minute focus periods (30 minutes by default and never shorter) with automatic short and long breaks, pause/resume, skip breaks or skip-break mode, ambient sound, daily goal ring, completed/yesterday minutes, and streaks. |
| **Personalization** | Warm charcoal + coral dark theme, warm off-white + red light theme, or follow Windows. Fluent card layouts, custom vector icons, rings, flyouts and smooth motion. |
| **Local & private** | No account, telemetry, network calls or cloud sync. State is saved in a single per-user JSON file. |

## Screenshot gallery

All 22 screenshots below were captured from the running PySide6 application at **1500 × 900**, once per theme.

> **About the sample data:** the gallery uses a throw-away profile staged with five cities, six alarms, six timers, sample focus history and an in-progress focus session so the screens are easy to evaluate. A first launch starts with four cities, no alarms, four preset timers (1, 3, 5 and 10 minutes) and empty focus history. The screenshots use the build machine's local time zone (UTC+05:30); because the clocks show real time, the dark and light captures can differ slightly where they were taken between passes.

| Dark | Light |
| :---: | :---: |
| **World Clock** — live map, city rows and offset from local time | **World Clock** — light palette and map treatment |
| ![World Clock, dark](docs/screenshots/dark/world-clock.png) | ![World Clock, light](docs/screenshots/light/world-clock.png) |
| **Compare Clocks** — times, dates and difference between two locations | **Compare Clocks** — same comparison in the light theme |
| ![Compare Clocks flyout, dark](docs/screenshots/dark/world-compare.png) | ![Compare Clocks flyout, light](docs/screenshots/light/world-compare.png) |
| **Alarms** — alarm cards with toggles, repeat days and status | **Alarms** — light theme |
| ![Alarm cards, dark](docs/screenshots/dark/alarms.png) | ![Alarm cards, light](docs/screenshots/light/alarms.png) |
| **Alarm editor** — wheel time picker, weekday chips, sound and snooze | **Alarm editor** — light theme |
| ![Add alarm flyout, dark](docs/screenshots/dark/alarm-editor.png) | ![Add alarm flyout, light](docs/screenshots/light/alarm-editor.png) |
| **Timers** — running, paused and idle countdown rings | **Timers** — light theme |
| ![Timer cards, dark](docs/screenshots/dark/timers.png) | ![Timer cards, light](docs/screenshots/light/timers.png) |
| **Expanded timer** — a running timer fills the window | **Expanded timer** — light theme |
| ![Expanded timer view, dark](docs/screenshots/dark/timer-expanded.png) | ![Expanded timer view, light](docs/screenshots/light/timer-expanded.png) |
| **Stopwatch** — large face, lap totals and fastest/slowest badges | **Stopwatch** — light theme |
| ![Stopwatch with laps, dark](docs/screenshots/dark/stopwatch.png) | ![Stopwatch with laps, light](docs/screenshots/light/stopwatch.png) |
| **Focus** — active session, daily progress ring and ambient sound | **Focus** — light theme |
| ![Focus session page, dark](docs/screenshots/dark/focus.png) | ![Focus session page, light](docs/screenshots/light/focus.png) |
| **Settings** — focus periods expanded, sound toggles, theme and data | **Settings** — light theme |
| ![Settings page, dark](docs/screenshots/dark/settings.png) | ![Settings page, light](docs/screenshots/light/settings.png) |
| **Timer finished** — looping bell alert with Restart and Dismiss | **Timer finished** — light theme |
| ![Timer finished alert, dark](docs/screenshots/dark/timer-finished.png) | ![Timer finished alert, light](docs/screenshots/light/timer-finished.png) |
| **Alarm ringing** — the ringing alarm with its snooze choice | **Alarm ringing** — light theme |
| ![Ringing alarm alert, dark](docs/screenshots/dark/alarm-ringing.png) | ![Alarm ringing alert, light](docs/screenshots/light/alarm-ringing.png) |

## Requirements

- **OS:** Windows 10 or Windows 11 (64-bit). Developed and verified on Windows 11; Windows 10, ARM64 and other platforms are untested.
- **Packaged builds:** the installer and portable `Clock.exe` are self-contained for Windows x64. They need no Python installation and no separate packages.
- **Running from source:** CPython with PySide6 6.12.1 support. This project was built and verified with **Python 3.15.2**; the project-local `.venv` uses it. Runtime dependencies are `PySide6==6.12.1` and `tzdata>=2025.2` (see `requirements.txt`). Internet access is needed only to install packages; the app itself runs offline.
- **Display:** default window 1500 × 900, resizable down to 1120 × 700; maximize for smaller screens.

## Install and launch

### Option 1: Windows installer (recommended)

Download **[Clock-Setup-1.0.1.exe](https://github.com/palivaan8-ux/WindowsClock/releases/download/v1.0.1/Clock-Setup-1.0.1.exe)** from the official [v1.0.1 release](https://github.com/palivaan8-ux/WindowsClock/releases/tag/v1.0.1) and run it. The Inno Setup installer:

- installs `Clock.exe` and its bundled runtime into a per-user app folder — no administrator rights or Python installation are required;
- adds a **Clock** shortcut to the Start Menu, with an optional desktop shortcut;
- registers an uninstaller under Windows **Installed apps**, and removes its files and shortcuts when uninstalled;
- includes the project [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) in the install folder.

### Option 2: Portable Clock.exe

Prefer no installer? Download **[Clock.exe](https://github.com/palivaan8-ux/WindowsClock/releases/download/v1.0.1/Clock.exe)**, place it in any folder you like, and double-click it. It is a single-file PyInstaller build with the same runtime, icons, map and sounds; it creates no shortcuts or uninstall entry.

> **Unsigned builds:** neither `Clock.exe` nor the installer is code-signed, so Windows SmartScreen may warn on first launch. Download them only from this repository's release page, and compare their SHA-256 hashes with [SHA256SUMS.txt](https://github.com/palivaan8-ux/WindowsClock/releases/download/v1.0.1/SHA256SUMS.txt) if you wish to verify them.

### Option 3: Run from source

From a clone or extracted source folder, open PowerShell in the project directory and create a local environment:

```powershell
py -3.15 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Then launch Clock:

```powershell
# Start without a console window (uses pythonw):
.\run_clock.bat

# Or run in the foreground for logs:
.\.venv\Scripts\python.exe main.py

# Check the version:
.\.venv\Scripts\python.exe main.py --version    # Clock 1.0.1
```

The virtual environment is local and never committed to git. If `py -3.15` is not available, use `python -m venv .venv` with CPython 3.15 on `PATH`. `run_clock.bat` changes to its own folder, so it can be double-clicked or launched from a shortcut; it prefers `.venv\Scripts\pythonw.exe` and otherwise falls back to a `pythonw`/`python` on `PATH`, so install the requirements in whichever interpreter it will use. Internet access is needed only for this setup step.

Running from source or the portable `Clock.exe` does not modify Windows Clock files or system settings. The Inno Setup installer creates only its own per-user app folder, shortcuts and standard uninstall registration, all removed by its uninstaller. In every mode, Clock's own state is written only to its data folder (see [Data, privacy and configuration](#data-privacy-and-configuration)); the original Microsoft Clock app is never modified.

## Using Clock

### World Clock

- Opens with **Redmond, New York, London and Tokyo**, plus a **Local time** row that always reflects the computer's time zone. Times update live; each city row shows its date and offset relative to local time, with sun/moon day-night cues.
- The map is a custom-painted equirectangular world map with day/night shading and pins for the selected cities.
- **Add location** (bottom-right `+`) opens a search flyout. Type a city or country name, choose a suggestion (or press Enter to accept the first match), then **Add**. Adding an unknown place or a city that is already on the clock shows an error. **Cancel** or Esc closes the flyout.
- **Edit locations** (pencil) toggles edit mode and reveals a remove button on each removable city row. **Local time** is permanent.
- **Compare clocks** opens a flyout with two independent selectors drawn from the current cities plus **Local time**. It shows each location's current time and date and a readable sentence such as “London, UK is 9 hours behind Tokyo, Japan.”

### Alarms

- **Add alarm** (`+`) opens an editor with a scroll/wheel time picker (hour 1–12, minute, AM/PM), alarm name, **Repeat alarm**, weekday chips (Su through Sa), sound, and snooze time. On first launch there are no alarms.
- **Sounds:** Chimes, Sunrise and Classic. Choosing a sound or pressing the small play button previews it; closing the editor stops the preview.
- **Repeat:** leave Repeat off for a one-time alarm, or turn it on to select weekdays. With Repeat on, at least one day stays selected; toggling Repeat on selects every day. A one-time alarm switches itself off after it rings.
- **Snooze:** 5, 10, 15, 20, 30 or 60 minutes. A snoozed alarm re-rings later and keeps its snooze across an app restart.
- Toggle an alarm on or off directly on its card. Click a card (or focus it and press Enter/Space) to edit; **Save** applies changes and **Cancel** discards them.
- **Edit alarms** (pencil) exposes per-card delete buttons. Deleting asks for confirmation.
- When an alarm is due, the app restores from minimized if needed, closes a dismissible editor, and shows a ring alert with the alarm name, time, repeat summary, sound and snooze duration. Its sound loops until **Snooze** or **Dismiss**. Repeating alarms stay enabled; one-time alarms turn off once they ring.

### Timers

- First launch includes four presets: **1 min**, **3 min**, **5 min** and **10 min**. Each card has a progress ring, remaining time, play/pause and reset controls.
- **Add timer** (`+`) opens an editor with hour (00–99), minute and second wheel pickers, plus a name (defaults to the next free name such as “Timer (1)”). Durations must be between **1 second and 99:59:59**; invalid durations show an inline error. Saving a new name/blank name falls back to the generated name.
- Use a card's play button to **start** or **pause**, and reset to return it to its full duration. Several timers can run at the same time. Reset is available while running as well as while paused, so it also acts as an immediate stop.
- The diagonal-arrow button opens the **expanded timer**: a full-window ring view with large remaining time, play/pause, reset and a restore button. Esc exits the expanded view. The timer keeps running while expanded.
- **Edit timers** (pencil) exposes edit and delete controls. Editing a timer saves the new name/duration and returns it to the full new duration.
- When a timer reaches zero it changes to finished, the card shows `00:00:00`, and a **Timer finished** alert appears with a looping bell. **Restart** resets and starts the timer again from its full duration; **Dismiss** acknowledges it and returns it to idle at full duration. If several timers finish together, alerts are queued and shown one after another.

### Stopwatch

- **Start** begins timing; the same button becomes **Stop** and pauses it. Resume continues from the accumulated elapsed time — paused time is never counted. **Reset** stops the stopwatch and clears elapsed time and laps.
- **Lap** records a split while running. The face displays `HH:MM:SS.cc`; the lap table lists each lap's split time and cumulative total. From two laps onward, the fastest and slowest laps are marked. Tied fastest/slowest laps are handled without inventing a worst lap.
- Timing uses a monotonic clock and keeps running while you visit other pages. Stopwatch state is intentionally runtime-only and starts fresh after closing the app.

### Focus sessions

- On the Focus page, choose a **focus duration** from 30 to 240 minutes; the default is **30 minutes**, and the session cannot be reduced below 30. Optionally tick **Skip breaks** (focus periods then run back-to-back), and press **Start focus session**. A hint explains the next break. The other defaults are 5-minute short breaks, a 15-minute long break after every 4 focus periods, and breaks not skipped. Saved preferences below 30 minutes from an older version load as 30 minutes.
- While active, the card shows the phase (Focusing, Short break, Long break, or Paused), a live progress ring and remaining time.
  - **Pause** freezes the countdown; **Resume** continues it. Paused time is excluded from progress and earned focus minutes.
  - During a break, **Skip break** ends the break immediately and starts the next focus period. During a focus period, **End session** stops the session while keeping the focus minutes already earned.
  - Ambient sound plays only during an active, unpaused focus period. Choose **None**, **Soft rain** or **Brown noise** on the Focus page; the loop stops on pause, break, or end, and resumes on continuing focus.
- When a focus period ends — after 30 minutes with the default duration — the app automatically moves to a short break. After the configured number of focus periods (default 4) the next break is the longer one; after a break the next focus period starts automatically. If you choose a longer focus duration, the break starts when that period completes. Chimes mark the boundaries when enabled in Settings.
- **Daily progress:** the right-hand card shows a goal ring with percent complete, completed focus minutes today, yesterday's focus minutes and the current streak. Streaks count consecutive days with at least one focused minute, anchored to today or yesterday. The pencil button opens **Edit daily goal**, accepting a whole number from 5 to 720 minutes (default 60).
- Focus settings and history persist. The live session itself is runtime-only: if the app closes mid-session, the unfinished session is not resumed; minutes already credited remain in history.

### Settings

- **Focus periods** (expand with the chevron): short break length 1–60 minutes, long break length 1–240 minutes, and long break after 2–12 focus periods. The long break cannot be shorter than the short break; invalid values show an inline error and are not saved. Changes are saved immediately and apply to future phase transitions.
- **End of session sound** and **End of break sound** are independent toggles for the focus chimes.
- **App theme:** Use system setting, Light or Dark. The choice is saved; system mode follows Windows' app color scheme and updates when it changes.
- **Clear focus history:** confirmation dialog; removes completed focus minutes and streak data while keeping alarms, timers, cities and settings.
- **About app:** shows Clock version 1.0.1.

### Keyboard and pointer behavior

- `Tab` / `Shift+Tab` move through actionable controls; `Space` activates focused buttons and toggles. `Enter` activates buttons, saves from text fields and the daily-goal input, and opens an alarm card; `Enter` on a timer card starts or pauses it unless its play/reset button has focus.
- Wheel pickers support mouse clicks on the chevrons, mouse wheel scrolling over a column, `Left`/`Right` to choose a column, `Up`/`Down` to change the selected value, and `PageUp`/`PageDown` to jump by five.
- `Esc` closes dismissible flyouts (editors, Compare clocks, confirmations, Add location) and exits the expanded timer. Clicking the dimmed backdrop does the same for dismissible flyouts.
- **Ringing alarm and finished timer alerts are not dismissible with Esc or the backdrop.** Choose Snooze, Dismiss or Restart as appropriate.
- A due alert takes precedence over an open dismissible editor; that editor closes and the alert takes focus. Alerts from multiple alarms/timers are queued.
- The custom title bar provides Minimize, Maximize/Restore and Close, and supports dragging and double-click maximize. The window is resizable down to 1120 × 700.

## Data, privacy and configuration

All app data is local. On Windows the default state file is:

```text
%LOCALAPPDATA%\WindowsClock\state.json
```

It saves the theme preference, last open page, world-clock city IDs, alarms (including pending snoozes), focus settings, focus history, and timer definitions. Running timer progress, an active focus session, the stopwatch, and queued alerts are not persisted. Writes are atomic (`state.json.tmp` then replace). If the JSON file is corrupt, it is moved aside to `state.json.corrupt-<timestamp>` and the app starts with defaults.

| Environment variable | Purpose |
| --- | --- |
| `WINDOWSCLOCK_DATA_DIR` | Store `state.json` in this folder instead of `%LOCALAPPDATA%\WindowsClock`. Useful for isolated profiles and tests. |
| `WINDOWSCLOCK_SOUND_BACKEND` | `auto` (default), `qt`, `winsound` or `dummy`. `auto` uses Qt Multimedia when a Qt application exists and falls back to Windows `winsound`. `dummy` records playback without emitting sound and is used by tests. |
| `WINDOWSCLOCK_REDUCE_MOTION` | Set to `1` (also `true`/`yes`) to disable page fades and flyout animation. |

To reset the app, close it and delete `state.json` (or the `%LOCALAPPDATA%\WindowsClock` folder). **Clear focus history** in Settings resets only focus progress. No data leaves the computer.

## Project structure

```text
WindowsClock/
├─ main.py                     Entry point, Qt application setup, --version
├─ run_clock.bat               Console-free Windows launcher
├─ requirements.txt            Runtime dependencies (PySide6, tzdata)
├─ requirements-build.txt      Packaging dependencies (PyInstaller, Pillow)
├─ README.md                   User guide, gallery, architecture and verification
├─ LICENSE                     MIT License
├─ AGENTS.md                   Repo guidance and review rules for Codex and other agents
├─ CONTRIBUTING.md             Setup, checks, contribution and asset rules
├─ CODE_OF_CONDUCT.md          Contributor Covenant 2.1
├─ SECURITY.md                 Supported versions and private reporting
├─ CHANGELOG.md                Notable changes
├─ THIRD_PARTY_NOTICES.md      Dependency and bundled-data licensing notes
├─ .github/
│  ├─ ISSUE_TEMPLATE/          Bug report and feature request forms
│  ├─ workflows/tests.yml      Windows CI: install, compile, version, tests
│  ├─ PULL_REQUEST_TEMPLATE.md
│  └─ dependabot.yml           Monthly grouped dependency updates
├─ assets/
│  ├─ icons/                   35 original SVG icons ({color} tinted at runtime) + generated app_clock.ico
│  ├─ maps/ne_110m_land.geojson  Natural Earth 1:110m land polygons (127 features)
│  └─ sounds/                  8 original synthesized mono WAVs (44.1 kHz, 16-bit)
├─ packaging/
│  └─ Clock.version_info.txt   Windows EXE version metadata for PyInstaller
├─ installer/
│  └─ Clock.iss                Inno Setup per-user installer definition
├─ services/                   Qt-free logic, independently unit-tested
│  ├─ paths.py                 Paths and version
│  ├─ storage.py               Atomic JSON storage + corrupt-file backup
│  ├─ time_service.py          177-city database, search, time-zone math
│  ├─ alarm_service.py         Alarm model, scheduling, snooze, repeat days
│  ├─ timer_service.py         Countdown state machine and persistence
│  ├─ stopwatch_service.py     Monotonic stopwatch, laps, best/worst
│  ├─ focus_service.py         Focus phases, breaks, stats, goal, history
│  └─ sound_service.py         Qt Multimedia / winsound / dummy backends
├─ ui/
│  ├─ theme.py                 Light/dark token palettes, QSS, ThemeManager
│  ├─ icons.py                 SVG rendering and tinting
│  ├─ widgets.py               Custom Fluent controls, rings, flyouts, overlay host
│  ├─ chrome.py                Custom title bar, sidebar navigation, buttons
│  ├─ overlays.py              Editors, confirmations, Compare Clocks, alerts
│  ├─ main_window.py           Window, pages, 33 ms ticker, alert coordinator
│  └─ pages/
│     ├─ world.py              Map, city rows, search/compare/remove flows
│     ├─ alarm.py              Alarm cards and edit-mode page
│     ├─ timer.py              Timer cards and edit-mode page
│     ├─ expanded_timer.py     Large single-timer view
│     ├─ stopwatch.py          Stopwatch face and lap table
│     ├─ focus.py              Idle/active session cards and stats
│     └─ settings.py           Expandable focus periods, theme and data controls
├─ scripts/
│  ├─ generate_icons.py        Regenerates the SVG icon set
│  ├─ generate_sounds.py       Regenerates the WAV assets with the stdlib
│  ├─ capture_screenshots.py   Real-GUI capture of all 22 gallery images
│  ├─ generate_app_icon.py     Renders app_clock.ico from the original SVG
│  └─ build_windows_installer.ps1  Builds Clock.exe with PyInstaller, then the Inno Setup installer
├─ tests/
│  ├─ test_services.py         35 unit tests for services and storage
│  └─ test_gui.py              16 offscreen PySide6 GUI tests
└─ docs/screenshots/{dark,light}/  22 reviewed 1500×900 PNGs
```

### Design notes

- **Architecture:** `services/` holds UI-independent models and state machines; `ui/` contains PySide6 widgets and pages. Pages talk to the main window controller, which owns the 33 ms ticker, theme changes and the single in-window overlay host. No service imports Qt.
- **Look and feel:** a frameless `QMainWindow` with a custom 34 px title bar and 280 px sidebar; painted Fluent cards with rounded corners, Segoe UI Variable typography with Segoe UI/Arial fallbacks, custom progress rings, wheel pickers and toggle switches. Windows 11 gets rounded window corners through DWM where available.
- **Palettes:** dark uses warm charcoal surfaces (`#1f221a` sidebar, `#252a23` main, `#32332e` cards) with a coral accent (`#f46762`); light uses warm off-whites (`#f1f1ee`, `#f8f8f6`, white cards) with red (`#d8524d`).
- **Motion:** short page fades and flyout slide/fade animations; disabled with `WINDOWSCLOCK_REDUCE_MOTION=1`.
- **Audio:** three independent Qt Multimedia `QSoundEffect` channels (alert loop, chime, ambient loop) at fixed volumes 0.9 / 0.85 / 0.42. The alert channel loops until the alert is answered or the app closes. `winsound` is a fallback and uses Windows' shared `PlaySound` channel.
- **Assets:** all icons and sounds are original works generated by the scripts in `scripts/` (the sounds are synthesized, not Microsoft recordings). The land map is derived from Natural Earth's public-domain 1:110m land layer. No Microsoft assets are redistributed in this project; the original Windows Clock app was used only as a visual/behavioral reference and was never modified.

## Tests and verification

The automated suites need no display, speakers or network: GUI tests force Qt's `offscreen` platform, a fresh temporary `Storage`, the silent `dummy` sound backend and reduced motion. Run everything from the project root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

**Latest full run: 51 tests passed in 39.4 seconds — 35 service tests + 16 GUI tests.**

| Area | Service coverage (`tests/test_services.py`) | GUI coverage (`tests/test_gui.py`) |
| --- | --- | --- |
| Storage | Atomic round-trip, corruption backup, env-override path | Persistence across window recreation, last page |
| World Clock | City database, search, time/date math, offsets, DST | Defaults, add/search/duplicate validation, compare, edit-mode remove, persistence |
| Alarms | One-time alarms, next-day scheduling, repeat days, snooze + re-ring, snooze across restart, toggle/edit/delete, validation | Add/edit/cancel/delete confirmation, weekday chips, sound preview, toggle, ringing alert, snooze/dismiss, pre-emption |
| Timers | Defaults, multiple running timers, pause/resume/finish, formatting, edit/delete/validation, empty-state persistence | Add/edit/delete, start/pause/reset, finished alert and dismiss, expanded view, queued alerts |
| Stopwatch | Start/stop, laps, totals, best/worst, formatting | Start/lap/stop/resume/reset and displayed laps |
| Focus | 30-minute minimum/default, legacy short-value fallback, break at the 30-minute boundary, full focus→short-break→long-break cycle, skip breaks, pause exclusion, settings validation, stats/streak/clear, large time jumps | 30-minute bound and typed clamping, 45-minute custom session, start/pause/skip/end, break at period end, ambient sound, long-break chimes, goal editor validation, period steppers/toggles |
| Themes & chrome | — | Theme selection, repaint, persistence and system mode; overlay Esc/backdrop/buttons; sidebar navigation |
| Sound | Dummy channel behavior; Qt backend integer loop-count regression and error reporting | Alert loops, previews, chimes, ambient lifecycle and cleanup |

Additional verification performed on the Windows build machine:

- `.\.venv\Scripts\python.exe -m compileall -q main.py services ui tests scripts` exits successfully, and `main.py --version` prints `Clock 1.0.1`.
- The real Windows GUI was exercised through `scripts/capture_screenshots.py` from the project environment to stage and capture all 22 gallery screenshots, including timer-finished and alarm-ringing alert flows and their dismissal/cleanup. The capture uses a throw-away `Storage` folder and the silent `dummy` backend, ends with `GALLERY_OK`, and removes its temporary profile.
- A real Qt Multimedia probe on the build machine (Windows platform, one detected output: `Speakers (Realtek High Definition Audio)`) exercised all eight WAV files: `auto` resolves to `qt`; the alert loop starts; all five files used as one-shot chimes start (`isPlaying() == True`); both ambient loops start with infinite loop count; and alerts, chimes and ambient return to idle after stopping. The `winsound` fallback accepted the same calls without error. Actual loudness depends on the machine's output device and volume; automated tests use `dummy` and do not assert audible output.
- Launching `main.py` through the project `.venv` and launching via `run_clock.bat` both created a visible window titled `Clock` at 1500 × 900 on the real Windows desktop, wrote only to a throw-away `WINDOWSCLOCK_DATA_DIR`, and closed cleanly. Those checks left the normal `%LOCALAPPDATA%\WindowsClock` profile untouched.
- **Packaged Windows build:** PyInstaller 6.22.3 produced the single-file `dist\Clock.exe` (about 62.4 MB) from Python 3.15.2 with the bundled assets, icon and version metadata. `Clock.exe --version` printed `Clock 1.0.1` with exit code 0; a real launch opened a responsive window titled `Clock` using an isolated `WINDOWSCLOCK_DATA_DIR` and left the normal profile unchanged. Inno Setup 6.7.3 compiled `dist\Clock-Setup-1.0.1.exe` (about 63.7 MB); a silent per-user install to a throw-away directory installed files identical to the portable build, the installed `Clock.exe` passed the same version and GUI launch checks, and the uninstaller removed the installation directory. Both binaries are unsigned (`NotSigned`), so SmartScreen reputation and signed-installer behavior were not tested.

### Building the Windows installer

The reproducible packaging pipeline needs Windows x64, the project virtual environment with [requirements-build.txt](requirements-build.txt), and [Inno Setup 6](https://jrsoftware.org/isdl.php) (including its `ISCC.exe` compiler). From PowerShell in the repository root:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\scripts\build_windows_installer.ps1
```

The script renders `assets\icons\app_clock.ico` from the original `app_clock.svg`, bundles `Clock.exe` with PyInstaller, and compiles [installer/Clock.iss](installer/Clock.iss) into `dist\Clock-Setup-1.0.1.exe`. Outputs under `build\` and `dist\` are not committed. If `ISCC.exe` is outside the standard install locations, pass its path with `-Iscc`. The installer builds an unsigned per-user package; code signing is not configured.

### Regenerating the gallery

With the requirements installed on an interactive Windows desktop, run from the repository root:

```powershell
.\.venv\Scripts\python.exe scripts\capture_screenshots.py
```

The script resolves the repository from its own location and needs a visible desktop session (not `offscreen` or headless CI). It opens the real Clock window for roughly 40 seconds, uses a throw-away `Storage` profile and silent `dummy` sound backend, and never reads or modifies the normal Clock profile. It overwrites 22 PNGs under `docs/screenshots/{dark,light}/`, prints each captured view, then `GALLERY_OK`, and removes its temporary profile. The demo data and fake clocks are intentionally staged for the gallery and are not app defaults. Wall clocks show the real local time at capture, so expect harmless image differences on later runs; review the results before committing. See [CONTRIBUTING.md](CONTRIBUTING.md#updating-screenshots) for guidance.

## Open source, community and license

Clock for Windows is released under the [MIT License](LICENSE): you may use, modify, and redistribute it, including commercially, provided the copyright and license notice are retained. The license covers this project's own code, original icons, synthesized sounds, and docs. Bundled third-party data and runtime dependencies have their own terms, summarized in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

- **Contributions are welcome.** Start with [CONTRIBUTING.md](CONTRIBUTING.md) for setup, checks, coding expectations, asset policy, and pull request guidance.
- **Be respectful.** All participation is covered by the [Contributor Covenant 2.1](CODE_OF_CONDUCT.md).
- **Report security issues privately.** See [SECURITY.md](SECURITY.md); do not post vulnerability details in a public issue.
- **Track changes.** [CHANGELOG.md](CHANGELOG.md) records notable additions and fixes.

The original Windows Clock application is not part of this project, is not modified by it, and is not required to run it. Clock is not affiliated with or endorsed by Microsoft.

## Honest limitations

- **Desktop app, not a background service.** Alarms, timers and focus phases advance only while Clock is open. Closing it stops the ticker and all sounds. Minimizing is fine — a due alert restores the window — but there is no tray mode, Windows toast notification, wake-from-sleep trigger, lock-screen alarm, auto-start or background daemon.
- **Runtime-only session state.** Stopwatch time/laps, running timers, the active focus session and queued alerts are not restored after a restart. Timers reload at their full configured duration; saved focus history is preserved. Snoozed alarms do survive restart.
- **Audio is intentionally modest.** The eight sounds are original synthesized WAVs rather than the Microsoft Clock library. There are three alarm sounds, two ambient loops and focus chimes, with no custom sound import, in-app volume slider or output-device picker. Volume follows the default Windows audio output. The `winsound` fallback shares one system playback channel, so overlapping channels are not mixed as they are with Qt Multimedia. Audio was verified by playback state/status, not by a human listening panel.
- **Not a pixel-for-pixel clone.** The project is inspired by the real Windows Clock's structure and Fluent style, using its own warm palettes, original vector icons, fonts available on Windows and custom-painted controls; it omits Microsoft-only services such as focus-task integration, Spotify, Microsoft To Do, cloud sync and account features. The interface is English-only and alarms use a 12-hour picker.
- **World data is finite.** The city list contains 177 curated places and uses `tzdata` for IANA rules. The map is coarse 1:110m land shading, not a street map; local time comes from the computer's own time zone. Offsets handle DST for the shown date, but unusual historical zone changes are limited by the bundled tzdata version.
- **Accessibility is partial.** Custom-painted cards, rings and buttons expose accessible names, descriptions and keyboard paths, and standard Qt controls retain native behavior. The app has not been audited with Narrator or NVDA, so screen-reader role/state announcements may not match native WinUI controls.
- **Packaging and signing.** Packaged Windows x64 builds are unsigned single-file PyInstaller executables with an Inno Setup per-user installer; there is no code-signing certificate, auto-updater, MSIX/Microsoft Store package or ARM64 build. SmartScreen may warn on first launch. PyInstaller one-file builds unpack to a temporary folder on each launch, adding startup overhead; the installer was smoke-tested on the build machine, not across a fleet. State is unencrypted per-user JSON without multi-user or sync support, and uninstalling leaves the user's `%LOCALAPPDATA%\WindowsClock` data folder in place.
- **Hardware scope.** Verified on one Windows 11 machine with a single default audio output; multi-monitor mixed-DPI layouts, touch input, ARM64 Windows and Windows 10 were not separately tested.
