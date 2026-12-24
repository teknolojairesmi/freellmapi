"""Sound effects, music and final mix of the Rıfkı short. Reuses the Motorcular sound tools and band.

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
from ses_tasarimi import SR, Track, bandnoise, boom, click, env, pop, smooth, thud, whoosh  # noqa: E402

rng = np.random.default_rng(3)


def engine(d: float, die: float) -> np.ndarray:
    """An old four-cylinder: firing pulses that stumble and slow down after `die`."""
    t = np.arange(int(d * SR)) / SR
    after = np.maximum(t - die, 0)
    rate = 62 * np.exp(-after * 1.5) * (1 + 0.02 * np.sin(t * 23)) * (1 - 0.35 * (after > 0) * (np.sin(after * 24) > 0.2))
    ph = np.cumsum(rate) / SR
    x = np.exp(-(ph % 1) * 5) - 0.18 + 0.4 * np.sin(2 * np.pi * ph) + 0.25 * np.sin(np.pi * ph)
    x = x * (1 + 0.35 * bandnoise(len(t), 60, 900))
    f = np.fft.rfft(x)
    fr = np.fft.rfftfreq(len(x), 1 / SR)
    x = np.fft.irfft(f / (1 + (fr / 900) ** 2) / (1 + (45 / np.maximum(fr, 1)) ** 4), len(x))
    return x / np.abs(x).max() * np.clip((d - t) / 0.5, 0, 1) * np.clip(t / 0.05, 0, 1)


def hiss(d: float) -> np.ndarray:
    n = int(d * SR)
    return bandnoise(n, 1800, 6000) * np.minimum(np.arange(n) / SR / 0.15, 1) * np.linspace(1, 0, n) ** 1.3


def clang(f: float, d: float) -> np.ndarray:
    n = int(d * SR)
    t = np.arange(n) / SR
    return sum(g * np.sin(2 * np.pi * f * k * t) * np.exp(-t * (5 + 3 * i)) for i, (k, g) in enumerate(((1, 1), (1.48, .7), (2.27, .6), (3.61, .4), (5.1, .25)))) * env(n, .001, d / 2)


def main() -> int:
    d, out = Path(sys.argv[1]), Path(sys.argv[2])
    T = json.loads((d / "timeline.json").read_text())
    K, L, total = T["marks"], T["lines"], T["total"]
    r3, fall, hit = L["r3"]["s"], K["fall"], K["fall"] + 0.22
    music = compose([(0, K["die"], "party"), (K["sanayi"], K["bak"], "talk"), (K["bak"], K["dus"], "sneak")],
                    [(L["u1"]["e"] + 0.02, "sad"), (hit + 0.75, "button")], total)
    fx = Track(total)
    a = fx.add
    a(0, engine(K["cam"] + 1.2, K["die"]), 0.5)
    a(K["die"], boom(), 1.2); a(K["die"], click(0.12, 200, 5000), 1.2); a(K["die"] + 0.06, clang(310, 0.5), 0.3); a(K["die"] + 0.15, hiss(2.6), 0.10)
    for k in range(3):
        a(K["die"] + 0.42 + k * 0.27, thud(), 0.45)
    for m in ("sanayi", "bak"):
        a(K[m] - 0.12, whoosh(), 0.5)
    a(K["sanayi"] + 0.15, clang(1250, 0.3), 0.14, 0.4); a(K["sanayi"] + 0.42, clang(1180, 0.3), 0.12, 0.4)
    m = next(w["s"] for w in L["u1"]["words"] if w["w"].startswith("Motor"))
    a(m, pop(260), 0.5); a(L["u1"]["e"] + 0.02, boom(0.8), 0.6)
    n = int((r3 - K["dus"]) * SR)  # the pressure rises, then a breath of silence
    tt = np.arange(n) / SR
    a(K["dus"], np.sin(2 * np.pi * np.cumsum(70 + 120 * (tt / tt[-1]) ** 2) / SR) * (tt / tt[-1]) ** 1.5 * np.clip((tt[-1] - tt) / 0.05, 0, 1), 0.35)
    a(r3 - 0.03, boom(1.3), 1.1); a(r3, thud(), 0.8); a(r3 + 0.05, hiss(1.2), 0.07)
    b = next(w["s"] for w in L["r3"]["words"] if w["w"].startswith("Bu"))
    a(b - 0.12, whoosh(0.35), 0.4); a(b + 0.35, pop(420), 0.4)
    a(hit, clang(420, 0.9), 0.75, 0.3); a(hit, thud(), 1.1, 0.2); a(hit + 0.2, clang(560, 0.6), 0.4, 0.3); a(hit + 0.34, clang(610, 0.5), 0.25, 0.3)
    with wave.open(str(d / "dialogue.wav")) as wf:
        dlg = np.frombuffer(wf.readframes(wf.getnframes()), np.int16).astype(np.float32) / 32768
    n = int(total * SR)
    dlg = np.pad(dlg, (0, max(0, n - len(dlg))))[:n]
    duck = smooth(smooth((np.sqrt(np.maximum(smooth(dlg ** 2, 9600), 0)) > 0.012).astype(float), 7200), 7200)
    mus = music / (np.sqrt((music ** 2).mean()) + 1e-9) * 0.10
    mix = dlg[:, None] * 1.6 + mus * (0.95 - 0.55 * duck)[:, None] + fx.x[:n] * (0.5 - 0.2 * duck)[:, None]
    tail = int(0.25 * SR)
    mix[-tail:] *= np.linspace(1, 0, tail)[:, None]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-af",
                    "acompressor=threshold=-15dB:ratio=2.5:attack=8:release=160,loudnorm=I=-14:TP=-1.5:LRA=9", "-ar", str(SR), str(out)],
                   input=mix.astype(np.float32).tobytes(), check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
