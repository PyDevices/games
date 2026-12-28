# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT

"""Draw SVGs with the real svgio (MicroPython) into raw files.

Run it with MicroPython:

    micropython -X heapsize=16M svgio_render.py JOBS.txt

JOBS.txt has one job a line: ``svg-path width out-path [angle]``. Each output is
``w`` and ``h`` as two little-endian u16, then ``w*h`` RGB565 pixels (little
endian), then ``w*h`` alpha bytes. A line is printed per job with the time
``open`` and ``decode`` took, in milliseconds, and the memory the decoder held.
"""

import sys
import time

import svgio


def ms(start):
    return time.ticks_diff(time.ticks_us(), start) / 1000


dec = svgio.SvgDecoder()
with open(sys.argv[1]) as jobs:
    lines = [ln.split() for ln in jobs.read().splitlines() if ln.strip()]
for n, job in enumerate(lines):
    path, width, out = job[:3]
    angle = float(job[3]) if len(job) > 3 else None
    t = time.ticks_us()
    w, h = dec.open(path, width=int(width), angle=angle) if angle else dec.open(path, width=int(width))
    t_open = ms(t)
    pixels = bytearray(w * h * 2)
    alpha = bytearray(w * h)
    t = time.ticks_us()
    dec.decode(pixels, alpha)
    t_dec = ms(t)
    with open(out, "wb") as f:
        f.write(bytes((w & 255, w >> 8, h & 255, h >> 8)))
        f.write(pixels)
        f.write(alpha)
    print("JOB", n, w, h, "%.2f" % t_open, "%.2f" % t_dec, dec.memory_peak)
