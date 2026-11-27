#!/bin/bash
# usage: boot.sh RUNDIR  (fresh overlay + copied nor; never writes the device dir)
D="/Volumes/Extreme Pro/Projects/Virtual iMac/devices/n90ap-8C148-gl"
Q=$HOME/Developer/qemu-ios/build-w1-native/qemu-system-arm
P=$(cd "$(dirname "$0")" && pwd)/libumtrace.dylib
R=$1; shift; mkdir -p $R/overlay $R/prof; [ -f $R/nor.bin ] || cp "$D/nor.bin" $R/nor.bin; cd $R
exec "$Q" -M "iPhone-4,kboot=$D/kboot.bin,nand=$D/nand,nand-overlay=$R/overlay,nor-rw=$R/nor.bin" \
  -no-reboot -display none -audio driver=none -serial file:$R/serial.log -qmp unix:qmp.sock,server,nowait \
  -plugin $P,dir=$R/prof "$@"
