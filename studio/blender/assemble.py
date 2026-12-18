"""Motor A pilot: comedy sound design (synthesised, licence-free) + 9:16 assembly + QC.

Comedy sounds only (footsteps, slip, plate crash, cartoon trombone, playful pluck bed);
the tech engine's cyber sounds are deliberately not used here.
Usage: python blender/assemble.py <frames_dir> <out_dir> [fps]
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from studio import qc  # noqa: E402
from studio.audio import SR, _env, _fast_lowpass, loudnorm_file, place, write_wav  # noqa: E402

rng = np.random.default_rng(20261218)


def tone(freq, dur, shape="sine", decay=6.0):
    t = np.arange(int(dur * SR)) / SR
    ph = 2 * np.pi * np.cumsum(np.broadcast_to(freq, t.shape)) / SR if np.ndim(freq) else 2 * np.pi * freq * t
    w = np.sin(ph) if shape == "sine" else np.sign(np.sin(ph)) * 0.5 + np.sin(2 * ph) * 0.2
    return (w * np.exp(-decay * t)).astype(np.float32)


def pluck(freq, dur=0.35):
    return tone(freq, dur, decay=9) * 0.6 + tone(freq * 2, dur, decay=14) * 0.25


def footstep():
    n = int(0.09 * SR)
    return (_fast_lowpass(rng.standard_normal(n).astype(np.float32), 0.08) * _env(n, 0.003, 0.08) * 1.6)


def slip():  # rising "zwip"
    dur = 0.35
    f = np.linspace(300, 1400, int(dur * SR))
    return tone(f, dur, decay=2) * 0.5


def crash():  # ceramic shatter: noise burst + inharmonic rings
    n = int(0.8 * SR)
    noise = rng.standard_normal(n).astype(np.float32)
    hi = (noise - _fast_lowpass(noise, 0.2)) * _env(n, 0.001, 0.7) * 0.9
    rings = sum(tone(fr, 0.8, decay=7) for fr in (2310, 3170, 4420, 5130)) * 0.12
    return hi + rings


def boing():
    dur = 0.5
    t = np.arange(int(dur * SR)) / SR
    f = 220 + 140 * np.sin(2 * np.pi * 9 * t) * np.exp(-4 * t)
    return tone(f, dur, decay=4) * 0.6


def wah_wah():  # sad trombone, 4 falling notes
    out = np.zeros(int(2.2 * SR), np.float32)
    for i, fr in enumerate((233, 220, 207, 196)):
        d = 0.45 if i < 3 else 0.9
        t = np.arange(int(d * SR)) / SR
        vib = fr * (1 + (0.02 * np.sin(2 * np.pi * 6 * t) if i == 3 else 0))
        note = tone(vib, d, "brass", decay=1.2) * _env(len(t), 0.03, 0.1)
        place(out, _fast_lowpass(note, 0.25), i * 0.45, 0.5)
    return out


def bed(dur):  # playful pizzicato loop, C major, 120 bpm
    out = np.zeros(int(dur * SR), np.float32)
    notes = [261.6, 329.6, 392.0, 329.6, 293.7, 349.2, 440.0, 349.2]
    beat = 0.25
    k = 0
    while k * beat < dur:
        place(out, pluck(notes[k % len(notes)]), k * beat, 0.35)
        if k % 4 == 0:
            place(out, pluck(notes[k % len(notes)] / 2, 0.5), k * beat, 0.4)
        k += 1
    return out


def main():
    frames, out = Path(sys.argv[1]), Path(sys.argv[2])
    fps = int(sys.argv[3]) if len(sys.argv) > 3 else 24
    out.mkdir(parents=True, exist_ok=True)
    n_frames = len(list(frames.glob("f_*.png")))
    dur = n_frames / fps
    music = bed(dur)
    music[int(2.2 * SR):int(3.6 * SR)] *= 0.15  # music stops on the trip (comic beat)
    music[int(3.6 * SR):] *= 0.0
    sfx = np.zeros_like(music)
    for i in range(8):
        place(sfx, footstep(), 0.1 + i * 0.25, 0.8)
    place(sfx, slip(), 2.05, 0.9)
    place(sfx, boing(), 2.35, 0.7)
    for i, t in enumerate((3.5, 3.58, 3.66, 3.74)):
        place(sfx, crash(), t + 0.05 * i, 0.9)
    place(sfx, pluck(880, 0.2), 3.55, 0.6)  # Aylin's catch "plink"
    place(sfx, wah_wah(), 5.3, 1.0)
    mix = music * 0.55 + sfx
    write_wav(out / "mix_raw.wav", mix)
    loudnorm_file(out / "mix_raw.wav", out / "mix.wav")
    final = out / "motor-a-pilot.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-framerate", str(fps), "-i", str(frames / "f_%04d.png"),
        "-i", str(out / "mix.wav"),
        "-vf", "scale=1080:1920:flags=lanczos,format=yuv420p", "-r", "30",
        "-c:v", "libx264", "-crf", "19", "-preset", "medium", "-c:a", "aac", "-b:a", "192k",
        "-shortest", "-movflags", "+faststart", str(final)], check=True)
    # Pilot is a short sample scene: duration window relaxed to 5-60 s; real videos use 30-60 s.
    report = qc.check(final, min_s=5, max_s=60, need_subs=False)
    (out / "qc.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
