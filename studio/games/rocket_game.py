"""'Tam anında durdur' oyunu, seviye 2: roket sağa sola kayar, izleyici burnun istasyona
tam kenetlendiği kareyi yakalamaya çalışır. Ödül (komik) yalnızca o tek karede görünür."""
import math, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from pause_game import (W, H, FPS, HIT, N0, TOTAL, CX, F, center, title, audio,
                        YEL, RED, GRN, WHITE, f_chip, f_sub, f_small)

DOCK_Y = 820                 # bottom of the station's docking port = rocket nose when docked
A = 300
f_huge, f_stamp = F("Black", 112), F("Black", 124)

rng = np.random.default_rng(11)
yy = np.linspace(0, 1, H)[:, None, None]
BG = (np.array([10, 8, 36]) * (1 - yy) + np.array([2, 2, 10]) * yy) * np.ones((H, W, 3))
for _ in range(420):
    sx, sy, b = int(rng.uniform(0, W - 3)), int(rng.uniform(0, H - 3)), rng.uniform(80, 230)
    s = 3 if rng.random() < 0.15 else 2
    BG[sy:sy + s, sx:sx + s] = b
PLANET = Image.new("RGBA", (W, H), (0, 0, 0, 0))
ImageDraw.Draw(PLANET).ellipse([-500, 1580, W + 500, 3400], fill=(40, 90, 200, 255))
ImageDraw.Draw(PLANET).ellipse([-500, 1560, W + 500, 3400], outline=(120, 190, 255, 200), width=12)
PLANET = PLANET.filter(ImageFilter.GaussianBlur(3))

def firework(d, cx, cy, r, col, seed):
    g = np.random.default_rng(seed)
    for k in range(18):
        a = 2 * math.pi * k / 18 + g.uniform(-0.08, 0.08)
        rr = r * g.uniform(0.75, 1.0)
        x1, y1 = cx + math.cos(a) * rr * 0.35, cy + math.sin(a) * rr * 0.35
        x2, y2 = cx + math.cos(a) * rr, cy + math.sin(a) * rr
        d.line([(x1, y1), (x2, y2)], fill=col + (255,), width=7)
        d.ellipse([x2 - 9, y2 - 9, x2 + 9, y2 + 9], fill=WHITE + (255,))
    d.ellipse([cx - 16, cy - 16, cx + 16, cy + 16], fill=WHITE + (255,))

def station(d, ok):
    # solar panels
    for side in (-1, 1):
        x0 = CX + side * 120
        x1 = CX + side * 470
        d.rectangle([min(x0, x1), 610, max(x0, x1), 700], fill=(30, 60, 140), outline=(150, 190, 255), width=4)
        for k in range(1, 6):
            gx = x0 + (x1 - x0) * k / 6
            d.line([(gx, 612), (gx, 698)], fill=(90, 130, 220), width=3)
        d.rectangle([min(CX + side * 90, x0), 648, max(CX + side * 90, x0), 662], fill=(170, 170, 185))
    # module body
    d.rounded_rectangle([CX - 110, 520, CX + 110, 760], 40, fill=(225, 225, 235), outline=(60, 60, 80), width=6)
    d.ellipse([CX - 34, 560, CX + 34, 628], fill=(40, 140, 255), outline=(60, 60, 80), width=5)
    d.rectangle([CX - 110, 690, CX + 110, 704], fill=(200, 60, 60))
    # docking port
    d.rectangle([CX - 56, 760, CX + 56, DOCK_Y], fill=(150, 150, 165), outline=(60, 60, 80), width=5)
    blink = GRN if ok else YEL
    for lx in (CX - 80, CX + 80):
        d.ellipse([lx - 12, 776, lx + 12, 800], fill=blink + (255,))

