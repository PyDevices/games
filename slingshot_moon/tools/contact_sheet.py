# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT

"""Draw every Slingshot Moon picture with svgio and lay them out to look at.

    .toolbox/bin/python slingshot_moon/tools/contact_sheet.py [--no-resvg]

Pictures are drawn by MicroPython's svgio (the C module boards run), not by
resvg, then laid over the sky colour. Writes to ``tools/shots/``:

    sheet-800x480.png, sheet-1280x720.png   every picture at its size there
    scene-800x480.png, scene-1280x720.png   a mock of play
    diff-<size>.png                         svgio against resvg, where it differs
    thumbnail-480x270.png, thumbnail-120x68.png, thumbnail-120x68-x4.png
    pixel_counts.txt                        clear / opaque / partly transparent pixels per picture
    times.txt                               open and decode time per picture

Needs Pillow and numpy (the toolbox has both), and ``micropython`` on PATH or
at ~/bin/micropython. ``resvg-py`` is optional and only feeds the difference.
"""

import argparse
import math
import os
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
IMAGES = os.path.join(HERE, "..", "images")
SHOTS = os.path.join(HERE, "shots")
MICROPYTHON = os.path.expanduser(os.environ.get("MICROPYTHON", "~/bin/micropython"))

# The game clears to this.
SKY = (0x08, 0x10, 0x31)  # #0E1034 as the board holds it: RGB565 0x0886, read back as 8 bits

# The picture's width in units (one unit is HEIGHT / 12: 40 px at 480, 60 at 720).
SIZES = {
    "comet": 1.75,  # the head is 40% of the box, so 0.7 units across
    "tail": 0.9,
    "planet_giant": 4.05,  # body 84% of the box: 3.4 units
    "planet_rock": 2.26,
    "planet_ringed": 3.93,  # body 56% of the box, ring to the edge
    "planet_ocean": 2.86,
    "planet_lava": 1.9,
    "planet_ice": 2.38,
    "moon": 0.89,
    "mote_1": 0.3,
    "mote_2": 0.3,
    "star_small": 0.05,
    "star_big": 0.15,
    "title": 7.0,
}
# Pictures that aren't scaled by unit.
EXTRA = {"dawn": None}
SCREENS = {"800x480": (800, 480), "1280x720": (1280, 720)}


def unit(screen):
    return SCREENS[screen][1] / 12


def width_at(name, screen):
    return max(2, round(SIZES[name] * unit(screen)))


def run_svgio(jobs):
    """jobs: [(svg path, width) or (svg path, width, angle)]. Returns {job: (rgba, open ms, decode ms, bytes)}."""
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        lines = []
        for i, job in enumerate(jobs):
            lines.append("%s %d %s %s" % (job[0], job[1], os.path.join(tmp, "%d.raw" % i), job[2] if len(job) > 2 else ""))
        listing = os.path.join(tmp, "jobs.txt")
        with open(listing, "w") as f:
            f.write("\n".join(lines) + "\n")
        res = subprocess.run(
            [MICROPYTHON, "-X", "heapsize=32M", os.path.join(HERE, "svgio_render.py"), listing],
            capture_output=True, text=True, timeout=240,
        )
        if res.returncode:
            raise SystemExit("svgio run failed:\n" + res.stdout + res.stderr)
        stats = {}
        for line in res.stdout.splitlines():
            if line.startswith("JOB"):
                _, p, w, h, to, td, mem = line.split()
                stats[int(p)] = (float(to), float(td), int(mem))
        for i, job in enumerate(jobs):
            raw = open(os.path.join(tmp, "%d.raw" % i), "rb").read()
            w = raw[0] | raw[1] << 8
            h = raw[2] | raw[3] << 8
            px = np.frombuffer(raw, dtype="<u2", count=w * h, offset=4).reshape(h, w).astype(np.uint16)
            al = np.frombuffer(raw, dtype=np.uint8, count=w * h, offset=4 + w * h * 2).reshape(h, w)
            r = (px >> 11) & 31
            g = (px >> 5) & 63
            b = px & 31
            rgb = np.stack([(r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2)], axis=-1).astype(np.uint8)
            rgba = np.dstack([rgb, al])
            out[job] = (rgba, *stats[i])
    return out


def run_resvg(path, width):
    import resvg_py

    with open(path, "rb") as f:
        svg = f.read().decode()
    import io

    png = bytes(resvg_py.svg_to_bytes(svg_string=svg, width=width))
    return np.array(Image.open(io.BytesIO(png)).convert("RGBA"))


