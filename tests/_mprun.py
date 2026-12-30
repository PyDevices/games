# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT

"""Find OmniPython's source modules and run tests on Unix MicroPython."""

import os
import shutil
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
source = os.environ.get("OMNIPYTHON_SOURCE")
SOURCE = Path(source).resolve() if source else None

if SOURCE is not None:
    if not (SOURCE / "lib" / "audiodev" / "pump.py").is_file():
        raise RuntimeError(f"OMNIPYTHON_SOURCE does not contain lib/audiodev/pump.py: {SOURCE}")
    sys.path[:0] = [str(SOURCE / part) for part in ("lib", "utils")]
    print(f"OmniPython source dependencies: {SOURCE}", file=sys.stderr)

_announced = set()


def need_micropython(case):
    interpreter = os.environ.get("OMNIPYTHON_MICROPYTHON") or shutil.which("micropython")
    if interpreter is None:
        message = "Set OMNIPYTHON_MICROPYTHON to run the Unix MicroPython tests"
        if os.environ.get("OMNIPYTHON_REQUIRE_MICROPYTHON") == "1":
            case.fail(message)
        case.skipTest(message)
    if interpreter not in _announced:
        _announced.add(interpreter)
        print(f"Gamekit interpreter: {interpreter}", file=sys.stderr)
    return interpreter


def micropypath():
    """Use the moved packages before their dependencies."""
    parts = [str(ROOT / part) for part in ("lib", "packages/gamelibs-compat")]
    if SOURCE is not None:
        parts.append(str(SOURCE / "lib"))
    graphics = os.environ.get("OMNIPYTHON_GAMEKIT_PYGRAPHICS")
    if graphics:
        parts.append(graphics)
    return os.pathsep.join(parts)
