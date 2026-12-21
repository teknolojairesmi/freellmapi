"""'Tam anında durdur' bulmacaları 2-5. Her şey hızla hareket eder; yalnızca tek bir karede (her 26 karede bir)
cevap okunur hale gelir. Kullanım: python puzzle_pack.py <bardak|kasa|islem|balon> <cikti.mp4>
  bardak (Bulmaca 2): üç bardak karışır, tek karede bardaklar şeffaflaşır, top 3 numarada.
  kasa   (Bulmaca 3): dört şifre çarkı döner, tek karede 4-7-2-9'da durur.
  islem  (Bulmaca 4): rakamlar uçuşur, tek karede tahtada "8 + 2 × 5 = ?" yazar.
  balon  (Bulmaca 5): çocuklar yer değiştirir, ipler dolanır; tek karede çözülür, balon C'nin."""
import math, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from pause_game import W, H, HIT, N0, CX, BG, title, center, f_chip, f_sub, f_small, F, YEL, GRN, WHITE
from common_reward import render

INK = (30, 25, 25)
BG_IMG = Image.fromarray(np.clip(BG, 0, 255).astype(np.uint8)).convert("RGBA")
rng = np.random.default_rng(12)

def is_hit(n): return (n - N0) % HIT == 0 and n >= N0
def cyc(n): return ((n - N0) % HIT) / HIT          # 0 on every reveal frame

def blob(d, x, y, r, f, o=None, w=0): d.ellipse([x - r, y - r, x + r, y + r], fill=f, outline=o, width=w)

def chrome(img, num, ok, play_sub, win_title, win_sub):
    d = ImageDraw.Draw(img)
    if ok:
        g = Image.new("RGBA", (W // 4, H // 4), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse([20, 130, W // 4 - 20, 370], fill=GRN + (60,))
        img.alpha_composite(g.filter(ImageFilter.GaussianBlur(25)).resize((W, H))); d = ImageDraw.Draw(img)
    chip = f"BULMACA {num}"; cw = f_chip.getlength(chip) + 48
    d.rounded_rectangle([CX - cw / 2, 150, CX + cw / 2, 206], 28, outline=YEL, width=4, fill=(0, 0, 0, 120)); center(d, 158, chip, f_chip, YEL)
    if ok: title(d, 240, win_title); center(d, 360, win_sub, f_sub, (230, 230, 240))
    else: title(d, 240, [("Tam anında ", WHITE), ("DURDUR", YEL)]); center(d, 360, play_sub, f_sub, (210, 210, 225))
    for dy, t, c in ((-230, "Cevabını yorumlara yaz!", WHITE), (-170, f"Bulmaca {num + 1} için Abone Ol Ve Takip Et!", YEL)):
        x = (W - f_small.getlength(t)) / 2
        d.text((x + 3, H + dy + 3), t, font=f_small, fill=(0, 0, 0, 170)); d.text((x, H + dy), t, font=f_small, fill=c)

# ---------- shuffling (cups and kids) ----------
SWAPS = [(0, 1), (1, 2), (0, 2), (0, 1), (1, 2), (0, 2)]   # 6 fast swaps per cycle; composition is the identity
def _check():
    p = [0, 1, 2]
    for a, b in SWAPS: p[a], p[b] = p[b], p[a]
    assert p == [0, 1, 2], p
_check()

def shuffle_pos(n, slots):
    """x and lift for each of the 3 items; slot order is identity on reveal frames."""
    u = cyc(n) * len(SWAPS)
    k, f = int(u), u - int(u)
    slot = [0, 1, 2]                      # slot[item]
    for a, b in SWAPS[:k]:
        ia, ib = slot.index(a), slot.index(b); slot[ia], slot[ib] = b, a
    a, b = SWAPS[k]
    e = 0.5 - 0.5 * math.cos(math.pi * f)
    xs, lift = [], []
    for item in range(3):
        s = slot[item]
        if s in (a, b):
            other = b if s == a else a
            xs.append(slots[s] + (slots[other] - slots[s]) * e)
            lift.append((1 if s == a else -1) * math.sin(math.pi * f))
        else:
            xs.append(slots[s]); lift.append(0.0)
    return xs, lift

def _shaded_trap(img, cx, top, bot, wt, wb, col, alpha=1.0):
    x0, x1 = int(cx - wb), int(cx + wb)
    w, h = x1 - x0, int(bot - top)
    t = np.linspace(-1, 1, w)
    s = 0.45 + 0.55 * np.sqrt(np.clip(1 - t ** 2, 0, 1)) + 0.35 * np.exp(-((t + 0.45) / 0.15) ** 2)
    a = np.zeros((h, w, 4), np.uint8)
    a[..., :3] = np.clip(np.array(col)[None, None, :] * s[None, :, None], 0, 255)
    a[..., 3] = int(255 * alpha)
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).polygon([(wb - wt, 0), (wb + wt, 0), (w, h), (0, h)], fill=255)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); lay.paste(Image.fromarray(a, "RGBA"), (x0, int(top)), m)
    img.alpha_composite(lay)

