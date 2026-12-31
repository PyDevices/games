# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
"""Play a one-button comet game with gamekit."""

import json
import sys
import time
from array import array

from boarddev import env_get
from gamekit import exit as quit_game
from gamekit import keyboard, keys, music, screen, sounds, storage
from gamekit.colors import to565

_path = __file__.replace("\\", "/")
BASE = (_path.rsplit("/", 1)[0] or "/") if "/" in _path else "."
# gamekit executes a script without adding its folder to the import path.
if BASE not in sys.path:
    sys.path.insert(0, BASE)

import controls
import sky
from pictures import (
    DAWN_COLOR,
    SKY,
    STAR_COLOR,
    CardLabel,
    CounterLabel,
    Label,
    Pictures,
    draw_ring,
    draw_small_stars,
    heading,
)
from records import record_end

try:
    from time import sleep_us, ticks_diff, ticks_ms, ticks_us
except ImportError:
    def ticks_us():
        return time.monotonic_ns() // 1000

    def ticks_ms():
        return time.monotonic_ns() // 1000000

    def ticks_diff(a, b):
        return a - b

    def sleep_us(us):
        time.sleep(us / 1000000)


TITLE = "Slingshot Moon"

_demo = env_get("SLINGSHOT_DEMO")
DEMO_SEED = int(_demo) if _demo is not None else None
if DEMO_SEED is None:
    CONTROLS = [("Space / Click / Tap / A", "Hold to swing"), ("Release", "Fly"), ("Esc / < BACK", "Leave")]

FRAME_US = 0
if sys.platform in ("win32", "linux", "darwin"):
    _fps = env_get("SLINGSHOT_FPS")
    if _fps is not None:
        _fps = int(_fps)
        if _fps <= 0:
            raise ValueError("SLINGSHOT_FPS must be positive")
        FRAME_US = (1000000 + _fps - 1) // _fps

