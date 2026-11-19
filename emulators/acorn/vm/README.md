# Arculator (Acorn Archimedes A3010) for WebAssembly

Arculator 2.2 (`external-sources/jankfactor.arculator`, the CMake fork) built for the browser: its emulation core
(ARM2/ARM250/ARM3, MEMC, VIDC, IOC, 82C711 and WD1772 floppy controllers, keyboard, CMOS, sound) with a small web
frontend in place of its wxWidgets GUI and SDL2 video, sound and input. It runs on the page's emulator worker like
VICE (`emulators/c64/vm/`): the frontend's `main()` runs Arculator's 10 ms `arc_run()` loop and sleeps in
`workerApi.sleep`. No threads, no ASYNCIFY. In 3d-web it is the A3010's VM, booting RISC OS 3.11 to the desktop.

| Path | What it is |
| --- | --- |
| `build-arculator-wasm.sh` | Compiles the core's C files and links them with the frontend (targets below) |
| `src/arculator_web.c` | The frontend: video, sound, keyboard, mouse, pacing, reset and speed over `workerApi`; GUI/podule stubs |
| `src/shim/SDL2/SDL.h` | Stand-in for SDL's header: `keyboard_sdl.h` only needs the `SDL_SCANCODE_*` names (Emscripten's own `SDL_scancode.h`) |
| `test-web.mjs` | Smoke test of the web host under Node, with a stub `workerApi` |
| `arculator-web.patch` | Every change made to the Arculator tree (unified diff) |
| `arculator-orig/` | The original copies of the Arculator files that were changed |
| `build/obj/` | One Emscripten object per core source file |
| `build/{web,websmoke}/` | Build outputs: `arculator.{js,wasm}` |

## Building

```sh
emulators/acorn/vm/build-arculator-wasm.sh web       # build/web/arculator.{js,wasm} for 3d-web's worker (installed there too)
emulators/acorn/vm/build-arculator-wasm.sh websmoke  # the same, loadable by Node (for test-web.mjs)
node emulators/acorn/vm/test-web.mjs [seconds] [out.ppm]  # boots to the desktop, opens the Task manager's menu, writes the last frame
KEYS=1 node emulators/acorn/vm/test-web.mjs 22            # types F12, "echo hi", Return instead
WARP=1 node emulators/acorn/vm/test-web.mjs 15            # unpaced speed
NO_ROM=1 node emulators/acorn/vm/test-web.mjs 3           # the missing-ROM path
```

The builds run in the Docker container `arculator-wasm-build`, made from the `buildqemu` image (Emscripten 3.1.50),
with `external-sources/jankfactor.arculator` at `/arc` and `emulators/acorn` at `/acorn`. The script creates it if it
is not running and unsets the image's `CFLAGS`/`CXXFLAGS`/`LDFLAGS` (meant for other projects). There is no CMake step:
the script compiles the core files itself (the `CORE` list), in parallel, recompiling a file when its source (or the
script) is newer than its object. A full build takes under 10 s, a relink a few seconds. Stop the container when done
(`docker stop arculator-wasm-build`).

Not built: the wx GUI (`wx-*.cc`, `wx-sdl2.c`, `wx-win32.c`, `win-config.c`), SDL (`video_sdl2.c`, `sound_sdl2.c`,
`input_sdl2.c`, `wx-sdl2-joystick.c`), the podule loaders (`podules-*.c` and `podules/`: podules are shared libraries,
and the A3010 has none fitted) and `hostfs-win.c`. Compile flags: `-O3 -g0 -w -DRELEASE_BUILD`.

Link: `-O3 -g0 -sINITIAL_MEMORY=64MB -sALLOW_MEMORY_GROWTH=1 -sSTACK_SIZE=1MB -sUSE_ZLIB=1 -sMODULARIZE=1 -sEXPORT_ES6=1
-sEXPORT_NAME=emulator -sENVIRONMENT=worker -sEXIT_RUNTIME=1 -sEXPORTED_RUNTIME_METHODS=FS,HEAPU8` (`node` for
`websmoke`). `EXTRA_LDFLAGS="--profiling-funcs -sASSERTIONS=1"` keeps function names and checks. **The `.wasm` is
429 KB** (439,546 bytes), the `.js` 70 KB.

## Changes to the Arculator tree

