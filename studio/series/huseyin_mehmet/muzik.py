"""Original score of MOTORCULAR, played by recorded instruments (free General MIDI sound font).

A small sitcom band: nylon guitar, upright bass, brushes, clarinet, accordion, pizzicato
strings. One tempo runs through the whole film; the scenes only change who is playing.
Needs: fluidsynth, a General MIDI .sf2 (Debian: fluid-soundfont-gm, MIT licence), mido.
"""
from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

import mido
import numpy as np

BPM = 114
BEAT = 60 / BPM
SWING = 0.62  # where the off-beat eighth falls
FONTS = [os.environ.get("SOUNDFONT", ""), "/usr/share/sounds/sf2/MuseScore_General_Full.sf2", "/usr/share/sounds/sf2/MuseScore_General.sf2",
         "/usr/share/sounds/sf2/FluidR3_GM.sf2"]
CH = {"guitar": (0, 24, 78, 40), "bass": (1, 32, 100, 64), "clarinet": (2, 71, 88, 78), "accordion": (3, 21, 60, 30), "pizz": (4, 45, 96, 52),
      "whistle": (5, 78, 56, 84), "bassoon": (6, 70, 88, 50), "strings": (7, 44, 80, 64), "glock": (8, 9, 74, 90), "trumpet": (10, 59, 80, 44),
      "low": (11, 48, 84, 64), "timp": (12, 47, 100, 64)}
NOTE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}

# 16 bars, G major; every token is an eighth: note, "-" hold, "." rest
THEME = [
    (". D5 E5 D5 B4 - G4 -", "G"), (". B4 C5 B4 G#4 - E4 -", "E7"), (". A4 B4 A4 C5 - E5 -", "Am"), ("D5 - C5 A4 F#4 - . .", "D7"),
    (". D5 E5 D5 B4 - G4 -", "G"), (". E5 F5 E5 D5 - B4 -", "E7"), ("C5 - E5 - D5 C5 A4 F#4", "Am D7"), ("G4 - - - . . D5 D#5", "G"),
    ("E5 - - D5 E5 - G5 -", "C"), ("E5 - - C#5 E5 - G5 -", "C#o"), ("D5 - - B4 D5 - G5 -", "G"), (". B4 D5 E5 G#5 - E5 -", "E7"),
    ("A5 - G5 E5 C5 - A4 -", "Am"), (". F#4 A4 C5 E5 - D5 -", "D7"), ("G5 - D5 B4 G4 - D5 -", "G"), ("G4 - . . D5 D#5 E5 F#5", "G D7")]
SNEAK = [("E4 . G4 . B4 . A#4 .", "Em"), ("A4 . G4 . F#4 . E4 .", "Em"), ("C5 . B4 . G4 . E4 .", "C"), ("D#4 . F#4 . B4 . . .", "B7"),
         ("E4 . G4 . B4 . E5 .", "Em"), ("D5 . B4 . G4 . E4 .", "Em"), ("F#4 . A4 . C5 . B4 .", "F#o"), ("E4 . . B3 E4 . . .", "Em")]
CHORDS = {"G": [43, (55, 59, 62, 67)], "E7": [40, (56, 59, 62, 64)], "Am": [45, (57, 60, 64, 67)], "D7": [38, (57, 60, 62, 66)], "C": [36, (55, 60, 64, 67)],
          "C#o": [37, (55, 58, 61, 64)], "Em": [40, (55, 59, 64, 67)], "B7": [35, (57, 59, 63, 66)], "F#o": [42, (57, 60, 64, 66)]}


def pitch(s: str) -> int:
    return 12 * (int(s[-1]) + 1) + NOTE[s[0]] + ("#" in s)


