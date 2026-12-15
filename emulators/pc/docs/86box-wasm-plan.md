# 86Box → WebAssembly port plan

Written 2026-11-16 against `external-sources/86Box` at `c04d7d661`.

## Status (2026-11-16)

### Phase 0 done: native baseline

All measurements are on an Apple M4 Pro, with native arm64 Release builds using the SDL frontend.

**Test VM:** `emulators/pc/vm/p166-bench/`
- Hardware: MS-5119, P54C 166, 16 MB, S3 Trio64V+ (Diamond Stealth64 Video 2001 BIOS), SB16.
- Disk: a copy of the Windows 95 OSR2 disk from the Retro PC Simulator project, 520 MB, FAT32.
- **BIOS:** the board uses the **AwardBIOS 4.51PG** option (`ms5119_451pg`, `MS-5120.BIN`). The AMI BIOS (`A37EB.ROM`, 1995) can't boot a FAT32-LBA (type 0x0C) partition ("Disk I/O error"), presumably because it lacks INT 13h extensions.
- **Golden state:** `golden/` holds the disk, config and NVRAM after the first boot and hardware detection. The S3 driver files were skipped (no Win95 media), so Windows runs in 16-colour VGA. Every benchmark restores this state first.

**Tools** (in `emulators/pc/vm/tools/`):
- `bench.py` starts 86Box held through its automation socket, runs `step 1000` repeatedly, and reports emulated ms per wall ms (unpaced, so above 100% is headroom).
- `ctl.py` sends one-off automation commands, for example to drive the BIOS setup.

**Results, 60 emulated seconds from power-on:**

| Build | Whole run | Busy phase (Windows GUI, CPU-bound) |
|---|---|---|
| Native dynarec | 566% | ~515% |
| Native interpreter (`DYNAREC=OFF`) | 159% | ~125–135% |

- Both builds reach the same Windows screen about 20 s after power-on, in emulated time.
- After that, Windows idles in a busy-wait. That is the realistic steady state, because Windows 95 doesn't halt the CPU when idle.
- **Profile of the interpreter build (busy phase):** the CPU thread is the bottleneck, almost all of it `exec386` plus opcode handlers. Video blit (memmove) is about 1%, and sound doesn't register.

**What it means for the browser:** WebAssembly typically costs 1.5 to 2.5× against native for an interpreter like this. That predicts roughly **50–90% of real time** in the browser under full load. The interpreter alone is probably not enough for a P166 at full speed, so Phase 4 (the WebAssembly JIT backend) or major interpreter work is likely needed. Phase 1 measures it directly.

### Phase 1 done: embedded frontend and Emscripten build

- **New frontend in `src/wasm/`:**
  - `wasm_main.c`: main() and the run loop on the main thread, RGBA frame hand-off, and bench mode (`--bench N`).
  - `wasm_plat.c`: POSIX platform functions.
  - `wasm_ui.c`: UI stubs.
  - `wasm_sound.c`: silent sound output for now.
  - `host.h`: the host bridge, with `host_native.c` as the headless implementation.
- **New CMake options:**
  - `EMBEDDED`, forced on with Emscripten.
  - `SLIRP` and `SNDFILE`, forced off with Emscripten. Without them you get `network/net_slirp_none.c` and `wasm/compat/sndfile.h`.
- **Native headless check:** boots the same Windows 95 state at 144% (busy phase ~121%), on par with the SDL interpreter build. This is the reference to compare the Emscripten build against.
- **Build:** `emulators/pc/vm/build-86box-wasm.sh node` builds the Node.js benchmark variant in the `86box-wasm-build` container.
- **wasm32 fixes:** `device_t.local` is a 32-bit `uintptr_t` on wasm32, so `local >> 32` / `>> 40` was undefined behaviour and trapped (`nvr_at.c`, `net_dp83815.c`, `net_i8255x.c`). Casting to `uint64_t` first fixed it, and `-Wshift-count-overflow` reports no other sites.
- **Result: the Emscripten build runs the machine correctly.** It boots the golden Windows 95 state to the same screen as native, with identical frames. Speed in Node 26 on an M4 Pro, 60 emulated seconds:

  | Build | Overall | Busy phase (23–60 s) |
  |---|---|---|
  | Native headless (same frontend) | 139% | 114% |
  | WASM, default tiering | 66% | 62% (55% early, ~77% after TurboFan tier-up at ~46 s) |
  | WASM, `--no-liftoff` | 68% | ~57–73% |

  WASM is **1.4–2.2× slower** than native per emulated second. In steady state, once tier-up has finished, it is about 1.45×.

