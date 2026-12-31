"""Run on both CPython and MicroPython."""

from games.launcher.catalog import PLACEHOLDER, ROOT, folder, read_card, read_catalog

FIXTURES = folder(__file__) + "/fixtures"


def test_valid():
    game = FIXTURES + "/library/01_crater_dash"
    card = read_card(game)
    assert card == {
        "id": "crater_dash",
        "title": "Crater Dash",
        "entry": game + "/game.py",
        "thumbnail": game + "/thumb.svg",
        "blurb": "Race the shadow across a crater.",
        "controls": [["Arrows", "Steer"], ["Space", "Boost"], ["Esc / Back", "Leave the game"]],
    }


def _reject(name):
    try:
        read_card(FIXTURES + "/invalid/" + name)
    except ValueError as error:
        return str(error)
    raise AssertionError("accepted " + name)


def test_missing_field():
    assert "controls" in _reject("missing_field")


def test_bad_json():
    _reject("bad_json")


def test_missing_thumbnail_fallback():
    # The production thumbnail can land independently of the launcher.
    game = FIXTURES + "/fallback/preview"
    assert read_card(game)["thumbnail"] == PLACEHOLDER
    with open(PLACEHOLDER) as art:
        assert art.read(4) == "<svg"


def test_eight_entries():
    real = read_catalog(ROOT)
    fake = read_catalog(FIXTURES + "/library")
    assert len(real) == 1 and real[0]["id"] == "slingshot_moon"
    assert [card["id"] for card in fake] == [
        "crater_dash", "solar_sail", "orbit_post", "ring_runner", "deep_signal", "moon_pool", "dawn_patrol",
    ]
    assert len(real + fake) == 8


def test_invalid_catalog():
    errors = []
    assert read_catalog(FIXTURES + "/invalid", on_error=lambda path, error: errors.append(path)) == []
    assert [path.split("/")[-2] for path in errors] == ["bad_json", "missing_field"]
