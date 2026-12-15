#!/usr/bin/env python3
"""Writes a tiny homebrew NES test ROM (NROM-128, 16 KB PRG + 8 KB CHR, battery) for test-web.mjs: no game and no
third-party code, so it can be generated anywhere. Usage: make-test-rom.py [out.nes]  (default build/test.nes).

What it does (6502 machine code, assembled below):
  reset   waits two vblanks, counts power-ons in battery RAM ($6000 = count, $6001 = 'N'), starts the pulse 1 channel
          (a steady tone), turns the picture on and the NMI on.
  NMI     reads both pads and sets the backdrop colour ($3F00): $10 | (A,B,Select,Start of pad 1) idle, $20 | (D-pad)
          while a direction is held on pad 1, $0A while A is held on pad 2.
The picture is the backdrop only, so one pixel tells the pad state, and the tone tells the sound path works.
"""
import os
import sys

# (mnemonic, operand) program; ('label', name) marks an address. Operands: int, or a label name for branches / JMP.
PROG = [
    ('label', 'reset'),
    ('SEI',), ('CLD',),
    ('LDX#', 0x40), ('STXa', 0x4017),
    ('LDX#', 0xFF), ('TXS',),
    ('INX',), ('STXa', 0x2000), ('STXa', 0x2001), ('STXa', 0x4010),
    ('label', 'vb1'), ('BITa', 0x2002), ('BPL', 'vb1'),
    ('label', 'vb2'), ('BITa', 0x2002), ('BPL', 'vb2'),
    # battery RAM: count the power-ons
    ('LDAa', 0x6001), ('CMP#', 0x4E), ('BEQ', 'have'),
    ('LDA#', 0), ('STAa', 0x6000), ('LDA#', 0x4E), ('STAa', 0x6001),
    ('label', 'have'),
    ('INCa', 0x6000),
    # pulse 1: duty 2, constant volume 15, length counter halted: a steady tone
    ('LDA#', 0x01), ('STAa', 0x4015),
    ('LDA#', 0xBF), ('STAa', 0x4000),
    ('LDA#', 0xFD), ('STAa', 0x4002),
    ('LDA#', 0x00), ('STAa', 0x4003),
    ('LDA#', 0x80), ('STAa', 0x2000),
    ('LDA#', 0x1E), ('STAa', 0x2001),
    ('label', 'spin'), ('JMP', 'spin'),

    ('label', 'nmi'),
    ('PHA',), ('TXA',), ('PHA',),
    ('LDA#', 1), ('STAa', 0x4016), ('LDA#', 0), ('STAa', 0x4016),
    ('LDX#', 8), ('label', 'r1'), ('LDAa', 0x4016), ('LSR',), ('ROLz', 0x00), ('DEX',), ('BNE', 'r1'),
    ('LDX#', 8), ('label', 'r2'), ('LDAa', 0x4017), ('LSR',), ('ROLz', 0x01), ('DEX',), ('BNE', 'r2'),
    # $00 / $01: bit 7 = A, 6 = B, 5 = Select, 4 = Start, 3 = Up, 2 = Down, 1 = Left, 0 = Right
    ('LDAz', 0x00), ('AND#', 0xF0), ('LSR',), ('LSR',), ('LSR',), ('LSR',), ('ORA#', 0x10), ('STAz', 0x02),
    ('LDAz', 0x00), ('AND#', 0x0F), ('BEQ', 'nodpad'), ('ORA#', 0x20), ('STAz', 0x02),
    ('label', 'nodpad'),
    ('LDAz', 0x01), ('BPL', 'nop2'), ('LDA#', 0x0A), ('STAz', 0x02),
    ('label', 'nop2'),
    ('BITa', 0x2002), ('LDA#', 0x3F), ('STAa', 0x2006), ('LDA#', 0x00), ('STAa', 0x2006), ('LDAz', 0x02), ('STAa', 0x2007),
    ('LDA#', 0x00), ('STAa', 0x2006), ('STAa', 0x2006), ('STAa', 0x2005), ('STAa', 0x2005),
    ('PLA',), ('TAX',), ('PLA',),
    ('RTI',),
    ('label', 'irq'), ('RTI',),
]
OPS = {  # mnemonic: (opcode, operand bytes)
    'SEI': (0x78, 0), 'CLD': (0xD8, 0), 'TXS': (0x9A, 0), 'INX': (0xE8, 0), 'DEX': (0xCA, 0), 'PHA': (0x48, 0),
    'PLA': (0x68, 0), 'TXA': (0x8A, 0), 'TAX': (0xAA, 0), 'RTI': (0x40, 0), 'LSR': (0x4A, 0),
    'LDX#': (0xA2, 1), 'LDA#': (0xA9, 1), 'CMP#': (0xC9, 1), 'AND#': (0x29, 1), 'ORA#': (0x09, 1),
    'LDAz': (0xA5, 1), 'STAz': (0x85, 1), 'ROLz': (0x26, 1),
    'STXa': (0x8E, 2), 'STAa': (0x8D, 2), 'LDAa': (0xAD, 2), 'BITa': (0x2C, 2), 'INCa': (0xEE, 2), 'JMP': (0x4C, 2),
    'BPL': (0x10, 'rel'), 'BEQ': (0xF0, 'rel'), 'BNE': (0xD0, 'rel'),
}
ORG = 0xC000  # 16 KB of PRG is mirrored at $8000 and $C000


def assemble():
    labels, pc = {}, ORG
    for item in PROG:  # pass 1: addresses
        if item[0] == 'label':
            labels[item[1]] = pc
        else:
            op = OPS[item[0]]
            pc += 1 + (1 if op[1] == 'rel' else op[1])
    out, pc = bytearray(), ORG
    for item in PROG:  # pass 2: bytes
        if item[0] == 'label':
            continue
        opcode, size = OPS[item[0]]
        out.append(opcode)
        pc += 1 + (1 if size == 'rel' else size)
        if size == 'rel':
            out.append((labels[item[1]] - pc) & 0xFF)
        elif size == 1:
            out.append(item[1])
        elif size == 2:
            v = labels[item[1]] if isinstance(item[1], str) else item[1]
            out += bytes((v & 0xFF, v >> 8))
    return bytes(out), labels


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'build', 'test.nes')
    code, labels = assemble()
    prg = bytearray(16384)
    prg[:len(code)] = code
    for vec, name in ((0x3FFA, 'nmi'), (0x3FFC, 'reset'), (0x3FFE, 'irq')):
        prg[vec] = labels[name] & 0xFF
        prg[vec + 1] = labels[name] >> 8
    header = bytes([0x4E, 0x45, 0x53, 0x1A, 1, 1, 0x02, 0, 0, 0, 0, 0, 0, 0, 0, 0])  # 1 x 16 KB PRG, 1 x 8 KB CHR, battery
    os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
    with open(out, 'wb') as f:
        f.write(header + prg + bytes(8192))
    print(f'wrote {out} ({len(code)} bytes of code)')


main()
