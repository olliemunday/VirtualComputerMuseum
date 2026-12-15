# SwanStation (PS1) for WebAssembly

Phase 1 of the SwanStation port (`external-sources/swanstation`, a libretro core forked from DuckStation):
interpreters plus the software renderer. There is no JIT and no fastmem.

| Path | What it is |
| --- | --- |
| `build-swanstation-wasm.sh` | Builds the core and links the frontend (targets below) |
| `src/swanstation_main.c` | The frontend: headless benchmark host (default) or web host (`-DSS_WEB_HOST`) |
| `test-web.mjs` | Smoke test of the web host under Node, with a stub `workerApi` |
| `build/{node,web,websmoke,native}/` | Build outputs |

## Building

```sh
emulators/ps1/vm/build-swanstation-wasm.sh node      # build/node/swanstation.{js,wasm}: Node, NODERAWFS
emulators/ps1/vm/build-swanstation-wasm.sh web       # build/web/swanstation.{js,wasm}: for 3d-web's worker
emulators/ps1/vm/build-swanstation-wasm.sh websmoke  # the web host, loadable by Node (for test-web.mjs)
emulators/ps1/vm/build-swanstation-wasm.sh native    # build/native/swanstation + the core as a macOS dylib
```

The wasm targets build in the Docker container `swanstation-wasm-build`, made from the `buildqemu` image
(Emscripten 3.1.50). It mounts `external-sources/swanstation` at `/swan` and `emulators/ps1` at `/ps1`. The core is
built with `emmake make -f Makefile.libretro platform=emscripten OBJDIR=build/wasm` into a static
`swanstation_libretro_emscripten.a`, and the frontend links against it. Builds are incremental. The image sets
`CFLAGS`/`CXXFLAGS`/`LDFLAGS` for other projects (`-pthread`, ASYNCIFY, mimalloc), so the script unsets them.
`native` uses the host compiler: `platform=osx arch=arm64 OBJDIR=build/osx`, with the recompiler.

Running:

```sh
node build/node/swanstation.js [--cpu=Interpreter|CachedInterpreter] [--ppm=frame.ppm] [--warmup=60] [content|-] [frames]
build/native/swanstation      [--cpu=...|Recompiler] ...      # same arguments
node test-web.mjs [disc.cue disc.bin] [frames] [out.ppm]   # needs the websmoke build
```

If you give no content, or `-`, it boots with no disc. Without a BIOS that means OpenBIOS (`dep/openbios`),
which draws a rotating cube. `--bios-dir=DIR` points at a real BIOS.

## In the 3d-web app

`build-swanstation-wasm.sh web` also copies `swanstation.{js,wasm}` into `3d-web/src/vm/emulators/`. The app
runs it as the VM `ps1-openbios` ("Sony PlayStation (OpenBIOS)", `3d-web/src/vms.ts`, emulator `swanstation` in
`3d-web/src/vm/worker.ts`). It is attached to the PlayStation machine (`3d-web/src/machines.ts`, Sony family):

1. Start the server (`3d-web/run.sh dev`, or the `imac-3d` preview config) and open
   http://localhost:5173/?machine=playstation, or pick Sony > PlayStation in the switcher.
2. Click the console's power button (the "Press to turn on" hint points at it; it is a small target). The
   picture appears on the PVM-1341 monitor beside it and the power LED lights green. Clicking the power button
   again switches the console off (a hard stop, LED dark); the reset button above it resets the running console
   (`3d-web/src/playstation-panel.ts`).
3. Click the monitor's screen to send the keyboard to the pad (keys in the table below); Esc releases it.

`?vm_no_save` and `?vm_args=...` work as for the other VMs (e.g. `?vm_args=--cpu=Interpreter`). The VM has no
files and no disks, so nothing is fetched from `vms/ps1-openbios/` and no folder is needed.

Discs come from the media library: add a `.cue` with its `.bin` tracks (or a `.chd`, `.bin`, `.iso` ...), put the
disc on the table and drop it on the console. The lid opens, the disc goes onto the spindle and the lid shuts. It
works while the console runs or before power on. Opening the lid by hand takes the disc out; shutting it on a disc puts
it back in. The page's slot is `3d-web/src/media/psx-cd-swap.ts`. The frontend polls `workerApi.media.takeDisc()` once
per frame, and once before the first frame. It does the command through the core's libretro disk control (eject, add
or replace an image, set the index, close) and answers `discDone(action, ok)`. A disc in at power on is in before the
first frame, so the BIOS boots it. A disc put in later, into a console that has had no disc since power on, resets
the console so it boots. After that, a new disc is a swap (for multi-disc games).

Verified in the Claude app's built-in browser (Chromium): the module loads, main() runs, `audio_open` 44100 Hz
16-bit stereo, the screen opens at 640x448, `reportSpeed` stays at 100 % for 2+ minutes, and key presses
(Enter, Z, arrows, Shift, Q) cause no errors. Whether OpenBIOS reacts to the pad was not observable. Screenshot:
`build/browser_openbios.png`.

