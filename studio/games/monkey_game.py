"""'Tam anında durdur' oyunu, seviye 6 (2D): yaramaz maymun parkta zıplayıp kaçıyor ve gülüyor.
Daldan sarkan ipin halkası hedef. İlk 3 saniyede maymun halkanın altından eğilip geçer, yakalanmaz.
3. saniyeden sonra her tam geçişte (tek kare) başı halkaya girer: boynunda iple üzgün şekilde yere oturur."""
import math, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from pause_game import W, H, HIT, N0, FPS, CX, F, title, center, YEL, GRN, WHITE, f_sub
from common_reward import chip, footer, render

LEVEL, A = 6, 330
SAFE = 3 * FPS                       # no catch frame before 3 s
GROUND = 1560                        # monkey feet line
LOOP_Y, LOOP_R = 880, 92             # rope loop = target for the monkey's head
HEAD_UP = 440                        # feet -> head centre
FUR, FUR_D, SKIN, SKIN_D = (130, 80, 42), (90, 52, 25), (242, 206, 160), (200, 150, 105)
ROPE, ROPE_D = (205, 165, 95), (140, 105, 50)
INK = (40, 25, 15)
rng = np.random.default_rng(6)

yy = np.linspace(0, 1, H)[:, None, None]
BG = (np.array([110, 195, 255]) * (1 - yy) + np.array([200, 236, 255]) * yy) * np.ones((H, W, 3))
gy = np.linspace(0, 1, H - 1250)[:, None, None]
BG[1250:] = (np.array([100, 190, 85]) * (1 - gy) + np.array([60, 150, 60]) * gy) * np.ones((H - 1250, W, 3))
BG += rng.normal(0, 3, BG.shape)
CLOUDS = [(880, 560, 0.9), (560, 470, 0.55), (300, 640, 0.5)]
GRASS = [(rng.uniform(0, W), rng.uniform(1270, H - 260)) for _ in range(90)]
FLOWERS = [(rng.uniform(0, W), rng.uniform(1300, 1480), [(255, 90, 120), (255, 220, 60), WHITE][i % 3]) for i in range(14)]
LEAVES = [(rng.uniform(-60, 420), rng.uniform(330, 700), rng.uniform(70, 130)) for _ in range(22)]
confetti = [(rng.uniform(0, W), rng.uniform(420, 1440), rng.uniform(12, 24),
             [YEL, GRN, (255, 120, 60), (255, 90, 200), WHITE][i % 5]) for i in range(120)]

def blob(d, x, y, r, fill, outline=None, width=0):
    d.ellipse([x - r, y - r, x + r, y + r], fill=fill, outline=outline, width=width)

def limb(d, pts, w, col):
    d.line(pts, fill=col, width=w, joint="curve")
    for p in pts:
        blob(d, p[0], p[1], w / 2, col)

def park(d):
    for cx, cy, s in CLOUDS:
        for dx, dy, r in ((-60, 10, 60), (0, -20, 80), (70, 10, 60)):
            d.ellipse([cx + dx * s - r * s, cy + dy * s - r * s, cx + dx * s + r * s, cy + dy * s + r * s], fill=(255, 255, 255, 230))
    # path
    d.polygon([(CX - 150, 1250), (CX + 150, 1250), (CX + 420, H), (CX - 420, H)], fill=(225, 200, 150, 255))
    for x, y in GRASS:
        d.line([(x, y), (x - 6, y - 22)], fill=(45, 130, 45), width=4)
        d.line([(x, y), (x + 7, y - 18)], fill=(45, 130, 45), width=4)
    for x, y, c in FLOWERS:
        for a in range(5):
            blob(d, x + 11 * math.cos(a * 1.26), y + 11 * math.sin(a * 1.26), 8, c)
        blob(d, x, y, 6, (255, 200, 40))
    # bench (right)
    for lx in (820, 1010):
        d.rectangle([lx, 1240, lx + 16, 1330], fill=(90, 70, 50))
    d.rounded_rectangle([790, 1150, 1060, 1180], 8, fill=(170, 110, 60))
    d.rounded_rectangle([790, 1200, 1060, 1240], 8, fill=(185, 120, 65))
    # tree (left) + branch over the centre that holds the rope
    d.polygon([(70, 1320), (190, 1320), (170, 560), (95, 560)], fill=(120, 80, 45))
    d.polygon([(140, 560), (330, 500), (335, 530), (150, 610)], fill=(120, 80, 45))
    for x, y, r in LEAVES:
        blob(d, x, y, r, (60, 150, 60))
        blob(d, x - r * 0.25, y - r * 0.25, r * 0.6, (80, 175, 75))

