#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
# Play Slingshot Moon in a desktop window: OMNIPYTHON=<checkout> tools/play.sh [WIDTHxHEIGHT]
set -euo pipefail
: "${OMNIPYTHON:?set OMNIPYTHON to a checkout of OmniPython}"
cd "$(dirname "$0")/.."
stack=$OMNIPYTHON
export MICROPYPATH=".:.frozen:$stack/packages/gamekit:$stack/lib"
export SLINGSHOT_SIZE=${1:-800x480}
exec micropython -X heapsize=32M slingshot_moon.py
