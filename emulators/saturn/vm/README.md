# Ymir (Sega Saturn) for WebAssembly

[Ymir](https://github.com/StrikerX3/Ymir) (`external-sources/Ymir`, untouched) built for the browser and Node
with Emscripten 3.1.50. Core only: our own frontend, no SDL3/ImGui app.

## Layout

| Path | What |
| --- | --- |
| `vm/build-ymir-wasm.sh` | Entry point: `node` or `web`. Runs the Makefile in the `ymir-wasm-build` Docker container (from the `buildqemu` image, created if missing). Incremental. |
| `vm/Makefile` | Compiles `libs/ymir-core` + vendored fmt, xxHash, stb, libchdr into `build/obj/libymir.a`, then links `ymir.js/.wasm`. Replaces Ymir's CMake (that one compiles HLSL shaders, picks Vulkan/D3D12/Metal, needs CMake 3.28). |
| `vm/src/ymir_main.cpp` | Frontend. Headless Node host (benchmark, PPM dump) or web host (`-DYMIR_WEB_HOST`, `globalThis.workerApi`). |
| `vm/src/ymir_pch.hpp` | Forced include. Same headers as the core's CMake precompiled header (some sources rely on it). |
| `vm/build/` | Objects, header overlay, `node/` and `web/` outputs (gitignored). |
| `web/` | Standalone page: `index.html`, `main.js` (pickers, canvas, keys/gamepad), `worker.js` (workerApi, runs main), `audio-worklet.js`, `shared.js` (SAB layout), `server.mjs` (static server with COOP/COEP). `web/dist/` holds the installed build (gitignored). |

## Build

```sh
emulators/saturn/vm/build-ymir-wasm.sh node   # build/node/ymir.js (NODERAWFS)
emulators/saturn/vm/build-ymir-wasm.sh web    # build/web/ymir.{js,wasm} -> web/dist/ and 3d-web/src/vm/emulators/
```

The first build takes a few minutes under amd64 emulation (`JOBS=6` by default: more jobs risk an OOM kill on the template-heavy SH-2 and VDP sources).

How the build gets around Ymir's assumptions without editing it (`build/overlay/`, regenerated from the upstream headers by sed, placed first on the include path):
- `ymir/core/configuration.hpp`: `threadedVDP1/VDP2/Deinterlacer` default to `false`. Upstream defaults are `true`, and `Saturn()` starts `std::thread`s in its constructor before a frontend can change them. This build has no pthreads.
- `ymir/hw/sh2/sh2.hpp`: the debugger's breakpoint/watchpoint map sizes become `uint64`. `1 << 32` overflows wasm32's 32-bit `size_t`.
- `ymir/media/binary_reader/*.hpp`: `std::min<uintmax_t>` (`uintmax_t` and `size_t` differ on wasm32).
- `ymir/export.h`: CMake's generated export header, written empty.
- Defines: `YMIR_PLATFORM_HAS_{DIRECT3D,VULKAN,METAL}=0`, `Ymir_FF_HOST_CD_DRIVES=0`, devlog off, version `0.4.2-wasm`.
- `sem_timedwait` stub in `ymir_main.cpp` (missing from single-threaded musl; only reachable from the render threads).
- libchdr: `unity.c` plus `libchdr_codec_avhuff.c` (unity leaves it out).

Link: `-O3`, no pthreads, Emscripten default exceptions (a throw aborts), `INITIAL_MEMORY=256MB`, growth to 4 GB. The web build adds WORKERFS. Wasm is about 3.8 MB.

## Run

Node (the BIOS path is a host path):
```sh
cd emulators/saturn/vm/build/node
node ymir.js --bios=/path/to/sega_101.bin --ppm=/tmp/f.ppm --bup=/tmp/bup.bin game.cue 600
node ymir.js --bios=bench - 1200      # speed probe without a BIOS (see Perf)
```

Browser: start the `saturn-web` launch config (`node emulators/saturn/web/server.mjs 8091`), open http://localhost:8091/, pick the BIOS and the disc files (`.cue` with its `.bin`s, `.chd`, `.iso`, `.mds`+`.mdf`, `.ccd`+`.img`), then press Start. Start again restarts with the files currently picked.
- The worker mounts the disc files with WORKERFS, so nothing is copied up front. Non-CHD images are then read into wasm memory (`--preload`: WORKERFS can't be mmapped, so a 700 MB `.bin` costs 700 MB of heap). CHD is read compressed.
- Keys: arrows; Enter = Start; Z X C = A B C; A S D = X Y Z; Q W = L R. A standard-mapping gamepad also works.
- Audio: 44.1 kHz S16. The worker converts it to float and writes a SAB ring that an AudioWorklet plays.
- Pacing: the core runs on the worker's own thread. Emulated time comes from the audio clock, and the worker sleeps with `Atomics.wait`, which is why the page needs COOP/COEP.

Web host API (`ymir_main.cpp`, same calls as 3d-web's `src/vm/worker.ts`): `didOpenVideo`, `blit` (RGBA, changed rows only), `didOpenAudio`, `enqueueAudio` (big-endian S16), `sleep`, `consumeReset`, `reportSpeed`. Input comes from `getPadBits()` when the worker provides it (the standalone page does). Otherwise it uses the 3d-web input lock with PC scan codes.

## Status

- Core builds and links. With the stub IPL, Node runs 1200 frames without errors.
- The browser page loads and the wasm instantiates. With no BIOS it runs at 100% real time, opens video (320x224) and audio, mounts a test `.iso` through WORKERFS, and logs no console errors.
- 64-bit check (`WARN='-Wconstant-conversion -Wshift-count-overflow -Winteger-overflow -Wshorten-64-to-32'`, `OPT=-O0`, separate `OUT`): no constant, shift or overflow hits. The only wasm32-specific truncations are file offsets and sizes passed to `size_t` (binary readers, disc loaders, `hash.cpp`). Those matter only for single image files over 4 GB. The `sint64`→`int` truncations in the VDP renderer and SCSP happen on 64-bit hosts too.
- **No real Saturn BIOS on this machine.** Nothing is verified past the core's built-in do-nothing IPL: no BIOS boot, no game, no picture. Ymir has no HLE BIOS, so a real IPL ROM (`sega_101.bin`, `mpr-17933.bin`, ...) is required to see anything.

## Perf

Node 26, Apple Silicon, `-O3`, machine loaded by other work (load average about 7):
- `--bios=bench` (our own 10-instruction IPL, no Sega code, keeping the master SH-2 in a load/add/store loop on work RAM): **about 570 fps, roughly 9.5x real time** across three 1200-frame runs. Only one SH-2 is running, the 68K is idle and VDP1 draws nothing, so this is an upper bound, not game speed. Real games add the slave SH-2, the 68K, SCSP voices and VDP1/VDP2 rendering.
- Stub IPL (the SH-2 sleeps): about 1500 fps. Meaningless.

## Known gaps

- Real BIOS and games are untested (see Status).
- No save persistence in the browser. Internal backup RAM lives at `/bup-int.bin` in MEMFS and is lost on reload. SMPC settings (language, clock) are not kept either, so the BIOS asks for them on each boot.
- Single-threaded only. Threaded VDP and SCSP would need a pthreads build (plus the worker setup for it).
- No disc swap while running; press Start again instead. No cartridges (RAM/backup carts), no multitap, no analog pad.
- Big `.bin` images are copied into the heap, and wasm32 caps memory at 4 GB.
- Built into `3d-web/src/vm/emulators/`, but not wired into `vms.ts`, `worker.ts` `EMULATORS` or `machines.ts`.
- Scalar code only (`-msimd128` not tried). Ymir's SSE2/NEON paths are guarded by x86/ARM macros.
