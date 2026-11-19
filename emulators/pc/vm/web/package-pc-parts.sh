#!/bin/bash
# package-pc-parts.sh : put every ROM and default NVRAM named in 3d-web/src/pc-build/catalog.json into the shared
# folder of the custom-build PCs, 3d-web/vms/pc-parts/files/, under each file's flat catalog name ("file"), which is
# where pc-build/config.ts buildFiles() points 86Box's paths (roms/..., nvr/...).
#   ROMs:  "source" is under external-sources/86boxroms (user-supplied: keep them on this machine, do not publish)
#   NVRAM: "source" is relative to the repository root (e.g. emulators/pc/vm/web/deskpro386/deskpro386.nvr)
# A missing source is reported and the rest are still copied; the script then exits 1. Safe to re-run.
set -euo pipefail
W="$(cd "$(dirname "$0")" && pwd)"; P="$(cd "$W/../../../.." && pwd)"
R="$P/external-sources/86boxroms"
C="$P/3d-web/src/pc-build/catalog.json"
D="$P/3d-web/vms/pc-parts/files"
mkdir -p "$D"
missing=0; n=0
# One line per file: kind<TAB>flat name<TAB>source  (kind is rom or nvr)
while IFS=$'\t' read -r kind file src; do
  [ "$kind" = rom ] && from="$R/$src" || from="$P/$src"
  if [ -f "$from" ]; then cp "$from" "$D/$file"; n=$((n + 1)); else echo "missing: $from" >&2; missing=1; fi
done < <(python3 -I - "$C" <<'EOF'
import json, sys
cat = json.load(open(sys.argv[1]))
seen = {}
for kind in ('board', 'gpu'):
    for part in cat[kind]:
        files = [('rom', f) for f in part.get('roms', [])]
        if part.get('defaultNvr'): files.append(('nvr', part['defaultNvr']))
        for k, f in files:
            if seen.setdefault(f['file'], f['source']) != f['source']:
                sys.exit(f"two sources for files/{f['file']}: {seen[f['file']]} and {f['source']}")
            print(f"{k}\t{f['file']}\t{f['source']}")
EOF
)
echo "copied $n files to $D"
exit $missing
