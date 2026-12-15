# Sega Mega Drive / Genesis (Genesis Plus GX)

- Upstream: https://github.com/libretro/Genesis-Plus-GX (cloned to `external-sources/genesis-plus-gx`)
- Commit: 51348f65738b0c75f4b8b4488fbc67645e3769af
- Licence: custom, non-commercial use only (Genesis Plus GX)
- User supplies ROMs (not redistributed).

Status: builds, boots and runs in Node with the stub host (`test-web.mjs`, homebrew test ROMs for Mega Drive, Master System and
Game Gear); wired into 3d-web as `GENESIS_GAME` (`vms.ts`, `worker.ts`, `host.ts`) but **not on a machine yet** (the 3D model is
not done; see "Putting it on a machine"). Not tried in a browser, and no commercial game was run (none supplied).

The libretro core (`libretro/libretro.c` + `core/`: 68000, Z80, VDP, YM2612 / YM3438 / YM2413 / PSG, SVP, J-Cart / multitap /
lightgun / mouse input, SMS / GG / SG-1000 modes) is built unchanged: the upstream tree is mounted read-only into the build
container, so there is no patch. It is driven by a small libretro frontend of our own, not RetroArch. **Cartridges only**: the
Sega CD hardware code is still in the core (it is one tree) but no disc, BIOS or CHD decoder is built, so a CD cannot be loaded.

## Files

| file | what |
| --- | --- |
| `vm/src/genesis_web.c` | The libretro frontend on the workerApi: environment / video / audio / input callbacks, `main()` loop paced at the core's rate (59.92 Hz NTSC / 49.70 Hz PAL Mega Drive, 60 / 50 Hz 8-bit) on the wall clock, sleeping in `workerApi.sleep`; blit, audio, keyboard, reset, battery file, speed report. Header comment has the details. Static buffers only: nothing is allocated per frame. |
| `vm/src/gpgx_defs.h` | `INLINE` for the core (force-included; upstream passes `-DINLINE="static inline"` on its command line, which does not survive the build script's shell layers). |
| `vm/build-genesis-wasm.sh` | Emscripten build in Docker (`web` installs, `websmoke` builds for Node). |
| `vm/make-test-rom.py` | Writes a tiny homebrew test ROM (Mega Drive 128 KB hand-assembled 68000, or Master System / Game Gear 32 KB hand-assembled Z80; no game, no third-party code) for `test-web.mjs`. |
| `vm/test-web.mjs` | Node smoke test with a stub `workerApi`. |

## Build

```
emulators/genesis/vm/build-genesis-wasm.sh web        # -> build/web/genesis.{js,wasm}, installed into 3d-web/src/vm/emulators/
emulators/genesis/vm/build-genesis-wasm.sh websmoke   # -> build/websmoke/ (loads in Node)
3d-web/build.sh                                       # copies genesis.js (the .wasm only once a machine uses GENESIS_GAME)
```

Run the first one before `3d-web/build.sh`: `vms.ts` imports `genesis.wasm`, and esbuild fails when the file is missing.

Needs Docker (the `buildqemu` image, Emscripten 3.1.50, like the NES / SNES / C64 builds; container `genesis-wasm-build`). A full
build is about 1.5 minutes under amd64 emulation (68 C files compiled to LTO bitcode once into `build/obj`, then the link does
the optimising); a glue change relinks in well under a minute. Upstream's Makefile is not used; the script holds the source list
(its `libretro/Makefile.common` for the emscripten platform).

Flags, and why: `-O3 -flto`; `-fno-strict-aliasing` (the ROM-type detection casts `char[4]` to `uint32`); `LSB_FIRST`, `ALIGN_LONG`
(upstream's emscripten set); `USE_16BPP_RENDERING` + `FRONTEND_SUPPORTS_RGB565` (the core draws RGB565; both are needed, one alone gives
XRGB1555); `HAVE_YM3438_CORE` / `HAVE_OPLL_CORE` (the accurate Nuked YM2612 / YM2413 options are selectable, `--opt`);
`USE_PER_SOUND_CHANNELS_CONFIG`; `MAXROMSIZE` 10 MB; `STATIC_LINKING`; no `USE_LIBCHDR` / `USE_LIBTREMOR` / `HAVE_CDROM` (no CD
media: cuts libchdr, lzma, zstd, tremor); zlib only as `crc32.c` (the SMS cartridge database lookup). No pthreads, no ASYNCIFY, no
SIMD (`EXTRA_CFLAGS=-msimd128` is the opt-in; the core's hot code is the scalar 68000 interpreter and the VDP line renderer, so it is
unlikely to help: measure with a real game first). Result: `genesis.wasm` is 2.3 MB; 64 MB initial memory, growth allowed.

## Running

The game is the user's own and is never committed: `3d-web/vms/genesis/files/game.md` (any `.md` / `.bin` / `.gen` / `.smd` (the
copier header and interleave are detected) / byte-swapped dump; the folder is gitignored). For the 8-bit consoles name it
`game.sms`, `game.gg` or `game.sg` instead: **the core picks the console from the last three characters of the file name**
(`sms` / `?gg` / `?sg`; anything else is a Mega Drive), and the frontend takes the first of `game.md`, `game.sms`, `game.gg`,
`game.sg` that exists (`vms.ts` lists all four as optional files). Without any, the module reports
`Mega Drive ROM not found: put the game ... in 3d-web/vms/genesis/files/game.md` and idles; a ROM the core rejects reports the
core's own message, or `the core could not load this ROM`.

