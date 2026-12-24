"""Keeps an actor's voice full when they shout: pitch peaks above a knee are lowered (PSOLA, timbre untouched).

Usage: python voice_even.py <in_dir> <out_dir> <knee Hz> <power 0-1> <line id>...      (needs praat-parselmouth)
"""
import sys
from pathlib import Path

import numpy as np
import parselmouth
from parselmouth.praat import call


LEAST = 2 ** (-2 / 12)  # never more than two semitones: beyond that the voice starts to crackle


def even(src: Path, dst: Path, knee: float, power: float) -> str:
    s = parselmouth.Sound(str(src))
    man = call(s, "To Manipulation", 0.01, 75, 450)
    tier = call(man, "Extract pitch tier")
    n = call(tier, "Get number of points")
    if not n:
        s.save(str(dst), "WAV")
        return "no pitch"
    pts = [(call(tier, "Get time from index", i), call(tier, "Get value at index", i)) for i in range(1, n + 1)]
    f = np.array([p[1] for p in pts])
    med = np.median(f)
    base = min(1.0, (knee / med) ** 0.75)  # a line that is high as a whole comes down as a whole
    g = f * base
    g = np.where(g > knee, knee * (g / knee) ** power, g)
    g = np.maximum(g, f * LEAST)
    if np.allclose(g, f):
        s.save(str(dst), "WAV")
        return "as it was"
    new = call("Create PitchTier", "p", 0, s.duration)
    for (t, _), v in zip(pts, g):
        call(new, "Add point", t, float(v))
    call([man, new], "Replace pitch tier")
    call(man, "Get resynthesis (overlap-add)").save(str(dst), "WAV")
    return f"median {med:.0f} -> {np.median(g):.0f}, top {np.percentile(f, 95):.0f} -> {np.percentile(g, 95):.0f}"


if __name__ == "__main__":
    a, b = Path(sys.argv[1]), Path(sys.argv[2])
    b.mkdir(parents=True, exist_ok=True)
    for lid in sys.argv[5:]:
        print(lid, even(a / f"{lid}.wav", b / f"{lid}.wav", float(sys.argv[3]), float(sys.argv[4])))
