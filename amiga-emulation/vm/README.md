# UAE (Commodore Amiga 500) for WebAssembly

The Amiga emulator in `external-sources/fs-uae` (a FS-UAE tree that is a superset of WinUAE; built here through its
WinUAE Unix port, `CMakeLists.txt` + `od-unix/`, not the older `od-fs/` frontend), compiled with Emscripten as the
backend for a future Commodore Amiga 500 in 3d-web. It is shaped like the VICE port (`c64-emulation/vm`): UAE's own
`main()` runs the emulation on the page's emulator worker and sleeps in `workerApi.sleep`. No threads, no ASYNCIFY.

**Not wired into 3d-web yet**: `build/web/uae.{js,wasm}` is built but not copied into `3d-web/src/vm/emulators/`,
and there is no VM in `3d-web/src/vms.ts` or emulator case in `3d-web/src/vm/worker.ts`. That comes with the A500
model.

| Path | What it is |
| --- | --- |
| `build-uae-wasm.sh` | Configures the core once with emcmake, builds its object libraries, links the host layer (targets below) |
| `src/uae_web.cpp` | The host layer: `od-unix/video.h` (replaces `video_null.cpp`), sound and sleep hooks, keyboard/mouse, reset, speed over `workerApi` |
| `test-web.mjs` | Smoke test of the web host under Node, with a stub `workerApi` |
| `fs-uae-web.patch` | Every change made to the fs-uae tree (unified diff, `git diff` in `external-sources/fs-uae`) |
| `uae-orig/` | The original copies of the fs-uae files that were changed |
| `build/obj/` | The out-of-tree CMake/Ninja build (Emscripten objects) |
| `build/{web,websmoke}/` | Build outputs: `uae.{js,wasm}` |

## Building

```sh
amiga-emulation/vm/build-uae-wasm.sh websmoke   # the web host, loadable by Node: build/websmoke/uae.{js,wasm}
amiga-emulation/vm/build-uae-wasm.sh web        # for 3d-web's worker: build/web/uae.{js,wasm} (not installed)
node amiga-emulation/vm/test-web.mjs [seconds] [out.ppm]          # boots the A500 on AROS, writes the last frame
UAE_ARGS="-s warp=true" node amiga-emulation/vm/test-web.mjs 8     # unpaced speed
KICKSTART=kick13.rom ADF=disk.adf node amiga-emulation/vm/test-web.mjs   # a Kickstart file and a disk in DF0:
```

The builds run in the Docker container `uae-wasm-build`, made from the `buildqemu` image (Emscripten 3.1.50), with
`external-sources/fs-uae` at `/uae` and `amiga-emulation` at `/amiga`. The image sets `CFLAGS`/`CXXFLAGS`/`LDFLAGS`
for other projects (`-pthread`, ASYNCIFY, mimalloc), so the script unsets them. The image is amd64, so on Apple
silicon it runs emulated: configure takes seconds, the core's 182 objects about 7 minutes, the 86Box objects
(below) a few more, a relink about 1.5 to 2 minutes. Stop the container when done (`docker stop uae-wasm-build`).

### Build approach: CMake (emcmake), not a hand-made source list

The core's CMake file already has a headless configuration: with `WINUAE_UNIX_WITH_SDL3=OFF` it compiles
`od-unix/video_null.cpp` instead of the SDL3 backend, and every optional feature has a switch. Its compile
definitions (`WITH_*`, `GFXBOARD`, `NCR` ...) and `od-unix/sysconfig.h` have to agree with the source list, so
reusing CMake was much less work than keeping a separate source list in step. The script configures once:

