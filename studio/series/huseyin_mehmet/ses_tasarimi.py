"""Music, sound effects and final mix of episode 1 (everything is synthesised here, no samples).

Usage: python ses_tasarimi.py <timeline dir> <out.wav>
"""
from __future__ import annotations

import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

SR = 48000
rng = np.random.default_rng(7)


def env(n, a=0.005, d=0.2):
    t = np.arange(n) / SR
    return np.minimum(t / a, 1) * np.exp(-np.maximum(t - a, 0) / d)


def bandnoise(n, lo, hi):
    f = np.fft.rfft(rng.standard_normal(n))
    fr = np.fft.rfftfreq(n, 1 / SR)
    f *= 1 / (1 + (lo / np.maximum(fr, 1)) ** 4) / (1 + (fr / hi) ** 4)
    x = np.fft.irfft(f, n)
    return x / (np.abs(x).max() + 1e-9)


def smooth(x, k):
    """Centred moving average."""
    c = np.cumsum(np.pad(x.astype(np.float64), (k // 2 + 1, k - k // 2 - 1), "edge"))
    return (c[k:] - c[:-k])[: len(x)] / k


def tone(f, d, dec=0.3, parts=((1, 1),), a=0.004):
    n = int(d * SR)
    t = np.arange(n) / SR
    return sum(g * np.sin(2 * np.pi * f * k * t) * np.exp(-t * (k - 1) * 2) for k, g in parts) * env(n, a, dec)


def pluck(f, d=0.9, bright=0.5, damp=0.996):
    """Karplus-Strong string, one period at a time; reads like a bağlama / pizzicato."""
    p = int(round(SR / f))
    buf = rng.uniform(-1, 1, p)
    buf = bright * buf + (1 - bright) * np.convolve(np.r_[buf[-8:], buf], np.ones(9) / 9, "valid")
    out = []
    for _ in range(int(d * SR / p) + 1):
        out.append(buf)
        buf = damp * 0.5 * (buf + np.roll(buf, 1))
    x = np.concatenate(out)[: int(d * SR)]
    return x * np.linspace(1, 0, len(x)) ** 0.5


def midi(m):
    return 440 * 2 ** ((m - 69) / 12)


class Track:
    def __init__(self, sec):
        self.x = np.zeros((int(sec * SR) + SR * 3, 2), np.float32)

    def add(self, t, s, g=1.0, pan=0.0):
        i = int(t * SR)
        if i < 0 or i >= len(self.x):
            return
        s = s[: len(self.x) - i]
        self.x[i:i + len(s), 0] += s * g * min(1, 1 - pan)
        self.x[i:i + len(s), 1] += s * g * min(1, 1 + pan)


# ---------- effects ----------
def whoosh(d=0.45):
    n = int(d * SR)
    t = np.linspace(0, 1, n)
    x = bandnoise(n, 250, 1600) * (1 - t) + bandnoise(n, 1500, 7000) * t
    return x * np.sin(np.pi * t) ** 2


def pop(f=520):
    n = int(0.12 * SR)
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * (f * t + 2600 * t ** 2)) * env(n, 0.002, 0.035)


def boom(d=1.1):
    n = int(d * SR)
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * (42 * t + 9 * (1 - np.exp(-t * 14)))) * env(n, 0.002, 0.33) + 0.35 * bandnoise(n, 60, 900) * env(n, 0.001, 0.05)


def cash():
    out = np.zeros(int(1.3 * SR))
    for t0, f in ((0.0, 2093), (0.09, 2637), (0.10, 3136)):
        s = tone(f, 1.1, 0.32, ((1, 1), (2.76, 0.45), (5.4, 0.2)))
        out[int(t0 * SR):int(t0 * SR) + len(s)] += s
    n = int(0.09 * SR)
    out[:n] += 0.8 * bandnoise(n, 1500, 9000) * env(n, 0.001, 0.02)
    return out / 2


def coins(k=9):
    out = np.zeros(int(1.2 * SR))
    for i in range(k):
        s = tone(rng.uniform(3200, 5600), 0.25, 0.06, ((1, 1), (1.52, 0.6), (2.31, 0.3)))
        j = int((0.05 + i * 0.075 + rng.uniform(0, 0.04)) * SR)
        out[j:j + len(s)] += s * rng.uniform(0.3, 0.8)
    return out


def click(d=0.03, lo=1200, hi=6000):
    n = int(d * SR)
    return bandnoise(n, lo, hi) * env(n, 0.0008, d / 5)


def thud():
    n = int(0.4 * SR)
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * (85 * t - 60 * t ** 2)) * env(n, 0.001, 0.07) + 0.7 * bandnoise(n, 200, 2500) * env(n, 0.001, 0.025)


