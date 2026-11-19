#!/usr/bin/env python3
# vhd-to-raw.py <in.vhd> <out.img> : write a fixed or dynamic VHD's disk contents as a raw image
# (no footer), the format the browser's chunked disks use. Differencing VHDs are not supported.
import struct, sys
if len(sys.argv) != 3: sys.exit("usage: vhd-to-raw.py <in.vhd> <out.img>")
f = open(sys.argv[1], "rb")
f.seek(-512, 2); foot = f.read(512)
if foot[:8] != b"conectix": sys.exit("not a VHD (no footer)")
data_off, = struct.unpack(">Q", foot[16:24])
size, = struct.unpack(">Q", foot[48:56])       # current size
dtype, = struct.unpack(">I", foot[60:64])      # 2 fixed, 3 dynamic, 4 differencing
out = open(sys.argv[2], "wb")
if dtype == 2:
    f.seek(0)
    left = size
    while left:
        b = f.read(min(left, 1 << 20)); out.write(b); left -= len(b)
elif dtype == 3:
    f.seek(data_off); hdr = f.read(1024)
    if hdr[:8] != b"cxsparse": sys.exit("bad dynamic header")
    bat_off, = struct.unpack(">Q", hdr[16:24])
    nblocks, bsize = struct.unpack(">II", hdr[28:36])
    f.seek(bat_off); bat = struct.unpack(f">{nblocks}I", f.read(4 * nblocks))
    bitmap = ((bsize // 512 + 7) // 8 + 511) // 512 * 512   # sector bitmap before each block
    zero = bytes(bsize)
    for i, sec in enumerate(bat):
        n = min(bsize, size - i * bsize)
        if n <= 0: break
        if sec == 0xFFFFFFFF:
            out.write(zero[:n])
        else:
            f.seek(sec * 512 + bitmap); out.write(f.read(n))
else:
    sys.exit(f"unsupported VHD type {dtype}")
out.truncate(size)
print(f"{sys.argv[2]}: {size} bytes ({size // 512} sectors)")
