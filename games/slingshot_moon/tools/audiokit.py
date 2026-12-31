# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
"""Shared helpers for the Slingshot Moon audio scripts: notes, WAV files, stems.

The scripts render offline with the PyDevices audio libraries (audioinstruments,
audioeffects, audiodsp) and numpy, and are deterministic: running one twice writes
identical files. Run them with a CPython that has those installed.
"""

import os

import numpy as np
import soundfile as sf

RATE = 44100  # gamekit's mixer rate: a WAV at this rate in stereo loads without conversion
BLOCK = 256  # frames an instrument renders at a time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)  # slingshot_moon/

# D major pentatonic (= B minor pentatonic): every note the music and the effects use.
SCALE = ("D", "E", "F#", "A", "B")
_PITCH = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def midi(name):
    """MIDI number of a note name such as "F#5"."""
    n = _PITCH[name[0]]
    rest = name[1:]
    if rest[0] == "#":
        n += 1
        rest = rest[1:]
    return 12 * (int(rest) + 1) + n


def hz(m):
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


def db(x):
    return 20 * np.log10(max(float(x), 1e-12))


def peak_db(x):
    return db(np.max(np.abs(x)))


def write_wav(path, x, rate=RATE):
    """Write float audio (frames, channels) as 16-bit PCM, rounding to the nearest step."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pcm = np.clip(np.round(x * 32767.0), -32768, 32767).astype("<i2")
    sf.write(path, pcm, rate, subtype="PCM_16")


def stereo(x):
    x = np.asarray(x, dtype=np.float64)
    return np.stack([x, x], axis=1) if x.ndim == 1 else x


def fade(x, head, tail):
    """Return ``x`` with a raised-cosine fade in over ``head`` frames and out over ``tail``."""
    x = np.array(x, dtype=np.float64)
    if head:
        w = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, head, endpoint=False))
        x[:head] *= w[:, None] if x.ndim == 2 else w
    if tail:
        w = 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, tail, endpoint=True))
        x[-tail:] *= w[:, None] if x.ndim == 2 else w
    return x


def render_stem(instrument, events, frames, macros=None, effects=(), rate=RATE):
    """Play ``events`` on an audioinstruments instrument and return float stereo ``(frames, 2)``.

    ``events`` are ``(start_frame, midi, duration_frames, velocity)``. ``effects`` is a chain of
    ``(name, options)`` for audioeffects, each fed by the one before. An event lands on the
    first 256-frame block that starts at or after it, so it is at most 5.8 ms late.
    """
    import audiocore
    import audioeffects
    import audioinstruments

    inst = audioinstruments.create(instrument, rate)
    for label, value in (macros or {}).items():
        inst.set_macro(inst.macro_labels.index(label), value)
    source = inst.output
    chain = []
    for name, options in effects:
        fx = audioeffects.create(name, source, rate, **options)
        chain.append(fx)
        source = fx.output
    queue = []
    for start, note, dur, vel in events:
        queue.append((start, 1, note, vel))
        queue.append((start + dur, 0, note, 0))
    queue.sort(key=lambda e: (e[0], e[1]))  # an off before an on at the same frame
    out = np.zeros((frames + BLOCK, 2))
    at = 0
    i = 0
    while at < frames:
        while i < len(queue) and queue[i][0] <= at:
            _, on, note, vel = queue[i]
            if on:
                inst.note_on(note, vel)
            else:
                inst.note_off(note)
            i += 1
        inst.fill()
        _, data = audiocore.get_buffer(source)
        block = np.frombuffer(bytes(data), dtype="<i2").reshape(-1, 2) / 32768.0
        out[at:at + len(block)] = block[: len(out) - at]
        at += len(block)
    for fx in reversed(chain):
        fx.deinit()
    inst.deinit()
    return out[:frames]
