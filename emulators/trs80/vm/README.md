# TRS-80 Model I (lkesteloot/trs80)

- Upstream: https://github.com/lkesteloot/trs80 (clone in `external-sources/trs80`, not modified)
- Commit: aa63f4b81421581d3a85192dd3244ac26dc0ebf1
- Licence: MIT. The Level II ROM bundled upstream is Tandy/Microsoft code: not redistributed here. The user supplies it in
  `3d-web/vms/trs-80/files/` (`/3d-web/vms/` is gitignored). The bundle `trs80.js` contains no ROM (checked by the build).
- Status: boots Level II BASIC in the browser (`?machine=trs-80`), types, loads cassette programs by CLOAD. Wired into the
  `trs-80` machine in 3d-web.

The upstream core (`z80-emulator`, `trs80-emulator`, `trs80-base`, ...) is TypeScript, so there is no wasm and no Emscripten.
It runs in 3d-web's emulator worker like jsbeeb; `src/trs80-worker-entry.js` stands in for the Emscripten glue.

| Path | What it is |
| --- | --- |
| `src/trs80-worker-entry.js` | The worker module: builds the upstream `Trs80` (Model I, Level II) and drives it from a 60 Hz loop over `workerApi`: frame blit (RGBA), cassette-port audio, keyboard, cassette, floppy |
| `src/trs80.d.ts` | Types for the module, copied to `3d-web/src/vm/emulators/` |
| `build-trs80-web.sh` | esbuild bundle `build/trs80.js`, an empty `trs80.wasm`, installed into `3d-web/src/vm/emulators/` |
| `test-web.mjs` | Node smoke test with a stub `workerApi` |
| `package.json` | Build-only deps (`fflate`, `strongly-typed-events`, `teamten-ts-utils`), versions as in upstream's lock file |

## Building

```sh
brew install esbuild                         # once
(cd emulators/trs80/vm && npm install)       # once: the three third-party packages into vm/node_modules (gitignored)
emulators/trs80/vm/build-trs80-web.sh web    # bundle + install trs80.js, trs80.d.ts, trs80.wasm (placeholder)
emulators/trs80/vm/build-trs80-web.sh test   # also run the Node smoke test
3d-web/build.sh                              # copies trs80.js to dist/assets/emulators/
```

The bundle is one ES module (about 1.6 MB, unminified). esbuild's CLI has no plugins, so the script copies upstream's
`trs80-emulator/src` (without specs) to `vm/build/` and replaces its ROM modules (`Model1Level1Rom.ts` etc., which embed the
ROM images) with empty strings and a stub `CompiledRoms.ts`; the other upstream packages are aliased to their `src/index.ts`.
It fails if a bare import is left in the bundle or the Level II banner text ("MEMORY SIZE") is found in it.

## Files the tester must provide

All under `3d-web/vms/trs-80/files/` (served at `/vms/trs-80/files/`). Only the ROM is required.

| File | What |
| --- | --- |
| `level2.rom` | Model I Level II BASIC ROM, 12288 bytes. For local testing copy upstream's `external-sources/trs80/packages/trs80-emulator/roms/model1-level2.rom` |
| `tapes/tape.cas` | Optional cassette: a `.cas` (raw bytes, as CSAVE writes them; a leader and sync byte are added when missing) |
| `tapes/tape.wav` | Optional cassette as audio (preferred over `tape.cas` when both exist) |
| `disks/drive0.dsk`, `drive1.dsk` | Optional floppies (also `.jv1`, `.jv3`, `.dmk`: `drive0.jv1` etc.). |

At the `MEMORY SIZE?` prompt press Enter (or type a number). To load a tape: type `CLOAD`, press Enter; the cassette
motor starts, the tape plays as audio (you hear it) and the machine reads it; then `RUN`. `SYSTEM` loads machine-language tapes. A tape is played from the start on every boot.

## Adapter options (`VmDefinition.args`)

| Arg | Effect |
| --- | --- |
| `--cg lower` (default) / `--cg original` | The lower-case kit character set, or the original generator (no lower case, 0x00-0x1F are capitals) |
| `--ram 4\|16\|32\|48` | RAM in KB (default 48) |
| `--turbo` | Cassette loading at full CPU speed (no real-time wait; sound muted while the motor runs) |

## Display and sound

64 x 16 characters, 6 x 12 dots per cell: the frame is 384 x 192 RGBA, white on black, blitted when it changes (and every
15th frame). 3d-web stretches it to the 4:3 tube, as the real monitor did. 32-column mode is supported. Sound is the cassette
port (the clicks and the tape tones) sampled at 48 kHz mono.

## Keyboard

The PC keyboard types by the character it prints (the adapter keeps the Shift state and sends the final character, so
Shift+8 is `*`, Shift+2 is `@`, Shift+' is `"`, as on a US PC keyboard). Mapping: Pause / F12 is BREAK
(Escape leaves keyboard capture in 3d-web), Home / Delete / Backslash is CLEAR, Backspace and Left are the left arrow,
`^` is the up arrow, the numpad types the TRS-80 numeric pad. The model's keys click and type too (`TRS80_KEY_NAMES` in
`3d-web/src/desk-keyboard.ts`); shifted digits clicked on the model follow the PC's legends (Shift+2 = `@`, not `"`).
`3d-web/src/vm/pc-keys.ts` has `TRS80_KEY_CODES`, `PC_KEY_CODES` plus IntlRo (`:`), IntlYen (`@`) and Pause.

## Test

`build-trs80-web.sh test` runs `test-web.mjs` in Node: boots to `MEMORY SIZE?` and `READY`, types `PRINT 2+2` and a line with
shifted symbols, then loads a small tokenized BASIC program from a made-up `.cas` (CLOAD, RUN prints 42). It reads the ROM from
the upstream clone (or `TRS80_ROM=...`) and writes a PPM of the last frame to `$TRS80_TEST_OUT` (default: the OS temp folder).

## Known issues

- Disk writes are not saved (images live in the worker's memory).
- No instant `.cmd` / `.bas` loading: only real cassette audio (`.cas`, `.wav`) and floppy images.
- Cassette is a single fixed file per boot (no tape changer UI); disks are fixed at boot too.
- The bundle is not minified (1.6 MB).
- The Level II ROM is Tandy's: the tester must supply it. Level I is not wired.
- In 3d-web the power switch ('trs80_power_button') is at the rear of the keyboard unit, 4.5 cm in front of the monitor and
  behind the power supply: no mouse click reached it in the views tried, and the hint is not clickable. `window.imac.power.press()`
  in the console turns the machine on. Fix in the model (move or expose the button, or a gap behind the keyboard unit).