def over(canvas, rgba, x, y):
    """Blend an RGBA array onto an RGB PIL canvas with its top-left at x, y."""
    h, w = rgba.shape[:2]
    x, y = int(round(x)), int(round(y))
    x0, y0 = max(x, 0), max(y, 0)
    x1, y1 = min(x + w, canvas.width), min(y + h, canvas.height)
    if x1 <= x0 or y1 <= y0:
        return
    sub = rgba[y0 - y : y1 - y, x0 - x : x1 - x]
    layer = Image.fromarray(sub, "RGBA")
    canvas.paste(layer, (x0, y0), layer)


def png_path(name):
    return os.path.join(IMAGES, name + ".svg")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-resvg", action="store_true")
    args = ap.parse_args()
    os.makedirs(SHOTS, exist_ok=True)
    names = list(SIZES) + ["dawn"]
    for n in names:
        if not os.path.exists(png_path(n)):
            raise SystemExit("missing %s" % png_path(n))

    times = []
    counts = []
    for screen, (W, H) in SCREENS.items():
        u = unit(screen)
        jobs = []
        for n in names:
            if n == "dawn":
                # Drawn once at screen height; the picture's own aspect gives its width.
                jobs.append((png_path(n), None))
            else:
                jobs.append((png_path(n), width_at(n, screen)))
        # dawn's width comes from its aspect at the screen height: read the viewBox.
        jobs = [(p, w if w else dawn_width(p, H)) for p, w in jobs]
        heads = [(png_path("comet"), width_at("comet", screen), a * 22.5) for a in range(1, 16)]
        # the tail shrinks along the comet: the game draws it at a few widths, so draw it at those
        tails = [(png_path("tail"), max(2, round(width_at("tail", screen) * s_))) for s_ in TAIL_SCALES]
        extra = [(png_path("thumbnail"), tw) for tw in ((480, 120) if screen == "800x480" else ())]
        drawn = run_svgio(jobs + heads + tails + extra)
        headings = [drawn[png_path("comet"), width_at("comet", screen)][0]] + [drawn[h][0] for h in heads]
        times.append("%-9s comet x16 headings: decode %.2f ms each (angle= turns the outlines, so each is sharp)" % (screen, sum(drawn[h][2] for h in heads) / 15))
        pics = {n: drawn[j] for n, j in zip(names, jobs)}
        for n, j in zip(names, jobs):
            rgba, to, td, mem = drawn[j]
            times.append("%-9s %-14s %4dx%-4d open %6.2f ms  decode %7.2f ms  mem %6d B" % (screen, n, rgba.shape[1], rgba.shape[0], to, td, mem))
        counts.extend(count_rows(screen, names, jobs, drawn, tails, extra))
        sheet(screen, names, pics, W, H, headings)
        scene(screen, pics, W, H, u, [drawn[t][0] for t in tails])
        for e in extra:
            save_thumb(drawn[e][0], e[1])
        if not args.no_resvg:
            diff(screen, names, jobs, pics)
    with open(os.path.join(SHOTS, "times.txt"), "w") as f:
        f.write("\n".join(times) + "\n")
    table = pixel_table(counts)
    with open(os.path.join(SHOTS, "pixel_counts.txt"), "w") as f:
        f.write(table)
    print("\n".join(times))
    print(table)


# What the game's budget allows: partly transparent pixels per picture at 800x480 (the Manager's targets).
TARGETS = {
    "planet_giant": 1500, "planet_rock": 1500, "planet_ringed": 1500, "planet_ocean": 1500, "planet_lava": 1500, "planet_ice": 1500,
    "moon": 300, "comet": 400, "tail": 80, "mote_1": 80, "mote_2": 80, "star_small": 30, "star_big": 30, "dawn": 0,
}
# The P4's measured cost per box pixel, in nanoseconds.
COST = {"clear": 20, "opaque": 70, "partial": 300}
TAIL_SCALES = (1.0, 0.8, 0.62, 0.46)


def count_rows(screen, names, jobs, drawn, tails, extra):
    rows = []
    for n, j in zip(names, jobs):
        rows.append((screen, n, drawn[j][0][:, :, 3]))
    for t, sc in zip(tails[1:], TAIL_SCALES[1:]):
        rows.append((screen, "tail x%.2f" % sc, drawn[t][0][:, :, 3]))
    for e in extra:
        rows.append((screen, "thumbnail@%d" % e[1], drawn[e][0][:, :, 3]))
    return rows


