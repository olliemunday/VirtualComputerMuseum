# Model brief: Apple iPod 1st gen (M8541)

Single brief for the modelling agents. Read this first. Other pack files (REPORT, review, decisions, sources, inventory) are background only.

## Subject

- Apple iPod 1st generation, model M8541 (5 GB, Mac-only original), Oct 2001.
- Out of scope: M8513 (10 GB) and later models.
- Identity: rear label confirms M8541, EMC 1910, 2001. Patent D469,109 (used for shape only) is inferred to be the 1G design.

## Fidelity, scope, tool

- Fidelity: game-ready (web museum scene, GLB).
- Scope: exterior only. Body, wheel, 4 buttons, select, LCD bezel and screen plane, top ports, hold switch, rear steel back with "iPod" wordmark and Apple logo, rear label text.
- No internals. Bottom face: plain (see gaps).
- Use case: display-only exhibit with a screen mesh.
- Tool: Blender via Blender MCP. Inspect the scene and its unit settings before creating dimensioned objects. Blender defaults to metres.

## Final dimensions (mm)

Reconciled from decisions.md (M1 to M3) and reference/extracted/apple-music-ipod-layout.md. Body axes: W = width (X), H = height (Y), T = thickness (Z). Y measured from body top.

| Item | Value (mm) | Basis / note |
|---|---|---|
| Body W x H x T | 61.8 x 102.0 x 20.3 | M2 width, S01/S02 height, M1 thickness (range 19 to 22, est. +-1.5) |
| Body corner radius | 4.5 (range 4 to 5.7) | m3. Use 4.5 for outline |
| LCD bezel outer | 43.0 x 35.6 | Apple layout (CSS replica, proportions) |
| LCD bezel top, from body top | 4.6 | Apple layout |
| LCD bezel left, from body edge | 9.4 (centred) | Apple layout, centred |
| LCD active (Screen plane) | 40.7 x 32.6 | Width from Apple layout. Height 32.6 = 40.7 / 1.25 (5:4 for 160x128). Apple gives 33.2, which is not 5:4. See gap G2 |
| Screen pixels | 160 x 128 | Monochrome |
| Click wheel outer diameter | 52.1 | Apple layout; photo check 52 to 54 |
| Wheel centre, Y from body top | 70.2 | Apple gives 70.7 at 103 H. Reconciled to 102 H, split the 1 mm (gap 4.0, bottom margin 5.8). See gap G3 |
| Wheel top, below bezel bottom | 4.0 | As above |
| Inner disc diameter (centre button sits in it) | 41.1 | Apple "inner disc" |
| Select button diameter | 14.5 | M3. Not Apple's 20.7 (photos and patent agree on about 0.23 of body width) |
| Hold switch (top face, left) | ~15 x 7.5 | review.md, photo estimate |
| Headphone jack (top face, centre) | ~7 outer ring | Standard 3.5 mm jack bore about 6 |
| FireWire port (top face, right) | 8.4 x 4.5 | Standard 6-pin shell. Do NOT use photo estimate of 13 mm |
| Top face order | hold left, jack centre, FireWire right | top.jpg and patent FIG 6 agree |

Derived: wheel ring 5.5 wide (52.1 minus 41.1, halved). Four buttons sit in this ring with thin diagonal dividers. Legends: menu top, |<< left, >>| right, play/pause bottom.

## Image use per area

Reference only. Patent and CC0 sources are fine for shape. No image may be pixel-sampled (see Texture rule).

| Area | Image(s) | What it shows |
|---|---|---|
| Overall form | reference/images/pat-D469109_p01.png | FIG 1 perspective. Shape only, unscaled |
| Front outline, LCD, wheel radii | reference/images/pat-D469109_p02.png | FIG 2 front elevation. Ratios only (patent aspect 1.55, do not use) |
| Sides, thickness, grip ridges, hold switch edge | reference/images/pat-D469109_p03.png (FIG 3 left, FIG 4 right); side1.jpg | Side profile. side1.jpg: steel back with polished chrome rim, white front shell edge |
| Top face ports, hold switch | top.jpg; reference/images/pat-D469109_p04.png (FIG 6) | top.jpg: hold switch with orange indicator, jack, FireWire |
| Bottom face | reference/images/pat-D469109_p04.png (FIG 5) | Plain. No photo exists |
| Front layout (LCD, wheel, legends) | front.jpg (user, best for layout); reference/images/wc-07_IPod1stWIKIPEDIA.png (CC BY-SA, layout only); reference/images/wc-01_Apple_historic_iPod.JPG (CC0, eye reference); reference/images/wc-04_iPod_nano_3G_and_iPod_1G_5GB.jpg (scale vs nano) | Front face, legends, LCD in Now Playing state |
| Rear steel back | rear.jpg; rear2.jpeg; reference/images/pat-D469109_p05.png (FIG 7 outline) | Mirror steel back, outline |
| Rear label text | reference/images/rear-bottom-zoomed.jpeg | Label text (see Rear label below) |
| Rear edge and back wedge | side1.jpg; rear.jpg | Edge profile, rim |
| Internals (wheel ring, LCD window, back plate) | reference/images/wc-02_Fixing_firewire_port_iPod_1G.jpg (CC BY-SA, reference only) | Not for exterior texture |
| Overall views sheet | reference/images/IPod_1G_views.webp (user) | Reference only |
| Wordmark | reference/ipodtext.png (user) | Apple Garamond "iPod" wordmark |
| Apple logo | reference/logo-apple-black.svg | Monochrome Apple logo |

