# Mac OS X / Mac OS 9 in the browser: status digest

Digest of the engineering notes kept 2026-11-13 to 2026-11-15. Full notes (116 KB, ~1150 lines):
`docs/archive/context-2026-11.md`. **Grep it, never Read it whole**; the index below gives line numbers for
`Read` with offset/limit. Its older sections use pre-2026-11-16 paths (`vm/` = `emulators/mac/vm/`,
`images/` = `emulators/mac/images/`, `dingusppc/` = `external-sources/dingusppc/`,
`infinite-mac/` = `external-sources/infinite-mac/`). Many paths it names (`qemu-ppc-spike/`, `bench/`,
`dingus-*-run/`, old `backups/`) were deleted in its section 37.

**Live reference for the Mac VMs: `emulators/mac/vm/README.md`.** The notes end on 2026-11-15; anything
later is in that README and in the code.

## Historical: the QEMU track (notes' "START HERE", sections 0-18) - superseded

The notes open with a "START HERE" for QEMU-ppc compiled to wasm (`qemu-ppc-spike`, `htdocs/`). That track
reached the Finder (~300-420 s boot) after two key fixes: `-sSTACK_SIZE=8MB` (the vCPU thread overflowed
Emscripten's 64 KiB default stack, §0) and `-M mac99,via=cuda` (`via=pmu-adb` never attached KeyLargoATA, §17).
It was abandoned for DingusPPC (§19 on), which was ~3x faster in the browser, and its tree was deleted (§37).
Do not follow its "Next steps".

## Current state (sections 19-43)

- **Emulator:** DingusPPC (`external-sources/dingusppc`, branch `g4` off joevt/master, uncommitted changes;
  patches snapshotted by `emulators/mac/vm/snapshot.sh`). Machine `imacg3` (G3 boot ROM, ATI Rage Pro) with
  `--cpu 7400` (G4/AltiVec) for Mac OS X; a real iMac G4 board is not in DingusPPC and was not pursued (§41).
- **3d-web runs it standalone** (§38): no Infinite Mac iframe; `src/vms.ts`, `src/vm/host.ts`,
  `src/vm/worker.ts`, `src/vm/disk.ts` (chunked disk). Data in `3d-web/vms/<id>/`. The `infinite-mac` dev
  server is unused by 3d-web.
- **VMs:** `imac-g4-osx-10.1` (Mac OS X 10.1.5, default, Welcome assistant in ~90 s) and `imac-g3-os9`
  (Mac OS 9.2.2, 750 CPU, Finder in ~60 s, §43). Same wasm for both.
- **Build:** wasm built in Docker container `dppc-wasm-build` (emcc 3.1.50; unset CFLAGS/CXXFLAGS/LDFLAGS;
  LTO broken) - see §22 and §28; `emulators/mac/vm/build.sh` installs into 3d-web. Disks chunked with
  `emulators/mac/vm/rechunk.py <image> <vm-id> <name>`.
- **CPU path:** pre-decoded block cache + inline MMU fast path + inline hot ops (§25), then a region JIT
  (one wasm module per hot region, §27) with region links via wasm tail calls, lazy TLB context and
  multi-entry regions (§32). JIT_HOT 8000. Deterministic boot to guest 100 s: ~18-22 s emulator time.
- **HLE:** BootX/kernel/libSystem string and memory routines (§20-21); loop-level HLE for QuickTime's YUV
  blitter and the CoreGraphics compositor so movies run at 30 fps in Millions (§34).
- **Realtime** is the default clock in the browser (§26); `--paced`, `--deterministic` for benches.
- **Display:** EDID/DDC fixed so the iMac boots at 1024x768@75 from firmware (§29); Rage Pro front-end
  scaler for QuickTime in Thousands (§33); VBL >= 120 Hz, screen updates ~60/s (§28).
- **Sound:** AudioContext created inside the power-button click so the chime plays (§36, §38).
- **Fixed emulator bugs worth knowing:** DBDMA lost timer and restart-on-RUN (§21, §43), TimerManager
  thread safety (§20), MESH reset/arbitration livelock (§21), CLI11 atexit signature-mismatch on shutdown
  (§40), ATI `DP_SET_GUI_ENGINE2` for OS 9 (§43), JIT 16-bit store byte-swap (§28).

## Debug knobs (env, pass in the browser via `--env NAME=VALUE`)

`DPPC_NO_JIT`, `DPPC_JIT_HOT/SLOTS/MAXCALLS`, `DPPC_JIT_LINK=0`, `DPPC_JIT_NO_MULTI=1`,
`DPPC_JIT_NO_CALLRET=1`, `DPPC_JIT_XSTATS`, `DPPC_JIT_PROF`, `DPPC_JIT_DUMP_PC=<hex,...>`, `DPPC_NO_BLOCKS=1`,
`DPPC_NO_HLE=1`, `DPPC_NO_HLE_LOOPS`, `DPPC_HLE_VERIFY=1` (with `--paced`), `DPPC_BENCH_SECS`,
`DPPC_PCPROF=1`, `DPPC_REFRESH_HZ`, `DPPC_SCREEN_HZ`, `DPPC_POST_CURSOR=1`, `DPPC_ATI_VRAM_MMIO=1`.
Native headless: `DPPC_HEADLESS=1 SDL_VIDEODRIVER=dummy DPPC_SHOT=... DPPC_SHOT_SECS=...`.

## Open items as of 2026-11-15

- Deterministic headless Mac OS X run hangs at guest ~130 s in the sound drain (test-mode only, §43).
- `testppc` reports 474 handler mismatches (pre-existing, not investigated, §32).
- Probable upstream MESH bug: `exception &= EXC_ARB_LOST` should likely be `&= ~...` (§21).
- Measured dead ends - don't retry: PGO, LTO, per-block JIT modules, larger regions, forcing TurboFan,
  per-region page cache, 131072-entry block table (§20, §27, §31).
- Host load shifts single benchmarks by ~1 s; use paired A/B runs (§32).

## Section index of the full notes (`## ` headings; line numbers in `docs/archive/context-2026-11.md`)

| Line | Section |
| ---: | --- |
| 8 | START HERE: current status and next steps (2026-11-13, QEMU track) |
| 45 | 0. AppleADBKeyboard "freeze" resolved - vCPU thread stack overflow |
| 63 | 1. Goal and constraints |
| 76 | 2. Architecture that is intentionally retained |
| 94 | 3. Verified boot state at time of handoff |
| 123 | 4. Synchronous IDE prefetch |
| 155 | 5. Current active diagnostics |
| 207 | 6. BootX diagnostic patching |
| 234 | 7. OpenBIOS timing workaround |
| 251 | 8. Important source/build locations |
| 286 | 9. Build commands |
| 328 | 10. Smoke-test workflow |
| 357 | 11. Current exact runtime configuration |
| 383 | 12. Current blocker (historical) |
| 502 | 13. Next step (historical) |
| 589 | 14. Things not to revisit without new evidence |
| 603 | 15. Cautions / cleanup checklist |
| 625 | 16. Post-handoff verified state - the kernel runs |
| 678 | 17. Desktop reached - `via=cuda` unblocks the root device |
| 763 | 18. Framebuffer on the page + input plumbing |
| 835 | 19. DingusPPC G4 track - 10.1.5 boots to login on an emulated MPC7400 |
| 853 | 20. DingusPPC performance + stability pass |
| 880 | 21. Generalized HLE + realtime stability round 2 |
| 898 | 22. DingusPPC browser port |
| 917 | 23. Browser performance pass |
| 934 | 24. Browser graphics pass - Dock magnification |
| 948 | 25. Interpreter speedups: block cache, inline MMU, inline hot ops |
| 964 | 26. Realtime default, adaptive polling, experimental wasm JIT |
| 985 | 27. Region JIT now default |
| 992 | 28. JIT tuning round 2 |
| 1005 | 29. iMac boots at 1024x768 from firmware (DDC fix + disk/NVRAM prefs) |
| 1017 | 30. VM packaged for 3d-web |
| 1024 | 31. Performance round 3 (JIT/dispatcher) |
| 1040 | 32. Performance round 4 (region links, lazy TLB context, multi-entry regions) |
| 1060 | 33. Native CLI launcher, fresh 10.1 disk, Rage Pro scaler |
| 1067 | 34. QuickTime video in Millions (loop-level HLE) |
| 1077 | 35. Sound in the 3D page |
| 1087 | 36. Power button start (3D page) |
| 1094 | 37. Cleanup (deleted paths) |
| 1099 | 38. 3d-web standalone (no Infinite Mac) |
| 1109 | 39. Power-button hint follows the model |
| 1117 | 40. Camera framing; shutdown crash fixed; off state |
| 1125 | 41. Config renamed to imac-g4-osx-10.1 |
| 1130 | 42. iMac G3 + Mac OS 9 (in progress) |
| 1136 | 43. Mac OS 9.2.2 on the iMac G3 works; machine switcher |
