# Browser PowerPC / Mac OS X Boot Context

> **Folder layout changed 2026-11-16.** Paths below predate it. Mapping: `vm/` -> `mac-emulation/vm/`, `images/` -> `mac-emulation/images/`, `dingusppc/` -> `external-sources/dingusppc/`, `infinite-mac/` -> `external-sources/infinite-mac/`. `3d-web/` and `backups/` are unchanged. See `README.md`.

Last updated: 2026-11-13 (late, framebuffer + input)
Workspace: `/Volumes/Extreme Pro/Projects/Virtual iMac`

## START HERE: current status and next steps (2026-11-13, late)

### Where we are

- **Mac OS X boots all the way to the Finder desktop in the browser.** Verified 2026-11-13 20:39–20:47: kernel console (`BSD root: disk0s9`), SystemStarter, then a 1024×768 Aqua desktop with menu bar, Dock and an open Macintosh HD window. Screenshots and raw data are in section 17.
- **The enabling change was `-M mac99,via=cuda`** (previously `mac99,via=pmu-adb`). With `via=pmu-adb` the kernel never attaches `KeyLargoATA` and loops on `Still waiting for root device`; with `via=cuda` the ATA chain appears and root mounts. `has_adb` is true for both `cuda` and `pmu-adb`, so CUDA still creates the ADB keyboard and mouse.
- **The guest framebuffer now renders in the page.** A `DisplayChangeListener` in `hw/ppc/mac_newworld.c` converts the VGA graphic console to RGBA8888 and publishes it; `htdocs/index.html` draws it on a `<canvas>` from a `requestAnimationFrame` loop. Verified end to end: 640×480 (OpenBIOS), 800×600 BootX Happy Mac, and the 1024×768 desktop. Details in section 18.
- **Keyboard/mouse injection is implemented but not yet verified.** The page pushes events into a lock-free ring; the display refresh callback drains it on the main-loop thread into `qemu_input_event_send_key_number()` / `qemu_input_queue_rel()` / `qemu_input_queue_btn()`. The first end-to-end test started before the Finder finished drawing, so it is inconclusive (section 18).
- Known-good artifacts: `qemu-ppc-spike/backup-desktop-20261113/` (`out.js`, `.wasm`, `.worker.js`, `module.js`, `index.html`, plus the old `module.js.pmu-adb`). That is the **pre-framebuffer** build. The live `htdocs/` is now the framebuffer+input build, also copied to `qemu-ppc-spike/backup-fbinput-20261113/`.
- Diagnostic build in use: `-sSTACK_SIZE=8MB`, TB-buffer bounds checks, section 5 diagnostics, the ATA command counter (`cmds`/`ata` on `EXECDBG`), screendumps at ticks 12/24/40/60/80/100/120 (≈60/120/200/300/400/500/600 s), and a 50,000-line xterm scrollback in `index.html`.
- Closed, do not reopen without new evidence: slow IDE (section 4), the AppleADBKeyboard "freeze" (vCPU stack overflow, section 0), and the post-handoff investigation (sections 16/17).

### What is NOT known yet

1. **Whether injected input reaches the guest.** The delivery path is built (section 18), but the only end-to-end attempt ran during desktop startup and is inconclusive. `-nographic` still makes the xterm a serial terminal, so the canvas is the only place to see the guest react.
2. **Why `via=pmu`/`via=pmu-adb` breaks the ATA driver.** Reproducible (`cmds` frozen at 604, `blk` at 601) but the mechanism is unexplained. It matches an upstream QEMU mac99/OS X report. Only matters if PMU is needed later.
3. **Boot time and stability margin.** ~300–400 s to the desktop in headless Chrome on this machine, with the Wasm instance table saturating (`inst` 15k → 30k) and asyncify sleeps (`slp`) rising. Not measured across repeated runs beyond the confirmation run.
4. **Display/ndrv details.** OS X switches to 1024×768; the desktop is rendered through the BootX-negotiated `qemu_vga.ndrv` path.

### Next steps, in order

1. **Verify input on a settled desktop (highest value).** Run `tools/qemu-desktop-test.mjs`, but wait until the menu bar and Dock are drawn (≈420 s, not just the 1024×768 mode switch). Expected proof in order: pointer move changes pixels, clicking the Apple menu opens it, `Esc` closes it, `Cmd+Shift+3` writes a screenshot file to the desktop. If the pointer still does not move, add C-side counters for drained events and for `qemu_input_event_send_*`, to separate "ring not drained" from "delivered but ignored".
2. **Reproducibility.** Already observed twice (the second run is `boot-confirm.json`); re-confirm once after input lands, since the page now renders frames during the whole boot.
3. **Performance, now unblocked.** `PHASEDBG` shows `inst` saturating (`MAX_INSTANCE_ALIVE`), `slp` climbing, and TCI churn (`ph=4`). This is the slow path: every 50k dispatches yields via `emscripten_sleep(0)`. Profile before changing anything; the boot now completes, so measure the desktop-idle path too.
4. **Cleanup** (section 15) only after input and a second stable boot: remove `BOOTDBG`/`EXECDBG`/`PHASEDBG`/`IDEDBG`, the ATA counters, the `qemu_dbg_*` hooks, `output-device=scca`, and the patched BootX strings.
5. **Then** re-test the original OpenBIOS `_wait_ticks`, the IDE prefetch error paths, and decide whether to keep `via=cuda` permanently (documented, not a hack).

### Rules that still apply

- One hypothesis per run. Report verified results separately from hypotheses.
- Never judge a stall by xterm silence alone. Check worker exceptions, `disp` and the screendump.
- Preserve the current `htdocs/` build before replacing it; previous builds live in `qemu-ppc-spike/backup-*`.
- Don't run `qemu-ppc-spike/build.sh` against the live container (it wipes the build dir). Rebuild with the commands in section 13.6.
- Screendumps are written to `/pack/boot.ppm` inside the Emscripten FS; `tools/qemu-boot.mjs` saves every distinct frame as `<OUT>.fN.ppm`. Convert with `ffmpeg -i file.ppm file.png`. The page canvas is the live view; `canvas.toDataURL()` is how `tools/qemu-desktop-test.mjs` captures it.
- Do not restore `backup-pre-selftb-20261113/` over `htdocs/`. The restore targets are `backup-fbinput-20261113/` (current) and `backup-desktop-20261113/` (desktop, no canvas).


## 0. 2026-11-13 (late): AppleADBKeyboard "freeze" RESOLVED — vCPU thread stack overflow

The "freeze" in sections 3/12/13 was not a deadlock and not generated code. **The vCPU worker thread was crashing** with `RuntimeError: memory access out of bounds`. That only shows in the *worker's* console, which the old harness never captured (all counters froze and CPU went to 0 because the thread was dead).

Verified chain:

1. Worker exception, symbolized with a `--profiling-funcs` relink:
   `helper_rfi → do_rfi → check_tlb_flush → tlb_flush → tlb_flush_one_mmuidx_locked → g_try_malloc_n → mi_malloc → _mi_malloc_generic → mi_find_page`. The trap is an `i32.atomic.load` on a garbage `pq->first` in the thread's `mi_heap_t`. So mimalloc state was already corrupted, and the rfi/TLB-resize was only the next allocation.
2. Relink with `-sSTACK_OVERFLOW_CHECK=2` → `Aborted(stack overflow (Attempt to set SP to 0x01c77cc0, with stack limits [0x01c77d80 - 0x01c87d80]))` in `tcg_gen_code → snprintf`. The vCPU thread had Emscripten's default **64 KiB** stack (`STACK_SIZE=64KB`, `DEFAULT_PTHREAD_STACK_SIZE=0`, and QEMU sets none). An unchecked overflow writes into that thread's TLS/heap neighbours. That's why the stall point moved with instrumentation.
3. Fix: `-sSTACK_SIZE=8MB` at link time. Added to `qemu-ppc-spike/build.sh` `--extra-ldflags` and to the live build dir via `meson configure -Dc_link_args=[...]` (array syntax; a plain comma list collapses into one arg because `EXPORTED_RUNTIME_METHODS` contains commas).
4. Result, 120 s boot: no worker exception, dispatcher still advancing at t=110 s, IDE total **21286** (was 6505), BootX loading IOSCSIParallel*/IOStorageFamily kexts. In that 120 s agent run `Call Kernel!` had not appeared yet. The user later saw BootX reach `Call Kernel!` on this build (see START HERE).

Also landed (hardening, not the cause; counters stayed 0): the per-TB Wasm-module buffers in `tcg/tcg.c` (`sub_buf`, `target_helper_types[200]`, `target_helper_funcs`, `label_to_block`/`block_ptr_placeholder`) and `current_label[100]` in `tcg/wasm32/tcg-target.c.inc` were bounded only by `tcg_debug_assert`. That compiles to `__builtin_unreachable()` in release. They now call `tcg_raise_tb_overflow()` (retry with half the insns). `wasm_dbg_tbovf[6]` counts hits and is printed as `tbovf=` on `PHASEDBG`. Also fixed `memset(label_to_block/target_helper_funcs)` using an element count where a byte size was needed.

Tooling: always capture worker exceptions (CDP `Target.setAutoAttach` with `flatten:true`, then `Runtime.enable` per session). Script: `qemu-ppc-spike/tools/qemu-console.mjs` (env vars `CDP_PORT`, default 9225; `SITE_PORT`; `DUR`; `OUT`). Diagnostic builds: `qemu-ppc-spike/symbuild/` (named functions) and `qemu-ppc-spike/soc/` (stack-overflow-checked), each with a `site/serve.py` on 8089/8090. The previous phase-instrumented htdocs build is in `qemu-ppc-spike/backup-phase-20261113/`.

Sections 3, 12, 13 and the "host deadlock after rfi" theory below are superseded by this.

## 1. Goal and constraints

Goal: get Mac OS X 10.1/10.3 booting in a browser with QEMU `mac99`, G4/7450 identity, and the existing Wasm TCG backend, then make it as fast as practical.

Current priority: **correctness/boot progress first, performance second**. Do not build benchmark suites or broad profiling infrastructure. Use smoke boots and narrow diagnostics only.

User preferences:

- Preserve the last working configuration while changing generated code.
- Report verified results separately from hypotheses.
- Avoid unsupported G4-parity claims.
- Do not spend time on direct Mach-kernel boot, OpenBIOS `%BOOT`, MTTCG, CUDA power-message work, or native nested-QEMU baselines unless new evidence changes the picture.

## 2. Architecture that is intentionally retained

- QEMU machine: `mac99,via=cuda` (was `mac99,via=pmu-adb`; see section 17 — CUDA is required for the kernel ATA driver to attach, and it still provides ADB keyboard/mouse)
- CPU: `7450_v2.1`
- Firmware: custom OpenBIOS `openbios-latest`
- Accelerator: existing Wasm TCG backend, `-accel tcg,tb-size=256`
- Boot handoff: `-kernel BootX.elf -initrd mach_kernel`
- Disk: 4 GB raw image `wasm://./macosx.dsk`, served over HTTP ranges and cached in JS
- Display: `-vga std` plus `-nographic`. The page does not use a QEMU display backend. It registers its own `DisplayChangeListener` and draws the graphic console on a canvas (section 18). The xterm remains the serial console.
- Direct BootX ELF handoff is used because OpenBIOS cannot load this disk's HFS BootX/XCOFF through `load`, and `%BOOT` is rejected as non-ELF.

Important BootX behavior:

- BootX reads `/chosen/bootpath` first, then the `boot-device` option.
- Do **not** pass a non-empty `/chosen/bootargs`; BootX treats it as the kernel file spec and boot fails.
- Verbose kernel args belong in NVRAM/`-prom-env boot-args`, not `-append`.
- Current config uses `-prom-env boot-args=-v`.

## 3. Verified boot state at time of handoff

**Historical.** This section describes the pre-stack-fix binary. The "freeze" was a vCPU stack overflow (section 0). The kernel now starts and the Finder desktop is reached (sections 16/17). Do not treat `backup-pre-selftb-20261113/` as the ground-truth binary.

The guest reaches OpenBIOS, identifies `PowerPC,G4`, runs BootX, reads and decodes `mach_kernel`, and enters BootX driver loading. On that old binary it did not reach `Call Kernel!`.

What is already established, and should not be re-litigated:

- OpenBIOS banner and G4 identification work.
- BootX HFS reads work. IDE prefetch (section 4) makes the kernel read complete quickly.
- Before the diagnostics in section 12, a 25-second boot reached AppleADBKeyboard `Info.plist` at IDE total `6505`, with one timer sample:
  - `BOOTDBG t=15 pc=01c10ee4 lr=01c11078 r1=01cb2f84 r3=01c3f354 r4=01d1e950 r7=00002000 r9=01c40000 r10=00000cac`
- 70-second and 180-second runs of that same binary stayed there. No later `BOOTDBG`, no later IDE command, no `Call Kernel!`. Waiting longer is not progress.
- `0x01c10ee4` is the `stb` in BootX's memcpy/memmove, not a self-TB. See section 12.
- Disabling the Wasm self-TB fast path does not move this stall. A 40-second boot still ended at AppleADBKeyboard / IDE total `6505`, with no `BOOTDBG` after the stall.
- Forcing that memcpy onto the TCI interpreter does not reach `Call Kernel!` either. It stops earlier: AppleADBDisplay `Info.plist`, IDE total `6489`. A 120-second run produced the same visible tail as the 40-second run.
- On 2026-11-13 the pre-diagnostic backup was copied back over `htdocs/` and a fresh 50-second boot confirmed the same stall: AppleADBKeyboard `Info.plist`, `IDEDBG ... total=6505`, no `Call Kernel!`, no screendump. That backup was the ground truth *for the stall*. It is not the binary to restore now. The TCI-fenced binary is a regression and is not a baseline.
- A diagnostic rebuild with dispatcher counters also reaches AppleADBKeyboard `Info.plist` / IDE total `6505`, so the counters themselves do not move the stall. At that point the dispatcher freezes permanently and guest RAM stops changing mid-copy: 3244 of 8192 bytes copied. See section 12.
- The phase-counter build rules out the generated-code suspects: `self`, `inst`, `slp`, `blk`, `tci`, `chain` and `phase` are all frozen after the stall. The guest took an exception mid-copy (`SRR0 = 0x01c10ee4`), ran the low-memory trampoline into OpenBIOS `0xfff08a08`, and the last dispatched TB is the handler-return epilogue at `0x24c4`, which ends in `rfi`.
- `gen_rfi()` is `helper_rfi` plus `DISAS_EXIT`, so that TB must return to `cpu_exec_loop()`. It does not. The vCPU is therefore stuck in host code after the dispatcher exit, not in generated guest code.

Not yet verified (historical list; BootX reaching `Call Kernel!` has since been seen by the user, see START HERE):

- The Mac OS X kernel starting
- Any desktop / verbose kernel boot output
- Which host path blocks after the `rfi` exit: TB translation, `ppc_store_msr`/TLB flush, or a lock/pty deadlock (section 13)

The xterm in `htdocs/index.html` is 100×28 with 50,000 lines of scrollback, under the canvas. A stall is "counters and the canvas stopped", not "the visible tail did not change." `FS error` on `/pack/boot.ppm` still means no screendump was produced.

## 4. Critical recent breakthrough: synchronous IDE prefetch

### Problem

The IDE path was doing one synchronous browser block read per 512-byte PIO DRQ. QEMU correctly caps ordinary `WIN_READ` PIO to `req_nb_sectors = 1`, so a 255-sector OpenBIOS request caused 255 separate `blk_pread` calls. In the browser this was extremely slow: roughly 118 sectors per minute during the kernel read.

### Change

Files modified:

- `qemu-wasm/include/hw/ide/internal.h`
- `qemu-wasm/hw/ide/core.c`

Under `#ifdef EMSCRIPTEN`:

- Added `IDEState` fields:
  - `int pio_prefetch_sectors;`
  - `int pio_prefetch_offset;`
- `ide_sector_read()` now synchronously reads up to `IDE_DMA_BUF_SECTORS` (256) sectors in one `blk_pread` into `s->io_buffer`.
- It records the prefetched sector count/offset, then serves each normal 512-byte DRQ from that buffer through `ide_sector_read_cb()`.
- When the prefetched batch is exhausted, the next `ide_sector_read()` fetches another batch.
- `ide_sector_read_cb()` uses the prefetch offset for `ide_transfer_start()`.
- Block accounting is done once per prefetch batch under EMSCRIPTEN, not once per DRQ.
- Prefetch counters are reset in `cmd_read_pio()` and `cmd_read_multiple()`.

