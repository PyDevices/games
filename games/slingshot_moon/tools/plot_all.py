#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
"""Plot every sound and the theme into tools/shots/audio/.

    python games/slingshot_moon/tools/plot_all.py PLOTTER

PLOTTER is a script run as `PLOTTER WAV --out PNG`; the PNGs here show the whole waveform, a
spectrogram (0 to 8 kHz) and a 40 ms zoom. Then plot_theme.py draws the theme's sections and its
loop join.
"""

import glob
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if len(sys.argv) != 2:
    sys.exit("usage: plot_all.py PLOTTER")
PLOT = sys.argv[1]
OUT = os.path.join(HERE, "shots", "audio")


def main():
    os.makedirs(OUT, exist_ok=True)
    files = sorted(glob.glob(os.path.join(ROOT, "sounds", "*.wav")))
    files.append(os.path.join(ROOT, "music", "alt", "theme.wav"))
    files.append(os.path.join(ROOT, "music", "alt", "theme_22k_mono.wav"))
    files.append(os.path.join(OUT, "mix_demo.wav"))
    for path in files:
        name = os.path.splitext(os.path.basename(path))[0]
        subprocess.run([sys.executable, PLOT, path, "--out", os.path.join(OUT, name + ".png")],
                       check=True, stdout=subprocess.DEVNULL)
    subprocess.run([sys.executable, os.path.join(HERE, "plot_theme.py")], check=True)


if __name__ == "__main__":
    main()
