#!/bin/bash
# Boots sndtest.img in each given 86Box build with HOST_AUDIO_WAV set, and checks every capture
# with analyze.py (tones, levels, segment timing, discontinuities, duration = emulated time).
#
#   run.sh [seconds] [build dir ...]     (default: 20 s, native-headless wasm-node)
#
# A build dir is under external-sources/86Box/build (wasm builds run in node, others natively).
# SND_OUT=dir keeps the WAVs, screens and logs there. Exit 1 if any check fails.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
P="$(cd "$D/../../../../.." && pwd)"
SECS=${1:-20}
shift || true
BUILDS=("$@")
[ ${#BUILDS[@]} -eq 0 ] && BUILDS=(native-headless wasm-node)
ROMS=$P/external-sources/86boxroms
OUT=${SND_OUT:-$(mktemp -d -t sndtest)}
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"
[ -f "$D/sndtest.img" ] || "$D/build.sh"

status=0
for b in "${BUILDS[@]}"; do
    V=$(mktemp -d -t sndvm)
    cp "$D/vm/86box.cfg" "$D/sndtest.img" "$V/"
    cp -R "$D/vm/nvr" "$V/nvr"
    B=$P/external-sources/86Box/build/$b/src
    rm -f "$OUT/$b.wav"
    if [ -f "$B/86Box.js" ]; then
        (cd "$B" && HOST_AUDIO_WAV="$OUT/$b.wav" node 86Box.js -P "$V" -R "$ROMS" -N --bench "$SECS" --bench-text "$OUT/$b.txt") > "$OUT/$b.log" 2>&1 || true
    else
        HOST_AUDIO_WAV="$OUT/$b.wav" "$B/86Box" -P "$V" -R "$ROMS" -N --bench "$SECS" --bench-text "$OUT/$b.txt" > "$OUT/$b.log" 2>&1 || true
    fi
    rm -rf "$V"
    echo "=== $b ($OUT/$b.wav, log $OUT/$b.log)"
    grep -E "^bench TOTAL|^sound:" "$OUT/$b.log" || true
    grep -q "SND DONE" "$OUT/$b.txt" 2>/dev/null || { echo "test did not finish (no SND DONE on the screen)"; status=1; }
    python3 "$D/analyze.py" "$OUT/$b.wav" --seconds "$SECS" || status=1
done
if [ ${#BUILDS[@]} -gt 1 ]; then
    first=${BUILDS[0]}
    for b in "${BUILDS[@]:1}"; do
        if cmp -s "$OUT/$first.wav" "$OUT/$b.wav"; then echo "--- $b.wav identical to $first.wav"; else echo "--- $b.wav differs from $first.wav"; fi
    done
fi
exit $status
