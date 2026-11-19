#!/bin/bash
# Correctness checks for the PPSSPP wasm port (headless Node build): pspautotests runs diffed against
# their .expected files. Prints the number of differing lines per test (diff lines starting with < or >,
# halved). Known: cpu_alu, semaphores, testgp 0; fpu 3 (no FPU rounding modes on wasm); gpu/simple 8.
#   check.sh [--cpu=Interpreter]
V="$(cd "$(dirname "$0")" && pwd)"
T="$V/../../../external-sources/ppsspp/pspautotests/tests"
B="${BIN:-$V/build/node/ppsspp.js}"
for t in cpu/cpu_alu/cpu_alu threads/semaphores/semaphores misc/testgp cpu/fpu/fpu gpu/simple/simple; do
    d=$T/$(dirname $t) f=$(basename $t)
    n=$( (cd "$d" && timeout 120 node "$B" --quiet "$@" "$f.prx" 2>/dev/null) | diff - "$d/$f.expected" | grep -c '^[<>]')
    printf '%-40s %s differing lines (diff -/+ %s)\n' "$t" "$(( (n + 1) / 2 ))" "$n"
done
