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
| `iphone4-web` | iPhone 4 in QEMU (`iphone4-web/server.mjs`) | 8090 |
| `pdp7-tty` | PDP-7 Unix on a TTY page (`pdp7-emulation/server.mjs`) | 8092 |
| `vm-lan` | HTTPS proxy to the 3d-web dev server for other devices on the LAN | 8443 |
| `infinite-mac` | Infinite Mac (not used by 3d-web) | 3127 |

## Layout

```
3d-web/              The museum: three.js scene, machines, exhibits, emulator worker; Rust server.
mac-emulation/       DingusPPC Macs (iMac G4 / Mac OS X 10.1.5, iMac G3 / Mac OS 9.2.2): vm/ scripts, images/ disks.
pc-emulation/        86Box with a wasm JIT (PCs); docs/ has the port plan and JIT design.
apple2-emulation/    AppleWin-rs (Apple //e), Rust to wasm.
acorn-emulation/     Arculator (Acorn A3010, RISC OS 3.11).
amiga-emulation/     UAE (Amiga 500).
c64-emulation/       VICE (Commodore 64, PET 2001).
ps1-emulation/       SwanStation (PlayStation).
psp-emulation/       PPSSPP (PSP).
dreamcast-emulation/ Flycast (Dreamcast).
gamecube-emulation/  Prebuilt Dolphin packaged for the GameCube.
pdp7-emulation/      A small JavaScript PDP-7 running the original Unix.
iphone4-web/         QEMU iPhone 4 (iOS 4.2.1) in the browser.
devices/             iPhone 4 device images and snapshots used by iphone4-web.
external-sources/    Third-party source trees we build from (each its own git repository).
blender-mcp-shared/  Blender MCP server that lets several agents share one Blender.
brand/               Logos.
docs/                Cross-cutting notes; docs/archive/ holds old engineering logs.
backups/, temp/      Pre-change snapshots; downloads.
```

Each emulator's build and status notes are in `<platform>-emulation/vm/README.md`.
