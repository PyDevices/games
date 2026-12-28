# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
"""Play a one-button comet game with gamekit."""

import json
import sys
import time

from boarddev import env_get
from gamekit import Rect, keyboard, keys, music, screen, sounds, storage
from gamekit import exit as quit_game

_path = __file__.replace("\\", "/")
BASE = (_path.rsplit("/", 1)[0] or "/") if "/" in _path else "."
# gamekit executes a script without adding its folder to the import path.
if BASE not in sys.path:
    sys.path.insert(0, BASE)

import sky
from pictures import DAWN_COLOR, SKY, Label, Pictures, draw_ring, heading
from records import record_end

board_config = None
if sys.platform not in ("win32", "linux", "darwin", "android", "emscripten", "webassembly"):
    try:
        import board_config
    except ImportError as exc:
        if "'board_config'" not in str(exc):
            raise

try:
    from time import ticks_diff, ticks_ms
except ImportError:
    def ticks_ms():
        return time.monotonic_ns() // 1000000

    def ticks_diff(a, b):
        return a - b


TITLE = "Slingshot Moon"
BOARD_DISPLAY = getattr(board_config, "display_drv", None)
if BOARD_DISPLAY is not None:
    WIDTH, HEIGHT = BOARD_DISPLAY.width, BOARD_DISPLAY.height
else:
    WIDTH, HEIGHT = (int(n) for n in env_get("SLINGSHOT_SIZE", "800x480").lower().split("x"))
    if WIDTH <= 0 or HEIGHT <= 0:
        raise ValueError("SLINGSHOT_SIZE must be a positive WxH")

_demo = env_get("SLINGSHOT_DEMO")
DEMO_SEED = int(_demo) if _demo is not None else None
if DEMO_SEED is None:
    CONTROLS = [("Space / Click / Tap / A", "Hold to swing"), ("Release", "Fly")]

