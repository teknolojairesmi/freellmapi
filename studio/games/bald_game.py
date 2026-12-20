"""'Tam anında durdur' oyunu, seviye 3: tarak sağa sola kayar, izleyici tarağın kel kafaya tam
oturduğu kareyi yakalamaya çalışır. Komik ödül yalnızca o tek karede görünür."""
import math, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from pause_game import (W, H, FPS, HIT, N0, TOTAL, CX, F, center, title, audio,
                        YEL, RED, GRN, WHITE, f_chip, f_sub, f_small)

HEAD_C, HEAD_R = 1080, 270
TOP = HEAD_C - HEAD_R            # top of the bald head = where the comb's teeth must land
A = 320
f_stamp = F("Black", 86)
f_help = F("Black", 82)   # 92 like the title is wider than the screen for this text
SKIN, SKIN_D, SHIRT = (245, 196, 150), (215, 160, 115), (60, 120, 220)

rng = np.random.default_rng(5)
yy = np.linspace(0, 1, H)[:, None, None]
BG = (np.array([255, 214, 120]) * (1 - yy) + np.array([255, 150, 90]) * yy) * np.ones((H, W, 3))
for gx in range(-H, W, 120):     # diagonal barber-shop stripes
    for y0 in range(0, H, 4):
        x0 = gx + y0
        if 0 <= x0 < W - 40:
            BG[y0:y0 + 4, x0:x0 + 40] *= 0.93
confetti = [(rng.uniform(0, W), rng.uniform(420, 1440), rng.uniform(12, 24),
             [YEL, GRN, (120, 160, 255), (255, 90, 200), WHITE][i % 5]) for i in range(120)]

def comb(d, x, bottom):
    w, spine, teeth = 380, 56, 70
    top = bottom - teeth - spine
    d.rounded_rectangle([x - w / 2, top, x + w / 2, top + spine], 24, fill=(40, 40, 50), outline=(15, 15, 20), width=4)
    d.rectangle([x - w / 2 + 30, top + 14, x + w / 2 - 30, top + 22], fill=(90, 90, 105))
    for k in range(17):
        tx = x - w / 2 + 22 + k * (w - 44) / 16
        d.rounded_rectangle([tx - 6, top + spine - 6, tx + 6, bottom], 5, fill=(40, 40, 50))

def man(d, ok):
    # shirt + neck
    d.rounded_rectangle([CX - 420, HEAD_C + 300, CX + 420, H + 200], 160, fill=SHIRT)
    d.polygon([(CX - 90, HEAD_C + 300), (CX + 90, HEAD_C + 300), (CX, HEAD_C + 420)], fill=WHITE)
    d.rectangle([CX - 90, HEAD_C + 200, CX + 90, HEAD_C + 310], fill=SKIN_D)
    # ears
    for s in (-1, 1):
        d.ellipse([CX + s * HEAD_R - 50, HEAD_C - 40, CX + s * HEAD_R + 50, HEAD_C + 90], fill=SKIN, outline=SKIN_D, width=6)
    # side hair (bald on top)
    for s in (-1, 1):
        d.pieslice([CX + s * HEAD_R - 70, HEAD_C - 120, CX + s * HEAD_R + 70, HEAD_C + 60],
                   90 if s < 0 else -90, 270 if s < 0 else 90, fill=(90, 60, 40))
    d.ellipse([CX - HEAD_R, TOP, CX + HEAD_R, HEAD_C + HEAD_R], fill=SKIN, outline=SKIN_D, width=6)
    # shine on the scalp
    d.ellipse([CX - 150, TOP + 40, CX - 40, TOP + 90], fill=(255, 245, 225))
    d.ellipse([CX - 20, TOP + 50, CX + 20, TOP + 76], fill=(255, 245, 225))
    if not ok:   # one lonely hair
        d.arc([CX + 20, TOP - 90, CX + 120, TOP + 10], 150, 270, fill=(60, 40, 25), width=6)
    # face
    for s in (-1, 1):
        ex = CX + s * 100
        d.ellipse([ex - 48, HEAD_C - 30, ex + 48, HEAD_C + 66], fill=WHITE, outline=(40, 30, 30), width=4)
        d.ellipse([ex - 18, HEAD_C + 6 - (16 if ok else 0), ex + 18, HEAD_C + 42 - (16 if ok else 0)], fill=(30, 25, 25))
        by = HEAD_C - 70 - (25 if ok else 0)
        d.line([(ex - 50, by + (10 if s < 0 else 0)), (ex + 50, by + (0 if s < 0 else 10))], fill=(70, 45, 30), width=14)
    d.ellipse([CX - 32, HEAD_C + 60, CX + 32, HEAD_C + 130], fill=SKIN_D)
    if ok:   # shocked open mouth
        d.ellipse([CX - 60, HEAD_C + 150, CX + 60, HEAD_C + 240], fill=(120, 30, 40), outline=(60, 20, 20), width=5)
    else:    # hopeful smile
        d.arc([CX - 90, HEAD_C + 110, CX + 90, HEAD_C + 210], 20, 160, fill=(90, 30, 30), width=10)

