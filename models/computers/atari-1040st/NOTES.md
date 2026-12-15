# Atari 1040STF: model notes (finish stage)

## Files and run order
All headless (the shared live Blender may have another model open). Blender = `/Applications/Blender.app/Contents/MacOS/Blender`.
1. `Blender --background --factory-startup --python scripts/build.py`
   - Builds every object from scratch.
   - Renders the drawn decal sheets into `textures/src/`.
   - Saves `atari-1040st.blend` with procedural materials.
2. `Blender --background atari-1040st.blend --python scripts/bake.py [-- case keys details]`
   - UV-unwraps every part and bakes the PBR atlases into `textures/`.
   - Swaps the parts to the atlas materials and re-saves the .blend.
   - Only run it on a freshly built .blend. Re-running it on a baked file is not supported.
3. `Blender --background atari-1040st.blend --python scripts/render.py`
   - Writes the final views into `renders/final/`. It does not save the .blend.

Outputs:
- `textures/st1040_{case,keys,details}_{basecolor,normal,orm}.png`.
  - The case atlas is 4096. The keys and details atlases are 2048.
  - ORM = occlusion (R), roughness (G), metallic (B). Normal maps are OpenGL convention.
- `textures/src/st1040_*.png` are bake inputs only. They are large, not power-of-two, and full of transparent space. The export stage must ignore them.
- No GLB has been exported and no decimation done. Both belong to the next stage.

Why the case atlas is 4096: the moulded rear and left-end labels and icons are 2-3 mm tall. At 2048 they would get about 2 px/mm, and they are relief, not print. Measured density:
- case: 0.215 mm/texel
- keys: 0.17 mm/texel (keytops; the sides get 0.3 of that)
- details: 0.11 mm/texel

The export stage can halve the case atlas if that is too heavy for the web.

## Frame and size
- Units are metres. x points right (seen from the front), the front face is at -y, z is up, and the origin is at the base centre. The glTF export turns -Y into +Z.
- Bounds check after the bake: 475.0 x 290.0 x 70.0 mm (70 includes the 3 mm feet). 145 objects, 18,923 faces (46,130 triangles).
- `case` and `fkey_strip` are manifold (0 non-manifold edges). So is every other mesh.
- Topology check: 0 degenerate faces (under 1e-9 m²), 0 loose verts or edges. build.py runs `dissolve_degenerate` at 0.01 mm on every mesh after the booleans, and cleans the decals the same way.
- All holes are real EXACT boolean pockets, and every cutter overshoots the face it cuts.
- Every object has scale 1. The only rotations are on keys (deck tilt) and F-keys (strip tilt).

## Hierarchy (wiring names, unchanged from the draft plus `fkey_strip`)
`ST1040_Root` holds these parts:
- `case`
- `fkey_strip`: new. The separate F-key wedge, with the F slots, badge recess and disk-LED slot.
- `keyboard`: `key_*` (95, incl. `key_f1`…`key_f10`). Origins are at the deck centre, and local Z is the travel axis.
- `badge`: `badge_plate`, `badge_fuji`, `badge_atari`, `badge_1040`, `badge_st`, `badge_f`
- `led_power`, `led_disk`
- `floppy`: `floppy_slot`, `floppy_eject`
- `rear_ports`: `port_modem`, `port_printer`, `port_hard_disk`, `port_floppy`, `blank_tv_panel`, `port_monitor`, `power_button`, `port_power_iec`, `reset_button`
- `left_ports`: `port_midi_out`, `port_midi_in`, `port_cartridge`
- `joystick_bay`: `port_joystick_1`, `port_mouse_0`
- `underside`: `foot_fl`, `foot_fr`, `foot_rl`, `foot_rr`, `underside_label`, `screws` (`screw_01`…`screw_10`)

Every draft node name is still present (checked by diffing against the draft .blend).

Custom properties:
- `ob['atlas']` (case / keys / details) is kept for the export stage.
- `ob['bake'] = 0` marks the LED lenses. They keep their flat `led_green` / `led_red` materials so 3d-web can light them, and they still have a UV layer.

Materials after the bake: `st1040_case`, `st1040_keys`, `st1040_details`, `led_green`, `led_red`. Each part has one UV layer, `BakeUV`.

## Done in the finish stage
- **F-key strip as a separate wedge.** Its end face is the pentagon from SM fig 1.3b and TCD fig4: top Z 64→68, a front face dropping 17 mm, the diagonal parting line down to Z 22, and a short bottom.
  - It sits in a pocket in the case with a 0.3 mm gap all round.
  - At both ends, a 2 mm dark gap separates it from the end blocks, as in TCD fig4/fig5.
