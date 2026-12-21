"""'Tam anında durdur' oyunu, emzik (Seviye 1 tarzı): kurdeleye bağlı emzik sallanır, ağlayan bebeğin
ağzına tam oturduğu kareyi yakalamak gerekir. Ödül (uyuyan bebek) yalnızca o tek karede görünür."""
import math, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from pause_game import W, H, HIT, N0, FPS, CX, A, BG, title, center, f_chip, f_sub, f_small, F, YEL, RED, GRN, WHITE, confetti
from common_reward import footer, render

LEVEL = 3
FACE_Y, FACE_R = 930, 260
MOUTH_Y = FACE_Y + 120
SKIN, SKIN_D = (255, 214, 180), (215, 160, 125)
INK = (60, 35, 25)
TEAR = (120, 200, 255)
f_big = F("Black", 130)

def blob(d, x, y, r, fill, outline=None, width=0):
    d.ellipse([x - r, y - r, x + r, y + r], fill=fill, outline=outline, width=width)

def baby(d, ok, n):
    shake = 0 if ok else math.sin(n * 2.1) * 6
    x, y = CX + shake, FACE_Y
    for s in (-1, 1):                                       # ears
        blob(d, x + s * FACE_R * 0.98, y + 10, 52, SKIN, SKIN_D, 5)
    blob(d, x, y, FACE_R, SKIN, SKIN_D, 6)
    d.arc([x - 40, y - FACE_R - 50, x + 50, y - FACE_R + 50], 100, 330, fill=(120, 80, 40), width=12)   # hair curl
    for s in (-1, 1):                                       # cheeks
        blob(d, x + s * 150, y + 70, 46, (255, 150, 150))
    if ok:   # peacefully asleep
        for s in (-1, 1):
            ex = x + s * 95
            d.arc([ex - 45, y - 40, ex + 45, y + 10], 20, 160, fill=INK, width=10)
    else:    # crying: squeezed eyes, tears, wide open mouth
        for s in (-1, 1):
            ex = x + s * 95
            d.line([(ex - 40, y - 45), (ex + 40, y - 20)] if s < 0 else [(ex + 40, y - 45), (ex - 40, y - 20)], fill=INK, width=11)
            d.line([(ex - 40, y + 5), (ex + 40, y - 20)] if s < 0 else [(ex + 40, y + 5), (ex - 40, y - 20)], fill=INK, width=11)
            k = (n * 9) % 60
            d.polygon([(ex - 14, y + 5), (ex + 14, y + 5), (ex + s * 40, y + 150 + k), (ex + s * 10, y + 150 + k)], fill=TEAR)
            blob(d, ex + s * 25, y + 155 + k, 18, TEAR)
        open_ = 70 + 12 * math.sin(n * 0.9)
        d.ellipse([x - 80, MOUTH_Y - open_ / 2 - 10, x + 80, MOUTH_Y + open_ / 2 + 10], fill=(120, 30, 40), outline=INK, width=6)
        d.ellipse([x - 40, MOUTH_Y + open_ / 2 - 25, x + 40, MOUTH_Y + open_ / 2 + 5], fill=(240, 110, 130))
        for s in (-1, 1):                                   # sound waves
            for k in range(3):
                r = 60 + k * 45
                cx = x + s * (FACE_R + 40)
                d.arc([cx - r, y - r, cx + r, y + r], -40 if s > 0 else 140, 40 if s > 0 else 220, fill=RED, width=9)
    blob(d, x, y + 50, 12, SKIN_D)                          # nose

def pacifier(d, x, y):
    """Front view, centred on (x, y): shield + nipple button + handle ring."""
    d.line([(CX, -10), (x, y - 70)], fill=(230, 120, 170), width=16)        # ribbon from the ceiling
    d.line([(CX, -10), (x, y - 70)], fill=(255, 170, 210), width=8)
    d.ellipse([x - 120, y - 62, x + 120, y + 62], fill=(130, 205, 255), outline=(60, 140, 220), width=7)
    for s in (-1, 1):
        blob(d, x + s * 72, y, 14, (60, 140, 220))                           # air holes
    blob(d, x, y, 34, (255, 235, 200), (220, 180, 120), 5)
    d.ellipse([x - 50, y - 110, x + 50, y - 10], outline=(60, 140, 220), width=16)   # handle ring

