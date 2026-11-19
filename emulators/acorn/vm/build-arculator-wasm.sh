#!/bin/bash
# Builds Arculator 2.2 (Acorn Archimedes; external-sources/jankfactor.arculator) for WebAssembly in the
# `arculator-wasm-build` Docker container (created from the `buildqemu` image, Emscripten 3.1.50, if missing),
# with emulators/acorn/vm/src/arculator_web.c (the workerApi frontend) in place of the wxWidgets GUI and the
# SDL2 video/sound/input. Incremental (one object per source file, rebuilt when the source is newer).
#
#   build-arculator-wasm.sh web       Browser build for 3d-web's emulator worker: build/web/arculator.{js,wasm},
#                                     installed into 3d-web/src/vm/emulators/ (VM a3010-riscos311, 3d-web/src/vms.ts).
#   build-arculator-wasm.sh websmoke  The same, loadable by Node, for test-web.mjs (stub workerApi).
#
# No CMake: the core's C files are compiled directly (the list is CORE below). Not built: the wx GUI
# (wx-*.cc, wx-sdl2.c, wx-win32.c, win-config.c), SDL (video_sdl2.c, sound_sdl2.c, input_sdl2.c,
# wx-sdl2-joystick.c), the podule loaders (podules-*.c, podules/), hostfs-win.c. src/shim/SDL2/SDL.h stands in
# for SDL's header (keyboard_sdl.h needs only the scan code names). EXTRA_LDFLAGS=--profiling-funcs keeps
# function names in the wasm.
set -euo pipefail

TARGET=${1:-web}
P="$(cd "$(dirname "$0")/../../.." && pwd)"
OUT="$P/emulators/acorn/vm/build"
C=arculator-wasm-build
IMAGE=buildqemu
JOBS=${JOBS:-12}

case $TARGET in
    web)      ENV=worker ;;
    websmoke) ENV=node ;;
    *) echo "unknown target: $TARGET" >&2; exit 1 ;;
esac
# Recreate the container if its bind mount still points at the old <name>-emulation/ folder.
docker inspect -f '{{range .Mounts}}{{.Source}}{{"\n"}}{{end}}' $C 2>/dev/null | grep -qxF "$P/emulators/acorn" \
    || docker rm -f $C >/dev/null 2>&1 || true
if ! docker ps --format '{{.Names}}' | grep -qx $C; then
    docker rm -f $C >/dev/null 2>&1 || true
    docker run -d --name $C -v "$P/external-sources/jankfactor.arculator:/arc" -v "$P/emulators/acorn:/acorn" \
        --entrypoint sleep "$IMAGE" infinity >/dev/null
fi

# The image sets CFLAGS/CXXFLAGS/LDFLAGS (pthread, ASYNCIFY, mimalloc) for other projects: drop them.
U="unset CFLAGS CXXFLAGS LDFLAGS MAKEFLAGS;"

CORE="82c711 82c711_fdc arm bmu cmos colourcard config cp15 ddnoise debugger debugger_swis disc disc_adf disc_apd \
disc_fdi disc_hfe disc_jfd disc_mfm_common disc_scp ds2401 eterna fdi2raw fpa g16 g332 hostfs hostfs-unix ide \
ide_a3in ide_config ide_idea ide_riscdev ide_zidefs ide_zidefs_a3k ioc ioeb joystick keyboard lc main mem memc \
podules printer riscdev_hdfc romload sound st506 st506_akd52 timer vidc wd1770"

# -w: the core is warning-heavy.
CF="-O3 -g0 -w -Wno-error=implicit-function-declaration -D_GNU_SOURCE -DRELEASE_BUILD -I/acorn/vm/src/shim -I/arc/src"

# Compile (a make-style newer-than check per file), in parallel.
docker exec $C bash -lc "$U mkdir -p /acorn/vm/build/obj && cd /arc/src && \
  for f in $CORE; do o=/acorn/vm/build/obj/\$f.o; \
    if [ ! -f \$o ] || [ \$f.c -nt \$o ] || [ /acorn/vm/build-arculator-wasm.sh -nt \$o ]; then echo \$f; fi; done | \
  xargs -r -P$JOBS -I{} sh -c 'emcc $CF -c {}.c -o /acorn/vm/build/obj/{}.o || exit 255'"

# Link flags (as VICE's, emulators/c64/vm/build-vice-wasm.sh). No pthreads, no ASYNCIFY: main() blocks only
# in workerApi.sleep (Atomics.wait on the worker).
LINK="-O3 -g0 -sINITIAL_MEMORY=64MB -sALLOW_MEMORY_GROWTH=1 -sSTACK_SIZE=1MB -sUSE_ZLIB=1 -sWASM_BIGINT=1 \
 -sENVIRONMENT=$ENV -sMODULARIZE=1 -sEXPORT_ES6=1 -sEXPORT_NAME=emulator -sEXIT_RUNTIME=1 \
 -sEXPORTED_RUNTIME_METHODS=FS,HEAPU8 ${EXTRA_LDFLAGS:-}"

docker exec $C bash -lc "$U mkdir -p /acorn/vm/build/$TARGET && cd /acorn/vm/build && \
  emcc $CF -c /acorn/vm/src/arculator_web.c -o $TARGET/arculator_web.o && \
  emcc $LINK -o $TARGET/arculator.js obj/*.o $TARGET/arculator_web.o -lm"
echo "built $OUT/$TARGET/arculator.js ($(wc -c < "$OUT/$TARGET/arculator.wasm" | tr -d " ") bytes wasm)"

if [ "$TARGET" = web ]; then
    # 3d-web imports arculator.js (worker.ts) and arculator.wasm (vms.ts, esbuild's file loader).
    E="$P/3d-web/src/vm/emulators"
    cp "$OUT/web/arculator.js" "$OUT/web/arculator.wasm" "$E/"
    echo "installed arculator.{js,wasm} into 3d-web/src/vm/emulators/"
fi
