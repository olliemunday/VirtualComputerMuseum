# Apple iMac G4 — 15-inch

Real-scale Blender model based on the supplied front, rear, and hero references.

## Deliverables

- `imac_g4.blend` — editable native model, organized collections, studio lighting, and cameras. Contains every revision below (v2–v10); the separate per-revision `.blend` files named in those sections were consolidated into this file and removed.
- `imac_g4.glb` — web export of the same model (see *Consolidation and glTF export*).
- `imac_g4_hero.png` — 1600 × 1800 hero render.
- `imac_g4_front.png` — 1400 × 1600 front render.
- `imac_g4_rear.png` — 1400 × 1600 rear render.
- `imac_g4_arm.png` — 1400 × 1400 arm and pivot detail render.

## Scale

- Overall enclosure width: **39.45 cm**
- Overall depth, including rear connectors: **28.02 cm**
- Overall height with the display tilted back 14° and the arm leaned forward 14°: **46.12 cm**

The rear I/O was rebuilt from `reference/rear-io.png` with actual dome recesses and, from left to right: reset pinhole, two audio jacks, two vertical FireWire 400 ports, Ethernet, centered three-lobed IEC C6 AC inlet, modem, three vertical USB ports, Mini-VGA, and power button. The order is mirrored correctly for the rear-camera view and all 13 positions are externally ray-cast visible. Port symbols are modeled geometry; FireWire, network, USB, AC, audio, and Mini-VGA internals were individually refined from enlarged reference crops. The lower vent row uses vertical slots.

The base uses a **270 mm nominal diameter**, **148 mm total height**, **13 mm cylindrical skirt**, spherical-cap housing, and **50 mm flat mounting crown**. The arm/display assembly was translated down 13 mm with the crown; the drive slot, logo, vents, and rear I/O were reseated on the revised surface. The flush socket, lower pivot, neck, and top cooling annulus are centered at X=0, Y=0, with the arm/display assembly shifted 5 mm forward to preserve its relative pose.
- Base diameter: **27.0 cm**
- Active LCD: **30.48 × 22.86 cm**, 15-inch diagonal, 4:3

## Model details

The model includes separate white polymer and clear acrylic display housings, a packed Aqua desktop texture, LCD glass, geometric Apple logos, and connector-level rear I/O. The white front bezel and restored rear shell both measure 36.60 × 28.90 cm. Their adjoining profiles use the same perimeter and meet at the bezel's rear plane for a seamless joint while remaining separately editable. The user-refined thin acrylic frame is preserved at 39.45 × 31.47 cm and surrounds the white front bezel. The display tilts backward by 14°, while the arm leans forward by 14°. The revised arm uses a single constant-diameter stainless casting with rounded ends and genuinely recessed circular pivot-cover cutouts. The covers measure 15.0 mm at the lower pivot and 14.2 mm at the upper pivot. Each is rotationally symmetric, with a flat center recessed by 2.20 mm from the arm crest and a uniform 0.60 mm-high domed perimeter. Full-depth arm pockets clear the entire dome; there is no raised boss, separate seam, or edge torus. Each cover has three actual 1.70 mm circular screw recesses arranged in an upright triangle, with metal heads and hex sockets visible inside, matching `reference/pivot_cover.png`. Both arm ends retain the original outer silhouette and include an 11.8 mm neck-width slot with a separate complementary hinge insert. A neck-attached lug, transverse barrel, and left/right internal pivot spindles sit behind the covers, based on `reference/arm-close.png`. The display-side pivot neck has the same 5.9 mm radius as the base neck and exposes the same 10.12 mm length; its total length is 26.22 mm. The display was subsequently moved 37 mm down its local vertical axis while the arm and upper hinge remained fixed. This raised the mounting disc from local Z −12 mm to +25 mm without changing the disc's world position or the exposed neck length. The base retains a shallow convex, upward-domed socket; the collar has been removed to match the real hardware.

The display assembly has a separate tilt pivot. The `Arm motion | lower hinge - rotate local X` empty controls the moving arm casting and hinge hardware; the vertical neck and flush planar socket remain fixed to the base. The `iMac G4 | 15-inch | metric master` empty parents the complete computer. Studio objects are isolated in their own collection for easy removal or export.

The LCD texture and Arial font are packed into the Blender file. Materials use metric-scale geometry and procedural PBR detail; no external assets are required to open or render the model.

## Rear I/O v2

A separate file; `imac_g4.blend` and `imac_g4.glb` are unchanged. Rebuilt against `reference/rear-io.png` by `.work/rebuild_rear_io_v2.py`:

- The dented shell area behind the ports was replaced with a clean patch on the dome's true profile, then real openings were boolean-cut for every port.
- Each port has a molded opening edge, a recessed bezel, and connector internals: security-lock dish and slot, headphone and speaker jacks, two FireWire 400, RJ45, charcoal three-pin cloverleaf AC inlet, RJ11, three USB-A, Mini-VGA, reset pinhole, and a push button with printed standby symbol.
- Legends were redrawn larger as flat geometry that follows the dome, in their own material (`15b | Rear I-O printed legends`).
- Added `Camera | rear I-O detail`. The mesh `Base | shell mesh | uncut I-O zone` (fake user) is the pre-cut shell the script restores before re-running.

## Hinge inserts v3

Built on the rear I/O v2 file by `.work/rebuild_hinge_inserts_v3.py`. The two neck hinge inserts were static slices of the arm, so they only matched at the rest pose. Each is now a crowned wheel turned about its pivot's X axis (radius 16.1 mm at the centre, 11.5 mm wide), following the arm's own cross-section, so it looks identical at every arm angle. The arm's slots were recut to match: a coaxial pocket 0.4 mm larger than the wheel plus a neck relief. The cutters (`Construction | lower/upper hinge wheel pocket & neck relief`) are parented to the arm-motion empty, replacing the old fixed slot boxes.

Neck travel allowed by the relief, measured from the arm's outward end direction toward the front: lower −20° to +92° (rest 14°), upper −20° to +100° (rest 62°). Change `sweep` in the script to alter it.

## Top air vents v4

Built on the hinge inserts v3 file by `.work/add_top_vents_v4.py`. Three rings of 30 round holes (90 total, 4.2 mm diameter) are cut into the dome crown around the arm socket, at radii 32, 40.4 and 48.8 mm from the dome axis (a hole-width gap between rings), identical all the way round. The inner and outer rings are aligned; the middle ring is offset by half a step. The holes are real pockets in the shell; `Top vents | 90 dark aperture floors` closes them 3.2 mm down. The script must be run on a shell without the holes (it reads the dome profile from the shell), so re-run it from the v3 file, not from v4.

## Base emblem v5

Built on the top vents v4 file by `.work/wrap_base_emblem_v5.py`. `Base | polished Apple emblem` was a flat 22.7 × 27 mm plate sitting about 0.6 mm off the dome. It is now 1.2× the original size (27.2 × 32.4 mm, 60% of an earlier 2× pass) and wrapped onto the dome's own profile, standing 0.3 mm proud all over with its underside 0.3 mm inside the shell. Its top edge sits where the top of the 2× version was (z ≈ 129 mm), so the emblem sits higher on the dome than the original. The flat original is kept as the mesh `Base | polished Apple emblem | flat original mesh` (fake user), so the script can be re-run with a different `SCALE`, `TOP_AT` or `PROUD`.

## Display depth and screws v6

Built on the base emblem v5 file by `.work/thin_display_screws_v6.py`.

- **Depth:** `Display | gently crowned rear shell` is 12 mm deep instead of 29.5 mm, so the whole display is 27 mm thick instead of 44.5 mm. The rear face, mounting disc, neck and upper hinge did not move; the front stack (bezel, acrylic, glass, gasket, `Display Output`, logotype, microphone) moved 17.5 mm back along the display's depth axis to meet it. The custom property `thin_rear_v6` on the display empty stops the shift being applied twice.
- **Screws:** `Display | 16 chrome perimeter screws` adds 3.6 mm chrome socket-head screws on the side band of the rear shell, four per edge (left, right, top, bottom), each in a 4.2 mm counterbore. The counterbores are a live boolean on the shell (`Perimeter screw counterbores`) using the hidden `Construction | display screw counterbores` object. Positions are the `SIDE_Z` and `EDGE_X` lists in the script.

## One-piece display housing v7

Built on the display v6 file by re-running `.work/thin_display_screws_v6.py` (screw lists reduced) and then `.work/merge_display_housing_v7.py`.

- **Screws:** three per edge instead of four (centre and ±100 mm on the sides, centre and ±125 mm on the top and bottom). The object is now `Display | 12 chrome perimeter screws`.
- **Seam:** `Display | continuous white front bezel` and `Display | gently crowned rear shell` were joined into one closed mesh, `Display | one-piece white housing`, with the mating faces removed, so there is no joint line round the edge. The bezel object no longer exists. The whole housing uses `01 | Snow-white injection molded polycarbonate`; `02 | Satin white rear display polymer` is no longer used on the display.

