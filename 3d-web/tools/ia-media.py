#!/usr/bin/env python3
"""Make a package media slot from an Internet Archive link (or any https file URL).

  ia-media.py <link> [--id d1] [--label "Disk 1"] [--kind cd] [--file NAME] [--member PATH] [--manifest packages/<name>/manifest.json]

<link> is archive.org/details/<item>, archive.org/download/<item>/<file>, or another https URL (then --size/--name needed).
Looks the item up on archive.org (size + sha1 come from IA, nothing big is downloaded for a plain image). If the file is an
archive (zip/7z/rar/tar/gz) it is downloaded once to a scratch folder and listed with 7-Zip so the image inside is named
as `member`; the desktop app unpacks it on first use. Prints the media[] entry as JSON; with --manifest it is added to
(or replaces the entry of the same id in) that manifest.json. Ambiguity (several files or members) is listed and exits 2:
run again with --file / --member.
"""
import argparse, json, re, shutil, subprocess, sys, tempfile, urllib.parse, urllib.request
from pathlib import Path

IMAGE = ('.img', '.ima', '.vfd', '.dsk', '.iso', '.cue', '.bin', '.adf', '.d64', '.st', '.mdf', '.nrg')
ARCHIVE = ('.zip', '.7z', '.rar', '.tar', '.gz', '.tgz')
UA = {'User-Agent': 'computeum-ia-media/1'}


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60)


def kind_for(name, size):
    n = name.lower()
    if n.endswith(('.iso', '.cue', '.bin', '.mdf', '.nrg')):
        return 'cd'
    if size in (1474560, 737280, 2949120, 1720320):
        return 'floppy-3.5'
    if size in (1228800, 368640, 327680, 184320, 163840):
        return 'floppy-5.25'
    return None


def pick(items, what, flag):
    if len(items) == 1:
        return items[0]
    print(f'Several {what}; run again with {flag} <name>:', file=sys.stderr)
    for i in items:
        print(f'  {i}', file=sys.stderr)
    sys.exit(2)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('link')
    ap.add_argument('--id'); ap.add_argument('--label'); ap.add_argument('--kind')
    ap.add_argument('--file', help='file name inside the IA item'); ap.add_argument('--member', help='path of the image inside the archive')
    ap.add_argument('--all', action='store_true', help='one slot per image in the archive (ids d1.., labels Disk N, natural order)')
    ap.add_argument('--name', help='file name of the image (default: member/file name)')
    ap.add_argument('--size', type=int, help='download size (only for non-IA URLs)')
    ap.add_argument('--manifest')
    a = ap.parse_args()

    u = urllib.parse.urlparse(a.link)
    parts = [urllib.parse.unquote(p) for p in u.path.split('/') if p]
    sha1 = None
    if u.netloc.endswith('archive.org') and len(parts) >= 2 and parts[0] in ('details', 'download'):
        item = parts[1]
        files = {f['name']: f for f in json.load(get(f'https://archive.org/metadata/{item}')).get('files', []) if f.get('source') != 'derivative' or f['name'].lower().endswith(IMAGE + ARCHIVE)}
        fname = a.file or ('/'.join(parts[2:]) if parts[0] == 'download' and len(parts) > 2 else None)
        if not fname:
            cands = [n for n in files if n.lower().endswith(IMAGE + ARCHIVE) and not n.startswith('__ia_thumb')]
            fname = pick(cands, 'candidate files', '--file') if cands else sys.exit('No disk image or archive in that item.')
        if fname not in files:
            sys.exit(f'{fname!r} is not in item {item}.')
        meta = files[fname]
        size, sha1 = int(meta['size']), meta.get('sha1')
        url = 'https://archive.org/download/' + urllib.parse.quote(item) + '/' + urllib.parse.quote(fname)
    else:
        if u.scheme != 'https' or not a.size:
            sys.exit('Not an archive.org link: give an https URL and --size.')
        fname, size, url = parts[-1] if parts else 'file', a.size, a.link

    def build(member_arg):
        entry = {'id': a.id or Path(fname).stem.lower().replace(' ', '-')[:40] or 'd1', 'kind': a.kind, 'label': a.label, 'url': url, 'size': size}
        if sha1:
            entry['hash'] = 'sha1:' + sha1
        unpacked = size
        if members is not None:
            m = member_arg
            if m not in members:
                sys.exit(f'{m!r} is not in the archive.')
            entry['member'], unpacked = m, members[m]
            entry['unpackedSize'] = unpacked
        entry['name'] = a.name or Path(entry.get('member', fname)).name
        entry['kind'] = a.kind or kind_for(entry['name'], unpacked) or sys.exit('Could not tell the kind (cd, floppy-3.5, floppy-5.25, cassette): pass --kind.')
        entry['label'] = a.label or Path(entry['name']).stem
        return {k: entry[k] for k in ('id', 'kind', 'label', 'url', 'size', 'hash', 'member', 'unpackedSize', 'name') if k in entry}

    members = None
    if fname.lower().endswith(ARCHIVE):
        sz = shutil.which('7zz') or shutil.which('7z') or shutil.which('7za') or sys.exit('7-Zip (7zz) is needed to list archives: brew install sevenzip')
        tmp = tempfile.mkdtemp(prefix='ia-media-')
        try:
            arc = Path(tmp) / Path(fname).name
            print(f'Downloading {fname} ({size >> 20} MB) to list it...', file=sys.stderr)
            with get(url) as r, open(arc, 'wb') as o:
                shutil.copyfileobj(r, o, 1 << 20)
            out = subprocess.run([sz, 'l', '-slt', '-ba', str(arc)], capture_output=True, text=True, check=True).stdout
            members, cur = {}, {}
            for line in out.splitlines() + ['']:
                if not line.strip():
                    if cur.get('Path') and cur.get('Folder', '-') != '+':
                        members[cur['Path'].replace('\\', '/')] = int(cur.get('Size') or 0)
                    cur = {}
                elif ' = ' in line:
                    k, v = line.split(' = ', 1); cur[k] = v
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        images = [p for p in members if p.lower().endswith(IMAGE)]
        if not images and not a.member:
            sys.exit('No disk image in the archive: ' + ', '.join(list(members)[:10]))
    if a.all:
        if members is None:
            sys.exit('--all needs an archive.')
        nat = lambda t: [int(x) if x.isdigit() else x.lower() for x in re.split(r'(\d+)', t)]
        entries = []
        for i, m in enumerate(sorted(images, key=nat), 1):
            a.id, a.label, a.name = f'd{i}', f'Disk {i}', None
            entries.append(build(m))
    else:
        entries = [build(a.member or pick(images, 'images in the archive', '--member')) if members is not None else build(None)]

    if a.manifest:
        p = Path(a.manifest)
        mf = json.loads(p.read_text())
        for entry in entries:
            old = next((m for m in mf.get('media', []) if m.get('id') == entry['id']), {})
            mf['media'] = [m for m in mf.get('media', []) if m.get('id') != entry['id']] + [{**{k: v for k, v in old.items() if k == 'node'}, **entry}]
        p.write_text(json.dumps(mf, indent=2) + '\n')
        print(f'{p}: {len(entries)} media slot(s) set.', file=sys.stderr)
    print(json.dumps(entries if a.all else entries[0], indent=2))


main()
