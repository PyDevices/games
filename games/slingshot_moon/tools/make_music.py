#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
"""Render music/alt/theme.wav, the Slingshot Moon theme, and its reduced copy.

    python games/slingshot_moon/tools/make_music.py

The tune is original. D major pentatonic (D E F# A B, the same notes as B minor
pentatonic) at 98 beats a minute, 4/4, 32 bars: intro 4, A 8, B 8, A' 8, outro 4. The
pad is audioinstruments poly106 with string_ensemble under it, the arpeggio and the high
sparkle are electric_piano through audioeffects TapeDelay and Reverb, the melody is
mono101. The bass, the soft kick and the shaker are plain numpy.

A beat is 27,000 frames at 44,100 Hz and a block is 256, so the loop is exactly 13,500
blocks and every note lands on the same block each time round. The loop is made seamless by folding the tails over the start. Each part plays the score once,
then keeps rendering for 12 more seconds while nothing new is played, so the last chord's
release and the echoes and reverb of the last bars ring out into that extra stretch. That
stretch is added onto the first 12 seconds. The tail is the real continuation of the last
sound, so the end flows into the start with nothing cut off; the start's own notes begin
from silence, so adding them changes nothing at the seam. (Playing the score twice and
keeping the second round does not work with these instruments: their oscillators run free, so
the first round's tail and the second round's start don't line up in phase and click.)

Writes music/alt/theme.wav (44.1 kHz stereo, what gamekit's mixer runs at, the fast path)
and music/alt/theme_22k_mono.wav (a third the size).
"""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audiokit as ak  # noqa: E402

BPM = 98
BEAT = ak.RATE * 60 // BPM  # 27000 frames
assert BEAT * BPM == ak.RATE * 60
BAR = 4 * BEAT
BARS = 32
LOOP = BAR * BARS  # 3,456,000 frames, 78.37 s
assert LOOP % ak.BLOCK == 0
PEAK_DB = -9.0
TAIL = 2048 * ak.BLOCK  # 11.9 s: longer than the slowest echo and reverb to die away

# --- the score -------------------------------------------------------------------------
# One chord per bar. Each is a set of notes from the scale; the bass plays its root.
CHORDS = {
    "Bm": ("B2", ("F#3", "A3", "B3", "D4", "F#4")),
    "D": ("D2", ("D3", "F#3", "A3", "D4", "E4")),
    "A": ("A2", ("E3", "A3", "D4", "E4", "A4")),
    "F#": ("F#2", ("F#3", "A3", "D4", "E4", "F#4")),
    "E": ("E2", ("E3", "A3", "B3", "D4", "E4")),
}
SECTIONS = (  # (name, first bar, chords)
    ("intro", 0, "Bm D A E"),
    ("A", 4, "Bm D A F# Bm D E A"),
    ("B", 12, "D A Bm F# D E A E"),
    ("A2", 20, "Bm D A F# Bm D E A"),
    ("outro", 28, "Bm D A E"),
)

