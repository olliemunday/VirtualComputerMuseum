#!/bin/bash
# Builds snes9x2010 (libretro core, external-sources/snes9x2010 commit 82904a9, Snes9x licence: non-commercial) to
# WebAssembly in the `snes-wasm-build` Docker container (created from the `buildqemu` image, Emscripten 3.1.50, if
# missing), linked with emulators/snes/vm/src/snes_web.c (a minimal libretro frontend on the workerApi) and
# snes_stubs.c (no-op stand-ins for HD packs and MSU-1 packs). The upstream tree is mounted read-only: nothing in it
# changes, so there is no patch. Upstream's Makefile is not used; the source list below is its build/Makefile.common
# without the threaded PPU (rthreads), the HD-pack / MSU-1-pack decoders (PNG, WebP, DDS, DEFLATE, zip) and the
# hybrid VFS. Incremental: every .c is compiled once into build/obj (again only when the flags below change).
#
#   build-snes-wasm.sh web        Browser build for 3d-web's emulator worker: build/web/snes.{js,wasm}, installed into
#                                 3d-web/src/vm/emulators/ (3d-web/src/vms.ts SNES_GAME).
#   build-snes-wasm.sh websmoke   The same, loadable by Node, for test-web.mjs (stub workerApi): build/websmoke/.
#
# Env: JOBS (default 12), EXTRA_LDFLAGS (e.g. --profiling-funcs), EXTRA_CFLAGS (e.g. -msimd128).
set -euo pipefail

TARGET=${1:-web}
P="$(cd "$(dirname "$0")/../../.." && pwd)"
S="$P/external-sources/snes9x2010"
OUT="$P/emulators/snes/vm/build"
C=snes-wasm-build
IMAGE=buildqemu
JOBS=${JOBS:-12}

case $TARGET in
    web)      ENV=worker ;;
    websmoke) ENV=node ;;
    *) echo "unknown target: $TARGET" >&2; exit 1 ;;
esac
[ -f "$S/libretro/libretro.c" ] || { echo "external-sources/snes9x2010 is missing" >&2; exit 1; }

# (Re)create the container if its bind mounts do not point here.
docker inspect -f '{{range .Mounts}}{{.Source}}{{"\n"}}{{end}}' $C 2>/dev/null | grep -qxF "$P/emulators/snes" \
    || docker rm -f $C >/dev/null 2>&1 || true
if ! docker ps --format '{{.Names}}' | grep -qx $C; then
    docker rm -f $C >/dev/null 2>&1 || true
    docker run -d --name $C -v "$S:/snes9x:ro" -v "$P/emulators/snes:/snes" \
        --entrypoint sleep "$IMAGE" infinity >/dev/null
fi

# The image sets CFLAGS/CXXFLAGS/LDFLAGS (pthread, ASYNCIFY, mimalloc) for other projects: drop them.
U="unset CFLAGS CXXFLAGS LDFLAGS MAKEFLAGS;"

# Compile flags.
#  -fno-strict-aliasing  upstream's own flag: the machine's memory is one byte array read through every width.
#  -flto                 the core is a few big files that call into each other (CPU, PPU tile renderers, APU/DSP).
#  no HAVE_THREADS       the threaded PPU option (off by default) needs pthreads; the build is single-threaded.
#  no __SSE2__/__ARM_NEON__  so tile.c and the hires blend take their scalar C paths (no SIMD intrinsics).
#  STATIC_LINKING        keeps the hybrid VFS (vfs_hybrid.c) out: the frontend here has no VFS to offer.
CC="-O3 -flto -std=gnu11 -fno-strict-aliasing -DNDEBUG -D__LIBRETRO__ -DINLINE=inline -DSTATIC_LINKING ${EXTRA_CFLAGS:-} \
-I/snes9x/libretro -I/snes9x/src -I/snes9x/filter -I/snes9x/libretro/libretro-common/include -I/snes/vm/src"

CORE="apu bsx bsflash c4emu cheats controls cpu cpuexec dsp fxemu globals memmap obc1 msu1 ppu sa1 sdd1 seta snapshot spc7110 srtc tile hwregisters"
COMMON="streams/memory_stream streams/file_stream streams/file_stream_transforms vfs/vfs_implementation \
compat/compat_posix_string compat/compat_strcasestr compat/compat_snprintf compat/compat_strl compat/fopen_utf8 \
encodings/encoding_utf file/file_path file/file_path_io memmap/memalign string/stdstring string/rstrtod time/rtime \
features/features_cpu"
SOURCES=""
for f in $CORE; do SOURCES="$SOURCES /snes9x/src/$f.c"; done
SOURCES="$SOURCES /snes9x/filter/snes_ntsc.c /snes9x/libretro/libretro.c"
for f in $COMMON; do SOURCES="$SOURCES /snes9x/libretro/libretro-common/$f.c"; done

# The core and its libretro-common bits: one object each, in parallel. -w: upstream's warnings.
docker exec $C bash -lc "$U mkdir -p /snes/vm/build/obj /snes/vm/build/$TARGET && cd /snes/vm/build/obj && \
  echo '$CC' > flags.new && { cmp -s flags.new flags.txt || { rm -f *.o; cp flags.new flags.txt; }; } && \
  echo $SOURCES | tr ' ' '\n' | xargs -P$JOBS -I{} bash -c ' \
    s={}; o=\$(echo \${s#/snes9x/} | tr / _).o; \
    [ -f \$o ] && [ \$o -nt \$s ] || { emcc $CC -w -c \$s -o \$o || exit 255; }'"

# The glue (always rebuilt: two small files).
docker exec $C bash -lc "$U cd /snes/vm/build/$TARGET && \
  emcc $CC -c /snes/vm/src/snes_web.c -o snes_web.o && emcc $CC -c /snes/vm/src/snes_stubs.c -o snes_stubs.o"

# Link. No pthreads, no ASYNCIFY: main() blocks only in workerApi.sleep (Atomics.wait on the worker).
# 64 MB to start (ROM up to 6 MB, the core's work areas, the two 1 MB screen buffers), growth allowed.
docker exec $C bash -lc "$U cd /snes/vm/build/$TARGET && rm -f snes.js snes.wasm && \
  emcc -O3 -flto -g0 -sINITIAL_MEMORY=64MB -sALLOW_MEMORY_GROWTH=1 -sSTACK_SIZE=1MB \
    -sWASM_BIGINT=1 -sENVIRONMENT=$ENV -sMODULARIZE=1 -sEXPORT_ES6=1 -sEXPORT_NAME=emulator -sEXIT_RUNTIME=1 \
    -sEXPORTED_RUNTIME_METHODS=FS,HEAPU8 ${EXTRA_LDFLAGS:-} \
    snes_web.o snes_stubs.o /snes/vm/build/obj/*.o -o snes.js"
echo "built $OUT/$TARGET/snes.js ($(wc -c < "$OUT/$TARGET/snes.wasm" | tr -d ' ') bytes wasm)"

if [ "$TARGET" = web ]; then
    # 3d-web imports snes.js (worker.ts) and snes.wasm (vms.ts, esbuild's file loader).
    E="$P/3d-web/src/vm/emulators"
    mkdir -p "$E"
    cp "$OUT/web/snes.js" "$OUT/web/snes.wasm" "$E/"
    echo "installed snes.{js,wasm} into 3d-web/src/vm/emulators/"
    mkdir -p "$P/3d-web/vms/snes/files"
    [ -f "$P/3d-web/vms/snes/files/game.sfc" ] || echo "note: no 3d-web/vms/snes/files/game.sfc yet: the game is the user's own (.sfc / .smc)"
fi
