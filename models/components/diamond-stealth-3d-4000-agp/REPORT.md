# 3D Gather Report: Diamond Stealth 3D 4000 AGP, Rev G

Target fidelity: game-ready | Scope: both PCB sides, AGP edge, bracket and populated components | Intended use: Computeum museum exhibit | Date: 2026-11-24 | Round 2

## Confidence: 58/100 — Workable with assumptions

The pinned identity is now confirmed by the 1400 px previews: Rev G, P/N 23220001-406, S3 86C357, four SGRAM packages (4 MB), and one VGA DE-15 with no TV-out. The face and reverse are well documented, but there is no scaled card drawing or verified overall dimension set, so exact geometry and fine text remain uncertain.

### Score breakdown

| Criterion | Score | Max | Reason |
|---|---:|---:|---|
| Dimensional data | 8 | 25 | AGP interface dimensions are available, but no verified overall PCB or bracket dimensions and no card-specific drawing. |
| Orthographic / technical drawings | 8 | 20 | AGP standard drawings cover the connector; no orthographic drawing for this exact PCB. |
| Reference photo coverage | 15 | 20 | Strong near-orthographic front and reverse, with useful chip/marking visibility; no dedicated bracket/edge close-ups or four distinct angles of the exact board. |
| Detail & small-feature evidence | 7 | 10 | Chip population, labels, board marks, screws, traces and connectors visible; silk/logo detail is photo-only and small features are not independently dimensioned. |
| Materials, colours & textures | 7 | 10 | Green PCB, gold fingers, blue VGA connector, black packages, and metal bracket evident; no authoritative colour/material specifications. |
| Mechanical / articulation | 5 | 5 | Static expansion card; articulation is N/A. |
| Source reliability & variant match | 8 | 10 | Exact board identity is strongly supported by the previews, but several specifications are catalog-derived and some card-page fields conflict. |

Raw category sum is 58/100. No additional rubric cap lowers this score; the missing overall dimensions and card-specific technical drawing are reflected in the dimensional and drawing rows.

### What we have

- **Identity:** The exact target is Diamond Stealth 3D 4000 AGP Rev G, P/N 23220001-406. The front preview visibly identifies Rev G and S3 86C357; the reverse label confirms the P/N.
- **Memory and I/O:** Four SEC SGRAM chips on the front, consistent with 4 MB; a single DE-15 VGA port. No TV-out or second rear connector appears on this PCB.
- **Photos:** High-quality near-orthographic component-side and solder-side previews. They cover component placement, PCB outline, slot fingers, board markings, trace layout and fasteners.
- **Mechanical reference:** Intel AGP 1.0/2.0 specifications provide standards-based AGP edge/key/contact drawings and card conventions; do not substitute PCI/ISA geometry.
- **Materials:** Green solder mask, gold-plated contacts, silvery metal bracket, blue VGA shell, dark IC packages, white silkscreen and labels are visible in photos.
- **Mechanics:** No moving parts. A 2×13 feature connector header is present on the component side; its functionality is out of scope.
- **Logo:** The printed Diamond wordmark and `Stealth 3D 4000` identifier are visible in photos. No exact-era SVG was found; use the photographs rather than a modern logo.

### What's missing

1. Overall PCB length/height, thickness, bracket dimensions and mounting-hole coordinates for this exact board.
2. Exact card-specific orthographic / dimensioned drawing; AGP standard drawings only resolve the edge interface.
3. Close-ups of connector, AGP fingers/key, GPU and memory markings, component-side text and bracket, plus clean perspective views.
4. Exact 1997 Diamond/Stealth logo vector or a high-resolution flat artwork source.
5. Chipset datasheet extraction and exact SEC SGRAM part-number datasheet confirmation.

### How to raise the score

| Action | Where to get it | Estimated gain | Projected score |
|---|---|---:|---:|
| Obtain a measured scan/overhead photograph with ruler and bracket detail | Owner measurement or high-resolution listing of exact Rev G / P/N board | +8–12 | 71–75 |
| Find FCC filing or Diamond technical drawing for P/N 23220001-406 | FCC database / Diamond archived manuals | +5–8 | 68–71 |
| Obtain chip datasheets from confirmed markings | S3 86C357 and SEC SGRAM part-number documentation | +2–4 | 65–67 |
| Source exact-era logo artwork | Archived Diamond press kit or 1997 card documentation | +1–2 | 64–65 |

### Conflicts & caveats

- **Variant discrepancy resolved:** The Retro Web gallery includes Rev C and Rev F cards. These were visually confirmed as different PCBs and moved to `reference/images/rejected/`. Do not model those revisions. The kothnaaken previews match the pinned Rev G; P/N 23220001-406 is legible on its reverse label.
- **Catalog record disagreement:** The Retro Web card page has fields that describe broader product-family capabilities and contradictory bus/memory details. The actual board is identified from its own visible marks and the brief; do not take its generic `PCI`, EDO, or port entries as exact Rev G truth.
- **Dimensions:** No overall dimensions are claimed. Avoid scaling from uncalibrated photos. Use AGP standard contact geometry only for that interface.
- **Image rights:** The Retro Web contributor images have no explicit licence listed in the examined page. They are for reference only; do not redistribute or assume reuse permission. Intel documentation remains copyrighted by Intel.
- **Blocked/failed site:** The Retro Web S3 datasheet PDF URL returned an unsupported PDF content type; no retry was made. This prevented datasheet verification in this run.
- **Logo:** SVG attempts found current/modern Diamond logo leads, not the exact 1997 printed version. Exact-era SVG not found; no logo file downloaded.
- **AGP specification download issues:** The AGP 1.0 PDF endpoint returned a six-page truncated file; removed after extraction proved unusable. The AGP 2.0 direct download failed with a TLS hostname certificate mismatch. Search results identify its relevant mechanical sections, but precise dimensions should be checked against a complete specification before modelling. The AGP 2.0 host needs the user's action if that document is required.

### Source list

- IMG-KF, IMG-KB: `reference/images/preview/trw_kothnaaken_front.jpg`, `reference/images/preview/trw_kothnaaken_back.jpg` (The Retro Web contributor photos).
- TRW: [Diamond Stealth 3D 4000 record/gallery](https://theretroweb.com/expansioncards/s/diamond-stealth-3d-4000).
- AGP10: [Intel AGP Interface Specification Rev. 1.0](https://www.dcs.ed.ac.uk/home/ecole/agp/agp10.pdf), especially §5.2 and figures 5-1–5-3.
- AGP20 (failed download): [Intel AGP Interface Specification Rev. 2.0](https://esd.cs.ucr.edu/webres/agp20.pdf), search result identifies §5.2 and figures 5-1–5-2; direct fetch failed TLS hostname validation.
- S3DS (failed fetch): [S3 ViRGE/GX2 preliminary datasheet](https://theretroweb.com/chip/documentation/virge-gx2-6a9ac40d4a305162566304.pdf).
- Full source/query status registry: `sources.md`.
