"""Browse games and choose one to play."""

import os
import sys

import gamekit
from gamekit import keys, mouse, screen
from gamekit.art import load_art

if __name__ == "__main__":
    script_parts = __file__.replace("\\", "/").split("/")
    root = "/".join(script_parts[:-3])
    sys.path.insert(0, root or ("/" if script_parts[0] == "" else "."))

from games.launcher.catalog import PLACEHOLDER, ROOT, read_catalog
from games.launcher.layout import Layout, contains, detail_pages, fit_label, glyph_size, inset

TITLE = "PyDevices Games"
SKY = "#0E1034"
PANEL = "#1b204a"
EDGE = "#444a7b"
INK = "#fff2d2"
MUTED = "#c5c9ed"
GOLD = "#ffcb78"


def _fill(box, color):
    screen.draw.filled_rect(box, color)


def _label(text, box, size, color=INK, centered=False):
    x, y, w, h = box
    glyph = glyph_size(size)
    text = fit_label(text, w, size)
    if centered:
        x += (w - len(text) * glyph) // 2
    screen.draw.text(text, (x, y + (h - glyph) // 2), fontsize=size, color=color)


def _button(text, box, size, active=False):
    _fill(box, GOLD if active else PANEL)
    if not active:
        screen.draw.rect(box, EDGE)
    _label(text, box, size, SKY if active else INK, centered=True)


def _thumbnail(path, box, prepared):
    if path not in prepared:
        try:
            art = load_art(path, path)
            prepared[path] = art.bitmap(min(box[2] / art.w, box[3] / art.h))
        except (ImportError, OSError, ValueError, RuntimeError) as error:
            print("Thumbnail", path, error)
            prepared[path] = _thumbnail(PLACEHOLDER, box, prepared) if path != PLACEHOLDER else None
    return prepared[path]


class Menu:
    def __init__(self, cards, width, height):
        self.cards = cards
        self.layout = Layout(width, height, len(cards))
        self.selected = 0
        self.first = 0
        self.page = 0
        self.choice = None
        self.painted = (-1, -1, -1)
        self.parts = [self.layout.card_parts(rect) for rect in self.layout.cards]
        self.pages = [detail_pages(card, self.layout) for card in cards]
        prepared = {}
        self.thumbs = [_thumbnail(card["thumbnail"], self.parts[0][0], prepared) for card in cards]

    def _card(self, slot, index):
        box = self.layout.cards[slot]
        art, label = self.parts[slot]
        if index >= len(self.cards):
            _fill(box, SKY)
            return
        _fill(box, PANEL)
        _fill(art, "#25265a")
        thumb = self.thumbs[index]
        if thumb is not None:
            x, y, w, h = art
            screen.canvas.blit(thumb, x + (w - thumb.w) // 2, y + (h - thumb.h) // 2)
        _label(self.cards[index]["title"], label, self.layout.chip)

    def draw(self):
        old_first, old_selected, old_page = self.painted
        if old_first == self.first and old_selected == self.selected and old_page == self.page:
            return
        layout = self.layout
        if old_first < 0:
            screen.fill(SKY)
            _label("Games", layout.title, layout.heading)
            _button("Exit", layout.exit, layout.chip)
            if not self.cards:
                _label("No games found", inset(layout.cards[0], 8), layout.chip)
            else:
                _fill(layout.detail, PANEL)
                screen.draw.rect(layout.detail, EDGE)
                _button("Play", layout.play, layout.chip, True)
        if self.cards:
            for slot, box in enumerate(layout.cards):
                index = self.first + slot
                if old_first != self.first:
                    self._card(slot, index)
                if index < len(self.cards) and (old_first != self.first or index in (old_selected, self.selected)):
                    screen.draw.rect(box, GOLD if index == self.selected else EDGE, 2)
            if layout.scroll and old_first != self.first:
                prev, span, more = layout.scroll
                end = min(len(self.cards), self.first + len(layout.cards))
                _button("<", prev, layout.chip, self.first > 0)
                _fill(span, SKY)
                _label("%d-%d / %d" % (self.first + 1, end, len(self.cards)), span, layout.chip, MUTED, True)
                _button(">", more, layout.chip, end < len(self.cards))
            if self.selected != old_selected or self.page != old_page:
                had_more = old_selected >= 0 and len(self.pages[old_selected]) > 1
                has_more = len(self.pages[self.selected]) > 1
                if has_more != had_more:
                    if has_more:
                        _button("More", layout.more, layout.chip)
                    else:
                        _fill(layout.more, PANEL)
                self._draw_detail()
        self.painted = (self.first, self.selected, self.page)

    def _draw_detail(self):
        layout = self.layout
        _fill(layout.body, PANEL)
        x, y, _, _ = layout.body
        for left, right, action_x in self.pages[self.selected][self.page]:
            screen.draw.text(left, (x, y), fontsize=layout.label, color=GOLD if action_x else INK)
            if right:
                screen.draw.text(right, (x + action_x, y), fontsize=layout.label, color=MUTED)
            y += layout.line_step

    def _select(self, index):
        index = max(0, min(index, len(self.cards) - 1))
        if index == self.selected:
            return
        self.selected = index
        self.page = 0
        cols = self.layout.columns
        if index < self.first:
            self.first = index // cols * cols
        elif index >= self.first + len(self.layout.cards):
            self.first = (index // cols + 1) * cols - len(self.layout.cards)

    def _scroll(self, direction):
        cols = self.layout.columns
        extra = max(0, len(self.cards) - len(self.layout.cards))
        last = (extra + cols - 1) // cols * cols
        first = max(0, min(self.first + direction * cols, last))
        if first != self.first:
            self.selected = min(len(self.cards) - 1, self.selected + first - self.first)
            self.first = first
            self.page = 0

    def _play(self):
        if self.cards:
            self.choice = self.cards[self.selected]
            print(self.choice["id"], self.choice["entry"])
            gamekit.exit()

    def on_key_down(self, key, mod=0, unicode=""):
        if key == keys.ESCAPE:
            gamekit.exit()
        elif key in (keys.RETURN, keys.SPACE, keys.KP_ENTER):
            self._play()
        elif key == keys.TAB and self.cards:
            self.page = (self.page + 1) % len(self.pages[self.selected])
        elif key in (keys.UP, keys.DOWN, keys.LEFT, keys.RIGHT):
            stride = self.layout.columns if key in (keys.UP, keys.DOWN) else 1
            self._select(self.selected + (stride if key in (keys.DOWN, keys.RIGHT) else -stride))

    def on_mouse_down(self, pos, button):
        layout = self.layout
        if button in (mouse.WHEEL_UP, mouse.WHEEL_DOWN):
            self._scroll(1 if button == mouse.WHEEL_DOWN else -1)
        elif button == mouse.LEFT:
            if contains(layout.exit, pos):
                gamekit.exit()
            if self.cards and contains(layout.play, pos):
                self._play()
            if self.cards and contains(layout.more, pos):
                self.page = (self.page + 1) % len(self.pages[self.selected])
            if layout.scroll:
                if contains(layout.scroll[0], pos):
                    self._scroll(-1)
                elif contains(layout.scroll[2], pos):
                    self._scroll(1)
            for slot, box in enumerate(layout.cards):
                if contains(box, pos) and self.first + slot < len(self.cards):
                    self._select(self.first + slot)
                    break


def _open_display():
    from displaydev.auto import AutoDisplay

    if sys.platform not in ("linux", "win32", "darwin"):
        import board_config

        return board_config.display_drv, False
    size = getattr(os, "getenv", lambda key: None)("GAMES_SIZE") or "800x480"
    try:
        width, height = map(int, size.lower().split("x"))
        if width <= 0 or height <= 0:
            raise ValueError
    except ValueError:
        raise ValueError("GAMES_SIZE must be WxH, for example 800x480") from None
    # WinDisplay does not emit joystick events. SDL supplies the same Joy events on both desktops.
    if sys.platform == "win32" and not os.getenv("OMNIPYTHON_DISPLAY"):
        try:
            from displaydev.sdldisplay import SDLDisplay
        except ImportError:
            pass
        else:
            from _sdl2 import SDL_SetHint

            # Use the monitor's pixel dimensions when SDL fits the window.
            SDL_SetHint("SDL_WINDOWS_DPI_AWARENESS", "permonitorv2")
            return SDLDisplay(width, height, title=TITLE), True
    return AutoDisplay(width, height, title=TITLE), True


def run(root=ROOT, *, cards=None, display=None, events=None, frames=None):
    """Run the graphical catalog on a display and return the card chosen by Play."""
    if cards is None:
        cards = read_catalog(root, on_error=print)
    owned = False
    if display is None:
        display, owned = _open_display()
    try:
        scene = Menu(cards, display.width, display.height)
        gamekit.run({
            "WIDTH": display.width, "HEIGHT": display.height, "TITLE": TITLE,
            "draw": scene.draw, "on_key_down": scene.on_key_down, "on_mouse_down": scene.on_mouse_down,
        }, display=display, events=events, frames=frames)
        return scene.choice
    finally:
        if owned:
            display.quit()


if __name__ == "__main__":
    run()
