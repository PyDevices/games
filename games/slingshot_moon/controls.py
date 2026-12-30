# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
"""Feed anywhere-touch and gamepad A into gamekit's mouse hooks."""

import inputevents as ev
from gamekit import keys

PAD_BUTTON = 8
TOUCH_BUTTON = 9
_POS = (0, 0)
# A board's touch_rotation_table masks, as appdev reads them.
_ROTATION_TABLE = (0b000, 0b101, 0b110, 0b011)
_SWAP_XY = 0b001
_REVERSE_X = 0b010
_REVERSE_Y = 0b100


def leaves(pos, playing, width, height):
    """True when a press at *pos* is on the BACK corner, which only the
    title and end screens show: *width* by *height* at the top left."""
    return not playing and pos[0] < width and pos[1] < height


def _primary(points):
    # touch_read gives a sequence of (x, y[, size, id]) contacts; an older
    # driver gives one bare (x, y).
    first = points[0]
    return first if isinstance(first, (tuple, list)) else points


def _button(held, number, pos=_POS):
    kind = ev.MOUSEBUTTONDOWN if held else ev.MOUSEBUTTONUP
    return ev.Button(kind, pos, number, False, None)


class ButtonEvents:
    """*touch_read* is a board's: its points are the panel's, so pass the
    *display* and the board's *rotation_table* to turn them the display's way."""

    def __init__(self, host_read, touch_read, display=None, rotation_table=None):
        self.host_read = host_read
        self.touch_read = touch_read
        self.display = display
        rotation = getattr(display, "rotation", 0) % 360 if display is not None else 0
        self.mask = (rotation_table or _ROTATION_TABLE)[rotation // 90]
        self.board_touch = False
        self.touch_pos = _POS
        self.fingers = set()
        self.pads = set()

    def __call__(self):
        batch = self.host_read() if self.host_read is not None else None
        out = None
        if batch:
            out = []
            for event in batch:
                kind = event.type
                if kind == ev.KEYDOWN and event.key == keys.ESCAPE:
                    out.append(ev.Quit(ev.QUIT))
                elif kind in (ev.FINGERDOWN, ev.FINGERUP):
                    was_held = self.board_touch or bool(self.fingers)
                    if kind == ev.FINGERDOWN:
                        self.fingers.add(event.finger_id)
                    else:
                        self.fingers.discard(event.finger_id)
                    held = self.board_touch or bool(self.fingers)
                    if held != was_held:
                        out.append(_button(held, TOUCH_BUTTON, event.pos))
                elif kind in (ev.JOYBUTTONDOWN, ev.JOYBUTTONUP):
                    if event.button == 0:
                        was_held = bool(self.pads)
                        if kind == ev.JOYBUTTONDOWN:
                            self.pads.add(event.instance_id)
                        else:
                            self.pads.discard(event.instance_id)
                        if bool(self.pads) != was_held:
                            out.append(_button(bool(self.pads), PAD_BUTTON))
                else:
                    out.append(event)
        if self.touch_read is not None:
            points = self.touch_read()
            held = bool(points)
            if held:
                self.touch_pos = self._map(_primary(points))
            if held != self.board_touch:
                self.board_touch = held
                if not self.fingers:
                    if out is None:
                        out = []
                    out.append(_button(held, TOUCH_BUTTON, self.touch_pos))
        return out

    def _map(self, point):
        x, y = int(point[0]), int(point[1])
        if self.mask & _SWAP_XY:
            x, y = y, x
        if self.mask & _REVERSE_X:
            x = self.display.width - x - 1
        if self.mask & _REVERSE_Y:
            y = self.display.height - y - 1
        return (x, y)
