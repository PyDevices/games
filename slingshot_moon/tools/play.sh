#!/usr/bin/env bash
# Play Slingshot Moon in a desktop window: tools/play.sh [WIDTHxHEIGHT]
set -euo pipefail
cd "$(dirname "$0")/.."
stack=$HOME/gh/pydevices/omnipython
export MICROPYPATH=".:.frozen:$stack/packages/gamekit:$stack/lib"
export SLINGSHOT_SIZE=${1:-800x480}
exec "$HOME/bin/micropython" -X heapsize=32M slingshot_moon.py
