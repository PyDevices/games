# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT

"""Write Slingshot Moon's pictures to ../images/ as SVG.

    .toolbox/bin/python slingshot_moon/tools/make_art.py

svgio (the board's SVG drawer) leaves out clip paths, masks, filters and
``<use>``, and mis-places a radial gradient's focal point. So everything here
is shapes that already stay inside the planet's outline, gradients in user
space, and light from the upper left. Edit the numbers and run it again.
"""

import math
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "images")
# The game fills the sky behind the dawn with this, the colour of the dawn picture's left edge.
DAWN_EDGE = "#c8567a"
HEAD = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="%s">'


def f(v):
    s = ("%.2f" % v).rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def stops(items):
    return "".join(
        '<stop offset="%s" stop-color="%s"%s/>' % (f(o), c, "" if a >= 1 else ' stop-opacity="%s"' % f(a))
        for o, c, a in items
    )


def rgrad(gid, cx, cy, r, items):
    return '<radialGradient id="%s" gradientUnits="userSpaceOnUse" cx="%s" cy="%s" r="%s">%s</radialGradient>' % (
        gid, f(cx), f(cy), f(r), stops(items))


def lgrad(gid, x1, y1, x2, y2, items):
    return '<linearGradient id="%s" gradientUnits="userSpaceOnUse" x1="%s" y1="%s" x2="%s" y2="%s">%s</linearGradient>' % (
        gid, f(x1), f(y1), f(x2), f(y2), stops(items))


def write(name, text):
    with open(os.path.join(OUT, name + ".svg"), "w") as fh:
        fh.write(text + "\n")


def band(cx, cy, R, ya, yb, fill, op=1.0, wob=0.0, wob2=None):
    """The part of the circle between two horizontal lines, as a path that stays inside it."""
    ya = max(ya, cy - R + 0.01)
    yb = min(yb, cy + R - 0.01)
    xa = math.sqrt(max(R * R - (ya - cy) ** 2, 0.0))
    xb = math.sqrt(max(R * R - (yb - cy) ** 2, 0.0))
    wob2 = wob if wob2 is None else wob2
    w = 2 * xa
    d = "M%s %s" % (f(cx - xa), f(ya))
    if wob:
        d += "C%s %s %s %s %s %s" % (f(cx - xa + w * .3), f(ya + wob), f(cx + xa - w * .3), f(ya - wob), f(cx + xa), f(ya))
    else:
        d += "L%s %s" % (f(cx + xa), f(ya))
    d += "A%s %s 0 0 1 %s %s" % (f(R), f(R), f(cx + xb), f(yb))
    w2 = 2 * xb
    if wob2:
        d += "C%s %s %s %s %s %s" % (f(cx + xb - w2 * .3), f(yb - wob2), f(cx - xb + w2 * .3), f(yb + wob2), f(cx - xb), f(yb))
    else:
        d += "L%s %s" % (f(cx - xb), f(yb))
    d += "A%s %s 0 0 1 %s %s Z" % (f(R), f(R), f(cx - xa), f(ya))
    return '<path d="%s" fill="%s"%s/>' % (d, fill, "" if op >= 1 else ' fill-opacity="%s"' % f(op))


def crater(x, y, r, squash=1.0, rot=0, dark="#5c6a3a", lit="#c9d894"):
    """A bowl lit from the upper left: dark inside, a bright lip on the far wall."""
    t = ' transform="rotate(%s %s %s)"' % (f(rot), f(x), f(y)) if rot else ""
    return (
        '<g%s>' % t
        + '<ellipse cx="%s" cy="%s" rx="%s" ry="%s" fill="%s" fill-opacity="0.55"/>' % (f(x), f(y), f(r), f(r * squash), dark)
        + '<ellipse cx="%s" cy="%s" rx="%s" ry="%s" fill="%s" fill-opacity="0.45"/>' % (f(x - r * .12), f(y - r * .12 * squash), f(r * .82), f(r * .82 * squash), dark)
        + '<path d="M%s %s A%s %s 0 0 0 %s %s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round" stroke-opacity="0.8"/>' % (
            f(x + r * .95), f(y + r * .3 * squash), f(r), f(r * squash), f(x - r * .3), f(y + r * .95 * squash), lit, f(max(r * .22, .6)))
        + '<path d="M%s %s A%s %s 0 0 1 %s %s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round" stroke-opacity="0.35"/>' % (
            f(x - r * .95), f(y - r * .3 * squash), f(r), f(r * squash), f(x + r * .3), f(y - r * .95 * squash), dark, f(max(r * .2, .5)))
        + "</g>"
    )


