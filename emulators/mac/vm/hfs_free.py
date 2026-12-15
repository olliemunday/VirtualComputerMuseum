#!/usr/bin/env python3
"""Free space of the HFS+ volumes in a raw Apple-partitioned Mac disk image, as byte ranges.

rechunk.py --trim zeroes these ranges in the chunks it writes, so blocks the file system does not use (deleted
files, old swap) are not stored or downloaded. The image itself is never changed. Handles a plain HFS+ partition
and HFS+ inside an HFS wrapper (Mac OS X 10.0-10.2 installs). An allocation file with overflow extents is refused.

usage: hfs_free.py <image.dsk>     prints the volumes and how much of each is free
"""
import struct, sys


def _hfsplus(f, vol, where):
    f.seek(vol + 1024); h = f.read(512)
    if h[:2] not in (b'H+', b'HX'):
        raise ValueError(f'{where}: no HFS+ header')
    bs, total = struct.unpack('>II', h[40:48])
    fork = h[112:192]
    blocks = struct.unpack('>I', fork[12:16])[0]
    ext = [struct.unpack('>II', fork[16 + 8 * k:24 + 8 * k]) for k in range(8)]
    if sum(c for _, c in ext) != blocks:
        raise ValueError(f'{where}: allocation file has overflow extents')
    bitmap = b''
    for start, count in ext:
        if count:
            f.seek(vol + start * bs); bitmap += f.read(count * bs)
    ranges, run = [], None
    for blk in range(total):
        used = bitmap[blk >> 3] & (0x80 >> (blk & 7))
        if not used and run is None:
            run = blk
        elif used and run is not None:
            ranges.append((vol + run * bs, vol + blk * bs)); run = None
    if run is not None:
        ranges.append((vol + run * bs, vol + total * bs))
    return ranges, bs, total


def free_ranges(path):
    """[(start, end)] byte ranges of the image that no HFS+ volume uses, sorted."""
    out = []
    with open(path, 'rb') as f:
        if f.read(2) != b'ER':
            raise ValueError('not an Apple partition map image')
        i, n = 1, 1
        while i <= n:
            f.seek(512 * i); e = f.read(512)
            if e[:2] != b'PM':
                break
            n = struct.unpack('>I', e[4:8])[0]
            start = struct.unpack('>I', e[8:12])[0] * 512
            if e[48:80].split(b'\0')[0] == b'Apple_HFS':
                f.seek(start + 1024); m = f.read(162)
                if m[:2] == b'BD' and m[124:126] == b'H+':   # HFS wrapper: find the embedded HFS+ volume
                    alblk = struct.unpack('>I', m[20:24])[0]
                    first = struct.unpack('>H', m[28:30])[0] * 512
                    emb = struct.unpack('>H', m[126:128])[0]
                    vol = start + first + emb * alblk
                else:
                    vol = start
                r, bs, total = _hfsplus(f, vol, f'partition {i}')
                free = sum(b - a for a, b in r)
                print(f'partition {i}: HFS+ at {vol}, {total} blocks of {bs}, {free / 2**20:.0f} MiB free', file=sys.stderr)
                out += r
            i += 1
    return sorted(out)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    free_ranges(sys.argv[1])