## Core changes (external-sources/swanstation)

- `Makefile.libretro`
  - `platform=emscripten`: `CPU_ARCH=wasm`, so there is no recompiler or fastmem. No D3D sources.
  - The output is a static `.a` built with `emar`. There is no `HAVE_MMAP`.
  - `-DVFS_HYBRID_SANDBOXED=1`, so local files the core cannot find fall through to the frontend's VFS.
  - Threads only with `EMSCRIPTEN_THREADS=1`.
  - `OBJDIR=` puts objects out of tree, so native and wasm builds can share the tree. It applies to every platform.
- `src/common/platform.h`: `CPU_WASM` for `__wasm__`.
- `jit_code_buffer.cpp`: the icache flush is a no-op on Emscripten.
- `memory_arena.{h,cpp}`: these compile on Emscripten, but `Create()` fails there because there is no shm.
- `src/core/bus.cpp`: on Emscripten, RAM is a plain `aligned_alloc` instead of a memory-arena view.
- `thread_priority.h`: no `pthread_setschedparam` on Emscripten. It would be an undefined symbol.
- `settings.cpp`: without `WITH_RECOMPILER`, `Recompiler` becomes `CachedInterpreter`.
- `libretro_core_options.h`: without `WITH_RECOMPILER`, the option list has no Recompiler entry, and the default is
  CachedInterpreter. `System::DoRunFrame` already fell back to the code cache.

## Flags chosen

- **No threads.** The frontend sets `swanstation_GPU_UseThread=false` and `swanstation_CDROM_ReadThread=false`.
  The core still tries to start the CD reader once at boot, logs "reading synchronously", and goes on. A
  single-threaded build needs no SharedArrayBuffer, so memory can grow at no cost. The software GPU thread could
  overlap rendering with the CPU. A `-pthread` build has not been measured: `EMSCRIPTEN_THREADS=1` builds the core
  with it, but the link flags are not wired into the script yet.
- **No exceptions.** This is Emscripten's default `-fignore-exceptions`: a `throw` aborts. xbyak needed exceptions,
  but it is x64-only. The only `throw` left is a `bad_alloc` in `gpu_backend.cpp`.
- **Memory:** `-sINITIAL_MEMORY=128MB -sALLOW_MEMORY_GROWTH=1 -sSTACK_SIZE=1MB -O3`. The `.wasm` is 3.6 MB.
- **web:** `-sMODULARIZE=1 -sEXPORT_ES6=1 -sEXPORT_NAME=emulator -sENVIRONMENT=worker -sEXIT_RUNTIME=1
  -sEXPORTED_RUNTIME_METHODS=FS,HEAPU8`.
  - Emscripten warns that HEAPU8 is an "invalid item", but `Module.HEAPU8` is still set and refreshed on growth.
  - The GL and Vulkan renderers are compiled in but never selected. Removing them would make the binary smaller
    (a later cleanup).

## Web host: workerApi calls

main() runs a plain loop on the page's emulator worker, as 86Box does (`external-sources/86Box/src/wasm/host_js.c`).
It does not use `emscripten_set_main_loop` or ASYNCIFY.

| Call | Use |
| --- | --- |
| `didOpenVideo(w, h)` | When the frame size changes (OpenBIOS: 640x448) |
| `blit(ptr, size, {top,left,bottom,right}, pitch)` | RGBA8888, only the rows that changed (same scheme as 86Box). The core's XRGB8888, RGB565 or 0RGB1555 output is converted. Frames are clamped to 1600x1200 |
| `didOpenAudio(44100, 16, 2)` | Once at start |
| `enqueueAudio(ptr, bytes)` | Each frame's S16 stereo, **byte-swapped to big-endian**: the page's `audio-worklet.ts` reads it with `DataView.getInt16` |
| `sleep(seconds)` | Pacing to the core's rate (59.82 Hz NTSC, 50 Hz PAL, from `retro_get_system_av_info`). It returns early when input arrives. When more than 0.25 s behind, the schedule resets rather than catching up |
| `acquireInputLock()` / `getInputValue()` / `releaseInputLock()` | Every queued key event, each frame and after each sleep. The worker's `acquireInputLock` blocks while `pausedAddr` is 1, so pausing works unchanged |
| `consumeReset()` | Each frame: 1 once after the page's `vm.reset()` (word `resetAddr` in the input buffer), and the shim then calls `retro_reset()` |
| `reportSpeed(percent)` | About once a second: emulated time / wall time, so 100 while paced |
| `disks.names/open/size/read/close` | Through the libretro VFS (below) |

