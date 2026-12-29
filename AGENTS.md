# AGENTS.md

Repository guidance for OpenAI Codex and other coding agents working on **Clock for Windows**. Read this file before changing code, then read `README.md` for user-facing behavior and `CONTRIBUTING.md` for contribution rules. Keep this file concise and durable; put detailed user documentation in `README.md`.

## Project at a glance

- Clock is a local-first Windows 10/11 desktop app written in Python with PySide6. It is a native Qt application, not a web app: do not introduce HTML/CSS/JavaScript UI, Electron, or a bundled browser.
- Features: World Clock, Alarms, Timers, Stopwatch, Focus sessions, Settings, and light/dark themes inspired by the look of the Windows Clock app.
- The app version is defined once in `services/paths.py` (`APP_VERSION`; currently `1.0.0`). Run `main.py --version` to check it without opening a window.
- Runtime data lives outside the repository, by default in `%LOCALAPPDATA%\WindowsClock\state.json`. It is per-user JSON, not source code.
- The repository is MIT-licensed. Third-party components and data are documented in `THIRD_PARTY_NOTICES.md`.
- Verified environment: Windows 11 x64, CPython 3.15.2, PySide6 6.12.1, tzdata 2026.6. `requirements.txt` is the dependency source of truth.

## Setup and commands

Run commands from the repository root in PowerShell. Reuse the existing project virtual environment if present; do not commit it.

```powershell
# Fresh checkout only
py -3.15 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Run the real app (interactive desktop; uses the real user profile unless overridden)
.\.venv\Scripts\python.exe main.py
.\run_clock.bat

# Safe checks (no display, speakers, or network needed)
.\.venv\Scripts\python.exe -m compileall -q main.py services ui tests scripts
.\.venv\Scripts\python.exe main.py --version
.\.venv\Scripts\python.exe -m unittest discover -s tests -v

# Focused suites while iterating
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_services.py" -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_gui.py" -v
```

- The baseline is **50 passing tests**: 34 service tests in `tests/test_services.py` and 16 GUI tests in `tests/test_gui.py`. The full suite typically takes 20–40 seconds depending on machine load (latest run: 21.3 seconds). A new count must be earned from an actual run; do not edit the claim without running the suite.
- There is no configured linter, formatter, or static type checker. Match surrounding style (four-space indentation, `from __future__ import annotations`, existing typing style) and keep changes focused.
- Do not add runtime or test dependencies casually. Anything beyond the standard library, PySide6, and tzdata needs a clear reason, a licensing review, and updated requirements/notices/docs.

## Architecture and boundaries

```text
main.py                 Qt application bootstrap and --version
run_clock.bat           Console-free launcher for Windows
services/               Qt-free logic and persistence; independently unit-tested
ui/                     PySide6 windows, widgets, overlays, pages, theme and icons
assets/                 Original icons and sounds plus the public-domain land map
scripts/                Asset generators and the real-GUI gallery capture script
tests/                  unittest service and offscreen GUI coverage
docs/screenshots/       22 curated PNGs (11 views × dark/light)
```

- **Keep `services/` free of Qt imports.** Services own alarms, timers, stopwatch, time zones, focus phases/statistics, sound backends, and storage. UI pages expose behavior through a `MainWindow` controller rather than reaching across pages.
- **One controller owns app-wide coordination.** `ui/main_window.py` owns the 33 ms ticker, theme application, the in-window overlay host, alert pre-emption/queueing, and cleanup. A due alert must pre-empt a dismissible editor; ringing alarms and finished timers must not be dismissible with Esc or the backdrop.
- **Persist through `Storage`.** It performs atomic JSON writes and backs up corrupt files. Add new persisted fields to the storage model/defaults deliberately and cover loading, saving, and backward-compatible defaults with tests. Timer progress, a running focus session, stopwatch runtime, and queued alerts are intentionally not persisted; snoozed alarms are persisted.
- **Keep time logic testable.** Services accept injected clocks where needed; tests stage time rather than sleeping for wall-clock durations. Paused time is excluded from timer/focus elapsed progress and earned focus minutes.
- **Themes use tokens.** Use `ui/theme.py` tokens and existing painted widgets/patterns instead of scattered hard-coded colors. Keep both dark and light palettes working. Icons are original SVGs with `{color}` placeholders tinted at runtime; reuse `ui/icons.py`.
- **Sound is channel-based.** `services/sound_service.py` has separate alert, chime, and ambient channels with `auto`, `qt`, `winsound`, and `dummy` backends. Automated tests use `dummy`, which only records state and makes no sound. Real playback uses three Qt Multimedia `QSoundEffect` instances. PySide6 6.12 quirk: convert the `QSoundEffect.Loop` enum to a plain `int` with `.value` before passing it to `setLoopCount`, and detect load failure via `Status.Error` (there is no `.error()` method). Keep the integer loop-count regression test passing.

## Non-negotiable safeguards

