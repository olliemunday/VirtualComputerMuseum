# NES (Nestopia UE)

- Upstream: https://github.com/0ldsk00l/nestopia (cloned to `external-sources/nestopia`)
- Commit: 7b5c87d8dc3c817211545449683d1fcd897324ca
- Licence: GPL-2.0
- Status: builds, boots and runs in Node with the stub host (`test-web.mjs`); wired into 3d-web as `NES_GAME`
  (`vms.ts`, `worker.ts`, `host.ts`) but **not on a machine yet** (no NES 3D model exists; see "Putting it on a machine").
  Not tried in a browser.

Only the core (`source/core`: CPU, PPU, APU, ~200 mappers, VS System, FDS, NES/Famicom/Dendy) is used. None of Nestopia's
frontends is (the Unix/SDL/GTK UE, Win32, Kaillera, 7zip, unrar). The upstream tree is not modified: it is mounted read-only
into the build container, so there is no patch.

## Files

| file | what |
| --- | --- |
| `vm/src/nes_core.h`, `nes_core.cpp` | C interface on Nestopia's `Nes::Api` (Emulator, Machine, Video, Sound, Input, Cartridge, User): load from memory, run one frame, framebuffer, audio, two pads, reset / power, battery RAM, optional image database. Static buffers only: nothing is allocated per frame. |
| `vm/src/nes_web.cpp` | The workerApi frontend: `main()` loop, paced at 60.0988 Hz (NTSC) or 50.007 Hz (PAL) on the wall clock, sleeping in `workerApi.sleep`; blit, audio, keyboard, reset, battery file, speed report. Header comment has the details. |
| `vm/build-nes-wasm.sh` | Emscripten build in Docker (`web` installs, `websmoke` builds for Node). |
| `vm/make-test-rom.py` | Writes a tiny homebrew test ROM (no game, no third-party code) for `test-web.mjs`. |
| `vm/test-web.mjs` | Node smoke test with a stub `workerApi`. |

## Build

```
emulators/nes/vm/build-nes-wasm.sh web        # -> build/web/nes.{js,wasm}, installed into 3d-web/src/vm/emulators/
emulators/nes/vm/build-nes-wasm.sh websmoke   # -> build/websmoke/ (loads in Node)
3d-web/build.sh                               # picks up nes.js (the .wasm only once a machine uses NES_GAME)
```

Needs Docker (the `buildqemu` image, Emscripten 3.1.50, like the C64 build; container `nes-wasm-build`). First build about
10 minutes under amd64 emulation (the core is ~300 files, compiled once into `build/obj`); relinking after a glue change takes
about 20 seconds. `build.sh web` also copies `NstDatabase.xml` to `3d-web/vms/nes/files/` (see below).

Flags, and why: `-O3 -flto` (the core is many small files: link-time inlining across the CPU/PPU/APU loops), `-msimd128`,
`-fwasm-exceptions` (the core reports errors with C++ exceptions inside; Emscripten's default aborts on a throw),
`NST_NO_ZLIB` (zlib is only for save states and the rewinder, which this port does not offer), `NST_NO_HQ2X / SCALEX / 2XSAI /
XBR` (video filters; the page scales the picture itself, and the NTSC filter is unused too but cannot be switched off).
`NstVideoFilterxBR.cpp` is left out of the build: upstream does not guard it with `NST_NO_XBR` like the other filters and it
does not compile with the macro set. No pthreads, no ASYNCIFY. Result: `nes.wasm` is 1.1 MB.

## Running

The game is the user's own and is never committed: `3d-web/vms/nes/files/game.nes` (any iNES `.nes` or UNIF; the folder is
gitignored). Optional: `files/NstDatabase.xml` (Nestopia's database of known dumps, copied there by the build script; it
corrects bad headers and picks the region). Without the ROM the module reports
`NES ROM not found: put the game ... in 3d-web/vms/nes/files/game.nes` and idles.

- Video 256 x 240 RGBA (`--overscan N` crops N lines top and bottom; 8 gives the 224 lines a TV showed). Pixels are square in
  the buffer; the NES's pixel aspect is 8:7, so the screen mesh should be 4:3 of the 256-wide picture.
- Sound 48 kHz mono 16 bit (Nestopia's own output filter on).
- Region: from the ROM (database / header); `--ntsc` / `--pal` force it.
- Keys (`PC_KEY_CODES`, the same table as the PlayStation): pad 1 arrows, Z = B, X = A, Enter = Start, Shift or Backspace =
  Select. Pad 2: I J K L, U = B, O = A, ] = Start, [ = Select. The page's reset button is the console's reset (soft).
- Saves: battery RAM goes to `/battery.sav` about a second after it changes; `savedFiles: ['battery.sav']` keeps it in the
  browser (OPFS) and gives it back on the next start. The core is asked for its own RAM pointer, so a board with several
  RAM blocks (none common) would not be saved.

Test (Node, no browser):

```
emulators/nes/vm/build-nes-wasm.sh websmoke
node emulators/nes/vm/test-web.mjs                    # generated test ROM, asserts video / sound / pads / pacing / battery
node emulators/nes/vm/test-web.mjs game.nes 10 f.ppm  # any ROM: runs it, presses Start, writes the last frame
BATTERY=emulators/nes/vm/build/websmoke/battery.sav node emulators/nes/vm/test-web.mjs   # power-on count goes 1 -> 2
ARGS=--pal node emulators/nes/vm/test-web.mjs         # 50 fps; DB=1 loads NstDatabase.xml
```

Measured under Node on the Mac (shared, loaded): the test ROM runs at 60.1 fps with the emulator busy about 2% of wall time;
the CPU, PPU and APU cost is nearly constant per frame, so real games should be similar. 6 key events, 670 KB of audio in 7 s.

## Putting it on a machine

No NES model exists yet (`models/game-consoles` has none), so nothing in `machines.ts` uses it. When the model is there: import
`NES_GAME` from `./vms` and give the machine `vm: NES_GAME`; the screen mesh gets the 256 x 240 picture (set `--overscan 8` in
`NES_GAME.args` for the TV crop). Until a machine references it, esbuild drops the `.wasm` from `dist/`.

## Known issues / not done

- Not run in a browser yet (no machine to attach it to); the Node smoke test uses a stub of the same `workerApi` calls
  (`vice_web.c` and this file use the same ones). Pacing in the real worker, the audio ring and the saved-files path are
  therefore untested.
- Only standard pads: the Zapper (Duck Hunt), Power Pad, Family BASIC keyboard and other peripherals are not connected
  (`ConnectController` is forced to two pads so that the database never picks one the page cannot drive).
- Famicom Disk System images (`.fds`) need the FDS BIOS (`disksys.rom`), which is not provided; NSF music files and VS System
  coin / dip switches have no UI.
- No save states, no rewind, no cheats, no mono/stereo or filter options; sound is Nestopia's mono mix.
- Audio is paced by the wall clock, not the sound card: if the page's clock drifts, samples are dropped (ring over 0.25 s) or
  the output underruns briefly, as in the other ports.
- The test ROM covers the NROM mapper only; no commercial game was run (none supplied). The mappers are Nestopia's own, built
  unchanged.
