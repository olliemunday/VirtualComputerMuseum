---
name: setup-emulator
description: Add a new emulator to the Virtual Computer Museum in three stages - find candidate emulators (performance first, WASM-portable), clone the chosen one to external-sources, port it to WASM/web and wire it into 3d-web, then benchmark and report. Use when the user says "set up an emulator for X", "add emulator for X", "port X emulator to wasm", or invokes /setup-emulator.
---

# setup-emulator

Add an emulator for a target machine/system (`$ARGUMENTS`, ask if empty). You are the coordinator. Do the work through subagents (Agent tool) with the models below. Do not do the research, porting or testing yourself.

Follow project conventions in `CLAUDE.md`: emulator folder `emulators/<name>/` with `vm/` build scripts and `vm/README.md`; third-party source in `external-sources/` (own git repo); build output installs into `3d-web/src/vm/emulators/`; wiring in `3d-web/src/vms.ts`, `src/vm/worker.ts` `EMULATORS` table, `src/machines.ts`. Use existing ports (`emulators/c64`, `emulators/pc`, `emulators/apple2`, `emulators/acorn`) as templates. Temp files/logs go in the session scratchpad, never the repo.

## Step 1 - Locate emulator (Sonnet 5.5, medium effort)

Spawn one Agent: `model: "sonnet"`, `effort: "medium"`, read-only research (web search + fetch + `Explore` of the repo). Brief it with the target system and these criteria, in priority order:

1. **Performance first**: fast on modest hardware, cycle-approximate or dynarec/JIT over cycle-exact when speed matters; realtime in a browser is the goal.
2. **Accuracy**: compatibility with real software/BIOS/OS for that system.
3. **WASM portability**: C/C++/Rust, permissive or at least compatible licence, few platform deps (SDL/OpenGL abstractable), no mandatory threads/JIT that cannot be mapped to wasm (or has a clean interpreter fallback), active upstream, existing wasm/emscripten ports to learn from (check Infinite Mac, Emscripten ports, em-dosbox, JSMESS/MAME, etc.).

It must return 2-5 candidates, each with: repo URL, language, licence, last activity, performance notes, accuracy notes, known wasm ports/prior art, porting risks (threads, JIT, GL, BIOS/ROM needs), and a recommendation. Also whether user must supply BIOS/ROMs/disk images (we do not redistribute them).

For each candidate it must also give a **WASM/web feasibility verdict** (`feasible` / `risky` / `not feasible`) with reasons, judged for a browser runtime: can it reach usable speed in wasm (interpreter or JIT-to-wasm, SIMD), memory limits (4 GB), threads and SharedArrayBuffer needs, blocking main loops, GL/GPU needs, host dependencies that cannot be abstracted, licence, and prior wasm ports. Estimate the expected speed against real hardware.

Then **ask the user which to use** with AskUserQuestion (one option per candidate, recommended first, short pros/cons and the feasibility verdict in descriptions). Do not proceed without an answer.

**Feasibility gate:** if the chosen candidate is `risky` or `not feasible` (or every candidate is), say so plainly with the main blockers and expected outcome, then ask the user with AskUserQuestion whether to **continue anyway** / **pick another candidate** / **stop**. Do not clone or port until they answer. If they stop, end the skill with a short report.

Once chosen, clone into `external-sources/<name>` (`git clone`, depth as sensible; record the commit hash). It is its own git repo: use `git -C`. Do not commit it to the root repo. Create `emulators/<name>/vm/README.md` stub noting upstream URL, commit, licence.

## Step 2 - Port to WASM/web (Sonnet 5.5, high effort, Opus 5.5 as advisor)

Spawn one Agent: `model: "sonnet"`, `effort: "high"`. Tell it to call the `advisor` tool (Opus 5.5 backed) before committing to a porting approach, when stuck or when changing approach, and before declaring done. Give it the repo map from CLAUDE.md, the chosen source path, and the template ports above.

Its job:
- Write `emulators/<name>/vm/build-<name>-wasm.sh` (Emscripten; `web` argument installs into `3d-web/src/vm/emulators/<name>.js` + wasm). Keep source changes as a patch file or small overlay, not a modified upstream tree where avoidable.
- Replace host layers with the Infinite Mac-style `workerApi` (blit, audio, input, disks, sleep). Frame blit into SharedArrayBuffer, audio via the existing worklet path, input from host. Main loop must yield (no blocking `while(1)`; use `emscripten_set_main_loop` or sleep via the worker API).
- Performance work as part of the port, not after: `-O3`, LTO, wasm SIMD where upstream has SIMD paths, avoid per-frame allocations, drop unused subsystems (GUI, netplay, debuggers), JIT/dynarec to wasm only if upstream design allows, else fast interpreter.
- Disk/ROM handling: chunked disks via `emulators/mac/vm/rechunk.py` conventions; user-supplied BIOS stays local and gitignored.
- Wire into 3d-web: `VmDefinition` in `src/vms.ts`, `EMULATORS` entry in `src/vm/worker.ts`; machine/screen wiring in `src/machines.ts` only if a model exists (otherwise leave a note). Files under `3d-web/vms/<id>/`.
- Build 3d-web with `3d-web/build.sh` (esbuild; no npm/Vite) to confirm it compiles.
- Update `emulators/<name>/vm/README.md` (build, run, status, known issues) and add a one-line entry to the Map in `CLAUDE.md` under emulators.

It reports: what builds, what boots, files changed, open problems.

## Step 3 - Test (Sonnet 5.5, medium effort)

Spawn one Agent: `model: "sonnet"`, `effort: "medium"`. Start the dev server with `preview_start` name `imac-3d` (never run servers via Bash), load the new VM in the built-in browser, and test:

- Boots to a usable state (screenshot as proof); no console/worker errors (`read_console_messages`, `preview_logs`).
- Video, audio, keyboard/mouse input work.
- Performance: boot time to a usable screen, sustained speed vs real hardware (emulated MHz or FPS, whichever the emulator exposes), frame time, CPU use. Use paired runs and note that the machine is shared and loaded by other work; report the load.
- Save logs/screenshots to the scratchpad.

It reports a short pass/fail table (boot, video, audio, input, speed vs target, stability), measured numbers, and the top remaining bottlenecks. State plainly whether setup succeeded. On failure, say what blocks it; offer another Step 2 round only if the user wants it.

## Final report

Give the user: chosen emulator and why, what was built and where, test results, remaining issues. Do not commit unless asked.
