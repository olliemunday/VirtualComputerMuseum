# Model brief: Atari 1040STF (Blender modelling agents work from this file)
Paths relative to this folder. Coordinates: X left->right as seen from the FRONT (user side), Y from REAR (0) to FRONT (290), Z up from table (0). "E" = estimated, "V" = verified by 2+ sources, "D" = derived by scaling drawings/photos. Everything marked E/D carries the tolerance shown; no mm drawing exists.

## Subject and scope
- Late Atari 1040STF (STf, 1986-88; shell shared with STFM). No RF modulator: the TV-out + Lo/Hi position on the rear is a flat BLANK panel, modelled as a separate removable part. Badge reads ATARI 1040ST with small superscript F.
- Fidelity game-ready, exterior only: case (upper/lower), keys, F-key strip, hatch block, floppy slot, rear/side ports (holes), badge, LEDs, feet, underside vents, screws. No monitor, no mouse. Tool Blender. Output: baked PBR textures, real holes, no near-coplanar faces.

## Dimensions
| item | value | unit | source | status |
|---|---|---|---|---|
| width | 475 | mm | Museon STf, Rheinland, STE records (S35,S09,S07) | V |
| depth | 290 | mm | Museon STf 29 cm, Tekniska 292 (S35,S36) | V (+-3) |
| height peak (rear block top, incl. lower shell, excl. nothing above) | 70 | mm | Museon STf 7 cm, Rheinland 70 | V (+-5; whether feet included unknown, assume yes) |
| keycap pitch (column) | 19.05 | mm | nominal; rectified P19 gave 19.5, P29 18.8 | E (+-0.5) |
| key row pitch along slope | 19.05 | mm (plan 18.7 after cos 11 deg) | nominal | E |
| keycap top size | ~16 x 16 | mm | not measured | E (+-1) |
| weight | 4.3-4.4 | kg | S36,S09 | V (not needed) |

## Height profile (side profile, rear = block end). Derived from SM fig 1.3b (images/sm_fig1.3_right_side_floppy_profile_p8.png), anchored 290 mm depth / 70 mm peak; photos P17/P21 agree qualitatively (perspective, not scaled). Tolerance +-3 mm height, +-6 mm along depth. Drawing's own aspect differs ~8% between axes, so treat as +-4 mm.
| feature | Y from front mm | Z mm |
|---|---|---|
| underside flat on table (4 feet, see below) | 35 to 290 | 0 |
| front lower edge: underside chamfers up toward the front | 0 to 35 | 16 -> 0 |
| front lip bottom / seam between upper and lower shell | 0 | ~16 (upper shell lower edge ~17 along whole side) |
| lower-shell seam line | along sides | ~10 (E) |
| front lip top (keyboard plate front edge) | 0 | 33.5 |
| keyboard plate top at back edge (under F-key strip) | 118 | 57 |
| keyboard plate slope | 0 to 118 | rises 23.8 mm, angle 11 deg +-1.5 |
| keycap tops | front row ~48, back row ~63 (cap height ~9-10 above plate) | E |
| F-key strip block (wedge, slanted top, front face drops to plate) | 118 to 157 | top 64 (front) rising to 68 (back) |
| gap between strip and hatch block | 157 to 159 | (2 mm groove) |
| rear hatch block / end blocks | 159 to 290 | top 70, bottom of block face at 17; corner radius ~5 |
End blocks (left and right of the rear block) are flush with the case side walls; the side face of the rear block spans Z 17-70, Y 159-290 (both ends). Floppy slot is on the right block, MIDI/cartridge on the left block.

