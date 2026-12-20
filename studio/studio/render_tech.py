"""Motor B renderer: cyber motion graphics, kinetic type, glitch transitions.

Frames are drawn with Pillow/numpy and piped straight into ffmpeg, which also
burns the Turkish subtitles (ASS) and muxes the mixed audio. Output is
1080x1920, 30 fps, H.264 + AAC, -14 LUFS: what all three platforms expect.
"""
from __future__ import annotations

import math
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30

ACCENTS = {
    "cyan": (0, 229, 255),
    "magenta": (255, 46, 196),
    "lime": (170, 255, 0),
    "amber": (255, 176, 0),
    "violet": (150, 90, 255),
}

FONT_DIRS = [Path("/usr/share/fonts/opentype/inter"), Path("/usr/share/fonts/truetype/inter"),
             Path(__file__).resolve().parent.parent / "assets" / "fonts"]


def font_path(weight: str = "Black") -> str:
    for d in FONT_DIRS:
        for name in (f"Inter-{weight}.otf", f"Inter-{weight}.ttf", f"InterDisplay-{weight}.otf"):
            p = d / name
            if p.exists():
                return str(p)
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",):
        if Path(p).exists():
            return p
    raise RuntimeError("no usable font found; install fonts-inter")


def mono_path() -> str:
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"):
        if Path(p).exists():
            return p
    return font_path("Bold")


def upper_tr(text: str) -> str:
    """Turkish-aware uppercase (i -> İ, ı -> I)."""
    return text.replace("i", "İ").replace("ı", "I").upper()


