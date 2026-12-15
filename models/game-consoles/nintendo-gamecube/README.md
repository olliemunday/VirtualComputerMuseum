# Nintendo GameCube (DOL-001, Indigo)

Procedural Blender model, same pipeline as `../sega-saturn/`.

```
blender --background --factory-startup --python scripts/build.py     # -> nintendo-gamecube.blend + textures/src/ decal sheets
blender -b nintendo-gamecube.blend -P scripts/bake.py                # -> textures/gamecube_{body,lid,trim}_*.png + nintendo-gamecube.glb (~65 s)
blender -b --factory-startup -P scripts/render.py -- OUT_DIR front34 rear34 open --glb nintendo-gamecube.glb
```

The GLB is not copied to `3d-web/public/`. `3d-web/src/machines.ts` lists the GameCube once `nintendo-gamecube.glb`
is there (then run `3d-web/build.sh`).

## Frame and nodes
Metres, Z up, origin bottom centre, front (controller ports) = -Y. All parts hang off `GameCube Root`.

| Node | Use |
|---|---|
| `GameCube Lid` | origin on the hinge line at the rear; turn about -X to open (about 50 deg in the photo). Carries the nameplate, the ring and release tabs under it, hinge arms, damper rack. |
| `GameCube Open Button`, `Power Button`, `Reset Button` | origin top centre; sink along -Z |
| `GameCube Spindle` | origin on the motor axis |
| `GameCube Power LED` | crescent lens in a bite out of the lid's front edge, standing on the lid seat; own flat material, emission colour orange at strength 0 |
| `Body`, `Faceplate`, `Controller Ports`, `Handle`, `Drive`, `Rear Ports`, `Feet` | static |

## Where the sizes come from
Published envelope 150 x 161 x 110 mm. Everything else is measured off `reference/photos/` with a pinhole camera
fitted to the box corners of `Console-FR` (8 px rms, about 0.5 mm). Findings:

- Width 150, depth 161 fits; the other way round does not (38 px rms).
- The shell is about 156 mm deep in plan. The faceplate bulges 5.5 mm forward of it, which makes up the 161.
- Nameplate 80 mm across, centred. Lid 116 mm wide, runs to the rear edge. Its front edge is an arc (R 300): 15.5 mm behind the shell front at the centre, 19 mm at the buttons.
- Buttons: Power rear-left (grey), Reset front-left, Open front-right; 15 mm caps, centres on the lid's edge lines.
- Faceplate 116 x 61 mm, sockets 28.7 mm apart at z = 67, memory slots under sockets 1-2 (A) and 3-4 (B).
- Side grilles 8 x 8 cells at 6.7 mm pitch; seam between the shells about 23 mm up.
- Rear from the flat Platinum rear photo (not stored here): handle 126 mm wide, DC in, analog and digital AV, 10 vent slots.

## Simplified or guessed
- Disc bay (redone 2026-11-20). Laid out from two photos, each with a fitted pinhole camera and rectified to a top-down view: the Evan-Amos open-lid photo and Ray Dehler's bare top shell. Depths come from the parallax between the two, good to about 2 mm.
  - Lid seat 3.3 mm below the top, all round the opening.
  - Dish round the disc: R 51 about the disc axis (x 2.5, y -8.5), 5 mm below the seat. It leaves a seat 3 mm wide at the front, 10 mm on the left, 5 mm on the right.
  - Hole down to the drive: R 45, running back between two flats to the rear bridge. Bridge slopes down into the hole; hinge trough behind it.
  - Stepped channel beside the Power button, slot for the lid's damper rack on the right.
  - Drive: black cover 14 mm down, keyhole island, pickup track with sled and lens, lid-switch window, turntable at 100.3, spindle cap at 105.3.
  - Small details (added 2026-11-20, second pass): pocket right of the bridge that leaves the right seat as a raised tongue, a slot in each side seat, lid latch in its slot beside Open, peg hole behind Reset, round boss on the dish floor, hinge pin. Drive island reshaped from the rectified photo (round the hub, then a wide band to the rear with the pickup track on its left), groove round the turntable, lens with bright ring, lid-switch window in the rear-left corner.
  - Guessed: bridge slope, channel shape, trough and pocket depths, drive cover under the shell rim, latch shape. Left out: hinge springs, the lid's latch hook, fillets on the moulded edges.
- Lid: flat 2.9 mm panel. Under it the nameplate ring, two release tabs, both caution labels, hinge arms and the toothed rack. Hinge springs and the latch hook are not modelled. Real maximum opening angle is not known.
- Underside: the three expansion bay covers, rating label and serial sticker are texture only; label text is a stand-in.
- The two cover tabs low on the right side wall are missing. The left wall's arch notch is modelled.
- Lid underside label text is partly a stand-in.