def step():
    n = int(0.12 * SR)
    return bandnoise(n, 150, 1500) * env(n, 0.002, 0.022)


def ding(fs=(1318, 1760)):
    out = np.zeros(int(0.9 * SR))
    for i, f in enumerate(fs):
        s = tone(f, 0.7, 0.2, ((1, 1), (2, 0.25), (3, 0.1)))
        out[int(i * 0.1 * SR):int(i * 0.1 * SR) + len(s)] += s
    return out


def scratch():
    n = int(0.42 * SR)
    t = np.linspace(0, 1, n)
    ph = np.cumsum(500 + 1500 * np.abs(np.sin(t * 9))) / SR
    return (np.sign(np.sin(2 * np.pi * ph)) * 0.25 + bandnoise(n, 600, 5000) * 0.8) * np.sin(np.pi * t) ** 0.6


def crickets(d):
    n = int(d * SR)
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * 4300 * t) * (np.sin(2 * np.pi * 27 * t) > 0) * ((t * 2.1) % 1 < 0.32)


def bird():
    out = []
    for _ in range(int(rng.integers(2, 5))):
        n = int(rng.uniform(0.06, 0.13) * SR)
        t = np.linspace(0, 1, n)
        f = rng.uniform(2800, 3900) + 700 * np.sin(np.pi * t * rng.uniform(0.8, 2))
        out += [np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t), np.zeros(int(rng.uniform(0.03, 0.1) * SR))]
    return np.concatenate(out)


# ---------- drums ----------
def kick():
    n = int(0.28 * SR)
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * (48 * t + 5.5 * (1 - np.exp(-t * 38)))) * env(n, 0.001, 0.09)


def snap():
    n = int(0.16 * SR)
    return bandnoise(n, 900, 5200) * env(n, 0.001, 0.035)


def shaker():
    n = int(0.06 * SR)
    return bandnoise(n, 5000, 14000) * env(n, 0.006, 0.014)


