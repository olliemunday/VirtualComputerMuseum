#!/bin/bash
# Builds Genesis Plus GX (libretro core, external-sources/genesis-plus-gx commit 51348f6, custom licence: non-commercial) to
# WebAssembly in the `genesis-wasm-build` Docker container (created from the `buildqemu` image, Emscripten 3.1.50, if
# missing), linked with emulators/genesis/vm/src/genesis_web.c (a minimal libretro frontend on the workerApi). The upstream
# tree is mounted read-only: nothing in it changes, so there is no patch. Upstream's Makefile is not used; the source list
# below is its libretro/Makefile.common for the emscripten platform without Sega CD media support (no CHD / lzma / zstd /
# tremor; only zlib's crc32 for the Master System ROM lookup), the debug CPU hooks and the libretro-common bits the core's own file code needs. Cartridge only: Mega
# Drive / Genesis, Master System, Game Gear, SG-1000 (the Sega CD hardware code stays in the core but has no disc to read).
# Incremental: every .c is compiled once into build/obj (again only when the flags below change).
#
#   build-genesis-wasm.sh web        Browser build for 3d-web's emulator worker: build/web/genesis.{js,wasm}, installed into
#                                    3d-web/src/vm/emulators/ (3d-web/src/vms.ts GENESIS_GAME).
#   build-genesis-wasm.sh websmoke   The same, loadable by Node, for test-web.mjs (stub workerApi): build/websmoke/.
#
# Env: JOBS (default 12), EXTRA_LDFLAGS (e.g. --profiling-funcs), EXTRA_CFLAGS (e.g. -msimd128).
set -euo pipefail

TARGET=${1:-web}
P="$(cd "$(dirname "$0")/../../.." && pwd)"
S="$P/external-sources/genesis-plus-gx"
OUT="$P/emulators/genesis/vm/build"
C=genesis-wasm-build
IMAGE=buildqemu
JOBS=${JOBS:-12}

case $TARGET in
    web)      ENV=worker ;;
    websmoke) ENV=node ;;
    *) echo "unknown target: $TARGET" >&2; exit 1 ;;
esac
[ -f "$S/libretro/libretro.c" ] || { echo "external-sources/genesis-plus-gx is missing" >&2; exit 1; }

# (Re)create the container if its bind mounts do not point here.
docker inspect -f '{{range .Mounts}}{{.Source}}{{"\n"}}{{end}}' $C 2>/dev/null | grep -qxF "$P/emulators/genesis" \
    || docker rm -f $C >/dev/null 2>&1 || true
if ! docker ps --format '{{.Names}}' | grep -qx $C; then
    docker rm -f $C >/dev/null 2>&1 || true
    docker run -d --name $C -v "$S:/gpgx:ro" -v "$P/emulators/genesis:/genesis" \
        --entrypoint sleep "$IMAGE" infinity >/dev/null
fi

# The image sets CFLAGS/CXXFLAGS/LDFLAGS (pthread, ASYNCIFY, mimalloc) for other projects: drop them.
U="unset CFLAGS CXXFLAGS LDFLAGS MAKEFLAGS;"

# Compile flags (upstream's Makefile.libretro, emscripten platform, with the options it sets for every platform).
#  -flto                          the core is a few big files that call into each other (68000 / Z80 / VDP / YM2612).
#  -fno-strict-aliasing           the ROM-type detection casts char[4] to uint32, the VDP code reads its buffers at every width.
#  LSB_FIRST ALIGN_LONG           little-endian host; ALIGN_LONG = no unaligned 32-bit reads in the VDP renderer (wasm
#                                 allows them, but upstream sets it for emscripten).
#  USE_16BPP_RENDERING + FRONTEND_SUPPORTS_RGB565   the 16-bit-per-pixel renderer in RGB565 (the frontend accepts it).
#  M68K/Z80_OVERCLOCK_SHIFT, HAVE_YM3438_CORE, HAVE_OPLL_CORE, USE_PER_SOUND_CHANNELS_CONFIG  the libretro build's options.
#  MAXROMSIZE                     10 MB (upstream's default for non-desktop platforms; Mega Drive carts top out at 4 MB).
#  no USE_LIBCHDR / USE_LIBTREMOR / USE_LIBVORBIS / HAVE_CDROM   no Sega CD discs (cdd.c has #if guards for all of them).
#  no HAVE_ZLIB                   no zip loading (the core's loader reads the file whole; there is no unzip in it); only crc32.c
#                                 of the bundled zlib is linked (sms_cart.c fingerprints ROMs with it).
#  STATIC_LINKING                 as upstream's emscripten platform: keeps libretro-common's hybrid VFS out.
#  INLINE                         src/gpgx_defs.h (-include): upstream passes -DINLINE="static inline", which breaks in shells.
CC="-O3 -flto -std=gnu11 -fno-strict-aliasing -DNDEBUG -D__LIBRETRO__ -DSTATIC_LINKING -DUSE_LIBRETRO_VFS \
-DLSB_FIRST -DALIGN_LONG -DBYTE_ORDER=LITTLE_ENDIAN -DUSE_16BPP_RENDERING -DFRONTEND_SUPPORTS_RGB565 \
-DM68K_OVERCLOCK_SHIFT=20 -DZ80_OVERCLOCK_SHIFT=20 -DHAVE_YM3438_CORE -DHAVE_OPLL_CORE -DUSE_PER_SOUND_CHANNELS_CONFIG \
-DMAXROMSIZE=10485760 ${EXTRA_CFLAGS:-} -include /genesis/vm/src/gpgx_defs.h \
-I/gpgx/core -I/gpgx/core/z80 -I/gpgx/core/m68k -I/gpgx/core/ntsc -I/gpgx/core/sound -I/gpgx/core/sound/minimp3 \
-I/gpgx/core/input_hw -I/gpgx/core/cd_hw -I/gpgx/core/cart_hw -I/gpgx/core/cart_hw/svp -I/gpgx/libretro \
-I/gpgx/libretro/libretro-common/include -I/gpgx/libretro/deps/zlib-1.2.11"

