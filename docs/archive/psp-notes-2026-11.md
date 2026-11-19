# PPSSPP (PSP) wasm: results, benchmarks and profiles (2026-11-18)

Moved verbatim from `psp-emulation/vm/README.md` on 2026-11-19 (three excerpts). Current build/run/state: that README.

## Results (verified 2026-11-18, Node 26 on Apple Silicon, before the Performance work)

- wasm 10.99 MB (web), js 157 KB.
- pspautotests: `cpu/cpu_alu`, `threads/semaphores/semaphores` and `misc/testgp` match `.expected` exactly.
  `cpu/fpu/fpu` has 3 differing lines, all from FPU rounding and flush-to-zero modes, which wasm can't set
  (see MIPS.cpp below). `gpu/simple/simple` differs in 8 lines (not looked into).
- Speed (headless, SoftGPU, `--warmup=60`, 600 frames; this was really the plain interpreter, see Performance):
  - `demos/cube.pbp`: 1569 % of real time
  - `demos/nehetutorial10.pbp`: 1018 %
  - `demos/3dstudio.prx`: 154 %
  - `cpu_alu.prx` is a CPU-bound test that never waits for vsync. It ran at 64 %, which is about the raw
    interpreter throughput (of the plain interpreter, as it turned out).
- Frames: `build/node_cube.png` (headless, cube demo) and `build/websmoke_nogame.png` (the "no game" card).
- websmoke (`node test-web.mjs 300`): 480x270 video, 298 blits, audio 44100 Hz 16-bit stereo, `reportSpeed`
  100 % throughout, input lock hand-overs work. `--disk` reads the content through `workerApi.disks` and the
  frontend's VFS (11 reads).
- In the app (Claude's built-in browser): at http://localhost:5173/?machine=sony-psp, clicking the PSP's HOME
  button boots the cube demo, and the spinning textured cube shows on the PSP's screen. No console errors.
  Screenshot: `build/browser_psp_cube.png`.

## Performance (2026-11-18, Node 26, Apple M-series, headless, unpaced)

`bench.sh` runs each workload 3 times with the Node build and prints the median % of real time. The Node
frontend never paces (it calls `retro_run()` back to back) and frameskip is off, so these are throughput
numbers. `xmb` needs a NAND installed outside the project (see the script). No commercial games were
available: the XMB and the pspautotests demos stand in for them, and games will sit somewhere between
3dstudio (CPU-bound) and the XMB (SoftGPU-bound).

| Workload | Before | + IR interpreter + SoftGPU SIMD | + nontrapping-fptoint, bulk-memory (now) |
| --- | ---: | ---: | ---: |
| XMB boot, 0-10 s | 129 % | 158 % | 171 % |
| XMB menu idle, 10-40 s | 120 % | 147 % | 152 % (runs vary 120-175) |
| XMB navigation, 40-55 s (`--press`) | 166 % | 189 % | 228 % |
| `demos/3dstudio.prx` | 142 % | 528 % | 524 % |
| `tests/cpu/cpu_alu` (exits after 1 frame: mostly IR compile) | 32.5 % | 38.7 % | 41.9 % |
| `demos/spharm.elf` (CPU-bound) | 99 % | 289 % | 293 % |
| `demos/nehetutorial10.pbp` | 975 % | 1171 % | 1133 % |
| `demos/cube.pbp` | 1479 % | 1600 % | 1654 % |

`minifire.pbp` was dropped from the bench: it's a packed demo that runs garbage under PPSSPP (endless
unknown syscalls), with either CPU core. The XMB menu-idle stretch varies a lot between identical runs.

Kept changes:

