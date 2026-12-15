# Model brief: BBC Micro Model B + Cumana flat dual drive

Single working doc for the modelling agents. decisions.md overrides everything else. Paths are relative to this folder. "est" = estimate (flagged, see Gaps).

## 1. Subject, fidelity, scope, tool
- Subject: Acorn BBC Microcomputer Model B, early Type 1 (Futaba keyboard) case, 1981-82 fascia. Plus Cumana flat dual 5.25" floppy drive (separate object, sits beside or under the computer).
- Fidelity: game-ready realtime web (three.js GLB), few hundred K tris max, baked PBR textures, real holes for vents/slots/ports, no near-coplanar faces.
- Scope: exterior only. Case, 74 keys + legends, fascia text/owl, 3 LEDs, 7 fascia vents, rear plate + ports, underside strip, 4 feet, drive front slots/LEDs. Cable optional. No interior.
- Tool: Blender via Blender MCP. Units: metres in file; scripts work in mm then scale 0.001. Origin base centre, front +z, floor y=0, +x to the viewer's right when looking at the front (applied at export). Write scripts to scripts/, bakes to textures/, renders to renders/draft|final.

## 2. Reconciled dimensions
| Item | Value | Unit | Source | Flag |
|---|---|---|---|---|
| Case width (left-right) | 415 | mm | S27 (B+ manual, same case) | +/-5 (410 S01/S03; photo implies ~412) |
| Case depth (front-back) | 345 | mm | S27, S01, S02, S03 | verified |
| Overall height incl feet (rear top) | 73 | mm | S27 | rear is tallest point |
| Front top-edge height incl feet | 45 | mm | S35 drawings + left photos | est +/-8 |
| Slope angle | derived = atan((73-45)/345) ~ 4.6 deg | deg | from above | do not set a nominal angle |
| Feet | 4 round stick-on domes, dia 14, height 5 | mm | S35 parts list (qty 4); size est | est |
| Foot positions | near the 4 corners, ~25 mm in from each side edge and ~22 mm in from front/rear edge | mm | ca_bbc_iss1_underneath.jpg (front pair seen) | est |
| Weight | 3.7 | kg | S01/S03/S04 | not modelled |
| Key pitch | 19.05 both axes | mm | S07 spec, S37 CSV | verified (photo 19.2 is error) |
| Key count / rows | 74 incl BREAK, 6 rows | | S37, photos | verified |
| Key-centre extent | 300.04 x 95.25 | mm | S37 CSV | verified (replica layout) |
| Key block offset | block centre ~ +10 mm right of case centre | mm | I25 top view | est +/-3 |
| Fascia/keyboard recess (dark panel) | ~367 W x ~167 D, set into lid front | mm | I25 | est +/-8% |
| Lip around recess | front ~15, left ~25, right ~21 | mm | I25 | est |
| Fascia vent block (7 slots) | ~53 W x ~25 D at far left of the rear edge of the recess | mm | I25 | est |
| LED centres | X = -131.7, -111.4, -91.0 (from case centre), 27 mm behind front edge, 3 mm red domes | mm | I25 (spacing 20.4 agrees with S36 20) | est |
| Cumana dual | 320 W x 51 H x 312 L; 5.8 kg | mm | S09 (single source) | est +/-5 |
Not documented: key plane height, key travel, keycap height, bevel radii, left/right panel details. Use the estimates in section 6.

## 3. Images and drawings per area
Scale for photos: I25 `reference/images/wc_Acorn_BBC_Microcomputer.jpg` (2490x1868): front lip = 415 mm gives ~4.6 px/mm at native size (3.72 px/mm in a 2000 px display copy). Perspective: rear is narrower, so measure only on the front plane.

