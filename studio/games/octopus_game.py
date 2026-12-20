"""'Tam anında durdur' oyunu, seviye 4: yarışçı ahtapot denizin dibinde sağa sola yüzer, izleyici
kafasının bitiş çizgisine tam değdiği kareyi yakalamaya çalışır. Komik ödül yalnızca o tek karede görünür."""
import math, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from pause_game import W, H, HIT, N0, CX, title, center, YEL, GRN, WHITE, f_sub, f_small
from common_reward import chip, stamp, footer, render

LEVEL, A = 4, 330
SAND = 1380                       # top of the sea floor
SWIM_Y = 1060                     # centre line of the octopus head
rng = np.random.default_rng(4)
yy = np.linspace(0, 1, H)[:, None, None]
BG = np.array([40, 170, 230]) * (1 - yy) + np.array([8, 40, 110]) * yy * np.ones((H, W, 3))
BG = BG * np.ones((H, W, 3))
BG[SAND:] = np.array([235, 205, 140])
BG[SAND:SAND + 14] = np.array([210, 180, 115])
for x in range(0, W, 60):                         # light rays from the surface
    BG[:900, x:x + 6] += np.linspace(28, 0, 900)[:, None, None] * ((x // 60) % 3 == 0)
BG += rng.normal(0, 4, BG.shape)
FISH = [(rng.uniform(0, W), rng.uniform(560, 760), rng.uniform(22, 34), rng.choice([-1, 1]),
         [(255, 140, 40), (255, 220, 60), (255, 90, 140), (120, 230, 255)][i % 4]) for i in range(34)]
WEED = [(rng.uniform(0, W), rng.uniform(140, 260), rng.uniform(0, 6)) for _ in range(14)]
BUBBLES = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(6, 16), rng.uniform(2, 5)) for _ in range(40)]
confetti = [(rng.uniform(0, W), rng.uniform(420, 1440), rng.uniform(12, 24),
             [YEL, GRN, (120, 160, 255), (255, 90, 200), WHITE][i % 5]) for i in range(120)]
BODY, BODY_D, SPOT = (235, 90, 150), (140, 30, 80), (255, 160, 200)

