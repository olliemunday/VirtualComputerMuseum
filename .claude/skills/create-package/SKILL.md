---
name: create-package
description: Create a Virtual Computer Museum object package (.cpkg) - a table object such as a software box, drawer or media case with its 3D model, manifest, script and disk images. Covers the manifest fields, the script API, limits, the shared box code, packing and testing. Use when the user says "make a package", "new box for X", "add an object to the library", "create a cpkg", or invokes /create-package.
---
# create-package
Build a `.cpkg` object for the Virtual Computer Museum (`$ARGUMENTS` = what it is, ask if empty). Read `docs/package-api.md` and `3d-web/packages/package-api.d.ts` for the full reference; this skill is the workflow and the rules that bite.
A package = a zip, all members **stored** (not compressed): `manifest.json`, one `.glb`, optional `script/main.js`, textures/sounds, and disk images under `media/`. Objects are table accessories only (no machines, no room props).

## 1. Scope (ask only what you cannot find)
- What is it, which year, real dimensions in metres, what is inside it (parts that move, parts the user takes out).
- Disk images: which media slots (kind `floppy-3.5`, `floppy-5.25`, `cd`, `cassette`), and are images supplied now (`file`) or later (a slot with no `file` stays empty; the user cannot bind one from the panel, so ship images or leave the slot out).
- Script or static? A static object needs only model + manifest (it is draggable). Anything that opens, slides or hands out parts needs a script.
- Built-in (ships with the app) or user package (a file to import)? See section 6.

## 2. Model
- Model per `CLAUDE.md` conventions: Blender source in `models/software/<name>/` (or the matching `models/<category>/`), baked PBR textures, real holes, no near-coplanar faces; use the `3d-gather` skill for reference-heavy models. Unrequested re-bakes are out of scope.
- Export a GLB: **metres, y up, origin at the bottom centre** (it sits on the table), embedded textures, <= 30 MB, <= 300k triangles. Draco/meshopt allowed.
- **Every part a script moves, hides or hands out is its own named node** (lid, flaps, sleeve, disk, drawer...). A script moves nodes, never vertices. Put a part's pivot at its hinge/slide origin so a rotation or tween looks right.
- Keep a disk's shutter/label as child nodes if the label should show the slot's image (`label.map = host.media.label('slot')`).
- Name nodes uniquely; the manifest maps roles to those names. A wrong name is reported with the list of names the GLB has.
- Built-in boxes: the GLB goes in `3d-web/public/<package-name>.glb` (gitignored; use `ls`, not Glob). Then run `3d-web/build.sh` for the `?v=` hash.

