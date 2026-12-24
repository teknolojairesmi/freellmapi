"""Cleans hiss and crackle from the chosen lines: rebuilds clipped peaks and holds back harsh S/Ş bursts.

Usage: python voice_clean.py <in_dir> <out_dir>
"""
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np


def soften(x: np.ndarray, sr: int, split: float = 5200, ratio: float = 0.30) -> np.ndarray:
    """The band above `split` may never be louder than `ratio` of the line's own speech level."""
    f = np.fft.rfft(x)
    fr = np.fft.rfftfreq(len(x), 1 / sr)
    high = np.fft.irfft(f / (1 + (split / np.maximum(fr, 1)) ** 8), len(x))
    k = max(1, int(sr * 0.006))
    win = np.hanning(2 * k + 1) / np.hanning(2 * k + 1).sum()
    rms = lambda s: np.sqrt(np.convolve(s ** 2, win, "same") + 1e-10)  # noqa: E731
    e = rms(x)
    speech = np.sqrt(np.mean(x[e > e.max() * 0.15] ** 2))
    gain = np.minimum(1, speech * ratio / rms(high))
    return x - high + high * np.convolve(gain, win, "same")


def clean(src: Path, dst: Path) -> None:
    with wave.open(str(src)) as r:
        sr = r.getframerate()
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-af", "volume=-3dB,adeclip=t=5,highpass=f=70", "-ac", "1", "-f", "f32le", "-"],
                         check=True, capture_output=True).stdout
    x = soften(np.frombuffer(raw, np.float32).astype(np.float64), sr)
    x *= 0.8 / max(0.8, np.abs(x).max())
    with wave.open(str(dst), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(sr)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def main() -> int:
    a, b = Path(sys.argv[1]), Path(sys.argv[2])
    b.mkdir(parents=True, exist_ok=True)
    for p in sorted(a.glob("*.wav")):
        clean(p, b / p.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
