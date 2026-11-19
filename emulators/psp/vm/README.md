# PPSSPP (PSP) for WebAssembly

The PPSSPP port (`external-sources/ppsspp`, its libretro core): the IR interpreter plus the software
renderer (SoftGPU), whose drawing runs on pthreads (4 by default, see Threads); everything else runs on the
emulator's one thread. A single-threaded build is kept as the fallback. No JIT, no fastmem, no GL/WebGL. (Until
the Performance work below, upstream's libretro core silently forced the plain interpreter on Emscripten.)

| Path | What it is |
| --- | --- |
| `build-ppsspp-wasm.sh` | Builds the core and links the frontend (targets below) |
| `src/ppsspp_main.c` | The frontend: headless test/benchmark host (default) or web host (`-DPP_WEB_HOST`) |
| `test-web.mjs` | Smoke test of the web host under Node, with a stub `workerApi` |
| `bench.sh` | Unpaced throughput benchmark (median of 3), see Performance |
| `check.sh` | pspautotests correctness checks (diff against `.expected`) |
| `build/{node,node-mt,web,web-st,websmoke,websmoke-mt}/` | Build outputs |

## Building

```sh
emulators/psp/vm/build-ppsspp-wasm.sh node         # build/node/ppsspp.{js,wasm}: Node, NODERAWFS, single-threaded
emulators/psp/vm/build-ppsspp-wasm.sh node-mt      # build/node-mt/ppsspp.{js,wasm,worker.js}: the same with pthreads
emulators/psp/vm/build-ppsspp-wasm.sh web          # build/web/ppsspp.{js,wasm,worker.js} (pthreads), installed into 3d-web
emulators/psp/vm/build-ppsspp-wasm.sh web-st       # build/web-st/ppsspp-st.{js,wasm}: single-threaded, installed as the fallback
emulators/psp/vm/build-ppsspp-wasm.sh websmoke     # the web host, loadable by Node (for test-web.mjs); websmoke-mt: pthreads
```

The threaded targets (`web`, `*-mt`) need a core compiled with `-pthread` (`EMSCRIPTEN_THREADS=1`). It is built
in a copy of the sources inside the container (`/build/ppsspp-mt`), which every build refreshes from the tree with
`tar` (mtimes kept, objects excluded, so make stays incremental); the single-threaded core stays in the tree as
before. A new container means a full threaded core build (about 6 minutes). `CLEAN=1` cleans whichever core the
target uses.