- **Never touch the original Microsoft Clock app.** It may be running as `Clock.exe`. Do not stop, modify, unpack, or copy from it. This project is inspired by its interaction design but uses its own original icons, sounds, layouts, palettes, and code.
- **Do not introduce proprietary assets.** Never copy Microsoft icons, fonts, sounds, binaries, or other assets into this repository. New project sounds/icons should be generated or original and license-compatible. New third-party assets need a recorded source and license in `THIRD_PARTY_NOTICES.md`.
- **Protect the user's real data.** Default state is `%LOCALAPPDATA%\WindowsClock\state.json`; a real user may already have it. Automated tests and gallery capture must use an explicit temporary `Storage` path, dummy sound, and isolated profile. For any manual smoke run set `WINDOWSCLOCK_DATA_DIR` to a throwaway directory (and usually `WINDOWSCLOCK_SOUND_BACKEND=dummy`). Leave real profiles, including fixtures in them, untouched. Do not treat a pre-existing profile as something you created or may delete.
- **Stay local and private.** No telemetry, analytics, network calls, accounts, cloud sync, or update pings belong in the desktop app. Internet is needed only to install dependencies.
- **Do not claim behavior you have not checked.** `dummy` tests prove bookkeeping, not audible output. UI changes need GUI test coverage and, for visible changes, a real-GUI look when feasible. Audio changes need the service tests plus a real Qt backend check where the environment permits; clearly distinguish the two.
- **Preserve user work.** Avoid destructive git commands, force-pushes, broad rewrites, and deleting unfamiliar files. Do not commit, tag, push, change remotes, or publish releases unless asked. Never commit `.venv`, `__pycache__`, runtime state, logs, or secrets.

## Change and verification workflow

1. Read the relevant service/page plus its tests before editing. Reuse existing widgets, signals, controller flows, and service methods.
2. For a bug, add or identify a regression test that fails for the right reason when practical. For features, test validation and edge cases, not only the happy path.
3. Keep changes scoped. Preserve public behavior outside the request, including keyboard focus/Esc rules and alert non-dismissibility.
4. Run focused tests, then `compileall`, `--version`, and the full 50-test baseline (or the new expected count) before reporting completion. Update README test counts and `CHANGELOG.md` when behavior/docs change.
5. Report exact commands and results, plus any verification you could not perform (for example, audible output or other Windows versions). Do not mark work complete while required checks are failing.

### Working with the GUI and screenshots

- `tests/test_gui.py` sets `QT_QPA_PLATFORM=offscreen`, reduced motion, dummy sound, and temporary storage before importing the app. Do not force those variables globally for real desktop launch or gallery capture.
- The gallery is generated from the real PySide6 window with deliberately staged demo data (not first-run defaults). To intentionally update all screenshots:

  ```powershell
  .\.venv\Scripts\python.exe scripts\capture_screenshots.py
  ```

- `scripts/capture_screenshots.py` must remain portable (repo paths relative to `__file__`). It opens a real window, requires an interactive desktop session and installed requirements, takes roughly 35–40 seconds, uses a throw-away `Storage` profile plus `dummy` sound, overwrites 22 PNGs, cleans its temp profile, and ends with `GALLERY_OK`. Do not run it in offscreen CI. Review changed images before committing: wall clocks reflect capture time/time zone and change between runs even without visual code changes. The current gallery was captured in a UTC+05:30 time zone.
- On this Windows venv, a launched `python.exe` may create a child Python process that owns the Qt window. When closing a smoke instance you started, target the window it created, not other running Clock or Python processes.

### Assets and third-party material

- `scripts/generate_icons.py` produces the 35 original SVG icons; `scripts/generate_sounds.py` synthesizes the eight original WAVs using only the standard library. Regenerate assets only when intentionally changing them; keep these scripts in sync with shipped files.
- `assets/maps/ne_110m_land.geojson` comes from Natural Earth's public-domain 1:110m land layer (127 features). Do not swap it for map tiles or data without compatible licensing and an attribution/notice update.
- PySide6/shiboken6 and tzdata are installed from PyPI, not vendored into the repository. Their licenses and the Natural Earth status are summarized in `THIRD_PARTY_NOTICES.md`.

## Code Review Rules

Use these repository-specific checks when reviewing changes (they also guide `@codex review`):

### Data safety and isolation

- Flag any path where automated tests, gallery capture, or agent-run smoke tests could write to the real `%LOCALAPPDATA%\WindowsClock` profile, or where persistence bypasses `Storage`'s atomic write/corrupt-file handling. Safe path: explicit throw-away storage plus `WINDOWSCLOCK_DATA_DIR` for manual smoke runs.

### Timers, alarms, and focus semantics

- Flag changes that count paused time as elapsed or earned focus minutes, let a ringing alarm/finished timer be dismissed with Esc/backdrop, drop a queued alert, or fail to stop alert/chime/ambient playback on answer/dismiss/close. Safe path: preserve phase state machines, non-dismissible alert handling, queue/pre-emption behavior, and cleanup in `SoundService.stop_all()`/window close.

### Platform and backend compatibility

- Flag new PySide6 6.12 API uses that pass enums where plain ints are required (especially `QSoundEffect.setLoopCount`) or call outdated Qt 5 methods. Safe path: use the enum's `.value` and `QSoundEffect.Status.Error`, with regression coverage.

### Privacy, assets, and license hygiene

- Flag network/telemetry additions, Microsoft-proprietary assets or copied recordings/icons, or new third-party material without source/license documentation. Safe path: local-only behavior, original generated assets, and an entry in `THIRD_PARTY_NOTICES.md`.
