# Source registry

## Queries run

- `Diamond Stealth 3D 4000 AGP 23220001-406 Rev G photos S3 Virge GX2`
- `AGP connector card mechanical dimensions specification 1.0 PDF card dimensions 106.68mm`
- `Diamond Multimedia logo SVG 1997 Stealth 3D 4000 logo SVG`
- `AGP 1.0 specification Figure 5-1 card dimensions 106.68 mm width PCB`

## Sources examined

| Source | What it was | Status | Reason | Round |
|---|---|---|---|---:|
| `reference/images/preview/trw_kothnaaken_front.jpg` | Existing 1400 px preview, card face | used | Exact Rev G visual and board detail | 1 |
| `reference/images/preview/trw_kothnaaken_back.jpg` | Existing 1400 px preview, reverse | used | Exact P/N and reverse detail | 1 |
| `reference/images/preview/trw_circuscat_1.jpg` | Existing 1400 px preview, board face | rejected | Rev C PCB, explicitly not pinned revision; moved into `reference/images/rejected/` | 1 |
| `reference/images/preview/trw_circuscat_2.jpg` | Existing 1400 px preview, reverse | rejected | Rev C PCB; moved into `reference/images/rejected/` | 1 |
| `reference/images/preview/trw_palcal_1.jpg` | Existing 1400 px preview, board face | rejected | Rev F PCB; moved into `reference/images/rejected/` | 1 |
| `reference/images/preview/trw_palcal_2.jpg` | Existing 1400 px preview, reverse | rejected | Rev F PCB; moved into `reference/images/rejected/` | 1 |
| https://theretroweb.com/expansioncards/s/diamond-stealth-3d-4000 | Product record and image gallery | used | Identifies exact product family, S3 GX2, AGP, VGA; gallery revisions discriminated visually | 1 |
| https://www.dcs.ed.ac.uk/home/ecole/agp/agp10.pdf | Intel AGP 1.0 specification | used | Primary source for AGP physical card and contact drawings; downloaded once but PDF response contained only six pages, extraction was unusable, removed | 1 |
| https://esd.cs.ucr.edu/webres/agp20.pdf | Intel AGP 2.0 specification | failed | Direct download blocked by TLS hostname certificate mismatch; search result documents relevant standard card outline/contact drawings, but file was not inspected | 1 |
| https://theretroweb.com/chip/documentation/virge-gx2-6a9ac40d4a305162566304.pdf | S3 86C357 preliminary datasheet | failed | PDF fetch returned unsupported content type; no corrected alternate download available in pass | 1 |
| https://freebiesupply.com/logos/diamond-multimedia-logo/ | Modern Diamond Multimedia logo SVG lead | rejected | Not the 1997 silkscreen wordmark, which is directly legible in image | 1 |
| https://vectorseek.com/vector_logo/diamond-multimedia-logo-vector/ | Logo vector lead | rejected | Modern/current logo variant, not printed 1997 card mark | 1 |
| https://logos-download.com/82874-diamond-multimedia-logo-download.html | Logo SVG lead | rejected | Exact 1997 variant unverified; no suitable asset downloaded | 1 |
| https://theretroweb.com/expansioncards/s/diamond-stealth-3d-4000 | Targeted follow-up: card page | used | Rechecked for technical drawings and exact-revision images; no dimensioned card drawing available | 2 |
| https://theretroweb.com/expansioncard/image/img-20240601-212527front-665e2f1d71f18987055898.jpg | The Retro Web kothnaaken Rev G front photo | used | Existing preview checked; do not fetch full-size original under instruction | 2 |
| https://theretroweb.com/expansioncard/image/img-20240601-212541back-665e2f1d73e1c602103865.jpg | The Retro Web kothnaaken Rev G back photo | used | Existing preview checked; do not fetch full-size original under instruction | 2 |
| https://theretroweb.com/chip/documentation/virge-gx2-6a9ac40d4a305162566304.pdf | S3 datasheet download attempt | failed | Unsupported PDF content type; already registered, not retried | 2 |

## Notes

- Existing local full-size photo originals were never opened; only `reference/images/preview/` copies were inspected. They remain intact.
- The AGP 1.0 PDF download was a malformed/truncated six-page response rather than the full specification; the attempted text extraction was irrelevant, and that incomplete downloaded file was removed. Search-indexed specification details were still used as a source lead, not as extracted measurements.
- SVG search did not locate the exact 1997 Diamond wordmark or Stealth 3D 4000 printed mark. No modern logo was substituted.
