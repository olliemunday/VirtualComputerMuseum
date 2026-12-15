#!/bin/bash
# package-5150.sh : put the browser IBM PC 5150 VM (3d-web/src/vms.ts, PC_IBM5150) into 3d-web/vms/pc-ibm5150-basic/files/:
#   86box.cfg (ibmpc5150/86box.cfg) and the ROMs 86Box loads for it, from external-sources/86boxroms
#   (user-supplied: keep them on this machine, do not publish).
#   Drive A: IBM PC DOS 1.00 (Aug 1981, 160 KB single-sided), ibmpc5150/pcdos100.img (required, not in git),
#   chunked into 3d-web/vms/pc-ibm5150-basic/disk/. To get the image again:
#     curl -O https://diskettes.pcjs.org/pcx86/sys/dos/ibm/1.00/PCDOS100.json
#     python3 ibmpc5150/pcjs-to-img.py PCDOS100.json ibmpc5150/pcdos100.img
set -euo pipefail
W="$(cd "$(dirname "$0")" && pwd)"; P="$(cd "$W/../../../.." && pwd)"
R="$P/external-sources/86boxroms"
D="$P/3d-web/vms/pc-ibm5150-basic/files"
mkdir -p "$D"
cp "$W/ibmpc5150/86box.cfg" "$D/86box.cfg"
cp "$R/machines/ibmpc/BIOS_IBM5150_19OCT81_5700671_U33.BIN" "$D/bios.bin"
cp "$R/machines/ibmpc/ibm-basic-1.00.rom" "$D/basic.rom"
cp "$R/video/mda/mda.rom" "$D/mda.rom"
python3 "$P/emulators/mac/vm/rechunk.py" "$W/ibmpc5150/pcdos100.img" pc-ibm5150-basic pcdos100.img
