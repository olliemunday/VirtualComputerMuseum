#!/bin/bash
# snapshot.sh : record the uncommitted emulator changes this VM depends on into emulators/mac/vm/patches/
# (the dingusppc repository does not have them committed). Re-run after changing external-sources/dingusppc/.
set -e
V="$(cd "$(dirname "$0")" && pwd)"; P="$(cd "$V/../../.." && pwd)"; O="$V/patches"; mkdir -p "$O"
W="$P/3d-web"; D="$W/vms/imac-g4-osx-10.1"
cd "$P/external-sources/dingusppc"
git diff HEAD --ignore-submodules > "$O/dingusppc.diff"
git ls-files -o --exclude-standard | grep -v '^thirdparty/risu' | tar czf "$O/dingusppc-new-files.tar.gz" -T -
echo "dingusppc: base $(git rev-parse HEAD) branch $(git branch --show-current)" > "$O/BASE.txt"
cp "$W/src/vm/emulators/dingusppc.js" "$W/src/vm/emulators/dingusppc.wasm" "$O/"
# The disk manifest is not copied: 3d-web/vms/imac-g4-osx-10.1/disk/manifest.json is the only copy (useless without its chunks).
cp "$D/files/nvram.bin" "$V/data/iMac-G3-233-nvram.bin"
ls -la "$O" | tail -n +2; cat "$O/BASE.txt"
