#!/usr/bin/env python3
"""Build a 1975 CP/M (FDOS LLL V.3 era) 8" floppy image: 77 tracks x 26 sectors x 128 bytes.

usage: mkdisk.py out.img [--system BDOS.hex CCP.hex] [--add NAME.EXT path] [--add-hex NAME.COM prog.hex]...

Layout (from BDOS.PLM): physical tracks 0-1 = system (CCP at 2900h, BDOS at 3200h, loaded as one
linear image from 2900h, natural sector order); files start at physical track 2. Logical record r
-> track 2 + r//26, sector TRAN[r%26]. Blocks are 8 records (1K); blocks 0-1 hold the 64-entry
directory (32-byte FCBs, 4 per record). Blank = 0E5h.
"""
import sys

TRACKS, SPT, SEC = 77, 26, 128
CCP_BASE = 0x2900
SYS_SECTORS = 2 * SPT
TRAN = [0x01,0x07,0x0D,0x13,0x19,0x05,0x0B,0x11,0x17,0x03,0x09,0x0F,0x15,0x02,0x08,0x0E,
        0x14,0x1A,0x06,0x0C,0x12,0x18,0x04,0x0A,0x10,0x16]

def load_hex(path, mem):
    for line in open(path):
        line = line.strip()
        if not line.startswith(':'): continue          # pass 2 appends a symbol table
        n, addr, typ = int(line[1:3], 16), int(line[3:7], 16), int(line[7:9], 16)
        if typ == 0:
            mem[addr:addr + n] = bytes.fromhex(line[9:9 + 2 * n])

def hex_to_com(path):
    # PL/M program linked at 100h (TPA start): file = bytes from 100h to the last loaded byte
    buf, top = bytearray(0x10000), 0
    for line in open(path):
        line = line.strip()
        if line.startswith(':') and int(line[7:9], 16) == 0 and int(line[1:3], 16):
            n, addr = int(line[1:3], 16), int(line[3:7], 16)
            buf[addr:addr + n] = bytes.fromhex(line[9:9 + 2 * n]); top = max(top, addr + n)
    return bytes(buf[0x100:top])

class Disk:
    def __init__(self):
        self.img = bytearray(b'\xE5' * (TRACKS * SPT * SEC))
    def off(self, track, sector):                       # sector 1..26
        return (track * SPT + sector - 1) * SEC
    def put_system(self, bdos, ccp):
        mem = bytearray(SYS_SECTORS * SEC)
        buf = bytearray(0x10000)
        load_hex(ccp, buf); load_hex(bdos, buf)
        mem[:] = buf[CCP_BASE:CCP_BASE + len(mem)]
        for n in range(SYS_SECTORS):
            o = self.off(n // SPT, n % SPT + 1)
            self.img[o:o + SEC] = mem[n * SEC:(n + 1) * SEC]
    def rec_off(self, r):                               # logical record -> byte offset
        return self.off(2 + r // SPT, TRAN[r % SPT])
    def read_rec(self, r):
        o = self.rec_off(r); return self.img[o:o + SEC]
    def write_rec(self, r, data):
        o = self.rec_off(r); self.img[o:o + SEC] = data
    def format_dir(self):
        for r in range(16): self.write_rec(r, b'\xE5' * SEC)
        self.next_block = 2
        self.next_entry = 0
    def add_file(self, name, data):
        base, _, ext = name.upper().partition('.')
        nm = base.ljust(8)[:8].encode() + ext.ljust(3)[:3].encode()
        data = bytes(data)
        pad = (-len(data)) % SEC
        data += b'\x1A' * pad if pad else b''
        recs = [data[i:i + SEC] for i in range(0, len(data), SEC)]
        reel = 0
        while True:
            chunk, recs = recs[:128], recs[128:]
            fcb = bytearray(32)
            fcb[0] = 0; fcb[1:12] = nm; fcb[12] = reel; fcb[15] = len(chunk)
            # unallocated disk-map slots are 0 (BDOS MAKE zeroes them; SCANDM treats non-zero as used)
            for bi in range(0, len(chunk), 8):
                blk = self.next_block; self.next_block += 1
                assert blk <= 242, 'disk full'
                fcb[16 + bi // 8] = blk
                for k, rec in enumerate(chunk[bi:bi + 8]):
                    self.write_rec(blk * 8 + k, rec)
            assert self.next_entry < 64, 'directory full'
            r, k = divmod(self.next_entry, 4)
            d = bytearray(self.read_rec(r)); d[32 * k:32 * k + 32] = fcb; self.write_rec(r, d)
            self.next_entry += 1; reel += 1
            if not recs: break

def main(a):
    out = a[0]; d = Disk(); d.format_dir()
    i = 1
    while i < len(a):
        if a[i] == '--system': d.put_system(a[i + 1], a[i + 2]); i += 3
        elif a[i] == '--add-hex': d.add_file(a[i + 1], hex_to_com(a[i + 2])); i += 3
        elif a[i] == '--add': d.add_file(a[i + 1], open(a[i + 2], 'rb').read()); i += 3
        else: sys.exit(f'bad arg {a[i]}')
    open(out, 'wb').write(d.img); print(f'{out}: {len(d.img)} bytes')

if __name__ == '__main__': main(sys.argv[1:])
