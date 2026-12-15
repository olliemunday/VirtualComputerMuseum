# PlayStation 2 (native emulator, desktop app only)

Runs as a native process behind the Electron app (`3d-web/desktop/`, `docs/native-app-protocol.md`), not wasm.
Findings below checked against the cloned sources (2026-11-24).

## Candidates

| | PCSX2 mainline (`external-sources/pcsx2`, HEAD 4e56d43, 2026-11-23) | ARMSX2 (`external-sources/armsx2`, HEAD 61a4b2b, 2026-11-24) |
|---|---|---|
| ARM64 EE/VU/IOP JIT | No. `pcsx2/arm64/` holds only AsmHelpers, Vif_Dynarec (VIF unpack), Vif_UnpackNEON, RecStubs (`pxFailRel("Not implemented.")`, "recompiler state is stubbed in arm64!"). Interpreters only. | Yes. `pcsx2/arm64/` has iR5900, iR3000A, iCOP2, microVU-*, recVTLB. CMake prints "ARM64 build: EE, IOP, and VU0/VU1 recompilers are all available." |
| Builds macOS arm64 | Yes (interpreter speed) | Yes (done, below) |
| Relation | upstream | Fork. merge-base with upstream master 36907f4 (2026-09-27); 5421 commits ahead, 209 behind (upstream 4e56d43). History deepened and `upstream` remote added locally. |
| Licence | GPL-3.0 | GPL-3.0(+) (`COPYING.GPLv3`, SPDX GPL-3.0+); README says parts were LLM-assisted |
| Platforms | Win/Linux/macOS | README: macOS, Windows, Linux (ARM64 only), Android, iOS. Windows/Linux x64 JIT is the unchanged upstream x86 path (`pcsx2/x86/`), so one codebase covers both archs. |
| 3rdparty | vendored, no submodules to init | vendored, no submodules |

## Decision

ARMSX2. Only candidate with real ARM64 recompilers. On x64 it keeps upstream's x86 JIT, so it serves Windows/Linux too.
Risks: young fork, large divergence (5.4k commits) from upstream, AI-assisted code; macOS desktop path is built by their CI (`.github/workflows/macos_build.yml`) but we have not run a game.

## Frontends / headless templates

- `pcsx2-gsrunner/` (built): headless GS **dump replayer** (`-surfaceless`, `-renderer`, `-dump*`, `-loop`). Not a full emulator host (no BIOS/ISO boot). Useful as a GS/renderer test harness only.
- `pcsx2-sdl/` (best template, NOT built on macOS): SDL3 frontend, 1346 lines (`pcsx2-sdl/Main.cpp`). CLI: boot ISO, `--bios-only`, `--no-fast-boot`, FullscreenUI, SDL3 audio/input from core. Target is Linux kmsdrm handhelds with Vulkan VK_KHR_display / Wayland; root CMakeLists adds it only on `UNIX AND NOT APPLE`. Needs a window-surface path for macOS (SDL3 Metal/Vulkan window) to be usable.
- `pcsx2-libretro/` (2551 lines, `-DENABLE_LIBRETRO=ON`): core as libretro, frame/audio/input callbacks; likely the cleanest model for "raw frames over native protocol". Not tried.
- `pcsx2-eerunner/`, `pcsx2-vurunner/`: JIT-vs-interpreter test tools.
- `pcsx2-qt/`: full Qt UI.
- Mainline has only `pcsx2-qt` and `pcsx2-gsrunner` (no NoGUI/SDL host).

GS renderers on macOS: Metal (`pcsx2/GS/Renderers/Metal`), Vulkan via MoltenVK (bundled by the Qt target; Homebrew `molten-vk` present), Software, Null. OpenGL is disabled on Apple (`USE_OPENGL` only when not APPLE).

## Build (macOS arm64, Release)