CORE_DIRS="core core/z80 core/m68k core/ntsc core/sound core/input_hw core/cd_hw core/cart_hw core/cart_hw/svp"
COMMON="streams/file_stream streams/file_stream_transforms vfs/vfs_implementation \
compat/compat_posix_string compat/compat_strcasestr compat/compat_snprintf compat/compat_strl compat/fopen_utf8 \
encodings/encoding_utf file/file_path memmap/memalign string/stdstring"
SOURCES=""
for d in $CORE_DIRS; do
    for f in "$S/$d"/*.c; do SOURCES="$SOURCES /gpgx/$d/$(basename "$f")"; done
done
SOURCES="$SOURCES /gpgx/libretro/libretro.c /gpgx/libretro/deps/zlib-1.2.11/crc32.c"   # crc32: the SMS cartridge database lookup
for f in $COMMON; do SOURCES="$SOURCES /gpgx/libretro/libretro-common/$f.c"; done

# The core and its libretro-common bits: one object each, in parallel. -w: upstream's warnings.
docker exec $C bash -lc "$U mkdir -p /genesis/vm/build/obj /genesis/vm/build/$TARGET && cd /genesis/vm/build/obj && \
  echo '$CC' > flags.new && { cmp -s flags.new flags.txt || { rm -f *.o; cp flags.new flags.txt; }; } && \
  echo $SOURCES | tr ' ' '\n' | xargs -P$JOBS -I{} bash -c ' \
    s={}; o=\$(echo \${s#/gpgx/} | tr / _).o; \
    [ -f \$o ] && [ \$o -nt \$s ] || { emcc $CC -w -c \$s -o \$o || exit 255; }'"

# The glue (always rebuilt: one small file).
docker exec $C bash -lc "$U cd /genesis/vm/build/$TARGET && \
  emcc $CC -c /genesis/vm/src/genesis_web.c -o genesis_web.o"

# Link. No pthreads, no ASYNCIFY: main() blocks only in workerApi.sleep (Atomics.wait on the worker).
# 64 MB to start (cart.rom is 10 MB, plus the core's work areas), growth allowed.
docker exec $C bash -lc "$U cd /genesis/vm/build/$TARGET && rm -f genesis.js genesis.wasm && \
  emcc -O3 -flto -g0 -sINITIAL_MEMORY=64MB -sALLOW_MEMORY_GROWTH=1 -sSTACK_SIZE=1MB \
    -sWASM_BIGINT=1 -sENVIRONMENT=$ENV -sMODULARIZE=1 -sEXPORT_ES6=1 -sEXPORT_NAME=emulator -sEXIT_RUNTIME=1 \
    -sEXPORTED_RUNTIME_METHODS=FS,HEAPU8 ${EXTRA_LDFLAGS:-} \
    genesis_web.o /genesis/vm/build/obj/*.o -o genesis.js"
echo "built $OUT/$TARGET/genesis.js ($(wc -c < "$OUT/$TARGET/genesis.wasm" | tr -d ' ') bytes wasm)"

if [ "$TARGET" = web ]; then
    # 3d-web imports genesis.js (worker.ts) and genesis.wasm (vms.ts, esbuild's file loader).
    E="$P/3d-web/src/vm/emulators"
    mkdir -p "$E"
    cp "$OUT/web/genesis.js" "$OUT/web/genesis.wasm" "$E/"
    echo "installed genesis.{js,wasm} into 3d-web/src/vm/emulators/"
    mkdir -p "$P/3d-web/vms/genesis/files"
    ls "$P/3d-web/vms/genesis/files"/game.* >/dev/null 2>&1 || echo "note: no 3d-web/vms/genesis/files/game.md yet: the game is the user's own (.md / .bin / .gen / .smd; game.sms, game.gg, game.sg for the 8-bit consoles)"
fi
