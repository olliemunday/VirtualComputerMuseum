# Flycast (Dreamcast) for WebAssembly

The Flycast port (`external-sources/flycast`, upstream Flycast built as its libretro core with CMake): the SH4 and
ARM7 interpreters (no dynarec, no fastmem) and Flycast's GLES3 renderer on WebGL2. Single-threaded. It boots with
the user's own Dreamcast BIOS when one is given (`emulators/dreamcast/Dreamcast/`, local only), else with Flycast's
HLE BIOS (reios). In the 3d-web app it runs Sonic Adventure 2 from the user's own cue/bin by default.

| Path | What it is |
| --- | --- |
| `build-flycast-wasm.sh` | Builds the core and links the frontend (targets below) |
| `src/flycast_main.cpp` | The frontend: headless host (default) or web host (`-DFC_WEB_HOST`) |
| `make-test-elf.py` | Writes `build/test-pattern.elf`, a hand-assembled SH4 test program (see Test content) |
| `test-web.mjs` | Smoke test of the web host under Node, with a stub `workerApi` |
| `link-media.py` | Symlinks the user's BIOS and SA2 cue/bin into `3d-web/vms/` (see In the 3d-web app) |
| `build/{node,web,websmoke}/` | Build outputs |

## Building

```sh
emulators/dreamcast/vm/build-flycast-wasm.sh node      # build/node/flycast.{js,wasm}: Node, NODERAWFS
emulators/dreamcast/vm/build-flycast-wasm.sh web       # build/web/flycast.{js,wasm}: for 3d-web's worker
emulators/dreamcast/vm/build-flycast-wasm.sh websmoke  # the web host, loadable by Node (for test-web.mjs)
python3 emulators/dreamcast/vm/make-test-elf.py        # build/test-pattern.elf
```

The builds run in the Docker container `flycast-wasm-build`, made from the `buildqemu` image (Emscripten 3.1.50,
linux/amd64, so it runs under emulation on Apple silicon and is slow). It mounts `external-sources/flycast` at
`/flycast` and `emulators/dreamcast` at `/dc`. The core is configured once with
`emcmake cmake -DLIBRETRO=ON -DUSE_GLES=ON -DUSE_VULKAN=OFF -DUSE_OPENMP=OFF -DUSE_LUA=OFF -DUSE_BREAKPAD=OFF ...`
into `/build/flycast` inside the container (not the bind mount), built with ninja (`JOBS`, default 6), and every
`.a` in the build tree is linked with the frontend. A new container means a full core build (about 10 minutes
here, the Mac being busy). The image sets `CFLAGS`/`CXXFLAGS`/`LDFLAGS` for other projects, so the script unsets
them. Submodules: only `core/deps/libchdr`, `core/deps/asio` and `core/deps/tinygettext` (recursive) are needed;
the script initialises them. zlib is Emscripten's port (`embuilder build zlib`): the vendored zlib's shared and
static targets are both named `z.a` on Emscripten, which ninja rejects.

Running:

```sh
node build/node/flycast.js [--bios-dir=DIR] [--warmup=N] [--hle|--no-hle] [-v] [content|-] [frames]
node test-web.mjs [content] [frames]                    # needs the websmoke build
VARIANT=lto FLAGS="-flto" build-flycast-wasm.sh node    # a flag trial: own core tree, build/node-lto/
```

The headless build prints, after the timed runs, a CRC of their sound and of system RAM: the sound CRC is the same
on every run of one build, so it shows whether a build change alters what the game does (the RAM CRC is not: it
differs between runs of the same build, probably the real-time clock).

Content is an `.elf` (HLE BIOS only), `.cdi`, `.gdi`, `.chd`, `.cue`... With no content the core needs a real BIOS
(`DIR/dc/dc_boot.bin`, plus `dc_flash.bin`): the HLE BIOS cannot boot to the BIOS menu.

## Decisions

