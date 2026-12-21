"""'Tam anında durdur' bulmacası: yüzlerce renkli bilye ekranda dönerek uçuşur; yalnızca tek bir karede
bir araya gelip gizli bir kelime yazar. İzleyici o kareyi yakalayıp kelimeyi yorumlara yazar."""
import math, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from pause_game import W, H, HIT, N0, CX, BG, title, center, f_chip, f_sub, f_small, F, YEL, GRN, WHITE
from common_reward import render

PUZZLE = 1
WORD = sys.argv[2] if len(sys.argv) > 2 else "KEDİ"
R, STEP, WORD_Y = 12, 26, 700
rng = np.random.default_rng(21)

def _targets(word):
    m = Image.new("L", (W, 500), 0)
    ImageDraw.Draw(m).text((CX, 250), word, font=F("Black", 330), fill=255, anchor="mm")
    a = np.asarray(m)
    return np.array([(gx, gy + WORD_Y) for gy in range(0, 500, STEP) for gx in range(0, W, STEP) if a[gy, gx] > 128], float)

PTS = _targets(WORD)
N = len(PTS)
COLS = [(255, 80, 80), (255, 190, 40), (60, 200, 120), (70, 150, 255), (190, 90, 255), (255, 120, 200)]
C = [COLS[i % 6] for i in rng.permutation(N)]
SCAT = np.c_[rng.uniform(60, W - 60, N), rng.uniform(520, 1480, N)]
D = SCAT - PTS                                     # how far each marble wanders from its letter spot
SPIN = rng.uniform(-2.5, 2.5, N)                   # swirl so paths cross and the word can't be guessed early
PH = rng.uniform(0, 2 * math.pi, N)

def _marble(col):
    s = 2 * R + 2
    yy, xx = np.mgrid[0:s, 0:s] - R
    d = np.sqrt(xx ** 2 + yy ** 2) / R
    l = 0.45 + 0.55 * np.sqrt(np.clip(1 - d ** 2, 0, 1)) + 0.9 * np.exp(-((xx + R * 0.35) ** 2 + (yy + R * 0.4) ** 2) / (0.08 * R * R))
    rgb = np.clip(np.array(col)[None, None, :] * np.clip(l, 0, 1.6)[..., None] + 200 * np.clip(l - 1, 0, 1)[..., None], 0, 255)
    return Image.fromarray(np.dstack([rgb, np.clip((1 - d) * R, 0, 1) * 255]).astype(np.uint8), "RGBA")

SPR = [_marble(c) for c in C]
BG_IMG = Image.fromarray(np.clip(BG, 0, 255).astype(np.uint8)).convert("RGBA")

def positions(n):
    th = math.pi * (n - N0) / HIT                  # 0 at every reveal frame
    k = abs(math.sin(th))
    ang = SPIN * th + PH * k
    off = D * k
    rot = np.c_[off[:, 0] * np.cos(ang) - off[:, 1] * np.sin(ang), off[:, 0] * np.sin(ang) + off[:, 1] * np.cos(ang)]
    p = PTS + rot
    for i, (lo, hi) in enumerate(((30, W - 30), (470, 1500))):   # bounce off the play-area edges
        span = hi - lo
        q = np.mod(p[:, i] - lo, 2 * span)
        p[:, i] = lo + np.where(q > span, 2 * span - q, q)
    return p

def frame(n):
    ok = (n - N0) % HIT == 0 and n >= N0
    img = BG_IMG.copy()
    P = positions(n)
    if ok:
        g = Image.new("RGBA", (W // 4, H // 4), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse([20, 150, W // 4 - 20, 280], fill=GRN + (90,))
        img.alpha_composite(g.filter(ImageFilter.GaussianBlur(25)).resize((W, H)))
    else:
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        for back, alpha in ((2, 50), (1, 90)):
            Q = positions(n - back * 0.5)
            for (x, y), c in zip(Q, C):
                r = R * (1 - back * 0.2)
                d.ellipse([x - r, y - r, x + r, y + r], fill=c + (alpha,))
        img.alpha_composite(lay)
    for (x, y), s in zip(P, SPR):
        img.alpha_composite(s, (int(x - R), int(y - R)))
    d = ImageDraw.Draw(img)
    chip = f"BULMACA {PUZZLE}"; cw = f_chip.getlength(chip) + 48
    d.rounded_rectangle([CX - cw / 2, 150, CX + cw / 2, 206], 28, outline=YEL, width=4, fill=(0, 0, 0, 120))
    center(d, 158, chip, f_chip, YEL)
    if ok:
        title(d, 240, [("Gizli kelime: ", WHITE), (WORD, GRN)])
        center(d, 360, "Toplar tek bir karede kelime yazıyor!", f_sub, (230, 230, 240))
        center(d, 1300, "BULDUN!", F("Black", 110), GRN)
    else:
        title(d, 240, [("Tam anında ", WHITE), ("DURDUR", YEL)])
        center(d, 360, "Toplar gizli bir kelime yazıyor", f_sub, (210, 210, 225))
        center(d, 1560, "  ".join("?" * len(WORD)), F("Black", 90), YEL)
    for dy, t, c in ((-230, "Gizli kelimeyi yorumlara yaz!", WHITE), (-170, f"Bulmaca {PUZZLE + 1} için Abone Ol Ve Takip Et!", YEL)):
        x = (W - f_small.getlength(t)) / 2
        d.text((x + 3, H + dy + 3), t, font=f_small, fill=(0, 0, 0, 170)); d.text((x, H + dy), t, font=f_small, fill=c)
    return np.asarray(img.convert("RGB"))

if __name__ == "__main__":
    render(frame, sys.argv[1], "/tmp/beat_bulmaca.wav")
