# GameCube (Dolphin) for 3d-web

Dolphin's browser port, `external-sources/dolphin_web` (prebuilt WebAssembly core plus its JS engine), running
on the GameCube's TV in the 3D scene. Nothing is compiled here: the core comes prebuilt in dolphin_web's `web/`
(its C++ is in the separate `dolphin_emscripten` repo, which isn't checked out here).

| Path | What it is |
| --- | --- |
| `web/embed.html`, `web/embed.js` | A page with no UI that runs dolphin_web's `EmulatorHost` unchanged, plus audio, gamepad, forwarded keys and disc loading (File, or a URL streamed once into OPFS). It exposes `window.dolphinEmbed`. |
| `package.sh` | Checks the runtime against its own manifest (`backend-runtime.json` hashes), copies the engine and the embed page into `3d-web/public/gamecube/`, and checks that every module the page imports is there. |
| `3d-web/src/gamecube.ts` | `GameCubeConfig`, the iframe runner, the disc picker and keyboard capture. |
| `3d-web/src/machines.ts` | The `gamecube` machine entry. It only appears when `public/nintendo-gamecube.glb` exists. |

```sh
emulators/gamecube/package.sh     # after any update of external-sources/dolphin_web
```

## How it fits

The engine reads every option from its page's query string and keeps page-wide state, so it runs in a hidden
same-origin iframe. There it behaves exactly as it does on its own site. 3d-web's `GameCubeConfig` becomes that
query string. The engine draws into a canvas that belongs to its worker (an OffscreenCanvas). Each frame it
presents is copied with one GPU `drawImage` into a canvas in the 3D page, and that canvas is the screen texture.
Copying a same-origin iframe's worker-owned canvas this way was checked in the app's browser, for both WebGPU
and 2D contexts, with WebGL upload and with drawImage.

## Performance is configuration

An empty config (`GAMECUBE_DEFAULT`) leaves every choice to dolphin_web's measured defaults:

- WebGPU hardware renderer, falling back to software if WebGPU can't start
- dual-core
- the cached interpreter with the wasm JIT
- display pacing
- the per-game renderer table in `game-profiles.js`

Options:

- `video`, `cpu`, `speed`, `autoProfile`, `audioTransport`, `widescreen`
- `engine`: any raw engine parameter (see `core-host.js` `requested*()`)
- on the page URL, `?gc_<param>=<value>` passes or overrides any engine parameter, for example
  `?machine=gamecube&gc_video=software` or `gc_audiotransport=worklet`

## When the model arrives

1. Put it at `3d-web/public/nintendo-gamecube.glb` and rebuild. The entry appears in the Nintendo group.
2. In `machines.ts`, set `scale`, `powerParts` (the console's power button) and, if it isn't the Trinitron
   PVM's `Display`, the screen mesh. The entry uses the same TV as the PlayStation for now.
3. Optional: set `gamecube: { disc: '/vms/gamecube/<file>' }` to boot a disc kept in `vms/`. Without it, power
   asks for a disc file (.iso .gcm .rvz .ciso .gcz .wbfs).

Keys while the TV is captured (click it; Esc releases):

| Key | GameCube control |
| --- | --- |
| X / Z | A / B |
| V / B | X / Y |
| Enter | Start |
| Q / E | L / R |
| C | Z |
| WASD | Stick |
| IJKL | C-stick |
| Arrows | D-pad |

A standard gamepad works too.

## Verified (2026-11-18, the app's built-in browser)

The generated homebrew test disc from dolphin_web's tests (`tests/helpers/homebrew-disc.mjs`) was used, with
the PlayStation model standing in for the GameCube in a scratch build.

- Power on boots it inside the scene: `THBE01`, WebGPU-Real, dual-core, cross-origin isolated iframe.
  Emulated time advances and keys map to pad buttons.
- The embed page on its own runs that disc at 100 % game speed.
- Inside the 3D scene it read about 36 %. That run was in a hidden browser pane, which throttles rendering,
  so it's not a real measurement. Measure it again with the page visible before drawing conclusions. (The
  engine's `requestAnimationFrame` loop shares the main thread with the scene.)
- The test disc has no graphics, so commercial-game rendering and frame rate are not verified.

The core is GPL-2.0-or-later. `LICENSE` and `provenance/` are copied with it.