- **Rendering: Flycast's GLES3 renderer on WebGL2, in the emulator worker.** Flycast has no software renderer
  (`core/rend` has gles, gl4, vulkan, dx9, dx11 and norend). The web host creates an `OffscreenCanvas` in the worker,
  gets a `webgl2` context and registers it with Emscripten's GL library (`GL.registerContext`, `GL.makeContextCurrent`),
  so no canvas has to be transferred from the page and no pthread is needed. It answers the core's
  `GET_PREFERRED_HW_RENDER` with `RETRO_HW_CONTEXT_OPENGLES3` and `SET_HW_RENDER` with an FBO of its own
  (RGBA8 + depth24/stencil8, 853x853 = the core's max geometry) as the current framebuffer and
  `emscripten_webgl_get_proc_address` for GL symbols, then calls the core's `context_reset` after `retro_load_game`.
  **Frames go to the page on the GPU (round 4):** for each frame (`RETRO_HW_FRAME_BUFFER_VALID`) the frontend
  copies the picture from the FBO to the canvas's own framebuffer (`glBlitFramebuffer`, scissor off, bindings
  restored), takes `canvas.transferToImageBitmap()` and hands it over with `workerApi.presentBitmap` (a transferred
  `ImageBitmap`, message `bitmap` in `3d-web/src/vm/shared.ts`). `3d-web/src/vm/host.ts` keeps the latest bitmap,
  and once per animation frame draws it into a 2D canvas (one GPU `drawImage`, as the GameCube path) that is the
  screen texture (`setScreenSource(canvas)`, then `markScreenDirty()`). No `glReadPixels`, no CPU copy, and the
  worker never waits for the GPU. Fallback (a host without `presentBitmap`, e.g. `test-web.mjs`, or
  `?vm_args=--readback`): the old path, `glReadPixels` of the frame (flipped to top-down, alpha forced to 255) sent
  through `workerApi.blit` with the same changed-rows scheme as the PS1. Link: `-sMAX_WEBGL_VERSION=2 -sMIN_WEBGL_VERSION=2 -sFULL_ES3=1`. OIT (GL 4.3) is
  not built.
- **No WebGL (Node):** the frontend refuses `SET_HW_RENDER`; a core change lets the Emscripten build go on with the
  null renderer (`norend`: TA lists are parsed, nothing is drawn). The Node build is a CPU/boot test and benchmark.
- **Threads: none.** `flycast_threaded_rendering=disabled`, so `retro_run` runs the emulator for one frame and
  renders it on the calling thread (`Emulator::render` -> `run()`). asio is compiled with `ASIO_DISABLE_THREADS`.
  No SharedArrayBuffer is needed, so memory may grow.
- **Exceptions: native wasm exceptions** (`-fwasm-exceptions` for the core, the frontend and the link). Flycast
  throws and catches in normal operation (FlycastException on load errors, SH4 CPU exceptions in the interpreter,
  `debugger::Stop`); Emscripten's default (`-fignore-exceptions`) turns every throw into an abort.
