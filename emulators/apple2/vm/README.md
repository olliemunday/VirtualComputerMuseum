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
- A Disk II controller in slot 6 with two drives (`Disk2Card`, AppleWin-rs's firmware). As on a real //e, power on with
  no disk and drive 1 spins while the boot ROM waits: put a disk in and it boots, or RESET drops to Applesoft at `]`.
  Images: `.dsk`/`.do` (DOS order), `.po` (ProDOS order), `.nib`, `.woz` (also found by its magic), 2IMG unwrapped.
  Writes stay in memory until the disk is ejected (nothing is written back to the library file).
- While a drive with a disk in it spins, `apple2.js` runs extra frames flat out within 11 ms of each 1/60 s, with no
  sound for those frames (AppleWin's "enhanced disk speed"): at 1x the DOS 3.3 System Master takes over a minute of
  emulated time to boot, this way about 4 s. ProDOS boots quickly at 1x anyway.
- Video 560 x 384 RGBA, NTSC colour (`NtscRenderer`, TV mode). Sound: the speaker only, mono, 48 kHz, 16-bit big-endian
  (what `audio-worklet.ts` reads), with AppleWin-rs's duty-cycle averaging and DC filter. No Mockingboard.
- 17,050 cycles a frame, paced to 60 frames a second with `workerApi.sleep`; reports speed once a second.

## Keyboard

Letters are always capitals. Esc, Return, Tab, Backspace/Delete (DELETE), the arrows (Left/Right `$08`/`$15`,
Up/Down `$0B`/`$0A`) and Ctrl+letter work as on the //e. Alt-left/Cmd-left is Open Apple (button 0), Alt-right/Cmd-right
Closed Apple (button 1). A typed character waits until the program has read the previous one. No joystick yet.

## Disks (C ABI)

`a2_disk_buf(len)` gives a buffer the page copies a whole image into; `a2_disk_insert(drive, fmt)` puts it in drive 0
or 1 (`fmt` 0 DOS order, 1 ProDOS, 2 nib, 3 WOZ; returns 1 if taken); `a2_disk_eject(drive)`; `a2_disk_status()` is
the 86Box-style word: bit 2i drive i's motor (its IN USE lamp), bit 2i+1 a disk in it. `apple2.js` drives them from
the media library like 86Box's floppies: `workerApi.media.takeFloppy()` each frame, `disks.open/size/read` into the
buffer, `media.floppyDone(...)`, and `workerApi.floppyStatus(word)` whenever the word changes (`worker-media.ts`
builds `FloppySlots` for `apple2` too, with its own refusal texts).

## In 3d-web

`vms.ts` `APPLE_II` (emulator `apple2`, no files or disks; media slots `fd0` / `fd1` take 5.25" disks), `worker.ts`
`EMULATORS.apple2`, `machines.ts` `apple-ii` (picture on the `screen` mesh, the monitor's `Power Button`; `slots` for
the two Disk II drives, `table: ['apple-ii-dos33-floppy']`), `apple2-drives.ts` (the latches, click to eject, the IN
USE lamps), `crt.ts` `APPLE_MONITOR_CRT`. The DOS 3.3 System Master lies on the table as a package
(`3d-web/packages/apple-ii-dos33-floppy`, AppleWin's copy of Apple's disk).

## Verified

- `cargo test`: key mapping; no disk: the banner, drive 1 spinning, the boot beep, and RESET gives `]`; the DOS 3.3
  System Master boots (DOS's `$3D0` vector set, drive stopped); a ProDOS disk put in while the boot ROM waits boots.
  Drive 2: with DOS up, the disk moved to drive 2, `CATALOG,D2` spins drive 2 only and lists it.
- Node smoke test: 400 frames at 100 % of real time; RESET, then typing `PRINT 2+2` prints `4`.
  `node test-web.mjs out.ppm <image>` boots a disk through the same media calls: the System Master is at its title
  screen and `]` by frame ~240 (4 s) with the fast disk mode.
- Browser (2026-11-24): the disk on the table, aimed at Drive 1, lines up with the slit and the latch lifts; put in,
  it slides in and the latch shuts; power on boots DOS 3.3 on the monitor with Drive 1's lamp lit ~3.5 s; a click on
  the drive lifts the latch and the disk comes half out. Powered on with no disk (lamp lit, drive spinning), a disk put
  in then boots DOS 3.3. The hover and insert were driven with the built-in browser's pointer while its pane was hidden
  (animations stepped with `__accessories.advance`), so the motion was seen in stills, not live.
- Browser (`http://localhost:5173/?machine=apple-ii`, the Claude app's built-in browser): power on, the banner and
  prompt appear on the monitor, `PRINT 2+2` typed through the VM's `key()` gives `4`, speed 100 %, no console errors.
  The power supply block was not clicked with the pointer (powered with `imac.power.press()`), and the sound was not
  listened to.
