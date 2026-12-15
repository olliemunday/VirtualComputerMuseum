#!/usr/bin/env python3
"""Assemble the 1975 CP/M boot loader (hand-written 8080, mini assembler) -> ../rom/cpm-boot.bin

The loader lives in ROM at 0000h (BDOS does `GO TO BOOT` = jump 0 on reset / permanent error).
It homes drive 0, then reads the two system tracks (physical tracks 0-1, 26 sectors each, natural
sector order) into memory at 2900h (CCP) .. 4300h, and jumps to 2900h.

The controller DMAs a 131-byte area (track, sector, mark, 128 data bytes); the header sits 3 bytes
before the data, so sectors are loaded top-down: each header lands in the not-yet-loaded sector below.
"""
import sys, os

CCP = 0x2900
DISK_OUT = 0x7F      # DOU/DIN
DMAL, DMAH = 0x7D, 0x7E
SECT_PER_TRACK = 26
TOP = CCP + (2 * SECT_PER_TRACK - 1) * 128   # data address of the last system sector

prog = []   # (kind, ...)
def op(*b): prog.append(('b', bytes(b)))
def lab(n): prog.append(('l', n))
def j(opc, n): prog.append(('j', opc, n))

op(0x31, 0x00, 0x01)                 # LXI SP,0100h
op(0x3E, 0x08); op(0xD3, DISK_OUT)   # MVI A,SDK(disk 0); OUT DOU
lab('home')
op(0xDB, DISK_OUT); op(0xE6, 0x04)   # IN DIN; ANI TZF
j(0xC2, 'homed')                     # JNZ homed
op(0x3E, 0x02); op(0xD3, DISK_OUT)   # step out
op(0xAF); op(0xD3, DISK_OUT)         # XRA A; OUT DOU
j(0xC3, 'home')
lab('homed')
for v in (0x04, 0x06, 0x04, 0x00):   # step in once (track 1)
    op(0x3E, v); op(0xD3, DISK_OUT)
op(0x06, 0x01)                       # MVI B,1   physical track
op(0x0E, SECT_PER_TRACK)             # MVI C,26  sector
op(0x21, TOP & 0xFF, TOP >> 8)       # LXI H,TOP data address
lab('read')
op(0x2B, 0x2B, 0x2B)                 # DCX H x3 -> header
op(0x70)                             # MOV M,B   track
op(0x23); op(0x71)                   # INX H; MOV M,C   sector
op(0x23); op(0x36, 0xFB)             # INX H; MVI M,0FBh  non-deleted data
op(0x2B, 0x2B)                       # DCX H x2 -> header
op(0x7C); op(0xD3, DMAH)             # MOV A,H; OUT DMAH
op(0x7D); op(0xD3, DMAL)             # MOV A,L; OUT DMAL
op(0x3E, 0x40); op(0xD3, DISK_OUT)   # RDS
lab('wait')
op(0xDB, DISK_OUT); op(0xE6, 0xF9)   # IN; ANI (HUL|DCE|ICE|TER|IOF|FIF)
j(0xCA, 'wait')                      # JZ wait
op(0xDB, DISK_OUT); op(0xE6, 0xF1)   # errors or inoperative?
j(0xC2, 'fail')
op(0x11, 0x83, 0xFF)                 # LXI D,-125  (hdr -> next data address = hdr+3-128)
op(0x19)                             # DAD D
op(0x0D)                             # DCR C
j(0xC2, 'read')
op(0x78); op(0xB7)                   # MOV A,B; ORA A
j(0xCA, 'done')
op(0x3E, 0x02); op(0xD3, DISK_OUT)   # step out to track 0
op(0xAF); op(0xD3, DISK_OUT)
op(0x06, 0x00)                       # MVI B,0
op(0x0E, SECT_PER_TRACK)             # MVI C,26
j(0xC3, 'read')
lab('done')
j(0xC3, 'ccp')
lab('fail')
op(0x76)                             # HLT

# two-pass assemble
def size(i):
    k = i[0]
    return len(i[1]) if k == 'b' else 3 if k == 'j' else 0
labels, pc = {'ccp': CCP}, 0
for i in prog:
    if i[0] == 'l': labels[i[1]] = pc
    pc += size(i)
out = bytearray()
for i in prog:
    if i[0] == 'b': out += i[1]
    elif i[0] == 'j':
        a = labels[i[2]]; out += bytes([i[1], a & 0xFF, a >> 8])
assert len(out) <= 0x7C, len(out)    # BDOS owns 7Dh.. (disk buffer area)
dst = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..', 'rom', 'cpm-boot.bin')
open(dst, 'wb').write(out)
print(f'{dst}: {len(out)} bytes')
