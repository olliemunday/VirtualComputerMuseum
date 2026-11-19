#!/bin/bash
# Builds the SwanStation PS1 libretro core (external-sources/swanstation) for WebAssembly in the
# `swanstation-wasm-build` Docker container (created from the `buildqemu` image, Emscripten 3.1.50,
# if missing), and links it with emulators/ps1/vm/src/swanstation_main.c. Incremental; safe to re-run.
#
#   build-swanstation-wasm.sh node    Headless Node.js build with direct host file access (NODERAWFS),
#                                     for benchmarks: emulators/ps1/vm/build/node/swanstation.js
#                                     node swanstation.js [content|-] [frames]   (env SS_CPU, SS_PPM, ...)
#   build-swanstation-wasm.sh web     Browser build for 3d-web's emulator worker: emulators/ps1/vm/build/web/
#                                     swanstation.{js,wasm}; main() talks to globalThis.workerApi.
#                                     Installed into 3d-web/src/vm/emulators/ (VM ps1-openbios, 3d-web/src/vms.ts).
#   build-swanstation-wasm.sh native  The headless frontend against a native macOS build of the core
#                                     (host compiler, not Docker): emulators/ps1/vm/build/native/swanstation
#
# Interpreter + software renderer only (no JIT, no fastmem); single-threaded (see README.md).
# EXTRA_LDFLAGS=--profiling-funcs keeps function names in the wasm.
set -euo pipefail

TARGET=${1:-node}
P="$(cd "$(dirname "$0")/../../.." && pwd)"
S="$P/external-sources/swanstation"
OUT="$P/emulators/ps1/vm/build"
C=swanstation-wasm-build
IMAGE=buildqemu
JOBS=${JOBS:-12}

if [ "$TARGET" = native ]; then
    mkdir -p "$OUT/native"
    ARCH=$(uname -m); [ "$ARCH" = arm64 ] || ARCH=intel
    make -C "$S" -f Makefile.libretro platform=osx arch=$ARCH OBJDIR=build/osx SILENT=1 -j"$JOBS"
    cp "$S/build/osx/swanstation_libretro.dylib" "$OUT/native/"
    install_name_tool -id @rpath/swanstation_libretro.dylib "$OUT/native/swanstation_libretro.dylib"
    cc -O2 -I"$S/dep/libretro-common/include" "$P/emulators/ps1/vm/src/swanstation_main.c" \
        "$OUT/native/swanstation_libretro.dylib" -Wl,-rpath,@executable_path -o "$OUT/native/swanstation"
    echo "built $OUT/native/swanstation"
    exit 0
fi
# Recreate the container if its bind mount still points at the old <name>-emulation/ folder.
docker inspect -f '{{range .Mounts}}{{.Source}}{{"\n"}}{{end}}' $C 2>/dev/null | grep -qxF "$P/emulators/ps1" \
    || docker rm -f $C >/dev/null 2>&1 || true
if ! docker ps --format '{{.Names}}' | grep -qx $C; then
    docker rm -f $C >/dev/null 2>&1 || true
    docker run -d --name $C -v "$S:/swan" -v "$P/emulators/ps1:/ps1" \
        --entrypoint sleep "$IMAGE" infinity >/dev/null
fi

# Common link flags. No pthreads (the GPU and CD-ROM reader threads are off), no exceptions
# (Emscripten's default: a throw aborts; the only one left is a bad_alloc). Memory may grow:
# without shared memory that costs nothing per access.
LDFLAGS="-O3 -sINITIAL_MEMORY=128MB -sALLOW_MEMORY_GROWTH=1 -sSTACK_SIZE=1MB -sWASM_BIGINT=1 ${EXTRA_LDFLAGS:-}"

case $TARGET in
    node)
        DEFS=""
        LDFLAGS="$LDFLAGS -sNODERAWFS=1 -sEXIT_RUNTIME=1 -sENVIRONMENT=node"
        ;;
    web)
        # A module the page's worker imports; the worker supplies the binary, files and disks
        # (3d-web/src/vm/worker.ts). FS and HEAPU8 are used by worker.ts.
        DEFS="-DSS_WEB_HOST"
        LDFLAGS="$LDFLAGS -sENVIRONMENT=worker -sMODULARIZE=1 -sEXPORT_ES6=1 -sEXPORT_NAME=emulator \
 -sEXIT_RUNTIME=1 -sEXPORTED_RUNTIME_METHODS=FS,HEAPU8"
        ;;
    websmoke)
        # The web build, loadable under Node for a smoke test with a stub workerApi (test-web.mjs).
        DEFS="-DSS_WEB_HOST"
        LDFLAGS="$LDFLAGS -sENVIRONMENT=node -sMODULARIZE=1 -sEXPORT_ES6=1 -sEXPORT_NAME=emulator \
 -sEXIT_RUNTIME=1 -sEXPORTED_RUNTIME_METHODS=FS,HEAPU8"
        ;;
    *)
        echo "unknown target: $TARGET" >&2
        exit 1
        ;;
esac

# The image sets CFLAGS/CXXFLAGS/LDFLAGS (pthread, ASYNCIFY, mimalloc) for other projects: drop them.
docker exec $C bash -lc "cd /swan && env -u CFLAGS -u CXXFLAGS -u LDFLAGS -u MAKEFLAGS \
  emmake make -f Makefile.libretro platform=emscripten OBJDIR=build/wasm SILENT=1 -j$JOBS && \
  mkdir -p /ps1/vm/build/$TARGET && \
  env -u CFLAGS -u CXXFLAGS -u LDFLAGS em++ -x c -O3 $DEFS -I/swan/dep/libretro-common/include \
    -c /ps1/vm/src/swanstation_main.c -o /ps1/vm/build/$TARGET/swanstation_main.o && \
  env -u CFLAGS -u CXXFLAGS -u LDFLAGS em++ /ps1/vm/build/$TARGET/swanstation_main.o \
    build/wasm/swanstation_libretro_emscripten.a $LDFLAGS -o /ps1/vm/build/$TARGET/swanstation.js"

echo "built $OUT/$TARGET/swanstation.js"

if [ "$TARGET" = web ]; then
    # 3d-web imports swanstation.js (worker.ts) and swanstation.wasm (vms.ts, esbuild's file loader).
    E="$P/3d-web/src/vm/emulators"
    cp "$OUT/web/swanstation.js" "$OUT/web/swanstation.wasm" "$E/"
    echo "installed SwanStation into 3d-web/src/vm/emulators/"
fi
