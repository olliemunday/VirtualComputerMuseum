# Flycast (Dreamcast) wasm: run logs, rounds 1-6 (2026-11-18/19)

Moved verbatim from `dreamcast-emulation/vm/README.md` on 2026-11-19. Current build/run/state: that README.

## Compiler flags (round 6, 2026-11-19; load averages 9 to 20)

Each trial was a separate core tree (`VARIANT=... FLAGS=... build-flycast-wasm.sh node`), with the flags on the
core, the frontend and the link. The benchmark was round 5's: Node, SA2, 4400 warm-up and 1200 timed runs (the
attract demo), three interleaved pairs, order alternating. The baseline is the round 5 build (`-O3`, wasm
exceptions, Emscripten 3.1.50 defaults: sign-ext and mutable-globals are already on).

| Variant | Timed runs, s (baseline in the same pairs) | Best / median vs baseline | Sound CRC | wasm | Result |
| --- | --- | --- | --- | --- | --- |
| `-msimd128 -mnontrapping-fptoint -mbulk-memory` (+ `-fno-math-errno`, which looks like the wasm default already: the compiler arguments carry no `-fmath-errno`) | 4.167, 4.288, 4.117 (4.351, 4.216, 4.207) | best 4.117 vs 4.207 (-2 %), median 4.167 vs 4.216 (-1 %) | **differs** (8259f0ca, baseline c2092a04) | 5.97 MB (+1.5 %) | not kept: within noise, and the game's sound output changes (likely float-to-int conversions saturating instead of trapping-style results under `-mnontrapping-fptoint`; not isolated) |
| `-flto` (core + frontend + link) | 4.066, 4.143, 4.164 (4.122, 4.167, 4.090) | best 4.066 vs 4.090 (-0.6 %), median 4.143 vs 4.122 (+0.5 %) | identical | 5.38 MB (-9 %) | not kept: no speed gain, and its configure and link take much longer (LTO system libraries); wasm exceptions work with it (SH4 exceptions are thrown in normal play and the run finished) |
| `-fno-rtti` | not built | | | | skipped: it only saves size, `core/input/gamepad_device.h` uses `dynamic_cast` in a template, and checking it would take a full rebuild |
| `-msign-ext` | | | | | already the default in 3.1.50 |

So no flag is kept: the build script's default `FLAGS` stays empty. The web build was relinked and reinstalled
with the script changes (its host code is unchanged; the CRC is headless-only); the browser was not re-run, so
round 5's browser numbers stand.
What costs time is the interpreter's work per instruction, which these flags don't touch. A recompiler is the
next real step (design note below).

## Verified, round 5: CPU (2026-11-19; the Mac was heavily loaded: load averages 9 to 57)

**Benchmark:** unpaced Node, null renderer, SA2 from cold through the BIOS, 4400 warm-up runs then 1200 timed runs
(the attract-demo range of round 3), interleaved A/B runs. Every variant produced exactly the same emulated output
(17.617 s of game time, 1186 new frames), so none of the changes alters what the game does.

| Change | A (before) | B (after) | Load (1 min) | Kept |
| --- | --- | --- | --- | --- |
| Flag check: web and node use the same core objects (`-O3 -DNDEBUG`, CMake Release) and the same link flags (no ASSERTIONS, SAFE_HEAP or profiling) | | | | nothing to fix |
| Inline memory fast path | best 4.635 s (380 %); others 4.692 s, 5.638 s, 8.37 s | best 4.438 s (397 %); others 4.464 s, 6.46 s, 7.45 s | 17 to 38 | yes, about 4 % |
| Idle-loop skip (on top of the fast path) | 4.641 s (380 %), 5.239 s (336 %) | 4.268 s (413 %), 4.566 s (386 %) | 9 to 13 | yes, 8 to 13 % |

The load made single runs vary by up to 2x; the pairs were run back to back and B was faster in each pair except
one with a load spike. The profile after the fast path still shows `Sh4Interpreter::Run` at 58 % self time: V8
inlines wasm calls, so the fetch/decode/dispatch loop, cycle counting and small handlers all land in it, and it
can't be split further this way. A temporary PC histogram showed SA2 spending about 43 % of its instructions in one
19-instruction loop at 0x8C12CB98 (it waits for a RAM counter and calls an empty callback each pass); the idle skip
catches it only part of the time (the loop's registers don't always repeat exactly).

