# VICE (Commodore 64 and PET 2001) for WebAssembly

VICE 3.10's `x64sc` (the cycle-exact C64) and `xpet` (the Commodore PET, run as a PET 2001; see
[PET 2001](#pet-2001-xpet) below), both from `external-sources/vice-3.10`, with the headless UI (`src/arch/headless`)
and one small web frontend shared by both. The folder keeps its `emulators/c64` name (nothing was renamed). It runs on the page's emulator worker like SwanStation and 86Box: VICE's own `main()`
runs the emulation loop and sleeps in `workerApi.sleep`. No threads, no ASYNCIFY.

| Path | What it is |
| --- | --- |
| `build-vice-wasm.sh` | Configures VICE once, builds the libraries x64sc and xpet need, links the frontend (targets below) |
| `src/vice_web.c` | The frontend: video, sound device, keyboard (C64 or PET, by `machine_class`), pacing, reset and speed over `workerApi` |
| `test-web.mjs` | Smoke test of the web host under Node, with a stub `workerApi` |
| `vice-3.10-web.patch` | Every change made to the VICE tree (unified diff) |
| `vice-orig/` | The original copies of the VICE files that were changed |
| `build/obj/` | VICE's out-of-tree configure + build (Emscripten objects and libraries) |
| `build/{web,websmoke}/` | Build outputs: `vice.{js,wasm}` (C64), `xpet.{js,wasm}` (PET) |

## Building

```sh
emulators/c64/vm/build-vice-wasm.sh web       # both: build/web/{vice,xpet}.{js,wasm}, for 3d-web's worker (installed there too)
emulators/c64/vm/build-vice-wasm.sh web pet   # only xpet (or `web c64`: only x64sc)
emulators/c64/vm/build-vice-wasm.sh websmoke  # the web host, loadable by Node (for test-web.mjs); also takes c64|pet
node emulators/c64/vm/test-web.mjs [seconds] [out.ppm]   # boots, types PRINT 2+2, writes the last frame
MACHINE=pet node emulators/c64/vm/test-web.mjs 6         # the same on the PET (build/websmoke/pet_frame.ppm)
VICE_ARGS=-warp node emulators/c64/vm/test-web.mjs 8     # unpaced speed
```

The builds run in the Docker container `vice-wasm-build`, made from the `buildqemu` image (Emscripten 3.1.50), with
`external-sources/vice-3.10` at `/vice` and `emulators/c64` at `/c64`. The script creates it if it is not running and
installs `flex`, `bison` and `dos2unix` in it (VICE's configure insists on them, although the monitor's parser is
pre-generated). The image sets `CFLAGS`/`CXXFLAGS`/`LDFLAGS` for other projects (`-pthread`, ASYNCIFY, mimalloc), so the
script unsets them. The image is amd64, so on Apple silicon it runs emulated: configure takes about 8 minutes, the
libraries about 3, a relink about 15 s. Stop the container when done (`docker stop vice-wasm-build`).

Configure (once, into `build/obj`): `--enable-headlessui --disable-arch --disable-realdevice --disable-ipv6
--disable-cpuhistory --disable-hardsid --disable-openmp --disable-html-docs --disable-pdf-docs --without-pulse
--without-alsa --without-oss --without-sun --without-png --without-libcurl --without-flac --without-vorbis
--without-mpg123`, `CFLAGS=CXXFLAGS=-O3`. There is no ffmpeg or lame by default. zlib, RS232 and the network code
have no configure switch, so they are compiled in but unused; zlib comes from Emscripten's port (`-sUSE_ZLIB=1`).
Only the subdirectories x64sc and xpet link are built (not the other machines, tools or docs). The headless UI has no VICE
thread (`USE_VICE_THREAD` is GTK3 only), so `main()` calls `main_loop_forever()` directly.

Link: `-O3 -g0 -sINITIAL_MEMORY=64MB -sALLOW_MEMORY_GROWTH=1 -sSTACK_SIZE=8MB -sMODULARIZE=1 -sEXPORT_ES6=1
-sEXPORT_NAME=emulator -sENVIRONMENT=worker -sEXIT_RUNTIME=1 -sEXPORTED_RUNTIME_METHODS=FS,HEAPU8`. VICE compiles
with `-g`; `-g0` drops 9 MB of DWARF. The 8 MB stack follows VICE's own VICE-thread stack (wic64 has ~1 MB stack
buffers). The frontend object goes in through `LIBS`: in `LDFLAGS` automake's link line names it twice.
**The `.wasm` is 2.4 MB** (2,546,646 bytes), the `.js` 100 KB; `xpet.wasm` is 1.6 MB (1,659,597 bytes). One
`vice_web.o` is linked into both.

