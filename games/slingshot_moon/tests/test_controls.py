# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
"""ButtonEvents turns a board's touch contacts into presses at the right point."""

import os
import sys
import types
from collections import namedtuple

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# The game runs on gamekit and inputevents; these tests need only the event
# names and a Button, so a stand-in serves where they aren't installed.
try:
    import inputevents as ev
    from gamekit import keys  # noqa: F401
except ImportError:
    ev = types.ModuleType("inputevents")
    for number, name in enumerate(
        ("MOUSEBUTTONDOWN", "MOUSEBUTTONUP", "KEYDOWN", "QUIT", "FINGERDOWN", "FINGERUP", "JOYBUTTONDOWN", "JOYBUTTONUP")
    ):
        setattr(ev, name, number + 1)
    ev.Button = namedtuple("Button", "type pos button touch window")
    ev.Quit = namedtuple("Quit", "type")
    sys.modules["inputevents"] = ev
    gamekit = types.ModuleType("gamekit")
    gamekit.keys = types.SimpleNamespace(ESCAPE=27)
    sys.modules["gamekit"] = gamekit

import controls


class Display:
    width = 800
    height = 480

    def __init__(self, rotation=0):
        self.rotation = rotation


def touches(*reads):
    queue = list(reads)
    return lambda: queue.pop(0)


def test_contacts_press_at_the_primary_point():
    events = controls.ButtonEvents(None, touches(((10, 12),), ((10, 12), (500, 300)), ()))
    down = events()
    assert [(e.type, e.pos, e.button) for e in down] == [(ev.MOUSEBUTTONDOWN, (10, 12), controls.TOUCH_BUTTON)]
    assert events() is None  # a second finger moves nothing
    assert events.touch_pos == (10, 12)
    up = events()
    assert [(e.type, e.pos) for e in up] == [(ev.MOUSEBUTTONUP, (10, 12))]


def test_contacts_with_size_and_id():
    events = controls.ButtonEvents(None, touches(((40, 30, 9, 1),)))
    assert events()[0].pos == (40, 30)


def test_a_bare_point_from_an_older_driver():
    events = controls.ButtonEvents(None, touches((40, 30)))
    assert events()[0].pos == (40, 30)


def test_a_panel_turned_half_round():
    # The panel's bottom right is the display's top left.
    table = (0b110, 0b011, 0b000, 0b101)
    events = controls.ButtonEvents(None, touches(((789, 469),)), Display(), table)
    assert events()[0].pos == (10, 10)


def test_back_corner_leaves_only_off_the_play_screen():
    assert controls.leaves((10, 10), False, 100, 60)
    assert not controls.leaves((10, 10), True, 100, 60)
    assert not controls.leaves((150, 10), False, 100, 60)
    assert not controls.leaves((10, 70), False, 100, 60)


def test_pad_buttons_go_to_gamekits_key_map():
    button = namedtuple("JoyButton", "type instance_id button")
    down = button(ev.JOYBUTTONDOWN, -1, 0)
    up = button(ev.JOYBUTTONUP, -1, 0)
    events = controls.ButtonEvents(touches([down, up]), None)
    assert events() == [down, up]