| Area | Use | Shows / scale notes |
|---|---|---|
| Overall wedge form | `images/s35_service_manual_p79_exploded_assembly_9-2.png`, `images/s35_service_manual_p81_case_lower_assembly_9-3.png` | Official exploded isometric. Lid with keyboard recess stepped outline (extra notches left and right), lower case wedge with front lip, rear plate item 6 hole layout, PSU, 4 feet (item 8), bottom label cut-out. Not dimensioned; trace proportions only. |
| Side/profile | `images/wc_BBC_Micro_left.jpeg` (1280), `images/wc_BBC_Micro_Left_Modified.jpg` (1024) | Left 3/4, perspective, lid overhang, side seam near the base, front bevel. No true side-on photo exists. |
| Top / keys / fascia layout | `images/wc_Acorn_BBC_Microcomputer.jpg` (I25, best, near-ortho) and `images/wc_A_BBC_microcomputer.jpg` (I26, CC0, close front, legends) | Key positions, recess outline, fascia text, owl, vents, LEDs. |
| Fascia secondary | `images/wc_BBC_Micro.jpeg` (1920, straight-on), `images/wc_BBC_Micro_Front_Restored.jpg` (1024 straight-on, 7-slot vent) | Cross-check vents and ribbed left block. |
| Colour / whole machine | `images/wc_Acorn_BBC_Micro.jpg`, `images/wc_Acorn_BBC_Model_B_-_Retrosystems_2010.jpg`, `images/wc_Acorn_BBC_Model_B_with_peripherals_2190363690_.jpg` | 3/4 views; peripherals image shows flat boxes beside the machine (scale context). |
| Keycaps / legends | `images/wc_BBC_Micro_keyboard.jpg`, `images/wc_BBC_Micro_function_keys.jpg`, `images/wc_Acorn_BBC_B_microcomputer_-_keyboard.jpg` | Cap shape, legends, f-key colour. |
| Keyboard layout | `images/wc_BBC_Micro_Type_1.jpg` (bare Type 1 PCB with caps), `images/wc_BBC_Micro_Type_1_--_Futaba_stabiliser_mount.jpg` | Key widths, spacebar bar and stabiliser. |
| LEDs | `images/wc_BBC_Micro_Type_1_--_LEDs.jpg` | Red 3 mm style LED domes, white legend above. |
| Rear plate | `images/wc_BBC_Micro_rear.jpeg` (frontal, use for measuring), `images/wc_BBC_Micro_Model_B_rear_ports.jpg` (oblique, detail and text) | Section 5. |
| Econet hole | `images/wc_BBC_B_Econet.jpg` | Econet socket area. |
| Underside | `images/ca_bbc_iss1_underneath.jpg` (600x402) | Label, strip, front feet. |
| Cumana drive | `images/ch_cumana_flat_dual_drive.jpg` (straight front/top, form to trace), `images/cumana_datasheet_p1_dual_drive_photo.png` (oblique advertising photo, front detail and colour) | Section 7. |
| Dimension text | `extracted/S27_service_manual_sec2_modelBplus.md`, `extracted/S09_cumana_dual_drive_datasheet.md` | Extracted spec text. |
| Key centres | `extracted/dbhq_bbc-keyboard_key_centres_mm.csv` | Section 4. |
| Logos | `logos/domesday86_Acorn-BBC-Owl-Logo.svg` (+ PNG), `logos/fascia_text_crop_A_BBC_microcomputer_CC0.png`, `logos/fascia_text_crop_Acorn_BBC_Microcomputer_PD.png` | Section 8. |

## 4. Keyboard
- Centres: `reference/extracted/dbhq_bbc-keyboard_key_centres_mm.csv` (columns ref,x_mm,y_mm,rot). PCB frame, y grows toward the FRONT of the machine (row 1 = f-keys at the back). Key block centre in CSV frame = (221.46, 168.275). Model X = x - 221.46 + 10 (offset, est), Z toward front from the block centre = y - 168.275 (then place the block per section 2). Ignore `rot`.
- Rows (y mm, count, left to right):
  1. y 120.65, 11: f0-f9 (red) + BREAK (black, last, x 309.56). The f-key row sits behind the number row, starting at x 119.06.
  2. y 139.7, 16: ESCAPE, 1-9, 0 (slashed), =/-, ~/^, |/\, left arrow, right arrow.
  3. y 158.75, 16: TAB, Q-P, @, {/[, pound/underscore, up arrow, down arrow (arrows at x 352.4, 371.5).
  4. y 177.8, 15: CAPS LOCK, CTRL, A-L, ;+, :*, ]}, RETURN (x 347.66).
  5. y 196.85, 15: SHIFT LOCK, SHIFT(L), Z-M, <, >, ?/, SHIFT(R), DELETE, COPY.
  6. y 215.9, 1: spacebar, centre x 204.79.