def finish_line(d):
    s = 30
    for row in range((SAND + 60 - 440) // s):     # checkered buoy rope from the surface to the floor
        for col in range(2):
            c = WHITE if (row + col) % 2 == 0 else (20, 20, 20)
            d.rectangle([CX - s + col * s, 520 + row * s, CX + col * s, 520 + (row + 1) * s], fill=c)
    d.rounded_rectangle([CX - 230, 440, CX + 230, 520], 20, fill=(220, 30, 50))
    center(d, 452, "BİTİŞ", f_sub, WHITE)

def scenery(d, n):
    for x, h, ph in WEED:
        pts = [(x + 18 * math.sin(n * 0.12 + ph + k * 0.6), SAND + 20 - k * h / 8) for k in range(9)]
        d.line(pts, fill=(40, 150, 70), width=14, joint="curve")
    for x, y, r, sp in BUBBLES:
        by = (y - n * sp) % H
        d.ellipse([x - r, by - r, x + r, by + r], outline=(220, 245, 255, 170), width=3)
    for x, y, s, dirn, col in FISH:                # the cheering crowd
        fx = (x + dirn * n * 1.5) % W
        d.ellipse([fx - s, y - s * 0.6, fx + s, y + s * 0.6], fill=col)
        tx = fx - dirn * s
        d.polygon([(tx, y), (tx - dirn * s * 0.7, y - s * 0.5), (tx - dirn * s * 0.7, y + s * 0.5)], fill=col)
        d.ellipse([fx + dirn * s * 0.45 - 4, y - 8, fx + dirn * s * 0.45 + 4, y], fill=(20, 20, 20))

def octopus(d, nose, n, ok):
    Y = SWIM_Y + (0 if ok else 14 * math.sin(n * 0.5))
    hx = nose - 170                                # head centre; nose = right edge of head
    # 8 arms: trail behind while swimming, spread out like a star in the winning frame
    for i in range(8):
        pts = []
        for k in range(14):
            t = k / 13
            if ok:
                ang = math.radians(200 + i * 20)   # fan of arms raised in celebration
                r = 120 + 300 * t
                pts.append((hx + r * math.cos(ang) * 1.15, Y + 80 + r * math.sin(ang) * 0.9))
            else:
                base = -110 + i * 30
                pts.append((hx - 60 - 380 * t, Y + 90 + base * 0.45 + 30 * t * (i - 3.5)
                            + 34 * t * math.sin(n * 0.45 + i * 0.8 + t * 5)))
        for k in range(len(pts) - 1):
            w = int(40 - 28 * k / 13)
            d.line([pts[k], pts[k + 1]], fill=BODY_D, width=w + 8)
        for k in range(len(pts) - 1):
            w = int(40 - 28 * k / 13)
            d.line([pts[k], pts[k + 1]], fill=BODY, width=w)
            d.ellipse([pts[k][0] - w / 2, pts[k][1] - w / 2, pts[k][0] + w / 2, pts[k][1] + w / 2], fill=BODY)
        for k in range(2, 12, 2):                  # suckers
            sx, sy = pts[k]
            r = 8 - k * 0.4
            d.ellipse([sx - r, sy + 6 - r, sx + r, sy + 6 + r], fill=SPOT, outline=BODY_D, width=2)
    d.ellipse([hx - 170, Y - 170, hx + 170, Y + 140], fill=BODY, outline=BODY_D, width=7)     # head
    for sx, sy, r in ((-90, -80, 22), (-30, -120, 16), (40, -90, 26), (-110, 10, 14)):
        d.ellipse([hx + sx - r, Y + sy - r, hx + sx + r, Y + sy + r], fill=SPOT)
    d.rounded_rectangle([hx - 175, Y - 60, hx + 175, Y - 20], 14, fill=(30, 30, 40))          # goggle strap
    for ex in (hx + 40, hx + 120):                 # swim goggles
        d.ellipse([ex - 46, Y - 86, ex + 46, Y + 6], fill=(170, 230, 255), outline=(30, 30, 40), width=8)
        d.ellipse([ex - 18, Y - 58, ex + 14, Y - 26], fill=(20, 20, 20))
        d.ellipse([ex - 12, Y - 54, ex - 2, Y - 44], fill=WHITE)
    d.ellipse([hx - 20, Y - 210, hx + 50, Y - 150], fill=WHITE, outline=(20, 20, 20), width=4)  # race number
    d.text((hx + 15 - f_small.getlength("8") / 2, Y - 204), "8", font=f_small, fill=(20, 20, 20))
    if ok:
        d.ellipse([hx + 60, Y + 30, hx + 120, Y + 90], fill=(90, 20, 40))                         # "oh!" mouth
    else:
        d.arc([hx + 40, Y + 10, hx + 140, Y + 80], 20, 160, fill=BODY_D, width=6)
        for k in range(4):                         # speed lines
            y = Y - 120 + k * 70
            d.line([(hx - 640 - k * 20, y), (hx - 470, y)], fill=(230, 240, 255, 200), width=6)

def frame(n):
    ok = (n - N0) % HIT == 0 and n >= N0
    beat = min(((n - N0) % (HIT // 2)) / 6, 1)
    img = Image.fromarray(np.clip(BG + (1 - beat) * 10, 0, 255).astype(np.uint8)).convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    scenery(d, n)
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
        title(d, 210, [("8 kolla ", WHITE), ("1. oldu!", YEL)])
        center(d, 330, "Sekizi de aynı anda çizgide", f_sub, WHITE)
    else:
        title(d, 210, [("Tam anında ", WHITE), ("DURDUR", YEL)])
        center(d, 330, "Ahtapotu çizgide durdur", f_sub, WHITE)
    nose = CX + A * math.sin(2 * math.pi * (n - N0) / (2 * HIT))
    octopus(d, nose, n, ok)
    if ok:
        stamp(d, "SEKİZ KOLLU ROKET")
    footer(d, LEVEL)
    img.alpha_composite(ov)
    return np.asarray(img.convert("RGB"))

if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--still":      # preview: one normal frame + the winning frame
        Image.fromarray(np.hstack([frame(N0 + 7), frame(N0)])).save(sys.argv[2])
    else:
        render(frame, sys.argv[1], "/tmp/beat4.wav")