# Melodies: (beat from the section's start, note, beats long).
MELODY_A = (
    (0, "F#5", 1.5), (1.5, "E5", .5), (2, "D5", 1), (3, "E5", 1),
    (4, "F#5", 2), (6, "A5", 1), (7, "F#5", 1),
    (8, "E5", 1.5), (9.5, "D5", .5), (10, "B4", 1), (11, "D5", 1),
    (12, "E5", 2), (14, "D5", 1),
    (16, "F#5", 1.5), (17.5, "A5", .5), (18, "B5", 1), (19, "A5", 1),
    (20, "F#5", 2), (22, "E5", 1), (23, "D5", 1),
    (24, "E5", 1.5), (25.5, "F#5", .5), (26, "A5", 1), (27, "F#5", 1),
    (28, "E5", 3.5),
)
MELODY_B = (
    (0, "A5", 2), (2, "B5", 1), (3, "A5", 1),
    (4, "F#5", 1.5), (5.5, "E5", .5), (6, "D5", 2),
    (8, "B5", 1.5), (9.5, "D6", .5), (10, "B5", 1), (11, "A5", 1),
    (12, "F#5", 3), (15, "E5", 1),
    (16, "A5", 1), (17, "B5", 1), (18, "D6", 2),
    (20, "B5", 1.5), (21.5, "A5", .5), (22, "F#5", 1), (23, "E5", 1),
    (24, "D5", 1), (25, "E5", 1), (26, "F#5", 1), (27, "A5", 1),
    (28, "B5", 3.5),
)
MELODY_A2 = MELODY_A[:-1] + ((28, "D5", 1.5), (29.5, "B4", .5), (30, "A4", 2))
MELODY_OUTRO = (
    (0, "F#5", 1.5), (1.5, "E5", .5), (2, "D5", 2),
    (4, "F#5", 2), (6, "E5", 2),
    (8, "D5", 4),
    (12, "B4", 2),
)
MELODY = {"A": MELODY_A, "B": MELODY_B, "A2": MELODY_A2, "outro": MELODY_OUTRO}

# High bells that ring over the second A: one note every two bars.
SPARKLE = ((0, "D6", 4), (8, "B5", 4), (16, "F#6", 4), (24, "A6", 4))
# Arp patterns: which chord note each eighth plays (indices into the chord's notes).
ARP_A = (0, 1, 2, 3, 4, 3, 2, 1)
ARP_B = (0, 2, 1, 3, 2, 4, 3, 1)


def bars():
    """(bar number, section name, chord name, bar in section) for all 32 bars."""
    out = []
    for name, first, chords in SECTIONS:
        for k, chord in enumerate(chords.split()):
            out.append((first + k, name, chord, k))
    return out


