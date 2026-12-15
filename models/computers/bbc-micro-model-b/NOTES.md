# NOTES: BBC Micro Model B (Type 1) + Cumana flat dual drive

Draft built and finished on 2026-11-21. Sources: model-brief.md, with decisions.md taking priority where they differ.

## Files
- `bbc-micro-model-b.blend`: the finished scene. Booleans are applied, the cutters are deleted, and every mesh is UV-unwrapped.
- `bbc-micro-model-b-draft.blend`: a copy of the draft scene, with live booleans and no UVs.
- `scripts/build_final.py`: rebuilds the finished scene from nothing.
  - Run: `blender -b --factory-startup --python scripts/build_final.py -- [--no-render] [--live] [--only=cam1,cam2]`.
  - `--live` keeps the booleans live for parametric edits (last tested in feedback round 1 (9,028 tris before apply), not re-run in round 2; note it saves over `bbc-micro-model-b.blend`, so re-run the normal build afterwards). That output is not UV or bake ready. It also never creates the `print` UV layer, so prints do not show in live mode.
- `scripts/build_draft.py`: the draft build, unchanged.
- `textures/*.png`: RGBA print atlases, rendered by the script (see below).
- `fonts/`: Inter and Source Serif 4, both SIL OFL 1.1, with their licence files.
- `renders/final/`: 12 views.
  - `front`, `side_left`, `top`, `three_quarter`, `rear`.
  - Close-ups: `close_keyboard`, `close_rear_plate`, `close_underside`, `close_cumana_front`, `close_rear_mains` (mains hole, rocker, On/Off), `close_disc_cable` (ribbon run to the drive), `close_cumana_rear` (drive rear panel, same viewpoint idea as the user photo).
- `renders/draft/`: the draft views.

## How it was built
- Built headless with `blender -b --factory-startup`. The live Blender MCP session had someone else's unsaved file open (models/game-consoles/atari-pong), and it was never touched.
- **Axes:** Blender Z-up, metres, floor at z=0 (the bottom of the feet). The machine's front faces -Y, and +X is to the right as you look at the front. The glTF exporter's default +Y-up conversion gives front = +Z.
- **Origins:** the `bbc_micro` root is at the floor centre of the computer. The `cumana_drive` root is at the drive's floor centre, placed 50 mm to the right of the BBC with the front faces aligned. Move either root freely.
- **Booleans:** EXACT booleans cut the holes and pockets: case, fascia vents, vent insert, Cumana body and bezel, DIN pin holes, the BNC insulator, the mains lead hole (`cut_mains_lead_exit`) and the Cumana cable entry (`cut_cumana_cable_entry`).
  - The script applies them, cleans the result (merges verts within 0.005 mm, dissolves degenerate geometry, removes unused material slots) and then deletes all cutters.
  - The reason for applying now is that UVs only make sense on the final topology.
  - After the apply, the result has 0 non-manifold edges.
- **Shading:** smooth shading on every mesh, with a `sharp_edge` attribute on edges sharper than 35 deg. glTF keeps the split normals.
- **Triangles:** 10,730 in total (11,066 after round 2, 8,734 after round 1, 8,342 before it). The draft had 15.5 K, of which the owl alone was 8.65 K.

| Part | Triangles |
|---|---|
| 74 keycaps | 2,072 |
| `bbc_case` | 1,270 |
| Cumana (all parts, incl. new rear panel) | 2,800 |
| DIN sockets | 1,554 |
| Screws | 308 |
| BNC | 408 |
| Disc ribbon + connector A | 480 (380 + 100) |
| `bbc_fascia_clear` (clear cover) | 352 |
| Mains grommet | 160 |
| Everything else | rest |