def sphere(prefix, base, light, shade, deep, halo=None, spec=0.5, rim=("#ffffff", "#ff9a6a"), R=42, shadow="#1a1244", haloa=0.42):
    """Shared lighting, for a body of radius R at the middle. Returns (defs, back, body, shading on top)."""
    k = R / 42.0
    lx, ly = 50 - 16 * k, 50 - 19 * k
    defs = [
        rgrad(prefix + "b", lx, ly, 78 * k, [(0, light, 1), (0.34, base, 1), (0.7, shade, 1), (1, deep, 1)]),
        rgrad(prefix + "s", lx - 1, ly - 1, 86 * k, [(0, shadow, 0), (0.5, shadow, 0), (0.8, shadow, 0.4), (1, shadow, 0.72)]),
        lgrad(prefix + "r", 50 - 32 * k, 50 - 36 * k, 50 + 34 * k, 50 + 40 * k, [(0, rim[0], 0.55), (0.3, rim[0], 0), (0.7, rim[1], 0), (1, rim[1], 0.5)]),
        rgrad(prefix + "p", 50 - 17 * k, 50 - 21 * k, 13 * k, [(0, "#ffffff", spec), (0.5, "#ffffff", spec * .35), (1, "#ffffff", 0)]),
    ]
    back = ""
    if halo:
        defs.append(rgrad(prefix + "h", 50, 50, 50, [(0, halo, 0), (R / 50 - 0.05, halo, 0), (R / 50 + .01, halo, haloa), (R / 50 + 0.08, halo, haloa * .4), (1, halo, 0)]))
        back = '<circle cx="50" cy="50" r="50" fill="url(#%sh)"/>' % prefix
    body = '<circle cx="50" cy="50" r="%s" fill="url(#%sb)"/>' % (f(R), prefix)
    top = (
        '<circle cx="50" cy="50" r="%s" fill="url(#%ss)"/>' % (f(R), prefix)
        + '<circle cx="50" cy="50" r="%s" fill="none" stroke="url(#%sr)" stroke-width="%s"/>' % (f(R - 1.1 * k), prefix, f(2.2 * k))
        + '<ellipse cx="%s" cy="%s" rx="%s" ry="%s" transform="rotate(-38 %s %s)" fill="url(#%sp)"/>' % (
            f(50 - 17 * k), f(50 - 21 * k), f(13 * k), f(8.5 * k), f(50 - 17 * k), f(50 - 21 * k), prefix)
    )
    return "".join(defs), back, body, top


def planet(name, prefix, colors, detail, halo, spec=0.5, rim=("#ffffff", "#ff9a6a"), shadow="#1a1244", after="", haloa=0.42):
    defs, back, body, top = sphere(prefix, *colors, halo=halo, spec=spec, rim=rim, shadow=shadow, haloa=haloa)
    d2, det = detail
    write(name, HEAD % "0 0 100 100" + "<defs>" + defs + d2 + "</defs>" + back + body + det + top + after + "</svg>")


# --------------------------------------------------------------------- planets