- Key widths (u = 19.05 mm), derived from CSV gaps and checked on I25: 1u for almost all keys; TAB 1.5u (left edge 66.7); SHIFT left and right 1.5u; RETURN 2u (x 328.6 to 366.7); spacebar ~8u = 152 mm, centre x 204.79 (est +/-10). CAPS LOCK, SHIFT LOCK, CTRL, DELETE, COPY, BREAK, ESCAPE 1u. Cap footprint ~17.5 mm square at base (gap ~1.5), top ~14 mm, cap height above plate ~16 mm (all est). Spacebar is a long flat black bar.
- Colours: f0-f9 `#c02c24` (I26 reads brighter `#e96a4a`, lit differently); all other keys black `#100e0f`; BREAK black (dark). Arrow keys and COPY look dark olive-brown in I25 (optional, RAL 8014 hearsay, `#3a3426` est); decisions says other keys black, so use black unless a spare pass is available.
- Legends: cream/white lettering `#e6e0cf`; f-keys carry italic-style `f0`..`f9` in cream; single-line legends (ESCAPE, TAB, CTRL, SHIFT, RETURN, DELETE, COPY, BREAK) in small caps; stacked legends on number row (shifted symbol over base, e.g. `!`/`1`); CAPS LOCK and SHIFT LOCK on two lines. Read exact glyphs from I25/I26.
- Cap texture: matte plastic, slight sheen, bake legends into a key atlas (hand-painted/vector, see licence).

## 5. Rear plate, underside, vents, feet
Rear plate: black, recessed below the lid overhang, ~293 mm wide x ~45 mm tall, spanning d 15 to 308 mm (see below); at the far end (seen from behind, right) a separate recessed black mains panel. Measurements from `wc_BBC_Micro_rear.jpeg` (frontal, 0.339 mm/px at the 1400 px crop, case width 415 mm).

Distances d measured from the viewer's LEFT edge of the case when looking at the rear (= machine right side, +x). Machine X = 207.5 - d (mm, from case centre).
| Order seen from behind (L to R) | Item | d (mm) | Notes |
|---|---|---|---|
| 1 | UHF out | 45 | small round socket, hole ~8 mm |
| 2 | video out | 74 | BNC, ~12 mm |
| 3 | RGB | 104 | 6-pin DIN, hole ~16 mm |
| 4 | RS423 | 123 | DIN, ~16 mm |
| 5 | cassette | 142 | DIN, ~16 mm |
| 6 | analogue in | 212 | 15-way D, shell ~38 x 12 mm, in a rectangular cut-out |
| 7 | Econet hole | 282 | round hole for DIN-sized socket (empty on Model B), ~16 mm |
| - | vent slot 1 / slot 2 | 50 to 148, and 172 to 273 | two long slots at the top of the plate, under the lid lip, ~6 mm tall, real holes |
| - | mains panel | 337 to 400 | black recessed rect ~63 x 35 mm with a rocker switch (labelled On/Off) and a fixed mains lead exit at d ~385, bottom |
All d are est +/-5 (frontal photo, slight lens). Port height: roughly mid-plate; sockets sit ~12 mm from the plate bottom edge (est). Text on plate (white, small, sans): "UHF out", "video out", "RGB", "RS423", "cassette", "analogue in", "econet", plus "Designed by Acorn Computers Limited, Cambridge, England  (c)1981 Registered design" along the upper edge between the slots (see licence notes; Acorn only appears as text here). Mains rating text on the mains panel is not legible; leave as a blank label area. This partly resolves decisions B1's "mains inlet undocumented": mains is a fixed lead at the right end of the rear (est).

Underside (`ca_bbc_iss1_underneath.jpg`): large cream-grey warning/serial label across the middle (black text on lighter panel), a long recessed black strip under the front lip with silver screws (row of ~6) and white labels left to right: Tube, 1MHz BUS, user port, printer, disc drive (arrow marks). Model: recessed dark strip ~300 W x 15 H mm with 5 labelled marks, no real cut-outs. A smaller rating label near the PSU side. Strip position: along the front lip, ~12 mm from the front edge (est).

Vents: 7 slots in the fascia block (rear-left of the recess), vertical slots, ~3 x 20 mm each, pitch ~7 mm, in a light-grey ribbed insert (real holes); 2 long slots at the rear plate; 4 feet underneath. Left ribbed block (beside ESCAPE): plain ribbed raised block, ~22 W x 52 D x 4 H mm, dark; in I25 it reads as a flat dark rectangle, in left.jpeg raised and ribbed. Use ribbed/raised.

Feet: 4 round stick-on domes, dia ~14 mm, height ~5 mm, light grey; the two front feet are visible near the front corners in the underside photo, one dark flat, one domed black (colour varies; use black rubber `#1a1a1a`).

