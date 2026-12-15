# 3D Gather Report: CNET CN10EBT/VL (AMD PCnet-32 VLB Ethernet card)
Target fidelity: game-ready | Scope: both PCB sides, VLB/ISA edge, bracket, ports and visible components | Intended use: Computeum museum exhibit in `3d-web` | Date: 2026-11-24 | Round 2

## Confidence: 29/100 — Not feasible

The CNET CN10EBT/VL is the best documented exact VLB candidate found: The Retro Web identifies it as a 32-bit VLB UTP/BNC Ethernet card with AMD Am79C965 PCnet-32 and provides a Micro House layout. The evidence is insufficient for a game-ready physical reconstruction because no high-resolution photographs, dimensions or revision-specific component placement were found. A major target conflict remains: AMD calls Am79C960 an ISA controller; the VLB PCnet-32 device is Am79C965.

### Score breakdown

| Criterion | Score | Max | Reason |
|---|---:|---:|---|
| Dimensional data | 0 | 25 | No CNET-specific overall or component dimensions; only shared VLB/ISA geometry from the project reference. |
| Orthographic / technical drawings | 8 | 20 | One useful Micro House vector layout exists, but it is not a dimensioned orthographic drawing and has no sections. |
| Reference photo coverage | 0 | 20 | No exact high-resolution component-side, solder-side, side or 3/4 photos found. |
| Detail & small-feature evidence | 5 | 10 | Port labels, LEDs and outline are documented; component values, magnetics, crystal, EEPROM and jumper details are absent. |
| Materials, colours & textures | 2 | 10 | Generic green PCB and metal bracket can be assumed from the class of card, but no board-specific photos or finish evidence exist. |
| Mechanical / articulation | 5 | 5 | No moving parts in scope; full marks. |
| Source reliability & variant match | 9 | 10 | Exact CNET model record and matching layout/manual, plus AMD family documentation; PCB revision and year are unverified. |
| **Raw total** | **29** | **100** | — |

**Caps applied:** No dimensions at all → maximum 40; no dimensioned orthographic/technical drawing and fewer than four distinct-angle photos → maximum 35; variant/revision not fully verified → maximum 60; scope areas with zero evidence → maximum 70. The lowest applicable cap is 35, so the final score remains 29.

## What we have

- Pinned board identity: CNET Technology, Inc. CN10EBT/VL (UTP & BNC), catalogued as 32-bit VLB with AMD Am79C965 PCnet-32.
- Interface evidence: CN1 AUI/DB-15, CN2 UTP/RJ-45, BNC/10BASE2 according to the model record, two diagnostic LEDs, no boot ROM.
- Layout evidence: Micro House vector outline and labels N1415/N1415A, CN1/CN2 and LEDS1&2.
- Controller evidence: AMD Am79C965 PCnet-32 datasheet; 160-pin PQFP, VLB interface, EEPROM, AUI and 10BASE-T functions.
- Shared mechanical evidence: VLB tab, key notch, ISA 8-bit tab/fingers and bracket measurements in the Diamond SpeedStar PRO VLB project notes.

## What's missing

1. Two-sided high-resolution photographs of the exact CNET board, including a side view.
2. CNET-specific PCB length, height, thickness, bracket and connector/component placement measurements.
3. PCB revision, manufacturing year and complete silk/component inventory; current evidence only shows partial layout labels.
4. Resolution of the requested Am79C960 identity versus the VLB Am79C965 silicon actually documented by AMD and The Retro Web.

## How to raise the score

1. Obtain straight-on component and solder-side photos of a CN10EBT/VL specimen, plus one edge-on thickness and one bracket/connector close-up; expected gain +25–35.
2. Measure the photographed board and key component envelopes against the shared VLB/ISA datum; expected gain +15–20.
3. Find the AMD PCnet-32-KT hardware manual or FCC/retailer scan with board photographs and revision markings; expected gain +10–20.
4. Confirm whether the museum wants the documented Am79C965 VLB board or an ISA Am79C960 board; expected gain +5–10 in variant confidence.

## Conflicts & caveats

- **Major identity conflict:** the brief names Am79C960, but AMD documentation defines Am79C960 as PCnet-ISA. AMD’s VLB PCnet-32 is Am79C965. The pinned board therefore matches the bus and PCnet-32 intent, but not the literal chip number.
- **Major interface conflict:** The Retro Web model title/record says UTP & BNC, while its one-page manual labels CN1 as an AUI/DB-15 transceiver and CN2 as UTP. The actual connector population cannot be selected confidently without a board photograph.
- The Retro Web page is a database record and includes a disclaimer that its information may be incorrect; the matching Micro House layout improves confidence but does not prove a physical specimen’s revision.
- The AMD direct PDF host failed with an HTTP/2 internal error and then timed out on one corrected HTTP/1.1 retry. The equivalent Am79C965 preliminary datasheet was downloaded from The Retro Web.
- No FCC filing tied to CN10EBT/VL was found. A CNET CN100TX FCC test report was rejected as a different PCI-era variant.
- The project VLB/ISA geometry is reused as instructed, but card length, component layout and board thickness are not transferred from the Diamond card.
- No board photographs were found, so textures and component placement would be guesswork. This is below the threshold for starting a game-ready model.

## Source list

See `sources.md` for the full registry, query log, statuses, licence notes and downloaded asset paths. Primary used sources: S01–S04 and S11; contextual sources: S08–S10 and S15–S19.
