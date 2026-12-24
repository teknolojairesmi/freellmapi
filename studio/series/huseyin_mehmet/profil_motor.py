"""Clean three-quarter motorcycle on a transparent ground, for the profile picture.

Usage: python profil_motor.py <out_dir> --samples 64
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sets3d import *  # noqa: E402,F403

start(1500, 1150)
motorcycle(False, (0.70, 0.02, 0.02), lean=0.06)
world((0.95, 0.88, 0.80), 0.75)
area((-1.5, -4, 4), (0, 0, 0.5), 2.5, 380)
area((3.5, -2.5, 1.6), (0.4, 0, 0.6), 1.2, 160, (1.0, 0.9, 0.75))
area((0, 3, 2.5), (0, 0, 0.7), 1.5, 260, (0.6, 0.8, 1.0))
camera((1.75, -3.35, 0.98), (0.0, 0, 0.56), 50)
render(OUT / "motor-profil.png", True)
