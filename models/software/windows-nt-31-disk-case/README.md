# 3.5" floppy disk case: Windows NT 3.1 Workstation (22 disks)

This is a procedural model of a generic hard-plastic floppy file box. The base is matte charcoal and the hinged lid is smoked translucent plastic. It holds the 22 disks of a Windows NT 3.1 Workstation set. Every moving part is its own glTF node, so the table-object package script can open the lid and lift disks out.

## Rebuild

```
cd models/software/windows-nt-31-disk-case
blender -b -P scripts/build.py                                  # Blender 5.x, about 15 s
NT31_PREVIEW=/tmp/x.png blender -b -P scripts/build.py          # also renders a preview (lid open, disks 1 and 22 raised)
```

The script writes:
- `windows-nt-31-disk-case.blend`
- `windows-nt-31-disk-case.glb` (Draco + WEBP, about 0.44 MB), plus a copy at `3d-web/public/windows-nt-31-disk-case.glb`
- `textures/*.png`

Run `3d-web/build.sh` afterwards so the `?v=` hash updates.

Notes on the build:
- The disk body, shutter, face art and label material are copied from `../windows-31-box/scripts/build.py`, so these disks match the Windows 3.1 box disks.
- Fonts are read from `../windows-31-box/fonts/` and are not copied here.
- The label art is generic placeholder art drawn in the script: a blue band on the shutter side, "Microsoft Windows NT", "Disk n of 22", "Workstation" and grey text lines. Disk 1 also carries setup lines.

## Axes and units

- glTF is Y-up, in metres. The case front faces **+Z**. The bottom centre of the case is at the origin. Every node has scale 1.
- Outer size: 200 W × 108 H × 140 D mm. The base is 62 mm tall and the lid 46 mm. The hinge knuckles add 5.5 mm at the back and the latch tab adds 2.3 mm at the front, so the overall bounding box is 200 × 108 × 148 mm.

## Layout

Disks 90 mm wide cannot stand 11 abreast with their labels to the front inside 200 mm. The case therefore uses the layout real floppy files use:
- Two compartments side by side (left and right).
- Each compartment has **11 file-card slots from front to back**, at a 10.5 mm pitch.
- Disks stand with the shutter up and the label facing the front (+Z).
- The slot floor is a staircase that rises 0.6 mm per slot toward the back, so front disks sit lower. This is cosmetic only: at rest just the two front labels can be read, and the others show once a disk is lifted.

"Row-major, front first, left to right" is applied to this grid:
- disk 1 = front-left, disk 2 = front-right
- disk 3 = second slot left, disk 4 = second slot right
- … disk 21 = back-left, disk 22 = back-right

In general, disk n sits in slot `k = floor((n-1)/2)` from the front, in the left compartment when n is odd. The layout constants are at the top of `scripts/build.py`.

## Nodes

| Node | Parent | Origin / pivot | Notes |
|---|---|---|---|
| `NT31_Case` | – | bottom centre (0,0,0) | Base shell, staircase floor, slot ribs, centre divider, base hinge knuckles and pin |
| `NT31_Case_Lid` | NT31_Case | hinge line (0, 0.062, −0.073) | Smoke plastic hood (`alphaMode` BLEND, alpha 0.55). Rest = closed. **Open: `rotation.x` → −1.745 rad (100°)**; it swings up and back. |
| `NT31_Case_Lid_Hardware` | NT31_Case_Lid | same as lid | Opaque lid hinge knuckles and front latch tab |
| `NT31_Disk_1` … `_22` | NT31_Case | disk centre | 90 × 94 × 3.3 mm, all sharing one mesh, identity rotation. **Lift: `position.y` += 0.07**, which clears the slot ribs; with the lid open nothing else is in the path. |
| `NT31_Disk_N_Shutter` | NT31_Disk_N | shutter centre | Metal shutter |
| `NT31_Disk_N_Label` | NT31_Disk_N | label centre | Single-primitive paper label with its own material `NT31_Disk_N_Label` (texture `disk_label_N.png`), which can be swapped per disk |

## Materials

All materials are flat PBR: charcoal plastic (rough 0.62), a lighter inner plastic for the ribs and floor, smoke lid (rough 0.12, alpha 0.55), and metal hinge pin and shutters.

Geometry notes:
- Fixed inner parts are embedded 0.5 mm into the walls and floor, so no faces share a plane.
- The lid rim sits 0.3 mm above the base rim.
- The base and lid are real hollow shells (boolean cavity) with bevelled edges.