UNIT = sky.UNIT
ANCHOR = min(WIDTH * 6 // 25, HEIGHT * 11 // 60)
FIELD = WIDTH * sky.HEIGHT // HEIGHT
_AHEAD = max(8 * UNIT, (WIDTH - ANCHOR) * sky.HEIGHT // HEIGHT + 2 * UNIT)
TAIL = 8
STARS = 24
SMALL_STARS = 18
PALE = "#ffe9c1"
MUTED = "#b7bfdd"
ACCENT = "#f0a18c"
TITLE_SCREEN, PLAY, END = 0, 1, 2

world = sky.Sky(0, ahead=_AHEAD)
state = TITLE_SCREEN
art = None
buttons = 0
was_held = False
best = score = chain = 0
best_text = "BEST 0"
score_text = "SCORE 0"
chain_text = ""
new_best = False
score_label = chain_label = hold_label = None
warning = False
tail_x = [0] * TAIL
tail_y = [0] * TAIL
tail_index = tick = 0
star_x = [0] * STARS
star_y = [0] * STARS
aim_x = [0] * sky.AIM_DOTS
aim_y = [0] * sky.AIM_DOTS
frames = demo_start = demo_best = 0
effects = ()
mote_notes = ()
mote_note = 0
sound = ()

LABEL = max(8, HEIGHT // 28)
SMALL = max(8, HEIGHT // 38)
TAGLINE = "Hold to swing. Let go to fly."
TAG_SIZE = min(SMALL, max(8, (WIDTH - 12) // len(TAGLINE)))
TITLE_SIZE = max(8, min(HEIGHT // 11, (WIDTH - 8) // 10))
MARGIN = max(8, HEIGHT // 34)
HUD_H = LABEL + 2 * MARGIN
AIM_SIZE = max(2, HEIGHT // 160)
AIM_COLOR = (250, 218, 163)
title_pos = (WIDTH // 2, HEIGHT * 29 // 100)
dawn_solid = Rect(0, 0, 0, HEIGHT)
moon_pos = (WIDTH // 2, HEIGHT * 42 // 100)
tag_pos = (WIDTH // 2, HEIGHT * 56 // 100)
best_pos = (WIDTH // 2, HEIGHT * 66 // 100)
press_pos = (WIDTH // 2, HEIGHT * 79 // 100)
REASONS = ("", "PLANET IMPACT", "MOON IMPACT", "LEFT THE SKY", "OUT OF GLOW", "CAUGHT BY DAWN")


def _prepare():
    global art, best, best_text, effects, mote_notes, sound, score_label, chain_label, hold_label
    art = Pictures(BASE, WIDTH, HEIGHT)
    score_label, chain_label = Label(BASE, LABEL, PALE), Label(BASE, LABEL, ACCENT)
    hold_label = Label(BASE, SMALL, PALE)
    score_label.set(score_text)
    chain_label.set(chain_text)
    hold_label.set("HOLD")
    best = storage.get("best", 0)
    best_text = "BEST %d" % best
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
    seed = 1961
    for i in range(STARS):
        seed = (109 * seed + 1021) & 65535
        star_x[i] = seed * WIDTH // 65536
        seed = (109 * seed + 1021) & 65535
        star_y[i] = seed * HEIGHT // 65536
    if DEMO_SEED is not None:
        _start(DEMO_SEED)


def _play(effect):
    if effect is not None:
        effect.play()


def _start(seed):
    global state, new_best, tail_index, tick, warning
    world.reset(seed)
    i = 0
    while i < TAIL:
        tail_x[i] = world.x - (TAIL - i) * 2 * world.vx
        tail_y[i] = world.y
        i += 1
    tail_index = tick = 0
    warning = new_best = False
    state = PLAY
    _read_score()


def _read_score():
    global score, chain, score_text, chain_text
    if score != world.score:
        score = world.score
        score_text = "SCORE %d" % score
        score_label.set(score_text)
    if chain != world.chain:
        chain = world.chain
        chain_text = "CHAIN x%d" % chain if chain > 1 else ""
        chain_label.set(chain_text)


def _finish_run():
    global state, best, best_text, new_best
    state = END
    reason = world.reason
    _play(sound[4] if reason == sky.FIZZLE else sound[3] if reason == sky.DAWN else sound[2])
    new_best = record_end(storage, reason, score)
    if new_best:
        best = score
        best_text = "BEST %d" % best
        _play(sound[5])
    if sys.implementation.name == "micropython" and storage.path is not None:
        # Storage.save() calls dict(self), which cannot copy a dict subclass here.
        with open(storage.path, "w") as file:
            json.dump(dict(storage.items()), file)
    else:
        storage.save()


def on_mouse_down(button):
    global buttons
    if 1 <= button <= 3 or button in (8, 9):
        buttons |= 1 << button


def on_mouse_up(button):
    global buttons
    buttons &= ~(1 << button)


def on_key_down(key):
    if key == keys.ESCAPE:
        quit_game()


def update():
    global was_held, tail_index, tick, warning, demo_start, demo_best, mote_note
    if art is None:
        _prepare()
    if DEMO_SEED is not None:
        if not demo_start:
            demo_start = ticks_ms()
        elapsed = ticks_diff(ticks_ms(), demo_start)
        if elapsed >= 60000:
            rate = frames * 100000 // elapsed
            print("Slingshot Moon demo: %d frames, %d.%02d average fps, score %d" %
                  (frames, rate // 100, rate % 100, max(demo_best, score)))
            quit_game()
        held = world.demo_held()
    else:
        held = bool(buttons) or keyboard[keys.SPACE]
    pressed = held and not was_held
    was_held = held
    if state != PLAY:
        if pressed:
            _play(sound[1])
            _start(ticks_ms())
        return

    world.step(1, held)
    tick = (tick + 1) & 32767
    if not tick & 1:
        tail_x[tail_index], tail_y[tail_index] = world.x, world.y
        tail_index = (tail_index + 1) % TAIL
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
    if world.reason:
        if DEMO_SEED is None:
            _finish_run()
        else:
            demo_best = max(demo_best, score)
            _start(DEMO_SEED)


def _px(value):
    return value // sky.HEIGHT * HEIGHT + value % sky.HEIGHT * HEIGHT // sky.HEIGHT


def _stars(camera_px, dawn_left):
    i = 0
    while i < STARS:
        layer = i >= SMALL_STARS
        x = (star_x[i] - camera_px // (4 if layer else 10)) % WIDTH
        y = star_y[i]
        star = art.stars[layer]
        if x - star.w // 2 >= dawn_left + art.dawn_edge[y]:
            star.draw(x, y, WIDTH, HEIGHT)
        i += 1


def _playfield():
    camera = world.x - ANCHOR * sky.HEIGHT // HEIGHT
    dawn = art.dawn
    front = _px(world.dawn - camera)
    if front > 0:
        dawn_solid.w = min(WIDTH, front)
        screen.draw.filled_rect(dawn_solid, DAWN_COLOR)
    dawn.draw(front + dawn.w // 2, HEIGHT // 2, WIDTH, HEIGHT)
    _stars(_px(camera), front)

    budget = 60 - STARS - TAIL - 3
    canvas = screen.canvas
    for planet in world.planets:
        if planet.index < 0 or not camera - planet.ring <= planet.x <= camera + FIELD + planet.ring:
            continue
        x, y = _px(planet.x - camera), _px(planet.y)
        hot = world.in_ring(planet)
        ring_px = _px(planet.ring)
        draw_ring(canvas, x, y, ring_px, hot)
        budget -= art.planet[planet.kind].draw(x, y, WIDTH, HEIGHT)
        if planet.moon_rate:
            budget -= art.moon.draw(_px(planet.moon_x - camera), _px(planet.moon_y), WIDTH, HEIGHT)
        if planet.index == 0 and world.chain == 0:
            hold_label.draw(x, y + ring_px + SMALL, 1)
    budget = min(16, budget)
    for planet in world.planets:
        if planet.index < 0 or not camera - planet.ring <= planet.x <= camera + FIELD + 8 * UNIT:
            continue
        i = planet.index
        for mote in planet.motes:
            if budget > 0 and mote.live:
                pic = art.motes[((tick // 10 + i) & 2) != 0]
                budget -= pic.draw(_px(mote.x - camera), _px(mote.y), WIDTH, HEIGHT)
            i += 1

    dots = world.aim(aim_x, aim_y)
    i = 0
    while i < dots:
        x = _px(aim_x[i] - camera)
        y = _px(aim_y[i])
        if 0 <= x < WIDTH and 0 <= y < HEIGHT:
            canvas.fill_rect(x - AIM_SIZE // 2, y - AIM_SIZE // 2, AIM_SIZE, AIM_SIZE, AIM_COLOR)
        i += 1

    remaining = max(0, min(TAIL, (TAIL * world.glow + sky.FULL_GLOW - 1) // sky.FULL_GLOW))
    while remaining:
        i = (tail_index - remaining) % TAIL
        pic = art.tail[min(2, (remaining - 1) // 3)]
        pic.draw(_px(tail_x[i] - camera), _px(tail_y[i]), WIDTH, HEIGHT)
        remaining -= 1
    art.comet[heading(world.vx, world.vy)].draw(ANCHOR, _px(world.y), WIDTH, HEIGHT)


def draw():
    global frames
    if art is None:
        _prepare()
    if DEMO_SEED is not None:
        frames += 1
    screen.fill(SKY)
    if state == PLAY:
        _playfield()
        score_label.draw(MARGIN, HUD_H // 2)
        chain_label.draw(WIDTH - MARGIN, HUD_H // 2, 2)
    elif state == TITLE_SCREEN:
        _stars(0, -art.dawn.w - art.stars[1].w)
        art.title.draw(WIDTH // 2, HEIGHT * 35 // 100, WIDTH, HEIGHT)
        screen.draw.text(TAGLINE, center=tag_pos, fontsize=TAG_SIZE, color=MUTED)
        screen.draw.text(best_text, center=best_pos, fontsize=LABEL, color=PALE)
        screen.draw.text("PRESS TO START", center=press_pos, fontsize=SMALL, color=ACCENT)
    else:
        _stars(0, -art.dawn.w - art.stars[1].w)
        screen.draw.text(REASONS[world.reason], center=title_pos, fontsize=LABEL, color=ACCENT)
        screen.draw.text(score_text, center=moon_pos, fontsize=TITLE_SIZE, color=PALE)
        screen.draw.text(best_text, center=tag_pos, fontsize=LABEL, color=MUTED)
        if new_best:
            screen.draw.text("NEW BEST", center=best_pos, fontsize=SMALL, color=PALE)
        screen.draw.text("PRESS TO RESTART", center=press_pos, fontsize=SMALL, color=ACCENT)


def open_display(title=TITLE):
    """Use the board panel or open a desktop window at the requested size."""
    if BOARD_DISPLAY is not None:
        return BOARD_DISPLAY
    if sys.platform == "win32":
        # SDL sends joystick and finger events. WinDisplay sends keyboard and mouse.
        from displaydev.sdldisplay import SDLDisplay

        return SDLDisplay(WIDTH, HEIGHT, scale=1.0, title=title)
    from displaydev.auto import AutoDisplay

    return AutoDisplay(WIDTH, HEIGHT, scale=1.0, title=title)


def launch():
    """Run on a board or desktop with touch anywhere and gamepad A."""
    import gamekit
    from controls import ButtonEvents

    display = open_display()
    host_read = getattr(board_config, "host_read", None) or getattr(display, "get_events", None)
    touch_read = getattr(board_config, "touch_read", None)
    events = ButtonEvents(host_read, touch_read) if host_read or touch_read else None
    return gamekit.run(globals(), display=display, events=events, base=BASE)


# A script opened through gamekit already has Actor and the other game globals.
if __name__ == "__main__" and "Actor" not in globals():
    launch()
