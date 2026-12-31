# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
"""Measure the seed-17 demo on a headless RGB565 canvas, without audio or present."""

import gc
import sys
from time import ticks_add, ticks_diff, ticks_us

from boarddev import env_set
from gamekit import Canvas, screen
from gamekit.audio import engine

FRAMES = 3600
calls = 0


def counted(draw):
    def submit(*args):
        global calls
        calls += 1
        return draw(*args)

    return submit


class CountedFramebuffer:
    def __init__(self, fb):
        self.fb = fb

    def __getattr__(self, name):
        method = getattr(self.fb, name)
        if name in ("blit", "blit_blend", "blit_alpha", "blit_rect", "fill_rect"):
            return counted(method)
        return method


def stats(name, values, unit=""):
    values.sort()
    print("%s min %d, median %d, worst %d%s"
          % (name, values[0], values[len(values) // 2], values[-1], unit))


def score_metrics():
    read_score = app._read_score
    times = [0] * FRAMES
    changes = 0

    def read():
        nonlocal changes
        if app.score == app.world.score and app.chain == app.world.chain:
            read_score()
            return
        start = ticks_us()
        read_score()
        times[changes] = ticks_diff(ticks_us(), start)
        changes += 1

    app._read_score = read
    run(timing=False)
    app._read_score = read_score
    print("Score/chain changes %d" % changes)
    stats("Read score/chain on change", times[:changes], " us")

    # Warm label paths, then count their heap growth with collection disabled.
    for value in range(100):
        app.world.score = value
        app.world.chain = value % 20
        read_score()
    allocated = 0
    # Collect between blocks so the old layout path can finish on the same heap.
    for first in range(100, 2100, 100):
        gc.collect()
        gc.disable()
        try:
            before = gc.mem_alloc()
            for value in range(first, first + 100):
                app.world.score = value
                app.world.chain = value % 20
                read_score()
            allocated += gc.mem_alloc() - before
        finally:
            gc.enable()
    print("Read score/chain, %d bytes over 2000 changes" % allocated)


def run(count=False, timing=True):
    global calls
    start_run = ticks_us()
    phase = 0

    def fixed_elapsed(dt):
        app.last_update = ticks_add(start_run, phase * 50000 // 3)
        return app.sky.TICK if phase else 0

    app._frame_elapsed = fixed_elapsed
    app.frames = app.demo_played = app.demo_best = app.demo_distance = 0
    app.demo_start = None
    app._start(app.DEMO_SEED)
    advance, paint = app.update, app.draw
    before, after = [0] * FRAMES, [0] * FRAMES
    if count:
        original_fb = screen.canvas.fb
        screen.canvas.fb = CountedFramebuffer(original_fb)
        ring = app.draw_ring
        app.draw_ring = counted(ring)
        # A batch written straight into the framebuffer is one submission.
        small_stars = getattr(app, "draw_small_stars", None)
        if small_stars is not None:
            app.draw_small_stars = counted(small_stars)
    gc.collect()
    for phase in range(FRAMES):
        if count:
            advance()
            calls = 0
            paint()
            after[phase] = calls
        elif timing:
            start = ticks_us()
            advance()
            middle = ticks_us()
            paint()
            end = ticks_us()
            before[phase] = ticks_diff(middle, start)
            after[phase] = ticks_diff(end, middle)
        else:
            advance()
            paint()
    phase = FRAMES
    advance()
    if count:
        screen.canvas.fb = original_fb
        app.draw_ring = ring
        if small_stars is not None:
            app.draw_small_stars = small_stars
        stats("Draw submissions/frame", after)
    elif timing:
        stats("Update", before, " us")
        stats("Draw", after, " us")


if __name__ == "__main__":
    # Run from the game directory. An optional source directory can select
    # another revision while using the same assets in this directory.
    sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else ".")
    env_set("SLINGSHOT_DEMO", "17")
    import slingshot_moon as app

    app.BASE = "."
    app.WIDTH, app.HEIGHT = 800, 480
    if not hasattr(app, "FIELD"):
        app._layout()
    app.quit_game = lambda: None
    engine.enabled = False
    screen.canvas = Canvas(app.WIDTH, app.HEIGHT)
    print("Headless seed %d at %dx%d from %s" % (app.DEMO_SEED, app.WIDTH, app.HEIGHT, app.__file__))
    app._prepare()
    run()
    run(count=True)
    score_metrics()
