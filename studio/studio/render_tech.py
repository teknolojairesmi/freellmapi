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


# Visual styles: each video of the day gets a different look (see style_for).
STYLES = ("neon", "kagit", "plan", "pop", "sinema")

# Per-style colour sets; the video's seed picks one, so the same style varies too.
PALETTES = {
    "kagit": [[(255, 92, 57), (0, 112, 243), (16, 185, 129), (245, 158, 11), (139, 92, 246)],
              [(230, 57, 70), (29, 53, 87), (69, 123, 157), (241, 143, 1), (42, 157, 143)],
              [(0, 150, 136), (255, 87, 34), (63, 81, 181), (233, 30, 99), (121, 85, 72)]],
    "plan": [[(255, 214, 0)], [(0, 255, 200)], [(255, 120, 90)]],
    "pop": [[(255, 61, 127), (255, 170, 0)], [(0, 198, 255), (0, 90, 255)],
            [(124, 58, 237), (236, 72, 153)], [(16, 185, 129), (37, 99, 235)], [(249, 115, 22), (220, 38, 38)]],
    "sinema": [[(255, 170, 80)], [(120, 200, 255)], [(255, 120, 120)]],
}
INK = (22, 22, 34)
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
    if style == "kagit":
        line_gap = max(line_gap, 1.22)   # room for the colour chips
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
    if style == "kagit":     # white word on a colour chip, like a sticker label
        d = ImageDraw.Draw(layer)
        asc, desc = font.getmetrics()
        d.rounded_rectangle([pad - 16, pad + 6, ww - pad + 16, pad + asc + desc - 2], 18, fill=accent + (255,))
        d.text((pad, pad), w, font=font, fill=(255, 255, 255, 255))
        return layer
    if style == "pop":       # thick black outline, comic-sticker look
        ImageDraw.Draw(layer).text((pad, pad), w, font=font, fill=(255, 255, 255, 255),
                                   stroke_width=11, stroke_fill=(0, 0, 0, 255))
        return layer
    if style in ("plan", "sinema"):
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
        if st == "kagit":   # scene colours come from the paper palette
            for seg in tl.segments:
                seg.accent = self.pal[seg.index % len(self.pal)]
        elif st in ("plan", "sinema"):
            for seg in tl.segments:
                seg.accent = self.pal[0]
        elif st == "pop":
            for seg in tl.segments:
                seg.accent = self.pal[seg.index % 2]
        self.text_color = {"kagit": INK, "sinema": CREAM}.get(st, (255, 255, 255))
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
            self.sprites[seg.index] = _layout_words(text, f, 880, cy, self.text_color if st != "kagit" else (255, 255, 255),
                                                    seg.accent, style=st)
        hook = upper_tr(tl.hook) if st != "sinema" else tl.hook
        hook_font = _fit_font(hook, weight, 190 if st != "sinema" else 150, 920, 4)
        self.hook_sprites = _layout_words(hook, hook_font, 920, 800, self.text_color if st != "kagit" else (255, 255, 255),
                                          tl.segments[0].accent, stagger=0.06, style=st)
        cta = upper_tr(tl.cta) if st != "sinema" else tl.cta
        cta_font = _fit_font(cta, weight, 110, 880, 4)
        self.cta_color = {"kagit": INK, "plan": (255, 214, 0), "pop": (0, 0, 0)}.get(st, (255, 46, 196))
        if st in ("plan", "sinema"):
            self.cta_color = self.pal[0]
        cta_accent = self.cta_color if st != "pop" else self.pal[0]
        self.cta_sprites = _layout_words(cta, cta_font, 880, 860, self.text_color if st != "kagit" else (255, 255, 255),
                                         cta_accent, style=st)
        self.mono = ImageFont.truetype(mono_path(), 30)
        self.brand_font = ImageFont.truetype(font_path("Black"), 40)
        self.small = ImageFont.truetype(font_path("Bold"), 46)
        self.big_num = ImageFont.truetype(font_path("Black"), 520)
        n = 70
        self.parts = np.column_stack([self.rng.uniform(0, W, n), self.rng.uniform(0, H, n),
                                      self.rng.uniform(0.5, 2.2, n), self.rng.uniform(2, 6, n)])
        if st == "sinema":   # a few film-grain frames, reused in turn
            self.grain = [self.rng.normal(0, 9, (H // 2, W // 2, 1)).astype(np.float32) for _ in range(4)]
        if st == "pop":
            self.pop_shapes = [(self.rng.uniform(0, W), self.rng.uniform(0, H), self.rng.uniform(80, 260),
                                self.rng.uniform(0.2, 0.7), self.rng.uniform(0, 6.3)) for _ in range(9)]
        if st == "kagit":
            self.paper_shapes = [(self.rng.uniform(80, W - 80), self.rng.uniform(250, 1500), self.rng.uniform(50, 120),
                                  int(self.rng.integers(0, 3)), self.rng.uniform(-30, 30)) for _ in range(7)]

    # -- static backgrounds -----------------------------------------------
    def _background(self, accent) -> np.ndarray:
        st = self.style
        y = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
        if st == "kagit":
            img = np.ones((H, W, 3), dtype=np.float32) * np.array([246, 241, 230], dtype=np.float32)
            dots = np.zeros((H, W), dtype=np.float32)
            dots[24::48, 24::48] = 1
            img -= dots[..., None] * 60
            return np.clip(img, 0, 255)
        if st == "plan":
            img = np.array([14, 52, 110], dtype=np.float32) * (1 - y) + np.array([6, 26, 64], dtype=np.float32) * y
            img = np.broadcast_to(img, (H, W, 3)).copy()
            img[::60, :, :] += 22
            img[:, ::60, :] += 22
            img[::300, :, :] += 45
            img[:, ::300, :] += 45
            return np.clip(img, 0, 255)
        if st == "pop":
            a, b = (np.array(c, dtype=np.float32) for c in self.pal)
            x = np.linspace(0, 1, W, dtype=np.float32)[None, :, None]
            k = np.clip((x * 0.6 + y * 0.9) / 1.5, 0, 1)
            return a * (1 - k) + b * k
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

    def _paper_decor(self, d: ImageDraw.ImageDraw, t: float, seg: Segment, local: float) -> None:
        num = f"{seg.index + 1:02d}"
        d.text((W - 60 - self.big_num.getlength(num), 1280), num, font=self.big_num, fill=INK + (18,))
        for i, (x, y, r, kind, sp) in enumerate(self.paper_shapes):
            col = self.pal[i % len(self.pal)] + (90,)
            a = math.radians(t * sp)
            yy = y + 18 * math.sin(t * 0.8 + i)
            if kind == 0:
                d.ellipse([x - r, yy - r, x + r, yy + r], outline=col, width=8)
            else:
                n = 3 if kind == 1 else 4
                pts = [(x + r * math.cos(a + 2 * math.pi * j / n), yy + r * math.sin(a + 2 * math.pi * j / n))
                       for j in range(n)]
                d.polygon(pts, outline=col, width=8)

    def _plan_decor(self, d: ImageDraw.ImageDraw, t: float, accent, cy: int, k: float) -> None:
        cx = W // 2
        white = (255, 255, 255)
        r = 290 * k
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=white + (170,), width=3)
        r2 = 200 * k
        d.ellipse([cx - r2, cy - r2, cx + r2, cy + r2], outline=white + (90,), width=2)
        d.line([(cx - r - 60, cy), (cx + r + 60, cy)], fill=white + (120,), width=2)
        d.line([(cx, cy - r - 60), (cx, cy + r + 60)], fill=white + (120,), width=2)
        for i in range(72):
            ang = math.radians(i * 5 + t * 8)
            r1, r3 = r, r + (26 if i % 6 == 0 else 12)
            d.line([(cx + r1 * math.cos(ang), cy + r1 * math.sin(ang)),
                    (cx + r3 * math.cos(ang), cy + r3 * math.sin(ang))], fill=white + (150,), width=2)
        a0 = (t * 40) % 360
        d.arc([cx - r, cy - r, cx + r, cy + r], a0, a0 + 70, fill=accent + (255,), width=8)
        # dimension line at the top with arrows
        y = 210
        d.line([(80, y), (W - 80, y)], fill=white + (150,), width=2)
        for x, s in ((80, 1), (W - 80, -1)):
            d.polygon([(x, y), (x + 22 * s, y - 10), (x + 22 * s, y + 10)], fill=white + (150,))
        lab = f"Ø {int(1080 + 40 * math.sin(t))} mm"
        lw = self.mono.getlength(lab)
        d.rectangle([W / 2 - lw / 2 - 14, y - 22, W / 2 + lw / 2 + 14, y + 22], fill=(10, 40, 90, 255))
        d.text((W / 2 - lw / 2, y - 16), lab, font=self.mono, fill=white + (220,))
        d.text((70, H - 400), f"ÇİZİM NO. {self.tl.seed:03d}   ÖLÇEK 1:1", font=self.mono, fill=white + (130,))

    def _pop_decor(self, d: ImageDraw.ImageDraw, t: float, cy: int, k: float) -> None:
        for x, y, r, sp, ph in self.pop_shapes:
            yy = (y - t * sp * 70) % (H + 400) - 200
            d.ellipse([x - r, yy - r, x + r, yy + r], fill=(255, 255, 255, 34))
        cx = W // 2
        for i in range(3):
            rr = ((t * 160 + i * 120) % 360) * k
            a = int(170 * (1 - rr / (360 * k)))
            d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=(255, 255, 255, a), width=10)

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
        color = {"kagit": seg.accent, "sinema": CREAM}.get(st, (255, 255, 255))
        lw = f.getlength(txt)
        asc, desc = f.getmetrics()
        layer = Image.new("RGBA", (W, asc + desc + 80), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        if st == "neon":
            g = Image.new("RGBA", layer.size, (0, 0, 0, 0))
            ImageDraw.Draw(g).text(((W - lw) / 2, 40), txt, font=f, fill=seg.accent + (255,))
            layer.alpha_composite(g.filter(ImageFilter.GaussianBlur(18)))
        kw = {"stroke_width": 12, "stroke_fill": (0, 0, 0, 255)} if st == "pop" else {}
        d.text(((W - lw) / 2, 40), txt, font=f, fill=color + (255,), **kw)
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
            if st in ("kagit", "pop"):
                d.rounded_rectangle(box, 36, fill=col + (255,), outline=(0, 0, 0, 255) if st == "pop" else None,
                                    width=8 if st == "pop" else 0)
                tc = (255, 255, 255)
            else:
                d.rounded_rectangle(box, 30, fill=(0, 0, 0, 110), outline=col + (255,), width=6)
                tc = (255, 255, 255) if st != "sinema" else CREAM
            f = self.cmp_font
            size = 76
            while f.getlength(txt) > bw - 50 and size > 36:
                size -= 6
                f = ImageFont.truetype(font_path("Black"), size)
            tw = f.getlength(txt)
            d.text((box[0] + (bw - tw) / 2, cy - size * 0.62), txt, font=f, fill=tc + (255,))
        r = 74 * p
        vs_fill = INK if st == "kagit" else (0, 0, 0) if st == "pop" else (255, 255, 255)
        vs_txt = (255, 255, 255) if st in ("kagit", "pop") else (10, 10, 20)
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
        elif st == "kagit":
            self._paper_decor(d, t, seg, local)
            self._top_bar(d, t, seg, INK, accent)
        elif st == "plan":
            if not in_cta and not center:
                self._plan_decor(d, t, accent, cy, k)
            self._top_bar(d, t, seg, (255, 255, 255), accent)
        elif st == "pop":
            self._pop_decor(d, t, cy, k if not center else 0.6)
            self._top_bar(d, t, seg, (255, 255, 255), (255, 255, 255))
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
            label = "YORUMLARA YAZ"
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
        if self.scan is not None:
            arr = arr * self.scan
        if st == "sinema":
            gr = self.grain[fi % len(self.grain)]
            arr = arr + np.repeat(np.repeat(gr, 2, axis=0), 2, axis=1)
            arr[:140] = 0
            arr[H - 140:] = 0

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
                elif st == "kagit":                               # colour block wipe
                    x = int(W * (1 - dt / 0.2))
                    arr[:, :x] = arr[:, :x] * 0.0 + np.array(accent, dtype=np.float32)
                elif st == "plan":
                    flash = max(flash, 0.35 * (1 - dt / 0.2))
                elif st == "pop":                                 # zoom punch
                    s = 1 + 0.08 * (1 - dt / 0.2)
                    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
                    cw, ch = W / s, H / s
                    img = img.resize((W, H), Image.BILINEAR,
                                     box=((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2))
                    arr = np.asarray(img, dtype=np.float32)
                    flash = max(flash, 0.3 * (1 - dt / 0.2))
        if flash > 0:
            arr = arr * (1 - flash) + 255 * flash
        return np.clip(arr, 0, 255).astype(np.uint8)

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
