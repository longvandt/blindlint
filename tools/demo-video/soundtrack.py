"""Synthesize the demo video's soundtrack: a short minimal beat plus transition sound effects.

Everything is generated from sine waves and noise in this file, so there is no third-party audio and no license
to track. Timings follow scenes.js (intro 3.2 s, one entry per scene, outro 3.2 s).

    python soundtrack.py soundtrack.wav
"""

import json
import re
import sys
import wave
from pathlib import Path

import numpy as np

SR = 44100
BPM = 150
BEAT = 60 / BPM
rng = np.random.default_rng(7)


def scene_times():
    js = (Path(__file__).parent / "scenes.js").read_text()
    durs = [float(d) for d in re.findall(r"\bd:([\d.]+)", js)]
    outro = float(re.search(r"outro:([\d.]+)", js).group(1))
    starts, t = [], 3.2
    for d in durs:
        starts.append(t)
        t += d
    return starts, t, t + outro


def env(n, a, r):
    a, r = int(a * SR), int(r * SR)
    e = np.ones(n)
    if a:
        e[:a] = np.linspace(0, 1, a)
    e[-r:] *= np.exp(-np.linspace(0, 6, r))
    return e


def band(x, lo, hi):
    f = np.fft.rfft(x)
    fr = np.fft.rfftfreq(len(x), 1 / SR)
    f[(fr < lo) | (fr > hi)] = 0
    return np.fft.irfft(f, len(x))


def add(buf, sig, t, gain=1.0):
    i = int(t * SR)
    if i >= len(buf):
        return
    sig = sig[: len(buf) - i]
    buf[i : i + len(sig)] += gain * sig


def kick():
    n = int(0.3 * SR)
    t = np.arange(n) / SR
    f = 45 + 95 * np.exp(-t * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 11)


def hat():
    n = int(0.04 * SR)
    return band(rng.standard_normal(n), 7000, 16000) * np.exp(-np.arange(n) / SR * 120)


def pluck(freq, dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    saw = sum(np.sin(2 * np.pi * freq * k * t) / k for k in range(1, 7))
    return saw * np.exp(-t * 7) * 0.5


def pad(freqs, dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = sum(np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * f * 2.002 * t) for f in freqs)
    return s * env(n, 0.5, 0.6) / len(freqs)


def whoosh(dur=0.45):
    n = int(dur * SR)
    noise = band(rng.standard_normal(n), 400, 6000)
    e = np.sin(np.linspace(0, np.pi, n)) ** 2
    t = np.arange(n) / SR
    sweep = np.sin(2 * np.pi * np.cumsum(200 + 900 * t / dur) / SR) * e * 0.15
    return noise * e * 0.35 + sweep


def tick(f=2200):
    n = int(0.09 * SR)
    t = np.arange(n) / SR
    return (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * f * 1.5 * t)) * np.exp(-t * 60)


def chime(freqs, dur=2.2):
    n = int(dur * SR)
    t = np.arange(n) / SR
    return sum(np.sin(2 * np.pi * f * t) * np.exp(-t * (2.5 + i)) for i, f in enumerate(freqs)) / len(freqs)


def note(name):
    names = {"C": -9, "D": -7, "E": -5, "F": -4, "G": -2, "A": 0, "B": 2}
    return 440 * 2 ** ((names[name[0]] + 12 * (int(name[1:]) - 4)) / 12)


def main(out):
    starts, outro_at, total = scene_times()
    buf = np.zeros(int((total + 0.2) * SR))
    music = np.zeros_like(buf)
    bar = 4 * BEAT
    chords = [("A2", ["A3", "C4", "E4"]), ("F2", ["F3", "A3", "C4"]), ("C3", ["C4", "E4", "G4"]), ("G2", ["G3", "B3", "D4"])]

    # pad from the start, one chord per two bars
    t, k = 0.0, 0
    while t < total:
        root, tri = chords[k % 4]
        add(music, pad([note(x) for x in tri], 2 * bar + 0.6), t, 0.22)
        t += 2 * bar
        k += 1
    # beat enters with the first scene and stops at the outro
    t = 1.6
    i = 0
    while t < outro_at - 0.05:
        b = i % 4
        if t >= 3.2 - 1e-6:
            add(music, kick(), t, 0.8)
        add(music, hat(), t + BEAT / 2, 0.18 if t >= 3.2 else 0.1)
        root, _ = chords[int(t // (2 * bar)) % 4]
        if t >= 3.2 - 1e-6 and b in (0, 2, 3):
            add(music, pluck(note(root), BEAT * 0.9), t + (BEAT / 2 if b == 3 else 0), 0.35)
        t += BEAT
        i += 1

    # sound effects: whoosh into each scene, a tick when its highlight lands, title type-on clicks in the intro
    for s in starts + [outro_at]:
        add(buf, whoosh(), s - 0.15, 0.9)
    for s in starts:
        add(buf, tick(), s + 1.1, 0.35)
    for j, tt in enumerate(np.linspace(0.9, 1.6, 8)):
        add(buf, tick(3000 + 150 * j), tt, 0.12)
    add(buf, tick(1600), 0.7, 0.4)  # logo pop
    add(buf, chime([note(x) for x in ("A4", "C5", "E5", "A5")]), outro_at + 0.4, 0.5)

    mix = buf + music
    fade = int(1.2 * SR)
    mix[-fade:] *= np.linspace(1, 0, fade)
    mix = np.tanh(mix * 1.2)
    mix *= 0.89 / np.max(np.abs(mix))
    pcm = (mix * 32767).astype(np.int16)
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print(json.dumps({"seconds": round(len(pcm) / SR, 2), "scenes": starts}))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "soundtrack.wav")