def giant():
    bands = [(8, 15, "#f6d9a0", .5), (15, 24, "#b8672e", .45), (24, 29, "#f8e2b4", .55), (29, 41, "#c9792f", .5),
             (41, 46, "#f6d28c", .6), (46, 52, "#9c4f26", .5), (52, 60, "#f2c779", .5), (60, 64, "#7c3a20", .45),
             (64, 74, "#e9b361", .5), (74, 80, "#a95a2b", .4), (80, 90, "#f1cd90", .5)]
    s = '<g transform="rotate(-9 50 50)">'
    for i, (a, b, c, o) in enumerate(bands):
        s += band(50, 50, 42, a, b, c, o, wob=1.8 if 14 < a < 80 else 0, wob2=1.4 if 14 < a < 80 else 0)
    # swirls on the band edges
    for y, x0, x1, c in ((40.5, 12, 50, "#fff0cc"), (59.5, 38, 84, "#7c3a20"), (23.5, 30, 72, "#fff0cc")):
        s += '<path d="M%s %sC%s %s %s %s %s %s" fill="none" stroke="%s" stroke-width="1.1" stroke-linecap="round" stroke-opacity="0.4"/>' % (
            f(x0), f(y), f(x0 + 14), f(y - 2.5), f(x1 - 14), f(y + 2.5), f(x1), f(y), c)
    s += "</g>"
    # the storm: a coral oval with a lit rim and a pale eye
    s += ('<g transform="rotate(-9 50 50)">'
          '<ellipse cx="63" cy="63" rx="10.5" ry="6.4" fill="#e0603a" fill-opacity="0.9"/>'
          '<ellipse cx="63" cy="63" rx="10.5" ry="6.4" fill="none" stroke="#ffd6a0" stroke-width="1.2" stroke-opacity="0.6"/>'
          '<ellipse cx="64" cy="63.4" rx="6" ry="3.4" fill="#f58a52" fill-opacity="0.9"/>'
          '<ellipse cx="64.5" cy="63.6" rx="2.6" ry="1.5" fill="#ffd9a8" fill-opacity="0.85"/></g>')
    planet("planet_giant", "gi", ("#e8a85a", "#fbd08c", "#b9602c", "#5a2a3e"), ("", s), "#ffc27a", spec=0.35)


def rock():
    s = ""
    for x, y, r, q, rot in ((34, 40, 9, .9, 20), (60, 32, 5.5, .8, 40), (62, 58, 11, .75, 35), (30, 66, 6.5, .65, -25),
                            (48, 52, 4, .9, 0), (73, 45, 3.6, .6, 60), (48, 74, 4.6, .55, 0), (47, 25, 4, .6, 0), (22, 52, 3, .8, 0)):
        s += crater(x, y, r, q, rot, "#46512a", "#d4e3a2")
    # dust speckle
    for x, y, r in ((42, 30, .7), (55, 45, .8), (38, 55, .6), (70, 66, .7), (52, 62, .6), (27, 43, .6), (66, 40, .5)):
        s += '<circle cx="%s" cy="%s" r="%s" fill="#e8f2b8" fill-opacity="0.45"/>' % (f(x), f(y), f(r))
    planet("planet_rock", "rk", ("#98ae66", "#cddc92", "#667d3e", "#2c3a2e"), ("", s), "#b6d07a", spec=0.22,
           rim=("#f4ffd0", "#e89060"))


def ocean():
    cont = ""
    # continents (moss) kept well inside the limb
    cont += '<path d="M24 38C26 28 38 24 46 27C52 29 50 36 44 38C48 44 42 52 34 50C28 49 22 45 24 38Z" fill="#7a9a46" fill-opacity="0.92"/>'
    cont += '<path d="M24 38C26 28 38 24 46 27C52 29 50 36 44 38" fill="none" stroke="#c6dc82" stroke-width="1.1" stroke-opacity="0.6" stroke-linecap="round"/>'
    cont += '<path d="M56 54C62 50 72 52 74 58C76 66 68 72 60 72C54 72 50 66 52 60C52 57 54 55 56 54Z" fill="#6f8f3e" fill-opacity="0.92"/>'
    cont += '<path d="M56 54C62 50 72 52 74 58" fill="none" stroke="#c6dc82" stroke-width="1.1" stroke-opacity="0.6" stroke-linecap="round"/>'
    cont += '<path d="M62 30C66 27 72 29 71 34C70 38 64 38 62 35Z" fill="#7a9a46" fill-opacity="0.85"/>'
    # shallows round the land
    cont += '<path d="M20 40C22 24 40 20 50 25" fill="none" stroke="#8fe6d8" stroke-width="2.2" stroke-opacity="0.35" stroke-linecap="round"/>'
    # ice caps
    cont += band(50, 50, 42, 8, 15, "#f2fbff", .85, wob=0, wob2=2.2)
    cont += band(50, 50, 42, 86, 92, "#e6f6ff", .7, wob=2, wob2=0)
    # cloud wisps
    for d, w in (("M18 58C28 54 40 60 50 56", 2.6), ("M52 40C62 36 74 40 82 36", 2.2), ("M30 78C42 74 56 80 66 76", 2.4), ("M26 24C34 21 40 22 46 20", 1.8)):
        cont += '<path d="%s" fill="none" stroke="#ffffff" stroke-width="%s" stroke-linecap="round" stroke-opacity="0.5"/>' % (d, w)
    planet("planet_ocean", "oc", ("#2b9fb0", "#7fe0d2", "#16708e", "#162a5a"), ("", cont), "#7de8e0", spec=0.62,
           rim=("#e0fffa", "#5a8cff"))