def rocket(d, x, nose, tilt, flame_t):
    pts = lambda P: [(x + (px - x) * math.cos(tilt) - (py - nose) * math.sin(tilt),
                      nose + (px - x) * math.sin(tilt) + (py - nose) * math.cos(tilt)) for px, py in P]
    flick = 1 + 0.25 * math.sin(flame_t * 40)
    d.polygon(pts([(x - 46, nose + 440), (x + 46, nose + 440), (x, nose + 440 + 150 * flick)]), fill=(255, 140, 30))
    d.polygon(pts([(x - 24, nose + 440), (x + 24, nose + 440), (x, nose + 440 + 90 * flick)]), fill=(255, 235, 120))
    d.polygon(pts([(x - 70, nose + 300), (x - 130, nose + 440), (x - 70, nose + 420)]), fill=(220, 50, 60), outline=(60, 20, 30))
    d.polygon(pts([(x + 70, nose + 300), (x + 130, nose + 440), (x + 70, nose + 420)]), fill=(220, 50, 60), outline=(60, 20, 30))
    d.polygon(pts([(x, nose), (x + 40, nose + 70), (x + 70, nose + 150), (x + 70, nose + 430), (x - 70, nose + 430),
                   (x - 70, nose + 150), (x - 40, nose + 70)]), fill=(245, 245, 250), outline=(50, 50, 70))
    d.polygon(pts([(x, nose), (x + 40, nose + 70), (x - 40, nose + 70)]), fill=(220, 50, 60))
    c = pts([(x, nose + 220)])[0]
    d.ellipse([c[0] - 36, c[1] - 36, c[0] + 36, c[1] + 36], fill=(40, 140, 255), outline=(50, 50, 70), width=6)

def frame(n):
    ok = (n - N0) % HIT == 0 and n >= N0
    t = n / FPS
    beat = min(((n - N0) % (HIT // 2)) / 6, 1)
    img = Image.fromarray(np.clip(BG + (1 - beat) * 10, 0, 255).astype(np.uint8)).convert("RGBA")
    img.alpha_composite(PLANET)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    if ok:
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse([CX - 520, 400, CX + 520, 1400], fill=(255, 120, 200, 110))
        ov.alpha_composite(g.filter(ImageFilter.GaussianBlur(120)))
        d = ImageDraw.Draw(ov)
        for i, (fx, fy, r, col) in enumerate([(150, 560, 130, YEL), (930, 520, 140, (255, 90, 200)),
                                               (120, 1050, 150, GRN), (960, 1000, 130, (120, 170, 255)),
                                               (190, 1370, 110, (255, 90, 200)), (900, 1390, 120, YEL)]):
            firework(d, fx, fy, r, col, i)
    chip = "SEVİYE 2"
    cw = f_chip.getlength(chip) + 48
    d.rounded_rectangle([CX - cw / 2, 120, CX + cw / 2, 176], 28, outline=YEL, width=4, fill=(0, 0, 0, 120))
    center(d, 128, chip, f_chip, YEL)
    if ok:
        title(d, 210, [("Bu Roket ", WHITE), ("Sana", YEL)])
        title(d, 320, [("Girsin!", (255, 90, 200))])
    else:
        title(d, 210, [("Tam anında ", WHITE), ("DURDUR", YEL)])
        center(d, 330, "Roketi istasyona kenetle", f_sub, (200, 200, 215))
    station(d, ok)
    if not ok:   # dashed outline of the nose under the port: where the rocket must land
        for k in range(0, 160, 22):
            d.line([(CX - 74, DOCK_Y + 10 + k), (CX - 74, DOCK_Y + 21 + k)], fill=YEL, width=5)
            d.line([(CX + 74, DOCK_Y + 10 + k), (CX + 74, DOCK_Y + 21 + k)], fill=YEL, width=5)
    phase = 2 * math.pi * (n - N0) / (2 * HIT)
    x = CX + A * math.sin(phase)
    tilt = 0.0 if ok else -0.18 * math.cos(phase) * 0.6
    rocket(d, x, DOCK_Y if ok else DOCK_Y + 50, tilt, t)
    if ok:
        sw = f_stamp.getlength("YILIN ENAYİSİ") + 70
        d.rounded_rectangle([CX - sw / 2, 1470, CX + sw / 2, 1630], 26, fill=(200, 20, 40, 235), outline=WHITE, width=8)
        center(d, 1482, "YILIN ENAYİSİ", f_stamp, WHITE)
        center(d, H - 230, "Yakaladıysan yorumlara YAKALADIM yaz!", f_small, WHITE)
        center(d, H - 170, "Takip et, Seviye 3 geliyor", f_small, YEL)
    else:
        center(d, H - 230, "Yakaladıysan yorumlara YAKALADIM yaz!", f_small, WHITE)
        center(d, H - 170, "Takip et, Seviye 3 geliyor", f_small, YEL)
    img.alpha_composite(ov)
    return np.asarray(img.convert("RGB"))

if __name__ == "__main__":
    out = sys.argv[1]
    audio("/tmp/beat2.wav")
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", "/tmp/beat2.wav", "-c:v", "libx264", "-crf", "18",
                          "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
                          "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    for n in range(TOTAL):
        p.stdin.write(frame(n).tobytes())
    p.stdin.close(); p.wait()
