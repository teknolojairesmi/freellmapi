"""Motor A: 3D comedy via Runway's official API.

Flow per video
  1. Keyframe per scene with gen4_image + the fixed character reference images
     (characters/*.png) so faces, clothes and the flat stay consistent.
  2. image_to_video per scene (gen4_turbo: cheap, silent; veo3.1_fast: with
     native dialogue/sound, ~3x the price). Model is RUNWAY_MODEL.
  3. Clips are conformed to 1080x1920/30fps, cut together with quick cuts,
     and get a sound layer (native audio, or synthesized SFX + bed). No subtitles.

Every call is checked against RUNWAY_DAILY_CREDIT_CAP before it is made, and
credits are written to the ledger.
"""
from __future__ import annotations

import base64
import json
import subprocess
import time
import zlib
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import requests

from . import audio, qc
from .config import STUDIO_ROOT, Settings
from .costs import RUNWAY_USD_PER_CREDIT
from .db import Ledger

API = "https://api.dev.runwayml.com"
VERSION = "2024-11-06"
BIBLE = STUDIO_ROOT / "characters" / "bible.json"
IMAGE_CREDITS = 8  # gen4_image 1080p


class RunwayError(RuntimeError):
    pass


class Runway:
    def __init__(self, s: Settings, ledger: Ledger, video_id: str | None):
        if not s.runway_api_key:
            raise RunwayError("RUNWAY_API_KEY is not set: the comedy engine cannot render")
        self.s, self.ledger, self.video_id = s, ledger, video_id
        self.h = {"Authorization": f"Bearer {s.runway_api_key}", "X-Runway-Version": VERSION,
                  "Content-Type": "application/json"}

    def _budget(self, credits: float) -> None:
        if not self.s.paid_generation:
            raise RunwayError("paid generation is disabled (STUDIO_PAID_GENERATION is not true); no request sent")
        cap = self.s.runway_daily_credit_cap
        if cap <= 0:
            raise RunwayError("RUNWAY_DAILY_CREDIT_CAP is 0: set a daily credit limit before spending credits")
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        used = self.ledger.day_units("runway", today)
        if used + credits > cap:
            raise RunwayError(f"daily Runway cap reached ({used:.0f}+{credits:.0f} > {cap})")

    def _task(self, path: str, body: dict, credits: float) -> str:
        self._budget(credits)
        r = requests.post(API + path, headers=self.h, json=body, timeout=60)
        if r.status_code >= 300:
            raise RunwayError(f"{path} {r.status_code}: {r.text[:400]}")
        task_id = r.json()["id"]
        deadline = time.time() + 900
        while time.time() < deadline:
            time.sleep(6)
            t = requests.get(f"{API}/v1/tasks/{task_id}", headers=self.h, timeout=30).json()
            if t["status"] == "SUCCEEDED":
                self.ledger.add_cost("runway", credits, "credits", credits * RUNWAY_USD_PER_CREDIT, self.video_id)
                return t["output"][0]
            if t["status"] in ("FAILED", "CANCELLED"):
                raise RunwayError(f"task {task_id} {t['status']}: {t.get('failure')} ({t.get('failureCode')})")
        raise RunwayError(f"task {task_id} timed out")

    def image(self, prompt: str, refs: dict[str, str]) -> str:
        body = {"model": "gen4_image", "promptText": prompt[:1000], "ratio": "1080:1920",
                "referenceImages": [{"uri": uri, "tag": tag} for tag, uri in refs.items()]}
        return self._task("/v1/text_to_image", body, IMAGE_CREDITS)

    def video(self, image_uri: str, prompt: str, seconds: int) -> str:
        model = self.s.runway_model
        if model.startswith("veo"):
            seconds = min((4, 6, 8), key=lambda d: abs(d - seconds))
            body = {"model": model, "promptImage": image_uri, "promptText": prompt[:1000],
                    "ratio": "720:1280" if model == "veo3.1_fast" else "1080:1920", "duration": seconds,
                    "audio": True}
        else:
            seconds = max(2, min(10, seconds))
            body = {"model": model, "promptImage": [{"uri": image_uri, "position": "first"}],
                    "promptText": prompt[:1000], "ratio": "720:1280", "duration": seconds}
        return self._task("/v1/image_to_video", body, seconds * self.s.runway_credits_per_second)


