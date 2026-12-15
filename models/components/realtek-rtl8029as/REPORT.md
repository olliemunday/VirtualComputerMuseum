# 3D Gather Report: OVISLINK LE-8029AS REV:3.0
Target fidelity: game-ready | Scope: both PCB faces, PCI edge, bracket/connectors, visible components and silk | Intended use: Computeum museum exhibit / 3d-web | Date: 2026-11-24 | Round 2

## Confidence: 72/100 — Good, minor gaps
The pinned board has unusually strong exact-revision photographic coverage plus a card-specific placement illustration, controller datasheet, and a revision-3 settings sheet. A game-ready visual model is supportable, but card dimensions have only one untraceable reported measurement, the drawing's declared scale conflicts with it, and the brief incorrectly calls this PCI board an ISA card. These issues limit mechanical confidence; no model has been made.

### Score breakdown
| Criterion | Score | Max | Reason; caps applied |
|---|---:|---:|---|
| Dimensional data | 14 | 25 | 132.8×70.1 mm reported measured in brief, but no method or independent cross-check; thickness/bracket dimensions absent. |
| Orthographic / technical drawings | 12 | 20 | Card-specific top layout drawing plus card setting sheet and PCI mechanical standard; no exact dimensioned orthographic/side drawing, scale disputed. |
| Reference photo coverage | 18 | 20 | Eight high-resolution exact-model photos cover populated/solder faces, bracket and multiple angles; two underside shots are a second physical unit. |
| Detail & small-feature evidence | 9 | 10 | Clear chip, socket, connector, silk, LEDs, solder/trace detail; some markings/components obscure; isolated vector wordmark not found. |
| Materials, colours & textures | 6 | 10 | Green PCB, metal bracket, gold fingers and plastics visible; no calibrated colour/material specification. |
| Mechanical / articulation | 5 | 5 | N/A: fixed expansion card. |
| Source reliability & variant match | 8 | 10 | Exact pinned board, primary Realtek datasheet, card-specific Rev 3.0 sheet and PCI standard; manual calls it LE-8029R and dimensions unresolved. |
| **Total** | **72** | **100** | No rubric cap applies. |

## What we have
- Exact OVISLINK LE-8029AS REV:3.0 Taiwan board evidence, c. 1997–1999 per pinned brief/catalog context. Board is PCI, 10 Mbps, RJ-45 + BNC, no AUI; source page identifies RTL8029AS and 28-pin socket.
- Eight own-board photos: high-resolution front/back, obliques and bracket close-ups. Back photos show two same-model units (barcodes 29080321053 and 29090306960); use one canonical unit and avoid merging incidental component differences.
- TRW SVG placement illustration (CC BY-SA 4.0) and exact Rev 3.0 settings sheet. The latter gives jumper/port/LED interpretation and calls the card LE-8029R Rev 3.0.
- Realtek datasheet specifies a 100-pin QFP, 14×20 mm package body, 0.5 mm lead pitch. PCI 2.1 mechanical specification supplies standard connector/bracket context.
- Reported PCB measurements: 132.8×70.1 mm, marked measured in the pinned brief, but primary measurement record is unavailable. Drawing metadata says 86.109×57.860 mm page size and is not accepted as a validated physical scale.
- Visual material cues: green soldermask, metallic PCI fingers, silver metal bracket, black sockets/packages, white silk, mixed through-hole and SMD parts. Mechanics are N/A.

## What's missing (ranked by impact)
1. Traceable independent board dimensions and thickness; the drawing's embedded page extent conflicts with the reported physical outline and cannot be treated as a dimensioned drawing.
2. Brief scope typo: ISA is incompatible with the pinned board, PCI fingers and exact catalog/manual evidence. This is not an uncertain variant; the board is PCI. Correct scope must be followed before any later modeling.
3. Card-specific orthographic bracket/edge dimensions, including metal profile, mounting ear, connector cutouts, board hole positions and finger/key geometry.
4. Calibrated material/colour data and a standalone period-correct OvisLink logo vector. No exact board FCC ID or external exact-board forum/wiki photo source was located; neither absence invalidates photographed identity.

## How to raise the score
1. Measure the physical card and bracket with calipers, record measurement datum/method, and cross-check with PCI 2.1 drawing. Estimated gain +8–12; would resolve overall scale and component layout scale.
2. Locate or create a dimensioned orthographic drawing from a verified scan/measurement of this exact REV:3.0 board. Estimated gain +5–8.
3. Capture calibrated close-ups and edge/thickness views, including both connector and bracket profile. Estimated gain +2–4.
4. Find an isolated era-appropriate OvisLink vector or high-quality logo source and record rights. Estimated gain +1–2.

## Conflicts & caveats
- **Major:** brief opening sentence calls this 10 Mbps ISA, while pinned board photos show PCI edge fingers and both the exact The Retro Web entry and card setting sheet specify 32-bit PCI. Do not broaden to ISA or substitute an ISA NIC; use the pinned PCI board.
- **Major:** brief's measured 132.8×70.1 mm conflicts with SVG declared 86.109×57.860 mm page size. SVG's viewbox/page metadata may not map to physical outline. Keep reported values provisional pending physical remeasurement; do not scale the SVG directly.
- Manual title is LE-8029R Rev 3.0 while catalog title is LE-8029AS Rev 3.0; same card drawing/ports/revision make it useful but it is a naming inconsistency.
- No FCC ID is visible on provided board photos or identified by search. FCC database absence is not proof of non-certification; use vendor and PCB revision as identity anchors.
- TRW image 1 is credited CC BY-SA 4.0; datasheet/specification/manual remain copyrighted or have no explicit redistribution licence. Reference use only. Brand marks are trademarks; logo SVG not found.
- FCC search found unrelated OvisLink wireless grant; excluded. Vogons/Vintage-Computer searches did not yield exact-board photographic evidence. No Wikimedia files used.

## Source list
P1–P8 local exact-board photos; D1 The Retro Web layout SVG; W1 The Retro Web exact card record and saved HTML; D2 Realtek RTL8029AS datasheet; D3 The Retro Web MTL Rev 3.0 setting sheet; D4 PCI Local Bus Specification 2.1; F1–F2 FCC searches; V1–V9 forum/catalog/technical references and explicit variant exclusions; L1 logo search. Full URLs, statuses, licensing, queries and reasons are in `sources.md`.
