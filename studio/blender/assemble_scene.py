"""Motor A scene assembly: dialogue + foley + room tone + comedy sting, ducked under speech, -14 LUFS.

Usage: python blender/assemble_scene.py <frames_dir> <voice_dir> <scene.json> <out_dir>
"""
import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from assemble import boing, pluck, tone, wah_wah  # noqa: E402  (comedy-only sounds)
from studio import qc  # noqa: E402
from studio.audio import SR, _env, _fast_lowpass, duck, loudnorm_file, place, write_wav  # noqa: E402

rng = np.random.default_rng(7)


def read_wav(path):
    with wave.open(str(path)) as wf:
        sr = wf.getframerate()
        a = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    if sr != SR:
        a = np.interp(np.linspace(0, len(a), int(len(a) * SR / sr)), np.arange(len(a)), a).astype(np.float32)
    return a


def clink():
    return sum(tone(f, 0.35, decay=14) for f in (3100, 4650, 6020)) * 0.15


def simmer(dur):
    """Pot simmering: low rumble + random bubble pops."""
    n = int(dur * SR)
    base = _fast_lowpass(rng.standard_normal(n).astype(np.float32), 0.01) * 0.08
    for t in rng.uniform(0, dur, int(dur * 9)):
        f = rng.uniform(250, 700)
        place(base, tone(f, 0.06, decay=60) * 0.05, t)
    return base


def room(dur):
    n = int(dur * SR)
    return _fast_lowpass(rng.standard_normal(n).astype(np.float32), 0.004) * 0.05


def main():
    frames, voice, scene_p, out = (Path(a) for a in sys.argv[1:5])
    scene = json.loads(scene_p.read_text(encoding="utf-8"))
    fps = scene.get("fps", 24)
    out.mkdir(parents=True, exist_ok=True)
    n = len(list(frames.glob("f_*.png")))
    dur = n / fps
    dialogue = np.zeros(int(dur * SR), np.float32)
    d = read_wav(voice / "dialogue.wav")
    dialogue[: min(len(d), len(dialogue))] = d[: len(dialogue)]
    amb = room(dur) + simmer(dur)
    sfx = np.zeros_like(dialogue)
    place(sfx, clink(), 0.25, 0.6)          # spoon taps the pot
    place(sfx, clink() * 0.5, 0.7, 0.4)
    place(sfx, boing() * 0.5, 1.4, 0.45)    # comic "yuck" beat on the grimace
    music = np.zeros_like(dialogue)
    for i, f in enumerate((523.3, 659.3, 784.0, 659.3)):  # tiny pizzicato hook at the start
        place(music, pluck(f, 0.3), 0.05 + i * 0.16, 0.25)
    place(music, wah_wah() * 0.6, 7.0, 0.8)  # sting after the punchline
    bed = duck(amb + music, dialogue, 0.55)
    mix = dialogue * 1.0 + bed + sfx
    write_wav(out / "mix_raw.wav", mix)
    loudnorm_file(out / "mix_raw.wav", out / "mix.wav")
    final = out / "motor-a-demo.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-framerate", str(fps), "-i", str(frames / "f_%04d.png"),
        "-i", str(out / "mix.wav"),
        "-vf", "scale=1080:1920:flags=lanczos,unsharp=5:5:0.4,format=yuv420p", "-r", "30",
        "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-c:a", "aac", "-b:a", "192k",
        "-shortest", "-movflags", "+faststart", str(final)], check=True)
    report = qc.check(final, min_s=5, max_s=60, need_subs=False)
    (out / "qc.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
