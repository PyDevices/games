# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT

"""Write Slingshot Moon's pictures to ../images/ as SVG.

    .toolbox/bin/python slingshot_moon/tools/make_art.py

svgio (the board's SVG drawer) leaves out clip paths, masks, filters and
``<use>``, and mis-places a radial gradient's focal point. So everything here
is shapes that already stay inside the planet's outline, gradients in user
space, and light from the upper left. The game pays most for partly transparent
pixels, so every picture is an opaque body with a hard, anti-aliased edge: no
halos, glows or fades to clear. Atmosphere and glow are painted inside the body. Edit the numbers and run it again.
"""

import math
import os
import random
import re

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "images")
# The game fills the sky behind the dawn with this, the colour of the dawn picture's left edge.
DAWN_EDGE = "#c8567a"
# The flat colour the game clears to; the dawn picture's right edge is this too.
SKY = "#0E1034"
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


def mix(a, b, t):
    """Colour a to colour b, t from 0 to 1, as '#rrggbb'."""
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(ca, cb))


def streaks(rnd, R, n, colors, wmin, wmax, op, amp=1.6, ylim=0.8, reach=0.9, cx=50, cy=50):
    """Thin wavy strokes along the planet's rows, each ending inside the limb."""
    s = ""
    for _ in range(n):
        dy = rnd.uniform(-ylim, ylim) * R
        half = math.sqrt(R * R - dy * dy) * reach
        x0 = cx + rnd.uniform(-1, 0.3) * half
        x1 = min(cx + half, x0 + rnd.uniform(0.35, 1.1) * half)
        if x1 - x0 < 6:
            continue
        y, a, L = cy + dy, rnd.uniform(-amp, amp), x1 - x0
        s += '<path d="M%s %sC%s %s %s %s %s %s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round" stroke-opacity="%s"/>' % (
            f(x0), f(y), f(x0 + L * .33), f(y + a), f(x0 + L * .66), f(y - a), f(x1), f(y), rnd.choice(colors), f(rnd.uniform(wmin, wmax)), f(op))
    return s


def blotches(rnd, R, n, colors, rmin, rmax, op, squash=(0.45, 1.0), lim=0.88, cx=50, cy=50, rot=(-35, 15)):
    """Soft-toned patches that stay inside a circle of lim x R."""
    s, tries = "", 0
    while n and tries < 600:
        tries += 1
        r = rnd.uniform(rmin, rmax)
        a, d = rnd.uniform(0, 2 * math.pi), math.sqrt(rnd.random()) * R * lim
        x, y = cx + d * math.cos(a), cy + d * math.sin(a)
        if math.hypot(x - cx, y - cy) + r > R * lim:
            continue
        s += '<ellipse cx="%s" cy="%s" rx="%s" ry="%s" transform="rotate(%s %s %s)" fill="%s" fill-opacity="%s"/>' % (
            f(x), f(y), f(r), f(r * rnd.uniform(*squash)), f(rnd.uniform(*rot)), f(x), f(y), rnd.choice(colors), f(op))
        n -= 1
    return s


def sphere(prefix, base, light, shade, deep, halo=None, spec=0.5, rim=("#ffffff", "#ff9a6a"), R=42, shadow="#1a1244", haloa=0.55):
    """Shared lighting for a body of radius R at the middle: an opaque disc, atmosphere inside the limb.

    Returns (defs, back, body, shading on top). ``back`` is empty: nothing is drawn outside the body.
    """
    k = R / 42.0
    lx, ly = 50 - 16 * k, 50 - 19 * k
    defs = [
        rgrad(prefix + "b", lx, ly, 78 * k, [(0, light, 1), (0.34, base, 1), (0.7, shade, 1), (1, deep, 1)]),
        rgrad(prefix + "s", lx - 1, ly - 1, 86 * k, [(0, shadow, 0), (0.5, shadow, 0), (0.8, shadow, 0.4), (1, shadow, 0.72)]),
        lgrad(prefix + "r", 50 - 32 * k, 50 - 36 * k, 50 + 34 * k, 50 + 40 * k, [(0, rim[0], 0.55), (0.3, rim[0], 0), (0.7, rim[1], 0), (1, rim[1], 0.5)]),
        rgrad(prefix + "p", 50 - 17 * k, 50 - 21 * k, 13 * k, [(0, "#ffffff", spec), (0.5, "#ffffff", spec * .35), (1, "#ffffff", 0)]),
    ]
    atmo = ""
    if halo:
        defs.append(rgrad(prefix + "h", 50, 50, R, [(0, halo, 0), (0.74, halo, 0), (0.93, halo, haloa * .6), (1, halo, haloa)]))
        atmo = '<circle cx="50" cy="50" r="%s" fill="url(#%sh)"/>' % (f(R), prefix)
    body = '<circle cx="50" cy="50" r="%s" fill="url(#%sb)"/>' % (f(R), prefix)
    top = (
        atmo
        + '<circle cx="50" cy="50" r="%s" fill="url(#%ss)"/>' % (f(R), prefix)
        + '<circle cx="50" cy="50" r="%s" fill="none" stroke="url(#%sr)" stroke-width="%s"/>' % (f(R - 1.1 * k), prefix, f(2.2 * k))
        + '<ellipse cx="%s" cy="%s" rx="%s" ry="%s" transform="rotate(-38 %s %s)" fill="url(#%sp)"/>' % (
            f(50 - 17 * k), f(50 - 21 * k), f(13 * k), f(8.5 * k), f(50 - 17 * k), f(50 - 21 * k), prefix)
    )
    return "".join(defs), "", body, top


def planet(name, prefix, colors, detail, halo, spec=0.5, rim=("#ffffff", "#ff9a6a"), shadow="#1a1244", haloa=0.55):
    defs, back, body, top = sphere(prefix, *colors, halo=halo, spec=spec, rim=rim, shadow=shadow, haloa=haloa)
    d2, det = detail
    write(name, HEAD % "0 0 100 100" + "<defs>" + defs + d2 + "</defs>" + body + det + top + "</svg>")


