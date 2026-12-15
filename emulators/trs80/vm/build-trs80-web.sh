#!/bin/sh
# Bundles the TRS-80 Model I worker module (lkesteloot/trs80's Z80 + machine core + src/trs80-worker-entry.js) into
# 3d-web/src/vm/emulators/trs80.js. The upstream is TypeScript with no wasm and no Emscripten. Needs esbuild (brew install
# esbuild) and, once, `npm install` here for the three third-party packages upstream imports (package.json).
#   emulators/trs80/vm/build-trs80-web.sh web     bundle + install into 3d-web/src/vm/emulators/
#   emulators/trs80/vm/build-trs80-web.sh test    also run the Node smoke test (test-web.mjs; needs TRS80_ROM=<Level II ROM file>)
#
# external-sources/trs80 is not modified. Its trs80-emulator/src is copied to build/ so that the ROM modules
# (Model1Level1Rom.ts ... Model4Rom.ts, which carry Tandy's ROMs as strings) and the generated CompiledRoms.ts can be
# replaced by empty stubs: no ROM is in the bundle, the user's own comes from the VM's files (see README.md). The other
# upstream packages (z80-base, z80-emulator, z80-logger, z80-disasm, z80-inst, trs80-base) are used from where they are; trs80-emulator-web
# (the DOM UI) is not used at all.
set -e
here=$(cd "$(dirname "$0")" && pwd)
dest="$here/../../../3d-web/src/vm/emulators"
up="$here/../../../external-sources/trs80/packages"
cd "$here"
mode=${1:-web}
[ -d "$up/trs80-emulator/src" ] || { echo "external-sources/trs80 is missing" >&2; exit 1; }
[ -d node_modules/fflate ] || npm install --no-audit --no-fund --loglevel=error
mkdir -p build "$dest"

# The core of trs80-emulator, minus tests, with the ROMs stubbed out.
rm -rf build/trs80-emulator
mkdir -p build/trs80-emulator
for f in "$up"/trs80-emulator/src/*.ts; do
  case "$f" in *.spec.ts) ;; *) cp "$f" build/trs80-emulator/ ;; esac
done
for m in Model1Level1Rom:model1Level1Rom Model1Level2Rom:model1Level2Rom Model3Rom:model3Rom Model4Rom:model4Rom; do
  printf '// Stub: the real ROM is the user'"'"'s (emulators/trs80/vm/README.md).\nexport const %s = "";\n' "${m#*:}" > "build/trs80-emulator/${m%%:*}.ts"
done
printf '// Stub for the generated compiled-BASIC ROMs (not used).\nexport const model1CompiledRom = "";\nexport const model3CompiledRom = "";\nexport const model4CompiledRom = "";\n' > build/trs80-emulator/CompiledRoms.ts

NODE_PATH="$here/node_modules" esbuild src/trs80-worker-entry.js --bundle --format=esm --target=es2022 --platform=neutral --main-fields=module,main \
  --alias:trs80-emulator="$here/build/trs80-emulator/index.ts" \
  --alias:trs80-base="$up/trs80-base/src/index.ts" \
  --alias:z80-base="$up/z80-base/src/index.ts" \
  --alias:z80-emulator="$up/z80-emulator/src/index.ts" \
  --alias:z80-logger="$up/z80-logger/src/index.ts" \
  --alias:z80-disasm="$up/z80-disasm/src/index.ts" \
  --alias:z80-inst="$up/z80-inst/src/index.ts" \
  --loader:.ts=ts --log-level=warning --outfile=build/trs80.js
# Anything bare left in the bundle would stop the worker loading it.
if grep -nE 'from ?"[^./]|import\("[^./]|[^_]require\(' build/trs80.js | grep -v '^\s*//' | head -5 | grep .; then
  echo "trs80.js still imports a module by name" >&2
  exit 1
fi
# No Tandy ROM may be inside: Level II's startup text is the check.
if grep -q 'MEMORY SIZE' build/trs80.js; then
  echo "trs80.js contains a ROM (MEMORY SIZE found)" >&2
  exit 1
fi
cp src/trs80.d.ts build/trs80.d.ts
# vms.ts needs a wasmUrl, and the host fetches it: an empty wasm stands in (as for the BBC Micro).
printf '\000asm\001\000\000\000' > build/trs80.wasm
cp build/trs80.js build/trs80.d.ts build/trs80.wasm "$dest/"
ls -l build/trs80.js
if [ "$mode" = test ]; then
  node test-web.mjs
fi
