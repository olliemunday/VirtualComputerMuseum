# Inventory: Diamond Stealth64 Video 2001 PCI

Pinned board for modelling: **FAB# 22030093-003**, FCC ID **FTUPCI765TV**, BIOS sticker / ROM **Stealth64 Video 2001 Vers. 1.06** (03/14/96). Model **2 MB** by filling the two empty SOJ-40 sockets on that board (DOS Days: 2121XL is 1 MB expandable to 2 MB, 2201XL is 2 MB pre-installed, "identical aside from the onboard memory"). Do not texture from fab -002 or -004 without checking silk differences (CE mark, Rev sticker, soldered vs socketed DRAM).

Photos are reference only. No image here is cleared for redistribution.

## Items

### Pinned revision (exact)

- **id:** oerg-f
  - category: reference photo
  - path: `reference/images/oerg866-rev003-front.jpg` (3628x2918, Eric Voirin / oerg866, TRW, 2024-04-27)
  - shows: component side, bracket left. BIOS sticker "Stealth64 Video 2001 Series V1.06". S3 86C765 Trio64V+ date 9640. Two SEC KM416C254BJ 256Kx16 soldered, two empty SOJ sockets. Blue DE-15, black 3.5 mm jack J20, feature connector J13, LPB header, MPEG connector J7, FCC ID FTUPCI765TV, © 1995, CE mark. Right-edge silk reads REV D above the Diamond block.
  - quality: high, slight perspective, even light
  - variant: exact (BIOS 1.06 + fab -003). Population is 1 MB; sockets are the expansion sites.
  - licence: no licence stated on TRW. Reference only. Do not redistribute.
  - areas: component side, silk, connectors, 1 MB population, BIOS sticker

- **id:** oerg-b
  - category: reference photo
  - path: `reference/images/oerg866-rev003-back.jpg` (3789x2961)
  - shows: solder side. Etch "FAB# 22030093-003". Gold fingers, 5 V key notch, bracket screws, 94V-0.
  - quality: high, slight glare
  - variant: exact
  - licence: same as oerg-f
  - areas: solder side, fab number, finger pattern

### Close (same product, different fab etch)

- **id:** yargoro-f / yargoro-b
  - paths: `reference/images/yargoro-front.jpg` (3195x2554), `yargoro-back.jpg` (3276x2431)
  - shows: 2 MB, four soldered IBM "256KX16 DRAM 2CE 5V FP SS0G" (no sockets). BIOS sticker V1.03. DE-15 marked "I/O INTERCONNECT 95044". Back etch FAB# 22030093-004, date 0896U, 94V-0, DMS sticker.
  - quality: high, nearly square-on
  - variant: close (fab -004, BIOS 1.03, soldered 2 MB)
  - licence: TRW, no licence stated. Reference only.
  - areas: what a filled 2 MB DRAM row looks like; connector brand

- **id:** douglar-f / douglar-b
  - paths: `reference/images/douglar-rev004-front.jpg` (3315x2682), `douglar-rev004-back.jpg` (3399x2718)
  - shows: fab -004, four IBM 256Kx16, Rev G sticker, windowed EPROM (no Diamond BIOS sticker), Altron VGA shell. Back FAB# 22030093-004, 1196II.
  - quality: high, carpet background
  - variant: close
  - licence: TRW, no licence stated. Reference only.
  - areas: 2 MB population, crystal, clock chip

- **id:** vga-f / vga-b
  - paths: `reference/images/vgamuseum-front.jpg` (2952x2420), `vgamuseum-back.jpg` (2932x2400). Canon EOS 550D, 2012, via vgamuseum.ru / TRW.
  - shows: most orthogonal studio shot. BIOS V1.03, two SEC chips + two sockets, silk "Assy Rev". Back FAB# 22030093-002, "ASSEMBLED IN HONG KONG", date IH0296.
  - quality: high, white background, small keystone
  - variant: close (fab -002). Used only to estimate scale.
  - licence: TRW / vgamuseum.ru, no licence stated. Reference only.
  - areas: scale, both sides of an earlier fab

- **id:** vga-side
  - path: `reference/images/vgamuseum-side.jpg` (4604x2840)
  - shows: bracket face, DE-15, 3.5 mm jack, yellow "VGA" sticker, and an MVP 1100 daughterboard covering the GPU.
  - quality: good 3/4, but the daughterboard hides the base card
  - variant: close, plus an out-of-scope module
  - licence: same as vga-f
  - areas: bracket, connector projection. Do not model the daughterboard.