def lava():
    main = ["M22 46L33 42L40 50L52 47L60 54L74 50", "M52 47L56 38L50 30L54 22", "M40 50L36 60L42 68L40 76", "M60 54L64 64L58 72L62 80"]
    twig = ["M33 42L28 32L34 26", "M56 38L66 34L76 38", "M36 60L26 64L22 58", "M64 64L74 66L80 60", "M42 68L52 74L58 72", "M60 54L68 46L72 40", "M40 50L30 52"]
    cracks = ""
    for ps, w in ((main, 1.0), (twig, 0.7)):
        for d in ps:
            cracks += '<path d="%s" fill="none" stroke="#ff6a1a" stroke-width="%s" stroke-linecap="round" stroke-linejoin="round" stroke-opacity="0.3"/>' % (d, f(8 * w))
    for ps, w in ((main, 1.0), (twig, 0.7)):
        for d in ps:
            cracks += '<path d="%s" fill="none" stroke="#ff8a22" stroke-width="%s" stroke-linecap="round" stroke-linejoin="round" stroke-opacity="0.95"/>' % (d, f(3.4 * w))
    for ps, w in ((main, 1.0), (twig, 0.7)):
        for d in ps:
            cracks += '<path d="%s" fill="none" stroke="#ffe8a0" stroke-width="%s" stroke-linecap="round" stroke-linejoin="round" stroke-opacity="0.95"/>' % (d, f(1.3 * w))
    for x, y, r in ((40, 50, 3.6), (52, 47, 3.2), (60, 54, 3.8), (56, 38, 2.8), (64, 64, 3), (42, 68, 2.6), (33, 42, 2.6)):
        cracks += '<circle cx="%s" cy="%s" r="%s" fill="#ff9a2a" fill-opacity="0.9"/><circle cx="%s" cy="%s" r="%s" fill="#fff0a0" fill-opacity="0.9"/>' % (f(x), f(y), f(r), f(x - .3), f(y - .3), f(r * .5))
    plates = "".join('<path d="%s" fill="none" stroke="#3a1428" stroke-width="1.6" stroke-opacity="0.45" stroke-linecap="round"/>' % d for d in ("M20 30C30 24 46 22 58 24", "M28 74C40 82 56 84 68 76", "M74 28C80 34 82 40 82 46"))
    defs, back, body, top = sphere("lv", "#8a3440", "#d07068", "#5a2038", "#220e2c", halo="#ff7a3a", spec=0.2, rim=("#ffc8a0", "#ff6a2a"), shadow="#1a0a28", haloa=0.6)
    # cracks glow over the shading, so the dark side is still lit
    write("planet_lava", HEAD % "0 0 100 100" + "<defs>" + defs + "</defs>" + back + body + plates + ('<circle cx="50" cy="50" r="42" fill="url(#lvs)"/>') + cracks
          + '<circle cx="50" cy="50" r="40.9" fill="none" stroke="url(#lvr)" stroke-width="2.2"/>'
          + '<ellipse cx="33" cy="29" rx="13" ry="8.5" transform="rotate(-38 33 29)" fill="url(#lvp)"/>' + "</svg>")


