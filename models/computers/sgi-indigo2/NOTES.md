# SGI Indigo2 (teal) - model notes

Stage: FINISH modelling, round 3 done (2026-11-21). Round 2 (after the user's review): SVG logos, full-detail keyboard and mouse, cables, rear labels and icons. Round 3: monitor reshaped from the user's monitor photos (`reference/images/monitor/`, findings in `reference/extracted/monitor_photo_notes.md`). Next stage: UV unwrap, PBR bake, GLB export.
Source of truth: `model-brief.md` + `decisions.md` (the "User revision" section overrides M2 for logos).

## Files
- `sgi-indigo2.blend`: finish model. Scene `sgi-indigo2`, collection `sgi-indigo2` (model) + `sgi-indigo2_render` (cameras, lights, floor; do not export). It contains no leftover SVG-importer data, curves or fonts.
- `scripts/build_finish.py`: rebuilds everything from scratch, headless (about 5 s without renders, 14 s with all of them):
  `blender -b --factory-startup --python scripts/build_finish.py -- --save --render [--views 3q,rear]`
  It prints `CHECK` lines: draft names and parents kept, pivots, tris per object and total, non-manifold or zero-area faces, and dims.
- `scripts/make_logo_svgs.py`: writes the three logo SVGs into `reference/logos/` (run once; the build reads them):
  `blender -b --factory-startup --python scripts/make_logo_svgs.py`
- `reference/logos/`: `indigo2_logo_1993.svg` (Commons PD), `siliconGraphics_wordmark.svg`, `sgi_cube_badge.svg`. Origins are in `credits.txt`.
- `scripts/build_draft.py`: the draft build, left untouched.
- `renders/final/final_*.png` (EEVEE, Standard view transform):
  - Whole model: `front`, `side`, `top`, `3q`, `monitor` (rear 3/4), `cables` (rear 3/4 with all cables).
  - Case front: `frontpanel` (flap closed), `flapopen` (flap rotated 80 deg as a pose test).
  - Logos: `logo_emblem` (case cube + wordmark), `logo_indigo` (bezel INDIGO2), `logo_monitor` (chin).
  - Rear: `rear` (ortho; monitor and its cables hidden), `rear_labels` (close-up of stickers and icons, no cables).
  - Monitor (r3): `mon_front`, `mon_3q`, `mon_side` (ortho), `mon_rear` (ortho), `mon_rear3q`, `mon_strip` (control strip close-up), `mon_bay` (rear connector bay close-up), `mon_base` (plinth and wedge).
  - Keyboard: `kbdmouse`, `kbd_top`, `kbd_3q`, `kbd_close` (keycaps and legends), `kbd_under`.
  - Mouse: `mouse_top`, `mouse_3q`, `mouse_under`.

## Orientation and units
- Metres, real-world scale. Blender: X right, **-Y = front**, Z up. Floor at z=0. Root empty `sgi-indigo2` at the origin, which is the centre of the case footprint on the floor.
- The glTF exporter (+Y up) maps this to: front facing +Z, floor at y=0.
- The case underside sits on the stand wedges at z=0.016. The keyboard sits on rubber feet (case bottom at z=0.002). The mouse sits on glide pads (base at z=0.0025, ball touching the desk). The monitor sits on the lid.

## Hierarchy (names the scene wiring can use)
All draft names and parents are kept, and the build asserts this. Items marked (r2) are new in round 2, (r3) new in round 3.
```
sgi-indigo2 (empty, root)
  case                 body + lid crown + lid lip + ribbed vent block + side ribs + rear pocket (one mesh)
    bezel              hinged flap; origin = hinge line (bottom front edge), rotate +X to open
      logo_indigo2     INDIGO2 brush script from the 1993 PD SVG (screen print, 0.25 mm)
    power_button, reset, power_led
    bay_525 (+ _led, _eject), floppy_bay (+ _led, _eject), system_disk_bay (+ _led)
    hex_grilles        3 grilles with real hex holes + lockbar slot insert
    badge_cube         raised champagne-metal cube emblem from the SVG, rounded rims
    wordmark_siliconGraphics   raised silver SiliconGraphics wordmark (SVG), dark sides
    rear_panel         steel panel with real port holes and hex vent strips
      rear_fan         fan hub, 7 blades, chrome guard rings, spokes, disc
      rear_ports       connector inserts, jack posts, AC housing and pins, audio bushings, slot covers, screws
      rear_labels (r2) system label, barcode and model stickers, blank plate, printed port icons
  stand (empty)
    stand_wedge_L, stand_wedge_R
  monitor (empty, base centre on the lid)
    monitor_base       wedge plinth (trapezoid front view, thin front tip, flat top under the tail)
    monitor_swivel     short round neck between plinth and tail
    monitor_body       bezel shell + collar + hood + tail; origin = tilt-swivel pivot (0, BASE_Y, top of the neck)
      monitor_screen   domed 4:3 mesh, material `screen_glass`, UV 0..1
      monitor_power_button, monitor_led_power, monitor_led_status
      monitor_badge    cube (SVG), raised, centred on the chin
      monitor_wordmark "Silicon" / "Graphics" (SVG paths) either side of the cube
      monitor_control_strip   tray under the chin: window, 12 keys, door block (power = monitor_power_button)
      monitor_tilt, monitor_ports (13W3 plate + insert, AC pins, SERIAL insert, screws)
      monitor_strip_print (r3)  LED marks and icons above the strip keys
      monitor_rear_print (r3)   rear label sticker (cube + wordmark SVGs, CM2198MSG text, bars) + bay legends
  keyboard             wedge case with rear lip, recessed key wells, screw holes, tilt-leg recesses
    keyboard_keys      101 sculpted dished keycaps (one mesh, light/dark materials)
    keyboard_legends (r2)    legend geometry on every keycap
    keyboard_leds      3 green LEDs
    keyboard_badge     LED window + LED labels + cube/SiliconGraphics print (top left)
    keyboard_feet      4 rubber pads, 2 folded tilt legs with hinge pins, underside sticker
    keyboard_cable_boot (r2) strain relief at the rear left
  mouse                lofted shell with seam groove, ball pocket, ring recess
    mouse_button_L, mouse_button_M, mouse_button_R
    mouse_details (r2) ball, twist-lock ring cover with tabs, 4 glide pads, underside sticker, cable boot
  cable_keyboard, cable_mouse (r2)      PS/2 cables with mini-DIN plugs seated in the rear ports
  cable_video (r2)                      13W3 cable with plugs and thumbscrews at both ends
  cable_power, cable_monitor_power (r2) IEC C13 plugs and cord stubs on the desk behind
```
`monitor` is an empty, not a mesh. The CRT shell mesh is `monitor_body`. The cables are parented to the root, not to the keyboard or mouse, because they also end at the case.

## Key dimensions as built (m) and check against the brief
| Part | Built | Brief | Deviation |
|---|---|---|---|
| case | 0.470 W x 0.470 D x 0.127 H | 18.5 x 18.5 x 5.0 in (470 x 470 x 127) | none |
| bezel | seam at 28 % (x = -0.1034), 0.338 W x 0.118 H | seam ~28 % | none |
| monitor (21 in) | 0.500 W x 0.498 D x 0.420 H | user decision r3: ~0.50 x 0.50 x 0.42 (M1 17 in envelope superseded) | none |
| keyboard incl. keys + feet | 0.468 x 0.172 x 0.041 | M3: ~18.5 x 6.5 x 1.3 in (470 x 165 x 33) | +7 mm D and +8 mm H. A full 19 mm-pitch 101-key layout with a logo/LED strip and sculpted keycaps needs this. Still an estimate (M3). |
| mouse incl. buttons | 0.100 L x 0.061 W x 0.031 H | 4 x 2.4 x 1.4 in (102 x 61 x 36) | -5 mm H: soap-bar profile from the Indy photo |
Overall bounding box: roughly x -0.27..0.35, y -0.47..0.58 (cords running back on the desk), z 0..0.54.

## Triangle count
**78.2k triangles total** (78,162; budget ~80k; round 2 was 72.9k). Largest objects:
- keyboard_legends 12.1k
- rear_labels 10.1k (stickers, SVG logos on the system label, fine print, icons)
- keyboard_keys 5.4k
- rear_panel 4.5k, hex_grilles 4.4k
- keyboard_feet 2.3k (includes the underside sticker), keyboard_badge 2.8k
- monitor_body 3.1k, monitor_rear_print 3.1k, rear_fan 2.5k, case 2.1k, rear_ports 2.1k
- wordmark_siliconGraphics 1.9k, monitor_wordmark 1.9k, mouse_details 1.9k, mouse 1.9k, badge_cube 1.7k
- 5 cables: 5.4k together

The places to trim are text and decals. Legends use font resolution 1 for words, 2 for shifted pairs and 3 for single characters. The small wordmark copies use SVG resolution 2. The hex grilles could also lose some holes.

## Done
1. **Logos are SVG-derived** (user revision; replaces the round-1 hand strokes).
   - Each SVG is imported with Blender's SVG importer as 2D filled curves, triangulated, and extruded between decal depths by `flat_decal()`. It is mapped onto its surface through a frame function (front, rear, sloped keyboard deck, keycap top, underside).
   - Importer leftovers (collection, curves, SVGMat materials) are removed again.
   - No font text, photo pixels or 1999 logos are used in any logo.
   - INDIGO2: the 1993 public-domain SVG, screen-printed on the bezel. Left x 0.132 and 94 mm wide, from the front photo. Also used on the rear system label.
   - SiliconGraphics wordmark: the vendor SVG's top line, rewritten (see the licence flag below). Case: raised silver with dark sides. Monitor: printed "Silicon" / "Graphics" either side of the cube. Keyboard, rear label and undersides: printed.
   - Cube badge: authored SVG (six rounded triangular rings), compared against the photo badge.
     - Case: raised champagne metal (as in the photo) with 0.35 mm rounded rims.
     - Monitor: raised silver.
     - Also printed on the keyboard and the rear label.
   - Close-ups were compared with the photo crops; layout and proportions match.
2. **Keyboard: full detail.**
   - Case and layout:
     - Sloped wedge case (19 mm front, 34 mm rear) with a rounded nose and a 3 mm rear lip.
     - One recessed well per cluster (real 9 mm deep holes). Deck-level blanks either side of the Alt keys (Patterson photo).
     - Full 101-key ANSI layout at 19 mm pitch: F-row in groups, 2U Backspace, 2.25U Enter, 2.25/2.75U Shift, 7U space, nav cluster, inverted-T arrows, numpad with tall + and Enter.
   - Keycaps:
     - Lofted caps with an 18.2 mm base tapering to about 13 mm on top, chamfered corners and a cylindrical dish.
     - Per-row height and tilt give the sculpted profile.
     - Light alphanumerics, grey modifiers.
   - Legends:
     - Real geometry on every keycap, conformed to the dished top (0.1 mm proud, 0.4 mm embedded so long glyph chords over the dish stay attached).
     - Round 3 (user): enlarged to fill the cap top as on the Wegner / Indy photos, top-left aligned with a 1 mm margin.
       - Single letters and digits: cap height 0.60 of the 13 mm flat top (7.8 mm). Font curve resolution 3.
       - Shifted pairs: about 4.5 mm cap height each, stacked.
       - Words: scaled to span about 92 % of the cap width, at most 5.1 mm cap height. F-keys share one size (fitted to "F12"). Two lines where the real keys wrap (Caps/Lock, Print/Screen, Scroll/Lock, Page/Up, Page/Down, Num/Lock).
     - Shifted pairs are stacked. Modifiers and nav keys are words. Arrows are drawn triangles.
   - Strip behind the F-row: LED window over the numpad with 3 green LEDs and labels; cube + SiliconGraphics print at top left (Indy photo).
   - Underside: 4 rubber pads, 2 folded tilt legs in recesses with hinge pins, 6 screw holes, product sticker.
   - Captive cable: strain relief at the rear left, routed round the case's left side to the rear keyboard mini-DIN (bottom-left port), with a moulded PS/2 plug.
3. **Mouse: full detail.**
   - Shell and buttons:
     - Lofted soap-bar shell: superellipse plan, near-vertical sides, palm hump behind the centre, low button nose.
     - Seam groove between the upper shell and the base.
     - Three separate buttons with 1.2 mm gaps and a 0.5 mm slit under them.
   - Underside: ball in a real pocket, twist-lock ring cover in a recess with grip tabs, 4 glide pads, sticker.
   - Cable: boot at the nose, routed round the case's right side to the rear mouse mini-DIN, with a PS/2 plug.
4. **Cables.**
   - 13W3 video, monitor bay to the graphics board 13W3: D shells seated in both sockets, hoods, knurled thumbscrews.
   - Case and monitor power: IEC C13 plugs seated in the inlets. The cords run back onto the desk and end as stubs.
   - The cords are separate objects with names starting `cable_`, so a scene can hide them.
5. **Rear labels and icons**, placed from the rear photo:
   - System label: cube + SiliconGraphics + INDIGO2 SVGs, maker line, address as bars, MADE IN SWITZERLAND.
   - Barcode sticker with serial text. Model/regulatory label: header, text bars, VCCI/CISPR, cert rings, TÜV box, black bar.
   - Blank cover plate.
   - Printed icons in matte black: circled serial 2/1, keyboard, mouse, NETWORK x2 with net glyphs, SCSI diamond, 5 audio icons, AC plug pictogram with rating text.
   - Fix: the mini-DIN screws now sit straight above each port, as in the photo (they were diagonal).
6. **Bug fix with visible effect on round-1 parts.**
   - `join()` lost per-face material indices, so every multi-material joined object rendered in its first material. It now keeps them.
   - Visible results:
     - The fan guard is chrome.
     - Rear-port pins and posts are steel.
     - The AC housing and inserts are black.
     - The keyboard badge has a dark window and light labels.
7. **Kept from round 1:** case, bezel (flap-open pose re-checked), rear ports, grilles, stand, teal #2F8A84.
8. **Monitor reshaped from the monitor photos and enlarged to 21 in (round 3).** Only the monitor and its two cables changed. User decision: the CM2198MSG is a 21" CRT (decisions.md, "User decision, round 3"), so the M1 17" envelope no longer applies.
   - Overall **0.500 W x 0.420 H x 0.498 D**. Centred on the lid; overhangs the case 15 mm at the sides and about 42 mm at the rear. The bezel front is 15 mm behind the case front, as before.
   - Bezel: deep shell 0.160 (0.32 D). Top edge 6 mm lower at the front, front face aspect 1.34 (photo 1.33). Screen opening has a 1.5 mm step ledge, then a sloped inner frame: 20 mm at the sides, narrow at top and bottom.
   - Glass (`monitor_screen`): **0.400 x 0.300**, 19.7" visible diagonal. Same 24x18 topology, UV and orientation. Chin 40 mm, top border 34 mm.
   - Chin logo "Silicon [cube] Graphics" at photo ratios of W: cube 15.5 mm, 'Silicon' 31.5 mm, words 11.5 mm from the centre. Sits in the flat chin band.
   - Control strip: centred tray x -0.171..0.166, 19.5 mm high, front 4 mm behind the bezel face. Photo x positions scaled with W. Left to right:
     - square window
     - 1 key
     - 8 keys with LED/icon marks above
     - 2 keys
     - 1 key with label, 2 LEDs
     - door block, then `monitor_power_button` (the outer block)
   - Collar behind the split line, tapering to the tail. Semicircular hood on top (0.35 m wide x 0.106 m deep, 58 mm round rear edge).
   - Tail: box 0.444 W. Flat top falls 17 mm to the rear, with 37 fine front-to-back ribs behind the hood.
     - Each side: 30 horizontal louvre slots.
     - Rear face leans (bottom 46 mm further forward). It carries 13 wide vent slots, 2 corner screws and a white regulatory label.
     - Bottom connector bay (0.33 x 0.062): portrait AC inlet + SERIAL mini connector at +X, 13W3 on a raised plate with a monitor icon at -X, 5 screws.
     - Standard connectors and screws keep real size; positions scale.
   - Base: wedge plinth 0.304 x 0.245 (thin front tip, 46 mm under the tail, sloped rear) plus a short swivel neck (r 65 mm).
     - Plinth spans y -0.140..0.105 on the lid. Its flat bottom sits 0.5 mm above the crown apex, so no coplanar contact.
     - Pivot (0, BASE_Y = 0.000, 0.2055): centred on the case.
   - Clearance (BVH overlap check): the monitor touches nothing in the model except the plugs seated in its own connectors.
     - bezel underside z 0.184 and strip z 0.163, over the lid at z 0.143
     - keyboard in front, z < 0.05
     - case cables pass under the rear overhang, tail underside z 0.206
   - Cables:
     - `cable_video` starts at the 13W3 (x -0.077, z 0.271).
     - `cable_monitor_power` (portrait IEC plug) starts at x +0.141. It drops behind the case on the +X side, about 60 mm clear of the case cord.
   - Cameras: `logo_monitor` re-aimed, `monitor` pulled back, plus 8 monitor views (see Files).
9. **Topology.**
   - Exact-boolean unions with no coincident internal faces. Decals are closed slabs, embedded 0.1-0.2 mm, never floating.
   - Smooth shading with sharp edges by angle:
     - 20 deg: large flats
     - 35 deg: default
     - 50 deg: mouse and keycaps
     - 65 deg: cables and fan
   - Remaining open edges:
     - `monitor_screen`: intentional single surface.
     - `keyboard`: 4 edges on the coplanar floor seam between the two arrow-key wells (y = -0.434, z = 0.014). This is inside the well under the keys.
     - `keyboard_legends`: 2 edges of 0.3 mm where a glyph outline touches itself in the "Page Up" legend. Too small to see.
   - A few zero-area faces remain on small text sides (under 1e-11 m²).

## Assumptions and flags
- **Wordmark SVG licence (decision for the user).** `siliconGraphics_wordmark.svg` is rewritten from `reference/silicon-graphics-logo-svg-vector.svg`. That is a third-party logo-vector download with no metadata, no recorded source site and no stated licence.
  - The shape is the real SGI trademark (museum use).
  - Replace it if a known-licence vector turns up. Swapping is one file: keep the path ids `silicon` / `graphics`.
- **Cube badge SVG** is our own geometry, judged by eye against the photo. It is a faithful interpretation, not a trace.
- **Legends and sticker fine print** use Blender's built-in font, not SGI's keycap typeface. They are not logos. Rear sticker wording is transcribed from the photo, and the address line is reduced to bars.
- **Keyboard and mouse** remain estimates (M3).
  - Keyboard: model RT6856T family, after the Patterson, Indy and Guide Fig 9 references. Granite #B8B6B0 is an Indy-photo stand-in.
  - Keyboard underside sticker: "Model RT6856T" (Patterson reference); the rest is bars and a barcode, with no invented text.
- **Rear port positions are ESTIMATED.** They were read by eye from `commons_SGI_Indigo2_back.jpg` at about 0.251 mm/px, with viewer-left = case +X. Labels and icons use the same mapping.
- **Cable routes** are invented, plausible desk layouts. Both PS/2 cables go to the rear (captive PS/2-style keyboard, Guide p57), and the power cords end as stubs.
- **Side ribs**, the lid crown and the lid lip are estimates.
- **Monitor (round 3).** Shape follows the user's photos of an SGI CM2198MSG (rear label: P/N 061-0003-001, Sept 1994). The user decided it is a 21" CRT, which replaces M1's 17" envelope. Built at 0.50 x 0.42 x 0.50 with photo ratios W:H 1.19 and D:H 1.19.
  - Hood width, tail-bottom height and the rear-face lean are read from oblique photos (camera above), so they are approximate.
  - The bay layout and the key positions are read by eye at about 0.4 mm/px, then scaled with W.
  - The side photos don't show the control strip hanging below the bezel; the model does. That is probably camera height, not confirmed.
- Only `monitor_screen` has UVs. In Blender u runs left to right and v bottom to top, seen from the front; the normal faces the viewer.

## Not done / left for later
- **Next stage:**
  - UV unwrap and PBR bake (base colour / roughness / normal / AO) from the procedural materials.
  - glTF export check: front +Z, floor y=0, screen UV upright in three.js.
  - GLB to `3d-web/public/`, then run `build.sh`.
- Optional trims if the budget tightens:
  - Decimate legend glyph fills.
  - Drop the underside stickers (about 2.5k).
  - Coarser hex grilles.
