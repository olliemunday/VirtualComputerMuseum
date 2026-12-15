#!/bin/sh
# Bundles the BBC Micro worker module (jsbeeb's core + src/bbc-worker-entry.js) into 3d-web/src/vm/emulators/bbc.js.
# jsbeeb is JavaScript: there is no wasm and no Emscripten. Needs esbuild (brew install esbuild).
#   emulators/bbc/vm/build-bbc-web.sh web     bundle + install into 3d-web/src/vm/emulators/
#   emulators/bbc/vm/build-bbc-web.sh test    also run the Node smoke test (test-web.mjs)
# The bundle is self-contained (jsbeeb's Node-only imports are aliased to src/node-shims.js and src/pako-stub.js).
set -e
here=$(cd "$(dirname "$0")" && pwd)
dest="$here/../../../3d-web/src/vm/emulators"
cd "$here"
mode=${1:-web}
mkdir -p build "$dest"
esbuild src/bbc-worker-entry.js --bundle --format=esm --target=es2022 --platform=neutral --main-fields=module,main \
  --alias:fs=./src/node-shims.js --alias:path=./src/node-shims.js --alias:url=./src/node-shims.js \
  --alias:pako=./src/pako-stub.js \
  --loader:.ts=ts --log-level=warning --outfile=build/bbc.js
# Anything bare left in the bundle would stop the worker loading it.
if grep -nE 'from ?"[^./]|import\("[^./]|require\(' build/bbc.js | grep -v '^\s*//' | head -5 | grep .; then
  echo "bbc.js still imports a module by name" >&2
  exit 1
fi
cp src/bbc.d.ts build/bbc.d.ts
# vms.ts needs a wasmUrl, and the host fetches it: an empty wasm stands in (as for the Alto).
printf '\000asm\001\000\000\000' > build/bbc.wasm
cp build/bbc.js build/bbc.d.ts build/bbc.wasm "$dest/"
ls -l build/bbc.js
if [ "$mode" = test ]; then
  node test-web.mjs
fi