def pole(d, x, y):
    """Park keeper's catch pole coming in from the right edge, ending at (x, y)."""
    d.line([(W + 40, y - 170), (x, y)], fill=(60, 60, 70), width=30)
    d.line([(W + 40, y - 170), (x, y)], fill=(250, 190, 40), width=20)
    for t in (0.35, 0.7):
        px, py = x + (W + 40 - x) * t, y + (-170) * t
        blob(d, px, py, 16, (60, 60, 70))

def leash(d, x0, y0, x1, y1, sag=90):
    pts = [((1 - t) ** 2 * x0 + 2 * (1 - t) * t * (x0 + x1) / 2 + t * t * x1,
            (1 - t) ** 2 * y0 + 2 * (1 - t) * t * (max(y0, y1) + sag) + t * t * y1) for t in np.linspace(0, 1, 40)]
    d.line(pts, fill=ROPE_D, width=14, joint="curve")
    d.line(pts, fill=ROPE, width=8, joint="curve")

def rope_loop(d, cx, cy, rx, ry):
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=ROPE_D, width=16)
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=ROPE, width=9)
    blob(d, cx, cy - ry, 18, ROPE_D)      # slip knot
    blob(d, cx, cy - ry, 11, ROPE)

def face(d, x, y, mood, look=0):
    # ears
    for s in (-1, 1):
        blob(d, x + s * 112, y + 5, 46, FUR, FUR_D, 5)
        blob(d, x + s * 112, y + 5, 26, SKIN)
    blob(d, x, y, 108, FUR, FUR_D, 6)
    # face mask: two eye discs + muzzle
    for s in (-1, 1):
        blob(d, x + s * 40, y - 12, 48, SKIN)
    d.ellipse([x - 78, y + 2, x + 78, y + 92], fill=SKIN)
    if mood == "laugh":
        for s in (-1, 1):   # squinting happy eyes ^ ^
            ex = x + s * 40
            d.arc([ex - 24, y - 30, ex + 24, y + 4], 200, 340, fill=INK, width=9)
        for s in (-1, 1):
            blob(d, x + s * 62, y + 28, 15, (255, 150, 140, 200))
        d.chord([x - 54, y + 22, x + 54, y + 106], 0, 180, fill=(120, 30, 40), outline=INK, width=5)
        d.rectangle([x - 40, y + 64, x + 40, y + 74], fill=WHITE)
        d.ellipse([x - 26, y + 76, x + 26, y + 104], fill=(240, 110, 130))
    else:   # sad: worried brows, teary eyes, frown
        for s in (-1, 1):
            ex = x + s * 40
            d.ellipse([ex - 22, y - 32, ex + 22, y + 14], fill=WHITE, outline=INK, width=4)
            blob(d, ex + look, y - 2, 12, INK)
            d.line([(ex - s * 22, y - 58), (ex + s * 24, y - 42)], fill=INK, width=8)
            d.polygon([(ex + s * 20, y + 10), (ex + s * 30, y + 46), (ex + s * 10, y + 46)], fill=(120, 200, 255))
            blob(d, ex + s * 20, y + 48, 11, (120, 200, 255))
        d.arc([x - 34, y + 66, x + 34, y + 110], 200, 340, fill=INK, width=8)
    for s in (-1, 1):   # nostrils
        blob(d, x + s * 10, y + 30, 5, INK)

def monkey_jump(d, x, fy, phase):
    hy = fy - HEAD_UP
    # tail (curly, wagging)
    w = math.sin(phase * 2) * 30
    d.arc([x + 60, fy - 250 + w, x + 230, fy - 80 + w], 100, 400, fill=FUR_D, width=22)
    # legs kicking
    k = math.sin(phase) * 40
    limb(d, [(x - 40, fy - 150), (x - 80 - k, fy - 70), (x - 60 - k, fy)], 34, FUR)
    limb(d, [(x + 40, fy - 150), (x + 80 + k, fy - 70), (x + 60 + k, fy)], 34, FUR)
    for s, kk in ((-1, -k), (1, k)):
        d.ellipse([x + s * 60 + kk - 36, fy - 18, x + s * 60 + kk + 36, fy + 18], fill=SKIN_D)
    # body
    d.ellipse([x - 95, fy - 320, x + 95, fy - 110], fill=FUR, outline=FUR_D, width=5)
    d.ellipse([x - 58, fy - 270, x + 58, fy - 130], fill=SKIN)
    # arms up, waving
    a = math.sin(phase * 2) * 30
    limb(d, [(x - 80, fy - 280), (x - 170, fy - 380 + a), (x - 190, fy - 480 + a)], 30, FUR)
    limb(d, [(x + 80, fy - 280), (x + 170, fy - 380 - a), (x + 190, fy - 480 - a)], 30, FUR)
    blob(d, x - 190, fy - 490 + a, 24, SKIN_D)
    blob(d, x + 190, fy - 490 - a, 24, SKIN_D)
    face(d, x, hy, "laugh")