**The browser vs Node gap (step 1) was mostly a measurement error.** A browser run with the null renderer
(`?vm_args=--profile --no-gl`) needed 2 to 7 ms per run in the attract range, close to Node (3.9 ms). The 12 ms
"per frame" with the GLES renderer was per `retro_run`, and with the real renderer the attract demo presents only
every 2.4 vblanks. Per emulated vblank the cost is about 5 ms (below). Fixed by pacing by emulated time (see Decisions).

**Browser, final build** (`?machine=dreamcast&debug&vm_args=--profile`, pane hidden, load 15 to 25), ms per
emulated vblank (16.7 ms of game time):

| Phase | Core (emulation + renderer) | of it GL calls | Hand-over (bitmap) | Spare | Vblanks per run |
| --- | --- | --- | --- | --- | --- |
| Title | 2.9 to 3.7 | 0.1 to 0.2 | 0.04 to 0.1 | 12.8 to 13.7 | 1.0 |
| Attract demo (City Escape) | 5.6 to 6.0 | 0.1 | 0.01 | 10.7 to 11.1 | 2.3 to 2.5 |

Speed 100 % in every window, now measured by emulated time. Screenshot of the attract demo with the final build:
`build/browser_sa2_round5_attract.jpg`. The HLE test VM still works (`test-web.mjs build/test-pattern.elf 120`:
120 frames, speed 100). Not re-checked in the browser this round: the pad input and the PS1 (no shared 3d-web
code changed in round 5).

**Not done in round 5** (tried in round 6, see Compiler flags): `-msimd128 -mnontrapping-fptoint -mbulk-memory`, `-flto` and `-fno-rtti` were not tried (each needs
a full core rebuild, 10+ minutes in the emulated x86 container, and the time box went to the gap and the
interpreter). AICA (6.9 %): `enable_dsp` is already disabled by the frontend (`FC_DSP=enabled` turns it on); the
ARM7 runs as the interpreter in the scheduler's AICA step. No other libretro option makes it cheaper without
changing sound, so it was left alone.

**SH4-to-wasm recompiler, design note (not started).** Translate each SH4 basic block (from its PC to the next
branch plus delay slot) into a wasm function: registers as loads and stores on `Sh4Context` (or locals with spills
at block exits), memory through the inline fast path, a cycle count per block, and exits back to a dispatcher that
looks blocks up by PC. Blocks are batched into small modules (`new WebAssembly.Module` + `Instance` sharing the
emulator's memory and table) every N new blocks, because compiling one module per block is too slow. It needs: a
block cache keyed by PC with invalidation when code is written (no mprotect on wasm, so either check the
write path against a code-page bitmap, or hash blocks), FPU/FPSCR mode handling (precision/size bits fixed per
block), the delay slots and exceptions (SH4 exceptions are C++ throws today), and a JS bridge for compiling, as
the wasm can't emit code itself. Flycast's existing decoder (`core/hw/sh4/dyna/decoder.cpp`, shil IR) could feed
it: shil ops map to wasm opcodes almost one to one. Expected gain: the interpreter's per-instruction fetch, decode,
indirect call and cycle bookkeeping go away. Interpreter-to-JIT gains in other wasm emulators are 3 to 10x on the
CPU part, so 2 to 4x on the whole core here, with AICA and the renderer unchanged. Effort: weeks, not a time box.

## Verified, round 4: browser speed in 3D (2026-11-18; load averages 3 to 6 during these runs)

All in the Claude app's browser pane, which was **hidden** the whole time (the tool reports it; it can't be shown
from this session). The worker kept full speed, but the page's `requestAnimationFrame` ran at about 1 Hz while
hidden (counted: 4 in 3.5 s), so the main thread's frame rate here says nothing about a visible page.

**Time split before the change** (readback path, `--profile`; renderer share measured once with a temporary timer
around `Renderer::Process` + `Render` in the core, since removed). ms per emulated frame, 16.7 ms budget:

