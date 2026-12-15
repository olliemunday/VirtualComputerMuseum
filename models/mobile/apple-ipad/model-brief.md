# Model brief: Apple iPad (1st generation), Wi-Fi A1219

Single working doc for the modelling agents. It supersedes brief.md, inventory.md and review.md wherever they differ. `decisions.md` overrides raw sources and is already applied below. All paths are relative to `models/mobile/apple-ipad/`. Confidence of the reference set: 66/100 (REPORT.md). Everything marked ESTIMATE is a flagged guess, build it and move on.

## 1. Subject and target

| item | value |
|---|---|
| Subject | Apple iPad 1st gen, April 2010 |
| Variant | **Wi-Fi only, model A1219** (3G A1337 differs only as listed in section 8) |
| Fidelity | game-ready, light GLB for three.js (Computeum), display-only exhibit, no emulator |
| Scope | exterior only: glass front, aluminium shell, display, home button, sleep button, volume rocker, rotation lock, 3.5 mm jack, mic hole, 30-pin dock, 3 speaker slots, back logo, back wordmark and small print. No interior, no articulation. Mechanics: N/A |
| Tool | Blender (via Blender MCP). Style neighbour: `models/mobile/apple-iphone-4/` |
| Project 3D bar | baked PBR textures, real holes (jack, mic, speaker slots, dock), no near-coplanar faces |
| Edit scope | only the requested model; no rebake/export/verify renders unless asked (user rule) |

## 2. Coordinate convention and naming

- Blender scene units: metres (1 BU = 1 m). **All dimensions below are in mm**; multiply by 0.001 in the build script.
- Pose: **standing upright in portrait**, front toward **+z**, long axis along **+y**, short axis along **x**. This is a display piece: no floor contact is required, so no stand or ground plane is modelled.
- Origin: **bottom-centre of the device** = x 0 (centred on width), y 0 on the bottom edge (lowest point of the aluminium rim), z 0 at the **back-most point** (the apex of the convex back at centre). Front glass outer surface is therefore at z = +13.4 mm. Device spans x -94.85 .. +94.85, y 0 .. 242.8, z 0 .. 13.4.
- Right/left are as seen from the front (looking toward -z): the right edge is **+x**, the top edge is **+y**.
- Named objects (exact names): `display`, `Home Button`, `Sleep Button`, `Volume Rocker`, `Rotation Lock`.
- Suggested other names: `Body` (aluminium shell with rim, holes, dock and speaker cut-outs), `Glass` (front glass with bezel area), `Back Logo`, `Back Wordmark`. Suggested materials: `ipad_glass`, `ipad_aluminium`, `ipad_screen_off`, `ipad_logo_inlay`, `ipad_button`, `ipad_home`.
- `display` mesh: a flat quad (or very thin slab) exactly the active area, UV 0..1 over the whole area, portrait 768 x 1024 content (4:3). Slightly recessed behind the glass top surface (ESTIMATE 0.0 to 1.2 mm; glass is ~1.18 mm thick) so it reads under the glass. It is dark/off by default; the scene may swap its material later.

## 3. Reconciled dimensions (decisions applied)

Source ids refer to inventory/sources.md (I4 etc.). D = decisions.md. "est" = estimate/assumption.

### Overall and glass

| measurement | value | unit | source | notes |
|---|---|---|---|---|
| height (y) | 242.8 | mm | I1, I2 | verified x2 |
| width (x) | 189.7 | mm | I1, I2 | verified x2 |
| depth (z) | 13.4 | mm | I1, I2 | maximum, at back centre |
| weight | 680 | g | I1 | info only |
| glass outline | 185.7 x 238.4 | mm | D F5 | width x height, centred in the body |
| rim visible outside glass | 2.0 per side (x), 2.2 per side (y) | mm | D F5, I4 | 189.7-185.7 = 4.0; 242.8-238.4 = 4.4; low confidence, same-photo derivation |
| glass thickness | 1.18 | mm | I2 | glass top flush with rim top to within ~0.2 mm (est), tiny gap line not needed |
| glass corner radius | 10.3 (+-0.7) | mm | I4 pixel fit | single source |
| aluminium outer corner radius | 12.3 | mm | derived (glass r + ~2 mm rim), est | |
| front-edge rim chamfer/round | 0.3 | mm | est | assumption, no measurement |

### Display and bezels

| measurement | value | unit | source |
|---|---|---|---|
| active area | 197.05 (y) x 147.8 (x) | mm | D F5: 1024x768 at 132 ppi |
| side bezel (glass edge to active area) | 18.95 each | mm | D F5 (measured 18.4, overruled by spec) |
| top bezel | 20.675 (about 20.7) | mm | D F5 |
| bottom bezel | 20.675 (about 20.7) | mm | D F5 |
| active area position | x -73.9 .. +73.9; y 22.875 .. 219.925 | mm | derived: rim 2.2 + bezel 20.675 from bottom |

