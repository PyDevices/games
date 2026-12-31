#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
"""Render the Slingshot Moon sound effects into sounds/ (16-bit, 44.1 kHz, stereo).

    python games/slingshot_moon/tools/make_sounds.py

Every effect is original and deterministic (a seeded noise source, no samples). Notes come from
the music's scale, D major pentatonic: catch_1 to catch_8 climb D5 E5 F#5 A5 B5 D6 E6 F#6, and
mote_1 to mote_5 climb D6 E6 F#6 A6 B6. The `best` fanfare is the audioinstruments
electric_piano through an audioeffects hall; the rest is numpy.

Stereo because gamekit's mixer is stereo: a stereo 44.1 kHz WAV loads with one copy, where a
mono or other-rate file is converted note by note in Python the first time it plays.
Effects peak at -6 dBFS, the mote ticks at -12 dBFS (they fire many times a second), so a few
effects over the music, which peaks at -9 dBFS, stay under full scale.
"""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audiokit as ak  # noqa: E402

RATE = ak.RATE
CATCH_NOTES = ("D5", "E5", "F#5", "A5", "B5", "D6", "E6", "F#6")
MOTE_NOTES = ("D6", "E6", "F#6", "A6", "B6")
EFFECT_PEAK_DB = -6.0
MOTE_PEAK_DB = -12.0
HEAD_MS = 4
TAIL_MS = 20


def t_of(seconds):
    return np.arange(int(seconds * RATE)) / RATE


def bell(f, seconds, tau):
    """A soft bell: the note, a quiet octave and twelfth, and a short shimmer that dies first.

    The note is the strongest partial by a wide margin, so a pitch meter reads the note.
    """
    t = t_of(seconds)
    x = np.sin(2 * np.pi * f * t) * np.exp(-t / tau)
    x += 0.30 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t / (tau * 0.6))
    x += 0.10 * np.sin(2 * np.pi * 3 * f * t) * np.exp(-t / (tau * 0.35))
    x += 0.07 * np.sin(2 * np.pi * 4.2 * f * t) * np.exp(-t / (tau * 0.12))  # the strike
    return x


def svf_sweep(noise, centers, q):
    """Band-pass ``noise`` with a state-variable filter whose centre follows ``centers`` (Hz)."""
    out = np.empty_like(noise)
    low = band = 0.0
    damp = 1.0 / q
    coefs = 2 * np.sin(np.pi * np.minimum(centers, RATE * 0.2) / RATE)
    for i in range(len(noise)):
        low += coefs[i] * band
        high = noise[i] - low - damp * band
        band += coefs[i] * high
        out[i] = band
    return out


def one_pole_low(x, hz):
    from scipy.signal import lfilter

    a = np.exp(-2 * np.pi * hz / RATE)
    return lfilter([1 - a], [1, -a], x)


def make_catch(n, rng):
    return bell(ak.hz(ak.midi(CATCH_NOTES[n])), 0.9, 0.22)


def make_mote(n, rng):
    f = ak.hz(ak.midi(MOTE_NOTES[n]))
    t = t_of(0.12)
    x = np.sin(2 * np.pi * f * t) * np.exp(-t / 0.022)
    x += 0.2 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t / 0.012)
    return x


def make_release(rng):
    """A fling: air that jumps in and sweeps up through the band as it dies away."""
    seconds = 0.45
    t = t_of(seconds)
    noise = rng.standard_normal(len(t))
    sweep = 300 * (3800 / 300) ** (t / seconds)  # up, an exponential glide
    body = svf_sweep(noise, sweep, 6.0)
    swell = (1 - np.exp(-t / 0.05)) * np.exp(-t / 0.15)
    # A faint rising sine under it, the comet's own note leaving.
    pitch = ak.hz(ak.midi("A4")) * (1.0 + 1.0 * t / seconds)
    tone = np.sin(2 * np.pi * np.cumsum(pitch) / RATE) * 0.05 * swell
    return body * swell * 0.45 + tone


def make_crash(rng):
    seconds = 1.0
    t = t_of(seconds)
    noise = rng.standard_normal(len(t))
    body = one_pole_low(noise, 2600) * np.exp(-t / 0.2) * 1.6
    crackle = np.diff(noise, prepend=0) * np.exp(-t / 0.035) * 0.35
    f = 60 + 130 * np.exp(-t / 0.04)  # a thump from 190 Hz down to 60, which a small speaker can play
    thump = np.sin(2 * np.pi * np.cumsum(f) / RATE) * np.exp(-t / 0.12) * 1.1
    debris = np.zeros(len(t))
    for start, level in ((0.09, 0.30), (0.17, 0.22), (0.26, 0.15), (0.35, 0.10)):
        n = int(0.06 * RATE)
        i = int(start * RATE)
        debris[i:i + n] += one_pole_low(rng.standard_normal(n), 3000) * np.exp(-np.arange(n) / RATE / 0.02) * level
    return body * 0.9 + crackle + thump + debris


