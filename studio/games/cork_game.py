"""'Tam anında durdur' oyunu, tıpa (Seviye 4): bakır borudaki delikten su fışkırıyor, iple sallanan mantar tıpanın
deliğe tam oturduğu kareyi yakalamak gerekir. Ödül (su kesilir, "Sel ÖNLENDİ!") yalnızca o tek karede görünür."""
import math, subprocess, sys, wave, os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from pause_game import W, H, HIT, N0, FPS, CX, A, title, center, f_chip, f_sub, f_small, F, YEL, RED, GRN, WHITE, confetti
from common_reward import footer, render

LEVEL = 4
FY, PR = 930, 88                    # pipe centre line, radius
HOLE_Y = FY - PR + 6
CORK_H, CORK_RT, CORK_RB = 120, 54, 40
f_big = F("Black", 110)
rng0 = np.random.default_rng(5)

def _background():
    yy, xx = np.mgrid[0:H, 0:W]
    img = np.empty((H, W, 3), np.float32)
    wall = yy < 1250
    img[:] = [205, 215, 222]
    img[(((xx % 150) < 5) | ((yy % 150) < 5)) & wall] = [150, 160, 168]
    img[~wall] = [120, 112, 105]
    fg = (((xx - (yy - 1250) * 0.5) % 180) < 6) | (((yy - 1250) % 110) < 5)
    img[~wall & fg] = [85, 80, 75]
    img *= (1 - 0.35 * np.abs(xx - CX) / W)[..., None]
    img += rng0.normal(0, 3, img.shape)
    img *= 1 - 0.85 * np.clip(1 - yy / 520, 0, 1)[..., None]
    img *= 1 - 0.8 * np.clip((yy - 1560) / 360, 0, 1)[..., None]
    return img

def _cylinder_h(img, x0, x1, yc, r, col, spec=0.55):
    t = (np.arange(int(yc - r), int(yc + r)) - yc) / r
    shade = 0.35 + 0.65 * np.sqrt(np.clip(1 - t ** 2, 0, 1)) + spec * np.exp(-((t + 0.45) / 0.13) ** 2)
    img[int(yc - r):int(yc + r), int(x0):int(x1)] = (np.array(col, np.float32)[None, :] * shade[:, None])[:, None, :]

def _base():
    img = _background()
    for cx in (140, W - 140):                                          # wall brackets
        img[FY + PR:FY + PR + 300, cx - 14:cx + 14] = [110, 115, 120]
    _cylinder_h(img, 0, W, FY, PR, (186, 112, 60))                     # copper pipe
    for cx in (CX - 320, CX + 320):
        _cylinder_h(img, cx - 45, cx + 45, FY, PR + 16, (160, 95, 50), 0.7)
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    for cx in (CX - 320, CX + 320):                                     # bolts
        for dy in (-60, 0, 60):
            d.ellipse([cx - 9, FY + dy - 9, cx + 9, FY + dy + 9], fill=(90, 55, 30))
            d.ellipse([cx - 4, FY + dy - 7, cx + 3, FY + dy - 1], fill=(230, 180, 140))
    return im

def _cork_sprite():
    """Tapered cork, side view with cylindrical shading and grain. Origin = bottom centre."""
    w, h = 2 * CORK_RT + 4, CORK_H + 22
    a = np.zeros((h, w, 4), np.float32)
    cx, top = w / 2, 20
    for y in range(top, top + CORK_H):
        f = (y - top) / CORK_H
        r = CORK_RT + (CORK_RB - CORK_RT) * f
        xs = np.arange(int(cx - r), int(cx + r))
        u = (xs - cx) / r
        shade = 0.4 + 0.6 * np.sqrt(np.clip(1 - u ** 2, 0, 1)) + 0.18 * np.exp(-((u + 0.4) / 0.2) ** 2)
        grain = 1 - 0.28 * (rng0.random(len(xs)) < 0.12)
        a[y, xs, :3] = np.array([196, 150, 98])[None, :] * (shade * grain)[:, None]
        a[y, xs, 3] = 255
    yy, xx = np.mgrid[0:40, 0:w]
    m = ((xx - cx) / CORK_RT) ** 2 + ((yy - top) / 17) ** 2 <= 1
    tex = 1 - 0.3 * (rng0.random(m.shape) < 0.15)
    a[yy[m], xx[m], :3] = np.array([222, 182, 128])[None, :] * tex[m][:, None]
    a[yy[m], xx[m], 3] = 255
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA"), top + CORK_H

BASE = _base()
CORK, CORK_BOTTOM = _cork_sprite()

def paste_cork(img, x, bottom, hidden=0):
    spr = CORK.crop((0, 0, CORK.width, CORK_BOTTOM - hidden)) if hidden else CORK
    img.alpha_composite(spr, (int(x - CORK.width / 2), int(bottom - CORK_BOTTOM)))

def twine(d, x, y):
    d.line([(CX, -10), (x, y)], fill=(120, 95, 60, 255), width=8)
    d.line([(CX, -10), (x, y)], fill=(185, 155, 105, 255), width=4)

def flood(d, level, n, calm):
    xs = np.arange(0, W + 20, 20)
    amp = 3 if calm else 10
    top = [(x, level + amp * math.sin(x / 55 + n * 0.25)) for x in xs]
    d.polygon(top + [(W, H), (0, H)], fill=(70, 135, 205, 140))
    for k in range(1, 5):
        d.line([(x, level + k * 24 + amp * 0.7 * math.sin(x / (45 + 10 * k) + n * 0.3 + k)) for x in xs],
               fill=(235, 245, 255, 150), width=3)