1. **The IR interpreter** (`libretro/libretro.cpp`). Upstream's `check_variables` ignored `ppsspp_cpu_core` on
   Emscripten and forced `CPUCore::INTERPRETER`, so every earlier "IR JIT" number was really the plain
   interpreter (the profile showed `MIPSInt::*` and `RunUntilDowncountZeroFast`, no `IRInterpret`). The option
   now applies, and `SYSPROP_CAN_JIT` is false on Emscripten, so "JIT" falls back to the IR interpreter.
   Gain: 3dstudio 157 → 528 % (3.4x), spharm 96 → 289 % (3.0x), XMB +10-15 % (it is SoftGPU-bound).
   `--cpu=Interpreter` still selects the old core. The results of 120 pspautotests (`cpu`, `gpu`, `threads`,
   `misc`) are identical with both cores.
2. **SoftGPU SSE paths on wasm** (`GPU/Software/{Rasterizer,Lighting,TransformUnit}.cpp`). `ppsspp_config.h`
   makes Emscripten "32-bit x86", and 16 SSE fast paths were off on x86-32 because MSVC there can't pass
   `__m128` by value (interpolation, lighting, the depth and fog paths). On wasm `__m128` is a `v128` value,
   so they're on now (`!PPSSPP_ARCH(X86) || defined(__EMSCRIPTEN__)`). Gain (plain interpreter, so the GPU
   part shows): 3dstudio 142 → 157 % (+10 %), XMB boot 129 → 141 %, nehe10 975 → 1013 %, cube +2 %.
   `Common/Math/CrossSIMD.h` and the samplers already took the SSE path.
3. **`-mnontrapping-fptoint -mbulk-memory`** (`libretro/Makefile` `EMSCRIPTEN_WASM_FEATURES`, and the link and
   frontend in `build-ppsspp-wasm.sh`). Float-to-int conversions without the range checks Emscripten wraps
   around each one, and `memory.copy`/`memory.fill` for memcpy/memset. Gain: XMB navigation +20 %, boot +8 %,
   cube +3 %, cpu_alu +8 %; 3dstudio and spharm flat, nehe10 -3 %. Every browser with wasm SIMD has both.
   Needs a clean core build (`CLEAN=1`) when changed.

wasm size: web 10,988,592 → 10,953,965 bytes (-35 KB); node 10,986,213 → 10,950,520.

In the app (built-in browser, web build installed, `3d-web/build.sh`): the kept XMB boots from HOME and the
D-pad moves the cursor (Game > Network); the cube demo spins; no console errors.

Correctness (`check.sh`, unchanged from before): `cpu_alu`, `threads/semaphores/semaphores`, `misc/testgp`
match `.expected`; `cpu/fpu/fpu` 6 diff lines (3 values), `gpu/simple/simple` 8 diff lines.

Not tried for lack of time (estimates only): `-flto` (needs a full rebuild plus a slow LTO link under amd64
emulation; typically a few % in a code base of many small inline-heavy files), `-sMALLOC=mimalloc`/`emmalloc`
(malloc is under 1 % of samples in every profile, so no measurable gain), `-fno-rtti`/`-fno-exceptions`
(size, not speed; exceptions are already not caught).


## (From "Threads": benchmark, correctness and in-app check)

Benchmark: `bench.sh`, median of 3, Node 26, Apple Silicon with 12 cores (8 performance + 4 efficiency), unpaced:
`BIN=$PWD/build/node-mt/ppsspp.js ARGS=--threads=N bench.sh ...`. The machine was not idle (3dstudio's
single-threaded median was 310 % in one pass and 527 % in another, spharm 294 % vs 222 %), so treat the CPU-bound
rows as noise; the XMB and the GPU-heavy demos moved far beyond it.

| Workload | Single | 1 thread | 2 threads | 4 threads (default) | 6 threads |
| --- | ---: | ---: | ---: | ---: | ---: |
| XMB boot, 0-10 s | 153 % | 170 % | 318 % | 371 % | 414 % |
| XMB menu idle, 10-40 s | 137 % | 168 % | 315 % | 393 % | 433 % |
| XMB navigation, 40-55 s | 209 % | 209 % | 395 % | 476 % | 499 % |
| `demos/3dstudio.prx` | 310-527 % | 507 % | 457 % | 512 % | 515 % |
| `demos/spharm.elf` | 222-294 % | 287 % | 299 % | 308 % | 342 % |
| `demos/nehetutorial10.pbp` | 1156 % | 1123 % | 1842 % | 2199 % | 2783 % |
| `demos/cube.pbp` | 1673 % | 1608 % | 2703 % | 3103 % | 4412 % |