- **Seams.**
  - The upper/lower shell line at z 17 runs along the front and both ends.
  - At the rear, the parting line is the z 60 lip, because the lower shell carries the port wall. The z 17 line stops at the corner wraps (|x| = 225.5, TCD fig7), and vertical seams run up to the lip there.
  - There is a full-height rear panel seam at X_rear 256, left of the monitor port (TCD fig6).
  - A keyboard side-plate groove runs 5 mm under the deck edge on both sides (SM fig 1.3b double line).
- **Hatch ribs** now run out through the rear edge. TCD fig6/fig7 show the scalloped rib ends from behind. The draft's Y 12 start came from parallax in the brief.
- **Keys.**
  - Row sculpt: top tilt vs the deck is +3 / +1 / 0 / -1.5 / -3° for rows 0-4, with heights 8.6 / 8.1 / 8.0 / 8.1 / 8.3 mm.
  - Cylindrical dish 0.5 mm deep across each keytop; the spacebar is flat. Return is flat-topped (L shape).
  - 0.45 mm edge bevels.
- **Key legends** are printed, in the UK ST layout from TCD fig2.
  - Letters are top-left; two-symbol keys have upper and lower legends; word keys (Esc, Backspace, Clr/Home…) use small type; the numpad is top-left; arrows are drawn shapes.
  - F1-F10 are small grey labels at the top-left of each slot key.
  - Sizes (font size in mm; Arial cap height in Blender is 0.557 x size), enlarged after review so they read at overview distance:
    - letters 11.0 (cap 6.1 mm on a 13.9 x 13.45 mm keytop)
    - two-symbol keys 6.4
    - numpad 7.6 (`* – +` 8.6)
    - word keys 4.8, shrunk to fit the keytop width minus 2.4 mm
    - F-labels 4.4
    - arrows 7.0 mm long
    Constants `SZ_*` live in `make_decals`. The old sizes were 5.8 / 3.7 / 4.0 / 2.8 / 2.5, and the old cap constant was wrongly 0.716, which placed legends low.
  - All of it is vector text (Arial as the Helvetica stand-in) rendered flat into `textures/src/st1040_top_print.png`, then projected top-down onto the cap tops and baked.
- **Badge.** "1040" and the superscript F are now drawn glyph outlines (`glyph_parts`): condensed and slightly italic, with no fonts and no T-junctions, so the decals are manifold.
  - The plate goes from light blue-grey behind the Fuji/ATARI to silver behind "1040ST" (TCD fig2/fig4).
  - Fuji, ATARI and ST still come from the reference SVGs.
- **Moulded icons and labels**, baked as 0.3 mm relief into the normal map:
  - Rear: phone, printer, hard disk, floppy, monitor cube, O / I by the rocker, ~ under the C14, // over Reset, plus the labels Modem, Printer, Hard Disk, Floppy Disk, Monitor, Power, Power, Reset (TCD fig6/fig7).
  - Left end: Out ♪[→] Midi ♪[→] In (TCD fig5).
  - Right end: floppy icon behind the slot (TCD fig4).
  - Strip: floppy icon right of the disk LED.
  - Underside: joystick, and joystick + mouse icons, with "1" / "0" by the bay.
- **Rating label artwork**, printed on the underside label (STF wording):
  - Fuji + ATARI, "ATARI 1040STF", "220/240V ~ 50Hz", "0.5A", a box reading "ATARI CORP. / MADE IN TAIWAN", a CAUTION/WARNING bar, the warning text, the Sunnyvale address, and "SERIAL NUMBER:".
- **Connectors.**
  - DB25 modem: male. A hollow metal D-shell with a recessed insert and 25 pins.
  - DB25 printer and DB19 hard disk: female. A proud insert with real socket holes.
  - The rear D-subs have hex standoffs (each with a hex hole) on the flange.
  - Floppy (14-pin) and monitor (13-pin) DINs, plus the MIDI 5-pin DINs: annular groove, pin holes and a key notch.
  - IEC C14: a shroud round a 7.5 mm recess with three metal blades standing in it.
  - Rocker: the face is tilted about 4.5° (the I side is proud, TCD fig6), with a white dot.
  - Cartridge: a socket deep in the slot with a slit and 2 x 20 contacts.
  - Joystick and mouse: DE9 male, with the wide row toward the bay mouth (TCD fig10).