def build_events(rng):
    """The note events of every part, for one trip round the loop, in frames."""
    ev = {"pad": [], "strings": [], "arp": [], "melody": [], "sparkle": [], "bass": [], "kick": [], "shaker": []}
    for bar, section, chord, k in bars():
        t0 = bar * BAR
        root, notes = CHORDS[chord]
        midis = [ak.midi(n) for n in notes]
        # Pad: the chord held a whole bar, a hair early so it breathes in under the last one.
        for m in midis:
            ev["pad"].append((t0, m, BAR - BEAT // 8, 78))
        for m in midis[:3]:
            ev["strings"].append((t0, m, BAR - BEAT // 8, 70))
        # Arp: eighths, the notes below D4 lifted so the arp lives above the pad.
        lifted = [m + 12 if m < ak.midi("D4") else m for m in midis]
        pattern = ARP_B if section == "B" else ARP_A
        for i, idx in enumerate(pattern):
            vel = 74 if i % 4 == 0 else 58
            if section == "intro":
                vel -= 8
            vel += int(rng.integers(-4, 5))
            ev["arp"].append((t0 + i * BEAT // 2, lifted[idx % len(lifted)], BEAT * 3 // 4, vel))
        if section == "B":  # the arp doubled an octave up on the offbeats
            for i in range(1, 8, 2):
                ev["arp"].append((t0 + i * BEAT // 2 + BEAT // 4, lifted[pattern[i] % len(lifted)] + 12, BEAT // 2, 40))
        # Bass: root on the one, again on the and of two, the octave on the and of three.
        if section in ("A", "B", "A2") or (section == "outro" and k < 2):
            r = ak.midi(root)
            ev["bass"].append((t0, r, BEAT * 3 // 2, 100))
            ev["bass"].append((t0 + BEAT * 5 // 2, r, BEAT, 90))
            ev["bass"].append((t0 + BEAT * 7 // 2, r + 12, BEAT // 2, 70))
        # Pulse: a soft kick on one and three, a shaker on the offbeat eighths from B.
        if section in ("A", "B", "A2"):
            ev["kick"].append((t0, 0, 0, 100))
            ev["kick"].append((t0 + 2 * BEAT, 0, 0, 80))
            if section != "A":
                for i in range(1, 8, 2):
                    ev["shaker"].append((t0 + i * BEAT // 2, 0, 0, 60 + 12 * (i == 5)))
    for section, first, _ in SECTIONS:
        t0 = first * BAR
        for beat, name, length in MELODY.get(section, ()):
            ev["melody"].append((t0 + int(beat * BEAT), ak.midi(name), int(length * BEAT * .96), 88))
        if section == "A2":
            for beat, name, length in SPARKLE:
                ev["sparkle"].append((t0 + int(beat * BEAT) + BEAT, ak.midi(name), int(length * BEAT), 72))
    return ev


# --- the parts -------------------------------------------------------------------------

def fold(x):
    """Add what rang on past the end of the loop onto its start: ``x`` is LOOP + TAIL long."""
    out = x[:LOOP].copy()
    out[:TAIL] += x[LOOP:LOOP + TAIL]
    return out


def stem(instrument, events, macros, effects):
    """Render the part once with a silent tail after it, and fold the tail over the start."""
    return fold(ak.render_stem(instrument, events, LOOP + TAIL, macros, effects))


def numpy_bass(events):
    """A soft low sine with a little second and third harmonic, so a small speaker still has it."""
    out = np.zeros(LOOP + TAIL)
    for start, m, dur, vel in events:
        n = dur + BEAT // 2
        t = np.arange(n) / ak.RATE
        f = ak.hz(m)
        ph = 2 * np.pi * f * t
        wave = np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.15 * np.sin(3 * ph)
        env = np.minimum(1.0, t / 0.012) * np.exp(-t * 1.6)
        env *= np.minimum(1.0, np.maximum(0.0, (dur / ak.RATE + 0.12 - t) / 0.12))  # release
        out[start:start + n] += wave * env * vel / 127.0
    return fold(out)


def numpy_kick(events):
    out = np.zeros(LOOP + TAIL)
    n = ak.RATE // 4
    t = np.arange(n) / ak.RATE
    # A sine that falls from 110 Hz to 48 Hz in 60 ms: a thump, not a click.
    f = 48 + 62 * np.exp(-t / 0.018)
    body = np.sin(2 * np.pi * np.cumsum(f) / ak.RATE) * np.exp(-t / 0.07)
    body *= np.minimum(1.0, t / 0.003)
    for start, _, _, vel in events:
        out[start:start + n] += body * vel / 127.0
    return fold(out)


def numpy_shaker(events, rng):
    out = np.zeros(LOOP + TAIL)
    n = ak.RATE // 12
    t = np.arange(n) / ak.RATE
    noise = rng.standard_normal(n)
    # High-passed noise (a first difference, twice) in a short swell.
    hp = np.diff(noise, 2, prepend=[0, 0])
    env = np.minimum(1.0, t / 0.004) * np.exp(-t / 0.018)
    burst = hp * env
    for start, _, _, vel in events:
        out[start:start + n] += burst * vel / 127.0
    return fold(out)


def at_rms(x, target_db):
    """Scale ``x`` so the RMS of its sounding part is ``target_db``."""
    x = np.asarray(x, dtype=np.float64)
    live = x[np.abs(x) > 1e-4] if x.ndim == 1 else x[np.abs(x).max(axis=1) > 1e-4]
    rms = np.sqrt(np.mean(live ** 2))
    return x * (10 ** (target_db / 20) / rms)


def main():
    stems_dir = sys.argv[sys.argv.index("--stems") + 1] if "--stems" in sys.argv else None
    rng = np.random.default_rng(2026)
    ev = build_events(rng)
    bpm_delay_ms = 60000.0 / BPM * 0.75  # a dotted eighth

    pad = stem("poly106", ev["pad"],
               {"env_attack": 105, "env_release": 100, "vcf_freq": 55, "chorus": 110},
               [("Reverb", {"character": "hall", "mix": 0.35})])
    strings = stem("string_ensemble", ev["strings"], {}, [("Reverb", {"character": "hall", "mix": 0.3})])
    arp = stem("electric_piano", ev["arp"], {},
               [("TapeDelay", {"time_ms": bpm_delay_ms, "feedback": 0.38, "mix": 0.32}),
                ("Reverb", {"character": "hall", "mix": 0.3})])
    melody = stem("mono101", ev["melody"],
                  {"vcf_freq": 62, "env_attack": 14, "env_sustain": 100, "env_release": 50},
                  [("TapeDelay", {"time_ms": 60000.0 / BPM * 1.5, "feedback": 0.3, "mix": 0.25}),
                   ("Reverb", {"character": "hall", "mix": 0.3})])
    sparkle = stem("electric_piano", ev["sparkle"], {"bell": 100},
                   [("TapeDelay", {"time_ms": bpm_delay_ms * 2, "feedback": 0.45, "mix": 0.4}),
                    ("Reverb", {"character": "hall", "mix": 0.4})])
    bass = ak.stereo(numpy_bass(ev["bass"]))
    kick = ak.stereo(numpy_kick(ev["kick"]))
    shaker = ak.stereo(numpy_shaker(ev["shaker"], rng))

    if stems_dir:  # for listening to one part at a time, or measuring it
        for name, part in (("pad", pad), ("strings", strings), ("arp", arp), ("melody", melody),
                           ("sparkle", sparkle), ("bass", bass), ("kick", kick), ("shaker", shaker)):
            ak.write_wav(os.path.join(stems_dir, name + ".wav"), part / max(1.0, np.max(np.abs(part))))

    # Levels: the RMS each part sounds at before the master. The tune leads, the pad is a bed.
    mix = (at_rms(pad, -26) + at_rms(strings, -30) + at_rms(arp, -24) + at_rms(melody, -22)
           + at_rms(sparkle, -32) + at_rms(bass, -27) + at_rms(kick, -29) + at_rms(shaker, -42))
    # Shape: the B section lifts 1.5 dB, the outro eases 1 dB; each change glides over half a bar.
    steps = np.zeros(BARS)
    for name, first, chords in SECTIONS:
        steps[first:first + len(chords.split())] = {"B": 1.5, "outro": -1.0}.get(name, 0.0)
    knots = np.repeat(steps, BAR)
    kernel = np.hanning(BAR // 2)
    kernel /= kernel.sum()
    ring = np.concatenate([knots[-BAR:], knots, knots[:BAR]])  # round the corner, so the glide joins
    from scipy.signal import fftconvolve
    glide = fftconvolve(ring, kernel, mode="same")[BAR:-BAR]
    mix = mix * (10 ** (glide / 20))[:, None]
    mix = np.tanh(mix * 1.2) / 1.2  # a soft limit on the few loud moments
    # DC out with a one-pole high-pass (run twice round the loop so it joins), then the master.
    two = np.concatenate([mix, mix])
    from scipy.signal import lfilter
    a = 1 - 2 * np.pi * 15 / ak.RATE
    hp = lfilter([a, -a], [1, -a], two, axis=0)
    mix = hp[LOOP:]
    mix *= 10 ** (PEAK_DB / 20) / np.max(np.abs(mix))

    out = os.path.join(ak.ROOT, "music")
    ak.write_wav(os.path.join(out, "alt", "theme.wav"), mix)
    # The reduced copy: mono, 22.05 kHz, a low-pass first so nothing folds back.
    from scipy.signal import resample_poly
    mono = resample_poly(mix.mean(axis=1), 1, 2, window=("kaiser", 8.0))
    mono *= 10 ** (PEAK_DB / 20) / np.max(np.abs(mono))
    ak.write_wav(os.path.join(out, "alt", "theme_22k_mono.wav"), mono, ak.RATE // 2)
    print("theme: %.2f s, peak %.1f dBFS" % (LOOP / ak.RATE, ak.peak_db(mix)))


if __name__ == "__main__":
    main()
