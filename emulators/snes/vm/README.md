# SNES (snes9x2010)

- Upstream: https://github.com/libretro/snes9x2010 (cloned to `external-sources/snes9x2010`)
- Commit: 82904a95e9bab2c3e63395e4b9ece8fdca8b785d
- Licence: Snes9x custom, non-commercial use only
- User supplies ROMs (not redistributed).

Status: builds, boots and runs in Node with the stub host (`test-web.mjs`, homebrew test ROM); wired into 3d-web as
`SNES_GAME` (`vms.ts`, `worker.ts`, `host.ts`) but **not on a machine yet** (the 3D model is not done; see "Putting it on a
machine"). Not tried in a browser, and no commercial game was run (none supplied).

The libretro core (`libretro/libretro.c` + `src/`: 65816, S-PPU, S-SMP/S-DSP, DSP-1..4, SuperFX/GSU, SA-1, S-DD1, SPC7110, Cx4,
OBC1, Seta ST010/11, S-RTC, BS-X, Sufami Turbo) is built unchanged: the upstream tree is mounted read-only into the build
container, so there is no patch. It is driven by a small libretro frontend of our own, not RetroArch.

## Files

| file | what |
| --- | --- |
| `vm/src/snes_web.c` | The libretro frontend on the workerApi: environment / video / audio / input callbacks, `main()` loop paced at the core's rate (60.0988 Hz NTSC, 50.007 Hz PAL) on the wall clock, sleeping in `workerApi.sleep`; blit, audio, keyboard, reset, battery file, speed report. Header comment has the details. Static buffers only: nothing is allocated per frame. |
| `vm/src/snes_stubs.c` | No-op stand-ins for upstream's HD-pack (`hdpack.c`) and MSU-1-pack (`msu1_pack.c`) features. |
| `vm/build-snes-wasm.sh` | Emscripten build in Docker (`web` installs, `websmoke` builds for Node). |
| `vm/make-test-rom.py` | Writes a tiny homebrew LoROM (128 KB, hand-assembled 65816, no game, no third-party code) for `test-web.mjs`. |
| `vm/test-web.mjs` | Node smoke test with a stub `workerApi`. |

## Build

```
emulators/snes/vm/build-snes-wasm.sh web        # -> build/web/snes.{js,wasm}, installed into 3d-web/src/vm/emulators/
emulators/snes/vm/build-snes-wasm.sh websmoke   # -> build/websmoke/ (loads in Node)
3d-web/build.sh                                 # copies snes.js (the .wasm only once a machine uses SNES_GAME)
```

Needs Docker (the `buildqemu` image, Emscripten 3.1.50, like the NES and C64 builds; container `snes-wasm-build`). A full build
takes about 2 minutes under amd64 emulation (42 C files compiled to LTO bitcode once into `build/obj`, then the link does the
optimising); a glue change relinks in well under a minute. Upstream's Makefile is not used; the script holds the source list.

Flags, and why: `-O3 -flto`; `-fno-strict-aliasing` (upstream's own flag, kept as a precaution: the machine's memory is one byte array read through
every width; no miscompile was seen either way); no `-DHAVE_THREADS` (the optional threaded PPU needs
pthreads, and is off by default upstream); no `__SSE2__` / `__ARM_NEON__` / `-msimd128`, so `tile.c` and the pseudo-hires blend
take their scalar C paths (`EXTRA_CFLAGS=-msimd128` lets the compiler auto-vectorise if that is ever worth measuring);
`-DSTATIC_LINKING` (keeps upstream's hybrid VFS out: there is none to offer). Left out of the link: the PNG / WebP / DDS /
DEFLATE / zip decoders (HD packs, MSU-1 packs), rthreads, the hybrid VFS. No pthreads, no ASYNCIFY. Result: `snes.wasm` is 2.4 MB
(the core's own tables and the `tile.c` renderer family are most of it); 64 MB initial memory, growth allowed (ROMs up to 6 MB).

## Running

The game is the user's own and is never committed: `3d-web/vms/snes/files/game.sfc` (any `.sfc` / `.smc` (copier header is
detected) / `.fig` / `.swc`; the folder is gitignored). Without it the module reports
`SNES ROM not found: put the game ... in 3d-web/vms/snes/files/game.sfc` and idles; a ROM the core rejects reports the core's own
message (`game.sfc: ROM loading failed.`).

- Video: the core draws RGB565 at 256 or 512 wide and 224 / 239 lines (448 / 478 interlaced). The page gets one fixed RGBA size
  for the whole run, so the 3D screen never changes shape. Default 256 x 224 (the TV's picture): 239-line frames lose 7 lines on
  top and 8 at the bottom, 512-wide and interlaced frames are averaged down (the blur a composite cable gave pseudo-hires).
  `--full`: 256 x 239 (224-line games get black bars). `--hires`: 512 x 448 (512 x 478 with `--full`), lores doubled, hires and
  interlace kept. The SNES pixel is 8:7, so the screen mesh wants 4:3 of the 256-wide picture.
- Sound: stereo 16 bit at the core's rate (32040 Hz, up to 1.6% higher, about 32550 Hz, on carts the core gives its APU speedup hack), sent as is; the
  page's audio worklet resamples (linearly), as for every port here. S-DSP interpolation is the core's default (Gaussian);
  `--opt snes9x_2010_audio_interpolation=cubic|sinc` changes it.
- Timing: the core runs both fields of an interlaced (448 / 478 line) picture inside one `retro_run()`, so that call covers two
  periods of emulated time. The loop measures this from the sound the call produced and advances its clock by that many periods
  (otherwise interlaced screens, e.g. some menus, would run at double speed). The page then gets 30 pictures a second while the
  game is interlaced, 60 (50 PAL) otherwise.
- Region: from the ROM header; `--opt snes9x_2010_region=ntsc|pal` forces it. Frame rate follows (60.0988 / 50.007 Hz).
- Core options: `--opt key=value` (repeatable, keys in `external-sources/snes9x2010/libretro/libretro_core_options.h`). Anything
  not given keeps the core's default (no frameskip, no NTSC filter, no Mode 7 hires, SuperFX at 10 MHz).
- Keys (`PC_KEY_CODES`, the same table as the NES and PlayStation): pad 1 arrows, Z = B, X = A, A = Y, S = X, Q = L, W = R,
  Enter = Start, Shift or Backspace = Select. Pad 2: I J K L, U = B, O = A, 8 = Y, 9 = X, 7 = L, 0 = R, ] = Start, [ = Select.
  The page's reset button is the console's reset (soft).
- Saves: battery RAM (up to 128 KB) plus the 20-byte S-RTC / SPC7110 clock registers, if the cart has them, go to `/battery.sav`
  about a second after they change; `savedFiles: ['battery.sav']` keeps it in the browser (OPFS) and gives it back on the next start.

Test (Node, no browser):

```
emulators/snes/vm/build-snes-wasm.sh websmoke
node emulators/snes/vm/test-web.mjs                    # generated test ROM, asserts video / sound cadence / pads / pacing / battery
HIRES=1 node emulators/snes/vm/test-web.mjs            # the test ROM in pseudo-hires + interlace (core draws 512 x 448, 30 pictures/s)
node emulators/snes/vm/test-web.mjs game.sfc 10 f.ppm  # any ROM: runs it, presses Start, writes the last frame
BATTERY=emulators/snes/vm/build/websmoke/battery.sav node emulators/snes/vm/test-web.mjs   # power-on count goes 1 -> 2
ARGS="--hires --full" node emulators/snes/vm/test-web.mjs   # 512 x 478 output; --full also checks the 7 + 8 line black bars (the colour checks need the full 7 s)
```

The test ROM uploads no sound program to the S-SMP, so its output is silent: the test checks the audio *cadence*
(bytes per second = rate x 4), not the level. With a real ROM it also asserts a non-silent peak.

Measured under Node on the Mac (shared, loaded): the test ROM runs at 60.05 fps with the emulator busy about 2% of wall time;
that ROM does nothing but poll the pads, so it says the loop and pacing work, **not** what a real game costs (no commercial game
was available; measure one before relying on speed, especially SuperFX / SA-1 / Mode 7 games).

## Putting it on a machine

No SNES model is attached yet, so nothing in `machines.ts` uses it (the 3D model is still being made, and the user said to leave
`machines.ts` alone). When the model is there: import `SNES_GAME` from `./vms` and give the machine `vm: SNES_GAME`; the screen
mesh gets the 256 x 224 picture shown at 4:3 (or 512 x 448 with `--hires`: add it to `SNES_GAME.args`). `--full` for games that
use all 239 lines. Until a machine references it, esbuild drops the `.wasm` from `dist/` (`build.sh` still copies `snes.js`).
`exhibits.ts` takes exhibit text keyed by machine id; `capture.ts` already names it "SNES"; `host.ts` already sends it the PC key codes.

## Known issues / not done

- Not run in a browser yet (no machine to attach it to); the Node smoke test uses a stub of the same `workerApi` calls the NES
  and C64 ports use. Pacing in the real worker, the audio ring and the saved-files path are therefore untested here.
- No commercial game was run (none supplied): the S-PPU / S-CPU / DSP chips are upstream's own, built unchanged, and only the
  homebrew test ROM (backdrop colour, pads, SRAM, VBlank / auto-joypad timing, plain and pseudo-hires + interlace) was exercised.
  The 512-wide / interlaced down-averaging ran, but only on a flat backdrop, so a row or column pairing mistake would not show. Sound with real music is unheard.
- Only two standard pads: the Mouse, Multitap, Super Scope and Justifier are not connected (the core's controller list is
  declined, so port 1 and 2 stay joypads). BS-X / Sufami Turbo subsystem loading (`retro_load_game_special`) is not used; a single
  BS-X base ROM still loads through the normal path.
- MSU-1 (needs `<rom>.msu` / `-N.pcm` files next to the ROM) and HD texture packs are not available: the ROM is loaded from memory
  with no path, and those two upstream features are stubbed out (`snes_stubs.c`), which also keeps the image decoders out of the wasm.
- No save states, rewind or cheats (the core supports them; there is no UI). Frameskip is off: if the machine runs below real time
  the emulation slows down instead of dropping frames (the loop never runs ahead to catch up, so a stalled tab resumes at 100%).
- Pseudo-hires games (Kirby's Dream Land 3, Jurassic Park): the default 256-wide output averages the 512-wide columns, which is
  what the blur trick relied on; `--hires` shows the raw columns instead.
- Audio is paced by the wall clock, not the sound card: if the page's clock drifts, batches are dropped (ring over 0.25 s) or
  the output underruns briefly, as in the other ports.
- Region changes after load (the core option) would change the frame rate without the loop noticing; set it before start with `--opt`.
