#!/bin/bash
# Builds Nestopia's core (external-sources/nestopia/source/core, commit 7b5c87d, GPL-2.0) to WebAssembly in the
# `nes-wasm-build` Docker container (created from the `buildqemu` image, Emscripten 3.1.50, if missing), linked with
# emulators/nes/vm/src/nes_core.cpp (the C interface on Nestopia's API) and nes_web.cpp (the workerApi frontend). None of
# Nestopia's frontends (SDL, GTK, Unix UE, Win32) is used, and the upstream tree is mounted read-only: nothing in it changes.
# Incremental: the core's ~440 files are compiled once into build/obj (again only when the flags below change).
#
#   build-nes-wasm.sh web        Browser build for 3d-web's emulator worker: build/web/nes.{js,wasm}, installed into
#                                3d-web/src/vm/emulators/ (3d-web/src/vms.ts NES_GAME). Also puts Nestopia's image
#                                database next to the user's ROM (3d-web/vms/nes/files/NstDatabase.xml, gitignored).
#   build-nes-wasm.sh websmoke   The same, loadable by Node, for test-web.mjs (stub workerApi): build/websmoke/.
#
# Env: JOBS (default 12), EXTRA_LDFLAGS (e.g. --profiling-funcs).
set -euo pipefail

TARGET=${1:-web}
P="$(cd "$(dirname "$0")/../../.." && pwd)"
N="$P/external-sources/nestopia"
OUT="$P/emulators/nes/vm/build"
C=nes-wasm-build
IMAGE=buildqemu
JOBS=${JOBS:-12}

case $TARGET in
    web)      ENV=worker ;;
    websmoke) ENV=node ;;
    *) echo "unknown target: $TARGET" >&2; exit 1 ;;
esac
[ -f "$N/source/core/api/NstApiMachine.hpp" ] || { echo "external-sources/nestopia is missing" >&2; exit 1; }

# (Re)create the container if its bind mounts do not point here.
docker inspect -f '{{range .Mounts}}{{.Source}}{{"\n"}}{{end}}' $C 2>/dev/null | grep -qxF "$P/emulators/nes" \
    || docker rm -f $C >/dev/null 2>&1 || true
if ! docker ps --format '{{.Names}}' | grep -qx $C; then
    docker rm -f $C >/dev/null 2>&1 || true
    docker run -d --name $C -v "$N:/nestopia:ro" -v "$P/emulators/nes:/nes" \
        --entrypoint sleep "$IMAGE" infinity >/dev/null
fi

# The image sets CFLAGS/CXXFLAGS/LDFLAGS (pthread, ASYNCIFY, mimalloc) for other projects: drop them.
U="unset CFLAGS CXXFLAGS LDFLAGS MAKEFLAGS;"

# Compile flags.
#  -fwasm-exceptions   the core reports errors with C++ exceptions inside (Emscripten's default would abort on a throw).
#  -flto               the core is one big program of small files: link-time inlining across them (the CPU/PPU/APU loops).
#  -msimd128           lets the compiler vectorize the video renderer's loops.
#  NST_NO_ZLIB         zlib is only for save states and the rewinder, which this port does not offer.
#  NST_NO_HQ2X/SCALEX/2XSAI/XBR  the video filters (the page scales the picture itself); NTSC filter stays in the core.
CXX="-O3 -flto -fwasm-exceptions -msimd128 -std=gnu++14 -DNDEBUG -DNST_NO_ZLIB -DNST_NO_HQ2X -DNST_NO_SCALEX -DNST_NO_2XSAI -DNST_NO_XBR -I/nestopia/source/core -I/nes/vm/src"

# The core: every .cpp of source/core (api, board, input, vssystem too), one object each, in parallel. -w: upstream's warnings.
# NstVideoFilterxBR.cpp is left out: unlike the other three filters it is not guarded by NST_NO_XBR upstream and does not
# compile with it defined.
docker exec $C bash -lc "$U mkdir -p /nes/vm/build/obj /nes/vm/build/$TARGET && cd /nes/vm/build/obj && \
  echo '$CXX' > flags.new && { cmp -s flags.new flags.txt || { rm -f *.o; cp flags.new flags.txt; }; } && \
  find /nestopia/source/core -name '*.cpp' ! -name NstVideoFilterxBR.cpp | sort | xargs -P$JOBS -I{} bash -c ' \
    s={}; o=\$(echo \${s#/nestopia/source/core/} | tr / _).o; \
    [ -f \$o ] && [ \$o -nt \$s ] || { emcc $CXX -w -c \$s -o \$o || exit 255; }'"

# The glue (always rebuilt: two small files).
docker exec $C bash -lc "$U cd /nes/vm/build/$TARGET && \
  emcc $CXX -c /nes/vm/src/nes_core.cpp -o nes_core.o && emcc $CXX -c /nes/vm/src/nes_web.cpp -o nes_web.o"

# Link. No pthreads, no ASYNCIFY: main() blocks only in workerApi.sleep (Atomics.wait on the worker).
# NES carts are at most a few MB and the core allocates them once at load: 32 MB to start, growth allowed.
docker exec $C bash -lc "$U cd /nes/vm/build/$TARGET && rm -f nes.js nes.wasm && \
  emcc -O3 -flto -fwasm-exceptions -msimd128 -g0 -sINITIAL_MEMORY=32MB -sALLOW_MEMORY_GROWTH=1 -sSTACK_SIZE=1MB \
    -sWASM_BIGINT=1 -sENVIRONMENT=$ENV -sMODULARIZE=1 -sEXPORT_ES6=1 -sEXPORT_NAME=emulator -sEXIT_RUNTIME=1 \
    -sEXPORTED_RUNTIME_METHODS=FS,HEAPU8 ${EXTRA_LDFLAGS:-} \
    nes_core.o nes_web.o /nes/vm/build/obj/*.o -o nes.js"
echo "built $OUT/$TARGET/nes.js ($(wc -c < "$OUT/$TARGET/nes.wasm" | tr -d ' ') bytes wasm)"

if [ "$TARGET" = web ]; then
    # 3d-web imports nes.js (worker.ts) and nes.wasm (vms.ts, esbuild's file loader).
    E="$P/3d-web/src/vm/emulators"
    mkdir -p "$E"
    cp "$OUT/web/nes.js" "$OUT/web/nes.wasm" "$E/"
    echo "installed nes.{js,wasm} into 3d-web/src/vm/emulators/"
    # Nestopia's image database (corrections for known dumps); optional at run time, so a missing copy is only a warning.
    mkdir -p "$P/3d-web/vms/nes/files"
    [ -f "$P/3d-web/vms/nes/files/NstDatabase.xml" ] || cp "$N/NstDatabase.xml" "$P/3d-web/vms/nes/files/NstDatabase.xml"
    [ -f "$P/3d-web/vms/nes/files/game.nes" ] || echo "note: no 3d-web/vms/nes/files/game.nes yet: the game is the user's own (iNES .nes)"
fi
