#!/bin/bash
# prepare-disk.sh <raw Mac OS X 10.1.5 disk image> : make an image usable by this VM.
# Works on an APFS clone (<name>.vm.dsk); the image you pass is not modified.
#  1. adds the display preference so Mac OS X starts at 1024x768 (set-display-pref.py)
#  2. refreshes the browser VM's disk chunks and manifest (3d-web/vms/) from the result (rechunk.py)
# macOS only (uses hdiutil and the HFS+ driver). The image must be an Apple Partition Map disk
# with one Apple_HFS partition, and the guest user must be "infinite" (see set-display-pref.py).
set -e
V="$(cd "$(dirname "$0")" && pwd)"
SRC="$1"; [ -f "$SRC" ] || { echo "usage: $0 <image.dsk>"; exit 1; }
OUT="${SRC%.dsk}.vm.dsk"
cp -c "$SRC" "$OUT" 2>/dev/null || cp "$SRC" "$OUT"
M=$(mktemp -d)
DEV=$(hdiutil attach -nomount -imagekey diskimage-class=CRawDiskImage "$OUT" 2>/dev/null | awk '/Apple_HFS/{print $1; exit}')
[ -n "$DEV" ] || { echo "no Apple_HFS partition found"; exit 1; }
trap 'umount "$M" 2>/dev/null; hdiutil detach "${DEV%s*}" >/dev/null 2>&1; rmdir "$M"' EXIT
fsck_hfs -y "$DEV" >/dev/null 2>&1 || true   # an image last used by a killed emulator is marked dirty and will not mount read-write
mount -t hfs -o nobrowse,noowners "$DEV" "$M"
python3 "$V/set-display-pref.py" "$M" 50
umount "$M"; hdiutil detach "${DEV%s*}" >/dev/null 2>&1; trap 'rmdir "$M"' EXIT
python3 "$V/rechunk.py" "$OUT"
echo "disk ready: $OUT"
