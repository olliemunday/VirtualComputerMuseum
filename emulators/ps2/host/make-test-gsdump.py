#!/usr/bin/env python3
"""Write a tiny synthetic PCSX2 GS dump (.gs) that needs no BIOS: zeroed GS state, NTSC 640x448 display
registers, one PATH3 IMAGE upload of a colour-bar picture into VRAM, then vsyncs. computeum-ps2 replays .gs files
through VMManager (like a disc) so this exercises GS -> Metal -> readback -> FRAME without a BIOS.

    python3 -I make-test-gsdump.py out.gs
"""
import struct
import sys

W, H = 640, 448
STATE_VERSION = 9
STATE_SIZE = 4 * 1024 * 1024 + 64 * 1024  # >= GSState::GetSaveStateSize(9); all zero except the version


def giftag(nloop, eop, flg, nreg, regs):
    lo = (nloop & 0x7FFF) | (eop << 15) | (flg << 58) | ((nreg & 0xF) << 60)
    return struct.pack("<QQ", lo, regs)


def ad(addr, value):
    return struct.pack("<QQ", value, addr)


def main(out):
    # GIF packet: A+D setup of a host->local transfer, then IMAGE data (in <=32767-qword chunks).
    pkt = bytearray()
    pkt += giftag(4, 0, 0, 1, 0xE)
    pkt += ad(0x50, (10 << 48))                 # BITBLTBUF: DBP 0, DBW 10 (640 px), DPSM PSMCT32
    pkt += ad(0x51, 0)                           # TRXPOS
    pkt += ad(0x52, W | (H << 32))               # TRXREG
    pkt += ad(0x53, 0)                           # TRXDIR host->local
    bars = [(255, 255, 255), (255, 255, 0), (0, 255, 255), (0, 255, 0), (255, 0, 255), (255, 0, 0), (0, 0, 255),
            (16, 16, 16)]
    img = bytearray()
    for y in range(H):
        row = bytearray()
        for x in range(W):
            r, g, b = bars[x * 8 // W]
            if y >= H * 3 // 4:  # bottom quarter: gradient
                r = g = b = x * 255 // (W - 1)
            row += bytes((r, g, b, 0x80))
        img += row
    qw = len(img) // 16
    off = 0
    while qw:
        n = min(qw, 32767)
        qw -= n
        pkt += giftag(n, 1 if qw == 0 else 0, 2, 0, 0)
        pkt += img[off:off + n * 16]
        off += n * 16

    regs = bytearray(8192)

    def setreg(off, val):
        struct.pack_into("<Q", regs, off, val)

    # Privileged registers, 16-byte stride (GSPrivRegSet). Values close to what the NTSC BIOS sets.
    setreg(0x00, 0x1 | (1 << 2) | (1 << 5) | (0xFF << 8))   # PMODE: EN1, CRTMD=1, MMOD=1 (ALP), ALP=0xFF
    setreg(0x10, 0x0000000740834504)                        # SMODE1 NTSC
    setreg(0x20, 0x1)                                       # SMODE2 INT=1 FFMD=0
    setreg(0x30, 0x4)                                       # SRFSH
    setreg(0x40, 0x0007F5B61F06F040)                        # SYNCH1
    setreg(0x50, 0x33A4D8)                                  # SYNCH2
    setreg(0x60, 0x00C7800601A01801)                        # SYNCV
    setreg(0x70, (10 << 9))                                 # DISPFB1: FBP 0, FBW 10, PSMCT32
    setreg(0x80, 0x001BF9FF0181927C)                        # DISPLAY1: DX 636 DY 25 MAGH 3 DW 2559 DH 447
    setreg(0x90, (10 << 9))                                 # DISPFB2
    setreg(0xA0, 0x001BF9FF0181927C)                        # DISPLAY2
    setreg(0xE0, 0x402000)                                  # BGCOLOR (dark green, shows if circuit 1 is off)

    header = struct.pack("<9I", STATE_VERSION, STATE_SIZE, 36, 0, 0, 0, 0, 36, 0)
    state = bytearray(STATE_SIZE)
    struct.pack_into("<I", state, 0, STATE_VERSION)

    with open(out, "wb") as f:
        f.write(struct.pack("<I", 0xFFFFFFFF))
        f.write(struct.pack("<I", len(header)))
        f.write(header)
        f.write(state)
        f.write(regs)
        f.write(bytes((0, 2)) + struct.pack("<I", len(pkt)) + pkt)  # Transfer, PATH3
        for i in range(4):
            f.write(bytes((1, i & 1)))  # VSync
    print("wrote", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "test.gs")
