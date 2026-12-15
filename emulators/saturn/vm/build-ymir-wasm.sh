#!/bin/bash
# Builds the Ymir Sega Saturn core (external-sources/Ymir, untouched) for WebAssembly in the
# `ymir-wasm-build` Docker container (created from the `buildqemu` image, Emscripten 3.1.50, if missing),
# and links it with emulators/saturn/vm/src/ymir_main.cpp. Uses emulators/saturn/vm/Makefile, not
# Ymir's CMake. Incremental; safe to re-run.
#
#   build-ymir-wasm.sh node      Headless Node.js build with direct host file access (NODERAWFS):
#                                emulators/saturn/vm/build/node/ymir.js
#                                node ymir.js [--bios=IPL.bin|bench] [--ppm=out.ppm] [--warmup=N] [disc|-] [frames]
#   build-ymir-wasm.sh web       Browser build: emulators/saturn/vm/build/web/ymir.{js,wasm}; main() talks to
#                                globalThis.workerApi (3d-web/src/vm/worker.ts conventions). Copied into
#                                emulators/saturn/web/dist/ (standalone page) and 3d-web/src/vm/emulators/
#                                (not wired into 3d-web's vms.ts yet).
#
# Software VDP renderer, single-threaded (threaded VDP1/VDP2/deinterlacer defaults patched off in a
# build-time overlay copy of configuration.hpp). EXTRA_LDFLAGS=--profiling-funcs keeps function names.
set -euo pipefail

TARGET=${1:-node}
P="$(cd "$(dirname "$0")/../../.." && pwd)"
Y="$P/external-sources/Ymir"
OUT="$P/emulators/saturn/vm/build"
C=ymir-wasm-build
IMAGE=buildqemu
JOBS=${JOBS:-6}   # template-heavy sources (sh2, vdp renderer) at -O3: more jobs risk an OOM kill

case $TARGET in node|web) ;; *) echo "unknown target: $TARGET" >&2; exit 1 ;; esac

docker inspect -f '{{range .Mounts}}{{.Source}}{{"\n"}}{{end}}' $C 2>/dev/null | grep -qxF "$P/emulators/saturn" \
    || docker rm -f $C >/dev/null 2>&1 || true
if ! docker ps --format '{{.Names}}' | grep -qx $C; then
    docker start $C >/dev/null 2>&1 || {
        docker rm -f $C >/dev/null 2>&1 || true
        docker run -d --name $C -v "$Y:/ymir" -v "$P/emulators/saturn:/saturn" \
            --entrypoint sleep "$IMAGE" infinity >/dev/null
    }
fi

# The image sets CFLAGS/CXXFLAGS/LDFLAGS (pthread, ASYNCIFY, mimalloc) for other projects: drop them.
docker exec $C bash -lc "env -u CFLAGS -u CXXFLAGS -u LDFLAGS -u MAKEFLAGS \
  emmake make -f /saturn/vm/Makefile Y=/ymir OUT=/saturn/vm/build TARGET=$TARGET \
  EXTRA_LDFLAGS='${EXTRA_LDFLAGS:-}' -j$JOBS"

echo "built $OUT/$TARGET/ymir.js"

if [ "$TARGET" = web ]; then
    mkdir -p "$P/emulators/saturn/web/dist"
    cp "$OUT/web/ymir.js" "$OUT/web/ymir.wasm" "$P/emulators/saturn/web/dist/"
    cp "$OUT/web/ymir.js" "$OUT/web/ymir.wasm" "$P/3d-web/src/vm/emulators/"
    echo "installed Ymir into emulators/saturn/web/dist/ and 3d-web/src/vm/emulators/"
fi
