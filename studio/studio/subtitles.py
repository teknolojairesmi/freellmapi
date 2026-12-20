"""Turkish subtitles: ASS (burned into the tech videos) and SRT (kept as a file)."""
from __future__ import annotations

from pathlib import Path

from .tts import Chunk


def _ts_ass(t: float) -> str:
    cs = int(round(t * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _ts_srt(t: float) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _upper_tr(text: str) -> str:
    return text.replace("i", "İ").replace("ı", "I").upper()


def write_ass(path: Path, chunks: list[Chunk], font: str = "Inter", accent_bgr: str = "00FFE5") -> None:
    # Bottom margin keeps text above the TikTok/Reels/Shorts UI (≈ bottom 20%).
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{font} Black,96,&H00FFFFFF,&H00{accent_bgr},&H00000000,&H96000000,-1,0,0,0,100,100,1,0,1,8,4,2,70,70,470,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    for i, c in enumerate(chunks):
        if c.end - c.start < 0.05:
            continue
        txt = _upper_tr(c.text).replace("\n", " ")
        # Pop in (overshoot) and alternate white / yellow so every line feels new.
        colour = r"\c&H00FFFFFF&" if i % 2 == 0 else r"\c&H0000E5FF&"
        anim = r"{" + colour + r"\fscx60\fscy60\t(0,70,\fscx115\fscy115)\t(70,140,\fscx100\fscy100)}"
        lines.append(f"Dialogue: 0,{_ts_ass(c.start)},{_ts_ass(c.end)},Sub,,0,0,0,,{anim}{txt}")
    path.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")


def write_srt(path: Path, chunks: list[Chunk]) -> None:
    out = []
    for i, c in enumerate(chunks, 1):
        out.append(f"{i}\n{_ts_srt(c.start)} --> {_ts_srt(c.end)}\n{c.text}\n")
    path.write_text("\n".join(out), encoding="utf-8")
