# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
"""Rasterize the game's SVGs once at the size of the display."""

from math import ceil, cos, radians, sin

from gamekit import Art, Bitmap, Canvas, screen
from sky import HEIGHT, PLANET_NAMES, RINGS, UNIT, sine
from svgio import SvgDecoder

SKY = "#0E1034"
DAWN_COLOR = "#c8567a"
# Box widths in hundredths of a sky unit, in the same order as PLANET_NAMES.
_PLANET_WIDTHS = (405, 226, 393, 286, 190, 238)
_RING_COLORS = ((82, 89, 132), (239, 206, 172))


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


class CaptureRing:
    """Keep only the dots of a ring so its empty middle never needs blending."""

    def __init__(self, radius, height):
        reach = (radius * height + HEIGHT // 2) // HEIGHT
        self.dot_radius = max(1, height // 430)
        self.dots = tuple(
            ((reach * sine(i * 65536 // 56 + 16384) + UNIT // 2) // UNIT,
             (reach * sine(i * 65536 // 56) + UNIT // 2) // UNIT)
            for i in range(56)
        )

    def draw(self, x, y, hot, width, height):
        canvas = screen.canvas
        color = _RING_COLORS[hot]
        for dx, dy in self.dots:
            px, py = x + dx, y + dy
            if 0 <= px < width and 0 <= py < height:
                canvas.circle(px, py, self.dot_radius, color, filled=True)


class Pictures:
    def __init__(self, base, width, height):
        self.base = base + "/images/"
        self.bitmap_bytes = 0
        self.native_angles = True
        decoder = SvgDecoder(memory=256 * 1024)
        try:
            self.planet = tuple(self._render(decoder, name, self._read(name), _width(size, height))
                                for name, size in zip(PLANET_NAMES, _PLANET_WIDTHS))
            self.rings = tuple(CaptureRing(radius, height) for radius in RINGS)
            comet = self._read("comet")
            self.comet = tuple(self._render(decoder, "comet", comet, _width(175, height), angle=-i * 22.5)
                               for i in range(16))
            tail = self._read("tail")
            self.tail = tuple(self._render(decoder, "tail", tail, _width(size, height), opacity=opacity)
                              for size, opacity in ((90, 205), (62, 145), (43, 85)))
            self.moon = self._render(decoder, "moon", self._read("moon"), _width(89, height))
            self.motes = tuple(self._render(decoder, name, self._read(name), _width(30, height))
                               for name in ("mote_1", "mote_2"))
            self.stars = tuple(self._render(decoder, name, self._read(name), _width(size, height))
                               for name, size in (("star_small", 5), ("star_big", 15)))
            self.dawn = self._render(decoder, "dawn", self._read("dawn"), None, height=height)
            title_width = min(_width(700, height), max(1, width * 19 // 20))
            self.title = self._render(decoder, "title", self._read("title"), title_width)
        finally:
            decoder.close()

    def _read(self, name):
        with open(self.base + name + ".svg", "rb") as source:
            return source.read()

    def _render(self, decoder, name, data, width, height=None, angle=0, opacity=255):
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
        if height is not None:
            # The dawn is the first layer over the flat sky. Composite it
            # here so its large gradient is an opaque copy during play.
            canvas = Canvas(w, h, buf=pixels)
            canvas.clear(SKY)
            alpha = None
            decoder.decode(pixels)
        else:
            alpha = bytearray(w * h)
            decoder.decode(pixels, alpha)
            if opacity < 255:
                for i in range(len(alpha)):
                    alpha[i] = alpha[i] * opacity // 255
        self.bitmap_bytes += len(pixels) + (len(alpha) if alpha is not None else 0)
        return Sprite(name, Bitmap(w, h, pixels, alpha))
