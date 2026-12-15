#!/usr/bin/env bash
# Build ARMSX2 (native ARM64 PCSX2 fork) for macOS arm64, Release.
# Usage: build-native.sh [source-dir]   (default: external-sources/armsx2)
# Idempotent: re-running reconfigures and rebuilds incrementally.
# Builds computeum-ps2 (our headless NFB1 host, emulators/ps2/host, via ARMSX2's EXTERNAL_FRONTEND_DIR hook)
# and the gsrunner (GS dump replayer). Qt frontend is opt-in: QT=1.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
SRC="${1:-$ROOT/external-sources/armsx2}"
BUILD="$SRC/build-arm64"
PREFIX="$(brew --prefix)"

# Build deps (brew). Already present on the dev Mac except shaderc.
for p in cmake ninja ccache libpng jpeg-turbo zstd lz4 webp freetype shaderc plutovg plutosvg sdl3 molten-vk libzip; do
  brew list --versions "$p" >/dev/null 2>&1 || brew install "$p"
done

QTARGS=(-DENABLE_QT_UI=OFF)
TARGETS=(computeum-ps2 pcsx2-gsrunner)
if [ "${QT:-0}" = 1 ]; then
  QTARGS=(-DENABLE_QT_UI=ON -DENABLE_QT_DEBUGGER=OFF)
  TARGETS=(computeum-ps2 pcsx2-qt pcsx2-gsrunner)
  PREFIX="$PREFIX;$(brew --prefix qt)"
fi

cmake -G Ninja -S "$SRC" -B "$BUILD" \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_OSX_ARCHITECTURES=arm64 \
  -DCMAKE_PREFIX_PATH="$PREFIX" \
  -DDISABLE_ADVANCE_SIMD=ON \
  -DCMAKE_INTERPROCEDURAL_OPTIMIZATION=OFF \
  -DCMAKE_DISABLE_PRECOMPILE_HEADERS=ON \
  -DENABLE_TESTS=OFF -DENABLE_GSRUNNER=ON \
  -DEXTERNAL_FRONTEND_DIR="$ROOT/emulators/ps2/host" \
  -DCMAKE_C_COMPILER_LAUNCHER=ccache -DCMAKE_CXX_COMPILER_LAUNCHER=ccache \
  "${QTARGS[@]}"
ninja -C "$BUILD" "${TARGETS[@]}"

# gsrunner looks for <exe dir>/resources
ln -sfn "$SRC/bin/resources" "$BUILD/pcsx2-gsrunner/resources"
echo "Built: $BUILD/external-frontend/computeum-ps2"
echo "Built: $BUILD/pcsx2-gsrunner/pcsx2-gsrunner"
