---
name: create-jewel-case
description: Add a CD-ROM software title to the Virtual Computer Museum as a jewel case package - find the best scans (cover, inside, back card, disc) on archive.org, crop them, add the disc image as a download, build and register the built-in package. Use when the user says "add X in a jewel case", "new jewel case for X", "add a CD for X to the library", or invokes /create-jewel-case.
---
# create-jewel-case
Make a built-in jewel case package for one CD title (`$ARGUMENTS` = the title and, if given, the disc-image URL; ask only for what you cannot find). One generic model serves every title (`models/software/jewel-case`, GLB at `3d-web/public/jewel-case.glb`); a title is only a manifest, its four images and a disc download. Reference title: `3d-web/packages/office-97-jewel-case` (art sources in its `SOURCES.md`). Generic reference: `models/software/jewel-case/README.md`, `3d-web/packages/examples/jewel-case`, and the `create-package` skill for the package format.
A standard full-size jewel case only. A slim case, digipak, DVD case or box needs another model (`create-package`).

## 1. Disc image
The user usually gives the archive.org ISO link. Add it with the tool, never by hand (it reads size and sha1 from archive.org):
`python3 3d-web/tools/ia-media.py <link> --id cd --label "<Title>" --kind cd --manifest 3d-web/packages/<id>/manifest.json`
It **drops `"model": "own"`** from the slot: put it back (the printed disc then comes out in the hand). If no link was given, search archive.org (below) for an ISO of the exact release and ask the user to confirm before using it.

## 2. Find the scans
Best source: an archive.org item of the **same product and release as the disc** (same edition, version, service release, language) that has full-size scans of the case, not photos. Look for part numbers or file names such as `cover-front`, `cdcover`, `inside`, `back`, `tray`, `traycard`, `disc`, `media`.
- Search: `https://archive.org/advancedsearch.php?q=<words>&fl[]=identifier&fl[]=title&rows=30&output=json` (quote the words, try the product name, edition, `scans`). Look at the ISO item's own page first; then WebSearch (WinWorld forums, Computer History Museum).
- List an item's files: `https://archive.org/metadata/<id>` (`files[].name`, `.size`, `.source`). Prefer originals (PNG/TIFF/high-res JPG) of 2000 px or more. Zips such as `Scans.zip`, `Artwork.zip`, `Media Scans.zip` hold these; list with `7z l` before extracting.
- Download each scan into **its own new empty folder in the scratchpad** (untrusted files); make a small preview with `sips -Z 800 in.png --out preview.png` and Read it. Check each one visually.
Parts to pick: **front** cover (square, the booklet front), **inside** (the page behind it, optional: a plain white `inside.png` is fine if there is none), **back** (the traycard seen from behind, about 150 x 118 mm, with a spine strip on each side), **disc** (the printed side, a square scan with the disc on a plain background).
- **Never use a back card with a CD key / product key sticker or a handwritten or inventory label**; choose a clean copy (often another part number or another item). Say which key-free scan you used.
- A cover with an Amazon/eBay watermark, glare or a perspective-distorted photo is not a scan: say so and ask rather than use it.
- Use the image exactly as scanned; do not redraw, retouch or recolour.

## 3. Make the images
```sh
uv run --no-project --with pillow --with numpy python3 3d-web/tools/jewel-art.py 3d-web/packages/<id>/art \
  --front front.png --inside inside.png --back traycard.png --disc disc.png
```
Writes `front.png`, `inside.png` (square, 2048), `back.png` (139.4 x 118 mm, spine strips cut off) and `disc.png` (disc edge to edge). Options: `--card-width` (mm, default 150; `139.4` for a card with no spine strips), `--card-height` (default 118), `--size`. Each file stays under the 8 MB texture limit. It warns when the back card's shape is off: fix the options or pick another scan. Skip `--inside` for a plain inside and make `art/inside.png` a white 2048 square.
Look at the four results (resize and Read). Front: reads upright. Back: text upright and not mirrored. Disc: round, filling the square.

## 4. The package folder
`3d-web/packages/<id>/` (id: lower-case words and the year or edition, e.g. `office-97-jewel-case`). Copy `office-97-jewel-case/main.js` and `manifest.json` and change only: `id`, `name` (the title as it should appear in the Library), `year`, `description` (title, edition, "The CD downloads in the desktop app when first used."), the `media[0]` label and URL fields (step 1). Keep `model` `model/jewel-case.glb`, `script` `script/main.js`, the `nodes`, `assets` (`front`, `inside`, `back`, `disc` -> `art/*.png`), `footprint` and `clearance`. Write a short `SOURCES.md` like the Office one (which scan became which image, the item ids).

## 5. Build and register
1. `python3 3d-web/packages/build.py` (stores the manifest's assets; the GLB is read from `public/jewel-case.glb`).
2. Add `{ file: '<id>.cpkg', icon: ... }` to `BUILTIN_PACKAGES` in `3d-web/src/package/builtins.ts`; reuse the jewel case icon of `office-97-jewel-case`.
3. **`3d-web/build.sh`**: without it the running app still has the old list and the title is "not in the library".
4. Tell the user to restart the app (or hard-reload).

## 6. Check
`preview_start` on `run.sh` can fail on this volume; instead start a spare server and open it in the browser pane: `./server/target/release/computeum-server --root 3d-web --port 18601 --bind 127.0.0.1 --data <scratchpad dir> --token x` (run from the repo root; `pkill -f "port 18601"` after). Open `http://127.0.0.1:18601/?machine=ibm-pc-5150&media=1`; in the console `__accessories.ids()` has `pkg:<id>`, `await __accessories.spawn('pkg:<id>', {hand: true})` then `__accessories.state()` shows `failed: null` and the `cd` slot; Library > Objects lists the title with a download arrow. Checking how the images look on the model needs a screenshot after placing it (the user will normally do this; only render when asked).

## Pitfalls
- Scans, ISOs and the cpkg are large: keep downloads in the scratchpad; the package folder holds `art/*.png` only. Do not commit.
- Back card with a CD key sticker, or the wrong release's scans (e.g. Standard art for a Professional disc).
- `ia-media.py` removes `"model": "own"`; the front/back mapping is already mirrored correctly in the model, so do not flip images.
- Forgetting `build.sh` (title missing from the library) or `build.py` (stale cpkg).
- Do not re-export `jewel-case.glb` or change the model for one title. The model's `JewelCase_CD_Shutter` marker keeps the disc text upright when it is taken out or put in a drive; keep it.
