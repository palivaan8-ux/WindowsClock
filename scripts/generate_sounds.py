"""Synthesize the original WAV sounds shipped with the Clock application.

Run from the project root:  python scripts/generate_sounds.py
Everything is generated with the Python standard library (no samples or
third-party recordings), so the sounds are original and license-free.
"""
from __future__ import annotations

import array
import math
import random
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "sounds"
OUT.mkdir(parents=True, exist_ok=True)
SR = 44100
TAU = 2 * math.pi


def silence(seconds: float) -> list[float]:
    return [0.0] * int(seconds * SR)


def add(buffer: list[float], start: float, samples: list[float], gain: float = 1.0) -> None:
    offset = int(start * SR)
    if offset >= len(buffer):
        return
    n = min(len(samples), len(buffer) - offset)
    for i in range(n):
        buffer[offset + i] += samples[i] * gain


def bell(freq: float, dur: float, decay: float = 1.8, amp: float = 0.6, partials=None) -> list[float]:
    """Bell-like tone from inharmonic additive partials with exponential decay."""
    if partials is None:
        partials = [(1.0, 1.0), (2.0, 0.48), (2.76, 0.3), (4.07, 0.18), (5.4, 0.12), (8.93, 0.06)]
    n = int(dur * SR)
    out = [0.0] * n
    for i in range(n):
        t = i / SR
        attack = min(1.0, t / 0.004)
        s = 0.0
        for mult, a in partials:
            s += a * math.sin(TAU * freq * mult * t) * math.exp(-t * decay * (1.0 + 0.55 * mult * 0.35))
        out[i] = amp * attack * s
    # short fade at the tail to avoid clicks
    fade = int(0.05 * SR)
    for i in range(max(0, n - fade), n):
        out[i] *= (n - i) / fade
    return out


def beep(freq: float, dur: float, amp: float = 0.5) -> list[float]:
    n = int(dur * SR)
    out = [0.0] * n
    for i in range(n):
        t = i / SR
        env = min(1.0, t / 0.004) * min(1.0, (dur - t) / 0.012)
        s = math.sin(TAU * freq * t) + 0.32 * math.sin(TAU * freq * 2 * t) + 0.12 * math.sin(TAU * freq * 3 * t)
        out[i] = amp * env * math.tanh(s * 1.4)
    return out


def normalize(samples: list[float], peak: float = 0.88) -> list[float]:
    m = max((abs(x) for x in samples), default=1.0) or 1.0
    k = peak / m
    return [max(-1.0, min(1.0, x * k)) for x in samples]


def write(name: str, samples: list[float], peak: float = 0.88) -> None:
    data = array.array("h")
    for x in normalize(samples, peak):
        data.append(int(round(x * 32767)))
    path = OUT / name
    with wave.open(str(path), "wb") as fh:
        fh.setnchannels(1)
        fh.setsampwidth(2)
        fh.setframerate(SR)
        fh.writeframes(data.tobytes())
    print(f"  {name}: {len(samples) / SR:.2f}s, {path.stat().st_size // 1024} KB")


def make_chimes() -> None:
    buf = silence(8.0)
    notes = [523.25, 659.25, 783.99, 1046.5, 783.99, 659.25]
    times = [0.04, 0.52, 1.0, 1.58, 4.06, 4.54]
    for t, f in zip(times, notes):
        add(buf, t, bell(f, 3.2, decay=1.55, amp=0.5 if t < 4 else 0.42), 1.0)
    add(buf, 1.58, bell(261.63, 3.5, decay=1.1, amp=0.16, partials=[(1, 1), (2, 0.25), (3, 0.1)]), 1.0)
    add(buf, 4.8, bell(392.0, 3.0, decay=1.3, amp=0.14, partials=[(1, 1), (2, 0.25), (3, 0.1)]), 1.0)
    # tiny random shimmer at the very start/end is avoided; loops rest on near-silence
    write("alarm_chimes.wav", buf, 0.86)


def make_sunrise() -> None:
    buf = silence(8.0)
    n = len(buf)
    chord = [(130.81, 0.30), (196.0, 0.22), (261.63, 0.25), (329.63, 0.2), (392.0, 0.17), (493.88, 0.1)]
    for i in range(n):
        t = i / SR
        env = math.sin(math.pi * t / 8.0) ** 2
        trem = 1.0 + 0.08 * math.sin(TAU * 0.25 * t)
        s = 0.0
        for f, a in chord:
            s += a * math.sin(TAU * f * t + 0.25 * math.sin(TAU * 0.2 * t))
        buf[i] = 0.42 * env * trem * s
    for t, f in ((0.35, 659.25), (1.35, 783.99), (2.35, 987.77), (3.35, 1174.66), (4.35, 783.99), (5.35, 1046.5), (6.35, 1318.5)):
        add(buf, t, bell(f, 2.4, decay=2.2, amp=0.24, partials=[(1, 1), (2, 0.22), (3, 0.09)]))
    write("alarm_sunrise.wav", buf, 0.84)