def make_dawn(rng):
    seconds = 1.5
    t = t_of(seconds)
    # Up for a second, then the last half second gives way, so the swell ends as a gesture.
    grow = (np.clip(t / 1.1, 0, 1) ** 1.8) * np.clip((seconds - t) / 0.35, 0, 1) ** 0.7
    # D3 and A3 (and their octave and twelfth), rising a little, a low warning that swells.
    glide = 1 + 0.012 * t / seconds
    x = 0.0
    for ratio, level in ((1.0, 1.0), (1.5, 0.7), (2.0, 0.35), (3.0, 0.15)):
        f = ak.hz(ak.midi("D3")) * ratio * glide
        x = x + level * np.sin(2 * np.pi * np.cumsum(f) / RATE)
    trem = 1 - (0.15 + 0.35 * t / seconds) * (0.5 - 0.5 * np.cos(2 * np.pi * 6.5 * t))
    air = one_pole_low(rng.standard_normal(len(t)), 700) * 0.7 * grow
    return (x * grow + air) * trem


def make_fizzle(rng):
    seconds = 0.6
    t = t_of(seconds)
    f = 1100 * np.exp(-t / 0.16) + 120
    glide = np.sin(2 * np.pi * np.cumsum(f) / RATE) * np.exp(-t / 0.17)
    noise = rng.standard_normal(len(t))
    gate = (rng.random(len(t) // 220 + 1) < 0.6).repeat(220)[: len(t)]  # a crackle, 5 ms at a time
    fizz = np.diff(noise, prepend=0) * gate * np.exp(-t / 0.2) * 0.30
    return glide + fizz


def make_best(rng):
    """A rising D major arpeggio on bells and a held chord, through a hall."""
    steps = ((0.00, "D5"), (0.11, "F#5"), (0.22, "A5"), (0.33, "D6"), (0.50, "F#6"))
    events = [(int(s * RATE), ak.midi(n), int(0.9 * RATE), 100) for s, n in steps]
    for n in ("D5", "A5", "D6"):  # the chord under the last note
        events.append((int(0.50 * RATE), ak.midi(n), int(1.1 * RATE), 78))
    frames = int(1.95 * RATE)
    x = ak.render_stem("electric_piano", events, frames, {"bell": 100},
                       [("Reverb", {"character": "hall", "mix": 0.3})])
    return x.mean(axis=1)


def make_select(rng):
    t = t_of(0.11)
    first = np.sin(2 * np.pi * ak.hz(ak.midi("A5")) * t) * np.exp(-t / 0.03)
    t2 = np.clip(t - 0.045, 0, None)
    ramp = np.clip(t2 / 0.004, 0, 1)  # the second note eases in, so the join doesn't tick
    second = np.sin(2 * np.pi * ak.hz(ak.midi("D6")) * t2) * np.exp(-t2 / 0.035) * ramp * (t >= 0.045)
    return first * 0.8 + second


def finish(x, peak_db):
    """Edge fades, no DC, the right peak, as stereo."""
    x = np.asarray(x, dtype=np.float64)
    x = x - x.mean()
    x = ak.fade(x, RATE * HEAD_MS // 1000, RATE * TAIL_MS // 1000)
    x *= 10 ** (peak_db / 20) / np.max(np.abs(x))
    return ak.stereo(x)


def render_all():
    """Return ``{name: (frames, 2) float array}`` for every effect, from a fixed seed."""
    out = {}
    for n in range(8):
        out["catch_%d" % (n + 1)] = finish(make_catch(n, None), EFFECT_PEAK_DB)
    for n in range(5):
        out["mote_%d" % (n + 1)] = finish(make_mote(n, None), MOTE_PEAK_DB)
    for name, fn, peak in (("release", make_release, EFFECT_PEAK_DB), ("crash", make_crash, EFFECT_PEAK_DB),
                           ("dawn", make_dawn, EFFECT_PEAK_DB), ("fizzle", make_fizzle, EFFECT_PEAK_DB),
                           ("best", make_best, EFFECT_PEAK_DB), ("select", make_select, EFFECT_PEAK_DB)):
        rng = np.random.default_rng(sum(map(ord, name)))  # each effect has its own, fixed, noise
        out[name] = finish(fn(rng), peak)
    return out


def main():
    folder = os.path.join(ak.ROOT, "sounds")
    for name, x in render_all().items():
        ak.write_wav(os.path.join(folder, name + ".wav"), x)
        print("%-9s %.2f s  peak %.1f dBFS" % (name, len(x) / RATE, ak.peak_db(x)))


if __name__ == "__main__":
    main()