**Conclusion:** the interpreter in wasm reaches roughly **60–77% of real time** for a P166 under load. That works, but the machine runs too slowly. Getting to full speed needs Phase 3 (profiling, LTO, hot-path fixes; a gain of perhaps 1.2–1.4×) and very likely Phase 4 (the wasm JIT backend). Phase 2 (browser integration) doesn't depend on either one and can go ahead in parallel.

### Phase 4 done (first pass): WebAssembly JIT backend

Design, decisions and debug knobs are in `86box-wasm-jit-design.md`. Built with `build-86box-wasm.sh jit` into `build/wasm-node-jit`.

- **Speed, Node 26 on an M4 Pro, 60 emulated seconds, same session, machine under other load:**

  | Build | Overall | Busy phase (23–60 s) |
  |---|---|---|
  | WASM interpreter | 91% | 75% |
  | WASM JIT | 180% | 165% |

  The interpreter's overall figure rose from 74% because IDE reads are now synchronous under Emscripten (`hdc_ide.c`); the async path cost thread round trips to the main thread. The slowest single emulated second under the JIT was 62% (disk-bound, at 20 s).
- **Coverage:** every uop has a handler except 3DNow!. All 42,650 blocks of the Windows 95 boot compile; none fall back to the interpreter. 90% of block exits link straight to the next block with a tail call.
- **Verification:** boot frames equal the interpreter's at every 5 s step except 140 pixels of mouse cursor at 20 s (timing). `tools/jit-tests/fpu/compare.sh` and `tools/jit-tests/mmx/run.sh` (bare-metal x87 and MMX tests) give identical output on JIT and interpreter.
- **Known gaps:**
  - x87 arithmetic under a rounding mode other than nearest rounds to nearest in every wasm build, interpreter included (`fesetround()` does nothing in wasm). Needs a software-float route.
  - Untested: unmasked x87 exceptions, faults on FPU/MMX memory operands, paging faults on the 64-bit slow paths.
  - `codegen_wasm_link()` duplicates the dispatcher loop's checks between blocks; a new check in the loop must be added there too.
- **Round 2 (worst case, batch modules; `86box-wasm-jit-design.md`, Performance round 2):** the slow boot seconds were JIT compile bursts (new driver code), not disk. A compile threshold (8 interpreted visits) and batch modules (up to 256 blocks per wasm module) took the browser's unpaced run from 144% overall / 146% busy / worst second 38% to 201% / 183% / 82%.
- **Next speed lever (before round 2):** one module per block makes every block-to-block hop cross a module boundary (measured: 3 ns per hop inside one module, 200–500 ns across thousands of modules). Compiling many blocks, or the hot ones, into shared modules is the main remaining gain.

### Phase 2 done: 86Box in 3d-web

Windows 95 boots to the desktop on the Vionex Tower's monitor in the 3D page (`?machine=pc-tower`, power button), with the JIT, keyboard, mouse, the chunked hard disk and saved BIOS settings. Verified 2026-11-16 (Playwright scripts in the session scratchpad, `compat/`):

| Browser | PC boots to the desktop |
|---|---|
| Claude app built-in browser (Electron, Chrome 156) | yes, dev server and `vite build` output (before the fix: hung at "starting") |
| Chromium 148 and 159 (Playwright, headless) | yes |
| Google Chrome 157 and Brave 157 (headless) | yes |
| WebKit 26.4 (Playwright, headless) | yes |
| Firefox 150 (Playwright build) | not tested: the browser does not launch on this machine |

- **The built-in browser hang (fixed):** that browser fails every worker created *inside a worker* from an http(s) URL, at once, with an error event that has no message; a nested worker from a `blob:` URL loads, and http(s) modules it imports load too (plain Chromium 148/159, Chrome 157 and WebKit load such workers). Emscripten 3.1.50 only logs a pool worker's error to the emulator worker's console and then waits forever for the pool before calling main(), so the PC sat at "starting" with no error. `worker.ts` now wraps `Worker` in the emulator worker: each thread worker starts as a one-line blob module (`import "<real 86Box.worker.js URL>"`), so its own imports still resolve against its real URL.
- **Startup failures are visible:** a thread worker's error or failed load, an uncaught error in the emulator worker, and Emscripten error output reach the page's diagnostics (`note`/`error` messages, shown on the page by `capture.ts`), as do the startup steps (code loaded, wasm compiled, thread workers ready, main() started). If main() is not reached within 45 s of the start (`STARTUP_TIMEOUT_S`, `host.ts`) the VM fails with "the emulator did not start within 45 s (last step: …)".

