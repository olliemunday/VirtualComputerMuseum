#!/bin/bash
# Builds the Flycast Dreamcast libretro core (external-sources/flycast, CMake with LIBRETRO=ON) for
# WebAssembly in the `flycast-wasm-build` Docker container (created from the `buildqemu` image,
# Emscripten 3.1.50, if missing), and links it with emulators/dreamcast/vm/src/flycast_main.cpp.
# Incremental; safe to re-run.
#
#   build-flycast-wasm.sh node      Headless Node.js build with direct host file access (NODERAWFS):
#                                   emulators/dreamcast/vm/build/node/flycast.js
#                                   node flycast.js [--ppm=out.ppm] [content|-] [frames]
#                                   Node has no WebGL, so the core runs with no renderer (PVR lists are
#                                   parsed, nothing is drawn): a CPU/boot test and benchmark.
#   build-flycast-wasm.sh web       Browser build for 3d-web's emulator worker: build/web/flycast.{js,wasm};
#                                   main() talks to globalThis.workerApi and renders with the GLES3 renderer
#                                   on a WebGL2 context of an OffscreenCanvas created in the worker.
#                                   Installed into 3d-web/src/vm/emulators/ (VM dreamcast, 3d-web/src/vms.ts).
#   build-flycast-wasm.sh websmoke  The web host, loadable under Node for test-web.mjs (no WebGL: no picture).
#
# SH4 and ARM7 interpreters only (no dynarec, no fastmem/vmem); single-threaded (see README.md).
# EXTRA_LDFLAGS=--profiling-funcs keeps function names in the wasm. JOBS (default 6) limits parallelism.
# Compiler-flag trials: VARIANT=name FLAGS="..." builds the core in its own tree (/build/flycast-<name>) with the
# extra flags on the core, the frontend and the link, into build/<target>-<name>/ (the default tree is untouched).
# A variant tree's core flags are fixed when it is first configured: use a new VARIANT name for other flags.
# VARIANT=name ... web installs that variant into 3d-web.
set -euo pipefail

TARGET=${1:-node}
P="$(cd "$(dirname "$0")/../../.." && pwd)"
S="$P/external-sources/flycast"
OUT="$P/emulators/dreamcast/vm/build"
C=flycast-wasm-build
IMAGE=buildqemu
JOBS=${JOBS:-6}
# Code generation flags for the core, the frontend and the link (README "Compiler flags"): measured in round 6.
CODEGEN_FLAGS=${FLAGS-}
VARIANT=${VARIANT:-}
if [ -n "$CODEGEN_FLAGS" ] && [ -z "$VARIANT" ]; then
    echo "FLAGS needs a VARIANT (its own core tree): the default tree keeps the flags it was configured with" >&2
    exit 1
fi
B=/build/flycast${VARIANT:+-$VARIANT}   # CMake build tree, inside the container (faster than the bind mount)
TDIR=$TARGET${VARIANT:+-$VARIANT}

# Only the submodules the libretro build compiles: libchdr (CHD, and its zlib/zstd), asio (headers), tinygettext.
for m in core/deps/libchdr core/deps/asio core/deps/tinygettext; do
    if [ -z "$(ls -A "$S/$m" 2>/dev/null)" ]; then
        git -C "$S" submodule update --init --recursive --depth 1 core/deps/libchdr core/deps/asio core/deps/tinygettext
        break
    fi
done
# Recreate the container if its bind mount still points at the old <name>-emulation/ folder.
docker inspect -f '{{range .Mounts}}{{.Source}}{{"\n"}}{{end}}' $C 2>/dev/null | grep -qxF "$P/emulators/dreamcast" \
    || docker rm -f $C >/dev/null 2>&1 || true
if ! docker ps --format '{{.Names}}' | grep -qx $C; then
    docker rm -f $C >/dev/null 2>&1 || true
    docker run -d --name $C -v "$S:/flycast" -v "$P/emulators/dreamcast:/dc" \
        --entrypoint sleep "$IMAGE" infinity >/dev/null
fi

# Link flags. No pthreads (threaded rendering is off; the core's GD-ROM and audio paths run inline).
# C++ exceptions are on, as native wasm exceptions (-fwasm-exceptions, everywhere: core, frontend, link): the
# core throws and catches in normal operation (FlycastException on load errors, SH4 CPU exceptions), and
# Emscripten's default (-fignore-exceptions) turns every throw into an abort.
# The Dreamcast needs 16 MB RAM + 8 MB VRAM + 2 MB ARAM plus the texture cache; memory may grow.
LDFLAGS="-O3 -fwasm-exceptions -sINITIAL_MEMORY=256MB -sALLOW_MEMORY_GROWTH=1 -sMAXIMUM_MEMORY=2GB -sSTACK_SIZE=2MB -sWASM_BIGINT=1 \
 -Wl,-error-limit=0 ${EXTRA_LDFLAGS:-}"
