# Apple II (AppleWin-rs) for WebAssembly

An Apple //e (Enhanced) in [AppleWin-rs](https://github.com/AaronSaikovski/AppleWin-rs)'s emulation crates
(`external-sources/AppleWin-rs`, GPL-2.0-or-later), built to plain `wasm32-unknown-unknown`: no Emscripten, no
wasm-bindgen, no threads. It runs on the page's emulator worker like the other emulators; the Apple II in the scene
(`?machine=apple-ii`) is its screen.

| Path | What it is |
| --- | --- |
| `src/lib.rs` | The frontend: the //e (`apple2-core`), the NTSC renderer (`apple2-video`), speaker synthesis, a C ABI |
| `src/keys.rs` | PC scan codes (`3d-web/src/vm/pc-keys.ts`) to Apple //e ASCII; Alt/Cmd left and right are Open/Closed Apple |
| `src/apple2.js` | Worker module standing in for Emscripten's glue: instantiates the wasm, exposes `HEAPU8`, runs the 60 Hz loop over `workerApi` |
| `build-apple2-wasm.sh` | Builds and installs `apple2.{wasm,js,d.ts}` into `3d-web/src/vm/emulators/` |
| `test-web.mjs` | Node smoke test with a stub `workerApi`: boots, types `PRINT 2+2`, writes `build/frame.ppm` |

The AppleWin-rs tree is not modified. This crate is its own Cargo workspace and depends on `apple2-core` and
`apple2-video` by path. `apple2-audio` comes in through `apple2-core`.

## Building

```sh
rustup target add wasm32-unknown-unknown   # once
emulators/apple2/vm/build-apple2-wasm.sh        # build + install (the wasm is about 130 KB)
emulators/apple2/vm/build-apple2-wasm.sh test   # also cargo test and the Node smoke test
```

`.cargo/config.toml` passes `--import-undefined` to the linker: `a2_log` is imported from the page.

## Machine

- Apple //e Enhanced (65C02), the ROM AppleWin-rs embeds, with its extended 80-column card (128 KB). **No Apple II or
  II+ ROM ships with AppleWin-rs** (`roms/rom_130.bin` is empty), so the 1977 model in the scene runs a //e. Swapping
  `ROM` and the model in `src/lib.rs` is all a II/II+ ROM would take.
- No Disk II is installed: with nothing to boot the monitor starts Applesoft at the `]` prompt. The scene's drives are
  decoration. Disk images (`bus.load_disk`) and the DOS 3.3 master in `AppleWin-rs/bin` are the next step.
- Video 560 x 384 RGBA, NTSC colour (`NtscRenderer`, TV mode). Sound: the speaker only, mono, 48 kHz, 16-bit big-endian
  (what `audio-worklet.ts` reads), with AppleWin-rs's duty-cycle averaging and DC filter. No Mockingboard.
- 17,050 cycles a frame, paced to 60 frames a second with `workerApi.sleep`; reports speed once a second.

## Keyboard

Letters are always capitals. Esc, Return, Tab, Backspace/Delete (DELETE), the arrows (Left/Right `$08`/`$15`,
Up/Down `$0B`/`$0A`) and Ctrl+letter work as on the //e. Alt-left/Cmd-left is Open Apple (button 0), Alt-right/Cmd-right
Closed Apple (button 1). A typed character waits until the program has read the previous one. No joystick yet.

## In 3d-web

`vms.ts` `APPLE_II` (emulator `apple2`, no files or disks), `worker.ts` `EMULATORS.apple2`, `machines.ts` `apple-ii`
(picture on the `screen` mesh, the power supply block `power_block` is the power button), `crt.ts` `APPLE_MONITOR_CRT`.

## Verified

- `cargo test`: key mapping, and 300 frames boot to "Apple //e" and `]` with the boot beep.
- Node smoke test: 400 frames at 100 % of real time; typing `PRINT 2+2` prints `4`.
- Browser (`http://localhost:5173/?machine=apple-ii`, the Claude app's built-in browser): power on, the banner and
  prompt appear on the monitor, `PRINT 2+2` typed through the VM's `key()` gives `4`, speed 100 %, no console errors.
  The power supply block was not clicked with the pointer (powered with `imac.power.press()`), and the sound was not
  listened to.