def monkey_sad(d, x):
    fy = GROUND
    # tail lying flat on the ground
    d.arc([x + 40, fy - 90, x + 260, fy + 40], 180, 330, fill=FUR_D, width=22)
    # sitting body, legs stretched forward
    d.ellipse([x - 120, fy - 300, x + 120, fy - 20], fill=FUR, outline=FUR_D, width=5)
    d.ellipse([x - 75, fy - 250, x + 75, fy - 60], fill=SKIN)
    for s in (-1, 1):
        limb(d, [(x + s * 70, fy - 50), (x + s * 150, fy - 10)], 40, FUR)
        d.ellipse([x + s * 165 - 38, fy - 40, x + s * 165 + 38, fy + 12], fill=SKIN_D)
        # droopy arms resting on the ground
        limb(d, [(x + s * 100, fy - 230), (x + s * 165, fy - 140), (x + s * 175, fy - 70)], 30, FUR)
        blob(d, x + s * 178, fy - 62, 24, SKIN_D)
    hy = fy - 420
    sx, sy = x + 330, fy + 60                    # wooden stake in the ground
    d.polygon([(sx - 18, sy), (sx + 18, sy), (sx + 14, sy - 130), (sx - 14, sy - 130)], fill=(120, 80, 45))
    d.rectangle([sx - 22, sy - 150, sx + 22, sy - 126], fill=(95, 60, 35))
    leash(d, x + 60, hy + 140, sx, sy - 110, sag=40)
    blob(d, sx, sy - 110, 14, ROPE_D)
    face(d, x, hy, "sad", look=0)
    # rope loop around the neck
    rope_loop(d, x, hy + 135, 80, 22)

def bubble(d, x, y, text):
    from pause_game import f_small
    tw = f_small.getlength(text)
    d.rounded_rectangle([x - tw / 2 - 26, y - 34, x + tw / 2 + 26, y + 34], 30, fill=WHITE, outline=INK, width=5)
    center_x = x - tw / 2
    d.text((center_x, y - 26), text, font=f_small, fill=INK)

def frame(n):
    hit = (n - N0) % HIT == 0 and n >= N0
    ok = hit and n >= SAFE
    beat = min(((n - N0) % (HIT // 2)) / 6, 1)
    img = Image.fromarray(np.clip(BG + (1 - beat) * 10, 0, 255).astype(np.uint8)).convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    park(d)
    if ok:
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse([CX - 560, 700, CX + 560, 1600], fill=(255, 200, 60, 110))
        ov.alpha_composite(g.filter(ImageFilter.GaussianBlur(110)))
        d = ImageDraw.Draw(ov)
        for cx, cy, s, col in confetti:
            d.rectangle([cx, cy, cx + s, cy + s * 0.5], fill=col)
    chip(d, LEVEL)
    dark = (25, 30, 50)
    if ok:
        title(d, 210, [("Yaramaz maymun", WHITE)])
        title(d, 320, [("YAKALANDI!", (230, 40, 30))])
        monkey_sad(d, CX)
    else:
        title(d, 210, [("Tam anında ", WHITE), ("DURDUR", YEL)])
        center(d, 330, "Yaramaz maymunu ipe yakala", f_sub, dark)
        # rope + loop target, swaying a little
        sway = math.sin(n * 0.12) * 6
        pole(d, CX + sway + LOOP_R - 6, LOOP_Y - 30)
        rope_loop(d, CX + sway, LOOP_Y, LOOP_R, LOOP_R - 14)
        for k in range(0, 360, 24):   # dashed yellow target
            d.arc([CX - LOOP_R - 30, LOOP_Y - LOOP_R - 16, CX + LOOP_R + 30, LOOP_Y + LOOP_R + 16], k, k + 10, fill=YEL, width=6)
        # monkey: runs left/right, hops; at every centre pass he is at the top of a hop.
        p = (n - N0) / HIT
        x = CX + A * math.sin(math.pi * p)
        high = n >= N0 + HIT * 2.5       # before 3 s: low hops, ducks under the loop
        apex = GROUND - (LOOP_Y + HEAD_UP) if high else 50
        fy = GROUND - abs(math.cos(math.pi * p)) * apex
        monkey_jump(d, x, fy, n * 0.5)
        side = -1 if x > CX else 1
        if int(n / 8) % 2 == 0 and not hit:
            bubble(d, x + side * 250, fy - HEAD_UP - 150, "Hihihi!")
        if hit:   # pre-3 s centre pass: tease, he ducks under the loop
            bubble(d, x + 260, fy - HEAD_UP - 150, "Yakalayamazsın!")
    footer(d, LEVEL)
    img.alpha_composite(ov)
    return np.asarray(img.convert("RGB"))

if __name__ == "__main__":
    render(frame, sys.argv[1], "/tmp/beat6.wav")
