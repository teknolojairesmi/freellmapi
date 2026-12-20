"""'Tam anında durdur' oyunu, seviye 4: asansördeki ahtapot. Ahtapot ekranı soldan sağa hızla geçer,
sonra yine baştan gelir. Tam ortadaki çizgide durdurulursa 8 koluyla 8 düğmeye birden basar:
"Her katta duracağız!" Komik ödül yalnızca o tek karede görünür."""
import math, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from pause_game import W, H, HIT, N0, CX, F, title, center, YEL, GRN, WHITE, f_sub, f_small
from common_reward import chip, stamp, render

LEVEL = 4
FLOOR = 1500                      # where the elevator floor starts
HEAD_Y = 1230                     # centre of the octopus head
PANEL = (CX - 150, 560, CX + 150, 1020)
BTN = [(CX - 70 + 140 * (i % 2), 630 + 105 * (i // 2)) for i in range(8)]   # 8 floor buttons
BODY, BODY_D, SPOT = (235, 90, 150), (140, 30, 80), (255, 160, 200)
f_btn = F("Black", 44)
f_disp = F("Black", 50)

rng = np.random.default_rng(4)
xx = np.linspace(0, 1, W)[None, :, None]
BG = np.ones((H, W, 3)) * (np.array([150, 158, 170]) + 30 * np.sin(xx * 40) * 0.15 + 22 * (1 - abs(xx - 0.5) * 2))
BG[FLOOR:] = np.array([70, 60, 56])
for y in range(FLOOR, H, 70):
    BG[y:y + 4] = np.array([50, 42, 40])
for x in (180, W - 180):                          # wall panel seams
    BG[:FLOOR, x:x + 6] = np.array([110, 116, 128])
BG += rng.normal(0, 3, BG.shape)
confetti = [(rng.uniform(0, W), rng.uniform(560, 1440), rng.uniform(12, 24),
             [YEL, GRN, (120, 160, 255), (255, 90, 200), WHITE][i % 5]) for i in range(120)]

def elevator(d, ok):
    # floor display
    d.rounded_rectangle([CX - 250, 440, CX + 250, 530], 18, fill=(20, 20, 24), outline=(80, 80, 90), width=6)
    center(d, 455, "1 2 3 4 5 6 7 8" if ok else "▲  KAT 0", f_disp, (255, 80, 60) if ok else (255, 150, 40))
    # button panel
    d.rounded_rectangle(PANEL, 26, fill=(205, 210, 218), outline=(90, 95, 105), width=6)
    for i, (bx, by) in enumerate(BTN):
        r = 40
        lit = ok
        if lit:
            d.ellipse([bx - r - 14, by - r - 14, bx + r + 14, by + r + 14], fill=(255, 220, 80, 150))
        d.ellipse([bx - r, by - r, bx + r, by + r], fill=(255, 200, 40) if lit else (235, 238, 242),
                  outline=(70, 70, 80), width=5)
        t = str(i + 1)
        d.text((bx - f_btn.getlength(t) / 2, by - 28), t, font=f_btn, fill=(40, 30, 10) if lit else (60, 60, 70))
    # target line on the floor, right under the panel
    if not ok:
        for y in range(1060, FLOOR + 160, 40):
            d.rectangle([CX - 6, y, CX + 6, y + 22], fill=YEL)

def arm(d, pts):
    m = len(pts) - 1
    for k in range(m):
        w = int(40 - 26 * k / m)
        d.line([pts[k], pts[k + 1]], fill=BODY_D, width=w + 8)
    for k in range(m):
        w = int(40 - 26 * k / m)
        d.line([pts[k], pts[k + 1]], fill=BODY, width=w)
        d.ellipse([pts[k][0] - w / 2, pts[k][1] - w / 2, pts[k][0] + w / 2, pts[k][1] + w / 2], fill=BODY)
    for k in range(2, m, 2):                       # suckers
        sx, sy = pts[k]
        r = 8 - k * 0.35
        d.ellipse([sx - r, sy + 6 - r, sx + r, sy + 6 + r], fill=SPOT, outline=BODY_D, width=2)

def octopus(d, hx, n, ok):
    Y = HEAD_Y + (0 if ok else 10 * math.sin(n * 0.9))
    for i in range(8):
        pts = []
        for k in range(15):
            t = k / 14
            if ok:   # every arm climbs up the side of the panel and presses its own button
                bx, by = BTN[i]
                side, row = (-1 if i % 2 == 0 else 1), i // 2
                sx, sy = hx + side * (150 - row * 30), Y + 40
                ex, ey = bx + side * 34, by + 8
                c1 = (sx + side * (70 + 40 * row), sy - 160)
                c2 = (ex + side * (170 + 25 * (3 - row)), ey + 30)
                pts.append(((1 - t) ** 3 * sx + 3 * (1 - t) ** 2 * t * c1[0] + 3 * (1 - t) * t * t * c2[0] + t ** 3 * ex,
                            (1 - t) ** 3 * sy + 3 * (1 - t) ** 2 * t * c1[1] + 3 * (1 - t) * t * t * c2[1] + t ** 3 * ey))
            else:    # arms stream behind while it zooms right
                pts.append((hx - 80 - 420 * t, Y + 70 + (i - 3.5) * 18 * (1 + t)
                            + 30 * t * math.sin(n * 0.8 + i * 0.8 + t * 5)))
        arm(d, pts)
    d.ellipse([hx - 170, Y - 170, hx + 170, Y + 140], fill=BODY, outline=BODY_D, width=7)
    for sx, sy, r in ((-90, -80, 22), (-30, -120, 16), (40, -100, 20), (-120, 10, 14)):
        d.ellipse([hx + sx - r, Y + sy - r, hx + sx + r, Y + sy + r], fill=SPOT)
    look = -20 if ok else 18                       # in the win frame it looks up at the buttons
    for ex in (hx - 60, hx + 60):
        d.ellipse([ex - 44, Y - 90, ex + 44, Y - 2], fill=WHITE, outline=(30, 30, 40), width=5)
        d.ellipse([ex - 18 + look * 0.6, Y - 64 + (look if ok else 0), ex + 14 + look * 0.6, Y - 32 + (look if ok else 0)], fill=(20, 20, 20))
    if ok:
        d.ellipse([hx - 30, Y + 30, hx + 30, Y + 95], fill=(90, 20, 40))           # "oh!" grin
    else:
        d.arc([hx - 50, Y + 10, hx + 50, Y + 80], 20, 160, fill=BODY_D, width=6)
        for k in range(5):                         # speed lines
            y = Y - 140 + k * 70
            d.line([(hx - 720 - k * 30, y), (hx - 520, y)], fill=(255, 255, 255, 210), width=7)

def frame(n):
    ok = (n - N0) % HIT == 0 and n >= N0
    beat = min(((n - N0) % (HIT // 2)) / 6, 1)
    img = Image.fromarray(np.clip(BG + (1 - beat) * 10, 0, 255).astype(np.uint8)).convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    if ok:
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse([CX - 560, 500, CX + 560, 1400], fill=(255, 240, 180, 130))
        ov.alpha_composite(g.filter(ImageFilter.GaussianBlur(110)))
        d = ImageDraw.Draw(ov)
    elevator(d, ok)
    if ok:
        for cx, cy, s, col in confetti:
            d.rectangle([cx, cy, cx + s, cy + s * 0.5], fill=col)
    chip(d, LEVEL)
    if ok:
        title(d, 210, [("Her katta ", WHITE), ("duracağız!", YEL)])
        center(d, 330, "Yaramaz Ahtapot Asansörü Bozdu!", f_sub, (20, 20, 30))
    else:
        title(d, 210, [("Tam anında ", WHITE), ("DURDUR", YEL)])
        center(d, 330, "Ahtapotu çizgide yakala", f_sub, (20, 20, 30))
    # one-way pass: from off-screen left to off-screen right, then again from the start;
    # exactly at the centre line on every perfect frame
    p = ((n - N0) / HIT + 0.5) % 1.0
    hx = -420 + (W + 840) * p
    octopus(d, hx, n, ok)
    if ok:
        stamp(d, "İŞTE YAKALADIN!")
    for dy, txt, col in ((-230, "Yakaladıysan yorumlara YAKALADIM yaz!", WHITE), (-170, "Seviye 5 İçin, Abone Ol Ve Takip Et!", YEL)):
        x = (W - f_small.getlength(txt)) / 2
        d.text((x + 3, H + dy + 3), txt, font=f_small, fill=(0, 0, 0, 170))
        d.text((x, H + dy), txt, font=f_small, fill=col)
    img.alpha_composite(ov)
    return np.asarray(img.convert("RGB"))

if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--still":      # preview: one normal frame + the winning frame
        Image.fromarray(np.hstack([frame(N0 + 7), frame(N0)])).save(sys.argv[2])
    else:
        render(frame, sys.argv[1], "/tmp/beat4.wav")
