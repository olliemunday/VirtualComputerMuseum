# Computeum

A virtual computer museum: classic machines, from Macs to PCs, consoles and a PDP-7, modelled in 3D and running for real in the browser on emulators compiled to WebAssembly. (The folder is still called `Virtual iMac`.)

AI agents: start with [`CLAUDE.md`](CLAUDE.md).

## Run

```sh
brew install esbuild        # once; also needs Rust (cargo). No npm.
3d-web/run.sh               # build (esbuild → 3d-web/dist/) and serve with the Rust server at http://localhost:5173
3d-web/run.sh dev           # same, rebuilding on change
```

Dev servers are defined in `.claude/launch.json`:

| Name | What | Port |
| --- | --- | ---: |
| `imac-3d` | the 3D museum (`3d-web/run.sh dev`) | 5173 |
| `iphone4-web` | iPhone 4 in QEMU (`emulators/iphone4/web/server.mjs`) | 8090 |
| `pdp7-tty` | PDP-7 Unix on a TTY page (`emulators/pdp7/server.mjs`) | 8092 |
| `vm-lan` | HTTPS proxy to the 3d-web dev server for other devices on the LAN | 8443 |
| `infinite-mac` | Infinite Mac (not used by 3d-web) | 3127 |

## Layout

```
3d-web/              The museum: three.js scene, machines, exhibits, emulator worker; Rust server.
emulators/mac/       DingusPPC Macs (iMac G4 / Mac OS X 10.1.5, iMac G3 / Mac OS 9.2.2): vm/ scripts, images/ disks.
emulators/pc/        86Box with a wasm JIT (PCs); docs/ has the port plan and JIT design.
emulators/apple2/    AppleWin-rs (Apple //e), Rust to wasm.
emulators/acorn/     Arculator (Acorn A3010, RISC OS 3.11).
emulators/amiga/     UAE (Amiga 500).
emulators/c64/       VICE (Commodore 64, PET 2001).
emulators/ps1/       SwanStation (PlayStation).
emulators/psp/       PPSSPP (PSP).
emulators/dreamcast/ Flycast (Dreamcast).
emulators/gamecube/  Prebuilt Dolphin packaged for the GameCube.
emulators/pdp7/      A small JavaScript PDP-7 running the original Unix.
emulators/iphone4/   QEMU iPhone 4 (iOS 4.2.1): web/ browser harness, devices/ images + snapshots.
external-sources/    Third-party source trees we build from (each its own git repository).
tools/blender-mcp-shared/  Blender MCP server that lets several agents share one Blender.
brand/               Logos.
docs/                Cross-cutting notes; docs/archive/ holds old engineering logs.
backups/, temp/      Pre-change snapshots; downloads.
```

Each emulator's build and status notes are in `emulators/<name>/vm/README.md`.
