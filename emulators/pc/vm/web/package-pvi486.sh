#!/bin/bash
# package-pvi486.sh : put the browser ASUS PVI-486SP3 VM (3d-web/src/vms.ts, PC_PVI486_WIN95) into
# 3d-web/vms/pc-pvi486-win95/:
#   files/86box.cfg             pvi486/86box.cfg (486sp3c, DX4-100, 32 MB, GD5428 VLB, SB16, disk as disks/win95.img;
#                               dynarec off: the browser build's JIT hangs this 486 after the BIOS summary screen)
#   files/486sp3c.nvr           pvi486/486sp3c.nvr: CMOS with setup saved and the primary master in LBA mode
#   files/SI4I0306.AWD, files/speedstar_pro_vlb_v304.bin   the board and video BIOS, from external-sources/86boxroms
#                               (user-supplied: keep them on this machine, do not publish)
#   disk/manifest.json + disk/chunks/   a copy of the P166 VM's raw win95.img (build/, from package.sh) with the
#                               MBR partition type changed from 0x0C (FAT32-LBA) to 0x0B (FAT32-CHS): this 1996
#                               Award BIOS has no INT 13h extensions, and with 0x0C the boot stops at "Disk I/O error".
# The P166 image is only read; the patched copy is build-pvi486/win95.img. Safe to re-run (only changed chunks are written).
set -euo pipefail
W="$(cd "$(dirname "$0")" && pwd)"; P="$(cd "$W/../../../.." && pwd)"
R="$P/external-sources/86boxroms"
D="$P/3d-web/vms/pc-pvi486-win95"
[ -f "$W/build/win95.img" ] || { echo "no $W/build/win95.img: run package.sh first" >&2; exit 1; }
mkdir -p "$D/files" "$W/build-pvi486"
cp "$W/pvi486/86box.cfg" "$D/files/86box.cfg"
cp "$W/pvi486/486sp3c.nvr" "$D/files/486sp3c.nvr"
cp "$R/machines/486sp3c/SI4I0306.AWD" "$D/files/SI4I0306.AWD"
cp "$R/video/cirruslogic/Diamond SpeedStar PRO VLB v3.04.bin" "$D/files/speedstar_pro_vlb_v304.bin"
cp "$W/build/win95.img" "$W/build-pvi486/win95.img"
python3 - "$W/build-pvi486/win95.img" <<'EOF'
import sys
with open(sys.argv[1], "r+b") as f:
    f.seek(0x1C2); t = f.read(1)[0]
    if t != 0x0C: sys.exit(f"partition type at 0x1C2 is 0x{t:02X}, expected 0x0C")
    f.seek(0x1C2); f.write(b"\x0b")
print("partition type 0x0C -> 0x0B")
EOF
python3 "$P/emulators/mac/vm/rechunk.py" "$W/build-pvi486/win95.img" pc-pvi486-win95 win95.img
