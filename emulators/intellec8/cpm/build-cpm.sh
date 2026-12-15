#!/bin/sh
# Build the 1975 CP/M system disk for the Intellec 8 emulator.
#   PL/M-80 (FORTRAN cross compiler, built with gfortran) -> CCP.hex, BDOS.hex -> boot ROM + disk image.
# Needs: gfortran, python3. Output: cpm/build/{CCP,BDOS}.{hex,lst}, cpm/build/cpm-1975.img, rom/cpm-boot.bin
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
SRC=$HERE/../../../external-sources/cpm_plm
B=$HERE/build
mkdir -p "$B"
for f in BDOS CCP; do "$SRC/plmc.sh" "$SRC/cp:m_src/$f.PLM" "$B"; done
"$SRC/plmc.sh" "$HERE/programs/kildall.plm" "$B"
python3 "$HERE/mkboot.py"
# sample files: a text file and a tiny .COM (prints 'Z' through BDOS function 2, then warm-boots)
printf 'HELLO FROM 1975\r\n' > "$B/hello.txt"
printf '\016\002\036Z\315\006\062\303\000\000' > "$B/ztest.com"
python3 "$HERE/mkdisk.py" "$B/cpm-1975.img" --system "$B/BDOS.hex" "$B/CCP.hex" \
  --add HELLO.TXT "$B/hello.txt" --add ZTEST.COM "$B/ztest.com" --add-hex KILDALL.COM "$B/kildall.hex"
cp "$B/cpm-1975.img" "$HERE/../web/cpm-1975.img"   # served by the web page (?cpm)