def make_classic() -> None:
    buf = silence(6.0)
    pattern_times = [0.0, 0.22, 0.44, 0.66, 0.88, 1.10, 2.3, 2.52, 2.74, 2.96, 3.18, 3.40, 4.6, 4.82, 5.04, 5.26]
    for t in pattern_times:
        add(buf, t + 0.02, beep(932.33, 0.115, amp=0.42), 1.0)
    write("alarm_classic.wav", buf, 0.8)


def make_timer_bell() -> None:
    buf = silence(5.0)
    for t in (0.03, 0.64, 1.26, 1.9):
        add(buf, t, bell(1318.51, 2.6, decay=2.1, amp=0.5, partials=[(1, 1), (2.0, 0.4), (2.76, 0.2), (5.4, 0.09)]))
    write("timer_bell.wav", buf, 0.85)


def make_focus_chime() -> None:
    buf = silence(4.4)
    add(buf, 0.03, bell(659.25, 3.6, decay=1.3, amp=0.52), 1.0)
    add(buf, 0.42, bell(987.77, 3.4, decay=1.2, amp=0.42), 1.0)
    add(buf, 0.42, bell(1318.51, 3.0, decay=1.7, amp=0.14), 1.0)
    write("focus_chime.wav", buf, 0.8)


def make_break_chime() -> None:
    buf = silence(4.4)
    add(buf, 0.03, bell(523.25, 3.2, decay=1.4, amp=0.48), 1.0)
    add(buf, 0.24, bell(659.25, 3.4, decay=1.4, amp=0.46), 1.0)
    add(buf, 0.45, bell(783.99, 3.8, decay=1.3, amp=0.5), 1.0)
    add(buf, 0.75, bell(1567.98, 2.6, decay=2.0, amp=0.14), 1.0)
    write("break_chime.wav", buf, 0.8)


def crossfade_loop(raw: list[float], loop_samples: int, fade: int) -> list[float]:
    out = raw[:loop_samples]
    for i in range(fade):
        w = i / fade
        out[i] = raw[i] * w + raw[loop_samples + i] * (1.0 - w)
    return out


def make_soft_rain() -> None:
    rng = random.Random(20261229)
    loop_s = 8.0
    fade_s = 0.6
    n_loop = int(loop_s * SR)
    n_fade = int(fade_s * SR)
    raw_len = n_loop + n_fade
    # band-limited noise: high-pass by subtracting a slow low-pass, then gentle low-pass
    slow = 0.0
    fast = 0.0
    raw = [0.0] * raw_len
    for i in range(raw_len):
        white = rng.uniform(-1.0, 1.0)
        slow += 0.035 * (white - slow)
        high = white - slow
        fast += 0.55 * (high - fast)
        raw[i] = fast
    mod = [0.88 + 0.12 * math.sin(TAU * (i / SR) / loop_s * 2.0 + 0.4) + 0.04 * math.sin(TAU * (i / SR) * 0.37) for i in range(n_loop)]
    looped = crossfade_loop(raw, n_loop, n_fade)
    buf = [looped[i] * mod[i] for i in range(n_loop)]
    write("ambient_soft_rain.wav", buf, 0.55)


def make_brown_noise() -> None:
    rng = random.Random(77123)
    loop_s = 8.0
    fade_s = 0.6
    n_loop = int(loop_s * SR)
    n_fade = int(fade_s * SR)
    raw_len = n_loop + n_fade
    y = 0.0
    lp = 0.0
    raw = [0.0] * raw_len
    for i in range(raw_len):
        white = rng.uniform(-1.0, 1.0)
        y = 0.9985 * y + 0.02 * white
        lp += 0.18 * (y - lp)
        raw[i] = lp
    looped = crossfade_loop(raw, n_loop, n_fade)
    mod = [0.9 + 0.1 * math.sin(TAU * (i / SR) / loop_s * 2.0) for i in range(n_loop)]
    buf = [looped[i] * mod[i] for i in range(n_loop)]
    write("ambient_brown.wav", buf, 0.52)


def main() -> None:
    print(f"Synthesizing sounds into {OUT}")
    make_chimes()
    make_sunrise()
    make_classic()
    make_timer_bell()
    make_focus_chime()
    make_break_chime()
    make_soft_rain()
    make_brown_noise()


if __name__ == "__main__":
    main()
