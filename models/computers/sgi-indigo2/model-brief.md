# Model brief: SGI Indigo2 (IP22) + CRT, keyboard, mouse

## Subject / scope
- Teal Indigo2 desktop workstation, R4400 era (1993-96), no round graphics badge (Rules666 photo). Purple IMPACT shares the chassis: use for shape only.
- Fidelity: game-ready (three.js), exterior only. Tool: Blender via Blender MCP. Bar: baked PBR, real holes, no near-coplanar faces.
- Parts: chassis with separate hinged bezel, two clip-on floor-stand wedges, GDM-17E11-style 17 in CRT on tilt-swivel base, PS/2 SGI keyboard, mouse, cables optional.

## Dimensions (final, decisions applied)
| Item | Value | Unit | Confidence | Source | Decision |
|---|---|---|---|---|---|
| Case | 18.5 W x 18.5 D x 5.0 H (470 x 470 x 127 mm) | in | good (not verified; guide + museum snippet independent) | 007-2849-004 p299, datasheet | M4 |
| Case weight | 40 (IMPACT figure) | lb | low, not modelling-critical | 007-2849-004 | M4 |
| Bezel | separate piece, seam at ~28% of front width from left; spans full height of front face | - | medium (photo) | Rules666 front, obsolyte flap-off | M4, m2 |
| Bays | 5-1/4 in at left, 3-1/2 in at right above system-disk slot (bottom right); ~28%-100% of width region behind flap; sizes use standard drive faces (5.25 in = 146 mm wide, 3.5 in = 102 mm wide) | in | medium layout, estimated sizes | Guide Fig 2-5, 2-4 | m2 |
| Feet / stand | two clip-on moulded wedges under chassis, raise unit roughly 0.5-1 in; no dims | in | estimate | Guide Fig 2-7 | m4 |
| Monitor | generic 17 in CRT envelope 16 W x 15.5 H x 17 D (incl. base) | in | estimate +/-10%; keep out of exhibit text | GDM-17E11 drawing (no scale) | M1 |
| Monitor base | flat wedge plate with round swivel boss; ~12 in wide, ~2 in high | in | estimate | Fig 30, nonimpact Fig 2-7 | M1 |
| Keyboard | ~18.5 W x 6.5 D x 1.3 H, 101-key | in | estimate | photos (Wegner) | M3 |
| Mouse | ~4 L x 2.4 W x 1.4 H, 3-button | in | estimate | photos | M3 |
Not to use: 403.6 x 426.3 x 450 mm snippet; 19 in monitor dims (18.7 x 18.9 x 19.9 in).