- **id:** vga-mvp
  - path: `reference/images/vgamuseum-mvp.jpg`
  - shows: base card with MVP 1100 installed
  - variant: close + optional module
  - licence: same
  - areas: keep only to show the MPEG connector can take a daughterboard. Not a modelling view.

### Drawings

- **id:** mh-svg
  - path: `reference/images/microhouse-layout.svg` (also `microhouse-layout.png`)
  - shows: schematic top view. CN1 VGA, CN2 feature, CN3 LPB, CN4 small header, J1 audio, VPU, BIOS, DRAM area, PCI fingers, code V2092.
  - quality: clean vector, **not dimensioned, not to scale** (canvas 76.45 x 61.40 mm; the card is about 135 mm long)
  - variant: close (series layout, not a fab revision)
  - licence: Micro House diagram hosted by TRW (documentation 52092). Reference only.
  - areas: connector names

- **id:** mh-pdf
  - path: `reference/extracted/mtl-jumper-manual.pdf`
  - shows: same diagram plus a jumper table that does not identify DRAM. Calls the card a "video capture card".
  - variant: close
  - licence: TRW / Micro House. Reference only.

- **id:** pci21
  - path: `reference/extracted/pci-local-bus-spec-2.1.pdf` and renders `reference/images/pci21-fig5-1-175.png`, `pci21-fig5-8-182.png`, `pci21-fig5-12-185.png`, `pci21-fig5-24-193.png`, `pci21-fig5-30-196.png`
  - shows: PCI 2.1 chapter 5. Raw-card maximums, ISA bracket, 5 V edge, contact geometry, component-height limits.
  - quality: vector figures, readable
  - variant: standard, not this PCB's cut outline
  - licence: Copyright 1992, 1993, 1995 PCI-SIG. Reference only. Do not redistribute.
  - areas: bracket, fingers, thickness, keepouts

- **id:** s3-pqfp
  - path: `reference/extracted/trio64vplus-datasheet.pdf` p.15, render `reference/images/s3-pqfp-p15-015.png`
  - shows: 208-pin PQFP figure 2-1. Also table 7-1: 2 MB = four 256Kx16 (or eight 256Kx8).
  - quality: scan, dimensions legible
  - variant: exact chip, not the board
  - licence: Copyright 1995 S3 Incorporated. Reference only.
  - areas: GPU body, height, pin pitch

### Identity and logos

- **id:** rom
  - path: `external-sources/86boxroms/video/s3/Diamond Stealth64 Video 2001 (S3 Trio64V+ PCI).bin`
  - shows: "Stealth64 Video 2001 Vers. 1.06", 03/14/96, "S3 Incorporated. Trio64V+"
  - variant: exact BIOS string
  - licence: 86Box ROM set. Used to identify the board, not as artwork.

- **id:** logo-diamond
  - path: `reference/logos/diamond-multimedia-logo.svg`
  - shows: horizontal "DIAMOND Multimedia" wordmark traced in 2010
  - variant: different from the 1995 silk (boxed DIAMOND with a diamond counter, MULTIMEDIA set vertically)
  - licence: Commons PD-textlogo. Trademarked. Not a licence to use the mark outside this reference set.

- **id:** logo-s3
  - path: `reference/logos/s3-graphics-logo-old.svg`
  - shows: S3 mark used 1989 to the mid-1990s. Matches the print on the Trio64V+.
  - variant: exact era for the chip logo
  - licence: Commons PD-textlogo. Trademarked.

- **id:** logo-stealth
  - SVG of the card's STEALTH64 VIDEO 2001 silk / BIOS badge: **not found**. Tried Commons category Diamond Multimedia PCI video cards, Commons search, Brandsoftheworld and Vectorseek search hits (pages not opened). The lettering is silk and a sticker, not a separate badge.

## Dimensions

Verified = yes only when at least two sources agree. "Spec" means the PCI 2.1 figure, which is a standard maximum or a standard feature, not a measurement of this PCB. Estimates are from `vgamuseum-front.jpg` (fab -002), scale = 24.0 px per 1.27 mm finger pitch = 18.90 px/mm. That scale was not repeated on a second photo. Uncertainty about ±4% plus edge-pick error, so outline figures are ±5 mm.

