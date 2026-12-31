# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
"""Record a completed run alongside the existing high score."""

import sky

_END_KEYS = (None, "planet", "moon", "edge", "fizzle", "dawn")


def record_end(saved, reason, score):
    """Tally the cause and return whether the run set a new best."""
    if not sky.PLANET <= reason <= sky.DAWN:
        return False
    ends = saved.setdefault("ends", {})
    key = _END_KEYS[reason]
    ends[key] = ends.get(key, 0) + 1
    if score > saved.get("best", 0):
        saved["best"] = score
        return True
    return False
