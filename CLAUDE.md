# Default reply style

Use Caveman mode by default in every chat on this project.

- Load the `caveman:caveman` skill at the start of each session and keep it on.
- Replies: short words, short sentences, no filler, no fluff praise.
- Code, commands, file paths, and error names stay normal.
- Turn it off only when the user says "stop caveman", "normal mode", "talk normal", or "drop caveman". Stay off until they turn it back on.

# Virtual Computer Museum

Virtual Computer Museum (old name Computeum, still used in code ids like `computeum-server`, `X-Computeum-Token`, `.cpkg` API, desktop userData folder): 3D models of classic machines in a browser scene (`3d-web`) running real emulators built to wasm. Folder name `Virtual iMac` is historical.

## Map
- `3d-web/` main app: three.js scene, machines, exhibits, VM host/worker; Rust server in `server/`. README has a file-by-file layout.
- `models/<category>/<name>/` Blender sources, scripts, credits per 3D model (computers, components, peripherals, game-consoles, mobile, software, scenes). Scripts copy built GLBs to `3d-web/public/`.
- `emulators/<name>/` one folder per emulator port; build scripts in `vm/`, per-emulator README in `vm/README.md` (gamecube, pdp7: top-level README). Build outputs install into `3d-web/src/vm/emulators/`.
  - `mac/` DingusPPC (iMac G4 OS X 10.1.5, iMac G3 OS 9.2.2); `images/` disk images; `vm/rechunk.py` chunks any VM disk for 3d-web.
  - `pc/` 86Box (wasm + JIT); `docs/` port plan + JIT design.
  - `pc-qemu/` QEMU 9.2.2 + qemu-3dfx (GL/Glide pass-through, native macOS) for XP / P4-era DX9 games via WineD3D; `vm/run-xp.sh`; not in 3d-web yet (README). `apple2/` AppleWin-rs (Rust → wasm32). `acorn/` Arculator (A3010). `amiga/` UAE (A500, not in 3d-web yet). `c64/` VICE x64sc + xpet (PET). `bbc/` jsbeeb BBC Micro Model B (JS, no wasm: bundled into one `bbc.js` that runs in the worker; user supplies the Acorn ROMs).
  - `trs80/` lkesteloot/trs80 TRS-80 Model I (TypeScript, no wasm: bundled into one `trs80.js` that runs in the worker; user supplies the Level II ROM in `3d-web/vms/trs-80/files/level2.rom`; `vm/README.md`).
  - `saturn/` Ymir (core only, own Makefile + header overlay; `web/` standalone page, launch `saturn-web`; not in 3d-web yet; needs user's BIOS).
  - `sgi/` IRIS SGI Indigo2 (Rust, wasm32-wasip1-threads, interpreter only; `vm/iris-wasm.patch` on `external-sources/iris`, `vm/src/sgi.js` own WASI/thread host; `sgi-indigo2` VM; needs user's PROM + IRIX disk in `3d-web/vms/sgi-indigo2/`; not on a machine yet).
  - `nes/` Nestopia UE core (C++ → wasm in Docker, own `vm/src` glue; `vm/README.md`; VM `nes` = `NES_GAME` in `vms.ts`, on machine `nintendo-nes`; needs user's ROM in `3d-web/vms/nes/files/game.nes`).
  - `snes/` snes9x2010 libretro core (C → wasm in Docker, own libretro frontend `vm/src/snes_web.c`; `vm/README.md`; VM `snes` = `SNES_GAME` in `vms.ts`, not on a machine yet; needs user's ROM in `3d-web/vms/snes/files/game.sfc`).
  - `genesis/` Genesis Plus GX libretro core (C → wasm in Docker, cartridge only: Mega Drive / Master System / Game Gear / SG-1000; own libretro frontend `vm/src/genesis_web.c`; `vm/README.md`; VM `genesis` = `GENESIS_GAME` in `vms.ts`, not on a machine yet; needs user's ROM in `3d-web/vms/genesis/files/game.md`).
  - `ps1/` SwanStation. `psp/` PPSSPP. `dreamcast/` Flycast; `Dreamcast/` = user BIOS/games, local only. `gamecube/` packages prebuilt Dolphin. `pdp7/` JS PDP-7 + Unix v0 core + tests (copied into `3d-web/src/pdp7/`, runs as the `pdp-7` machine in 3d-web).
  - iOS usermode emulator (ios-user, ios-web) moved to `/Volumes/Extreme Pro/Projects/Purplish` on 2026-11-28 (old copy: `archive/_archive-2026-11-28/ios-user`).
  - `iphone4/` QEMU iPhone 4 (iOS 4.2.1): `web/` browser harness (builds `build-jit` default, `build-tci` fallback; paused, see `PAUSED-*.md`), `devices/` device images + snapshots (`run-iphone4.sh`).
- `external-sources/` third-party trees we build from (each its own git repo).
- `tools/blender-mcp-shared/` Blender MCP server package (multi-agent shared Blender).
- `docs/` cross-cutting notes; `docs/archive/` old engineering logs (grep only). `brand/` logos. `temp/` downloads. `backups/` legacy snapshots (prefer git / `archive/<date>/`).

## Dev servers (`.claude/launch.json`, use preview_start by name)
`imac-3d` 3d-web/run.sh dev :5173 (main) · `iphone4-web` :8090 · `vm-lan` emulators/mac/vm/lan-proxy.mjs :8443 (LAN HTTPS proxy to 3d-web) · `infinite-mac` :3127 (unused by 3d-web) · `saturn-web` :8091 (standalone Ymir page) · `site-static` :8788 (serves `3d-web/site/`, the Cloudflare Pages build from `3d-web/deploy/build-site.py`).

## 3d-web build
esbuild single binary (no npm, no Vite; three.js vendored in `vendor/`). `3d-web/build.sh` → `dist/` (also writes `src/glb-versions.gen.ts`). `3d-web/run.sh` builds + starts Rust `server/` (computeum-server); `run.sh dev` watches. Needs `brew install esbuild` + cargo.

## How emulators plug in
- `src/vms.ts`: `VmDefinition` per VM = `emulator` key + wasm (esbuild file loader import) + files/disks under `3d-web/vms/<id>/` (served at `/vms/`).
- `src/vm/worker.ts` `EMULATORS` table dynamic-imports `src/vm/emulators/<name>.js`; emulator calls `workerApi` (Infinite Mac-style: blit, audio, input, disks, sleep). `src/vm/host.ts` = page side (SharedArrayBuffers, audio worklet). Each `emulators/<name>/vm/build-*-wasm.sh web` installs into `src/vm/emulators/`.
- `src/machines.ts`: each machine = 3D model + screen mesh + power parts + VM. `src/exhibits.ts` = exhibit card text keyed by machine id (no wiring).
- Exceptions: `snow` (Mac 128K) and `previous` (NeXT) are prebuilt Infinite Mac modules (no build script here). Outside the worker table: GameCube `src/gamecube.ts` (prebuilt Dolphin); PDP-7 own worker `src/pdp7/`; original iPhone `src/phone.ts` + `public/iphone/emu-worker.js` (from `external-sources/iphone-1-emulator`). iPhone 4 in 3d-web is display only; its emulator is `emulators/iphone4/web` (own server, launch name `iphone4-web`).

## Hidden files and how to reach them
Root `.ignore` hides from Grep/Glob (still readable/searchable by explicit path): `external-sources/`, `emulators/iphone4/devices/`, `temp/`, `backups/`, `archive/`, `docs/archive/`, `3d-web/{dist,vms,vendor,public/draco}/`, `3d-web/src/vm/emulators/`, `*.gen.ts`, `**/vm/build/`, `**/target/`, `emulators/iphone4/web/build-*/`, `emulators/mac/images/`, `tools/blender-mcp-shared/blmcp/data/`, `models/*/*/reference/`, `*.log`, `*.map`, `compile_commands.json`, `3d-web/public/gamecube/src/upstream-*`, `3d-web/public/iphone/dist/` (full list: root `.ignore`). To search one, pass its path (e.g. Grep path `external-sources/dingusppc`).
The root is a git repo for our own code only; `.gitignore` also hides binaries (`*.glb`, `*.wasm`, model textures/meshes, disk images) from Grep/Glob, so use `ls` to find them. `external-sources/*` are separate repos: always `git -C <repo>`.
Read is denied (`.claude/settings.json`) on `emulators/iphone4/devices/`, `temp/`, `archive/`, `3d-web/vms/**/chunks/`, `emulators/mac/images/`, `*.wasm`.

## Docs and file conventions
- Mac boot history: `docs/mac-osx-boot-status.md`.
- Never Read big docs whole (`docs/archive/*`): grep, then Read a range.
- Large sources: `3d-web/src/main.ts` (~100 KB), `exhibits.ts` (~85 KB), `punch-card.ts`, `machines.ts` (~40-60 KB): grep, then Read ranges.
- Temp files, screenshots, logs: session scratchpad only, never repo or build dirs.
- Stale experiments → `archive/<date>/`. No side-by-side copies (`file.js.r5`, `foo.orig`): git history instead.
