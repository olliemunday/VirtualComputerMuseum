#!/bin/bash
# package-deskpro386.sh : put the browser Compaq Deskpro 386 VM (3d-web/src/vms.ts, PC_DESKPRO386) into
#   3d-web/vms/pc-deskpro386/files/: 86box.cfg (deskpro386/86box.cfg) and the ROMs 86Box loads for it, from
#   external-sources/86boxroms (user-supplied: keep them on this machine, do not publish).
#   Standard configuration: 16 MHz 386, 4 MB, VGA (Compaq Color Monitor), 1.2 MB 5.25" + 1.44 MB 3.5"
#   floppy drives, Compaq BIOS 05/10/88, 32 MB fixed disk on a WD1003, serial mouse.
#   The disk (MS-DOS 4.01 + Windows 3.0, installed by hand from floppy images) is not made here: it is
#   chunked into 3d-web/vms/pc-deskpro386/disk/ with emulators/mac/vm/rechunk.py <raw image> pc-deskpro386 dos.img.
set -euo pipefail
W="$(cd "$(dirname "$0")" && pwd)"; P="$(cd "$W/../../../.." && pwd)"
R="$P/external-sources/86boxroms"
D="$P/3d-web/vms/pc-deskpro386/files"
mkdir -p "$D"
cp "$W/deskpro386/86box.cfg" "$D/86box.cfg"
cp "$R/machines/deskpro386/1988-05-10.json.bin" "$D/bios.bin"
cp "$R/video/vga/ibm_vga.bin" "$D/vga.bin"
# CMOS as Compaq SETUP leaves it for this configuration (deskpro386/make-cmos.py), so POST passes without error 162.
cp "$W/deskpro386/deskpro386.nvr" "$D/deskpro386.nvr"
