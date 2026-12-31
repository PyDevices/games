from games.launcher.catalog import ROOT, read_catalog
from games.launcher.layout import Layout, detail_pages, fit_label, glyph_size

from test_catalog import FIXTURES


def _inside(box, bounds):
    x, y, w, h = box
    bx, by, bw, bh = bounds
    return w > 0 and h > 0 and x >= bx and y >= by and x + w <= bx + bw and y + h <= by + bh


def _overlap(a, b):
    x, y, w, h = a
    bx, by, bw, bh = b
    return x < bx + bw and bx < x + w and y < by + bh and by < y + h


def _fits(text, box, size):
    glyph = glyph_size(size)
    assert len(text) * glyph <= box[2] and glyph <= box[3], (text, box, size)


def _check_layout(width, height, cards):
    layout = Layout(width, height, len(cards))
    boxes = [layout.title, layout.exit, layout.detail] + layout.cards + list(layout.scroll)
    for i, box in enumerate(boxes):
        assert _inside(box, (0, 0, width, height)), (width, height, box)
        for other in boxes[:i]:
            assert not _overlap(box, other), (width, height, box, other)

    assert len(layout.cards) <= max(1, len(cards))
    assert bool(layout.scroll) == (len(layout.cards) < len(cards))
    if width == 1280:
        assert len(layout.cards) == max(1, len(cards))
    if len(cards) > 1:
        assert (layout.columns == 1) == (width < 620)
    _fits("Games", layout.title, layout.heading)
    _fits("Exit", layout.exit, layout.chip)
    _fits("Play", layout.play, layout.chip)
    _fits("More", layout.more, layout.chip)
    if layout.scroll:
        _fits("1-8 / 8", layout.scroll[1], layout.chip)
    for inside in (layout.body, layout.more, layout.play):
        assert _inside(inside, layout.detail)
    assert not _overlap(layout.body, layout.play)
    assert not _overlap(layout.body, layout.more)
    assert not _overlap(layout.play, layout.more)

    for box in layout.cards:
        art, label = layout.card_parts(box)
        assert _inside(art, box) and _inside(label, box) and not _overlap(art, label)
        for card in cards:
            _fits(fit_label(card["title"], label[2], layout.chip), label, layout.chip)

    for card in cards:
        pages = detail_pages(card, layout)
        if card["id"] == "slingshot_moon" or width == 320:
            assert len(pages) == 1
        for page in pages:
            assert len(page) * layout.line_step <= layout.body[3]
            for left, right, action_x in page:
                width_left = action_x or layout.body[2]
                _fits(left, (0, 0, width_left, layout.line_step), layout.label)
                if right:
                    _fits(right, (0, 0, layout.body[2] - action_x, layout.line_step), layout.label)


def test_layout():
    real = read_catalog(ROOT)
    eight = real + read_catalog(FIXTURES + "/library")
    for width, height in ((320, 240), (480, 800), (720, 720), (800, 480), (1280, 720)):
        for cards in ([], real, eight):
            _check_layout(width, height, cards)


def test_long_controls():
    layout = Layout(320, 240, 1)
    card = {
        "blurb": "A" * 120,
        "controls": [["Start the game over", "Return to the first checkpoint"]] * 6,
    }
    pages = detail_pages(card, layout)
    assert len(pages) > 1
    rows = [row for page in pages for row in page]
    assert "".join(row[0] for row in rows[:4]) == card["blurb"]
    assert " ".join(row[1] for row in rows if row[1]).count("Return to the first checkpoint") == 6