# --------------------------------------------------------------------- planets
# Every body is an opaque disc. The texture, the atmosphere and the glow are painted inside it.

def giant():
    rnd = random.Random(11)
    bands = [(8, 15, "#f6d9a0", .55), (15, 24, "#b8672e", .5), (24, 29, "#f8e2b4", .6), (29, 41, "#c9792f", .55),
             (41, 46, "#f6d28c", .65), (46, 52, "#9c4f26", .55), (52, 60, "#f2c779", .55), (60, 64, "#7c3a20", .5),
             (64, 74, "#e9b361", .55), (74, 80, "#a95a2b", .45), (80, 90, "#f1cd90", .55)]
    s = '<g transform="rotate(-9 50 50)">'
    for a, b, c, o in bands:
        s += band(50, 50, 42, a, b, c, o, wob=2.2 if 14 < a < 80 else 0, wob2=1.8 if 14 < a < 80 else 0)
    s += streaks(rnd, 42, 16, ["#fff0cc", "#fbe3b0"], .5, 1.3, .38, amp=2.2)
    s += streaks(rnd, 42, 16, ["#7c3a20", "#9c4f26", "#5a2a3e"], .5, 1.4, .3, amp=2.2)
    for x, y, rx, ry in ((29, 36, 4.2, 2), (71, 42, 3.6, 1.8), (36, 72, 4.4, 2.1), (72, 28, 3, 1.5)):
        s += '<ellipse cx="%s" cy="%s" rx="%s" ry="%s" fill="#fff0cc" fill-opacity="0.35"/><ellipse cx="%s" cy="%s" rx="%s" ry="%s" fill="none" stroke="#7c3a20" stroke-width="0.7" stroke-opacity="0.45"/>' % (
            f(x), f(y), f(rx), f(ry), f(x), f(y), f(rx * .6), f(ry * .55))
    s += ('<ellipse cx="63" cy="63" rx="10.5" ry="6.4" fill="#e0603a"/>'
          '<ellipse cx="63" cy="63" rx="10.5" ry="6.4" fill="none" stroke="#ffd6a0" stroke-width="1.2" stroke-opacity="0.6"/>'
          '<ellipse cx="64" cy="63.4" rx="6" ry="3.4" fill="#f58a52"/>'
          '<ellipse cx="64.5" cy="63.6" rx="2.6" ry="1.5" fill="#ffd9a8"/>'
          '<path d="M52 59C56 56 66 55 74 57" fill="none" stroke="#fff0cc" stroke-width="0.8" stroke-opacity="0.5" stroke-linecap="round"/></g>')
    planet("planet_giant", "gi", ("#e8a85a", "#fbd08c", "#b9602c", "#5a2a3e"), ("", s), "#ffb870", spec=0.35)


def rock():
    rnd = random.Random(5)
    s = blotches(rnd, 42, 9, ["#d6e6a2", "#c2d68a"], 5, 12, .24)
    s += blotches(rnd, 42, 9, ["#46512a", "#55663a"], 4, 11, .26)
    for x, y, r, q, rot in ((34, 40, 9, .9, 20), (60, 32, 5.5, .8, 40), (62, 58, 11, .75, 35), (30, 66, 6.5, .65, -25),
                            (48, 52, 4, .9, 0), (73, 45, 3.6, .6, 60), (48, 74, 4.6, .55, 0), (47, 25, 4, .6, 0), (22, 52, 3, .8, 0)):
        s += crater(x, y, r, q, rot, "#46512a", "#d4e3a2")
    for _ in range(16):
        a, d = rnd.uniform(0, 6.28), math.sqrt(rnd.random()) * 36
        x, y = 50 + d * math.cos(a), 50 + d * math.sin(a)
        s += crater(x, y, rnd.uniform(1.1, 2.4), rnd.uniform(.55, .9), rnd.uniform(-40, 40), "#46512a", "#d4e3a2")
    for d in ("M24 36C32 34 36 30 44 31", "M54 66C60 70 68 69 72 64", "M38 78C44 80 52 80 58 77"):
        s += '<path d="%s" fill="none" stroke="#3a4624" stroke-width="1.5" stroke-linecap="round" stroke-opacity="0.35"/><path d="%s" fill="none" stroke="#e4f0b4" stroke-width="0.7" stroke-linecap="round" stroke-opacity="0.45" transform="translate(-0.8 -0.9)"/>' % (d, d)
    s += streaks(rnd, 42, 10, ["#e8f2b8"], .4, .8, .3, amp=1)
    planet("planet_rock", "rk", ("#98ae66", "#cddc92", "#667d3e", "#2c3a2e"), ("", s), "#b6d07a", spec=0.22, rim=("#f4ffd0", "#e89060"))


