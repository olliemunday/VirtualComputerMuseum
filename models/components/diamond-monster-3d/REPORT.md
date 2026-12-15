# 3D Gather Report: Diamond Monster 3D (Voodoo 1, 4 MB)

Target fidelity: game-ready | Scope: both PCB sides, PCI fingers, bracket, both VGA connectors and visible pass-through, FBI, TMU, RAM, RAMDAC, crystal, SLI header if present, silk | Intended use: Computeum museum exhibit, real-world millimetres | Date: 2026-11-24 | Round 2

## Confidence: 66/100 — Workable with assumptions

Previous: 61, change: +5. Round 2 added the SOJ outline, a verified bracket height, and FBI/TMU pin counts. It did not find a measured PCB length, a side photo, or package-body drawings for the 3dfx chips. Review did not change this number: the conflicts were already in the score.

The 1997 retail card is identified and photographed on both sides. The PCI interface comes from the specification. A game-ready model can be blocked out from the photos, but overall length and the big-chip bodies still have to be scaled rather than taken from a drawing.

### Score breakdown

| Criterion | Score | Max | Reason |
|---|---|---|---|
| Dimensional data | 15 | 25 | PCI envelope and bracket height cross-checked. SOJ outline in hand. This PCB's length and height are still unmeasured. FBI/TMU body size missing. |
| Orthographic / technical drawings | 9 | 20 | PCI Fig 5-1 / 5-12 / 5-19 plus the SOJ and PLCC outlines. No drawing of this artwork. |
| Reference photo coverage | 15 | 20 | Both sides, bracket face, 3/4, cable. No true edge profile. Rev A has no solder-side photo. |
| Detail & small-feature evidence | 7 | 10 | Silk, jacks, crystal, stickers, pin counts. On-card marks have no matching SVG. |
| Materials, colours & textures | 6 | 10 | Green mask, gold fingers, black packages, blue jacks, zinc-plate bracket note. No colour code. |
| Mechanical / articulation | 5 | 5 | N/A. A card does not articulate. The pass-through cable is a separate lead, not a joint. |
| Source reliability & variant match | 9 | 10 | FCC ID, Diamond spec, and photos agree. 1997 assembly pinned. Pin counts have a second source for the FBI only. |
| **Total** | **66** | **100** | |

Caps: none applied. Dimensions exist (so not the 40 cap). PCI drawings plus more than four photo angles exist (so not the 35 cap). Variant is pinned (so not the 60 cap). Component standing heights are thin but not a zero-evidence region large enough to invoke the 70 cap by itself; the score is already under 70.

## What we have

- Identity: Diamond Monster 3D, FCC ID FTUPCI2184M, grant 26 Aug 1996, 4 MB EDO split 2+2, PCI 2.x, analog pass-through, no 2D VGA chip.
- Pinned PCB: 22150002-002 / 23150002-402, © 1997, Rev A or Rev E as the unheatsinked retail look. FBI 500-0003-03, TMU 500-0004-02, ICS5342 68-pin PLCC, 14.31818 MHz crystal, eight 40-pin SOJ, two HD-15 on a full-height bracket.
- Photos: Lanzet Rev A component; E5150 and deksor both sides of the later P/N; Fritzchens Fritz 9805-pixel stripped pair of a Rev E; bracket face; pass-through cable.
- PCI mechanical standard, Rev 2.2 Chapter 5, plus Wikipedia's table of the same envelope and a 120.02 mm bracket height.
- ICS5342 package outline (body about 24.2 mm square, height 4.2–4.6 mm).
- Early 1996 Rev B (23150000-402, black jacks, FBI 500-0001-02) photographed and set aside.

## What's missing (ranked by impact)

1. Measured length and height of this PCB. The 174.63 × 106.68 figures are maximums. A SOJ-body scale on the Rev B scan did not converge (width and length scales disagreed, and the implied length exceeded the short-card maximum), so it was discarded.
2. FBI (QFP240) and TMU (QFP208) body size and height. Pin counts are known. No 3dfx package drawing. A generic 28 mm QFP208 was rejected.
3. Side / edge photograph of a populated card. Printables returned 403; VGA Museum returned 401. Not retried with a spoofed agent.
4. SVG of the marks actually printed on the card. Monster 3D SVG not found (Commons, Simple Icons, Diamond archive, web search). The 3dfx SVG on file is the 2000 wordmark. The Diamond SVG is not the boxed 1997 silk.

## How to raise the score

1. Measure a real card, or homography-scale two flat photos from the ICS5342 body (24.13–24.33 mm) and the SOJ E dimension (10.16 mm) until they agree. Estimated gain +6, projected ~72. Needs care; a naive scale already failed.
2. A 3dfx or assembly drawing for the QFP240 / QFP208 bodies. Estimated gain +3, projected ~75.
3. One side-on photo of a populated 1997 board. Estimated gain +3. A manual download of the Printables armor page (403) might help if it states a size.

## Conflicts & caveats

- Two assemblies share the FCC ID. 1996 Rev B is 22150000-002 / 23150000-402 with black Action jacks and FBI 500-0001-02. 1997 boards are 22150002-002 / 23150002-402 with blue jacks and FBI 500-0003-03. TRW's "also known as" line lists only the early numbers. Model the 1997 assembly.
- Rev A (Lanzet) has no solder-side photo. Solder-side evidence is Rev D and Rev E of the same P/N. Treat silk differences between A and E as minor unless a Rev A back appears.
- Heatsinks appear on some Rev B and Rev D cards and not on Rev A/E. Do not add them to the pinned unheatsinked model.
- RAM vendor changes (EtronTech, ISSI, G-Link, Mosel). Footprint is the same 40-pin SOJ. Pick EtronTech for a Rev A look or ISSI for the E5150 Rev E; do not invent a third arrangement.
- No SLI header is visible on the top edge of any photographed Monster 3D. Do not add one.
- 5 V key: Wikipedia says 104.41 mm from the backplate at pins 50–51. Fig 5-1's 104.47 mm callout may be a different datum. Not resolved.
- Logos: SVG of the later 3dfx wordmark and a Diamond wordmark were found. Neither matches the 1997 printing. 1996 starburst is a raster from a fandom wiki. Monster 3D SVG not found after Commons, Simple Icons, the Diamond archive, and a second web search.
- Downloads that failed and were not retried with a spoofed agent: DOS Days (empty), thandor.net (empty), printables.com (403), vgamuseum.info (401). FCC internal photos are not on fccid.io.
- No image in `reference/` is cleared for redistribution.

## Source list

S01 TRW card page; S02–S10 TRW photos; S11–S15 Wikimedia photos; S18 Falconfly ID; S19 FCC grant; S20 Diamond spec mirror; S24 PCI 2.2; S25 Wikipedia PCI dimensions; S26 ICS5342 datasheet; S30–S32 logo files. Full registry in `sources.md`.