def pixel_table(rows):
    out = ["Pixels as svgio draws them on the board's path (alpha 0 clear, 255 opaque, between = partly transparent).",
           "cost = clear x 20 + opaque x 70 + partial x 300 ns, the P4's measured cost per box pixel.", "",
           "%-9s %-14s %9s %7s %8s %8s %9s  %s" % ("screen", "picture", "box", "clear", "opaque", "partial", "cost us", "target (partial)")]
    for screen, n, a in rows:
        clear = int((a == 0).sum())
        opq = int((a == 255).sum())
        part = a.size - clear - opq
        cost = (clear * COST["clear"] + opq * COST["opaque"] + part * COST["partial"]) / 1000.0
        tgt = ""
        if screen == "800x480" and n in TARGETS:
            tgt = "< %d  %s" % (TARGETS[n], "ok" if (part < TARGETS[n] or (n == "dawn" and part == 0)) else "MISS")
        out.append("%-9s %-14s %9s %7d %8d %8d %9.1f  %s" % (screen, n, "%dx%d" % (a.shape[1], a.shape[0]), clear, opq, part, cost, tgt))
    return "\n".join(out) + "\n"


def save_thumb(rgba, w):
    canvas = Image.new("RGB", (rgba.shape[1], rgba.shape[0]), SKY)
    over(canvas, rgba, 0, 0)
    canvas.save(os.path.join(SHOTS, "thumbnail-%dx%d.png" % (w, rgba.shape[0])))
    if w == 120:
        canvas.resize((w * 4, rgba.shape[0] * 4), Image.NEAREST).save(os.path.join(SHOTS, "thumbnail-120x68-x4.png"))


def dawn_width(path, H):
    import re

    text = open(path).read()
    vb = re.search(r'viewBox="([^"]+)"', text).group(1).replace(",", " ").split()
    return max(2, round(H * float(vb[2]) / float(vb[3])))


def sheet(screen, names, pics, W, H, headings):
    """Every picture on the sky, labelled, and again at 4x for the small ones."""
    cell = 8
    canvas = Image.new("RGB", (W, H * 2), SKY)
    d = ImageDraw.Draw(canvas)
    x, y, rowh = 10, 10, 0
    for n in names:
        if n in ("title", "dawn", "thumbnail"):
            continue
        rgba = pics[n][0]
        h, w = rgba.shape[:2]
        zoom = 1
        if max(w, h) <= 24:
            zoom = 4
        img = Image.fromarray(rgba, "RGBA")
        if zoom > 1:
            img = img.resize((w * zoom, h * zoom), Image.NEAREST)
        if x + img.width + cell > W - pics['dawn'][0].shape[1] - 20:
            x, y, rowh = 10, y + rowh + 22, 0
        canvas.paste(img, (x, y + 12), img)
        d.text((x, y), "%s %dx%d%s" % (n, w, h, " x4" if zoom > 1 else ""), fill=(150, 150, 190))
        x += max(img.width, 90) + 14
        rowh = max(rowh, img.height + 12)
    # the title on its own, then the dawn band
    t = pics["title"][0]
    ty = y + rowh + 30
    over(canvas, t, 10, ty)
    hx = 10
    for hd in headings:
        over(canvas, hd, hx, ty + t.shape[0] + 24)
        hx += hd.shape[1] * 0.68
    d.text((10, ty + t.shape[0] + 12), "comet at 16 headings (svgio angle=)", fill=(150, 150, 190))
    dw = pics["dawn"][0]
    over(canvas, dw, W - dw.shape[1] - 10, 0)
    used = max(H, ty + t.shape[0] + 24 + max(hd.shape[0] for hd in headings) + 10)
    canvas.crop((0, 0, W, used)).save(os.path.join(SHOTS, "sheet-%s.png" % screen))