## Hierarchy (names for later wiring)
- `bbc_micro` (empty, root)
  - `bbc_case`
  - `bbc_foot_{fl,fr,rl,rr}` (share one mesh)
  - `bbc_underside_screws`
  - `bbc_label_warning`, `bbc_label_aux`
  - Rear sockets: `bbc_port_{uhf_out,video_out,rgb,rs423,cassette,analogue_in}`
    - `bbc_port_video_out_insulator` is a child of `bbc_port_video_out`.
  - Mains: `bbc_power_switch` (rocker, origin at its pivot, turns about X), `bbc_power_switch_housing`, `bbc_mains_grommet` (hollow sleeve round the open lead hole; the lead itself was removed)
  - Disc cable: `bbc_cable_disc_ribbon`, `bbc_cable_disc_connector_a` (IDC on the underside 'disc drive' header), no connector at the drive end (round 3): the ribbon disappears into an open slot at the top corner of the Cumana rear panel. All three are children of `bbc_micro`, so moving the drive root leaves the cable behind: re-run the script with a new drive position instead.
  - `bbc_top_frame` (empty, tilted 4.64 deg to the lid slope; local y runs up the slope, local z is normal to the lid)
    - `bbc_fascia_strip` (opaque print layer), `bbc_fascia_clear` (raised clear cover over strip + vents), `bbc_vent_insert`, `bbc_rib_block`
    - `bbc_led_cassette_motor`, `bbc_led_caps_lock`, `bbc_led_shift_lock`. Each has its own `*_mat` with emission strength 0.
    - `bbc_keyboard` (empty) holding 74 `bbc_key_<label>`. Each key's origin is at its base centre, so a press is a move along local -Z.
      - Each key now has its own mesh with its own legend UVs.
      - The labels are the same as in the draft: f0..f9, break, escape, 0..9, minus, caret, backslash, left, right, tab, q..p, at, bracket_left, pound, up, down, caps_lock, ctrl, a..l, semicolon, colon, bracket_right, return, shift_lock, shift_left, z..m, comma, period, slash, shift_right, delete, copy, space.
- `cumana_drive` (empty, root)
  - `cumana_body`, `cumana_bezel`, `cumana_shutter_{1,0}`
  - `cumana_label_{1,0}`, `cumana_numbox_{1,0}`
  - `cumana_lever_{1,0}` (origin at the pivot hub)
  - `cumana_led_drive{1,0}` (separate materials)
  - `cumana_foot_*`
  - Rear (round 2): `cumana_rear_panel` (black panel 4 mm under the lid/sides), `cumana_fuse_holder`, `cumana_power_switch` (red lit rocker, origin at its pivot, turns about X; own material `cumana_power_switch_mat`, emission 0.8 = on), `cumana_power_switch_bezel`, `cumana_rear_label`, `cumana_heatsink_{1,2,3}`, `cumana_mount_plate_{1,2}`, `cumana_screws`, `cumana_switch_{0,1}` (slide levers, origin at the slot centre; the mesh sits +2.8 mm up = '80', move the lever to -2.8 mm in local Z for '40'), `cumana_mains_grommet` (hollow ring round an open dark lead hole; the lead was removed in round 3).
  - Drive 1 is the left drive and drive 0 the right.
- `render_rig`: floor, lights, cameras and camera targets. Leave it out of the GLB.
- **Removed since the draft:** `bbc_owl`. The owl is now printed in the fascia strip texture (0 triangles).
- **Removed in the feedback round:** `bbc_mains_lead`.
- **Removed in feedback round 3:** `bbc_cable_disc_connector_b`, `cumana_mains_lead`.
- **New in feedback round 2:** `bbc_fascia_clear` and all the Cumana rear objects above.
- **New since the draft:** `bbc_cable_disc_ribbon`, `bbc_cable_disc_connector_a`, `bbc_vent_insert`, `bbc_label_warning`, `bbc_label_aux`, `bbc_port_video_out_insulator`, `cumana_shutter_{1,0}`.

## UVs and materials (bake-ready)
- **`UVMap`** is the bake layout.
  - Every mesh except the keycaps uses Smart UV Project (60 deg), packed, non-overlapping and inside 0..1.
  - The keycaps use a shared legend atlas (`textures/bbc_key_legends.png`, 256 mm square at 12 px/mm, 16 mm cells).
    - Each cap top maps to its own cell.
    - Cap sides share plain cells in the empty bottom row: one for the black caps (1..15 mm) and one for the red caps (17..31 mm). That overlap is intended, because the sides are plain colour, and a base-colour bake keeps red and black apart.
  - The four BBC feet share one mesh and so one UV layout, as do the four Cumana feet. That is intended, since they are plain rubber.