## Bezel logotype v8

Built on the display v7 file (edited directly in Blender, no script). `Display | iMac bezel logotype`:

- **Font:** Apple Garamond Light (from `~/Library/Fonts/AppleGaramond-Light.ttf`), packed into the file as `Apple Garamond Light | packed`. It was Arial; a first pass used the regular weight, which was too heavy.
- **Size:** 21.5 mm wide and 9.1 mm tall, up from 11 × 3.9 mm, centred left-to-right and in the white band below the screen.
- **Colour:** its own material, `15c | iMac logotype warm gray` (base colour linear 0.15, 0.145, 0.14), so the other printed legends that shared the old material are unchanged.

## Black screen and thinner screen surround v9

Built on the logotype v8 file by `.work/black_screen_thin_gasket_v9.py`.

- **Screen:** `Display Output` uses a new plain black material, `20c | Display output black`. The Aqua desktop material and its packed texture stay in the file (fake user) but are no longer assigned.
- **Screen surround:** the dark border round the LCD (`Display | graphite LCD gasket`) is one third of its previous width: 1.5 mm at the sides and 1.2 mm top and bottom, down from 4.6 mm and 3.7 mm. Its outer edge is now 307.9 × 231.1 mm. The white housing and its opening are unchanged.

## Recessed screen v10

Built on the screen v9 file by `.work/inset_screen_v10.py`. This file also carries the removal of `Display | Glass` (done by hand; the iMac G4 had no cover glass), which is not in the v9 file on disk.

- `Display Output` and `Display | graphite LCD gasket` moved 3.45 mm back, so the screen surface now sits 3 mm behind the front face of the white housing instead of on top of it.
- The housing's screen opening was widened from 307.2 × 229.4 mm to 307.8 × 231.0 mm so the dark surround fits inside it with no gap. The custom property `screen_inset_v10` on the display empty stops the move being applied twice; change `INSET` in the script for a different depth.

## Two-piece base v11

*The construction below still stands, but v12 changed the dome shape and several of these dimensions; where they differ, v12 is current.*

Built in `imac_g4.blend` by `.work/rebuild_base_v11.py`, against photos of the real base (front, underside, rear I/O). It replaces the 13 mm cylindrical skirt, the 12.5 mm witness line and the decal vent row described under *Scale*.

- **Seam:** the base is now two parts that meet at a parting line 30 mm above the desk. `Base | flowing hemispherical polycarbonate shell` ends there in a 0.4 mm filleted lip; the new `Base | vented lower housing` starts 0.35 mm below it with a matching lip. `Base | perimeter molding witness line` is now the dark strip at the back of that gap.
- **Lower housing:** continues the dome's sphere down to its equator (15.3 mm), then curves under on an ellipse from 12.5 mm to a flat rim at 1.2 mm round the access plate. The dome keeps its shape; it is re-meshed below 62 mm.
- **Optical drive door:** a rounded opening (136 × 24 mm along the skin, 10 mm corners) is meshed into the front of the dome, its lower edge 34.4 mm up, leaving a 4 mm strip above the seam. `Optical drive | flush tray door` is a separate 133.7 × 21.7 mm panel on the same sphere in the same plastic, flush with the dome, with the same 0.35 mm gap and 0.4 mm edge radii as the seam. `Optical drive | door parting line` is the dark strip at the back of that gap. The sleep light sits in the strip below the door.
- **Vents:** 88 real slots (4.4 × 11.9 mm) are cut into the curve-under, so they sit underneath and only show as notches from the side. `Base vents | molded aperture rims` is the grey band just inside each slot and `Base vents | 88 inset apertures` the dark walls and floor behind it.
- **Rear I/O:** ports moved down 15.5 mm into the lower band (centre height 16.5 mm, was 32) and legends down 17.5 mm (36 mm, was 53.5), so the seam runs between them as on the real machine. The connectors are rebuilt by the v2 builders, which the v11 script loads from `rebuild_rear_io_v2.py`; shapes, order and angles are unchanged. Openings are now cut in the lower housing, not the dome.
- **Underside:** `Base | recessed underside plate` is 232 mm across (was 255) in a new material, `09 | Spun aluminium access plate`. The four captive screws moved out to 109 mm radius and sit 0.3 mm proud of the plate instead of 0.8 mm. `Base | continuous non-slip rubber foot` is a 2.2 mm ring at 117.6 mm radius, between the plate and the slots. `Underside | product identification` was floating 0.8 mm below the plate facing upward; it now sits on the plate facing down.

