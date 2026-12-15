# Review: Diamond Monster 3D (Voodoo 1, 4 MB)

Reviewed 2026-11-24 against `brief.md`, `inventory.md`, `REPORT.md`, and the downloaded images and drawings. Score left at 66/100. The review did not find a new conflict that raises or lowers confidence beyond what round 2 already scored.

Pinned modelling target: 1997 retail, FCC ID FTUPCI2184M, PCB 22150002-002, assembly 23150002-402, unheatsinked, blue HD-15, FBI 500-0003-03, TMU 500-0004-02, ICS5342, eight 40-pin SOJ, no SLI header.

## Findings

### R1 — major — PCB length and height are not known
- Conflict: PCI Fig 5-1 gives maximums (174.63 × 106.68 mm), not this board. A round-2 scale of `trw-stephan-a.jpg` from the SOJ body did not converge (E-scale and D-scale disagreed; implied length exceeded 174.63 mm) and was discarded.
- Sources: S24, S25, S02, S39.
- Options: (a) treat 174.63 × 106.68 as the card size; (b) leave scale unset and derive it later from the ICS5342 body and SOJ E on two flat photos, only if they agree; (c) measure a physical card.
- Recommended: (b). Do not treat the short-card maximum as the measured length. Do not use the discarded scale.

### R2 — major — two PCB assemblies under one FCC ID
- Conflict: 1996 Rev B is 22150000-002 / 23150000-402, black Action jacks, FBI 500-0001-02 (S02, S03). 1997 boards are 22150002-002 / 23150002-402, blue jacks, FBI 500-0003-03 (S08, S11, S14, S18). TRW's alias line lists only the early numbers.
- Sources: S01, S02, S03, S08, S11, S14, S18.
- Options: (a) model Rev B; (b) model the 1997 assembly; (c) mix the flattest Rev B scan with 1997 chips.
- Recommended: (b). Use Lanzet Rev A (I01) for the populated component side and Fritz/E5150 (I04–I06) for the later-P/N solder side. Do not copy black jacks or the 500-0001-02 mark.

### R3 — major — FBI and TMU body size unknown
- Conflict: Pin count is QFP240 (FBI) and QFP208 (TMU). No 3dfx outline. A 28×28 mm QFP208 example (S43) is a different part's package.
- Sources: S40, S41, S42, S27, S43.
- Options: (a) import a generic 28 mm or 32 mm QFP as fact; (b) scale the chip bodies from the photographs once R1 has a scale, and keep height estimated under the 14.48 mm PCI limit.
- Recommended: (b). State the height as estimated.

### R4 — major — published textures vs licence
- Conflict: Intended use is a public museum exhibit. TRW and Falconfly photos have no licence. Lanzet is GFDL-1.2+ (attribution and licence text required). Bloodshedder is CC BY-SA 2.5. Fritz is CC0. None of these notes authorise redistribution beyond the stated licence.
- Sources: S02–S10, S11, S12, S14, S18.
- Options: (a) texture the model from the best TRW scans; (b) derive geometry from all photos, and use only CC0 Fritz plus attributed GFDL/CC-BY-SA images if a texture is published.
- Recommended: (b). TRW and Falconfly stay private reference.

### R5 — minor — Rev A solder side not photographed
- Conflict: The iconic component photo is Rev A. Solder-side photos of the same P/N are Rev D and Rev E.
- Sources: S11, S06, S09, S15.
- Options: (a) wait for a Rev A back; (b) use the Rev E solder side and note silk stamps (T5 vs T2) may differ.
- Recommended: (b).

### R6 — minor — 5 V key numbers do not share a datum
- Conflict: Wikipedia says the 5 V notch is 104.41 mm from the backplate at pins 50–51. Fig 5-1 shows 104.47 mm (4.113 in) on a raw-card callout that may not be measured from the backplate.
- Sources: S24 Fig 5-1, S25.
- Options: (a) pick 104.41; (b) pick 104.47; (c) use pin positions 50–51 from Wikipedia and the Fig 5-1 drawing for the raw-card callouts, and not equate the two numbers.
- Recommended: (c). Photos confirm one key in the inner finger group, which is the 5 V key, not the 3.3 V key near the bracket.

### R7 — minor — heatsinks and RAM vendor
- Conflict: Some Rev B and Rev D cards have pin-fin heatsinks. RAM is EtronTech, ISSI, G-Link, or Mosel depending on the board. Footprint is the same 40-pin SOJ.
- Sources: I01, I06, I07, I08, S39.
- Options: (a) heatsinks on, any RAM; (b) no heatsink, EtronTech EM614163A-50, SOJ outline from S39.
- Recommended: (b), matching the Lanzet Rev A card.

### R8 — minor — logos do not match the printing
- Conflict: `3dfx-logo.svg` is the 2000 wordmark. `diamond-multimedia-logo.svg` is not the boxed 1997 silk. The 1996 starburst is a raster fan redraw. Monster 3D SVG was not found.
- Sources: S30, S31, S32, S46, I01, I05.
- Options: (a) place the SVGs on the card; (b) trace the silk and chip print from I01 and I04, and set the sticker text from I05 ("MONSTER 3D PCI 4MB").
- Recommended: (b). Trademarks remain. Do not treat the SVGs as cleared for the exhibit.

### R9 — minor — edited cable photo
- Conflict: `bloodshedder-monster3d-passthrough.jpg` was cropped and brightened in 2023–24.
- Sources: S12.
- Options: (a) scale from it; (b) use it only for cable routing and jack assignment.
- Recommended: (b).

### R10 — minor — no SLI header
- Conflict: The brief allows an SLI header if present. None of the component or solder photos show a header on the top edge.
- Sources: I01, I04, I06, I08.
- Options: (a) add a header; (b) omit it.
- Recommended: (b).

## Unverified values the model will depend on
- PCB length and height (R1).
- FBI and TMU body and height (R3).
- Bracket thickness 0.034 in, one source (S24 Fig 5-12 note).
- Component heights other than the PLCC (4.20–4.57 mm) and the SOJ (max 3.66 mm).
- HD-15 body depth, not drawn in the gathered set. The bracket photo (I07) shows the shells but has no scale.