| | Title / logo (typ.) | Attract demo, City Escape |
| --- | --- | --- |
| SH4/ARM7/AICA emulation | 4.0 to 4.9 | 11.7 to 12.3 |
| Renderer CPU (Process + Render, incl. its GL calls) | 0.05 to 0.08 | 0.4 to 0.5 |
| WebGL calls (all, CPU side) | 0.07 to 0.09 | 0.2 |
| `glFinish` | 0.00 (a flush in Chrome: the GPU wait shows up in `glReadPixels`) | 0.00 |
| `glReadPixels` + flip | 1.4 to 2.0 | 1.4 to 1.9, **8.7 and 11.2** in one run (GPU stall) |
| Diff + blit to the page | 0.10 | 0.04 to 0.08 |
| Main thread per page frame: texture upload / scene render (CPU) | 0.07 / about 0.3 to 0.5 | same |

Speeds with the readback, attract demo: 100 % (load 4.7), 100 % (load 3), and 89 % then **69 %** in the run with the
GPU stalls; round 3 saw 81 % at load 10 to 14.

**After** (bitmap path, two runs, load 3 to 4): hand-over **0.01 to 0.03 ms** per frame (was 1.4 to 11), diff/blit
0.00, main-thread draw of the bitmap 0.014 ms per page frame. Attract demo **100 %** in both runs with 3.5 to 4.5 ms
per frame to spare (readback runs: 2.2 to 2.5 ms); title 100 % with 11.5 to 12.5 ms spare (readback: about 10).
Picture correct (orientation, colours): `build/browser_sa2_bitmap_profile.jpg`, and the final build without
`--profile` in the attract demo at 100 %: `build/browser_sa2_attract_bitmap.jpg`. PS1 (OpenBIOS, blit path)
still renders after the host.ts change: `build/browser_ps1_smoke_after_bitmap.jpg`. `test-web.mjs` (stub host, no
`presentBitmap`) still runs on the fallback.

**What's left is the CPU:** the attract demo needs 12 to 13 ms of the 16.7 ms for emulation alone. That's 3x what
Node needs for the same frames (4.1 ms, round 3, null renderer). The renderer can't explain it (0.5 ms). Not
explained yet: possibly the hidden pane's worker running at background priority (efficiency cores), to be checked on
a visible window before blaming the build. Under load or in heavier scenes the CPU is the limit, so the next step
is the SH4 RAM fast path or a recompiler (see Next step).

## Verified, round 3 (2026-11-18, Apple M4 Pro, shared with other work; load averages given per run)

- **Real BIOS in Node** (`build/bios-run`, no content, 600 frames, load 16.5): boots, 305.5 fps (510.6 % of real
  time), 22007 audio frames per emulated second.
- **Real BIOS in the browser** (`?machine=dreamcast&vm=dreamcast-bios&debug`): "BIOS in use: dc_boot.bin",
  renderer GLES3/WebGL2, first frame 1.2 s; the swirl logo, then the BIOS menu (Play / File / Music / Settings) on the
  TV at speed 100 %: `build/browser_bios_logo.jpg`, `build/browser_bios_menu.jpg`.
- **SA2 from cue/bin, Node:** the redump CUE (3 tracks, `REM SINGLE-DENSITY` / `HIGH-DENSITY` areas) loads; game ID
  MK-5111750 ("USA region not supported. Using Europe instead"); it boots through the real BIOS.
