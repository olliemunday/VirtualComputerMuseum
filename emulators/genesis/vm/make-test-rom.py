#!/usr/bin/env python3
"""Writes a tiny homebrew test ROM for test-web.mjs: Mega Drive (128 KB, hand-assembled 68000), or Master System / Game Gear
(32 KB, hand-assembled Z80). No game, no third-party code.

What it does, once a frame (waits for the vertical blank): reads the pads and writes them into the backdrop colour, so the
picture's colour shows which buttons are down.
  md   pad 1 (TH high: Up Down Left Right B C = bits 0..5; TH low: A = bit 6, Start = bit 7, all active low, inverted here)
       is the 9-bit colour value v (R = v & 7, G = (v >> 3) & 7, B = v >> 6 as CRAM bits 1-3 / 5-7 / 9-11); any pad 2 button
       sets bit 8. VDP: H40 (320 wide) by default, `h32` makes it H32 (256 wide). It also starts a PSG tone (so the sound is
       not silent) and keeps a power-on counter in battery SRAM (the header's 8 KB at $200001, odd bytes: count at $200001,
       magic 'S' at $200003).
  sms  port $DC (Up Down = red, Left Right = green, button 1 / 2 = blue; 2 bits each) is the 6-bit colour; PSG tone.
  gg   the same, in the Game Gear's 12-bit CRAM (low byte = $DC pad bits). The extension decides the console, so the
       file has to be named game.sms / game.gg.

    make-test-rom.py OUT.md [h32]      Mega Drive
    make-test-rom.py OUT.sms sms       Master System
    make-test-rom.py OUT.gg gg         Game Gear
"""
import struct
import sys

kind = sys.argv[2] if len(sys.argv) > 2 else 'md'
out = sys.argv[1]


def md_rom(h32):
    size = 0x20000          # an even number of 512-byte blocks: the core strips a 512-byte header from odd ones
    rom = bytearray([0xFF] * size)
    code = bytearray()
    fix = []

    def w(*words):
        for x in words:
            code.extend(struct.pack('>H', x))

    def l(x):
        code.extend(struct.pack('>I', x))

    def branch(op, name):
        fix.append((len(code), name, op))
        code.extend(b'\0\0')

    def bra_w(name):                                       # bra.w: the loop body is longer than a byte displacement
        fix.append((len(code), name, None))
        code.extend(b'\0\0\0\0')

    labels = {}

    def label(n):
        labels[n] = len(code)

    # reset
    w(0x13FC, 0x0001); l(0x00A130F1)                      # move.b #1,$A130F1      (SRAM on)
    for reg, val in ((0, 0x04), (1, 0x44), (7, 0), (12, 0x00 if h32 else 0x81), (15, 2)):
        w(0x33FC, 0x8000 | (reg << 8) | val); l(0x00C00004)   # move.w #$80rr,$C00004  (VDP register)
    for b in (0x8A, 0x0A, 0x90):                          # PSG: channel 0 tone (latch + data), full volume
        w(0x13FC, b); l(0x00C00011)
    w(0x13FC, 0x0040); l(0x00A10009)                      # pad 1 control: TH output
    w(0x13FC, 0x0040); l(0x00A1000B)                      # pad 2 control
    # power-on counter in SRAM
    w(0x1039); l(0x00200003)                              # move.b $200003,d0
    w(0x0C00, 0x0053)                                     # cmpi.b #'S',d0
    branch(0x67, 'have')                                  # beq have
    w(0x13FC, 0x0001); l(0x00200001)                      # move.b #1,$200001
    w(0x13FC, 0x0053); l(0x00200003)                      # move.b #'S',$200003
    branch(0x60, 'loop')                                  # bra loop
    label('have')
    w(0x1039); l(0x00200001)                              # move.b $200001,d0
    w(0x5200)                                             # addq.b #1,d0
    w(0x13C0); l(0x00200001)                              # move.b d0,$200001
    label('loop')
    label('w1')
    w(0x0839, 0x0003); l(0x00C00005)                      # btst #3,$C00005   (VBLANK flag)
    branch(0x66, 'w1')                                    # bne w1   (wait for the active picture ...)
    label('w2')
    w(0x0839, 0x0003); l(0x00C00005)
    branch(0x67, 'w2')                                    # beq w2   (... then for the next vertical blank)
    w(0x13FC, 0x0040); l(0x00A10003)                      # pad 1: TH = 1
    w(0x4E71, 0x4E71)
    w(0x1039); l(0x00A10003)                              # move.b $A10003,d0
    w(0x13FC, 0x0000); l(0x00A10003)                      # TH = 0
    w(0x4E71, 0x4E71)
    w(0x1239); l(0x00A10003)                              # move.b $A10003,d1
    w(0x13FC, 0x0040); l(0x00A10005)                      # pad 2: TH = 1
    w(0x4E71, 0x4E71)
    w(0x1439); l(0x00A10005)                              # move.b $A10005,d2
    w(0x4600, 0x0240, 0x003F)                             # not.b d0 ; andi.w #$3F,d0
    w(0x4601, 0x0241, 0x0030, 0xE549)                     # not.b d1 ; andi.w #$30,d1 ; lsl.w #2,d1
    w(0x8041)                                             # or.w d1,d0
    w(0x4602, 0x0242, 0x003F)                             # not.b d2 ; andi.w #$3F,d2
    branch(0x67, 'nop2')                                  # beq nop2
    w(0x0040, 0x0100)                                     # ori.w #$100,d0
    label('nop2')
    w(0x3800, 0x0244, 0x0007, 0xE34C)                     # move.w d0,d4 ; andi.w #7,d4 ; lsl.w #1,d4
    w(0x3A00, 0x0245, 0x0038, 0xE54D, 0x8845)             # move.w d0,d5 ; andi.w #$38,d5 ; lsl.w #2,d5 ; or.w d5,d4
    w(0x0240, 0x01C0, 0xE748, 0x8840)                     # andi.w #$1C0,d0 ; lsl.w #3,d0 ; or.w d0,d4
    w(0x23FC); l(0xC0000000); l(0x00C00004)               # move.l #$C0000000,$C00004   (CRAM write at 0)
    w(0x33C4); l(0x00C00000)                              # move.w d4,$C00000
    bra_w('loop')                                         # bra.w loop
    for at, name, op in fix:
        d = labels[name] - (at + 2)                        # relative to the opcode word + 2
        if op is None:
            code[at:at + 4] = struct.pack('>Hh', 0x6000, d)
            continue
        assert -128 <= d <= 127 and d != 0 and d != -1
        code[at] = op
        code[at + 1] = d & 0xFF
    # vectors: SSP, then everything to the reset code
    start = 0x200
    vec = struct.pack('>I', 0x00FF0000) + struct.pack('>I', start) * 63
    rom[0:len(vec)] = vec
    h = bytearray(b' ' * 0x100)

    def put(off, s):
        h[off:off + len(s)] = s

    put(0x00, b'SEGA MEGA DRIVE ')
    put(0x10, b'(C)TEST 2026.NOV')
    put(0x20, b'COMPUTEUM TEST ROM')
    put(0x50, b'COMPUTEUM TEST ROM')
    put(0x80, b'GM 00000000-00')
    put(0x90, b'J')
    h[0xA0:0xB0] = struct.pack('>IIII', 0, size - 1, 0x00FF0000, 0x00FFFFFF)
    h[0xB0:0xB4] = b'RA\xF8\x20'                            # backup RAM, 8-bit on odd addresses
    h[0xB4:0xBC] = struct.pack('>II', 0x00200001, 0x00203FFF)
    put(0xF0, b'JUE')
    rom[0x100:0x200] = h
    rom[start:start + len(code)] = code
    return rom


