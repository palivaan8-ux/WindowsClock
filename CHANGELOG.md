# Changelog

All notable changes to Clock for Windows are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/) for releases.

## [Unreleased]

## [1.0.1] - 2026-12-29

### Changed

- **Focus sessions:** focus periods now default to **30 minutes** and cannot be set below 30 (valid range 30–240 minutes). Values below 30 saved by an older version fall back to 30 on load. When a focus period completes, the session automatically moves to its short or long break as before — after 30 minutes with the default duration. Typed values below the minimum are clamped immediately on Enter, and invalid programmatic values are rejected and rolled back in the UI.
- Updated the gallery capture, screenshots, tests, user guide, and contributor baseline for the new focus-duration rule.

### Added

- Optional Windows x64 packaging: a single-file `Clock.exe` built with PyInstaller and an Inno Setup per-user installer, including Start Menu integration and uninstall support.
- Build-only `requirements-build.txt`, `packaging/Clock.version_info.txt`, `installer/Clock.iss`, `scripts/build_windows_installer.ps1`, and `scripts/generate_app_icon.py` for reproducible unsigned builds.
- README download section, SHA-256 checksum verification guidance, packaging verification notes, and updated third-party notices for bundled builds.

## [1.0.0] - 2026-12-29

### Added

- Native Python/PySide6 Clock desktop app for Windows 10/11, with a custom frameless Fluent interface, warm light and dark palettes, and reduced-motion support.
- **World Clock:** 177 places with time-zone data, live times and dates, day/night land map, local-time row, add/remove locations, and a two-location Compare Clocks flyout.
- **Alarms:** one-time and weekday-repeat alarms, editable time/name/sound/snooze, enable/disable, sound preview, and a non-dismissible ringing alert with Snooze and Dismiss.
- **Timers:** multiple simultaneous timers, pause/resume/reset/edit/delete, an expanded view, and a non-dismissible finish alert with Restart and Dismiss.
- **Stopwatch:** monotonic timing, pause/resume, centisecond display, laps with cumulative splits, and fastest/slowest lap markers.
- **Focus sessions:** configurable focus/short-break/long-break cycles, skip-break mode, pause/resume, ambient loops, end-of-phase chimes, daily goal, progress history and streaks.
- **Settings:** focus-period configuration, independent chime toggles, system/light/dark theme, clear-history confirmation, and About.
- Local-only JSON persistence with atomic writes, corrupt-state backup, and optional `WINDOWSCLOCK_DATA_DIR` isolation.
- Original SVG icons and synthesized WAV sounds with Qt Multimedia, Windows `winsound`, and silent dummy backends.
- 50 automated checks (34 service tests and 16 offscreen GUI tests), 22 real-GUI screenshots, and the README user guide.
- Open-source project documentation: MIT license, contributing guide, code of conduct, security policy, third-party notices, issue/PR templates, and Windows test workflow.
- Repository guidance for Codex and other coding agents in `AGENTS.md`, plus a portable real-GUI gallery capture script.
