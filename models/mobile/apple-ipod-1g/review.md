# Review: Apple iPod 1G (M8541) gather pack

Reviewed: brief.md, inventory.md, sources.md, REPORT.md, scope.md, reference/extracted/apple-music-ipod-layout.md, reference/images/ (front, top, side1, rear, rear2, rear-bottom-zoomed, wc-07, pat p02-p05), reference/ipodtext.png.
Photo measurements are pixel estimates, not calibrated. Anything marked "photo-scaled" is estimated.

## Blocker

**B1. Share-alike and attribution before any texture ships.**
- Sources: wc-07 (CC BY-SA 4.0), wc-02 (CC BY-SA 2.0), wc-04 (CC BY 2.0), wc-03 and wc-05 (CC BY 2.5), wc-06 (CC BY 2.0), wc-01 (CC0), patent (USPTO public domain).
- Conflict: any texture or GLB derived from wc-07 or wc-02 pulls in BY-SA terms. Attribution is also required for the BY sources.
- Options:
  1. Build textures from scratch or from the patent and CC0 sources only. Recommended for a museum GLB.
  2. Release the derived model under CC BY-SA 4.0 and carry the credits.
  3. Keep wc-07 as reference only and paint textures by hand.
- Recommended: option 1. Write credits.txt either way.

**B2. User-supplied leboncoin and private photos have no known licence.**
- Sources: front.jpg (no watermark, source unknown), top.jpg (leboncoin), side1.jpg (leboncoin), rear.jpg (leboncoin), rear2.jpeg, rear-bottom-zoomed.jpeg.
- Conflict: REPORT says reference only, not for texture reuse. Nothing in the pack records permission from the photographers.
- Options:
  1. Reference only. Measure and draw from them. Do not sample pixels into textures. Recommended.
  2. Get written permission from each photographer before any texture reuse.
- Recommended: option 1. Record this in credits.txt.

## Major

**M1. Thickness conflict: 19.8 / 20.3 / 22.2 / 19 mm.**
- Sources: S01 0.78 in = 19.8 mm (lowendmac). Brief uses 20.3 mm. S02 CHM 0.875 in = 22.2 mm. S03 MoMA 1.9 cm = 19 mm.
- Photo check: top.jpg, depth 145 px against body width 440 px = 61.8 mm gives about 20.4 mm (photo-scaled). Supports 20.3.
- Options:
  1. Use 20.3 mm, state range 19 to 22 mm, mark estimate ±1.5 mm. Recommended.
  2. Use S01 19.8 mm as the single spec source.
- Recommended: option 1.

**M2. Width conflict: 61.7 mm (S01 2.43 in) vs 60.3 mm (S02 2.375 in).**
- Brief uses 61.8 mm, which matches S01 and the Apple CSS body (61.8 mm). Unresolved.
- Options: keep 61.8 mm and note S02 as the outlier. Recommended. Or use 61.0 mm as a midpoint.

**M3. Select button proportion disagrees with photos and patent.**
- Apple CSS: 20.7 / 61.8 = 0.335 of body width.
- Photos: front.jpg centre button about 130 px against body about 555 px = 0.23. wc-07: about 262 / 1080 = 0.24.
- Patent FIG 2: about 230 / 997 = 0.23.
- Conflict: CSS replica looks oversized. Photos and patent agree with each other.
- Options:
  1. Use 0.23 to 0.24 of body width, about 14.5 mm. Recommended.
  2. Keep the CSS 20.7 mm.
- Recommended: option 1.

**M4. Patent-to-iPod 1G identity is inferred, not stated.**
- Source: S21. The Google Patents record does not say iPod. Identity rests on date (filed 2001-10-22, iPod announced 2001-10-23), assignee, and drawn features.
- Features that match 1G: menu, FF/RW and play/pause legends, 4 buttons with centre, top port row.
- Options:
  1. Keep the patent as 1G evidence, labelled "inferred". Recommended. Cross-check against wc-07 and the photos, which agree.
  2. Drop the patent for dimensions and use photos only.

**M5. Apple trademarks in the model.**
- Sources: reference/logo-apple-black.svg (Apple logo) and reference/ipodtext.png (Apple Garamond "iPod" wordmark). The wordmark is a font/logo asset.
- Options:
  1. Use the rear engraving as geometry only, and a non-trademarked stand-in or the Apple logo as a museum-era mark with a fair-use note. Recommended.
  2. Ask Apple or drop the marks.
- Recommended: option 1, and keep the attribution note in credits.txt.

## Minor

