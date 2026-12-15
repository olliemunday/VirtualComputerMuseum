#!/usr/bin/env python3
# pcjs-to-img.py <PCjs disk .json> <out.img> : raw sector image from a PCjs JSON diskette. A sector's "d" list is
# 32-bit little-endian words; when short, its last word repeats to the end of the sector.
import json, sys, struct
if len(sys.argv) != 3: sys.exit("usage: pcjs-to-img.py <disk.json> <out.img>")
out = bytearray()
for cylinder in json.load(open(sys.argv[1]))['diskData']:
    for head in cylinder:
        for s in sorted(head, key=lambda s: s['s']):
            n = s['l'] // 4
            d = s.get('d') or [0]
            d = d + [d[-1]] * (n - len(d))
            out += b''.join(struct.pack('<I', v & 0xffffffff) for v in d[:n])
open(sys.argv[2], 'wb').write(out)