def ice():
    s = ""
    s += band(50, 50, 42, 20, 30, "#ffffff", .22, wob=2, wob2=1.6)
    s += band(50, 50, 42, 44, 53, "#8cc4ee", .34, wob=1.5, wob2=2)
    s += band(50, 50, 42, 66, 76, "#ffffff", .2, wob=2, wob2=2)
    s += band(50, 50, 42, 8, 16, "#ffffff", .5, wob2=2)
    for x, y, rx, ry, rot in ((36, 36, 11, 5, -25), (62, 58, 13, 5.5, -20), (44, 70, 9, 3.6, -10), (66, 34, 7, 3.2, -30)):
        s += '<ellipse cx="%s" cy="%s" rx="%s" ry="%s" transform="rotate(%s %s %s)" fill="#ffffff" fill-opacity="0.38"/>' % (f(x), f(y), f(rx), f(ry), rot, f(x), f(y))
    for d in ("M24 44L36 48L42 56L56 54L64 62L78 60", "M42 56L40 68L48 76", "M56 54L58 42L68 36", "M36 48L34 36L42 28", "M64 62L66 74"):
        s += '<path d="%s" fill="none" stroke="#3f74b8" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" stroke-opacity="0.55"/>' % d
        s += '<path d="%s" fill="none" stroke="#ffffff" stroke-width="0.9" stroke-linecap="round" stroke-linejoin="round" stroke-opacity="0.8" transform="translate(-1 -1)"/>' % d
    for x, y, r in ((40, 38, 1.3), (62, 64, 1.1), (30, 56, .9), (56, 32, .9), (70, 50, 1.0), (46, 62, .9)):
        s += '<circle cx="%s" cy="%s" r="%s" fill="#ffffff" fill-opacity="0.85"/>' % (f(x), f(y), f(r))
    planet("planet_ice", "ic", ("#bfe4f6", "#f2fbff", "#7aaee0", "#2e3f84"), ("", s), "#bfe8ff", spec=0.7,
           rim=("#ffffff", "#8ab0ff"), shadow="#1a1a5a")


def ringed():
    """Body radius 28; the ring's back half goes behind it, the front half over it."""
    R = 28
    tilt = -17

    def half(rx_in, rx_out, ratio, front, fill, op):
        ry_i, ry_o = rx_in * ratio, rx_out * ratio
        if front:
            d = "M%s 0A%s %s 0 0 0 %s 0L%s 0A%s %s 0 0 1 %s 0Z" % (f(-rx_out), f(rx_out), f(ry_o), f(rx_out), f(rx_in), f(rx_in), f(ry_i), f(-rx_in))
        else:
            d = "M%s 0A%s %s 0 0 1 %s 0L%s 0A%s %s 0 0 0 %s 0Z" % (f(-rx_out), f(rx_out), f(ry_o), f(rx_out), f(rx_in), f(rx_in), f(ry_i), f(-rx_in))
        return '<path d="%s" fill="%s" fill-opacity="%s"/>' % (d, fill, f(op))

    zones = [(35, 38, "url(#rgA)", .95), (38.6, 40.4, "url(#rgB)", .8), (41.3, 47.5, "url(#rgA)", .92)]
    ratio = 0.27
    back = '<g transform="translate(50 50) rotate(%s)">' % tilt
    frontp = '<g transform="translate(50 50) rotate(%s)">' % tilt
    for a, b, fill, op in zones:
        back += half(a, b, ratio, False, fill, op * .78)
        frontp += half(a, b, ratio, True, fill, op)
    back += "</g>"
    frontp += "</g>"
    defs = (lgrad("rgA", -48, 0, 48, 0, [(0, "#fff3d8", 1), (0.5, "#e8c89a", 1), (1, "#a8805e", 1)])
            + lgrad("rgB", -48, 0, 48, 0, [(0, "#d7b890", 1), (1, "#7e5a4a", 1)]))
    # a shadow of the ring across the planet's face
    cast = '<g transform="rotate(%s 50 50)">' % tilt + band(50, 50, R, 44, 49, "#1a1040", .32, wob=0) + "</g>"
    sdefs, _back, body, top = sphere("rg", "#a874d8", "#e6c4ff", "#6a3ea0", "#241a5c", halo="#d8a8ff", spec=0.4, R=R, rim=("#ffe6ff", "#ff8aa8"))
    # a few soft bands on the violet world
    s = '<g transform="rotate(%s 50 50)">' % tilt
    for a, b, c, o in ((26, 32, "#f0d4ff", .35), (36, 40, "#4a2a80", .3), (52, 57, "#f4d0ff", .3), (62, 66, "#4a2a80", .28)):
        s += band(50, 50, R, a, b, c, o, wob=1)
    s += "</g>"
    write("planet_ringed", HEAD % "0 0 100 100" + "<defs>" + sdefs + defs + "</defs>" + _back
          + back + body + s + top + cast + frontp + "</svg>")


