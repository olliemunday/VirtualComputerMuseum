#!/usr/bin/env python3
"""Writes a tiny homebrew SNES test ROM (128 KB LoROM, hand-assembled 65816; no game, no third-party code) for test-web.mjs.

What it does, every frame in vblank: reads both pads (auto joypad read) and writes them into the backdrop colour (CGRAM
entry 0), so the picture's colour shows which buttons are down:
    low  byte  = JOY1H  (pad 1: B Y Select Start Up Down Left Right)
    high byte  = (JOY1L >> 4) | ((JOY2L >> 1) & 0x70)   (pad 1: A X L R in bits 3..0; pad 2: A X L in bits 6..4)
It also keeps a power-on counter in battery SRAM ($70:0000, magic 'S' at $70:0001), the way the NES test ROM does.
No sound program is uploaded to the APU, so the output is silent (the test checks the audio cadence, not the level).

    make-test-rom.py OUT.sfc [hires]     hires: also sets pseudo-hires + interlace ($2133 = 9), so the core draws 512 x 448
"""
import sys

HIRES = len(sys.argv) > 2 and sys.argv[2] == 'hires'   # make-test-rom.py OUT.sfc hires: 512 x 448 frames
ROM_SIZE = 0x20000   # 128 KB: the core rejects a header size below 7 (2^7 KB)
rom = bytearray([0xFF] * ROM_SIZE)

code = bytearray()
labels = {}
fix = []


def b(*xs):
    code.extend(xs)


def label(name):
    labels[name] = len(code)


def branch(op, name):
    code.append(op)
    fix.append((len(code), name))
    code.append(0)


# reset: native mode, 8-bit registers
b(0x78)              # SEI
b(0x18)              # CLC
b(0xFB)              # XCE
b(0xE2, 0x30)        # SEP #$30
b(0xA9, 0x8F); b(0x8D, 0x00, 0x21)   # LDA #$8F, STA $2100  force blank
b(0xA9, 0x00); b(0x8D, 0x05, 0x21)   # BG mode 0
b(0x8D, 0x2C, 0x21)                  # STA $212C  no layers on main screen
b(0x8D, 0x2D, 0x21)                  # STA $212D  none on sub screen
b(0x8D, 0x00, 0x42)                  # STA $4200  no NMI, no auto joypad yet
# battery: count power-ons
b(0xAF, 0x01, 0x00, 0x70)            # LDA $700001
b(0xC9, 0x53)                        # CMP #'S'
branch(0xF0, 'have')                 # BEQ have
b(0xA9, 0x53); b(0x8F, 0x01, 0x00, 0x70)   # LDA #'S', STA $700001
b(0xA9, 0x00); b(0x8F, 0x00, 0x00, 0x70)   # LDA #0,   STA $700000
label('have')
b(0xAF, 0x00, 0x00, 0x70)            # LDA $700000
b(0x1A)                              # INC A
b(0x8F, 0x00, 0x00, 0x70)            # STA $700000
if HIRES:
    b(0xA9, 0x09); b(0x8D, 0x33, 0x21)   # LDA #$09, STA $2133  pseudo-hires + interlace: 512 x 448 frames
b(0xA9, 0x01); b(0x8D, 0x00, 0x42)   # LDA #1, STA $4200  auto joypad read on
b(0xA9, 0x0F); b(0x8D, 0x00, 0x21)   # LDA #$0F, STA $2100  screen on

label('frame')
label('wait_vblank')
b(0xAD, 0x12, 0x42); branch(0x10, 'wait_vblank')       # LDA $4212, BPL: wait for vblank
label('wait_joy')
b(0xAD, 0x12, 0x42); b(0x29, 0x01); branch(0xD0, 'wait_joy')   # wait for the auto read to finish
b(0x9C, 0x21, 0x21)                  # STZ $2121  CGRAM address 0
b(0xAD, 0x19, 0x42); b(0x8D, 0x22, 0x21)   # LDA $4219 (JOY1H), STA $2122  low byte
b(0xAD, 0x18, 0x42)                  # LDA $4218 (JOY1L)
b(0x4A, 0x4A, 0x4A, 0x4A)            # LSR x4
b(0x85, 0x00)                        # STA $00
b(0xAD, 0x1A, 0x42)                  # LDA $421A (JOY2L)
b(0x4A)                              # LSR
b(0x29, 0x70)                        # AND #$70
b(0x05, 0x00)                        # ORA $00
b(0x8D, 0x22, 0x21)                  # STA $2122  high byte
label('wait_end')
b(0xAD, 0x12, 0x42); branch(0x30, 'wait_end')          # LDA $4212, BMI: wait for vblank to end
branch(0x80, 'frame')                # BRA frame
label('nmi')
b(0x40)                              # RTI

for pos, name in fix:
    off = labels[name] - pos - 1
    assert -128 <= off < 128, name
    code[pos] = off & 0xFF

base = 0x8000
rom[0:len(code)] = code

# header at $7FC0 (LoROM)
rom[0x7FC0:0x7FD5] = b'COMPUTEUM TEST ROM    '[:21]
rom[0x7FD5] = 0x20       # LoROM, slow
rom[0x7FD6] = 0x02       # ROM + RAM + battery
rom[0x7FD7] = 0x07       # 128 KB
rom[0x7FD8] = 0x03       # 8 KB SRAM
rom[0x7FD9] = 0x01       # USA (NTSC)
rom[0x7FDA] = 0x33
rom[0x7FDB] = 0x00
vec = {0x7FE4: 0x8000 + labels['nmi'], 0x7FE6: 0x8000 + labels['nmi'], 0x7FE8: 0x8000 + labels['nmi'],
       0x7FEA: 0x8000 + labels['nmi'], 0x7FEE: 0x8000 + labels['nmi'],
       0x7FF4: 0x8000 + labels['nmi'], 0x7FF8: 0x8000 + labels['nmi'], 0x7FFA: 0x8000 + labels['nmi'],
       0x7FFC: 0x8000, 0x7FFE: 0x8000 + labels['nmi']}
for at, v in vec.items():
    rom[at] = v & 0xFF
    rom[at + 1] = v >> 8
# checksum: with complement = ~checksum the four bytes always sum to 0x1FE
rest = sum(rom) - sum(rom[0x7FDC:0x7FE0])
chk = (rest + 0x1FE) & 0xFFFF
comp = chk ^ 0xFFFF
rom[0x7FDC:0x7FE0] = bytes([comp & 0xFF, comp >> 8, chk & 0xFF, chk >> 8])

out = sys.argv[1] if len(sys.argv) > 1 else 'test.sfc'
with open(out, 'wb') as f:
    f.write(rom)
print(f'wrote {out}: {len(rom)} bytes, {len(code)} bytes of code, checksum {chk:04x}')