TITLE_DELAY = sky.SECOND // 4
END_DELAY = sky.SECOND // 2
HOLD_TIME = 5 * sky.SECOND // 2
DEMO_TIME = 60 * sky.SECOND
# Gamekit reports integer milliseconds as float seconds. Convert its normal
# frame times without allocating boxed floats in update.
_FRAME_TIMES = {ms / 1000: ms * (sky.SECOND // 1000) for ms in range(100)}
UNIT = sky.UNIT
TAIL = sky.TAIL
STARS = 24
SMALL_STARS = 18
PALE = "#ffe9c1"
MUTED = "#b7bfdd"
ACCENT = "#f0a18c"
TITLE_SCREEN, PLAY, END = 0, 1, 2

state = TITLE_SCREEN
screen_wait = TITLE_DELAY
hint_left = 0
last_update = None
art = None
buttons = 0
was_held = False
best = score = chain = 0
new_best = False
score_label = chain_label = hold_label = back_label = None
title_labels = end_labels = reason_labels = ()
warning = False
star_x = [0] * STARS
star_y = [0] * STARS
star_rows = None
direct_pixels = direct_blend = False
aim_x = [0] * sky.AIM_DOTS
aim_y = [0] * sky.AIM_DOTS
frames = demo_played = demo_best = demo_distance = 0
demo_start = None
effects = ()
mote_notes = ()
mote_note = 0
sound = ()

TAGLINE = "Hold to swing. Let go to fly."
AIM_COLOR = (250, 218, 163)
AIM_565 = to565(*AIM_COLOR)
REASONS = ("", "PLANET IMPACT", "MOON IMPACT", "LEFT THE SKY", "OUT OF GLOW", "CAUGHT BY DAWN")


def _layout():
    """Lay out the sky and HUD at the dimensions supplied by gamekit."""
    global ANCHOR, ANCHOR_WORLD, FIELD, world, _PX_NUM, _PX_DEN
    global LABEL, SMALL, TAG_SIZE, TITLE_SIZE, MARGIN, HUD_H, BACK_W, BACK_H, AIM_SIZE
    global title_pos, moon_pos, tag_pos, best_pos, press_pos

    ANCHOR = min(WIDTH * 6 // 25, HEIGHT * 11 // 60)
    ANCHOR_WORLD = ANCHOR * sky.HEIGHT // HEIGHT
    FIELD = WIDTH * sky.HEIGHT // HEIGHT
    ahead = max(8 * UNIT, (WIDTH - ANCHOR) * sky.HEIGHT // HEIGHT + 2 * UNIT)
    world = sky.Sky(0, ahead=ahead)

    LABEL = max(8, HEIGHT // 28)
    SMALL = max(8, HEIGHT // 38)
    TAG_SIZE = min(SMALL, max(8, (WIDTH - 12) // len(TAGLINE)))
    TITLE_SIZE = max(8, min(HEIGHT // 11, (WIDTH - 8) // 10))
    MARGIN = max(8, HEIGHT // 34)
    HUD_H = LABEL + 2 * MARGIN
    # BACK leaves the game from the title and end screens: a finger-sized corner.
    BACK_W = max(WIDTH // 6, 4 * LABEL)
    BACK_H = max(HUD_H, HEIGHT // 8)
    AIM_SIZE = max(2, HEIGHT // 160)
    title_pos = (WIDTH // 2, HEIGHT * 29 // 100)
    moon_pos = (WIDTH // 2, HEIGHT * 42 // 100)
    tag_pos = (WIDTH // 2, HEIGHT * 56 // 100)
    best_pos = (WIDTH // 2, HEIGHT * 66 // 100)
    press_pos = (WIDTH // 2, HEIGHT * 79 // 100)

    # Reduce the ratio once so a visible coordinate usually fits in a small int.
    _a, _b = HEIGHT, sky.HEIGHT
    while _b:
        _a, _b = _b, _a % _b
    _PX_NUM, _PX_DEN = HEIGHT // _a, sky.HEIGHT // _a


def _prepare():
    global art, best, effects, mote_notes, sound
    global direct_pixels, direct_blend, star_rows
    canvas = screen.canvas
    direct_pixels = canvas.scale == 1 and not canvas.letterboxed
    direct_blend = direct_pixels and hasattr(canvas.fb, "blit_blend")
    art = Pictures(BASE, WIDTH, HEIGHT)
    best = storage.get("best", 0)
    _prepare_labels(canvas)
    effects = tuple(getattr(sounds, "catch_%d" % n, None) for n in range(1, 9))
    mote_notes = tuple(getattr(sounds, "mote_%d" % n, None) for n in range(1, 6))
    sound = tuple(getattr(sounds, name, None) for name in ("release", "select", "crash", "dawn", "fizzle", "best"))
    for effect in effects + mote_notes + sound:
        if effect is not None:
            effect.get_length()
    try:
        music.play("theme")
    except KeyError:
        pass
    star_rows = array("I")
    seed = 1961
    for i in range(STARS):
        seed = (109 * seed + 1021) & 65535
        star_x[i] = seed * WIDTH // 65536
        seed = (109 * seed + 1021) & 65535
        y = seed * HEIGHT // 65536
        star_y[i] = y
        if i < SMALL_STARS:
            star_rows.extend((star_x[i], y, art.dawn_edge[y]))
    if DEMO_SEED is not None:
        _start(DEMO_SEED)


def _prepare_labels(canvas):
    global score_label, chain_label, hold_label, back_label, title_labels, end_labels, reason_labels
    direct_alpha = direct_pixels and hasattr(canvas.fb, "blit_alpha")
    score_label = CounterLabel(BASE, LABEL, PALE, direct_alpha, "SCORE ")
    chain_label = CounterLabel(BASE, LABEL, ACCENT, direct_alpha, "CHAIN x", score_label.digits)
    hold_label = Label(BASE, SMALL, PALE, direct_alpha)
    score_label.set(score)
    chain_label.set(chain if chain > 1 else None)
    hold_label.set("HOLD")
    back_label = Label(BASE, LABEL, MUTED, direct_alpha)
    back_label.set("< BACK")

    def card(text, size, color, pos):
        label = CardLabel(BASE, size, color, direct_alpha, canvas, pos)
        label.set(text)
        return label

    best_text = "BEST %d" % best
    title_labels = (
        card(TAGLINE, TAG_SIZE, MUTED, tag_pos),
        card(best_text, LABEL, PALE, best_pos),
        card("PRESS TO START", SMALL, ACCENT, press_pos),
    )
    end_labels = (
        card("SCORE %d" % score, TITLE_SIZE, PALE, moon_pos),
        card(best_text, LABEL, MUTED, tag_pos),
        card("NEW BEST", SMALL, PALE, best_pos),
        card("PRESS TO RESTART", SMALL, ACCENT, press_pos),
    )
    reason_labels = tuple(card(reason, LABEL, ACCENT, title_pos) for reason in REASONS)


def _play(effect):
    if effect is not None:
        effect.play()


def _start(seed):
    global state, new_best, warning, hint_left
    world.reset(seed)
    hint_left = HOLD_TIME
    warning = new_best = False
    state = PLAY
    _read_score()


def _read_score():
    global score, chain
    if score != world.score:
        score = world.score
        score_label.set(score)
    if chain != world.chain:
        chain = world.chain
        chain_label.set(chain if chain > 1 else None)


def _finish_run():
    global state, best, new_best
    state = END
    end_labels[0].set("SCORE %d" % score)
    reason = world.reason
    _play(sound[4] if reason == sky.FIZZLE else sound[3] if reason == sky.DAWN else sound[2])
    new_best = record_end(storage, reason, score)
    if new_best:
        best = score
        best_text = "BEST %d" % best
        title_labels[1].set(best_text)
        end_labels[1].set(best_text)
        _play(sound[5])
    if sys.implementation.name == "micropython" and storage.path is not None:
        # gamekit's Storage.save() calls dict(self), which can't copy a dict subclass on
        # MicroPython. Fixed in omnipython#1704 after v0.10.0: drop this branch once a gamekit
        # release carries it.
        with open(storage.path, "w") as file:
            json.dump(dict(storage.items()), file)
    else:
        storage.save()


def on_mouse_down(pos, button):
    global buttons
    if DEMO_SEED is None and controls.leaves(pos, state == PLAY, BACK_W, BACK_H):
        quit_game()
        return
    if 1 <= button <= 3 or button in (controls.PAD_BUTTON, controls.TOUCH_BUTTON):
        buttons |= 1 << button


def on_mouse_up(button):
    global buttons
    buttons &= ~(1 << button)


def on_key_down(key):
    if key == keys.ESCAPE:
        quit_game()


def _frame_elapsed(dt):
    global last_update
    now = ticks_us()
    if last_update is None:
        last_update = now
        return 0
    elapsed_us = ticks_diff(now, last_update)
    if FRAME_US and 0 <= elapsed_us < FRAME_US:
        sleep_us(FRAME_US - elapsed_us)
        now = ticks_us()
        elapsed_us = ticks_diff(now, last_update)
    last_update = now
    if not FRAME_US and dt is not None:
        if dt >= 0.1:
            return sky.MAX_ELAPSED
        if dt <= 0:
            return 0
        elapsed = _FRAME_TIMES.get(dt)
        if elapsed is not None:
            return elapsed
    # A desktop cap sleeps inside update, outside the engine's dt sample.
    return 3 * min(sky.MAX_ELAPSED // 3, max(0, elapsed_us))


def update(dt=None):
    global was_held, screen_wait
    if art is None:
        _prepare()
    elapsed = _frame_elapsed(dt)
    if DEMO_SEED is not None:
        _update_demo(elapsed)
        return

    held = bool(buttons) or keyboard[keys.SPACE]
    pressed = held and not was_held
    was_held = held
    if state != PLAY:
        screen_wait = max(0, screen_wait - elapsed)
        if pressed and not screen_wait:
            _play(sound[1])
            _start(ticks_ms())
        return

    played = _advance_play(elapsed, held)
    if world.reason:
        _finish_run()
        screen_wait = max(0, END_DELAY - (elapsed - played))


def _advance_play(elapsed, held):
    global warning, mote_note, hint_left
    played = world.step(elapsed, held)
    hint_left = max(0, hint_left - played)
    _read_score()
    events = world.events
    if events & sky.CATCH:
        mote_note = 0
        _play(effects[min(8, world.chain) - 1])
    if events & sky.RELEASE:
        _play(sound[0])
    if events & sky.MOTE:
        _play(mote_notes[mote_note])
        mote_note = (mote_note + 1) % 5
    near_dawn = world.x - world.dawn < 3 * UNIT // 4
    if near_dawn and not warning:
        _play(sound[3])
    warning = near_dawn
    return played


def _update_demo(elapsed):
    global demo_start, demo_played, demo_best, demo_distance
    if demo_start is None:
        demo_start = last_update
    elapsed = min(elapsed, DEMO_TIME - demo_played)
    while elapsed:
        played = _advance_play(elapsed, None)
        demo_played += played
        elapsed -= played
        if world.reason:
            demo_best = max(demo_best, score)
            demo_distance = max(demo_distance, world.furthest)
            _start(DEMO_SEED)
    if demo_played == DEMO_TIME:
        wall_us = ticks_diff(last_update, demo_start)
        rate = frames * 100000000 // wall_us
        distance = (100 * max(demo_distance, world.furthest) + UNIT // 2) // UNIT
        print("Slingshot Moon demo: %d seconds played, %d frames, %d.%02d average fps, "
              "distance %d.%02d u, score %d" %
              (demo_played // sky.SECOND, frames, rate // 100, rate % 100,
               distance // 100, distance % 100, max(demo_best, score)))
        quit_game()


def _px(value):
    return value * _PX_NUM // _PX_DEN


def _draw_stars(canvas, camera_px, dawn_left):
    if direct_pixels and draw_small_stars is not None:
        draw_small_stars(canvas.buf, star_rows, camera_px // 10 % WIDTH, dawn_left,
                         WIDTH, HEIGHT, art.stars[0].w, STAR_COLOR)
        i = SMALL_STARS
    else:
        i = 0
    edge = art.dawn_edge
    small_shift, big_shift = camera_px // 10, camera_px // 4
    stars = art.stars
    while i < STARS:
        big = i >= SMALL_STARS
        star = stars[big]
        x = (star_x[i] - (big_shift if big else small_shift)) % WIDTH
        y = star_y[i]
        if x - star.cx >= dawn_left + edge[y]:
            star.draw(canvas, x, y, direct_blend and big)
        i += 1


def _draw_dawn(canvas, front):
    dawn = art.dawn
    if front <= -dawn.w:
        return
    if front > 0:
        canvas.fill_rect(0, 0, min(WIDTH, front), HEIGHT, DAWN_COLOR)
    if direct_pixels:
        canvas.fb.blit(art.dawn_fb, front, 0)
    else:
        dawn.draw(canvas, front + dawn.cx, HEIGHT // 2, False)


def _draw_planet(canvas, planet, x, y, camera, fraction):
    spent = art.planet[planet.kind].draw(canvas, x, y, direct_blend)
    if planet.moon_rate:
        moon_x = sky.interpolate(planet.previous_moon_x, planet.moon_x, fraction)
        moon_y = sky.interpolate(planet.previous_moon_y, planet.moon_y, fraction)
        spent += art.moon.draw(canvas, _px(moon_x - camera), _px(moon_y), direct_blend)
    return spent


def _draw_captures(canvas, camera, fraction):
    budget = 60 - STARS - TAIL - 3
    right = camera + FIELD
    for planet in world.planets:
        if planet.index < 0:
            continue
        planet_x, ring = planet.x, planet.ring
        if not camera - ring <= planet_x <= right + ring:
            continue
        x, y = _px(planet_x - camera), _px(planet.y)
        ring_px = _px(ring)
        draw_ring(canvas, x, y, ring_px, world.in_ring(planet))
        budget -= _draw_planet(canvas, planet, x, y, camera, fraction)
        if planet.index == 0 and world.chain == 0 and hint_left:
            _draw_labels(canvas, x, y + ring_px + SMALL)
    return budget


def _draw_motes(canvas, camera, budget):
    budget = min(16, budget)
    right = camera + FIELD + 8 * UNIT
    twinkle = world.twinkle // 10
    pictures = art.motes
    blend = direct_blend
    for planet in world.planets:
        if budget <= 0:
            break
        i = planet.index
        if i < 0 or not camera - planet.ring <= planet.x <= right:
            continue
        i += twinkle
        for mote in planet.motes:
            if budget > 0 and mote.live:
                budget -= pictures[(i & 2) != 0].draw(canvas, _px(mote.x - camera), _px(mote.y), blend)
            i += 1


def _draw_aim(canvas, comet_y):
    dots = world.aim(aim_x, aim_y)
    i = 0
    while i < dots:
        x = ANCHOR + _px(aim_x[i] - world.x)
        y = _px(comet_y + aim_y[i] - world.y)
        if 0 <= x < WIDTH and 0 <= y < HEIGHT:
            x -= AIM_SIZE // 2
            y -= AIM_SIZE // 2
            if direct_pixels:
                canvas.fb.fill_rect(x, y, AIM_SIZE, AIM_SIZE, AIM_565)
            else:
                canvas.fill_rect(x, y, AIM_SIZE, AIM_SIZE, AIM_COLOR)
        i += 1


def _draw_tail(canvas, camera):
    remaining = max(0, min(TAIL, (TAIL * world.glow + sky.FULL_GLOW - 1) // sky.FULL_GLOW))
    tail_x, tail_y = world.tail_x, world.tail_y
    index = world.tail_index
    pictures = art.tail
    blend = direct_blend
    while remaining:
        i = (index - remaining) % TAIL
        pic = pictures[(remaining - 1) // 3]
        pic.draw(canvas, _px(tail_x[i] - camera), _px(tail_y[i]), blend)
        remaining -= 1


def _draw_comet(canvas, comet_y):
    art.comet[heading(world.vx, world.vy)].draw(canvas, ANCHOR, _px(comet_y), direct_blend)


def _draw_labels(canvas, hold_x=None, hold_y=0):
    if hold_x is not None:
        hold_label.draw(canvas, hold_x, hold_y, 1)
    elif state == PLAY:
        score_label.draw(canvas, MARGIN, HUD_H // 2)
        chain_label.draw(canvas, WIDTH - MARGIN, HUD_H // 2, 2)
    elif state == TITLE_SCREEN:
        back_label.draw(canvas, MARGIN, BACK_H // 2)
        title_labels[0].draw(canvas)
        title_labels[1].draw(canvas)
        if not screen_wait:
            title_labels[2].draw(canvas)
    else:
        back_label.draw(canvas, MARGIN, BACK_H // 2)
        reason_labels[world.reason].draw(canvas)
        end_labels[0].draw(canvas)
        end_labels[1].draw(canvas)
        if new_best:
            end_labels[2].draw(canvas)
        if not screen_wait:
            end_labels[3].draw(canvas)


def _playfield(canvas):
    fraction = world.fraction
    comet_x = sky.interpolate(world.previous_x, world.x, fraction)
    comet_y = sky.interpolate(world.previous_y, world.y, fraction)
    camera = comet_x - ANCHOR_WORLD
    front = _px(sky.interpolate(world.previous_dawn, world.dawn, fraction) - camera)
    _draw_dawn(canvas, front)
    _draw_stars(canvas, _px(camera), front)
    budget = _draw_captures(canvas, camera, fraction)
    _draw_motes(canvas, camera, budget)
    _draw_aim(canvas, comet_y)
    _draw_tail(canvas, camera)
    _draw_comet(canvas, comet_y)
    _draw_labels(canvas)


def draw():
    global frames
    if art is None:
        _prepare()
    if DEMO_SEED is not None:
        frames += 1
    canvas = screen.canvas
    # A whole-frame clear drops the pending sync from the displayed buffer.
    canvas.clear(SKY)
    if state == PLAY:
        _playfield(canvas)
    else:
        _draw_stars(canvas, 0, -art.dawn.w - art.stars[1].w)
        if state == TITLE_SCREEN:
            art.title.draw(canvas, WIDTH // 2, HEIGHT * 35 // 100, direct_blend)
        _draw_labels(canvas)


def launch():
    """Run on a board or desktop with touch anywhere and gamepad A."""
    import gamekit

    if sys.platform == "win32" and not env_get("OMNIPYTHON_DISPLAY"):
        # SDL sends controller and finger events on Windows.
        from boarddev import env_set

        env_set("OMNIPYTHON_DISPLAY", "sdl")
    try:
        import board_config
    except ImportError as exc:
        if "'board_config'" not in str(exc):
            raise
        board_config = None

    host_read = getattr(board_config, "host_read", None)
    touch_read = getattr(board_config, "touch_read", None)
    table = getattr(board_config, "touch_rotation_table", None)
    game = gamekit.run(__file__, size="display", start_loop=False)
    reader = host_read or game.events
    if reader is not None or touch_read is not None:
        game.events = controls.ButtonEvents(reader, touch_read, game.display, table)
    return game.mainloop()


def _set_desktop_score_path():
    from pathlib import Path

    home = Path.home()
    if sys.platform == "win32":
        root = Path(env_get("LOCALAPPDATA") or home / "AppData" / "Local")
    elif sys.platform == "darwin":
        root = home / "Library" / "Application Support"
    else:
        configured = Path(env_get("XDG_DATA_HOME") or "")
        root = configured if configured.is_absolute() else home / ".local" / "share"

    folder = root / "omnipython-games"
    folder.mkdir(parents=True, exist_ok=True)
    score_path = folder / "slingshot_moon.json"
    if not score_path.exists():
        # Carry over scores from desktop checkouts on their next save.
        storage.path = BASE + "/slingshot_moon.json"
        storage.load()
    storage.path = str(score_path)


# A script opened through gamekit already has Actor and the display dimensions.
if "Actor" in globals():
    if (sys.implementation.name == "cpython" and
            sys.platform in ("linux", "darwin", "win32") and storage.path is None):
        _set_desktop_score_path()
    _layout()
elif __name__ == "__main__":
    launch()
