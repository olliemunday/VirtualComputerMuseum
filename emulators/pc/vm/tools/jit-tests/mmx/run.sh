#!/bin/bash
# Boots mmxtest.img in each given 86Box build and compares the text screens.
#
#   run.sh [seconds] [build dir ...]     (default: 20 s, wasm-node wasm-jit-mmx)
#
# A build dir is under external-sources/86Box/build (wasm builds run in node,
# others natively, e.g. native-headless). Each run gets its own copy of vm/
# (P55C config) in a temp dir. Prints each build's screen, the "wasm jit:"
# statistics, and whether all screens are identical. Exit 1 if they differ.
# CPU=k6_2 (or any cpu_family) and MACHINE=... override the config.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
P="$(cd "$D/../../../../../.." && pwd)"
SECS=${1:-20}
shift || true
BUILDS=("$@")
[ ${#BUILDS[@]} -eq 0 ] && BUILDS=(wasm-node wasm-jit-mmx)
ROMS=$P/external-sources/86boxroms
OUT=${MMX_OUT:-$(mktemp -d -t mmxtest)}
[ -f "$D/mmxtest.img" ] || "$D/build.sh"

ref=""
status=0
for b in "${BUILDS[@]}"; do
    V=$(mktemp -d -t mmxvm)
    cp "$D/vm/86box.cfg" "$V/"
    cp "$D/mmxtest.img" "$V/"
    cp -R "$D/vm/nvr" "$V/nvr"
    [ -n "${CPU:-}" ] && sed -i '' "s/^cpu_family = .*/cpu_family = $CPU/" "$V/86box.cfg"
    [ -n "${MACHINE:-}" ] && sed -i '' "s/^machine = .*/machine = $MACHINE/" "$V/86box.cfg"
    B=$P/external-sources/86Box/build/$b/src
    if [ -f "$B/86Box.js" ]; then
        (cd "$B" && node 86Box.js -P "$V" -R "$ROMS" -N --bench "$SECS" --bench-text "$OUT/$b.txt") > "$OUT/$b.log" 2>&1 || true
    else
        "$B/86Box" -P "$V" -R "$ROMS" -N --bench "$SECS" --bench-text "$OUT/$b.txt" > "$OUT/$b.log" 2>&1 || true
    fi
    rm -rf "$V"
    echo "=== $b ($OUT/$b.txt, log $OUT/$b.log)"
    cat "$OUT/$b.txt" 2>/dev/null || echo "(no screen)"
    grep "wasm jit:" "$OUT/$b.log" | head -20 || true
    if [ -z "$ref" ]; then
        ref=$b
    elif cmp -s "$OUT/$ref.txt" "$OUT/$b.txt"; then
        echo "--- $b: screen identical to $ref"
    else
        echo "--- $b: SCREEN DIFFERS from $ref:"
        diff "$OUT/$ref.txt" "$OUT/$b.txt" || true
        status=1
    fi
done
grep -q "MMX DONE" "$OUT/$ref.txt" 2>/dev/null || { echo "test did not finish (no MMX DONE)"; status=1; }
exit $status
