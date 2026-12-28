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
ANCHOR = min(WIDTH * 6 // 25, HEIGHT * 11 // 60)
FIELD = WIDTH * sky.HEIGHT // HEIGHT
_AHEAD = max(8 * UNIT, (WIDTH - ANCHOR) * sky.HEIGHT // HEIGHT + 2 * UNIT)
TAIL = sky.TAIL
STARS = 24
SMALL_STARS = 18
PALE = "#ffe9c1"
MUTED = "#b7bfdd"
ACCENT = "#f0a18c"
TITLE_SCREEN, PLAY, END = 0, 1, 2

world = sky.Sky(0, ahead=_AHEAD)
state = TITLE_SCREEN
screen_wait = TITLE_DELAY
hint_left = 0
last_update = None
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
star_x = [0] * STARS
star_y = [0] * STARS
aim_x = [0] * sky.AIM_DOTS
aim_y = [0] * sky.AIM_DOTS
frames = demo_played = demo_best = demo_distance = 0
demo_start = None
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
    global state, new_best, warning, hint_left
    world.reset(seed)
    hint_left = HOLD_TIME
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
    fraction = world.fraction
    comet_x = sky.interpolate(world.previous_x, world.x, fraction)
    comet_y = sky.interpolate(world.previous_y, world.y, fraction)
    camera = comet_x - ANCHOR * sky.HEIGHT // HEIGHT
    dawn = art.dawn
    front = _px(sky.interpolate(world.previous_dawn, world.dawn, fraction) - camera)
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
            moon_x = sky.interpolate(planet.previous_moon_x, planet.moon_x, fraction)
            moon_y = sky.interpolate(planet.previous_moon_y, planet.moon_y, fraction)
            budget -= art.moon.draw(_px(moon_x - camera), _px(moon_y), WIDTH, HEIGHT)
        if planet.index == 0 and world.chain == 0 and hint_left:
            hold_label.draw(x, y + ring_px + SMALL, 1)
    budget = min(16, budget)
    for planet in world.planets:
        if planet.index < 0 or not camera - planet.ring <= planet.x <= camera + FIELD + 8 * UNIT:
            continue
        i = planet.index
        for mote in planet.motes:
            if budget > 0 and mote.live:
                pic = art.motes[((world.twinkle // 10 + i) & 2) != 0]
                budget -= pic.draw(_px(mote.x - camera), _px(mote.y), WIDTH, HEIGHT)
            i += 1

    dots = world.aim(aim_x, aim_y)
    i = 0
    while i < dots:
        x = ANCHOR + _px(aim_x[i] - world.x)
        y = _px(comet_y + aim_y[i] - world.y)
        if 0 <= x < WIDTH and 0 <= y < HEIGHT:
            canvas.fill_rect(x - AIM_SIZE // 2, y - AIM_SIZE // 2, AIM_SIZE, AIM_SIZE, AIM_COLOR)
        i += 1

    remaining = max(0, min(TAIL, (TAIL * world.glow + sky.FULL_GLOW - 1) // sky.FULL_GLOW))
    while remaining:
        i = (world.tail_index - remaining) % TAIL
        pic = art.tail[min(2, (remaining - 1) // 3)]
        pic.draw(_px(world.tail_x[i] - camera), _px(world.tail_y[i]), WIDTH, HEIGHT)
        remaining -= 1
    art.comet[heading(world.vx, world.vy)].draw(ANCHOR, _px(comet_y), WIDTH, HEIGHT)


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
        if not screen_wait:
            screen.draw.text("PRESS TO START", center=press_pos, fontsize=SMALL, color=ACCENT)
    else:
        _stars(0, -art.dawn.w - art.stars[1].w)
        screen.draw.text(REASONS[world.reason], center=title_pos, fontsize=LABEL, color=ACCENT)
        screen.draw.text(score_text, center=moon_pos, fontsize=TITLE_SIZE, color=PALE)
        screen.draw.text(best_text, center=tag_pos, fontsize=LABEL, color=MUTED)
        if new_best:
            screen.draw.text("NEW BEST", center=best_pos, fontsize=SMALL, color=PALE)
        if not screen_wait:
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