def frame(n):
    ok = (n - N0) % HIT == 0 and n >= N0
    beat = min(((n - N0) % (HIT // 2)) / 6, 1)
    img = Image.fromarray(np.clip(BG + (1 - beat) * 12, 0, 255).astype(np.uint8)).convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    if ok:
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse([CX - 560, TOP - 300, CX + 560, HEAD_C + 500], fill=(255, 255, 255, 140))
        ov.alpha_composite(g.filter(ImageFilter.GaussianBlur(110)))
        d = ImageDraw.Draw(ov)
        for cx, cy, s, col in confetti:
            d.rectangle([cx, cy, cx + s, cy + s * 0.5], fill=col)
    chip = "SEVİYE 3"
    cw = f_chip.getlength(chip) + 48
    d.rounded_rectangle([CX - cw / 2, 120, CX + cw / 2, 176], 28, outline=(30, 30, 40), width=4, fill=(30, 30, 40, 220))
    center(d, 128, chip, f_chip, YEL)
    dark = WHITE
    if ok:
        title(d, 210, [("Bu Keltoşta ", dark), ("Saç Yokki", (200, 30, 60))])
        title(d, 320, [("Tarayalım ", dark), ("Kanka!", (200, 30, 60))])
    else:
        title(d, 210, [("Tam anında ", dark), ("DURDUR", (200, 30, 60))])
        center(d, 330, "Tarağı kafaya tam oturt", f_sub, (40, 25, 30))
        hx = (W - f_help.getlength("KEL ADAMA YARDIM ET")) / 2
        d.text((hx + 4, 396), "KEL ADAMA YARDIM ET", font=f_help, fill=(0, 0, 0, 160))
        d.text((hx, 390), "KEL ADAMA YARDIM ET", font=f_help, fill=(200, 30, 60))
    man(d, ok)
    if not ok:   # dashed target where the comb's teeth must land
        for k in range(0, 380, 26):
            d.line([(CX - 190 + k, TOP - 6), (CX - 190 + k + 13, TOP - 6)], fill=(200, 30, 60), width=6)
    x = CX + A * math.sin(2 * math.pi * (n - N0) / (2 * HIT))
    comb(d, x, TOP + 10 if ok else TOP - 70)
    if ok:
        sw = f_stamp.getlength("YAKALADIN BE!") + 70
        d.rounded_rectangle([CX - sw / 2, 1480, CX + sw / 2, 1620], 26, fill=(200, 20, 40, 240), outline=WHITE, width=8)
        center(d, 1500, "YAKALADIN BE!", f_stamp, WHITE)
    center(d, H - 230, "Yakaladıysan yorumlara YAKALADIM yaz!", f_small, WHITE)
    center(d, H - 170, "Seviye 4 İçin, Abone Ol Ve Takip Et!", f_small, YEL)
    img.alpha_composite(ov)
    return np.asarray(img.convert("RGB"))

if __name__ == "__main__":
    out = sys.argv[1]
    audio("/tmp/beat3.wav")
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", "/tmp/beat3.wav", "-c:v", "libx264", "-crf", "18",
                          "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
                          "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    for n in range(TOTAL):
        p.stdin.write(frame(n).tobytes())
    p.stdin.close(); p.wait()
