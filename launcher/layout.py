"""Pixel geometry shared by the menu and its layout checks."""


def inset(rect, pixels):
    x, y, w, h = rect
    return x + pixels, y + pixels, w - 2 * pixels, h - 2 * pixels


def contains(rect, pos):
    x, y, w, h = rect
    return x <= pos[0] < x + w and y <= pos[1] < y + h


class Layout:
    def __init__(self, width, height, count):
        if width < 200 or height < 200:
            raise ValueError("Games needs a display at least 200x200")
        small = height < 380 or width < 400
        margin = 8 if small else 20
        gap = 6 if small else 12
        top = 36 if small else 78
        span = width - 2 * margin
        bottom = height - margin
        side = width >= 760 and not small
        detail_w = min(360, max(272, width // 3)) if side else span
        detail_h = 99 if small else min(264, max(188, height // 3))
        shelf_w = span - detail_w - gap if side else span
        shelf_bottom = bottom if side else bottom - detail_h - gap
        nav_h = 18 if small else 28

        exit_w = 56 if small else 80
        self.title = (margin, margin, span - exit_w - gap, 22 if small else 40)
        self.exit = (width - margin - exit_w, margin, exit_w, 22 if small else 36)
        self.columns = (3 if width >= 1060 or not side else 2) if width >= 620 and not small else 1
        if count <= 1:
            self.columns = 1
        card_w = (shelf_w - gap * (self.columns - 1)) // self.columns
        self.cover = self.columns > 1 or (count == 1 and not small)
        cover_limit = shelf_bottom - top if count == 1 else 244
        card_h = min(cover_limit, card_w * 9 // 16 + 34) if self.cover else (30 if small else 74)
        if count == 1 and small:
            card_h = 82
        needed_rows = (count + self.columns - 1) // self.columns
        shelf_h = shelf_bottom - top
        needed_h = needed_rows * (card_h + gap) - gap
        scroll_gap = nav_h + gap if count > 1 and needed_h > shelf_h else 0
        card_h = min(card_h, shelf_h - scroll_gap)
        rows = max(1, (shelf_h - scroll_gap + gap) // (card_h + gap))
        slots = min(max(1, count), rows * self.columns)
        self.cards = [
            (margin + i % self.columns * (card_w + gap),
             top + i // self.columns * (card_h + gap), card_w, card_h)
            for i in range(slots)
        ]
        last = self.cards[-1][1] + card_h
        self.scroll = ()
        if count > slots:
            y = last + gap
            self.scroll = ((margin, y, 40, nav_h), (margin + 46, y, shelf_w - 92, nav_h),
                           (margin + shelf_w - 40, y, 40, nav_h))
            last = y + nav_h

        x = width - margin - detail_w if side else margin
        y = top if side else last + gap
        self.detail = (x, y, detail_w, detail_h)
        pad = 8 if small else 16
        play_h = 23 if small else 36
        self.play = (x + pad, y + detail_h - pad - play_h, 80 if small else 120, play_h)
        self.more = (x + detail_w - pad - 80, self.play[1], 80, play_h)
        body_top = y + pad
        self.body = (x + pad, body_top, detail_w - pad * 2, self.play[1] - body_top - 5)
        self.chip = 10 if small else 20
        self.heading = 20 if small else 40
        self.label = 10 if small or detail_h < 205 else 20
        self.line_step = 11 if small else (16 if self.label == 10 else 20)

    def card_parts(self, rect):
        x, y, w, h = inset(rect, 4)
        if self.cover:
            return (x, y, w, h - 26), (x + 6, y + h - 26, w - 12, 26)
        thumb_w = (h * 240) // 136
        return (x, y, thumb_w, h), (x + thumb_w + 8, y, w - thumb_w - 12, h)


def glyph_size(size):
    """Return the width and height used by gamekit's built-in font."""
    return 8 * max(1, round(size / 10))


def fit_label(text, width, size):
    limit = width // glyph_size(size)
    if len(text) <= limit:
        return text
    return text[:max(0, limit - 3)] + "." * min(limit, 3)


def _wrap(text, width):
    """Wrap a label by character count, splitting words wider than the column."""
    lines = []
    line = ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > width:
            lines.append(line)
            line = ""
        while len(word) > width:
            lines.append(word[:width])
            word = word[width:]
        line = line + " " + word if line else word
    return lines + [line]


def detail_pages(card, layout):
    _, _, width, height = layout.body
    glyph = glyph_size(layout.label)
    control_w = (width * 2 // 5) // glyph
    action_x = (control_w + 1) * glyph
    rows = [(line, "", 0) for line in _wrap(card["blurb"], width // glyph)]
    for control, action in card["controls"]:
        left = _wrap(control, control_w)
        right = _wrap(action, (width - action_x) // glyph)
        for i in range(max(len(left), len(right))):
            rows.append((left[i] if i < len(left) else "", right[i] if i < len(right) else "", action_x))
    per_page = height // layout.line_step
    return [rows[i:i + per_page] for i in range(0, len(rows), per_page)]


