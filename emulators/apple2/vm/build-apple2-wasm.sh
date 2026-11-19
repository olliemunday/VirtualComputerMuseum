#!/bin/sh
# Builds apple2.wasm (AppleWin-rs's emulation crates, wasm32-unknown-unknown) and installs it with its JS module
# into 3d-web/src/vm/emulators/. Needs: rustup target add wasm32-unknown-unknown. No Emscripten, no wasm-bindgen.
#   emulators/apple2/vm/build-apple2-wasm.sh         build + install
#   emulators/apple2/vm/build-apple2-wasm.sh test    also run the unit tests and the Node smoke test
set -e
here=$(cd "$(dirname "$0")" && pwd)
dest="$here/../../../3d-web/src/vm/emulators"
cd "$here"
cargo build --release --target wasm32-unknown-unknown
mkdir -p build "$dest"
cp target/wasm32-unknown-unknown/release/apple2_web.wasm build/apple2.wasm
cp src/apple2.js src/apple2.d.ts build/
cp build/apple2.wasm build/apple2.js build/apple2.d.ts "$dest/"
ls -l build/apple2.wasm
if [ "$1" = test ]; then
  cargo test
  node test-web.mjs
fi