class Score:
    def __init__(self):
        self.ev: list[tuple[float, int, mido.Message]] = []
        self.rng = np.random.default_rng(11)

    def note(self, who: str, t: float, d: float, p: int, v: float):
        ch = 9 if who == "drums" else CH[who][0]
        t = max(0.0, t + float(self.rng.normal(0, 0.006)))
        v = int(np.clip(v + self.rng.normal(0, 5), 8, 122))
        self.ev.append((t, 1, mido.Message("note_on", channel=ch, note=p, velocity=v)))
        self.ev.append((t + max(0.05, d), 0, mido.Message("note_off", channel=ch, note=p, velocity=0)))

    def line(self, who: str, t0: float, bar: str, v: float, up=0, short=False, beats=(0, 4)):
        tok = bar.split()
        i = 0
        while i < 8:
            if tok[i] in ".-":
                i += 1
                continue
            j = i + 1
            while j < 8 and tok[j] == "-":
                j += 1
            at = lambda k: (k // 2 + (SWING if k % 2 else 0)) * BEAT  # noqa: E731
            if beats[0] <= i / 2 < beats[1]:
                d = (at(j) if j < 8 else 4 * BEAT) - at(i)
                self.note(who, t0 + at(i), 0.13 if short else d * 0.92, pitch(tok[i]) + up, v + (8 if i % 4 == 0 else 0))
            i = j

    def write(self, path: str):
        mid = mido.MidiFile(ticks_per_beat=960)
        tr = mido.MidiTrack()
        mid.tracks.append(tr)
        tr.append(mido.MetaMessage("set_tempo", tempo=500000))
        for ch, prog, vol, pan in CH.values():
            tr += [mido.Message("program_change", channel=ch, program=prog), mido.Message("control_change", channel=ch, control=7, value=vol),
                   mido.Message("control_change", channel=ch, control=10, value=pan), mido.Message("control_change", channel=ch, control=91, value=46)]
        tr += [mido.Message("program_change", channel=9, program=40), mido.Message("control_change", channel=9, control=7, value=88),
               mido.Message("control_change", channel=9, control=91, value=40)]
        last = 0
        for t, _, m in sorted(self.ev, key=lambda e: (e[0], e[1])):
            tick = round(t * 1920)
            tr.append(m.copy(time=tick - last))
            last = tick
        mid.save(path)


def bar_of(s: Score, mood: str, t: float, n: int, beats=(0, 4)):
    """One bar of the band; n counts bars since the mood began."""
    b0, b1 = beats
    on = lambda b: b0 <= b < b1  # noqa: E731
    at = lambda b: t + (int(b) + (SWING if b % 1 else 0)) * BEAT  # noqa: E731
    sneak = mood in ("sneak", "office")
    book = SNEAK if sneak else THEME
    mel, names = book[n % len(book)]
    names = names.split()
    full = mood in ("theme", "party")
    for b in range(4):
        if not on(b):
            continue
        root, tones = CHORDS[names[-1] if b >= 2 else names[0]]
        if sneak:
            if b % 2 == 0:
                s.note("bass", at(b), 0.22, root, 78)
                if mood == "office":
                    s.note("bassoon", at(b), 0.2, root + 12, 72)
            s.note("pizz", at(b + 0.5), 0.12, tones[1 + b % 2], 44)
            s.note("pizz", at(b + 0.5), 0.12, tones[3], 40)
            if b % 2 and mood == "sneak":
                s.note("drums", at(b), 0.1, 37, 46)
            s.note("drums", at(b), 0.1, 42, 26)
            continue
        # bass: root and fifth, walking up at the end of a phrase
        step = 6 if "o" in names[0 if b < 2 else -1] else 7
        fifth = root + step if root < 43 else root + step - 12
        if b % 2 == 0 or full:
            s.note("bass", at(b), BEAT * 0.8, (root, tones[1] - 12, fifth, root)[b], 92 if b % 2 == 0 else 72)
        # guitar: "la pompe", short strums on 2 and 4
        strong = b % 2 == 1
        for k, p in enumerate(tones):
            s.note("guitar", at(b) + k * 0.011, 0.16 if strong else 0.30, p, (74 if full else 60) if strong else (50 if full else 42))
        if full or b % 2 == 0:
            for k, p in enumerate(reversed(tones[1:])):
                s.note("guitar", at(b + 0.5) + k * 0.009, 0.10, p, 38 if full else 30)
        # brushes
        if mood != "soft":
            s.note("drums", at(b), 0.2, 36, 66 if b % 2 == 0 else 20)
            s.note("drums", at(b), 0.2, 40 if strong else 38, (62 if full else 44) if strong else 26)
            s.note("drums", at(b + 0.5), 0.1, 42, 40 if full else 28)
            if full:
                s.note("drums", at(b), 0.2, 51, 46)
    if full:
        s.line("clarinet", t, mel, 88, beats=beats)
        if n % 16 >= 8 or mood == "party":
            s.line("whistle", t, mel, 74, up=12, beats=beats)
        if mood == "party":
            s.line("trumpet", t, mel, 60, beats=beats)
            for b in (1, 3):
                if on(b):
                    s.note("drums", at(b), 0.2, 39, 58)
        if on(0):
            for p in CHORDS[names[0]][1][:3]:
                s.note("accordion", t, BEAT * min(4, b1) * 0.95, p + 12, 52)
    elif sneak:
        s.line("pizz", t, mel, 84 if mood == "sneak" else 66, short=True, beats=beats)
        if n % 4 == 3 and on(2):
            s.note("clarinet", at(2), BEAT * 1.6, 59, 56)
    elif n % 4 == 3 and on(2):  # small answer between the lines
        for q, p in enumerate((67, 71, 74)):
            s.note("pizz", at(2 + q * 0.5), 0.12, p, 58)


def compose(sections: list[tuple[float, float, str]], hits: list[tuple[float, str]], out_sec: float) -> np.ndarray:
    """sections: (start, end, mood) in seconds; the change happens on the nearest beat. Returns stereo 48 kHz."""
    s = Score()
    for a, b, mood in sections:
        i, j = round(a / BEAT), round(b / BEAT)
        n = 0
        while i < j:
            size = min(4, j - i)
            bar_of(s, mood, i * BEAT, n, (0, size))
            i += 4
            n += 1
    for t, kind in hits:
        if kind == "button":  # the band ends the phrase together
            for who, ps, v in (("bass", (43, 31), 104), ("guitar", (55, 59, 62, 67), 92), ("clarinet", (79,), 88), ("pizz", (67, 71, 74), 90), ("glock", (91,), 60)):
                for p in ps:
                    s.note(who, t, 0.35, p, v)
            s.note("drums", t, 0.3, 36, 90)
            s.note("drums", t, 0.6, 49, 62)
        elif kind == "rise":  # nervous strings climb for two seconds
            for k in range(8):
                for p in (52, 58):
                    s.note("strings", t + k * 0.28, 0.33, p + k, 52 + k * 6)
        elif kind == "stab":
            for p in (28, 40, 46, 52):
                s.note("low", t, 0.45, p, 106)
            for p in (52, 58, 64):
                s.note("trumpet", t, 0.32, p, 100)
            s.note("timp", t, 0.8, 40, 112)
        elif kind == "idea":
            for q, p in enumerate((79, 83, 86, 91)):
                s.note("glock", t + q * 0.07, 0.7, p, 84)
        elif kind == "sad":  # muted trumpet falls down the stairs
            for q, p in enumerate((62, 61, 60, 59)):
                s.note("trumpet", t + q * 0.42, 0.40 if q < 3 else 1.1, p, 92)
    font = next(f for f in FONTS if f and Path(f).exists())
    with tempfile.TemporaryDirectory() as d:
        s.write(f"{d}/m.mid")
        subprocess.run(["fluidsynth", "-ni", "-q", "-g", "0.7", "-r", "48000", "-o", "synth.reverb.room-size=0.42", "-o", "synth.reverb.damp=0.35", "-o",
                        "synth.reverb.width=0.8", "-o", "synth.reverb.level=0.55", "-o", "synth.chorus.active=0", "-T", "raw", "-O", "float", "-F", f"{d}/m.raw",
                        font, f"{d}/m.mid"], check=True, stdout=subprocess.DEVNULL)
        x = np.fromfile(f"{d}/m.raw", np.float32).reshape(-1, 2)
    n = int(out_sec * 48000)
    x = np.pad(x, ((0, max(0, n - len(x))), (0, 0)))[:n]
    return x


if __name__ == "__main__":
    import sys
    y = compose([(0, 34, "theme"), (34, 42, "talk"), (42, 50, "sneak"), (50, 54, "office"), (54, 62, "party")], [(62.1, "button")], 66)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", "48000", "-ac", "2", "-i", "-", sys.argv[1]], input=(y / np.abs(y).max() * 0.8).tobytes(), check=True)