## 3. manifest.json
```json
{
  "format": "computeum-package", "version": 1, "api": 1,
  "id": "my-box", "name": "My Box", "year": 1995, "author": "...", "description": "...",
  "icon": { "art": "art/icon.png" },
  "model": "model/my-box.glb", "scale": 1,
  "nodes": { "lid": "Box_Lid", "disk": "Box_Disk" },
  "media": [ { "id": "d1", "kind": "floppy-3.5", "label": "Disk 1", "file": "media/Disk01.img", "node": "disk" } ],
  "assets": { "click": "sound/click.ogg", "art": "art/art.png" },
  "script": "script/main.js",
  "limits": { "scriptMs": 20 },
  "footprint": { "w": 0.2, "d": 0.05, "h": 0.245 }, "clearance": { "w": 0.34, "d": 0.27 }
}
```
- `id`: letters, digits `.` `_` `-` (<= 64). Re-importing the same id replaces the package.
- `nodes`: role -> GLB node name (roles are plain names). `media[].node` must be a key of `nodes`.
- `media[].file`: a stored member (the packer stores everything). Without `file` the slot is empty and unusable from the UI.
- `media[].local` (instead of `file`/`url`, developer/testing only): a file already in the desktop app's media folder, `"<folder>/<file.ext>"` (symlink fine), with `size` (checked) and optional `name`; read in place, never packed or downloaded. Tile: **+** once the file is there, *File missing* otherwise, *Desktop app* on the website. Example: `packages/ps2-gta-vice-city`. Kind `dvd` for DVD images (a `.iso` over ~900 MB).
- `media[].url` (instead of `file`): a download, desktop (Electron) app only; the website shows the slot but cannot open it. Fields: `url` (https), `size` (download bytes), `hash` (`sha1:`/`sha256:`), `member` (image path inside a zip/7z/rar/tar/gz download), `unpackedSize`, `name` (file name with extension). Nothing downloads on its own. The package's tile in Library > Objects shows a **download button** (with size) instead of **+**; the object cannot be placed until the user downloads it. The tile shows a ring with % (spinning while unpacking), then **+** plus a trash button that deletes the download after a confirm (refused while a disk is out or in a drive). The app (`desktop/fetch-media.js`) downloads, checks the hash and unpacks into `media/<itemId>/`; archives shared by several slots are fetched once (`media/.archives/`). Removing the package deletes the files. **Given an Internet Archive link, do not write these by hand:** run `python3 3d-web/tools/ia-media.py <link> [--file NAME] [--member PATH] [--id d1] [--label "Disk 1"] [--kind cd|floppy-3.5|floppy-5.25] --manifest 3d-web/packages/<name>/manifest.json` (once per disc). It reads size + sha1 from archive.org, lists archives with 7-Zip, guesses the kind, and writes the slot; if it lists several files/members (exit 2), pick one and rerun. Then run `python3 3d-web/packages/build.py`.
- `footprint` (w,d,h) and `clearance` (w,d) in metres, used for placement and room for the opened object. Omit to measure from the GLB.
- `icon.art`: PNG/JPEG/WebP <= 256 KB. Built-ins get an inline SVG in `src/package/builtins.ts` instead.
- Sizes: manifest <= 256 KB, script <= 512 KB, GLB <= 30 MB, textures <= 8 MB, sounds <= 4 MB (ogg/mp3/wav/m4a). `api` newer than the app's is refused.

## 4. Script (`script/main.js`)
ES module, QuickJS sandbox: no network, files, DOM, timers, `Date`, `Math.random`, no `import` (one file). Export `init(host)`, optional `update(dt)`.
- **Nodes:** `host.node(role)` (`'model'` = the whole GLB). Props: `position`, `rotation` (euler radians), `scale` (assign whole arrays), `visible`, `size` (read), `color`, `emissive`, `opacity`, `map`. `await n.tween({position|rotation|scale}, ms, 'linear'|'easeIn'|'easeOut'|'easeInOut')`. `await n.reparent(parentNode|null)` keeps the world pose (null = out of the object, needed before `hold`).
- **Pointer:** `host.target(node, { hint, click, drag, highlight })`. **All targets set in one frame replace every earlier one**: re-register every live target whenever state changes (the shared `refresh()` pattern).
- **Hands:** `host.hold(node, { label, rest, rotation, onPlace, onCancel })`, `host.letGo()`.
- **Lists:** `host.chooser({ title, anchor, rows:[{id,label,icon,node}], onPick, actions:[{label,onClick}] })` (`null` closes); `host.actions([{label,onClick}])` adds right-hand menu entries ("Pack away"); `host.remove()`.
- **Persistence:** `host.save(data)` (JSON, 16 KB) on every change; on start read `host.saved` (`{data, poses}`: nodes out on the table come back via `await n.reparent(null)` then the saved `position`/`rotation`). The shared box code already does this (`core.saveExtra`/`core.restoreExtra` for a package's own flags).
- **Disk nodes:** give a disk node children named `*_Label` (on the label face) and `*_Shutter`; the app lays the held disk label up, shutter first, from them.
- **Media:** `host.media.list()/state(id)` (`unbound|in|out`), `.take(id)` puts the slot's disk in the hand, `.onChange(fn)`, `.label(id)` drawn label texture. A slot node is hidden while its disk is out; a click on it takes it if the script gave it no target.
- **Looks/sound:** `host.texture('name')`, `host.canvas(w,h)` -> `{ctx, texture}`, `host.sound('name').play({volume,rate})`.
- **Other:** `host.wait(ms)`, `host.now()`, `host.random()`, `host.notice(text)`, `host.log(...)`, `host.state` (small JSON kept per object).
- Limits: 20 ms per call (50 max), 500 ms init, 32 MB, 200 requests and 1,000 node changes per frame; nodes stay within 2 m of start. A breach stops the script, the model stays, a notice shows.
- Commands apply after node moves in the same frame; `reparent` answers with the new local pose (await it before tweening that node).

### Reuse the shared box code
For retail boxes (lid + dust flaps + items in a chooser + media slots) do not rewrite the logic: `3d-web/packages/common/box.js` provides `createBox(host, cfg)` with `cfg = { title, rim, lidOpen, flapOpen, entries:[{role,label,icon,slot?}], moving:[] }` and hooks `core.extraTargets`, `core.onMedia`, `core.beforePack`, `core.touched`. Roles `model`, `lid` are required; `flapL`, `flapR` unless `cfg.flaps === false` (a case with no dust flaps). `cfg.diskLay: [x,y,z]` overrides the rotation of a disk taken out. Use `--all` with `ia-media.py` to add every image of an archive as slots d1..dN (see `windows-nt-31-disk-case`). Copy `windows-95-box/main.js` (sleeve + CD) or `windows-31-box/main.js` (disk packet) and adapt. For a user package, concatenate `common/box.js` + `main.js` into `script/main.js` (that is what `build.py` does).
Other patterns: `packages/examples/{plain-box,drawer,media-case}` (click-to-toggle lid, sliding drawer with emissive/notice, disk slot with label map). `packages/examples/jewel-case`: one generic CD jewel case model (`models/software/jewel-case`) for any title; the package's own images (`front`, `inside` square, `back` 139.4x118 mm, `disc` square; see `models/software/jewel-case/README.md`) are put on the cover, inside, liner and CD label nodes with `node.map = host.texture(...)`, plus a CD slot. A real title: `packages/office-97-jewel-case` (art cropped from archive.org scans by its `make_art.py`; manifest `model` is `model/jewel-case.glb`, read from `public/jewel-case.glb`; `build.py` also stores the manifest's `assets`). Copy that folder, replace the images, id and name, and add the CD with `ia-media.py`.