- **BIOS: the real one if given, else HLE (reios).** `hle_bios` is enabled only when no `dc_boot.bin` is found. The
  web host moves `dc_boot.bin`/`dc_flash.bin` from its working directory (the page's `files`) into `./dc/`, where the
  core looks, and prints "BIOS in use: ...". The only BIOS is the user's own copy in `emulators/dreamcast/Dreamcast/`
  (never downloaded, never copied: symlinked into `3d-web/vms/`, and copied for Node runs only into
  `build/bios-run/dc/`, so the originals are never written by the core).
- **Core option keys** still use the old `reicast_` prefix (`CORE_OPTION_NAME` in
  `shell/libretro/libretro_core_option_defines.h`); the frontend answers `reicast_*` (and `flycast_*`).
- **Core options set by the frontend:** threaded rendering off, internal resolution 640x480, digital triggers,
  no frame skipping, no BBA/UPnP/DCNet/network output, DSP off (`FC_DSP=enabled` to turn it on), per-strip alpha
  sorting, fast GD-ROM loading, no VMU screen overlay.
- **Pacing by emulated time (round 5).** A `retro_run` is not one vblank: in the non-threaded libretro core it
  returns when the game presents a frame, or after 50 ms of emulated time without one. With the GLES renderer
  SA2's attract demo presents every 2.4 vblanks; with the null renderer, at the Sega logo, twice per vblank. The web
  host used to pace one run per 1/59.83 s and called that 100 %, so the game ran at the wrong speed (the attract
  demo about 2.4x too fast; its sound overran). It now paces each run by the sound it produced (samples / 44100;
  1/fps when there was none) and reports speed the same way. The Node benchmark reports emulated seconds (by
  audio) per wall second, and `--profile` reports ms per emulated vblank.
- **`--profile`** (web host; `?vm_args=--profile` in the app, with `&debug` to see it): every 300 frames it logs
  ms per frame for the core (`retro_run`: emulation + renderer), the WebGL calls inside it (every method of the
  context wrapped, only with `--profile`), `glFinish`, the hand-over (bitmap, or readback + flip), the
  diff + blit, and the rest (sleep); the lines show in the debug log (worker.ts passes `profile ...` notes on).

## Core changes (external-sources/flycast, uncommitted, in the working tree)

- `CMakeLists.txt`: `LIBRETRO AND EMSCRIPTEN` builds a static `flycast_libretro_emscripten.a` with
  `LIBRETRO GLES GLES3 HAVE_OPENGLES HAVE_OPENGLES3 ASIO_DISABLE_THREADS` (no shared library, no link options).
- `shell/cmake/DetectArchitecture.cmake`: `__wasm32__` -> `wasm32`, so no `rec-*`, vixl or xbyak sources are added.
- `core/build.h`: `HOST_CPU CPU_WASM` for `__wasm__`, with `TARGET_NO_REC` (no SH4, ARM7 or DSP dynarec).
- `core/linux/posix_vmem.cpp`: `virtmem::init` fails on Emscripten (no shm, no `MAP_FIXED`, no `mprotect`), so
  `addrspace.cpp` uses its existing plain-allocation path ("nvmem is DISABLED").
- `core/hw/sh4/sh4_core_regs.cpp`: no host FP control register on wasm (rounding mode and denormals not set).
- `core/linux/context.cpp`: no fault context to translate on wasm.
- `shell/libretro/libretro.cpp` and `core/hw/pvr/Renderer_if.cpp`: on Emscripten, with no HW render context the core
  runs with the null renderer instead of failing `retro_load_game` (used by the Node build).
- Round 5, interpreter speed (all under `__EMSCRIPTEN__`, `SH4_INLINE_MEM`; nothing changes elsewhere):
  - `core/hw/mem/addrspace.cpp`: `memInfo_ptr` (the page table) is not `static` on Emscripten.
  - `core/hw/sh4/sh4_mem.h`: `sh4InlineRead`/`sh4InlineWrite`, the same lookup as `addrspace::readt`/`writet`
    inlined; the interpreter's sources (`interpr/sh4_opcodes.cpp`, `sh4_interpreter.cpp`, `sh4_fpu.cpp` define
    `SH4_USE_INLINE_MEM`) map `ReadMem*`/`WriteMem*`/`IReadMem16` to them instead of the indirect call. With the MMU
    on, or for handler (register) addresses, the original function pointer is called.
  - `core/hw/sh4/interpr/sh4_interpreter.cpp`: idle-loop skip. Interrupts, the scheduler, DMA, the ARM7 and
    rendering only run between timeslices, so when a taken backward branch (bt/bf/bt.s/bf.s/bra) comes back to the
    same address with exactly the same SH4 registers (`Sh4Context` up to `old_fpscr`) and the SH4 wrote nothing
    and read only plain memory in between (`sh4IdleDirty`, also set by store-queue `pref`), the rest of the
    timeslice is skipped. Its cycles still count, so emulated timing is unchanged.
  - `core/hw/sh4/interpr/sh4_opcodes.cpp`: `pref` to the store queues sets `sh4IdleDirty`.

Not built for the browser: Vulkan, DirectX, OIT, Lua, achievements, breakpad, GDB server, Discord. Network code
(`core/network`, picotcp, miniupnpc) is still compiled because the libretro CMake build includes it
unconditionally; the frontend turns BBA, UPnP and DCNet off.