This is browser-specific and intentional. It preserves the ATA/IDE protocol: the guest still sees one DRQ block at a time.

### Verified effect

Before the change: kernel read was still around sector 2475539 after ~60 seconds.  
After the change: the same read completed, BootX loaded the kernel, and driver loading began within the first 25-second smoke test.

## 5. Current active diagnostics

These are temporary and should be removed once the boot path is stable.

### QEMU periodic boot debug timer

File: `qemu-wasm/hw/ppc/mac_newworld.c`

Under `#ifdef EMSCRIPTEN`:

- A periodic `QEMUTimer` fires every 5 seconds.
- Prints `BOOTDBG` with PC, LR, stack and selected GPRs.
- Prints `EXECDBG` with the dispatcher iteration count and delta, TCI calls, TCI chain links, the last TB pointer and its guest PC, the IDE sector total, the ATA command counter (`cmds=` / `ata=`), and a consecutive-empty-tick counter.
- Prints `PHASEDBG` with the active phase marker and the `self`/`inst`/`slp`/`blk` counters.
- Requests a QEMU screendump at ticks 12/24/40/60/80/100/120 (≈60/120/200/300/400/500/600 s) to `/pack/boot.ppm`. The page canvas (section 18) is the faster way to see the guest display; the PPM path is the kernel-console channel when the canvas is not being watched.

Caveat: the main loop only runs when `trysleep()` calls `emscripten_sleep(0)` (every 50,000 dispatches, and only while `can_add_instance()` is false). A `disp` delta of 0 across ticks means the vCPU never returned to the dispatcher. `FS error` from the test script when reading `/pack/boot.ppm` usually means no screendump was produced yet.

### Live guest inspection hooks

File: `qemu-wasm/hw/ppc/mac_newworld.c`, exported with `EMSCRIPTEN_KEEPALIVE`

- Diagnostics: `Module._qemu_dbg_gpr(n)`, `_qemu_dbg_nip()`, `_qemu_dbg_lr()`, `_qemu_dbg_disp()`, `_qemu_dbg_mem(addr)` (RAM below `0x10000000`, returns `0xdeadbeef` on failure), `_qemu_dbg_phase()`, `_qemu_dbg_self()`, `_qemu_dbg_inst()`, `_qemu_dbg_sleep()`, `_qemu_dbg_block()`.
- Page feature, not diagnostics (section 18): `_qemu_fb_seq()`, `_qemu_fb_ptr()`, `_qemu_fb_width()`, `_qemu_fb_height()`, `_qemu_input_key(qnum, down)`, `_qemu_input_mouse(dx, dy, buttons)`, `_qemu_input_wheel(dir)`.
- `htdocs/index.html` exposes the Emscripten instance as `window.__qemu` and the terminal as `window.xterm`, so a test script can read full scrollback, live guest state, and the canvas without the vCPU thread printing anything.
- The `qemu_dbg_*` reads race the vCPU thread. They are diagnostics only. The framebuffer publish and the input ring are the exception: those are the page feature.

### IDE progress logging

File: `qemu-wasm/hw/ide/core.c`

`IDEDBG` prints every 64 completed sectors or at command completion:

```text
IDEDBG sec=... remain=... status=... total=...
```

`ide_dbg_sectors` is also read by `EXECDBG`. Remove once the IDE path is trusted.

### Other diagnostic changes

- `INSTANTIATE_NUM` is `64` in `qemu-wasm/tcg/wasm32.h`; `MAX_INSTANCE_ALIVE` is `15000` in `tcg/wasm32.c`.
- The self-TB fast path in `tcg_wasm_out_goto_tb()` is enabled.
- The TCI fence, `FORCE_TCI_COUNTER`, `TBPC`, `TCILOOP`, and the earlier `COPYLOOP` probe are removed. Do not put the fence back; it stalled earlier than the baseline.
- `wasm_dbg_disp`, `wasm_dbg_tb`, `wasm_dbg_tci`, and `wasm_dbg_chain` are written by the vCPU thread in `tcg_qemu_tb_exec()` and TCI. `wasm_note_tb()` records TB pointer to guest PC at code generation; it is a ring buffer over `TB_MAP_SLOTS` (16,384) entries, so recent blocks always resolve.
- `wasm_dbg_phase` marks: 1 = `instantiate_wasm()`, 2 = `emscripten_sleep(0)`, 3 = synchronous block read, 4 = TCI invocation. 6/7/8 are reserved for the translation / `tb_gen_code` / MSR-TLB probes in section 13.
- `wasm_dbg_self` is incremented from generated Wasm in both self-TB fast paths (`tcg_wasm_out_goto_tb()` and `tcg_wasm_out_goto_ptr()`), so it is visible to `PHASEDBG` even when the dispatcher never regains control.
- The temporary `TBLDBG` print in `qemu-wasm/hw/ppc/ppc.c` was removed.
- `-d guest_errors` was removed from the runtime config.

`env->nip` is stale across a chained `goto_tb`. Both the Wasm backend and TCI return at `goto_tb` and skip the `movi nip` that follows it in the IR. Use `TranslationBlock.pc` when a sample is needed. `BOOTDBG` reads `env->nip`, so a single `BOOTDBG` line can point at the current instruction only when the main loop actually gets to run.

## 6. BootX diagnostic patching

BootX suppresses its own `printf` output unless Command-V is held during startup. The current diagnostic workaround patches the embedded Forth strings in:

- `qemu-ppc-spike/htdocs/BootX.raw`
- `qemu-ppc-spike/htdocs/BootX.elf`

Patches applied in place:

- `2 outputLevel <=` → `2 2           <=` so output is always emitted.
- `0 stdout !` → spaces so stdout is not set to the null device.

Backups:

- `qemu-ppc-spike/htdocs/BootX.raw.orig`
- `qemu-ppc-spike/htdocs/BootX.elf.orig`

This is diagnostic only. Restore the originals before treating the setup as a clean baseline.

`module.js` currently also has:

```text
-prom-env output-device=scca
```

so BootX output goes to serial. This may affect display-related behavior and should be removed once serial boot diagnostics are no longer needed.

## 7. OpenBIOS timing workaround

Current `htdocs/openbios-latest` was built from `qemu-wasm/roms/openbios-latest` with `arch/ppc/timebase.S` modified.

Original `_wait_ticks` used a `bl _get_ticks` call inside the delay loop with `addc`/`addze`/`subfc`/`subfe` carry arithmetic. It appeared to hang while PC sampling stayed in OpenBIOS.

Current workaround:

- Inlines the `mftbu`/`mftb`/`mftbu` read.
- Uses only a 32-bit lower-word elapsed comparison:
  - `subf`
  - `cmplw`
  - `blt`
- Avoids carry-chain arithmetic and the `bl` call inside the loop.

This was a targeted workaround, not a proven fix for the underlying JIT behavior. Re-test the original implementation after the boot path is stable. If the original still hangs, investigate the JIT/branch behavior properly rather than permanently shipping firmware workarounds.

## 8. Important source/build locations

- QEMU source: `qemu-wasm/`
- Browser spike/build wrapper: `qemu-ppc-spike/`
- Web assets: `qemu-ppc-spike/htdocs/`
- OpenBIOS source used for the custom binary: `qemu-wasm/roms/openbios-latest/`
- OpenBIOS object/build dir: `qemu-wasm/roms/openbios-latest/obj-ppc/`
- Built OpenBIOS ELF copied to: `qemu-ppc-spike/htdocs/openbios-latest`
- Boot assets: `qemu-ppc-spike/htdocs/BootX.elf`, `BootX.raw`, `mach_kernel`, `openbios-latest`
- Browser server: `qemu-ppc-spike/serve.py` (port 8088, COOP/COEP + byte ranges)
- Runtime args: `qemu-ppc-spike/htdocs/module.js`

The `qemu-ppc-spike` directory is not a Git repository. Changes in `qemu-wasm` may be uncommitted.

Addressing:

- BootX ELF `htdocs/BootX.elf` has no section headers. PH1 is file offset `0x2000`, vaddr `0xc00000`. Guest PC = ELF vaddr + `0x01000000`. Example: ELF `0xc10ee4` is guest `0x01c10ee4`. `powerpc-linux-gnu-objdump` is inside the `build-qemu-wasm` container; `-d` prints nothing, so extract bytes and use `-D -b binary -m powerpc -EB`.
- OpenBIOS `htdocs/openbios-latest` PH0 is file offset `0x98`, vaddr `0xfff00000`.

Saved builds, oldest first. Do **not** copy an older backup over `htdocs/` unless the goal is to reproduce that older stall.

- `qemu-ppc-spike/backup-pre-selftb-20261113/` — pre-diagnostic binary. Reaches AppleADBKeyboard / IDE total `6505` and then the stack-overflow stall (section 0). Not a restore target.
- `qemu-ppc-spike/backup-desktop-20261113/` — first desktop milestone. Serial-only page, `via=cuda`. Restore this to drop the canvas and keep a known-good boot.
- `qemu-ppc-spike/backup-fbinput-20261113/` — current live build: desktop plus the page framebuffer and input exports (`out.js`, `.wasm`, `.worker.js`, `module.js`, `index.html`). This is what `htdocs/` holds.

`qemu-ppc-spike/build-probe-20261113/` holds the first probe build, which still prints `COPYLOOP` from the vCPU thread; keep it only as an artifact. Use a fresh Chrome user-data-dir; otherwise Chrome can keep the previous wasm.

Current test tooling in `qemu-ppc-spike/tools/`:

- `qemu-boot.mjs` — boot harness: worker exceptions, counters, IDE total, markers, distinct screendumps as `<OUT>.fN.ppm`. Start here for a boot.
- `qemu-desktop-test.mjs` — boots, waits for 1024×768, then injects mouse/keys through `_qemu_input_*` and saves canvas PNGs. Env: `CDP_PORT`, `SITE_PORT`, `OUT`, `TIMEOUT`. This is the input test (section 18).
- `qemu-console.mjs` — worker-exception capture.
- `knl_sym.py` — guest PC → `mach_kernel` symbol.
- Older, for the stall investigation only: `qemu-phase.mjs`, `qemu-memdump.mjs`, `qemu-live.mjs`, `qemu-dump.mjs`, `qemu-sample3.mjs`, `ppc_disasm.py`.

## 9. Build commands

### Build QEMU Wasm and copy assets

From `/Volumes/Extreme Pro/Projects/Virtual iMac/qemu-ppc-spike`:

```sh
jobs="$(docker exec build-qemu-wasm nproc)" && \
docker exec -w /spike/build build-qemu-wasm emmake make -j"$jobs" qemu-system-ppc && \
cp build/qemu-system-ppc htdocs/out.js && \
cp build/qemu-system-ppc.wasm htdocs/qemu-system-ppc.wasm && \
cp build/qemu-system-ppc.worker.js htdocs/qemu-system-ppc.worker.js
```

### Build OpenBIOS

From `/Volumes/Extreme Pro/Projects/Virtual iMac`:

```sh
docker exec -w /qemu/roms/openbios-latest/obj-ppc build-qemu-wasm \
  sh -lc 'make -j12'

cp qemu-wasm/roms/openbios-latest/obj-ppc/openbios-qemu.elf \
   qemu-ppc-spike/htdocs/openbios-latest
```

### Start server

From `/Volumes/Extreme Pro/Projects/Virtual iMac/qemu-ppc-spike`:

```sh
python3 serve.py
```

Check first:

```sh
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8088/
```

During the last session the Docker container `build-qemu-wasm` (image `buildqemu-ppc`) was up, with `/qemu` and `/spike` mounted, and `serve.py` was listening on `127.0.0.1:8088`. Do not assume either survived. The xterm viewport is only 28 rows (scrollback is 50,000); judge a stall by counters and the canvas, not by the visible tail.

## 10. Smoke-test workflow

Current harnesses live in `qemu-ppc-spike/tools/` (section 8). The `/tmp` `qemu-screendump*.mjs` copies are gone; do not look for them.

A boot check is `tools/qemu-boot.mjs`. A framebuffer/input check is `tools/qemu-desktop-test.mjs`. Both attach to Chrome over CDP and need `serve.py` already listening on 8088.

Typical run:

```sh
set -eu
PROF=/private/var/folders/kw/ftd0lf8n78l777ln14blfbpr0000gn/T/opencode/qemu-chrome-run
rm -rf "$PROF"
'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' \
  --headless=new --no-sandbox --disable-gpu \
  --disable-background-timer-throttling --disable-renderer-backgrounding \
  --disable-backgrounding-occluded-windows \
  --remote-debugging-port=9223 \
  --user-data-dir="$PROF" about:blank >/tmp/qemu-chrome.log 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
# boot only:
CDP_PORT=9223 DUR=200000 node qemu-ppc-spike/tools/qemu-boot.mjs
# framebuffer + scripted input (needs the section 18 build):
# CDP_PORT=9223 TIMEOUT=620000 OUT=/tmp/desktop-test.json \
#   node qemu-ppc-spike/tools/qemu-desktop-test.mjs
```

`qemu-boot.mjs` prints counters and saves distinct `/pack/boot.ppm` frames. `qemu-desktop-test.mjs` saves canvas PNGs. Always use a fresh `--user-data-dir`; Chrome caches the wasm.

## 11. Current exact runtime configuration

`qemu-ppc-spike/htdocs/module.js` currently includes:

```text
-M mac99,via=cuda
-cpu 7450_v2.1
-m 256
-nographic
-vga std
-accel tcg,tb-size=256
-L /pack/
-bios /pack/openbios-latest
-kernel /pack/BootX.elf
-initrd /pack/mach_kernel
-boot c
-prom-env boot-device=hd:9,\System\Library\CoreServices\BootX
-prom-env boot-args=-v
-prom-env output-device=scca
-prom-env vga-ndrv?=true
-drive file=wasm://./macosx.dsk,format=raw
-nic none
```

Unchanged by the framebuffer/input work (section 18): still `-vga std` + `-nographic`, no new QEMU arguments. The page attaches a `DisplayChangeListener` to the existing VGA graphic console and injects input through QEMU's input core.

## 12. Current blocker (historical — superseded by sections 16/17)

BootX still dies during kext plist loading, before `Call Kernel!`. The restored baseline stops at IDE total `6505`. The removed TCI fence stopped earlier, at `6489`, and is not the binary under test.

### The copy that was suspected

Guest `0x01c10ee4` is the `stb` of a memcpy/memmove. ELF entry is `0xc10e4c` (`stmw`), prologue `0xc10e50`. The caller is the wrapper at ELF `0xc11048`, which swaps the first two arguments and branches at `0xc11074`. Its return address `0xc11078` matches the old `BOOTDBG` LR.

The loop is two translation blocks, not one self-TB:

- `0x01c10ea8`: decrement the length word at `96(r30)`. If the old length was 0, leave. Otherwise fall into the body.
- `0x01c10ec8`: `lbz`/`stb` at the current index, add the step, branch back to `0x01c10ea8`.

If dest > src, step is `-1` and the index starts at `len-1`. Otherwise step is `+1` and the index starts at 0. The old register sample (`r3 + r10 == r9`, index `0xcac`) was a forward copy caught mid-body. That does not mean the block jumps to itself.

The next function, ELF `0xc10f14` / guest `0x01c10f14`, is a memset-style fill. It was not included in the TCI fence. A wrapper at `0xc11098` calls it.

### What was tested

1. Self-TB fast path disabled in `tcg_wasm_out_goto_tb()` (`qemu-wasm/tcg/wasm32/tcg-target.c.inc`). A linked goto whose target equals the current TB used to set `BLOCK_PTR_IDX` to 0 and branch to the top of the Wasm function. It now stores the target and returns, like any other linked goto. Result: 40-second boot still ends at AppleADBKeyboard / IDE total `6505`. No `BOOTDBG` after the stall. This path is not the memcpy. Returning from the Wasm function only reaches `tcg_qemu_tb_exec()`'s `while (true)`. It does not reach `cpu_exec_loop()`, and `trysleep()` still sleeps only when the Wasm instance table is full, so `BOOTDBG` stays blind during a hot chain. Do not expect a timer sample to reveal the next stall.