def ocean():
    rnd = random.Random(3)
    s = streaks(rnd, 42, 16, ["#1b7fa0", "#145f88"], .8, 2.2, .3, amp=2.5)
    s += streaks(rnd, 42, 14, ["#a0f0e4", "#7fe0d2"], .6, 1.6, .28, amp=2.5)
    land = ["M24 38C26 28 38 24 46 27C52 29 50 36 44 38C48 44 42 52 34 50C28 49 22 45 24 38Z",
            "M56 54C62 50 72 52 74 58C76 66 68 72 60 72C54 72 50 66 52 60C52 57 54 55 56 54Z",
            "M62 30C66 27 72 29 71 34C70 38 64 38 62 35Z", "M30 70C34 68 38 70 37 74C35 77 30 76 30 70Z"]
    for d in land:
        s += '<path d="%s" fill="none" stroke="#8fe6d8" stroke-width="5" stroke-linejoin="round" stroke-opacity="0.38"/>' % d
    for d in land:
        s += '<path d="%s" fill="#7a9a46"/>' % d
    s += ('<ellipse cx="35" cy="39" rx="7" ry="4" fill="#4f6e2a" fill-opacity="0.55" transform="rotate(-20 35 39)"/>'
          '<ellipse cx="64" cy="62" rx="7" ry="4.5" fill="#4f6e2a" fill-opacity="0.5" transform="rotate(-30 64 62)"/>'
          '<ellipse cx="31" cy="33" rx="5" ry="2" fill="#c6dc82" fill-opacity="0.5" transform="rotate(-20 31 33)"/>'
          '<path d="M27 37L30 33L33 37L36 32L39 36" fill="none" stroke="#dfeeaa" stroke-width="0.9" stroke-linejoin="round" stroke-opacity="0.6"/>'
          '<path d="M58 59L61 55L64 59L67 54L70 58" fill="none" stroke="#dfeeaa" stroke-width="0.9" stroke-linejoin="round" stroke-opacity="0.6"/>')
    for d in ("M24 38C26 28 38 24 46 27", "M56 54C62 50 72 52 74 58"):
        s += '<path d="%s" fill="none" stroke="#c6dc82" stroke-width="1.1" stroke-opacity="0.65" stroke-linecap="round"/>' % d
    s += band(50, 50, 42, 8, 15, "#f2fbff", .9, wob2=2.2) + band(50, 50, 42, 86, 92, "#e6f6ff", .75, wob=2)
    # a hurricane: two turns of a spiral round a clear eye
    pts = []
    for i in range(0, 61):
        th = i / 60 * 4.2 * math.pi
        r = 1.2 + 1.0 * th
        pts.append("%s %s" % (f(33 + r * math.cos(th)), f(63 + r * 0.8 * math.sin(th))))
    s += '<path d="M%s" fill="none" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round" stroke-opacity="0.6"/>' % "L".join(pts)
    for d, w in (("M52 40C62 36 74 40 82 36", 2.2), ("M30 80C42 76 56 82 66 78", 2.4), ("M26 24C34 21 40 22 46 20", 1.8), ("M60 44C66 42 72 44 78 42", 1.4)):
        s += '<path d="%s" fill="none" stroke="#ffffff" stroke-width="%s" stroke-linecap="round" stroke-opacity="0.55"/>' % (d, w)
    planet("planet_ocean", "oc", ("#2b9fb0", "#7fe0d2", "#16708e", "#162a5a"), ("", s), "#7de8e0", spec=0.62, rim=("#e0fffa", "#5a8cff"))


def lava():
    rnd = random.Random(9)
    s = blotches(rnd, 42, 12, ["#2a0f1e", "#3a1428"], 4, 11, .34) + blotches(rnd, 42, 9, ["#c46a5a", "#a8505a"], 4, 9, .2)
    s += "".join('<path d="%s" fill="none" stroke="#3a1428" stroke-width="1.6" stroke-opacity="0.45" stroke-linecap="round"/>' % d
                 for d in ("M20 30C30 24 46 22 58 24", "M28 74C40 82 56 84 68 76", "M74 28C80 34 82 40 82 46"))
    defs, back, body, top = sphere("lv", "#8a3440", "#d07068", "#5a2038", "#220e2c", halo="#ff7a3a", spec=0.2, rim=("#ffc8a0", "#ff6a2a"), shadow="#1a0a28", haloa=0.6)
    main = ["M22 46L33 42L40 50L52 47L60 54L74 50", "M52 47L56 38L50 30L54 22", "M40 50L36 60L42 68L40 76", "M60 54L64 64L58 72L62 80"]
    twig = ["M33 42L28 32L34 26", "M56 38L66 34L76 38", "M36 60L26 64L22 58", "M64 64L74 66L80 60", "M42 68L52 74L58 72", "M60 54L68 46L72 40", "M40 50L30 52"]
    cr = ""
    for col, wd, op in (("#ff6a1a", 8, .35), ("#ff8a22", 3.4, 1), ("#ffe8a0", 1.3, 1)):
        for ps, w in ((main, 1.0), (twig, 0.7)):
            for d in ps:
                cr += '<path d="%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round" stroke-linejoin="round" stroke-opacity="%s"/>' % (d, col, f(wd * w), f(op))
    for x, y, r in ((40, 50, 3.6), (52, 47, 3.2), (60, 54, 3.8), (56, 38, 2.8), (64, 64, 3), (42, 68, 2.6), (33, 42, 2.6)):
        cr += '<circle cx="%s" cy="%s" r="%s" fill="#ff9a2a"/><circle cx="%s" cy="%s" r="%s" fill="#fff0a0"/>' % (f(x), f(y), f(r), f(x - .3), f(y - .3), f(r * .5))
    for _ in range(22):
        a, d = rnd.uniform(0, 6.28), rnd.uniform(8, 33)
        cr += '<circle cx="%s" cy="%s" r="%s" fill="#ffb040" fill-opacity="0.8"/>' % (f(50 + d * math.cos(a)), f(50 + d * math.sin(a)), f(rnd.uniform(.4, .9)))
    # the glow sits over the shading, so the dark side is lit by its own cracks
    write("planet_lava", HEAD % "0 0 100 100" + "<defs>" + defs + "</defs>" + body + s + top.split('<circle cx="50" cy="50" r="42" fill="none"')[0] + cr
          + '<circle cx="50" cy="50" r="40.9" fill="none" stroke="url(#lvr)" stroke-width="2.2"/>'
          + '<ellipse cx="33" cy="29" rx="13" ry="8.5" transform="rotate(-38 33 29)" fill="url(#lvp)"/></svg>')


