#!/usr/bin/env python3
"""qcow2-to-raw.py <in.qcow2> <out.dsk> : convert a QEMU qcow2 image to the raw image DingusPPC uses.
Handles qcow2 v2/v3 with plain, zero and compressed (zlib; zstd needs Python 3.14+ or the `zstandard` module) clusters.
No backing files, encryption, external data files or extended L2 entries. The output is sparse."""
import struct, sys, zlib, os

def main(src, dst):
    f = open(src, 'rb')
    h = f.read(112)
    magic, ver, bf_off, bf_size, cbits, size, crypt, l1_size, l1_off = struct.unpack('>4sIQIIQIIQ', h[:48])
    if magic != b'QFI\xfb' or ver not in (2, 3): sys.exit('not a qcow2 v2/v3 image')
    if bf_off or crypt: sys.exit('backing files and encryption are not supported')
    comp_type = 0
    if ver == 3:
        incompat, = struct.unpack('>Q', h[72:80]); hdr_len, = struct.unpack('>I', h[100:104])
        if incompat & ~0b1011: sys.exit('unsupported qcow2 feature bits: %#x' % incompat)
        if incompat & 8 and hdr_len > 104: comp_type = h[104]
    csize = 1 << cbits
    l2_entries = csize // 8
    f.seek(l1_off); l1 = struct.unpack('>%dQ' % l1_size, f.read(8 * l1_size))
    OFF = 0x00fffffffffffe00
    zdec = None
    if comp_type == 1:
        try:
            from compression import zstd                      # Python 3.14+
            zdec = lambda raw: zstd.ZstdDecompressor().decompress(raw, csize)
        except ImportError:
            try:
                import zstandard
                zdec = lambda raw: zstandard.ZstdDecompressor().decompressobj().decompress(raw)
            except ImportError: zdec = None
    out = open(dst, 'wb'); out.truncate(size)
    stats = dict(data=0, zero=0, comp=0)
    for i, l1e in enumerate(l1):
        l2_off = l1e & OFF
        if not l2_off: continue
        f.seek(l2_off); l2 = struct.unpack('>%dQ' % l2_entries, f.read(csize))
        for j, e in enumerate(l2):
            if not e: continue
            pos = (i * l2_entries + j) << cbits
            if pos >= size: break
            n = min(csize, size - pos)
            if e & (1 << 62):                      # compressed cluster
                x = 62 - (cbits - 8)
                host = e & ((1 << x) - 1)
                nsect = ((e >> x) & ((1 << (cbits - 8)) - 1)) + 1
                f.seek(host); raw = f.read(nsect * 512 - (host & 511))
                if comp_type == 0:
                    data = zlib.decompressobj(-12).decompress(raw, csize)
                elif zdec:
                    data = zdec(raw)
                else:
                    sys.exit('image has zstd-compressed clusters: use Python 3.14+ or pip install zstandard')
                out.seek(pos); out.write(data[:n]); stats['comp'] += 1
            elif e & 1 or not (e & OFF):           # reads as zeros
                stats['zero'] += 1
            else:
                f.seek(e & OFF); data = f.read(n)
                if data.count(0) != len(data):
                    out.seek(pos); out.write(data)
                stats['data'] += 1
    out.close()
    print('%s: %d bytes (%.1f GB), clusters: %d data, %d compressed, %d zero; on disk %.0f MB' % (
        dst, size, size / 2**30, stats['data'], stats['comp'], stats['zero'], os.stat(dst).st_blocks * 512 / 2**20))

if __name__ == '__main__':
    if len(sys.argv) != 3: sys.exit(__doc__)
    if os.path.exists(sys.argv[2]): sys.exit('%s already exists' % sys.argv[2])
    main(sys.argv[1], sys.argv[2])