2. That memcpy's PC range is forced onto TCI. In `tcg_gen_code()` (`qemu-wasm/tcg/tcg.c`), a `pc_start` in `[0x01c10e50, 0x01c10f10)` writes `FORCE_TCI_COUNTER` into every per-core counter. `tcg_qemu_tb_exec()` interprets those blocks and never instantiates them. Because `0x7fffffff` is not `< INSTANTIATE_NUM`, TCI's own `goto_tb` also returns to the dispatcher on every linked branch instead of chaining inside the interpreter. That is why `TCILOOP` can see registers, and why the fenced function is slow.

   Verified `TCILOOP` samples from one boot, taken at the start of `0x01c10ec8` so the registers are whatever the length-check block left:

   - `n=14680064 pc=01c10ec8 r0=00000e01 r11=00000e00 r9=01cb30d4 r30=01cb3074`
   - `n=15728640 pc=01c10ec8 r0=00001575 r11=00001574 r9=01cb2fe4 r30=01cb2f84`

   `r9 == r30 + 96`, which is the length slot. `r0` is the length before the decrement and `r11` is that length minus one. The frame pointer changed, and BootX printed further plist loads between the two lines, so those are two calls that returned. `r0 == r10` on both lines matches a backward copy (the index left in `r10` equals the length the next check loads). It is not evidence of a stuck counter.

   The 40-second and 120-second tails were identical and ended at IDE total `6489`, during the AppleADBDisplay plist read, after the second sample. No later `TCILOOP`. The guest left the fenced range and did not come back. This is earlier than the pre-diagnostic stall at total `6505`.

3. A `TBPC` sample every 1,048,576 dispatches, on a 40-second boot of this same binary, reached about 459 million dispatches and IDE total `6480` while loading `Apple_DEC21x4Ethernet.kext`. The sampled PCs were the OpenBIOS Forth inner interpreter around `0xfff0cb3c`–`0xfff0cb4c` (`bl` to the `bctr` dispatcher at `0xfff0c77c`). That is the normal client-call path during disk IO. It was not the stall, and the run had not reached total `6489`. Do not chase `0xfff0cb3c` on this evidence.

### 2026-11-13 measurements: the guest stops mid-copy

Verified on the rebuilt diagnostic binary (source is in tree and `htdocs/` holds that build):

- `EXECDBG`, printed by the `BOOTDBG` timer, now reports `disp` (dispatcher iterations), `tci`, `chain`, and the last TB pointer.
- t=15 s: `disp=491303842`, `tci=36421`, `chain=105185`, `env->nip=01c10ee4`, `r1=01cb2f84`, IDE total `6505`, `vm` clock ~20 s.
- t=20/25/30 s: `disp=491304302 (+0)`. The dispatcher is frozen; `tci` and `chain` are frozen too.
- Live reads through the new exported hooks at t=90–99 s were identical in all four snapshots: `nip=01c10ee4`, `lr=01c11078`, `r30=r1=01cb2f84`, `[r30+96]=0x00001353` (remaining), `[r30+32]=0x00000cac` (index), `[r30+24]=0x01d1e950` (src), `[r30+28]=0x01c3f354` (dst), `[r30+36]=1` (step).
  So the copy is 8 KiB (`0xcac + 0x1353 = 0x2000`) and it halts after 3244 bytes. Guest RAM stops changing.
- Renderer thread CPU: ~100% for tens of seconds, then 0 and stays 0. A native `sample` of the renderer in the idle window shows every thread parked in `mach_msg`/`kevent`.
- `BOOTDBG`/`EXECDBG` stop being printed after ~t=30–35 s while the page main thread still answers CDP.

Interpretation at that point (superseded by the phase counters below):

- The freeze is inside one `tcg_qemu_tb_exec()` call, not a TB-to-TB chain: `disp` never advances again.
- It is not TCI chaining (`chain` frozen), and it is not the two-TB memcpy loop making slow progress (guest memory is frozen).
- The only normal way the main loop gets scheduled is `trysleep()` → `emscripten_sleep(0)` every 50,000 dispatches when `can_add_instance()` is false (`MAX_INSTANCE_ALIVE = 15000`). The 5 s `BOOTDBG` cadence is those yields.

### 2026-11-13, second instrumented build: phase counters

The current `htdocs/` build adds cheap, vCPU-side-only counters (no `fprintf` from the vCPU thread):

- `wasm_dbg_phase`: 0 = none, 1 = `instantiate_wasm()`, 2 = `emscripten_sleep(0)`, 3 = synchronous block read, 4 = TCI invocation.
- `wasm_dbg_self`: incremented from generated Wasm in both self-TB fast paths (`goto_tb` and `goto_ptr`).
- `wasm_dbg_inst`, `wasm_dbg_sleep`, `wasm_dbg_block`.
- `wasm_note_tb()` is now a ring buffer (16,384 slots, overwrites the oldest), so `tpc` is trustworthy for recent blocks.
- New exports: `_qemu_dbg_phase`, `_qemu_dbg_self`, `_qemu_dbg_inst`, `_qemu_dbg_sleep`, `_qemu_dbg_block`. Printed by a new `PHASEDBG` line.

Measured, reproducible within a few hundred dispatches:

| t (s) | disp | self | inst | slp | blk | ph | nip |
|---|---|---|---|---|---|---|---|
| 20 | 490,058,472 | 1,658,652 | 1281 | 0 | 77 | 0 | `fff0bb00` |
| 40 | 491,298,842 | 1,662,648 | 1281 | 0 | 78 | 0 | `01c10ee4` |
| 60/80/100 | 491,298,842 | 1,662,648 | 1281 | 0 | 78 | 0 | `01c10ee4` |

`EXECDBG t=15`: `disp=491298842(+103458897) tci=36421 chain=105185 tb=030253c0 tpc=000024c4 ide=6505`.

So after the freeze **none** of `disp`, `self`, `inst`, `slp`, `blk` or `ph` moves again. Ruled out:

- Wasm self-TB fast-path loop (`self` frozen).
- `instantiate_wasm()` / instance-table thrash (`inst` frozen, `ph` never 1).
- Asyncify yield / `emscripten_sleep` (`slp` is 0 for the whole boot).
- TCI (`tci`, `chain` frozen).
- Blocking HTTP disk read (`blk` frozen, `ph` never 3).

Guest state is unchanged from the earlier run: `r30 = r1 = 0x01cb2f84`, length `0x1353`, index `0xcac`, src `0x01d1e950`, dst `0x01c3f354`.

### The last TB is the exception-trampoline epilogue

`tpc` now resolves reliably to `0x000024c4`. Guest low memory was dumped live through `_qemu_dbg_mem`:

```text
2400  mfspr r0,CTR ; stw r0,0x3c(r1)
2408  mfspr r0,XER ; stw r0,0x40(r1)
2410  subi r1,r1,16
2414  lis  r3,0xfff0
2418  addi r3,r3,-0x75f8      ; r3 = 0xfff08a08
241c  mtlr r3
2420  blrl                     ; call OpenBIOS exception handler
2424  b 0x24c4
...
2428  (second entry: saves r1/CR/r2 through SPRG1/SPRG2, then the GPR set on the stack)
24b0  lis  r3,0xfff0
24b4  addi r3,r3,-0x75bc      ; r3 = 0xfff08a44
24b8  mtlr r3
24bc  blrl
24c0  b 0x24c4
24c4  addi r1,r1,16            ; <- frozen TB starts here
24c8  lwz r0,0x34(r1) ; mtlr r0
...   restore CR, CTR, XER, GPRs
251c  rfi
```

So the guest took an exception inside the memcpy (the interrupted PC, `SRR0 = 0x01c10ee4`, is what `env->nip` shows), the low-memory trampoline called OpenBIOS at `0xfff08a08` / `0xfff08a44` (exception-handler wrappers in `htdocs/openbios-latest`), and the return path is the epilogue at `0x24c4` which ends in `rfi`.

`gen_rfi()` in `target/ppc/translate.c:4463` is `gen_helper_rfi(tcg_env); ctx->base.is_jmp = DISAS_EXIT;`. `DISAS_EXIT` ends the TB with an exit to `cpu_exec_loop()`, which must re-enter `tcg_qemu_tb_exec()` and bump `disp`. It never does.

**Therefore the vCPU returned from the last TB into `cpu_exec_loop()` / `accel/tcg` and stalled there. The dispatcher counters cannot see that phase, which is exactly why every counter is frozen.** It also means interrupts are being delivered and the handler is entered: "the timer/PMU interrupt never arrives" is no longer a leading theory. The failure is on the return from the handler into host code.

Caveats:

- `env->nip = 0x01c10ee4` is the interrupted PC (SRR0) and is not evidence that the memcpy is still executing.
- The stall's IDE total moves with instrumentation (6505 → 6489 with the TCI fence → 6480 with the first probe build). The invariant is the phase: the AppleADBKeyboard plist copy after IDE total ~6500, not the sector number.

## 13. Next step (historical — the freeze was a stack overflow, section 0)

**Do not follow this section.** It was the plan while the vCPU appeared stuck after `rfi`. That stuck thread was a 64 KiB stack overflow inside `helper_rfi` (section 0), fixed with `-sSTACK_SIZE=8MB`. The current next step is in START HERE: verify injected input on a finished desktop.

Status at that handoff: the guest reaches the AppleADBKeyboard plist copy, an exception is taken mid-copy (`SRR0 = 0x01c10ee4`), the low-memory trampoline calls OpenBIOS `0xfff08a08`, and the handler return path is the epilogue at `0x24c4` ending in `rfi`. After that TB exits, the vCPU never re-enters the dispatcher. The freeze was therefore in host code around the dispatcher exit, not in generated code.

Keep the guest-visible configuration unchanged: `mac99,via=cuda`, `7450_v2.1`, OpenBIOS, cold TCI plus hot Wasm JIT, IDE prefetch, direct BootX handoff. Do not re-enable the TCI fence and do not disable the JIT globally.

### 1. Sample the thread while frozen (highest value, no code change)

The counters freeze between t=15 s and t=20 s, so previous samples at t=25–50 s were too late. Use `qemu-ppc-spike/tools/qemu-sample3.mjs`: it picks the renderer with the **largest cumulative CPU time** (the `%CPU` column in `ps` is a lifetime average and will select the wrong process), then runs `sample`.

Take samples at t=8, 12, 16, 20, 24 s. Read them as:

- Frames in `tcg_gen_code` / `tcg_tb_alloc` / `tb_gen_code` / `wasm_compile` → translation or code-cache problem. Go to step 2.
- Frames in `ppc_store_msr` / `helper_rfi` / `tlb_flush` → MSR/TLB path after `rfi`. Go to step 3.
- Frames in `__psynch_cvwait` / `mach_msg` / `qemu_mutex_lock` and 0 % CPU → host lock deadlock. Go to step 4.
- Frames in `wasm-function[…]` / V8 interpreter/JIT → still inside generated code; re-check that `wasm_dbg_self` instrumentation actually covers the loop being executed.

### 2. Mark the translation phase

Add two markers to `wasm_dbg_phase` (plain stores, vCPU thread only):

- `phase = 6` at entry to `tcg_gen_code()` in `tcg/tcg.c`, clear at return.
- `phase = 7` around `tb_gen_code()` in `accel/tcg/translate-all.c`, clear at return.

If `PHASEDBG` shows `ph=6` or `ph=7` after the freeze, the stall is translation, and the next question is which guest TB / how much code. Also log `tb->size` and the code-buffer pointer before the call.

### 3. Mark the MSR/TLB path

Wrap `helper_rfi` / `ppc_store_msr` with `phase = 8`. If it sticks there, inspect the wasm lowering of `ppc_store_msr` and any `tlb_flush` side effects for a loop or a blocking lock.

### 4. Test the stderr/BQL deadlock theory

Cheap and decisive: stop printing from the timer. Make `debug_boot_tick()` append `BOOTDBG`/`EXECDBG`/`PHASEDBG` to an in-memory ring buffer instead of `stderr`, or drop it to one line every 30 s. If the boot then proceeds past the `rfi`, the deadlock is in the pty/stdio path (the main-loop thread blocked in `fprintf` holding a lock the vCPU thread needs after `exit_tb`), and the fix is a lock-free log path, not guest code.

This is worth doing before any JIT change, because two threads were observed at 0 % CPU with the page still answering CDP, which is the signature of a lock deadlock rather than a compute loop.

### 5. One run per hypothesis

Use a fresh Chrome `--user-data-dir` each time (Chrome caches the wasm otherwise). Collect `PHASEDBG` plus live snapshots. `disp` frozen with `ph != 0` names the phase directly; that is the fastest path from here.

### 6. Build and run commands

```sh
# rebuild (do not run qemu-ppc-spike/build.sh; it wipes the container)
docker exec -w /spike/build build-qemu-wasm emmake make -j12 qemu-system-ppc
cp qemu-ppc-spike/build/qemu-system-ppc              qemu-ppc-spike/htdocs/out.js
cp qemu-ppc-spike/build/qemu-system-ppc.wasm         qemu-ppc-spike/htdocs/qemu-system-ppc.wasm
cp qemu-ppc-spike/build/qemu-system-ppc.worker.js    qemu-ppc-spike/htdocs/qemu-system-ppc.worker.js
```

```sh
# harness (server must already be running on 8088)
PROF=/tmp/qemu-chrome-$RANDOM
'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' --headless=new --no-sandbox \
  --disable-gpu --disable-background-timer-throttling --disable-renderer-backgrounding \
  --disable-backgrounding-occluded-windows --remote-debugging-port=9224 \
  --user-data-dir="$PROF" about:blank &
CDP_PORT=9224 RUN_TAG=phase1 node qemu-ppc-spike/tools/qemu-phase.mjs
```

These are the stall-era tools. The current harnesses are in section 8 (`qemu-boot.mjs`, `qemu-desktop-test.mjs`). Do not start a new session from `qemu-phase.mjs`.

- `qemu-phase.mjs` — counter snapshots at 20/40/60/80/100 s plus full scrollback filter. Was the entry point for the freeze investigation only.
- `qemu-memdump.mjs` — two live dumps of arbitrary guest RAM ranges plus counters (edit the `ranges` array at the top).
- `qemu-live.mjs` — GPR/frame snapshot through the exported hooks.
- `qemu-dump.mjs` — scrollback only (no host sampling).
- `qemu-sample3.mjs` — cumulative-CPU renderer selection plus `sample`.
- `ppc_disasm.py` — guest-address PowerPC disassembler (`display` from `BootX.elf`; OpenBIOS needs the manual offset method in section 8).

Note: the `.mjs` scripts write their JSON output under `/private/var/folders/kw/ftd0lf8n78l777ln14blfbpr0000gn/T/opencode/`. They hardcode that path; change it if the machine differs.

### 7. After `Call Kernel!`

Capture the next kernel milestone with the serial BootX diagnostics still on. Only after the kernel starts reliably:

- Remove `BOOTDBG`, `EXECDBG`, `PHASEDBG`, `IDEDBG`, and the `qemu_dbg_*` exports.
- Put back a linked-jump design that still returns to the dispatcher often enough for timers.
- Remove `output-device=scca` and restore clean BootX assets for display testing.
- Re-test the original OpenBIOS `_wait_ticks`.
- Re-check the IDE prefetch error and cancellation paths.

### 8. Performance stays behind a working kernel

Hot-TB chaining, batched compilation, disk-read overlap, and presentation batching wait until the kernel actually starts. Do not trade the boot path for an unmeasured JIT rewrite.

## 14. Things not to revisit without new evidence

