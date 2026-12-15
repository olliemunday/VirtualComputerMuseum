# iPod 1G (M8541) notes

Finish stage (stage 2) is done: geometry plus procedural/vector materials, in the .blend only. Baking, UV layout for export, web optimisation and GLB export are stage 3. They start only after the user confirms the model. Sources: `model-brief.md`, `decisions.md`.

## Files
- `apple-ipod-1g.blend`
  - Collection `iPod_1G` holds the model.
  - `Render_Setup` holds the cameras, lights and floor (render props only).
- `scripts/build.py` builds everything from scratch, headless and re-runnable:
  - `blender -b --factory-startup -P scripts/build.py` builds and saves the .blend.
  - Add `-- --render` to also write `renders/final/*.png`.
  - The script works headless because the live Blender session has another project open. The MCP tools were not used.
- `renders/final/`:
  - Full views: `front`, `back`, `side` (right), `top`, `three-quarter`.
  - Close-ups: `closeup-wheel`, `closeup-lcd`, `closeup-top-ports`, `closeup-rear-label`.
  - `top.png` and `closeup-top-ports.png` are seen from behind, with the front edge at the top, like `top.jpg`. That is why the print reads upside down there.
- `renders/draft/`: the earlier draft renders, kept for comparison.

### Reverted: baking and export
An intermediate run of this stage baked textures and exported a GLB. On user instruction, these were deleted and their steps removed from `build.py`:
- `textures/ipod1g_*_{basecolor,orm}.png` and the screen PNGs
- `textures/decals/*.png`
- `apple-ipod-1g.glb`

`textures/` is empty again. The decal masks are now generated at build time and packed inside the .blend. No texture files are written.

## Orientation and units (unchanged from the draft)
- Metres, real scale. Bounding box 61.8 x 102.0 x 20.3 mm (X x Z x Y). The build report checks this.
- Standing upright: front face normal is -Y, height is +Z, width is X. The origin is the centre of the bottom face.
- Root empty `iPod_1G` sits at the origin, and all parts are its children.
- A default glTF export (+Y up) gives: front faces +Z, floor at y = 0.

## Node names (exact)
- The 12 brief nodes: `Body_Front`, `Body_Back`, `Screen`, `Wheel`, `Button_Menu`, `Button_Back`, `Button_Forward`, `Button_PlayPause`, `Button_Select`, `HoldSwitch`, `Port_FireWire`, `Port_Headphone`.
- Plus `Front_Clear` and `HoldSwitch_Indicator`.
- Mesh data names equal the object names.
- `Front_Clear` keeps its name for compatibility, although since review round 3 it is the clear skin round the whole white body (front, sides, top and bottom edges), not only the front.
- About 11.4k triangles in total. Biggest: Wheel 2.1k, Body_Back 1.9k, Body_Front 1.6k, Front_Clear 1.5k.

## Done in the finish stage
User feedback first:
1. **No black bezel.**
   - The LCD window is cut into the white core with white walls, 0.8 mm deep, down to a grey-green LCD-glass floor.
   - The Screen plane sits in a pocket in that floor, 0.1 mm behind it, edge to edge with no overlap.
   - The only darkening is the real inset shadow.
