# Apple iPad 1st gen (Wi-Fi A1219): model notes

Stage: **FINISHED** (2026-11-21). The GLB is not exported yet; that is a separate later stage.

The draft (rev 2, with the dome back from checkpoint B) was carried forward, not rebuilt. Dimensions, the back shape and every part position are unchanged.

## Files
- `apple-ipad.blend`: the finished model, saved compressed. Textures are linked by relative path (`//textures/...`), not packed.
- `scripts/build.py`: geometry build, stage 1. It is the single source of truth for all dimensions and geometry.
- `scripts/finish.py`: finish, stage 2. It runs `build.py` in-process first, then does the UVs, the graphics mask, the bake, the final material, the checks, the final renders and the save.
- Re-run everything from an empty file:
  `blender -b --factory-startup --python models/mobile/apple-ipad/scripts/finish.py`
  - `-- --fast` does a 512 px test bake. Its output goes to a temp dir; the repo files are not touched.
  - `-- --no-render` skips the renders.
  - A full run takes about 75 s on this Mac.
  - Running `build.py` on its own still writes an **untextured** `apple-ipad.blend` (plus draft renders), overwriting the finished file. For the finished model, always run `finish.py`. When finish.py runs build.py in-process, build.py skips its own save and renders.
- `textures/` (2048 x 2048 PNG, one atlas shared by all textured parts):
  - `ipad_body_basecolor.png` (sRGB)
  - `ipad_body_orm.png` (Non-Color): R = AO, G = roughness, B = metallic (glTF packing)
  - `ipad_body_normal.png` (Non-Color): tangent space, OpenGL (+Y), as glTF expects
- `renders/final/`:
  - views: `front`, `back`, `side`, `side_profile`, `top`, `three_quarter`, `three_quarter_back`
  - close-ups: `closeup_home_button`, `closeup_home_side` (low angle, shows the button flush), `closeup_bottom_edge` (dock + 3 speaker slots), `closeup_dock`, `closeup_top_edge` (jack, mic, sleep), `closeup_top_jack_mic`, `closeup_right_edge` (rotation lock + volume rocker), `closeup_back_logo`, `closeup_back_print`
- `renders/draft/` is left as it was.

## Scene layout (unchanged from the draft)
- Units are metres. The pose is upright portrait: front +z, top +y, origin bottom-centre, z 0 at the back apex.
- The bounding box is x ±94.85, y 0 to 242.8, z 0 to 13.4 mm. Both scripts assert it.
- Collection `iPad`: the empty `iPad` is the parent of every mesh below.
- Collection `iPad Sources` (hidden, not rendered): the smoothed `Back Logo Curve` and `Back Wordmark Curve`.
- Collection `Render Rig`: 15 cameras, 3 area lights, world `ipad_studio`.

| object | triangles | material |
|---|---|---|
| Body | 9608 | ipad_aluminium (baked atlas) |
| Glass | 1122 | ipad_glass (bezel) + ipad_glass_clear (window) |
| Back Logo | 961 | ipad_logo_inlay (flat factor) |
| Home Button | 766 | ipad_aluminium (atlas) |
| Rotation Lock | 316 | ipad_aluminium (atlas) |
| Sleep Button | 284 | ipad_aluminium (atlas) |
| Volume Rocker | 284 | ipad_aluminium (atlas) |
| Back Wordmark | 245 | ipad_engrave (flat factor) |
| Dock Connector | 44 | ipad_aluminium (atlas) |
| Speaker Grille | 6 | ipad_aluminium (atlas) |
| Mic Grille | 2 | ipad_aluminium (atlas) |
| display | 2 | ipad_screen_off (swap target for video) |
| **total** | **13,640** | |

`ipad_aluminium` is glTF-plain:
- three Image Texture nodes into a Principled BSDF: Separate Color drives roughness (G) and metallic (B), and a Normal Map node drives the normal;
- ORM R goes into a `glTF Material Output` group (Occlusion socket), which the glTF exporter reads;
- no procedural nodes are left.

The glass, display, logo and wordmark use factor-only materials. They have simple planar UVs, and `display` keeps exact 0..1 UVs (asserted).

## Done in the finish stage
**Bevels**
- Glass top edge: 0.15 mm chamfer ring.
- Rim: 2-segment round, about 0.3 mm.
- Every port mouth: 0.2 mm 45° lip, built as a flared cutter loop.
- Side buttons: 2-segment bevels of 0.25, 0.3 and 0.2 mm on the outer caps; tessellation raised.
- Glass home hole: a real through-hole with only a 0.06 mm top chamfer, so the edge catches a thin highlight without reading as a recess.