`emcmake cmake -G Ninja -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF -DCMAKE_EXPORT_COMPILE_COMMANDS=ON`, every
`WINUAE_UNIX_*` option `OFF` (executable, SDL3, slirp, sana2, pcap, prowizard, Qt UI, libpng, printer, archives,
uaenative, Lua, CAPS, floppybridge, CHD, libmpeg2, bsdsocket, uaescsi, uaeserial, sampler, native harddrives / CD /
SCSI, MIDI, MT-32, cpuboard, PPC/qemu, DSP, avioutput, videograb, ffmpeg, OpenGL shaders, drive sounds, JIT, x86
dynarec) and every `WINUAE_*_FETCH` off; zlib from Emscripten's port; `CMAKE_C(XX)_FLAGS=-O3 -sUSE_ZLIB=1
-sUSE_LIBPNG=1`.

Then it builds only the object libraries `winuae_core`, `winuae_86box` and `winuae_86box_video`, and links their
objects itself, leaving out `video_null.cpp.o` (`src/uae_web.cpp` implements the same API). `uae_web.cpp` is
compiled with the core's own flags (read from `compile_commands.json`).

Some features have no CMake switch and are always built: sound boards and PCI, RTG graphics boards (`GFXBOARD`),
the x86 bridgeboards and DraCo (86Box's CPU and chipset, `winuae_86box`), 86Box's video cards
(`winuae_86box_video`), and the NCR SCSI controllers. `specialmonitors.cpp` includes `png.h` whatever the libpng
option says, so libpng comes from Emscripten's port. All CPU cores (68000 to 68060, MMU, FPU) stay compiled in;
`od-unix/sysconfig.h` enables them unconditionally. This is why the `.wasm` is large (see below).

Link: `-O3 -g0 -sINITIAL_MEMORY=128MB -sALLOW_MEMORY_GROWTH=1 -sSTACK_SIZE=8MB -sUSE_ZLIB=1 -sUSE_LIBPNG=1
-sWASM_BIGINT=1 -sMODULARIZE=1 -sEXPORT_ES6=1 -sEXPORT_NAME=emulator -sENVIRONMENT=worker` (`node` for
websmoke) `-sEXIT_RUNTIME=1 -sEXPORTED_RUNTIME_METHODS=FS,HEAPU8`. The core's static data alone is 85 MB (64 MB
does not link). Emscripten 3.1.50 warns that `HEAPU8` is not a valid runtime method; `Module.HEAPU8` is there
anyway (the smoke test reads frames through it).

**Sizes**: `uae.wasm` 26,889,015 bytes (26.9 MB) for both targets; `uae.js` 105,404 bytes (web), 107,154 (websmoke).

## The A500 configuration

UAE takes its configuration as command-line `-s key=value` lines (its own config syntax, `cfgfile.cpp`), so the
frontend has no config code of its own. `test-web.mjs` boots:

`cpu_type=68000 cpu_compatible=true cycle_exact=false cpu_speed=real chipset=ocs chipmem_size=1 bogomem_size=2
fastmem_size=0 ntsc=false nr_floppies=1 floppy0type=0 floppy1type=-1 sound_output=exact sound_frequency=48000
sound_channels=stereo kickstart_rom_file=:AROS`

i.e. a 68000, 512K chip + 512K slow (`bogomem_size` is in 256K units), OCS, PAL, one DD drive. `:AROS` is the
built-in AROS ROM (`aros.rom.cpp`). With a 68000 and no fast RAM, UAE adds 2 x 512K of extra RAM at
`$A80000`/`$B00000` for AROS (`memory.cpp`, `load_kickstart_replacement`), as WinUAE always does with AROS; a
real Kickstart gets the plain A500 memory map. A Kickstart file: put it in the FS and pass
`-s kickstart_rom_file=/kick.rom`; a disk: `-s floppy0=/df0.adf` (`KICKSTART=` and `ADF=` in the test do that).
`cycle_exact=true` is available for compatibility; it was not measured.

## Web host: what goes where

| UAE side | workerApi |
| --- | --- |
| `od-unix/graphics.cpp` `show_screen()` -> `unix_video_present()` (in `uae_web.cpp`): the 32-bit frame (B,G,R,A in memory) | converted to RGBA; `didOpenVideo(w, h)` when the size changes, then `blit` of the rows that changed |
| `od-unix/sound.cpp` (patched): `uae_web_audio_open()` / `uae_web_audio_write()` per Paula buffer, S16 stereo, 48000 Hz | `didOpenAudio(48000, 16, 2)`, `enqueueAudio` big-endian. A block is dropped when `audioBufferSize()` holds more than 0.25 s. Not a timing source |
| `od-unix/support.cpp` `sleep_millis()` / `target_sleep_nanos()` (patched), called by `custom.cpp`'s frame wait | `sleep(seconds)`, then every queued input event |
| `handle_events()` -> `handle_msgpump()` -> `unix_video_poll()`, once a frame | `acquireInputLock/getInputValue/releaseInputLock` for every queued event; `consumeReset()` -> `uae_reset(0, 1)`; `reportSpeed` about once a second (`vsync_counter` against wall time, as % of `vblank_hz`) |

Input: PC scan codes (`3d-web/src/vm/pc-keys.ts`) are turned into USB HID (SDL) scancodes and given to
`od-unix/input.cpp` (`unix_input_keyboard_key`), so UAE's own positional keymap applies. Mouse deltas and the
left/right buttons go to `unix_input_mouse_motion` / `unix_input_mouse_button` (Amiga mouse, port 0). A joystick in
port 1 can come from the keyboard with UAE's `-s joyport1=kbd1` (numpad) or `kbd2` (cursor keys); there is no
gamepad path. Denise's drawing thread is turned off (`multithread_enabled = 0`, set from `uae_web.cpp`); no other
thread is started in this configuration.

## fs-uae changes (external-sources/fs-uae)

All under `#ifdef __EMSCRIPTEN__` (or `#elif defined(__EMSCRIPTEN__)`), so native builds are unchanged. Originals in
`uae-orig/`, diff in `fs-uae-web.patch`.

