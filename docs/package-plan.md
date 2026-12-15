# Packages (`.cpkg`): user-made accessories, one file

Status: steps 1-8 built (pack tool `3d-web/tools/pack-cpkg.py`, `3d-web/packages/package-api.d.ts`, `docs/package-api.md`, examples in `3d-web/packages/examples/`) (src/package/: zip, manifest, sandbox, script worker/client, accessory adapter; vendor/quickjs). Scripts can move nodes, tween, set pointer targets, hold, show a chooser and add menu actions; media slots, materials, canvases and sound work (below). Import (Accessories menu > Packages…, or drop a .cpkg), consent per script hash, saved packages (IndexedDB, file handle or Blob), allow/block, slot binding and remove are in src/package/registry.ts and panel.ts. Not built: desktop `packages/` clone, permission re-check for package-sourced library items. Replaces `bundle-plan.md`. Decisions so far (user, 2026-11-22):
- Extension **`.cpkg`** (a web search found no established format on it).
- Users supply their **own 3D model**; behaviour is written as **sandboxed scripts** (QuickJS in wasm), not a fixed template.
- Objects are **table accessories** only (like today's boxes). Machines and room props are out of scope.
- Nodes in a GLB are named by the **manifest** (any GLB works, nothing to rename).
- Works on the **website and in the desktop app**.
- Script API v1 covers: nodes/tweens/materials, pointer interaction, media slots and drives, sound and procedural labels.
- The Windows 3.1 and 95 boxes are **rebuilt as packages** (the acceptance test); the user will then add images to them.
- Importing a package with a script **asks once per package**.

Goal: a framework for custom objects on the desk, mainly boxed software and media. A package is one file: model, art, sounds, script
and disk images. Drop it in and the whole thing appears in the Accessories menu with its media in the library.

## 1. The file
A zip (zip64 allowed). Disk images must be **stored** (method 0) so a member is one byte range read in place, as `Blob.slice`;
everything else may be deflated. Made with any tool (`zip -0 -r my.cpkg .`).
```
manifest.json         required, <= 256 KB, first entry
model/box.glb         the accessory (self-contained GLB: no external URIs)
model/part.glb        optional extra models a script can spawn
art/*.png|jpg|webp    textures and label art
sound/*.ogg|mp3|wav   optional
script/main.js        optional (a package with none is a static, draggable object)
media/win95.iso       disk images, stored
docs/readme.txt       optional, shown in the details pane
```
Paths are `/`-separated, no `..`, no absolute, no duplicates. Nothing is ever written to disk by those names.

## 2. manifest.json
```jsonc
{
  "format": "computeum-package", "version": 1,
  "api": 1,                               // script API version; a higher number than the app knows is refused
  "id": "9f1c...", "name": "Windows 95", "year": 1995, "author": "...", "description": "...",
  "icon": { "art": "art/icon.png" },      // or an inline SVG path set like built-ins
  "model": "model/box.glb",
  "scale": 1,                             // GLB is metres; this multiplies it
  "nodes": {                              // names the script uses; the manifest maps role -> GLB node name
    "lid": "Win95_Box_Lid", "cd": "Win95_CD", "cdSleeve": "Win95_CDSleeve", "boot": "Win95_BootDisk"
  },
  "media": [                              // what the object can hold: bound to library items, or shipped in the package
    { "id": "cd",   "kind": "cd",         "label": "CD-ROM",       "file": "media/win95.iso", "node": "cd" },
    { "id": "boot", "kind": "floppy-3.5", "label": "Startup Disk", "file": "media/boot.img",  "node": "boot" },
    { "id": "d2",   "kind": "floppy-3.5", "label": "Disk 2" }                                  // no file: user binds an image
  ],
  "assets": { "manual": "art/manual.png", "click": "sound/click.ogg" },
  "script": "script/main.js",
  "limits": { "scriptMs": 20 },           // asks for less than the app maximum, never more
  "suggest": { "notes": "Boots from the startup disk on a 486 or better." }
}
```
`kind` is the media kind registry (`src/media/kinds.ts`). Unknown fields are ignored. The footprint is measured from the GLB's
bounding box (origin = bottom centre, y up, metres) unless the manifest gives `footprint` and `clearance`.

## 3. Scripts
**Engine:** QuickJS compiled to wasm (vendored in `3d-web/vendor/`, no npm), one instance per placed object, run inside a dedicated
worker. The script sees only the `host` object below: no `fetch`, DOM, storage, `setTimeout`, `Date`, or `Math.random` of its own
(`host.random()` and `host.now()` are provided). Limits: 20 ms (manifest may ask for less, app maximum 50 ms) per call, 500 ms for startup (init), enforced by
QuickJS's interrupt handler; 32 MB heap; script <= 512 KB; <= 1,000 commands per frame. A breach stops that object's script,
leaves the model standing, and shows a notice.

**Shape:** an ES module. The app calls `init(host)` once, then `update(dt)` each frame if exported, and event handlers it registered.
```js
export function init(host) {
  const lid = host.node('lid');
  host.on('click', lid, async () => {
    await lid.tween({ rotation: [-2.0, 0, 0] }, 600, 'easeOut');
  });
}
```
Async/await works (QuickJS jobs; tweens and `host.wait(ms)` resolve from the host's frame loop).

**Threading:** the scene lives on the main thread, the script in a worker. The worker keeps a shadow of each named node's transform,
writes are batched into one command list per frame and applied at the start of the next, and input events travel the other way. Reads
return the shadow (one frame old at most); nothing blocks.

**API v1** (typed in `package-api.d.ts`, published with the examples):
- *Nodes:* `host.node(role)`; `.position/.rotation/.scale` get and set; `.visible`; `.attach(other)`; `.worldBox()`; `.tween(props, ms, ease)` → promise;
  `host.play(clip, {loop})` for glTF animation clips; `host.wait(ms)`; `host.sequence(...)`.
- *Materials (built):* `node.color`, `.emissive` (`"#rrggbb"` or 0xrrggbb), `.opacity`, `.map = texture` on a node sets every mesh under it (the node gets its own
  material copies, so a lid recolours without its box). Textures: `host.texture('name')` (a key of `assets` or a package path, png/jpg/webp <= 8 MB),
  `host.canvas(w, h)` -> `{ ctx, texture }` (<= 2048 px, <= 16 canvases, <= 2000 ops a frame; `ctx` has `fillRect strokeRect clearRect fillText strokeText drawImage
  roundRect arc moveTo lineTo beginPath closePath fill stroke save restore translate rotate scale linearGradient` and `fitText(text, x, y, w, h, { maxLines, color, align })`),
  and `host.media.label(slot)` (the slot item's drawn label). Textures use glTF UV orientation (no flip). Canvas ops are data replayed by a fixed whitelist.
- *Pointer (built):* `host.target(node, { hint, click, drag, highlight })`, `host.hold(node, { label, rest, rotation, onPlace, onCancel, into: [{ node, hint, fits, onPut }] })`,
  `host.letGo()`, `host.chooser({ title, anchor, rows: [{ id, label, icon, node }], onPick, all, actions })` (`null` closes), `host.actions([{ label, onClick }])`, `host.remove()`.
  `host.save(data)` keeps JSON state (up to 16 KB) across reloads; `host.saved` gives it back as `{ data, poses }` when the scene restores the object (`poses`: each node lying on the table, as `position`/`rotation` under the table frame). `host.media.putAway(slot)` sends a slot's disk back into the object, animated. `MediaSlot.inDrive` says an `out` disk is in a drive.
- *Media (built):* `host.media.list()` -> `[{ id, kind, label, bound, name, state }]` (`state`: `unbound` / `in` the object / `out` on the table, in the hand or in a drive),
  `.state(id)`, `.take(id)` (puts the slot's library item in the hand; the app says why not), `.onChange((id, state) => ...)`.
  A slot's `node` is hidden while its item is out, and with no script target of its own a click on it takes the item. The item is an ordinary library
  item (`pkg-<package>-<slot>` for a shipped file), so insertion into drives, writes and overlays are the existing media code. Binding a library
  image to an empty slot is app UI (`bindSlot` in `src/package/media.ts`; the package details pane, step 6).
- *Sound (built):* `host.sound('name').play({ volume, rate })` (a key of `assets` or a path; ogg/mp3/wav/m4a <= 4 MB, 8 plays a second). Not spatial yet.
- *State:* `host.state` (small JSON, kept per placed object across reloads), `host.notice(text)`, `host.log(...)` (console in dev mode).

Everything a script does goes through checks in the app: node handles are opaque ids, a texture must come from the package or a canvas,
a held node must belong to the package's root, positions are clamped to the table, and no script can reach another package.

## 4. Models
A GLB must be self-contained (embedded buffers and images), <= 30 MB, <= 300k triangles, <= 24 textures of <= 4096 px, no extensions
the loader does not support (Draco and meshopt are allowed, decoders are vendored). Loaded with the scene's GLTFLoader with a fresh
copy per instance (as `ctx.loadGlb`), materials adjusted like `software-box.ts` does. Missing `nodes` entries are reported with the
list of node names found, so authors can fix the manifest.

## 5. Import, storage, consent
1. Read the zip directory with `Blob.slice` (zip64), read the manifest, validate (paths, limits, referenced files exist, media stored).
2. If `script` is present, show **one prompt per package id**: name, author, "runs a script", the limits. Allowed = remembered with the
   script's SHA-256; a changed script asks again. Declined = the object is added as a static model (no behaviour).
3. Store a **package record** (IndexedDB `computeum-packages`): id, manifest, script hash, consent, the file handle, cached icon.
   Media entries become library items whose source is a range of the package file (`{ type: 'package', handle, offset, size }`,
   next to `handle` and `blob` in `src/media/types.ts`); nothing is copied, writes go to the item's overlay. Same id again replaces.
4. The package appears in the Accessories menu (name, year, icon) beside the built-ins; its items are tagged "from <package>" in the library.
   Removing the package offers to remove its media items too.
5. **Desktop app:** the file is cloned into `packages/<id>/package.cpkg` (APFS clone, instant) and ranges are read through the server's
   `/native/` route (new area `packages`), so a native process can read the same bytes. **Website:** linked through the File System
   Access API like other media (Chromium; permission may need re-granting per session).

## 6. Authoring
- **Dev mode:** drop an unpacked folder (or use "Load folder…") to run it live; the file system watcher reloads on save (Chromium) and
  `host.log` prints to a dev console in the panel. Validation errors name the file and field.
- **Pack:** a "Pack…" button zips the folder to a `.cpkg` with a small store-only writer, streaming to `showSaveFilePicker` (download fallback).
- **Docs and examples:** `docs/package-api.md`, `package-api.d.ts`, and three examples (a plain box, a drawer, a media case).
- A visual builder (template picker, art drop, live preview) is later; the folder format is the stable layer under it.

## 7. Built-ins (built)
`windows-31-box` and `windows-95-box` are packages (`3d-web/packages/<name>/{manifest.json,main.js}`; `common/box.js` is the shared box code, put in front of
each `main.js`). `python3 3d-web/packages/build.py` writes `public/packages/*.cpkg`; `src/package/builtins.ts` lists them (menu icons) and `loadBuiltIns`
registers them at startup with no consent prompt (they are the app's own; not stored, not removable). The old `win31-box.ts`, `win95-box.ts` and
`software-box.ts` are gone. Differences from the old boxes: the CD and the disks are media slots (empty until the user binds images; taking one puts the
library item in the hand), no disk "put back into the packet" target, no free-spot search when something is lifted (it starts where it was).
API added for this: `node.size`, `node.reparent(parent|null)` (keeps the world pose, resolves when the new local pose is known), the implicit `model` node
(the whole GLB: drag it, anchor on it), and commands now apply after node moves in a frame.

## 8. Build order
1. `src/package/zip.ts` (reader, writer; tests against `zip`/`unzip`), manifest validation, the `package` media source.
2. Vendor QuickJS; the worker host, command batching, limits; nodes/tweens only; load an unpacked folder in dev mode; a toy package.
3. Pointer interaction and the hand; the chooser.
4. Media slots and drives (through `media/slots.ts` and `media/item.ts`).
5. Materials, canvas, sound.
6. Import, consent, storage, menu entry, library tags; desktop `packages/` area.
7. (done) Port the Windows 95 box (acceptance), then the Windows 3.1 box; remove the old modules.
8. (done) Pack tool, `package-api.d.ts`, docs, examples.

## 9. Open
- QuickJS build to vendor (quickjs-emscripten's wasm variant, or our own emscripten build) and its size.
- Async API shape details (`sequence`, cancellation when the object is removed mid-tween).
- Several accessories in one package (`accessories: []`), or one per package for v1 (proposed: one).
- Whether dev mode (unpacked folders) ships in release builds.
- A per-package storage quota for `host.state`.
- Script updates: same id with a new script version, and migrating `host.state`.