CUP_SLOTS = [220, 540, 860]
BALL_CUP = 2
def frame_cups(n):
    ok = is_hit(n)
    img = BG_IMG.copy(); d = ImageDraw.Draw(img)
    d.rectangle([0, 1150, W, 1400], fill=(120, 80, 50)); d.rectangle([0, 1140, W, 1160], fill=(150, 105, 70))
    xs, lift = shuffle_pos(n, CUP_SLOTS)
    order = sorted(range(3), key=lambda i: lift[i])        # cups moving 'behind' drawn first
    for i in order:
        cx, top = xs[i], 760 - 40 * lift[i]
        sc = 1 - 0.06 * lift[i]
        if ok and i == BALL_CUP: blob(d, cx, 1090, 48, (255, 200, 40), (200, 140, 20), 4)
        _shaded_trap(img, cx, top, 1150, 90 * sc, 130 * sc, (210, 40, 45), 0.45 if ok else 1.0)
        d = ImageDraw.Draw(img)
        d.polygon([(cx - 90 * sc, top), (cx + 90 * sc, top), (cx + 130 * sc, 1150), (cx - 130 * sc, 1150)], outline=(255, 120, 120) if ok else (150, 25, 30), width=5)
        d.ellipse([cx - 90 * sc, top - 14, cx + 90 * sc, top + 14], fill=(170, 30, 35))
    for k, x in enumerate(CUP_SLOTS):
        d.text((x, 1250), str(k + 1), font=F("Black", 90), fill=WHITE, anchor="mm")
    chrome(img, 2, ok, "Top hangi bardakta? Gözünü ayırma!", [("Bardaklar ", WHITE), ("ŞEFFAF!", GRN)], "Top hangi bardakta? Yorumlara yaz!")
    return np.asarray(img.convert("RGB"))

# ---------- safe ----------
CODE = [4, 7, 2, 9]
TURNS = [3, -2, 4, -3]          # whole turns of each wheel per cycle -> exact digits on reveal frames
SAFE_BASE = None
def _safe_base():
    img = BG_IMG.copy()
    x0, y0, x1, y1 = 110, 520, 970, 1420
    t = np.linspace(-1, 1, x1 - x0)
    s = 0.55 + 0.45 * np.sqrt(np.clip(1 - t ** 2, 0, 1)) + 0.3 * np.exp(-((t + 0.45) / 0.15) ** 2)
    a = np.zeros((y1 - y0, x1 - x0, 4), np.uint8); a[..., :3] = np.clip(np.array([120, 128, 140])[None, None, :] * s[None, :, None], 0, 255); a[..., 3] = 255
    img.alpha_composite(Image.fromarray(a, "RGBA"), (x0, y0))
    d = ImageDraw.Draw(img)
    d.rectangle([x0, y0, x1, y1], outline=(70, 75, 85), width=14)
    for y in (600, 1340):
        for x in (180, 900): blob(d, x, y, 18, (90, 95, 105))
    return img