| measurement | value | unit | source id(s) | verified |
|---|---|---|---|---|
| PCB length, bracket-end edge to far edge | 135 estimated | mm | vga-f finger-pitch scale (2551 px / 18.90) | no |
| PCB height, top edge to bottom of finger tab | 97 estimated | mm | vga-f (top y≈149, finger bottom y≈1990) | no |
| PCB thickness | 1.57 ± 0.20 | mm | pci21 fig 5-1 (0.062 ± 0.008 in). Not measured on this card. | no |
| This card vs PCI short-card maximum length | shorter than 174.63 | mm | pci21 fig 5-1 maximum; photo shows a short card well under that | yes (it is under the max; the actual length is not) |
| PCI raw-card maximum height | 106.68 | mm | pci21 fig 5-1 (4.200 in). This PCB does not use the full height; the bracket rises above it. | yes (as a maximum) |
| PCI short-card maximum length | 174.63 | mm | pci21 fig 5-1 (6.875 in) | yes (as a maximum) |
| PCI long-card maximum length | 312 | mm | pci21 fig 5-1 (12.283 in). This card is not a long card. | yes (as a maximum) |
| Outside of bracket to 5 V key (datum A) | 106.25 ± 0.50 | mm | pci21 fig 5-8 (4.183 ± 0.020 in) | no (single spec figure; Wikipedia cites 104.41 mm from the backplate, a different wording) |
| Key-region figure on the raw card | 104.47 | mm | pci21 fig 5-1 (4.113 in), datum not the same as fig 5-8 | no |
| End of card to inside of bracket | 1.02 | mm | pci21 fig 5-8 (0.040 in) | no |
| Bracket overall height | 120.02 | mm | pci21 fig 5-12 (4.725 in). Wikipedia table agrees. | yes |
| Bracket width | 18.42 | mm | pci21 fig 5-12 (0.725 in). One reading of the figure. | no |
| Bracket stock | 0.86 | mm | pci21 fig 5-12, 0.034 in (20 ga) CRS, zinc plate | no |
| Component-side max height above PCB | 14.48 | mm | pci21 §5.2 (0.570 in) | no |
| Solder-side max height | 2.67 | mm | pci21 §5.2 (0.105 in) | no |
| Finger pitch | 1.27 | mm | pci21 fig 5-24 (0.050 in). Used as the photo scale. | yes (spec; the photo pitch was not checked on a second image) |
| Finger / contact width | 0.508 ± 0.025 and also 0.927 ± 0.025 | mm | pci21 fig 5-30 (0.508) and fig 5-24 (0.927 / 0.0365 in). Conflict. See review R3. | no |
| Contact-area stack | 6.35, 9.52, 12.07 | mm | pci21 fig 5-30, each ±0.13 | no |
| 5 V key | one notch, pins 50-51, bracket-far side of the finger row | — | pci21 fig 5-24; photos show 11 fingers after the notch (B52-B62) | yes |
| Trio64V+ body | 28.0 ± 0.10 | mm | s3-pqfp fig 2-1 | no (one datasheet) |
| Trio64V+ pin-tip outline | 30.60 ± 0.30 | mm | s3-pqfp fig 2-1 | no |
| Trio64V+ height | 3.80 ± 0.10 | mm | s3-pqfp fig 2-1 side view | no |
| Trio64V+ lead pitch | 0.50 ± 0.10 | mm | s3-pqfp fig 2-1 | no |
| 2 MB memory | 4 x 256K x 16 | — | s3-ds table 7-1; yargoro/douglar chips marked 256Kx16; oerg sockets are the other two sites | yes |
| SOJ-40 body size | not taken from a datasheet | — | Samsung KM416C254 PDF was not obtained. Do not invent JEDEC numbers. | no |
| DE-15 / jack / DIP-28 / crystal heights | not measured | — | No bare-card side photo. Side view is the MVP-equipped card. | no |

## What the pinned card has (from oerg-f / oerg-b)

- Full-height ISA-style PCI bracket, one DE-15, one 3.5 mm jack below it (J20). No RCA, no S-Video on the base card.
- 5 V 32-bit PCI edge, one key notch.
- S3 86C765 PQFP-208, no heatsink on the photographed 1.06 board.
- DRAM: two soldered SOJ-40 plus two sockets. 2 MB model fills the sockets with 256Kx16 parts (same sites as the four soldered chips on fab -004).
- DIP-28 BIOS, sticker "Stealth64 Video 2001 Series / V1.06". Some other boards have a windowed EPROM instead of the sticker.
- 2x13 feature connector, LPB header under it, MPEG connector J7 (2x8-ish, silk "MPEG CONNECTOR"), small header by the GPU (RP8 row).
- Green solder mask, white silk, gold fingers, tin/nickel bracket, blue VGA shell, black jack.
- Silkscreen: STEALTH64 VIDEO 2001, DIAMOND MULTIMEDIA block, FCC ID:FTUPCI765TV, © 1995.