def frame(n):
    ok = (n - N0) % HIT == 0 and n >= N0
    beat = min(((n - N0) % (HIT // 2)) / 6, 1)
    img = Image.fromarray(np.clip(BG + (1 - beat) * 14, 0, 255).astype(np.uint8)).convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    if ok:
        g = Image.new("RGBA", (W // 4, H // 4), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse([(CX - 520) // 4, (FACE_Y - 500) // 4, (CX + 520) // 4, (FACE_Y + 650) // 4], fill=GRN + (110,))
        ov.alpha_composite(g.filter(ImageFilter.GaussianBlur(30)).resize((W, H)))
        d = ImageDraw.Draw(ov)
        for cx, cy, s, a, col in confetti:
            d.rectangle([cx, cy, cx + s, cy + s * 0.5], fill=col)
    chip = f"SEVİYE {LEVEL}"
    cw = f_chip.getlength(chip) + 48
    d.rounded_rectangle([CX - cw / 2, 150, CX + cw / 2, 206], 28, outline=YEL, width=4, fill=(0, 0, 0, 120))
    center(d, 158, chip, f_chip, YEL)
    x = CX + A * math.sin(2 * math.pi * (n - N0) / (2 * HIT))
    if ok:
        baby(d, True, n)
        pacifier(d, CX, MOUTH_Y)
        d.text((CX + 190, FACE_Y - 300), "Z", font=F("Black", 70), fill=WHITE)
        d.text((CX + 250, FACE_Y - 370), "z", font=F("Black", 56), fill=WHITE)
        d.text((CX + 295, FACE_Y - 430), "z", font=F("Black", 44), fill=WHITE)
    else:
        baby(d, False, n)
        for k in range(0, 360, 24):                         # dashed target around the mouth
            d.arc([CX - 140, MOUTH_Y - 90, CX + 140, MOUTH_Y + 90], k, k + 10, fill=YEL, width=6)
        pacifier(d, x, MOUTH_Y - 70)
    if ok:
        title(d, 240, [("Bebek ", WHITE), ("SUSTU!", GRN)])
        center(d, 360, "Bütün apartman sana teşekkür ediyor.", f_sub, (230, 230, 240))
        center(d, 1240, "ZZZ...", f_big, GRN)
        center(d, 1400, "BEBEK MIŞIL MIŞIL UYUYOR", f_small, GRN)
    else:
        title(d, 240, [("Tam anında ", WHITE), ("DURDUR", YEL)])
        center(d, 360, "Emziği ver, bebeği sustur", f_sub, (200, 200, 215))
        center(d, 1240, "WAAAAA!", f_big, RED)
        center(d, 1400, "BÜTÜN APARTMAN UYANDI", f_small, (255, 150, 150))
    footer(d, LEVEL)
    img.alpha_composite(ov)
    return np.asarray(img.convert("RGB"))

def baby_cry(sr, seconds, seed=3):
    """Synthesised (royalty-free) baby cry: repeated 'wa-aaah' wails with gasps, additive formant synthesis."""
    rng = np.random.default_rng(seed)
    out = np.zeros(int(seconds * sr), np.float32)
    t0 = 0.05
    while t0 < seconds - 0.4:
        dur = rng.uniform(0.85, 1.25)
        n = int(dur * sr)
        if int(t0 * sr) + n > len(out):
            n = len(out) - int(t0 * sr)
        tt = np.arange(n) / sr
        u = tt / dur
        f0 = 390 + 160 * np.sin(np.pi * np.clip(u * 1.3, 0, 1)) - 40 * u + 9 * np.sin(2 * np.pi * 6.5 * tt)
        f0 *= 1 + 0.01 * rng.standard_normal(n).cumsum() / np.sqrt(np.arange(1, n + 1))
        ph = 2 * np.pi * np.cumsum(f0) / sr
        w = np.clip(u / 0.12, 0, 1)                          # 'w' onset glides into 'aaa'
        F1, F2, F3 = 500 + 600 * w, 900 + 1200 * w, 3800
        sig = np.zeros(n)
        for k in range(1, 22):
            fk = k * f0
            g = sum(a / (1 + ((fk - Fc) / bw) ** 2) for Fc, bw, a in ((F1, 220, 1.0), (F2, 300, 0.7), (F3, 500, 0.25)))
            sig += g * np.sin(k * ph) / k ** 0.6
        nz = np.convolve(rng.standard_normal(n), np.ones(6) / 6, mode="same")
        sig += 0.05 * nz * (0.5 + 0.5 * np.sin(np.pi * u))   # breathiness / roughness
        env = np.clip(tt / 0.06, 0, 1) * np.clip((dur - tt) / 0.18, 0, 1) * (0.8 + 0.2 * np.sin(np.pi * u))
        s0 = int(t0 * sr)
        out[s0:s0 + n] += (sig * env).astype(np.float32)
        t0 += dur + rng.uniform(0.18, 0.32)                  # gasp for breath
    return out / np.max(np.abs(out))

def mix_audio(beat_wav, out_wav):
    import wave
    with wave.open(beat_wav) as w:
        sr = w.getframerate()
        beat = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32767
    cry = baby_cry(sr, len(beat) / sr)
    m = 0.45 * beat + 0.75 * cry[:len(beat)]
    m = m / np.max(np.abs(m)) * 0.9
    with wave.open(out_wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((m * 32767).astype(np.int16).tobytes())

if __name__ == "__main__":
    import subprocess
    out = sys.argv[1]
    render(frame, out + ".silent.mp4", "/tmp/beat_emzik.wav")
    mix_audio("/tmp/beat_emzik.wav", "/tmp/emzik_mix.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", out + ".silent.mp4", "-i", "/tmp/emzik_mix.wav", "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], check=True)
    __import__("os").remove(out + ".silent.mp4")
