# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
"""Rasterize the game's SVGs once at the size of the display."""

from array import array
from math import ceil, cos, radians, sin
from sys import implementation

from gamekit import Art, Bitmap
from gamekit.colors import rgba, to565
from gamekit.text import get_font, layout
from pygraphics import GS8, RGB565, FrameBuffer
from sky import PLANET_NAMES, UNIT, sine
from svgio import SvgDecoder

draw_small_stars = stamp_ring = None
if implementation.name == "micropython":
    try:
        import raster
    except SyntaxError as exc:
        # Some ports compile Python but do not support the Viper decorator.
        if "invalid micropython decorator" not in str(exc):
            raise
    else:
        draw_small_stars = raster.draw_small_stars
        stamp_ring = raster.stamp_ring


SKY = 0x0e1034
DAWN_COLOR = 0xc8567a
SKY_565 = to565(*rgba(SKY)[:3])
STAR_COLOR = to565(109, 120, 158)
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
    """Retain the native pixels and their centre offset."""

    def __init__(self, name, bitmap):
        self.w, self.h = bitmap.w, bitmap.h
        self.cx, self.cy = self.w // 2, self.h // 2
        self.bitmap = bitmap
        self.pix, self.alpha = bitmap.pix, bitmap.alpha
        self.art = Art(name, (self.w, self.h), bitmap=bitmap)

    def draw(self, canvas, x, y, direct):
        x -= self.cx
        y -= self.cy
        w, h = self.w, self.h
        if x >= canvas.width or y >= canvas.height or x + w <= 0 or y + h <= 0:
            return False
        if direct:
            canvas.fb.blit_blend(self.pix, self.alpha, x, y, w, h)
        elif canvas.scale == 1 and not canvas.letterboxed:
            canvas.blit(self.bitmap, x, y)
        else:
            canvas.blit(self.art.bitmap(canvas.scale), canvas.dx(x), canvas.dy(y))
        return True


_RING_OFFSETS = array("H", (component + UNIT for point in _RING_POINTS for component in point))


def draw_ring(canvas, x, y, radius, hot):
    """Stamp the sparse circle into the RGB565 frame after the sky clear."""
    width, height = canvas.screen_w, canvas.screen_h
    if x + radius < 0 or x - radius >= width:
        return
    color = _RING_COLORS[hot]
    if stamp_ring is not None:
        stamp_ring(canvas.buf, x, y, radius, _RING_OFFSETS, width, height, color)
        return
    pixels = canvas.buf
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

    def __init__(self, base, size, color, direct):
        self.direct = direct
        self.font = get_font(base, None, size)
        self.color = rgba(color)[:3]
        self.rgb565 = to565(*self.color)
        self.mask = None

    def set(self, text):
        if text:
            self.mask, self.w, self.h = layout(self.font, text, None, "left", 1.0)
        else:
            self.mask = None

    def draw(self, canvas, x, y, anchor=0):
        mask = self.mask
        if mask is not None:
            w, h = self.w, self.h
            x -= w * anchor // 2
            y -= h // 2
            if self.direct:
                canvas.fb.blit_alpha(mask, x, y, w, h, self.rgb565)
            else:
                canvas.blend_mask(mask, w, h, x, y, self.color)


def _mask_frame(mask, width, height):
    return FrameBuffer(mask, width, height, GS8, areas=False)


class CounterLabel(Label):
    """Set a built-in fixed-width label by copying only the digits that change."""

    def __init__(self, base, size, color, direct, prefix, digits=None):
        super().__init__(base, size, color, direct)
        mask, self.prefix_width, self.h = self.font.line(prefix)
        self.prefix = _mask_frame(mask, self.prefix_width, self.h)
        self.digit_width = self.font.width("0")
        self.digits = digits if digits is not None else tuple(
            _mask_frame(*self.font.line(digit)) for digit in "0123456789"
        )
        self.value = -1
        self.w = 0
        self._reserve(10)

    def _reserve(self, count):
        # Each width interprets the same storage with its own row stride.
        self.buffer = bytearray((self.prefix_width + count * self.digit_width) * self.h)
        self.views = tuple(
            _mask_frame(self.buffer, self.prefix_width + n * self.digit_width, self.h)
            for n in range(1, count + 1)
        )
        self.mask = None

    def set(self, value):
        if value is None:
            self.mask = None
            return
        count = 1
        remaining = value
        while remaining >= 10:
            remaining //= 10
            count += 1
        if count > len(self.views):
            self._reserve(count)
        width = self.prefix_width + count * self.digit_width
        frame = self.views[count - 1]
        previous = self.value
        if self.mask is None or width != self.w:
            frame.blit(self.prefix, 0, 0)
            previous = -1
        self.value = value
        x = width
        while x > self.prefix_width and value != previous:
            x -= self.digit_width
            frame.blit(self.digits[value % 10], x, 0)
            value //= 10
            previous //= 10
        self.w = width
        self.mask = self.buffer


class CardLabel(Label):
    """A centred title or end label positioned once in device pixels."""

    def __init__(self, base, size, color, direct, canvas, pos):
        super().__init__(base, size * canvas.scale, color, direct)
        self.x = canvas.dx(pos[0])
        self.y = canvas.dy(pos[1])

    def draw(self, canvas):
        Label.draw(self, canvas, self.x, self.y, 1)


def _dawn_edge(bitmap):
    """Find the wavy front in each opaque scanline of the supplied art."""
    pixels = bitmap.pix
    w = bitmap.w
    low, high = SKY_565 & 255, SKY_565 >> 8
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
            dot = STAR_COLOR
            pixels = bytearray(bytes((dot & 255, dot >> 8)) * (size * size))
            self.stars = (Sprite("star_small", Bitmap(size, size, pixels)),
                          self._render(decoder, "star_big", self._read("star_big"), _width(15, height)))
            self.bitmap_bytes += len(pixels)
            self.dawn = self._render(decoder, "dawn", self._read("dawn"), None, height=height)
            self.dawn_edge = _dawn_edge(self.dawn.bitmap)
            self.dawn_fb = FrameBuffer(self.dawn.pix, self.dawn.w, self.dawn.h, RGB565, areas=False)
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