def ice():
    """Pack ice: pale floes with dark water between, a teal aurora band and bright glints."""
    rnd = random.Random(21)
    s = band(50, 50, 42, 8, 17, "#ffffff", .7, wob2=2.2) + band(50, 50, 42, 24, 30, "#7fffd4", .22, wob=2, wob2=2)
    cells = ""
    for gx in range(-4, 5):
        for gy in range(-4, 5):
            cx, cy = 50 + gx * 11.5 + rnd.uniform(-2.5, 2.5), 50 + gy * 11.5 + rnd.uniform(-2.5, 2.5)
            if math.hypot(cx - 50, cy - 50) > 36:
                continue
            n = rnd.randint(5, 7)
            angs = sorted(rnd.uniform(0, 6.28) for _ in range(n))
            pts = []
            for a in angs:
                r = rnd.uniform(5.2, 7.4)
                x, y = cx + r * math.cos(a), cy + r * math.sin(a)
                d = math.hypot(x - 50, y - 50)
                if d > 39.5:
                    x, y = 50 + (x - 50) * 39.5 / d, 50 + (y - 50) * 39.5 / d
                pts.append((x, y))
            poly = "M" + "L".join("%s %s" % (f(x), f(y)) for x, y in pts) + "Z"
            mxs = sum(p[0] for p in pts) / n
            mys = sum(p[1] for p in pts) / n
            inner = "M" + "L".join("%s %s" % (f(mxs + (x - mxs) * .62 - .6), f(mys + (y - mys) * .62 - .6)) for x, y in pts) + "Z"
            tint = rnd.choice(["#f4fbff", "#dff0fb", "#cfe6f8"])
            cells += '<path d="%s" fill="%s" fill-opacity="0.8" stroke="#3a6cb8" stroke-width="1" stroke-opacity="0.6" stroke-linejoin="round"/>' % (poly, tint)
            cells += '<path d="%s" fill="#ffffff" fill-opacity="0.32"/>' % inner
    s += cells
    for d in ("M24 46L36 50L44 58L58 56L66 64L78 60", "M44 58L42 70L50 78", "M58 56L60 44L70 38", "M36 50L34 38L42 30"):
        s += '<path d="%s" fill="none" stroke="#2a5aa8" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" stroke-opacity="0.55"/>' % d
        s += '<path d="%s" fill="none" stroke="#ffffff" stroke-width="0.7" stroke-linecap="round" stroke-linejoin="round" stroke-opacity="0.8" transform="translate(-0.9 -0.9)"/>' % d
    for x, y, r in ((38, 36, 2.6), (64, 62, 2.2), (30, 58, 1.8)):
        d4, t4 = star4(x, y, r, r * .16)
        s += '<path d="%s" fill="#ffffff"/>' % d4
    planet("planet_ice", "ic", ("#8cc0ea", "#e6f6ff", "#5d8fd0", "#26367a"), ("", s), "#bfe8ff", spec=0.7, rim=("#ffffff", "#8ab0ff"), shadow="#1a1a5a")


def ring_parts(prefix, R=28, tilt=-17, ratio=0.27):
    """The ringed world, in the 100 x 100 box: (defs, ring behind, body with its shading, ring in front)."""
    def half(rx_in, rx_out, front, fill):
        ry_i, ry_o = rx_in * ratio, rx_out * ratio
        sw = (0, 1) if front else (1, 0)
        d = "M%s 0A%s %s 0 0 %d %s 0L%s 0A%s %s 0 0 %d %s 0Z" % (f(-rx_out), f(rx_out), f(ry_o), sw[0], f(rx_out), f(rx_in), f(rx_in), f(ry_i), sw[1], f(-rx_in))
        return '<path d="%s" fill="%s"/>' % (d, fill)

    # a dark ring first, the bright bands over it and wider than its edges, so no clear seam shows between them
    zones = [(34.7, 38.2, "url(#%sA)" % prefix), (41.8, 47.8, "url(#%sA)" % prefix), (43.2, 44.0, "url(#%sC)" % prefix)]
    def ring(front):
        g = '<g transform="translate(50 50) rotate(%s)">' % tilt + half(35.2, 47.2, front, "url(#%sB)" % prefix)
        for a, b, fill in zones:
            g += half(a, b, front, fill)
        return g + "</g>"
    defs = (lgrad(prefix + "A", -48, 0, 48, 0, [(0, "#fff3d8", 1), (0.5, "#e8c89a", 1), (1, "#a8805e", 1)])
            + lgrad(prefix + "B", -48, 0, 48, 0, [(0, "#8a6a58", 1), (1, "#4a3248", 1)])
            + lgrad(prefix + "C", -48, 0, 48, 0, [(0, "#b49272", 1), (1, "#6e5058", 1)]))
    sdefs, _, body, top = sphere(prefix, "#a874d8", "#e6c4ff", "#6a3ea0", "#241a5c", halo="#d8a8ff", spec=0.4, R=R, rim=("#ffe6ff", "#ff8aa8"))
    rnd = random.Random(2)
    s = '<g transform="rotate(%s 50 50)">' % tilt
    for a, b, c, o in ((26, 32, "#f0d4ff", .4), (36, 40, "#4a2a80", .35), (52, 57, "#f4d0ff", .35), (62, 66, "#4a2a80", .3), (44, 47, "#ffd6f0", .25)):
        s += band(50, 50, R, a, b, c, o, wob=1)
    s += streaks(rnd, R, 10, ["#f8e4ff", "#3a1e70"], .4, .9, .3, amp=1, cx=50, cy=50)
    s += "</g>"
    cast = '<g transform="rotate(%s 50 50)">' % tilt + band(50, 50, R, 44, 49, "#1a1040", .34) + "</g>"
    return defs + sdefs, ring(False), body + s + top + cast, ring(True)


def ringed():
    defs, back, body, front = ring_parts("rg")
    write("planet_ringed", HEAD % "0 0 100 100" + "<defs>" + defs + "</defs>" + back + body + front + "</svg>")


