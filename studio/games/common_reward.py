"""Shared helpers for the comic 'tam anında durdur' levels."""
import subprocess
import numpy as np
from PIL import ImageDraw
from pause_game import W, H, FPS, TOTAL, CX, F, center, audio, YEL, WHITE, f_chip, f_small

f_stamp = F("Black", 86)

def chip(d, level):
    txt = f"SEVİYE {level}"
    cw = f_chip.getlength(txt) + 48
    d.rounded_rectangle([CX - cw / 2, 120, CX + cw / 2, 176], 28, outline=(30, 30, 40), width=4, fill=(30, 30, 40, 220))
    center(d, 128, txt, f_chip, YEL)

def stamp(d, text, y=1480):
    sw = f_stamp.getlength(text) + 70
    d.rounded_rectangle([CX - sw / 2, y, CX + sw / 2, y + 140], 26, fill=(200, 20, 40, 240), outline=WHITE, width=8)
    center(d, y + 20, text, f_stamp, WHITE)

def footer(d, level=None):
    """level=None -> no level text at all (user's choice for the drone and monkey videos)."""
    last = "Abone Ol Ve Takip Et!" if level is None else f"Seviye {level + 1} için Abone Ol Ve Takip Et!"
    for dy, txt, col in ((-230, "Yakaladıysan yorumlara YAKALADIM yaz!", WHITE), (-170, last, YEL)):
        x = (W - f_small.getlength(txt)) / 2
        d.text((x + 3, H + dy + 3), txt, font=f_small, fill=(0, 0, 0, 170))
        d.text((x, H + dy), txt, font=f_small, fill=col)

def render(frame_fn, out, wav):
    audio(wav)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-crf", "18",
                          "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
                          "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    for n in range(TOTAL):
        p.stdin.write(frame_fn(n).tobytes())
    p.stdin.close(); p.wait()
