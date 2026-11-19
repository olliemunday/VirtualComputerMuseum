#!/bin/bash
# Builds the Amiga emulator in external-sources/fs-uae (the WinUAE Unix port: CMakeLists.txt + od-unix/) for
# WebAssembly in the `uae-wasm-build` Docker container (created from the `buildqemu` image, Emscripten 3.1.50,
# if missing), and links it with emulators/amiga/vm/src/uae_web.cpp (the workerApi host layer). Incremental.
#
#   build-uae-wasm.sh web        Browser build for 3d-web's emulator worker: build/web/uae.{js,wasm}. UAE's main()
#                                runs on the worker and talks to globalThis.workerApi. NOT installed into 3d-web yet.
#   build-uae-wasm.sh websmoke   The same, loadable by Node, for test-web.mjs (stub workerApi).
#
# The core is configured once with emcmake, out of tree, into build/obj, with every optional CMake feature off
# (no SDL3, so od-unix/video_null.cpp is picked, and no Qt, networking, Lua, CAPS, CHD, archives, PPC, ...; see
# README.md). Only the object libraries are built (winuae_core, plus winuae_86box and winuae_86box_video: the
# x86 bridgeboard, DraCo and 86Box video cards have no CMake switch); the final link is done here from their
# objects, leaving out od-unix/video_null.cpp (uae_web.cpp implements the same od-unix/video.h API).
# EXTRA_LDFLAGS=--profiling-funcs keeps function names in the wasm.
set -euo pipefail

TARGET=${1:-web}
P="$(cd "$(dirname "$0")/../../.." && pwd)"
S="$P/external-sources/fs-uae"
OUT="$P/emulators/amiga/vm/build"
C=uae-wasm-build
IMAGE=buildqemu
JOBS=${JOBS:-12}

case $TARGET in
    web)      ENV=worker ;;
    websmoke) ENV=node ;;
    *) echo "unknown target: $TARGET" >&2; exit 1 ;;
esac
# Recreate the container if its bind mount still points at the old <name>-emulation/ folder.
docker inspect -f '{{range .Mounts}}{{.Source}}{{"\n"}}{{end}}' $C 2>/dev/null | grep -qxF "$P/emulators/amiga" \
    || docker rm -f $C >/dev/null 2>&1 || true
if ! docker ps --format '{{.Names}}' | grep -qx $C; then
    docker rm -f $C >/dev/null 2>&1 || true
    docker run -d --name $C -v "$S:/uae" -v "$P/emulators/amiga:/amiga" \
        --entrypoint sleep "$IMAGE" infinity >/dev/null
fi

# The image sets CFLAGS/CXXFLAGS/LDFLAGS (pthread, ASYNCIFY, mimalloc) for other projects: drop them.
U="unset CFLAGS CXXFLAGS LDFLAGS MAKEFLAGS;"

# Every optional feature off. ZLIB is required by the CMake file, and specialmonitors.cpp includes png.h
# whatever the options say: both come from Emscripten's ports (built into the cache).
OPTS=""
for o in BUILD_EXECUTABLE WITH_SDL3 WITH_SLIRP WITH_SANA2 WITH_UAENET_PCAP WITH_PROWIZARD WITH_QT_UI \
    WITH_INTEGRATED_QT_UI WITH_LIBPNG WITH_PRINTER_EMULATION WITH_ARCHIVES WITH_UAENATIVE WITH_LUA WITH_CAPS \
    WITH_FLOPPYBRIDGE BUILD_FLOPPYBRIDGE_PLUGIN WITH_CHD WITH_CHD_FLAC WITH_LIBMPEG2 WITH_BSDSOCKET WITH_UAESCSI \
    WITH_UAESERIAL WITH_SAMPLER WITH_NATIVE_HARDDRIVES WITH_NATIVE_CD WITH_NATIVE_SCSI WITH_MIDI WITH_MIDIEMU \
    WITH_CPUBOARD WITH_PPC_QEMU BUILD_QEMU_UAE_PLUGIN WITH_DSP WITH_AVIOUTPUT WITH_VIDEOGRAB WITH_FFMPEG \
    WITH_OPENGL_SHADER_PIPELINE BUNDLE_DRIVE_SOUNDS WITH_JIT WITH_X86_DYNAREC; do
    OPTS="$OPTS -DWINUAE_UNIX_$o=OFF"
