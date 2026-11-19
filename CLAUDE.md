# Default reply style

Use Caveman mode by default in every chat on this project.

- Load the `caveman:caveman` skill at the start of each session and keep it on.
- Replies: short words, short sentences, no filler, no fluff praise.
- Code, commands, file paths, and error names stay normal.
- Turn it off only when the user says "stop caveman", "normal mode", "talk normal", or "drop caveman". Stay off until they turn it back on.

# Computeum

Virtual computer museum: 3D models of classic machines in a browser scene (`3d-web`) running real emulators built to wasm. Folder name `Virtual iMac` is historical.

## Map
- `3d-web/` main app: three.js scene, machines, exhibits, VM host/worker; Rust server in `server/`. README has a file-by-file layout.
- `mac-emulation/` DingusPPC Mac VMs (iMac G4 OS X 10.1.5, iMac G3 OS 9.2.2): `vm/` build, disk, patch scripts; `images/` disk images.
- `pc-emulation/` 86Box (wasm + JIT): `vm/` build/package scripts; `docs/` port plan + JIT design.
- `apple2-emulation/` AppleWin-rs (Apple //e), Rust → plain wasm32.
- `acorn-emulation/` Arculator (Acorn A3010, RISC OS 3.11).
- `amiga-emulation/` UAE (Amiga 500), Emscripten; backend for a future 3d-web machine.
- `c64-emulation/` VICE x64sc (C64) + xpet (PET 2001).
- `ps1-emulation/` SwanStation (PS1), libretro core + own frontend.
- `psp-emulation/` PPSSPP (PSP), IR interpreter + SoftGPU on pthreads.
- `dreamcast-emulation/` Flycast (Dreamcast), GLES3 on WebGL2; `Dreamcast/` = user BIOS/games, local.
- `gamecube-emulation/` packages prebuilt Dolphin (`external-sources/dolphin_web`) for 3d-web; nothing compiled.
- `pdp7-emulation/` hand-written JS PDP-7 running Unix v0 (TTY); copied into `3d-web/src/pdp7/`.
- `iphone4-web/` QEMU iPhone 4 (iOS 4.2.1) in browser, wasm64; builds `build-jit` (default), `build-tci` (fallback). Paused, see `PAUSED-*.md`.
- `devices/` iPhone 4 device images/snapshots for iphone4-web; `run-iphone4.sh`.
- `external-sources/` third-party trees we build from (each its own git repo).
- `blender-mcp-shared/` Blender MCP server package (multi-agent shared Blender).
- `brand/` logos.
- `backups/` pre-change snapshots (legacy; prefer git / `_archive-<date>/`).
- `temp/` downloads (IPSW etc.).
- `docs/` cross-cutting notes; `docs/archive/` old engineering logs (grep only).

## Dev servers (`.claude/launch.json`, use preview_start by name)
`imac-3d` 3d-web/run.sh dev :5173 (main) · `iphone4-web` :8090 · `pdp7-tty` :8092 · `vm-lan` mac-emulation/vm/lan-proxy.mjs :8443 (LAN HTTPS proxy to 3d-web) · `infinite-mac` :3127 (unused by 3d-web).

## 3d-web build
esbuild single binary (no npm, no Vite; three.js vendored in `vendor/`). `3d-web/build.sh` → `dist/` (also writes `src/glb-versions.gen.ts`). `3d-web/run.sh` builds + starts Rust `server/` (computeum-server); `run.sh dev` watches. Needs `brew install esbuild` + cargo.

## How emulators plug in
- `src/vms.ts`: `VmDefinition` per VM = `emulator` key + wasm (esbuild file loader import) + files/disks under `3d-web/vms/<id>/` (served at `/vms/`).
- `src/vm/worker.ts` `EMULATORS` table dynamic-imports `src/vm/emulators/<name>.js`; emulator calls `workerApi` (Infinite Mac-style: blit, audio, input, disks, sleep). `src/vm/host.ts` = page side (SharedArrayBuffers, audio worklet). Each `<platform>-emulation/vm/build-*-wasm.sh web` installs into `src/vm/emulators/`.
- `src/machines.ts`: each machine = 3D model + screen mesh + power parts + VM. `src/exhibits.ts` = placard/exhibit text keyed by machine id (no wiring).
- Exceptions: `snow` (Mac 128K) and `previous` (NeXT) are prebuilt Infinite Mac modules (no build script here). Outside the worker table: GameCube `src/gamecube.ts` (prebuilt Dolphin); PDP-7 own worker `src/pdp7/`; original iPhone `src/phone.ts` + `public/iphone/emu-worker.js` (from `external-sources/iphone-1-emulator`). iPhone 4 in 3d-web is display only; its emulator is `iphone4-web` (own server).

## Hidden files and how to reach them
Root `.ignore` hides from Grep/Glob (still readable/searchable by explicit path): `external-sources/`, `devices/`, `temp/`, `backups/`, `_archive-*/`, `docs/archive/`, `3d-web/{dist,vms,vendor,public/draco}/`, `3d-web/src/vm/emulators/`, `*.gen.ts`, `**/vm/build/`, `**/target/`, `iphone4-web/build-*/`, `mac-emulation/images/`, `blender-mcp-shared/blmcp/data/`, `3d-web/models/*/reference/`, `*.log`, `*.map`, `compile_commands.json`, `mac-emulation/vm/data/*.json`, `3d-web/public/gamecube/src/upstream-*`, `3d-web/public/iphone/dist/` (full list: root `.ignore`). To search one, pass its path (e.g. Grep path `external-sources/dingusppc`).
The root is a git repo for our own code only; `.gitignore` also hides binaries (`*.glb`, `*.wasm`, model textures/meshes, disk images) from Grep/Glob, so use `ls` to find them. `external-sources/*` are separate repos: always `git -C <repo>`.
Read is denied (`.claude/settings.json`) on `devices/`, `temp/`, `_archive-*/`, `3d-web/vms/**/chunks/`, `mac-emulation/images/`, `*.wasm`.

## Docs and file conventions
- Per-emulator details: `<platform>-emulation/vm/README.md` (gamecube, pdp7: top-level README). Mac boot history: `docs/mac-osx-boot-status.md`.
- Never Read big docs whole (`docs/archive/*`): grep, then Read a range.
- Large sources: `3d-web/src/main.ts` (~100 KB), `exhibits.ts` (~85 KB), `punch-card.ts`, `machines.ts` (~40-60 KB): grep, then Read ranges.
- Temp files, screenshots, logs: session scratchpad only, never repo or build dirs.
- Stale experiments → `_archive-<date>/`. No side-by-side copies (`file.js.r5`, `foo.orig`): git history instead.
