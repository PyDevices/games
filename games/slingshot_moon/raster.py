# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
# Viper needs explicit integer casts and clips without Python min/max calls.
# ruff: noqa: PLR1716, PLR1730, RUF046

"""Stamp batches of opaque dots onto an RGB565 game framebuffer."""

import micropython


@micropython.viper
def stamp_ring(buf, x: int, y: int, radius: int, offsets, width: int, height: int, color: int):
    pixels = ptr16(buf)  # noqa: F821 - MicroPython viper pointer cast
    points = ptr16(offsets)  # noqa: F821
    i = 0
    end = int(len(offsets))
    while i < end:
        px = x + ((radius * (int(points[i]) - 4096) + 2048) >> 12)
        py = y + ((radius * (int(points[i + 1]) - 4096) + 2048) >> 12)
        if 0 <= px and px < width and 0 <= py and py < height:
            at = py * width + px
            pixels[at] = color
            if height >= 400:
                if px + 1 < width:
                    pixels[at + 1] = color
                if py + 1 < height:
                    pixels[at + width] = color
                    if px + 1 < width:
                        pixels[at + width + 1] = color
        i += 2


@micropython.viper
def draw_small_stars(buf, rows, shift: int, front: int, width: int, height: int, size: int, color: int):
    pixels = ptr16(buf)  # noqa: F821
    stars = ptr32(rows)  # noqa: F821
    i = 0
    end = int(len(rows))
    while i < end:
        x = int(stars[i]) - shift
        if x < 0:
            x += width
        x -= size >> 1
        if x >= front + int(stars[i + 2]):
            y = int(stars[i + 1]) - (size >> 1)
            end_x = x + size
            end_y = y + size
            if x < 0:
                x = 0
            if y < 0:
                y = 0
            if end_x > width:
                end_x = width
            if end_y > height:
                end_y = height
            while y < end_y:
                at = y * width
                col = x
                while col < end_x:
                    pixels[at + col] = color
                    col += 1
                y += 1
        i += 3
