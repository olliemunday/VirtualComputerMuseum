# Decisions (user answers, review round 2)

- B1 heights: derive from service-manual side drawings (p7/p8) and photos P17/P21 scaled against 70 mm height / 290 mm depth. Flag ±3 mm. Measure a real unit later if available. Do not buy STEP file (S44).
- B2 plan photo: rectify P19 (TCD fig2) to the 475x290 outline before measuring; cross-check against P29. Re-measure key pitch after rectifying (nominal 19.05 mm).
- M1 variant: target the late 1040STF (shell shared with STFM). Update brief.md accordingly.
- M2 rear: flat blank panel where TV-out and Lo/Hi switch would be, as a separate removable panel part. Look for a true STF rear photo only if cheap.
- M3 licence: TCD photos are measure/layout reference only, never texture source. Draw all textures and logos fresh. Note in credits.txt.

## Minor defaults applied (no objection raised)
- M4: scale rear connectors from standard sizes (DB25, DB19, DIN, IEC C14); other positions as fractions of width, marked estimated. Floppy slot ~90 mm is unsourced: treat as estimate.
- m1: port order is rear-view left-to-right: mind mirroring in Blender.
- m2: P23 shows only monitor DIN, power rocker, IEC inlet, reset; left ports are in fig7.
- m3/m8: 520ST photos (P11, P12) for badge shape only; P13/P14/P18 (mouse/monitor occlusion) for colour and 3/4 views only.
- m4: redraw "1040ST" badge lettering; Fuji and ST SVGs usable (Commons claims CC0/PD), credit Atari trademark.
- m5: base colours from studio shots P01/P14: case ~#B8B8AA, keys ~#D6D5C4 (estimated).
- m7: dimensions 475 x 290 x 70 mm, tolerance ±5 mm height/depth. Weight 4.3-4.4 kg.
- Licences: CC BY-SA Commons photos as reference only; no pixels baked into textures. Service manual, brochure, museum records: facts only.

## Condense round (removals)
- removed: reference/atari_520st_1040st_service_manual_C026118-002_revB_1987.pdf (3.5 MB) after text notes (extracted/D02_...md) and page renders p6-p9 (images/sm_fig1.*.png); old extracted/sm_case_*.png replaced by those renders.
- removed: reference/atarimuseum_1040stf.pdf (2.4 MB) after notes (extracted/D01_...md) and renders of p1/p2 (images/brochure_*.jpg).
- removed: images/atari1040_Atari_1040ST_2319890344.jpg (P07, cluttered front, P01 better)
- removed: images/atari1040_Atari_1040ST_2319875816.jpg (P08, cluttered 3/4 duplicate)
- removed: images/atari1040_Atari_1040ST_2319888878.jpg (P09, cluttered 3/4 duplicate)
- removed: images/atari1040_TSD-Atari_1040ST.jpg (P10, med 3/4, superseded by TCD/P29)
- removed: images/atari1040_Atari_1040STF_-_Retrosystems_2010.jpg (P15, low-med, tinted, cluttered)
- removed: images/atari1040_Atari_1040_ST_1986_TSD.jpg (P30, colour duplicate of P13/P14)
- removed: images/atari1040_Theo_Janson_Atari.jpeg (P30, colour duplicate)
- removed: images/atari1040_Atari_1040_ST_FM_with_a_monochrome_monitor.jpg (P30, duplicate of P14)
- kept on purpose: P11, P12 (520ST, badge shape/rear reference only), P13/P14/P18 (colour, 3/4 only), SVG logos.
- derived: heights and plan layout in model-brief.md (SM p8 side drawing + 70/290 mm; P19 rectified to 475x290). B1 and B2 answered as estimates.
