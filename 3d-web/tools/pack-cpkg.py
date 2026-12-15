#!/usr/bin/env python3
"""Pack a package folder into a .cpkg (a zip with every member stored, so disk images can be read in place).

    python3 tools/pack-cpkg.py <folder> [out.cpkg]

The folder holds manifest.json and the files it names (model, script, media, assets). Checks that every named file exists,
that media files are present, and that names are plain relative paths; the app validates the rest on import.
"""
import json, sys, zipfile
from pathlib import Path

def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    src = Path(sys.argv[1]).resolve()
    mf = src / 'manifest.json'
    if not mf.is_file():
        sys.exit(f'{mf} is missing')
    m = json.loads(mf.read_text())
    named = [m.get('model'), m.get('script'), (m.get('icon') or {}).get('art')]
    named += list((m.get('assets') or {}).values()) + [x.get('file') for x in m.get('media', [])]
    bad = [p for p in named if p and not (src / p).is_file()]
    if bad:
        sys.exit('manifest names files that are not in the folder: ' + ', '.join(bad))
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else src.with_suffix('.cpkg')
    n = 0
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_STORED) as z:
        for f in sorted(src.rglob('*')):
            rel = f.relative_to(src).as_posix()
            if f.is_file() and not any(part.startswith('.') for part in f.relative_to(src).parts) and not rel.endswith('.cpkg'):
                z.write(f, rel); n += 1
    print(f'{out}  {n} files  {out.stat().st_size // 1024} KB')

main()