- `include/sysdeps.h`: `CPU_wasm32` (the CPU check otherwise stops with "unrecognized CPU type").
- `od-unix/sound.cpp`: a web sound path: `setup_sound`/`init_sound`/`update_sound`/`finish_sound_buffer`/
  `sound_paused` use `uae_web_audio_open()`/`uae_web_audio_write()` (in `uae_web.cpp`) where they used SDL3.
- `od-unix/support.cpp`: `sleep_millis()` and `target_sleep_nanos()` call `uae_web_sleep()` (Emscripten's
  `nanosleep` would busy-wait).
- `od-unix/mman.cpp`: `host_mman_get_memory()` reports 16 MB, so `preinit_shm()` reserves the 17 MB minimum of
  natmem instead of hundreds of MB (Emscripten's `mmap` allocates for real).

No CMake changes.

## Verified

Node smoke test (`test-web.mjs 10`, Node 26, Apple silicon): video 752 x 574, then 752 x 576 (PAL, hires,
interlaced, with overscan); audio open (48000 Hz, 16-bit, 2 ch) and flowing; AROS boots to its "Waiting for
bootable media" screen (the AROS logo, the cat's eyes and the CD/floppy/drive/USB icons): `build/websmoke/uae_frame.png`.

Speed (`vsync_counter` against wall time):
- paced: 88 to 100 % of real time (reports 93 97 97 88 92 100 100 99 98 over 10 s; it never settles at a steady
  100 % in Node, see gaps);
- unpaced (`-s warp=true`, UAE's warp mode, which also skips most frames' rendering and all sound output):
  **1,250 to 1,340 %** of real time.

Not verified: keyboard and mouse input (the test sends none), reset, a real Kickstart, an ADF, sound content, the
`web` build in a browser.

## Known gaps / next steps

- Wire into 3d-web with the A500 model: copy `build/web/uae.{js,wasm}` into `3d-web/src/vm/emulators/`, add an
  emulator case in `worker.ts` that passes the `-s` configuration above as `arguments`, and a VM in `vms.ts`.
- Size: 26.9 MB `.wasm`. Making the boards with no CMake switch optional (x86/86Box, DraCo, GFXBOARD, PCI, sound
  boards, NCR) and dropping the 68020+ CPU cores from `od-unix/sysconfig.h` would need CMake and sysconfig changes;
  they would cut most of it.
- Paced speed dips below 100 % in Node: UAE's frame wait sleeps in 1 ms steps, and each `Atomics.wait` overshoots.
  Check in the browser first; if it persists, sleep for the whole remaining frame time in `uae_web_sleep`.
- The frame includes the overscan border (752 x 576); the page may want to crop it (`unix_video_frame.source_*`
  carries UAE's own crop rectangle, unused so far).
- Input untested; no gamepad mapping.
