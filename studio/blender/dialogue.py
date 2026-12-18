"""Motor A dialogue: one Turkish voice per character + per-word timing for lip sync.

Google Cloud TTS (WaveNet, free tier) with SSML <mark> before every word gives exact
word start times; the Blender scene turns them into mouth shapes. Synthesis only runs
when STUDIO_TTS_ENABLED=true and stays inside the free tier (free-only guard).
Local tests without a key use espeak (robotic) with evenly spread word timings.

Usage: python blender/dialogue.py <scene.json> <out_dir> [--provider google|espeak]
Writes <out_dir>/dialogue.wav (all lines placed on the timeline) and lipsync.json.
"""
from __future__ import annotations

import base64
import html
import io
import json
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from studio import google_auth  # noqa: E402
from studio.config import load  # noqa: E402

SR = 24000
URL = "https://texttospeech.googleapis.com/v1beta1/text:synthesize"


def ssml_for(line: dict) -> tuple[str, list[str]]:
    """<mark> before each word; '...' -> pause, *word* -> emphasis."""
    words = line["text"].split()
    parts, names = ["<speak>"], []
    for i, w in enumerate(words):
        name = f"w{i}"
        names.append(name)
        emph = w.startswith("*") and w.rstrip(".,!?…").endswith("*")
        clean = w.replace("*", "")
        parts.append(f'<mark name="{name}"/>')
        txt = html.escape(clean.replace("...", "").replace("…", ""))
        parts.append(f'<emphasis level="strong">{txt}</emphasis>' if emph else txt)
        if clean.endswith(("...", "…")):
            parts.append('<break time="450ms"/>')
    parts.append('<mark name="end"/></speak>')
    return " ".join(parts), [w.replace("*", "") for w in words]


def google_line(s, auth, line, voice) -> tuple[np.ndarray, list[dict]]:
    ssml, words = ssml_for(line)
    body = {
        "input": {"ssml": ssml},
        "voice": {"languageCode": "tr-TR", "name": voice["name"]},
        "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": SR,
                        "speakingRate": voice.get("rate", 1.0), "pitch": voice.get("pitch", 0.0)},
        "enableTimePointing": ["SSML_MARK"],
    }
    r = requests.post(URL, params=auth.params, headers=auth.headers, json=body, timeout=60)
    if r.status_code != 200:
        raise RuntimeError(f"Google TTS HTTP {r.status_code}: {google_auth.mask(r.text[:300], s)}")
    data = r.json()
    with wave.open(io.BytesIO(base64.b64decode(data["audioContent"]))) as wf:
        audio = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    marks = {tp["markName"]: float(tp["timeSeconds"]) for tp in data.get("timepoints", [])}
    end = marks.get("end", len(audio) / SR)
    timing = []
    for i, w in enumerate(words):
        a = marks.get(f"w{i}")
        b = marks.get(f"w{i + 1}", end)
        if a is not None:
            timing.append({"word": w, "start": a, "end": b})
    return audio, timing, len(ssml)


def espeak_line(line, voice) -> tuple[np.ndarray, list[dict]]:
    text = line["text"].replace("*", "")
    v = "tr+m3" if voice.get("gender") == "male" else "tr+f3"
    raw = subprocess.run(["espeak-ng", "-v", v, "-s", "150", "--stdout", text], capture_output=True, check=True).stdout
    with wave.open(io.BytesIO(raw)) as wf:
        sr = wf.getframerate()
        audio = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    if sr != SR:
        audio = np.interp(np.linspace(0, len(audio), int(len(audio) * SR / sr)), np.arange(len(audio)), audio)
    words = text.split()
    dur = len(audio) / SR
    lens = np.array([len(w) + 1 for w in words], float)
    edges = np.concatenate([[0], np.cumsum(lens) / lens.sum()]) * dur * 0.92 + 0.04
    return audio.astype(np.float32), [{"word": w, "start": float(edges[i]), "end": float(edges[i + 1])}
                                      for i, w in enumerate(words)], 0


def main() -> int:
    scene = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    provider = sys.argv[sys.argv.index("--provider") + 1] if "--provider" in sys.argv else "google"
    s = load()
    auth = None
    if provider == "google":
        if not s.tts_enabled:
            raise SystemExit("STUDIO_TTS_ENABLED is not true: Google synthesis refused")
        total_chars = sum(len(ssml_for(l)[0]) for l in scene["dialogue"])
        if s.tts_free_only and total_chars > s.tts_max_chars_per_video:
            raise SystemExit(f"{total_chars} chars exceeds the per-video limit; refused (free-only)")
        # Shared monthly counter used by every workflow (see studio/usage.py).
        from studio import usage
        if s.tts_free_only:
            if not usage.available(s):
                raise SystemExit("GITHUB_TOKEN missing: shared usage counter unavailable; refused (free-only)")
            used = usage.used_this_month(s)
            if used + total_chars > s.tts_monthly_cap:
                raise SystemExit(f"monthly cap: {used} + {total_chars} > {s.tts_monthly_cap}; refused (free-only)")
        auth = google_auth.resolve(s)
    duration = scene["seconds"]
    track = np.zeros(int(duration * SR) + SR, np.float32)
    lip, billed = [], 0
    for line in scene["dialogue"]:
        voice = scene["voices"][line["who"]]
        if provider == "google":
            audio, timing, chars = google_line(s, auth, line, voice)
            billed += chars
        else:
            audio, timing, _ = espeak_line(line, voice)
        # trim leading silence so the line starts on its cue
        nz = np.flatnonzero(np.abs(audio) > 0.01)
        lead = nz[0] / SR if len(nz) else 0.0
        start = line["at"]
        i0 = int(start * SR)
        seg = audio[int(lead * SR):]
        track[i0:i0 + len(seg)] += seg[: len(track) - i0]
        lip.append({"who": line["who"], "words": [{"word": t["word"], "start": start + t["start"] - lead,
                                                  "end": start + t["end"] - lead} for t in timing]})
    if provider == "google" and billed:
        from studio import usage
        if usage.available(s):
            usage.add(s, billed, "motor-a-dialogue")
    track = track[: int(duration * SR)]
    pcm = (np.clip(track, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(out / "dialogue.wav"), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    (out / "lipsync.json").write_text(json.dumps({"lines": lip, "billed_chars": billed}, ensure_ascii=False, indent=1))
    print(json.dumps({"provider": provider, "billed_chars": billed, "lines": len(lip)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