def groove(m: Track, a, b, bpm, chords, tune, drums=True, g=1.0, root=50):
    """Comic walking groove: bass on 1 and 3, off-beat plucks, a short tune on top."""
    beat = 60 / bpm
    n = int((b - a) / beat)
    for i in range(n):
        t = a + i * beat
        fade = min(1, (b - t) / 0.6) * g
        ch = chords[(i // 4) % len(chords)]
        if i % 2 == 0:
            m.add(t, pluck(midi(root - 12 + ch[0] + (0 if i % 4 == 0 else -5)), 0.5, 0.15, 0.992), 0.75 * fade)
        for q, iv in enumerate(ch):
            m.add(t + beat / 2, pluck(midi(root + 12 + iv), 0.28, 0.45, 0.985), 0.20 * fade, (q - 1) * 0.35)
        if drums:
            m.add(t, kick() if i % 2 == 0 else snap(), (0.55 if i % 2 == 0 else 0.26) * fade)
            m.add(t + beat / 2, shaker(), 0.14 * fade, 0.3)
            m.add(t, shaker(), 0.08 * fade, -0.3)
        for off, note in tune[i % len(tune)]:
            m.add(t + off * beat, pluck(midi(root + 24 + note), 0.6, 0.75, 0.994), 0.30 * fade, 0.15)


def main() -> int:
    d, out = Path(sys.argv[1]), Path(sys.argv[2])
    T = json.loads((d / "timeline.json").read_text())
    K, L, total = T["marks"], T["lines"], T["total"]

    def w(lid, start, n=0):
        low = lambda s: s.replace("İ", "i").replace("I", "ı").lower()  # noqa: E731
        return [q["s"] for q in L[lid]["words"] if low(q["w"]).startswith(start)][n]

    m, fx = Track(total), Track(total)
    # Hicaz-flavoured theme (D: 0 1 4 5 7 8 10)
    A = [(0, 4, 7), (0, 4, 7), (1, 5, 8), (0, 4, 7)]
    tuneA = [[(0, 0), (0.5, 1)], [(0, 4)], [(0, 5), (0.5, 4)], [(0, 1)], [(0, 4), (0.5, 5)], [(0, 7)], [(0, 5), (0.5, 4)], [],
             [(0, 8), (0.5, 7)], [(0, 5)], [(0, 7), (0.5, 5)], [(0, 4)], [(0, 1), (0.5, 4)], [(0, 1)], [(0, 0)], []]
    calm = [[(0, 0)], [], [(0.5, 4)], [], [(0, 5)], [], [(0.5, 4)], []]
    major = [(0, 4, 7), (5, 9, 12), (7, 11, 14), (0, 4, 7)]
    happy = [[(0, 7), (0.5, 9)], [(0, 12)], [(0, 9), (0.5, 7)], [(0, 4)], [(0, 5), (0.5, 7)], [(0, 9)], [(0, 12), (0.5, 9)], [(0, 7)],
             [(0, 11), (0.5, 7)], [(0, 14)], [(0, 11)], [(0, 7), (0.5, 5)], [(0, 4), (0.5, 7)], [(0, 12)], [(0, 7), (0.5, 12)], []]
    groove(m, 0.0, K["oda"], 124, A, tuneA, g=1.35)
    groove(m, K["oda"] + 0.2, w("e05", "bak"), 104, A, tuneA, g=0.9)
    groove(m, w("e05", "bak"), K["ring"], 104, A, calm, g=0.9)
    groove(m, L["t01"]["s"], K["map"], 96, [(0, 7, 12), (1, 8, 13)], [[]], drums=False, g=0.6)
    groove(m, K["map"], K["sokak"] + 0.6, 116, A, tuneA, g=1.25)
    groove(m, K["sokak"] + 0.6, L["m06"]["s"] - 0.1, 100, A, calm, g=0.75)
    # tension under Mehmet's panic: rising tremolo
    for i in range(int((L["m06"]["e"] - L["m06"]["s"]) / 0.125)):
        m.add(L["m06"]["s"] + i * 0.125, pluck(midi(50 + (i // 8) + (1 if i % 2 else 0)), 0.2, 0.6, 0.98), 0.16 + 0.004 * i)
    for t, k in ((L["m07"]["s"] - 0.06, 1.0), (w("m07", "mal") - 0.05, 0.8), (w("m07", "tamir") - 0.04, 0.7), (w("m07", "sonra"), 0.6)):
        m.add(t, boom(), 0.8 * k)
        for iv in (38, 44, 50, 51):
            m.add(t, pluck(midi(iv), 0.9, 0.9, 0.996), 0.35 * k)
    groove(m, L["m08"]["s"] - 0.2, K["noter"], 100, A, calm, g=0.75)
    groove(m, K["noter"], K["doc"], 92, [(0, 3, 7), (5, 8, 12)], [[(0, 0)], [], [], []], drums=False, g=0.7, root=48)
    groove(m, K["doc"], K["pay"], 112, A, tuneA, g=0.9)
    groove(m, K["pay"], w("f02", "peki") - 0.05, 122, major, happy, g=1.1)
    groove(m, w("f02", "peki"), w("f03", "orasını") - 0.15, 88, A, [[]], drums=False, g=0.6)
    groove(m, K["end"], total, 124, A, tuneA, g=1.35)

    a = fx.add
    # title
    a(0, boom(), 0.9); a(0.45, whoosh(0.3), 0.4); a(0.7, pop(300), 0.7); a(0.7, cash(), 0.35); a(1.5, boom(), 1.0); a(1.5, whoosh(), 0.4); a(1.95, pop(420), 0.6)
    # room: typing, footsteps of Mehmet
    for i in range(14):
        a(K["oda"] + 0.02 + i * 0.075 + rng.uniform(0, 0.03), click(), 0.10, -0.2) if K["oda"] + i * 0.075 < L["e01"]["s"] else None
    for i in range(7):
        a(L["e01"]["e"] - 0.7 + i * 0.16, step(), 0.30, 0.5)
    # cuts with a whip pan
    for t in (w("e05", "bak") - 0.05, K["ring"], K["map"], K["walk"], K["sokak"], K["noter"], K["doc"], K["dis"]):
        a(t - 0.12, whoosh(), 0.55)
    a(w("e05", "bak") + 0.9, click(0.03, 800, 4000), 0.5)
    # money
    e = w("e03", "elli")
    a(e - 0.1, whoosh(0.3), 0.3); a(e + 0.45, cash(), 0.55); a(e + 0.6, coins(), 0.25)
    for t in (w("e05", "on"), w("e07", "elli") - 0.1, w("m04", "elli") - 0.1, w("m04", "on") - 0.1, w("m07", "satac") - 0.05, w("m09", "on")):
        a(t, pop(), 0.55); a(t + 0.05, ding((1568,)), 0.18)
    a(w("e06", "sıfır") - 0.1, pop(380), 0.6); a(w("e06", "sıfır") + 0.15, ding((880, 698)), 0.25)
    # phone
    for r in range(2):
        for i, f in enumerate((1047, 1319, 1568, 1319, 1047, 1319)):
            a(K["ring"] + 0.12 + r * 0.92 + i * 0.11, tone(f, 0.16, 0.06, ((1, 1), (2, 0.3))), 0.22)
    a(L["t01"]["s"] - 0.14, click(0.05, 600, 3000), 0.5); a(K["map"] - 0.12, tone(480, 0.12, 0.2), 0.15)
    a(K["map"] + 0.08, ding(), 0.4); a(K["map"] + 0.35, pop(260), 0.5)
    # footsteps outside
    for i in range(12):
        t = K["walk"] + 0.1 + i * 0.217
        a(t, step(), 0.42 if i % 2 else 0.32, -0.2 if i % 2 else 0.2)
    a(K["walk"] + 0.2, pop(340), 0.5)
    # damage inserts
    for t in (K["look"], w("m06", "far") - 0.05, w("m06", "gidon") - 0.05, w("m06", "her") - 0.05):
        a(t, click(0.05, 900, 7000), 0.6); a(t, boom(0.5), 0.45)
    for t in (w("m06", "far"), w("m06", "gidon"), w("m06", "her")):
        a(t + 0.08, pop(240), 0.55)
    a(w("m08", "tamir") - 0.12, ding((1318, 1760)), 0.5)
    a(K["shake"] + 0.05, thud(), 0.4); a(K["shake"] + 0.12, ding((1047, 1319, 1568)), 0.35); a(K["shake"] + 0.1, boom(0.6), 0.35)
    # notary: clock, pen, stamp
    for i in range(int((K["doc"] - K["noter"]) / 0.5)):
        a(K["noter"] + i * 0.5, click(0.015, 2500, 6000), 0.10)
    a(K["noter"] + 0.1, pop(340), 0.5); a(K["doc"] + 0.02, whoosh(0.35), 0.35)
    for i in range(11):
        n = int(0.085 * SR)
        a(K["doc"] + 0.47 + i * 0.1, bandnoise(n, 2500, 8000) * np.sin(np.linspace(0, np.pi, n)), 0.10)
    a(K["doc"] + 1.9, thud(), 1.0); a(K["doc"] + 1.9, boom(0.7), 0.8)
    a(K["pay"], boom(0.8), 0.6); a(K["pay"] + 0.05, coins(12), 0.35); a(K["pay"] + 0.6, whoosh(0.5), 0.45); a(K["pay"] + 1.0, cash(), 0.75); a(K["pay"] + 1.45, ding((1047, 1319, 1568)), 0.35)
    a(w("f02", "otuz"), pop(), 0.35)
    # comic stop
    c = w("f03", "orasını")
    a(c - 0.30, scratch(), 0.45); a(c + 0.1, crickets(L["f03"]["e"] - c + 0.2), 0.05)
    a(K["freeze"], boom(1.3), 1.0); a(K["freeze"], click(0.06, 900, 8000), 0.7); a(K["freeze"] + 0.2, whoosh(0.35), 0.45)
    a(K["end"] + 0.05, pop(300), 0.6); a(K["end"] + 0.4, pop(420), 0.4); a(K["end"] + 0.65, pop(520), 0.5)
    # places: birds and far traffic outside, quiet room tone inside
    amb = Track(total)
    for t0, t1 in ((K["walk"], K["noter"]), (K["dis"], K["freeze"])):
        n = int((t1 - t0) * SR)
        x = bandnoise(n, 60, 480) * (0.7 + 0.3 * np.sin(np.linspace(0, 9, n)))
        f = int(0.4 * SR)
        x[:f] *= np.linspace(0, 1, f)
        x[-f:] *= np.linspace(1, 0, f)
        amb.add(t0, x, 0.055)
        t = t0 + 0.6
        while t < t1 - 1:
            amb.add(t, bird(), 0.035, rng.uniform(-0.8, 0.8))
            t += rng.uniform(1.6, 3.6)

    with wave.open(str(d / "dialogue.wav")) as wf:
        dlg = np.frombuffer(wf.readframes(wf.getnframes()), np.int16).astype(np.float32) / 32768
    n = int(total * SR)
    dlg = np.pad(dlg, (0, max(0, n - len(dlg))))[:n]
    # music steps back while somebody talks
    lvl = np.sqrt(np.maximum(smooth(dlg ** 2, 9600), 0))
    duck = smooth(smooth((lvl > 0.012).astype(np.float64), 7200), 7200)
    mus = m.x[:n] / (np.abs(m.x[:n]).max() + 1e-9)
    mix = dlg[:, None] * 1.55 + mus * (0.62 - 0.45 * duck)[:, None] + fx.x[:n] * (0.55 - 0.16 * duck)[:, None] + amb.x[:n]
    tail = int(0.35 * SR)
    mix[-tail:] *= np.linspace(1, 0, tail)[:, None]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-af",
                    "acompressor=threshold=-15dB:ratio=2.5:attack=8:release=160,loudnorm=I=-14:TP=-1.2:LRA=9", "-ar", str(SR), str(out)],
                   input=mix.astype(np.float32).tobytes(), check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