- **SA2 in the browser** (default VM, `?machine=dreamcast`): the three tracks open as read-only plain-file disks,
  first frame 0.9 s after main(); "Memory card not ready" (no VMU), the Sega logo, the intro (3D, space colony),
  the attract demo (City Escape, 3D), the title screen: `build/browser_sa2_memcard.jpg`, `browser_sa2_attract.jpg`,
  `browser_sa2_title.jpg`. Speed shown: 100 % during boot and title, **81 %** in the attract demo at one reading
  (load average 10 to 14). (The page's frame counter counts frames drawn by the page, so it is lower than 60/s.)
- **Pad input reaches the game** (after the host.ts fix): Enter at the title screen gives SA2's "Not enough free
  blocks available" memory-card notice, a second Enter the main menu ("Single player mode"):
  `build/browser_sa2_after_start.jpg`, `build/browser_sa2_main_menu.jpg`.
- **Unpaced Node speed, SA2** (null renderer, so no GL cost; the phase is by frame count from a cold start, matched to
  the browser's timings, so "logo"/"title" are approximate; two runs each):

  | Phase (warm-up + timed frames) | Run 1 | Run 2 | Load averages (1 min) |
  | --- | --- | --- | --- |
  | logo (2100 + 300) | 416.1 fps, 694 % | 556.8 fps, 929 % | 4.9 / 9.5 |
  | title (3000 + 600) | 396.7 fps, 662 % | 562.1 fps, 938 % | 6.4 / 9.7 |
  | attract demo (4400 + 1200) | 240.2 fps, 401 % | 246.4 fps, 411 % | 10.5 / 8.6 |

  The attract demo (real gameplay: 1186 new frames of 1200, 38809 audio frames per emulated second) is the heavy case,
  about 4x real time with no renderer.
- **Profile** (`EXTRA_LDFLAGS=--profiling-funcs` node build, `node --cpu-prof`, the attract run above: 5600 frames,
  16.3 s sampled, 236 fps in the timed part). Self time: `Sh4Interpreter::Run` 57.6 % (the fetch/decode loop, with
  the memory accesses inlined into it), `aica::AicaUpdate` 7.4 %, `Sh4Interpreter::ExecuteDelayslot` 7.1 %, then the
  SH4 opcode handlers (`i0110_nnnn_mmmm_0010` mov.l @Rm 3.5 %, `i1101_nnnn_iiii_iiii` mov.l @(disp,PC) 3.5 %, and many
  under 2 %), `sh4_sched_tick` 0.6 %. Together the SH4 interpreter is about 85 %. The normal node build was relinked
  afterwards. Profile: `build/prof-sa2/*.cpuprofile`.
- In the browser the attract demo was at 81 % while Node runs the same at about 400 % without a renderer, so in the
  browser the GL side (the GLES3 renderer on WebGL2 plus the `glReadPixels` readback and blit each frame) and the
  shared machine's load cost more than the CPU emulation at that moment. Not measured separately.

## Verified, rounds 1 and 2 (2026-11-18, load average about 7.5; Node 26; the Claude app's built-in browser)

- The core (510 ninja steps) builds in `flycast-wasm-build`; `node`, `web` and `websmoke` link. Web `flycast.wasm`
  is 5.9 MB, `flycast.js` 189 KB. Installed into `3d-web/src/vm/emulators/`; `3d-web/build.sh` builds with it.
- **Node** (`node build/node/flycast.js build/test-pattern.elf 1200`, 60 warm-up frames, null renderer, unpaced):
  reios boots the ELF and every `retro_run` produces a frame (1200 of 1200), with 44101 audio frames per emulated
  second. Two runs: **266.2 and 269.9 fps, 445 % and 451 % of real time** (59.83 Hz). This is the SH4/ARM7
  interpreters plus scheduler on a tiny program with no TA/rendering work and the DSP off: not a game workload.
- **test-web.mjs** (websmoke, 300 frames): 300 frames presented, `didOpenAudio(44100, 16, 2)`, 884584 audio bytes,
  `reportSpeed` 100 every second, 295 sleeps (3.8 s of 5.1 s wall: paced), the Enter press/release handed over.
  No blits (no WebGL in Node), as expected.
- **Browser** (http://localhost:5173/?machine=dreamcast&debug, power button): WebGL2 in the worker, GLES renderer
  up ("OpenGL ES 3.0 (WebGL 2.0 (OpenGL ES 3.0 Chromium))"), first frame 0.1 s after main(), screen 640x480,
  sound 44100 Hz, and the test pattern (diagonal colour gradient) on the Panasonic TV: `build/browser_test_pattern.jpg`,
  `build/browser_test_pattern_debug.jpg`. The page reports **speed 100 %** (paced; it ran 30 s). So the GL readback
  path (FBO, `glReadPixels`, blit) works. After clicking the screen, Enter, Z, X, A, S, Q, W and the arrows caused
  no console errors (the test program ignores the pad, so their effect is not observable). The power button switches
  it off again.