def frame_safe(n):
    global SAFE_BASE
    if SAFE_BASE is None: SAFE_BASE = _safe_base()
    ok = is_hit(n)
    img = SAFE_BASE.copy(); d = ImageDraw.Draw(img)
    fdig, fsm = F("Black", 96), F("Black", 60)
    for i in range(4):
        x = 220 + i * 160
        v = CODE[i] + TURNS[i] * 10 * cyc(n)
        d.rounded_rectangle([x - 65, 760, x + 65, 1040], 20, fill=(25, 25, 30))
        win = Image.new("RGBA", (130, 280), (25, 25, 30, 255)); wd = ImageDraw.Draw(win)
        base, frac = math.floor(v), v - math.floor(v)
        for k in range(-2, 3):
            y = 140 + (k - frac) * 95
            dig = int((base + k) % 10)
            big = (k == 0 and frac < 1e-6)
            wd.text((65, y), str(dig), font=fdig if abs(k - frac) < 0.5 else fsm,
                    fill=(GRN if ok else WHITE) if abs(k - frac) < 0.5 else (90, 90, 100), anchor="mm")
        img.alpha_composite(win, (x - 65, 760)); d = ImageDraw.Draw(img)
        d.rectangle([x - 65, 850, x + 65, 950], outline=(70, 70, 80), width=3)
    ang = cyc(n) * 2 * math.pi * 3
    blob(d, CX, 1230, 70, (80, 85, 95), (50, 55, 60), 8)
    d.line([(CX - 60 * math.cos(ang), 1230 - 60 * math.sin(ang)), (CX + 60 * math.cos(ang), 1230 + 60 * math.sin(ang))], fill=(50, 55, 60), width=12)
    blob(d, 930, 1120, 16, GRN if ok else (220, 40, 40))
    chrome(img, 3, ok, "Çarklar dönüyor, şifre tek karede duruyor", [("Şifre ", WHITE), ("GÖRÜNDÜ!", GRN)], "Kasanın şifresi ne? Yorumlara yaz!")
    return np.asarray(img.convert("RGB"))

# ---------- math ----------
TOKENS = ["8", "+", "2", "×", "5", "=", "?"]
f_tok = F("Black", 130)
_tw = [f_tok.getlength(t + " ") for t in TOKENS]
_x = CX - sum(_tw) / 2
TPOS = []
for t, w in zip(TOKENS, _tw):
    TPOS.append((_x + f_tok.getlength(t) / 2, 950)); _x += w
TPOS = np.array(TPOS)
TSC = np.c_[rng.uniform(150, W - 150, len(TOKENS)), rng.uniform(650, 1250, len(TOKENS))] - TPOS
TSP = rng.uniform(-3, 3, len(TOKENS))
DECOY = [str(rng.integers(0, 10)) if rng.random() < 0.7 else "+-×÷="[rng.integers(0, 5)] for _ in range(26)]
DPOS = np.c_[rng.uniform(130, W - 130, 26), rng.uniform(660, 1240, 26)]
DVEL = rng.normal(0, 1, (26, 2)) * 160
BOARD = None
def _board():
    img = BG_IMG.copy(); d = ImageDraw.Draw(img)
    d.rounded_rectangle([70, 600, 1010, 1300], 20, fill=(40, 80, 60), outline=(140, 100, 60), width=26)
    r = np.random.default_rng(1)
    for _ in range(40):
        x, y = r.uniform(120, 960), r.uniform(650, 1250); d.line([(x, y), (x + r.uniform(10, 40), y + r.uniform(-3, 3))], fill=(70, 110, 90), width=3)
    return img