def z80_rom(gg):
    size = 0x8000
    rom = bytearray(size)
    c = bytearray()

    def b(*xs):
        c.extend(xs)

    b(0xF3, 0xED, 0x56)                  # di ; im 1
    b(0x31, 0xF0, 0xDF)                  # ld sp,$DFF0
    for val, reg in ((0x04, 0), (0x40, 1), (0x00, 7)):   # mode 4, display on, border = sprite palette entry 0
        b(0x3E, val, 0xD3, 0xBF, 0x3E, 0x80 | reg, 0xD3, 0xBF)
    for v in (0x8A, 0x0A, 0x90):         # PSG tone 0 and volume
        b(0x3E, v, 0xD3, 0x7F)
    wait = len(c)
    b(0xDB, 0xBF, 0xB7, 0xF2, wait & 0xFF, wait >> 8)    # in a,($BF) ; or a ; jp p,wait   (frame flag, bit 7)
    b(0xDB, 0xDC, 0x2F, 0xE6, 0x3F, 0x47)                # in a,($DC) ; cpl ; and $3F ; ld b,a
    if gg:
        b(0x3E, 0x00, 0xD3, 0xBF, 0x3E, 0xC0, 0xD3, 0xBF)    # CRAM address 0 (background palette 0, 2 bytes an entry)
        b(0x78, 0xD3, 0xBE, 0x3E, 0x00, 0xD3, 0xBE)           # low byte = pad bits, high byte 0
    else:
        b(0x3E, 0x00, 0xD3, 0xBF, 0x3E, 0xC0, 0xD3, 0xBF)    # CRAM address 0 (the empty background tiles show entry 0)
        b(0x78, 0xD3, 0xBE)
    b(0xC3, wait & 0xFF, wait >> 8)                           # jp wait
    rom[0:len(c)] = c
    rom[0x7FF0:0x7FF8] = b'TMR SEGA'
    rom[0x7FFF] = 0x6C if gg else 0x4C                   # region / size code
    return rom


if kind in ('md', 'h32'):
    data = md_rom(kind == 'h32')
elif kind == 'sms':
    data = z80_rom(False)
elif kind == 'gg':
    data = z80_rom(True)
else:
    sys.exit('kind: md | h32 | sms | gg')
open(out, 'wb').write(data)
print(f'wrote {out} ({len(data)} bytes, {kind})')