## Plan layout (rectified P19, images/tcd_fig2_rectified_475x290.png)
Rectification: 4-point homography. Source corners (original px): front-left (53,1590), front-right (2955,1590), hatch-lip left (143,630), hatch-lip right (2798,630). Mapped to 475x290 (front edge to Y=290, lip line to Y=126 per SM top view proportions: hatch block 44%, F-key strip 15%, keyboard 41% of depth). Output scale 3.00 px/mm (1425x870 px). Rear edge top lands at Y~12 instead of 0 because it is 70 mm high (parallax); heights above the front-edge plane displace outward, so positions on the strip/rear block are +-8 mm, on keys +-4 mm. Cross-check: key pitch from P29 (high-res, perspective-corrected by width ratio) 18.8 mm vs P19 19.5, nominal 19.05 -> consistent.
Depth zones (SM fig 1.1b, E +-6 mm): rear hatch block Y 0-126 (ribbed field itself Y ~12-102, X ~17-465, diagonal ribs rising to the right, ribs ~4.5 mm pitch visible in P19/P23); F-key strip Y 126-169; keyboard Y 169-290.
| element | X mm (left->right) | Y mm (rear=0) | notes (all E) |
|---|---|---|---|
| main key block (Esc..Backspace) | 11-316 | 175-285 | 5 rows incl. spacebar row; Esc centre ~(18,188) |
| row centres in plan | | 188 (number row), 206 (Q), 224 (A), 243 (Z), 259-262 (space) | ~18.7-19.2 spacing |
| cursor/edit block (Help/Undo, Insert/arrows) | 322-~385 | 175-245 | 3 cols x 3 rows |
| numpad | 390-~462 | 175-285 | 4 cols x 5 rows, Enter tall, 0 wide; 18 keys |
| F-key strip slots (10) | 18 to 327 | 148-168 | slanted parallelogram slots, pitch ~29.4, ~26 wide, ~19 tall, slant ~15 mm; flush decals (F1..F10) |
| badge plate (parallelogram, recessed silver) | 358-460 | 137-148 | ~100 x 10 mm; Fuji + ATARI at left, "1040ST" + superscript F right |
| disk-busy LED lens (bar) | ~455-466 | ~152 | ~11 x 2 mm, right end of strip; small floppy icon at X~466 |
| power LED lens (bar) | ~10-22 | ~276 | ~12 x 2 mm, front-left on keyboard bezel |
Key layout: 94/95-key (UK/US variants differ slightly; legends baked texture, ST layout: Esc, 1-0, minus/plus, backspace; Tab/QWERTY; Control/ASDF + tall Return; Shift/ZXCV + short right Shift; Alternate, spacebar ~ X 66-239 (~ 9 pitches), CapsLock; Help/Undo; Insert, up arrow, Clr Home; left/down/right; numpad ( ) / *, 7 8 9 -, 4 5 6 +, 1 2 3, tall Enter, 0, .). Use SM fig 1.1b (images/sm_fig1.1_upper_case_top_p6.png) for the layout silhouette; P19 for legends.

