# Generic CD jewel case

Blank full-size jewel case (142 x 125 x 10.4 mm) with a clear hinged lid, charcoal tray, plain CD and four blank print nodes. One model for every title: a package puts its own images on them.

- `jewel-case.glb`: real scale (metres, Y up). Lies flat, front up, origin at the bottom centre. Closed at rest. Rotate `JewelCase_Lid_Hinge` about its local Y (Blender: local Z) to open it: -153 degrees (-2.67 rad) is fully open.
- `jewel-case.blend`: editable model.
- Packages using it: `3d-web/packages/examples/jewel-case` (example), `3d-web/packages/office-97-jewel-case`. The GLB is copied to `3d-web/public/jewel-case.glb`, which `3d-web/packages/build.py` reads.

## Print nodes

Each has one white material of its own and UVs over the whole sheet, so a script sets the picture with `node.material.map = host.texture("name")`.

| Node | Shows | Image |
|---|---|---|
| `JewelCase_FrontCover` | front, through the lid | square, 120.6 mm |
| `JewelCase_FrontInsertBack` | inside of the cover, seen when the lid is open | square, 120.6 mm |
| `JewelCase_BackLiner` | the traycard on the back | 139.4 x 118 mm (a real card is 150 wide: cut the 6 mm spine strips off each side) |
| `JewelCase_CD_Label` | the CD's printed side (a thin recessed ring, 120 mm square UV, disc edge to edge) | square, 120 mm |

The back image is the view seen from behind, not mirrored. The CD itself is `JewelCase_CD` (child `JewelCase_CD_Label`).

`JewelCase_CD_Shutter` (child of the CD) is a 1 mm cube buried in the disc at the top of the label image. The app lays a held disc label up with its "shutter" away from the user; this marker makes a disc taken out or put in a drive keep the same text-upright rotation as in the case, instead of turning 180 degrees. Keep it when editing the model.

## Rebuild

```sh
blender -b --factory-startup --python-exit-code 1 -P scripts/build.py
```