def moon():
    s = ""
    for x, y, r, q, rot in ((34, 38, 11, .95, 20), (62, 30, 6, .85, 30), (64, 58, 13, .8, 35), (32, 68, 8, .7, -20), (50, 52, 4.5, .9, 0), (78, 46, 4.5, .6, 70), (48, 80, 5.5, .5, 0)):
        s += crater(x, y, r, q, rot, "#6c6674", "#f4eee2")
    defs, back, body, top = sphere("mn", "#d4cbc0", "#f7f1e6", "#8f889a", "#34304e", halo=None, spec=0.25, R=46, rim=("#ffffff", "#ffb48a"))
    write("moon", HEAD % "0 0 100 100" + "<defs>" + defs + "</defs>" + body + s + top + "</svg>")


# ----------------------------------------------------------------------- comet

def comet():
    defs = (
        rgrad("cg", 50, 50, 50, [(0, "#fff1c2", .75), (0.3, "#ffc968", .5), (0.62, "#ff8a5a", .2), (1, "#ff6a8a", 0)])
        + lgrad("cf", 0, 50, 54, 50, [(0, "#ff8a6a", 0), (0.5, "#ffb872", .5), (1, "#fff0b8", .95)])
        + rgrad("ch", 44, 43, 24, [(0, "#ffffff", 1), (0.38, "#fff4cc", 1), (0.72, "#ffd070", 1), (1, "#f59a40", 1)])
        + rgrad("cs", 50, 50, 21, [(0, "#ff7a3a", 0), (0.7, "#ff7a3a", 0), (1, "#c8431f", .55)])
    )
    wedge = lambda x, h, fill, op: '<path d="M52 %sC%s %s %s %s %s 50C%s %s %s %s 52 %sZ" fill="%s" fill-opacity="%s"/>' % (
        f(50 - h), f(52 - 30), f(50 - h * .8), f(x + 14), f(50 - h * .25), f(x), f(x + 14), f(50 + h * .25), f(52 - 30), f(50 + h * .8), f(50 + h), fill, f(op))
    body = (
        '<circle cx="50" cy="50" r="50" fill="url(#cg)"/>'
        + wedge(2, 21, "url(#cf)", .28) + wedge(4, 14, "url(#cf)", .4) + wedge(10, 7, "#fff2c8", .3)
        + '<circle cx="50" cy="50" r="19.5" fill="url(#ch)"/>'
        '<circle cx="50" cy="50" r="19.5" fill="url(#cs)"/>'
        '<ellipse cx="43" cy="42.5" rx="7.5" ry="4.6" transform="rotate(-38 43 42.5)" fill="#ffffff" fill-opacity="0.8"/>'
    )
    write("comet", HEAD % "0 0 100 100" + "<defs>" + defs + "</defs>" + body + "</svg>")


def tail():
    defs = rgrad("tg", 32, 32, 32, [(0, "#fff6d8", .95), (0.28, "#ffd27e", .75), (0.6, "#ff9a6a", .36), (1, "#ff6a9a", 0)])
    write("tail", HEAD % "0 0 64 64" + "<defs>" + defs + '</defs><circle cx="32" cy="32" r="32" fill="url(#tg)"/></svg>')


# ------------------------------------------------------------ dust and stars

def star4(cx, cy, r, w, rot=0):
    """A four-pointed glint: long thin spikes, a pinched waist."""
    pts = "M%s %sQ%s %s %s %sQ%s %s %s %sQ%s %s %s %sQ%s %s %s %sZ" % (
        f(cx), f(cy - r), f(cx + w), f(cy - w), f(cx + r), f(cy),
        f(cx + w), f(cy + w), f(cx), f(cy + r),
        f(cx - w), f(cy + w), f(cx - r), f(cy),
        f(cx - w), f(cy - w), f(cx), f(cy - r))
    t = ' transform="rotate(%s %s %s)"' % (f(rot), f(cx), f(cy)) if rot else ""
    return pts, t