The script is idempotent and every dimension above is a named constant at the top of it. The skin of the lower housing, the door and the dome below 62 mm carry exact surface-of-revolution normals so the cut openings shade cleanly. `Base | shell mesh | uncut I-O zone` (the v2 backup) predates this and should not be restored.

## Dome and base dimensions v12

Built in `imac_g4.blend` by `.work/rebuild_base_v12.py`, which replaces the v11 script (same construction, plus the dome top, vents, socket, emblem and the arm/display height) and regenerates the whole base from the constants at its top. It also supersedes *Top air vents v4* and *Base emblem v5*.

The dimensions come from two photos: a three-quarter view of an assembled base on a table and a view from above of a bare dome shell. A pinhole camera was fitted to each (outline, seam and vent rings), and the dome profile was solved from both together. `.work/base_v12_overlay_front_photo.png` and `.work/base_v12_overlay_shell_photo.png` show the finished model's outlines projected back onto the photos.

| | v11 | v12 |
|---|---|---|
| Base height | 148 mm | 144 mm |
| Dome shape | sphere, R 135.0 | ellipsoid: 135.0 radius at 15.3 mm, vertical semi-axis 130.6 |
| Parting seam | 30 mm | 28.2 mm |
| Socket opening | 50 mm | 46 mm |
| Top vent rings (radius) | 32 / 40.4 / 48.8 mm | 32.2 / 42.2 / 52.2 mm |
| Holes per ring | 30 / 30 / 30 | 20 / 25 / 30 |
| Hole diameter | 4.2 mm | 5.0 mm |
| Drive door opening | 136 × 24 mm, 4.4 mm above the seam | 160 × 24.5 mm, 9 mm above the seam |
| Apple emblem | 27.2 × 32.4 mm, centre at 118.5 mm | 29.4 × 35 mm, centre at 105.7 mm |
| Port / legend centre height | 16.5 / 36 mm | 15.5 / 34.2 mm |

- **Accuracy:** the outline and seam fix the height to about ±2 mm; the answer moves with the assumed camera distance (140 mm at 0.65 m, 145.5 mm at 2 m or more), and the joint fit with the shell photo gives 143.6. The vent ring radii, hole counts and the hole positions round the rings are read directly off the shell photo and are good to about 0.5 mm. No published figure for the base height was found; Apple only gives the 270 mm diameter.
- **Top vents:** the inner and outer rings have a hole on the front centreline and the middle ring is offset half a pitch, so the pattern is symmetrical left to right. The holes are meshed into the dome (the cap inside 58.5 mm radius is triangulated round them), each with a 3.4 mm white wall; `Top vents | 75 dark aperture floors` replaces the 90-floor object.
- **Arm and display:** `Arm | dished base socket` is 45.8 mm across and flush with the new crown; the lower hinge parts, `Arm motion | …` and `Display assembly | …` moved down 4 mm with it, so the arm geometry is unchanged and the machine's overall height is 45.72 cm.
- **Emblem:** re-wrapped from the flat original mesh by the v12 script; the object's origin is now on the skin at the emblem's middle.
- **Normals and UVs:** the whole dome skin, the door and the lower housing carry exact surface-of-revolution normals. The dome's `UVMap` is now a plain cylindrical map (angle, height).

## Optical drive internals v13

Built in `imac_g4.blend` by `.work/add_optical_drive_v13.py`, which reads the base profile and door dimensions from the v12 script. **Run it again whenever v12 is re-run** (v12 writes the door back in base coordinates; v13 moves it onto the hinge). The closed model looks the same as before; the parts exist so the app can animate the drive opening. `.work/v13_drive_closed.png` and `.work/v13_drive_open.png` show both poses.

| Object | Parent | Role |
|---|---|---|
| `Optical drive | door hinge | rotate local X` (empty) | master | door pivot, 7 mm below the opening and 2.5 mm behind the skin |
| `Optical drive | flush tray door` | hinge empty | the door; its origin is now the pivot |
| `Optical drive | door hinge carrier` | hinge empty | white plate with raised frame and two goose-neck arms behind the door |
| `Optical drive | tray | slide local Y` (empty) | master | tray motion; sits at the tray's front lower edge |
| `Optical drive | disc tray` | tray empty | 128 × 150 mm black tray with 120 and 80 mm disc recesses, pickup opening, finger holes |
| `Optical drive | bay interior` | master | static dark tunnel from the opening's inner lip to a bezel, then the drive cavity |

