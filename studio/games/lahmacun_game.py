"""'Tam anında durdur' oyunu, seviye 5: fırlatılan lahmacun sağa sola uçar, izleyici lahmacunun
köpeğin ağzına tam girdiği kareyi yakalamaya çalışır. Komik ödül yalnızca o tek karede görünür."""
import math, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from pause_game import W, H, HIT, N0, CX, title, center, YEL, GRN, WHITE, f_sub
from common_reward import chip, footer, render

LEVEL, A = 5, 330
MOUTH_Y = 930                        # centre of the dog's open mouth = where the lahmacun must land
FUR, FUR_D = (200, 140, 80), (150, 95, 50)
rng = np.random.default_rng(9)
yy = np.linspace(0, 1, H)[:, None, None]
BG = (np.array([120, 200, 255]) * (1 - yy) + np.array([210, 240, 255]) * yy) * np.ones((H, W, 3))
BG[1250:] = np.array([90, 180, 80])
BG += rng.normal(0, 3, BG.shape)
CLOUDS = [(150, 560, 1.0), (880, 650, 0.8), (520, 470, 0.6)]
confetti = [(rng.uniform(0, W), rng.uniform(420, 1440), rng.uniform(12, 24),
             [YEL, GRN, (255, 120, 60), (255, 90, 200), WHITE][i % 5]) for i in range(120)]
TOPPING = [(rng.uniform(0, 2 * math.pi), rng.uniform(0.15, 0.85)) for _ in range(26)]

def lahmacun(d, x, y, spin):
    rx, ry = 200, 66
    d.ellipse([x - rx, y - ry + 5, x + rx, y + ry + 5], fill=(185, 125, 70))           # thin edge
    d.ellipse([x - rx, y - ry, x + rx, y + ry], fill=(230, 180, 115), outline=(185, 125, 70), width=4)
    d.ellipse([x - rx + 12, y - ry + 6, x + rx - 12, y + ry - 6], fill=(214, 92, 52))   # thin minced-meat layer
    for k, (a, r) in enumerate(TOPPING):
        px = x + math.cos(a + spin) * r * (rx - 30)
        py = y + math.sin(a + spin) * r * (ry - 14)
        if k % 2 == 0:   # parsley
            d.ellipse([px - 11, py - 5, px + 11, py + 5], fill=(70, 170, 60))
        else:
            d.ellipse([px - 6, py - 4, px + 6, py + 4], fill=(150, 40, 25))
    lx, ly = x + math.cos(spin) * 70, y - 6 + math.sin(spin) * 18   # lemon slice
    d.ellipse([lx - 34, ly - 16, lx + 34, ly + 16], fill=(255, 230, 80), outline=(230, 190, 40), width=4)
    d.line([(lx - 26, ly), (lx + 26, ly)], fill=(255, 250, 200), width=3)

def dog(d, ok):
    # body + front paws
    d.rounded_rectangle([CX - 260, 1180, CX + 260, 1700], 200, fill=FUR)
    d.ellipse([CX - 150, 1200, CX + 150, 1500], fill=(240, 215, 180))
    for s in (-1, 1):
        d.rounded_rectangle([CX + s * 150 - 60, 1500, CX + s * 150 + 60, 1700], 50, fill=FUR, outline=FUR_D, width=5)
    # head
    d.ellipse([CX - 230, 760, CX + 230, 1230], fill=FUR, outline=FUR_D, width=6)
    for s in (-1, 1):   # floppy ears
        d.ellipse([CX + s * 230 - 80, 780, CX + s * 230 + 80, 1080], fill=FUR_D)
    # eyes looking up
    for s in (-1, 1):
        ex = CX + s * 95
        d.ellipse([ex - 40, 830, ex + 40, 910], fill=WHITE, outline=(40, 30, 20), width=4)
        d.ellipse([ex - 18, 836 if not ok else 850, ex + 18, 872 if not ok else 886], fill=(25, 20, 15))
    # muzzle + open mouth
    d.ellipse([CX - 150, 900, CX + 150, 1160], fill=(240, 215, 180))
    d.ellipse([CX - 40, 905, CX + 40, 955], fill=(30, 20, 20))              # nose
    if not ok:
        d.ellipse([CX - 110, 980, CX + 110, 1120], fill=(110, 30, 40), outline=(60, 15, 20), width=6)
        d.ellipse([CX - 50, 1050, CX + 50, 1110], fill=(240, 110, 130))   # tongue
    else:                                                                    # chomping on it, eyes watering
        d.ellipse([CX - 110, 1010, CX + 110, 1100], fill=(110, 30, 40), outline=(60, 15, 20), width=6)
        for s in (-1, 1):
            d.ellipse([CX + s * 120 - 14, 900, CX + s * 120 + 14, 940], fill=(120, 200, 255))

def frame(n):
    ok = (n - N0) % HIT == 0 and n >= N0
    beat = min(((n - N0) % (HIT // 2)) / 6, 1)
    img = Image.fromarray(np.clip(BG + (1 - beat) * 10, 0, 255).astype(np.uint8)).convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for cx, cy, s in CLOUDS:
        for dx, dy, r in ((-60, 10, 60), (0, -20, 80), (70, 10, 60)):
            d.ellipse([cx + dx * s - r * s, cy + dy * s - r * s, cx + dx * s + r * s, cy + dy * s + r * s], fill=(255, 255, 255, 230))
    if ok:
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse([CX - 560, 600, CX + 560, 1500], fill=(255, 140, 60, 120))
        ov.alpha_composite(g.filter(ImageFilter.GaussianBlur(110)))
        d = ImageDraw.Draw(ov)
        for cx, cy, s, col in confetti:
            d.rectangle([cx, cy, cx + s, cy + s * 0.5], fill=col)
    chip(d, LEVEL)
    dark = (25, 30, 50)
    if ok:
        title(d, 210, [("Köpek bile", WHITE)])
        title(d, 320, [("acısız yemiyor!", (230, 40, 30))])
    else:
        title(d, 210, [("Tam anında ", WHITE), ("DURDUR", YEL)])
        center(d, 330, "Lahmacunu köpeğin ağzına at", f_sub, dark)
    dog(d, ok)
    x = CX + A * math.sin(2 * math.pi * (n - N0) / (2 * HIT))
    if ok:
        lahmacun(d, x, 1040, 0)
        for s in (-1, 1):   # teeth over the lahmacun
            d.polygon([(CX + s * 60 - 18, 990), (CX + s * 60 + 18, 990), (CX + s * 60, 1030)], fill=WHITE)
    else:
        for k in range(0, 220, 26):   # dashed target around the mouth
            a0 = k / 220 * 2 * math.pi
            d.arc([CX - 130, 960, CX + 130, 1140], math.degrees(a0), math.degrees(a0) + 8, fill=YEL, width=6)
        lahmacun(d, x, 690, n * 0.35)
    footer(d, LEVEL)
    img.alpha_composite(ov)
    return np.asarray(img.convert("RGB"))

if __name__ == "__main__":
    render(frame, sys.argv[1], "/tmp/beat5.wav")
