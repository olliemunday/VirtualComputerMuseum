#!/bin/bash
# Assembles sndtest.asm into sndtest.img (1.44 MB boot floppy) with nasm.
# Uses a host nasm if there is one, else the nasm of the Docker container
# 86box-wasm-build (installed there if missing; the source goes in through stdin).
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
if command -v nasm >/dev/null 2>&1; then
    nasm -f bin -o "$D/sndtest.img" "$D/sndtest.asm"
else
    docker exec 86box-wasm-build sh -c 'command -v nasm >/dev/null || (apt-get update -qq && apt-get install -y -qq nasm) >/dev/null'
    docker exec -i 86box-wasm-build sh -c \
        'cat > /tmp/sndtest.asm && nasm -f bin -o /tmp/sndtest.img /tmp/sndtest.asm >&2 && cat /tmp/sndtest.img' \
        < "$D/sndtest.asm" > "$D/sndtest.img.tmp"
    mv "$D/sndtest.img.tmp" "$D/sndtest.img"
fi
ls -l "$D/sndtest.img"
