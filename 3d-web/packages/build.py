#!/usr/bin/env python3
"""Build the packages shipped with the app: packages/<name>/ -> public/packages/<name>.cpkg.

Each folder has manifest.json and main.js; the model is public/<manifest model file>.glb (shared with the old accessory models) and
common/box.js is put in front of main.js. Any *.img, *.iso or *.dsk in the folder goes in as media/<name>. Members are stored uncompressed (the app reads disk images in place).
Run from anywhere: python3 3d-web/packages/build.py
"""
import json, sys, zipfile
from pathlib import Path

here = Path(__file__).resolve().parent
web = here.parent
out = web / 'public' / 'packages'
out.mkdir(parents=True, exist_ok=True)
for d in sorted(p for p in here.iterdir() if (p / 'manifest.json').is_file()):
    manifest = json.loads((d / 'manifest.json').read_text())
    glb = web / 'public' / Path(manifest['model']).name   # the manifest's model is model/<file>.glb; several packages may share one GLB
    if not glb.is_file():
        sys.exit(f'{glb} is missing')
    script = (here / 'common' / 'box.js').read_text() + '\n' + (d / 'main.js').read_text()
    target = out / f'{d.name}.cpkg'
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_STORED) as z:
        z.writestr('manifest.json', (d / 'manifest.json').read_text())
        z.writestr('script/main.js', script)
        z.write(glb, manifest['model'])
        for art in [*manifest.get('assets', {}).values(), (manifest.get('icon') or {}).get('art')]:   # images and sounds named by the manifest
            if art:
                z.write(d / art, art)
        for img in sorted([*d.glob('*.img'), *d.glob('*.iso'), *d.glob('*.dsk')]):   # disk images shipped in the package (manifest media[].file = media/<name>)
            z.write(img, f'media/{img.name}')
    print(f'{target.relative_to(web)}  {target.stat().st_size // 1024} KB')