## Rear (view from rear, left to right in the VIEWER's frame; in model X (front view) the order is mirrored: modem at RIGHT in model space)
SM fig 1.4b panel width 620 px = 475 mm (0.766 mm/px), cross-checked on TCD fig6 (+-8%, only the right half photographed). Centre positions from the viewer's left edge (add mirror: X_model = 475 - X_rear):
| port | X_rear mm | size (standard) |
|---|---|---|
| modem DB25 male | 50 | DB25 shell ~ 53 x 12.5 |
| printer DB25 female | 111 | same |
| hard disk DB19 | 165 | ~ 40 x 12 (E) |
| floppy DIN (6 pin) | 204 | DIN ~ 19 dia hole, recessed |
| BLANK panel (TV-out + Lo/Hi) | 222-253 | separate removable flat plate ~ 31 x 12; no holes |
| monitor DIN (13 pin) | 289 | ~ 20 dia |
| power rocker | 330 | ~ 34 x 11 slot, black rocker, I/O marks |
| IEC C14 inlet | 392 | C14 recess ~ 32 x 25 (TCD fig6), flat face |
| reset button | 429 | ~ 7 x 7 square, near bottom edge |
Ports sit on the rear wall below the hatch lip, centre line at Z ~ 38 (E). Rear wall Z 17-60 (hatch ribs run full width above, ribs visible on the rear face, TCD fig6). Icons/labels under each port (symbols only: modem, printer, monitor cube, floppy, power ~, reset //).
## Left end (MIDI + cartridge), SM fig 1.2b: from the rear, MIDI Out at Y 24, MIDI In at Y 46 (5-pin DIN, ~13.5 mm dia holes), cartridge slot Y 60-121 (width ~60), height ~10 mm; all in a stepped recess low on the end block, centre Z ~ 17-20 (E +-5). Detail photo: P22 (tcd1040stfm_fig5_left_ports.jpg).
## Right end, SM fig 1.3b/P21/P06: floppy slot in the rear block: recess outline ~95 mm wide (Y 167-262 from front i.e. 28-123 from rear), eject recess step ~25 mm tall, slit ~3 mm, centre Z ~ 50 (E +-5). Slot stays 6% (7.7 mm) behind the block front edge. Floppy LED is the strip bar above.
## Underside (images/tcd1040stfm_fig11_label.jpg is the full underside; fig9_bottom is the rating-label closeup; filenames from extraction are swapped vs content)
- 4 round rubber feet near corners, ~12 mm dia, ~14 mm in from side and edge; the front-left foot sits on the joystick-bay boss. E.
- Joystick bay: stepped recess front-left, X ~ 8-22% of width, Y ~ 52-85% of depth from rear (E), two DE9 ports at upper step, arrows icons above.
- Vent slot groups: long rear group (~X 15-85%, Y ~10-22%), long middle group (~X 15-86%, Y ~38-50%) and two front-right groups (~X 30-46% and 56-90%, Y ~70-85%); slots slanted. Rating label plate recessed ~ X 32-65%, Y 24-37%. E.
- Screws: 7 square-hole + 3 round-hole (SM p46), 10 total; positions roughly along rear and middle rows (see fig11), one round screw near front centre.

## Image use by area
| area | use | notes |
|---|---|---|
| plan/keys/hatch/strip | images/tcd_fig2_rectified_475x290.png (scale 3 px/mm); atari1040_Hof_HOF7628.jpg (P29 keyboard, German legends); atari1040_Atari_1040_STFM.jpg (P03 cutout) | measure only; rectified image has parallax errors above |
| silhouette/layout | images/sm_fig1.1_upper_case_top_p6.png | proportional, no scale |
| side profile | images/sm_fig1.3_..._p8.png, sm_fig1.2_..._p7.png; photos tcd1040stfm_fig3_left.jpg, fig4_right_floppy.jpg, atari1040_Atari_1040STFM_52657232968.jpg (P17) | scale: 290 mm = drawing width |
| rear | images/sm_fig1.4_back_panel_ports_p9.png; tcd1040stfm_fig6_rear.jpg, fig7/fig8 closeups, fig10 joystick bay | |
| underside | tcd1040stfm_fig11_label.jpg, fig9_bottom.jpg, fig10_joystick_ports.jpg | |
| colour/materials | atari1040_Atari_1040STf.jpg (P01), atari1040_Atari_1040_ST_F_with_monochrome_screen.jpg (P14), brochure_1040stf_p1/p2 jpgs, atari1040_Atari_1040_STF_+_SM_124.JPG (P13 yellowed) | mouse/monitor occlude P13/P14/P18 right end: colour and 3/4 only |
| badge/logo | atari1040_Atari_ST_case_badge_closeup.jpg (520ST shape only), P16, P29, brochure cover | |
| floppy | P06 (Rama 4862), P16, P17, SM p8 | |

## Materials and colours (estimated from photos, +-10 per channel, no Atari spec)
Case upper and lower: warm light grey-beige ~ #B8B8AA (clean studio P01/P14); slightly yellowed units trend to #BEC0B4/#A09D8A, do not bake yellowing. Keycaps ~ #D6D5C4 (double-shot, legends dark grey/brown print; F-key slot decals same colour as case). Rear/vent interior dark. Floppy slot interior black; rocker black ABS; ports black/metal; badge plate silver/blue-grey with blue ATARI wordmark, dark "1040ST". Matte, fine texture (roughness ~0.6-0.7).

## Logos (reference/)
- AtariFuji.svg (CC0, Fuji only), Atari_ST_logo-01.svg / -05.svg (typeface reference for ST). Place Fuji at left of badge plate (badge X 358-370 area); "ATARI" wordmark in blue (~#2A4FA0) beside it; "1040ST" with small superscript F redrawn from P29/P19/brochure cover. Label on underside: Fuji + "ATARI 1040STF" (STFM label text is "1040STFM", write STF). Port icon symbols draw fresh.
## Licence rules
No pixels from CC BY/BY-SA or TCD photos in any texture; TCD photos (licence unstated) measure/layout only; service manual, brochure, museum records facts only. Draw textures and logos fresh. Atari marks are trademarks; credit in credits.txt.

## Known gaps
- No true STF rear photo; blank-panel shape unknown (modelled flat). No mm drawing; heights +-3-4 mm, plan positions on elevated parts +-8 mm; floppy slot width ~90-95 mm unsourced; left-end port centres and underside screw/foot positions approximate; keycap size/legends not measured; no keycap macro or STF badge macro; colour uncalibrated.
