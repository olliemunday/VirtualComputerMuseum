#!/bin/sh
# Builds the armv7 guest test programs (iOS 5.0 target = LC_UNIXTHREAD, which iOS 4's dyld needs)
# against a stub libSystem.tbd, into <out>/usr/local/bin (pass the --overlay dir).
set -e
here=$(cd "$(dirname "$0")" && pwd)
out=${1:?usage: build.sh <overlay dir>}/usr/local/bin
mkdir -p "$out"
for t in forktest notifytest dispatchtest launch2 cfmachporttest mallocstress kqdispatchtest nettest threadstate pthreadstress psemtest xattrtest; do
  xcrun clang -target armv7-apple-ios5.0 -isysroot /dev/null -nostdlib -mno-thumb -O1 -w \
    "$here/$t.c" "$here/start.s" -L"$here" -lSystem -Wl,-e,start -o "$out/$t"
done
echo "built into $out"
