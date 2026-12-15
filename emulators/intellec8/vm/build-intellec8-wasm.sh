#!/bin/sh
# Build the Intellec 8/80 emulator to wasm32 and install it next to the web page.
# `web`: also install it (and the CP/M system disk) into 3d-web for the museum's Intellec 8.
set -e
cd "$(dirname "$0")/.."
cargo build --release --target wasm32-unknown-unknown
cp target/wasm32-unknown-unknown/release/intellec8.wasm web/intellec8.wasm
ls -l web/intellec8.wasm
if [ "$1" = "web" ]; then
  cp web/intellec8.wasm ../../3d-web/src/vm/emulators/intellec8.wasm
  mkdir -p ../../3d-web/vms/intellec8
  cp web/cpm-1975.img ../../3d-web/vms/intellec8/cpm-1975.img
  echo "installed into 3d-web"
fi
