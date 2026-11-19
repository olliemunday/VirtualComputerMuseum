#!/usr/bin/env python3
"""Writes a tiny Dreamcast test program, a hand-assembled SH4 ELF (no toolchain, no SDK, no copyrighted code).

    python3 make-test-elf.py [out.elf]      (default: build/test-pattern.elf)

Flycast's HLE BIOS (reios) loads an .elf to 0x8C010000 and jumps there. The program sets up a 640x480 32-bit
framebuffer at VRAM offset 0 (FB_R_CTRL, FB_R_SOF1, FB_R_SIZE, and VO_CONTROL to unblank the video), then fills
it with a colour gradient forever, shifting the gradient a little every pass. Flycast sees the CPU writing to
the displayed framebuffer and shows it (Renderer_if.cpp rend_vblank: "Direct framebuffer write detected"), so
the picture moving proves that the SH4 interpreter runs and the GLES renderer draws.
"""
import struct
import sys

BASE = 0x8C010000


class Asm:
    def __init__(self):
        self.code = []      # (kind, args)
        self.labels = {}
        self.lits = []      # literal values, in pool order

    def here(self):
        return len(self.code) * 2

    def label(self, name):
        self.labels[name] = self.here()

    def op(self, word):
        self.code.append(("op", word))

    def movl(self, n, value):  # mov.l @(disp,PC),Rn from the literal pool
        if value not in self.lits:
            self.lits.append(value)
        self.code.append(("movl", (n, value)))

    def bf(self, name):
        self.code.append(("bf", name))

    def bra(self, name):
        self.code.append(("bra", name))

    def assemble(self):
        size = len(self.code) * 2
        pool = (size + 3) & ~3
        lit_addr = {v: pool + 4 * i for i, v in enumerate(self.lits)}
        out = bytearray()
        for i, (kind, a) in enumerate(self.code):
            pc = i * 2
            if kind == "op":
                w = a
            elif kind == "movl":
                n, v = a
                disp = (lit_addr[v] - ((pc & ~3) + 4)) // 4
                assert 0 <= disp <= 255
                w = 0xD000 | (n << 8) | disp
            elif kind == "bf":
                disp = (self.labels[a] - (pc + 4)) // 2
                assert -128 <= disp <= 127
                w = 0x8B00 | (disp & 0xFF)
            elif kind == "bra":
                disp = (self.labels[a] - (pc + 4)) // 2
                assert -2048 <= disp <= 2047
                w = 0xA000 | (disp & 0xFFF)
            out += struct.pack("<H", w)
        while len(out) < pool:
            out += struct.pack("<H", 0x0009)  # nop
        for v in self.lits:
            out += struct.pack("<I", v)
        return bytes(out)


def mov_store(n, m):  # mov.l Rm,@Rn
    return 0x2002 | (n << 8) | (m << 4)


def add_imm(n, imm):  # add #imm,Rn
    return 0x7000 | (n << 8) | (imm & 0xFF)


def add(n, m):  # add Rm,Rn
    return 0x300C | (n << 8) | (m << 4)


def mov(n, m):  # mov Rm,Rn
    return 0x6003 | (n << 8) | (m << 4)


def dt(n):
    return 0x4010 | (n << 8)


NOP = 0x0009

a = Asm()
# PVR registers (P2, uncached)
for reg, value in (
    (0xA05F8044, 0x0000000D),        # FB_R_CTRL: enable, 32-bit (fb_depth 3)
    (0xA05F8050, 0x00000000),        # FB_R_SOF1: VRAM offset 0
    (0xA05F805C, (1 << 20) | (479 << 10) | 639),  # FB_R_SIZE: modulus 1, 480 lines, 640 words
    (0xA05F80E8, 0x00000000),        # VO_CONTROL: unblank (reset value 0x108 has blank_video set)
):
    a.movl(0, reg)
    a.movl(1, value)
    a.op(mov_store(0, 1))
a.movl(5, 0)                         # r5: gradient start, moves every pass
a.movl(6, 0x00000301)                # r6: per-pixel step (green/blue ramps)
a.movl(7, 0x00040000)                # r7: per-pass step (red)
a.label("outer")
a.movl(1, 0xA5000000)                # r1: framebuffer (VRAM 32-bit path, P2)
a.movl(3, 640 * 480)                 # r3: pixels
a.op(mov(2, 5))                      # r2 = r5
a.label("inner")
a.op(mov_store(1, 2))                # *r1 = r2
a.op(add_imm(1, 4))                  # r1 += 4
a.op(add(2, 6))                      # r2 += r6
a.op(dt(3))                          # --r3, T = (r3 == 0)
a.bf("inner")
a.op(add(5, 7))                      # r5 += r7
a.bra("outer")
a.op(NOP)                            # delay slot
code = a.assemble()

# ELF32, little-endian, EM_SH (42), one PT_LOAD at 0x8C010000; one null section header so libelf accepts it.
EHDR, PHDR, SHDR = 52, 32, 40
code_off = EHDR + PHDR
sh_off = code_off + len(code)
sh_off = (sh_off + 3) & ~3
ehdr = b"\x7fELF" + bytes([1, 1, 1, 0]) + bytes(8)
ehdr += struct.pack("<HHIIIIIHHHHHH", 2, 42, 1, BASE, EHDR, sh_off, 0, EHDR, PHDR, 1, SHDR, 1, 0)
phdr = struct.pack("<IIIIIIII", 1, code_off, BASE, BASE, len(code), len(code), 7, 4)
body = ehdr + phdr + code
body += bytes(sh_off - len(body)) + bytes(SHDR)

out = sys.argv[1] if len(sys.argv) > 1 else "build/test-pattern.elf"
with open(out, "wb") as f:
    f.write(body)
print(f"wrote {out}: {len(code)} bytes of SH4 code at 0x{BASE:08X}")
