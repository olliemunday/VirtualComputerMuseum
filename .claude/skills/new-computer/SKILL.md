---
name: new-computer
description: Add a new computer to the Virtual Computer Museum end to end - build its 3D model (3d-gather), optimise and export a GLB, set up its emulator (setup-emulator), then wire a scene into 3d-web. Use when the user says "add a new computer to the museum", "new machine for the Virtual Computer Museum", "add <machine> to the museum", or invokes /new-computer.
---

# new-computer

Add a machine (`$ARGUMENTS`, ask if empty) to the Virtual Computer Museum. You are the coordinator. Run these stages **in order**; do not skip ahead and do not start a stage before the previous one is accepted by the user.

1. **Scope** (you) → 2. **Model**: run the `3d-gather` skill → 3. **Optimise + export GLB** (added stage) → 4. **Emulator**: run the `setup-emulator` skill → 5. **Wire scene** (Opus 5.5, medium) → **Final report**.

Follow `CLAUDE.md` conventions. Temp files, logs and screenshots go in the session scratchpad, never the repo.

## 1. Scope (you)

Ask only what you cannot infer. Settle and write down, then reuse in every stage:
- **Machine**: exact make/model/variant/year, plus the OS or software to boot.
- **Id** (kebab-case, e.g. `compaq-deskpro-386`), **family** (as used in `src/machines.ts`), **category** folder under `models/` (aio, cases, desktops, game-consoles, handhelds, home-computers, mainframes, minicomputers, terminals, …).
- **Peripherals** in scope (monitor, keyboard, mouse, speakers). Check which existing GLBs in `3d-web/public/` can be reused.
- **Emulator**: whether a port already exists in `emulators/` (then skip stage 4's search and only add the VM/disk wiring, and say so).
- Whether the user must supply BIOS/ROMs/disks (never redistributed; stay local and gitignored).

**Create the model folder now:** `mkdir -p models/<category>/<id>/` (with `scripts/`, `reference/`, `textures/`). All modelling work is stored there, nothing outside it.

## 2. Model: run 3d-gather

Invoke the `3d-gather` skill with the machine as subject. Run it with `models/<category>/<id>/` as its working directory, in place of `./3d-gather/<subject-slug>/`. Its whole file layout goes inside that folder, mapped like this, and you must tell every subagent these paths:
- `brief.md`, `inventory.md`, `sources.md`, `REPORT.md`, `review.md`, `decisions.md`, `model-brief.md` → in the folder root.
- Downloaded refs → `reference/` (with `extracted/` and `images/` inside), SVG logos too.
- Blender file, `NOTES.md`, draft and final renders → the folder root and `renders/draft/`, `renders/final/`; build and export scripts → `scripts/`; baked textures → `textures/`; `credits.txt` for sources and licences → root.

Follow its process exactly, including its checkpoints (A, C, B), model choices for draft and finish, and its handoff. Honour the project's 3D bar: baked PBR textures, real holes, no near-coplanar faces; make only the changes asked. Do not move on until the user accepts the finished model.

**No baking, texture bake, UV-for-export, web optimisation or GLB export during stage 2.** The draft and finish agents keep materials procedural/vector in the `.blend` only, and you must tell them so in their briefs. All baking and export happen in stage 3, and only after the user has explicitly confirmed the model is 100% finished.

## 3. Optimise and export GLB (added after 3d-gather)

**Gate: do not start this stage (no baking, no optimisation, no GLB export) until the user has explicitly confirmed the model is finished.** If any bake or GLB appears earlier, delete it.

Spawn one Agent: `subagent_type: general-purpose`, `model: "opus"`, `effort: "medium"`. Brief it fully (it starts cold): the Blender file path in `models/<category>/<id>/`, `NOTES.md`, the id, and the target below. Inspect the scene first; work on a copy and keep the source `.blend` unchanged except for an optional saved `scripts/export.py`.

It must:
- **Optimise for the web**: sensible triangle count (aim for a few hundred K at most for a machine; far less for small parts), merge or drop hidden/internal geometry that is never seen, remove unused data, use instancing for repeated parts, bake materials to PBR textures at web sizes (power-of-two, no oversize maps, compress where it helps), keep the node names the scene wiring will need (screen mesh, power button, drives, ports), correct scale in metres, origin at the base centre, front facing +z, floor at y = 0.
- **Export `.glb`** (Blender glTF exporter, Draco/meshopt only if the loader in `3d-web/src` supports it; check how existing models are loaded) and copy it to `3d-web/public/<id>.glb`. Follow existing models' export script pattern (see other `models/*/*/scripts/`); save its export script as `models/<category>/<id>/scripts/export.py`.
- Write `3d-web/public/<id>-credits.txt` if any asset needs attribution.
- Run `3d-web/build.sh` so the `?v=` hash in `src/glb-versions.gen.ts` updates (otherwise the server serves the old model).
- Report: triangle count, texture sizes, file size, named nodes, and any problems.

Verify the GLB exists in `3d-web/public/` and show the user a render or screenshot of it. Do not render or verify more than asked. Ask the user to accept before stage 4.

> **Path note:** the user may say "3d-web/models". In this repo GLBs live in `3d-web/public/` (`3d-web/models/` no longer exists; sources live in root `models/`). Use `public/` and say so once.

## 4. Emulator: run setup-emulator

Invoke the `setup-emulator` skill for the machine's system (reuse an existing port if stage 1 found one). Follow its Steps 1-3 and final report exactly (Sonnet research → user picks → port → test). Stage 4 ends when its test report is in, or the user stops it. If the emulator cannot be made to work, say so plainly, then ask whether to wire the scene as a display-only exhibit (no VM), as the iPhone 4 is, or stop.

Setup-emulator's Step 1 includes a WASM/web feasibility verdict and a gate: if the chosen emulator is risky or not feasible, the user is asked whether to continue, pick another, or stop. Do not bypass it. If they stop, treat it like a failed emulator (display-only or stop, as above).

Note for setup-emulator Step 2: tell it the 3D scene wiring is handled by stage 5 here, so it should add only `src/vms.ts` and the `worker.ts` `EMULATORS` entry and leave `src/machines.ts` alone.

## 5. Wire the scene (Opus 5.5, medium effort)

Spawn one Agent: `subagent_type: general-purpose`, `model: "opus"`, `effort: "medium"`. It starts cold, so give it: the machine id/family/name/year/OS, the GLB path and its named nodes (from stage 3), the VM id and emulator (from stage 4, or "display only"), peripherals to reuse, what the test report said about video size, and the repo map from `CLAUDE.md`. Tell it to Grep/Read only ranges of big files (`src/main.ts`, `src/exhibits.ts`, `src/machines.ts`) and to copy the pattern of the closest existing machine (same family or emulator).

It must:
- **`src/machines.ts`**: add the machine entry: model, scale, screen mesh and its video aspect/resolution, power parts, peripherals/speakers if any, VM link, camera framing, and `floor: true` if the machine stands on the floor.
- **`src/vms.ts`**: confirm the `VmDefinition` links from the machine (do not redo the port).
- **`src/exhibits.ts`**: exhibit card text for the machine id (year, maker, specs, history, short and accurate; no invented facts, cite nothing it cannot back).
- Landing-page grid and machine switcher entries so it shows up (`?machine=<id>`), with a thumbnail path if the pattern needs one.
- **Docs**: add the machine to the `3d-web/README.md` file/machine tables and one line in the root `CLAUDE.md` Map only if the Map lists machines of that kind.
- **Verify**: run `3d-web/build.sh` to confirm it compiles; start the dev server with `preview_start` name `imac-3d`, open `?machine=<id>`, confirm the model loads at the right scale, the screen shows the VM, power works, and there are no console errors (`read_console_messages`, `preview_logs`). Take one screenshot as proof into the scratchpad.
- Report: files changed, what works, open problems.

## Final report

Give the user: machine id, model files (`models/<category>/<id>/`, `3d-web/public/<id>.glb`), emulator and test result, files wired, the screenshot, and remaining issues. Do not commit unless asked.
