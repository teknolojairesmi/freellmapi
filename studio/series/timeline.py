"""Episode timeline: places every line, builds word times, mouth shapes and marks.

Usage: python timeline.py <episode.json> <voices_dir> <out_dir>
Writes dialogue.wav (48 kHz) and timeline.json (used by the film page and by the sound mix).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

SR, FPS = 48000, 30
# The acted takes come out brighter than the plain ones; this brings one speaker back to one tone.
ACT_TONE = "highshelf=f=4200:g=-7,equalizer=f=7500:t=q:w=0.8:g=-3"
VOWEL = {"a": (0.95, 1.0, 0), "e": (0.62, 1.25, 0), "ı": (0.36, 1.0, 0), "i": (0.32, 1.35, 0), "o": (0.62, 0.7, 0.9),
         "ö": (0.52, 0.7, 0.95), "u": (0.32, 0.6, 1.0), "ü": (0.30, 0.6, 1.0), "â": (0.9, 1, 0)}
CONS = {"m": 0.0, "b": 0.0, "p": 0.0, "f": 0.08, "v": 0.08}


def load(path: Path, tone: str = "anull") -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-af", tone, "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def rms(a: np.ndarray, n: int) -> np.ndarray:
    return np.sqrt(np.convolve(a ** 2, np.ones(n) / n, "same"))


def trimmed(a: np.ndarray) -> np.ndarray:
    v = np.flatnonzero(rms(a, 960) > 0.010)
    a = a[max(0, v[0] - 1400): v[-1] + 4200].copy()
    a[:480] *= np.linspace(0, 1, 480)
    a[-1900:] *= np.linspace(1, 0, 1900)
    loud = rms(a, 4800)
    return a * (0.115 / np.sqrt(np.mean(a[loud > 0.02] ** 2)))


def tighten(a: np.ndarray, longest: float = 0.34) -> np.ndarray:
    """Shorten long silences inside a line so the talk stays lively."""
    quiet = rms(a, 960) < 0.007
    keep, i = [], 0
    while i < len(a):
        j = i
        while j < len(a) and quiet[j] == quiet[i]:
            j += 1
        if quiet[i] and j - i > longest * SR:
            h = int(longest * SR / 2)
            keep += [a[i:i + h], a[j - h:j]]
        else:
            keep.append(a[i:j])
        i = j
    return np.concatenate(keep)


def word_times(text: str, a: np.ndarray):
    """Spread the letters over the voiced part of the line (Turkish is written as it is spoken)."""
    voiced = (rms(a, 1200) > 0.016).astype(float)
    cum = np.cumsum(voiced)
    cum /= cum[-1]
    letters = []
    words = text.split()
    for wi, w in enumerate(words):
        for ch in w.replace("İ", "i").replace("I", "ı").lower():
            if ch.isalpha():
                letters.append((wi, ch, 1.7 if ch in VOWEL else 0.8))
    tot = sum(x[2] for x in letters)
    pos, times = 0.0, []
    for wi, ch, wt in letters:
        t0 = np.searchsorted(cum, pos / tot) / SR
        pos += wt
        t1 = min(np.searchsorted(cum, min(pos / tot, 1.0)), len(a) - 1) / SR
        times.append((wi, ch, t0, t1))
    out = []
    for wi, w in enumerate(words):
        ts = [x for x in times if x[0] == wi]
        out.append({"w": w, "s": round(ts[0][2], 3), "e": round(ts[-1][3], 3)} if ts else {"w": w, "s": 0, "e": 0})
    return out, times


def mouth(times, a: np.ndarray):
    n = int(np.ceil(len(a) / SR * FPS)) + 2
    env = rms(a, 1600)
    env = env / (np.percentile(env, 92) + 1e-6)
    tr = np.zeros((n, 3))
    tr[:, 1] = 1
    for f in range(n):
        t = f / FPS
        hit = [x for x in times if x[2] <= t + 0.02 and x[3] > t - 0.012] or None
        level = float(np.clip(env[min(int(t * SR), len(a) - 1)], 0, 1.15))
        if hit and level > 0.10:
            closed = [x for x in hit if x[1] in CONS]
            x = closed[0] if closed else max(hit, key=lambda q: q[1] in VOWEL)
            o, w, r = VOWEL.get(x[1], (CONS.get(x[1], 0.24), 1.0, 0.0))
            tr[f] = (o * (0.45 + 0.55 * min(level, 1)), w, r)
    k = np.array([0.22, 0.56, 0.22])
    for c in range(3):
        tr[:, c] = np.convolve(np.pad(tr[:, c], 1, "edge"), k, "valid")
    return np.round(tr, 2).tolist()


def main() -> int:
    ep = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    voices, out = Path(sys.argv[2]), Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    lines = {ln["id"]: ln for ln in ep["lines"]}
    t, tl, marks, placed = 0.0, {}, {}, []
    for cue in ep["flow"]:
        if "mark" in cue:
            marks[cue["mark"]] = round(t, 3)
            t += cue.get("len", 0)
            continue
        ln = lines[cue["line"]]
        suffix = {"act": "-act", "alt": "-alt"}.get(ln.get("take", ""), "")
        a = tighten(trimmed(load(voices / f"{ln['id']}{suffix}.wav", ACT_TONE if suffix == "-act" else "anull")), cue.get("pause", 0.34))
        t = round((t + cue.get("gap", 0.2)) * FPS) / FPS
        words, times = word_times(ln["text"], a)
        d = len(a) / SR
        tl[ln["id"]] = {"who": ln["who"], "s": round(t, 3), "e": round(t + d, 3), "text": ln["text"],
                        "words": [{**w, "s": round(w["s"] + t, 3), "e": round(w["e"] + t, 3)} for w in words], "mouth": mouth(times, a)}
        placed.append((ln["who"], ln["id"], t, a))
        t += d
    total = round(t, 3)
    mix = np.zeros(int((total + 1) * SR), np.float32)
    for who, lid, s, a in placed:
        if lid in ep.get("phone", {}):  # the other end of the line: only slightly narrower, the voice must stay the same person
            p = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af",
                                "highpass=f=190,lowpass=f=4800,equalizer=f=1500:t=q:w=1:g=2.5",
                                "-f", "f32le", "-"], input=a.astype(np.float32).tobytes(), capture_output=True, check=True).stdout
            a = np.frombuffer(p, np.float32)
        i = int(s * SR)
        mix[i:i + len(a)] += a
    mix = np.clip(mix, -0.98, 0.98)
    with wave.open(str(out / "dialogue.wav"), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes((mix * 32767).astype(np.int16).tobytes())
    data = {"fps": FPS, "total": total, "marks": marks, "lines": tl}
    (out / "timeline.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"total": total, "marks": marks, "lines": {k: [v["s"], v["e"]] for k, v in tl.items()}}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