## 5. Pack and test
- Built-ins: folder `3d-web/packages/<name>/{manifest.json,main.js,*.img}`, model at `3d-web/public/<name>.glb`, then `python3 3d-web/packages/build.py` (output `public/packages/<name>.cpkg`; `*.img` go in as `media/<name>`; manifest `model` must be `model/<name>.glb`, `script` `script/main.js`, media `file` `media/<file>`). Register it in `src/package/builtins.ts` (file + icon SVG).
- User packages: put manifest, `model/`, `script/`, `media/` in a folder and run `python3 3d-web/tools/pack-cpkg.py <folder> <out.cpkg>`. It checks every manifest-named file exists and stores everything.
- Test with the `imac-3d` dev server (preview_start) or `3d-web/build.sh` + `computeum-server --root . --port <p>` and the browser pane. Open `?machine=ibm-pc-5150&media=1`: Library > Objects > hover tile > **+**. Or drop the `.cpkg` on the page (consent prompt for scripts). From the console: `await __accessories.spawn('pkg:<id>')` needs a machine on show first.
- Check: opens/closes, each part's click, the chooser, take-out and put-back, a media slot taken to the hand and inserted into a drive, **Pack away**, right-click **Remove**, no console errors. Rendering is throttled in the pane (about 2 fps): wait generously and keep each JS call under ~40 s.

## 6. Pitfalls
- Forgetting a part's node in `nodes` (script gets nothing), or naming a media `node` role that is not in `nodes`.
- Origin not at the bottom centre, or wrong units (a box 100x too big/small).
- Only registering a target once; it vanishes the next time any target is set.
- Holding a node still inside the model without `await node.reparent(null)` first.
- Slots without `file` that nothing can fill; media that is compressed in the zip (must be stored, `pack-cpkg.py`/`build.py` do it).
- Disk images over a few MB inflate the `.cpkg`; the app reads them in place, so size is fine, but keep them out of git unless the user wants them tracked.
- Do not commit; do not re-bake or re-export models the user did not ask to change.