GL="-sMAX_WEBGL_VERSION=2 -sMIN_WEBGL_VERSION=2 -sFULL_ES3=1"

case $TARGET in
    node)
        DEFS=""
        LDFLAGS="$LDFLAGS $GL -sNODERAWFS=1 -sEXIT_RUNTIME=1 -sENVIRONMENT=node"
        ;;
    web)
        # A module the page's worker imports; the worker supplies the binary, files and disks
        # (3d-web/src/vm/worker.ts). FS and HEAPU8 are used by worker.ts.
        DEFS="-DFC_WEB_HOST"
        LDFLAGS="$LDFLAGS $GL -sENVIRONMENT=worker -sMODULARIZE=1 -sEXPORT_ES6=1 -sEXPORT_NAME=emulator \
 -sEXIT_RUNTIME=1 -sEXPORTED_RUNTIME_METHODS=FS,HEAPU8"
        ;;
    websmoke)
        DEFS="-DFC_WEB_HOST"
        LDFLAGS="$LDFLAGS $GL -sENVIRONMENT=node -sMODULARIZE=1 -sEXPORT_ES6=1 -sEXPORT_NAME=emulator \
 -sEXIT_RUNTIME=1 -sEXPORTED_RUNTIME_METHODS=FS,HEAPU8"
        ;;
    *)
        echo "unknown target: $TARGET" >&2
        exit 1
        ;;
esac

# Core options: libretro core, GLES3 (WebGL2), nothing the browser can't have.
CMAKEOPTS="-G Ninja -DCMAKE_BUILD_TYPE=Release -DLIBRETRO=ON -DUSE_GLES=ON -DUSE_VULKAN=OFF -DUSE_OPENMP=OFF \
 -DUSE_LUA=OFF -DUSE_BREAKPAD=OFF -DUSE_DX9=OFF -DUSE_DX11=OFF -DUSE_HOST_LIBZIP=OFF -DUSE_HOST_SDL=OFF \
 -DUSE_DISCORD=OFF -DENABLE_GDB_SERVER=OFF -DCMAKE_C_FLAGS='-fwasm-exceptions $CODEGEN_FLAGS' -DCMAKE_CXX_FLAGS='-fwasm-exceptions $CODEGEN_FLAGS'"
# zlib: Emscripten's port. The vendored zlib (libchdr/deps) can't be used: its shared and static targets
# are both named z.a on Emscripten, which ninja rejects ("multiple rules generate z.a").
SR=/emsdk/upstream/emscripten/cache/sysroot
CMAKEOPTS="$CMAKEOPTS -DWITH_SYSTEM_ZLIB=ON -DZLIB_LIBRARY=$SR/lib/wasm32-emscripten/libz.a -DZLIB_INCLUDE_DIR=$SR/include"

# The image sets CFLAGS/CXXFLAGS/LDFLAGS (pthread, ASYNCIFY, mimalloc) for other projects: drop them.
U="env -u CFLAGS -u CXXFLAGS -u LDFLAGS -u MAKEFLAGS"
docker exec $C bash -lc "set -e; \
  [ -f $SR/lib/wasm32-emscripten/libz.a ] || $U embuilder build zlib; \
  [ -f $B/build.ninja ] || $U emcmake cmake -S /flycast -B $B $CMAKEOPTS >/dev/null; \
  $U cmake --build $B -j$JOBS; \
  mkdir -p /dc/vm/build/$TDIR; \
  $U em++ -std=c++17 -O3 -fwasm-exceptions $CODEGEN_FLAGS $DEFS -I/flycast/core/deps/libretro-common/include \
    -c /dc/vm/src/flycast_main.cpp -o /dc/vm/build/$TDIR/flycast_main.o; \
  $U em++ /dc/vm/build/$TDIR/flycast_main.o -Wl,--start-group \$(find $B -name '*.a' | sort) -Wl,--end-group \
    -sUSE_ZLIB=1 $CODEGEN_FLAGS $LDFLAGS -o /dc/vm/build/$TDIR/flycast.js"

echo "built $OUT/$TDIR/flycast.js"

if [ "$TARGET" = web ]; then
    # 3d-web imports flycast.js (worker.ts) and flycast.wasm (vms.ts, esbuild's file loader).
    E="$P/3d-web/src/vm/emulators"
    cp "$OUT/$TDIR/flycast.js" "$OUT/$TDIR/flycast.wasm" "$E/"
    echo "installed Flycast into 3d-web/src/vm/emulators/"
fi
