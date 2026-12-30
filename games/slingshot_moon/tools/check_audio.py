#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
"""Check every delivered audio file against what gamekit and the design need.

    python games/slingshot_moon/tools/check_audio.py
    python games/slingshot_moon/tools/check_audio.py --self-test

For each file: 44.1 kHz 16-bit stereo (the theme's reduced copy is 22.05 kHz mono), the peak
level for its kind (music -9 dBFS, effects -6, the mote ticks -12, each within 0.5 dB), no DC
offset, a length within its limits, and quiet edges (the first and last sample near zero, and
the first and last millisecond under a quarter of the peak: the fades are there). Each catch_N and mote_N must sound the note it is meant to, read as the
loudest peak in its spectrum, within 8 cents. The theme must instead run on across its own seam
(no bigger a step from its last sample to its first than the steps around it), and almost all
its energy must sit on the five notes of D major pentatonic. mix_demo.wav must not clip.

--self-test plants one fault per check, in memory only, and fails unless that check catches it.
"""

import os
import sys

import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audiokit as ak  # noqa: E402

SOUNDS = os.path.join(ak.ROOT, "sounds")
MUSIC = os.path.join(ak.ROOT, "music")
DEMO = os.path.join(ak.HERE, "shots", "audio", "mix_demo.wav")

CATCH = {"catch_%d" % (i + 1): n for i, n in enumerate(("D5", "E5", "F#5", "A5", "B5", "D6", "E6", "F#6"))}
MOTE = {"mote_%d" % (i + 1): n for i, n in enumerate(("D6", "E6", "F#6", "A6", "B6"))}
# name: (peak dBFS, shortest s, longest s)
LIMITS = {name: (-6.0, 0.4, 1.2) for name in CATCH}
LIMITS.update({name: (-12.0, 0.04, 0.2) for name in MOTE})
LIMITS.update({
    "release": (-6.0, 0.2, 0.8), "crash": (-6.0, 0.5, 1.5), "dawn": (-6.0, 1.3, 1.7),
    "fizzle": (-6.0, 0.3, 1.0), "best": (-6.0, 1.0, 2.0), "select": (-6.0, 0.05, 0.3),
})
PEAK_TOLERANCE_DB = 0.5
DC_LIMIT = 0.002
EDGE_LIMIT = 0.002  # |sample| at the very first and last frame
EDGE_RAMP = 0.25  # the first and last millisecond stay under this share of the peak
CENTS_LIMIT = 8.0
SEAM_FACTOR = 1.5  # the seam step may be this times the 99th percentile of the steps around it
SCALE_SHARE = 0.97  # of the theme's energy, on the five scale notes


def load(path):
    x, rate = sf.read(path, dtype="float64", always_2d=True)
    return x, rate, sf.info(path)


def cents_off(x, rate, want_midi):
    """Cents between the loudest spectral peak of the first 0.3 s and ``want_midi``."""
    seg = x.mean(axis=1)[: int(0.3 * rate)]
    n = 1 << 18
    spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), n))
    k = int(np.argmax(spec))
    a, b, c = np.log(spec[k - 1:k + 2] + 1e-12)
    k = k + 0.5 * (a - c) / (a - 2 * b + c)  # parabolic interpolation on the log magnitude
    found = k * rate / n
    return 1200 * np.log2(found / ak.hz(want_midi))


def check_format(name, x, rate, info, want_rate, want_channels):
    err = []
    if rate != want_rate:
        err.append("rate %d, want %d" % (rate, want_rate))
    if info.subtype != "PCM_16":
        err.append("%s, want PCM_16" % info.subtype)
    if x.shape[1] != want_channels:
        err.append("%d channels, want %d" % (x.shape[1], want_channels))
    return err


def check_peak(x, want_db):
    got = ak.peak_db(x)
    return [] if abs(got - want_db) <= PEAK_TOLERANCE_DB else ["peak %.2f dBFS, want %.1f" % (got, want_db)]


