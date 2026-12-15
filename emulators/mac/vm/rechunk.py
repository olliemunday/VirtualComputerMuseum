#!/usr/bin/env python3
# rechunk.py <image.dsk> [vm-id] [disk name] : refresh a browser VM's disk (3d-web/vms/<vm-id>/disk/:
# manifest.json + chunks/) from a raw image. vm-id defaults to imac-g4-osx-10.1. Only new chunks are
# written; chunks no longer listed are deleted. A new VM's manifest is created (it needs the disk name
# the emulator opens, as in src/vms.ts). Same chunk format as Infinite Mac's scripts/import-disks.py.
# --trim: zero the HFS+ free space (hfs_free.py) in the chunks, so deleted data is not stored or downloaded.
import sys, os, json, hashlib
trim = "--trim" in sys.argv
if trim: sys.argv.remove("--trim")
if len(sys.argv) < 2: sys.exit(__doc__ or "usage: rechunk.py [--trim] <image.dsk> [vm-id] [disk name]")
vm = sys.argv[2] if len(sys.argv) > 2 else "imac-g4-osx-10.1"
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "3d-web", "vms", vm, "disk")
man = os.path.join(root, "manifest.json")
out = os.path.join(root, "chunks")
os.makedirs(out, exist_ok=True)
if os.path.exists(man):
    spec = json.load(open(man))
else:
    if len(sys.argv) < 4: sys.exit(f"{man} does not exist yet: give the disk name as the third argument")
    spec = {"name": sys.argv[3], "totalSize": 0, "chunks": [], "chunkSize": 262144}
cs = spec["chunkSize"]; zero = bytes(cs)
free = []
if trim:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from hfs_free import free_ranges
    free = free_ranges(sys.argv[1])
fi = 0
def blank(c, at):
    """Zero the free ranges that overlap the chunk at byte offset at."""
    global fi
    while fi < len(free) and free[fi][1] <= at: fi += 1
    j = fi; b = None
    while j < len(free) and free[j][0] < at + len(c):
        a, e = max(free[j][0], at) - at, min(free[j][1], at + len(c)) - at
        if b is None: b = bytearray(c)
        b[a:e] = bytes(e - a); j += 1
    return bytes(b) if b is not None else c
chunks = []; new = 0; changed = 0
with open(sys.argv[1], "rb") as f:
    i = 0
    while True:
        c = f.read(cs)
        if not c: break
        if len(c) < cs: c += bytes(cs - len(c))
        if free: c = blank(c, i * cs)
        if c == zero: sig = ""
        else:
            sig = hashlib.blake2b(c, digest_size=16, salt=b"raw").hexdigest()
            p = os.path.join(out, sig + ".chunk")
            if not os.path.exists(p):
                open(p, "wb").write(c); new += 1
        if i >= len(spec["chunks"]) or spec["chunks"][i] != sig: changed += 1
        chunks.append(sig); i += 1
spec["chunks"] = chunks; spec["totalSize"] = os.path.getsize(sys.argv[1])   # the image may differ in size from the previous one
json.dump(spec, open(man, "w"), indent=4)
keep = set(c + ".chunk" for c in chunks if c); stale = [n for n in os.listdir(out) if n.endswith(".chunk") and n not in keep]
for n in stale: os.remove(os.path.join(out, n))
print(f"{vm}: chunks changed: {changed}, new files: {new}, removed: {len(stale)}")