- **`print`** is a second UV layer on the objects that carry printing: `bbc_case`, `bbc_fascia_strip`, the two underside labels, the Cumana labels, the number boxes, `cumana_rear_label`, `cumana_rear_panel` and `bbc_cable_disc_ribbon`.
  - It is a planar projection of the printed faces onto their atlas.
  - Faces with no print sit at (-1, -1). Clip extension then returns the base colour there.
  - Exception: the ribbon's `print` layer runs u 0..1 across the width (u=1 is the red pin-1 edge) and v = length / 10 mm, with Repeat extension, so its 10 mm tile repeats along the cable. Fold edges and side walls also sample the tile.
- **Materials:** all are Principled BSDF with roughness and metallic from brief section 6.
  - The fascia strip is dark `#3a3a40` with clearcoat 1.0 (opaque print layer). Above it, `bbc_fascia_clear` uses material `bbc_fascia_clear`: Principled, dark grey-green base `#262c2c`, alpha 0.2, roughness 0.03, IOR 1.49, alpha-blend render method; its vent-slot walls use the same clear material. Checked: the glTF exporter writes it as `alphaMode: BLEND` (no transmission extension needed). A transmission version was tried and hid the print in EEVEE.
  - Metal parts have metallic 1.0.
  - Printed materials use: Base Color = mix(base RGB, atlas RGB, atlas alpha), with the atlas read through the `print` UV. The keycaps read it through `UVMap`.
- **Print atlases** (`textures/`):

| File | Content | Resolution |
|---|---|---|
| `bbc_key_legends` | key legends, 12 px/mm | 3072 x 3072 |
| `bbc_fascia_print` | text + owl, 10 px/mm | 3680 x 305 |
| `bbc_led_labels` | LED labels | 1560 x 240 |
| `bbc_rear_plate_print` | rear plate text, 20 px/mm | 5860 x 860 |
| `bbc_mains_panel_print` | On/Off and the blank rating label, 20 px/mm | 1260 x 740 |
| `bbc_underside_strip_print` | underside strip labels | 3500 x 150 |
| `bbc_label_warning_print` | warning label | 3000 x 500 |
| `bbc_label_aux_print` | aux power label | 610 x 240 |
| `cumana_label_print` | Cumana logo label | 1140 x 320 |
| `cumana_rear_label_print` | rear rating label (logo, wordmark, address, rating), 30 px/mm | 1332 x 945 |
| `cumana_rear_panel_print` | '0 DRIVE 1' / '80' / '40' on the switch recess, 30 px/mm | 720 x 855 |
| `cumana_numbox_print` | 2 cells: "1" and "0" | 800 x 480 |
| `bbc_ribbon_cable` | 34 conductors (33 grooves), red stripe; 43.18 x 10 mm tile, 40 px/mm | 1727 x 400 |

  - They are rendered in a throwaway Workbench scene (flat light, Standard view transform, transparent film) from the fonts and simple shapes. No photo pixels are used (M4).
  - Image paths in the .blend are relative (`//textures/...`).

## What was done in the finish stage
1. **Fascia print:** "British Broadcasting Corporation" and "Microcomputer System" in Source Serif 4 small caps, plus the owl.
   - Positions and widths come from an I25 native-res crop: both lines span u 91 to 152, with centres 6.5 and 20.9 mm from the strip's back edge.
   - The owl is 14.3 x 17.6 mm, centred at u 161.2.
   - LED labels ("cassette motor", "caps lock", "shift lock") are lowercase Inter on the recess floor, 7.1 and 10.8 mm behind each LED. "cassette" is 16 mm wide.
2. **Key legends** (read from I25/I26):
   - f0 to f9: italic serif f with a subscript digit; f0 uses a slashed zero.
   - Stacked symbol pairs on the number row and punctuation keys. The 0 key shows a slashed 0.
   - Arrows, @, letters.
   - Small-caps words: ESCAPE, TAB, CTRL, RETURN, SHIFT, DELETE, COPY, BREAK.
   - CAPS LOCK and SHIFT LOCK on two lines. Spacebar blank.
