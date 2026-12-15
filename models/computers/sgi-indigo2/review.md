# Review: SGI Indigo2 reference pack (round 2, REPORT confidence 72/100)

Reviewed: brief.md, inventory.md, REPORT.md, sources.md, credits.txt, front_panel_and_stand_notes.md, plus images (Rules666 front, obsolyte flap-off, Indy peripheral photo, og_p038 guide figure) and `git check-ignore` on reference files.
Verdict: no blocker for modelling the case. Peripherals (monitor, keyboard, mouse) and the cube badge are the weak spots. Two licence decisions are needed before shipping.

## Blockers
None. Case geometry, front layout and colour are enough to start a draft. Findings M1 and M2 must be decided before the GLB ships publicly.

## Major

### M1. 17 in monitor dimensions rest on an unverified, probably transposed snippet
- Conflict: inventory estimate "~16 W x 17 H x 17.5 D in" comes from a search snippet "403.6 W x 426.3 H x 450 D mm" for a Sun 17 in N-series. Width < height is implausible for a 4:3 CRT, so W/H are likely swapped or the snippet is a different tube/unit. The estimate copies the same W<H split. The "0.85-0.9 of chassis width" photo cross-check was taken against the Indy chassis (Indy photo, Wegner photo is IMPACT), not an Indigo2 of known width, so it proves nothing about inches.
- Photo check (Indy photo, 1088 px): monitor bezel is ~530 px, Indy chassis ~570 px, keyboard ~830 px (foreground, perspective-inflated). Ratios are not transferable without Indy's own dimensions, which are not in the pack.
- Sources: inventory.md dimensions table, sources.md round 2 (gts.org blocked), GDM-17E11 drawing monitors_p88 (never reported as giving body dims).
- Options: (a) read dimensions off monitors_p88_GDM17E11_drawing.png if it carries a scale or mm callouts (not stated, check first); (b) use generic 17 in CRT envelope ~16 W x 15.5 H x 17 D in (typical), labelled estimate; (c) get Indy datasheet dims and scale from the Indy photo.
- Recommended: (a) then (b). Record the monitor as "approximate, +/-10%" in model-brief; do not quote as spec in exhibit text.

### M2. Licensing of reference material and logos for a public web 3D museum
- CC BY-SA 4.0 (Rules666 front/back), CC BY-SA 3.0 (Morn, Kaiser), SGI_Logo_Aonc.svg CC BY-SA 3.0: ShareAlike attaches if any photo pixels, traced outlines or the SVG end up in the shipped textures/GLB. Pure modelling-by-eye from the photo is generally not an adaptation, but baked textures sampled from a photo (speckle, ribs, wordmark) would be.
- Reference-only/unknown: obsolyte_i2_* (owner unknown), hcm_nl front ((c)), techpubs_wiki rear (CC BY-NC-SA icon, uploader unknown), enwiki logo (fair use), SGI guide figures (copyright). These can inform modelling but must never be sampled into shipped assets. Good: `.gitignore` already excludes `models/**/*.jpg|png|pdf`, so these are not committed. SVGs are NOT ignored: SGI_Logo_Aonc.svg (BY-SA, wrong era) and the 1999 tricolour logo would be committed; delete or ignore them.
- Trademarks: SGI cube (Scott Kim), "SiliconGraphics" wordmark, "Indigo2" script (Commons "PD" claim is as stated by uploader; a 1993 stylised wordmark is not clearly PD) are third-party trademarks and likely copyrighted artwork.
- Options: (a) build all textures procedurally/hand-drawn, no photo or SVG pixels; credit all Commons authors in credits.txt anyway; (b) embed traced logo, ship with trademark disclaimer; (c) omit logos, leave blank embossed areas.
- Recommended: (a) for surfaces and speckle; (b) for logos hand-redrawn as geometry/decals with a museum-use trademark note in credits. Do not use Aonc.svg or the 1999 logos. Ask owner to confirm trademark stance.

### M3. Keyboard and mouse have no dimensions and variant is unconfirmed
- Conflict: inventory says "NOT FOUND", yet REPORT scores keyboard/mouse "estimated". Round-2 notes state the Patterson keyboard "may be a different SGI keyboard", the Indy photo shows a logo keyboard (SGI-branded granite, Indy era) while the keyboardmouse drawings are PS/2-style. The Indy-photo mouse shows no visible buttons, so 3-button layout and cable exit are unverified. Brief says "Indigo-style keyboard, three-button mouse".
- Sources: inventory.md, keyboardmouse_p56/p57.png, commons Indy and RT6856T photos.
- Options: (a) assume standard 101-key class ~18-19 in x 6.5 in x ~1.3 in, mouse ~4 x 2.4 x 1.4 in, flag estimated; (b) find Indy/Indigo2 keyboard spec; (c) match the Wegner Indigo2 photo, which shows the keyboard with the Indigo2.
- Recommended: (a) with (c) for shape; label estimated in model-brief.

