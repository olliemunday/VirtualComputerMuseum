#!/bin/bash
# Unpaced throughput benchmark for the PPSSPP wasm port (headless Node build, build/node/ppsspp.js).
# Prints % of real time per workload, the median of RUNS runs (default 3).
#
#   [RUNS=3] [CPU=Interpreter] [BIN=other/ppsspp.js] [ARGS=--threads=4] bench.sh [workload ...]     workloads: xmb 3dstudio cpu_alu spharm nehe10 cube (default: all)
#
# Threads: BIN=build/node-mt/ppsspp.js (ARGS=--threads=N for other than 4 drawing threads).
# The Node frontend never paces (it runs retro_run() back to back), so these are raw throughput numbers.
# xmb needs an installed NAND outside the project: NAND=/path (default /private/tmp/claude-501/ppsspp-bench-nand),
# made with  node build/node/ppsspp.js --nand=$NAND --install-firmware=/path/to/661.PBP - 1
# Never put the firmware or anything unpacked from it into the project tree.
set -uo pipefail

V="$(cd "$(dirname "$0")" && pwd)"
T="$V/../../../external-sources/ppsspp/pspautotests"
B="${BIN:-$V/build/node/ppsspp.js}"
RUNS=${RUNS:-3}
CPU=${CPU:-IR JIT}   # CPU=Interpreter for the plain interpreter
NAND=${NAND:-/private/tmp/claude-501/ppsspp-bench-nand}
WORKLOADS=${*:-xmb 3dstudio cpu_alu spharm nehe10 cube}

median() { sort -n | awk '{a[NR]=$1} END {if (NR) print a[int((NR+1)/2)]; else print "n/a"}'; }

# run DIR FILE FRAMES WARMUP: % of real time of one run
run() {
    (cd "$1" && node "$B" --quiet --cpu="$CPU" ${ARGS:-} --warmup="$4" "$2" "$3" 2>&1) | sed -n 's/.* \([0-9.]*\)% of real time.*/\1/p' | tail -1
}

for w in $WORKLOADS; do
    case $w in
    xmb)
        # 0-10 s boot, 10-40 s menu idle, 40-55 s scripted navigation (Game > Video > Network, Cross, Circle, back).
        boot=() idle=() nav=()
        for r in $(seq "$RUNS"); do
            out=$(cd /private/tmp && node "$B" --quiet --cpu="$CPU" ${ARGS:-} --nand="$NAND" --shots=10,40,55 --shot-prefix=/private/tmp/claude-501/ppsspp-bench- \
                --press=41:left,43:right,45:right,47:cross,50:circle,52:left,53:left - 2>&1)
            s=($(echo "$out" | sed -n 's/.*this stretch \([0-9.]*\)%.*/\1/p'))
            boot+=("${s[0]:-0}") idle+=("${s[1]:-0}") nav+=("${s[2]:-0}")
        done
        rm -f /private/tmp/claude-501/ppsspp-bench-*.ppm
        printf '%-14s %8s %%   (%s)\n' "xmb boot 0-10" "$(printf '%s\n' "${boot[@]}" | median)" "${boot[*]}"
        printf '%-14s %8s %%   (%s)\n' "xmb idle 10-40" "$(printf '%s\n' "${idle[@]}" | median)" "${idle[*]}"
        printf '%-14s %8s %%   (%s)\n' "xmb nav 40-55" "$(printf '%s\n' "${nav[@]}" | median)" "${nav[*]}"
        continue
        ;;
    3dstudio) d=$T/demos f=3dstudio.prx n=600 wu=60 ;;
    cpu_alu) d=$T/tests/cpu/cpu_alu f=cpu_alu.prx n=600 wu=0 ;;   # exits after 1 frame: mostly IR compile + run
    spharm) d=$T/demos f=spharm.elf n=300 wu=60 ;;
    nehe10) d=$T/demos f=nehetutorial10.pbp n=600 wu=60 ;;
    cube) d=$T/demos f=cube.pbp n=600 wu=60 ;;
    *) echo "unknown workload $w" >&2; continue ;;
    esac
    res=()
    for r in $(seq "$RUNS"); do res+=("$(run "$d" "$f" $n $wu)"); done
    printf '%-14s %8s %%   (%s)\n' "$w" "$(printf '%s\n' "${res[@]}" | median)" "${res[*]}"
done
