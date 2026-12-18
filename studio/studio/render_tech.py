"""Motor B renderer: cyber motion graphics, kinetic type, glitch transitions.

Frames are drawn with Pillow/numpy and piped straight into ffmpeg, which also
burns the Turkish subtitles (ASS) and muxes the mixed audio. Output is
1080x1920, 30 fps, H.264 + AAC, -14 LUFS: what all three platforms expect.
"""
from __future__ import annotations

import math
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
                  line_gap: float = 1.08) -> list[WordSprite]:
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
            glow = Image.new("RGBA", (ww, hh), (0, 0, 0, 0))
            ImageDraw.Draw(glow).text((pad, pad), w, font=font, fill=accent + (255,))
            glow = glow.filter(ImageFilter.GaussianBlur(14))
            layer = Image.new("RGBA", (ww, hh), (0, 0, 0, 0))
            layer.alpha_composite(glow)
            layer.alpha_composite(glow)
            d = ImageDraw.Draw(layer)
            d.text((pad + 4, pad + 5), w, font=font, fill=(0, 0, 0, 160))
            d.text((pad, pad), w, font=font, fill=color + (255,))
            sprites.append(WordSprite(layer, int(x) - pad, y0 + li * lh - pad, k * stagger))
            x += font.getlength(w) + space
            k += 1
    return sprites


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
        self.rng = np.random.default_rng(tl.seed)
        self.scan = _scanlines()
        self.bgs: dict[int, np.ndarray] = {}
        self.img_bgs: dict[int, Image.Image] = {}
        self.sprites: dict[int, list[WordSprite]] = {}
        for seg in tl.segments:
            self.bgs[seg.index] = _background(seg.accent)
            if seg.image and Path(seg.image).exists():
                self.img_bgs[seg.index] = _image_bg(Path(seg.image), seg.accent)
            text = upper_tr(seg.onscreen)
            f = _fit_font(text, "Black", 140, 900, 2)
            self.sprites[seg.index] = _layout_words(text, f, 900, 1050, (255, 255, 255), seg.accent)
        hook = upper_tr(tl.hook)
        hook_font = _fit_font(hook, "Black", 190, 940, 4)
        self.hook_sprites = _layout_words(hook, hook_font, 940, 800, (255, 255, 255),
                                          tl.segments[0].accent, stagger=0.06)
        cta = upper_tr(tl.cta)
        cta_font = _fit_font(cta, "Black", 110, 900, 4)
        self.cta_sprites = _layout_words(cta, cta_font, 900, 860, (255, 255, 255), (255, 46, 196))
        self.mono = ImageFont.truetype(mono_path(), 30)
        self.brand_font = ImageFont.truetype(font_path("Black"), 40)
        self.small = ImageFont.truetype(font_path("Bold"), 46)
        n = 70
        self.parts = np.column_stack([self.rng.uniform(0, W, n), self.rng.uniform(0, H, n),
                                      self.rng.uniform(0.5, 2.2, n), self.rng.uniform(2, 6, n)])

    def segment_at(self, t: float) -> Segment:
        for seg in self.tl.segments:
            if seg.start <= t < seg.end:
                return seg
        return self.tl.segments[-1]

    # -- drawing helpers --------------------------------------------------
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
        # Tick marks
        for i in range(48):
            ang = math.radians(i * 7.5 + t * 6)
            r1, r2 = 362 * k, (372 if i % 4 else 384) * k
            d.line([(cx + r1 * math.cos(ang), cy + r1 * math.sin(ang)),
                    (cx + r2 * math.cos(ang), cy + r2 * math.sin(ang))], fill=accent + (120,), width=2)
        # Pulsing core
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
        seg = self.segment_at(t)
        accent = seg.accent
        local = t - seg.start

        if seg.index in self.img_bgs:
            bgi = self.img_bgs[seg.index]
            p = min(local / max(seg.end - seg.start, 0.1), 1)
            s = 1.15 - 0.1 * p  # slow Ken Burns push-in
            cw, ch = W * s, H * s
            ox, oy = (bgi.width - cw) / 2, (bgi.height - ch) / 2
            base = np.asarray(bgi.resize((W, H), Image.BILINEAR, box=(ox, oy, ox + cw, oy + ch)),
                              dtype=np.float32)
        else:
            base = self.bgs[seg.index].copy()
        frame = Image.fromarray(base.astype(np.uint8)).convert("RGBA")
        overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(overlay)
        self._grid(d, t, accent)
        self._particles(d, t, accent)
        in_cta = t >= tl.cta_start
        in_hook = t < tl.hook_end
        if not in_cta:
            self._rings(d, t, accent, cy=560 if not in_hook else 800, k=0.8 if not in_hook else 1.25)
        self._hud(d, t, seg, accent)
        frame.alpha_composite(overlay)

        if in_hook:
            self._paste_words(frame, self.hook_sprites, t, tl.hook_end - t)
        elif in_cta:
            ct = t - tl.cta_start
            self._paste_words(frame, self.cta_sprites, ct, None)
            dd = ImageDraw.Draw(frame)
            bounce = 18 * abs(math.sin(ct * 5))
            cx, cy = W // 2, 1180 + bounce
            dd.polygon([(cx - 60, cy), (cx + 60, cy), (cx, cy + 70)], fill=(255, 46, 196, 255))
            label = "YORUMLARA YAZ"
            lw = self.small.getlength(label)
            dd.rounded_rectangle([W / 2 - lw / 2 - 36, 1290, W / 2 + lw / 2 + 36, 1380], 24,
                                 fill=(255, 46, 196, 255))
            dd.text((W / 2 - lw / 2, 1305), label, font=self.small, fill=(255, 255, 255, 255))
        else:
            self._paste_words(frame, self.sprites[seg.index], local, seg.end - t)

        arr = np.asarray(frame.convert("RGB"), dtype=np.float32) * self.scan

        # Impact flash at the very start and glitch at scene cuts.
        flash = 0.0
        if t < 0.25:
            flash = 1 - t / 0.25
        for b in tl.beats:
            dt = t - b
            if 0 <= dt < 0.2:
                flash = max(flash, 0.55 * (1 - dt / 0.2))
                arr = self._glitch(arr, dt)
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