## x64sc, not x64

x64sc is fast enough, so the old x64 was not built. Measured with `test-web.mjs` under Node 26 (Apple M4 Pro):
paced it holds 100 %; with `-warp` (no pacing, no sound output, most frames not rendered) it runs at **800 to 830 %**
of real time. In the browser (Claude app's built-in browser, Chromium) the page reports 100 % steady.

## In the 3d-web app

`build-vice-wasm.sh web` copies `vice.{js,wasm}` into `3d-web/src/vm/emulators/` (`vice.d.ts` beside them). The app
runs it as the VM `c64-basic` ("Commodore 64 (BASIC V2)", `3d-web/src/vms.ts` `C64_BASIC`, emulator `vice` in
`3d-web/src/vm/worker.ts`), attached to the Commodore 64 machine (`3d-web/src/machines.ts`):

1. Open http://localhost:5173/?machine=commodore-64 (the `imac-3d` server), or Commodore > Commodore 64.
2. Click the **power adapter** (the black brick right of the monitor). The model's power switch is part of the single
   `commodore 64` mesh, so the brick stands in for it; clicking it again while the C64 runs pulls the plug.
3. Click the 1702's screen to send the keyboard to the C64; Esc there is RUN/STOP, so use the Done button to release.

The screen is the `monitor_screen` material inside the `video monitor 1702` mesh: GLTFLoader loads that mesh as a group
of one child mesh per material (`Cylinder004`, `Cylinder004_1`, `Cylinder004_2`), so `ScreenOptions.material`
(`3d-web/src/screen.ts`) picks the child by material name. Its UVs are turned a quarter turn, so the picture is
projected from the face's x and -y. CRT settings: `COMMODORE_1702_CRT` (`3d-web/src/crt.ts`).

Files: the three ROMs that ship with VICE (GPL) are in `3d-web/vms/c64-basic/files/` and go into the emulator's FS as
`/C64/kernal-901227-03.bin`, `/C64/basic-901226-01.bin`, `/C64/chargen-901225-01.bin`. Arguments:
`-default -config /nonexistent/vicerc -directory / -kernal ... -basic ... -chargen ... -sounddev web -soundrate 48000
-drive8type 0 -VICIIfilter 0 +VICIIdsize`. `-directory /` because VICE appends the machine folder (`C64`) to each search
path entry. `-default` and the missing `-config` file mean no vicerc is read or written; there is no autostart. Drive 8
is off (no drive ROMs; the 1541 in the scene is decoration), so VICE logs "ROM image not found" for each drive type at
start. That is harmless. `-VICIIfilter 0`: no PAL emulation in VICE (the page draws the CRT). `+VICIIdsize`: 384 x 272,
not doubled.

## Web host: what goes where

| VICE side | workerApi |
| --- | --- |
| `arch/headless/video.c`: the canvas is rendered to RGBA (palette set with `video_render_setphysicalcolor`) in `video_canvas_refresh` | `didOpenVideo(384, 272)`, then `blit` of the rows that changed, at the next vsync |
| sound device `web` (registered first in `sound.c`), mono S16 at 48000 Hz | `didOpenAudio(48000, 16, 1)`, `enqueueAudio` big-endian. A block is dropped when `audioBufferSize()` holds more than 0.25 s (no overrun) |
| `vsync.c` paces every 2 ms of host time and sleeps with `tick_sleep()` (`arch/shared/archdep_tick.c`) | `sleep(seconds)`, then every queued key event. The device is not a timing source, so VICE keeps time itself |
| `vsyncarch_presync()` (`arch/headless/vsyncarch.c`), once a frame | present the frame; `acquireInputLock/getInputValue/releaseInputLock` for every queued key; `consumeReset()` -> `machine_trigger_reset(RESET_CPU)`; `reportSpeed(vsyncarch_get_metrics cpu %)` about once a second |

Pausing works unchanged: the worker's `acquireInputLock` blocks while paused.

### Key mapping (PC scan codes from `3d-web/src/vm/pc-keys.ts` -> C64 matrix, `keyboard_set_keyarr`)

Positional: each PC key (US layout) presses the C64 key in the same place. The table is also in `src/vice_web.c`.

| PC | C64 | PC | C64 |
| --- | --- | --- | --- |
| Letters, digits, Space, `,` `.` `/` | same keys | Enter | RETURN |
| Backspace, Delete | INST/DEL | Insert | INST (Shift+DEL) |
| Shift (left, right) | Shift (left, right) | Tab, Ctrl | CTRL |
| Alt, Meta (Cmd) | Commodore | Esc | RUN/STOP |
| Home | CLR/HOME | Down, Right | CRSR down, CRSR right |
| Up, Left | Shift + CRSR down / right | F1 F3 F5 F7 | F1 F3 F5 F7 |
| F2 F4 F6 F8 | Shift + F1 F3 F5 F7 | `-` `=` | `+` `-` |
| `[` `]` | `@` `*` | `;` `'` | `:` `;` |
| `\` | `=` | `` ` `` | left arrow |
| End | pound | PageDown | up arrow |
| Numpad digits, `+ - * / .`, Enter | same characters | | |

Shifted characters follow the C64 keyboard, not the PC's: `"` is Shift+2, `(` is Shift+8, `:` is the `;` key. A matrix
cell is held while any key that maps to it is down (Shift can be held by Shift and by Up at once). RESTORE is not
mapped. There is no joystick yet.

## VICE changes (external-sources/vice-3.10)

All under `#ifdef __EMSCRIPTEN__`, so native builds are unchanged. Originals in `vice-orig/`, diff in
`vice-3.10-web.patch`.

- `src/arch/headless/video.c`: render the canvas to an RGBA buffer and pass it to `vice_web_frame_ready()`; set the
  palette for 32-bit RGBA; `video_canvas_can_resize` returns 1 (otherwise the canvas never gets a size).
- `src/arch/headless/vsyncarch.c`: `vsyncarch_presync()` calls `vice_web_vsync()`.
- `src/arch/shared/archdep_tick.c`: `tick_sleep()` calls `vice_web_sleep()`.
- `src/sound.c`, `src/sound.h`: the `web` sound device (`sound_init_web_device`, in `vice_web.c`) heads the device list.

## Verified

In the Claude app's built-in browser, on http://localhost:5173/?machine=commodore-64 (screenshot `build/browser_ready.jpg`):

- Clicking the power adapter starts it; the blue READY screen ("**** COMMODORE 64 BASIC V2 **** 64K RAM SYSTEM
  38911 BASIC BYTES FREE", READY.) appears on the 1702's screen, the right way up.
- Keys: `PRINT 2+2` gives 4. `10 PRINT "HI":GOTO 10`, `RUN` fills the screen with HI; Esc gives BREAK IN 10.
  `POKE 54296,15:POKE 54277,9:POKE 54273,40:POKE 54276,17` runs with no error; sound is open (48000 Hz, 1 ch, the
  page's output running). That the tone is audible was not checked (no audio out in the test).
- `vm.reset()` resets to the READY screen. Speed 100 %. No errors in the page or worker console.
- The keys were sent through the VM's `key(down, code)` API: the browser tool's synthetic key events carry no
  `KeyboardEvent.code`, so typing through the captured canvas was not exercised here (it is the same path the PC and
  PS1 VMs use).

Clicking the power adapter again switches it off (screen dark, the "Press to turn on" hint returns; its second line
says the button is "on the back", power-hint.ts's wording for a button facing away). Not verified: audible sound.

Node smoke test (`test-web.mjs`): video 384x272, paced 100 %, audio flowing, key events taken; frame in
`build/websmoke/web_frame.png`.

## PET 2001 (xpet)

The model in the scene is a PET 2001 (chiclet keyboard, built-in cassette), so xpet runs `-model 2001`: the 2001-8N,
8 KB, no CRTC, graphics keyboard, **BASIC 1** with kernal 1 and the 2001's editor and character ROMs. It boots to
`*** COMMODORE BASIC ***`, `7167 BYTES FREE`, `READY.`. 3d-web VM: `pet-2001-basic` ("Commodore PET 2001 (BASIC 1)",
`3d-web/src/vms.ts` `PET_2001_BASIC`, emulator `xpet` in `3d-web/src/vm/worker.ts`), on the `commodore-pet` machine.

Files (VICE's own, GPL) in `3d-web/vms/pet-2001-basic/files/`, put in the FS under `/PET/` (VICE appends the machine
folder to `-directory /`): `kernal-1.901439-04-07.bin`, `basic-1.901439-09-05-02-06.bin`, `edit-1-n.901439-03.bin`,
`characters-1.901447-08.bin` and `white.vpl`. Arguments: `-default -config /nonexistent/vicerc -directory / -model 2001
-CRTCpalette white -sounddev web -soundrate 48000 -drive8type 0 -CRTCfilter 0 +CRTCdsize`. `-model 2001` would pick
VICE's `2001-blueish.vpl`; `-CRTCpalette white` (after it) draws plain white on black instead and the page's CRT
shader tints it (`PET_2001_CRT` in `3d-web/src/crt.ts`: no mask, bluish-white phosphor, soft scanlines). The picture
is 384 x 216 (40 x 25 characters with the border), stretched to the tube face. No drives (VICE logs "ROM image not
found" for each IEEE drive type: harmless). Sound: the PET's CB2 sound goes through the same `web` device (it opens,
48000 Hz mono; mostly silence).

Speed (Node 26, M4 Pro, `test-web.mjs`): paced 100 %; `-warp` about 1,300 to 1,480 %. In the browser 100 %.

BASIC 1 blanks the screen while it scrolls (as the real 2001 did, to hide snow), so a program that prints and scrolls
continuously, e.g. `10 PRINT "HI":GOTO 10`, shows a mostly blank screen until it is stopped. That is not a fault.

### PET key mapping (PC scan codes -> PET graphics-keyboard matrix; `pet_key()` in `src/vice_web.c`)

The PET's digits and `+ - * / = .` are only on its numeric keypad, and its top row is `! " # $ % ' & \ ( ) <-`
unshifted, so a positional mapping would not let you type a digit. The mapping is by character, as printed on a US PC
keyboard. When a PC shifted symbol is an unshifted key on the PET (Shift+2 = `@`), the PET's Shift is released while
that key is held.

| PC | PET | PC | PET |
| --- | --- | --- | --- |
| Letters, Space | same keys | Shift+letter | the PET's Shift+letter (graphics characters) |
| Digits | keypad digits | Shift+digit | `! @ # $ % ^ & * ( )` (`^` = up arrow) |
| `-` / Shift `_` | `-` / left arrow | `=` / Shift `+` | `=` / `+` |
| `;` / `:` , `'` / `"` | the same characters | `,` `.` `/` and `<` `>` `?` | the same characters |
| `[` `]` `\` | `[` `]` `\` | `` ` `` | `@` |
| Numpad digits, `+ - * / .` | the PET's keypad | Enter | RETURN |
| Backspace, Delete | INST/DEL | Insert | INST (Shift+DEL) |
| Shift (left, right) | Shift (left, right) | Esc | RUN/STOP |
| Tab / Shift+Tab | RVS / OFF | Home / Shift+Home | HOME / CLR |
| Down, Right | CRSR down, right | Up, Left | Shift + CRSR down, right |

### In the 3d-web app

Open http://localhost:5173/?machine=commodore-pet, turn round to the back and click the power switch (`on`, the rocker
under the back left of the case; it tips one way for on, the other for off, and clicking it while the PET runs stops it
hard). Click the screen to type; Esc is RUN/STOP, so use Done to release. The screen is the `screen_Mat.9_0` mesh (the
curved tube face, facing +z, no UVs: screen.ts projects it on its x/y plane, which is the right way up). It is the only
mesh under the node `CRT Glass`, so there is no separate glass for `glass:`. The model's keys (`Key_R1_C01` ...) are
not clickable: `modelKeyboard` is built for the iMac G3's separate keyboard (cable, door gap, `key_<name>` children named
by PC key), and the PET's caps do not map one to one onto PC key codes (most of its symbols are unshifted keys that
need a PC Shift), so wiring them needs its own code path.

Verified in the built-in browser (screenshot `build/browser_pet_ready.jpg`): power switch click boots to READY, upright
and filling the tube face; `PRINT 2+2` gives 4; `10 PRINT "HI":GOTO 10`, RUN, Esc gives BREAK IN 10; `; ' @ * ? < . [ \`,
Tab (RVS), Shift+A (graphics) type as in the table; vm.reset() returns to READY. Keys were sent as `KeyboardEvent`s with
`code` dispatched on `window` while the screen was captured. Speed 100 %, no errors. Not verified: the cursor keys'
effect on screen, audible sound.