The builds run in the Docker container `ppsspp-wasm-build`, made from the `buildqemu` image (Emscripten 3.1.50,
amd64 under emulation). It mounts `external-sources/ppsspp` at `/ppsspp` and `emulators/psp` at `/psp`. The core
is built with `emmake make platform=emscripten` in `libretro/` into a static `ppsspp_libretro_emscripten.a`
(objects next to the sources, as the core's Makefile does), then the frontend links against it. The image's
`CFLAGS`/`CXXFLAGS`/`LDFLAGS` (pthread, ASYNCIFY, mimalloc) are unset. A clean core build takes about 5 minutes.

The core's Makefile has no header dependency tracking: after editing a core header, delete the affected `.o`
files (or run with `CLEAN=1`). `EXTRA_LDFLAGS="--profiling-funcs -O1"` gives readable wasm stack traces.

Submodules needed (the script inits any that are missing, `--depth 1`): `libretro/libretro-common`, `ext/armips`,
`ext/glslang`, `ext/SPIRV-Cross`, `ext/miniupnp`, `ext/zstd`, `ext/cpu_features`, `ext/rcheevos`, `ext/libchdr`,
`ext/lua`, `ext/aemu_postoffice`, `ext/OpenXR-SDK` (headers), `ext/rapidjson`, and `pspautotests` (tests and
demos). `Makefile.common` compiles most of these unconditionally; they are linked in but unused here.

Link (single-threaded): `-O3 -msimd128 -mnontrapping-fptoint -mbulk-memory -sINITIAL_MEMORY=768MB -sALLOW_MEMORY_GROWTH=1
-sMAXIMUM_MEMORY=2GB -sUSE_ZLIB=1`. Threaded: `-pthread -sPTHREAD_POOL_SIZE=8 -sDEFAULT_PTHREAD_STACK_SIZE=1MB
-sINITIAL_MEMORY=1024MB` and no growth (see Threads). C++ exceptions are not caught (Emscripten's default). The core only catches them in Lua, HTTP
parsing and texture replacement, none of which run here. wasm SIMD is required (the core's SSE code goes
through Emscripten's SSE-on-SIMD128 headers, as the upstream emscripten platform already did).

## Running

```sh
node build/node/ppsspp.js [--cpu="IR JIT"|Interpreter] [--ppm=frame.ppm] [--warmup=N] [--quiet] content [frames]
node build/node-mt/ppsspp.js [--threads=N] ...                # N SoftGPU drawing threads (default 4, max 7, 0 = inline)
node build/node/ppsspp.js --nand=DIR [--install-firmware=EBOOT.PBP] [--shots=5,10,20] [--shot-prefix=P] \
    [--press=12:right,15:cross] [-] [frames]                  # the XMB (below)
node test-web.mjs [--disk] [content|-] [frames] [out.ppm]   # websmoke build (SMOKE_BUILD=build/websmoke-mt); default: demos/cube.pbp
```

The emulated program's stdout, stderr and "emulator:" debug output go to stdout, so a pspautotests run can
be diffed against its `.expected` file. The run stops when the program exits (`sceKernelExitGame`).

```sh
cd external-sources/ppsspp/pspautotests/tests/cpu/cpu_alu
node ../../../../../../emulators/psp/vm/build/node/ppsspp.js --quiet cpu_alu.prx | diff - cpu_alu.expected
```

## Performance

Kept changes behind the current build (all in `external-sources/ppsspp`, see Core changes): the IR interpreter
really enabled on Emscripten (upstream forced the plain interpreter; 3dstudio 3.4x), SoftGPU SSE paths on wasm, and
`-mnontrapping-fptoint -mbulk-memory` (needs `CLEAN=1` when changed). `bench.sh` = median of 3, Node, unpaced.
Results, benchmark tables, the threads benchmark and CPU profiles (XMB is ~87 % SoftGPU, 3dstudio ~85 %
`IRInterpret`): `docs/archive/psp-notes-2026-11.md`.

### Threads (SoftGPU drawing on pthreads, 2026-11-18)

SoftGPU's `BinManager` bins primitives into screen tiles and draws them as tasks on the `ThreadManager`'s compute
threads; until now those tasks ran inline (`PPSSPP_NO_THREADS`). The threaded build gives the ThreadManager real
threads again and nothing else: the loader, sceIo, the SAS thread, the debugger flush, the firmware installer and
dedicated-thread tasks keep running inline in both builds (`ppsspp_config.h` defines `PPSSPP_NO_THREADS` on all
Emscripten builds, plus `PPSSPP_THREAD_POOL` with `-pthread`).

- **ThreadManager** (`PPSSPP_THREAD_POOL`): N compute threads plus 1 IO thread instead of a count from the host's
  cores (N from `ppsspp_set_render_threads`, at most 7; 0 runs tasks inline as before). `DEDICATED_THREAD` tasks
  still run inline, as each would need a thread of its own.
- **The pool**: the emulator's thread runs `main()` in a loop and never yields to the event loop, so a thread can
  only start if its worker was spawned before `main()`: `-sPTHREAD_POOL_SIZE=8` (7 drawing + 1 IO), loaded before
  the program starts, as 86Box's build. The workers block in `Atomics.wait`; the emulator's thread does too when
  it waits for drawing (BinManager's sync points: display reads, framebuffer copies, texture-from-render-target),
  which is fine in a worker and in Node. Upstream's linger (spinning) stays off on this platform.
- **Setting**: frontend arg `--threads=N` (Node and web). The web host defaults to 4, or logical cores - 2 on
  smaller hosts (at least 1), and logs `PSP renderer: N drawing threads` to the console. In the app:
  `?vm_args=--threads=6`.
- **Memory**: shared memory is fixed at 1 GB (`MT_MEMORY=` to change it). Growing a shared heap makes every JS
  heap view slower and needs re-fetching after growth (stale views in `worker.ts`); fixed memory avoids both, as
  86Box does. The XMB (55 s with navigation) also ran at 768 MB fixed; 1 GB leaves headroom for real games (the
  single-threaded build may grow to 2 GB). Browsers commit shared memory lazily, so the reservation is mostly
  address space.
- **Size**: web wasm 10.95 MB (single) -> 11.06 MB (threaded, +107 KB), js 157 KB -> 174 KB, plus
  `ppsspp.worker.js` (2 KB).
- **Frontend**: video and audio stay on the emulator's thread (the frame is read after `retro_run` returns, when
  the core has synced its drawing); only the core's drawing tasks run on the workers, and they call no JS.

Threads benchmark (XMB 2.3-2.9x with 4 threads; CPU-bound workloads unchanged) and correctness checks:
`docs/archive/psp-notes-2026-11.md`.

### Bigger levers (assessed, not built)

- **Threads**: done, see Threads above (XMB 2.3-2.9x with 4 drawing threads).
- **IR → wasm JIT**. 85 % of a CPU-bound game's time is `IRInterpret`. Design, following
  `emulators/pc/docs/86box-wasm-jit-design.md` and the QEMU wasm TCG backend: a new `IRNativeBackend` (as the
  ARM64/x86/RISC-V ones in `Core/MIPS/IR/IRNativeCommon.cpp`) that turns each IR block into a wasm function
  (MIPS registers in `MIPSState` addressed off one pointer param, or cached in wasm locals within the block;
  loads/stores `i32.load offset=base (addr & 0x0FFFFFFF)`; exits return the next PC; uncommon IR ops call the
  interpreter's handler through the function table). Batches of blocks are compiled per
  `WebAssembly.Module` (synchronous, in the emulator worker), slots in the indirect function table; the
  dispatcher calls through the table; the block shadow holds the table index. Invalidation through the
  existing `IRBlockCache`. Expected 3-5x on the CPU part, so 3dstudio-type games about 2.5x (0.15 + 0.85/4),
  the XMB about +6 %. Effort: weeks (the 86Box backend is the closest precedent).
- **WebGL2 renderer** (PPSSPP's GLES backend through OffscreenCanvas in the worker). Feasible in principle:
  Emscripten maps GLES3 to WebGL2 and OffscreenCanvas works in workers. But the core's GLES path wants its own
  render thread (`useEmuThread` in libretro.cpp when the context is GLES), the frontend would have to give the
  canvas to the worker and present from there instead of the SharedArrayBuffer screen, PPSSPP's shader
  generator needs testing on WebGL2's GLSL ES 3.0, and readbacks (render-to-texture, framebuffer effects) are
  slow on WebGL. It would remove nearly all of the XMB's 87 % GPU time; for accuracy SoftGPU stays the
  reference. Large effort, highest ceiling for 3D games.

## The XMB (official firmware)

The PSP's own menu boots from an official Sony firmware, which the user supplies as a system software updater
(`PSP/GAME/UPDATE/EBOOT.PBP`, e.g. 6.61). **Nothing of the firmware is in this repository or in any build output,
and it must never be put there**: it is copyrighted Sony software. Tests reference the user's file where it is
and unpack it into a scratch directory outside the project. In the app it stays in the user's browser.

- **Install**: `--install-firmware=PBP` calls the core's `ppsspp_install_firmware`, which runs upstream's
  `InstallFirmware` (`Core/Util/PSARUnpack.cpp`) synchronously, as the app's `InstallUpdateScreen` does: the model
  from `EmulatedModelGeneration()` (PSP-2000 by default), unpack to `<nand>/install-staging`, swap into place,
  `.nomedia`, `flash1/vsh/theme`. 6.61: 330 files, 24 MB, about 0.5 s under Node.
- **Boot**: `retro_load_game(NULL)` (no content; the core now sets `SET_SUPPORT_NO_GAME`) boots
  `<nand>/flash0/vsh/module/vshmain.prx`. An `.iso/.cso/.chd` boots the XMB too, with the disc in the drive, when
  a firmware is installed (without one it boots the disc directly, HLE, as before). ELF/PBP/PRX boot directly.
  Like headless `--vsh`, the registry's `category_version` is set from the installed firmware's version each boot.
  The rest (firmware modules, `mpeg_vsh`, the UMD drive) is upstream's normal VSH path in `PSP_InitStart`.
- **XMB to game and back**: after `PSP_RunLoopWhileState()`, a stopped core with a `PSP_TakeBootRequest` is shut
  down and restarted with the request applied. Otherwise `CORE_POWERDOWN` now stays stopped (before, it was set
  back to running). Not tested yet (no game to launch from the XMB).
- **NAND root**: `--nand=DIR` (`ppsspp_set_nand_root`, before `retro_init`); default `<save dir>/PSP/NAND`.

Results (verified 2026-11-18, Node 26, Apple Silicon, 6.61 updater, scratch NAND in `/private/tmp`):

- The XMB's menu is up by 10 s emulated (5 s shows the boot animation). Shots: `build/xmb_{5,10,20,40}s.png`.
- Speed 134 % of real time over 40 s (146 % in the first 5 s, 120-137 % later), so it runs full speed in the app.
- `--press=10:left,12:right,13:right,15:cross`: the cursor moves Game > Video, then to Network, and Cross opens the
  Internet Browser (`build/xmb_nav.png`, three frames side by side). Nothing aborted, so no new no-thread fixes
  were needed. Log noise: `ScePafJob` thread options, an unresolved `sceMSAudio_driver` import, no ffmpeg
  (`sceVideocodecOpen` fails, so videos and the XMB's video previews don't play), and "Vertex decoder JIT failed"
  warnings (harmless: it falls back to the interpreter).

## In the 3d-web app

`build-ppsspp-wasm.sh web` copies `ppsspp.{js,wasm,worker.js}` into `3d-web/src/vm/emulators/`, and `web-st`
copies `ppsspp-st.{js,wasm}` next to them. It also copies the demo
`pspautotests/demos/cube.pbp` into `3d-web/vms/psp-homebrew/files/` (local data, like the other VMs' files).
This is the PSPSDK's `gu/cube` sample, which is BSD licensed. The pspautotests repo itself has no licence yet,
so only this PSPSDK sample is used. No commercial games or Sony firmware are used.

- `vms.ts`: `PSP_HOMEBREW` (id `psp-homebrew`, emulator `ppsspp`, files `cube.pbp`, args `/cube.pbp`).
- `vm/worker.ts`: `ppsspp` (threaded; its thread workers load through the same blob-URL `Worker` wrapper as
  86Box's) and `ppsspp-st`.
- `vms.ts` `singleThreaded: { emulator: 'ppsspp-st', wasmUrl }`, which `vm/host.ts` uses instead when the page is
  not cross-origin isolated or with `?vm_st=1`. (Today the page refuses to start any VM without isolation, since
  the screen and input buffers are SharedArrayBuffers, so in practice it's the `?vm_st=1` switch.)
- `machines.ts`: `sony-psp` (os 'Homebrew'):
  - The picture is drawn on the `Display` mesh at 480:272.
  - `Plastic Screen Overlay` is marked as glass.
  - The model has no power switch (the real one is on the side), so the HOME button (`button9_low`) switches
    the PSP on and off (latching).
- `vm/host.ts` uses PC scan codes, `capture.ts` names the machine "PSP", and `credits.ts` credits PPSSPP
  (GPL-2.0) and the PSPSDK sample (BSD).

Keys (click the screen first):

| Key | PSP |
| --- | --- |
| Arrows | D-pad |
| Z / X / A / S | Cross / Circle / Square / Triangle |
| Q / W | L / R |
| Enter | Start |
| Shift or Backspace | Select |
| I / J / K / L | Analog stick |

**PSP start-up** (`3d-web/src/psp-picker.ts`, using `bios-picker.ts`'s dialog): HOME asks "XMB" or "Cube demo".
XMB without a kept firmware asks for the updater EBOOT.PBP (drop it, or choose a file; it checks the PBP has a
`PSAR` archive) with a "Remember it in this browser" box. The worker gets it as `/firmware.pbp` and the args
`--xmb --nand=/nand --install-firmware=/firmware.pbp`; the frontend installs it, deletes the updater, and calls
`workerApi.storeTree('/nand')`, which posts the files that are new or changed (size and mtime) to the page, which
puts them in IndexedDB (`computeum-psp-nand`, one record per file, keyed `nand/flash0/...`). It calls it again
every 600 frames, for flash1 writes. Next time HOME boots the XMB straight away: the kept files go in as
`extraFiles` under `nand/` (about 24 MB). The menu's "PSP start-up…" switches the default (XMB or cube), installs
another firmware or forgets the kept one. Unticking Remember runs the XMB for this session only.

Verified in Claude's built-in browser at http://localhost:5173/?machine=sony-psp: install from the dialog, then
the XMB on the PSP's screen at 100 % speed (`build/browser_xmb.png`); Right, Down, Z (Cross: into Internet Search)
and X (Circle: back) all work (`build/browser_xmb_nav.png`); 330 files kept in IndexedDB; after a reload HOME
boots the kept XMB without asking. The drop itself was not automated: the test fed the file to the dialog's file
input with JavaScript (a `DataTransfer` built from the file, served briefly from a local port outside the project).

The page's reset button handling (`consumeReset`) is wired, but the PSP has no reset button.

Other content: put a homebrew `.pbp`/`.elf`/`.prx`, or an `.iso`/`.cso`, in the VM's `files` and its path in
`args`. A big ISO can go in as a chunked disk instead: the frontend's VFS reads it by file name through
`workerApi.disks`. With `args: []`, the screen shows a "no game loaded" card. For the XMB, see above.

## Core changes (external-sources/ppsspp, uncommitted)

`git diff --stat`: 19 files, +344/-42.

- **Build**
  - `libretro/Makefile`, `platform=emscripten`:
    - The output is a static `.a` instead of `.bc`.
    - `WITH_DYNAREC := 0`.
    - `EMSCRIPTEN_WASM_FEATURES ?= -mnontrapping-fptoint -mbulk-memory` (Performance).
    - `-pthread` is dropped unless `EMSCRIPTEN_THREADS=1`.
    - Per-file flags for `ext/aemu_postoffice`: `SO_NOSIGPIPE` doesn't exist in Emscripten, and
      `-U__unix__` avoids `pthread_setname_np`.
  - `libretro/Makefile.common`: no `HAVE_STRONG_GETAUXVAL` and no `cpu_features/hwcaps.c` on emscripten
    (there is no `sys/auxv.h`).
- **Platform**
  - `ppsspp_config.h`: `PPSSPP_NO_THREADS` on every Emscripten build, and `PPSSPP_THREAD_POOL` with pthreads.
  - `Common/CommonFuncs.h`: no `<x86intrin.h>` or `__rold`/`__rord` on Emscripten. `ppsspp_config.h` treats
    Emscripten as x86, but those headers and builtins don't exist there.
  - `Core/MIPS/MIPS.cpp`: no MXCSR on wasm, so it uses the generic `fesetround` fallback. Rounding modes and
    flush-to-zero are therefore not emulated (the `fpu` test differences in `docs/archive/psp-notes-2026-11.md`).
- **JIT**
  - `Core/MIPS/JitCommon/JitCommon.cpp`: no x64 JIT backend on Emscripten, so it uses the IR interpreter.
  - `libretro/libretro.cpp`: `ppsspp_cpu_core` applies on Emscripten (upstream forced the plain interpreter);
    `SYSPROP_CAN_JIT` is false there.
  - `GPU/Common/VertexDecoderCommon.h`: no vertex-decoder JIT on Emscripten. Also adds `GetSpaceLeft()` to the
    no-JIT stub, which upstream was missing.
- **SoftGPU**: `GPU/Software/{Rasterizer,Lighting,TransformUnit}.cpp` take their SSE paths on wasm too (they
  were off on 32-bit x86, which Emscripten counts as).
- **Memory** (`Common/MemArenaPosix.cpp`)
  - The `NO_MMAP` path allocated 0x0A000000 bytes, but views go up to 0x0C000000 with 64 MB of RAM. It now
    allocates 256 MB (the whole 32-bit `MEMVIEW32_MASK` range), once.
  - Emscripten already defines `MASKED_PSP_MEMORY`, which folds the kernel and uncached mirrors.
  - Mirrors the mask doesn't fold (VRAM's 0x04200000/0x04400000/0x04600000) are separate memory here, not
    mirrors.
  - There is no Media Engine (as on other masked platforms).
  - The IR block shadow is another 256 MB `mmap` (Emscripten turns it into `malloc`, and `mprotect` is a no-op).
  - Proposed later: a smaller block shadow and real VRAM mirrors.
- **No threads** (`PPSSPP_NO_THREADS`, every Emscripten build)
  - `Common/Thread/ThreadManager.cpp`: starts no threads, and tasks run inline in `EnqueueTask`. It reports
    one looper thread. With pthreads (`PPSSPP_THREAD_POOL`), N compute threads + 1 IO thread (see Threads);
    dedicated-thread tasks still inline.
  - `libretro/libretro.cpp`: `ppsspp_set_render_threads(n)` (`#ifdef __EMSCRIPTEN__`); with the pool, `retro_init`
    passes it to `ThreadManager::Init` instead of the host's core count.
  - `Core/System.cpp`: the loader "thread" runs inline, and `PSP_InitUpdate` "joins" it.
  - `Core/HLE/sceIo.cpp`: no IO thread. `AsyncIOManager` runs its events inline (its existing non-threaded
    mode).
  - `Core/Debugger/MemBlockInfo.cpp`: no flush thread, so flushes happen inline. `join` is guarded.
  - `Core/Config.cpp`: the separate SAS thread is off by default.
  - `Common/Thread/ThreadUtil.cpp`: does not name threads.
- **XMB** (`libretro/libretro.cpp`, ported from an earlier fork's libretro changes onto current upstream)
  - `SET_SUPPORT_NO_GAME`; `ChooseBootTarget` (no content or a UMD image with firmware: `vshmain.prx`, disc in
    `mountIso`), `coreParam.nandRoot`, registry `category_version` from the installed firmware.
  - Boot requests (XMB to game, game to XMB) restart the core in `EmuFrame`; `CORE_POWERDOWN` stays stopped.
  - `#ifdef __EMSCRIPTEN__`: `ppsspp_set_nand_root`, `ppsspp_install_firmware`, `ppsspp_installed_firmware`.
  - `Core/Util/PSARUnpack.cpp`: with `PPSSPP_NO_THREADS`, no `NewFileWriter` (its 8 writer threads); files are
    written inline, the checked way.
- **Frontend hooks** (`libretro/libretro.cpp`, `#ifdef __EMSCRIPTEN__`)
  - The program's stdout, stderr and debug channel go to the host's stdout/stderr (through
    `Core_RegisterDebugOutputListeners`).
  - `RETRO_ENVIRONMENT_SHUTDOWN` is sent when the program exits (`CORE_POWERDOWN`).

The libretro software context already existed: without a HW context (the frontend refuses `SET_HW_RENDER`), the
core uses `LibretroSoftwareContext`, which outputs XRGB8888 frames through `retro_video_refresh`. The frontend also
sets `ppsspp_software_rendering=enabled` and `ppsspp_depth_raster=off`, because the HW renderers' depth
rasterizer would start a thread.

## Known gaps

- XMB: no ffmpeg, so no video (XMB previews, UMD Video, PMF). The XMB launching a game (boot requests) is
  untested. Registry settings changed in the XMB map to PPSSPP config settings, which the libretro core does not
  save, so they don't survive a restart (flash1 files would, but the XMB wrote none in the tests). The install
  leaves an empty `install-staging` folder in the NAND (its delete fails under Emscripten's FS; harmless).
- The web host's short key presses are latched for 3 frames, so a key pressed and released between two frames
  still reaches the guest.

- Other `std::thread` users not on the paths tested above will abort if reached: save dialog IO, the ahead-reading
  caching file loaders, the sceSas thread if enabled, savestates' worker, CRC reporting. Most need the same inline
  treatment as above.
- No PPSSPP assets (`ppge_atlas.zim`, fonts), so PPGe (system dialogs) isn't drawn and `sceFont` has no fonts. They
  could go in the VM's files under `/tmp/ppsspp-system/PPSSPP/`.
- The frame is 480x270, not 272, because the core's libretro geometry crops 2 lines (`bDisplayCropTo16x9`).
- The build leaves `.o` files inside the `ext/armips` and `ext/cpu_features` submodules, so they show as modified.
