# Review: Atari 1040STF reference pack

Reviewed: brief.md, scope.md, inventory.md, REPORT.md, sources.md, credits.txt; viewed TCD fig2 (top), TCD fig6 (rear), service manual (SM) p8 (right side) and p9 (back panel). Other images judged from inventory notes only (not all re-opened).

Verdict: enough for a proportioned blockout. Not enough to claim "game-ready" accuracy without a measured height profile. Confidence 65 looks about 5-8 points generous (drawings scored 9/20 although they carry no mm; dimension score counts STE sources as STF evidence).

## Blockers

### B1. No height profile (front lip, keyboard slope, rear hatch block, end blocks)
- Conflict: only overall 70 mm exists. The case is not a box: SM p8 side view shows a low keyboard wedge rising toward the rear, a tall rear hatch block, and a raised right end block holding the floppy slot. The model silhouette depends entirely on these.
- Sources: S35, S09, S07 (70 mm); D02 p6-p9; P17, P20, P21.
- Not actually unmeasurable: the SM side drawings and P17/P21 can be scaled with 70 mm (peak) and 290 mm (depth) as two known lengths. REPORT says "no numbers" but never tries this.
- Also unknown whether 70 mm includes feet and the keycaps (peak is probably the rear hatch block or end block, not the keys).
- Options: (a) scale heights from SM side drawing + P21/P17 against 70 and 290 mm, flag as +/-3 mm; (b) user measures a real unit; (c) buy S44 STEP as cross-check.
- Recommended: (a) now, mark values "derived, +/-3 mm", then (b) if a unit is available. Do not buy S44 unless (a) disagrees with photos.

### B2. Depth of the top-down photo does not match 290 mm, so P19 cannot be the plan-view scale source
- Conflict: in TCD fig2 the case spans about 1900 x 1030 px (ratio ~1.84), implying ~258 mm depth at 475 mm width. Real ratio is 475/290 = 1.64. REPORT puts it down to "perspective", but perspective from above does not shrink depth by 11%. More likely the camera is tilted (foreshortening) or the lens is wide. Key pitch (18.5 mm) and the sub-dimension plan derive from the same pixel scale.
- Sources: P19, P01, REPORT "Conflicts", inventory key pitch row.
- Options: (a) rectify P19 using the known 475 x 290 outline (4-point homography) before measuring anything; (b) use P03/P29 (flat cutouts / high-res top-down) as the plan source; (c) accept error.
- Recommended: (a) with 475 x 290 as the outline, and cross-check against P29. Report all plan-view numbers as post-rectification.

## Major

### M1. Variant: shell treated as common to 1040ST/STF/STFM/STE without direct evidence
- Evidence for "same shell": SM covers "1040ST" as one drawing; Deskthority. The photo set is mostly STFM, plus P13/P14/P15 (true STF).
- Gaps: (1) the original 1986 1040ST (no F, badge "1040ST") and the late STF/STFM badge ("1040ST" with small superscript F, as seen in P19) may differ in badge text, plate, and floppy-LED/eject details; (2) STE dimensions (S07, S08, S10, S11) are used as corroboration for the STF/STFM case, but the STE shell is a different moulding (different keyboard-area details; STE is the later ST case). The 475 x 290 x 70 agreement is therefore two independent exact-STf/STFM sources (Museon, Tekniska) plus one unverified snippet (Rheinland), not five.
- P19 itself is STFM (label reads 1040STFM) but carries the "1040ST F" badge, so badge text alone cannot separate STF from STFM.
- Options: (a) declare target = late 1040STF (Benelux 2/88 brochure, P13/P14/P15) and use STFM photos only for the shared shell; (b) target the STFM; (c) target original 1040ST.
- Recommended: (a). State it in brief.md so the TV-out/Lo-Hi decision (m1) has an owner.

### M2. Rear panel: TV-out and Lo/Hi switch for STF vs STFM
- SM fig 1.4b shows TV out + Lo/Hi switch as "(optional)". TCD fig6 (STFM) shows only the right part of the rear and does not show that area; P12 (520ST) is a different layout (reset/power/MIDI on the same rear row; DC power).
- No true STF rear photo exists (REPORT gap 3). Whether the STF rear has blanked-off mouldings or just a flat panel there is unknown.
- Options: (a) model a flat blank region (no holes) at the TV position; (b) model STFM with TV/switch; (c) find an STF rear photo.
- Recommended: (a) now, but model the hole position as a clearly separate removable panel so it can change; seek (c) in Commons category "Atari STF".

### M3. TCD photos carry no licence; part of the geometry depends only on them
- Rear port detail, underside (feet, vents, screw holes, joystick bay), left-end ports and label come only from TCD (P20-P28). Facts (positions, counts) are fine to use; pixels are not.
- Risk: baked textures or traced shapes derived from TCD pixels in a published web museum.
- Options: (a) use TCD for measurement/layout only, draw all textures and logos fresh; (b) ask TCD for written permission; (c) replace with CC photos.
- Recommended: (a) plus (b) as a low-effort email. Record in credits.txt that TCD is not a texture source.

### M4. Slot/port sizes and positions are shape-only
- Floppy slot "~90 mm est." has no basis beyond a 3.5 in disk (a slot for a 3.5 in disk is ~95 mm wide, and the SM drawing shows a stepped eject recess, not a plain rectangle). Port centres, foot positions, hatch block width/depth, F-key strip size, badge plate size: all unmeasured.
- Options: use the standard connector sizes (DB25 ~ 53 mm flange, DB19, 8-pin DIN, IEC C14) to scale the rear photo; use the 4 feet at photo-derived fractions of width/depth.
- Recommended: connector-standard scaling for the rear (connector sizes are known and independent of photo scale); fractions of width for the rest, marked estimated.

