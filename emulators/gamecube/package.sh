#!/bin/sh
# Installs the GameCube emulator into 3d-web: dolphin_web's prebuilt engine (its core, worker and engine
# modules, unchanged) plus this folder's embed page, into 3d-web/public/gamecube/ (served at /gamecube/).
# Re-run after updating external-sources/dolphin_web. Nothing is built: the core is prebuilt upstream
# (dolphin_web's web/ is its committed output; the C++ lives in the separate dolphin_emscripten repo).
set -e
here="$(cd "$(dirname "$0")" && pwd)"
src="$here/../../external-sources/dolphin_web/web"
out="$here/../../3d-web/public/gamecube"

[ -f "$src/cores/dolphin/dolphin-core-upstream.wasm" ] || { echo "no core in $src/cores/dolphin" >&2; exit 1; }

# Check the runtime is intact before copying it (sizes and hashes from the engine's own manifest).
node -e '
const fs = require("fs"), path = require("path"), crypto = require("crypto");
const root = process.argv[1], m = JSON.parse(fs.readFileSync(path.join(root, "backend-runtime.json"), "utf8"));
const bad = m.files.filter((f) => { try { const b = fs.readFileSync(path.join(root, f.path));
  return b.length !== f.size || crypto.createHash("sha256").update(b).digest("hex") !== f.sha256; } catch { return true; } });
if (bad.length) { console.error("runtime files missing or changed:\n  " + bad.map((f) => f.path).join("\n  ")); process.exit(1); }
console.log(`runtime ok: ${m.files.length} files, core ${m.coreId.slice(0, 19)}`);
' "$src"

rm -rf "$out"
mkdir -p "$out"
# The engine modules (src/: core-host.js and everything it imports, the disc-I/O worker, audio worklet,
# WebGPU renderer modules), the core, its provenance, and the licence (GPL-2.0-or-later).
cp -R "$src/src" "$src/cores" "$src/provenance" "$src/LICENSE" "$src/backend-runtime.json" "$out/"
# dolphin_web's own page UI and data are not needed (library, catalog, LAN play, layout).
rm -f "$out/src/app.js" "$out/src/styles.css" "$out/src/azahar-theme.css" "$out/src/wii-catalog.json" \
      "$out/src/library.js" "$out/src/library-download.js" "$out/src/lan.js" "$out/src/lan-server.js" \
      "$out/src/widget-layout.js" "$out/src/save-state-panel.js" "$out/src/mobile-controls.js" \
      "$out/src/boot-progress.js" "$out/src/bootstrap.js" "$out/src/pages-bootstrap.js"
cp "$here/web/embed.html" "$here/web/embed.js" "$out/"

# Every module the embed page imports must be there (catches a removed file the engine still needs).
node --input-type=module -e '
import fs from "fs"; import path from "path";
const out = process.argv[1], seen = new Set(), missing = [];
const walk = (file) => { if (seen.has(file)) return; seen.add(file);
  if (!fs.existsSync(file)) { missing.push(path.relative(out, file)); return; }
  const text = fs.readFileSync(file, "utf8");
  for (const [, spec] of text.matchAll(/(?:import|export)\s[^"'"'"']*?from\s*["'"'"'](\.[^"'"'"']+)["'"'"']|import\(\s*["'"'"'](\.[^"'"'"']+\.js)["'"'"']\s*\)/g))
    if (spec) walk(path.resolve(path.dirname(file), spec));
};
walk(path.join(out, "embed.js"));
if (missing.length) { console.error("missing modules:\n  " + missing.join("\n  ")); process.exit(1); }
console.log(`modules ok: ${seen.size} reachable from embed.js`);
' "$out"

echo "installed: $out ($(du -sh "$out" | cut -f1))"