done
for o in FREETYPE_FETCH LUA_FETCH LZMA_SDK_FETCH DRIVE_SOUNDS_FETCH QEMU_UAE_BUILDER_FETCH FLOPPYBRIDGE_FETCH; do
    OPTS="$OPTS -DWINUAE_$o=OFF"
done

SYS=/emsdk/upstream/emscripten/cache/sysroot
docker exec $C bash -lc "$U [ -f $SYS/lib/wasm32-emscripten/libz.a ] && [ -f $SYS/lib/wasm32-emscripten/libpng.a ] || \
  embuilder build zlib libpng >/dev/null"
docker exec $C bash -lc "$U mkdir -p /amiga/vm/build/obj && cd /amiga/vm/build/obj && [ -f build.ninja ] || \
  emcmake cmake /uae -G Ninja -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF -DCMAKE_EXPORT_COMPILE_COMMANDS=ON $OPTS \
    -DZLIB_INCLUDE_DIR=$SYS/include -DZLIB_LIBRARY=$SYS/lib/wasm32-emscripten/libz.a \
    -DCMAKE_C_FLAGS='-O3 -sUSE_ZLIB=1 -sUSE_LIBPNG=1' -DCMAKE_CXX_FLAGS='-O3 -sUSE_ZLIB=1 -sUSE_LIBPNG=1' > configure.log"

docker exec $C bash -lc "$U cd /amiga/vm/build/obj && ninja -j$JOBS winuae_core winuae_86box winuae_86box_video > ninja.log 2>&1 || (tail -40 ninja.log; exit 1)"

# The host layer, compiled with the core's own flags and include paths (from the CMake compile database).
FLAGS=$(docker exec $C bash -lc "cd /amiga/vm/build/obj && python3 - <<'EOF'
import json, shlex
for e in json.load(open('compile_commands.json')):
    if e['file'].endswith('od-unix/video_null.cpp'):
        a = shlex.split(e['command'])
        keep = [x for x in a[1:] if x.startswith(('-D', '-I', '-std', '-W', '-f'))]
        print(' '.join(shlex.quote(x) for x in keep))
        break
EOF")

# Link flags. 128 MB initial memory: the core's static data alone is 85 MB. No pthreads, no ASYNCIFY: main() blocks only in workerApi.sleep (Atomics.wait on the worker).
LINK="-O3 -g0 -sINITIAL_MEMORY=128MB -sALLOW_MEMORY_GROWTH=1 -sSTACK_SIZE=8MB -sUSE_ZLIB=1 -sUSE_LIBPNG=1 -sWASM_BIGINT=1 \
 -sENVIRONMENT=$ENV -sMODULARIZE=1 -sEXPORT_ES6=1 -sEXPORT_NAME=emulator -sEXIT_RUNTIME=1 \
 -sEXPORTED_RUNTIME_METHODS=FS,HEAPU8 ${EXTRA_LDFLAGS:-}"

docker exec $C bash -lc "$U mkdir -p /amiga/vm/build/$TARGET && cd /amiga/vm/build/obj && \
  em++ -O3 $FLAGS -c /amiga/vm/src/uae_web.cpp -o /amiga/vm/build/$TARGET/uae_web.o && \
  find CMakeFiles/winuae_core.dir CMakeFiles/winuae_86box.dir CMakeFiles/winuae_86box_video.dir -name '*.o' ! -name 'video_null.cpp.o' | sort > /amiga/vm/build/$TARGET/objs.txt && \
  em++ $LINK @/amiga/vm/build/$TARGET/objs.txt /amiga/vm/build/$TARGET/uae_web.o -o /amiga/vm/build/$TARGET/uae.js"
echo "built $OUT/$TARGET/uae.js ($(wc -c < "$OUT/$TARGET/uae.wasm" | tr -d " ") bytes wasm, $(wc -c < "$OUT/$TARGET/uae.js" | tr -d " ") bytes js)"