- **Left end.** The stepped recess is open at the bottom, with rounded top corners. The end panel overhangs the MIDI face, as in TCD fig5. The cartridge slot also opens to the underside, which gives the notch seen in the underside photo.
- **Underside.** Positions were re-checked against `tcd1040stfm_fig11_label.jpg` with a 4-point homography of the flat underside. The photo is a view from below, so it is mirrored left-right.
  - The label is now 210 x 50 mm at y 12-62. It was 156 x 37.
  - Vent groups: rear y 66-96, middle y -22..8, and two front groups running onto the chamfer.
  - The front feet are at (±222, -96). The rear feet are 10 mm from the rear edge.
  - Screw rows were re-placed. One screw is in the bay floor and one is on the front chamfer.
  - The image-right rear corner came out wrong (two points landed outside ±237.5), so that side is mirrored or kept clear rather than measured.
- **Joystick bay.** Front-right, stepped L-shaped pocket, 22 mm deep:
  - a wide rear part (x 140-229) with the two DE9s in its vertical rear wall
  - a narrower front part (x 172-229)
  - the boss carrying `foot_fr`, which eats the outer front corner
  - drafted side walls
- **Disk LED** moved to X 429-442, in front of the "1040" print. This was measured against the strip ends in TCD fig2 and agrees with TCD fig4. The brief said 455-466, which parallax had pushed outward.
- **Bake.** Smart-project UVs per atlas, with texel weights: hidden dark pockets 0.2, faces pointing down 0.6, key sides 0.3, tiny islands 0.4. The bake gives base colour (with 30 % AO), roughness, metallic and AO, plus a height pass (fine plastic grain + mouldings) turned into a normal map. Colours are unchanged from the draft: case #B8B8AA, caps #D6D5C4, ink #2A2824.

## Known deviations (brief vs model)
1. **Rear port heights.** The brief has a centre line at z ~38 (E). The model uses:
   - D-subs z 22, DINs z 26, blank panel z 20-32
   - rocker z 38, C14 z 38, reset z 18
   - icons z 46, labels z 7.4-9.8
   These come from TCD fig6/fig7, scaled on the 25 mm C14 recess and the z 3 → z 60 rear wall (about 7.5 px/mm vertical). The photos clearly put the row low, with labels near the bottom edge.
2. **Joystick bay mirrored to front-right.** The brief said front-left in image space. The underside photo is a view from below, and P01 shows the mouse cable leaving on the right.
3. **Key pitch is 19.5 mm** (rectified P19 and P01 widths), against 19.05 nominal. At 19.05 the key field would be about 15 mm narrower than the photos.
4. **Strip zone.** It uses the height table (Y 118-157 from front), not the plan table, which is about 4 mm off.
5. **Floppy slot** centre is z 50 (SM fig 1.3b). TCD fig4 in perspective suggests about 41, and the brief tolerance is ±5. The 95 mm outline is still unsourced.
6. **Label size and vents** follow the homography, ±10 mm, not the brief's image-space percentages. The brief's label (X 32-65 %) is too small against fig11.
7. **Rear lower-shell step** (NOTES draft item) is not modelled. It was not visible in TCD fig6/fig7; only the seams are.
8. **Details not modelled:**
   - the front vent groups' extension along the chamfer face (the slots are vertical pockets)
   - the round plug next to the bay on the underside
   - a separate rounded end-plate seam on the right end (the plate edge is the z 17 line and the strip gap)
9. **Return key** has no dish. The keytop font is Arial, not Helvetica.
10. **Colour** is uncalibrated (brief estimates). No yellowing is baked.
11. **Legend legibility.** Key legends were enlarged (letters 11.0, F-labels 4.4) so they read at overview distance. They are probably a little larger than the real Atari print, a deliberate choice for screen legibility. The moulded rear and left port labels are relief-only and barely legible. The icons read.

## Assumptions (all estimated unless noted)
- The two Y conventions are converted only through `yf()` and `yr()`. Rear ports use `xr()`, which mirrors (the modem is at +x).
- UK keyboard legends as in TCD fig2. Where the photo is unclear, `¬`/`` ` `` sits left of Backspace and `~`/`#` right of Return.
- Moulded marks are relief only, with no albedo change. In ortho head-on light they read faintly, which is correct for the moulding.
- Rating values ("0.5A") are retyped from the STFM label in fig9/fig11. The wattage was unreadable and is left out.
- The DB19 standoff spacing (33.3 mm) and the DIN pin layouts are approximate. The pin counts are the real ones.
- Screws: 7 square and 3 round, per the SM count. The square/round assignment per hole is a guess from fig11.

## Still open (for a real unit or the export stage)
- Measure: floppy slot outline, left-end port centres, cap height, key pitch, rear port heights.
- Export stage: decimate the case (the rib grooves dominate) and the keys (bevels), export the GLB, and optionally halve the case atlas.
