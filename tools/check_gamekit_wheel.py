# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT

"""Run a frame from an installed gamekit wheel with the desktop stand-ins."""

import enum
from importlib import import_module
from importlib.metadata import distribution
from pathlib import Path
import sys
import sysconfig
from tempfile import TemporaryDirectory

import gamekit


class Display:
    width = 16
    height = 16

    def blit_rect(self, pixels, x, y, width, height):
        self.frame = bytes(pixels)

    def show(self):
        pass


installdir = Path(sys.argv[1]).resolve()
root = Path(__file__).resolve().parents[1]
source = root / "lib" / "gamekit"
payload = {"gamekit.py": root / "packaging" / "gamelibs" / "gamekit.py"}
payload.update({f"_omnipython_gamelibs/{path.name}": path for path in source.glob("*.py")})
payload.update({f"gamekit-stubs/{path.name}": path for path in source.glob("*.pyi")})
payload["gamekit-stubs/py.typed"] = source / "py.typed"
files = {
    path.as_posix() for path in distribution("omnipython-gamelibs").files
    if not path.parts[0].endswith(".dist-info") and "__pycache__" not in path.parts
}
assert files == payload.keys(), (sorted(payload.keys() - files), sorted(files - payload.keys()))
for name, origin in payload.items():
    assert (installdir / name).read_bytes() == origin.read_bytes(), name

engine = installdir / "_omnipython_gamelibs"
assert Path(gamekit.__file__) == engine / "__init__.py"
assert gamekit.__spec__.name == gamekit.__package__ == "gamekit"
assert gamekit.__spec__.submodule_search_locations == [str(engine)]
for path in source.glob("*.py"):
    if path.stem != "__init__":
        module = import_module(f"gamekit.{path.stem}")
        assert Path(module.__file__) == engine / path.name
        assert module.__spec__.name == f"gamekit.{path.stem}"
assert Path(enum.__file__).parent == Path(sysconfig.get_path("stdlib"))

with TemporaryDirectory() as folder:
    script = Path(folder) / "game.py"
    script.write_text(
        'import pgzrun, pgzero, pygame\n'
        'from enum import Enum\n'
        'from pygame.draw import rect\n'
        'assert pygame.__version__ == "2.0.0-gamekit"\n'
        'def draw():\n'
        '    rect(screen, "red", (0, 0, 16, 16))\n'
    )
    display = Display()
    gamekit.run(str(script), display=display, audio_out=None, frames=1, size="display")
    assert display.frame == b"\x00\xf8" * 256
print(f"Gamekit wheel: {gamekit.__file__}; pygame stand-in drew a red frame; enum: {enum.__file__}")
