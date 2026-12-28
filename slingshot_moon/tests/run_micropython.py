# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
"""Run the sky tests without pytest. Run from the game's folder."""

import sys

sys.path.insert(0, ".")
from test_sky import CHECKS

import sky

print("Testing", sky.__file__)
for check in CHECKS:
    check()
    print("PASS", check.__name__)
