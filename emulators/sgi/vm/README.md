# SGI Indigo2 (IRIS) wasm port

- Upstream: https://github.com/techomancer/iris (cloned to `external-sources/iris`, commit 004eeb3ef3d7aae312c77a23a4626cbfacd0d95e, 2026-11-21). Its own git repo; we never commit to it.
- Licence: BSD-3-Clause (libchdman-rs wraps MAME's CHD core, see upstream LICENSE-libchdman-rs.txt; CHD is not built in wasm).
- Machine: Indigo2 (IP22, R4400 reported by the PROM as 250 MHz, 256 MB, Newport XL), IRIX 6.5 / 5.3. The user supplies the PROM and the IRIX disk; they are never redistributed (see "What you must supply").
- Status: **experimental, risky.** The build works; in the browser the real IP22 PROM boots to its graphical menu, the keyboard works, the Command Monitor runs (`hinv` shows IP22, R4400, 256 MB, Newport XL, SCSI disk 1) and the PROM reads the disk through the mailbox (`ls dksc(0,1,8)/` on a blank disk answers "volume header not valid"). No IRIX disk has been tried (none was available), so booting IRIX is untested.

## What is here

| File | What |
|---|---|
| `iris-wasm.patch` | our changes to upstream IRIS (about 1200 lines, mostly new files: wasm shims, flat memory map, host disk and PROM hooks). `build-sgi-wasm.sh` applies it. |
| `src/lib.rs`, `Cargo.toml` | the `sgi-web` cdylib: a C-ABI frontend over `iris` (library only, no egui, no GL, no audio, no CHD, no networking). |
| `src/keys.rs` | XT (set 1) scancode to IRIS key table, generated from `3d-web/src/vm/pc-keys.ts`. |
| `src/sgi.js` (+ `sgi.d.ts`) | the worker module 3d-web loads: its own WASI runtime, thread host, in-memory file system for NVRAM, disk mailbox and frame loop. |
| `test-node.mjs` | Node harness: `bench <wasm> [quick]` and `boot <wasm> --prom F [--disk F] [--seconds N] [--out DIR]` (PNG screenshots). |
| `build-sgi-wasm.sh` | build and install. |

## Build

```
emulators/sgi/vm/build-sgi-wasm.sh        # patch + build into build/
emulators/sgi/vm/build-sgi-wasm.sh web    # ... and install sgi.wasm, sgi.js, sgi.d.ts into 3d-web/src/vm/emulators/
emulators/sgi/vm/build-sgi-wasm.sh export-patch   # rewrite iris-wasm.patch from the working tree of external-sources/iris
3d-web/build.sh                           # then rebuild the page
```

Needs rustup: `rust-toolchain.toml` pins nightly and the `wasm32-wasip1-threads` target (nightly is needed for `wasi_ext` and `parking_lot_core/nightly`; without the latter every lock panics with "Parking not supported"). Release profile: opt-level 3, fat LTO, one codegen unit, panic=abort. Built **without** IRIS's `embedded-proms` feature, so no PROM is in the wasm. The wasm is about 13 MB.

## How it runs

- Interpreter only: the Cranelift JIT is native-only, so wasm runs IRIS's interpreter.
- Each IRIS device thread (CPU, SCSI, graphics, display refresh, timers, serial, ethernet) is a Rust thread, i.e. a Worker on one shared memory (initial 64 MB, max 1.5 GiB). The page must be cross-origin isolated (same as 86Box).
- The module worker serves a mailbox for those threads: the chunked disks (`workerApi.disks`, imported by IRIS as `iris_host.disk_*`, path `host:N`) and the few WASI file calls IRIS makes. An idle "spawner" worker creates the thread Workers (a worker blocked in `Atomics.wait` cannot start workers).
- Graphics: the Newport REX3 display is composed by IRIS's display thread into an RGBA buffer (`GfxDisplay::set_capture`), copied out by `sgi_poll_frame` and blitted to the page. The hardware cursor is part of that frame.
- Input: keys are `PC_KEY_CODES` (XT set 1, `0x100|code` for E0 keys) into `Ps2Controller::push_kb`; the mouse is relative deltas plus left/right/middle buttons into `push_mouse_input`.
- Networking: none. Indigo2 cannot run with the network off, so it gets IRIS's NAT with a stub engine: the guest sees a NIC with nothing on the wire.
- Audio: off (`no_audio`).

## What you must supply

Put these in `3d-web/vms/sgi-indigo2/` (the whole `3d-web/vms/` folder is gitignored):

- `files/prom.bin`: the Indigo2 (IP22) boot PROM, 512 KB (for example the `ip22prom 5.3 Rev E` image, sha256 7b3eb338...). Without it the module reports "SGI PROM not found" and idles.
- `disk/`: your IRIX disk, chunked: `python3 emulators/mac/vm/rechunk.py <raw image> sgi-indigo2 "IRIX HD"`. It is attached as SCSI ID 1 (`--scsi 1=IRIX HD` in `src/vms.ts` `SGI_INDIGO2`; `--cdrom ID=name` attaches a CD image).
- `files/nvram.bin`, `files/nveeprom.bin` (optional): NVRAM and the motherboard EEPROM from a native IRIS run of the same disk (so it has a boot environment). Without them the PROM has an empty environment and ends at "Cannot load /sash ... press any key"; boot by hand from the PROM menu or `setenv`.

IRIX itself must be installed from original media (see `external-sources/iris/clanker/irix/irix-install.md`); never use a pre-built image from elsewhere.

## Wiring (3d-web)

`src/vms.ts` `SGI_INDIGO2` (id `sgi-indigo2`, emulator `sgi`), `src/vm/worker.ts` `EMULATORS.sgi`, `src/vm/host.ts` (`sgi` uses `PC_KEY_CODES`). `src/machines.ts` is not touched: the machine entry is stage 5.

**Stage 5 note, screen shape:** the 3D monitor's screen is 4:3, the Newport framebuffer is 1280 x 1024 (5:4), and the PROM sometimes reports 1282 x 1024 (the page handles a size change; `video_open` fires again). Show it stretched, letterboxed or cropped as the model needs; do not assume 1280.

## Measurements (honest numbers)

Machine load was 1.7-3.4 during all runs (a shared Mac, Apple Silicon, Node 26 / V8; the browser run was in the Claude desktop browser pane).

| Run | Result |
|---|---|
| `iris-bench --quick`, native interpreter, same profile | 142.2 guest MIPS (228.7 DMIPS), 100% accuracy |
| the same bench in wasm under Node | 70.9 guest MIPS aggregate, 100% accuracy (40/40 checksums), 23.8 s; most CPU kernels 63-88 MIPS, memory kernels 24-34. About half of native. |
| PROM idle loop in wasm (Node) | about 64-68 Mcycles/s |
| in the browser, PROM idle (`workerApi.reportSpeed`: retired instructions per second over 250 MHz; not MIPS) | 26%, about 65 M retired instructions/s |

So it runs the PROM at roughly a quarter of real time, if one instruction takes one clock. An IRIX boot is untested; expect minutes to the login, and a slow desktop (100% would be a real 250 MHz R4400). It cannot be made faster here without a JIT (no wasm JIT exists for it).

## Known issues and open problems

- **IRIX never booted.** Only the PROM was run, with blank disks.
- **PROM menu input:** the PROM's menu is driven by the keyboard: Space/Esc dismiss "press any key", digit keys pick menu options (`5` = Enter Command Monitor, then type commands). Mouse clicks on the menu items showed no visible reaction in a short test (the pointer moves, so movement works): unresolved, it may need the click to land on the icon; the button path (`sgi_mouse` buttons) is unverified. Arrow keys did nothing visible either.
- **Reset button is ignored.** `Machine::reset` stops and joins every device thread, which cannot run from the module worker while those threads wait on its mailbox (calling `sgi_reset` trapped with `unreachable`). It needs to run on its own thread with the main exports using `try_lock`.
- **NVRAM is not persisted.** IRIS saves NVRAM on a normal machine stop, which never happens in a browser tab. `savedFiles` is wired (the in-memory file system looks like Emscripten's `FS` for it) but nothing writes the files until IRIS does; a periodic save needs an IRIS change (monitor command `nveeprom save`).
- **Pause** only pauses the module worker's loop; the emulation threads keep running.
- No sound, no networking, no CHD/camera. Serial ports and the monitor TCP port fail to bind (harmless).
- Memory: shared memory is allocated up to 1.5 GiB; browsers on low-RAM devices may refuse. There is one Worker per emulated device thread (count not measured).
- "MC: GIO Timeout" and "Bus error on uncached read" lines on the console are the PROM probing empty GIO slots, not errors.