def mote(name, big, small, halo, core):
    """Stardust: a soft gold glow, a four-point glint, and a second glint turned 45 degrees."""
    defs = (rgrad("mh", 12, 12, 12, [(0, "#fff0b0", halo), (0.4, "#ffc560", halo * .55), (1, "#ff9a5a", 0)])
            + rgrad("mc", 12, 12, big, [(0, "#ffffff", 1), (0.55, "#fff0a8", 1), (1, "#ffc45a", 1)]))
    d1, t1 = star4(12, 12, big, 1.5)
    d2, t2 = star4(12, 12, small, 1.1, 45)
    body = ('<circle cx="12" cy="12" r="12" fill="url(#mh)"/>'
            '<path d="%s"%s fill="#ffd98a" fill-opacity="0.75"/>' % (d2, t2)
            + '<path d="%s"%s fill="url(#mc)"/>' % (d1, t1)
            + '<circle cx="12" cy="12" r="%s" fill="#ffffff"/>' % f(core))
    write(name, HEAD % "0 0 24 24" + "<defs>" + defs + "</defs>" + body + "</svg>")


def stars():
    # Solid layers, no gradient: svgio reads a gradient at each pixel's corner, which at 2 px leaves one pixel lit.
    write("star_small", HEAD % "0 0 8 8" + '<rect width="8" height="8" fill="#9fb4ff" fill-opacity="0.16"/>'
          '<circle cx="4" cy="4" r="3.6" fill="#c4d2ff" fill-opacity="0.4"/><circle cx="4" cy="4" r="2.4" fill="#ffffff" fill-opacity="0.95"/></svg>')
    d = (rgrad("bh", 8, 8, 8, [(0, "#e8efff", .6), (0.35, "#b4c4ff", .28), (1, "#8090ff", 0)]))
    write("star_big", HEAD % "0 0 16 16" + "<defs>" + d + '</defs><circle cx="8" cy="8" r="8" fill="url(#bh)"/>'
          '<path d="M8 1.2Q8.7 7.3 14.8 8Q8.7 8.7 8 14.8Q7.3 8.7 1.2 8Q7.3 7.3 8 1.2Z" fill="#ffffff" fill-opacity="0.75"/>'
          '<circle cx="8" cy="8" r="2.2" fill="#ffffff"/></svg>')


# ------------------------------------------------------------------------ dawn

def dawn():
    """160 x 480. Rose on the left edge (the flat colour the game fills behind it), fading through peach to nothing on the right."""
    defs = (
        lgrad("dh", 0, 0, 160, 0, [(0, DAWN_EDGE, 1), (0.16, "#d8607c", .94), (0.45, "#f09484", .62), (0.74, "#ffc498", .26), (1, "#ffd8a8", 0)])
        + rgrad("dt", 0, 0, 230, [(0, "#6a2a78", .42), (1, "#6a2a78", 0)])
        + rgrad("dg", 20, 480, 150, [(0, "#fff2cc", .8), (0.35, "#ffd09a", .45), (1, "#ffb08a", 0)])
        + lgrad("dr", 0, 480, 150, 90, [(0, "#fff0d0", .8), (0.55, "#fff0d0", .22), (1, "#fff0d0", 0)])
    )
    rays = ""
    for x, w, o in ((10, 22, .55), (46, 13, .5), (78, 8, .42)):
        rays += '<path d="M%s 480L%s 480L%s 90L%s 90Z" fill="url(#dr)" fill-opacity="%s"/>' % (f(x), f(x + w), f(x + w * 1.8 + 40), f(x + 40), f(o))
    body = ('<rect width="160" height="480" fill="url(#dh)"/><rect width="160" height="480" fill="url(#dt)"/>' + rays
            + '<rect y="240" width="160" height="240" fill="url(#dg)"/>')
    write("dawn", HEAD % "0 0 160 480" + "<defs>" + defs + "</defs>" + body + "</svg>")


# ----------------------------------------------------------------------- title