def moon():
    rnd = random.Random(8)
    s = blotches(rnd, 46, 5, ["#8f8898", "#7d7788"], 6, 12, .5, squash=(.6, 1))
    s += "".join('<path d="M64 58L%s %s" stroke="#ffffff" stroke-width="0.7" stroke-opacity="0.28" stroke-linecap="round"/>' % (f(64 + L * math.cos(a)), f(58 + L * math.sin(a)))
                 for a, L in ((0.3, 20), (1.1, 15), (2.0, 22), (2.9, 16), (3.8, 21), (4.7, 14), (5.5, 19)))
    for x, y, r, q, rot in ((34, 38, 11, .95, 20), (62, 30, 6, .85, 30), (64, 58, 13, .8, 35), (32, 68, 8, .7, -20), (50, 52, 4.5, .9, 0), (78, 46, 4.5, .6, 70), (48, 80, 5.5, .5, 0)):
        s += crater(x, y, r, q, rot, "#6c6674", "#f4eee2")
    for _ in range(12):
        a, d = rnd.uniform(0, 6.28), math.sqrt(rnd.random()) * 38
        s += crater(50 + d * math.cos(a), 50 + d * math.sin(a), rnd.uniform(1.2, 2.6), rnd.uniform(.6, .9), rnd.uniform(-40, 40), "#6c6674", "#f4eee2")
    defs, back, body, top = sphere("mn", "#d4cbc0", "#f7f1e6", "#8f889a", "#34304e", halo=None, spec=0.25, R=46, rim=("#ffffff", "#ffb48a"))
    write("moon", HEAD % "0 0 100 100" + "<defs>" + defs + "</defs>" + body + s + top + "</svg>")


# ----------------------------------------------------------------------- comet

def star4(cx, cy, r, w, rot=0):
    """A four-pointed glint: long thin spikes, a pinched waist. Returns (path data, transform attribute)."""
    pts = "M%s %sQ%s %s %s %sQ%s %s %s %sQ%s %s %s %sQ%s %s %s %sZ" % (
        f(cx), f(cy - r), f(cx + w), f(cy - w), f(cx + r), f(cy),
        f(cx + w), f(cy + w), f(cx), f(cy + r),
        f(cx - w), f(cy + w), f(cx - r), f(cy),
        f(cx - w), f(cy - w), f(cx), f(cy - r))
    t = ' transform="rotate(%s %s %s)"' % (f(rot), f(cx), f(cy)) if rot else ""
    return pts, t


def comet_parts(prefix):
    """The comet in a 100 x 100 box, pointing right with the head at the middle: (defs, body). All opaque."""
    defs = (lgrad(prefix + "f", 0, 50, 54, 50, [(0, "#ff7a4a", 1), (0.6, "#ff9a3a", 1), (1, "#ffb454", 1)])
            + lgrad(prefix + "m", 0, 50, 54, 50, [(0, "#ffb050", 1), (1, "#ffd878", 1)])
            + rgrad(prefix + "h", 44, 43, 24, [(0, "#ffffff", 1), (0.4, "#fff4cc", 1), (0.74, "#ffd070", 1), (1, "#f58a38", 1)])
            + rgrad(prefix + "s", 50, 50, 21, [(0, "#ff7a3a", 0), (0.7, "#ff7a3a", 0), (1, "#c8431f", .6)]))
    wedge = lambda x, h, fill: '<path d="M52 %sC%s %s %s %s %s 50C%s %s %s %s 52 %sZ" fill="%s"/>' % (
        f(50 - h), f(52 - 30), f(50 - h * .8), f(x + 14), f(50 - h * .25), f(x), f(x + 14), f(50 + h * .25), f(52 - 30), f(50 + h * .8), f(50 + h), fill)
    d1, _ = star4(50, 50, 33, 2.0)
    d2, t2 = star4(50, 50, 22, 1.6, 45)
    body = (wedge(1, 21, "url(#%sf)" % prefix) + wedge(3, 14, "url(#%sm)" % prefix) + wedge(8, 7, "#fff3c4")
            + '<path d="%s" fill="#ffe9a8"/><path d="%s"%s fill="#ffd27a"/>' % (d1, d2, t2)
            + '<circle cx="50" cy="50" r="20" fill="#ff9a3a"/>'
            + '<circle cx="50" cy="50" r="19" fill="url(#%sh)"/><circle cx="50" cy="50" r="19" fill="url(#%ss)"/>' % (prefix, prefix)
            + '<ellipse cx="43" cy="42.5" rx="7.5" ry="4.6" transform="rotate(-38 43 42.5)" fill="#ffffff" fill-opacity="0.85"/>')
    return defs, body


def comet():
    defs, body = comet_parts("c")
    write("comet", HEAD % "0 0 100 100" + "<defs>" + defs + "</defs>" + body + "</svg>")


def tail():
    """A small opaque ember: bright core, amber rim. The glow it used to carry is gone."""
    defs = rgrad("tg", 29, 28, 15, [(0, "#fff6d8", 1), (0.4, "#ffd27e", 1), (1, "#ff8f4a", 1)])
    write("tail", HEAD % "0 0 64 64" + "<defs>" + defs + '</defs><circle cx="32" cy="32" r="13" fill="url(#tg)"/>'
          '<ellipse cx="28" cy="27.5" rx="4.2" ry="2.6" transform="rotate(-38 28 27.5)" fill="#ffffff" fill-opacity="0.8"/></svg>')


# ------------------------------------------------------------ dust and stars

def mote(name, big, small, core):
    """Stardust: a four-point glint, and a second one turned 45 degrees. Hard-edged, no glow."""
    defs = rgrad("mc", 12, 12, big, [(0, "#ffffff", 1), (0.5, "#fff0a8", 1), (1, "#ffc45a", 1)])
    d1, t1 = star4(12, 12, big, 1.5)
    d2, t2 = star4(12, 12, small, 1.1, 45)
    body = ('<path d="%s"%s fill="#ffb84a"/>' % (d2, t2)
            + '<path d="%s"%s fill="url(#mc)"/>' % (d1, t1)
            + '<circle cx="12" cy="12" r="%s" fill="#ffffff"/>' % f(core))
    write(name, HEAD % "0 0 24 24" + "<defs>" + defs + "</defs>" + body + "</svg>")