def check_dc(x):
    dc = np.abs(x.mean(axis=0)).max()
    return [] if dc <= DC_LIMIT else ["DC offset %.4f" % dc]


def check_length(x, rate, low, high):
    s = len(x) / rate
    return [] if low <= s <= high else ["%.2f s, want %.2f to %.2f" % (s, low, high)]


def check_edges(x, rate):
    """The first and last sample are near zero and the first and last millisecond are faded."""
    err = []
    ms = max(1, int(0.001 * rate))
    peak = np.abs(x).max()
    for label, part, sample in (("start", x[:ms], x[0]), ("end", x[-ms:], x[-1])):
        if np.abs(sample).max() > EDGE_LIMIT:
            err.append("%s sample %.4f is not near silence" % (label, np.abs(sample).max()))
        if np.abs(part).max() > EDGE_RAMP * peak:
            err.append("%s ms is at %.0f%% of the peak: no fade" % (label, 100 * np.abs(part).max() / peak))
    return err


def check_pitch(x, rate, note):
    off = cents_off(x, rate, ak.midi(note))
    return [] if abs(off) <= CENTS_LIMIT else ["%s is %+.1f cents off" % (note, off)]


def seam_numbers(x, rate):
    n = int(0.2 * rate)
    window = np.concatenate([x[-n:], x[:n]])
    steps = np.abs(np.diff(window, axis=0)).max(axis=1)
    seam = steps[n - 1]
    others = np.delete(steps, n - 1)
    return seam, np.percentile(others, 99)


def check_seam(x, rate):
    seam, p99 = seam_numbers(x, rate)
    return [] if seam <= SEAM_FACTOR * p99 else ["seam step %.4f, the 99th percentile round it is %.4f" % (seam, p99)]


def scale_share(x, rate):
    m = x.mean(axis=1)
    n = 1 << 16
    window = np.hanning(n)
    fr = np.fft.rfftfreq(n, 1 / rate)
    sel = (fr > 100) & (fr < 2000)
    pc = (np.round(12 * np.log2(fr[sel] / 440) + 69).astype(int)) % 12
    total = np.zeros(12)
    for s in range(0, len(m) - n, n):
        sp = np.abs(np.fft.rfft(m[s:s + n] * window)) ** 2
        total += np.bincount(pc, weights=sp[sel], minlength=12)
    on = sum(total[ak.midi(note + "4") % 12] for note in ak.SCALE)
    return on / total.sum()


def check_scale(x, rate):
    share = scale_share(x, rate)
    return [] if share >= SCALE_SHARE else ["%.1f%% of the energy is on the scale, want %.1f%%" % (100 * share, 100 * SCALE_SHARE)]


def check_clip(x):
    return [] if np.max(np.abs(x)) < 0.999 else ["clips: peak %.4f" % np.max(np.abs(x))]


# --- the files -------------------------------------------------------------------------

def check_sound(name, x, rate, info):
    peak, low, high = LIMITS[name]
    err = check_format(name, x, rate, info, ak.RATE, 2)
    err += check_peak(x, peak) + check_dc(x) + check_length(x, rate, low, high) + check_edges(x, rate)
    if name in CATCH:
        err += check_pitch(x, rate, CATCH[name])
    if name in MOTE:
        err += check_pitch(x, rate, MOTE[name])
    return err


def check_theme(x, rate, info):
    err = check_format("theme", x, rate, info, ak.RATE, 2)
    err += check_peak(x, -9.0) + check_dc(x) + check_length(x, rate, 60, 90)
    err += check_seam(x, rate) + check_scale(x, rate)
    return err