## Minor

### m1. Port-order orientation can be mirrored
SM and T01 order are given in rear-view left-to-right (modem at rear-left, i.e. front-right). PCWorld says "right rear" for the same ports, as seen from the front. Consistent, but easy to mirror in Blender. Note "rear view L-to-R" in the build spec, and note the floppy is on the right side, MIDI/cartridge on the left end.

### m2. REPORT text overclaims P23
Inventory says "straight rear: all rear ports"; the actual TCD fig6 image shows only monitor DIN, power rocker, IEC inlet, reset (right half in rear view). The left ports are in fig7. Not a conflict, but do not assume a single full-width rear image exists for proportion checks.

### m3. 520ST photos
P11/P12 are 520ST (badge text, rear panel with MIDI and DC power, joystick ports on the right side). SM p8 confirms the 520ST right side has joysticks, the 1040ST has the floppy there. They are safely marked "reference only"; ensure they are not used for rear positions. Badge shape/position is a plausible carry-over but unverified.

### m4. Logos
- L01 Fuji (CC0 on Commons) is a modern vectorisation; the ST-era badge uses the Fuji plus ATARI wordmark in a specific typeface plate. L02/L03 are "Atari ST" logos, not the "1040ST" badge lettering, and their "public domain" status is a Commons assertion; the marks remain trademarks.
- Options: use SVG only as the shape basis, redraw the badge text from P19/P29 photos, and keep the museum credits page noting trademarks. Recommended.

### m5. Colour and materials are estimated from yellowed, differently lit photos
Estimates carry +/-10 per channel, units are yellowed (P13, P16, P19 are visibly aged), and TCD P19 is the worst of those. Recommend the clean studio P01/P14 for a base (#B8B8AA seems reasonable) and a separate "aged" variation only if wanted. Key colours (#D6D5C4) come from dirty keys. Mark all colours as unverified.

### m6. Key pitch
18.5 mm estimate is from pixel scaling that suffers from B2's distortion, plus keycap tops sit above the case plane (magnification). Nominal 19.05 mm is plausible. Use a pitch derived from a 10-key row after rectification; keep the 94/95-key count (UK layout in P19 has the extra key next to left shift; layout should be picked: UK/US/DE legends differ, and legends are baked textures).

### m7. Dimension source quality
- S09 Rheinland: snippet only, 295 mm depth vs 290 (Museon), 292 (Tekniska): spread 5 mm; Museon values are rounded to the cm (7 x 29 x 47.5), so height 70 +/-5.
- Tekniska "Bredd 292" is interpreted as depth; plausible but an assumption. Weight (4.3-4.4 kg) is irrelevant to geometry.
- Recommendation: use 475 x 290 x 70, treat +/-5 mm as the tolerance; no action needed.

### m8. Scoring/scope notes
- Scope excludes monitor/mouse; SM124/mouse in many photos can occlude the right-end block (P13, P14, P18): use them for colour/3/4 only.
- Joystick bay is in the underside (P26/P27), consistent with the SM 1040ST (no side joystick slots), but 1 source for the stepped shape. Low risk.

## Coverage vs scope

| Area | Evidence | State |
|------|----------|-------|
| Plan outline 475 x 290 | 2 exact sources | OK (tolerance 5 mm) |
| Heights / slope | SM side drawings, P17/P20/P21 qualitative | B1 |
| Rear hatch block geometry (ribs) | P19, P23 | shape OK, size unmeasured |
| Floppy slot + eject recess | SM p8, P17, P21, D01 | shape OK, size est. |
| Left-end MIDI x2 + cartridge | SM p7, P22 | shape OK, no mm |
| Rear ports, power rocker, IEC, reset | SM p9, P23-P25 | order OK, STF vs STFM unresolved (M2) |
| Feet (4), screws (10), vents (3 groups) | P26 only | single source, acceptable |
| Keys (layout, legends) | P19, P29, T02 | pitch unverified (m6) |
| Badge, label | P19, P28, P29 | OK; lettering must be redrawn |
| Colours | estimates | m5 |

## Licence summary for the web museum scene

- CC BY / BY-SA Commons photos: fine as reference. If any pixels end up in a published texture, BY-SA (share-alike) and attribution obligations arise. Do not texture from them; credit in credits.txt anyway.
- TCD photos: no licence, reference only (M3).
- Atari service manual, brochure, Atari/Museon/Rheinland records: copyright, facts only.
- Fuji CC0, Atari ST logos "public domain" (assertion), all trademarks of Atari: redrawn badge, credits note, acceptable for a non-commercial museum, but not legal advice.
- Rejected correctly: Vienna CC BY-NC-ND records, cgtrader paid STEP (do not redistribute geometry).

## Recommended order before build
1. Declare variant: late 1040STF (M1), flat TV-out blank (M2).
2. Rectify P19/P29 against 475 x 290, recompute key pitch and hatch block width (B2, m6).
3. Derive heights from SM side drawing + P17/P21 with 70 mm and 290 mm (B1); flag +/-3 mm.
4. Scale rear/port sizes from standard connector dimensions (M4).
5. Draw all textures/logos fresh; TCD for layout only (M3, m4).