BIOS in the app: pressing the PlayStation's power button asks for OpenBIOS or a Sony BIOS (`3d-web/src/bios-picker.ts`).
A Sony BIOS is dropped in (or picked with a file chooser), size-checked (512 KB, or a PS2/PS3 dump), kept in IndexedDB
(`computeum-bios`) unless the user unticks Remember, and passed to the worker as `bios.bin` via `startVm`'s
`extraFiles`. After loading, the shim prints `BIOS in use: <description>` or `BIOS in use: OpenBIOS`; the worker
forwards lines containing "BIOS" as notes, and the page tells the user (and forgets the file) when a dropped file
was not recognised.

BIOS: if the working directory holds `bios.bin` or `scph*.bin`, it becomes the system directory. The core picks
an image there by hash, and unknown images are ignored. Otherwise the core uses OpenBIOS.

Content: argv, e.g. `swanstation game.cue`. `--cpu=Interpreter` is also accepted.

Discs: the shim answers `RETRO_ENVIRONMENT_GET_VFS_INTERFACE` (v3). The core opens every file through libretro
`filestream` (`cd_image_cue/bin` use `FileSystem::OpenMappableRFile`), via the hybrid VFS in
`dep/libretro-common/vfs/vfs_hybrid.c`. With `VFS_HYBRID_SANDBOXED=1`, any path missing from the Emscripten FS goes
to the shim. The shim matches the whole path, or else its last component, against `workerApi.disks.names()`. A library
disc's files are disks named `m-<id>-<n>/<file>`, and the `.cue` names its tracks next to itself. So disks of the same
item win, then any disk, then the same name in another case. The shim reads the file in pieces
with `disks.read(id, ptr, offset, len)`. So a `.cue` written to MEMFS can name a 650 MB `.bin` that is never held in
memory. VFS seek returns 0 on success, like libretro-common's own implementation; the core's `rfseek` callers
test for that.

### Key mapping (PC scan codes, as `3d-web/src/vm/pc-keys.ts` sends them) to PS1 digital pad 1

| Key | Pad | Key | Pad |
| --- | --- | --- | --- |
| Arrows | D-pad | Q | L1 |
| Z | Cross | W | R1 |
| X | Circle | E | L2 |
| A | Square | R | R2 |
| S | Triangle | Enter / Numpad Enter | Start |
| Shift (either) / Backspace | Select | | |

The page must send `PC_KEY_CODES` values (Set 1, with extended keys as `0x100 | code`) in `keyCodeAddr`. There
is no browser Gamepad support yet.

## Measured (Apple M4 Pro, Node 26, OpenBIOS cube with no disc, 3000 frames after 60 warm-up)

Three rounds. The machine was busy with other containers, so absolute numbers moved by about 1.5x between rounds.
Ratios within a round were stable.

| Build | fps (3 runs) | % of real time (59.82 Hz) |
| --- | --- | --- |
| wasm Interpreter | 305 / 268 / 424 | 448 to 709 % |
| wasm CachedInterpreter | 348 / 303 / 467 | 507 to 781 % |
| native CachedInterpreter | 519 / 554 / 973 | 868 to 1627 % |
| native Interpreter | 500 / 475 / 888 | 795 to 1485 % |
| native Recompiler | 869 / 944 / 1362 | 1453 to 2277 % |

- wasm runs at about 0.5 to 0.6x native with the same CPU mode.
- CachedInterpreter is about 10 to 15 % faster than Interpreter.
- OpenBIOS's cube is a light load. A real game's CPU, GTE and GPU load will be several times heavier, so expect a
  much smaller margin over real time.

Frame from the wasm build: `build/node/openbios_frame.png`. The web host's blit output, from the smoke test, is
`build/websmoke/web_frame.png`.

Web smoke test (`test-web.mjs`, verified):

- 180 frames took 3.04 s of wall time (paced), with `reportSpeed` 100.
- There were 176 partial blits and 2 key events taken through the lock.
- With the synthetic disc from `tests/make_disc.py`, the `.cue` was in MEMFS and the `.bin` was served via
  `disks.read`: 1035 reads, 2.4 MB.

## Known gaps

- Only OpenBIOS has run in the browser. Library discs go in (tested with dummy `.iso` and `.cue` + `.bin` images: the
  core opens them, and the track resolves across disks), but no real game has booted in the browser yet.
- No commercial game tested. The synthetic disc is random data: it has no PVD, so it does not boot. That is
  expected.
- Booting a PS-EXE without a real BIOS does not run the program. The core patches the Sony BIOS shell entry
  (`BIOS::PatchBIOSForEXE`), and OpenBIOS never reaches that address. A hand-made test EXE loaded, but OpenBIOS kept
  showing its cube.
- `-pthread` (GPU thread) not built or measured. Gamepad, analog pad, memory-card persistence (the save directory
  is `.`), disc swapping and the CD tray are not wired up.
- Under Node, Emscripten's `getenv` does not see `process.env`, so use the `--` arguments.
