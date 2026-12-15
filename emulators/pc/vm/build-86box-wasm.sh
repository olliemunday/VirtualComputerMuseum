#!/bin/bash
# Builds external-sources/86Box for WebAssembly in the `86box-wasm-build` Docker container
# (created from the `buildqemu` image, Emscripten 3.1.50, if missing). Incremental; safe to re-run.
#
#   build-86box-wasm.sh node   Node.js build with direct host file access (NODERAWFS), for
#                              benchmarks: build/wasm-node/src/86Box.js
#   EXTRA_LDFLAGS=--profiling-funcs build-86box-wasm.sh node   keeps function names (stack traces, profiles)
#   build-86box-wasm.sh jit    The node build with the wasm JIT backend of the dynamic recompiler
#                              (emulators/pc/docs/86box-wasm-jit-design.md): build/wasm-node-jit/src/86Box.js
#   build-86box-wasm.sh web    Browser build for 3d-web with the JIT: build/wasm-web/src/86Box.{js,wasm,worker.js},
#                              installed into 3d-web/src/vm/emulators/ (86Box.*). Its main() runs on the page's
#                              emulator worker (3d-web/src/vm/worker.ts) and talks to it through src/wasm/host_js.c
#                              (screen, input, sound, disks, and floppy / CD-ROM swaps from the media library).
#                              The VM's files and disk: emulators/pc/vm/web/package.sh.
#
# The machine runs on the program's main thread (src/wasm/wasm_main.c), so no PROXY_TO_PTHREAD.
set -euo pipefail

TARGET=${1:-node}
P="$(cd "$(dirname "$0")/../../.." && pwd)"
C=86box-wasm-build
IMAGE=buildqemu
# Recreate the container if its bind mount still points at the old <name>-emulation/ folder.
docker inspect -f '{{range .Mounts}}{{.Source}}{{"\n"}}{{end}}' $C 2>/dev/null | grep -qxF "$P/emulators/pc" \
    || docker rm -f $C >/dev/null 2>&1 || true
if ! docker ps --format '{{.Names}}' | grep -qx $C; then
    docker rm -f $C >/dev/null 2>&1 || true
    docker run -d --name $C -v "$P/external-sources/86Box:/86box" -v "$P/emulators/pc:/pc" \
        --entrypoint sleep "$IMAGE" infinity >/dev/null
fi

SYS=/emsdk/upstream/emscripten/cache/sysroot
PORTS="-sUSE_ZLIB=1 -sUSE_LIBPNG=1 -sUSE_FREETYPE=1"
CFLAGS="-pthread -msimd128 $PORTS"
# Memory is fixed: growing shared memory makes every heap view slower. Stacks: Emscripten's
# 64 KB default overflowed silently in the QEMU spike (docs/archive/context-2026-11.md, section 0).
LDFLAGS="-pthread $PORTS -sINITIAL_MEMORY=512MB -sSTACK_SIZE=8MB -sDEFAULT_PTHREAD_STACK_SIZE=2MB \
 -sPTHREAD_POOL_SIZE=8 -sWASM_BIGINT=1 ${EXTRA_LDFLAGS:-}"

case $TARGET in
    node)
        BUILD=/86box/build/wasm-node
        LDFLAGS="$LDFLAGS -sNODERAWFS=1 -sEXIT_RUNTIME=1 -sENVIRONMENT=node"
        ;;
    jit)
        # JIT_BUILD=<name> builds into another directory, so parallel work doesn't share one
        BUILD=/86box/build/${JIT_BUILD:-wasm-node-jit}
        # Each compiled block's function goes into a slot of the function table
        LDFLAGS="$LDFLAGS -sNODERAWFS=1 -sEXIT_RUNTIME=1 -sENVIRONMENT=node -sALLOW_TABLE_GROWTH=1"
        CMAKE_EXTRA="-DDYNAREC=ON"
        ;;
    web)
        BUILD=/86box/build/wasm-web
        # A module the page's worker imports (as 3d-web does DingusPPC); the worker supplies the
        # binary, files and disks (worker.ts). FS and HEAPU8 are used by worker.ts.
        LDFLAGS="$LDFLAGS -sENVIRONMENT=worker -sMODULARIZE=1 -sEXPORT_ES6=1 -sEXPORT_NAME=emulator \
 -sEXIT_RUNTIME=1 -sALLOW_TABLE_GROWTH=1 -sEXPORTED_RUNTIME_METHODS=FS,HEAPU8"
        CMAKE_EXTRA="-DDYNAREC=ON -DEMBEDDED_JS_HOST=ON"
        ;;
    *)
        echo "unknown target: $TARGET" >&2
        exit 1
        ;;
esac

docker exec $C bash -lc "embuilder build zlib libpng libpng-mt freetype >/dev/null && \
  emcmake cmake -S /86box -B $BUILD -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_C_FLAGS='$CFLAGS' -DCMAKE_CXX_FLAGS='$CFLAGS' -DCMAKE_EXE_LINKER_FLAGS='$LDFLAGS' \
    -DZLIB_LIBRARY=$SYS/lib/wasm32-emscripten/libz.a -DZLIB_INCLUDE_DIR=$SYS/include \
    -DPNG_PNG_INCLUDE_DIR=$SYS/include \
    -DFREETYPE_INCLUDE_DIR_ft2build=$SYS/include/freetype2 \
    -DFREETYPE_INCLUDE_DIR_freetype2=$SYS/include/freetype2 \
    -DCPPTHREADS=ON -DAUTOMATION=OFF ${CMAKE_EXTRA:-} >/dev/null && \
  ninja -C $BUILD"

if [ "$TARGET" = web ]; then
    E="$P/3d-web/src/vm/emulators"
    B="$P/external-sources/86Box/build/wasm-web/src"
    # Emscripten's own names, unchanged: 86Box.js loads 86Box.worker.js (its pthreads), which imports
    # ./86Box.js, and both must match on a case-sensitive host. rm first: on a case-insensitive disk
    # cp into an old 86box.js would keep the old (lower-case) name.
    rm -f "$E/86box.js" "$E/86box.wasm" "$E/86Box.js" "$E/86Box.wasm" "$E/86Box.worker.js"
    cp "$B/86Box.js" "$B/86Box.wasm" "$B/86Box.worker.js" "$E/"
    echo "installed 86Box into 3d-web/src/vm/emulators/"
fi
