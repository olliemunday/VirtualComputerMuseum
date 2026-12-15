# Virtual Computer Museum packages (.cpkg): authoring guide

A package adds an object to the museum table: a 3D model, optionally a script that makes it move, and optionally disk images. It is one file,
`something.cpkg`, which is a zip with every member **stored** (not compressed), so the app can read disk images in place.

Import it from **Accessories > Packages… > Import…** or drop the file on the page. If it has a script, the app asks once whether to allow it. Allowing is
remembered against the script's hash; if the script changes, the app asks again. A declined script leaves the object as a plain model.

Design notes and limits: `docs/package-plan.md`. Types: `3d-web/packages/package-api.d.ts`. Examples: `3d-web/packages/examples/`.

## Making one

1. Make a GLB (metres, y up, origin at the bottom centre of the object, embedded textures, at most 30 MB). Give each part that a script moves or
   hides its own **node** with a name.
2. Write `manifest.json` (below) and, if you want behaviour, `main.js`.
3. Pack: `python3 3d-web/tools/pack-cpkg.py my-folder my-package.cpkg`. It checks that every file the manifest names exists and stores everything uncompressed.
4. Import it.

The three examples (`plain-box`, `drawer`, `media-case`) are folders with a model made by `examples/make_models.py`. Pack them with the command above.

## manifest.json

| Field | Meaning |
|---|---|
| `format`, `version` | `"computeum-package"`, `1`. |
| `api` | Script API version (1). A package asking for a newer one than the app has is refused. |
| `id` | Letters, digits, `.`, `_`, `-`. Importing the same id again replaces the package. |
| `name`, `year`, `author`, `description` | Shown in the menu and the Packages panel. |
| `icon.art` | A PNG, JPEG or WebP (up to 256 KB) for the menu tile. |
| `model` | Path of the `.glb`. |
| `scale` | Multiplies the model (default 1). |
| `nodes` | `{ role: "GLB node name" }`: the names scripts use. A wrong node name is reported with the list of names the model has. |
| `category` | Optional: `"generic"` lists the object under Generic objects in the library (default: Software). |
| `media` | Slots for disks and discs: `{ id, kind, label, file?, url?, local?, node?, look? }`. `kind` is a media kind (`floppy-3.5`, `floppy-5.25`, `cd`, `dvd`, `cassette`; `dvd` is a DVD-ROM image, e.g. a PlayStation 2 game: the app's import calls an `.iso` bigger than ~900 MB a DVD, smaller a CD). `file` is a stored image inside the package (`url`: downloaded by the desktop app). Every copy of the object put on the table gets its own fresh disk made from it (its own saved changes, name and look; the bytes are shared, never copied). A slot without `file`/`url` is an empty place: any disk of that kind can be put in while the script says `host.media.accept(true)`. `node` is the role of the node that shows it; it is hidden while the disk is out of the object (or the place is empty). Taken out, a disk is the stock model of its kind with its label; `"model": "own"` keeps the object's own model of it instead (a clone of its node). |
| `media[].local` | Developer and testing feature, desktop app only: instead of `file`/`url`, a file already on disk, `"<folder>/<file.ext>"` under the app's media folder (`<userData>/media`, e.g. `~/Library/Application Support/Virtual Computer Museum/media/` on a Mac; a symlink is fine), with `size` (bytes, checked) and optionally `name`. It is never downloaded, packed or copied: the disk reads it in place (a `native` source). The Objects tile can be placed once the file is there and says *File missing* until then (checked again each time the panel opens); on the website the tile says *Desktop app* and the object cannot be placed. Example (`packages/ps2-gta-vice-city`): `{ "id": "dvd", "kind": "dvd", "label": "GTA: Vice City", "local": "ps2-vice-city/vice-city.iso", "size": 4698767360 }`. Don't ship a package with `local` to other people: it only works where that file exists. |
| `assets` | `{ name: path }` for textures and sounds, so scripts can say `host.texture("name")`. |
| `script` | Path of the script. |
| `limits.scriptMs` | Asks for a shorter per-call time limit than the default. |
| `footprint`, `clearance` | `{w,d,h}` and `{w,d}` in metres, used to find a free spot on the table. |

## Scripts

An ES module, run in a QuickJS sandbox (no network, files, DOM, timers, `Date`, or `Math.random`; `import` is not available, so one file). It exports
`init(host)` and may export `update(dt)`. Everything goes through the `host` object; see `package-api.d.ts` for every call. The main ideas:

- **Nodes:** `host.node("lid")` gives a handle with `position`, `rotation`, `scale`, `visible`, `color`, `emissive`, `opacity`, `map` and
  `tween({ rotation: [-1.9, 0, 0] }, 500, "easeOut")`, which returns a promise. `host.node("model")` is the whole GLB. Assign whole arrays: `n.position = [0, 0.1, 0]`.
- **Pointer:** `host.target(node, { hint, click, drag, highlight })`. The targets set in one frame replace the earlier ones, so re-register all of them whenever your state changes. The app handles the pointer the same for every object: a left click (or drag) on a target with a `drag` picks up and moves the whole object, and its `click` becomes an entry in the right-click menu, labelled from the `hint` ("Click to open the box · drag to move" gives "Open the box"), so write hints as "Click to <verb> ...". A target with a `click` and no `drag` (a disk or manual to take out) runs `click` on a plain left click; dragging it still moves the whole object. A finger tap always runs `click` directly.
- **Hands:** `host.hold(node, { label, rest, rotation, onPlace, onCancel })` puts a node in the user's hand. A node inside the model must first be moved out with
  `await node.reparent(null)`, which keeps its place in the world. To put something back, `await node.reparent(host.node("model"))` and tween it home.
- **Lists:** `host.chooser({ title, anchor, rows, onPick, actions })` and `host.actions([...])` (menu entries such as "Pack away").
- **Media:** `host.media.state(slot)`, `.take(slot)`, `.onChange(fn)`, `.label(slot)`, `.accept(on)` (an empty case: a held disk aimed at the object goes into its next empty slot; it then belongs to this object and leaves whatever it was in). The disk the user takes behaves like any library disk: it can go into a machine's drive, and a held disk can be aimed back at the object it belongs to.
- **Objects are copies:** each "+" puts a new copy on the table with its own disks and its own `host.save` state; nothing of an earlier copy comes back. `host.saved` is only filled when the same copy is brought back (a reload, the machine switched back). `host.remove()` takes the object away for good: its disks lying about go with it, its own disks still in it are deleted, one in a drive stays there. `host.remove({ keep: true })` leaves its loose disks on the table as plain disks (they are deleted once removed from the table).
- **Looks and sound:** materials on nodes, `host.texture`, `host.canvas(w, h)` for drawn textures, `host.sound(name).play()`.
- **Other:** `host.wait(ms)`, `host.now()`, `host.random()`, `host.notice(text)`, `host.log(...)`, `host.remove()`.

Limits: 20 ms per call (50 ms at most), 500 ms for `init`, 32 MB of memory, 512 KB of script, 200 requests and 1,000 node changes per frame. A script that goes over
is stopped, the model stays where it is, and the app shows a notice. Nodes can move at most 2 m from where they started.

## Built-in examples to read

The Windows 3.1 and 95 boxes are packages too (`3d-web/packages/windows-95-box/`, with the shared `common/box.js`): a lid and dust flaps, items lifted into the hand,
a CD in a sleeve, and a disk packet with six floppy slots. `python3 3d-web/packages/build.py` builds them into `public/packages/`.
