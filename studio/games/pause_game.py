"""'Tam anında durdur' oyunu: USB-C kablo sallanır, izleyici fişin porta tam oturduğu kareyi yakalamaya çalışır.
Ödül yalnızca o tek karede görünür."""
import math, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
from studio.render_tech import font_path

W, H, FPS = 1080, 1920, 30
HIT = 26                     # frames between two perfect moments
N0 = 13                      # first perfect frame
TOTAL = N0 + HIT * 9 + 13    # ~8.6 s, loops cleanly
CX, PORT_Y = W // 2, 960
A = 300                      # swing amplitude (px)

F = lambda w, s: ImageFont.truetype(font_path(w), s)
f_chip, f_title, f_sub, f_small, f_big = F("Bold", 34), F("Black", 92), F("Bold", 44), F("Bold", 40), F("Black", 120)
YEL, RED, GRN, WHITE = (255, 196, 0), (255, 70, 70), (40, 230, 120), (255, 255, 255)

def center(d, y, text, font, fill):
    d.text(((W - font.getlength(text)) / 2, y), text, font=font, fill=fill)

def title(d, y, parts):
    total = sum(f_title.getlength(p) for p, _ in parts)
    x = (W - total) / 2
    for p, c in parts:
        d.text((x + 4, y + 6), p, font=f_title, fill=(0, 0, 0, 160))
        d.text((x, y), p, font=f_title, fill=c)
        x += f_title.getlength(p)

rng = np.random.default_rng(7)
y = np.linspace(0, 1, H)[:, None, None]
BG = (np.array([18, 14, 44]) * (1 - y) + np.array([4, 4, 14]) * y) * np.ones((H, W, 3))
for gx in range(0, W, 90):
    BG[:, gx:gx + 2] += 10
for gy in range(0, H, 90):
    BG[gy:gy + 2] += 10
confetti = [(rng.uniform(0, W), rng.uniform(440, 1640), rng.uniform(10, 22), rng.uniform(0, 3.14),
             [YEL, GRN, (120, 160, 255), (255, 90, 200)][i % 4]) for i in range(140)]

def plug(d, x, top, ok):
    # cable from the ceiling
    d.line([(CX, 0), (x, top)], fill=(30, 30, 40), width=16)
    d.line([(CX, 0), (x, top)], fill=(70, 70, 90), width=10)
    # body
    d.rounded_rectangle([x - 46, top, x + 46, top + 150], 22, fill=(235, 235, 245), outline=(40, 40, 55), width=6)
    d.rectangle([x - 30, top + 40, x + 30, top + 48], fill=(180, 180, 195))
    d.rectangle([x - 30, top + 60, x + 30, top + 68], fill=(180, 180, 195))
    # USB-C tip
    d.rounded_rectangle([x - 30, top + 150, x + 30, top + 200], 14, fill=(200, 200, 215), outline=(40, 40, 55), width=5)

