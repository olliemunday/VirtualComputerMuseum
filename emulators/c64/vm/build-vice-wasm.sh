#!/bin/bash
# Builds VICE 3.10's x64sc (Commodore 64, cycle-exact) and xpet (Commodore PET) (external-sources/vice-3.10)
# with the headless UI for WebAssembly in the `vice-wasm-build` Docker container (created from the `buildqemu`
# image, Emscripten 3.1.50, if missing), and links each with emulators/c64/vm/src/vice_web.c (the workerApi
# frontend, shared by both). Incremental.
#
#   build-vice-wasm.sh web [c64|pet|all]       Browser build for 3d-web's emulator worker (default: all):
#                                              c64 -> build/web/vice.{js,wasm} (VM c64-basic),
#                                              pet -> build/web/xpet.{js,wasm} (VM pet-2001-basic);
#                                              VICE's main() talks to globalThis.workerApi. Installed into
#                                              3d-web/src/vm/emulators/ (3d-web/src/vms.ts).
#   build-vice-wasm.sh websmoke [c64|pet|all]  The same, loadable by Node, for test-web.mjs (stub workerApi).
#
# VICE is configured once, out of tree, into build/obj (headless UI, no threads; see README.md). Only the
# subdirectories the machines need are built. EXTRA_LDFLAGS=--profiling-funcs keeps function names in the wasm.
set -euo pipefail

TARGET=${1:-web}
MACHINES=${2:-all}
P="$(cd "$(dirname "$0")/../../.." && pwd)"
V="$P/external-sources/vice-3.10"
OUT="$P/emulators/c64/vm/build"
C=vice-wasm-build
IMAGE=buildqemu
JOBS=${JOBS:-12}

case $TARGET in
    web)      ENV=worker ;;
    websmoke) ENV=node ;;
    *) echo "unknown target: $TARGET" >&2; exit 1 ;;
esac
case $MACHINES in
    c64) MACHINES=c64 ;;
    pet) MACHINES=pet ;;
    all) MACHINES="c64 pet" ;;
    *) echo "unknown machine: $MACHINES (c64, pet or all)" >&2; exit 1 ;;
esac
# Recreate the container if its bind mount still points at the old <name>-emulation/ folder.
docker inspect -f '{{range .Mounts}}{{.Source}}{{"\n"}}{{end}}' $C 2>/dev/null | grep -qxF "$P/emulators/c64" \
    || docker rm -f $C >/dev/null 2>&1 || true
if ! docker ps --format '{{.Names}}' | grep -qx $C; then
    docker rm -f $C >/dev/null 2>&1 || true
    docker run -d --name $C -v "$V:/vice" -v "$P/emulators/c64:/c64" \
        --entrypoint sleep "$IMAGE" infinity >/dev/null
fi

# VICE's configure wants flex, bison (yacc) and dos2unix even though the parsers are pre-generated.
docker exec $C bash -c 'command -v flex >/dev/null && command -v bison >/dev/null && command -v dos2unix >/dev/null || \
  (apt-get update -qq && apt-get install -y -qq flex bison dos2unix >/dev/null)'

# The image sets CFLAGS/CXXFLAGS/LDFLAGS (pthread, ASYNCIFY, mimalloc) for other projects: drop them.
U="unset CFLAGS CXXFLAGS LDFLAGS MAKEFLAGS;"

# Configure: headless UI (src/arch/headless; no VICE thread, main() runs the emulation loop), and as little
# as configure lets us turn off. zlib, RS232 and the network code have no switch and stay compiled in (unused).
docker exec $C bash -lc "$U mkdir -p /c64/vm/build/obj && cd /c64/vm/build/obj && [ -f Makefile ] || \
  emconfigure /vice/configure --host=wasm32-unknown-emscripten --enable-headlessui --disable-arch \
    --disable-realdevice --disable-ipv6 --disable-cpuhistory --disable-hardsid --disable-html-docs \
    --disable-pdf-docs --disable-openmp --without-pulse --without-alsa --without-oss --without-sun --without-png \
    --without-libcurl --without-flac --without-vorbis --without-mpg123 CFLAGS=-O3 CXXFLAGS=-O3 > configure.log"

# The libraries x64sc and xpet link (not the other machines', the tools or the docs). xpet adds pet and crtc.
DIRS="resid joyport drive vdrive fsdevice diskimage iecbus serial parallel tape imagecontents fileio video raster \
viciisc gfxoutputdrv printerdrv rs232drv samplerdrv sid monitor core userport tapeport diag c64 arch lib datasette hvsc"
case " $MACHINES " in *" pet "*) DIRS="$DIRS pet crtc" ;; esac
docker exec $C bash -lc "$U cd /c64/vm/build/obj/src && for d in $DIRS; do emmake make -s -j$JOBS -C \$d >/dev/null || exit 1; done"

# Link flags. No pthreads, no ASYNCIFY: main() blocks only in workerApi.sleep (Atomics.wait on the worker).
# zlib (-lz from configure) comes from Emscripten's port. -g0: VICE compiles with -g, which would keep 9 MB of DWARF. 8 MB stack: VICE has ~1 MB stack buffers (wic64).
LINK="-O3 -g0 -sINITIAL_MEMORY=64MB -sALLOW_MEMORY_GROWTH=1 -sSTACK_SIZE=8MB -sUSE_ZLIB=1 -sWASM_BIGINT=1 \
 -sENVIRONMENT=$ENV -sMODULARIZE=1 -sEXPORT_ES6=1 -sEXPORT_NAME=emulator -sEXIT_RUNTIME=1 \
 -sEXPORTED_RUNTIME_METHODS=FS,HEAPU8 ${EXTRA_LDFLAGS:-}"

# The frontend object (one for both machines), then each machine's link: program -> output name.
docker exec $C bash -lc "$U mkdir -p /c64/vm/build/$TARGET && \
  emcc -O3 -DHAVE_CONFIG_H -I/c64/vm/build/obj/src -I/vice/src -I/vice/src/arch/headless -I/vice/src/arch/shared \
    -I/vice/src/arch -I/vice/src/arch/systemheaderoverride -c /c64/vm/src/vice_web.c -o /c64/vm/build/$TARGET/vice_web.o"

for M in $MACHINES; do
    case $M in
        c64) PROG=x64sc; NAME=vice ;;
        pet) PROG=xpet; NAME=xpet ;;
    esac
    docker exec $C bash -lc "$U cd /c64/vm/build/obj/src && rm -f $PROG $PROG.wasm && \
      emmake make -s -j$JOBS $PROG LDFLAGS='$LINK' LIBS='-lm /c64/vm/build/$TARGET/vice_web.o' >/dev/null && \
      cp $PROG /c64/vm/build/$TARGET/$NAME.js && cp $PROG.wasm /c64/vm/build/$TARGET/$NAME.wasm"
    echo "built $OUT/$TARGET/$NAME.js ($(wc -c < "$OUT/$TARGET/$NAME.wasm" | tr -d " ") bytes wasm)"
    if [ "$TARGET" = web ]; then
        # 3d-web imports <name>.js (worker.ts) and <name>.wasm (vms.ts, esbuild's file loader).
        E="$P/3d-web/src/vm/emulators"
        cp "$OUT/web/$NAME.js" "$OUT/web/$NAME.wasm" "$E/"
        echo "installed $NAME.{js,wasm} into 3d-web/src/vm/emulators/"
    fi
done