### M4. "Verified 4 sources" for case dims are not independent
- Sources: Owner's Guide p.299 is the IMPACT guide, the datasheet is "IMPACT 10000", irixnet "matches datasheet", computinghistory is snippet-only (47 x 47 x 12.7 cm = 18.5 x 18.5 x 5.0 in, consistent). Effective independent evidence: guide plus museum snippet. Non-IMPACT guide (teal-era) has no spec table. The chassis is shared, so dims are likely right, but 40 lb is an IMPACT weight; the teal R4400 weight may differ (weight is not modelling-critical).
- Options: (a) accept 18.5 x 18.5 x 5.0 in, note downgrade to "good" from "verified"; (b) fetch computinghistory page; (c) validate against photo proportions (see m1).
- Recommended: (a), do (c).

## Minor

### m1. Photo proportions vs 18.5 x 18.5 x 5 in
- Rules666 front (5901 x 2074): case occupies ~1345 x ~425 px at the 1400 px preview (front face ~345 px tall, top lid foreshortened above). Front face ratio ~3.9:1 vs 18.5/5.0 = 3.7:1, ~5% off; consistent with lens/perspective at slight low angle. Overall "photo incl. top" ratio ~3.2:1 is not comparable to the 3.7 elevation. Not a conflict, but this photo cannot be used as a true orthographic elevation; scale via the left-right width only and take rib count/pitch with care. Resolution: treat as perspective photo, fit by width, check height against 5.0 in. Recommended.
- Do not rely on a 7:2 rule; HCM image (1910 x 897) is edited/cropped and includes top lid.

### m2. Front layout: drawing vs photo, and notes wording
- og_p038 Fig 2-3/2-4 (IMPACT, purple): bezel is a drop-down piece that comes away from the chassis ("pull the bezel down and away"); notes call it "hinged". Photos (Rules666, obsolyte flap off) agree on: left vent block with badge; flap seam near ~28% of width in Rules666 photo (notes say left ~1/3); ribs continue across the full lower width including the flap; power button and reset in the opening at left, then a wide left bay, a narrow vertical slot, a right bay with the disk, and three hex-mesh grilles under the left bay. Notes' "right ~2/3 is flap with diagonal sweep" matches. Open items: whether the flap is a separate removable piece (model as removable cover with hinge, clip points) and the seam position (28% vs one-third).
- Rules666 unit has no round graphics badge; obsolyte XZ has one at lower right of the flap. Notes treat the badge as optional per graphics option; model-brief must pick one.
- Resolution: model the bezel as separate piece with seam at ~28% (measured from Rules666); flap-open pose optional. Recommended.

### m3. Variant mix: teal vs IMPACT purple, R4x00 vs POWER, Indigo2 vs Indy
- Bezel/bay figures are from the IMPACT guide (purple) assumed identical to teal; obsolyte teal photos agree (sufficient). Wegner purple "Indigo2 IMPACT" photos show different front script and graphics badge; use only for shape.
- Indy peripherals are used as stand-in; Indy monitor control strip and logo plate may differ from the Indigo2-era GDM-17E11 (Indy photo monitor is likely a different series bezel). Indy and Indigo2 share the granite colour family, but a pale-grey vs cream difference is possible.
- POWER Indigo2 (R8000) uses a black/white badge on a teal case, so R4x00 vs POWER is only a badge swap; brief says R4400, so pick Extreme/XZ/none and document. Recommended: teal base, no-badge (Rules666) or XZ (obsolyte), R4400, GDM-17E11 monitor, Indy-derived keyboard/mouse flagged as stand-ins.

### m4. Scope coverage gaps (brief: front, rear ports, side vents/feet)
- Top: plain lid, slightly curved; only photos (obsolyte top-off, Wegner), no elevation. Resolution: model from photos, low risk.
- Underside and feet: no photo; stand is two clip-on pieces with no dims (Fig 2-7). Resolution: model simple clip-on stand wedges; accept estimate; or hide underside.
- Side vents: only unicron1bot and Wegner (mixed teal/purple, low angle), no clean teal side elevation; rib count differs from front. Resolution: use rear/front photos, mirror side ribs from the front block; flag estimate. Recommended: note these three as estimated zones in model-brief.
- Rear ports: Rules666 and techpubs rear are enough, but graphic-option-specific panels (Extreme vs XZ) differ; pick one.

### m5. Colour is photo-estimated and variable
- #3A7F7C +/-15 from three samples that disagree by ~16 in R (warm cast, edited HCM image); no paint code. Peripheral plastic colour not sampled. Recommended: use #3A7F7C base, tune by eye against Rules666 and HCM, sample the grey granite plastic from the Indy photo (flagged as stand-in); mark values as estimate in model-brief.

### m6. Cube badge and logos
- No era-correct cube SVG; enwiki raster is a gold 3D version, case badge is silver 3-segment metal. Resolution: model the badge as small geometry/decal from photos (see M2), never use the 1999 logos. "Indigo2" script SVG is the right era; confirm legal stance (M2).

### m7. Housekeeping
- sources.md header "(round 1)" with round 2 table; REPORT "Top gaps" item 3 repeats licence caveat but credits.txt for obsolyte says "private reference only, do not redistribute" - consistent, good.
- Doc says "Aonc" is unused yet the file remains; delete it and the 1999 tricolour from reference/ or add to .gitignore.