- **Build:** `emulators/pc/vm/build-86box-wasm.sh web` → `build/wasm-web`, installed under Emscripten's own names as `3d-web/src/vm/emulators/86Box.{js,wasm,worker.js}` (86Box.js asks for `86Box.worker.js`, which imports `./86Box.js`: the names must match on a case-sensitive host; `vite build` output checked for exact-case references). Flags: the `jit` flags without NODERAWFS, plus `-sENVIRONMENT=worker -sMODULARIZE -sEXPORT_ES6 -sEXPORT_NAME=emulator -sEXIT_RUNTIME -sEXPORTED_RUNTIME_METHODS=FS`, `-DDYNAREC=ON -DEMBEDDED_JS_HOST=ON`. 512 MB fixed shared memory, pthread pool of 8 (threads must come from the pool: main() never yields to the worker's event loop, so a worker created later could never start).
- **VM data:** `emulators/pc/vm/web/package.sh` fills `3d-web/vms/pc-p166-win95/`: `86box.cfg` (golden config, disk as `disks/win95.img`, sound unmuted), the golden NVRAM, the two ROMs (MS-5120.BIN, the Stealth64 Video 2001 BIOS; user-supplied, keep local: `3d-web/vms/` is outside `public/`, so `vite build` copies none of it, and `3d-web/vms/.gitignore` ignores all of it; `emulators/pc/vm/web/.gitignore` ignores `build/`), and the golden VHD converted to raw (`vhd-to-raw.py`, into `emulators/pc/vm/web/build/`) and chunked by `emulators/mac/vm/rechunk.py`.
- **Threading:** 86Box's main() (and the CPU loop) runs on the page's emulator worker (`worker.ts`), which holds `workerApi`; blit/S3/sound threads are Emscripten pthread workers. Host calls happen only on the main thread. `host_idle()`/`host_poll_input()` also run calls other threads proxied to the main thread (`emscripten_current_thread_process_queued_calls`), since the main thread never returns to its event loop.
- **Host bridge** `src/wasm/host_js.c` (host.h against `workerApi`): frames are diffed by row and only changed rows are blitted; input through the page's lock-word buffer (keyboard: the page maps `KeyboardEvent.code` to 86Box scan codes, `3d-web/src/vm/pc-keys.ts`, set 1 with extended keys as 0x1xx → `keyboard_input()`; mouse: deltas → `mouse_scale()`, buttons → `mouse_set_buttons_ex()`, `mouse_capture` forced to 1 because the PS/2 mouse reports nothing otherwise); `host_idle()` → `workerApi.sleep()` (Atomics.wait, woken by input); speed → `workerApi.reportSpeed()` (`vm.speed`, shown in diagnostics); audio → `didOpenAudio`/`enqueueAudio`/`audioBufferSize` (byte-swapped to the big-endian samples `audio-worklet.ts` reads).
- **Disk:** no change to `hdd_image.c`. `host_init()` creates `/disks/<name>` for each page disk as an Emscripten FS node whose `read`/`write`/`llseek` call `workerApi.disks` (ChunkedDisk + browser overlay). The IDE code sees a raw image. Writes are saved in the browser (OPFS overlay) unless `?vm_no_save`.
- **Files:** `worker.ts` writes `VmDefinition.files` into MEMFS before start, now with folders (`nvr/…`, `roms/…`); args `-P / -R /roms -N`.
- **NVRAM persistence:** `VmDefinition.savedFiles: ['nvr/']`. `3d-web/src/vm/saved-files.ts` keeps those files in OPFS (`vm-disks/<vm id>/saved-files/files.dat`, beside the disk overlay, one sync handle opened before start); the worker checks MEMFS at most once a second from `sleep()`/`acquireInputLock()` and on pause/exit and rewrites the file when one changed (86Box writes the CMOS every 2 emulated seconds when dirty). A saved copy replaces the packaged golden NVRAM at start; `?vm_no_save` turns it off with the disk saving; "Erase Saved Disk Changes" resets it too. `86box.cfg` is not kept (86Box only writes it on power-off or when it falls back from a missing ROM/card). Verified: saved copy used on the next start and written back by 86Box with a marker byte kept; untouched with `vm_no_save`.
- **Page:** hints name the machine ("Click the screen to use the PC", "Starting the PC…"); the monitor has `screenInset: 0.03`, so the whole 640×480 picture shows inside the bezel (checked with a test pattern). Input checked with real DOM events: headless Chromium 159 (click → pointer lock, relative mouse moves, Enter on the dialog, Ctrl+Esc opens the Start menu, release); the built-in browser refuses pointer lock (`WrongDocumentError`), so `capture.ts` then falls back to the trackpad mode (drag moves, click clicks, keys go to the guest, Done releases), checked there with real clicks, drags and keys.
- **JIT in the browser:** `worker.ts` passes the binary as `Module.wasmBinary`, so the JIT's existing `getBinarySync(wasmBinaryFile)` returns it (no JIT change). `WASM_JIT_*` knobs are Node-only (`process.env`).
- **Measured (Chromium headless, M4 Pro under other load):** paced, the emulator reports 100% (58–79% for a few seconds of disk-bound boot); the CPU thread used ~59% of a core with Windows idle-looping. Unpaced (`?vm_args=--bench%2060`): **147% overall / 137% busy / 129% last10**; Node JIT in the same session 157% / 141% / 144%. JIT stats from that browser run: 42,741 blocks compiled, 0 interpreted, 100% of block runs compiled, 90% of exits linked, 14k table slots live.
- **Sound cushion (2026-11-16):** the startup sound was choppy because the machine falls behind real time just before and while it plays (disk chunk fetches of 20-45 ms each, and the drivers Windows loads at 19-22 s, which the JIT compiles: 53-90% for 2-3 s under load), and an 80 ms host queue cannot ride that out: each underrun inserted a 60 ms silence pad (gaps of 60-90 ms in the recorded output). `wasm_sound.c` now adapts its target: 240 ms at power-on, +80 ms per underrun or per half second in which the host played 8% more than was mixed (up to 320 ms), back to 80 ms at 4 ms/s after 20 s without one; silent chunks are padded or dropped to move the queue to the target inaudibly. The page's ring for 86Box is 1 s (`host.ts`). Under the same stress (two boots at once), 0 underruns and no gaps in the recorded output. `?vm_args=--audio-debug` prints, per second, the speed, host queue (min/avg/max), underruns/pads/drops/fade-outs, and every run-loop stall over 20 ms with its JIT-batch and disk-I/O time.
- **CD-ROM (custom PC, 2026-11-22):** the build's ATAPI drive (`cdrom_01_*`, secondary IDE master `1:0`, starts empty; `3d-web/src/pc-build/config.ts`) takes discs from the media library through slot `cd0`, hot. Same path as the floppies: `src/wasm/host_js.c` `host_poll_cdrom` reads the page's tray word first (`workerApi.consumeCdromTrayAction()`: the eject button / Eject key → open, close), then `workerApi.media.takeCdrom()` (`3d-web/src/vm/worker-media.ts`, slot logic in `3d-web/src/media/pc-cd-swap.ts`); `wasm_main.c frontend_cdrom` does it as Qt's `cdromMount`/`cdromEject` (insert into an empty drive calls `insert()` twice → UNIT ATTENTION 06/28) and answers `media.cdromDone()`; `host_cdrom_status` sends one byte per drive in the page's `MediaStatus` bits (present, tray open, locked) → `workerApi.cdromStatus()` → slot status + `cdrom_tray` (`host.ts onCdromTray`). Tray model: insert closes it on the disc, eject opens it (disc out), close closes it empty. 86Box core patches: `cdrom_t.prevent` set by PREVENT MEDIUM REMOVAL (it was a no-op), cleared on drive reset; START STOP UNIT eject while prevented fails 05/53/02 and the frontend refuses the page's eject/swap (`ok = -3`); `cdrom_t.tray_req` records the guest's LoEj eject/load; LoEj no longer needs a disc (was NOT READY). `prev_image_path` is cleared at every eject so a guest load never reopens a disc the page took away. Single-file images only (.iso, raw .bin, .chd): a .cue's tracks land in other `/disks` folders, so multi-file items are refused. Verified in the browser with a boot-floppy ATAPI probe (scratch, not in the repo): IDENTIFY PACKET model `86B_CD000`, NOT READY 02/3A empty, hot insert → 06/28 then READY with the ISO's PVD (`CD001`, volume id), lock refuses page eject and guest eject (05/53/02), guest eject/load move the page's tray, disc in at power on. Not checked in DOS MSCDEX or Windows 95.
- **Not done:** pause hook is the generic one (`acquireInputLock`); Firefox untested; Esc releasing the pointer lock is browser UI and was not checked in a headed browser.

