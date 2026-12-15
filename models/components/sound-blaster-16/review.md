# Review: Creative Sound Blaster 16 CT1740

Checked `brief.md`, `inventory.md`, `REPORT.md`, the downloaded photos, the TH99 sheet, and the Yamaha / JAE drawings. No user questions. Recommendations below are the defaults a later model pass should follow. They are not a `decisions.md`.

## Findings

### R1 — FCC sticker says CT1730 on a board silkscreened CT1740
- Severity: major
- Conflict: PH02 (yargoro solder side, fab CT409F) sticker reads MODEL No. CT1730, FCC ID IBACT-SB16. The component side of the same card (PH01) is silkscreened CT1740, rev 049251. PH07 (fab CT413L) sticker reads MODEL No. CT1740, same FCC ID. TH99 titles the layout "CT1740 & CT1730".
- Sources: PH01, PH02, PH07, DR01, DOS Days FCC line IBACT-SB16.
- Options: (a) treat PH01/PH02 as a CT1730 and drop it; (b) treat CT1730 and CT1740 as one PCB family and model the CT1740 silk; (c) mix sticker text from both.
- Recommended: (b). The brief pins CT1740. The silk on the photographed component side is CT1740. Do not print "CT1730" on the model. Record the sticker as a known label variant, not as permission to import another card's parts.

### R2 — card length 202 mm vs 209 mm
- Severity: major
- Conflict: scaling Commons PH03 by the 2.54 mm finger pitch gives about 202 mm from the left edge to the bracket inner face (A1 plus the repo's 26.0 mm). DOS Days PH04 gives about 209 mm. No Creative or FCC dimension exists to break the tie. Detail in `reference/extracted/measurements.md`.
- Sources: PH03, PH04, repo ISA notes, measurement note.
- Options: (a) use 202 mm; (b) use 209 mm; (c) leave length unset until someone measures a card; (d) average them (205.5 mm) and hide the conflict.
- Recommended: (b) as a labelled estimate, not a verified dimension. PH04's height comes out at 106 mm, which matches the generic 4.2 in (106.68 mm) ISA card height within 1 mm. PH03's height came out at 104 mm, so that scale is the more suspicious of the two. State ±8 mm in the model notes. Do not scale part positions off the TH99 diagram.

### R3 — empty ASP socket vs soldered CT1748A
- Severity: major
- Conflict: PH01, PH03, and PH04 have an empty PLCC socket. PH06 (same 049251 silk) and the retronn card have CT1748A soldered, no socket. DOS Days: ASP retail cards were soldered; cards without the chip were later sold as Basic. The brief says record both and say which is the common photographed retail card. 86box `sb16` is not an ASP-specific device.
- Sources: PH01, PH03, PH04, PH06, PH10, DOS Days revision text, brief.
- Options: (a) empty socket; (b) soldered ASP; (c) two models.
- Recommended: (a) for this exhibit. Empty socket is the common photographed non-ASP CT1740. Keep PH06 as the alternate, do not blend the two on one board.

### R4 — DOS Days text says rev 49251 has CT1745, the photo shows CT1745A
- Severity: minor
- Conflict: DOS Days writes that 49251 used CT1745 and 59334 used CT1745A. PH01 is marked 049251 and the mixer is clearly CT1745A '92. PH03 (059334) is also CT1745A. The brief names CT1745.
- Sources: DOS Days page, PH01, PH03, brief.
- Options: (a) follow the write-up and model an unmarked CT1745; (b) follow the photograph.
- Recommended: (b). CT1745A is the part on both main photos. Same mixer family, A suffix only.

### R5 — YMF262 body size
- Severity: minor
- Conflict: Yamaha drawing (1991.10) 16.0 typ × 8.5 typ, height 2.1 typ, lead span 12.0±0.5. Distributor parametric listings say 15.5 × 8.4, seated height 2.5.
- Sources: DR02, datasheets.com, southelectronics.
- Options: (a) drawing; (b) distributor numbers.
- Recommended: (a). The drawing is the primary. 1 mm will not show at game-ready distance; do not average them.

### R6 — height and thickness the model will depend on are not verified
- Severity: minor
- Conflict: none between two CT1740 measurements, because only one clean height exists (PH04, 106 mm estimated) and thickness was not measured. Generic ISA height 106.68 mm and the repo's 1.6 mm FR4 are not measurements of this card.
- Sources: PH04, Mueller ISA chapter, repo notes.
- Options: (a) use 106 mm height and 1.6 mm thickness, both labelled estimated; (b) invent a side profile.
- Recommended: (a). Do not extrude jack or capacitor heights from the oblique bracket photo.

### R7 — TH99 is not a scale drawing
- Severity: minor
- Conflict: the diagram's chip blocks and board outline will not match PH01 if traced as a blueprint. Connector names do match the silk (CN1–CN9, JYEN, IOS, IS, DAS, DBS, OPSL/OPSR, APSD/IFSD).
- Sources: DR01, PH01.
- Options: (a) use it for labels only; (b) use it for placement.
- Recommended: (a).

### R8 — two fab numbers, same CT
- Severity: minor
- Conflict: PH02 fab CT409F, PH07 fab CT413L. Component layout in the photos is the same family (Panasonic header, wheel, four jacks, DA-15, Wave Blaster). Small passive shifts are possible and not measured.
- Sources: PH02, PH07, PH01, PH04.
- Options: (a) model from PH01/PH04 (049251 / 059334 component photos) and use PH07 only for the CT1740 sticker wording; (b) try to merge both fabs.
- Recommended: (a). One fab per model. PH01 for silk detail, PH04 for overall scale.

### R9 — licences
- Severity: minor
- Conflict: none that blocks a private museum reference. Commons files are marked public domain by the uploaders. DOS Days and The Retro Web state no reuse licence. Yamaha sheets say copying prohibited. The Sound Blaster and CREATIVE SVGs are trademarks even where Commons says public domain.
- Sources: file pages, inventory.
- Options: (a) use as private reference and redraw silk; (b) texture the model with the photographs.
- Recommended: (a) for anything that would ship. Do not claim the images can be redistributed. If a texture is baked from a photo, keep it inside this project and say whose photo it was.

## Scope coverage

| Area | Evidence | Gap |
|---|---|---|
| Component side | PH01, PH03, PH04 | perspective, not a scan |
| Solder side | PH02, PH07 | two fabs |
| ISA fingers | repo notes + photos | geometry cited, not re-derived |
| Bracket, jacks, DA-15, wheel | PH05, DA-15 drawing | no straight-on bracket, no jack part number |
| Major ICs | photos + YMF262/YAC512/TEA2025 drawings | CT1741, CT1745A, CT1746B outlines not drawn |
| Crystal, jumpers, Wave Blaster header | PH01, TH99 | header is 2×13 at 2.54 mm from one catalog source |
| Identifying silk | PH01 readable | — |
| Empty Wave Blaster header | PH01 | daughterboard correctly out of scope |

No scoped area has zero evidence. The model will still depend on estimated length (R2), estimated thickness (R6), and uncounted QFP/PLCC outlines.

## Score

Review does not change the 65/100 in `REPORT.md`. R2 is the reason dimensional data stays at 16/25. No new source removed a conflict or added a published length.
