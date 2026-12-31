"""Read game cards without importing a game or its dependencies."""

import json
import os

META = "game.meta.json"


def folder(path):
    """Return the parent of a launcher path on Unix, Windows or a board."""
    path = path.replace("\\", "/")
    cut = path.rfind("/")
    return "." if cut < 0 else path[:cut] or "/"


LAUNCHER = folder(__file__)
ROOT = folder(LAUNCHER)
PLACEHOLDER = LAUNCHER + "/placeholder_thumbnail.svg"


def _is_kind(path, kind):
    try:
        return os.stat(path)[0] & 0xF000 == kind
    except OSError:
        return False


def _line(value):
    return isinstance(value, str) and value.strip() and "\n" not in value and "\r" not in value


def _field(data, name):
    value = data.get(name)
    if not _line(value):
        raise ValueError(name + " must be a nonempty string on one line")
    return value


def _relative(data, name, extensions):
    path = _field(data, name)
    if ("\\" in path or ":" in path or "\x00" in path
            or any(part in ("", ".", "..") for part in path.split("/"))
            or not path.lower().endswith(extensions)):
        raise ValueError(name + " must be a relative path to " + "/".join(extensions))
    return path


def read_card(directory):
    """Read one game's manifest and resolve its entry and thumbnail paths.

    The entry path can refer to a game still being developed. A missing
    thumbnail uses the launcher's artwork. Raise ValueError for invalid
    metadata or OSError if the manifest cannot be opened.
    """
    with open(directory + "/" + META) as manifest:
        data = json.load(manifest)
    if not isinstance(data, dict):
        raise ValueError("expected a JSON object")
    game_id = _field(data, "id")
    if any(char not in "abcdefghijklmnopqrstuvwxyz0123456789_-" for char in game_id):
        raise ValueError("id must use lowercase ASCII letters, digits, '_' or '-'")
    entry = _relative(data, "entry", (".py",))
    thumbnail = directory + "/" + _relative(data, "thumbnail", (".svg", ".png", ".jpg", ".jpeg", ".bmp"))
    rows = data.get("controls")
    if not isinstance(rows, list) or any(
        not isinstance(row, list) or len(row) != 2 or not all(_line(value) for value in row)
        for row in rows
    ):
        raise ValueError("controls must be a list of two-string rows")
    return {
        "id": game_id,
        "title": _field(data, "title"),
        "entry": directory + "/" + entry,
        "thumbnail": thumbnail if _is_kind(thumbnail, 0x8000) else PLACEHOLDER,
        "blurb": _field(data, "blurb"),
        "controls": rows,
    }


def read_catalog(root=ROOT, on_error=None):
    """Scan immediate game folders in name order, keeping the first of each id.

    Skip folders without a manifest. Report unreadable, invalid or duplicate
    manifests through the optional on_error(path, error) callback.
    """
    cards = []
    seen = set()
    for name in sorted(os.listdir(root)):
        if name.startswith("."):
            continue
        directory = root + "/" + name
        path = directory + "/" + META
        if not _is_kind(path, 0x8000):
            continue
        try:
            card = read_card(directory)
            game_id = card["id"]
            if game_id in seen:
                raise ValueError("duplicate game id " + game_id)
        except (OSError, ValueError) as error:
            if on_error is not None:
                on_error(path, error)
        else:
            seen.add(game_id)
            cards.append(card)
    return cards