### IBM PC 5150 (Cassette BASIC) in 3d-web

`?machine=ibm-pc-5150` runs 86Box machine `ibmpc` (8088 4.77 MHz, 64 KB, IBM MDA (`gfxcard = mda`; the planar's video switches follow the card via `video_is_mda()` in `kbc_xt.c`, so the BIOS picks 80x25 mono), `keyboard_pc_xt`, no mouse/sound/disks, BIOS 5700671 19OCT81, `enable_basic=1`): with nothing to boot the BIOS falls into ROM Cassette BASIC. Config `emulators/pc/vm/web/ibmpc5150/86box.cfg`, packaged by `package-5150.sh` into `3d-web/vms/pc-ibm5150-basic/files/` (BIOS, `ibm-basic-1.00.rom`, `mda.rom` as the MDA character set), `PC_IBM5150` in `vms.ts` (`disks: []`, no saved files). The 8088 interpreter runs in the wasm build unchanged (no rebuild). Verified in headless Chromium: the banner appears about 18 s after power-on (memory test and floppy timeout), `PRINT 2+2` prints 4; screenshot `emulators/pc/vm/web/ibmpc5150/basic-screenshot.png`. The screen mesh is `Display` with `screenNormal: [0, 1, 0]` (the node is rotated 90 degrees about X), the switch is `Power Switch`.

### Coordinator's check after speed round 2 (2026-11-16, evening)

Rebuilt `jit` and `node`, ran back to back, machine still under other load:

| Build (Node) | Overall | Busy (23–60 s) | Worst second |
|---|---|---|---|
| WASM interpreter | 92% | 75% | 66% |
| WASM JIT | 218% | 188–194% | 103–112% (at 20 s) |

Frames equal the interpreter's at every 5 s step except the known 15 s boot-logo frame. `jit-tests/fpu/compare.sh` and `jit-tests/mmx/run.sh` pass on this build (run after the REP MOVSD fast path went in). In the in-app browser (Chrome 156) the PC boots to the Windows 95 desktop at 100% paced.

## Target machine

| Part | 86Box name / source |
|---|---|
| Board: MSI MS-5119, Socket 7, i430FX | machine `ms5119`, `src/machine/m_at_socket7_3v.c:1085`. Pulls in `i430fx_device`, `piix_device` (IDE), the KBC, `w837x7_device` (W83787F Super I/O), `sst_flash_29ee010_device` |
| CPU: Pentium P54C 166 MHz | family `pentium_p54c`, speed `166666666` (66 MHz × 2.5), `src/cpu/cpu_table.c:4058` |
| RAM: 16 MB | `mem_size = 16384` |
| Disk: 2.1 GB IDE | PIIX primary master, raw image |
| Video: S3 Trio64V+ PCI | `src/video/vid_s3.c`, one of the Trio64V+ card ROMs (for example `roms/video/s3/Diamond Stealth64 Video 2001 (S3 Trio64V+ PCI).bin`) |
| Sound: Sound Blaster 16 | `sb_16_device` (`sb16`), `src/sound/snd_sb.c:9806`, with OPL3 from YMFM or Nuked |
| ROMs | `roms/machines/ms5119/A37EB.ROM` (AMI) or `MS-5120.BIN` (Award), plus the S3 card BIOS. **Neither is in the project yet.** They come from the 86Box ROM set. |

3D (Voodoo and similar) and networking are out of scope.

## What the source tells us

- **The CPU loop is a blocking loop on its own thread.** `runctl_run_loop()` (`src/runctl.c:420`) calls `pc_run()` once per 1 ms quantum (10 ms with `force_10ms`) and calls `plat_delay_ms(1)` when it's ahead. That fits a Web Worker that never yields. No Asyncify is needed, which matters: Asyncify was a major slowdown in the QEMU spike (`docs/archive/context-2026-11.md`).
- **Several threads are created, but this machine only needs two besides the CPU.** These are the per-monitor blit thread (`src/video/video.c:851`) and the S3 accelerator FIFO thread (`src/video/vid_s3.c:11620`). The rest (Voodoo, slirp, FluidSynth, gdbstub) are outside this config. The thread API is `unix_thread.c` (pthreads) or `thread.cpp` (C++11), and both build under Emscripten with `-pthread`.
- **The Pentium can run without the dynarec.** `CPU_REQUIRES_DYNAREC` is only enforced by the Qt settings dialog (`src/qt/qt_settingsmachine.cpp:486`). With `DYNAREC=OFF`, `cpu.c:2133` picks `exec386`, the fast interpreter. So an interpreter-only build is a valid first milestone.
- **The dynarec has a clean backend boundary.** The front end (`codegen_ops_*.c`, `codegen_ir.c`, `codegen_reg.c`) lowers x86 to about 194 IR micro-ops. Each backend (`codegen_backend_{x86-64,arm64,loongarch64}*.c`) only implements `uop_handlers[]`, the prologue and epilogue, and a host-register list (`codegen_backend.h`). Block linking, lazy writeback and cold regions are opt-in through `CODEGEN_BACKEND_HAS_*` defines, so a new backend can start without them. The x86-64 backend is about 9k lines. The dispatcher calls `&block->data[BLOCK_START]` as a function pointer (`src/cpu/386_dynarec.c:915`).
- **Platform pieces we replace:**
  - Frontend: Qt (`src/qt`) or SDL (`src/unix/sdl_*.c`, the closest model).
  - Sound backends: `snd_backend.c` with OpenAL, XAudio2, audio4 and sndio.
  - Disk I/O: `hdd_image.c` uses `plat_fopen`/`fseeko64`. 2.1 GB is past 2^31, so 64-bit offsets matter.
- **Hard CMake dependencies:**
  - Freetype and libpng are `REQUIRED` in `src/CMakeLists.txt`. Use the Emscripten ports or make them optional.
  - The Qt, OpenAL, RtMidi, FluidSynth, MUNT, CLAP, Discord, Zydis and librashader options all need to be off.
- **x86 SIMD intrinsics** appear in `cpu/x87_ops.h` and `video/vid_ati_rage128_2d.c`. Guard them, or map them through Emscripten's SSE→SIMD128 headers.
- **The host side already exists in `3d-web`.** DingusPPC runs through `3d-web/src/vm/worker.ts`, which provides:
  - shared-memory input, screen and audio buffers (`shared.ts`, `ring-buffer.ts`, `audio-worklet.ts`)
  - lazily fetched chunked disks with a browser-side write overlay (`disk.ts`, `disk-overlay.ts`, `emulators/mac/vm/rechunk.py`)
  - a `VmDefinition` table (`vms.ts`)

  86Box should plug into the same `workerApi` rather than invent a new one.

## Architecture

```
page (3d-web) ── SharedArrayBuffers: input / screen / audio ──┐
                                                             │
emulator Worker (worker.ts, holds workerApi)                 │
  └─ 86Box main thread = the Worker's own thread ─────────────┘
       runctl loop → pc_run() → CPU (interpreter, later wasm JIT)
       video blit, sound output, input polling, disk I/O all happen HERE
     pthread workers: S3 FIFO (optional, see Phase 3)
```

**Rule: every call into JS happens on the 86Box main thread.** Under Emscripten each pthread is a separate Worker with no `workerApi`, so a blit or disk read from a pthread can't reach it. The port therefore runs the blit synchronously on the CPU thread instead of the blit thread. It already blocks on that thread twice per frame, so nothing is lost. Sound output and disk reads already run on the CPU thread.

## Phases

### Phase 0: prerequisites and a native baseline (small)

1. Get the ROMs: `roms/machines/ms5119/` and one Trio64V+ card BIOS.
2. Build native 86Box on this Mac with the exact config. Install DOS 6.22 and Windows 95 onto a 2.1 GB raw image. That image becomes the test disk, and `rechunk.py` turns it into the chunked format.
3. **Measure the ceiling natively**, with dynarec on and with dynarec off (the interpreter):
   - the speed % (`runctl_speed_update`)
   - time from power-on to the DOS prompt
   - time from power-on to the Windows 95 desktop
   - app launch time

   WebAssembly typically runs an interpreter like this 1.5 to 2.5× slower than native. If the native interpreter is well over 200% at P166, the interpreter alone may be good enough. If not, Phase 4 is required. This number decides the shape of the project.
4. Write a headless boot-timing script (Node or CDP, like `tools/qemu-boot.mjs`). Every later phase is judged with it.

### Phase 1: interpreter-only WebAssembly build, headless (medium)

- Add an Emscripten build: `emcmake cmake` with these options:
  - `-DQT=OFF -DDYNAREC=OFF -DOPENAL=OFF -DRTMIDI=OFF -DFLUIDSYNTH=OFF -DMUNT=OFF -DSOUNDCANVAS=OFF -DDISCORD=OFF -DDISASM=OFF -DCPPTHREADS=ON`
  - a new `PLATFORM_WASM` frontend in `src/wasm/`, chosen instead of `src/qt` or `src/unix`.
- Compile flags: `-O3 -flto -pthread -msimd128`.
- Link flags:
  - `-sINITIAL_MEMORY=256MB` with **no** `ALLOW_MEMORY_GROWTH` (growth on shared memory slows every heap view)
  - `-sSTACK_SIZE=8MB -sDEFAULT_PTHREAD_STACK_SIZE=2MB` (the QEMU spike died from Emscripten's 64 KB default stacks)
  - `-sPTHREAD_POOL_SIZE=4`
  - `-sWASM_BIGINT`
  - `-sMODULARIZE -sEXPORT_ES6`
  - no Asyncify
- Fix wasm32 portability as it comes up:
  - pointer size, `long` being 32-bit
  - `fseeko64`/`off64_t`
  - x86 intrinsics
  - anything that assumes a 64-bit host
- The `src/wasm/` frontend implements `plat.h`, the `ui_*` stubs and the thread API (reuse `unix_thread.c`):
  - `plat_get_ns` → `emscripten_get_now`
  - `plat_delay_ms` → `Atomics.wait` on the input lock word, so input wakes it early, like `workerApi.sleep`
  - config comes from an `86box.cfg` written into MEMFS before start; ROMs go into MEMFS the same way `worker.ts` copies `files`
- **Done when** the BIOS POSTs and DOS boots from the disk in headless Chrome, with a screen dump and the speed % logged.

### Phase 2: wire it into `3d-web` (medium)

- **Video:** set `blit_func` to copy `monitors[0].target_buffer` (already 32-bit) into the shared screen buffer through `workerApi.blit`, and report mode changes through `didOpenVideo`. Copy only the rows that changed when the renderer can say which (`blit(ptr, size, rect, pitch)` already supports it).
- **Sound:** add a `sound_backend_wasm` in `snd_backend.c`. Its `give_buffer` converts to the worklet's format and calls `workerApi.enqueueAudio`. It runs from the CPU thread's sound timer.
- **Input:**
  - Poll the input lock once per `pc_run()` pass (every 1 ms, and cheap).
  - Map browser `KeyboardEvent.code` to 86Box scancodes for `keyboard_input()`. The SDL frontend has a table to start from.
  - The mouse uses pointer-lock deltas through `mouse_scale()` and `mouse_set_buttons()`.
  - The page-side key handling in `desk-keyboard.ts` stays. Only the code table is PC-specific; ADB uses `adb-keys.ts`.
- **Disk:** add a `js:` image type in `hdd_image.c`. It reads and writes synchronously through `workerApi.disks` (`ChunkedDisk` plus `DiskOverlay`, as for DingusPPC), with 64-bit offsets.
- **CMOS:** ship a pre-configured `.nvr` so the first boot doesn't stop in the BIOS setup.
- **Registration:**
  - `EMULATORS['86box']` in `worker.ts`
  - `emulator: '86box'` and a `PC_P166_WIN95` `VmDefinition` in `vms.ts`
  - a `emulators/pc/vm/` folder for config, the disk build and scripts (layout rules in `README.md`)
- **Done when** Windows 95 boots in the 3D scene, and keyboard, mouse and SB16 sound all work.

### Phase 3: profile and tune the interpreter (medium)

Profile first with a `--profiling-funcs` build in the Chrome profiler, and change one thing at a time against the Phase 0 timings. Likely candidates:

- **Opcode dispatch:** `x86_opcodes[]` function pointers become `call_indirect`. Check that the hot handlers get inlined under LTO.
- **Memory access:** the `readlookup2`/`writelookup2` fast paths. In wasm32 these are 32-bit offsets, which is good. Check that the slow path isn't taken for ordinary RAM.
- **Timers:** `timer_process` and the PIT. `pit_fast.c` is already in the tree.
- **Quantum overhead:** try `force_10ms` (one pass per 10 ms instead of per 1 ms).
- **SVGA:** per-scanline rendering. Render only frames the page will show.
- **OPL3:** compare YMFM against Nuked (`FM_DRV_YMFM` / `FM_DRV_NUKED`). Nuked is famously expensive.
- **S3 FIFO thread:** a cross-Worker wake costs tens of microseconds. If Windows 95 GUI drawing stalls on it, process the FIFO inline on the CPU thread.

### Phase 4: WebAssembly dynarec backend (large, the main performance lever)

Add a new backend, `src/codegen/codegen_backend_wasm*.c`, selected for `__wasm32__` in `codegen_backend.h`. Then build with `DYNAREC=ON`.

- **Code generation:** each IR uop handler emits wasm bytecode instead of machine code.
  - The "host registers" (`codegen_host_reg_list`) become wasm locals: i32 for integers, f64 for the FPU, i64 for MMX.
  - Guest state is read with `i32.load` and `store` at the constant address of `cpu_state`.
  - Calls to C helpers (memory access, complex ops) are `call_indirect` through Emscripten's exported `__indirect_function_table`, because a C function pointer *is* a table index there.
  - Page faults already work by checking `cpu_state.abrt` after helper calls, so no longjmp or exceptions are needed.
- **Compile and install:** the CPU thread compiles synchronously with `new WebAssembly.Module(bytes)`, which is allowed at any size in a Worker. It instantiates with the shared memory, table and helpers as imports, then puts the export into a free table slot. That slot index is what the dispatcher calls in place of `block->data`.
- **Compile cost:**
  - Compile only blocks that are already hot. 86Box already compiles on a second visit (`CODEBLOCK_WAS_RECOMPILED`); add a threshold on top.
  - Batch several pending blocks into one module to spread the per-module cost.
  - Recycle table slots when `codegen_delete_block` or a flush invalidates a block, so V8 can collect dead instances.
  - Cap live instances. The QEMU spike hit this exact wall (`inst` saturating at `MAX_INSTANCE_ALIVE`).
- **Linking:** start without block linking (every block returns to the dispatcher). Later, link blocks compiled into the same module internally with a `loop` plus `br_table`, which is how v86 gets most of the benefit.
- **Correctness:** self-modifying code and dirty-page tracking stay in C and need no changes. Add a debug mode that compares interpreter and JIT state after each block, and run it under the boot tests and the GTest suite (`tests/`, `BUILD_TESTING`).
- **Done when** Windows 95 holds ≥100% speed at P166 through boot and on the desktop, with no audio underruns, measured with the Phase 0 script.

### Phase 5: polish (small, as needed)

- Persist the NVR, and mount CD-ROM ISOs through the chunked-disk path. (Both done: NVR via `savedFiles`; CD-ROM on the custom PC through the media library, see "CD-ROM" above.)
- Pause and resume, using the existing `pausedAddr` handling.
- Build only the devices this machine uses, to cut wasm size and startup compile time.
- Add networking later through the existing `lan-proxy.mjs` relay.

## Risks and open questions

1. **Interpreter speed in wasm is unknown.** Phase 0 and Phase 1 measure it before any JIT work starts.
2. **The JIT's compile cost could eat its gains.** In particular, `WebAssembly.Module` creation and instantiation per batch, and V8's tier-up from Liftoff to TurboFan. The answer is batching and hotness thresholds, prototyped early in Phase 4 on a micro-benchmark.
3. **This fork is heavily modified compared with upstream 86Box** (`runctl.c`, `pit_fast.c`, `osd/`, automation). Patches should stay small and behind `#ifdef __EMSCRIPTEN__` so the tree can still be updated.
4. **ROM licensing:** ROMs are user-supplied and must not be committed or published.


The 5150 shows as an IBM 5151: 86Box's MDA output stays neutral grey (720x350) and the CRT shader (`IBM_5151_CRT` in `3d-web/src/crt.ts`: no mask, gentle scanlines, halation, vignette, tint `[0.27, 1.5, 0.45]`, faint tube-grey floor) makes it P39 green; `CRT Glass` becomes clear reflective glass (`glassParts` in `frost.ts`, `glass` option on `Machine`). Screenshots: `vm/web/ibmpc5150/mda-on.png`, `mda-off.png`.
