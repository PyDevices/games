#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
"""Mix 20 s of the theme with a plausible run of effects into tools/shots/audio/mix_demo.wav.

It is the delivered files mixed the way gamekit's mixer adds them (a sum of 16-bit samples,
music and every effect at full level), so it shows whether a busy moment clips. The run: a title
blip, a first catch with its gathering of stardust, a flung release, a chain of three more
catches, the dawn closing in while a fifth catch and a rain of motes land on top of it (the worst
case), a crash, a new best, a fizzle and a last blip.
"""

import os
import sys

import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audiokit as ak  # noqa: E402

START = 10.2  # seconds into the theme: bar 5, where the tune comes in
LENGTH = 20.0

# (seconds into the demo, sound)
RUN = (
    (0.30, "select"),
    (1.60, "catch_1"), (2.10, "mote_1"), (2.30, "mote_2"), (2.50, "mote_3"), (2.70, "mote_4"),
    (3.60, "release"),
    (5.20, "catch_2"), (5.60, "mote_1"), (5.75, "mote_2"), (5.90, "mote_3"), (6.05, "mote_4"), (6.20, "mote_5"),
    (7.00, "release"),
    (8.40, "catch_3"), (8.80, "mote_2"), (8.95, "mote_3"), (9.10, "mote_4"),
    (9.60, "release"),
    (10.80, "catch_4"),
    (11.20, "dawn"),
    (12.40, "catch_5"), (12.45, "mote_1"), (12.55, "mote_2"), (12.65, "mote_3"), (12.75, "mote_4"), (12.85, "mote_5"),
    (12.95, "mote_5"), (13.05, "mote_4"),
    (14.20, "crash"),
    (15.80, "best"),
    (17.90, "fizzle"),
    (19.20, "select"),
)


def main():
    theme, rate = sf.read(os.path.join(ak.ROOT, "music", "alt", "theme.wav"), dtype="float64", always_2d=True)
    n = int(LENGTH * rate)
    s = int(START * rate)
    mix = theme[s:s + n].copy()
    for at, name in RUN:
        x, r = sf.read(os.path.join(ak.ROOT, "sounds", name + ".wav"), dtype="float64", always_2d=True)
        assert r == rate
        i = int(at * rate)
        j = min(n, i + len(x))
        mix[i:j] += x[: j - i]
    ak.write_wav(os.path.join(ak.HERE, "shots", "audio", "mix_demo.wav"), np.clip(mix, -1, 1))
    print("mix_demo: peak %.1f dBFS, %s" % (ak.peak_db(mix), "CLIPS" if np.max(np.abs(mix)) >= 1.0 else "no clipping"))


if __name__ == "__main__":
    main()
