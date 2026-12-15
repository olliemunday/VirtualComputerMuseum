#!/bin/sh
# Builds sgi.wasm (IRIS, the SGI emulator, as wasm32-wasip1-threads, interpreter only) and its worker module sgi.js.
# Needs: rustup (rust-toolchain.toml pins nightly and the wasm32-wasip1-threads target). No Emscripten.
#   emulators/sgi/vm/build-sgi-wasm.sh              apply the upstream patch if needed, build into build/
#   emulators/sgi/vm/build-sgi-wasm.sh web          the same, then install sgi.wasm, sgi.js, sgi.d.ts into 3d-web/src/vm/emulators/
#   emulators/sgi/vm/build-sgi-wasm.sh export-patch rewrite iris-wasm.patch from the working tree of external-sources/iris
#                                                   (our changes to upstream, new files included; the upstream repo is never committed)
# Built without IRIS's `embedded-proms` feature: the user's PROM (3d-web/vms/sgi-indigo2/files/prom.bin) is not in the wasm.
set -e
here=$(cd "$(dirname "$0")" && pwd)
iris="$here/../../../external-sources/iris"
dest="$here/../../../3d-web/src/vm/emulators"
patch="$here/iris-wasm.patch"
base=004eeb3ef3d7aae312c77a23a4626cbfacd0d95e

if [ "$1" = export-patch ]; then
  idx=$(mktemp -u)
  GIT_INDEX_FILE=$idx git -C "$iris" read-tree HEAD
  GIT_INDEX_FILE=$idx git -C "$iris" add -A
  GIT_INDEX_FILE=$idx git -C "$iris" diff --cached --binary HEAD > "$patch"
  rm -f "$idx"
  ls -l "$patch"
  exit 0
fi

# The patch applies to a clean checkout of the pinned commit; a tree that already has it (a reversed apply fits) is left alone.
if [ "$(git -C "$iris" rev-parse HEAD)" != "$base" ]; then
  echo "note: external-sources/iris is not at $base; the patch may not apply" >&2
fi
if git -C "$iris" apply --check --reverse "$patch" 2>/dev/null; then
  echo "iris-wasm.patch already applied"
else
  git -C "$iris" apply "$patch"
  echo "applied iris-wasm.patch"
fi

cd "$here"
cargo build --release
mkdir -p build "$dest"
cp "${CARGO_TARGET_DIR:-target}/wasm32-wasip1-threads/release/sgi_web.wasm" build/sgi.wasm
cp src/sgi.js src/sgi.d.ts build/
ls -l build/sgi.wasm
if [ "$1" = web ]; then
  cp build/sgi.wasm build/sgi.js build/sgi.d.ts "$dest/"
  echo "installed into $dest"
fi
