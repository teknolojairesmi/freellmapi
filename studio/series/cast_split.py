"""Cuts a character's one-go take (cast_takes.py) into one WAV per line.

Usage: python cast_split.py <kadro.json> <takes_dir> <out_dir> huseyin=1 mehmet=2 ...
The cuts are the N-1 pauses that best fit the expected length of every line.
"""
from __future__ import annotations

import json
import sys
import wave
from pathlib import Path

import numpy as np


def read(p: Path):
    with wave.open(str(p)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768, w.getframerate()


def split(a: np.ndarray, sr: int, texts: list[str]) -> tuple[list[tuple[float, float]], float]:
    """Some takes read the notes aloud first, so the lines may start anywhere; the speech rate is searched."""
    return min((_split(a, sr, texts, rate) for rate in (9, 10.5, 12, 13.5, 15, 17)), key=lambda q: q[1])


def _split(a: np.ndarray, sr: int, texts: list[str], rate: float) -> tuple[list[tuple[float, float]], float]:
    hop = sr // 100
    e = np.sqrt(np.convolve(a ** 2, np.ones(hop * 3) / (hop * 3), "same"))[::hop]
    loud = e > max(0.006, 0.05 * np.percentile(e, 95))
    runs, i = [], 0  # voiced stretches [start, end) in 10 ms steps
    while i < len(loud):
        j = i
        while j < len(loud) and loud[j] == loud[i]:
            j += 1
        if loud[i] and j - i >= 4:
            runs.append([i, j])
        i = j
    n, m = len(runs), len(texts)
    size = np.array([sum(c.isalpha() for c in t) + 3 for t in texts], float)
    want = size / rate * 100
    cum = np.r_[0, np.cumsum([b - a for a, b in runs])]
    gap = [0.0] + [runs[k][0] - runs[k - 1][1] for k in range(1, n)] + [0.0]
    best = np.full((m + 1, n + 1), np.inf)
    back = np.zeros((m + 1, n + 1), int)
    best[0, :] = 0  # a free start
    for k in range(1, m + 1):
        for j in range(k, n + 1):
            for i in range(k - 1, j):
                if best[k - 1, i] == np.inf:
                    continue
                inner = max([gap[q] for q in range(i + 1, j)] or [0])
                c = best[k - 1, i] + 2.0 * np.log((cum[j] - cum[i] + 8) / (want[k - 1] + 8)) ** 2 + (inner / 100) ** 2 * 1.5 - (min(gap[i], 150) / 100 * 1.5 if k > 1 else 0)
                if c < best[k, j]:
                    best[k, j], back[k, j] = c, i
    out, j = [], n
    for k in range(m, 0, -1):
        i = back[k, j]
        out.append((runs[i][0] / 100, runs[j - 1][1] / 100))
        j = i
    return out[::-1], float(best[m, n])


def f0(a: np.ndarray, sr: int) -> np.ndarray:
    n, out = int(sr * 0.05), []
    for k in range(0, len(a) - n, n // 2):
        x = a[k:k + n]
        if np.sqrt((x ** 2).mean()) < 0.03:
            continue
        x = x - x.mean()
        c = np.correlate(x, x, "full")[n - 1:]
        lo, hi = sr // 420, sr // 70
        j = lo + int(c[lo:hi].argmax())
        if c[j] > 0.5 * c[0]:
            out.append(sr / j)
    return np.array(out or [0.0])


def main() -> int:
    ep = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    src, dst = Path(sys.argv[2]), Path(sys.argv[3])
    dst.mkdir(parents=True, exist_ok=True)
    for pick in sys.argv[4:]:
        who, n = pick.split("=")
        n, _, begin = n.partition("@")  # huseyin=1@78.5 ignores what comes before 78.5 s
        lines = [ln for ln in ep["lines"] if ln["who"] == who]
        a, sr = read(src / f"{who}-{n}.wav")
        a = a[int(float(begin or 0) * sr):]
        cuts, cost = split(a, sr, [ln["text"] for ln in lines])
        print(f"## {who}-{n}: {len(a) / sr:.1f} s, cost {cost:.1f}")
        for k, (ln, (s, e)) in enumerate(zip(lines, cuts)):
            before = s - cuts[k - 1][1] if k else s
            x = a[int(max(0, s - min(0.12, before / 2)) * sr):int((e + 0.15) * sr)]
            with wave.open(str(dst / f"{ln['id']}.wav"), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(sr)
                w.writeframes((x * 32767).astype(np.int16).tobytes())
            p = np.percentile(f0(x, sr), [25, 50, 75])
            print(f"{ln['id']:5} {s:6.2f}-{e:6.2f} gap {before:4.2f} {e - s:5.2f}s {sum(c.isalpha() for c in ln['text']) / (e - s):4.1f} l/s  f0 {p[0]:.0f} {p[1]:.0f} {p[2]:.0f}  {ln['text'][:44]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
