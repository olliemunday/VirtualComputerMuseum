# Decisions (user answers after review.md)

## Major conflicts
- **M1 monitor**: use a generic 17" CRT envelope ~16 W x 15.5 H x 17 D in, labelled approximate (+/-10%). Do not use the 403.6x426.3x450 mm snippet. Keep it out of exhibit spec text.
- **M2 licensing**: all shipped textures procedural or hand-made; no photo or SVG pixels. Redraw logos (Indigo2 wordmark, SGI cube/badge) as geometry or decals; museum-use trademark note. Credit all Commons authors in credits.txt. Reference-only photos (obsolyte, HCM, techpubs, enwiki logo, guide figures) are never sampled into shipped assets. Wrong-era SVGs (Aonc, 1999 tricolour) are not used; delete or gitignore them.
- **M3 keyboard/mouse**: estimate and flag. Keyboard: standard 101-key ~18-19 x 6.5 x 1.3 in. Mouse: 3-button ~4 x 2.4 x 1.4 in. Shape from the Wegner Indigo2 photo. Indy-photo peripherals are stand-ins only.
- **M4 case size**: 18.5 x 18.5 x 5 in (470 x 470 x 127 mm) rated "good", not "verified". 40 lb is an IMPACT figure. Bezel is a separate piece with seam at ~28% of width. No round graphics badge (matches Rules666 teal photo).

## Minor defaults applied (user did not object)
- m1: fit front photo by width, check height against 5.0 in.
- m3: teal base, R4400, GDM-17E11-style monitor, Indy-derived peripherals as stand-ins.
- m4: top = plain curved lid; underside/feet = two clip-on wedges; side vents and rear panel flagged estimated.
- m5: teal base colour ~#3A7F7C (+/-15), eyeball against photos; grey peripheral plastic sampled from Indy photo for reference only.
- m6: cube badge modelled as silver 3-segment geometry/decal; never the 1999 logos.
- m7: fix sources.md header round label; remove wrong-era SVGs from reference/.

## Removed material log
- 2026-11-21 condense: deleted PDFs 007-2849-004, 007-9096-050, colormarking, monitors, keyboardmouse, indigo2_indigo, sony_gdm17e10_e11_manual after text extraction to reference/extracted/*.md (figures kept as reference/images/guide_*.png).
- Deleted SGI_Logo_Aonc.svg and SGI_tricolour_logo_1999.svg (wrong era, M2/m7); kept SGI_Indigo2_logo.svg as shape reference only.
- Deleted keyboardmouse_p56.png (4D/Personal IRIS keyboards, wrong era) and commons_SGI_Indigo2_HighImpact_Espressigo.jpg (purple IMPACT, duplicate of Wegner peripheral views).

## User revision after finish stage (overrides M2 for logos)
- Logos must be SVG-derived, not hand-built geometry or Blender font text. Source SVG per logo (Commons public-domain where era-correct, e.g. SGI_Indigo2_logo.svg; otherwise a clean SVG traced/redrawn from photos and saved under reference/logos/), then import into Blender as curves and extrude/inset. Textures still no raw photo pixels. Keep 1999 logos out.
- Keyboard and mouse are too simplistic: bring to full detail (proper key profiles, legends, case shape, cable, mouse shell and buttons).
- Finish everything listed as not done (cables, key legends, rear labels/icons/stickers).

## User decision, round 3 (2026-11-21): monitor is 21 in (supersedes M1 and m3's monitor default)
- The monitor is the SGI CM2198MSG from the user's photos, a 21" CRT. It replaces the 17" GDM-17E11-style envelope (M1) and the A/B options in reference/extracted/monitor_photo_notes.md.
- Size from the photo ratios (W:H ~1.19, D:H ~1.2) at 21" scale: about 0.50 W x 0.42 H x 0.50 D m overall. Visible glass about 0.40 x 0.30 m (19.7-19.8" diagonal, 4:3). Centred on the lid, overhanging the 0.47 m case.
