"""'Tam anında durdur': gerçekçi 3D drone (Blender ile render edilen sprite'lar, drone3d/build_scene.py).
Drone 120 metrede, pil %1 ve sallanıyor. İple sallanan batarya yuvaya tam oturduğu tek karede drone kurtulur.
Seviye etiketi yok; alt satır yalnızca "Abone Ol Ve Takip Et!".
Kullanım: python drone_game.py SPRITE_DIR OUT.mp4"""
import json, math, os, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from pause_game import TOTAL, W, H, HIT, N0, FPS, CX, A, title, center, f_sub, f_small, F, YEL, RED, GRN, WHITE, confetti
from common_reward import render

SPR = sys.argv[1]
DRONE_Y = 520                                   # sprite top on the 1080x1920 canvas
rng = np.random.default_rng(4)

EXTRA = 900                                     # extra cloud rows below the screen for the falling scroll

def sky_layers():
    """Fixed sky gradient (with hazy land and darker title/footer bands) + a tall cloud alpha map that scrolls."""
    yy = np.linspace(0, 1, H)[:, None]
    top, mid, bot = np.array([40, 95, 170]), np.array([120, 175, 230]), np.array([205, 220, 230])
    col = np.where(yy[..., None] < 0.6, top + (mid - top) * (yy[..., None] / 0.6), mid + (bot - mid) * ((yy[..., None] - 0.6) / 0.4))
    base = np.broadcast_to(col, (H, 1, 3)).repeat(W, 1).astype(np.float32)
    base = np.where(yy[..., None] > 0.86, base * 0.55 + np.array([90, 110, 95]) * 0.45, base)
    dark = (1 - 0.7 * np.clip(1 - np.linspace(0, 1, H) / 0.25, 0, 1)) * (1 - 0.6 * np.clip((np.linspace(0, 1, H) - 0.8) / 0.2, 0, 1))
    HH = H + EXTRA
    noise = np.zeros((HH // 8, W // 8))
    for k, amp in ((40, 1.0), (20, 0.45), (10, 0.2)):
        small = rng.random((HH // 8 // k + 2, W // 8 // k + 2))
        noise += amp * np.asarray(Image.fromarray((small * 255).astype(np.uint8)).resize((W // 8, HH // 8), Image.BICUBIC)) / 255
    noise = np.asarray(Image.fromarray((np.clip(noise / 1.65, 0, 1) * 255).astype(np.uint8)).resize((W, HH), Image.BICUBIC)) / 255
    cloud = np.clip((noise - 0.55) * 2.4, 0, 1) * 0.85
    sharp = Image.fromarray((cloud * 255).astype(np.uint8))
    blur = sharp.resize((W // 4, HH // 4)).filter(ImageFilter.BoxBlur(0)).resize((W, HH))
    blur = np.asarray(blur.resize((W, HH // 12)).resize((W, HH), Image.BILINEAR))     # vertical streak = falling motion blur
    return base, dark[:, None, None].astype(np.float32), np.asarray(sharp), blur

BASE, DARK, CLOUD, CLOUD_FALL = sky_layers()
BASE_D = BASE * DARK; WHITE_D = 250 * DARK
CLOUD_W = (0.35 + 0.65 * np.linspace(0, 1, H) ** 0.5)[:, None, None].astype(np.float32)

def sky(offset, falling):
    m = CLOUD_FALL if falling else CLOUD
    a = m[offset:offset + H, :, None].astype(np.float32) / 255 * CLOUD_W
    return Image.fromarray((BASE_D * (1 - a) + WHITE_D * a).astype(np.uint8)).convert("RGBA")

PHASES = 8
EMPTY = [Image.open(f"{SPR}/drone_empty_{p}.png").convert("RGBA") for p in range(PHASES)]
FULL = [Image.open(f"{SPR}/drone_full_{p}.png").convert("RGBA") for p in range(PHASES)]
BATT = Image.open(f"{SPR}/battery.png").convert("RGBA")
ANC = json.load(open(f"{SPR}/anchors.json"))
BT = ANC["battery_top"]
SX = (W - EMPTY[0].width) // 2

def shadow_text(d, xy, text, font, fill, anchor="mm"):
    d.text((xy[0] + 3, xy[1] + 4), text, font=font, fill=(0, 0, 0, 160), anchor=anchor)
    d.text(xy, text, font=font, fill=fill, anchor=anchor)

def title_fit(d, y, parts, size=84):
    f = F("Black", size); x = (W - sum(f.getlength(p) for p, _ in parts)) / 2
    for p, c in parts:
        d.text((x + 4, y + 6), p, font=f, fill=(0, 0, 0, 160)); d.text((x, y), p, font=f, fill=c); x += f.getlength(p)

def frame(n):
    ok = (n - N0) % HIT == 0 and n >= N0
    ph = 2 * math.pi * (n - N0) / HIT
    # clouds rush upward (the drone is falling) and snap back to their normal place on the reveal frame
    since = (n - N0) % HIT if n >= N0 else n + (HIT - N0)
    img = sky(0 if ok else min(EXTRA, int(16 * since + 0.6 * since * since)), not ok)
    tilt = 0 if ok else 4.5 * math.sin(ph)
    bob = 0 if ok else 16 * math.sin(2 * ph) + 10
    if ok:
        g = Image.new("RGBA", (W // 4, H // 4), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse([(CX - 520) // 4, (DRONE_Y + 100) // 4, (CX + 520) // 4, (DRONE_Y + 900) // 4], fill=GRN + (110,))
        img.alpha_composite(g.filter(ImageFilter.GaussianBlur(30)).resize((W, H)))
        d = ImageDraw.Draw(img)
        for cx, cy, s, a, col in confetti:
            d.rectangle([cx, cy, cx + s, cy + s * 0.5], fill=col)
    sprite = (FULL if ok else EMPTY)[n % PHASES]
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
        center(d, 350, "SÜPER PİLOT! BATARYA YERİNDE!", F("Black", 58), GRN)
    else:
        title_fit(d, 230, [("TAM ORTADA ", WHITE), ("DURDUR!", YEL)])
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

def music(sr, seconds):
    """Original synthwave track, 138 BPM (one beat = 13 frames, so every reveal frame lands on a beat).
    A minor: Am - F - C - G, sidechained saw pad, 16th arpeggio, kick/clap/hats, chime on each reveal frame."""
    n = int(seconds * sr); t = np.arange(n) / sr
    beat = (HIT / 2) / FPS; bar = 4 * beat; t0 = N0 / FPS
    L = np.zeros(n); R = np.zeros(n)
    def put(buf, start, sig, g=1.0):
        s0 = int(start * sr)
        if 0 <= s0 < n:
            e = min(n, s0 + len(sig)); buf[s0:e] += g * sig[:e - s0]
    def saw(f, dur, det=0.0):
        tt = np.arange(int(dur * sr)) / sr
        return sum(2 * ((tt * f * (1 + d) + ph) % 1) - 1 for d, ph in ((0, 0), (det, .3), (-det, .6))) / 3
    def lowpass(x, k):
        return np.convolve(x, np.ones(k) / k, mode="same")
    chords = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]          # Am F C G (midi)
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    tt = np.arange(int(0.3 * sr)) / sr
    kick = np.sin(2 * np.pi * np.cumsum(45 + 120 * np.exp(-tt * 35)) / sr) * np.exp(-tt * 8)
    clap = lowpass(rng.standard_normal(int(0.18 * sr)), 3) * np.exp(-np.arange(int(0.18 * sr)) / sr * 22) * 0.5
    hat = np.diff(rng.standard_normal(int(0.09 * sr)), prepend=0) * np.exp(-np.arange(int(0.09 * sr)) / sr * 45) * 0.18
    side = np.ones(n)                                                               # sidechain envelope
    k = 0
    while t0 - 4 * beat + k * beat < seconds:
        st = t0 - 4 * beat + k * beat
        if st >= 0:
            put(L, st, kick); put(R, st, kick)
            s0 = int(st * sr); e = min(n, s0 + int(0.3 * sr))
            side[s0:e] = np.minimum(side[s0:e], 1 - 0.75 * np.exp(-np.arange(e - s0) / sr * 9))
            if k % 2 == 1: put(L, st, clap, .9); put(R, st, clap, .9)
            put(L, st + beat / 2, hat, 1.0); put(R, st + beat / 2, hat, 0.7)
        k += 1
    pad = np.zeros(n); bassl = np.zeros(n); arp = np.zeros(n)
    for b in range(-1, int(seconds / bar) + 2):
        st = t0 - 4 * beat + b * bar
        ch = chords[b % 4]
        sig = sum(saw(hz(m), bar, 0.006) for m in ch) / 3
        sig = lowpass(sig, 18) * np.minimum(1, np.arange(len(sig)) / (0.05 * sr))
        put(pad, st, sig)
        for e8 in range(8):                                                        # 8th-note octave bass
            m = ch[0] - 24 + (12 if e8 % 2 else 0)
            put(bassl, st + e8 * beat / 2, lowpass(saw(hz(m), beat / 2 * 0.9), 6) * np.exp(-np.arange(int(beat / 2 * 0.9 * sr)) / sr * 5))
        notes = [ch[0] + 12, ch[1] + 12, ch[2] + 12, ch[1] + 24]
        for s16 in range(16):
            tn = np.arange(int(beat / 4 * sr)) / sr
            f = hz(notes[s16 % 4])
            pl = (np.sin(2 * np.pi * f * tn) + 0.4 * np.sin(4 * np.pi * f * tn)) * np.exp(-tn * 18)
            put(arp, st + s16 * beat / 4, pl)
    pad *= side; bassl *= side
    L += 0.32 * pad + 0.5 * bassl + 0.22 * arp; R += 0.32 * np.roll(pad, int(0.012 * sr)) + 0.5 * bassl + 0.22 * np.roll(arp, int(beat / 4 * sr * 0.75))
    tc = np.arange(int(1.2 * sr)) / sr                                              # reveal chime
    chime = sum(np.sin(2 * np.pi * hz(m) * tc) * np.exp(-tc * 4) for m in (81, 88, 93)) / 3
    for i in range(10):
        put(L, (N0 + i * HIT) / FPS, chime, .35); put(R, (N0 + i * HIT) / FPS, chime, .35)
    return np.stack([L, R], 1)

def mix_audio(_beat_wav, out_wav, seconds=TOTAL / FPS + 0.3):
    sr = 48000
    m = music(sr, seconds)
    buzz = rotor_buzz(sr, seconds)[:len(m)]
    m = m / np.max(np.abs(m)) + 0.10 * buzz[:, None]
    m = m / np.max(np.abs(m)) * 0.9
    with wave.open(out_wav, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((m * 32767).astype(np.int16).tobytes())

if __name__ == "__main__":
    out = sys.argv[2]
    render(frame, out + ".silent.mp4", "/tmp/beat_drone.wav")
    mix_audio("/tmp/beat_drone.wav", "/tmp/drone_mix.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", out + ".silent.mp4", "-i", "/tmp/drone_mix.wav", "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], check=True)
    os.remove(out + ".silent.mp4")