def water_jet(lay, n):
    rng = np.random.default_rng(1000 + n)
    w = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(w)
    for k in range(40):
        ang = math.radians(-90 + rng.uniform(-38, 38))
        L = rng.uniform(320, 620)
        pts = [(CX + math.cos(ang) * L * s, HOLE_Y + math.sin(ang) * L * s + 245 * (L * s / 520) ** 2) for s in np.linspace(0, 1, 18)]
        d.line(pts, fill=(190, 225, 255, int(rng.uniform(110, 200))), width=int(rng.uniform(6, 18)), joint="curve")
    for _ in range(110):
        x = CX + rng.normal(0, 260); y = HOLE_Y + rng.uniform(-420, 480); r = rng.uniform(4, 13)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(170, 215, 255, 200))
        d.ellipse([x - r * 0.5, y - r * 0.6, x - r * 0.1, y - r * 0.2], fill=(255, 255, 255, 230))
    lay.alpha_composite(w.filter(ImageFilter.GaussianBlur(1.2)))

def frame(n):
    ok = (n - N0) % HIT == 0 and n >= N0
    img = BASE.convert("RGBA")
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    if ok:
        g = Image.new("RGBA", (W // 4, H // 4), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse([(CX - 500) // 4, (FY - 520) // 4, (CX + 500) // 4, (FY + 520) // 4], fill=(255, 240, 180, 70))
        lay.alpha_composite(g.filter(ImageFilter.GaussianBlur(30)).resize((W, H))); d = ImageDraw.Draw(lay)
        flood(d, 1560, n, True)
        img.alpha_composite(lay)
        paste_cork(img, CX, HOLE_Y + 45, hidden=38)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        d.arc([CX - 48, HOLE_Y - 14, CX + 48, HOLE_Y + 14], 0, 180, fill=(60, 35, 20, 255), width=6)
        twine(d, CX, HOLE_Y - 125)
        for cx, cy, s, a, col in confetti:
            d.rectangle([cx, cy, cx + s, cy + s * 0.5], fill=col)
        for x, y in ((CX - 300, FY + PR + 40), (CX + 330, FY + PR + 90)):
            d.ellipse([x - 9, y - 14, x + 9, y + 10], fill=(170, 215, 255, 220))
    else:
        flood(d, 1500 + 6 * math.sin(n * 0.2), n, False)
        d.ellipse([CX - 42, HOLE_Y - 13, CX + 42, HOLE_Y + 13], fill=(25, 15, 10, 255))
        d.arc([CX - 46, HOLE_Y - 16, CX + 46, HOLE_Y + 16], 0, 180, fill=(230, 170, 120, 255), width=4)
        water_jet(lay, n); d = ImageDraw.Draw(lay)
        for k in range(0, 360, 24):
            d.arc([CX - 130, HOLE_Y - 190, CX + 130, HOLE_Y + 30], k, k + 10, fill=YEL, width=6)
        x = CX + A * math.sin(2 * math.pi * (n - N0) / (2 * HIT))
        bottom = HOLE_Y - 40
        twine(d, x, bottom - CORK_H)
        img.alpha_composite(lay)
        paste_cork(img, x, bottom)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    chip = f"SEVİYE {LEVEL}"; cw = f_chip.getlength(chip) + 48
    d.rounded_rectangle([CX - cw / 2, 150, CX + cw / 2, 206], 28, outline=YEL, width=4, fill=(0, 0, 0, 120))
    center(d, 158, chip, f_chip, YEL)
    if ok:
        title(d, 240, [("Sel ", WHITE), ("ÖNLENDİ!", GRN)])
        center(d, 360, "Alt kat komşusu sana dua ediyor.", f_sub, (230, 230, 240))
        center(d, 1300, "KURU KURU", f_big, GRN); center(d, 1440, "TESİSATÇI SENSİN", f_small, GRN)
    else:
        title(d, 240, [("Tam anında ", WHITE), ("DURDUR", YEL)])
        center(d, 360, "Tıpayı deliğe tak, evi kurtar", f_sub, (220, 220, 230))
        center(d, 1300, "SU BASIYOR!", f_big, RED); center(d, 1440, "EV GÖLE DÖNÜYOR", f_small, (255, 160, 160))
    footer(d, LEVEL)
    img.alpha_composite(lay)
    return np.asarray(img.convert("RGB"))

def water_sound(sr, seconds, seed=8):
    """Synthesised gushing water: band-limited noise with a slow gurgle."""
    rng = np.random.default_rng(seed)
    n = int(seconds * sr)
    x = rng.standard_normal(n)
    for k in (3, 5, 9):                                 # crude low-pass cascade
        x = np.convolve(x, np.ones(k) / k, mode="same")
    hiss = rng.standard_normal(n) * 0.25
    tt = np.arange(n) / sr
    gurgle = 0.75 + 0.25 * np.sin(2 * np.pi * 3.3 * tt) * np.sin(2 * np.pi * 0.7 * tt)
    out = (x / np.max(np.abs(x)) + 0.15 * hiss) * gurgle
    return out / np.max(np.abs(out))

def mix_audio(beat_wav, out_wav):
    with wave.open(beat_wav) as w:
        sr = w.getframerate()
        beat = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32767
    m = 0.7 * beat + 0.35 * water_sound(sr, len(beat) / sr)[:len(beat)]
    m = m / np.max(np.abs(m)) * 0.9
    with wave.open(out_wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((m * 32767).astype(np.int16).tobytes())

if __name__ == "__main__":
    out = sys.argv[1]
    render(frame, out + ".silent.mp4", "/tmp/beat_tipa.wav")
    mix_audio("/tmp/beat_tipa.wav", "/tmp/tipa_mix.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", out + ".silent.mp4", "-i", "/tmp/tipa_mix.wav", "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], check=True)
    os.remove(out + ".silent.mp4")