**m1. Patent front aspect is about 1.55 (height/width), not 1.65.**
- Pixel read of FIG 2: body about 997 px wide, about 1542 px tall. Apple CSS and S01 give 1.65 to 1.67.
- Patent is unscaled. Use only for shape, not for the ratio. Keep Apple/S01 ratio.

**m2. Clear case inflates photo outlines.**
- front.jpg and wc-07 show a clear case edge outside the white body. Outline widths include it.
- Effect: body width from photos may be about 1 mm wide per side. Ratios in the wheel and LCD checks below are measured on the case outline.

**m3. Corner radius.**
- Apple CSS: about 5.7 mm. Patent FIG 7 rear: radius about 60 to 70 px on about 1010 px width, which gives about 4 mm.
- Options: use 4 to 5 mm. Recommended. Mark as estimate.

**m4. FireWire port size from top.jpg is inconsistent with the standard connector.**
- Photo-scaled width about 13 mm, against about 8.4 mm for a standard FireWire 400 6-pin shell. Perspective error is likely.
- Use the standard connector size, not the photo estimate.

**m5. wc-06 variant unclear.**
- Commons describes it as "original click-wheel". Likely 2G or 3G. Already marked do-not-use for geometry. Keep it out.

**m6. scope.md says "User-supplied files: none".**
- REPORT and inventory list six user-supplied photos and ipodtext.png. Update scope.md.

**m7. REPORT header "Dims 19, detail 9" is unclear.**
- Probably a score for the dimensions block. Label it or remove.

**m8. 1G vs 2G differences not checked against a source.**
- Claim to verify: 2G changed the wheel to touch-sensitive with no physical buttons, and the wheel and FireWire layout differ. Not in any text source in the pack.
- Photos in the pack show the 1G physical wheel with 4 buttons (front.jpg, wc-07). Keep this as the variant check.
- Recommended: add one source for 2G differences, or state "1G as photographed".

## Scope coverage

- Top face: hold switch, headphone jack, FireWire. Photo top.jpg and patent FIG 6 agree on order: hold left, jack centre, FireWire right.
- Bottom face: FIG 5 is plain. No port or label shown. No bottom photo. Model as plain. Mark as "no source beyond patent".
- Side buttons: none in photos or FIG 3/4. Confirm none.
- Rear: rear label reads Model No. M8541, EMC No. 1910, 2001, "Designed by Apple in California", "Assembled in Taiwan". Confirms M8541. "iPod" script engraving and Apple logo present in rear.jpg and rear-bottom-zoomed.jpeg. FIG 7 shows plain back (line art only).
- Front: white body, clear case, LCD, wheel with menu, FF/RW, play/pause legends.

## Port and control sizes (estimated, photo-scaled)

Scale: body width 440 px in top.jpg = 61.8 mm, so about 7.1 px/mm. Top view, single photo, not calibrated.

| item | photo estimate | notes |
|---|---|---|
| hold switch | about 15 x 7.5 mm | rounded rectangle, left of jack. Width is along body. |
| headphone jack | about 7 mm outer ring | 3.5 mm jack bore about 6 mm |
| FireWire port | about 13 x 7 mm | standard 6-pin about 8.4 x 4.5 mm; use standard |

Front-view (front.jpg, wc-07) control sizes, estimated, photo-scaled as ratio of body width:
- wheel outer about 0.84 to 0.87 of width, about 52 to 54 mm. Consistent with Apple 52.1 mm.
- wheel inner disc about 0.66 to 0.68, about 41 to 42 mm. Consistent with Apple 41.1 mm.
- LCD bezel about 0.69 to 0.70, about 43 mm. Consistent with Apple 43.0 mm.
- LCD active about 0.63 to 0.66, about 39 to 41 mm. Consistent with Apple 40.7 mm.
- select button about 0.23 to 0.24, about 14.5 mm. Disagrees with Apple 20.7 mm (M3).

Body height/width: wc-07 about 1.66, consistent with Apple 1.65 to 1.67.

## Unverified or estimated values

- Wheel, LCD, bezel: proportions only (Apple CSS replica, not official).
- Hold switch, jack, FireWire, select button, corner radii, steel plate thickness: no official values in pack.
- Bottom face: no photo.
- Thickness 20.3 mm: two sources disagree (M1).
- Patent-to-model identity (M4).

## Summary by severity

- Blocker: B1 share-alike and attribution for textures; B2 user photo licence (reference only).
- Major: M1 thickness; M2 width; M3 select button; M4 patent identity; M5 Apple trademark.
- Minor: m1 patent aspect; m2 clear case; m3 corner radius; m4 FireWire estimate; m5 wc-06; m6 scope.md note; m7 REPORT label; m8 1G vs 2G check.
