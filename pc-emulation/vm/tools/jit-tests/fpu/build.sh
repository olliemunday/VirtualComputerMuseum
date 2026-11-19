#!/bin/bash
# Assembles fputest.asm into fputest.img (1.44 MB boot floppy) with nasm.
# Uses a host nasm if there is one, else the nasm of the Docker container
# 86box-wasm-build (the source goes in through stdin: the container only
# mounts external-sources/86Box). NASMFLAGS=-DNEAREST_ONLY: RC nearest only
# (the wasm builds cannot round C arithmetic other ways: see README).
set -euo pipefail
NASMFLAGS=${NASMFLAGS:-}
D="$(cd "$(dirname "$0")" && pwd)"
if command -v nasm >/dev/null 2>&1; then
    nasm $NASMFLAGS -f bin -o "$D/fputest.img" "$D/fputest.asm"
else
    docker exec -i 86box-wasm-build sh -c \
        "cat > /tmp/fputest.asm && nasm ${NASMFLAGS:-} -f bin -o /tmp/fputest.img /tmp/fputest.asm >&2 && cat /tmp/fputest.img" \
        < "$D/fputest.asm" > "$D/fputest.img.tmp"
    mv "$D/fputest.img.tmp" "$D/fputest.img"
fi
ls -l "$D/fputest.img"
