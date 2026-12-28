#!/usr/bin/env python3
"""Draw every file with the workspace's audio_capture/plot.py into tools/shots/audio/.

    /home/brad/gh/pydevices/.toolbox/bin/python slingshot_moon/tools/plot_all.py

Each PNG shows the whole waveform, a spectrogram (0 to 8 kHz) and a 40 ms zoom. Then plot_theme.py
draws the theme's sections and its loop join. The plotter is the PyDevices workspace's
`.toolbox/scripts/audio_capture/plot.py`; give its path as the first argument if it lives
elsewhere.
"""

import glob
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PLOT = sys.argv[1] if len(sys.argv) > 1 else "/home/brad/gh/pydevices/.toolbox/scripts/audio_capture/plot.py"
OUT = os.path.join(HERE, "shots", "audio")


def main():
    files = sorted(glob.glob(os.path.join(ROOT, "sounds", "*.wav")))
    files.append(os.path.join(ROOT, "music", "theme.wav"))
    files.append(os.path.join(ROOT, "music", "alt", "theme_22k_mono.wav"))
    files.append(os.path.join(OUT, "mix_demo.wav"))
    for path in files:
        name = os.path.splitext(os.path.basename(path))[0]
        subprocess.run([sys.executable, PLOT, path, "--out", os.path.join(OUT, name + ".png")],
                       check=True, stdout=subprocess.DEVNULL)
    subprocess.run([sys.executable, os.path.join(HERE, "plot_theme.py")], check=True)


if __name__ == "__main__":
    main()
