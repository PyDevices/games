# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
"""Expose gamekit's pygame stand-in under the import name used by games."""

from gamekit._pygame_standin import *  # noqa: F403
from gamekit._pygame_standin import __version__ as _standin_version
from gamekit._pygame_standin import _register_submodules

__version__ = _standin_version
_register_submodules()
