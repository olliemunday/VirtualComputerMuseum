# BBC Micro (jsbeeb)
- Upstream: https://github.com/mattgodbolt/jsbeeb (`external-sources/jsbeeb`, not modified)
- Commit: 85235789c9b71c5dee3c7a80b3240ccfa2210d18
- Licence: jsbeeb is GPL-3.0-or-later (its VDFS ROM source is CC0). The bundle `bbc.js` contains jsbeeb code, so it is GPL-3
  too. The Acorn ROMs (MOS 1.20, BASIC II, DFS 1.2) are NOT redistributable: the user supplies them locally and they stay
  out of git (`/3d-web/vms/` and `*.rom` are in `.gitignore`).
- Status: boots to the BASIC prompt, runs at about 32 virtual MHz in Node (16 x real time), not yet wired into a scene.

jsbeeb is plain JavaScript, so there is no wasm and no Emscripten. It runs in 3d-web's emulator worker like the other
emulators; a thin module (`src/bbc-worker-entry.js`) stands in for the Emscripten glue, as `apple2/vm/src/apple2.js` does.

| Path | What it is |
| --- | --- |
| `src/bbc-worker-entry.js` | The worker module: builds a jsbeeb CPU (model, VIAs, 8271 FDC, CRTC), video, sound and disc drives, and runs the 50 Hz loop over `workerApi` |
| `src/node-shims.js` | Stands in for `fs`, `path`, `url` (jsbeeb's loader reads ROMs from disc on its Node path, which is what a Worker takes): the bytes come from the page's files |
| `src/pako-stub.js` | Stands in for `pako` (zip/gzip images; not supported here) |
| `src/bbc.d.ts` | Types for the module, copied to `3d-web/src/vm/emulators/` |
| `build-bbc-web.sh` | esbuild bundle `build/bbc.js`, an empty `bbc.wasm`, installed into `3d-web/src/vm/emulators/` |
| `test-web.mjs` | Node smoke test with a stub `workerApi` (details below) |

## Building

```sh
brew install esbuild                      # once
emulators/bbc/vm/build-bbc-web.sh web     # bundle + install bbc.js, bbc.d.ts, bbc.wasm (placeholder, 8 bytes)
emulators/bbc/vm/build-bbc-web.sh test    # also run the Node smoke test
3d-web/build.sh                           # copies bbc.js to dist/assets/emulators/
```

The bundle is one self-contained ES module (about 700 KB, unminified), loaded by `worker.ts` as `./emulators/bbc.js`.
`bbc.wasm` is an 8-byte empty module: `vms.ts` needs a `wasmUrl` and the host fetches it (the Alto does the same). jsbeeb's
`src/` is bundled in place; nothing under `external-sources/` is patched. Only `fs`, `path`, `url` and `pako` are aliased.

## ROMs and discs (user supplied)

The model is jsbeeb's "BBC B with 8271 (DFS 1.2)". Put these three 16 KB images in `3d-web/vms/bbc-micro-model-b/files/`
(the names are jsbeeb's own, from its `public/roms/`):

| File | What |
| --- | --- |
| `os.rom` | MOS 1.20 (the BBC B operating system) |
| `BASIC.ROM` | BBC BASIC II |
| `DFS-1.2.rom` | Acorn DFS 1.2 (8271 disc filing system) |

`vms.ts` lists them under `optionalFiles`, so a missing one does not fail the page load: the module reports
`BBC Micro ROMs not found: <names>. Put ...` through `workerApi.reportError` and stays idle. jsbeeb's GitHub repository ships
copies in `public/roms/` ("fair use if you own the ROMs"); do not copy them into a tracked or served location of this repo.

Discs are `.ssd`, `.dsd` (sector images) or `.hfe` (the file name must keep its extension: it picks the format).
Declare them in `vms.ts` `disks` like any other VM's: a chunked image (`emulators/mac/vm/rechunk.py`, into
`3d-web/vms/bbc-micro-model-b/disk/`) or a user floppy from IndexedDB. The first two disks are drive 0 and drive 1
(a dual drive, as a Cumana would be), or `args: ['--disc0', 'Name.ssd', '--disc1', 'Other.dsd']`. Changes to `.ssd`/`.dsd`
discs are written back through `workerApi.disks.write` (about once a second after a change), so the page keeps them in the
browser; `.hfe` discs are read-only. The page's floppy swap (`vm.floppyInsert(drive, name)`, `floppyEject`) works for drive
0 and 1, and `floppyStatus` carries each drive's motor (LED) and disc-in bits. A disc inserted while running is read at once.
With nothing in the drives the machine shows the BASIC prompt.

## Video

jsbeeb's `Video` draws a 1024 x 625 RGBA framebuffer. The module crops the window jsbeeb's own RGB monitor shows (columns
80..976, rows 12..612) inside the paint callback and blits it with `workerApi.blit(ptr, size)`:

- **896 x 600 pixels, RGBA** (bytes R, G, B, A with A = 255, 4 bytes a pixel, `didOpenVideo(896, 600)` once; no conversion
  needed because jsbeeb's `Uint32` pixels are already R, G, B, A in memory on a little-endian machine).
- 50 frames a second (PAL fields); a frame is sent whenever the CRTC finished one in the slice (about every slice).
- The picture's natural shape is 896:600 = 1.49:1 (jsbeeb shows it in a 4:3-ish monitor); a 4:3 CRT screen mesh stretches it
  a little. MODE 7 and the other text modes use 640 x 512 of the 896 x 600 window, centred, as on a real monitor's overscan.

## Sound

The SN76489 renders at 500 kHz in `SoundChip`; jsbeeb's own board output filter (`outputStages(..., 'board')`: 7.2 kHz
low-pass and the coupling high-passes) and its polyphase resampler (101 taps, cutoff 0.4 x 48 kHz) bring it to **48 kHz, mono,
32-bit little-endian float**: `didOpenAudio(48000, 32, 1)`, about 960 samples a 20 ms slice into `workerApi.enqueueAudio`. The
host's `audio-worklet.ts` already plays 32-bit float and 1 channel. Disc drive noise and the relay click are not played.

## Input

Host key events arrive as numeric codes and the module turns them back into `KeyboardEvent.code` names with the host's own
tables (`PC_KEY_CODES`, `ADB_KEY_CODES`), then into jsbeeb keys. **`host.ts` picks the table by emulator name, and an
emulator it does not list gets the ADB (Mac) one**, so until `host.ts` lists `'bbc'` with `PC_KEY_CODES` the VM runs with
`--keys adb` (set in `vms.ts`). After that one-word change in `host.ts` (line with `PC_KEY_CODES`: add `|| definition.emulator === 'bbc'`),
change the argument to `--keys pc`. Both tables are tested.

| PC key | BBC key |
| --- | --- |
| F12 | BREAK (reset while held; hold Shift while pressing it to boot drive 0, `SHIFT+BREAK`) |
| F10 | f0 |
| F1 .. F9 | f1 .. f9 |
| End | COPY |
| Home | SHIFT LOCK |
| Caps Lock | CAPS LOCK |
| Esc | ESCAPE |
| Backspace, Delete | DELETE |
| Tab, Enter, arrows, Ctrl, Shift | the same |

Typed characters use jsbeeb's "natural" layout (`--layout natural`, the default): the BBC key that prints the character the PC key
prints on a US keyboard, so Shift+2 gives `"`, Shift+8 `*`, `+` is Shift+`=` (the BBC itself has `+` on Shift+`;`). The
Backquote key types the pound sign. `--layout physical` binds keys by position instead (punctuation keys then differ from the character printed on the PC key). The numeric keypad is for the Master and does nothing on a B.
Reset in the host (`vm.reset()`) is a power-on reset (`cpu.reset(true)`), not BREAK.

## How the module plugs in

`vms.ts` `BBC_MICRO_MODEL_B` (`emulator: 'bbc'`, `optionalFiles` for the ROMs, `args: ['--model', 'B-DFS1.2', '--keys', 'adb']`) and
`worker.ts` `EMULATORS.bbc`. The module provides its own `module.HEAPU8` (a plain buffer the frame, sound and disc images are
staged in, so the worker's `blit`, `enqueueAudio` and `disks.read` work unchanged) and `module.FS` (a map the worker's `preRun`
writes the page's files into). The loop runs 40,000 cycles (20 ms) a slice, polls input, floppy actions and the reset flag,
blits, enqueues sound, then sleeps to the deadline in `workerApi.sleep` (it never returns, like the other loops). It reports
its speed in percent once a second. Arguments: `--model` (jsbeeb model name or synonym), `--keys pc|adb`, `--layout natural|physical`,
`--disc0 NAME`, `--disc1 NAME`, `--turbo` (no pacing, for tests).

## Verified (Node, `test-web.mjs`)

Node 26, Apple silicon, ROMs and discs read from jsbeeb's `public/` for the test only:

- No ROMs: one `reportError` naming `os.rom, BASIC.ROM, DFS-1.2.rom` and `3d-web/vms/bbc-micro-model-b/files/`, no frame, no crash.
- Boot: after 200 frames (4 s emulated) the MODE 7 screen reads `BBC Computer 32K`, `Acorn DFS`, `BASIC`, `>`; typed
  `PRINT 2+2` prints `4` and `PRINT "HELLO"` prints `HELLO` (keys come through the PC key table and the natural layout).
- `VDU 7` makes the beep (peak 0.15) in the 48 kHz float stream. Frame: 896 x 600, text where jsbeeb's page puts it.
- Discs: `*CAT` of `Welcome.ssd` in drive 0 lists `!BOOT`, `W.PHOTO`, ...; `*SAVE :1.TESTFIL 3000 3010` on a blank disc in
  drive 1 is written back through `disks.write` and shows in `*CAT 1` and in the host's image; drive 0's image is untouched;
  `floppyStatus` reports motor and disc bits. SHIFT+BREAK (Shift held, F12) boots the Welcome disc's `!BOOT`.
- Speed, flat out (`--turbo`), 30 s emulated: the whole loop (execute, crop, blit, sound) **32 virtual MHz** (16 x a real 2 MHz
  BBC), `execute()` alone **46 MHz**. Measured on a shared machine; expect the browser worker to be somewhat slower.
- Not yet checked in a browser (the machine has no scene wiring): the page's audio path, the key tables through `host.ts`, a chunked disc.

## Known issues and not done

- `host.ts` has no `'bbc'` entry (key codes, above); no `machines.ts` entry (the 3D model has no screen mesh and is to be paired
  with a CRT), no exhibit text.
- No VDFS (jsbeeb's CC0 PC-folder filing system): its folder store uses `fs` and the page's File System Access API, so it is not
  trivial in a worker. Everything the museum needs comes from the disc images.
- Not supported: tapes (cassette), Econet, Tube second processor, Music 5000, teletext adaptor, the printer, the mouse and
  joysticks, the other models (Master, B+, Atom) and their ROMs, zip/gzip discs (unpack them first). The model argument already
  takes other jsbeeb models, but only the ROM names of the B are documented and tested.
- CMOS settings (`*CONFIGURE`) are not kept (the B has none). Disc drive noise is not played.
- The CPU is jsbeeb's JavaScript 6502 in one worker thread; no JIT or wasm CPU. If the loop falls more than 100 ms behind (tab hidden, slow
  machine) it resets its deadline rather than catching up in a burst.