def stars():
    write("star_small", HEAD % "0 0 8 8" + '<circle cx="4" cy="4" r="3.4" fill="#dfe8ff"/></svg>')
    d, _ = star4(8, 8, 7.4, 0.9)
    write("star_big", HEAD % "0 0 16 16" + '<path d="%s" fill="#c4d2ff"/><circle cx="8" cy="8" r="2.8" fill="#f4f8ff"/><circle cx="8" cy="8" r="1.5" fill="#ffffff"/></svg>' % d)


# ------------------------------------------------------------------------ dawn

def dawn():
    """160 x 480, every pixel opaque. Flat rose at the left edge, flat sky at the right, a horizon between.

    The game draws it first, then the sky objects over it, so nothing here fades to clear: the fade is
    already mixed with the sky colour, and the cloud bands and rays are laid over an opaque ground.
    """
    peach = "#ffc496"
    keys = [(0, DAWN_EDGE), (0.2, "#d9667f"), (0.42, "#f09684"), (0.66, peach)]
    st = [(o, c, 1) for o, c in keys]
    for i in range(1, 8):          # peach into sky, eased
        t = i / 7
        e = t * t * (3 - 2 * t)
        st.append((0.66 + 0.30 * t, mix(peach, SKY, e), 1))
    st.append((1, SKY, 1))
    defs = (lgrad("dh", 0, 0, 160, 0, st)
            + rgrad("dt", -10, -10, 150, [(0, "#4a2478", .55), (1, "#4a2478", 0)])
            + rgrad("dg", 40, 500, 140, [(0, "#fff2cc", .95), (0.4, "#ffd09a", .5), (1, "#ffb08a", 0)])
            + rgrad("ds", 62, 480, 36, [(0, "#fffbe8", 1), (0.7, "#ffe3a0", 1), (1, "#ffb870", 1)])
            + lgrad("dr", 0, 480, 150, 90, [(0, "#fff0d0", .8), (0.55, "#fff0d0", .22), (1, "#fff0d0", 0)]))
    rays = ""
    for x, w, o in ((8, 20, .5), (44, 12, .45), (74, 7, .38)):
        rays += '<path d="M%s 480L%s 480L%s 90L%s 90Z" fill="url(#dr)" fill-opacity="%s"/>' % (f(x), f(x + w), f(x + w * 1.8 + 40), f(x + 40), f(o))
    # cloud banks: lobed, lit on top, shaded under, each fading into the ground by its tip
    rnd = random.Random(4)
    clouds = ""
    for i, y in enumerate(range(60, 440, 36)):
        x0 = rnd.uniform(0, 40)
        L = rnd.uniform(70, 110)
        gid = "dc%d" % i
        defs += lgrad(gid, x0, 0, x0 + L, 0, [(0, "#ffe2c0", .0), (0.15, "#ffe2c0", .75), (0.65, "#ffcf9e", .5), (1, "#ffc496", 0)])
        defs += lgrad(gid + "u", x0, 0, x0 + L, 0, [(0, "#8a3a70", 0), (0.2, "#8a3a70", .4), (1, "#8a3a70", 0)])
        clouds += '<ellipse cx="%s" cy="%s" rx="%s" ry="%s" fill="url(#%su)"/>' % (f(x0 + L * .5), f(y + 4), f(L * .5), f(7), gid)
        for lx, lr in ((0.28, 8), (0.5, 11), (0.72, 7)):
            clouds += '<ellipse cx="%s" cy="%s" rx="%s" ry="%s" fill="url(#%s)"/>' % (f(x0 + L * lx), f(y - lr * .3), f(lr * 2.1), f(lr), gid)
        clouds += '<ellipse cx="%s" cy="%s" rx="%s" ry="%s" fill="url(#%s)"/>' % (f(x0 + L * .5), f(y + 1), f(L * .5), f(5), gid)
    # the horizon band's leading edge: sky-coloured tongues reaching in from the right, scalloped
    pts = []
    for yy in range(0, 481, 6):
        pts.append((124 + 16 * math.sin(yy / 41.0 + 0.6) + 7 * math.sin(yy / 13.0 + 1.3) - yy * 0.012, yy))
    edge = "M160 0L%s%sL160 480Z" % (f(pts[0][0]), "".join("L%s %s" % (f(x), f(y)) for x, y in pts[1:]).join(["L" + f(pts[0][1]) + " " if False else "", ""]))
    edge = "M160 0L" + "L".join("%s %s" % (f(x), f(y)) for x, y in pts) + "L160 480Z"
    rim = "M" + "L".join("%s %s" % (f(x - 1.4), f(y)) for x, y in pts)
    defs += lgrad("de", 90, 0, 150, 0, [(0, "#ffe6c0", 0), (1, "#ffe6c0", .9)])
    # the sun, half up at the foot of the band
    sun = '<circle cx="62" cy="486" r="40" fill="url(#ds)"/><circle cx="62" cy="486" r="40" fill="none" stroke="#fff6d8" stroke-width="2" stroke-opacity="0.7"/>'
    body = ('<rect width="160" height="480" fill="url(#dh)"/><rect width="160" height="480" fill="url(#dt)"/>' + clouds + rays
            + '<rect y="240" width="160" height="240" fill="url(#dg)"/>'
            + '<path d="%s" fill="%s"/><path d="%s" fill="none" stroke="url(#de)" stroke-width="3" stroke-linejoin="round"/>' % (edge, SKY, rim) + sun)
    write("dawn", HEAD % "0 0 160 480" + "<defs>" + defs + "</defs>" + body + "</svg>")


# ----------------------------------------------------------------------- title

