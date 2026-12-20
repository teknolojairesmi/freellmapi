"""'Tam anında durdur' oyunu, seviye 4: yarışçı kaplumbağa sağa sola kayar, izleyici burnun
bitiş çizgisine tam değdiği kareyi yakalamaya çalışır. Komik ödül yalnızca o tek karede görünür."""
import math, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from pause_game import W, H, HIT, N0, CX, title, center, YEL, GRN, WHITE, f_sub, f_small
from common_reward import chip, stamp, footer, render

LEVEL, A = 4, 330
TRACK0, TRACK1 = 760, 1380
GROUND = 1180                     # where the turtle's feet touch the track
rng = np.random.default_rng(3)
yy = np.linspace(0, 1, H)[:, None, None]
BG = np.ones((H, W, 3)) * np.array([120, 200, 255])
BG[:TRACK0] = (np.array([110, 190, 255]) * (1 - yy[:TRACK0] * 1.6) + np.array([200, 235, 255]) * yy[:TRACK0] * 1.6)
BG[TRACK0:TRACK1] = np.array([70, 72, 80])
BG[TRACK1:] = np.array([60, 170, 80])
BG[TRACK0 - 40:TRACK0] = np.array([60, 170, 80])
for x in range(0, W, 140):                       # lane dashes
    BG[1270:1282, x:x + 80] = 235
BG += rng.normal(0, 4, BG.shape)
CROWD = [(rng.uniform(0, W), rng.uniform(560, 700), rng.uniform(22, 34),
          [(255, 90, 90), (255, 210, 60), (90, 140, 255), (240, 240, 240)][i % 4]) for i in range(70)]
confetti = [(rng.uniform(0, W), rng.uniform(420, 1440), rng.uniform(12, 24),
             [YEL, GRN, (120, 160, 255), (255, 90, 200), WHITE][i % 5]) for i in range(120)]

def finish_line(d):
    s = 30
    for row in range((TRACK1 - TRACK0) // s):
        for col in range(2):
            c = WHITE if (row + col) % 2 == 0 else (20, 20, 20)
            d.rectangle([CX - s + col * s, TRACK0 + row * s, CX + col * s, TRACK0 + (row + 1) * s], fill=c)
    for px in (CX - 260, CX + 260):              # banner poles
        d.rectangle([px - 10, 440, px + 10, TRACK0], fill=(210, 210, 220))
    d.rectangle([CX - 270, 440, CX + 270, 520], fill=(220, 30, 50))
    center(d, 452, "BİTİŞ", f_sub, WHITE)

def turtle(d, nose, wobble, ok):
    G = GROUND
    bx = nose - 430                              # turtle faces right; nose = x of its head tip
    for lx in (bx + 70, bx + 250):               # legs
        lift = 0 if ok else 14 * abs(math.sin(wobble + lx))
        d.rounded_rectangle([lx - 34, G - 120 - lift, lx + 34, G - lift], 22, fill=(100, 180, 80), outline=(40, 90, 40), width=5)
    d.polygon([(bx - 10, G - 120), (bx - 60, G - 100), (bx - 10, G - 90)], fill=(100, 180, 80))   # tail
    d.chord([bx - 20, G - 320, bx + 340, G + 160], 180, 360, fill=(40, 120, 60), outline=(20, 60, 30), width=6)  # shell
    for k in range(3):
        d.regular_polygon((bx + 60 + k * 100, G - 170, 42), 6, fill=(70, 160, 90), outline=(20, 70, 35), width=4)
    d.rounded_rectangle([bx - 30, G - 100, bx + 350, G - 70], 12, fill=(245, 225, 160), outline=(120, 100, 60), width=4)
    d.ellipse([bx + 130, G - 300, bx + 210, G - 220], fill=WHITE, outline=(20, 20, 20), width=4)
    d.text((bx + 170 - f_small.getlength("1") / 2, G - 290), "1", font=f_small, fill=(20, 20, 20))
    d.rounded_rectangle([nose - 120, G - 210, nose - 20, G - 140], 30, fill=(110, 190, 80), outline=(40, 90, 40), width=5)  # neck
    d.ellipse([nose - 150, G - 290, nose, G - 150], fill=(110, 190, 80), outline=(40, 90, 40), width=5)           # head
    d.chord([nose - 150, G - 310, nose - 10, G - 190], 180, 360, fill=(220, 30, 50), outline=(120, 10, 20), width=4)  # helmet
    d.ellipse([nose - 64, G - 250, nose - 24, G - 210], fill=WHITE, outline=(30, 30, 30), width=3)
    d.ellipse([nose - 46, G - 240, nose - 28, G - 222], fill=(20, 20, 20))
    if ok:
        d.ellipse([nose - 70, G - 200, nose - 30, G - 165], fill=(90, 20, 30))   # "oh!" mouth
    else:
        d.arc([nose - 90, G - 215, nose - 20, G - 165], 20, 160, fill=(40, 90, 40), width=5)
        for k in range(4):                       # speed lines behind it
            y = G - 280 + k * 55
            d.line([(bx - 200 - k * 20, y), (bx - 50, y)], fill=(230, 230, 240, 200), width=6)

def frame(n):
    ok = (n - N0) % HIT == 0 and n >= N0
    beat = min(((n - N0) % (HIT // 2)) / 6, 1)
    img = Image.fromarray(np.clip(BG + (1 - beat) * 10, 0, 255).astype(np.uint8)).convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for cx, cy, r, col in CROWD:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col + (255,))
    finish_line(d)
    if ok:
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse([CX - 560, 600, CX + 560, 1500], fill=(255, 255, 255, 120))
        ov.alpha_composite(g.filter(ImageFilter.GaussianBlur(110)))
        d = ImageDraw.Draw(ov)
        for cx, cy, s, col in confetti:
            d.rectangle([cx, cy, cx + s, cy + s * 0.5], fill=col)
    chip(d, LEVEL)
    if ok:
        title(d, 210, [("Rekor kırıldı:", WHITE)])
        title(d, 320, [("3 yıl 4 ay!", YEL)])
    else:
        title(d, 210, [("Tam anında ", WHITE), ("DURDUR", YEL)])
        center(d, 330, "Kaplumbağayı çizgide durdur", f_sub, (20, 40, 70))
    nose = CX + A * math.sin(2 * math.pi * (n - N0) / (2 * HIT))
    turtle(d, nose, n * 0.9, ok)
    if ok:
        stamp(d, "HIZ CANAVARI")
    footer(d, LEVEL)
    img.alpha_composite(ov)
    return np.asarray(img.convert("RGB"))

if __name__ == "__main__":
    render(frame, sys.argv[1], "/tmp/beat4.wav")
