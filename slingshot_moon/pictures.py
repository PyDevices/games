# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
"""Rasterize the game's artwork once at the size of the display."""

from gamekit import Art, Bitmap, screen
from svgio import SvgDecoder

from sky import UNIT, sine

PLANET_NAMES = ("planet_giant", "planet_rock", "planet_ringed", "planet_ocean", "planet_lava", "planet_ice")
PLANET_COLORS = (
    ("#fbe0a3", "#b46558", "#483053"),
    ("#ffb995", "#aa5968", "#523452"),
    ("#e5cdff", "#8564bb", "#41336b"),
    ("#9af3d9", "#387f94", "#263b71"),
    ("#ffe1a1", "#dc7655", "#623551"),
    ("#e0f8ff", "#70a3d2", "#364474"),
)
_DETAILS = (
    ('<path d="M7 38Q48 58 93 26M6 51Q49 68 92 40M9 65Q50 79 90 57" '
     'fill="none" stroke="#723f60" stroke-opacity=".45" stroke-width="5"/>'
     '<ellipse cx="65" cy="51" rx="14" ry="6" transform="rotate(-18 65 51)" fill="#f4b384"/>'),
    ('<g fill="#643c58" fill-opacity=".52"><circle cx="35" cy="34" r="10"/><circle cx="63" cy="56" r="14"/>'
     '<circle cx="37" cy="70" r="7"/><circle cx="66" cy="30" r="5"/></g>'),
    '<ellipse cx="50" cy="54" rx="47" ry="13" transform="rotate(-23 50 54)" fill="none" stroke="#d2b7f4" stroke-width="3"/>',
    '<path d="M19 25Q42 18 47 38T63 60L49 70 40 54 28 53ZM56 19L78 27 87 47 64 43Z" fill="#81cda7" fill-opacity=".7"/>',
    '<path d="M24 24L38 43 55 35 62 48 51 62 75 79M62 48L82 40M51 62L31 73" fill="none" stroke="#ffc16b" stroke-width="3"/>',
    '<path d="M27 20L45 42 62 36 78 54 54 73 39 55 20 61Z" fill="#c3eeff" fill-opacity=".4"/>',
)
_COMET = ('<defs><radialGradient id="g"><stop stop-color="#fff8d9"/><stop offset=".36" stop-color="#ffe1a3"/>'
          '<stop offset="1" stop-color="#ff9f73" stop-opacity="0"/></radialGradient></defs>'
          '<circle cx="50" cy="50" r="48" fill="url(#g)"/><circle cx="50" cy="50" r="20" fill="#fff7d4"/>')
_TAIL = ('<defs><radialGradient id="t"><stop stop-color="#ffe0a3" stop-opacity=".8"/>'
         '<stop offset="1" stop-color="#df7e8e" stop-opacity="0"/></radialGradient></defs>'
         '<circle cx="50" cy="50" r="48" fill="url(#t)"/>')
_DAWN = ('<defs><linearGradient id="d"><stop stop-color="#fbb08b"/><stop offset=".42" stop-color="#d97b8e"/>'
         '<stop offset=".76" stop-color="#9a5686" stop-opacity=".73"/>'
         '<stop offset="1" stop-color="#80518c" stop-opacity="0"/></linearGradient></defs>'
         '<path d="M0 0H100V750H0Z" fill="url(#d)"/>'
         '<path d="M38 0Q61 125 47 252T51 494Q63 629 39 750H0V0Z" fill="#ffd0a5" fill-opacity=".23"/>'
         '<path d="M66 0Q83 172 64 337T66 630L71 750" fill="none" stroke="#ffd0a5" stroke-opacity=".25"/>')
_MOTE = '<path d="M50 3 60 39 96 50 60 61 50 97 39 61 4 50 39 39Z" fill="%s"/>'
_STAR = '<circle cx="50" cy="50" r="36" fill="%s"/>'


