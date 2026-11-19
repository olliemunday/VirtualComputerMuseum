#!/bin/bash
# build.sh : build the DingusPPC wasm emulator and install it, with this VM's NVRAM, into 3d-web.
# Needs Docker with the `buildqemu` image (emscripten 3.1.50). Safe to re-run; the build is incremental.
set -e
V="$(cd "$(dirname "$0")" && pwd)"; P="$(cd "$V/../../.." && pwd)"
C=dppc-wasm-build
IMAGE=${DPPC_BUILD_IMAGE:-e9f42c01b8e4}   # buildqemu:latest (refer to it by id: the name lookup fails under OrbStack)

if ! docker ps --format '{{.Names}}' | grep -qx $C; then
    docker rm -f $C >/dev/null 2>&1 || true
    docker run -d --name $C -v "$P/external-sources/dingusppc:/dingusppc" --entrypoint sleep "$IMAGE" infinity >/dev/null
fi
# The image's environment injects pthread/asyncify flags, which must be unset. LTO is broken on 3.1.50.
docker exec $C bash -lc 'unset CFLAGS CXXFLAGS LDFLAGS; cd /dingusppc && \
    if [ ! -f build-wasm/Makefile ]; then mkdir -p build-wasm && cd build-wasm && \
        emcmake cmake -DCMAKE_BUILD_TYPE=Release -DDPPC_WASM_LTO=OFF ..; fi && \
    cd /dingusppc/build-wasm && make dingusppc -j12 2>&1 | tail -2'

cp "$P/external-sources/dingusppc/build-wasm/bin/dingusppc.js" "$P/external-sources/dingusppc/build-wasm/bin/dingusppc.wasm" "$P/3d-web/src/vm/emulators/"
cp "$V/data/iMac-G3-233-nvram.bin" "$P/3d-web/vms/imac-g4-osx-10.1/files/nvram.bin"
echo "installed emulator + NVRAM into 3d-web. Start it with: npm --prefix 3d-web run dev (port 5173)"