`emulators/ps2/vm/build-native.sh [src]` (default `external-sources/armsx2`). Equivalent:

    brew install shaderc            # only extra dep needed; others already present:
                                    # libpng jpeg-turbo zstd lz4 webp freetype plutovg plutosvg sdl3 molten-vk libzip ccache
    cd external-sources/armsx2
    cmake -G Ninja -S . -B build-arm64 -DCMAKE_BUILD_TYPE=Release -DCMAKE_OSX_ARCHITECTURES=arm64 \
      -DCMAKE_PREFIX_PATH="$(brew --prefix)" -DDISABLE_ADVANCE_SIMD=ON -DCMAKE_INTERPROCEDURAL_OPTIMIZATION=OFF \
      -DCMAKE_DISABLE_PRECOMPILE_HEADERS=ON -DENABLE_TESTS=OFF -DENABLE_QT_UI=OFF -DENABLE_GSRUNNER=ON \
      -DCMAKE_C_COMPILER_LAUNCHER=ccache -DCMAKE_CXX_COMPILER_LAUNCHER=ccache
    ninja -C build-arm64 pcsx2-gsrunner
    ln -sfn "$PWD/bin/resources" build-arm64/pcsx2-gsrunner/resources

Binary: `external-sources/armsx2/build-arm64/pcsx2-gsrunner/pcsx2-gsrunner` (Mach-O arm64). Link warnings only (brew dylibs newer than min macOS 11).

Qt frontend NOT built: Homebrew `qt` 6.11.1 ships no `Qt6Config.cmake` (find_package(Qt6) fails), and `kddockwidgets` is not in brew (use `-DENABLE_QT_DEBUGGER=OFF`). Upstream CI builds Qt/ffmpeg/shaderc/MoltenVK from source via `.github/workflows/scripts/macos/build-dependencies-universal.sh`.

## Smoke test

`pcsx2-gsrunner -help` prints "PCSX2 GS Runner Version 2.9.6-1-g61a4b2b2f" and usage. Without the `resources` symlink it exits with "Resources directory is missing". No BIOS or game used; no boot tested.

## Open questions

- Does the armsx2 EE/VU JIT actually run on macOS (MAP_JIT / W^X toggling, entitlements for a bundled Electron helper)? Needs BIOS to test.
- Build `pcsx2-sdl` or `pcsx2-libretro` on macOS and pick one as the host template; need a macOS window/Metal surface or offscreen frame readback to feed raw frames to Electron.
- Windows/Linux x64: untested; relies on upstream x86 path in the fork.
- Fork drift: plan for merging upstream (209 commits behind), or pin a commit.
- User must supply PS2 BIOS (not included, not downloaded).

## computeum-ps2 (headless NFB1 host, `host/`)

Built by `vm/build-native.sh` through ARMSX2's own `EXTERNAL_FRONTEND_DIR` CMake hook (no ARMSX2 patch needed).
Binary: `external-sources/armsx2/build-arm64/external-frontend/computeum-ps2` (+ `resources/` dir beside it: symlinks
to `bin/resources` and our compiled `Metal23.metallib`).

- `Main.cpp`: Host:: callbacks + CPU-thread loop (from pcsx2-libretro). Surfaceless Metal GS, upscale 1x.
  Frame: `Host::BeginPresentFrame()` (GS thread, each vsync, after Merge) copies `g_gs_device->GetCurrent()` into a
  persistent `GSDownloadTexture` (sync Flush), forces A=255, hands it to the writer (latest wins).
  Audio: SPU2 backend `Null`; the CPU thread drains its ring each vsync (`PullFrames`) to s16 AUDIO chunks.
- `Nfb.cpp`: writer thread (status > audio > newest frame; whole messages only), reader thread (16-byte records,
  EOF = shutdown). `Platform*.cpp`: macOS CFRunLoop on main + JIT probe; generic POSIX fallback.
- Tests (no BIOS): `--jit-probe`; `python3 -I host/test-nfb.py -- --test-pattern`;
  `python3 -I host/make-test-gsdump.py t.gs && python3 -I host/test-nfb.py --save-frame f.ppm -- --disc t.gs`
  (GS dumps replay without a BIOS: real GS -> Metal -> readback -> FRAME).

## Boot
The host plays the full BIOS intro (Sony logo, PS2 towers) before the disc, as a real console does; `--fast-boot` skips it.
The BIOS keeps its settings in `<bios>.nvm` next to the BIOS file (the app: `<userData>/ps2/bios/`). A blank one makes the
BIOS run its first-time setup (language, clock) before any disc; once done it is saved and later boots go intro → game.
