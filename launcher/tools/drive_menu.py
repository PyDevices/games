"""Drive the menu with gamekit events and wait for a window capture."""

import os
import sys

sys.path.insert(0, ".")

import gamekit
import inputevents as ev

from launcher import menu
from launcher.catalog import ROOT, read_catalog
from launcher.layout import Layout


def _click(rect, touch=False):
    x, y, w, h = rect
    return ev.Button(ev.MOUSEBUTTONDOWN, (x + w // 2, y + h // 2), 1, touch, 0)


def _key(code):
    return ev.Key(ev.KEYDOWN, "", code, 0, 0, 0)


def drive(count, shot, title):
    menu.TITLE = title
    cards = read_catalog(ROOT)
    if count == 8:
        cards += read_catalog("launcher/tests/fixtures/library")
    assert len(cards) == count
    display, owned = menu._open_display()
    assert owned
    expected_size = tuple(map(int, os.getenv("GAMES_SIZE", "800x480").split("x")))
    assert (display.width, display.height) == expected_size
    layout = Layout(display.width, display.height, count)
    poll = display.get_events
    expected = 0
    steps = []
    if count > 1:
        steps.append(_click(layout.cards[1], touch=True))
        steps.append(ev.JoyHatMotion(ev.JOYHATMOTION, 0, 0, (1, 0)))
        steps.append(ev.JoyHatMotion(ev.JOYHATMOTION, 0, 0, (0, 0)))
        steps.append(ev.JoyAxisMotion(ev.JOYAXISMOTION, 0, 0, 0.8))
        steps.append(ev.JoyAxisMotion(ev.JOYAXISMOTION, 0, 0, 0.0))
        steps.append(_key(gamekit.keys.RIGHT))
        expected = 4
        if layout.scroll:
            steps.append(_click(layout.scroll[2]))
            expected = min(count - 1, expected + layout.columns)
    # Exercise all confirmation paths across the matrix.
    if display.width == 320:
        play = _click(layout.play, touch=True)
    elif display.width == 480:
        play = _key(gamekit.keys.SPACE)
    elif count == 8:
        play = ev.JoyButtonDown(ev.JOYBUTTONDOWN, 0, 0)
    else:
        play = _key(gamekit.keys.RETURN)

    frame = 0
    announced = False

    def until_shot():
        nonlocal frame, announced
        poll()
        frame += 1
        if frame <= 2:
            return ()
        if steps:
            return (steps.pop(0),)
        if not announced:
            announced = True
            print("READY", sys.platform, gamekit.__file__, expected_size, count, cards[expected]["id"])
        try:
            if os.stat(shot)[6]:
                return (play,)
        except OSError:
            pass
        return ()

    exit_sent = False

    def exit_click():
        nonlocal exit_sent
        assert not exit_sent, "Exit did not stop the menu"
        exit_sent = True
        poll()
        return (_click(layout.exit),)

    try:
        chosen = menu.run(cards=cards, display=display, events=until_shot, frames=1000)
        assert chosen == cards[expected], (chosen, cards[expected])
        assert menu.run(cards=cards, display=display, events=exit_click, frames=20) is None
        assert exit_sent
        print("PASS", expected_size, count, chosen["id"], "Play and Exit")
    finally:
        display.quit()


drive(int(sys.argv[1]), sys.argv[2], sys.argv[3])