**Hairline seam**
- The 0.1 mm glass-to-rim gap now shows the dark `seam` surface (pocket wall and floor) plus AO.

**Home button**
- **Flush with the glass** (user feedback, replaces the draft's 0.3 mm recess).
  - Only the edge is flush: the outer lip (r 4.85 to 5.15 mm) sits exactly at the glass front, z 13.4.
  - Inside the lip the face curves smoothly down into a concave dish 0.15 mm deep at the centre (est, the draft's dish curve; second round of user feedback).
  - The edge rolls off over the last 0.25 mm into the 0.1 mm hairline gap.
  - A straight wall then runs down the glass hole.
- No z-fighting: the glass has a real hole (r 5.5 mm, its top faces start at r 5.56) and the button ends at r 5.4. The coplanar lip and the glass top never overlap in plan. `closeup_home_side.png` was rendered with the earlier 0.04 mm dish and has not been re-rendered for the 0.15 mm dish (the user asked for no renders).
- Thin lighter ring baked in.
- Light-grey rounded-square glyph baked in: 3.6 mm, 0.35 mm line (from the I4 crop).

**Speaker and mic mesh**
- `Speaker Grille`: 3 cards, 0.6 mm inside the slots, 0.32 mm baked woven mesh.
- `Mic Grille`: a finer 0.16 mm card in the mic hole.
- The cards cross the cavity walls at right angles, so no face is coplanar.
- Slot walls are aluminium to 0.9 mm deep, dark behind that.

**Dock connector interior**
- `Dock Connector` tongue, 20 x 0.9 mm, from 1 mm deep to the cavity floor (sunk 0.2 mm, no coplanar faces).
- 30 baked gold pads at 0.6 mm pitch on its front face.
- Dark plastic cavity behind the 0.7 mm aluminium mouth.
- Jack and mic: dark interiors behind a short aluminium mouth.

**Logo and wordmark**
- The traced outlines are smoothed with corner preservation: resampled, corners above 48° kept sharp, Gaussian-smoothed between corners, then RDP. This keeps the leaf tip, the bite cusps and the letter corners sharp, and the jagged pixel steps are gone.
- They stay as geometry: the brief names both objects, and the result looks right.
- Inlays are now outer cap only. The hidden side walls and inner cap were dropped, which takes logo + wordmark from 3.1K to 1.2K tris.
- They still sit flush in real pockets in the dome.

**Back print (texture)**
- Typeset with the bundled Inter font, positions from model-brief section 3:
  - 3 generic lines, block top at y 33.9, line 1 39.2 mm wide: "Designed by Apple in California  Assembled in China  Model A1219" / "Rated 5V ⎓ 2A max.  Complies with the Canadian ICES-003" / "Class B specifications."
  - Symbol row, 30.6 mm wide, y 20.0 to 24.2: FC, crossed-out bin, CE, alert.
- No FCC/IC/EMC digits, serial, IMEI or unit etching (D F6/F7).
- It is rendered as a 60 px/mm Workbench mask and sampled by object XY in the bake, so the result does not depend on the UV layout. It is legible in `closeup_back_print.png`.

**Aluminium**
- Bead-blast grain: a 0.35 mm noise feature in the normal and roughness maps (about 0.5°, so it reads as fine grain, not orange peel), plus very faint low-frequency mottling.
- Colours follow the brief: #9f9e9b, metal 1, roughness 0.45 ± 0.03. Engraving is #3a3532, roughness 0.6.

**UVs: one atlas, 7.9 px/mm, 145 islands, nothing overlaps**
- Back interior: a planar island, unmirrored as seen from the back. Its slope is under 7°, so stretch is under 1%.
- Roll-over + rim wall + rim top + pocket wall: 4 perimeter strips, cut at the corner-mid lines (u = true arc length per ring, v = profile length).
- Cavities and parts: smart-projected and scaled to the same density. Density multipliers: home button 3x, grilles 5x, dock tongue 3x, side buttons 1.5x. Hidden faces (pocket floor, logo pockets, home underside) are shrunk.
- Packed by a MaxRects packer with a 6 px gutter.

**Bake**
- Cycles at 4096, box-filtered to 2048. The normal map is renormalised.
- Base colour and ORM are baked via emission, so metallic surfaces do not come out black.
- AO is baked at 2048, 4 mm reach, 96 samples, and kept gentle (0.15 floor).

**Dock and jack top-flat clipping: fixed**
- In the draft, the cavities stepped down where they ran under the glass-pocket keep-out (2.0 mm in from the edge, z ≥ 11.85). The jack step showed in a close-up.
- Dock: its centre moves 0.35 mm down, to z 10.50 (`DOCK_ZC`, est). The roof is now at 11.80, so the cavity stays clear all 4 mm, and the tongue moved with it.
- Jack: a 4 mm hole cannot fit under the keep-out, so the blind hole now stops at 1.9 mm (`JACK_DEPTH`) with a dark floor. It still reads as a deep, dark socket and the step is gone (`closeup_top_jack_mic.png`, `closeup_dock.png`).

## Check against references
- **Front (I4):** bezel, rim, home button position and size, and glyph match. The glass is near-black with a slight green cast from #181b1a.
- **Back (I6/I7):** the logo (30.5 x 36.0, centre y 132.0), wordmark (y 48.7), print block and symbol row sit at the measured heights. Their sizes and order match the 3G photo, minus the 3G-only lines and the capacity badge.
- **Bottom edge (I9/I12/I14):** the 3 pill slots are to the right of the centred dock (front view), with mesh behind and a flat vertical rim.
- **Top edge (I11):** order is corner, jack, mic, then the sleep button at the right.
- **Right edge (I8/I10):** rotation lock above the rocker.
- **Side profile:** the rim wall then the roll-over into a smooth dome, per checkpoint B. It is not tuned further: there is still no side elevation to tune against.

## Known deviations and assumptions (estimates flagged)
1. **Back shape (ESTIMATE, D F2 + checkpoint B).** Unchanged from rev 2:
   - rim wall 4.8 mm
   - roll-over radius about 6.6 to 8.4 mm
   - full dome, 45% dome share
   - no CAD or elevation exists
2. **Positions.** Sleep ±4, jack and mic ±8 (low confidence), speaker ±4, dock width ±2 mm. All edge features are centred on z 10.85.
3. **Assumed sizes and depths:**
   - hole depths, slot and dock heights, button protrusion;
   - home button edge flush with the glass, concave dish 0.15 mm, edge roll-off 0.25 mm;
   - glass 1.18 mm thick, flat slab;
   - dock centre 0.35 mm below the band centre;
   - jack hole only 1.9 mm deep (real socket is deeper);
   - tongue size and 0.6 mm pad pitch;
   - mesh pitch 0.32/0.16 mm.
4. **Small print.**
   - No capacity badge. The task said "16GB-free small print", read as "without the 16GB badge". The Wi-Fi model came in 16, 32 and 64 GB, so the badge is unit-specific (D F7). The y 40.8 slot is left plain. To restore it, set `CAPACITY_BADGE = "16GB"` in finish.py.
   - Generic Wi-Fi text in 3 lines. The 3G photo has 4; the Wi-Fi model has no IMEI line, and its real wording is unverified.
   - Inter stands in for Myriad, so the letterforms differ slightly; the wordmark and logo are traced, not typeset.
   - Symbols are simplified: no C-tick and no notified-body number.
   - At 7.9 px/mm the print is legible only in close-ups. A 4096 bake (`TEX_RES`/`BAKE_RES` in finish.py) would sharpen it if needed.
5. **Colours.** Photo-derived and not lab-matched. The glossy logo inlay reads light grey at grazing angles because it mirrors the bright studio world; it reads dark at normal incidence (`back.png`).
6. **AO.** It is baked with the glass in place. The rim top next to the glass is therefore slightly darker; that is intended, for the seam.
7. **Texture weight.** The PNG files are 0.2 / 3.1 / 3.7 MB (base / ORM / normal). The GLB stage should convert them, e.g. to WebP or KTX2, or drop the normal to 1024 if the grain is not wanted at museum distance.
8. **Glass.** The glass and clear window are factor materials, and the window uses alpha 0.12 blend. The three.js transparency look still needs checking in the GLB stage.
9. Wi-Fi only (D F9): plain back, no antenna band, no SIM tray, nothing on the left edge.

## Remaining (later stages)
- Export the GLB, run `3d-web/build.sh`, and check the transparency of `ipad_glass_clear` and the texture compression in three.js.
