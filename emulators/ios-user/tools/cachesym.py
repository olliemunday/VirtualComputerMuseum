#!/usr/bin/env python3
"""Look up symbols in an armv7 dyld_shared_cache (iOS 4 format) and disassemble them.

  cachesym.py <cache> find <regex>          list matching symbols (addr, image, name)
  cachesym.py <cache> addr <hex>...          nearest symbol for addresses
  cachesym.py <cache> dis <symbol> [n]      disassemble n bytes (default 128) with llvm-mc

Thumb symbols (n_desc & N_ARM_THUMB_DEF) are disassembled as Thumb.
"""
import re
import struct
import subprocess
import sys
import os
MC = next((p for p in ('/opt/homebrew/opt/llvm/bin/llvm-mc', '/usr/local/opt/llvm/bin/llvm-mc') if os.path.exists(p)), 'llvm-mc')


def load(path):
    f = open(path, 'rb')
    data = f.read()
    mo, mc, io, ic = struct.unpack_from('<IIII', data, 16)
    maps = [struct.unpack_from('<QQQII', data, mo + 32 * i) for i in range(mc)]

    def off(addr):
        for a, sz, fo, _, _ in maps:
            if a <= addr < a + sz:
                return addr - a + fo
        return None

    syms = []
    for i in range(ic):
        addr, _, _, poff, _ = struct.unpack_from('<QQQII', data, io + 32 * i)
        name = data[poff:data.index(b'\0', poff)].decode()
        h = off(addr)
        if h is None:
            continue
        ncmds = struct.unpack_from('<I', data, h + 16)[0]
        p = h + 28
        for _ in range(ncmds):
            cmd, sz = struct.unpack_from('<II', data, p)
            if cmd == 2:  # LC_SYMTAB (offsets are cache file offsets)
                symoff, nsyms, stroff, _ = struct.unpack_from('<IIII', data, p + 8)
                for k in range(nsyms):
                    nx, ty, sect, desc, val = struct.unpack_from('<IBBhI', data, symoff + 12 * k)
                    if ty & 0xe0 or (ty & 0x0e) != 0x0e or not val:
                        continue
                    s = data[stroff + nx:data.index(b'\0', stroff + nx)].decode(errors='replace')
                    syms.append((val, name.rsplit('/', 1)[-1], s, bool(desc & 8)))
            p += sz
    return data, off, syms


def main():
    data, off, syms = load(sys.argv[1])
    if sys.argv[2] == 'find':
        r = re.compile(sys.argv[3])
        seen = set()
        for v, img, s, th in sorted(syms):
            if r.search(s) and (v, s) not in seen:
                seen.add((v, s))
                print(f'{v:08x} {"T" if th else "A"} {img:28s} {s}')
    elif sys.argv[2] == 'addr':   # nearest symbol at or below each address
        ss = sorted(set((v, s) for v, img, s, th in syms))
        import bisect
        keys = [v for v, _ in ss]
        for a in sys.argv[3:]:
            x = int(a, 16) & ~1
            i = bisect.bisect_right(keys, x) - 1
            print(f'{a}: {ss[i][1]}+0x{x - ss[i][0]:x}' if i >= 0 else f'{a}: ?')
    elif sys.argv[2] == 'dis':
        n = int(sys.argv[4]) if len(sys.argv) > 4 else 128
        for v, img, s, th in syms:
            if s == sys.argv[3]:
                o = off(v)
                hexs = ' '.join(f'0x{b:02x}' for b in data[o:o + n])
                triple = 'thumbv7-apple-ios' if th else 'armv7-apple-ios'
                out = subprocess.run([MC, '--disassemble', '-triple=' + triple, '-show-encoding'],
                                     input=hexs, capture_output=True, text=True).stdout
                print(f'{s} @ {v:08x} ({img}, {"thumb" if th else "arm"})')
                pc = v
                for line in out.splitlines():
                    line = line.strip()
                    if not line or line.startswith('.'):
                        continue
                    m = re.search(r'encoding: \[([^\]]*)\]', line)
                    ln = len(m.group(1).split(',')) if m else 4
                    print(f'  {pc:08x}: {line.split("@")[0].strip()}')
                    pc += ln
                break


main()