Check: 2.2 + 20.675 + 197.05 + 20.675 + 2.2 = 242.8; 2.0 + 18.95 + 147.8 + 18.95 + 2.0 = 189.7.

### Front controls

| feature | value | unit | source |
|---|---|---|---|
| home button | diameter 10.8, centre x 0, y 12.5 (10.3 above glass bottom edge) | mm | I4 pixel; bezel-centred per D F5 |
| home button form | dark dish (face #121313) sitting in the glass with a thin lighter ring and a small rounded-square glyph (about 3.5 mm, est) visible in I4; recess depth 0.3 mm (est, D F9) | | I4 visual |

### Edge features (all positions are the feature centre; hole/button depths are est)

| feature | position | size | source |
|---|---|---|---|
| sleep/wake button (top edge, right end) | centre 23 mm from the top-right corner, so x = +71.85 (+-4 mm) | 9 wide, protrudes about 0.8 (est), height about 1.5 (est) | D F3, I4 (I11 oblique conflicts at 11-19 mm, overruled) |
| volume rocker (right edge, +x face) | spans y = 242.8-58 .. 242.8-36, i.e. 184.8 .. 206.8; centre 47 mm from top | 22 long, about 3 tall (z), protrudes about 0.8 (est) | I4, I10 (agree) |
| rotation lock (right edge, +x face) | centre 30 mm from top (y = 212.8); range 28 to 32 | small round switch, dia about 4 (est), protrudes about 0.6 (est) | I4, I10 (agree) |
| 3.5 mm jack (top edge, left side) | centre 28 mm from the top-left corner, so x = -66.85 (+-8 mm, D F8) | hole dia 4.0 (est), depth 6 (est) | I11 oblique, LOW confidence |
| mic hole (top edge) | centre 37 mm from the top-left corner, so x = -57.85 (+-8 mm, D F8) | dia 1.0 (est), depth 2 (est) | I11 oblique, LOW confidence |
| dock connector (bottom edge) | centre x 0 | opening 22.7 wide (+-2), about 2.6 tall (est), depth 4 (est) | I9, I14 (centring from 2 photos) |
| speaker slots (3, bottom edge, right of dock as seen from the front) | centres at **+43.5, +54.7, +65.4 mm** from the dock centre (x = +43.5, +54.7, +65.4), +-4 mm | pill slots, 8.7 wide, 1.6 tall (est), pitch about 10.9, depth 3 (est), fine mesh behind | D F4, I9, I12, I14 |
| left edge | nothing (Wi-Fi: no SIM tray) | | D F9 |

Sleep button x: right corner at x = +94.85, so centre x = 94.85 - 23 = +71.85. Jack x: -94.85 + 28 = -66.85. Mic x: -94.85 + 37 = -57.85. Right edge faces at x = +94.85.

### Back taper and back shape (ESTIMATE, D F2)

- Aluminium edge band (the flat vertical rim wall) is about **7.5 mm** deep at the rim, i.e. the back surface at the rim sits at z = 13.4 - 7.5 = 5.9 mm. (Decision range 7-8 mm.)
- The back rises smoothly (convex, dome-like) from the rim to **z = 0 at the back centre** (13.4 mm thick). Suggested profile: a rounded roll-over of radius about 3 mm from the rim wall into the back, then a gentle convex surface. Optionally keep the central ~80 x 120 mm area nearly flat and put most of the drop in the outer ~30 mm (est, no measurement). Do not model a uniform 13.4 mm slab.
- Front face is flat (glass plane at z = 13.4).
- Flag this in NOTES.md as an estimate.

### Back graphics (re-measured from I6, see decisions F1)

Method: I6 body width at logo height about 3117 px, i.e. about 16.4 px/mm horizontally; body height about 3877 px (top edge y about 75 to bottom edge y about 3952), i.e. about 15.97 px/mm vertically (vertical about 2.8% smaller, camera tilt/perspective). Accuracy about +-1 mm. Heights below are measured from the bottom edge of the device (y).

| item | size | position | source |
|---|---|---|---|
| Apple logo (black glass inlay, flush) | 30.5 mm wide x 36.0 mm tall (trace aspect 1.18; raw bbox measured 30.7 x 37.1) | centred (x 0, measured +0.8), bbox centre 110.8 mm from the top, i.e. y = 132.0; leaf top 92 mm from top, bottom of apple 129 mm from top | I6, SVG `reference/ipad1_back_apple_logo_traced.svg` |
| "iPad" wordmark | 12.8 mm wide x 5.6 mm tall (incl. ascenders and i-dot, baseline to top) | x 0 (measured +0.9), centre 48.7 mm above the bottom (y = 48.7); baseline y = 45.8, top y = 51.5 | I6, SVG `reference/ipad1_back_ipad_wordmark_traced.svg` |
| "16GB" badge (optional) | 6.8 x 3.6 mm rounded rectangle outline | centre y = 40.8 | I6/I7 |
| small print block | 4 lines, 39.2 mm wide, line pitch about 2.0 mm, x-height about 0.6 mm | spans y = 26.9 .. 33.9 | I6/I7 |
| regulatory symbol row (FC, recycling, CE etc.) | 30.6 mm wide, 4.2 mm tall | spans y = 20.0 .. 24.2, centred | I6/I7 |

Older figures (wordmark about 17 mm above bottom, logo centre about 108 mm from top) are superseded: 17 mm is the symbol row, not the wordmark.

Small print content (D F6, F7): generic only. Suggested text: "Designed by Apple in California  Assembled in China  Model A1219". No FCC digits, no IMEI, no serial, no unit-specific etching ("DEW21 MARKTPARTNER"), no smudges, dirt or scratches. The symbols and small print are at the limit of resolution (cap height about 0.9 mm): bake them as engraving detail only if the back texture is 4096 px; otherwise keep just the logo and wordmark and treat the rest as optional.

## 4. Colours and materials (starting points, tune in render; ESTIMATE where noted)

| surface | value | notes |
|---|---|---|
| front glass / bezel | #181b1a (RGB 24,27,26), glossy dielectric, roughness 0.05 (est), IOR 1.5 | I4; left bezel sample #141614 |
| display (off) | near black #0b0c0c base (est); the photo's #4a5054 is a reflection, not a base colour | reflective like the glass |
| home button face | #121313 | I4 |
| aluminium back and rim | base #9b9a98 to #a3a29f, metalness 1.0, roughness 0.45 (est), fine bead-blast grain in the normal/roughness map | I6 diffuse sample (unit has wear); rim highlight reads #dfdddb in I4 (specular, not base) |
| back Apple logo inlay | #21211f, glossy black glass, roughness 0.1 (est) | I6 |
| back engraving (wordmark, text, symbols) | dark grey-brown matte #3a3532 (est), fine laser etch, roughness about 0.6 | I7 |
| buttons (sleep, rocker, lock) | aluminium-like, slightly lighter than the shell (est) | I8, I10 |

Finish: satin bead-blasted/anodised aluminium, neutral to slightly warm grey. Bake PBR (base colour, roughness, metalness, normal, AO) to `textures/`.

## 5. Per-area reference list (use these paths)

All images in `reference/images/`. "px/mm" = how to scale it. All are real photos, no drawings exist.

### Front, bezel, corner radius, home button
- `IPad-WiFi-1stGen.jpg` (I4, 2060x2520, Wi-Fi, public domain): straight-on front, near-orthographic. Best source for bezels, corner radius, home button, side buttons and the sleep button. Scale: body width incl. rim 1932 px = 189.7 mm, **10.18 px/mm horizontal**; vertical is about 2% smaller. Corner radius fit: r about 105 px.
- `IPad_model_A1337_without_display-3853.jpg` (I5, 3360x4094, 3G): straight-on front with the display transparent. Shows glass outline and home button against the back shell. Scale: set from body width (189.7 mm) at use.
- `1st-Gen-iPad-WiFi-iBooks.jpg` (3300x2460, Wi-Fi, public domain): clean landscape front on white, home button on the right, rim and corner visible. Second front check (secondary, not measured).
- `Wikipedia_1st_gen_iPad_iPad_Mini_03_2013_6246.jpg` (2700x1800, Wi-Fi): front next to an iPad mini, top edge and corner context. Secondary.

### Back, logo, wordmark, small print
- `IPad_model_A1337_without_display-3854.jpg` (I6, 3653x4062, 3G): straight-on back. Source for logo/wordmark/text positions (section 3). Scale: about 16.4 px/mm horizontal, 15.97 px/mm vertical. Ignore the black antenna band at the top and the unit-specific "DEW21 MARKTPARTNER" text, both 3G/unit items.
- `IPad_model_A1337_without_display-3855.jpg` (I7, 3840x2560): close-up "iPad", 16GB badge, regulatory text, symbols. Trace source for the wordmark. Use for glyph shapes and engraving look.
- `reference/ipad1_back_apple_logo_traced.svg` (248 x 293 px viewBox, polygon trace, jagged about 1 px): back logo outline. Redraw/smooth it when baking if needed. Do not replace it with `reference/Apple_logo_black.svg` (era mismatch, D L3).
- `reference/ipad1_back_ipad_wordmark_traced.svg` (504 x 216 px viewBox, 8 loops incl. counters): wordmark outline.
- `reference/Apple_logo_black.svg`: generic modern Apple logo. **Kept only as a cross-check, not for use.**
- `scripts/trace_logo_wordmark.py`: the tracer that made the two SVGs.

### Edges and ports
- Right edge (volume rocker, rotation lock): `IPad_model_A1337_without_display-3856.jpg` (I8, landscape view) and `-3858.jpg` (I10). No metric scale; use the rocker length (22 mm) as the scale.
- Top edge (sleep, mic, jack): `IPad_model_A1337_without_display-3859.jpg` (I11), oblique, strong foreshortening, 3G. Use for order and shape only (corner, jack, mic, then sleep at the right). Ignore the 3G black plastic cap band.
- Bottom edge (dock, speaker): `-3857.jpg` (I9, oblique, 3 slots right of the dock), `IPad_First_Gen.jpg` (I14, bottom edge dock + slots + front glass, Wi-Fi/unknown), `Volume_Speaker_of_The_1st_iPad.jpeg` (I12, 1600x923, close-up: slot width:pitch about 0.8, mesh, flat vertical rim, rolled back-to-rim edge).
- Wi-Fi slot layout confirmation: `IPad_Friends_-_Flickr_-_Yutaka_Tsutano.jpg` (I24, 4752x3168, Wi-Fi 64 GB, oblique front + bottom-right edge slots).

### Rim profile, back shape, Wi-Fi vs 3G
- `Original_iPad_wi-fi_and_wi-fi_3G.jpg` (I13, 3840x2560): Wi-Fi (plain back) next to 3G, oblique. Best Wi-Fi back and the roll-over/taper look.
- `64_GB_iPad_underside_2.JPG` (I15, 3840x2880, 3G, oblique): back corner and edge roll-over, qualitative taper. Kept as the only extra oblique of the back round-over.
- `IPad_1_and_2_profile-no-background.jpg` (2550x400): low-angle strip of iPad 1 and 2 edges on a table; qualitative edge-thickness impression only, no scale. Kept because it is the only near edge-on view.
- `IPad_model_A1337_-_back_cover_with_Wifi_antenna-4612.jpg` (I23, 2514x3338, 3G): inside of the rear shell: rim wall and flange, dock and 3 speaker cut-outs, right-edge button cut-outs, top notch (3G only). About 6.9 px/mm. Shell structure and cut-out reference; ignore the antenna notch.

### Specs (text)
- `reference/extracted/apple_ipad_tech_specs.txt` (I1): official dimensions and weight (Apple).
- `reference/extracted/ifixit_teardown_excerpt.txt` (I2): dims, A1219, glass about 1.18 mm; facts only (CC BY-NC-SA, see credits.txt).
- `reference/extracted/wikipedia_ipad1_infobox.txt` (I3): rounded dims cross-check.

## 6. Wi-Fi A1219 vs 3G A1337 (model the Wi-Fi)

Same body: glass, bezel, home button, dock, speaker slots and buttons identical. Wi-Fi has **no black plastic antenna band** across the back top, no wrap-over cap on the top edge, no SIM tray, and a plain aluminium back (I13). Most photos are 3G units, so ignore the band, the 3G text lines and the unit-specific text in I6/I7.

## 7. Decisions and assumptions applied

- F2 back taper: estimate, section 3. F3 sleep button: I4, 23 mm +-4. F5 screen: spec 197.05 x 147.8, bezels derived. L1: traced logo and wordmark SVGs are used; the baked texture is a CC BY-SA 4.0 adaptation (ShareAlike note in credits.txt).
- F1 wordmark and text block re-measured from I6 (this brief). F4 speaker: 3 slots to the right of the dock (front view). F6/F7: generic small print, no FCC digits, no unit etching or dirt.
- F8 jack/mic positions +-8 mm, best estimate. F9/F11 left edge plain, rim chamfer, home recess depth and all hole depths are assumptions.
- F10 aluminium roughness 0.45, metalness 1. L2: iFixit photo deleted, facts only. L3: trademark non-affiliation line in credits.txt.

## 8. Known gaps (flagged estimates)

1. Rim chamfer, back round-over radius, back convexity profile: no side elevation or CAD exists. Used 7.5 mm rim wall, 3 mm roll-over, convex dome (est).
2. Sleep button position +-4 mm; jack and mic +-8 mm; speaker slots +-4 mm; dock width +-2 mm.
3. Button protrusion, heights, hole sizes and depths, dock height, slot height: assumptions.
4. Glass corner radius from one photo (10.3 +-0.7); aluminium radius 12.3 derived.
5. Colours are photo-derived, lit, and from a worn 3G unit.
6. Home button glyph and ring detail by eye from I4.
7. A1219 FCC ID (BCG-E2381A) from a secondary source only; not used on the model.
8. No Wi-Fi back photo with legible text; text content is generic.