# Each letter is strokes on a grid 100 tall: cap height 0-70, x-height 30-70, descender to 100.
GLYPHS = {
    "S": (56, ["M52 15C48 6 38 3 28 3C14 3 8 11 8 19C8 32 22 33 32 36C44 39 52 42 52 52C52 62 42 68 28 68C16 68 7 63 4 54"], []),
    "l": (10, ["M5 0L5 70"], []),
    "i": (10, ["M5 30L5 70"], [("dot", 5, 6)]),
    "n": (50, ["M7 70L7 30M7 47C9 35 19 30 27 30C37 30 43 37 43 48L43 70"], []),
    "g": (50, ["M43 30L43 80C43 94 33 100 22 100C13 100 6 96 3 89"], [("bowl", 23, 50, 19)]),
    "s": (40, ["M35 38C32 32 27 30 21 30C12 30 8 35 8 40C8 48 15 49 22 51C31 53 36 56 36 61C36 67 29 70 21 70C13 70 8 67 5 61"], []),
    "h": (50, ["M7 0L7 70M7 47C9 35 19 30 27 30C37 30 43 37 43 48L43 70"], []),
    "o": (50, [], [("bowl", 24, 50, 19)]),
    "t": (34, ["M18 8L18 58C18 66 22 70 32 70M5 30L32 30"], []),
    "M": (68, ["M6 70L6 3L34 46L62 3L62 70"], []),
}


def shift(d, dx, dy):
    """A path of absolute M, L and C commands, moved by dx, dy."""
    out = []
    for tok in re.findall(r"[MLC]|-?\d+\.?\d*", d):
        out.append(tok)
    res, i, n = [], 0, 0
    for tok in out:
        if tok in "MLC":
            res.append(tok)
            n = 0
        else:
            v = float(tok) + (dx if n % 2 == 0 else dy)
            res.append(f(v) + " ")
            n += 1
    return "".join(res).replace(" M", "M").replace(" L", "L").replace(" C", "C").strip()


def title():
    """Chunky arcade lettering: each letter tipped a little, a stepped shadow, a hard-edged two-tone face."""
    word = ["S", "l", "i", "n", "g", "s", "h", "o", "t", " ", "M", "o", "o", "n"]
    tips = {"S": (-4, 0), "l": (3, -2), "i": (-3, 1), "n": (3, 0), "g": (-3, 2), "s": (4, -1), "h": (-2, 0), "o": (3, 1), "t": (-4, 0),
            "M": (-3, -2), "n2": (3, 1)}
    gap, x = 10.0, 14.0
    letters, ring_at, count = [], None, 0
    for ch in word:
        if ch == " ":
            x += 22
            continue
        w, ps, extra = GLYPHS[ch]
        rot, dy = tips.get(ch, (0, 0))
        if ch == "o" and count == 11:
            rot, dy = -3, 1
        if ch == "o":
            count += 0
        # the shift is baked into the numbers, not left to a transform: svgio ignores an element's transform
        # when it places a gradient, so a shifted letter would take its colours from the wrong place
        oy = 14 + dy
        paths = "".join('<path d="%s"/>' % shift(p, x, oy) for p in ps)
        bowls = "".join('<circle cx="%s" cy="%s" r="%s"/>' % (f(x + e[1]), f(oy + e[2]), f(e[3])) for e in extra if e[0] == "bowl")
        dots = [e for e in extra if e[0] == "dot"]
        letters.append((x, w, rot, dy, paths + bowls, dots, ch))
        x += w + gap
    W = x - gap + 14
    H = 135
    # the first "o" of Moon carries a ring
    moon_o = [lt for lt in letters if lt[6] == "o"][1]

    def tf(lt, extra=""):
        x0, w, rot, dy, *_ = lt
        return ' transform="rotate(%s %s %s)"' % (f(rot), f(x0 + w / 2), f(14 + dy + 50))

    def strokes(w, col, op=1.0, dy=0, dx=0):
        inner = "".join('<g%s>%s</g>' % (tf(lt), lt[4]) for lt in letters)
        return '<g transform="translate(%s %s)" fill="none" stroke="%s" stroke-width="%s" stroke-opacity="%s" stroke-linecap="round" stroke-linejoin="round">%s</g>' % (
            f(dx), f(dy), col, f(w), f(op), inner)

    def stars_(fill, stroke, sw, dy=0):
        out = ""
        for lt in letters:
            for e in lt[5]:
                d4, _ = star4(0, 0, 13, 3.4)
                out += '<g transform="translate(%s %s)"><path d="%s" fill="%s" stroke="%s" stroke-width="%s" stroke-linejoin="round"/></g>' % (
                    f(lt[0] + e[1]), f(14 + lt[3] + e[2] + dy), d4, fill, stroke, f(sw))
        return out

    defs = lgrad("tf", 0, 6, 0, 110, [(0, "#fff6d8", 1), (0.36, "#ffe7a8", 1), (0.37, "#ffc27a", 1), (0.72, "#ff8f86", 1), (1, "#e0568a", 1)])
    # the ring round the first "o" of Moon: one half behind the letter, one half in front
    ox, oy = moon_o[0] + 24, 14 + moon_o[3] + 50
    rg = lambda front, w, col: '<path transform="rotate(-20 %s %s)" d="M%s %sA36 10 0 0 %d %s %s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round"/>' % (
        f(ox), f(oy), f(ox - 36), f(oy), 0 if front else 1, f(ox + 36), f(oy), col, f(w))
    layers = (rg(False, 9, "#2c1450") + rg(False, 4, "#ffe3b0")
              + strokes(20, "#4a1d5c", 1, 7) + strokes(20, "#5e2868", 1, 3.5)
              + stars_("#4a1d5c", "#4a1d5c", 4, 7) + stars_("#5e2868", "#5e2868", 4, 3.5)
              + strokes(20, "#2c1450") + stars_("#2c1450", "#2c1450", 4)
              + strokes(14.5, "url(#tf)") + stars_("#ffd45a", "#ffd45a", 1.2)
              + strokes(3.2, "#ffffff", .8, -2.4, -2.1)
              + rg(True, 9, "#2c1450") + rg(True, 4, "#ffe3b0"))
    # sparkles
    for sx, sy, sr in ((222, 18, 11), (398, 12, 8), (700, 24, 9)):
        d4, _ = star4(sx, sy, sr, sr * .18)
        layers += '<path d="%s" fill="#fff0b0" stroke="#2c1450" stroke-width="2.5" stroke-linejoin="round"/>' % d4
    write("title", HEAD % ("0 0 %s %s" % (f(W), H)) + "<defs>" + defs + "</defs>" + layers + "</svg>")


