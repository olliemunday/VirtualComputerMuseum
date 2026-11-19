#!/bin/bash
# Builds the PPSSPP libretro core (external-sources/ppsspp/libretro) for WebAssembly in the
# `ppsspp-wasm-build` Docker container (created from the `buildqemu` image, Emscripten 3.1.50,
# if missing), and links it with emulators/psp/vm/src/ppsspp_main.c. Incremental; safe to re-run.
#
#   build-ppsspp-wasm.sh node      Headless Node.js build with direct host file access (NODERAWFS),
#                                  for tests and benchmarks: emulators/psp/vm/build/node/ppsspp.js
#                                  node ppsspp.js [--cpu=...] [--ppm=out.ppm] content [frames]
#   build-ppsspp-wasm.sh node-mt   The same with pthreads (SoftGPU draws on --threads=N workers): build/node-mt/
#   build-ppsspp-wasm.sh web       Browser build for 3d-web's emulator worker, with pthreads: build/web/
#                                  ppsspp.{js,wasm,worker.js}; main() talks to globalThis.workerApi.
#                                  Installed into 3d-web/src/vm/emulators/ (VM psp, 3d-web/src/vms.ts).
#   build-ppsspp-wasm.sh web-st    The single-threaded web build (ppsspp-st.{js,wasm}), the app's fallback
#                                  when the page isn't cross-origin isolated; installed next to it.
#   build-ppsspp-wasm.sh websmoke  The single-threaded web build, loadable under Node for test-web.mjs
#                                  (websmoke-mt: with pthreads).
#
# IR interpreter + software renderer only (no JIT, no fastmem, no GL). Single-threaded, or (-mt, web) with
# pthreads for SoftGPU's drawing threads only (see README.md). The two need differently compiled cores: the
# single-threaded one is built in external-sources/ppsspp as before, the threaded one in a copy of its
# sources inside the container (/build/ppsspp-mt, objects kept there; synced from the tree on every build).
# The core's Makefile has no header dependency tracking: after changing a core header, remove the
# affected .o files (or CLEAN=1 for all of them). EXTRA_LDFLAGS=--profiling-funcs keeps function names.
set -euo pipefail

TARGET=${1:-node}
P="$(cd "$(dirname "$0")/../../.." && pwd)"
S="$P/external-sources/ppsspp"
OUT="$P/emulators/psp/vm/build"
C=ppsspp-wasm-build
IMAGE=buildqemu
JOBS=${JOBS:-12}

# Only the submodules the libretro build compiles (Makefile.common includes them unconditionally).
# pspautotests is for the tests and demos. Not needed: ffmpeg (not built for emscripten), discord-rpc,
# freetype, nanosvg, glslang/SPIRV-Cross are needed (compiled in, unused without GL/Vulkan).
SUBMODULES="libretro/libretro-common ext/armips ext/glslang ext/SPIRV-Cross ext/miniupnp ext/zstd ext/cpu_features
 ext/rcheevos ext/libchdr ext/lua ext/aemu_postoffice ext/OpenXR-SDK ext/rapidjson pspautotests"
for m in $SUBMODULES; do
    if [ -z "$(ls -A "$S/$m" 2>/dev/null)" ]; then
        git -C "$S" submodule update --init --depth 1 $SUBMODULES
        break
    fi
done
# Recreate the container if its bind mount still points at the old <name>-emulation/ folder.
docker inspect -f '{{range .Mounts}}{{.Source}}{{"\n"}}{{end}}' $C 2>/dev/null | grep -qxF "$P/emulators/psp" \
    || docker rm -f $C >/dev/null 2>&1 || true
if ! docker ps --format '{{.Names}}' | grep -qx $C; then
    docker rm -f $C >/dev/null 2>&1 || true
    docker run -d --name $C -v "$S:/ppsspp" -v "$P/emulators/psp:/psp" \
        --entrypoint sleep "$IMAGE" infinity >/dev/null
fi

# Common link flags. No pthreads (the core runs its threads' work inline: PPSSPP_NO_THREADS), C++
# exceptions not caught (Emscripten's default; the core only catches them in Lua, HTTP parsing and
# texture replacement, all unused here). The PSP's memory is one 256 MB block plus a 256 MB block
# shadow for the IR interpreter's lookups, so start big and let it grow.
# -mnontrapping-fptoint -mbulk-memory: as the core's Makefile (EMSCRIPTEN_WASM_FEATURES); libc's memcpy/memset
# then use memory.copy/fill too.
FEATURES="-msimd128 -mnontrapping-fptoint -mbulk-memory"
LDFLAGS="-O3 $FEATURES -sINITIAL_MEMORY=768MB -sALLOW_MEMORY_GROWTH=1 -sMAXIMUM_MEMORY=2GB -sSTACK_SIZE=2MB \
 -sWASM_BIGINT=1 -sUSE_ZLIB=1 -Wl,-error-limit=0 ${EXTRA_LDFLAGS:-}"

# Threads: web and the -mt targets. Shared memory can't shrink and growing it makes every heap view in JS
# slower (and stale in the workers), so it is fixed (as 86Box's build). The pool is spawned before main():
# the emulator's thread never yields, so a thread beyond the pool would never start (ThreadManager starts
# at most 7 drawing threads plus one IO thread).
case $TARGET in
    web|*-mt) THREADS=1 ;;
    *) THREADS=0 ;;
