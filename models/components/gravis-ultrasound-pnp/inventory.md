# Reference inventory — Gravis UltraSound PnP rev 3.0

Selected board: retail Gravis UltraSound Plug & Play, PCB revision 3.0, standard/base PnP population for 86Box `gus_pnp`. Component side is photographed; exact revision-3 solder side is not available.

## Items

| ID | Category | URL/path | What it shows | Quality | Variant match | Licence | Model areas covered |
|---|---|---|---|---|---|---|---|
| I01 | exact-board photo | `reference/trw_gus_pnp_rev3_top.jpg` / S03 | Full component side, red PCB, edge fingers, bracket, three 3.5 mm jacks, DA-15 game/MIDI, IDE header, CD headers, SIMM sockets, InterWave, ROM, crystal, regulators, silk and FCC/PCB markings | 2000 px wide, near orthographic, minor perspective; excellent readable detail | **exact rev 3.0** | CC BY-SA 4.0, Ltning via The Retro Web | All visible top-side geometry, component placement, labels, colour and connector layout |
| I02 | family photo | `reference/commons_gus_pnp_pro_rev1.jpg` / S06 | Full component side of red PnP Pro rev 1.0 with populated memory; clear InterWave, ROM, RAM, connectors and silk | 1600×934, near orthographic, strong detail | close family, wrong revision and Pro population | Commons file page licence; reference-only pending rights review | General family feature comparison; rejected for exact layout/population |
| I03 | family photo | `reference/trw_gus_pnp_rev1_top.jpg` / S05 | Rev 1.0 top board, populated SIMM sockets and same broad feature placement | 2000 px wide, near orthographic | close family, wrong revision | CC BY-SA 4.0, Helen_Croft via TRW | Family comparison only; rejected for exact layout |
| I04 | backside photo | `reference/trw_gus_pnp_rev1_rear.jpg` / S04 | Rev 1.0 solder side with attached aftermarket memory adapter and visible fingers/bracket | 2000 px wide, perspective, adapter obscures/extends beyond card | close family, wrong revision and modified hardware | CC BY-SA 4.0, Helen_Croft via TRW | General PCB reverse-side trace/pad context only; rejected for exact underside |
| I05 | technical document | `reference/gravis_gus_pnp_users_guide.pdf` / S10 | 1995 PnP user guide: ISA16 product, PnP setup, 15-pin game/MIDI, 8 MB SIMM upgrade, CD audio/IDE, standard vs Pro RAM context | 141-page PDF, text extractable; no dimensioned board drawing found | exact family; population distinctions documented | No explicit redistribution permission established; research reference only | Functional labels and population assumptions |
| I06 | chip document | `reference/amd_interwave_am78c201.pdf` / S09 | AM78C201 InterWave technical datasheet | 31-page PDF, encrypted permissions; useful chip context, no board drawing | exact chip | No explicit redistribution permission established; research reference only | InterWave package/context, no board geometry |
| I07 | logo candidate | `reference/advanced_gravis_logo.svg` / S15 | Advanced Gravis Computer Technology logo, late-1990s form | Vector SVG | era mismatch; not the 1995 board silk | Commons PD-text-logo claim with trademark caveat | Not used; no exact-era UltraSound/PnP SVG found |

## Board evidence and markings

- I01 visibly reads `ULTRASOUND PLUG & PLAY VERSION 3.0`, `ADVANCED GRAVIS COMPUTER TECHNOLOGY LTD. COPYRIGHT 1995`, `FCC ID HYN412-0066-AA`, `PCB PN. 906-0087-02`, and `MADE IN TAIWAN`.
- I01 visibly shows an AMD `AM78C201KC` InterWave, one Macronix wavetable ROM, two empty 30-pin SIMM sockets, crystal cans marked around 24.576 MHz and 16.9344 MHz, a 40-pin IDE header, two 4-pin CD/audio headers, three stacked 3.5 mm jacks, one DA-15 game/MIDI connector, and an ISA 16-bit edge.
- Standard PnP vs Pro: S07 and S10 describe the Pro as the same family with 512 KB onboard RAM; I01 has empty SIMM sockets and no visible factory RAM array, supporting the base PnP choice. Do not populate the board with the Pro's factory RAM.

## Dimensions

| Measurement | Value | Unit | Source ID(s) | Verified (≥2 sources?) |
|---|---:|---|---|---|
| Overall card dimensions as catalogue record reports | 209 × 107 | mm | S02, S01 | No; same TRW record family, likely width/length labels are not independently corroborated |
| PCB thickness | not found | mm | — | No |
| Bracket dimensions | not found | mm | — | No |
| ISA finger pitch / notch geometry | standard ISA geometry; exact target card not measured | mm | brief; S03 visual | No; use project ISA convention only, not a card-specific measurement |
| Component heights | not found | mm | — | No |

The 209 × 107 mm figure is recorded as reported, not treated as cross-verified. No fabricated measurements are supplied.

## Gaps by scoped area

- **PCB top**: strong coverage from I01.
- **PCB solder side**: exact rev 3.0 evidence absent; I04 is rev 1.0 and modified.
- **ISA edge and bracket**: visible in I01, but no target-specific measured drawing; project ISA convention can guide edge fingers and bracket only.
- **Connectors**: strong top-side evidence; underside mounting depth and exact panel dimensions missing.
- **Markings**: strong exact top silk evidence; no matching-era vector artwork.
- **Mechanical/articulation**: N/A for a fixed ISA card; rubric receives 5/5.
