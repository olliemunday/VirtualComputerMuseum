#!/bin/bash
# Copies the p166-bench golden VM to a temporary directory and runs there the embedded-frontend bench mode.
#
#   bench-86box.sh <build dir> [seconds] [-- extra node flags]
#
#   <build dir> is a build under external-sources/86Box/build, e.g. wasm-node or native-headless.
#   A wasm build runs in node (extra flags such as --cpu-prof go to node).
#   BENCH_SHOTS=<dir> saves the screen there as PPM every BENCH_SHOT_EVERY (5) emulated seconds.
#   BENCH_SOUND=1 unmutes sound in the copy of the config (the golden one has sound_muted = 1);
#   HOST_AUDIO_WAV=<file> then captures what the mixer outputs (src/wasm/host_native.c).
#   Prints the per-second lines and a summary: overall speed and the busy phase (23 s to the end).
set -euo pipefail

P="$(cd "$(dirname "$0")/../../../.." && pwd)"
BUILD=$1
SECS=${2:-60}
shift $(( $# >= 2 ? 2 : 1 ))
[ "${1:-}" = "--" ] && shift
V=$P/emulators/pc/vm/p166-bench
ROMS=$P/external-sources/86boxroms
B=$P/external-sources/86Box/build/$BUILD/src
OUT=${BENCH_OUT:-$(mktemp -t bench86)}
SHOTS=()
if [ -n "${BENCH_SHOTS:-}" ]; then
    mkdir -p "$BENCH_SHOTS"
    SHOTS=(--bench-shots "$(cd "$BENCH_SHOTS" && pwd)" --bench-shot-every "${BENCH_SHOT_EVERY:-5}")
fi

# Each run gets its own copy of the golden VM, so several benches can run at once.
G=$V/golden
V=$(mktemp -d -t bench86vm)
trap 'rm -rf "$V"' EXIT
mkdir "$V/disks"
cp "$G/win95.vhd" "$V/disks/"
cp "$G/86box.cfg" "$V/"
if [ -n "${BENCH_SOUND:-}" ]; then
    sed -i '' 's/^sound_muted = 1/sound_muted = 0/' "$V/86box.cfg"
fi
cp -R "$G/nvr" "$V/nvr"

if [ -f "$B/86Box.js" ]; then
    (cd "$B" && node "$@" 86Box.js -P "$V" -R "$ROMS" -N --bench "$SECS" ${SHOTS[@]+"${SHOTS[@]}"}) > "$OUT" 2>&1
else
    "$B/86Box" -P "$V" -R "$ROMS" -N --bench "$SECS" ${SHOTS[@]+"${SHOTS[@]}"} > "$OUT" 2>&1
fi

python3 - "$OUT" "$SECS" <<'EOF'
import re, sys
d = {}
for l in open(sys.argv[1], errors='replace'):
    m = re.match(r'bench t= *(\d+)s +step +([\d.]+) ms', l)
    if m:
        d[int(m.group(1))] = float(m.group(2))
n = int(float(sys.argv[2]))
if len(d) < n:
    print(open(sys.argv[1], errors='replace').read()[-3000:])
    sys.exit(f'bench incomplete: {len(d)} of {n} s')
busy = [s for s in d if s >= 23]
busy_s = f'{len(busy) * 1000 / sum(d[s] for s in busy) * 100:.0f}%' if busy else '-'
last = range(max(1, n - 9), n + 1)
print(f'overall {n * 1000 / sum(d.values()) * 100:.0f}%   busy(23-{n}) {busy_s}   '
      f'last10 {len(last) * 1000 / sum(d[s] for s in last) * 100:.0f}%   log {sys.argv[1]}')
EOF