esac
NAME=ppsspp
if [ $THREADS = 1 ]; then
    FEATURES="$FEATURES -pthread"
    LDFLAGS="${LDFLAGS/-sALLOW_MEMORY_GROWTH=1 -sMAXIMUM_MEMORY=2GB/}"
    LDFLAGS="${LDFLAGS/-sINITIAL_MEMORY=768MB/-sINITIAL_MEMORY=${MT_MEMORY:-1024MB}}"
    LDFLAGS="$LDFLAGS -pthread -sPTHREAD_POOL_SIZE=8 -sDEFAULT_PTHREAD_STACK_SIZE=1MB"
fi

case $TARGET in
    node|node-mt)
        DEFS=""
        LDFLAGS="$LDFLAGS -sNODERAWFS=1 -sEXIT_RUNTIME=1 -sENVIRONMENT=node"
        ;;
    web|web-st)
        # A module the page's worker imports; the worker supplies the binary, files and disks
        # (3d-web/src/vm/worker.ts). FS and HEAPU8 are used by worker.ts. The threaded build's
        # threads load ppsspp.worker.js (next to it), which imports ppsspp.js.
        DEFS="-DPP_WEB_HOST"
        [ $TARGET = web-st ] && NAME=ppsspp-st
        LDFLAGS="$LDFLAGS -sENVIRONMENT=worker -sMODULARIZE=1 -sEXPORT_ES6=1 -sEXPORT_NAME=emulator \
 -sEXIT_RUNTIME=1 -sEXPORTED_RUNTIME_METHODS=FS,HEAPU8"
        ;;
    websmoke|websmoke-mt)
        DEFS="-DPP_WEB_HOST"
        ENVS=node
        [ $THREADS = 1 ] && ENVS=node,worker
        LDFLAGS="$LDFLAGS -sENVIRONMENT=$ENVS -sMODULARIZE=1 -sEXPORT_ES6=1 -sEXPORT_NAME=emulator \
 -sEXIT_RUNTIME=1 -sEXPORTED_RUNTIME_METHODS=FS,HEAPU8"
        ;;
    *)
        echo "unknown target: $TARGET" >&2
        exit 1
        ;;
esac

if [ $THREADS = 1 ]; then
    # The threaded core: the tree's sources copied (mtimes kept, so make stays incremental) without its
    # objects, built with EMSCRIPTEN_THREADS=1 (-pthread, ppsspp_config.h's PPSSPP_THREAD_POOL).
    CORE=/build/ppsspp-mt
    MAKEVARS="EMSCRIPTEN_THREADS=1"
    SYNC="mkdir -p $CORE && (cd /ppsspp && tar --exclude='*.o' --exclude='*.a' --exclude=.git --exclude=pspautotests \
 --exclude='./build*' -cf - .) | tar -C $CORE -xf - && "
else
    CORE=/ppsspp
    MAKEVARS=""
    SYNC=""
fi

CLEANCMD=true
[ "${CLEAN:-0}" = 1 ] && CLEANCMD="emmake make platform=emscripten $MAKEVARS clean"

# The image sets CFLAGS/CXXFLAGS/LDFLAGS (pthread, ASYNCIFY, mimalloc) for other projects: drop them.
docker exec $C bash -lc "$SYNC cd $CORE/libretro && env -u CFLAGS -u CXXFLAGS -u LDFLAGS -u MAKEFLAGS $CLEANCMD && \
  env -u CFLAGS -u CXXFLAGS -u LDFLAGS -u MAKEFLAGS emmake make platform=emscripten $MAKEVARS -j$JOBS -s && \
  mkdir -p /psp/vm/build/$TARGET && \
  env -u CFLAGS -u CXXFLAGS -u LDFLAGS emcc -O3 $FEATURES $DEFS -I/ppsspp/libretro/libretro-common/include \
    -c /psp/vm/src/ppsspp_main.c -o /psp/vm/build/$TARGET/ppsspp_main.o && \
  env -u CFLAGS -u CXXFLAGS -u LDFLAGS em++ /psp/vm/build/$TARGET/ppsspp_main.o \
    ppsspp_libretro_emscripten.a $LDFLAGS -o /psp/vm/build/$TARGET/$NAME.js"

echo "built $OUT/$TARGET/$NAME.js"

if [ "$TARGET" = web ] || [ "$TARGET" = web-st ]; then
    # 3d-web imports ppsspp.js / ppsspp-st.js (worker.ts) and their .wasm (vms.ts, esbuild's file loader);
    # the threaded build's threads load ppsspp.worker.js (build.sh copies every .js to dist/).
    E="$P/3d-web/src/vm/emulators"
    cp "$OUT/$TARGET/$NAME".* "$E/"
    echo "installed PPSSPP ($NAME) into 3d-web/src/vm/emulators/"
    # The program the VM runs (vms.ts PSP_HOMEBREW): the PSPSDK's gu/cube sample (BSD), prebuilt in pspautotests.
    mkdir -p "$P/3d-web/vms/psp-homebrew/files"
    cp "$S/pspautotests/demos/cube.pbp" "$P/3d-web/vms/psp-homebrew/files/cube.pbp"
    echo "installed cube.pbp into 3d-web/vms/psp-homebrew/files/"
fi
