# Xerox Alto (Contralto2 → .NET WASM)

Browser port of `external-sources/Contralto2` (ContrAlto, C#). The Contralto tree is untouched:
`vm/AltoWeb.csproj` compiles `ContraltoLib/**/*.cs` directly, minus desktop-only files
(HighResTimer, SharpPcap/UDP ethernet, iText PDF printing), which `vm/Stubs.cs` replaces with no-ops.

- `vm/Program.cs` — `AltoHost` JSExports (WriteFile, Start, RunFrame, GetFrame, key/mouse) + 1bpp `IAltoDisplay`.
- `vm/build-alto-wasm.sh [aot]` — publish and stage into `web/` (`_framework`, `roms`, `disks`; all gitignored/generated).
  Needs `brew install dotnet` + `dotnet workload install wasm-tools`. **Use `aot`**: interpreter ≈ 0.5M steps/s, AOT ≈ 22M (real Alto 5.88M).
- `web/` — standalone page (`index.html`, `main.js`). ROMs and disks go into the .NET in-memory FS, so Contralto's `FileStream` loaders run unchanged.
- Serve `web/` over HTTP, port 8092 (`launch.json` `alto-web`; if it fails on the external volume, run `python3 -m http.server 8092` inside `web/`).

## In 3d-web
`vm/install-3d-web.sh` (after `build-alto-wasm.sh aot`) installs the runtime into `3d-web/public/alto/_framework/`, the worker
module `vm/alto.js` into `3d-web/src/vm/emulators/` (plus an empty `alto.wasm` placeholder for `wasmUrl`), and the ROMs and
Bravo X disk into `3d-web/vms/alto-bravox/files/`. Wired in `vms.ts` (`ALTO_BRAVOX`), `vm/worker.ts`, `machines.ts` (`xerox-alto`),
`exhibits.ts`. The model is `models/computers/xerox-alto/` (`scripts/export.py` -> `3d-web/public/xerox-alto.glb`).

Not done: audio, ethernet, printing, disk write-back persistence, a disk picker in 3d-web (it boots bravox54).