def ease_out(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


@dataclass
class Segment:
    start: float
    end: float
    onscreen: str
    accent: tuple[int, int, int]
    image: Path | None = None
    index: int = 0
    stat: str = ""                                   # big number/value shown in the scene, e.g. "250 KG"
    compare: tuple[str, str] | None = None           # left vs right panels, e.g. ("HDD", "SSD")


@dataclass
class Timeline:
    duration: float
    segments: list[Segment]
    hook: str
    hook_end: float
    cta: str
    cta_start: float
    brand: str = "TEKNOLOJAİ"
    seed: int = 7
    beats: list[float] = field(default_factory=list)
    style: str = "neon"
    pops: list[float] = field(default_factory=list)   # caption starts: small zoom punch on each


# Visual styles: each video of the day gets a different look (see style_for).
STYLES = ("neon", "aurora", "uzay", "terminal", "sinema")

# Per-style colour sets; the video's seed picks one, so the same style varies too.
PALETTES = {
    "aurora": [[(0, 255, 170), (120, 80, 255)], [(255, 90, 200), (80, 160, 255)], [(0, 200, 255), (180, 255, 120)]],
    "uzay": [[(90, 170, 255)], [(255, 140, 70)], [(190, 110, 255)]],
    "terminal": [[(0, 255, 140), (255, 176, 0)], [(0, 230, 255), (0, 255, 140)], [(255, 176, 0), (0, 230, 255)]],
    "sinema": [[(255, 170, 80)], [(120, 200, 255)], [(255, 120, 120)]],
}
CREAM = (245, 235, 215)


def style_for(day: str, slot_index: int) -> str:
    """The day's i-th video gets a different style; the order shifts every day."""
    from datetime import date
    d = date(int(day[:4]), int(day[4:6]), int(day[6:8])).toordinal()
    return STYLES[(d * 2 + slot_index) % len(STYLES)]


# ---------------------------------------------------------------------------
# Static layers
# ---------------------------------------------------------------------------

def _background(accent: tuple[int, int, int]) -> np.ndarray:
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    x = np.linspace(-1, 1, W, dtype=np.float32)[None, :]
    base_top = np.array([10, 14, 32], dtype=np.float32)
    base_bot = np.array([2, 3, 10], dtype=np.float32)
    img = base_top * (1 - y[..., None]) + base_bot * y[..., None]
    img = np.broadcast_to(img, (H, W, 3)).copy()
    r = np.sqrt(x ** 2 + ((y - 0.36) * 1.9) ** 2)
    glow = np.clip(1 - r, 0, 1) ** 2.2
    img += glow[..., None] * np.array(accent, dtype=np.float32) * 0.42
    vign = np.clip(1.25 - np.sqrt(x ** 2 * 0.6 + ((y - 0.5) * 1.6) ** 2), 0.35, 1)
    img *= vign[..., None]
    return np.clip(img, 0, 255)


def _scanlines() -> np.ndarray:
    m = np.ones((H, 1, 1), dtype=np.float32)
    m[::4] = 0.82
    return m


def _image_bg(path: Path, accent: tuple[int, int, int]) -> Image.Image:
    im = Image.open(path).convert("RGB")
    scale = max(W * 1.15 / im.width, H * 1.15 / im.height)
    im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
    tint = Image.new("RGB", im.size, accent)
    im = Image.blend(im, tint, 0.18)
    dark = Image.new("RGB", im.size, (0, 0, 0))
    return Image.blend(im, dark, 0.45)


# ---------------------------------------------------------------------------
# Text
# ---------------------------------------------------------------------------

@dataclass
class WordSprite:
    img: Image.Image
    x: int
    y: int
    delay: float


def _layout_words(text: str, font: ImageFont.FreeTypeFont, max_w: int, center_y: int,
                  color: tuple[int, int, int], accent: tuple[int, int, int], stagger: float = 0.09,
                  line_gap: float = 1.08, style: str = "neon") -> list[WordSprite]:
    words = text.split()
    space = font.getlength(" ")
    lines: list[list[str]] = [[]]
    for w in words:
        trial = " ".join(lines[-1] + [w])
        if lines[-1] and font.getlength(trial) > max_w:
            lines.append([w])
        else:
            lines[-1].append(w)
    asc, desc = font.getmetrics()
    lh = int((asc + desc) * line_gap)
    total_h = lh * len(lines)
    y0 = center_y - total_h // 2
    sprites: list[WordSprite] = []
    k = 0
    pad = 40
    for li, line in enumerate(lines):
        lw = sum(font.getlength(w) for w in line) + space * (len(line) - 1)
        x = (W - lw) / 2
        for w in line:
            ww = int(font.getlength(w)) + pad * 2
            hh = asc + desc + pad * 2
            layer = _word_image(w, font, ww, hh, pad, color, accent, style)
            sprites.append(WordSprite(layer, int(x) - pad, y0 + li * lh - pad, k * stagger))
            x += font.getlength(w) + space
            k += 1
    return sprites


def _word_image(w: str, font, ww: int, hh: int, pad: int, color, accent, style: str) -> Image.Image:
    layer = Image.new("RGBA", (ww, hh), (0, 0, 0, 0))
    if style in ("aurora", "sinema"):
        sh = Image.new("RGBA", (ww, hh), (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((pad + 3, pad + 6), w, font=font, fill=(0, 0, 0, 170))
        layer.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)))
        ImageDraw.Draw(layer).text((pad, pad), w, font=font, fill=color + (255,))
        return layer
    glow = Image.new("RGBA", (ww, hh), (0, 0, 0, 0))
    ImageDraw.Draw(glow).text((pad, pad), w, font=font, fill=accent + (255,))
    glow = glow.filter(ImageFilter.GaussianBlur(14))
    layer.alpha_composite(glow)
    layer.alpha_composite(glow)
    d = ImageDraw.Draw(layer)
    d.text((pad + 4, pad + 5), w, font=font, fill=(0, 0, 0, 160))
    d.text((pad, pad), w, font=font, fill=color + (255,))
    return layer


def _fit_font(text: str, weight: str, start: int, max_w: int, max_lines: int) -> ImageFont.FreeTypeFont:
    size = start
    while size > 40:
        f = ImageFont.truetype(font_path(weight), size)
        longest = max(f.getlength(w) for w in text.split())
        lines, cur = 1, ""
        for w in text.split():
            t = (cur + " " + w).strip()
            if f.getlength(t) > max_w and cur:
                lines += 1
                cur = w
            else:
                cur = t
        if longest <= max_w and lines <= max_lines:
            return f
        size -= 6
    return ImageFont.truetype(font_path(weight), size)


# ---------------------------------------------------------------------------
# Renderer
# ---------------------------------------------------------------------------