def _planet(kind):
    light, mid, dark = PLANET_COLORS[kind]
    return ('<defs><radialGradient id="p" cx="31%%" cy="25%%" r="76%%">'
            '<stop stop-color="%s"/><stop offset=".54" stop-color="%s"/>'
            '<stop offset="1" stop-color="%s"/></radialGradient>'
            '<clipPath id="disc"><circle cx="50" cy="50" r="46"/></clipPath></defs>'
            '<circle cx="50" cy="50" r="46" fill="url(#p)"/>%s') % (
                light, mid, dark,
                _DETAILS[kind] if kind == 2 else '<g clip-path="url(#disc)">' + _DETAILS[kind] + '</g>',
            )


def _ring(bright):
    color = "#f0cdad" if bright else "#677399"
    dots = []
    for i in range(44):
        phase = i * 65536 // 44
        x = 50 + 48 * sine(phase + 16384) / UNIT
        y = 50 + 48 * sine(phase) / UNIT
        dots.append('<circle cx="%.2f" cy="%.2f" r="%s" fill="%s"/>' % (x, y, "0.85" if bright else "0.55", color))
    return "".join(dots)


class Sprite:
    """Blit a retained bitmap using one mutable position."""

    def __init__(self, name, data, width, height):
        dec = SvgDecoder()
        try:
            original_w, original_h = dec.open(data)
        finally:
            dec.close()
        scale = height / original_h if width is None else width / original_w
        if height is not None:
            scale = min(scale, height / original_h)
        try:
            w, h = dec.open(data, scale=scale)
            pixels, alpha = bytearray(w * h * 2), bytearray(w * h)
            dec.decode(pixels, alpha)
        finally:
            dec.close()
        self.art = Art(name, (w, h), bitmap=Bitmap(w, h, pixels, alpha))
        self.w, self.h = w, h
        self.pos = [0, 0]

    def draw(self, x, y, width, height):
        x -= self.w // 2
        y -= self.h // 2
        if x >= width or y >= height or x + self.w <= 0 or y + self.h <= 0:
            return False
        self.pos[0], self.pos[1] = x, y
        screen.blit(self.art, self.pos)
        return True


class Pictures:
    def __init__(self, base, width, height, radii):
        self.base = base
        self.height = height
        self.planet = tuple(tuple(
            self.load(name, max(2, 2 * radius * height // (12 * UNIT)), fallback=_planet(kind))
            for kind, name in enumerate(PLANET_NAMES)) for radius in radii)
        ring_dim, ring_bright = _ring(False), _ring(True)
        self.rings = tuple((
            self.load("ring", 2 * (UNIT + 8 * radius // 5) * height // (12 * UNIT), fallback=ring_dim),
            self.load("ring_bright", 2 * (UNIT + 8 * radius // 5) * height // (12 * UNIT), fallback=ring_bright),
        ) for radius in radii)
        self.comet = self.load("comet", max(8, height // 30), fallback=_COMET)
        self.tail = tuple(self.load("tail", max(2, height // d), fallback=_TAIL) for d in (42, 63, 96))
        self.moon = self.load("moon", max(3, height // 45), fallback=_planet(1))
        self.motes = (self.load("mote_1", max(3, height // 68), fallback=_MOTE % "#f6c698"),
                      self.load("mote_2", max(4, height // 62), fallback=_MOTE % "#fff0bb"))
        self.stars = (self.load("star_small", max(1, height // 185), fallback=_STAR % "#707cae"),
                      self.load("star_big", max(2, height // 126), fallback=_STAR % "#a8b0d4"))
        self.dawn = self.load("dawn", None, height, fallback=_DAWN, source_height=750)
        self.title = self.load("title", width * 4 // 5, height * 3 // 10)
        self.end = self.load("end_card", width * 4 // 5, height // 5)

    def load(self, name, width, height=None, fallback=None, source_height=100):
        path = self.base + "/images/" + name + ".svg"
        try:
            with open(path, "rb") as file:
                svg = file.read()
        except OSError:
            if fallback is None:
                return None
            svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="%d" '
                   'viewBox="0 0 100 %d">%s</svg>' % (source_height, source_height, fallback)).encode()
        return Sprite(name, svg, width, height)