Two (`arculator-web.patch`, under `#ifdef __EMSCRIPTEN__`, so native builds are unchanged; originals in
`arculator-orig/`). `src/keyboard.c`'s
`key_do_rx_callback()` and `key_do_tx_callback()` are timer callbacks declared without parameters, while timers call
`void (*)(void *)`. Native code doesn't mind; WebAssembly traps on the mismatched indirect call ("function signature
mismatch" at the first keyboard interrupt), so in the web build they take `void *p`.

`src/keytable.h` gets the A3010 keys a PC has no place for, so the 3D model's keys can type them: keypad - goes on the
Archimedes keypad - (natively it lands on keypad #), keypad # gets `SDL_SCANCODE_KP_HASH`, Print `SDL_SCANCODE_PRINTSCREEN`
and the pound key `SDL_SCANCODE_CURRENCYUNIT`.

## The frontend (`src/arculator_web.c`)

- **Machine**: `main()` sets Arculator's base directory (`exname`) to `/` and its machine config to
  `/configs/a3010.cfg` (machine name `a3010`), then calls `arc_init()`. The files come from the VM (below).
- **Video**: `vidc.c` draws each frame into its 32-bit bitmap and calls `video_renderer_update/present` with the
  displayed area (Arculator's "no borders" display mode). The frontend converts it to RGBA, line-doubles the
  low-resolution modes as Arculator does (`dblscan`: RISC OS's 640 x 256 desktop becomes 640 x 512), and sends the
  rows that changed to `workerApi.blit`. A new size (mode change) goes to `workerApi.didOpenVideo` first.
- **Sound**: `sound.c` hands over 2400 stereo 16-bit frames at 48 kHz every 50 ms; they go to `workerApi.enqueueAudio`
  byte-swapped (big-endian, as `audio-worklet.ts` reads them), dropped when more than 0.25 s is already waiting.
  Disc drive noise is off (`arc.cfg`).
- **Keyboard**: the page sends PC scan codes (`3d-web/src/vm/pc-keys.ts`). The frontend turns each into the SDL scan
  code for the same key and sets Arculator's `key[]`, which `keyboard.c` maps to the Archimedes keyboard by position
  (its `keytable.h`): the A3010's own keyboard layout, with Print, Scroll Lock, Break, Insert/Home/Page Up, Copy (End),
  the keypad and F1..F12 where a PC has them. Changes are queued and fed one at a time, as `keyboard.c` takes them
  (one per 10 ms poll), so a quick tap is not lost. RISC OS still drops a key let go of almost at once, so a release
  waits until its key has been down for 40 ms of emulated time (`KEY_MIN_HOLD`); without it a click on a model key
  (down and up within a few ms) types nothing. `KEYGAP=0 KEYS=1 node test-web.mjs` checks that. Besides the PC scan
  codes it takes three of its own, which `host.ts` sends for the A3010's Break (0x145), pound (0x7d) and keypad #
  (0x7e) keys (`ARCULATOR_KEY_CODES` in `pc-keys.ts`).
- **Mouse**: relative movement goes to the keyboard controller's mouse counters. The left button is **Select**; the
  right button is **Menu** (the Archimedes mouse's middle button, needed everywhere in RISC OS). **Adjust** (its right
  button) is not mapped. The Windows/Cmd keys and the context-menu key also act as Menu (`keyboard.c`).
- **Timing**: `arc_run()` emulates 10 ms; the loop paces it against `emscripten_get_now()`, sleeping in
  `workerApi.sleep` (which returns early when the page has input: the input is taken and the sleep resumed). It
  drops lag beyond 100 ms rather than running fast to catch up. `-warp` (first argument) turns pacing off.
- **Reset**: `workerApi.consumeReset()` -> `arc_reset()`.
- **Speed**: Arculator's `inssec` (10 ms frames run per second, 100 = real time) -> `workerApi.reportSpeed` each second.
- **Missing ROM**: when `roms/riscos311/` has no file, `arc_init()` fails; the frontend logs and reports
  (`workerApi.reportError`) "RISC OS 3.11 ROM not found: put the 2 MB ROM image in
  3d-web/vms/a3010-riscos311/files/ as ROM311" and idles (the page shows the error; power off stops the worker).
- Stubs for the GUI hooks (`arc_update_menu` and the like), joysticks (none), the debugger console and the podule
  loader (`opendlls`). `/hostfs` is created so that the HostFS icon (Arculator's support ROM) opens an empty folder.

## Speed

Measured with `test-web.mjs` under Node 26 (Apple silicon, on a machine heavily loaded by other builds, load average
about 35, so approximate): paced it holds **100 %** throughout; with `WARP=1` it runs at **800 to 1300 %** of real
time. The A3010 boots to the desktop in about 3 s.

## In the 3d-web app

`build-arculator-wasm.sh web` copies `arculator.{js,wasm}` into `3d-web/src/vm/emulators/` (`arculator.d.ts` beside
them). The app runs it as the VM `a3010-riscos311` ("Acorn A3010 (RISC OS 3.11)", `3d-web/src/vms.ts`
`A3010_RISCOS311`, emulator `arculator` in `3d-web/src/vm/worker.ts`), on the A3010 (`?machine=a3010`,
`3d-web/src/machines.ts`): the picture is on the Sony PVM-1341's `Display` mesh (`PVM_1341_CRT`, 4:3), and the green
power LED on the case (`A3010_LED_Power`) is the power button (the model has no switch of its own; clicking it again
while running switches off hard). Input goes in by `host.ts`'s PC scan codes, as for VICE and 86Box.

The model's own keys (`key_*`, children of `A3010_Root`) can be clicked and type, like the NeXT's (`modelKeyboard`,
`A3010_KEY_NAMES` in `3d-web/src/desk-keyboard.ts`); the case's shells are what can hide them. Each key sends the
browser code of the PC key in the same place, with Copy = End, Break = Pause, and pound / keypad # as above; Shift,
Ctrl and Alt latch until the next key, Caps Lock locks. Typing on the PC keyboard while the screen has it moves the
model's keys too. Verified in the built-in browser: clicks on F12, I, pound, keypad # and keypad - typed at the *
prompt.

The picture has a wider black border than the other PVM-1341 machines (`screenInset: 0.072`, against 0.03), so its
edges clear the tube's curved bezel: with 0.03 the bottom text lines (the * command line under the icon bar) were
hidden. 0.12 cleared the bezel completely from the default view but was too big a border.

Files (`3d-web/vms/a3010-riscos311/files/`, placed at these paths in the module's file system):

| File | Placed at | What it is |
| --- | --- | --- |
| `ROM311` | `roms/riscos311/ROM311` | **The RISC OS 3.11 ROM: the user's own, not shipped** (see below). Optional in `vms.ts` (`optionalFiles`) |
| `a3010.cfg` | `configs/a3010.cfg` | The machine: ARM250 (`cpu_type 1`), MEMC1a at 12 MHz (`memc_type 2`), 2 MB, 82C711 (`fdc_type 1`), RISC OS 3.11, standard monitor |
| `arc.cfg` | `arc.cfg` | Arculator's global settings: sound on, disc noise off |
| `arcrom_ext` | `roms/arcrom_ext` | Arculator's support ROM (HostFS and friends; part of Arculator, GPL) |
| `cmos.bin` | `cmos/a3010.riscos3_new.cmos.bin` | Arculator's default RISC OS 3 CMOS for 82C711 machines (`cmos/riscos3_new`); kept in the browser once RISC OS changes it (`savedFiles`) |
| `ddnoise/*.wav` | `ddnoise/35/` | Arculator's drive sounds (unused while disc noise is off; `ddnoise.c` reads them unconditionally) |

`VmDefinition.optionalFiles` (new, `3d-web/src/vm/host.ts` `loadConfig`) fetches files that may be missing: a 404
leaves the file out instead of failing the start, so the emulator can say what is missing.

### The ROM

RISC OS 3.11 is copyrighted and is not in the project's sources. Put a 2 MB (2,097,152 bytes) RISC OS 3.11 image in
`3d-web/vms/a3010-riscos311/files/ROM311`. Arculator loads every file in the ROM folder in alphabetical order, one
after the other, up to 2 MB, so a set split in several parts works as one file made by concatenating them in that
order (`cat part1 part2 ... > ROM311`). Without it the machine powers on to the "ROM not found" error.

## Not done

- Floppy discs: the drive is there (82C711) but empty; no `.adf` is loaded. Arculator reads `disc_name_0` from the
  machine config, so an image placed in the FS and named there would load, but nothing in the page provides one.
- Adjust (the right mouse button of the Archimedes) is not reachable, and Menu needs the right button or the
  Win/Cmd key. Where the page cannot lock the pointer (the Claude app's built-in browser), `capture.ts` sends only the
  left button, so Menu is then only the Win/Cmd key.
- No podules, no hard disc, no HostFS contents, no joystick.