## Images to use (reference/images/)
Case/front:
- commons_SGI_Indigo2_Front.jpg: clean teal front elevation-ish, 5901x2074. Fit by width = 18.5 in; check height against 5.0 in (about 5% perspective error, not a true ortho).
- hcm_nl_Indigo-2-Front.jpg: colour check only; edited and cropped, includes top lid. Reference-only.
- obsolyte_i2_front.jpg / _front_open.jpg / _front_off.jpg: XZ unit closed, flap open, flap off showing power/reset, bays, hex grilles. 320-510 px, low-res, layout only. Reference-only.
- obsolyte_i2_top_off.jpg / _top_rear.jpg: top cover off, rear angle. Layout only. Reference-only.
- guide_impact_bezel_release_remove_fig2-3_2-4.png, guide_impact_drive_bays_fig2-5.png, guide_impact_power_reset_switch_fig2-35.png, guide_nonimpact_system_disk_slot_fig2-4.png: bezel tabs/lockbar slot, bay positions, power + reset, system disk slot. No scale.
Side vents / top / feet:
- commons_SGI_Indigo2_1.jpg: one teal + purple units on stands, side vent ribs (low angle). Mirror front rib pitch; side ribs estimated.
- commons_SGI_Indigo_2_1_Wegner.jpg: purple front/top close, cube badge, keyboard, monitor controls. Shape only.
- guide_impact_floor_stand_fig2-7.png: stand pieces and underside guides.
Rear:
- commons_SGI_Indigo2_back.jpg (5872x2080) and techpubs_wiki_I2_Teal_Rear.jpg (reference-only): full rear panel. Fit by width.
- guide_impact_rear_and_monitor_back_fig2-10.png, guide_impact_rear_audio_ports_fig2-13_2-14.png: port order, audio jacks, fan.
Monitor:
- guide_gdm17e11_monitor_drawing_fig30_p88.png: front + rear 3/4 line drawing, no scale; scale to the 16 x 15.5 x 17 in envelope.
- commons_SGI_CRT_monitors_unicron1bot.jpg: front control strip, power button + 2 LEDs, cube logo, swivel base.
- commons_SGI_Indy_CRT_Keyboard_Mouse.jpg: Indy-era CRT/keyboard/mouse front, stand-in only.
- guide_nonimpact_monitor_on_chassis_fig2-7.png: monitor on chassis.
Keyboard / mouse:
- commons_SGI_Indigo2_mit_Maya.jpg: purple Indigo2 + CRT + keyboard + mouse 3/4 (shape source per M3).
- guide_keyboard_mouse_indigo_and_ps2_styles_p57.png, guide_impact_parts_overview_fig2-1.png: PS/2 style keyboard/mouse drawings, no dims.
- commons_SGI_RT6856T_keyboard_Patterson.jpg: key switch detail; may be a different SGI keyboard, reference-only.
Logos:
- SGI_Indigo2_logo.svg: 1993 Indigo2 wordmark shape reference only; do not import pixels or paths (M2).
- enwiki_Silicon_Graphics_logo.png: gold 3D cube raster, visual reference only.
- guide_indigo2_graphics_badges_fig3.png: badge layout and colours.

## Materials and colours (estimates, tune by eye against Rules666 + HCM)
- Chassis/bezel teal ~#3A7F7C (+/-15; photos disagree ~16 in R due to warm cast). SGI calls the skin "green".
- Vent ribs same teal, slightly darker AO. Drive faces, hex grilles, lockbar slot: dark grey/black (#1E1E20).
- Peripherals and monitor: granite grey, sampled by eye from Indy photo (~#B8B6B0 light speckled grey); stand-in, flagged.
- Badge: silver 3-segment cube. Monitor screen: glossy dark glass.

## Textures and logos (decisions M2, m6)
- All shipped textures procedural or hand-made. No photo pixels, no SVG pixels or traced outlines. Reference-only images are never sampled.
- Redraw the Indigo2 script and SiliconGraphics wordmark and the silver cube as geometry or hand-drawn decals; museum-use trademark note in credits. Never use Aonc or 1999 tricolour logos.
- Speckle, ribs, grain: procedural noise / geometry.

## Front panel, left to right (closed)
1. Left ~28%: ribbed vent block (fixed chassis part) with silver cube badge and "SiliconGraphics" wordmark.
2. Seam at ~28%. Right ~72%: hinged bezel flap, ribs continue across lower width, diagonal sweep, "INDIGO2" script. No round graphics badge in this model (optional XZ blue/white badge lower right if wanted later).
3. Release tabs on bezel sides; lockbar slot on chassis front edge.
Behind flap (flap-open pose optional): power button (round) with recessed reset at far left beside vents; wide 5-1/4 bay left; narrow vertical slot; 3-1/2 bay right above system-disk slot (black face, green LED); three hex-mesh grilles under left bay. Closed front shows no button, floppy or CD slot.

## Rear panel (estimated layout, mirror of photo)
Left to right as seen from the back: fan grille, AC inlet, serial/parallel/Ethernet cluster (AUI + 10BT), PS/2 keyboard and mouse with icons, five 3.5 mm audio jacks (mic in, line in, line out, headphone out, digital in/out), SCSI port, then the graphics option slot panel with 13W3 monitor connector at right. Exact port positions: take from Rules666 back photo by eye.

## Known gaps / estimates
- Monitor, keyboard, mouse sizes estimated; monitor +/-10%.
- Side vents, top lid (plain slightly curved), underside and feet estimated; no clean teal side or underside photo.
- Stand and hinge dimensions unknown. Colour not calibrated. 40 lb is IMPACT.
- No era-correct cube vector; badge built by hand.