- Video: one fixed RGBA size for the whole run, chosen once after the ROM is loaded (the core's frames change size at run time:
  H32 / H40, 224 / 240 lines). Mega Drive 320 x 224 (320 x 240 for a PAL console or with `--full`): 256-wide frames are stretched
  to 320 (nearest column; a TV showed H32 and H40 at the same width), lines are cropped or letterboxed to fit. Master System
  256 x 192 (256 x 224 with `--full`). Game Gear 160 x 144 (the LCD; the core's default viewport). All are meant for a 4:3 screen
  (Game Gear 10:9). The core's own options (`--opt genesis_plus_gx_blargg_ntsc_filter=...`, overscan, borders, 6-button pad type,
  ...) are not wired to the picture size: leave them at their defaults unless you also handle the new frame size.
- Sound: stereo 16 bit at 44100 Hz (the core's mixed FM + PSG + PCM), sent as is; the page's audio worklet resamples (linearly),
  as for every port here. FM quality is the core's default (`hq_fm` on, discrete YM2612 model); `--opt genesis_plus_gx_ym2612=nuked`
  etc. change it.
- Timing: one `retro_run()` per frame at the core's rate (the core reports a rate change itself, e.g. a PAL / NTSC switch, and the
  loop follows). Interlace is not doubled (the core's default), so there is no two-field frame.
- Core options: `--opt key=value` (repeatable, keys in `external-sources/genesis-plus-gx/libretro/libretro_core_options.h`).
  Anything not given keeps the core's default (auto region, no sprite limit off, no frameskip, ...).
- Keys (`PC_KEY_CODES`, the same table as the NES / SNES / PlayStation). Pad 1: arrows, Z = A, X = B, C = C, A = X, S = Y, D = Z,
  Enter = Start, Shift or Backspace = Mode. Pad 2: I J K L, U = A, O = B, P = C, 8 = X, 9 = Y, 0 = Z, ] = Start, [ = Mode.
  Both ports are the core's default pad, which is 3 or 6 buttons as the game asks. On the 8-bit consoles X is button 1, C is
  button 2, Enter is Pause (Master System) or Start (Game Gear). The page's reset button is the console's reset.
- Saves: cartridge SRAM / EEPROM (up to 64 KB, the part up to the last byte that is not 0xFF) goes to `/battery.sav` about a second
  after it changes; `savedFiles: ['battery.sav']` keeps it in the browser (OPFS) and gives it back on the next start. The file's
  length varies with how much the game has written.

Test (Node, no browser):

```
emulators/genesis/vm/build-genesis-wasm.sh websmoke
node emulators/genesis/vm/test-web.mjs                    # Mega Drive test ROM: asserts video / sound cadence + level / pads 1 and 2 / pacing / battery
MODE=h32 node emulators/genesis/vm/test-web.mjs           # the same ROM with the VDP in 256-wide mode (stretched to 320)
MODE=sms node emulators/genesis/vm/test-web.mjs           # Master System test ROM (also checks the extension picks the console)
MODE=gg node emulators/genesis/vm/test-web.mjs            # Game Gear
ARGS=--full node emulators/genesis/vm/test-web.mjs        # 320 x 240 output, checks the 8 + 8 line black bars
ARGS="--opt genesis_plus_gx_region_detect=pal" node emulators/genesis/vm/test-web.mjs   # a PAL console: 49.70 Hz, 320 x 240 with the bars
BATTERY=emulators/genesis/vm/build/websmoke/battery.sav node emulators/genesis/vm/test-web.mjs   # power-on count goes 1 -> 2
node emulators/genesis/vm/test-web.mjs game.md 10 f.ppm   # any ROM: runs it, presses Start, writes the last frame
```

(When the output goes to a file, node can fail to exit after "all passed"; pipe it, `... | cat > log`, or let `timeout` end it. The
SNES test does the same.)

The test ROMs play a PSG tone, so the sound check also asserts a non-silent peak. With a real ROM the test asserts the same.

Measured under Node on the Mac (shared, loaded): the Mega Drive test ROM runs at 59.9 fps with the emulator busy about 2% of wall
time, including FM + PSG synthesis every frame; the ROM does nothing but poll the pads and set one colour, so it says the loop and
pacing work, **not** what a real game costs (no commercial game was available; measure one before relying on speed, especially
Virtua Racing (SVP) and games that stress the VDP / sprite engine).

## Putting it on a machine

No Mega Drive model is attached yet, so nothing in `machines.ts` uses it (the 3D model is still being made, and `machines.ts` was
left alone on purpose). When the model is there: import `GENESIS_GAME` from `./vms` and give the machine `vm: GENESIS_GAME`; the
screen mesh gets the 320 x 224 picture shown at 4:3 (`--full` in `GENESIS_GAME.args` for 320 x 240, e.g. a PAL machine). For a
Master System / Game Gear model define a second `VmDefinition` with the same fields (same `emulator: 'genesis'`, a different `id`
and `args`; the picture is 256 x 192 / 160 x 144 and the user's file is `game.sms` / `game.gg`, `vms/<id>/files/`). Until a
machine references it, esbuild drops the `.wasm` from `dist/` (`build.sh` still copies `genesis.js`). `exhibits.ts` takes exhibit
text keyed by machine id; `capture.ts` already names it "Mega Drive"; `host.ts` already sends it the PC key codes.

## Known issues / not done

- Not run in a browser yet (no machine to attach it to); the Node smoke test uses a stub of the same `workerApi` calls the NES,
  SNES and C64 ports use. Pacing in the real worker, the audio ring and the saved-files path are therefore untested here.
- No commercial game was run (none supplied): the 68000 / Z80 / VDP / sound chips are upstream's own, built unchanged, and only the
  homebrew test ROMs (backdrop colour, pads 1 and 2, SRAM, vblank, H32 and H40, PSG) were exercised. Real FM music, the 6-button
  pad's TH sequencing, EEPROM / SVP carts and SMS / GG games are unheard / untried. The H32 -> 320 stretch ran on a flat
  backdrop, so a column-mapping error would not show.
- No Sega CD (no BIOS / disc loading), no Game Genie / Action Replay / Sonic & Knuckles lock-on ROMs, no SMS / GG / Mega Drive
  BIOS (TMSS bootroms are optional and the core does without): the frontend offers no system directory, so those optional files
  are never found.
- Only two standard pads: the Mouse, Menacer, Justifier, Light Phaser, Sports Pad, Paddle, Team Player, 4-Way Play, Activator and
  graphic board are not connected (the core's controller list is declined, so ports 1 and 2 stay pads).
- Interlace mode 2 (Sonic 2 two-player, Combat Cars) is shown as a single field, the core's default. The core's option for
  double-height interlaced frames would give 448-line pictures, which the frontend then thins to every other line; not tried.
- No save states, rewind or cheats (the core supports them; there is no UI). Frameskip is off: if the machine runs below real time
  the emulation slows down instead of dropping frames (the loop never runs ahead to catch up, so a stalled tab resumes at 100%).
- Audio is paced by the wall clock, not the sound card: if the page's clock drifts, batches are dropped (ring over 0.25 s) or the
  output underruns briefly, as in the other ports.
