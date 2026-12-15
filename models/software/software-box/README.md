# Generic retail software box
Blank retail carton (203 x 254 x 51 mm) with a hinged lid, two dust flaps, a kraft insert, a guide book, a paper CD sleeve and a plain CD. One model for every title that came in a box of this size: a package puts its own images on the print nodes. A box of another size is another GLB (the size is the `W, H, D` line at the top of `scripts/build.py`).
- `software-box.glb`: real scale (metres, Y up, +Z front, origin at the bottom centre), closed at rest. Copied to `3d-web/public/software-box.glb`, which `3d-web/packages/build.py` reads.
- `software-box.blend`: editable model.
- Same carton, lid, flaps and contents layout as `windows-98-box`, so the shared carton script (`3d-web/packages/common/box.js`) drives it.
- Packages using it: `3d-web/packages/examples/software-box` (example, with placeholder art).
## Print nodes
Each is a one-face object with one white material of its own and UVs over the whole sheet, so a script sets the picture with `node.map = host.texture("name")`. The face is left out of the board mesh, so nothing overlaps. Images are drawn upright as you see the face from outside.
| Node | Shows | Image (mm) |
|---|---|---|
| `SoftwareBox_Front` | front of the carton | 203 x 253.65 |
| `SoftwareBox_Back` | back, not mirrored | 203 x 253.65 |
| `SoftwareBox_Left` / `_Right` | the sides, seen from the left / right | 51 x 253.65 |
| `SoftwareBox_Top` (child of the lid) | top, front edge at the bottom of the image | 203 x 51 |
| `SoftwareBox_Bottom` | underside, seen from below | 203 x 51 |
| `SoftwareBox_Book_Front` / `_Back` / `_Spine` | the guide book | 180 x 217, 180 x 217, 5.5 x 217 |
| `SoftwareBox_Sleeve_Front` / `_Back` | the paper CD sleeve (the front has the thumb notch cut in the top) | 125 x 126 |
| `SoftwareBox_CD_Label` (child of the CD) | the CD's printed side, disc edge to edge | 120 x 120 |
Other nodes: `SoftwareBox` (carton, root), `_Lid`, `_DustFlap_L` / `_R`, `_Insert`, `_Book`, `_CDSleeve`, `_CD`. The CD slides out of the sleeve along its local +Y.
## Rebuild
```sh
blender -b --factory-startup --python-exit-code 1 -P scripts/build.py
```
Then `uv run --no-project --with pillow python3 3d-web/packages/examples/make_software_box.py` refreshes the example package, and `3d-web/build.sh` rebuilds the app.