# -------------------------------------------------------------------- thumbnail

def thumbnail():
    """A 16:9 launcher picture, opaque everywhere: the comet swinging round the ringed planet."""
    rnd = random.Random(14)
    defs = (lgrad("tb", 0, 0, 0, 90, [(0, "#090b26", 1), (0.5, SKY, 1), (0.85, "#2c2064", 1), (1, "#6a3478", 1)])
            + rgrad("tg", 0, 96, 100, [(0, "#ffd9a8", .95), (0.35, "#f08a88", .6), (1, "#c8567a", 0)])
            + rgrad("tn", 118, 22, 60, [(0, "#4a2a8a", .5), (1, "#4a2a8a", 0)])
            + lgrad("tr1", 0, 0, 160, 0, [(0, "#ff7a4a", 1), (1, "#ffb454", 1)]))
    body = '<rect width="160" height="90" fill="url(#tb)"/><rect width="160" height="90" fill="url(#tn)"/><rect width="160" height="90" fill="url(#tg)"/>'
    for _ in range(46):
        body += '<circle cx="%s" cy="%s" r="%s" fill="%s" fill-opacity="%s"/>' % (
            f(rnd.uniform(2, 158)), f(rnd.uniform(2, 60)), f(rnd.uniform(.3, .8)), rnd.choice(["#ffffff", "#c4d2ff", "#fff0c0"]), f(rnd.uniform(.5, 1)))
    for sx, sy, sr in ((16, 10, 2.6), (60, 16, 2), (146, 12, 2.4), (130, 80, 1.8)):
        d4, _ = star4(sx, sy, sr, sr * .18)
        body += '<path d="%s" fill="#ffffff"/>' % d4

    def mini(prefix, cx, cy, r, colors, **kw):
        sd, _, b, top = sphere(prefix, *colors, **kw)
        k = r / 42.0
        return sd, '<g transform="translate(%s %s) scale(%s)">%s%s</g>' % (f(cx - 50 * k), f(cy - 50 * k), f(k), b, top)

    d1, m1 = mini("ti", 22, 20, 8, ("#8cc0ea", "#e6f6ff", "#5d8fd0", "#26367a"), halo="#bfe8ff", spec=.7, rim=("#ffffff", "#8ab0ff"), shadow="#1a1a5a")
    d2, m2 = mini("to", 26, 70, 12, ("#2b9fb0", "#7fe0d2", "#16708e", "#162a5a"), halo="#7de8e0", spec=.6, rim=("#e0fffa", "#5a8cff"))
    rd, rback, rbody, rfront = ring_parts("tp")
    k = 0.8
    cx, cy = 98, 46
    place = lambda inner: '<g transform="translate(%s %s) scale(%s)">%s</g>' % (f(cx - 50 * k), f(cy - 50 * k), f(k), inner)
    defs += d1 + d2 + rd
    body += m1 + m2 + place(rback) + place(rbody) + place(rfront)
    # the orbit: a dotted capture ring, a tapering ribbon of comet, the head, then the flight on its tangent
    R = 33
    body += '<circle cx="%s" cy="%s" r="%s" fill="none" stroke="#c4d2ff" stroke-width="0.7" stroke-opacity="0.5" stroke-dasharray="0.8 2.4" stroke-linecap="round"/>' % (cx, cy, R + 5)
    a0, a1 = 214.0, 28.0
    n = 48
    for scale_, col in ((1.0, "url(#tr1)"), (0.62, "#ffd070"), (0.3, "#fff3c4")):
        left, right = [], []
        for i in range(n + 1):
            t = i / n
            th = math.radians(a0 + (a1 - a0) * t)
            w = (0.25 + 4.6 * t ** 1.25) * scale_
            left.append((cx + (R + w) * math.cos(th), cy + (R + w) * math.sin(th)))
            right.append((cx + (R - w) * math.cos(th), cy + (R - w) * math.sin(th)))
        pts = left + right[::-1]
        body += '<path d="M%sZ" fill="%s"/>' % ("L".join("%s %s" % (f(x), f(y)) for x, y in pts), col)
    th = math.radians(a1)
    hx, hy = cx + R * math.cos(th), cy + R * math.sin(th)
    ux, uy = math.sin(th), -math.cos(th)
    body += '<circle cx="%s" cy="%s" r="5.6" fill="#ff9a3a"/><circle cx="%s" cy="%s" r="4.9" fill="#fff4cc"/><circle cx="%s" cy="%s" r="3.4" fill="#ffffff"/>' % (f(hx), f(hy), f(hx), f(hy), f(hx), f(hy))
    for i, (dist, sr) in enumerate(((14, 2.6), (27, 2.3), (40, 2.0))):
        d4, _ = star4(hx + ux * dist, hy + uy * dist, sr * 1.3, sr * .28)
        body += '<path d="%s" fill="#ffd45a"/><circle cx="%s" cy="%s" r="%s" fill="#ffffff"/>' % (d4, f(hx + ux * dist), f(hy + uy * dist), f(sr * .35))
    write("thumbnail", HEAD % "0 0 160 90" + "<defs>" + defs + "</defs>" + body + "</svg>")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    giant(); rock(); ocean(); lava(); ice(); ringed(); moon()
    comet(); tail()
    mote("mote_1", 11.2, 6.0, 2.8)
    mote("mote_2", 7.0, 9.4, 3.2)
    stars(); dawn(); title(); thumbnail()
    print("wrote", sorted(os.listdir(OUT)))