## 6. Materials and colours
| Part | Colour (sRGB, est, sampled, uncalibrated) | Finish |
|---|---|---|
| Case lid / lower case | `#c7b094` (base, per decisions); front lip `#cebd9e`; other photos `#d8c5a7`, slightly green cast in left.jpeg | matte, fine leather-like grain, roughness ~0.7 |
| Keyboard fascia panel | dark grey `#2f2e33` (est) | matte to satin; a lighter reflective strip across the top edge of the recess (silver/clear, text printed behind) |
| Keycaps | black `#100e0f`; f0-f9 `#c02c24` | satin, roughness ~0.45 |
| Legends | cream `#e6e0cf` | print |
| LED domes | red `#a01818`, slightly emissive off-state dim | glossy translucent |
| Rear plate | black `#101012`, white text `#e8e8e8` | matte |
| Vent insert | light grey `#a9a9a4` | matte |
| Feet | black `#1a1a1a` | rubber |
| Cumana body | cream `#cfc3a3` (est, from datasheet photo and I09: similar to case, slightly lighter), bezel black `#121212` | matte |

## 7. Cumana flat dual drive
- Form (trace `images/ch_cumana_flat_dual_drive.jpg`): flat cuboid, cream top and sides, black front bezel running the full width, two identical drive slots side by side. Size 320 W x 51 H x 312 L mm (S09).
- Front per drive: a dark recessed horizontal slot (5.25" opening, est ~135 W x 7 H, centre 80 and 240 mm across), a black round-ended lever latch standing above the right half of the slot (lever ~15 mm), and a cream label plate at the lower left of the slot with Cumana logo and a white number box: red "1" for the LEFT drive and "0" for the RIGHT drive (as in I09; text reads "drive 1" left, "drive 0" right). The datasheet photo shows the same bezel, with a darker slot area per drive.
- LEDs: datasheet text claims a front LED per drive; none visible in I09. Add a 3 mm red LED above the left end of each slot, flag as unverified. Rear panel (mains inlet, fuse, illuminated switch, 34-way ribbon cable clamp per S09) is not photographed; model only if the drive is seen from behind, as blank.
- AND01 is a different design, not used. Cumana "Floppy Disk System" interface-board photos were removed (not the drive).
- Logo: Cumana wordmark with stacked-ring mark (trademark, redraw as vector, do not reuse the photo).

## 8. Logos, text, placements, licence handling (decisions M4)
- Owl: `reference/logos/domesday86_Acorn-BBC-Owl-Logo.svg` (864 x 595 pt page, 197 paths, dot-matrix owl built from circles on a grid, fill `#231f20`). Use as the geometric source: crop to the owl, re-trace/clean as our own vector, or rebuild from the dot grid. Site-level CC BY-SA 4.0 footer does not clearly cover the BBC/Acorn mark; treat as reference only, do not ship the file as-is. Placement: top-right of the fascia strip, ~14 x 14 mm, at the right of the text block, dark on a light/silver strip.
- Fascia text (traceable crops `logos/fascia_text_crop_*.png`): upper line "BRITISH BROADCASTING CORPORATION" small caps, lower line "MICROCOMPUTER SYSTEM" larger, both dark/black on the light strip, left of the owl, right-aligned above the arrow keys. Re-trace as vector or set in a similar serif (Times-like) font. No Acorn logo on the front (decisions M3).
- Rear plate: Acorn as text only (section 5).
- Licence handling (M4): textures hand-painted/baked from our own geometry; photos are for measurement and colour sampling only (CC0/PD photos preferred for colour: I26 CC0 `wc_A_BBC_microcomputer.jpg`, I25 PD `wc_Acorn_BBC_Microcomputer.jpg`). Do not project CC BY-SA, copyrighted or Science Museum (BY-NC-SA) photos into textures. Owl, legends, Cumana label re-traced as vector. See credits.txt.

## 9. Assumptions
- Front height 45 mm and slope ~4.6 deg (est from S35 and left photos).
- Case width 415 (official, B+ manual; Model B case assumed identical).
- Top is a smooth wedge with a stepped keyboard recess, side seam low near the base (lid/lower split), small bevels ~2-3 mm.
- Feet 5 mm high, dia 14.
- Right and left side panels plain; no side connectors.
- 7 fascia vent slots (m2 default), ribbed left block plain.

## 10. Known gaps and tolerances
| Gap | Tolerance |
|---|---|
| Front height / slope | +/-8 mm / +/-1.5 deg |
| Width | +/-5 mm |
| Port x positions | +/-5 mm |
| Port y, hole sizes, vent sizes, bevel radii | +/-2-3 mm |
| Key plane height, travel, cap height | +/-3 mm |
| Spacebar width/centre | +/-10 mm |
| Fascia panel dark grey and Cumana body colour | uncalibrated |
| Cumana dims single source; LEDs and rear panel unverified | +/-5 mm |
| Mains panel layout and lead exit | +/-5 mm, details unverified |
| Colours | sampled, uncalibrated, aged; RAL codes are hearsay |
Close later with a measured real machine (front/rear heights, slope, key plane, feet) and a side-on photo against a ruler.
