#!/bin/bash
# Boots fputest.img in the P166 machine and prints the test's text screen.
#
#   run.sh <build dir> [emulated seconds (25)] [-- extra node flags]
#
#   <build dir>: a build under external-sources/86Box/build (wasm-node,
#   wasm-jit-fpu, native-headless, ...). Writes <out>/screen-<build>.txt and
#   <out>/log-<build>.txt (OUT=<dir>, default ./out), and prints the screen
#   and, for a wasm JIT build, its "wasm jit:" statistics.
#   Environment knobs of the wasm JIT (WASM_JIT_DISABLE=1, WASM_JIT_LOG=2,
#   ...) pass through. CFG=<file> uses another 86box.cfg (default vm/86box.cfg:
#   cpu_use_dynarec = 1).
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
P="$(cd "$D/../../../../../.." && pwd)"
BUILD=$1
SECS=${2:-25}
shift $(( $# >= 2 ? 2 : 1 ))
[ "${1:-}" = "--" ] && shift
ROMS=$P/external-sources/86boxroms
B=$P/external-sources/86Box/build/$BUILD/src
OUT=${OUT:-$D/out}
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"
[ -f "$D/fputest.img" ] || "$D/build.sh"

V=$(mktemp -d -t fputestvm)
trap 'rm -rf "$V"' EXIT
cp "${CFG:-$D/vm/86box.cfg}" "$V/86box.cfg"
cp -R "$D/vm/nvr" "$V/nvr"
cp "$D/fputest.img" "$V/"

SCREEN=$OUT/screen-$BUILD${TAG:+-$TAG}.txt
LOG=$OUT/log-$BUILD${TAG:+-$TAG}.txt
rm -f "$SCREEN"
if [ -f "$B/86Box.js" ]; then
    (cd "$B" && node "$@" 86Box.js -P "$V" -R "$ROMS" -N --bench "$SECS" --bench-text "$SCREEN") > "$LOG" 2>&1
else
    "$B/86Box" -P "$V" -R "$ROMS" -N --bench "$SECS" --bench-text "$SCREEN" > "$LOG" 2>&1
fi
cat "$SCREEN"
grep -E "^wasm jit|bench TOTAL" "$LOG" || true
