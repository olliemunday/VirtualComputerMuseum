#!/bin/bash
# package.sh : put the browser PC VM (3d-web/src/vms.ts, PC_P166_WIN95) into 3d-web/vms/pc-p166-win95/:
#   files/86box.cfg             this folder's 86box.cfg (the p166-bench golden config, disk as disks/win95.img)
#   files/ms5119_451pg.nvr      the golden CMOS/NVRAM (BIOS set up for the disk)
#   files/MS-5120.BIN, files/stealth64v_2001.bin   the two ROMs the machine needs, from external-sources/86boxroms
#                               (user-supplied: keep them on this machine, do not publish)
#   disk/manifest.json + disk/chunks/   the golden win95.vhd as a raw image (converted in ./build/), chunked
# The golden VM is only read. Safe to re-run (only changed chunks are written).
set -euo pipefail
W="$(cd "$(dirname "$0")" && pwd)"; P="$(cd "$W/../../../.." && pwd)"
G="$P/emulators/pc/vm/p166-bench/golden"
R="$P/external-sources/86boxroms"
D="$P/3d-web/vms/pc-p166-win95"
mkdir -p "$D/files" "$W/build"
cp "$W/86box.cfg" "$D/files/86box.cfg"
cp "$G/nvr/ms5119_451pg.nvr" "$D/files/ms5119_451pg.nvr"
cp "$R/machines/ms5119/MS-5120.BIN" "$D/files/MS-5120.BIN"
cp "$R/video/s3/Diamond Stealth64 Video 2001 (S3 Trio64V+ PCI).bin" "$D/files/stealth64v_2001.bin"
python3 "$W/vhd-to-raw.py" "$G/win95.vhd" "$W/build/win95.img"
python3 "$P/emulators/mac/vm/rechunk.py" "$W/build/win95.img" pc-p166-win95 win95.img