Rear label text, rear-bottom-zoomed.jpeg (apply as small vector text or decal):
- Serial No.
- Designed by Apple in California. Assembled in Taiwan.
- Model No.: M8541. EMC No.: 1910. Rated 8-30VDC 0.54A Max.
- (c) 2001 Apple Computer, Inc. All rights reserved.
- Plus FCC, CE, VCCI and C-tick marks (small icons).

Rear engraving: "iPod" wordmark (ipodtext.png) and Apple logo (logo-apple-black.svg), as geometry or decal.

## Materials and colours

- Front shell: glossy white plastic, about #EDEDE8.
- Clear acrylic case: ignore. Do not model the case edge.
- Click wheel: white, with thin dark dividers between the four button segments.
- Legends: grey, about #7a7a7a.
- LCD: grey-green backlit monochrome. Plane with procedural texture.
- Back: polished stainless steel (mirror). Polished chrome rim. White front shell edge meets the steel.
- Hold switch: orange indicator (when hold is on).
- Textures: procedural or hand-built PBR only. Build all colour and detail in Blender.

Texture rule (blocking): do NOT sample pixels from any photo, including user photos (B2), CC BY-SA photos (wc-07, wc-02), and CC BY photos. Patent line art and CC0 images may be eye reference only. Credit sources in credits.txt.

## Logos

- Apple logo: reference/logo-apple-black.svg. Era mark on the rear.
- "iPod" wordmark: reference/ipodtext.png (Apple Garamond). Engrave on the back.
- Trademark: use as museum-era brand marks only, with the note in credits.txt (M5).

## Mechanics

- Click wheel (scroll), 4 buttons (menu, back, forward, play/pause), centre select.
- Hold slider on top face, left.
- Display-only exhibit. Static geometry is fine, but keep separate nodes for future interaction (see output nodes).

## Output nodes (for the web scene)

Name these exactly. One node per name.

| Node | Content |
|---|---|
| Screen | LCD active plane, 40.7 x 32.6 (see G2), recessed behind bezel |
| Wheel | Outer click wheel ring, 52.1 outer, 41.1 inner |
| Button_Menu | Top ring segment |
| Button_Back | Left ring segment (|<<) |
| Button_Forward | Right ring segment (>>|) |
| Button_PlayPause | Bottom ring segment |
| Button_Select | Centre select, 14.5 |
| HoldSwitch | Top face slider, left |
| Port_FireWire | Top face, right, 8.4 x 4.5 |
| Port_Headphone | Top face, centre, ~7 outer |
| Body_Front | White front shell, including bezel and legends |
| Body_Back | Steel back, rear label, wordmark and logo |

## Decisions (apply, do not revisit)

- B1: textures procedural or hand-built only. No pixels from CC BY-SA photos. Credits in credits.txt.
- B2: user photos are reference only. Engraving, legends and label text built as vector or decals.
- M1: thickness 20.3 mm (range 19 to 22).
- M2: width 61.8 mm. S02 (60.3) is the outlier. Height 102 mm.
- M3: select button 14.5 mm, not 20.7.
- M4: patent D469,109 = iPod 1G, inferred. Shape and layout only.
- M5: Apple logo SVG and Garamond "iPod" wordmark used as era marks with trademark note.
- Minor defaults: corner radius 4.5; FireWire 8.4 x 4.5; hold switch ~15 x 7.5; jack ~7 outer; wc-06 excluded; clear case ignored.

## Known gaps

- G1. Bottom face: unseen. Patent FIG 5 is plain. Model as plain flat face. No photo.
- G2. LCD aspect: Apple 40.7 x 33.2 is 1.23, not 5:4 (1.25). Recommended 40.7 x 32.6 so 160x128 pixels are not stretched. Confirm.
- G3. Height: layout sums to 103 mm, body is 102 mm. Wheel centre set to 70.2 to split the 1 mm. Confirm.
- G4. Rear edge profile: no measured profile. Use a small rounded edge, about 1 mm.
- G5. Corner radii: estimates only (4 to 5.7). No official value.
- G6. Hold switch, jack, FireWire sizes: photo and standard estimates. Not measured.
- G7. Wheel ring vs disc: the Apple layout labels 41.1 as "inner disc". Assumed buttons sit in the 5.5 mm ring and select sits in the disc. Confirm against front.jpg.
- G8. 1G vs 2G: physical wheel with 4 buttons is shown in front.jpg and wc-07. Not checked against a text source.
- G9. Official Apple service dims not reachable. All dims are estimates or proportions (see inventory.md).