def frame_math(n):
    global BOARD
    if BOARD is None: BOARD = _board()
    ok = is_hit(n)
    img = BOARD.copy(); d = ImageDraw.Draw(img)
    th = math.pi * cyc(n); k = abs(math.sin(th)) ** 0.35   # jumps away fast: neighbours of the reveal are scrambled
    for i, t in enumerate(TOKENS):
        ang = TSP[i] * th
        ox, oy = TSC[i] * k
        x = TPOS[i, 0] + ox * math.cos(ang) - oy * math.sin(ang)
        y = TPOS[i, 1] + ox * math.sin(ang) + oy * math.cos(ang)
        x, y = np.clip(x, 140, W - 140), np.clip(y, 680, 1220)
        d.text((x, y), t, font=f_tok, fill=(240, 240, 230), anchor="mm")
    if k > 0.05:      # decoys shrink to nothing on the reveal frame
        for s, p, v in zip(DECOY, DPOS, DVEL):
            x = 130 + (p[0] - 130 + v[0] * cyc(n) * 3) % (W - 260)
            y = 660 + (p[1] - 660 + v[1] * cyc(n) * 3) % 580
            d.text((x, y), s, font=F("Black", max(10, int(110 * k))), fill=(200, 220, 205), anchor="mm")
    if ok: d.text((CX, 1150), "%90 yanlış cevaplıyor!", font=F("Bold", 46), fill=YEL, anchor="mm")
    chrome(img, 4, ok, "Rakamlar uçuşuyor, tek karede işlem oluşuyor", [("Sonuç ", WHITE), ("kaç?", GRN)], "İşlem sırasına dikkat! Yorumlara yaz.")
    return np.asarray(img.convert("RGB"))

# ---------- balloon strings ----------
KID_SLOTS = [200, 540, 880]
TOPS = [(220, 690), (540, 680), (860, 670)]
ROPE_TO = [0, 2, 1]        # top item i is tied to kid ROPE_TO[i]: kite->A, red balloon->C, star->B
ROPE_COL = [(255, 200, 60), (255, 120, 200), (120, 220, 255)]
KID_COL = [(90, 110, 200), (220, 90, 90), (80, 170, 110)]
def frame_balloon(n):
    ok = is_hit(n)
    img = BG_IMG.copy(); d = ImageDraw.Draw(img)
    sway = math.sin(n * 0.3) * 8
    d.ellipse([460 + sway, 460, 620 + sway, 660], fill=(255, 70, 90)); d.polygon([(530 + sway, 660), (550 + sway, 660), (540 + sway, 680)], fill=(255, 70, 90))
    d.ellipse([500 + sway, 490, 530 + sway, 540], fill=(255, 170, 180))
    d.polygon([(220, 480), (300, 580), (220, 680), (140, 580)], fill=(80, 160, 255)); d.line([(220, 480), (220, 680)], fill=(40, 100, 200), width=4)
    d.rounded_rectangle([800, 540, 920, 660], 20, fill=(120, 220, 120)); d.text((860, 600), "★", font=F("Black", 70), fill=WHITE, anchor="mm")
    xs, lift = shuffle_pos(n, KID_SLOTS)
    k = abs(math.sin(math.pi * cyc(n))) ** 0.35
    for i, (tx, ty) in enumerate(TOPS):
        kid = ROPE_TO[i]
        bx, by = xs[kid], 1360 - 30 * lift[kid]
        amp = 70 + 380 * k
        ph = i * 2.1 + 6 * math.pi * cyc(n)
        pts = [(tx + (bx - tx) * t + amp * math.sin(t * math.pi * 2 + ph) * math.sin(t * math.pi), ty + (by - ty) * t) for t in np.linspace(0, 1, 70)]
        d.line(pts, fill=(235, 235, 240), width=10, joint="curve")   # same colour: must be traced by eye
    for kid in range(3):
        bx, by = xs[kid], 1360 - 30 * lift[kid]
        blob(d, bx, by + 40, 55, (250, 205, 170)); d.rounded_rectangle([bx - 60, by + 90, bx + 60, by + 200], 30, fill=KID_COL[kid])
        d.text((bx, by + 40), "ABC"[kid], font=F("Black", 60), fill=INK, anchor="mm")
    chrome(img, 5, ok, "İpler dolanıyor, çocuklar yer değiştiriyor", [("İpler ", WHITE), ("ÇÖZÜLDÜ!", GRN)], "Kırmızı balon kimin? Yorumlara yaz!")
    return np.asarray(img.convert("RGB"))

GAMES = {"bardak": frame_cups, "kasa": frame_safe, "islem": frame_math, "balon": frame_balloon}

if __name__ == "__main__":
    render(GAMES[sys.argv[1]], sys.argv[2], f"/tmp/beat_{sys.argv[1]}.wav")