## Test content

`make-test-elf.py` writes a 96-byte SH4 program as an ELF (no toolchain, SDK or copyrighted code): it sets up a
640x480 32-bit framebuffer at VRAM 0 (`FB_R_CTRL`, `FB_R_SOF1`, `FB_R_SIZE`, and `VO_CONTROL` to unblank), then
fills it with a colour gradient forever, shifting it every pass. reios loads it at `0x8C010000` and jumps there.
Flycast notices the CPU writing to the displayed framebuffer and shows it (`rend_vblank`, "Direct framebuffer
write detected"), so a moving picture shows that the SH4 interpreter runs and that the GLES renderer draws.

## In the 3d-web app

`build-flycast-wasm.sh web` copies `flycast.{js,wasm}` into `3d-web/src/vm/emulators/` (emulator `flycast` in
`3d-web/src/vm/worker.ts`). The Dreamcast machine (`3d-web/src/machines.ts`, Sega family) has three VMs
(`3d-web/src/vms.ts`), chosen with `?vm=`:

| VM | What it runs | Media in `3d-web/vms/<id>/` |
| --- | --- | --- |
| `dreamcast-sa2` (default) | Sonic Adventure 2 (Europe) through the real BIOS | `files/`: BIOS + .cue (symlinks); `disc/`: the three track .bin (symlinks) + `trackN.json` |
| `dreamcast-bios` | The BIOS menu, empty tray | `files/dc_boot.bin`, `dc_flash.bin` (symlinks) |
| `dreamcast-test` | The HLE BIOS and the test pattern (needs no user media) | `files/test-pattern.elf` (copied from `build/`) |

Its 'Power Button' switches it on and off, and its 'Power LED' lights while it runs (the PlayStation's panel code,
`playstation-panel.ts`; the Dreamcast has no reset button). The picture goes to the Panasonic TV beside it.

**Media (`link-media.py`).** The workspace is not a git repository, so `3d-web/vms/` is not tracked; the media are
symlinked there (relative links), never copied, and the Rust server follows symlinks. Each track .bin is a
*plain-file disk*: its manifest (`disc/trackN.json`) has `"file": "<track>.bin"`, `"chunks": []` and a 256 KB
`chunkSize`, and `3d-web/src/vm/disk.ts` then reads 256 KB pieces of the one file with HTTP Range requests (206)
instead of hashed chunk files, keeping at most 256 pieces (64 MB) per disk in an LRU. So the 1.18 GB Track 3 is
neither duplicated on disk nor loaded into memory. The .cue goes into MEMFS (`files`); the core opens the tracks by
name, and the frontend's libretro VFS falls back to `workerApi.disks` for them. Plain-file disks are read-only (no
overlay, disk_status "read-only image"). If the media are missing, re-run `python3 link-media.py`; without them the
SA2 and BIOS VMs fail to start (they don't hang) and `?vm=dreamcast-test` still works.

3d-web changes for this: `src/vm/shared.ts` (`DiskManifest.file`), `src/vm/disk.ts` (Range reads, LRU),
`src/vm/worker.ts` (no overlay for plain-file disks), `src/main.ts` (`?vm=` picks from `machine.vmOptions`),
`src/machines.ts` (`vmOptions`, SA2 default), `src/vm/host.ts` (flycast gets PC scan codes, see below; the
`bitmap` screen path), `src/vm/shared.ts` + `src/vm/worker.ts` (`bitmap` message, `presentBitmap`, `profile` notes),
`src/capture.ts` (the hints say "the Dreamcast", not "the Mac").

1. Start the server (`3d-web/run.sh dev`, or the `imac-3d` preview config) and open
   http://localhost:5173/?machine=dreamcast (add `&vm=dreamcast-bios` or `&vm=dreamcast-test`, `&debug` for the log).
2. Click the console's power button.
3. Click the TV's screen to send the keyboard to the pad (keys below); Esc releases it.

### Key mapping (PC scan codes, as `3d-web/src/vm/pc-keys.ts` sends them) to Dreamcast pad 1

Until round 3 `host.ts` sent flycast Mac ADB key codes (its default table), so no key reached the pad; flycast is now
in the PC-scan-code list with the PlayStation. A press is also held for at least 4 frames (`pad_latched`), so a tap
shorter than a frame still reaches the game.

| Key | Pad | Key | Pad |
| --- | --- | --- | --- |
| Arrows | D-pad | Q | L trigger |
| Z | A | W | R trigger |
| X | B | Enter / Numpad Enter | Start |
| A | X | | |
| S | Y | | |

## The first-frame hang (fixed)

The first builds never returned from the first `retro_run`. Evidence (temporary `fprintf`s, since removed, in
`Emulator::start` and every 65536 interpreter timeslices): `Emulator::start` got past `SetMemoryHandlers`,
`setupPtyPipe` and `memwatch::protect`, the interpreter never ran a timeslice, and `config::ThreadedRendering`
was 1. So the core took the threaded path and blocked starting its emulator thread with `std::async`, which
can't work in a build without pthreads. The frontend had answered `flycast_threaded_rendering=disabled`, but the
core asks for `reicast_threaded_rendering`, so none of the frontend's options applied. Fix: the frontend maps
`reicast_*` keys (no core change). With threaded rendering really off, reios boots ("REIOS: Booting up") and
frames come out. (The earlier abort in `Emulator::start`, before exceptions were on, was the same thread start
throwing.)

## Measurements and round history

Compiler-flag and CPU rounds 1-6 (dated runs, load averages, what was kept or reverted) are in
`docs/archive/dreamcast-notes-2026-11.md`. Outcome: no extra compiler flags kept (`FLAGS` stays empty); the
inline memory fast path (~4 %) and idle-loop skip (8-13 %) were kept (see Core changes).

## Not verified / not done

- **No PPM from Node:** the Node build has no renderer (no WebGL), and the libretro core exposes only system RAM
  (`retro_get_memory_data`), not VRAM, so the frontend can't write the framebuffer without a core change. The browser
  screenshots are the picture evidence.
- The unpaced speed in the browser was not measured (the web host paces to the core's rate); the browser speed is
  one reading per phase, not paired runs. The browser's GL cost was not separated from the CPU cost.
- No gameplay was played (only Start into the main menu); sound was not listened to (only that the audio path runs).
  CDI/GDI/CHD images, reset, VMU saves (there is no VMU: SA2 says it can't save) were not tried.
- The Node phase labels (logo, title, attract) are by frame count; the Node build has no picture to confirm them.
- **The "Switching turns off the Dreamcast" dialog:** the app's machine switcher (`3d-web/src/switcher.ts`) steps
  through the machines on ArrowLeft/ArrowRight whenever the keyboard is not captured (capture.ts swallows keys only
  while captured). Pressing an arrow after Esc released the keyboard (or before the click captured it) asks to switch
  machine, and the running Dreamcast brings up that confirmation. It's the same for every machine, not the Dreamcast
  wiring, so it was not changed.
- Missing media: the default VM (SA2) needs the symlinks from `link-media.py`; on a checkout without the user's
  media it shows "could not start" (use `?vm=dreamcast-test`).

## Next step

The biggest speed win is the CPU: about 85 % of the time is the SH4 interpreter (`Sh4Interpreter::Run` and the
opcode handlers), and the libretro build runs it without the dynarec or fastmem it has on native hosts. The large
step is an SH4-to-wasm block recompiler (compile hot blocks into small wasm modules, as other wasm emulators do);
a cheaper first step is a fast path for RAM accesses in the interpreter (fetch and loads/stores straight from the
16 MB main RAM instead of the generic memory handlers), which the profile can't separate from `Run` because those
are inlined. In the browser the 3D attract demo now needs about 6 ms per emulated vblank (the readback is gone, round 4; pacing
is by emulated time, round 5), so the game has about 2.8x headroom on this machine. The compiler flags gave nothing
(round 6), so the next CPU step is the recompiler (design note in round 5, `docs/archive/dreamcast-notes-2026-11.md`).
