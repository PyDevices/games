# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT

"""Run a frame from an installed gamekit wheel with the desktop stand-ins."""

import enum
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
assert Path(gamekit.__file__).is_relative_to(installdir)
assert Path(enum.__file__).parent == Path(sysconfig.get_path("stdlib"))
files = distribution("omnipython-gamelibs").files
assert {str(path).split("/")[0] for path in files if ".dist-info/" not in str(path)} == {"gamekit"}
for path in ("__init__.pyi", "_pygame_standin.py", "py.typed"):
    assert (installdir / "gamekit" / path).is_file()

with TemporaryDirectory(dir=installdir) as folder:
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
