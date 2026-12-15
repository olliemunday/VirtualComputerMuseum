# Reference inventory

## Kept items

| ID | Category | URL/path | What it shows | Quality | Variant match | Licence | Model areas covered |
|---|---|---|---|---|---|---|---|
| IMG-KF | Reference photo, component side | `reference/images/preview/trw_kothnaaken_front.jpg` (1400 px); source: [The Retro Web card page](https://theretroweb.com/expansioncards/s/diamond-stealth-3d-4000) | Rev G board face: component population, PCB outline, AGP contacts, bracket, blue VGA connector, Diamond and 1997 silk, S3 86C357, four SEC SGRAM chips, ROM, clock and header/jumpers | Clear near-orthographic view; mild perspective; component markings legible | Exact: visible Rev G label, P/N corroborated on reverse | Photographer The Retro Web contributor kothnaaken; copyright/licence not stated. Reference only; no redistribution rights assumed | Component side, parts placement, text, colour, port/bracket |
| IMG-KB | Reference photo, solder side | `reference/images/preview/trw_kothnaaken_back.jpg` (1400 px); same source page | Reverse copper, solder joints, backside label with P/N 23220001-406, PCB silkscreen and fasteners | Clear near-orthographic view; mild perspective | Exact: barcode label and board marks agree with Rev G front | Photographer The Retro Web contributor kothnaaken; copyright/licence not stated. Reference only | Back side, board outline, AGP edge, screws/holes, trace pattern |
| TRW | Variant/specification reference | [The Retro Web: Diamond Stealth 3D 4000](https://theretroweb.com/expansioncards/s/diamond-stealth-3d-4000) | Card family, 3.3 V AGP, 4 MB option, S3 86C357, VGA and VESA feature header; provides six photos including nonmatching revisions | Community-maintained catalog; photo gallery useful, some catalog fields conflict with the pinned board | Close for product family; not all gallery images are this PCB revision | Site/contributor rights; no redistribution assumed | Variant cross-check; component and layout context |
| AGP10 | Mechanical standard | [Intel AGP Interface Specification Rev 1.0 (PDF)](https://www.dcs.ed.ac.uk/home/ecole/agp/agp10.pdf), §5.2 and Fig. 5-1 through 5-3, pp. 89–91 | AGP card physical outline and connector/finger geometry; establishes AGP rather than PCI geometry and orientation conventions | Primary standard, dimensioned technical drawings | Exact interface family; does not dimension this Diamond PCB/bracket | Intel specification; copyright retained; cite, do not redistribute as own | AGP edge, keying, bevel, baseline mechanical conventions |
| AGP20 | Mechanical cross-check lead | [Intel AGP Interface Specification Rev 2.0 (PDF)](https://esd.cs.ucr.edu/webres/agp20.pdf), §5.2, Figs. 5-1A/B and 5-2, pp. 209–212 | Search-indexed listing identifies later AGP card outline and edge-contact/keying drawings; file itself not inspected | Primary standard lead; inaccessible due TLS hostname mismatch | Close: interface standard, not card-specific | Intel specification; copyright retained | AGP edge geometry cross-check lead only |
| S3DS | Technical datasheet lead | [S3 ViRGE/GX2 preliminary datasheet, The Retro Web](https://theretroweb.com/chip/documentation/virge-gx2-6a9ac40d4a305162566304.pdf) | Datasheet for 86C357; likely package/electrical information, not board dimensions | PDF download unsupported by this run; search result confirmed document exists | Exact chipset, not card | S3 copyright; not downloaded | Chip identity/package research lead only |

## Excluded / mismatched photos

Moved to `reference/images/rejected/` (including preview copies):

| Source image names | Reason | Variant evidence |
|---|---|---|
| `trw_circuscat_1.jpg`, `trw_circuscat_2.jpg` | Different PCB; not the pinned Rev G card | Rev C label; altered component population/markings |
| `trw_palcal_1.jpg`, `trw_palcal_2.jpg` | Different PCB; not the pinned Rev G card | Rev F label; altered component population/markings |

## Dimensions

| Measurement | Value | Unit | Source ID(s) | Verified (two agreeing sources?) |
|---|---:|---|---|---|
| Overall PCB width/height/thickness | Not established | — | IMG-KF, IMG-KB | No; photos have no scale reference |
| AGP contact pitch | 1.00 | mm | AGP10, AGP20 | Yes, interface drawings agree |
| AGP PCB nominal thickness | 1.57 | mm | AGP20 | No independent card-specific verification in this run |
| AGP connector contact count | 124 | contacts | AGP20 | Yes, standard specification |
| AGP key positions / card keying | 3.3 V keyed appearance visible; exact dimensions to standard drawing | — | IMG-KF, IMG-KB, AGP10, AGP20 | Qualitative agreement |
| Bracket dimensions and screw-hole placement | Not established | — | IMG-KF, IMG-KB | No; no scaled drawing |

## Identity verified from previews

Front preview clearly reads `Rev G`, S3 `86C357`, and shows exactly four SEC SGRAM packages (2×2), corresponding to 4 MB per the card-family technical record. Reverse preview label reads `P/N 23220001-406`; front has a single DE-15 VGA connector. No S-video, composite, or other rear I/O is present. It is therefore the specified Diamond Stealth 3D 4000 AGP, Rev G, with a single DE-15 and no TV-out. Do not combine the Rev C/F photo sets with this model.