class TechRenderer:
    def __init__(self, tl: Timeline):
        self.tl = tl
        self.style = tl.style if tl.style in STYLES else "neon"
        st = self.style
        self.rng = np.random.default_rng(tl.seed)
        pal_opts = PALETTES.get(st)
        self.pal = pal_opts[tl.seed % len(pal_opts)] if pal_opts else None
        if self.pal:   # scene colours come from the style's palette
            for seg in tl.segments:
                seg.accent = self.pal[seg.index % len(self.pal)]
        self.text_color = CREAM if st == "sinema" else (255, 255, 255)
        weight = "Bold" if st == "sinema" else "Black"
        self.scan = _scanlines() if st == "neon" else None
        self.bgs: dict[int, np.ndarray] = {}
        self.img_bgs: dict[int, Image.Image] = {}
        self.sprites: dict[int, list[WordSprite]] = {}
        self.stat_font = ImageFont.truetype(font_path("Black"), 250)
        self.cmp_font = ImageFont.truetype(font_path("Black"), 76)
        self.label_font = ImageFont.truetype(font_path("Bold"), 44)
        has_center = {s.index for s in tl.segments if s.stat or s.compare}
        for seg in tl.segments:
            self.bgs[seg.index] = self._background(seg.accent)
            if seg.image and Path(seg.image).exists():
                self.img_bgs[seg.index] = _image_bg(Path(seg.image), seg.accent)
            text = upper_tr(seg.onscreen) if st != "sinema" else seg.onscreen
            f = _fit_font(text, weight, 140 if st != "sinema" else 120, 880, 2)
            cy = 1080 if seg.index in has_center else 1050
            self.sprites[seg.index] = _layout_words(text, f, 880, cy, self.text_color,
                                                    seg.accent, style=st)
        hook = upper_tr(tl.hook) if st != "sinema" else tl.hook
        hook_font = _fit_font(hook, weight, 190 if st != "sinema" else 150, 920, 4)
        self.hook_sprites = _layout_words(hook, hook_font, 920, 800, self.text_color,
                                          tl.segments[0].accent, stagger=0.06, style=st)
        cta = upper_tr(tl.cta) if st != "sinema" else tl.cta
        cta_font = _fit_font(cta, weight, 110, 880, 4)
        self.cta_color = self.pal[0] if self.pal else (255, 46, 196)
        cta_accent = self.cta_color
        self.cta_sprites = _layout_words(cta, cta_font, 880, 860, self.text_color,
                                         cta_accent, style=st)
        self.mono = ImageFont.truetype(mono_path(), 30)
        self.brand_font = ImageFont.truetype(font_path("Black"), 40)
        self.small = ImageFont.truetype(font_path("Bold"), 46)
        self.big_num = ImageFont.truetype(font_path("Black"), 520)
        n = 70
        self.parts = np.column_stack([self.rng.uniform(0, W, n), self.rng.uniform(0, H, n),
                                      self.rng.uniform(0.5, 2.2, n), self.rng.uniform(2, 6, n)])
        if st == "sinema":   # a few film-grain frames, reused in turn
            self.grain = [self.rng.normal(0, 5, (H // 2, W // 2, 1)).astype(np.float32) for _ in range(4)]
        if st == "uzay":     # star field flying towards the camera
            n = 420
            self.stars = np.column_stack([self.rng.uniform(-1, 1, n), self.rng.uniform(-1, 1, n),
                                          self.rng.uniform(0.05, 1, n)])
        if st == "terminal":
            words = ("init", "load", "model", "tensor", "cache", "sync", "node", "kernel", "byte", "core",
                     "chip", "ram", "gpu", "npu", "ok", "0x", "ping", "fetch", "build", "run")
            self.code = [" ".join(f"{self.rng.choice(words)}{'()' if self.rng.random() < .3 else ''}"
                                  for _ in range(int(self.rng.integers(2, 6)))) for _ in range(60)]
            self.term_font = ImageFont.truetype(mono_path(), 34)

    # -- static backgrounds -----------------------------------------------
    def _background(self, accent) -> np.ndarray:
        st = self.style
        y = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
        if st == "aurora":
            img = np.array([8, 12, 30], dtype=np.float32) * (1 - y) + np.array([2, 3, 10], dtype=np.float32) * y
            return np.broadcast_to(img, (H, W, 3)).copy()
        if st == "uzay":
            img = np.array([3, 4, 14], dtype=np.float32) * np.ones((H, W, 3), dtype=np.float32)
            # planet rising from the bottom with a glowing rim
            xx = np.linspace(-1, 1, W, dtype=np.float32)[None, :]
            yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]
            cx, cy, r = 0.0, 1.17, 1.3
            dist = np.sqrt((xx - cx) ** 2 + ((yy - cy) * (H / (W / 2))) ** 2)   # square pixels
            inside = dist < r
            rim = np.exp(-((dist - r) ** 2) / 0.0012)
            halo = np.clip(1 - (dist - r) / 0.5, 0, 1) ** 3 * (dist > r)
            col = np.array(accent, dtype=np.float32)
            img += (rim * 1.0 + halo * 0.35)[..., None] * col
            img[inside] = img[inside] * 0.2 + np.array([10, 12, 24], dtype=np.float32)
            return np.clip(img, 0, 255)
        if st == "terminal":
            img = np.array([4, 12, 8], dtype=np.float32) * (1 - y) + np.array([1, 4, 2], dtype=np.float32) * y
            return np.broadcast_to(img, (H, W, 3)).copy()
        if st == "sinema":
            img = np.array([22, 17, 14], dtype=np.float32) * (1 - y) + np.array([6, 5, 5], dtype=np.float32) * y
            return np.broadcast_to(img, (H, W, 3)).copy()
        return _background(accent)

    def segment_at(self, t: float) -> Segment:
        for seg in self.tl.segments:
            if seg.start <= t < seg.end:
                return seg
        return self.tl.segments[-1]

    # -- neon helpers -----------------------------------------------------
    def _grid(self, d: ImageDraw.ImageDraw, t: float, accent) -> None:
        horizon = 1290
        vx = W // 2
        col = accent + (70,)
        for i in range(-12, 13):
            x_far = vx + i * 30
            x_near = vx + i * 260
            d.line([(x_far, horizon), (x_near, H)], fill=col, width=2)
        speed = 0.55
        for k in range(14):
            z = ((k + (t * speed) % 1.0) / 14.0)
            y = horizon + (H - horizon) * (z ** 2.2)
            a = int(40 + 120 * z)
            d.line([(0, y), (W, y)], fill=accent + (a,), width=2)

    def _rings(self, d: ImageDraw.ImageDraw, t: float, accent, cy: int = 560, k: float = 0.8) -> None:
        cx = W // 2
        for i, (r, span, speed, width) in enumerate([(300, 250, 18, 6), (250, 120, -32, 4), (205, 300, 50, 3),
                                                     (340, 40, -12, 10)]):
            r = r * k
            a0 = (t * speed + i * 47) % 360
            alpha = 210 if i != 3 else 255
            d.arc([cx - r, cy - r, cx + r, cy + r], a0, a0 + span, fill=accent + (alpha,), width=width)
        for i in range(48):
            ang = math.radians(i * 7.5 + t * 6)
            r1, r2 = 362 * k, (372 if i % 4 else 384) * k
            d.line([(cx + r1 * math.cos(ang), cy + r1 * math.sin(ang)),
                    (cx + r2 * math.cos(ang), cy + r2 * math.sin(ang))], fill=accent + (120,), width=2)
        pr = (70 + 10 * math.sin(t * 4)) * k
        d.ellipse([cx - pr, cy - pr, cx + pr, cy + pr], outline=accent + (255,), width=5)
        d.ellipse([cx - 18, cy - 18, cx + 18, cy + 18], fill=accent + (255,))

    def _hud(self, d: ImageDraw.ImageDraw, t: float, seg: Segment, accent) -> None:
        m, L = 56, 70
        c = accent + (220,)
        for (x, y, sx, sy) in [(m, 150, 1, 1), (W - m, 150, -1, 1), (m, H - 420, 1, -1), (W - m, H - 420, -1, -1)]:
            d.line([(x, y), (x + sx * L, y)], fill=c, width=5)
            d.line([(x, y), (x, y + sy * L)], fill=c, width=5)
        d.text((m + 6, 80), self.tl.brand, font=self.brand_font, fill=(255, 255, 255, 235))
        d.text((W - m - 260, 92), f"{seg.index + 1:02d}/{len(self.tl.segments):02d}  ●REC",
               font=self.mono, fill=accent + (220,))
        prog = t / self.tl.duration
        d.rectangle([m, 136, W - m, 140], fill=(255, 255, 255, 40))
        d.rectangle([m, 136, m + (W - 2 * m) * prog, 140], fill=accent + (255,))
        code = f"T+{t:05.2f}  SYS.OK  {int(t * 977) % 10000:04d}"
        d.text((m + 6, H - 400), code, font=self.mono, fill=(255, 255, 255, 110))

    def _particles(self, d: ImageDraw.ImageDraw, t: float, accent) -> None:
        for x, y, sp, r in self.parts:
            yy = (y - t * sp * 60) % H
            d.ellipse([x - r / 2, yy - r / 2, x + r / 2, yy + r / 2], fill=accent + (150,))

    # -- other styles -----------------------------------------------------
    def _top_bar(self, d: ImageDraw.ImageDraw, t: float, seg: Segment, color, accent) -> None:
        m = 60
        top = 170 if self.style == "sinema" else 84   # below the cinema letterbox
        d.text((m, top), self.tl.brand, font=self.brand_font, fill=color + (235,))
        label = f"{seg.index + 1}/{len(self.tl.segments)}"
        d.text((W - m - self.brand_font.getlength(label), top), label, font=self.brand_font, fill=accent + (235,))
        prog = t / self.tl.duration
        y = top + 62
        d.rounded_rectangle([m, y, W - m, y + 8], 4, fill=color + (45,))
        d.rounded_rectangle([m, y, m + max((W - 2 * m) * prog, 8), y + 8], 4, fill=accent + (255,))

    def _aurora(self, base: np.ndarray, t: float) -> np.ndarray:
        """Flowing aurora bands, drawn at quarter size for speed."""
        h, w = H // 4, W // 4
        x = np.linspace(0, 1, w, dtype=np.float32)[None, :]
        y = np.linspace(0, 1, h, dtype=np.float32)[:, None]
        a, b = (np.array(c, dtype=np.float32) for c in self.pal[:2])
        out = np.zeros((h, w, 3), dtype=np.float32)
        for i, (col, ph, yc) in enumerate(((a, 0.0, 0.28), (b, 2.1, 0.42), (a * 0.5 + b * 0.5, 4.2, 0.18))):
            curve = yc + 0.06 * np.sin(x * 6.0 + t * 0.6 + ph) + 0.03 * np.sin(x * 13 - t * 0.9 + ph)
            band = np.exp(-((y - curve) ** 2) / (0.004 + 0.002 * math.sin(t * 0.5 + i)))
            band *= 0.55 + 0.45 * np.sin(x * 9 + t * 1.1 + ph * 2) ** 2
            out += band[..., None] * col * 0.75
        big = np.repeat(np.repeat(out, 4, axis=0), 4, axis=1)
        return base + big

    def _glass(self, d: ImageDraw.ImageDraw, cy: int, hh: int) -> None:
        d.rounded_rectangle([64, cy - hh, W - 64, cy + hh], 44, fill=(255, 255, 255, 26),
                            outline=(255, 255, 255, 80), width=2)

    def _stars(self, d: ImageDraw.ImageDraw, t: float, warp: float) -> None:
        cx, cy = W / 2, H * 0.42
        for sx, sy, z0 in self.stars:
            z = (z0 - t * 0.12) % 1 + 0.02
            px, py = cx + sx / z * 260, cy + sy / z * 260
            if not (-50 < px < W + 50 and -50 < py < H + 50):
                continue
            b = int(min(255, 110 + 180 * (1 - z)))
            size = max(2, 6 * (1 - z))
            tail = 1 + warp * 6
            z2 = z + 0.01 * tail
            qx, qy = cx + sx / z2 * 260, cy + sy / z2 * 260
            d.line([(qx, qy), (px, py)], fill=(220, 230, 255, b), width=int(size))

    def _terminal_decor(self, d: ImageDraw.ImageDraw, t: float, accent) -> None:
        lh = 46
        off = (t * 40) % lh
        for i in range(H // lh + 2):
            line = self.code[(i + int(t * 40 // lh)) % len(self.code)]
            y = i * lh - off
            d.text((40, y), line, font=self.term_font, fill=accent + (16,))
            d.text((W - 40 - self.term_font.getlength(line[::-1]), y), line[::-1], font=self.term_font,
                   fill=accent + (10,))
        # window bar
        d.rounded_rectangle([40, 200, W - 40, 262], 14, fill=(10, 24, 16, 235), outline=accent + (140,), width=2)
        for i, c in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
            d.ellipse([66 + i * 40, 218, 92 + i * 40, 244], fill=c + (255,))
        d.text((210, 212), "teknolojai@lab:~$ ./video.sh", font=self.term_font, fill=accent + (230,))
        if int(t * 2) % 2 == 0:
            d.rectangle([W - 110, 214, W - 86, 250], fill=accent + (230,))

    def _cinema_decor(self, d: ImageDraw.ImageDraw, t: float, seg: Segment, local: float, accent) -> None:
        lab = f"BÖLÜM {seg.index + 1}"
        p = ease_out(local / 0.6)
        lw = self.label_font.getlength(lab)
        y = 640
        d.text((W / 2 - lw / 2, y), lab, font=self.label_font, fill=accent + (int(230 * p),))
        ln = 220 * p
        d.line([(W / 2 - ln, y + 70), (W / 2 + ln, y + 70)], fill=accent + (200,), width=3)

    # -- scene centrepieces -----------------------------------------------
    def _stat(self, frame: Image.Image, seg: Segment, local: float, cy: int) -> None:
        txt = upper_tr(seg.stat)
        p = ease_out(local / 0.9)
        m = re.match(r"^([^\d]*)(\d+(?:[.,]\d+)?)(.*)$", txt)
        if m and p < 1:
            num = m.group(2)
            dec = len(re.split(r"[.,]", num)[1]) if re.search(r"[.,]", num) else 0
            val = float(num.replace(",", ".")) * p
            shown = f"{val:.{dec}f}".replace(".", "," if "," in num else ".")
            txt = m.group(1) + shown + m.group(3)
        f = self.stat_font
        size = 250
        while f.getlength(upper_tr(seg.stat)) > 900 and size > 90:
            size -= 20
            f = ImageFont.truetype(font_path("Black"), size)
        st = self.style
        color = CREAM if st == "sinema" else (255, 255, 255)
        lw = f.getlength(txt)
        asc, desc = f.getmetrics()
        layer = Image.new("RGBA", (W, asc + desc + 80), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        if st in ("neon", "uzay", "terminal", "aurora"):
            g = Image.new("RGBA", layer.size, (0, 0, 0, 0))
            ImageDraw.Draw(g).text(((W - lw) / 2, 40), txt, font=f, fill=seg.accent + (255,))
            layer.alpha_composite(g.filter(ImageFilter.GaussianBlur(18)))
        d.text(((W - lw) / 2, 40), txt, font=f, fill=color + (255,))
        sc = 0.85 + 0.15 * ease_out(local / 0.4)
        if sc < 1:
            layer = layer.resize((int(layer.width * sc), int(layer.height * sc)), Image.BILINEAR)
        frame.alpha_composite(layer, ((W - layer.width) // 2, int(cy - layer.height / 2)))

    def _compare(self, frame: Image.Image, seg: Segment, local: float, cy: int) -> None:
        a, b = (upper_tr(x) for x in seg.compare)
        st = self.style
        d = ImageDraw.Draw(frame)
        p = ease_out(local / 0.5)
        bw, bh = 420, 300
        cols = (seg.accent, self.pal[(seg.index + 1) % len(self.pal)] if self.pal and len(self.pal) > 1
                else (255, 46, 196) if st == "neon" else (255, 255, 255))
        for i, (txt, col) in enumerate(((a, cols[0]), (b, cols[1]))):
            x0 = 60 if i == 0 else W - 60 - bw
            off = (1 - p) * (-500 if i == 0 else 500)
            box = [x0 + off, cy - bh / 2, x0 + off + bw, cy + bh / 2]
            d.rounded_rectangle(box, 30, fill=(0, 0, 0, 120), outline=col + (255,), width=6)
            tc = (255, 255, 255) if st != "sinema" else CREAM
            f = self.cmp_font
            size = 76
            while f.getlength(txt) > bw - 50 and size > 36:
                size -= 6
                f = ImageFont.truetype(font_path("Black"), size)
            tw = f.getlength(txt)
            d.text((box[0] + (bw - tw) / 2, cy - size * 0.62), txt, font=f, fill=tc + (255,))
        r = 74 * p
        vs_fill, vs_txt = (255, 255, 255), (10, 10, 20)
        d.ellipse([W / 2 - r, cy - r, W / 2 + r, cy + r], fill=vs_fill + (255,))
        if p > 0.6:
            vw = self.small.getlength("VS")
            d.text((W / 2 - vw / 2, cy - 30), "VS", font=self.small, fill=vs_txt + (255,))

    def _paste_words(self, frame: Image.Image, sprites: list[WordSprite], local_t: float, exit_t: float | None) -> None:
        for sp in sprites:
            p = ease_out((local_t - sp.delay) / 0.28)
            if p <= 0:
                continue
            alpha = p
            dy = int((1 - p) * 60)
            if exit_t is not None and exit_t < 0.25:
                alpha *= max(exit_t / 0.25, 0)
            img = sp.img
            if alpha < 1:
                img = img.copy()
                img.putalpha(img.getchannel("A").point(lambda v, a=alpha: int(v * a)))
            frame.alpha_composite(img, (sp.x, sp.y + dy))

    # -- frame -------------------------------------------------------------
    def frame(self, fi: int) -> np.ndarray:
        t = fi / FPS
        tl = self.tl
        st = self.style
        seg = self.segment_at(t)
        accent = seg.accent
        local = t - seg.start
        in_cta = t >= tl.cta_start
        in_hook = t < tl.hook_end

        if seg.index in self.img_bgs:
            bgi = self.img_bgs[seg.index]
            p = min(local / max(seg.end - seg.start, 0.1), 1)
            s = 1.15 - 0.1 * p  # slow Ken Burns push-in
            cw, ch = W * s, H * s
            ox, oy = (bgi.width - cw) / 2, (bgi.height - ch) / 2
            base = np.asarray(bgi.resize((W, H), Image.BILINEAR, box=(ox, oy, ox + cw, oy + ch)),
                              dtype=np.float32)
        else:
            base = self.bgs[seg.index]
            if st == "aurora":
                base = self._aurora(base, t)
            if st == "sinema":   # warm light leak drifting across the frame
                base = base.copy()
                lx = int((0.5 + 0.45 * math.sin(t * 0.35)) * W)
                ly = int((0.35 + 0.1 * math.cos(t * 0.27)) * H)
                x0, y0 = max(lx - 700, 0), max(ly - 700, 0)
                x1, y1 = min(lx + 700, W), min(ly + 700, H)
                yy, xx = np.ogrid[y0:y1, x0:x1]
                g = np.clip(1 - np.sqrt((xx - lx) ** 2 + (yy - ly) ** 2) / 700, 0, 1) ** 2
                base[y0:y1, x0:x1] += g[..., None] * np.array(accent, dtype=np.float32) * 0.35
        frame = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).convert("RGBA")
        overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(overlay)
        center = (seg.stat or seg.compare) and not in_hook and not in_cta
        cy, k = (800, 1.25) if in_hook else (560, 0.8)
        if st == "neon":
            self._grid(d, t, accent)
            self._particles(d, t, accent)
            if not in_cta and not center:
                self._rings(d, t, accent, cy=cy, k=k)
            self._hud(d, t, seg, accent)
        elif st == "aurora":
            if not in_cta:
                if in_hook:
                    self._glass(d, 800, 400)
                elif center:
                    self._glass(d, 1080, 180)
                else:
                    self._glass(d, 1050, 230)
            self._top_bar(d, t, seg, (255, 255, 255), accent)
        elif st == "uzay":
            warp = max([0.0] + [1 - abs(t - b) / 0.35 for b in tl.beats if abs(t - b) < 0.35] +
                       [1 - t / 0.6 if t < 0.6 else 0.0])
            self._stars(d, t, warp)
            self._top_bar(d, t, seg, (255, 255, 255), accent)
        elif st == "terminal":
            self._terminal_decor(d, t, accent)
            m = 60
            prog = t / tl.duration
            d.rectangle([m, 290, W - m, 296], fill=accent + (50,))
            d.rectangle([m, 290, m + (W - 2 * m) * prog, 296], fill=accent + (255,))
        elif st == "sinema":
            if not in_hook and not in_cta and not center:
                self._cinema_decor(d, t, seg, local, accent)
            self._top_bar(d, t, seg, CREAM, accent)
        frame.alpha_composite(overlay)

        if in_hook:
            self._paste_words(frame, self.hook_sprites, t, tl.hook_end - t)
        elif in_cta:
            ct = t - tl.cta_start
            self._paste_words(frame, self.cta_sprites, ct, None)
            dd = ImageDraw.Draw(frame)
            bounce = 18 * abs(math.sin(ct * 5))
            cx, cyy = W // 2, 1180 + bounce
            btn = self.cta_color
            dd.polygon([(cx - 60, cyy), (cx + 60, cyy), (cx, cyy + 70)], fill=btn + (255,))
            label = "TAKİP ET VE YORUMLARA YAZ"
            lw = self.small.getlength(label)
            dd.rounded_rectangle([W / 2 - lw / 2 - 36, 1290, W / 2 + lw / 2 + 36, 1380], 24, fill=btn + (255,))
            dark_btn = sum(btn) < 380
            dd.text((W / 2 - lw / 2, 1305), label, font=self.small,
                    fill=(255, 255, 255, 255) if dark_btn else (10, 10, 20, 255))
        else:
            if seg.stat:
                self._stat(frame, seg, local, 560)
            elif seg.compare:
                self._compare(frame, seg, local, 560)
            self._paste_words(frame, self.sprites[seg.index], local, seg.end - t)

        arr = np.asarray(frame.convert("RGB"), dtype=np.float32)
        if self.scan is None and st == "terminal":
            self.scan = _scanlines()
        if self.scan is not None:
            arr = arr * self.scan
        if st == "sinema":
            gr = self.grain[fi % len(self.grain)]
            arr = arr + np.repeat(np.repeat(gr, 2, axis=0), 2, axis=1)
            arr[:140] = 0
            arr[H - 140:] = 0

        arr = self._camera(arr, t, seg)

        # Transitions: each style has its own cut.
        flash = 0.0
        if t < 0.25:
            flash = 1 - t / 0.25
        for b in tl.beats:
            dt = t - b
            if st == "sinema" and -0.25 <= dt < 0.25:          # dip to black
                arr = arr * (abs(dt) / 0.25)
            elif 0 <= dt < 0.2:
                if st == "neon":
                    flash = max(flash, 0.55 * (1 - dt / 0.2))
                    arr = self._glitch(arr, dt)
                elif st == "terminal":
                    arr = self._glitch(arr, dt)
                else:                                             # aurora / uzay: soft bloom
                    flash = max(flash, 0.4 * (1 - dt / 0.2))
        if flash > 0:
            arr = arr * (1 - flash) + 255 * flash
        return np.clip(arr, 0, 255).astype(np.uint8)

    def _camera(self, arr: np.ndarray, t: float, seg: Segment) -> np.ndarray:
        """High-tempo camera: slow push-in per scene, punch on every caption, shake on cuts."""
        p = min((t - seg.start) / max(seg.end - seg.start, 0.1), 1.0)
        z = 1.0 + 0.05 * p
        for b in self.tl.pops:
            dt = t - b
            if 0 <= dt < 0.18:
                z += 0.035 * (1 - dt / 0.18)
                break
        dx = dy = 0.0
        for b in self.tl.beats + [0.0]:
            dt = t - b
            if 0 <= dt < 0.22:
                k = 1 - dt / 0.22
                dx = 18 * k * math.sin(t * 90)
                dy = 14 * k * math.cos(t * 77)
                break
        if z <= 1.001 and dx == 0 and dy == 0:
            return arr
        if dx or dy:
            z = max(z, 1.05)   # zoom in enough that the shake never shows an edge
        img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
        cw, ch = W / z, H / z
        x0 = min(max((W - cw) / 2 + dx, 0), W - cw)
        y0 = min(max((H - ch) / 2 + dy, 0), H - ch)
        img = img.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch))
        return np.asarray(img, dtype=np.float32)

    def _glitch(self, arr: np.ndarray, dt: float) -> np.ndarray:
        shift = int(24 * (1 - dt / 0.2))
        out = arr.copy()
        out[..., 0] = np.roll(arr[..., 0], shift, axis=1)
        out[..., 2] = np.roll(arr[..., 2], -shift, axis=1)
        for _ in range(6):
            y = int(self.rng.uniform(0, H - 80))
            h = int(self.rng.uniform(10, 80))
            out[y:y + h] = np.roll(out[y:y + h], int(self.rng.uniform(-60, 60)), axis=1)
        return out

    def render(self, out_path: Path, audio_path: Path, ass_path: Path | None) -> None:
        total = int(math.ceil(self.tl.duration * FPS))
        vf = []
        if ass_path:
            fonts_dir = str(Path(font_path("Black")).parent)
            vf.append(f"ass={_ff_escape(str(ass_path))}:fontsdir={_ff_escape(fonts_dir)}")
        vf.append("format=yuv420p")
        cmd = ["ffmpeg", "-y", "-v", "error",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
               "-i", str(audio_path),
               "-vf", ",".join(vf),
               "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-profile:v", "high",
               "-maxrate", "8M", "-bufsize", "16M",   # film grain must not blow the file up
               "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
               "-movflags", "+faststart", "-shortest", str(out_path)]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        assert proc.stdin
        try:
            for fi in range(total):
                proc.stdin.write(self.frame(fi).tobytes())
        finally:
            proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("ffmpeg render failed")

    def cover(self, path: Path, title: str) -> None:
        """Thumbnail/cover: the hook frame at full intensity, plus title."""
        fi = int(1.2 * FPS)
        img = Image.fromarray(self.frame(fi))
        img.save(path, quality=92)


def _ff_escape(p: str) -> str:
    return p.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def has_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None