- Direct `mach_kernel` boot: known to fail without BootX's MMU setup.
- OpenBIOS `load` of the HFS BootX: returns “No valid state has been set by load or init-program”.
- `%BOOT` handoff: rejected as non-ELF by the 2026 OpenBIOS.
- MTTCG: cannot accelerate this single-vCPU guest.
- CUDA `FILE_SERVER_FLAG` / `SET_POWER_MESSAGE`: not the current blocker; no significant CUDA traffic observed.
- Native QEMU baseline in the nested AMD64-on-ARM64 container: unreliable.
- `-append` for BootX: breaks the kernel path because it populates `/chosen/bootargs`.
- “The timer/PMU interrupt is never delivered.” Disproven on 2026-11-13 on the pre-stack-fix binary: guest low memory shows the exception trampoline at `0x2400` calling OpenBIOS `0xfff08a08`. The later "stuck after `rfi`" reading of that same run was the stack overflow in section 0, not a missing interrupt.
- “The Wasm self-TB fast path is the stall.” Disproven by `wasm_dbg_self` staying frozen at 1,662,648 after the stall.
- “`instantiate_wasm()` / asyncify / a blocking HTTP read is the stall.” Disproven by `inst`, `slp`, `blk` and `phase` all staying frozen after the stall.
- “`mac99,via=pmu-adb` is needed for ADB input, so the machine model must stay PMU.” Disproven on 2026-11-13: `has_adb` is true for `cuda` as well, and `via=cuda` is the only configuration in which OS X's `KeyLargoATA` attaches and the root device mounts (section 17).

## 15. Cautions / cleanup checklist

Before calling the boot path stable:

- Remove `BOOTDBG`/`EXECDBG`/`PHASEDBG` periodic timer and screendump timer from `mac_newworld.c`.
- Remove `IDEDBG` logging from `hw/ide/core.c` and the `ide_dbg_sectors` export.
- Remove the `qemu_dbg_*` exported hooks and the `window.__qemu` / `window.xterm` lines in `htdocs/index.html`.
- Keep the framebuffer/input hooks (`qemu_fb_*`, `qemu_input_*`, the `wasm_fb_*` state, the DCL registration and the input ring) unless the canvas is dropped — they are the page feature, not diagnostics (section 18).
- Remove `wasm_dbg_*` (including `wasm_dbg_phase`/`self`/`inst`/`sleep`/`block`), `wasm_note_tb()`, `wasm_tb_pc()`, and the `wasm_note_tb()` call in `tcg_gen_code()`.
- Remove `tcg_wasm_out_dbg_self_inc()` and its two call sites in `tcg/wasm32/tcg-target.c.inc`.
- The self-TB fast path is enabled. Leave it unless a measured replacement has landed.
- The pre-diagnostic wasm backup is `qemu-ppc-spike/backup-pre-selftb-20261113/`.
- Restore `BootX.raw.orig` / `BootX.elf.orig` (or deliberately keep a clean, documented output mechanism).
- Remove `-prom-env output-device=scca` once serial diagnostics are no longer needed.
- Re-test the original OpenBIOS `_wait_ticks` against the inline workaround.
- Re-check IDE prefetch behavior for:
  - a single-sector read
  - a 255-sector read
  - command cancellation/error paths
  - CD-ROM/ATAPI paths
- Confirm the 1 MiB HTTP range cache is still effective and COW writes remain outside Wasm memory.

## 16. 2026-11-13 (late): post-handoff verified state — the kernel runs

Run: htdocs build 19:38 (`-sSTACK_SIZE=8MB`), fresh Chrome, 200 s, `tools/qemu-boot.mjs`, no code changes. Raw data in the run directory as `boot1.json` / `boot1.json.jsonl` / `boot1.json.ppm`.

### Timeline

| t (s) | disp | self | inst | tci | IDE total | note |
|---|---|---|---|---|---|---|
| 120 | 2.466e9 | — | — | 42,511 | 21,312 | BootX still loading kexts |
| 130 | 2.675e9 | 8.0e6 | 6,422 | 172,514 | 24,168 | last pre-handoff sample |
| 140 | 2.792e9 | 16.8e6 | 8,411 | 234,299 | 26,025 | `Call Kernel!` seen; kernel executing |
| 200 | 3.203e9 | 217.6e6 | 8,477 | 235,536 | 26,025 | still advancing |

- **`Call Kernel!` appears between t=130 s and t=140 s.**
- After the handoff the dispatcher keeps advancing at ~38 million TB/s per 10 s, and `wasm_dbg_self` jumps from 8.0 M to 217.6 M. The kernel runs on the self-TB fast path.
- **No worker exception** for the whole 200 s run.
- IDE total freezes at 26,025 and `wasm_dbg_block` at 601 after the handoff: the kernel has done no disk I/O yet, which is expected because BootX already handed the kexts over. The kernel only reads the disk when it mounts the root device.

### Where the kernel is

PCs sampled after the handoff, resolved with `tools/knl_sym.py` (symbols from `nm htdocs/mach_kernel`):

| t (s) | PC | symbol |
|---|---|---|
| 140 | `0x00093644` | `_rtclock_intr+0x1ac` |
| 150 | `0x001b7e28` | `_matchPathLocation__15IORegistryEntry…+0xd0` |
| 160 | `0x00088350` | `epCommn+0xc` (ESCC serial driver) |
| 170 | `0x001b5a14` | `_s_lock_done+0x8c` |
| 180 | `0x00087c74` | `lockComm+0x10` (ESCC serial driver) |
| 190 | `0x001b7ea0` | `_getChildFromComponent__15IORegistryEntry…+0x38` |
| 200 | `0x000933ac` | `_clock_set_timer_deadline+0xac` |

`BOOTDBG` in the same window: `pc=0020c0f8` (`___udivdi3`) `lr=001e8a38` (`_strtouq`), then `pc=000883f8` (`daPreComm+0x18`), then `pc=00087c74` (`lockComm+0x10`).

The spread of distinct functions (timer, IOKit registry matching, ESCC serial, lock code) shows real kernel initialisation, not a hot loop. At t=200 s the guest is ~60 s into kernel execution, which under this emulator is only a few seconds of real G4 time.

### Screendump at the handoff

The only frame available in that run was taken at ~135 s (tick 24). It is a **800×600 image with a small Happy Mac icon on a `0x888888` background** (10 distinct colours). BootX did initialise the display even with `output-device=scca`, so the kernel does get a boot framebuffer. No kernel text had appeared at that instant (the shot was taken at the handoff).

### Kernel console facts (from the binary)

- `_PE_init_kprintf` (`0x1fce1c`) parses boot-arg `debug`; if bit 3 is set it clears `_debcnputc`. Otherwise, if the ethernet debugger/kdp init returns non-zero it points kprintf at `_serial_putc`; if not, at `_cnputc`.
- `_PE_initialize_console` (`0x1fc6ac`) selects the console once: `old_console == 7` → `switch_to_serial_console()`, `== 6` → `switch_to_old_console()` (video). It prints `kPEDisableScreen %d` / `kPEEnableScreen %d`.
- `_switch_to_serial_console` / `_switch_to_video_console` only set a global that `_console_is_serial` reads.
- The kernel contains **no serial-console boot-arg string**, so `serial=…` boot-args cannot select serial output in this kernel. Video console is the path.

### What changed in the tree for the next run

`qemu-wasm/hw/ppc/mac_newworld.c` now schedules screendumps at ticks 12/24/40/60/80/100/120 (≈60/120/200/300/400/500/600 s) instead of only 12/24. Rebuilt and deployed at 19:58; the previous artifacts are in `qemu-ppc-spike/backup-callkernel-20261113/`. This is diagnostic-only; revert with the tick list in `debug_boot_tick()`.

New tooling: `tools/qemu-boot.mjs` (worker exceptions + counters + terminal markers + every distinct screendump as `<OUT>.fN.ppm`) and `tools/knl_sym.py` (guest PC → kernel symbol; kernel entry `__start` at `0x0007df70`, `_machine_startup` at `0x00080868`, `_kprintf` at `0x001fcf50`, `_panic` at `0x000273f0`).

## 17. 2026-11-13 (late): desktop reached — `via=cuda` unblocks the root device

### Symptom

After `Call Kernel!` the kernel ran (dispatcher advancing, no worker exception), but the framebuffer console showed only the repeated classic message `Still waiting for root device`, and `ide_dbg_sectors` stayed frozen at 26025 (the last BootX/OpenBIOS read). Nothing in the existing counters said why.

### Instrumentation that found it

`hw/ide/core.c` now counts ATA commands:

- `volatile unsigned long long ide_dbg_cmds;` — incremented at the top of `ide_bus_exec_cmd()`.
- `volatile unsigned int ide_dbg_last_cmd;` — the last command byte.

`EXECDBG` prints them as `cmds=<n> ata=<hex>`. This separates "driver attached but the device failed" from "the driver never touched the controller".

### Measured result

| configuration | ATA commands after handoff | HTTP block reads (`blk`) | IDE sectors (`ide=`) |
|---|---|---|---|
| `mac99,via=pmu-adb` | frozen at **604** (last `0xa1`, an IDENTIFY PACKET from BootX) | frozen at 601 | 26025, frozen |
| `mac99,via=cuda` | 594 → **1413** by t=190, then steady (last `0x25`, READ DMA EXT) | 601 → 1842 → 7562 | 26025 (DMA path bypasses the PIO sector counter) |

So with `via=pmu-adb` the kernel's ATA driver never issues a single command: it never attaches, so the boot device never appears in the IORegistry and `IOFindBSDRoot` waits forever. With `via=cuda` the driver attaches and the disk is read.

Checked and ruled out along the way:

- **Kext loading.** The full BootX log (xterm scrollback raised to 50,000 lines) shows `Loading HFS+ file: [...\KeyLargoATA.kext\Contents\MacOS\KeyLargoATA]`, so the driver is in the set. Every `LoadDrivers: failed` line is an empty `...\Contents\PlugIns` directory, not a kext failure.
- **Device tree naming.** OpenBIOS sets the mac-io IDE node `compatible = "keylargo-ata"` (`roms/openbios-latest/drivers/ide.c:1614`) with `reg 0x20000/0x1000` and IRQ 13/14 — matching `KeyLargoATA.kext`'s `IONameMatch`.
- **The boot device path.** The kernel is not looking for something exotic; it waits on `IOPathMatch` for `IODeviceTree:/pci@f2000000/mac-io@c/ata-3@20000/...:9`.

### The kernel console (frame at ~200–300 s)

```text
From path: "hd:9,\mach_kernel", Waiting on <dict ... IOPathMatch ...
   IODeviceTree:/pci@f2000000/mac-io@c/ata-3@20000/00:9 ...>
Got boot device = IOService:/Core99PE/pci@f2000000/AppleMacRiscPCI/mac-io@C/KeyLargo/
   ata-3@20000/KeyLargoATA/ata-3@20000/ATADeviceNub@0/IOAtaBlockStorageDriver/
   atabus.../IOApplePartitionScheme/Macintosh HD9
BSD root: disk0s9, major 14, minor 9
devfs on /dev
Automatic reboot in progress
Mounting local filesystems
/dev/disk0s9 on / (local)
Configuring kernel extensions
Resetting IOCatalogue.
Starting ATS Server
Starting virtual memory
...
Welcome to Macintosh.
SystemStarter: Tuning system
SystemStarter: Checking disks
```

The display then switches from 800×600 text to **1024×768**, and at ~400 s the frame is the Aqua Finder desktop (menu bar, Dock, Macintosh HD window, clock). The vCPU is idle at `minovec+0x8` by then.

### Timeline (this machine, headless Chrome)

| t | stage |
|---|---|
| 0–120 s | BootX: kext loading, disk reads to 26,025 sectors |
| ~135 s | `Call Kernel!` |
| ~140–160 s | kernel starts; ATA attaches; disk reads resume |
| ~200–300 s | `disk0s9` mounted; SystemStarter; kernel text console scrolls |
| ~300 s | display switches to 1024×768 |
| ~400 s | Finder desktop; CPU idle |

### Why `via=pmu` breaks the ATA driver

Still unknown. It reproduces exactly and matches an upstream QEMU mac99 report (`qemu-ppc` list, Feb 2025: "With via=pmu we never get the root device … there are some errors about ATA"). The IDE IRQ/DMA wiring is the same in both configurations (`macio_realize_ide()` dmaid `0x16`/`0x1a`), and `has_pmu` only adds the GPIO and PMU/ADB devices, so the failure is somewhere in how OS X's KeyLargoATA probes the controller under the PMU model. Do not spend time here unless PMU becomes necessary.

Important: `has_adb = (via == cuda || via == pmu-adb)` in `hw/ppc/mac_newworld.c`, so `via=cuda` still creates the ADB keyboard and mouse. The original reason for `pmu-adb` (ADB input) is not lost.

### Artifacts

- Known-good build and config: `qemu-ppc-spike/backup-desktop-20261113/` (`out.js`, `qemu-system-ppc.wasm`, `qemu-system-ppc.worker.js`, `module.js`, `index.html`; plus `module.js.pmu-adb` for the old config).
- Run data: `boot-cuda2.json`, `.jsonl`, `.term.txt`, and frames `boot-cuda2.json.f0..f3.ppm` in the OS temp run directory. `f1` = kernel text console, `f2` = 1024×768 pre-desktop, `f3` = Finder desktop.
- Milestone screenshots kept in the repo: `qemu-ppc-spike/docs/desktop-20261113/` — `console-root-mount.png` (kernel console with `BSD root: disk0s9`), `mode-switch-1024x768.png`, `finder-desktop.png`, plus `boot-cuda2.json`.
- Confirmation run: `boot-confirm.json` (same configuration, repeated).

### Open items

1. **Input path.** Implemented in section 18; still to be verified end to end on a fully drawn desktop (menu bar and Dock present).
2. **Performance.** `inst` saturates (15k → 30k) and `slp` rises, so the dispatcher yields every 50k TBs; boot is ~6.5 min. Now measurable without breaking the boot.
3. Cleanup (section 15) and re-testing the OpenBIOS `_wait_ticks` workaround remain.

## 18. 2026-11-13 (late): framebuffer on the page + input plumbing

### Goal

Render the guest display in the page and deliver host keyboard/mouse to the ADB devices, while keeping `-nographic` (BootX/serial diagnostics still useful). No QEMU arguments changed: `-vga std` still creates the graphic console, and the page attaches to it.

### Framebuffer (C side, `hw/ppc/mac_newworld.c`, `#ifdef EMSCRIPTEN`)

- `wasm_fb_register()` finds the first graphic console (`qemu_console_lookup_by_index()` + `qemu_console_is_graphic()`) and registers a `DisplayChangeListener` with `dpy_refresh`, `dpy_gfx_update` and `dpy_gfx_switch`. It is called at the end of `ppc_core99_init()` and retried from `debug_boot_tick()`.
- Registering a DCL that has a `dpy_refresh` callback starts QEMU's GUI timer (`gui_setup_refresh()`, 30 ms default), so the console is polled even with `-display none` / `-nographic`.
- `dpy_refresh` calls `graphic_hw_update(con)` (asks the VGA device to render dirty regions) and then, if `wasm_fb_dirty` was set, converts the surface.
- Conversion uses `qemu_pixman_linebuf_create/fill(PIXMAN_x8r8g8b8)` per line and swizzles to RGBA8888 into a stable `g_malloc` buffer. Doing it through pixman covers 8/15/16/32 bpp and palette modes (`CONFIG_PIXMAN` is defined in the build).
- Published state: `wasm_fb_seq` (incremented per converted frame), `wasm_fb_pub_width/height`, `wasm_fb_pub_ptr`.
- Exports: `qemu_fb_seq()`, `qemu_fb_ptr()`, `qemu_fb_width()`, `qemu_fb_height()`.
- All QEMU/display state is touched only from the main-loop thread (machine init and timers).

### Input (C side)

The page runs on a different thread (`PROXY_TO_PTHREAD`), so the exports never call QEMU directly:

- `qemu_input_key(qnum, down)`, `qemu_input_mouse(dx, dy, buttons)` and `qemu_input_wheel(dir)` push into a 512-entry single-producer/single-consumer ring (`wasm_fb_events`, `__atomic_*` acquire/release on the head/tail indices).
- `wasm_input_drain()` runs in the DCL refresh (≈30 Hz) and once per 5 s `debug_boot_tick()` as a fallback, and calls on the main-loop thread:
  - `qemu_input_event_send_key_number(NULL, qnum, down)` — QEMU's "number" keycode is the Linux keycode; confirmed in the generated `ui/input-keymap-qnum-to-qcode.c.inc` (`qnum:1 → KEY_ESC`, `qnum:30 → KEY_A`).
  - `qemu_input_queue_rel(NULL, INPUT_AXIS_X/Y, delta)` for motion.
  - `qemu_input_queue_btn(NULL, INPUT_BUTTON_LEFT/MIDDLE/RIGHT, down)` with edge detection against the last button mask.
  - `WHEEL_UP` / `WHEEL_DOWN` press+release per notch.

