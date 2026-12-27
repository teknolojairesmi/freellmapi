"""Sound effects, music and final mix of "1 TL'den Galeriye" day 1. Reuses the Motorcular sound tools and band.

Usage: python ses.py <timeline dir> <out.wav>
"""
import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "huseyin_mehmet"))
from muzik import compose  # noqa: E402
from ses_tasarimi import SR, Track, bandnoise, bird, boom, cash, click, ding, pop, smooth, thud, tone, whoosh  # noqa: E402

rng = np.random.default_rng(5)


def flame(d: float) -> np.ndarray:
    n = int(d * SR)
    t = np.linspace(0, 1, n)
    return bandnoise(n, 90, 1100) * np.minimum(t / 0.12, 1) * (1 - t) ** 1.4


def bell() -> np.ndarray:
    """A bicycle bell: two quick strokes."""
    out = np.zeros(int(0.9 * SR))
    for t0 in (0, 0.13):
        s = tone(2350, 0.7, 0.18, ((1, 1), (1.51, 0.5), (2.62, 0.25)))
        i = int(t0 * SR)
        out[i:i + len(s)] += s
    return out * 0.6


def main() -> int:
    d, out = Path(sys.argv[1]), Path(sys.argv[2])
    T = json.loads((d / "timeline.json").read_text())
    K, L, total = T["marks"], T["lines"], T["total"]

    def w(lid, start):
        return next(q["s"] for q in L[lid]["words"] if q["w"].replace("İ", "i").replace("I", "ı").lower().startswith(start))

    cak, got = w("m1", "çakmak"), K["takas"] + 0.62
    music = compose([(0, L["m1"]["e"], "talk"), (K["park"], L["h3"]["s"], "talk"), (L["h3"]["s"], L["m2"]["s"], "sneak"), (L["c2"]["s"], K["takas"], "talk"),
                     (K["takas"], L["m3"]["s"] - 0.2, "party"), (L["m3"]["s"], K["kurye"], "soft"), (K["kurye"], w("k1", "ama") - 0.1, "talk"),
                     (w("k1", "ama"), K["freeze"], "sneak"), (K["end"], total - 0.7, "party")],
                    [(L["h2"]["s"] - 0.04, "stab"), (K["freeze"], "stab"), (total - 0.62, "button")], total)
    fx = Track(total)
    a = fx.add
    a(0, boom(), 0.5); a(0.02, ding((1568, 2093)), 0.35); a(w("h1", "galeri") - 0.2, whoosh(0.3), 0.4); a(w("h1", "galeri") - 0.02, pop(300), 0.7)
    a(cak - 0.02, click(0.04, 1500, 6000), 0.4); a(cak + 0.1, flame(0.6), 0.35); a(cak + 0.35, tone(392, 0.4, 0.12, ((1, 1), (2, 0.3))), 0.3); a(cak + 0.5, tone(294, 0.5, 0.16, ((1, 1), (2, 0.3))), 0.3)
    a(L["h2"]["s"] - 0.05, boom(0.9), 0.9)
    a(K["park"] - 0.17, whoosh(), 0.55); a(K["kurye"] - 0.17, whoosh(), 0.55)
    a(w("h3", "özel") - 0.15, ding((1319, 1568, 2093)), 0.35)
    a(w("m2", "biy") - 0.05, pop(420), 0.6); a(L["h4"]["s"] - 0.06, boom(0.6), 0.7); a(L["h4"]["s"] - 0.06, thud(), 0.6)
    a(K["takas"] - 0.04, boom(), 0.8); a(K["takas"] + 0.1, whoosh(0.55), 0.7); a(got - 0.05, thud(), 0.6); a(got, cash(), 0.6); a(got + 0.1, flame(0.9), 0.5)
    a(w("h5", "yüz"), pop(), 0.5); a(w("h5", "yüz") + 0.05, ding((1568,)), 0.2)
    a(L["m3"]["s"] + 0.08, thud(), 1.0); a(L["m3"]["s"] + 0.08, pop(200), 0.6)
    a(K["kurye"] + 0.12, bell(), 0.4, 0.4)
    a(K["freeze"], boom(1.2), 0.9); a(K["end"], pop(300), 0.6); a(K["end"] + 0.15, pop(420), 0.4); a(K["end"] + 0.4, pop(520), 0.5)
    n = int(total * SR)
    amb = Track(total)  # the park: far traffic and a few birds
    m = int((K["freeze"] - K["park"]) * SR)
    x = bandnoise(m, 60, 420)
    f = int(0.4 * SR)
    x[:f] *= np.linspace(0, 1, f)
    x[-f:] *= np.linspace(1, 0, f)
    amb.add(K["park"], x, 0.04)
    for t in np.arange(K["park"] + 0.4, K["freeze"] - 1, 3.1):
        amb.add(t + rng.uniform(0, 1), bird(), 0.028, rng.uniform(-0.8, 0.8))
    with wave.open(str(d / "dialogue.wav")) as wf:
        dlg = np.frombuffer(wf.readframes(wf.getnframes()), np.int16).astype(np.float32) / 32768
    dlg = np.pad(dlg, (0, max(0, n - len(dlg))))[:n]
    duck = smooth(smooth((np.sqrt(np.maximum(smooth(dlg ** 2, 9600), 0)) > 0.012).astype(float), 7200), 7200)
    mus = music / (np.sqrt((music ** 2).mean()) + 1e-9) * 0.12
    mix = dlg[:, None] * 1.6 + mus * (0.95 - 0.60 * duck)[:, None] + fx.x[:n] * (0.55 - 0.2 * duck)[:, None] + amb.x[:n]
    tail = int(0.3 * SR)
    mix[-tail:] *= np.linspace(1, 0, tail)[:, None]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-af",
                    "acompressor=threshold=-15dB:ratio=2.5:attack=8:release=160,loudnorm=I=-14:TP=-1.5:LRA=9", "-ar", str(SR), str(out)],
                   input=mix.astype(np.float32).tobytes(), check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
