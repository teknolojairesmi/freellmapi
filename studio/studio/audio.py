"""Programmatic sound design: cyber ambience, whooshes, impacts, UI ticks, ducking.

Everything is synthesised with numpy, so there are no music licences to worry
about and every video gets a slightly different bed (seeded per video).
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np

SR = 48000


def _env(n: int, attack: float, release: float) -> np.ndarray:
    a = max(1, int(attack * SR))
    r = max(1, int(release * SR))
    e = np.ones(n, dtype=np.float32)
    e[:min(a, n)] = np.linspace(0, 1, min(a, n))
    if r < n:
        e[-r:] *= np.linspace(1, 0, r) ** 2
    return e


def whoosh(rng: np.random.Generator, dur: float = 0.55) -> np.ndarray:
    n = int(dur * SR)
    noise = rng.standard_normal(n).astype(np.float32)
    # Sweep: blend low-passed and raw noise over time for a rising-falling swoosh.
    lp = _fast_lowpass(noise, 0.05)
    t = np.linspace(0, 1, n, dtype=np.float32)
    sweep = np.sin(np.pi * t) ** 2
    sig = lp * (1 - sweep) + (noise - lp) * sweep * 0.6
    return (sig * _env(n, dur * 0.45, dur * 0.5) * 0.5).astype(np.float32)


def _fast_lowpass(x: np.ndarray, alpha: float) -> np.ndarray:
    # Moving-average approximation (fast) of a one-pole low-pass.
    k = max(1, int(1 / alpha))
    kernel = np.ones(k, dtype=np.float32) / k
    return np.convolve(x, kernel, mode="same").astype(np.float32)


def impact(dur: float = 0.9) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    freq = 38 + 90 * np.exp(-t * 18)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    body = np.sin(phase) * np.exp(-t * 4.5)
    click = np.random.default_rng(1).standard_normal(n).astype(np.float32) * np.exp(-t * 60) * 0.35
    return ((body + click) * 0.9).astype(np.float32)


def sub_drop(dur: float = 1.3) -> np.ndarray:
    """Sub-bass drop (808 style): pitch falls from ~110 Hz to ~40 Hz."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    freq = 40 + 70 * np.exp(-t * 6)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    sig = np.tanh(np.sin(phase) * 1.6) * np.exp(-t * 2.4)
    return (sig * _env(n, 0.004, dur * 0.4) * 0.8).astype(np.float32)


def tick(freq: float = 1600, dur: float = 0.05) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    return (np.sin(2 * np.pi * freq * t) * np.exp(-t * 90) * 0.25).astype(np.float32)


def glitch(rng: np.random.Generator, dur: float = 0.18) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    sq = np.sign(np.sin(2 * np.pi * rng.uniform(300, 900) * t))
    crush = np.repeat(rng.standard_normal(n // 200 + 1), 200)[:n]
    return ((sq * 0.15 + crush * 0.2) * _env(n, 0.005, 0.08)).astype(np.float32)


def riser(dur: float = 1.2) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    freq = 200 + 1400 * (t / dur) ** 2
    phase = 2 * np.pi * np.cumsum(freq) / SR
    return (np.sin(phase) * (t / dur) ** 2 * 0.12).astype(np.float32)


def ambience(rng: np.random.Generator, dur: float, bpm: float = 100) -> np.ndarray:
    """Dark synth pad + soft pulse, the 'cyber atmosphere' bed."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    root = rng.choice([55.0, 58.27, 61.74, 65.41])  # A1, A#1, B1, C2
    chord = [1, 1.5, 2, 2.997, 4.0]
    pad = np.zeros(n, dtype=np.float32)
    for i, mult in enumerate(chord):
        f = root * mult
        lfo = 1 + 0.003 * np.sin(2 * np.pi * (0.1 + i * 0.03) * t)
        pad += np.sin(2 * np.pi * f * t * lfo) / (i + 1.5)
    pad *= 0.6 + 0.4 * np.sin(2 * np.pi * 0.08 * t) ** 2
    beat = 60 / bpm
    pulse = np.zeros(n, dtype=np.float32)
    kick = impact(0.35) * 0.45
    hat = rng.standard_normal(int(0.04 * SR)).astype(np.float32) * np.exp(-np.arange(int(0.04 * SR)) / SR * 120) * 0.05
    k = 0.0
    while k < dur:
        i = int(k * SR)
        seg = kick[: n - i]
        pulse[i:i + len(seg)] += seg
        h = int((k + beat / 2) * SR)
        if h < n:
            hs = hat[: n - h]
            pulse[h:h + len(hs)] += hs
        k += beat
    air = _fast_lowpass(rng.standard_normal(n).astype(np.float32), 0.02) * 0.05
    bed = pad * 0.18 + pulse * 0.5 + air
    return (bed * _env(n, 1.0, 1.5)).astype(np.float32)


def fit(x: np.ndarray, n: int) -> np.ndarray:
    """Pad with silence or cut so the array has exactly n samples."""
    if len(x) >= n:
        return x[:n].copy()
    return np.concatenate([x, np.zeros(n - len(x), dtype=x.dtype)])


def place(track: np.ndarray, clip: np.ndarray, at: float, gain: float = 1.0) -> None:
    i = int(at * SR)
    if i >= len(track) or i + len(clip) <= 0:
        return
    if i < 0:
        clip, i = clip[-i:], 0
    seg = clip[: len(track) - i]
    track[i:i + len(seg)] += seg * gain


def duck(bed: np.ndarray, voice: np.ndarray, amount: float = 0.35) -> np.ndarray:
    """Sidechain-style ducking: lower the bed while the voice is speaking."""
    win = int(0.05 * SR)
    envl = np.convolve(np.abs(voice), np.ones(win) / win, mode="same")
    envl = np.clip(envl / (envl.max() + 1e-9) * 4, 0, 1)
    envl = np.convolve(envl, np.ones(win * 4) / (win * 4), mode="same")
    return bed * (1 - amount * envl)


def write_wav(path: Path, audio: np.ndarray) -> None:
    peak = float(np.max(np.abs(audio)) or 1.0)
    audio = audio / max(peak, 1.0) * 0.98
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", str(path)],
        input=audio.astype(np.float32).tobytes(), check=True,
    )


def loudnorm_file(src: Path, dst: Path, target: float = -14.0) -> None:
    """Two-pass EBU R128 normalisation so the final file lands on -14 LUFS."""
    import json as _json
    import re as _re

    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(src), "-af",
                        f"loudnorm=I={target}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = _re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, _re.S)
    if not m:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-af", f"loudnorm=I={target}", str(dst)],
                       check=True)
        return
    j = _json.loads(m.group(0))
    af = (f"loudnorm=I={target}:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:"
          f"measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-af", af, "-ar", str(SR), str(dst)], check=True)