- **Animation:** rotate the hinge empty about its local X from 0° to 115°, then move the tray empty 140 mm along −Y; reverse to close. Both limits are stored as custom properties on the empties (`Open rotation X (deg)`, `Open location Y offset (mm)`) and summarised in `Optical drive rig` on the master.
- **Clearances:** checked by intersection test in 5° and 10 mm steps. The door and carrier clear the dome, lower housing, bay and closed tray through the whole swing. The tray clears the door only once the door is past 105°, so the door must finish opening before the tray moves.
- **Simplification:** the door turns about a single fixed axis. The real mechanism is not modelled, and the carrier's arms end in knuckles inside the bay rather than on a physical hinge pin.
- **Materials:** the tray uses a new `18 | Optical tray black ABS`; the bay reuses `05 | Depth inside vents`.

## Consolidation and glTF export

The v10 file was saved as `imac_g4.blend`, replacing the original, and the nine older `.blend` files (original and v2–v9) were moved to the Trash. The scripts in `.work/` and the preview images are kept.

`imac_g4.glb` was last re-exported on 2026-11-16 from the saved file with the v11–v13 work in it: 166 nodes, 161 meshes, 23 materials, about 8.8 MB, Y-up, modifiers applied, no animations. Custom properties are now written as glTF `extras`, so the drive limits travel with the file. Only the `iMac G4 | 15-inch | metric master` hierarchy is exported; studio lights, cameras, the cyclorama and the hidden `Construction | …` cutters are left out.

- **Drive rig in glTF axes:** the file is Y-up, so the door still opens by rotating `Optical drive | door hinge | rotate local X` +115° about X, but the tray's 140 mm slide (Blender −Y) is **+0.140 along glTF Z** on `Optical drive | tray | slide local Y`. The `extras` on that node keep the Blender wording.
- The file contains no image texture. The only one in the model was the Aqua desktop on `Display Output`, which is now plain black (`20c | Display output black`). `Display Output` keeps its UV map, so a screen image can be applied to it at runtime.
- Three materials (`01`, `02`, `14`) drive roughness and bump from procedural noise, which glTF cannot carry. For the export only, roughness is written as the constant mid value (0.255, 0.31, 0.76) and the bump is dropped; the `.blend` materials are unchanged. Exporting straight from the file without this step writes roughness 1.0 for those three.
- `imac_g4_glb_check_front.png` and `imac_g4_glb_check_rear.png` are renders of the `.glb` re-imported into an empty scene.


## Two-layer base v14

Built in `imac_g4.blend` only (the `.glb` files and `imac_g4.optimized.blend` are not updated). The base is now a white core under a frosted translucent layer. The outer shape is unchanged: no vertex of the existing base meshes moved.

- **Outer layer:** `Base | flowing hemispherical polycarbonate shell`, `Base | vented lower housing` and `Optical drive | flush tray door` keep their meshes and take a new material, `01a | Base frosted translucent polycarbonate layer` (transmission 0.72, roughness 0.34, IOR 1.585, no coat). They have shadow visibility off, so the core takes direct light and casts the shadow.
- **Core:** `Base | white inner core | dome`, `Base | white inner core | lower housing` and `Optical drive | white inner core | tray door` are copies of those meshes moved 1.6 mm inward along the dome profile normal, in `01b | Base opaque white core`. Hole walls on the core are set back a further 0.4 mm so they sit behind the outer walls, and open edges are closed back up to the outer skin edge. The door core is parented to the door hinge.
- `01 | Snow-white injection molded polycarbonate` is unchanged and still used by the display housing and the door hinge carrier.
- **Optimised file and export (2026-11-20):** the three cores, the door and the door hinge carrier were appended from `imac_g4.blend` into `imac_g4.optimized.blend`, replacing `Merged | Optical drive | 01 | …` (door and carrier are separate objects again, same hinge parent). 52 nodes, 24 materials, 292,143 triangles (was 48 / 22 / 214,242). Exported with the Blender glTF exporter, Y-up, extras on: `imac_g4.optimized.nodraco.glb` (8.1 MB) and the Draco copy at `3d-web/public/imac_g4.glb` (1.1 MB). The outer layer is written as `KHR_materials_transmission` 0.72 with IOR 1.585; shadow visibility does not travel with glTF. `imac_g4.glb` (the unoptimised export of the master) was not redone.
- The previous optimised blend and both previous GLBs are in `_archive-2026-11-20/`.
