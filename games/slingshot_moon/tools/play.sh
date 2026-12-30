#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
# Play Slingshot Moon in a desktop window: OMNIPYTHON=<checkout> games/slingshot_moon/tools/play.sh [WIDTHxHEIGHT]
set -euo pipefail
: "${OMNIPYTHON:?set OMNIPYTHON to a checkout of OmniPython}"
stack=$(cd "$OMNIPYTHON" && pwd)
cd "$(dirname "$0")/.."
engine_lib=$(cd ../../lib && pwd)
size=${1:-800x480}
if [[ ! $size =~ ^([1-9][0-9]*)[xX]([1-9][0-9]*)$ ]]; then
    echo "Expected a positive WIDTHxHEIGHT, got $size" >&2
    exit 2
fi
export OMNIPYTHON_WIDTH=${BASH_REMATCH[1]} OMNIPYTHON_HEIGHT=${BASH_REMATCH[2]}
export OMNIPYTHON_SCALE=${OMNIPYTHON_SCALE:-1}
export MICROPYPATH=".:$stack/board_configs/desktop:$engine_lib:$stack/lib:.frozen"
exec micropython -X heapsize=32M slingshot_moon.py