2. **Front_Clear, the clear acrylic skin.** It wraps the whole white body down to the steel seam (review round 3). Since review round 4 it has one uniform thickness all round: 1.5 mm (`T_SIDE`, with `CLR_T = T_SIDE`) on the front, sides, top and bottom.
   - The white part (`Body_Front`) is a core inset 1.5 mm from the drafted outline (corner radius 3.0 mm). It runs from its front face (y = -8.05) back to the seam (y = -4.85), so it is 3.2 mm deep (was 2.1 mm).
   - The skin is built as the full drafted shell slab (1 mm front round, outline 61.8 x 102 mm) minus the core shape. The 54 faces that would coincide with the core (pocket floor and pocket walls) are then deleted, so the core's own faces are the only boundary. There is no doubled or near-coplanar sheet.
   - Its outer faces are the drafted silhouette (front at y = -9.55 mm). It is not proud, has no gap, does not hover, and the bounding box is still 61.8 x 102.0 x 20.3 mm.
   - **Seam closed (round 4).** The skin's back ring at the seam and the core's back cap are deleted. The steel tub's front plate (`Body_Back`) is kept and is the single face at the seam. It shares the outline loop of the clear's 0.3 mm seam round (the steel front round is 0.3 mm too), so it closes both the clear skin and the white core. Nothing inside the body shows through the clear, and there is no coplanar pair.
   - The plate uses `iPod_White_Shell`, so through the clear it reads as the white plastic continuing to the steel.
   - Above the core (top band, between the port-insert opening edges) the clear's open back looks onto the port insert's front face 0.05 mm behind.
   - The port insert, jack, FireWire recess and hold slot cut through the skin and stay open.
   - It covers the LCD. It is cut out at the click wheel, and the hole wall continues the wheel-well wall exactly (same radius and segment count) with a 0.3 mm front chamfer.
   - Materials: `iPod_Clear_Acrylic` (alpha 0.10) on the front face, and `iPod_Clear_Acrylic_Edge` (alpha 0.30) on the round, sides and hole wall, so the edge reads.
   - Both are glossy (roughness 0.03, IOR 1.49) with alpha blend (`surface_render_method = BLENDED`). That maps to glTF alphaMode BLEND later, with no transmission pass.
3. **Port order** is unchanged. Seen from the front: FireWire left (-X), jack centre, hold right (+X).

Remaining-work list from the draft:
- **Button legends**, grey #7A7A7A, projected onto front-facing button faces:
  - `menu` in Bfont, plus |<< , >>| and play/pause built from vector triangles and bars.
  - Sizes and positions follow front.jpg proportions (ring mid-radius 23.3 mm; menu about 6.5 mm wide).
- **Top-band print**, grey #6E6E6E, on the white core's top face. Seen from the front, left to right:
  - FireWire symbol from `reference/FireWire_symbol.svg` (review round 2; replaces the hand-drawn trident).
    - Imported with the SVG importer, filled with holes kept, and rasterised into the top mask.
    - 1.55 mm tall, centred at x = -14.6, offset 2 mm toward the jack from the port centre as in top.jpg.
    - Upright like the text: the two bars face the front, and the diagonal pair (left) and diamond (right) face the back.
    - Checked against top.jpg, which is seen from behind: bars toward the front edge, diamond lower-left, diagonals lower-right.
  - Headphone icon at the centre.
  - `| HOLD`: the bar is at x = 11.4 and HOLD is centred at x = 14.5.
  - Text "up" points to the back (+Y), as on the real unit.
  - The print sits on the white core's top face (z = 100.5 mm) and shows through the 1.5 mm clear skin above it, as on the real unit.
  - The print is limited to faces near the top (z > 100.2 mm). A deeper clear skin had made the LCD window's bottom wall fall inside the projection, which put a ghost "HOLD" in the window.
- **Rear label**, etched on the steel (frosted: darker and rough 0.38). Uses the brief's text only, with no serial number:
  - Serial No. / Designed by Apple in California. Assembled in Taiwan. / Model No.: M8541. EMC No.: 1910. Rated 8-30VDC 0.54A Max. / (c) 2001 Apple Computer, Inc. All rights reserved.
  - Marks: FCC (F with nested Cs, "Tested to comply / with FCC standards", "FOR HOME OR OFFICE USE"), CE, VCCI box with VCI, and C-tick (disc with the tick knocked out).
  - Lines sit at z = 21.2 to 17.2 mm and the marks row at z = 13.9.