3. **Rear plate:**
   - Port labels: UHF out, video out, RGB, RS423, cassette, analogue in, econet.
   - "Designed by **Acorn Computers Limited, Cambridge, England**  (c)1981 Registered design."
   - Mains panel: "On" and "Off" beside the rocker (as in the rear photo), and a blank rating-label area (brief: not legible).
4. **Socket detail:**
   - DIN sockets: metal shield ring, dark insert with real pin holes, and a key notch at the top. RGB is 6-pin, RS423 is 5-pin domino, cassette is 7-pin.
   - BNC: hex nut on the plate, hollow bayonet sleeve, two bayonet studs, and a PTFE-colour insulator with a real centre hole.
5. **Underside:**
   - Strip labels: "tube" with a circle mark, then a triangle before each of 1MHz BUS, user port, printer and disc drive.
   - 7 bracket screws.
   - Black warning/serial label: warning and caution text, a blank serial-number box, small print shown as bars, and "Industrial design by Allen Boothroyd".
   - Aux power label.
   - Both labels are 0.7 mm slabs, buried 0.2 mm in the base so no faces are coplanar.
6. **Cumana:**
   - Our own simplified logo: three nested C rings plus a bold red "CUMANA".
   - White number boxes with "DRIVE" and a red 1 (left) or 0 (right).
   - Per-drive door detail (I09): a central door panel and a lower-right block, both 1 mm recesses.
   - A slot shutter 5 mm inside each slot.
   - LEDs are kept above the left end of each slot. I09 shows a small dark spot there, so they are plausible but still unverified.
7. **Key opening:** now a clean stepped outline matching the S35 9-2 exploded view.
   - It is four boxes: the f-row notch at the back, the BREAK/arrow step at the back right, the row 3 to row 4 step on the right, and the spacebar notch at the front.
   - The draft had per-row jaggies.
   - The outer recess stays a plain rectangle, as in I25.
8. **Seam:** now slopes.
   - It is 1 mm tall at z 16.5 on the front.
   - It runs up the sides to z 55.5 at the rear, about 2 mm above the rear plate (wc_BBC_Micro_rear.jpeg).
   - This matches the S35 9-3 wedge-shaped lower case.
9. **Vent block:** the 7 slots now sit in a light-grey insert (`bbc_vent_insert`, `#a9a9a4`) at the left end of the strip, which matches I25.
10. **Owl:** replaced with our own dot-grid rebuild.
    - 98 dots on a checkerboard grid, pitch 0.834 mm, dot diameter 1.1 x pitch, so the dots are separate as in the photos.
    - It is in the fascia texture, so it adds 0 triangles. The SVG is no longer read.

## Feedback round (2026-11-21)
1. **Mains lead removed, hole kept.**
   - `bbc_mains_lead` is gone. The exit is a real 6.8 mm hole (`cut_mains_lead_exit`, 12 mm deep into the case) at X(385), z 17, which reads as a dark recess.
   - It sits inside a hollow black grommet sleeve (`bbc_mains_grommet`, 9 mm OD, 6 mm bore). The rocker `bbc_power_switch` is unchanged. See `close_rear_mains`.
2. **Rear plate and mains text redone** against wc_BBC_Micro_rear.jpeg (1920 px; case 88..1772 px = 4.06 px/mm across, about 4.3 px/mm down).
   - **Cause of the old soft, small text:** the script's cap-height table assumed 0.727 (Inter) and 0.670 (Source Serif) cap height per em. Measured in Blender, an "H" at size 1 is 0.509 and 0.506 high. So every atlas drew text about 30% smaller than its nominal cap. Round 1 fixed this for the rear plate and mains only; round 2 fixed it for every atlas (see below).
   - Port labels are centred over each socket at the measured photo widths (UHF out 8.6, video out 11.8, RGB 7.6, RS423 10.3, cassette 15.5, analogue in 22.0, econet 12.3 mm). Cap height 2.2 mm, caps centred at z 34.4. Each label is stretched or squeezed toward the photo width, clamped to 0.85 to 1.15x so letter shapes stay true. Five of seven hit the clamp (UHF out is squeezed to 0.85x, about 1 mm over; RGB, cassette, analogue in and econet are stretched to 1.15x, 1 to 3 mm short), so labels land within about 15% of the photo widths.
   - The text line sits at z 40.9 (caps centre):
     - "Designed by": d 68.2 to 89.8, cap 2.6.
     - **"Acorn Computers Limited, Cambridge, England"** in heavier Inter (bold 0.1): from d 91.6, fitted to 107.2 mm, cap 2.7. The original bold face is wider than Inter, so this line runs at the 1.3x stretch limit.
     - "(c)1981 Registered design.": d 203 to 252.2, cap 2.6.
   - Mains panel: "On" and "Off" at cap 2.7 beside the rocker, plus a blank rating rectangle (re-aligned in round 2).
   - Both atlases were raised from 10 to 20 px/mm (5860 x 860 and 1260 x 740). Fonts are still Inter (OFL). See `close_rear_plate` and `close_rear_mains`.
