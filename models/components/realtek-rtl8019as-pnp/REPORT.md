# 3D Gather Report: Realtek RTL8019AS ISA Ethernet card (NE2000 PnP)
Target fidelity: game-ready | Scope: both PCB faces, ISA 16-bit edge fingers and bracket, network connectors and visible components/silk | Intended use: Computeum museum exhibit in 3d-web | Date: 2026-11-24 | Round 2

## Confidence: 15/100 — Poor, blocked
The ISA RTL8019AS target class is clear, but no exact photographed board could be pinned and no physical card evidence or dimensions were obtained. The bus remains ISA as specified; the PCI RTL8029AS is not a substitute. Do not begin modeling until a specific card is evidenced.

### Score breakdown (caps applied)
| Criterion | Score | Max | Reason; caps applied |
|---|---:|---:|---|
| Dimensional data | 0 | 25 | No board measurements or verified chip-package dimensions. No dimensions => total cap 40. |
| Orthographic / technical drawings | 0 | 20 | No exact-board drawing; generic ISA interface note is not a board drawing. |
| Reference photo coverage | 0 | 20 | No qualifying photos of a pinned board. No drawings and fewer than four distinct-angle photos => total cap 35. |
| Detail & small-feature evidence | 0 | 10 | No exact-board photos or datasheet. |
| Materials, colours & textures | 0 | 10 | No exact-board photos; no material or colour claims. |
| Mechanical / articulation | 5 | 5 | N/A: fixed expansion card. |
| Source reliability & variant match | 10 | 10 | Target bus/controller/emulator device are explicit in the brief; physical variant remains unpinned. |
| **Raw total** | **15** | **100** | **15/100 final.** Dimensional cap 40, photo/drawing cap 35, variant-unclear cap 60, zero-evidence scope cap 70; lowest applicable cap is 35 and does not raise the raw total. |

## What we have
- Project target: ISA, Realtek RTL8019AS, NE2000-compatible PnP, 86Box device `ne2kpnp`.
- The sibling Diamond SpeedStar note is usable only for generic ISA finger and bracket conventions, not this card's length or layout.
- Research attempted The Retro Web, FCC filings, datasheet sources, Vogons, archive/museum photos and high-resolution PCB-photo searches. No suitable exact-board evidence was found.

## What's missing
- Physical card identity: vendor, model, PCB revision, year and legible silk.
- Attributable high-resolution photos of both sides and at least four distinct angles.
- Exact board dimensions, thickness, bracket profile and dimensioned drawing.
- RTL8019AS datasheet and readable component/package evidence.
- Connector, magnetics, crystal, EEPROM, boot ROM, jumper and silk evidence for a selected board.

## How to raise the score
1. Find one specific card with the RTL8019AS visibly marked and obtain high-resolution photos of both PCB faces; record vendor, model, revision, year and silk.
2. Locate a dimensioned drawing or measure the pinned physical card, including PCB thickness and bracket profile.
3. Retrieve a verifiable RTL8019AS datasheet and close-up/oblique card views; record asset licences before downloading.

## Conflicts & caveats
- **Blocker:** no exact board is pinned; identity fields remain unknown. Do not infer them from the 86Box device name.
- No target-board photos, dimensions or drawings were obtained. No dimensions are fabricated.
- ISA is retained as the bus; RTL8029AS PCI material is excluded. Generic ISA geometry from the sibling note does not determine this card's layout or length.
- No assets were downloaded; no photo or datasheet licence is asserted.

## Source list
Project brief B1; ISA conventions B2; The Retro Web search S1; targeted web/FCC/Vogons/archive/photo/datasheet queries S2–S10. URLs, statuses, reasons and query list are in `sources.md`.