- **Decal pipeline.** Vector shapes and Bfont text become triangles, then a numpy rasteriser (3x3 supersampling) turns them into grey masks.
  - The masks are packed into the .blend: `ipod1g_decal_front`, `_top`, `_back` and `_logo`.
  - Materials project them in world space (Geometry Position plus Map Range), masked by face normal.
  - No photo pixels are used. The only other images are the vector-art wordmark `ipodtext.png` (brief M5) and Blender's bundled studio HDRI for render lighting.
- **Wordmark** "iPod" is a frosted etch on the back face. It is projected in world space, so it no longer depends on UVs.
- **Apple logo** is painted, not engraved (review round 4). It has no geometry and no height:
  - It comes from `reference/logo-apple-black.svg`, rasterised into the `ipod1g_decal_logo` mask, and gets the same frosted etched-paint treatment as the wordmark and label in `iPod_Steel`.
  - It is 12 mm tall (was 10 mm), centred on x = 0, with its centre at z = 58.3 mm, about 2 mm above the wordmark's top.
  - The old 0.1 mm engraving, its cutter and the `iPod_Steel_Engraved` material are removed.
- **LCD** (`iPod_Screen_LCD`) is a UV-math shader:
  - A 160 x 128 grid, with cells slightly darker than the pixel gaps.
  - Soft edge falloff and a faint green-white emission (strength 0.1) for the backlight.
  - Screen UV 0..1 is the active area, upright from the front, ready for an emulator texture.
- **Hold slider** is modelled in the hold-ON state (review round 4), so the orange shows:
  - The slot is 14 x 8.2 mm with r1.8 corners, floor at z = 99.2. The slider travels along the slot's long axis (X).
  - The slider fills the slot with an even 0.15 mm clearance on both long sides and at the jack end. It is 2.15 mm short at the outer end, which leaves an open strip of slot floor there. Size 11.7 x 7.9 mm, r1.65 corners, 0.25 mm edge round, x = 10.65 to 22.35. Its top is 0.45 mm below the insert top.
  - It has exactly ONE raised ridge near its jack-side edge, standing 0.25 mm proud of the cap (not a groove): 0.45 mm wide, 5.6 mm long, at x = 11.55. There are no other ridges.
- **HoldSwitch_Indicator** is a flat, zero-height orange patch in that open strip:
  - Outline 2.0 x 7.2 mm, r0.9, x = 22.2 to 24.2. It runs 0.15 mm under the slider's end so no white line shows between them, and it stays inside the slot walls.
  - The outline is cut out of the slot floor and filled by one flat face at exactly the floor height (z = 99.2). It shares the cut's edges, so there is no overlap, no height and no z-fighting.
- **FireWire port** (checked against `top-hold-off.png`):
  - Rounded D outline: a rectangle with trapezoid (chamfered) corners on the jack side, every corner rounded.
  - It sits in a rounded recess in the insert: 10.8 x 6.9 mm, r1.6, 0.7 mm deep.
  - Metal shell (top 0.6 mm below the insert top) with a floor, a light centre tongue, and 6 contacts.
  - The tongue has 3 slots in each long edge (0.6 x 0.5 mm, 0.45 mm deep, dark walls), with a gold contact pin at the bottom of each. From above it reads as a light comb with dark gaps, as in the photo.
- **Headphone jack** is a lathe profile, matching the photo's thick ring around a dark bore:
  - Grey bezel ring with a rounded outer edge.
  - A thick white sleeve ring stepped down into the bore.
  - Dark bore (r1.8) down to a closed bottom. The metal contact ring was removed because the photo does not show one.