def check_theme_small(x, rate, info):
    err = check_format("theme_22k_mono", x, rate, info, ak.RATE // 2, 1)
    err += check_peak(x, -9.0) + check_dc(x) + check_length(x, rate, 60, 90)
    err += check_seam(x, rate) + check_scale(x, rate)
    return err


def check_demo(x, rate, info):
    return check_format("mix_demo", x, rate, info, ak.RATE, 2) + check_clip(x) + check_length(x, rate, 19.5, 20.5)


def all_checks():
    """Yield ``(name, errors)`` for every file."""
    for name in LIMITS:
        x, rate, info = load(os.path.join(SOUNDS, name + ".wav"))
        yield name, check_sound(name, x, rate, info)
    yield "music/alt/theme", check_theme(*load(os.path.join(MUSIC, "alt", "theme.wav")))
    yield "music/alt/theme_22k_mono", check_theme_small(*load(os.path.join(MUSIC, "alt", "theme_22k_mono.wav")))
    yield "mix_demo", check_demo(*load(DEMO))


# --- the planted faults ----------------------------------------------------------------

def self_test():
    """Each fault is made in memory from a good file; the matching check must report it."""
    theme, rate, info = load(os.path.join(MUSIC, "alt", "theme.wav"))
    catch3, _, _ = load(os.path.join(SOUNDS, "catch_3.wav"))
    crash, _, _ = load(os.path.join(SOUNDS, "crash.wav"))
    demo, _, _ = load(DEMO)
    t = np.arange(len(theme)) / rate
    faults = [
        ("peak too hot", lambda: check_peak(crash * 1.5, -6.0)),
        ("DC offset", lambda: check_dc(crash + 0.01)),
        ("too long", lambda: check_length(np.vstack([crash, crash, crash]), rate, 0.5, 1.5)),
        ("click at the start", lambda: check_edges(np.vstack([np.full((1, 2), 0.4), crash]), rate)),
        ("fades gone (silent first frame, loud second)", lambda: check_edges(np.vstack([np.zeros((1, 2)), crash[1:] + 0.4]), rate)),
        ("no fade out", lambda: check_edges(np.vstack([crash, np.full((80, 2), 0.3)]), rate)),
        ("catch_3 a quarter tone sharp", lambda: check_pitch(
            np.stack([np.interp(np.arange(len(catch3)) * 2 ** (50 / 1200), np.arange(len(catch3)), catch3[:, c])
                      for c in range(2)], axis=1), rate, "F#5")),
        ("catch_3 played as the wrong note", lambda: check_pitch(catch3, rate, "A5")),
        ("wrong sample rate", lambda: check_format("x", crash, 22050, info, ak.RATE, 2)),
        ("mono where stereo is wanted", lambda: check_format("x", crash[:, :1], rate, info, ak.RATE, 2)),
        ("loop seam: the theme cut 7 ms short", lambda: check_seam(theme[: -int(0.007 * rate)], rate)),
        ("off-scale note in the theme", lambda: check_scale(theme + 0.1 * np.sin(2 * np.pi * ak.hz(ak.midi("C5")) * t)[:, None], rate)),
        ("mix clips", lambda: check_clip(np.clip(demo * 3, -1, 1))),
    ]
    bad = 0
    for label, run in faults:
        found = run()
        print("%-40s %s" % (label, "caught: " + found[0] if found else "NOT CAUGHT"))
        bad += not found
    return bad


def main():
    if "--self-test" in sys.argv:
        bad = self_test()
        print("%d planted faults went unnoticed" % bad if bad else "every planted fault was caught")
        return 1 if bad else 0
    failures = 0
    for name, errors in all_checks():
        print("%-28s %s" % (name, "ok" if not errors else "FAIL: " + "; ".join(errors)))
        failures += bool(errors)
    theme, rate, _ = load(os.path.join(MUSIC, "alt", "theme.wav"))
    seam, p99 = seam_numbers(theme, rate)
    print("theme seam step %.5f (99th percentile round it %.5f); %.1f%% of its energy on the scale"
          % (seam, p99, 100 * scale_share(theme, rate)))
    for name, note in sorted({**CATCH, **MOTE}.items()):
        x, r, _ = load(os.path.join(SOUNDS, name + ".wav"))
        print("  %-8s %-3s %+5.1f cents" % (name, note, cents_off(x, r, ak.midi(note))))
    print("%d file(s) failed" % failures if failures else "all files pass")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