def _data_uri(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def _download(url: str, dst: Path) -> Path:
    with requests.get(url, stream=True, timeout=300) as r:
        r.raise_for_status()
        with dst.open("wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    return dst


def _has_audio(path: Path) -> bool:
    return any(s["codec_type"] == "audio" for s in qc.probe(path)["streams"])


def produce_comedy(settings: Settings, ledger: Ledger, video_id: str) -> dict:
    from .pipeline import video_dir, write_delivery

    v = ledger.get_video(video_id)
    script = json.loads(v["script_json"])
    bible = json.loads(BIBLE.read_text(encoding="utf-8"))
    out = video_dir(settings, video_id)
    (out / "script.json").write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")

    refs = {}
    for name, rel in bible["reference_images"].items():
        p = STUDIO_ROOT / rel
        if not p.exists():
            raise RunwayError(f"missing character reference {rel}; run the one-time character setup first")
        refs[name.lower()] = _data_uri(p)

    rw = Runway(settings, ledger, video_id)
    clips: list[Path] = []
    for i, sc in enumerate(script["scenes"], 1):
        clip = out / f"clip_{i:02d}.mp4"
        if not clip.exists():  # resume: never pay twice for a finished clip
            prompt = (f"{bible['style']}. {sc['visual_prompt']}. "
                      + " ".join(f"@{n.lower()} is {d}." for n, d in bible["characters"].items()
                                 if n.lower() in sc["visual_prompt"].lower() or n in sc.get("action", "")))
            key = out / f"key_{i:02d}.png"
            if not key.exists():
                _download(rw.image(prompt, refs), key)
            motion = f"{sc.get('camera', '')}. {sc['action']}. {sc.get('expression', '')}"
            if sc.get("dialogue"):
                motion += f' The character says: "{sc["dialogue"]}"'
            _download(rw.video(_data_uri(key), motion, int(sc.get("duration", 5))), clip)
        clips.append(clip)

    # Conform and concatenate.
    norm = []
    for c in clips:
        n = c.with_name(c.stem + "_n.mp4")
        a_in = [] if _has_audio(c) else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono"]
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(c), *a_in,
                        "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,format=yuv420p",
                        "-c:v", "libx264", "-crf", "18", "-c:a", "aac", "-ar", "48000", "-ac", "1", "-shortest", str(n)],
                       check=True)
        norm.append(n)
    lst = out / "concat.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in norm))
    joined = out / "joined.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
                    str(joined)], check=True)

    # Sound layer: native audio + light bed + impacts on cuts.
    dur = float(qc.probe(joined)["format"]["duration"])
    rng = np.random.default_rng(zlib.crc32(video_id.encode()))
    n = int(dur * audio.SR) + audio.SR
    sfx = audio.ambience(rng, n / audio.SR, bpm=118) * 0.25
    t = 0.0
    for c in norm[:-1]:
        t += float(qc.probe(c)["format"]["duration"])
        audio.place(sfx, audio.whoosh(rng, 0.35), t - 0.2, 0.4)
    audio.place(sfx, audio.impact(), 0.0, 0.6)
    audio.write_wav(out / "bed.wav", sfx)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(joined), "-i", str(out / "bed.wav"),
                    "-filter_complex", "[0:a][1:a]amix=inputs=2:weights='1 0.6':normalize=0,loudnorm=I=-14:TP=-1.5",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                    "-shortest", str(out / "final.mp4")], check=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "1.0", "-i", str(out / "final.mp4"), "-frames:v", "1",
                    str(out / "cover.jpg")], check=True)

    report = qc.check(out / "final.mp4", min_s=30, max_s=60)
    status = "qc_passed" if report["ok"] else "qc_failed"
    ledger.update_video(video_id, status=status, video_path=str(out / "final.mp4"), cover_path=str(out / "cover.jpg"),
                        duration_s=report["duration"], qc_report=json.dumps(report, ensure_ascii=False))
    write_delivery(out, video_id, script, report)
    return report
