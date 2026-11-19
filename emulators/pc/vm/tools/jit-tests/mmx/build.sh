#!/bin/bash
# Assembles mmxtest.asm into mmxtest.img (1.44 MB boot floppy) with nasm.
# Uses a host nasm if there is one, else the nasm of the Docker container
# 86box-wasm-build (installed there if missing; the source goes in through
# stdin: the container only mounts external-sources/86Box).
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
if command -v nasm >/dev/null 2>&1; then
    nasm -f bin -o "$D/mmxtest.img" "$D/mmxtest.asm"
else
    docker exec 86box-wasm-build sh -c 'command -v nasm >/dev/null || (apt-get update -qq && apt-get install -y -qq nasm) >/dev/null'
    docker exec -i 86box-wasm-build sh -c \
        'cat > /tmp/mmxtest.asm && nasm -f bin -o /tmp/mmxtest.img /tmp/mmxtest.asm >&2 && cat /tmp/mmxtest.img' \
        < "$D/mmxtest.asm" > "$D/mmxtest.img.tmp"
    mv "$D/mmxtest.img.tmp" "$D/mmxtest.img"
fi
ls -l "$D/mmxtest.img"
