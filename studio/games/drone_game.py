"""'Tam anında durdur': gerçekçi 3D drone (Blender ile render edilen sprite'lar, drone3d/build_scene.py).
Drone 120 metrede, pil %1 ve sallanıyor. İple sallanan batarya yuvaya tam oturduğu tek karede drone kurtulur.
Seviye etiketi yok; alt satır yalnızca "Abone Ol Ve Takip Et!".
Kullanım: python drone_game.py SPRITE_DIR OUT.mp4"""
import json, math, os, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from pause_game import W, H, HIT, N0, FPS, CX, A, title, center, f_sub, f_small, F, YEL, RED, GRN, WHITE, confetti
from common_reward import render

SPR = sys.argv[1]
DRONE_Y = 520                                   # sprite top on the 1080x1920 canvas
rng = np.random.default_rng(4)

def sky_plate():
    """Painted sky with soft fractal clouds and a hazy horizon far below."""
    yy = np.linspace(0, 1, H)[:, None]
    top, mid, bot = np.array([40, 95, 170]), np.array([120, 175, 230]), np.array([205, 220, 230])
    col = np.where(yy[..., None] < 0.6, top + (mid - top) * (yy[..., None] / 0.6), mid + (bot - mid) * ((yy[..., None] - 0.6) / 0.4))
    img = np.broadcast_to(col, (H, 1, 3)).repeat(W, 1).astype(np.float32)
    noise = np.zeros((H // 8, W // 8))
    for k, amp in ((40, 1.0), (20, 0.45), (10, 0.2)):
        small = rng.random((H // 8 // k + 2, W // 8 // k + 2))
        noise += amp * np.asarray(Image.fromarray((small * 255).astype(np.uint8)).resize((W // 8, H // 8), Image.BICUBIC)) / 255
    noise = np.asarray(Image.fromarray((np.clip(noise / 1.65, 0, 1) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)) / 255
    cloud = np.clip((noise - 0.55) * 2.4, 0, 1)[..., None] * (0.35 + 0.65 * yy[..., None] ** 0.5)
    img = img * (1 - cloud * 0.85) + 250 * cloud * 0.85
    # distant land at the bottom, very hazy
    land = (yy[..., None] > 0.86)
    img = np.where(land, img * 0.55 + np.array([90, 110, 95]) * 0.45, img)
    img *= 1 - 0.7 * np.clip(1 - np.linspace(0, 1, H) / 0.25, 0, 1)[:, None, None]       # darker top for titles
    img *= 1 - 0.6 * np.clip((np.linspace(0, 1, H) - 0.8) / 0.2, 0, 1)[:, None, None]     # darker bottom for footer
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")

SKY = sky_plate()
EMPTY = Image.open(f"{SPR}/drone_empty.png").convert("RGBA")
FULL = Image.open(f"{SPR}/drone_full.png").convert("RGBA")
BATT = Image.open(f"{SPR}/battery.png").convert("RGBA")
ANC = json.load(open(f"{SPR}/anchors.json"))
BT = ANC["battery_top"]
SX = (W - EMPTY.width) // 2

def shadow_text(d, xy, text, font, fill, anchor="mm"):
    d.text((xy[0] + 3, xy[1] + 4), text, font=font, fill=(0, 0, 0, 160), anchor=anchor)
    d.text(xy, text, font=font, fill=fill, anchor=anchor)

def frame(n):
    ok = (n - N0) % HIT == 0 and n >= N0
    ph = 2 * math.pi * (n - N0) / HIT
    img = SKY.copy()
    # clouds drift slowly (parallax), drone wobbles; everything is exactly level on the reveal frames
    tilt = 0 if ok else 4.5 * math.sin(ph)
    bob = 0 if ok else 16 * math.sin(2 * ph) + 10
    if ok:
        g = Image.new("RGBA", (W // 4, H // 4), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse([(CX - 520) // 4, (DRONE_Y + 100) // 4, (CX + 520) // 4, (DRONE_Y + 900) // 4], fill=GRN + (110,))
        img.alpha_composite(g.filter(ImageFilter.GaussianBlur(30)).resize((W, H)))
        d = ImageDraw.Draw(img)
        for cx, cy, s, a, col in confetti:
            d.rectangle([cx, cy, cx + s, cy + s * 0.5], fill=col)
    sprite = FULL if ok else EMPTY
    if tilt:
        sprite = sprite.rotate(tilt, resample=Image.BICUBIC, center=(sprite.width / 2, BT[1]))
    img.alpha_composite(sprite, (SX, int(DRONE_Y + bob)))
    d = ImageDraw.Draw(img)
    if ok:
        bx, by = CX, DRONE_Y + BT[1]
    else:
        x = A * math.sin(2 * math.pi * (n - N0) / (2 * HIT))
        img.alpha_composite(BATT, (int(SX + x), int(DRONE_Y - 90)))
        d = ImageDraw.Draw(img)
        bx, by = CX + x, DRONE_Y - 90 + BT[1]
        # dashed target over the open bay
        tx, ty = CX, DRONE_Y + bob + ANC["bay"][1]
        for k in range(0, 360, 24):
            d.arc([tx - 120, ty - 95, tx + 120, ty + 35], k, k + 10, fill=YEL, width=6)
    d.line([(CX, -10), (bx, by)], fill=(30, 30, 40), width=12)
    d.line([(CX, -10), (bx, by)], fill=(90, 90, 105), width=6)
    # headline
    if ok:
        title(d, 230, [("Drone ", WHITE), ("DÜŞMEDİ!", GRN)])
        center(d, 350, "120 metreden pilot sensin.", f_sub, (235, 235, 245))
    else:
        title(d, 230, [("Tam anında ", WHITE), ("DURDUR", YEL)])
        center(d, 350, "Bataryayı tak, drone düşmesin", f_sub, (225, 225, 235))
    # telemetry panel
    pan = Image.new("RGBA", (W, H), (0, 0, 0, 0)); pd = ImageDraw.Draw(pan)
    pd.rounded_rectangle([CX - 330, 1330, CX + 330, 1560], 34, fill=(5, 20, 12, 190) if ok else (30, 5, 8, 190),
                         outline=GRN + (255,) if ok else RED + (255,), width=5)
    img.alpha_composite(pan); d = ImageDraw.Draw(img)
    blink = ok or (n // 6) % 2 == 0
    shadow_text(d, (CX, 1410), "%100 BATARYA" if ok else "%1 BATARYA", F("Black", 92), GRN if ok else (RED if blink else (150, 40, 50)))
    shadow_text(d, (CX, 1505), "İRTİFA 120 m  •  SABİT" if ok else f"İRTİFA {120 - (n % 40) * 0.5:.0f} m  •  DÜŞÜYOR!", F("ExtraBold", 40),
                GRN if ok else (255, 160, 160))
    for dy, t, c in ((-250, "Yakaladıysan yorumlara YAKALADIM yaz!", WHITE), (-190, "Abone Ol Ve Takip Et!", YEL)):
        x0 = (W - f_small.getlength(t)) / 2
        d.text((x0 + 3, H + dy + 3), t, font=f_small, fill=(0, 0, 0, 170)); d.text((x0, H + dy), t, font=f_small, fill=c)
    return np.asarray(img.convert("RGB"))

def rotor_buzz(sr, seconds):
    """Synthesised quadcopter buzz: four slightly detuned rotors + air noise."""
    t = np.arange(int(seconds * sr)) / sr
    out = np.zeros_like(t)
    for f0 in (182, 189, 196, 205):
        wob = 1 + 0.02 * np.sin(2 * np.pi * 0.9 * t + f0)
        ph = 2 * np.pi * np.cumsum(f0 * wob) / sr
        for k in range(1, 7):
            out += np.sin(k * ph) / k ** 1.3
    nz = np.convolve(rng.standard_normal(len(t)), np.ones(8) / 8, mode="same")
    out = out / np.max(np.abs(out)) + 0.25 * nz
    return out / np.max(np.abs(out))

def mix_audio(beat_wav, out_wav):
    with wave.open(beat_wav) as w:
        sr = w.getframerate()
        beat = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32767
    m = 0.75 * beat + 0.22 * rotor_buzz(sr, len(beat) / sr)[:len(beat)]
    m = m / np.max(np.abs(m)) * 0.9
    with wave.open(out_wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((m * 32767).astype(np.int16).tobytes())

if __name__ == "__main__":
    out = sys.argv[2]
    render(frame, out + ".silent.mp4", "/tmp/beat_drone.wav")
    mix_audio("/tmp/beat_drone.wav", "/tmp/drone_mix.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", out + ".silent.mp4", "-i", "/tmp/drone_mix.wav", "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], check=True)
    os.remove(out + ".silent.mp4")