3. **Cumana rear: plain** (superseded in round 2 by the detailed rear panel from the user's photo).
4. **Disc drive ribbon cable** (`bbc_cable_disc_ribbon`, `_connector_a`, `_connector_b`; 496 tris total in round 1, now 380 + 100 + 72 after the round-2 re-route, 0 non-manifold edges, both UV layers on the ribbon, `UVMap` on the connectors).
   - **Ribbon:** a 34-way flat ribbon, 34 x 1.27 = 43.18 mm wide and 0.9 mm thick. It is a closed swept box, so it is manifold and has real thickness. Grey `#aeb0aa`, with the 34 conductors and the red pin-1 stripe in `textures/bbc_ribbon_cable.png` (33 grooves).
   - **Connector A:** a 34-way IDC socket body (48.5 x 8.9 mm), polarising key, cover and two latches. It plugs into the underside 'disc drive' header at X -133, Y0+38.5, next to its strip label and between the bracket screws.
   - **Route** (about 0.83 m), as one flat ribbon would be laid on a desk:
     - It leaves the socket heading back (+Y) at z 4 under the case.
     - An S-curve takes it down to the desk.
     - It runs back past the rear of the BBC to y 206.
     - **Flat 45 deg fold 1** turns it +X along the rear of both units.
     - **Flat fold 2** turns it -Y towards the drive.
     - An S-bend lifts it to the drive entry (round 2: z 44.5 at the top corner of the rear panel, run behind both units moved to y 232).
     - The folds are real half-cylinder fold edges (r = 0.45 mm), with the upper layer raised 0.15 mm clear of the lower one. They are flat folds, not twists: the red stripe swaps side after each fold, as on a real folded ribbon.
   - **Connector B** (round 2) was a low-profile IDC with a clamp in the entry slot; **removed in round 3** (see below).
   - **Accuracy basis:**
     - S09 (Cumana dual drive datasheet, `reference/extracted/S09_cumana_dual_drive_datasheet.md` l.58-59) says the drive is connected by "34 way ribbon cable", inserted into the cabinet and secured by a cable clamp. That is the basis for the fixed, unlabelled entry.
     - S27 (service manual sec 2) lists the disc interface among the connectors.
     - The underside strip's "disc drive" label (underside reference photo, already modelled) places connector A.
     - 34 x 1.27 mm pitch and the 34-way IDC body size are the standard ribbon and IDC dimensions.
   - **Estimates (no source photo shows them):** the exact route and length, both folds, the grey-with-red colour (the usual Shugart ribbon look), the ribbon thickness, the socket position on the board (from the strip label), the entry height and side on the Cumana rear, and connector B's shape.
   - **Clearances:** the ribbon passes under the aux label region on the desk, below the case. It is clamped 0.2 mm into both connector covers, an intended intersection, so no faces are coplanar. Checked on the final .blend: every face of the three cable objects against every other visible mesh face (normals parallel within 0.00001, all vertices within 0.05 mm of the plane, in-plane bounding boxes overlapping) gives 0 hits.

## Feedback round 2 (2026-11-21)
1. **Cap-height fix for every print.** `a_text()` now always uses the measured cap heights (`CAP_TRUE`: Inter 0.509, Source Serif 0.506 per size unit), so every `cap` value in the script is a true printed cap height in mm. The atlas renderer now reports any text outside its atlas or two texts overlapping (none), and the key atlas checks that every legend sits on its cap's flat top with 0.5 mm margin (0 overflows).
   - Fascia and LED label values were already true measurements (I25 crop: BBC line caps 2.2 mm and "Microcomputer System" 3.0-3.2 mm, both 61 mm wide; "cassette" x-height 1.8 mm and 15.9 mm wide), so they now print at their intended size. Their width fits run at 1.13-1.26x because the original faces are wider than Source Serif / Inter.
   - Underside strip, warning, aux and Cumana front prints keep their numbers and are now 1.43x larger than before. All of them still fit their labels.
2. **Key legends** sized from I25 (near-ortho, 4.6 px/mm): letters E/Q/A have a 5.1 mm cap on a ~11.4 mm top face (45%), and stacked glyphs are ~4.3 mm with centres 6.1 mm apart (the pair spans ~90% of the top).
   - Used: single letters, digits and symbols at 5.6 mm cap (49% of the top depth, 10% over the photo), stretched 8% wide like the original face. Stacks at 3.9 mm with centres 5.5 mm apart; tall glyphs (`| ; , [ ] _ $ \ /`) are scaled 0.62-0.92 so they stay on the flat top. Words at 2.5 mm, capped at 80% of each key's own flat-top width. f-keys: italic f at 5.4 mm with a 2.8 mm subscript.
   - The coordinator's figure was 60-70% of the top face. The reference photos measure 45% for letters, so 49% was used. Raising `KL_BIG` in the script to about 7.2 gives 60%.
   - The key atlas went from 8 to 12 px/mm (3072 px).
3. **Clear fascia cover** (`bbc_fascia_clear`): real 5.1 mm thick slab over the whole strip (print layer and vent insert), from 0.2 mm above the print layer up to 3.5 mm above the lid surface. Edges bevelled 1 mm (3 segments). The vent slots are cut through it, and it does not touch any keycap, LED or the rib block (checked with a BVH test). The print stays a separate opaque layer underneath. **Height is an estimate:** I25 and the left-side photos show a raised clear bar with a bright top edge, but its height can't be measured from them.
4. **On / Off** now sit on one vertical axis (d 364.5, 6.5 mm beside the switch housing), each centred on its half of the rocker (rocker z 13..33, pivot z 23, so the labels are centred at z 28 and z 18). See `close_rear_mains`.
5. **Cumana rear panel** from `reference/images/user_cumana_rear_ref.webp` (one oblique photo, about 5 px/mm across, 4.5 px/mm down). "Right" in the photo is the machine's -X end, the end facing the BBC. Seen from the rear, left to right (local x = 160 - d):
   - **Cover:** the cream lid and sides now overhang a black `cumana_rear_panel` set 4 mm in (est); the lid is about 2 mm thick (est). The overhang underside and inner walls stay cream (`cumana_body`); the mount plates use their own plain black `cumana_mount_plate` material, so only the panel reads the switch-legend atlas.
   - **`cumana_fuse_holder`** (x 148, z 39.5): 14.8 mm flange and 11.2 mm screw cap with a real blade slot.
   - **`cumana_mains_grommet`** (x 145, z 19.5): 12 mm grommet. The white lead added in round 2 was removed in round 3; the grommet bore stays open (see below).
   - **`cumana_power_switch`** in `cumana_power_switch_bezel` (x 104.5..133.5, z 12..39.5): red lit rocker, two-plane face (lower half proud, upper half pressed), pivot origin.
   - **`cumana_rear_label`** (45 x 31.5 mm, x 59.6..104): white label, our own redraw. Big C plus three hatched Cs, maroon CUMANA wordmark with (R), then "Made in Great Britain", "Telephone: Guildford (0483) 503121", "Telex 859380", and bold italic "240v ~ 50 Hz" and "Fuse rating T500 mA" (the AC symbol is drawn as ~). No photo pixels used.
   - **`cumana_heatsink_1`** (x 41..59) and **`_2`** (x -12..4): 4 fins each. **`_3`** (x -130..-105): 5 fins. Each is one extruded comb profile (2.6 mm base, 1.3 mm fins, 15 mm out, z 5..40/41).
   - **`cumana_mount_plate_1`** (x 4.5..40.5, 2 screws) and **`_2`** (x -157.7..-130.5, 2 screws): raised 1.5 mm.
   - **Drive switches:** a 1 mm legend recess (x -53.5..-29.5, z 10..38.5) printed "0 DRIVE 1" / "80" / "40". Beside it are two slide switches, `cumana_switch_0` (x -25, at the +X side) and `cumana_switch_1` (x -56), in real 3 x 12.6 mm slots. A screw sits above and below each switch. Read as one 80/40-track switch per drive, both set to 80.
   - **`cumana_screws`:** 8 pan heads with cross recesses.
   - **Ribbon entry** at the top corner nearest the BBC (local x -131, z 44.5, just under the lid and above heatsink 3). The photo shows it at about x -137; it was moved 6 mm inward so the slot stays inside the panel. Round 3: an open slot, no connector.
   - **From the photo:** layout, sizes across, vertical positions and colours. **Estimates:** every depth and protrusion (panel inset, fuse and rocker height, heatsink fin depth, plate thickness), the lid thickness, anything not visible from that one angle, and the lead's run on the floor.
6. **Ribbon re-routed** to the new entry, with the same route shape. The run behind both units moved back to y 232 to give the 44 mm rise room, and the S-bend reaches z 44.5 more than 20 mm before the panel, so it clears heatsink 3 (top z 40) and the lid (underside z 49).
   - **Reading of the photo:** the light-grey IDC with a "1" mark in the photo is the loose end lying on the drive. That is the end that plugs into the BBC, so the '1' was put on connector A: a raised pin-1 '1' on its cover, at the red-stripe end, readable from below in `close_underside`. Connector A is now light grey like the photo's IDC. This is an interpretation.
   - The excess ribbon folded on top of the drive in the photo was not modelled, because here the cable is plugged in and laid out.
7. **Older coplanar faces found and fixed.** The check now covers every visible mesh, including face pairs inside one object. It turned up three round-0/1 cases:
   - vent insert and case slot walls: the insert and cover slots are now 0.2 mm wider;
   - BNC insulator 0.05 mm from the sleeve wall: the insulator is now buried in the wall;
   - Cumana bezel and body slot walls: the bezel slots are now 0.2 mm larger.

## Feedback round 3 (2026-11-21)
1. **No connector at the drive end.** `bbc_cable_disc_connector_b` (IDC and strain-relief clamp) is deleted. The ribbon now comes out of the drive through an open slot at the top corner of the rear panel: a real 47 x 3.2 mm hole through the panel (`cut_cumana_cable_entry`), continued as a dark 22 mm deep pocket into the body (`cut_cumana_cable_pocket`, 47.4 x 3.6 mm, so its walls never share a plane with the panel slot). The ribbon runs 14 mm past the panel face into that pocket, so its end can't be seen. Routing, connector A at the BBC and the rest of the cable are unchanged (ribbon 380 tris).
2. **Cumana mains lead removed, exit kept.** `cumana_mains_lead` is deleted. `cumana_mains_grommet` stays as a hollow ring (6 mm bore), and the bore continues as a real 6 mm hole through the panel and 18 mm into the body (`cut_cumana_lead_hole_panel`, `cut_cumana_lead_hole_body`, dark material), so the exit reads as an open dark hole. The BBC's own lead hole is unchanged.
3. **Checks on the final .blend:** 0 non-manifold edges; 0 coplanar face pairs (all meshes, including pairs inside one object); UVMap inside 0..1 on every mesh; the ribbon touches neither the panel nor the body (BVH test; connector A's intended 0.2 mm seat in the BBC base is the only contact).

## Dimension check (measured on the final meshes)
- **Case:** 415.0 x 345.0 mm. Height is 67.8 mm plus 5 mm feet, giving 72.8 at the rear (73 nominal, minus the bevel).
  - The front top edge is 45 nominal at the corner.
  - Measured 1 mm in from the edge it reads 43.8, because of the 2.5 mm bevel.
- **Slope:** 4.64 deg. Key pitch 19.05 mm. 74 keys.
- **Cumana:** 320 W x 51 H (48.5 body + 2.5 feet) x 312 L.
- **Rear port X:** UHF out at X +162.5. Rear plate d 15 to 308 (brief).

## Known deviations and open points
- **Fascia colours follow the photos, not the brief wording.**
  - The brief says dark print on a light strip. Both I25 (PD) and the I26 crop (CC0) show light cream/silver print and owl on a dark grey strip under clear perspex.
- **Booleans are applied in the finished .blend**, unlike the original plan of leaving them for the export stage.
  - The script is the parametric source, and `--live` rebuilds with live modifiers.
- **Owl:** printed in the texture, not geometry. It is 14.3 x 17.6 mm, measured on I25 (the brief says about 14 x 14).
- **Key legend size** is 49% of the cap top (photo 45%), not the 60-70% asked for (see round 2, item 2).
- **Clear cover height** (3.5 mm proud, 5.1 mm thick) is an estimate.
- **Cumana rear** comes from one oblique photo: depths, protrusions and hidden parts are estimates. The ribbon entry is 6 mm inward of the photo position.
- **Rear port labels** land within about 15% of the photo widths, not exactly on them (stretch clamp 0.85 to 1.15x). The bold Acorn line runs at its 1.3x limit because Inter Bold is narrower than the original face.
- **Disc cable is parented to `bbc_micro`** and its route is baked for the current drive position (50 mm right of the BBC, fronts aligned). If the drive moves, re-run the script.
- **Typefaces are approximations:** Source Serif 4 for the fascia, Inter for the keys, rear plate and labels. They are not the original faces.
- **Underside:**
  - The strip was moved back to Y0+31 to 46 and widened to 350 mm, because the photo shows it behind the front feet and spanning most of the width. The brief had 300 x 15 at 12 mm (est).
  - The photo is mirrored relative to a front view, so tube is on the machine's right and disc drive and aux power on the left.
  - Label positions and sizes are estimates from a perspective photo.
  - The warning label is black with white text (photo), not the brief's "cream-grey with black text".
  - Small print is drawn as bars.
- **Seam:** the rear height (z 55.5) and the straight-line slope are estimates.
- **Recess back edge:** v=170 (depth 155 mm) is kept from the draft. The brief says about 167.
- **Not modelled (outside the brief list or not visible enough):**
  - The two rear-plate screws.
  - The base ventilation grille and the aux-power bay recess.
  - D15 pin face (still a plain shell), UHF phono centre detail.
  - The clear end cap with a red dot at the right end of the fascia strip.
- **Arrow keys and COPY are black** (decisions). The photos show them dark olive.
- **Colours are uncalibrated.** The vent insert reads bright under AgX.
- **Still to check against a real machine:** front height and slope, key height, seam heights, the recess back edge, and the lip profile.

## What the export stage must do
1. **Booleans are already applied and the cutters deleted**, so don't re-apply anything.
   - No modifiers remain.
   - Export only the `bbc-micro-model-b` collection (`bbc_micro` and `cumana_drive`). Leave out `render_rig`.
2. **Bake into `UVMap`:** base colour, roughness, and a normal map if wanted.
   - The material already mixes the print atlases in through the `print` UV.
   - The fine leather-like grain on the case is not added yet. Add it as a procedural normal/roughness bake, never from photos.
   - Then swap the materials for baked image textures and delete the `print` UV layer, so the GLB has one UV set.
   - Keycaps: bake base colour per cap into the existing atlas layout on `UVMap` (the legend atlas is only an overlay, and glTF cannot mix it over two base colours). After that, one atlas and one material can cover all 74 caps. Keep the red and black materials separate only if the app needs them.
3. **Keep these materials separate** so the app can drive them: the 5 LED materials (emission 0), `cumana_power_switch_mat` (emission 0.8 = lit, set 0 for off), the key materials, and `bbc_fascia_clear` (keep alpha blend; don't bake it into an opaque texture).
4. **Before export:** triangulate (or let the exporter do it), then check scale. The model is in metres at real size.
5. **Export glTF** with +Y up (exporter default), so the front faces +Z.
6. Copy the GLB to `3d-web/public/`, then run `3d-web/build.sh` so the `?v=` hash updates.