def scene(screen, pics, W, H, u, tails):
    import random

    rnd = random.Random(7)
    canvas = Image.new("RGB", (W, H), SKY)
    # dawn at the left
    dw = pics["dawn"][0]
    over(canvas, dw, 0, 0)
    # stars in two layers
    for layer, name in ((0, "star_small"), (1, "star_big")):
        pic = pics[name][0]
        for _ in range(34 if layer == 0 else 14):
            over(canvas, pic, rnd.uniform(0, W), rnd.uniform(0, H))
    d = ImageDraw.Draw(canvas, "RGBA")
    planets = [
        ("planet_ringed", 0.34, 0.50, 1.1),
        ("planet_giant", 0.62, 0.28, 1.7),
        ("planet_ocean", 0.85, 0.66, 1.2),
        ("planet_rock", 0.50, 0.80, 0.95),
        ("planet_lava", 0.93, 0.22, 0.8),
        ("planet_ice", 0.19, 0.18, 1.0),
    ]
    centres = []
    for name, fx, fy, size in planets:
        pic = pics[name][0]
        h, w = pic.shape[:2]
        cx, cy = fx * W, fy * H
        centres.append((cx, cy, w))
        # capture ring: radius 1.6 x the planet's radius, plus one unit; dotted
        r = size * 1.6 * u + u
        n = 56
        for k in range(n):
            a = 2 * math.pi * k / n
            d.ellipse((cx + r * math.cos(a) - 1.5, cy + r * math.sin(a) - 1.5, cx + r * math.cos(a) + 1.5, cy + r * math.sin(a) + 1.5), fill=(190, 200, 255, 90))
        over(canvas, pic, cx - w / 2, cy - h / 2)
    # a moon round the lava planet
    m = pics["moon"][0]
    cx, cy, w = centres[4]
    over(canvas, m, cx - 1.9 * u - m.shape[1] / 2, cy + 0.6 * u - m.shape[0] / 2)
    # motes: an arc round the ocean planet, a line between rock and ringed
    mote = [pics["mote_1"][0], pics["mote_2"][0]]
    cx, cy, w = centres[2]
    r = 1.8 * u
    for k in range(9):
        a = math.radians(200 + 18 * k)
        p = mote[k % 2]
        over(canvas, p, cx + r * math.cos(a) - p.shape[1] / 2, cy + r * math.sin(a) - p.shape[0] / 2)
    x0, y0, x1, y1 = centres[3][0], centres[3][1], centres[0][0], centres[0][1]
    for k in range(1, 6):
        t = k / 6
        p = mote[k % 2]
        over(canvas, p, x0 + (x1 - x0) * t - p.shape[1] / 2, y0 + (y1 - y0) * t - p.shape[0] / 2 - math.sin(t * math.pi) * u)
    # comet with a tail along a curve, heading toward the right
    comet = pics["comet"][0]
    tail = pics["tail"][0]
    pts = []
    for k in range(25):
        t = k / 24.0
        pts.append((0.30 * W - t * 0.20 * W, 0.50 * H - 1.7 * u + 0.2 * u * math.sin(t * 3) + t * 0.9 * u))
    head = (0.30 * W, 0.50 * H - 1.7 * u)
    for k, (px, py) in reversed(list(enumerate(pts[1:], 1))):
        # eight segments, each drawn at one of the shrinking sizes (the game has no fade to use)
        if k > 8 * 3:
            continue
        img = tails[min(len(tails) - 1, (k - 1) // 6)]
        canvas.paste(Image.fromarray(img, "RGBA"), (int(px - img.shape[1] / 2), int(py - img.shape[0] / 2)), Image.fromarray(img, "RGBA"))
    over(canvas, comet, head[0] - comet.shape[1] / 2, head[1] - comet.shape[0] / 2)
    # title card in the top right corner
    t = pics["title"][0]
    over(canvas, t, W - t.shape[1] - 16, 12)
    canvas.save(os.path.join(SHOTS, "scene-%s.png" % screen))


def diff(screen, names, jobs, pics):
    """svgio against resvg, composed on the sky: mean and worst channel difference."""
    rows = []
    lines = []
    for n, j in zip(names, jobs):
        a = pics[n][0]
        try:
            b = run_resvg(j[0], j[1])
        except Exception as e:  # resvg-py is optional
            lines.append("%s: no resvg (%s)" % (n, e))
            continue
        h = min(a.shape[0], b.shape[0])
        w = min(a.shape[1], b.shape[1])
        ca = Image.new("RGB", (w, h), SKY)
        cb = Image.new("RGB", (w, h), SKY)
        over(ca, a[:h, :w], 0, 0)
        over(cb, b[:h, :w], 0, 0)
        da = np.abs(np.asarray(ca).astype(int) - np.asarray(cb).astype(int))
        lines.append("%-9s %-14s mean %.2f  max %3d  differs>24: %.1f%%" % (screen, n, da.mean(), da.max(), 100.0 * (da.max(axis=2) > 24).mean()))
        rows.append((n, ca, cb, Image.fromarray(np.clip(da * 4, 0, 255).astype(np.uint8))))
    y = 0
    scale = lambda im: im if im.width >= 60 else im.resize((im.width * 4, im.height * 4), Image.NEAREST)
    H = sum(max(scale(r[1]).height, 1) + 6 for r in rows)
    W = max(scale(r[1]).width for r in rows) * 3 + 40
    canvas = Image.new("RGB", (W, H), (30, 30, 30))
    for n, ca, cb, dd in rows:
        x = 0
        for im in (ca, cb, dd):
            im = scale(im)
            canvas.paste(im, (x, y))
            x += im.width + 10
        y += scale(ca).height + 6
    canvas.save(os.path.join(SHOTS, "diff-%s.png" % screen))
    with open(os.path.join(SHOTS, "diff-%s.txt" % screen), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
