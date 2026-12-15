# Review: Diamond Stealth64 Video 2001 PCI

Reviewed against `brief.md`, `inventory.md`, `REPORT.md`, the downloaded photos, PCI 2.1 figures 5-1, 5-8, 5-12, 5-24 and 5-30, and S3 figure 2-1. No user questions. Recommended option is the one to model from.

## Findings

### R1 — PCB fab does not match the 2 MB photos
- severity: major
- what: The only board with a V1.06 sticker (the 86Box ROM) is etched FAB# 22030093-003 and is populated as 1 MB plus two empty SOJ sockets. The 2 MB boards (four soldered IBM 256Kx16, no sockets) are FAB# 22030093-004. A third etch, -002, is the orthogonal studio shot. Silk and connector placement look the same; CE mark, Rev sticker and socket-vs-solder do not.
- sources: oerg-f, oerg-b, yargoro-f, yargoro-b, douglar-f, vga-f, vga-b, dosdays
- options: (a) Model -003 and fill the two sockets for 2 MB. (b) Model -004 as the 2 MB retail board and ignore the BIOS sticker mismatch. (c) Blend all three.
- recommended: (a). DOS Days says 1 MB and 2 MB differ only by memory. The sockets are the empty sites on the BIOS-matching board. Do not copy the -004 soldered-only DRAM row or the -002 "Assy Rev" silk onto it.

### R2 — Card outline is a single-photo estimate
- severity: major
- what: Length 135 mm and height 97 mm come from one scale on `vgamuseum-front.jpg` (fab -002): 24 px = 1.27 mm. Top-edge pick moved by about 3 mm between two detectors. The same scale was not recovered from yargoro or Douglar (perspective, bad finger segmentation). PCI 2.1 gives maximums (174.63 x 106.68 mm), which this card does not fill, so the spec cannot confirm the cut.
- sources: vga-f, pci21 fig 5-1
- options: (a) Use 135 x 97 mm and label both estimated, ±5 mm. (b) Stretch the card to the PCI short-card maximum. (c) Wait for a ruler photo.
- recommended: (a). Do not stretch to 174.63 mm. The photos show a short card with the bracket rising above the PCB. Mark the outline unverified in the model notes.

### R3 — Two PCI contact widths
- severity: major
- what: Figure 5-24 labels a finger width 0.927 ± 0.025 mm (0.0365 ± 0.001 in). Figure 5-30 labels "TYP BOTH SIDES 0.508 ± 0.025 mm" (0.020 ± 0.001 in). They are not the same callout. Averaging them would make a finger that matches neither figure.
- sources: pci21 fig 5-24, pci21 fig 5-30
- options: (a) Use 0.508 mm for the gold contact land in fig 5-30 and keep 0.927 mm only if a later reading shows it is the pad behind the contact. (b) Use 0.927 mm for the visible finger. (c) Average.
- recommended: (b) for the visible finger the model will show, because fig 5-24 is the card-edge drawing and 0.0365 in is the usual PCI finger width. Keep 0.508 mm in the notes as an unresolved second callout. Do not average.

### R4 — Key-notch datum conflict
- severity: minor
- what: Wikipedia says the 5 V notch is 104.41 mm from the backplate. PCI fig 5-1 prints 104.47 mm (4.113 in) on the raw card. PCI fig 5-8 prints 106.25 ± 0.50 mm from the outside flat surface of the bracket to datum A. The 1.8 mm gap matches "card end is 1.02 mm inside the bracket" plus a thin bracket, so these are different datums, not a measurement error.
- sources: wiki-pci, pci21 fig 5-1, pci21 fig 5-8
- options: (a) Place the notch from fig 5-8, outside of bracket to datum A = 106.25 mm. (b) Use the Wikipedia number.
- recommended: (a).

### R5 — Micro House drawing is not a scale view
- severity: minor
- what: The SVG canvas is 76.45 x 61.40 mm. The photo scale says the card is about 135 mm long. Connector names (CN1 VGA, CN2 feature, CN3 LPB, J1 audio, CN4) match the silk. The sheet also calls the card a capture card and leaves DRAM unidentified, which the photos and S3 table 7-1 contradict (2 MB = four 256Kx16).
- sources: mh-svg, mh-pdf, s3-ds table 7-1, oerg-f
- options: (a) Use it for names only. (b) Trace it as the outline.
- recommended: (a).

