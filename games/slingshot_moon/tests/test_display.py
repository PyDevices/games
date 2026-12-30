# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
"""Check the field layout with dimensions supplied by gamekit."""

import runpy
import sys
from pathlib import Path
from types import SimpleNamespace


def test_field_uses_display_size(monkeypatch):
    script = Path(__file__).resolve().parents[1] / "slingshot_moon.py"
    monkeypatch.syspath_prepend(str(script.parent))
    # Load the layout without the optional graphics and audio dependencies.
    monkeypatch.setitem(sys.modules, "boarddev", SimpleNamespace(env_get=lambda name, default=None: default))
    monkeypatch.setitem(sys.modules, "gamekit", SimpleNamespace(
        exit=None, keyboard=None, keys=None, music=None, screen=None, sounds=None,
        storage=SimpleNamespace(path="score.json"),
    ))
    monkeypatch.setitem(sys.modules, "gamekit.colors", SimpleNamespace(to565=lambda *rgb: 0))
    monkeypatch.setitem(sys.modules, "inputevents", SimpleNamespace())
    monkeypatch.setitem(sys.modules, "pictures", SimpleNamespace(
        DAWN_COLOR=None, SKY=None, STAR_COLOR=None, CardLabel=None, CounterLabel=None,
        Label=None, Pictures=None, draw_ring=None, draw_small_stars=None, heading=None,
    ))

    game = runpy.run_path(str(script), init_globals={"Actor": None, "WIDTH": 480, "HEIGHT": 800})
    assert (game["WIDTH"], game["HEIGHT"]) == (480, 800)
    assert game["FIELD"] == 480 * game["sky"].HEIGHT // 800
    assert game["title_pos"] == (240, 232)