XMB 2.3-2.9x with 4 threads (the Amdahl estimate was about 2x), 6 threads another 5-12 %. One thread barely helps
(the emulator's thread mostly waits for it at the sync points). CPU-bound workloads unchanged. 4 is the default
because in the browser the page's own thread (the 3D scene), the audio worklet and the emulator's thread also need
cores; on this 12-core machine 6 would also fit. The page paces to 100 %, so the browser's headroom was not
measured; Node uses the same wasm and V8 threads (worker_threads vs Web Workers), so the scaling should carry over
on a similar host, minus whatever the page itself takes (estimate, not measured).

Correctness: `check.sh` with the threaded build (4 and 6 threads) gives the same as single-threaded (`cpu_alu`,
`semaphores`, `testgp` exact; `fpu` 6 diff lines, `gpu/simple` 8). Frames: 3dstudio and nehetutorial10 after 300
frames are pixel-identical single vs 2 and 4 threads. XMB shots at 55 s are identical; at 10 s and 40 s they differ
in the clock (as two single-threaded runs do) and, at 40 s, in the background wave (max 15 levels per channel),
which animates by host time and so depends on how fast the run went.

In the app (built-in browser): the threaded build loads ("loading 8 thread workers", "8 thread workers ready"),
the kept XMB runs at 100 % and the D-pad moves its cursor, the cube demo spins, no console errors. `?vm_st=1`
loads `ppsspp-st` (no thread workers) and runs the XMB too. The PS1 VM (OpenBIOS) still boots. The websmoke-mt
build passes `test-web.mjs` (300 frames, 298 blits, speed 100 %).

### Profile (`--profiling-funcs`, `node --cpu-prof`, self time)

XMB (40 s from boot, current core):

| Share | Where |
| ---: | --- |
| 71 % | SoftGPU rasterizer and samplers |
| 16 % | SoftGPU vertex work: spline/bezier tessellation (`GESplineEval4` 8 %, `Tessellate`), transform, lighting |
| 8 % | CPU (`IRInterpret`) |
| 1 % | frontend (`video_cb`, frame conversion) |
| <1 % each | HLE, audio/SAS, IR compile, malloc |

Top functions: `SampleLinearLevel4LanesT<8888, linear>` 14.9 %, `DrawStagedSpans` 12.3 %,
`SampleLinearLevel4LanesT<8888, swizzled>` 12.1 %, `DrawTriangleSlice` 9.0 %, `IRInterpret` 8.3 %,
`GESplineEval4` 8.2 %, `DrawSpanPixels<8888, blend>` 5.1 %, `SampleLinearLevel4LanesT<CLUT8>` 3.9 %,
`DrawSpanPixels` (other blend) 2.7 %, `SampleLinearQuadT` 2.6 %, `PreparePositionRange` 2.2 %, `ComputePlane` 2.0 %.

3dstudio (current core): `IRInterpret` 85 %, SoftGPU 7 % (`SampleNearest`, `DrawSprite`, `ClearRectangle`),
frontend 3 % (`video_cb`, `ConvertBGRA8888ToRGBA8888`), the rest under 1 % each.

Before the IR change, 3dstudio was 87 % plain interpreter (`RunUntilDowncountZeroFast` 57 %, `Int_ITypeMem`
10 %), and the XMB 29 % interpreter / 64 % SoftGPU.

The guest memory path was already cheap: `AddressSpace::ReadUnchecked_*` is `base + (addr & 0x0FFFFFFF)` (masked
memory), and block lookup is one load from the block shadow, so there was nothing to gain there.