def frame(n):
    ok = (n - N0) % HIT == 0 and n >= N0
    t = n / FPS
    beat = min(((n - N0) % (HIT // 2)) / 6, 1)            # kick pulse
    img = Image.fromarray(np.clip(BG + (1 - beat) * 14, 0, 255).astype(np.uint8)).convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    if ok:   # reward glow
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse([CX - 520, PORT_Y - 420, CX + 520, PORT_Y + 620], fill=GRN + (110,))
        ov.alpha_composite(g.filter(ImageFilter.GaussianBlur(120)))
    # header
    chip = "SEVİYE 1"
    cw = f_chip.getlength(chip) + 48
    d.rounded_rectangle([CX - cw / 2, 150, CX + cw / 2, 206], 28, outline=YEL, width=4, fill=(0, 0, 0, 120))
    center(d, 158, chip, f_chip, YEL)
    if ok:
        title(d, 240, [("Telefonu ", WHITE), ("KURTARDIN!", GRN)])
        center(d, 360, "Odaklanınca her şeyi yakalarsın.", f_sub, (230, 230, 240))
    else:
        title(d, 240, [("Tam anında ", WHITE), ("DURDUR", YEL)])
        center(d, 360, "Kabloyu tak, telefonu kurtar", f_sub, (200, 200, 215))
    # phone
    if ok:
        for cx, cy, s, a, col in confetti:
            d.rectangle([cx, cy, cx + s, cy + s * 0.5], fill=col)
    px0, px1, py0, py1 = CX - 250, CX + 250, PORT_Y, PORT_Y + 640
    d.rounded_rectangle([px0 - 14, py0 - 14, px1 + 14, py1 + 14], 80, fill=(20, 20, 28))
    d.rounded_rectangle([px0, py0, px1, py1], 66, fill=(10, 40, 24) if ok else (24, 10, 14))
    d.rounded_rectangle([CX - 60, py0 - 20, CX + 60, py0 + 6], 10, fill=(10, 10, 14))   # port
    # battery icon
    bx0, by0 = CX - 150, py0 + 150
    d.rounded_rectangle([bx0, by0, bx0 + 300, by0 + 150], 26, outline=WHITE, width=10)
    d.rectangle([bx0 + 300, by0 + 45, bx0 + 324, by0 + 105], fill=WHITE)
    lvl = 268 if ok else 18
    d.rounded_rectangle([bx0 + 16, by0 + 16, bx0 + 16 + lvl, by0 + 134], 14, fill=GRN if ok else RED)
    center(d, by0 + 200, "%100" if ok else "%1", f_big, GRN if ok else RED)
    center(d, by0 + 350, "ŞARJ OLUYOR" if ok else "PİL BİTMEK ÜZERE", f_small, GRN if ok else (255, 150, 150))
    if not ok and int(t * 4) % 2 == 0:
        d.rounded_rectangle([bx0, by0, bx0 + 300, by0 + 150], 26, outline=RED, width=10)
    # target outline (dashed plug shape)
    for k in range(0, 200, 22):   # dashed outline right above the port: where the plug must land
        d.line([(CX - 54, PORT_Y - 200 + k), (CX - 54, PORT_Y - 200 + k + 11)], fill=YEL, width=5)
        d.line([(CX + 54, PORT_Y - 200 + k), (CX + 54, PORT_Y - 200 + k + 11)], fill=YEL, width=5)
    for k in range(0, 108, 22):
        d.line([(CX - 54 + k, PORT_Y - 200), (CX - 54 + k + 11, PORT_Y - 200)], fill=YEL, width=5)
    # swinging plug: exactly centred only on the perfect frames
    x = CX + A * math.sin(2 * math.pi * (n - N0) / (2 * HIT))
    plug(d, x, PORT_Y - 200 if ok else PORT_Y - 240, ok)   # on the perfect frame the tip sits in the port
    # footer
    center(d, H - 230, "Yakaladıysan yorumlara YAKALADIM yaz!", f_small, WHITE)
    center(d, H - 170, "Takip et, Seviye 2 geliyor", f_small, YEL)
    img.alpha_composite(ov)
    return np.asarray(img.convert("RGB"))

def audio(path):
    sr = 48000
    n = int(TOTAL / FPS * sr) + sr
    out = np.zeros(n, np.float32)
    def kick():
        tt = np.arange(int(0.25 * sr)) / sr
        f = 50 + 110 * np.exp(-tt * 30)
        return np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-tt * 9)
    def hat():
        tt = np.arange(int(0.05 * sr)) / sr
        return rng.normal(0, 1, len(tt)) * np.exp(-tt * 80) * 0.25
    k, h = kick(), hat()
    step = HIT / 2 / FPS
    i = 0
    while True:
        s = int((N0 / FPS + i * step) * sr)
        if s >= n - len(k):
            break
        out[s:s + len(k)] += k * (1.0 if i % 2 == 0 else 0.7)
        hs = s + int(step / 2 * sr)
        if hs < n - len(h):
            out[hs:hs + len(h)] += h
        i += 1
    # soft bass pad
    tt = np.arange(n) / sr
    out += 0.08 * np.sin(2 * np.pi * 55 * tt) * (0.6 + 0.4 * np.sin(2 * np.pi * tt / (HIT / FPS)))
    out = out / np.max(np.abs(out)) * 0.9
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((out * 32767).astype(np.int16).tobytes())

if __name__ == "__main__":
    out = sys.argv[1]
    audio("/tmp/beat.wav")
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", "/tmp/beat.wav", "-c:v", "libx264", "-crf", "18",
                          "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
                          "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    for n in range(TOTAL):
        p.stdin.write(frame(n).tobytes())
    p.stdin.close(); p.wait()
    Image.fromarray(frame(N0 + HIT)).save("/tmp/hit.png")
    Image.fromarray(frame(N0 + HIT + 7)).save("/tmp/miss.png")