# Each letter is strokes on a grid 100 tall: cap height 0-70, x-height 30-70, descender to 100.
GLYPHS = {
    "S": (56, ["M52 15C48 6 38 3 28 3C14 3 8 11 8 19C8 32 22 33 32 36C44 39 52 42 52 52C52 62 42 68 28 68C16 68 7 63 4 54"], []),
    "l": (10, ["M5 0L5 70"], []),
    "i": (10, ["M5 30L5 70"], [(5, 8, 7.5)]),
    "n": (50, ["M7 70L7 30M7 47C9 35 19 30 27 30C37 30 43 37 43 48L43 70"], []),
    "g": (50, ["M43 30L43 80C43 94 33 100 22 100C13 100 6 96 3 89"], [("bowl", 23, 50, 19)]),
    "s": (40, ["M35 38C32 32 27 30 21 30C12 30 8 35 8 40C8 48 15 49 22 51C31 53 36 56 36 61C36 67 29 70 21 70C13 70 8 67 5 61"], []),
    "h": (50, ["M7 0L7 70M7 47C9 35 19 30 27 30C37 30 43 37 43 48L43 70"], []),
    "o": (50, [], [("bowl", 24, 50, 19)]),
    "t": (34, ["M18 8L18 58C18 66 22 70 32 70M5 30L32 30"], []),
    "M": (68, ["M6 70L6 3L34 46L62 3L62 70"], []),
}


def title():
    word = ["S", "l", "i", "n", "g", "s", "h", "o", "o", "t"]
    word = ["S", "l", "i", "n", "g", "s", "h", "o", "t", " ", "M", "o", "o", "n"]
    gap = 10.0
    x = 14.0
    paths, circles, bowls = [], [], []
    for ch in word:
        if ch == " ":
            x += 22
            continue
        w, ps, extra = GLYPHS[ch]
        for p in ps:
            paths.append('<path transform="translate(%s 14)" d="%s"/>' % (f(x), p))
        for e in extra:
            if e[0] == "bowl":
                bowls.append((x + e[1], 14 + e[2], e[3]))
            else:
                circles.append((x + e[0], 14 + e[1], e[2]))
        x += w + gap
    W = x - gap + 14
    H = 135
    P = "".join(paths)
    stroke = lambda w, col, op=1.0, extra="": '<g fill="none" stroke="%s" stroke-width="%s" stroke-opacity="%s" stroke-linecap="round" stroke-linejoin="round"%s>%s%s</g>' % (
        col, f(w), f(op), extra, P, "".join('<circle cx="%s" cy="%s" r="%s"/>' % (f(a), f(b), f(c)) for a, b, c in bowls))
    dots = lambda r, fill, op=1.0, dx=0, dy=0: "".join('<circle cx="%s" cy="%s" r="%s" fill="%s" fill-opacity="%s"/>' % (f(a + dx), f(b + dy), f(r), fill, f(op)) for a, b, c in circles)
    defs = (lgrad("tf", 0, 10, 0, 112, [(0, "#fff6dc", 1), (0.38, "#ffd9a0", 1), (0.72, "#ff9a86", 1), (1, "#d8528a", 1)])
            + lgrad("th", 0, 0, 0, 110, [(0, "#ffffff", .8), (1, "#ffffff", 0)]))
    layers = (
        stroke(25, "#ff7a9a", .22)
        + dots(11.5, "#ff7a9a", .22)
        + stroke(20, "#2c1450")
        + dots(10, "#2c1450")
        + stroke(15, "#7a2f6a", 1, ' transform="translate(0 2.2)"')
        + dots(7.2, "#7a2f6a", 1, 0, 2.2)
        + stroke(14.5, "url(#tf)")
        + dots(6.8, "url(#tf)")
        + stroke(3.4, "url(#th)", .75, ' transform="translate(-2.2 -2.6)"')
        + dots(2.4, "#ffffff", .8, -1.8, -2.2)
    )
    write("title", HEAD % ("0 0 %s %s" % (f(W), H)) + "<defs>" + defs + "</defs>" + layers + "</svg>")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    giant(); rock(); ocean(); lava(); ice(); ringed(); moon()
    comet(); tail()
    mote("mote_1", 11.2, 6.0, 0.7, 2.8)
    mote("mote_2", 7.0, 9.4, 0.95, 3.2)
    stars(); dawn(); title()
    print("wrote", sorted(os.listdir(OUT)))
