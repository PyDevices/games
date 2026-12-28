# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
"""Rasterize the game's SVGs once at the size of the display."""

from math import ceil, cos, radians, sin

from gamekit import Art, Bitmap, screen
from gamekit.colors import rgba, to565
from gamekit.text import get_font, layout
from sky import PLANET_NAMES, UNIT, sine
from svgio import SvgDecoder

SKY = "#0E1034"
DAWN_COLOR = "#c8567a"
# Box widths in hundredths of a sky unit, in the same order as PLANET_NAMES.
_PLANET_WIDTHS = (405, 226, 393, 286, 190, 238)
_RING_COLORS = (to565(82, 89, 132), to565(246, 213, 174))
_RING_POINTS = tuple((sine(i * 65536 // 48 + 16384), sine(i * 65536 // 48)) for i in range(48))


def _width(hundredths, height):
    return max(1, (hundredths * height + 600) // 1200)


def _rotated_svg(source, degrees):
    # Older svgio builds can still turn outlines via an SVG group. Comet art
    # uses a 100 by 100 viewBox and the head is at (50, 50).
    angle = radians(degrees)
    side = 100 * (abs(cos(angle)) + abs(sin(angle)))
    margin = (100 - side) / 2
    inner = source[source.index(b">") + 1:source.rindex(b"</svg>")].decode()
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="%s %s %s %s">'
           '<g transform="rotate(%s 50 50)">%s</g></svg>'
           % (margin, margin, side, side, -degrees, inner))
    return svg.encode(), side


def heading(vx, vy):
    """Return the closest of sixteen clockwise sprite headings."""
    x, y = abs(vx), abs(vy)
    if y * 1024 <= x * 204:
        sector = 0
    elif y * 1024 <= x * 684:
        sector = 1
    elif x * 1024 >= y * 684:
        sector = 2
    elif x * 1024 >= y * 204:
        sector = 3
    else:
        sector = 4
    if vx < 0:
        sector = 8 - sector
    return (-sector if vy < 0 else sector) & 15


class Sprite:
    """Blit a retained bitmap using one mutable position."""

    def __init__(self, name, bitmap):
        self.w, self.h = bitmap.w, bitmap.h
        self.art = Art(name, (self.w, self.h), bitmap=bitmap)
        self.pos = [0, 0]

    def draw(self, x, y, width, height):
        x -= self.w // 2
        y -= self.h // 2
        if x >= width or y >= height or x + self.w <= 0 or y + self.h <= 0:
            return False
        self.pos[0], self.pos[1] = x, y
        screen.blit(self.art, self.pos)
        return True


def draw_ring(canvas, x, y, radius, hot):
    """Stamp the sparse circle into the RGB565 frame after the sky clear."""
    width, height = canvas.screen_w, canvas.screen_h
    if x + radius < 0 or x - radius >= width:
        return
    pixels = canvas.buf
    color = _RING_COLORS[hot]
    low, high = color & 255, color >> 8
    wide = height >= 400
    stride = 2 * width
    for dx, dy in _RING_POINTS:
        px = x + (radius * dx + UNIT // 2) // UNIT
        py = y + (radius * dy + UNIT // 2) // UNIT
        if 0 <= px < width and 0 <= py < height:
            at = 2 * (py * width + px)
            pixels[at] = low
            pixels[at + 1] = high
            if wide:
                right = px + 1 < width
                if right:
                    pixels[at + 2] = low
                    pixels[at + 3] = high
                if py + 1 < height:
                    at += stride
                    pixels[at] = low
                    pixels[at + 1] = high
                    if right:
                        pixels[at + 2] = low
                        pixels[at + 3] = high


class Label:
    """Keep one coverage mask and reset it only when the text changes."""

    def __init__(self, base, size, color):
        self.font = get_font(base, None, size)
        self.color = rgba(color)[:3]
        self.mask = None

    def set(self, text):
        if text:
            self.mask, self.w, self.h = layout(self.font, text, None, "left", 1.0)
        else:
            self.mask = None

    def draw(self, x, y, anchor=0):
        if self.mask is not None:
            screen.canvas.blend_mask(
                self.mask, self.w, self.h, x - self.w * anchor // 2, y - self.h // 2, self.color
            )


def _dawn_edge(bitmap):
    """Find the wavy front in each opaque scanline of the supplied art."""
    pixels = bitmap.pix
    w = bitmap.w
    sky_color = to565(*rgba(SKY)[:3])
    low, high = sky_color & 255, sky_color >> 8
    rows = []
    for y in range(bitmap.h):
        x = w - 1
        at = 2 * (y * w + x)
        # At fractional SVG widths the decoder can dim the outermost column.
        # The art ends in flat sky, so keep that raster edge an exact match.
        pixels[at] = low
        pixels[at + 1] = high
        while x >= 0 and pixels[at] == low and pixels[at + 1] == high:
            x -= 1
            at -= 2
        rows.append(x + 1)
    return tuple(rows)


class Pictures:
    def __init__(self, base, width, height):
        self.base = base + "/images/"
        self.bitmap_bytes = 0
        self.native_angles = True
        decoder = SvgDecoder(memory=256 * 1024)
        try:
            self.planet = tuple(self._render(decoder, name, self._read(name), _width(size, height))
                                for name, size in zip(PLANET_NAMES, _PLANET_WIDTHS))
            comet = self._read("comet")
            self.comet = tuple(self._render(decoder, "comet", comet, _width(175, height), angle=-i * 22.5)
                               for i in range(16))
            tail = self._read("tail")
            self.tail = tuple(self._render(decoder, "tail", tail, _width(size, height))
                              for size in (72, 56, 41))
            self.moon = self._render(decoder, "moon", self._read("moon"), _width(89, height))
            self.motes = tuple(self._render(decoder, name, self._read(name), _width(30, height))
                               for name in ("mote_1", "mote_2"))
            size = _width(5, height)
            dot = to565(109, 120, 158)
            pixels = bytearray(bytes((dot & 255, dot >> 8)) * (size * size))
            self.stars = (Sprite("star_small", Bitmap(size, size, pixels)),
                          self._render(decoder, "star_big", self._read("star_big"), _width(15, height)))
            self.bitmap_bytes += len(pixels)
            self.dawn = self._render(decoder, "dawn", self._read("dawn"), None, height=height)
            self.dawn_edge = _dawn_edge(self.dawn.art.bitmap(1))
            title_width = min(_width(700, height), max(1, width * 19 // 20))
            self.title = self._render(decoder, "title", self._read("title"), title_width)
        finally:
            decoder.close()

    def _read(self, name):
        with open(self.base + name + ".svg", "rb") as source:
            return source.read()

    def _render(self, decoder, name, data, width, height=None, angle=0):
        if angle and self.native_angles:
            try:
                w, h = decoder.open(data, width=width, angle=angle)
            except TypeError:
                self.native_angles = False
        if angle and not self.native_angles:
            data, side = _rotated_svg(data, angle)
            w, h = decoder.open(data, width=ceil(width * side / 100 - 0.001))
        elif not angle:
            if height is not None:
                w, h = decoder.open(data, height=height)
            else:
                w, h = decoder.open(data, width=width)
        pixels = bytearray(w * h * 2)
        # The authored dawn is opaque, including the sky past its bright rim.
        alpha = None if height is not None else bytearray(w * h)
        if alpha is None:
            decoder.decode(pixels)
        else:
            decoder.decode(pixels, alpha)
        self.bitmap_bytes += len(pixels) + (len(alpha) if alpha is not None else 0)
        return Sprite(name, Bitmap(w, h, pixels, alpha))
