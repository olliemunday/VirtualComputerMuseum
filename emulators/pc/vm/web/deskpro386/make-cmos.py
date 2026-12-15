"""Write deskpro386.nvr: the Deskpro 386's 64-byte CMOS as Compaq's SETUP leaves it for the standard
configuration, so the BIOS does not stop with error 162 (System Options Not Set). Standard AT layout:
1.2 MB 5.25" drive A, 1.44 MB 3.5" drive B, one fixed disk (type 3, 32 MB), VGA, no coprocessor, 4 MB system board:
640 KB base + 3072 KB extended (the other 384 KB is mapped at the top of the address space, for ROM
shadowing). 86Box only models the 4 MB board: at 1 MB it still reports a 4 MB board to the BIOS, whose
memory test then fails at 100000 (201/164). The clock bytes are overwritten by 86Box's time sync."""
import sys
c = bytearray(64)
c[0x0A] = 0x26                      # 32.768 kHz time base, 1024 Hz periodic rate
c[0x0B] = 0x02                      # 24-hour, BCD, daylight saving off
c[0x0D] = 0x80                      # RAM and battery good
c[0x0E] = 0x00                      # diagnostic status: no errors
c[0x10] = (2 << 4) | 4              # drive A 1.2 MB, drive B 1.44 MB
c[0x12] = 0x30                      # fixed disk C: type 3 (615 cyl, 6 heads, 17 sectors), no D:
c[0x14] = 0x41                      # 2 diskette drives, EGA/VGA (00), no coprocessor, diskettes present
c[0x15], c[0x16] = 0x80, 0x02       # base memory 640 KB
c[0x17], c[0x18] = 0x00, 0x0C       # extended memory 3072 KB
s = sum(c[0x10:0x2E])
c[0x2E], c[0x2F] = s >> 8, s & 0xFF # checksum of 0x10..0x2D
c[0x30], c[0x31] = 0x00, 0x0C       # extended memory found by POST
c[0x32] = 0x19                      # century
open(sys.argv[1], 'wb').write(c)
