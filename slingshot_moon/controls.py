# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
"""Feed anywhere-touch and gamepad A into gamekit's mouse hooks."""

import inputevents as ev
from gamekit import keys

PAD_BUTTON = 8
TOUCH_BUTTON = 9
_POS = (0, 0)


def _button(held, number, pos=_POS):
    kind = ev.MOUSEBUTTONDOWN if held else ev.MOUSEBUTTONUP
    return ev.Button(kind, pos, number, False, None)


class ButtonEvents:
    def __init__(self, host_read, touch_read):
        self.host_read = host_read
        self.touch_read = touch_read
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
            point = self.touch_read()
            held = bool(point)
            if held:
                self.touch_pos = (point[0], point[1])
            if held != self.board_touch:
                self.board_touch = held
                if not self.fingers:
                    if out is None:
                        out = []
                    out.append(_button(held, TOUCH_BUTTON, self.touch_pos))
        return out
