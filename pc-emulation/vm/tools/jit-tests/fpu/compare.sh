#!/bin/bash
# The whole FPU test in one command: builds the image, runs it on the
# native interpreter, the wasm interpreter, the wasm JIT, and the wasm JIT
# with the FPU uops disabled (whose "missing uops" list shows how many
# compiled blocks hold each FPU uop), for all twelve control words and for
# RC nearest only, and compares the screens.
#
#   compare.sh [jit build dir (wasm-jit-fpu)] [emulated seconds (60)]
#
# Exit status 0 when the JIT screens equal the wasm interpreter's.
set -uo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
JIT=${1:-wasm-jit-fpu}
SECS=${2:-60}
export OUT=${OUT:-$D/out}
FPU_UOPS=0x47,0x49,0x4a,0x4b,0x80,0x8b,0x81,0x82,0x83,0x84,0x86,0x87,0x89,0x8a,0x85,0xd3,0xd4,0x88,0xce,0x25,0x26,0x27,0xd0,0xd1,0xd2
status=0

for variant in full near; do
    if [ $variant = near ]; then flags=-DNEAREST_ONLY; else flags=; fi
    NASMFLAGS=$flags "$D/build.sh" >/dev/null || exit 1
    TAG=$variant "$D/run.sh" native-headless "$SECS" >/dev/null &
    TAG=$variant "$D/run.sh" wasm-node "$SECS" >/dev/null &
    TAG=$variant "$D/run.sh" "$JIT" "$SECS" >/dev/null &
    TAG=$variant-nofpu WASM_JIT_DISABLE_UOPS=$FPU_UOPS "$D/run.sh" "$JIT" "$SECS" >/dev/null &
    wait
    n=$OUT/screen-native-headless-$variant.txt
    w=$OUT/screen-wasm-node-$variant.txt
    j=$OUT/screen-$JIT-$variant.txt
    x=$OUT/screen-$JIT-$variant-nofpu.txt
    echo "=== $variant ($( [ $variant = near ] && echo 'PC 24/53/64, RC nearest' || echo 'PC 24/53/64 x RC nearest/down/up/chop'))"
    printf '%-32s %-32s %s\n' "native interpreter" "wasm interpreter" "wasm JIT"
    paste -d'\t' "$n" "$w" "$j" | sed -n '2,13p' | awk -F'\t' '{ printf "%-32s %-32s %s\n", $1, $2, $3 }'
    if cmp -s "$w" "$j" && cmp -s "$w" "$x"; then
        echo "JIT == wasm interpreter (and == JIT without FPU uops): yes"
    else
        echo "JIT == wasm interpreter: NO"
        status=1
    fi
    cmp -s "$n" "$w" && echo "wasm == native: yes" || echo "wasm == native: no (classes that differ: $(diff "$n" "$w" | grep '^>' | awk '{print $2}' | tr '\n' ' '))"
    grep -E "^wasm jit: blocks compiled" "$OUT/log-$JIT-$variant.txt"
    echo "compiled blocks holding each FPU uop (from the run with them disabled):"
    sed -n '/missing uops/,$p' "$OUT/log-$JIT-$variant-nofpu.txt" | grep -E "^wasm jit:   [0-9a-f]{2} " | sed 's/^wasm jit:  //'
    echo
done
"$D/build.sh" >/dev/null
exit $status
