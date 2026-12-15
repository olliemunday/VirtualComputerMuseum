# QuickJS (wasm) for package scripts

`quickjs.mjs` + `quickjs.wasm`: quickjs-emscripten-core 0.32.0 with @jitl/quickjs-wasmfile-release-sync 0.32.0 (MIT; QuickJS by
Fabrice Bellard and Charlie Gordon, MIT). Rebuild: in a scratch dir `npm i quickjs-emscripten-core @jitl/quickjs-wasmfile-release-sync`,
then `esbuild entry.mjs --bundle --format=esm --platform=browser --conditions=browser,import --target=es2022 --minify --outfile=quickjs.mjs`
and copy `dist/emscripten-module.wasm` to `quickjs.wasm`. Used only by src/package/sandbox.ts.
