# 3D Gather Report: Diamond Stealth64 Video 2001 PCI

Target fidelity: game-ready | Scope: both PCB sides, PCI fingers, bracket, DE-15, major ICs, feature connector, jumpers, silk. Not inner layers, not a monitor cable, not the optional MVP 1100. | Intended use: Computeum exhibit, real-world millimetres | Date: 2026-11-24 | Round 2

## Confidence: 65/100 — Workable with assumptions

The product is pinned (FCC ID FTUPCI765TV, BIOS 1.06, Trio64V+, 2 MB = four 256Kx16). Both sides of the BIOS-matching fab (22030093-003) are photographed, and the PCI 2.1 mechanical chapter plus the S3 PQFP drawing cover the bus and the GPU. The card's own outline was scaled from one photo and was not checked on a second photo, and there is no dimensioned drawing of this PCB. A game-ready model can be built if the outline is treated as estimated and fab -003 is not mixed with the soldered 2 MB boards.

### Score breakdown

| Criterion | Score | Max | Reason |
|---|---|---|---|
| Dimensional data | 15 | 25 | PCI envelope, bracket, finger pitch and PQFP outline are from standards. This PCB's length and height are a single-photo estimate. SOJ, DIP-28, DE-15 and jack sizes were not found in a datasheet. |
| Orthographic / technical drawings | 9 | 20 | PCI 2.1 figures are accurate but are maximums, not this cut. The Micro House SVG is a schematic and is not to scale. |
| Reference photo coverage | 14 | 20 | Both sides of the pinned fab, high resolution. No bare-card edge or 3/4; the only side view wears an MVP 1100. |
| Detail & small-feature evidence | 8 | 10 | Silk, FCC ID, connectors and chip marks are readable. S3 SVG matches the chip. The 1995 Diamond silk has no matching SVG. |
| Materials, colours & textures | 6 | 10 | Green mask, gold fingers, blue shell and black ICs are visible. No colour code and no licensed texture scan. |
| Mechanical / articulation | 5 | 5 | N/A. A card does not articulate. The daughterboard is optional and out of scope. |
| Source reliability & variant match | 8 | 10 | ROM, FCC grant and DOS Days agree on the product. Three fab etches exist; 2 MB soldered photos are not the BIOS 1.06 board. |
| **Total** | **65** | **100** | |

Caps considered: "no dimensions" does not apply. "No drawings and fewer than 4 photos" does not apply. "Variant mismatched across main sources" was not applied: fab 22030093-003 is pinned and the other fabs are flagged close, not used as equal authorities. If that pin is rejected, the cap would drop the score to 60. "Scope includes areas with zero evidence" was not applied: every scoped area appears in a photo, even where the size is unmeasured.

## What we have

- Identity: FCC ID FTUPCI765TV, model PCI765TV, grant 1996-06-05. 86Box ROM string Stealth64 Video 2001 Vers. 1.06, 03/14/96, memory cap 2 MB. DOS Days retail names 2121XL (1 MB, expandable) and 2201XL (2 MB).
- Pinned PCB: solder-side etch FAB# 22030093-003 on the only board whose BIOS sticker reads V1.06. Assembly numbers 23030093-xxx appeared in search snippets only and are not verified.
- Photos: component and solder sides of fab -003, -004 and -002. Studio orthogonal shot is fab -002. Side view is the MVP-equipped card.
- Standards: PCI Local Bus Spec 2.1 chapter 5 (bracket 120.02 mm, raw-card max 106.68 x 174.63 mm, thickness 1.57 mm, finger pitch 1.27 mm, component height limits). S3 figure 2-1 for the 208-pin PQFP.
- Logos: S3 mid-1990s SVG. Diamond corporate SVG, which does not match the card silk. Stealth64 Video SVG not found.

## What's missing (ranked by impact)

1. A second measurement of this PCB's length and height (another orthogonal photo, or a ruler shot). The 135 x 97 mm outline is one photo, fab -002, ±5 mm. Affects the whole card.
2. A dimensioned drawing of FAB# 22030093, or the Diamond card-layout GIF (Wayback HTML exists; the GIF returned 404). Affects outline and hole positions.
3. A bare-card side or edge photo, so DE-15, jack, SOJ, DIP and crystal heights are not guessed from package maxima. Affects thickness and the bracket.
4. SOJ-40 and HD-15 datasheets (KM416C254 / I/O Interconnect 95044). The DRAM PDF host did not resolve. Affects the RAM row and the connector.
5. Confirmation that BIOS 1.06 was also shipped on the soldered 2 MB fab (-004), or a photo of -003 with the sockets filled. Affects whether the 2 MB model should show sockets or soldered chips.
6. An SVG of the 1995 DIAMOND block and the STEALTH64 VIDEO 2001 silk. Affects lettering.

## How to raise the score

- Measure a real 22030093 card, or supply a square-on photo with a scale. Estimated gain +6, projected ~71.
- Download the Wayback layout GIF by hand: `onlngd00000001.gif` from the 1999 Diamond guide. Estimated gain +2 if it is only a click-map, +5 if it is dimensioned.
- A SOJ-40 and a right-angle HD-15 drawing. Estimated gain +3, projected ~68.
- A bare side photo. Estimated gain +3.

None of those were still available from an open search after round 2. Further search loops will not clear the outline gap.

## Conflicts & caveats

- Three fab etches: 22030093-002 (vgamuseum, V1.03, sockets), -003 (oerg866, V1.06, sockets), -004 (yargoro and Douglar, soldered 2 MB, V1.03 or unlabeled). Model -003. Use -004 only to see four 256Kx16 chips in the same row.
- DOS Days says the 1 MB and 2 MB cards are identical aside from memory. The photos show sockets on -002/-003 and soldered chips on -004. Follow the photos for the pinned fab: two soldered chips plus two socketed chips for 2 MB.
- PCI fig 5-24 contact width 0.927 mm vs fig 5-30 0.508 mm. Do not average them. See review R3.
- Wikipedia's 104.41 mm key distance is not the same datum as PCI fig 5-8 (106.25 mm from the outside of the bracket). Use the spec.
- TRW lists S3 86C616 and 86C443 and several audio headers. Those parts are not on the photographed base card. The base card has J20, a feature connector, an LPB header and the MPEG connector. Do not add the audio codec.
- The Micro House sheet calls this a capture card and leaves DRAM "unidentified". Ignore that against the photos and the datasheet table.
- eBay "v:1.06, rev p, p/n 23030093-203" was a search snippet. The page was not opened.
- FCC filing has no digitized internal photos.
- Wayback card-layout GIF: site returned 404 on the `im_` URL; CDX returned no rows. Needs a manual download.
- datasheetcatalog.com did not resolve (KM416C254). Assmann HD-15 PDF was 404. bitsavers PCI PDF returned 403 to webfetch; the 2.1 file was already saved from archive.org.
- Images and the PCI spec and S3 datasheet are copyrighted or unlicensed. Reference only. Do not claim they can be redistributed. Logos are trademarked even where the SVG is PD-textlogo.
- PCI cards in this project face the opposite way from ISA cards (component side away from the CPU). Do not copy the SpeedStar VLB outline.

## Source list

TRW card 6849; oerg866, yargoro, Douglar and vgamuseum.ru photos; Micro House layout; S3 Trio64V+ datasheet July 1995; PCI Local Bus Spec 2.1; FCC ID FTUPCI765TV; DOS Days; 86Box ROM; Diamond 1999 online guide (index only); Commons Diamond and S3 SVGs. Full registry in `sources.md`.
