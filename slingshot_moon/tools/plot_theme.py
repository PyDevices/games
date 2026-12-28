#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
"""Draw the theme's shape and its loop join: tools/shots/audio/theme_sections.png and theme_join.png.

The sections plot shows each bar's level and the share of the sound on each of the twelve
pitch classes, so you can see the sections and that only the scale's five notes sound. The
join plot shows the last 200 ms followed by the first 200 ms: a loop with no click is one
continuous line across the dashed seam, and the step at the seam is no bigger than the steps
beside it.
"""

import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "shots", "audio")
NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
SECTIONS = (("intro", 0, 4), ("A", 4, 12), ("B", 12, 20), ("A'", 20, 28), ("outro", 28, 32))


def chroma(m, rate, hop):
    n = 1 << 15
    out = []
    window = np.hanning(n)
    fr = np.fft.rfftfreq(n, 1 / rate)
    sel = (fr > 100) & (fr < 2000)
    pc = (np.round(12 * np.log2(fr[sel] / 440) + 69).astype(int)) % 12
    for s in range(0, len(m) - n, hop):
        sp = np.abs(np.fft.rfft(m[s:s + n] * window)) ** 2
        c = np.bincount(pc, weights=sp[sel], minlength=12)
        out.append(c / c.sum())
    return np.array(out).T


def main():
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(ROOT, "music", "alt", "theme.wav")
    x, rate = sf.read(path, always_2d=True)
    m = x.mean(axis=1)
    bar = len(m) // 32
    levels = [20 * np.log10(np.sqrt(np.mean(m[i * bar:(i + 1) * bar] ** 2))) for i in range(32)]
    fig, ax = plt.subplots(2, 1, figsize=(9, 6.5), sharex=False)
    ax[0].step(range(33), levels + [levels[-1]], where="post")
    for name, a, b in SECTIONS:
        ax[0].axvspan(a, b, alpha=0.12, color="C%d" % (a // 4 % 10))
        ax[0].text((a + b) / 2, min(levels) + 0.3, name, ha="center")
    ax[0].set_ylabel("bar RMS dBFS")
    ax[0].set_xlim(0, 32)
    ax[0].set_title("theme.wav: level by bar, and where the energy sits by pitch class")
    c = chroma(m, rate, bar // 2)
    ax[1].imshow(c, aspect="auto", origin="lower", extent=[0, 32, -0.5, 11.5], cmap="magma", vmin=0, vmax=0.5)
    ax[1].set_yticks(range(12))
    ax[1].set_yticklabels(NAMES)
    ax[1].set_xlabel("bar")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "theme_sections.png"), dpi=80)
    plt.close(fig)

    n = int(0.2 * rate)
    seam = np.concatenate([x[-n:], x[:n]])
    fig, ax = plt.subplots(2, 1, figsize=(9, 5.5))
    t = (np.arange(2 * n) - n) / rate * 1000
    for ch, color in ((0, "C0"), (1, "C1")):
        ax[0].plot(t, seam[:, ch], lw=0.7, color=color)
    ax[0].axvline(0, color="k", ls="--", lw=0.8)
    ax[0].set_title("loop join: last 200 ms, then first 200 ms (dashed line is the seam)")
    ax[0].set_xlabel("ms from the seam")
    zoom = int(0.002 * rate)
    z = seam[n - zoom:n + zoom]
    tz = (np.arange(2 * zoom) - zoom) / rate * 1000
    ax[1].plot(tz, z[:, 0], ".-", lw=0.7, ms=3)
    ax[1].plot(tz, z[:, 1], ".-", lw=0.7, ms=3)
    ax[1].axvline(0, color="k", ls="--", lw=0.8)
    ax[1].set_xlabel("ms from the seam (the 4 ms round it)")
    steps = np.abs(np.diff(seam, axis=0)).max(axis=1)
    seam_step = steps[n - 1]
    ax[1].set_title("step at the seam %.5f; the largest step in the 400 ms is %.5f, the median %.5f"
                    % (seam_step, steps.max(), np.median(steps)))
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "theme_join.png"), dpi=80)
    print("seam step %.5f, largest step in the join window %.5f, median %.5f" % (seam_step, steps.max(), np.median(steps)))


if __name__ == "__main__":
    sys.exit(main())
