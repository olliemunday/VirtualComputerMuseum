#!/usr/bin/env python3
"""Build a static copy of the page for Cloudflare Pages into 3d-web/site/.

Same layout as computeum-server serves (server/src/main.rs): public/ then dist/ at /, and vms/<id>/ at /vms/.
Only the VMs listed in deploy/vms.txt go up. Adds _headers (COOP/COEP, needed for SharedArrayBuffer) and 404.html
(without it Pages answers a missing file with index.html and status 200, which a disk chunk read would take as data).
Disk chunks are stored raw-DEFLATE compressed and their manifests marked `"encoding": "deflate-raw"`
(src/vm/disk.ts inflates them): about 40% of the size to store and download. Fails if a file is over the Pages limit (25 MiB) or there are too many files (20,000).

usage: deploy/build-site.py [--no-build]     then: npx wrangler pages deploy site --project-name <name>
"""
import hashlib, json, os, shutil, subprocess, sys, zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent
SITE = WEB / 'site'
CACHE = WEB / '.site-cache'   # compressed chunks by name (content hash), so a rebuild only compresses new ones
MAX_FILE = 25 * 1024 * 1024
MAX_FILES = 20000
PART = 20 * 1024 * 1024   # size of re-split iPhone snapshot parts

# Left out of public/: retail packages (not public yet), and the Aero room model (57 MB, over the file limit).
PUBLIC_SKIP = {'packages', 'frutiger-aero.glb'}
JUNK = shutil.ignore_patterns('.DS_Store', '*.md', 'test-shots', '*.log')

HEADERS = """\
/*
  Cross-Origin-Opener-Policy: same-origin
  Cross-Origin-Embedder-Policy: require-corp
  Cross-Origin-Resource-Policy: cross-origin

/vms/*.chunk
  Cache-Control: public, max-age=31536000, immutable
"""

NOT_FOUND = """<!DOCTYPE html>
<html lang="en"><meta charset="utf-8"><title>Not found</title>
<body style="font:16px system-ui;padding:3em">Not found. <a href="/">Back to the museum</a>.</body></html>
"""


def die(msg):
    sys.exit(f'build-site: {msg}')


def allowed_vms():
    ids = []
    for line in (WEB / 'deploy/vms.txt').read_text().splitlines():
        line = line.split('#', 1)[0].strip()
        if line:
            if not (WEB / 'vms' / line).is_dir():
                die(f'deploy/vms.txt: no folder vms/{line}')
            ids.append(line)
    return ids


def copy_public():
    for p in (WEB / 'public').iterdir():
        if p.name in PUBLIC_SKIP or p.name == '.DS_Store':
            continue
        dst = SITE / p.name
        if p.is_dir():
            shutil.copytree(p, dst, ignore=shutil.ignore_patterns('.DS_Store'))
        else:
            shutil.copy2(p, dst)


def split_iphone_snapshot():
    """The iPhone snapshot ships as two ~48 MB parts; re-split it into parts under the limit and fix the manifest."""
    path = SITE / 'iphone/manifest.json'
    m = json.loads(path.read_text())
    parts = m.get('snapshot')
    if not isinstance(parts, list) or all((SITE / p.lstrip('/')).stat().st_size <= MAX_FILE for p in parts):
        return
    data = b''.join((SITE / p.lstrip('/')).read_bytes() for p in parts)
    for p in parts:
        (SITE / p.lstrip('/')).unlink()
        m['assetSha256'].pop(p, None)
        m['assetBytes'].pop(p, None)
    base = parts[0].rsplit('.part', 1)[0]
    new = []
    for i in range(0, len(data), PART):
        name, chunk = f'{base}.part{len(new)}', data[i:i + PART]
        (SITE / name.lstrip('/')).write_bytes(chunk)
        m['assetSha256'][name] = hashlib.sha256(chunk).hexdigest()
        m['assetBytes'][name] = len(chunk)
        new.append(name)
    m['snapshot'] = new
    path.write_text(json.dumps(m, indent=2) + '\n')
    print(f'build-site: iPhone snapshot re-split into {len(new)} parts')


def drop_stale_assets():
    """build.sh never clears dist/, so old hashed files (name-HASH.wasm etc.) pile up there. Keep only those a script names."""
    assets = SITE / 'assets'
    scripts = ''.join(p.read_text(errors='ignore') for p in assets.rglob('*.js'))
    for p in assets.iterdir():
        if p.is_file() and p.suffix != '.js' and '-' in p.stem and p.name not in scripts:
            p.unlink()


def _deflate(args):
    src, dst = args
    c = zlib.compressobj(9, zlib.DEFLATED, -15)
    tmp = dst.with_suffix('.tmp')
    tmp.write_bytes(c.compress(src.read_bytes()) + c.flush())
    tmp.replace(dst)


def compress_chunks():
    """Swap every disk chunk in site/vms for its compressed copy, and mark the chunked manifests."""
    CACHE.mkdir(exist_ok=True)
    chunks = list((SITE / 'vms').rglob('*.chunk'))
    todo = {c.name: c for c in chunks if not (CACHE / c.name).exists()}
    if todo:
        print(f'build-site: compressing {len(todo)} new chunks')
        with ProcessPoolExecutor() as pool:
            list(pool.map(_deflate, [(c, CACHE / n) for n, c in todo.items()], chunksize=32))
    for c in chunks:
        c.unlink()
        shutil.copyfile(CACHE / c.name, c)
    marked = 0
    for j in (SITE / 'vms').rglob('*.json'):
        try:
            m = json.loads(j.read_text())
        except ValueError:
            continue
        if isinstance(m, dict) and 'chunks' in m and 'chunkSize' in m and 'file' not in m:
            m['encoding'] = 'deflate-raw'
            j.write_text(json.dumps(m))
            marked += 1
    print(f'build-site: {len(chunks)} chunks compressed, {marked} manifests marked')


def check_limits():
    files = [p for p in SITE.rglob('*') if p.is_file()]
    big = [p for p in files if p.stat().st_size > MAX_FILE]
    if big:
        die('over 25 MiB (Pages limit):\n  ' + '\n  '.join(f'{p.relative_to(SITE)} ({p.stat().st_size >> 20} MiB)' for p in big))
    if len(files) > MAX_FILES:
        die(f'{len(files)} files, Pages allows {MAX_FILES}')
    total = sum(p.stat().st_size for p in files)
    print(f'build-site: site/ ready, {len(files)} files, {total / 2**30:.2f} GiB')


def main():
    if '--no-build' not in sys.argv:
        subprocess.run(['./build.sh'], cwd=WEB, check=True, stdout=subprocess.DEVNULL, env={**os.environ, 'WEB_RELEASE': '1'})
    if SITE.exists():
        shutil.rmtree(SITE)
    SITE.mkdir()
    copy_public()
    shutil.copytree(WEB / 'dist', SITE, dirs_exist_ok=True)   # dist/ wins on a name clash, as in the server
    for vm in allowed_vms():
        shutil.copytree(WEB / 'vms' / vm, SITE / 'vms' / vm, ignore=JUNK)   # follows symlinks
    compress_chunks()
    if (SITE / 'vms/iphone').is_dir():
        split_iphone_snapshot()
    for p in SITE.rglob('*.map'):   # source maps: not needed on the public site
        p.unlink()
    drop_stale_assets()
    (SITE / '_headers').write_text(HEADERS)
    (SITE / '404.html').write_text(NOT_FOUND)
    check_limits()


if __name__ == '__main__':
    os.chdir(WEB)
    main()