### Page (`htdocs/index.html`)

- Layout: `<canvas id="screen">` above a 200 px xterm (BootX logs still visible).
- Frame pump: `requestAnimationFrame` polls `_qemu_fb_seq()`; on change it reads `_qemu_fb_ptr()` / `_qemu_fb_width()` / `_qemu_fb_height()` and `putImageData`s into the canvas. `ImageData` is allocated once per size.
- Keyboard: `KeyboardEvent.code` → Linux keycode table (letters, digits, punctuation, modifiers, arrows, F1–F12, keypad, Home/End/PgUp/PgDn/Delete). `keydown`/`keyup` call `_qemu_input_key`.
- Mouse: `mousemove` uses `movementX/Y` scaled by `canvas.width / canvas.clientWidth`; `mousedown`/`mouseup` maintain a button mask and call `_qemu_input_mouse`; `wheel` calls `_qemu_input_wheel`; `contextmenu` is suppressed. Clicking requests pointer lock, `Esc` releases it (browser default).
- The canvas is `tabindex="0"` and takes focus on click.

### Gotcha fixed during bring-up

The wasm heap is a `SharedArrayBuffer` (pthreads build), so `new ImageData(sharedView, w, h)` throws `TypeError: The provided Uint8ClampedArray value must not be shared` — once per frame. The page now copies the frame into a plain `ImageData` buffer (`imgData.data.set(...)`) on each update.

### Verified

- Build/deploy: `out.js` / `.wasm` / `.worker.js` rebuilt at 21:24 and copied to `htdocs/`; the wasm contains the `wasm-browser` DCL name.
- The canvas renders the guest framebuffer: 640×480 during OpenBIOS, 800×600 BootX Happy Mac (saved as `fb-check.timeout.png`), 1024×768 desktop at ~290–305 s.
- `_qemu_fb_seq()` advances through boot and at desktop entry (≈365).
- No worker exception in any run; no page exception after the ImageData fix.

### Not verified yet

- **That the guest reacts to injected input.** The first end-to-end attempt (`tools/qemu-desktop-test.mjs`, CDP ports 9244/9245) began as soon as the 1024×768 mode appeared plus a 15 s quiet window (≈335 s), which is before the Finder has drawn its menu bar and Dock. Captures: `before` and `center` were byte-identical (moving the pointer to the centre changed nothing), `cursor` differed (most likely a repaint), `applemmenu` jumped to 1.2 MB (the desktop picture was drawn), `escaped`/`screenshot` similar. Inconclusive.
- The guest draws its own cursor into the framebuffer (an arrow is visible at the top-left corner of the 1024×768 captures), so a working mouse should be visible without extra compositing.
- The page-side DOM handlers (real key events, pointer lock) have not been exercised; only the exported functions have.

### New tooling

`qemu-ppc-spike/tools/qemu-desktop-test.mjs`: attaches over CDP, boots, waits for 1024×768 plus a quiet framebuffer window, then saves `canvas.toDataURL()` PNGs around a scripted input sequence (pointer to centre, pointer to the Apple menu, click, `Esc`, `Cmd+Shift+3`) and records `fbseq` before/after. Env: `CDP_PORT`, `SITE_PORT`, `OUT`, `TIMEOUT`.

### Next

1. Re-run the desktop test gated on the *finished* desktop (menu bar + Dock drawn, ≥420 s), not on the mode switch.
2. Expected proof, in order: pointer move changes pixels near the cursor; clicking the Apple menu opens it; `Esc` closes it; `Cmd+Shift+3` creates a file on the desktop.
3. If the pointer still does not move, add C-side counters for drained ring entries and for `qemu_input_event_send_*` calls, export them, and separate "ring not drained" from "delivered but ignored".

### Timing note

This run saw the 1024×768 switch at ~290–305 s (section 17 said ~300 s) and the desktop picture at ~345 s; the full desktop (menu bar, Dock) was at ~400 s in the earlier verified run. Judge "desktop ready" by the menu bar and Dock, not by the resolution.

### Artifacts

- Pre-framebuffer build (desktop milestone, serial-only page): `qemu-ppc-spike/backup-desktop-20261113/`.
- Framebuffer+input build: `qemu-ppc-spike/backup-fbinput-20261113/` (`out.js`, `.wasm`, `.worker.js`, `module.js`, `index.html`).
- Run data: `desktop-test*.json`, `fb-check.*` and the PNG captures in the OS temp run directory.

## 19. 2026-11-14: DingusPPC G4 track — 10.1.5 boots to login on an emulated MPC7400

Repo `dingusppc/` (branch `g4` off `joevt/master` 25d66f2d, uncommitted). Build: `ninja -C dingusppc/build-native dingusppc`.