- **Steel back edge** is now a soft elliptical quarter, 3.0 mm across x 4.5 mm deep, with 10 segments (draft: 2.5 mm round). It matches the long roll into the back seen in side1.jpg.
- **White too bright**: albedos lowered (shell #D0CFC8, buttons #D6D5CF, insert #CBCAC4) and exposure -0.9.
- **Click-wheel gaps** halved (review round 2): the diagonal gaps between the four buttons are 0.2 mm (was 0.45), and the button edge round is 0.2 mm (was 0.35) so the gap reads tight. The disc and select keep their 0.35 mm round.
- **Topology clean-up**:
  - Removed hidden faces:
    - the steel front cap (it coincided with the white core's back cap)
    - the insert bottom
    - button, wheel and select bottoms (0.1 mm off the well floor)
    - the slider and FireWire shell bottoms
    - the clear skin's inner faces against the core
  - Circle counts lowered: wheel, well and clear hole 96 (was 128); select 48; jack 32; button arcs 20; bevels 2 segments.
  - Clean material names (`iPod_*`).

## Deviations and assumptions (check these)
1. **Port order**, seen from the front: FireWire left, jack centre, hold right. The user confirmed this. top.jpg and patent FIG 6 are views with the front edge at the top, which is why the brief reads "hold left". Patent FIG 1 confirms the order.
2. **`Wheel`** is the 41.1 mm scroll disc, not the 52.1/41.1 ring. The four buttons fill the ring (G7).
3. **Thickness 20.3 mm** includes the wheel. The button tops stand 0.6 mm proud of the clear front surface.
4. **Front stack moved back.** The white/steel seam moved from y = -5.55 (draft) to y = -4.85.
   - The front stack is now 4.7 mm: 2.6 mm clear + 2.1 mm white. The steel is 15.0 mm (draft 15.7).
   - This matches top.jpg proportions: about 5 mm white+clear to 15 mm steel.
   - The outer dimensions are unchanged.
5. **Clear skin thickness** (round 2: 2.6 mm on the front, as the user asked for about 2.5 to 3 mm). It grows inward only:
   - The outer front surface stays at y = -9.55 mm, flush and not proud.
   - The white body's front face moved back from -8.25 to -6.95 mm. The LCD window, screen pocket and wheel well all moved back with it.
   - Superseded in round 4: the clear is now a uniform 1.5 mm all round (see Front_Clear). The front surface is still at y = -9.55 mm. The white core front moved forward to -8.05 mm, with the LCD window, screen pocket and wheel well following it.
   - The wheel buttons are 3.2 mm tall, their tops still 0.6 mm proud.
   - The white core's top band with the print is 3.2 mm deep, under 1.5 mm of clear.
6. **Back edge** is 3.0 x 4.5 mm elliptical (brief G4 said about 1 mm). Photos show a much larger roll.
7. **Hold slot 14 x 8.2 mm**, not 15 x 7.5. It must fit in the port insert. It was made taller in round 3 to match the photo's rounded slot.
8. **Legend, print and label sizes and positions** are eye estimates from front.jpg, top.jpg and rear-bottom-zoomed.jpeg. Fonts:
   - Bfont (Blender's bundled sans) stands in for Apple's Myriad.
   - The FCC, CE, VCCI and C-tick marks are simplified vector redraws, not the official artwork.
9. **LCD colours** are chosen by eye (unlit grey-green, cells #858C78, gaps #929885). In the renders it reads a bit paler than in front.jpg because of the light studio setup. It has no menu content: the web scene maps content onto `Screen`.
10. **Logo and wordmark positions**: logo 12 mm tall, centred at z = 58.3 mm; wordmark 16 mm wide at z = 46 mm. Eye estimates from side1.jpg and rear.jpg.
11. **Bottom face** is plain (G1).
12. **Clear-layer look.** The clear layer uses alpha blend, not refraction, so Cycles shows it as a faint gloss with a slightly milky edge. Real acrylic refracts at the edge.
13. **Uniform clear thickness 1.5 mm** is my pick between round 2's front request (2.5 to 3 mm) and the earlier 1.0 mm sides. Round 4 asked only for "uniform" and a deeper white core. It is one constant (`T_SIDE`), so it is easy to change.
14. **Hold state.** The model shows hold ON, with the orange strip visible, so the indicator can be seen. `top-hold-off.png` shows the off state. For that state, move the slider 2.15 mm toward the outer end and it covers the strip.

## Review round 2 (user, 2026-11-29)
Four changes, still with no baking or export:
1. HoldSwitch_Indicator made real raised geometry. This was replaced in round 3.
2. Click-wheel gaps cut to 0.2 mm.
3. Front_Clear deepened inward to 2.6 mm. In round 4 it became a uniform 1.5 mm.
4. FireWire icon redrawn from the supplied SVG.

All 9 final renders were redone.

## Review round 3 (user, 2026-11-29)
New reference: `reference/images/top-hold-off.png` (user photo, used for comparison only, with no pixels reused). Still no baking, no export UVs and no GLB.
1. **Orange is not a raised block.** It is now a flush, zero-height patch. In round 3 it was hidden under the slider; in round 4 it shows (see Hold slider).
2. **One notch on the slider**, on the jack side, instead of 4 ridges. In round 4 it became a raised ridge.
3. **Hold-off state** was the modelled state in round 3. Round 4 changed it to hold ON.
4. **Port check against the photo:**
   - Bigger rounded hold slot.
   - FireWire recess frame, rounded D outline and light tongue.
   - Jack changed to a grey ring plus a thick white ring around a dark bore.
   - Icons (`FW`, headphones, `| HOLD`) compared by eye with the photo: same order and look, unchanged.
5. **Clear wraps all round.** `Front_Clear` now covers the front, sides, top and bottom of the white body down to the steel seam, flush with the original silhouette (see Front_Clear above). The name is kept. Round 3 used 2.6 mm on the front and 1.0 mm on the sides.

All 9 final renders were redone.

## Review round 4 (user, 2026-11-29)
Still no baking, no export UVs and no GLB.
1. **Ridge points outward.** The slider has one raised ridge near the jack-side edge, 0.25 mm proud. It replaces round 3's groove.
2. **Slider size.** The slider fills the slot with 0.15 mm clearance, except that it is 2.15 mm short along its travel at the outer end. It is modelled in the hold-ON position, so that open strip shows the flat orange patch. This supersedes "nearly fill the slot" and the hidden patch from round 3.
3. **Uniform clear skin.** 1.5 mm everywhere. The white `Body_Front` core is deeper (3.2 mm, was 2.1 mm). The silhouette is unchanged.
4. **Seam void closed.** `Body_Back`'s front plate now closes the clear skin and the white core at the seam, as a white flange plate on the shared outline loop. Nothing inside shows through the clear.
5. **FireWire contacts.** Slots added to the tongue so the 6 contacts read as a comb from above.
6. **Apple logo painted.** The engraving was replaced by a flat frosted mask from `logo-apple-black.svg`, like the wordmark, and enlarged from 10 to 12 mm tall. It is still centred, above the wordmark.

All 9 final renders were redone. The bounding box is still 61.8 x 102.0 x 20.3 mm, about 11.4k triangles.

## Next (stage 3, only after user sign-off)
- UV layout, bake to basecolor/ORM (AO, roughness, metal) at web sizes, and export the GLB.
  - Keep `Screen` and `Front_Clear` on their own glTF materials.
  - Hide `Front_Clear` during AO bakes, or it greys the white front.
- Watch out for UV aspect: Blender UV ops take the aspect of each material's active image node. The decal sheets are not square (the top sheet is 2080 x 84).
  - Make a square bake target the active node before unwrapping, or the islands come out stretched.
  - Pass `correct_aspect=False` to the unwrap as well.
- The bundled glTF importer reuses an existing `glTF Material Output` node group. Create that group with `io_scene_gltf2.blender.com.material_helpers.create_settings_group`, or re-importing the GLB into the same file fails with a missing "Iridescence Factor" socket.


## Status (stage 3 done)
GLB exported (scripts/export.py, textures/ baked PBR, 3d-web/public/apple-ipod-1g.glb). Earlier 'Reverted: baking and export' and 'textures/ empty' notes are superseded. Wired into 3d-web as display-only machine apple-ipod-1g.
