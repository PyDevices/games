#!/usr/bin/env bash
# From the games directory on WSL, capture one scripted desktop menu run.
set -euo pipefail

port=${1:?usage: capture_menu.sh windows|linux WIDTHxHEIGHT COUNT}
size=${2:?expected WIDTHxHEIGHT}
count=${3:?expected COUNT}
stack=$HOME/gh/pydevices/omnipython
capture=$HOME/gh/pydevices/tools/window_shot.ps1
title="Games proof $port $size $count"
shot="launcher/tools/shots/$port-$size-$count.png"
log="launcher/tools/shots/$port-$size-$count.log"

case "$port" in
    windows) interpreter=("$HOME/bin/micropython.exe") ;;
    linux) interpreter=("$HOME/bin/micropython" -X heapsize=8M) ;;
    *) exit 2 ;;
esac

mkdir -p launcher/tools/shots
rm -f -- "$shot"
export GAMES_SIZE=$size
export MICROPYPATH=".:.frozen:$stack/packages/gamekit:$stack/lib"
export WSLENV="MICROPYPATH/l:GAMES_SIZE${WSLENV:+:$WSLENV}"
timeout 32s "${interpreter[@]}" launcher/tools/drive_menu.py "$count" "$shot" "$title" >"$log" 2>&1 &
driver=$!
for attempt in {1..80}; do
    if rg -q '^READY' "$log"; then
        break
    fi
    if ! kill -0 "$driver" 2>/dev/null; then
        cat "$log"
        wait "$driver"
        exit 1
    fi
    sleep 0.15
done

if ! rg -q '^READY' "$log"; then
    cat "$log"
    wait "$driver"
    exit 1
fi
if ! timeout 12s powershell.exe -NoProfile -ExecutionPolicy Bypass \
    -File "$(wslpath -w "$capture")" "^$title( \\(Ubuntu\\))?$" "$(wslpath -w "$PWD/$shot")"; then
    cat "$log"
    wait "$driver"
    exit 1
fi
wait "$driver" || { cat "$log"; exit 1; }
cat "$log"
timeout 10s "$HOME/gh/pydevices/.toolbox/bin/python" launcher/tools/crop_shot.py "$shot" "$size"
rm -- "$log"
