"""Automatic quality control on the final file, before anything is published."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path


def probe(path: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format",
                          str(path)], check=True, capture_output=True, text=True).stdout
    return json.loads(out)


def loudness(path: Path) -> float | None:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    return float(m[-1]) if m else None


def black_or_frozen(path: Path) -> float:
    """Seconds of pure black in the video (a sign of a broken render)."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-vf", "blackdetect=d=0.5:pix_th=0.05",
                        "-an", "-f", "null", "-"], capture_output=True, text=True)
    return sum(float(x) for x in re.findall(r"black_duration:([\d.]+)", r.stderr))


def check(path: Path, min_s: float = 30, max_s: float = 60, need_subs: bool = False,
          subtitle_path: Path | None = None) -> dict:
    problems: list[str] = []
    info = probe(path)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    dur = float(info["format"]["duration"])
    if not v:
        problems.append("no video stream")
    else:
        if (int(v["width"]), int(v["height"])) != (1080, 1920):
            problems.append(f"resolution {v['width']}x{v['height']} is not 1080x1920 (9:16)")
        if v.get("codec_name") != "h264":
            problems.append("video codec is not H.264")
    if not a:
        problems.append("no audio stream")
    if not (min_s <= dur <= max_s):
        problems.append(f"duration {dur:.1f}s outside {min_s:.0f}-{max_s:.0f}s")
    size_mb = path.stat().st_size / 1e6
    if size_mb > 250:
        problems.append(f"file is {size_mb:.0f} MB (>250 MB)")
    lufs = loudness(path) if a else None
    if lufs is not None and not (-17 <= lufs <= -11):
        problems.append(f"loudness {lufs:.1f} LUFS outside -17..-11")
    black = black_or_frozen(path)
    if black > 1.0:
        problems.append(f"{black:.1f}s of black frames")
    if need_subs and (not subtitle_path or not subtitle_path.exists() or subtitle_path.stat().st_size < 50):
        problems.append("Turkish subtitles missing")
    return {"ok": not problems, "problems": problems, "duration": dur, "size_mb": round(size_mb, 1),
            "lufs": lufs, "black_s": black}