### R6 — TRW audio chips are not on this PCB
- severity: minor
- what: The TRW page lists S3 86C616, 86C443, a 3.5 mm jack, two audio headers, a Mitsumi CD header, feature connector, LPB and VGA. The photographed base card has the jack (J20), feature connector, LPB header and MPEG connector J7. The codec chips are not fitted. They belong to the optional MVP 1100 / DTV path, or the TRW port list is the series superset.
- sources: trw-page, oerg-f, vga-side, wayback-index
- options: (a) Model the base card only. (b) Add the codec and the daughterboard.
- recommended: (a). Scope does not include the MVP module.

### R7 — Logos do not match the silk
- severity: minor
- what: `diamond-multimedia-logo.svg` is a 2010 trace of the horizontal corporate wordmark. The card silk is a boxed DIAMOND with a diamond-shaped counter and MULTIMEDIA set vertically. `s3-graphics-logo-old.svg` does match the chip (1989 to mid-1990s). No SVG of the STEALTH64 VIDEO 2001 silk or BIOS sticker was found.
- sources: logo-diamond, logo-s3, oerg-f, yargoro-f
- options: (a) Trace the silk from oerg-f for the Diamond block and the edge legend; use the S3 SVG on the chip. (b) Paste the corporate Diamond SVG onto the card.
- recommended: (a). Both SVGs are trademarked. PD-textlogo is not a licence to ship the mark as a texture.

### R8 — Side view is the wrong configuration
- severity: minor
- what: The only 3/4 photo includes the MVP 1100, which covers the GPU and changes the height. Bracket, DE-15 and the 3.5 mm jack are still visible. Component heights for the SOJ, DIP, crystal and PQFP are otherwise only the package maximums (PQFP 3.80 mm) or missing.
- sources: vga-side, s3-pqfp
- options: (a) Use the side photo for bracket and connector projection only. (b) Model the daughterboard.
- recommended: (a). Leave SOJ, DIP and jack heights as unmarked assumptions until a datasheet or a bare side photo exists.

### R9 — Licence
- severity: minor
- what: TRW photos have no stated licence. PCI-SIG and S3 documents are copyrighted. Commons logos are PD-textlogo and trademarked. Nothing in `reference/` is cleared for redistribution or for use as a published texture.
- sources: all downloaded files
- options: (a) Reference only, original geometry in the model, no photo textures shipped. (b) Project the photos onto the mesh.
- recommended: (a), matching the SpeedStar note.

### R10 — Unverified values the model will depend on
- severity: minor
- what: These are not cross-checked and must stay labelled estimated if used: PCB 135 x 97 x 1.57 mm (length and height from one photo; thickness from the spec, not measured); bracket width 18.42 mm and stock 0.86 mm (one reading of fig 5-12); PQFP 28.0 x 3.80 mm (one datasheet); finger width choice in R3; 2 MB represented as chips in the -003 sockets rather than the -004 soldered row.
- sources: inventory dimensions table
- options: (a) Carry them as estimates in the model notes. (b) Treat them as verified.
- recommended: (a).

## Scope coverage

| Area | Evidence | Gap |
|---|---|---|
| PCB outline | photos of three fabs; scale on -002 only | R2 |
| Solder side | oerg-b exact | trace pattern is photographic, not a netlist |
| PCI fingers | photos + PCI 2.1 | R3 width |
| Bracket | photos + fig 5-12 | hole-to-PCB offset not measured on this card |
| DE-15 | photos, shell brand on yargoro only | no connector drawing, R8 |
| Trio64V+ | photos + fig 2-1 | height is the package max |
| DRAM | photos + table 7-1 | no SOJ-40 drawing, R1 population |
| BIOS ROM | photos, DIP-28 | no DIP height |
| Feature / LPB / MPEG | photos + Micro House names | R5, R6 |
| Silk and logos | photos + two SVGs | R7 |
| Inner layers, cable | out of scope | none |

No blocker. Three majors (R1, R2, R3). The score in `REPORT.md` stays 65: the review does not add a measurement or remove a conflict, and the variant cap stays off because R1's recommended option pins one fab.