### Verified
- Run folder `dingus-imac-run/` (iMac G3 ROM/NVRAM/PRAM from `infinite-mac/src/Data/`, `.orig` backups; disk = symlink to `dingus-g4-run/osx1015.dsk`, a clone of the user's image).
- G3 baseline: `RT="" SHOT='shots/a/s%03d.ppm' SHOT_SECS=10 ./run.sh a 60 imacg3 imac.rom --gfxmem_size 8` → login background by ~50 s (non-realtime).
- **G4**: same command with `DPPC_PVR=000C0209` (MPC7400) → login background by ~40 s (`shots/g4c/`). One run each, not a benchmark.
- AltiVec is really used: user-mode AltiVec-unavailable exceptions at 0x70003Exx (libSystem bcopy/bzero), kernel lazily enables VEC, boot continues normally.
- Fixes needed for G4 boot: MSSCR0 DL1HWF and L2CR L2I/L2HWF self-clear, L2IP reads 0 (`ppcopcodes.cpp` mtspr); `dcba` (XO 758) mapped to no-op when AltiVec CPU (`ppcexec.cpp`).
- Earlier: full AltiVec unit (`cpu/ppc/ppcaltivec.cpp`), CMD646 MRDMODE interrupt-bit fix (B&W boots to userland, no display), `dumpram` debugger cmd, headless screenshots (`DPPC_HEADLESS`, `DPPC_SHOT`, `DPPC_SHOT_SECS`).

### Open
- CPU choice: `--cpu 750|7400|7410` property on `imacg3` (`machinebondi.cpp`); both G4 options verified to reach login (`shots/c7400`, `shots/c7410`). `DPPC_PVR=<hex>` env override still exists in `ppc_cpu_init` (debug). Still a G3 machine identity at 233 MHz; HID1/PLL not set for 7400; a real G4 machine model (Sawtooth/iMac G4) is future work.
- `DPPC_CMDLOG` debug logging in cmd646 still present. Line endings: CMakeLists.txt, main.cpp, ppcemu.h, ppcmmu.*, ppcopcodes.cpp are CRLF upstream — restored 2026-11-14; edit them with tools that keep CRLF (Python text mode does not).
- B&W: no display (Mach64 FCode), `--setenv` crashes OF. Avoid.
- Not yet tested: 10.2+ images, AltiVec-heavy apps, the 474 pre-existing testppc failures.

## 20. 2026-11-14: DingusPPC performance + stability pass

### Benchmark method
- Deterministic: `dingus-imac-run/bench.sh <name> 200 imacg3 imac.rom --cpu 7400` (`DPPC_BENCH_SECS`; disk not written). Reaches Finder by guest ~130 s. Prints `BENCH guest=200s wall=… napped=…`.
- Realtime: `run.sh <name> <secs> imacg3 imac.rom --cpu 7400` (WRITES the disk image — never run two at once). Final PC is the `XXXXXXXX: dingusdbg` line. Screenshots log `SHOT <path> wall=<s>`.
- `DPPC_PCPROF=1` dumps a PC histogram plus disassembly around the hottest PC.

### Verified
- Deterministic boot to guest 200 s: **~31.5 s wall** (31.47, 31.56 after all changes). Gains, each measured separately:
  - hidden symbol visibility (CMakeLists) +1.3%;
  - inlined branch_folding (ppcemu.h) +1.2%;
  - framebuffer change-detection skip (videoctrl/display_sdl);
  - **BootX HLE** of memmove/memset/strlen/strcmp (`cpu/ppc/ppchle.cpp`, `DPPC_NO_HLE=1` disables) ~10%.
- Realtime timer thread fix (`ppcexec.cpp` `realtime_timer_kick`): DMA steps no longer wait for the next VBL (realtime disk I/O was ~100x slow).
- **`--paced` mode** (new flag): deterministic execution, but guest idle naps sleep in host time. Finder at **~32–43 s wall** vs 140–170 s realtime, then ~5% host CPU at the desktop. The guest clock ends up ahead of wall time by the time saved during boot.
- **Realtime boot hangs fixed (two causes):**
  1. Startup-chime loop (ROM 0xFFF03758–98 polls audio DBDMA ACTIVE). Hung when the host audio callback never pulled data (e.g. output on AirPods), and `pull_data()` returns MoreData on an empty queue, so drain loops spun. Fix in `soundserver_cubeb.cpp`: bounded `drain_out_channel` (stops after 64 empty pulls) plus a 20 ms watchdog that drains when the host callback has been silent for 200 ms; the callback pads with silence instead of spinning.
  2. Cuda hang at ROM 0xFFF84270 (polls VIA IFR bit 2 = SR interrupt). The SR timer was armed but never fired: TimerManager was not thread-safe while the cubeb audio thread adds DBDMA timers via `pull_data → schedule_cmd`. A re-add racing `process_timers` left a timer queued twice with a rewritten key, which corrupts the heap. Fix (`core/timermanager.*`): all queue, active and timeout updates under the queue mutex; remove before re-keying; callbacks run outside the lock; `cb_active` made thread_local.
  - Before the fixes: 6/6 realtime boots hung at the chime with AirPods output; after the chime fix, 4/26 still hung at 0xFFF84270. After both fixes: **0/35** (15×20 s + 20×12 s). The deterministic result is unchanged.
- Realtime boot is bounded by the guest's own wait timeline (the MESH SCSI bus-scan busy-waits in the kernel; time to leave the spinner varies 83 to >168 s, independent of HLE). Deterministic mode runs those waits ~4.6x faster than real time, which is why `--paced` exists.

### Failed experiments (don't retry)
- PGO: 30% slower. LTO: no gain. Opcode sub-mask decode: slower.

### Next ideas
- Paced-mode clock catch-up and interactive input/audio test; OF ROM hotspot 0xFF809Fxx; loguru verbosity check cost in MacIoTwo::read; threaded interpreter/JIT; test 10.2+ images; real G4 machine model.

## 21. 2026-11-14: Generalized HLE + realtime stability round 2

### Verified
- **Generalized strcmp HLE** (kernel + libSystem, not just BootX; `hle_call` cache in ppcemu.h, hooks in `ppc_b` bl and `ppc_bcctr`). New `dingus-imac-run/tdesk.sh <name>` = deterministic time to settled desktop: **guest 116 s / wall ~27.0 s** (27.07, 26.98) vs 150 s / 31.8 s with `DPPC_NO_HLE=1`. bench.sh (guest 200 s) still 30.9–31.3 s.
- §20's "0/35 hangs" did NOT hold up: realtime hangs came back under later conditions. Three more root causes found and fixed:
  1. **DBDMA lost timer** (`devices/common/dbdma.cpp`, upstream bug). `dbdma_loop_timed()` returned early when `try_lock(dbdma_loop_mtx)` failed (the audio thread holds it in `pull_data → schedule_cmd`) without re-arming the one-shot `interpret_timer` or clearing `interpret_running`, so the channel stayed ACTIVE forever → chime hang at ROM FFF03780–98. Fix: re-arm the timer (500 ns) on try_lock failure; clear `interpret_running` under `interpret_mtx`. 0/30 chime hangs after the fix.
  2. **Timer thread 100 µs blind sleep** (`cpu/ppc/ppcexec.cpp`). The `else if (exec_timer)` branch slept 100 µs, so a 61 µs Cuda SR-ack timer fired at ~167 µs, after the ROM's TREQ window → livelock at FFF84270. Fix: yield-wait up to 100 µs for exec_timer to be consumed, then re-evaluate. Also fixed a stale-deadline kick race (re-read `get_next_timeout_ns()` after publishing `g_rt_wait_deadline`, seq_cst). 0/40 hangs after.
  3. **Early-kernel MESH livelock** (≥3/10 runs stalled at happy Mac / black screen). AppleMesh's Arbitrate timeout is ~60–76 µs; the emulated sequence is 3.6 µs but timer-thread wake latency pushed it over, the driver did ResetMesh + retry ~930k times. Two fixes, tested together only:
     - A (`devices/common/scsi/mesh.cpp`, ResetMesh): cancel `seq_timer` and `bus_obj->disconnect(src_id)` before `reset(false)`; otherwise the bus stayed in ARBITRATION and every later Arbitrate waited forever.
     - B (`ppcexec.cpp`): near-deadline polling. When the next timer is due within 500 µs (`RT_NEAR_NS`), the realtime interpreter loop checks the clock every 32 instructions and fires it itself instead of waiting for the timer thread. Compiled out of virt mode.
- **Result: 15/15 realtime boots (fz1–fz15) reached the Finder desktop; 800x600 boot panel by 30 s, Finder settled by 45 s** in every run (5 s screenshot granularity). §20 had 140–170 s.
- New `dingus-imac-run/rtdesk.sh <name> <secs> [args]`: realtime boot with screenshots every 5 s plus a summary.

### Not verified / open
- Fixes A and B not tested separately; Arbitrate latency not measured after the fix.
- Probable upstream bug left alone: `exception &= EXC_ARB_LOST` / `&= EXC_SEL_TIMEOUT` in mesh.cpp `perform_command` probably should be `&= ~…`.
- More HLE candidates (from PCPROF): kernel strncmp 0x7dcb4, memcmp 0x20bf80, strlen 0x20c020; libSystem strlen 0x70000a40, strcpy 0x70004c80, strncmp 0x70008c40, memcmp 0x70012ed0.

## 22. DingusPPC browser port (2026-11-14)

**Verified:** our `g4` DingusPPC (`--cpu 7400`, `--realtime`) boots Mac OS X 10.1.5 to a settled Finder + Dock inside Infinite Mac in headless Chrome. Timing (t5 run, no debug_log, 5 s shots, measured from page load): 800×600 boot panel at ~72 s, empty desktop ~116 s, Finder+Dock settled ~126–131 s. Native realtime is 30 s / 45 s → browser ≈ 2.5–2.8× slower than native; QEMU-wasm was ~300–420 s → DingusPPC browser ≈ 3× faster than QEMU-wasm.

- Glue: from mihaip's fork (`dingusppc-mihaip2`): `main_js.cpp`, `core/hostevents_js.cpp`, `utils/imgfile_js.cpp`, `devices/video/display_js.cpp`, `devices/sound/soundserver_js.cpp`, `thirdparty/xxHash`, adapted to joevt APIs.
- Build: container `dppc-wasm-build` (image `buildqemu`, emcc 3.1.50, amd64 emu), dingusppc mounted at `/dingusppc`:
  `docker exec dppc-wasm-build bash -lc 'unset CFLAGS CXXFLAGS LDFLAGS; cd /dingusppc && rm -rf build-wasm && mkdir build-wasm && cd build-wasm && emcmake cmake -DCMAKE_BUILD_TYPE=Release -DDPPC_WASM_LTO=OFF .. && make dingusppc -j12'` (the image env injects pthread/asyncify flags — must unset). LTO broken on 3.1.50.
- Install: scratchpad `install-wasm.sh` copies js/wasm to `infinite-mac/src/emulator/worker/emscripten/` and the rewritten map to `public/`. Originals in `backups/infinite-mac-pre-dppc-g4/`.
- Fixes needed to boot in the browser:
  1. `--log-to-stderr` compat flag in main.cpp (Infinite Mac passes it; unknown flag swallowed `--hdd_img`). Maps to stderr verbosity WARNING.
  2. `ALLOW_MEMORY_GROWTH=1`, `MAXIMUM_MEMORY=2GB` (fixed 544 MB heap → `Aborted(OOM)` ~9 s in; guest RAM is 256+128 default rambank2).
  3. `-fwasm-exceptions -sSUPPORT_LONGJMP=wasm` (option `DPPC_WASM_EH`, default ON): HLE's `mmu_translate_hle` → `mmu_translate_dbg` relies on catching `dbg_exception_handler`'s throw; default Emscripten aborts on throw. Also removes JS `invoke_*` trampolines (0 left).
  4. `atabasedevice.cpp` "ATA Interrupt enabled/disabled" demoted ERROR → LOG_F(9) (console spam).
- Infinite Mac `config.ts`: opt-in URL params `dppc_cpu=7400|7410`, `dppc_realtime=true`. Infinite Mac also passes `--setenv boot-args=-v` (verbose boot).
- URL: `http://localhost:3127/run?disk=Mac+OS+X+10.1&machine=iMac+G3+(233+Mhz)&ram=256M&dppc_cpu=7400&dppc_realtime=true` (dev server `npm run start` in infinite-mac).
- Headless harness: scratchpad `cdp/run.mjs <url> <secs> <outdir> [shotEvery]` (system Chrome, throwaway profile, CDP console capture incl. workers, PNG shots).
- Native bench baseline after the user's interactive session modified the disk: ~28.1–28.9 s (was 30.8–31.3 s); not a code regression.
- Open: real (headed) Chrome timing + input/audio check by user; emsdk upgrade for LTO; first ~70 s (OF + kernel to video init) is the slowest relative to native (30 s) — profile there; `__funcs_on_exit` signature-mismatch on exit path (seen once, harmless).

## 23. Browser performance pass (2026-11-14)

**Bench method.** Deterministic, 200 guest s, `--cpu 7400`. Native: `dingus-imac-run/bench2.sh` with `DISK=orig-bench.dsk` (APFS clone of the original image = what the browser sees) plus the browser args `--setenv boot-args=-v --mon_id Multiscan17in` → **25.7–26.8 s**. Browser: scratchpad `cdp/bench.sh` (`&dppc_args=--deterministic+--env+DPPC_BENCH_SECS=200`; read `grep -o "BENCH guest=200s.*"`).

**Verified changes:**
5. `--env NAME=VALUE` option (main.cpp, pre-scanned + setenv); does not reach static-init getenv. `config.ts` `dppc_args=` appends raw args.
6. **Hot loop out of the setjmp function** (ppcexec.cpp `ppc_exec()`, EMSCRIPTEN + big-endian only): call `ppc_exec_inner<...>` through a `static void (*volatile)(...)` pointer. wasm-opt ignored `noinline` and inlined the loop into `DppcDebugger::enter_debugger()` (setjmp; Wasm SjLj wraps it). **Browser bench 118.9 s → 51.9 s (2.0× native).** LE path / ppc_exec_until / ppc_exec_dbg not changed.
7. **Cached realtime clock** (ppcexec.cpp, EMSCRIPTEN only): `emscripten_get_now` (JS call) was 20.5% of realtime CPU (process_timers, process_events_real, in-loop poll, mftb). `get_virt_time_ns()` now returns a cached reading refreshed only at the loop's clock-poll points (32/256 instrs), the sleep loop, the single-step path, set_virt_time_ns and after the idle throttle sleep. Boot-phase get_now share 11–13% → 6–8%.
8. **Paced mode in the browser**: `pace_nap` sleeps via `EM_ASM workerApi.sleep()` (Atomics.wait, wakes on input) instead of busy-waiting `sleep_for`. New URL param `dppc_paced=true` (config.ts; else-branch of realtime). Idle desktop: 89% of worker time blocked in idleWait (realtime mode busy-spins a full core when idle).
- **Realtime/paced boot to settled Finder, headless Chrome, 2 s shots, no profiler: paced 55 s / 59 s; realtime 63 s / 63 s** (was 126–131 s before fix 6; native paced 32–43 s, native realtime ~45 s). Realtime has a ~13 s stall at 16–29 s (MESH bus-scan waits) that paced skips.

**Measured, no gain (kept/reverted):** LTO build 52.6 s (no gain); `-mbulk-memory -mnontrapping-fptoint -msimd128` 52.3 s (kept, option `DPPC_WASM_FEATURES`); `--profiling-funcs` instead of `-gsource-map -g2` 53.3 s (reverted; option `DPPC_WASM_DEBUG_LINK_FLAGS`).

**Corrected hypothesis:** the "50% at guest PC 0x00090af4" PCPROF hot spot is the kernel nap loop (`minovec`: `sync; mtmsr r5 (POW); isync; b`). PCPROF samples per 50 µs of *guest* time, so it is idle time that is already skipped — not host CPU.

**Profile now (wasm, boot):** `ppc_exec_inner` ~35% self, ppc_bc 4%, mmu_read_vmem 4%, ppc_lz 3%, doChunkRequest 1–3%. The compiled loop is tight (load, manual bswap, table load, call_indirect, virt-time add/compare, flag checks); remaining ~2× vs native is call_indirect + handler cost. Further big gains need structural work (pre-decoded block cache / threaded dispatch / JIT).

## 24. Browser graphics pass — Dock magnification (2026-11-14)

**Workload (user's test):** Dock Magnification on, drag the pointer along the Dock. Bench: scratchpad `cdp/dock.sh <wasm-dir> <outname>` (headless Chrome, paced, `--cpu 7400`, `--env DPPC_POST_CURSOR=1`; enables magnification through the Dock menu, closed-loop `goto`/`sweepto` using the guest cursor position, 3 × 15 s sweeps, fps = distinct frames in canvas band y 450–530). Check the screenshots: runs with the cursor off the Dock or magnification off are invalid.

**Changes (all in place, backups in `backups/g4-pre-gfx-20261114/`):**
- `mmu_flush_all_tlbs` on ATI BAR 0 changes (also fixes a latent dangling rgn_desc in the TLB).
- ATI VRAM mapped as RAM aperture instead of MMIO (`DPPC_ATI_VRAM_MMIO=1` reverts). Native bench 24.95/25.19 s vs MMIO 26.12 s.
- Dirty-band tracking (videoctrl dirty_y0/y1), display_js.cpp partial-row conversion + partial blits; infinite-mac video/worker/ui partial copies.
- `ppcaltivec.cpp`: wasm SIMD128 for vsldoi, vperm, vpkshus, vpkshss, vmhaddshs (SAT flag included; checked equal to scalar on 200k random inputs). `DPPC_NO_VSIMD` builds scalar. Native unaffected (scalar fallback).
- `DPPC_POST_CURSOR` env (display_js.cpp): posts the guest cursor position to the page; test automation only.

**Verified:** display path ~0.3% of worker CPU during the sweep (not the bottleneck); worker CPU saturated (idleWait 0.5%) → Quartz software compositing in the guest is CPU-bound. Dock fps scalar 15.3–15.8 → SIMD 17.0–17.6 (**+11%**). AltiVec share 12.3% → ~4.5%.
**Hypothesis (untested):** further fps needs general interpreter speed (ppc_exec_inner ~48% self; MMU ~10%) — block cache / threaded dispatch / JIT. Remaining AltiVec candidates vslh/vsrah/lvsl are each <0.6%.

## 25. Interpreter speedups: block cache, inline MMU, inline hot ops (2026-11-14)
Backup of pre-change sources: `backups/g4-pre-blk-20261114/` (taken after the block cache, before MMU/inline work). Saved wasm builds in scratchpad: wasm-C (SIMD+blocks), wasm-D (+MMU inline), **wasm-E (+inline ops) — installed in infinite-mac**.
- **Block cache** (`ppcexec.cpp`, `ppc_exec_blocks`): pre-decoded blocks (≤32 instrs, within one page, end at unconditional control transfer/icbi/rfi/isync/sc). Keyed by host addr + FPU-table flag; validated by per-physical-page generation (icbi bumps the page, HID0[ICFI] bumps all) and first raw word. Time/events once per block. `DPPC_NO_BLOCKS=1` env → old loop (works via browser `--env`). Risk: relies on guest icbi after code writes; DMA/HLE writes to code not hooked (first-word check is a partial safety net).
- **Inline MMU fast path** (`ppcmmu.h`): TLBEntry/TLBFlags moved to header; `mmu_read_vmem`/`mmu_write_vmem` inline primary-DTLB hit for aligned access (write also needs PAGE_WRITABLE|PTE_SET_C), else `*_slow` in ppcmmu.cpp. Only when endian-mode support is compiled out (current builds).
- **Inline hot instructions** in block executor (`BLK_INLINE`, default on for Emscripten only): addi/li/addis/lis, ori/oris, rlwinm(Rc=0), cmpi/cmpli/cmp/cmpl, or(Rc=0), add(plain), lwz/lbz/lhz/stw/stb/sth (D-form), bc(AA=0,LK=0). Chosen only if the opcode table maps to that exact handler. Exec_flags tested after memory ops (device interrupts).

**Verified** (native = 200 s deterministic boot wall time; browser = wall time at guest 100 s; Dock = fps, 3×15 s sweeps, magnification confirmed in screenshots; all boots reach Finder):
| build | native | browser @100s | Dock fps |
|---|---|---|---|
| SIMD only (no blocks) | 24.85 | 47.50 | 17.2 |
| + block cache | 23.5 | 41.67 | 20.8 |
| + inline MMU | 22.0–22.1 | 38.44 | 23.9 |
| + inline ops (wasm only) | (24.6/23.8 when enabled natively → disabled) | 32.78 | 27.2 |
Native run-to-run noise is ~±0.7 s (same binary measured 22.9–23.5).
**Hypothesis:** next wins in wasm = more inline ops (bclr, mfspr/mtspr LR/CTR, lwzx/stwx, subf, and., rlwimi, lwzu/stwu) chosen from a fresh profile; long-term a wasm JIT on top of the block infrastructure.

## 26. Realtime default, adaptive polling, experimental wasm JIT (2026-11-14)
Saved wasm builds in scratchpad: wasm-G (realtime + adaptive polling, pre-JIT), **wasm-H (same + JIT compiled in but OFF by default) — installed in infinite-mac**.
- **Realtime is the default** in the browser (`infinite-mac/src/emulator/ui/config.ts`): guest time tracks wall time and the idle loop naps, so simple animations no longer run too fast. URL overrides: `dppc_paced=true` (old paced clock), `dppc_realtime=false` (deterministic, as fast as possible — used by bench.sh).
- **Adaptive realtime polling** + fix for the event countdown being lost across longjmp (exceptions).
- **Wasm JIT** (`cpu/ppc/ppcjit.inc`, included by `ppcexec.cpp` under `BLK_JIT`): each hot pre-decoded block becomes a small wasm module installed in the function table; GPR/CR/CTR in locals, inline ALU/cmp/rlwinm/load/store/bc, everything else calls back into the interpreter handler. **Off by default; enable with `--env DPPC_JIT=1`** (`DPPC_NO_JIT` still forces off). Tunables: `DPPC_JIT_HOT` (40), `DPPC_JIT_SLOTS` (8192), `DPPC_JIT_MAXCALLS` (1); debug: `DPPC_JIT_MASK/DUMP/VERIFY/TRACE/RAMDUMP`.
  - Bug found and fixed: at normal block end the JIT left `ppc_state.pc` stale; `ppc_exception_handler` computes SRR0 from it for EXT_INT/DECR, so an interrupt taken right after a JIT block returned to the wrong address (random crashes/hangs during boot). Now the pc is stored at block end unless the last op already did.
  - Content-keyed persistent cache (hash of ops + handlers): re-decoded blocks reattach to existing compiled code; chunked round-robin eviction. Compiles at guest 200 s: 1.1M → 24K–127K depending on settings.

**Verified** (deterministic browser boot, wall s at guest 100 s / 200 s, solo runs, all reach Finder, no panics):
| config | @100s | @200s | blocks compiled |
|---|---|---|---|
| interpreter (default, wasm-H) | 34.1 | 38.0 | 0 |
| JIT, MAXCALLS=0 (pure-inline blocks only), HOT=200 | 35.8 | 39.9 | 123 |
| JIT default (HOT=40, MAXCALLS=1) | 44.8 | 50.2 | 23903 |
| JIT, MAXCALLS=3, HOT=200 | 47.6 | 53.3 | 16301 |
| JIT, no call limit, HOT=40 | 52.4 | 59.0 | 126581 |
Realtime Dock sweep: 28.6 fps (wasm-G, interpreter). The Dock workload has NOT been measured with the JIT on.
**Conclusion (measured):** the more blocks are compiled, the slower the boot; the JIT as designed loses to the interpreter.
**Hypotheses (not measured):** cost is the wasm instance boundary (dispatcher → per-block module, and every non-inlined op calling back into the main module) plus per-module compile time; to pay off it needs much wider inline coverage (lwzx/stwx, andi., addic, subf, bclr/b/bl, mfspr/mtspr, rlwimi, lwzu/stwu) and many blocks per module with direct chaining.
**Open:** traced JIT runs intermittently diverged from the interpreter early (DBDMA status words at 0x100040+ written later, ROM IDE polling loop at fff03758) with identical registers/virtual time; cause not found. Plain JIT boots after the pc fix gave identical stats twice. Paced clock runs ahead; input/audio in the browser not yet confirmed by the user.

## 27. Region JIT now default, merged into main dingusppc/ (2026-11-14)
- Agent B's inline coverage + agent A's regions, merged by hand into `dingusppc/cpu/ppc/ppcexec.cpp` and `ppcjit.inc` (BLK_BITS 16). Served build = main `build-wasm` (boot to guest 100 s: 27.1 s, panics 0); native build compiles. Saved copies: wasm-J (this JIT), wasm-H (interpreter fallback). The `_jit/` agent copies were deleted after the merge.
- Verified: Dock 41.5/43.1/41.6 fps (interp 27-29); boot to guest 100/200 s 28.0/31.7 s (interp 34.1/38.0), desktop OK, panics 0; single-block verify mode 587M blocks, 0 mismatches (regions themselves not covered by verify).
- Defaults HOT=1000, MAXCALLS=64, REGION 16 blocks/400 insns. Env: DPPC_NO_JIT, DPPC_JIT_LINK (cross-region tail calls; measured no gain), DPPC_JIT_XSTATS (+DPPC_BENCH_SECS for periodic stats), DPPC_JIT_DUMP_PC=<hex>.
- Measured dead ends: forcing TurboFan (--no-liftoff) no gain; larger regions (48/1200) no gain; one-module-per-block was slow due to per-module overhead/code bloat, not call cost.
- Input fix (infinite-mac src/emulator/common/common.ts): queued mousedown+mouseup were coalesced into one "up" (lost clicks while guest naps); now one state change per button per sync. Left-click-as-right-click report from user not yet reproduced.

## 28. JIT tuning round 2 (2026-11-14, in progress)
- After a Mac restart: /private/tmp scratchpads (old bench scripts, wasm-H/wasm-J copies) were wiped. Benchmarks now live in `bench/` (README there): `bench/dock.sh <name> [args]`, `prof.py`, `dis.py`. Dev server: `.claude/launch.json` config "infinite-mac" (port 3127).
- Build container recreated (was --rm): `docker run -d --name dppc-wasm-build -v "<proj>/dingusppc:/dingusppc" --entrypoint sleep e9f42c01b8e4 infinity` (image buildqemu:latest; refer to it by id, the name lookup fails under OrbStack), then the incremental build `docker exec dppc-wasm-build bash -lc 'unset CFLAGS CXXFLAGS LDFLAGS; cd /dingusppc/build-wasm && make dingusppc -j12'`.
- JIT modules carry a wasm name section `r<guest pc>`, so CPU profiles show which guest region is hot. DPPC_JIT_DUMP_PC takes a comma list and dumps raw guest words.
- Dock profile (before this round): JIT code 8.8 s / 15 s, dispatcher+interpreter 2.8 s. Hottest code: an AltiVec scaling loop at 0x77196f04..f88 (vperm, vmhaddshs, vslh/vsrah, lvx/stvewx, ~1.5 s) and scalar pixel loops at 0x7717xxxx (lhax table lookups + rlwimi).
- Changes: TLB hit test folds the alignment check into the tag mask; MSR[VEC] tested once per block; per-lane vector shifts use one SIMD shift when all counts are equal; VRs cached in v128 locals (written back with the GPRs). Pre-round source backup: none (backups/jit-wip has the post-change copy).
- FIXED pixelated boot logo (bug since the JIT merge): gen_xstore byte-swapped the full 32-bit register for 16-bit stores (sthx/sthu/sthux) with bswap16(), which needs a zero-extended input -> bits 16-23 leaked into the stored halfword. Found by bisecting with DPPC_JIT_MASK2 using `bench/shots.sh` (logo frame at ~27 s; PNG size 60 KB clean vs 68 KB corrupted). Verify mode had not caught it.
- Round-2 vector changes measured: no gain yet (Dock 37-44 fps with the new bench/fps.js counter, 51 blits/s as before).
- Light calls (K_JLIGHT): FP arithmetic/compare/FPSCR handlers (primaries 59/63) and mftb are called without flushing the register cache (they never raise or touch GPRs; CR synced for compares / Rc forms). Inline: mfmsr, mfspr/mtspr of VRSAVE, SPRG0-3, SRR0/1, DSISR, DAR (with a PR check for supervisor ones), lwarx, stwcx. (K_JATOM). JIT region time on the Dock 8.05 -> 7.16 s per 15 s. DPPC_JIT_PROF now prints a histogram of executed callbacks by opcode; DPPC_JIT_XSTATS prints stats every 16M region entries plus block decodes by cause.
- Dock numbers at that point: ~13M region entries/s (70% leave via a cross-page branch), ~140K block re-decodes/s all from block-table collisions, ~1.3M failed region re-matches/s (jit_attach misfit), JIT slots full (8192) with eviction churn. Not fixed yet: 2-way block table, region map keyed by address, more slots.
- Display finding: Mac OS X programs VESA 800x600 @ 56.27 Hz, and the refresh task (VBL interrupt + host blit) ran at that rate, capping blits at 56/s; the window server paces Dock frames on VBL. Now: browser build runs the VBL at >= 120 Hz (DPPC_REFRESH_HZ overrides) and host screen updates are paced at ~60/s (DPPC_SCREEN_HZ). Dock: blits 52 -> 57-59/s, distinct Dock frames 44 -> 46-51/s, guest idle during the animation 16% -> ~0 (now fully CPU-bound).
- Bench: dock.sh uses an in-page fixed-rate sweep (HZ, STEP env; default 60 Hz), retries when the guest ignores the mouse (intermittent, cursor stuck at 15,15 from boot; cause unknown). infinite-mac common.ts: queued mousemoves now sum their deltas (only the first was kept).

## 29. 2026-11-15: iMac boots at 1024x768 from firmware (DDC fix + disk/NVRAM prefs)

Verified in the browser build (bench/out/final1024): firmware 1024x768@75 at ~7 s, kernel + desktop 1024x768@75 (74.82 Hz), no 800x600 stage. Guest now offers exactly the real iMac modes (800x600@95, 1024x768@75).
- Cause of the old 640x480 -> 800x600@56 "VGA Display" behaviour: the guest never managed to read the EDID.
  - `atirage.cpp` GP_IO: direction-only byte writes were ignored and pin readback overwrote the output latch; now `gpio_latch`, re-evaluated on level or direction writes, and the display is only clocked when driven pins change (`gpio_last_key`).
  - iMac wires DDC clock/data on GPIO 5/4 (reverse of DisplayID's sense1=SCL, sense2=SDA): `ddc_swap` when the path contains GrackleBondi.
  - Apple sense codes pull the DDC lines low: iMac now uses `mon_id 7` (machinebondi.cpp default and infinite-mac config.ts). `--mon_id` in dppc_args overrides.
- Firmware honours the EDID's preferred detailed timing (vm/data/edid-1024x768-95.txt gave 1024x768@95.1 in OF), but Mac OS X's ATI driver uses a fixed iMac list keyed on the EDID identity; a non-Apple EDID identity falls back to 640x480@67.
- Mac OS X startup mode: `com.apple.windowserver.plist` (/Library/Preferences and ~infinite/Library/Preferences/ByHost/...localhost.plist), entry for the Rage display with Mode 50 = 1024x768. Written by `vm/set-display-pref.py <mounted vol> 50` into `images/Mac OS X 10.1.5 HD.vm.dsk` (APFS clone; original image untouched), chunks/manifest refreshed with `vm/rechunk.py`. Kernel-stage mode comes from NVRAM var `ASVP=` written at guest shutdown: replayed into `infinite-mac/src/Data/iMac-G3-233-nvram.bin`.
- Backups: `backups/disk-1024/` (orig.dsk.json, iMac-G3-233-nvram.orig.bin), `backups/jit-wip/atirage.cpp.orig`.
- Side effects: desktop is now Millions (was Thousands) and 1024x768, so earlier Dock numbers are not comparable; `bench/dock.sh` coordinates (Dock at y=585) assume 800x600 and need updating. Native build not rebuilt. `bench/gui.sh` = boot + arbitrary driver commands.

## 30. 2026-11-15: VM packaged for 3d-web

- `vm/` holds this VM's config (`vm.json`), `build.sh` (wasm build + install), `prepare-disk.sh` (display pref + chunks for a fresh image; verified end to end), `snapshot.sh` (patches of the uncommitted dingusppc/infinite-mac changes + built wasm), and `README.md`.
- 3d-web: `src/emulator.ts` (`startVm()`, Infinite Mac `/embed` iframe, frames via postMessage, input API), enabled with `?vm`. Verified headless: desktop renders on the model's screen (bench/out/vm3d/s95.png). Pointer/keyboard mapping from the 3D screen is not wired.
- infinite-mac dev server now sends `Cross-Origin-Resource-Policy: cross-origin` so it can be framed.
- Disk image for the VM: `images/Mac OS X 10.1.5 HD.vm.dsk` (work-1024.dsk removed).

## 31. 2026-11-15: performance round 3 (JIT/dispatcher)

Metrics: `bench/boot.sh` (deterministic boot, host s at guest 100/200 s, ±0.3 s) and Dock sweep `idle=` (new `g_rt_idle_ns`, posted with DPPC_POST_CURSOR). The Dock sweep at 1024x768 is display-capped (~50 fps), fps is no longer a usable metric.
**Result (verified): boot 26.6/30.4 s -> 22.7/26.2 s (-15%); Dock sweep idle 39/24/27% -> 51/36/37% (about 16% less CPU for the same frames); Dock screenshots clean, no panics. Native build compiles (not run).**
Kept, in order of measured effect:
- `JIT_HOT` 1000 -> 8000: a region compile costs ~100-150 us all-in, boot 25.9 -> 23.4 s. (HOT 50/200/300 are much slower; 12000-25000 same as 8000.)
- Blocks without FP instructions are stored once for both MSR[FP] states (tag low bits: 0 = shared, 1/2 = FP on/off; `blk_tag_match`); regions likewise (`JitRegion::fp_sens`). Before, every block and region existed twice. Boot 23.0 -> 22.7 s, misfits 25M -> 7M.
- Block table 2-way (slot and slot^1), victim prefers uncompiled blocks.
- Unaligned in-page accesses take the fast path (JIT `tlb_hit_cond` and, wasm only, `MMU_FAST_HIT` in ppcmmu.h): tag compared with the page of the access's last byte.
- Primary ITLB hit inlined in the dispatcher (`BLK_TRANSLATE`).
- Same-page `bl` / `blr` stay inside a region (`g_jit_callret`, `DPPC_JIT_NO_CALLRET=1` disables): within noise on boot, same-page exits on the Dock 3.1M -> 2.4M per 16.7M entries.
Measured dead ends (reverted): per-region page cache in locals for memory accesses (generated code +15%, boot and Dock slower); 131072-entry block table (fewer collisions, no time gain, +28 MB); BLK_MAX 16; mixing the FP flag into the hash (worse).
Where time goes now (boot profile): dispatcher + block interpreter `ppc_exec_blocks` ~40%, compiled regions ~34%. ~70% of region exits are cross-page branches that return to the dispatcher (~14 ns each).
**Hypothesis (not built):** per-exit-site inline caches for cross-page links (cell = target pc/host/table index + epoch, epoch per MMU mode bumped on TLB changes, icbi on linked pages and slot eviction) could remove roughly half the dispatch cost, est. 6-10% overall; needs every translation-changing path hooked, so high risk. Smaller: shared slow-path exits to shrink generated code (~100 wasm bytes per guest instruction today).
Backups of intermediate sources: `backups/perf3/`.

## 32. 2026-11-15: performance round 4 (region links, lazy TLB context, multi-entry regions)

Metric: `bench/boot.sh` now reports emulator seconds (wall minus disk chunk downloads, which vary 0.5-3 s per run). Other scripts: `rtboot.sh`, `launch.sh`, `build.sh`, `tl.py` (bench/README.md).
**Verified (deterministic boot, emulator s at guest 100/200 s, quiet host): 21.9/25.1 -> 18.2/21.2 (-17%).** Under host load later the same builds measured 22.4-24.2 vs 20.1-21.6. Real-time boot CPU by 60 s: 29.2-29.8 -> 27.1-28.9 s (about -6%, noisy; much of a real-time boot is guest busy-waiting and idling that does not scale). IE launch CPU 6.7-7.1 -> 6.3-6.7 s. Dock sweep 54-55 fps with 38% idle (was 49-50 fps, 36%). Functional: real-time boot, Dock magnification, IE and System Preferences launch render correctly, no panics/JIT errors. Native build compiles; `testppc` reports 474 mismatches in instruction handlers this round did not touch (not checked against earlier state); disassembler tests pass. Not tested: Safari/iPhone, the 3D page by hand.
What changed, with measured effect on boot (emulator s at guest 100 s):
- **Region links** (ppcjit.inc `link_core`/`gen_link_helper`, ppcexec.cpp `g_jit_link_epoch`): each region exit has a cell {target pc, host of region start, table slot, epoch, pc of region start, member index}; a hit tail-calls the target region (wasm `return_call_indirect`), a miss returns to the dispatcher, which fills the cell. Indirect exits (blr/bctr) share a jump cache (8192 cells indexed by target pc). The check lives in a second function in every module (exits are ~25 bytes instead of ~125). Epoch: one per ITLB mode x MSR[FP]; all get new values when ITLB entries are dropped, a page generation is bumped, or JIT slots are evicted (`jit_link_invalidate`); `jit_link_select` on mode / FP change. Needs wasm tail calls (`jit_js_tailcalls`, auto-off otherwise); `DPPC_JIT_LINK=0` disables. Dispatcher entries from compiled code 466M -> 108M per boot. 21.9 -> ~21.0, and -> 19.3 with the next two items.
- **icbi only invalidates pages with decoded blocks** (`g_blk_pg_used`): 6.9M icbi per boot (one per cache line of loaded code) each bumped a generation and dropped all links.
- **Lazy TLB context** (ppcmmu.cpp `tlb_validate_ctx`): Mac OS X changes segment registers on every kernel entry/exit and each change flushed all page-translated entries of all modes (~570K ITLB flushes per boot, ~22M entries). Now each TLB (type x mode) remembers the SRs/SDR1 its entries were made with and drops only entries of segments that differ, when that mode is next used (mode switch or context sync). tlbie still flushes all page entries.
- **HLE address translation** (ppchle.cpp `hle_host_ptr`/`hle_code_ptr`): primary DTLB/ITLB fast path instead of mmu_translate_dbg + mmu_map_dma_mem per page. 19.2 -> 18.7.
- **Multi-entry regions** (`L_ENT`, `Blk::jit_off/jit_ent`, cache value k | member << 16): any member block can be the entry, so the dispatcher re-entering a loop at another block no longer compiles another copy (dup factor was 2.19). Compiled code per boot 22.0 -> 14.4 MB, regions 4468 -> 3329, same speed. `DPPC_JIT_NO_MULTI=1` disables.
- **Correctness fix (hole from round 3):** a region whose entry block has no FP instructions (shared tag) could contain FP member blocks and would then run them after the guest cleared MSR[FP]. `jit_plan` now takes FP blocks only under an FP-tagged entry.
Findings, not acted on:
- `JIT_HOT` stays 8000 (5000 same, 3000/4000 +1-2 s, 1000 +6 s). The hidden cost of a compile is V8's baseline tier: `--wasm-tiering-budget` 10x smaller gives 17.3 s, 10x larger 21.3 s. Not controllable from a page.
- Interpreted cold code is now most of the dispatcher: 131M block runs / 818M instructions per boot (~3.7 s of ~18).
- tlbie could flush only its congruence class; TLB refill time is already small (<0.1 s per 15 s), so no.
- ~8 s of a real-time boot is the guest idle in startup items (network, directory services): guest behaviour, would need image changes.
- Register writeback at every internal transition (dataflow over the region would avoid it): est. 2-3%.
Backups: `backups/perf4/` (sources before the round and before each step).
Measurement caveat (end of round 4): the final build measured 18.2 s on the quietest runs and 19.4-20.1 s later the same day against 22.2-22.3 s for `builds/base-io` (host load from the Claude app / WindowServer, load average 4-6). One late experiment (removing the early-out in `tlb_validate_ctx`) moved boot by ~1.8 s, far more than that function costs (~0.15 s per 15 s), so unrelated small code changes or host state can shift a build by about +-1 s. Treat single-step differences under ~1 s as unresolved; the before/after of the round (alternating A/B: -11% to -17%) holds.

## 33. 2026-11-15: native CLI launcher, fresh 10.1 disk, Rage Pro scaler (QuickTime video)

- `vm/run-native.sh` starts the native build with `--hd/--new-hd/--cd/--boot/--session` (NVRAM/PRAM per session in `vm/native/<session>/`). `vm/qcow2-to-raw.py` converts qcow2 (incl. zstd clusters) to raw.
- New disk `images/OS X 10.1.dsk` (32 GB sparse, converted from `OS X 10.1.qcow2`, 10.1.5, no user yet). Display pref mode 50 (1024x768) written to `/Library/Preferences/com.apple.windowserver.plist`; backup of the state before that: `images/OS X 10.1.pre-display.dsk`. A volume left dirty by a killed emulator needs `fsck_hfs -y` before macOS mounts it read-write (now in `prepare-disk.sh`). Not yet chunked for the browser VM (`rechunk.py` assumes the 4 GB manifest).
- Old 10.1.5 raw images deleted on request (zip of the original kept); `dingus-imac-run`/`dingus-g4-run` scripts no longer have their disk.
- QuickTime video showed only the first frame in Thousands: Mac OS X draws frames with the Rage Pro front-end scaler (DP_SRC frgd source 5, SCALE_* registers, source VYUY 4:2:2 in off-screen VRAM, e.g. 400x300 -> 800x600, X/Y_INC 0x8000 = 16.16 source step). Implemented as `ATIRage::scale_rect` (nearest neighbour, BT.601 video range; RGB555/565/8888 and VYUY/YVYU sources; 555/565/8888 destinations; no filtering, dithering, colour compare or right-to-left). Verified natively on the Setup Assistant intro movie (headless screenshots). Wasm rebuilt (`bench/builds/scaler`, installed, `vm/patches`), deterministic boot 18.7/21.9 s, same as round 4. Sources before the change: `backups/scaler/`.

## 34. 2026-11-15: QuickTime video in Millions (loop-level HLE)

- Symptom: in Millions (window server mode 50) the intro movie skipped, natively and in the browser. Mac OS X 10.1 uses the Rage Pro scaler only in Thousands; in Millions everything is software and the guest CPU was saturated (native ~16-17 picture changes/s, intervals 53/80/107 ms).
- Profile of the movie (real time, native): 87% of user instructions in two loops: QuickTime's scaled YUV 4:2:0 -> ARGB32 blitter (loop head 0254C920, two pixels per `bdnz` pass, ~50%) and the CoreGraphics compositor's opaque 4-pixel copy (head 77171094 -> 771718D0 -> 77172AA0 -> 77173298, ~38%).
- Fix: loop-level HLE. `blk_decode` tags a block whose words match a loop head (`Blk::hle`, `hle_loop_identify`); `ppc_exec_blocks` calls `hle_loop_run` for it before interpreting. `ppchle.cpp` (`loop_qt_movie`, `loop_cg_copy`) runs whole passes natively, leaves every register/CR field/stack slot as the guest would and returns the emulated instruction count (taken `bc` cost nothing: branch folding), limited so no event deadline is crossed. Anything not plain RAM, a page-straddling access or MSR[FP] off makes it leave the pass to the interpreter. Tagged blocks are kept out of JIT regions (`jit_plan`, `jit_attach`, hot counter).
- Switches: `DPPC_NO_HLE_LOOPS`, `DPPC_HLE_LOOPS=<mask>` (1 QuickTime, 2 compositor), `DPPC_HLE_VERIFY=1` with `--paced` (predicts one pass, lets the interpreter run it, compares registers, memory and instruction time).
- Verified: 39.98 M passes (both loops) and 20.97 M (compositor only) compared, 0 mismatches. Movie picture changes: native 30.0/s (was 16-17), browser 30.0/s (312+65 of 448 intervals at 33-34 ms, 36 at 50 ms). Browser deterministic boot bench on the new disk: 19.3-22.0 / 30.8-34.4 s vs 20.2-21.0 / 31.4-32.1 s for the previous build (noise).
- Also in: `hle_qt_yuvs_argb32` (call-level HLE of another QuickTime blitter, draws the Welcome screen side panel; bit-identical).
- Not done: native presentation still samples the 75 Hz guest refresh every second tick (26.7 ms), so 30 fps content alternates 27/53 ms intervals. All tracing/profiling code used for this is removed. Builds: `bench/builds/millions` (installed), previous `bench/builds/scaler`. Backups in `backups/scaler/` (`*.pre-loops`).

## 35. Sound in the 3D page

- Symptom: no sound at `http://localhost:5173/?vm`. The direct VM page (`:3127`) was fine: sound data reaches its audio worklet once the page has been clicked.
- Cause: the VM runs in a cross-origin iframe behind the canvas that never receives a gesture, so its `AudioContext` stays suspended, and the worker drops audio until the `audio-context-running` flag is set.
- Fix (both parts are needed, checked separately):
  1. `3d-web/src/emulator.ts`: `iframe.allow` includes `autoplay`; every `pointerdown`/`keydown` in the 3D page posts `emulator_audio_resume` to the frame (`vm.resumeAudio()`).
  2. Infinite Mac: new embed message `emulator_audio_resume` (`embed-types.ts`, `Mac.tsx`) → `Emulator.resumeAudio()` → `EmulatorAudio.resume()`; forwarded mouse-down/key-down also resume.
- Verified in headless Chrome with `--autoplay-policy=document-user-activation-required`: context suspended before a click, running after it; without `autoplay` in `allow` it stays suspended. Safari/iPhone not tested.
- `?vm_debug_audio` on the 3D page turns on the VM page's audio buffer logging. The Claude browser pane has no autoplay restriction, so it cannot reproduce this.

## 36. Power button start (3D page)

- The VM no longer starts on page load, and `?vm` is no longer needed. `3d-web/src/power.ts` (`initPower`) raycasts the meshes `Power | white push button` and `Power | printed standby symbol`; a click or tap (≤5 px movement, not hidden behind another part) calls `startVm` + `initCapture` from `main.ts`. The button sinks 1.2 mm while held. `window.imac.power.press()` does the same from the console.
- The button is low on the back-left of the base (world ≈ −0.110, 0.032, −0.074), about 1 cm across; it is on screen from a level view behind the machine.
- Because the frame is now created after a click, its `AudioContext` starts running at once, so the startup chime is audible (user confirmed by ear). Before, the VM auto-started with no gesture and the chime was dropped.
- `window.imac` now also exposes `camera`, `controls`, `power`.

## 37. Cleanup (2026-11-15)

Removed (user-approved), ~130 GB: `bench/` (scripts + 122 GB output), `dingus-imac-run/`, `dingus-g4-run/`, `qemu-ppc-spike/`, `qemu-wasm/`, `qemu-ppc-performance-plan.md`, `emsdk/` (the wasm build uses the `dppc-wasm-build` Docker container), `dingusppc-mihaip2/`, `backups/`, `dingusppc/build-{pgo,pgo2,pgogen,vis,lto,wasm-lto}`, `images/OS X 10.1.{test,pre-display}.dsk`, `vm/native/_vidtest/`, `infinite-mac/.wrangler/state/v3/observability` (dev-server logs). Earlier sections that mention these paths are history only.
Kept: `3d-web/`, `infinite-mac/`, `dingusppc/` (source, `build-wasm`, `build-native`), `vm/`, `images/OS X 10.1.dsk`, and the originals `OS X 10.1.qcow2` and `images/Mac.OS.X.10.1.5.HD.dsk.zip`.

## 38. 3d-web standalone (no Infinite Mac)

- 3d-web now runs the VM itself; the `/embed` iframe and the Infinite Mac dev server (3127) are no longer used. Verified with Infinite Mac stopped: boot to Setup Assistant, keyboard (arrow selects in list), mouse move + click, sound, and the production build (`vite build` + `vite preview`).
- Code: `src/vms.ts` (VM definitions; `IMAC_G3_OSX`), `src/vm/host.ts` (page side: SharedArrayBuffers for input/screen/sound, input queue, per-rAF dirty-row upload, AudioContext), `src/vm/worker.ts` (Emscripten module + `workerApi`: blit, didOpenVideo/Audio, audioBufferSize, enqueueAudio, acquire/releaseInputLock, getInputValue, sleep, disks.*), `src/vm/disk.ts` (chunked disk, sync XHR), `src/vm/audio-worklet.ts` (ring buffer -> linear resample), `src/vm/ring-buffer.ts` (own SPSC ring, no ringbuf.js), `src/vm/adb-keys.ts` (table from Infinite Mac, Apache-2.0). Old `src/emulator.ts` removed (copy in `backups/pre-standalone/`).
- Data: `3d-web/vms/imac-g3-osx-10.1/` (files/ ROM, ATI ROM, apm_all_drivers.bin, nvram.bin, pram.bin; disk/manifest.json + chunks/, 4168 chunks, 1.0 GB), served at `/vms/` by a plugin in `vite.config.ts`, not copied by `vite build`. Emulator: `3d-web/src/vm/emulators/dingusppc.{js,wasm}`.
- Chime: the AudioContext is created inside the power-button click and the "running" flag is set as soon as the worklet is up, before the guest opens sound (0.6 s). `?vm_debug_audio` logs played peaks: the chime measured at peak ~0.92 decaying over ~2.6 s (browser pane; not confirmed by ear).
- Bug found and fixed during the port: the guest re-opens its 1024x768 screen at ~20 s; the page frame must be fully re-copied from shared memory after `video_open` (dirty-row blits only cover changes).
- Scripts moved over: `vm/build.sh` installs into 3d-web; `vm/rechunk.py` writes `3d-web/vms/.../disk/` (and deletes chunks no longer listed); `vm/run-native.sh` takes the ROM from 3d-web; `vm/snapshot.sh` no longer diffs infinite-mac (`patches/infinite-mac.diff` kept as history); `vm/lan-proxy.mjs` proxies only a 3d-web dev server.
- `infinite-mac/` is untouched and unused (its working tree still has the earlier changes).

## 39. Power-button hint follows the model

- The top banner "Press the power button…" is gone. `3d-web/src/power-hint.ts` (`initPowerHint`, started/disposed by `power.ts`) draws an overlay each animation frame: label "Press to turn on" (plus "The power button is on the back" when it faces away) and a straight line from the button to the nearest point of the label.
- The label never overlays the model: it goes left of the model's on-screen outline (from ~3000 sampled vertices projected each frame, so the arm/display pose counts), level with the button; on narrow windows below the model, else above.
- Button in view (facing test > 0.12 and a throttled ray cast finds nothing in front): solid line + pulsing ring. Otherwise: dotted line ending in a dot at the button's projected position.
- An earlier version with an arrow curving round the base was rejected by the user (2026-11-15): keep the label off the iMac and the line straight from the button.
- The capture hint at the top ("Starting the Mac…", "Click the screen to use the Mac") is unchanged.

## 40. Camera framing; shutdown crash fixed; off state

- Camera (`3d-web/src/camera.ts`): the default view targets the vertical middle of the whole machine (`target.y = mCenter.y`), so space above and below is even. Distance unchanged.
- Shutdown crash (browser only): after Shut Down in the guest, `main()` returned 0, then Emscripten's exit handlers (`__funcs_on_exit`, EXIT_RUNTIME=1) trapped with `RuntimeError: function signature mismatch`. Cause: CLI11's `inline const std::string &escapedChars("...")` (and 3 siblings) are references bound to temporaries; clang registers the temporary's `~basic_string` (type (i32)->i32 on wasm, `this`-returning) directly with `__cxa_atexit`, which calls handlers as (i32)->(). Fixed by making them plain `const std::string` objects in `dingusppc/thirdparty/CLI11/CLI11.hpp`. Checked by disassembling the wasm (`wasm-dis` in the build container) and matching every `__cxa_atexit` handler's type: 4 bad before, 0 of 336 after.
- Off state: `startVm` takes `onExit`; `main.ts` then disposes the capture UI (`Capture.dispose()`, listeners via AbortController), blacks the screen (`clearScreen()` in screen.ts) and calls `power.off()`, which brings back the "Press to turn on" hint so the Mac can be switched on again. Verified in the browser: Shut Down from Setup Assistant (Cmd+Q dialog) -> "emulator exited (0)", black screen, hint back; pressing power again boots a fresh VM.
- `worker.ts` now logs the full error stack (with function names; the build has -g2).
- Backups before this change: `backups/pre-shutdown-fix/` (old wasm/js, CLI11.hpp, main.ts).

## 41. Config renamed to imac-g4-osx-10.1

- The VM is for the iMac G4 model, so its config is now `imac-g4-osx-10.1` (`IMAC_G4_OSX` in `3d-web/src/vms.ts`, name "iMac G4 (Mac OS X 10.1.5)"); data folder moved to `3d-web/vms/imac-g4-osx-10.1/`; vm/ scripts, README and vm.json updated. Hardware unchanged: DingusPPC's iMac G3 machine (G3 boot ROM, ATI Rage Pro) with a 7400 (G4) CPU. Verified booting under the new path.
- `imacg4.rom` (project root) is a Mac OS 9 "Mac OS ROM" file (CHRP-BOOT), not a boot ROM; DingusPPC rejects it. A real iMac G4 board (UniNorth, KeyLargo/OpenPIC, PMU, USB-only input, GeForce2 MX, 745x CPU) does not exist in DingusPPC; the user decided not to pursue it (2026-11-15).

## 42. iMac G3 + Mac OS 9 (in progress, 2026-11-15)

- Disk: `MacOS9.qcow2` (root) -> `images/Mac OS 9.dsk` (raw, 10 GB sparse; qemu-img from the `qemu-native-ppc` Docker image). APM with drivers; partition 9 = HFS wrapper "Macintosh HD" around HFS+. Guest says Mac OS 9.2.
- VM `imac-g3-os9` (`IMAC_G3_OS9` in `3d-web/src/vms.ts`): imacg3, 750 CPU, 128 MB, mon_id 7; files in `3d-web/vms/imac-g3-os9/files/` (G3 boot ROM, ATI ROM, apm_all_drivers, Infinite Mac's original iMac G3 NVRAM = `vm/data/iMac-G3-233-nvram-os9.bin`, PRAM); disk chunked with `vm/rechunk.py "images/Mac OS 9.dsk" imac-g3-os9 "Mac OS 9 HD"` (rechunk.py now takes a vm id; 1271 chunks, 318 MB). Not wired into the page yet (no machine switcher).
- Results (browser): our build on imacg3 boots to "Mac OS 9.2 / Starting Up…", shows one extension icon, then stalls (guest still running, no errors; native log shows only USB OHCI/SWIM3/Paddington DMA warnings). Shift-at-boot not seen by the guest. Beige G3 (pmg3dt, Power-Macintosh-G3.rom, as Infinite Mac uses for 9.1-9.2.2): "bus error" at "Welcome to Mac OS" before extensions, with both our build and Infinite Mac's stock build -> this 9.2 install does not run on the Beige G3. Stock build on imacg3 does not get past firmware. SheepShaver only runs up to Mac OS 9.0.4 (Infinite Mac uses it for 9.0.x only).

## 43. Mac OS 9.2.2 on the iMac G3 works; machine switcher (2026-11-15)

Verified in the browser: `?machine=g3` boots Mac OS 9.2.2 to the Finder in ~60 s (Apple System Profiler: iMac, PowerPC G3, 233 MHz, 256 MB); `?machine=g4` (default) still boots Mac OS X 10.1.5 to its Welcome assistant in ~90 s. Same wasm for both.

Emulator fixes (dingusppc, native + wasm rebuilt; old wasm in `backups/pre-dbdma-fix/`):
- `devices/common/dbdma.cpp`, CH_CTRL write: when RUN is set on a stopped channel, drop the command that was cut short (`cmd_in_progress = false; queue_len = 0`). Before, a restarted channel kept "transferring" the old INPUT command and never fetched the new program. Mac OS 9's serial driver (ESCC B rx) then looped forever on FLUSH waiting for xferStatus of its new command = the "Starting Up…" stall.
- `devices/video/atirage.cpp`: `DP_SET_GUI_ENGINE2` (MM 0_BE, 0x2F8) implemented (bit layout from the 3D RAGE LT PRO Register Reference, p. 5-56/57): sets DP_MIX, DP_SRC, DST/SRC/PAT/HOST_CNTL, DP_WRITE_MSK, DP_PIX_WIDTH, DST pitch (table or USR_DST_PITCH), SRC_OFF_PITCH, zeroes DST_Y_X, DST_HEIGHT_WIDTH, SRC_Y_X, CLR_CMP_CNTL. The OS 9 ATI driver sets up every fill through it; without it fills were rejected (menu bar and menus unpainted). `DP_SET_GUI_ENGINE` (0x2FC) only warns (not seen in use).
- Host-data rectangles now also at 15/16/32 bpp (bytes copied in arrival order, left-to-right only; `host_bpp`, `host_pix_byte` in atirage.h). OS 9 draws the menu bar this way.
- No ATI warnings left during an OS 9 boot (`-v WARNING`).

Page: `3d-web/src/machines.ts` = table of machines (model file, scale, screen mesh + normal, power-button part names, rig yes/no, VM) + switcher at the bottom (links, reloads with `?machine=`). `initScreen(root, renderer, meshName)` stretches the screen mesh's UVs to 0..1 (the G3 model keeps them in a corner of an atlas); `computeView(..., screenNormal)`; `initPower(model, partNames, ...)` collects the meshes of multi-material parts. G3 model is in cm (scale 0.01), no rig.

Test notes: native headless OS 9 check = clone the disk (`cp -c`), run with `DPPC_HEADLESS=1 SDL_VIDEODRIVER=dummy DPPC_SHOT=… DPPC_BENCH_SECS=120 --deterministic`. The same deterministic headless run of Mac OS X hangs at guest ~130 s in the sound drain (`drain_out_channel` never runs dry on a looping program when the channel is threaded); it does so with or without the dbdma fix, so it is a test-mode problem, not fixed. Never run with `-v INFO` unfiltered (9 GB log in minutes). Guest frame for inspection in the page: draw `window.imac.vm.frame` into a canvas. Mac OS 9 ignores small mouse deltas (use steps >= ~20 px when scripting).

Later the same day:
- G3 power button ignored real clicks: a frame drawn while it was held left `matrixWorld` sunk behind the bezel, so the release hit test missed. `sink()` in `power.ts` now calls `updateMatrixWorld(true)`.
- G3 picture ran past the edges of the CRT opening. `Machine.screenInset` (0.045 for the G3, 0 for the G4) = fraction of the screen mesh left black on each side: `initScreen(..., inset)` scales the UVs past 0..1 and the material's `onBeforeCompile` patch paints everything outside 0..1 black (smoothed edge). Checked with a test pattern: the whole 800x600 frame is visible.
- G3 rear shell: `frost.ts` swaps the exported material for a transmissive MeshPhysicalMaterial (Bondi colour, frost blur via a 24-tap disc instead of three's blocky mip lookup, separate `frost` vs surface `roughness`, clearcoat, faint procedural grain faded below pixel size). Note three scales transmission blur by `ior` (ior ~1 = no frost).
- "Half the iMac in shadow" on the G3: the shadow map is redrawn only when the arm pose changes, and the G3 has no arm, so it was never drawn (right half read an uninitialised shadow map; ground shadow missing). The redraw key now includes "model loaded". Not a normal-map/tangent problem (tested and reverted).
