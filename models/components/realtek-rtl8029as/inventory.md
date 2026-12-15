# Reference inventory — OVISLINK LE-8029AS REV:3.0

Exact variant: Taiwan-made OvisLink LE-8029AS PCB REV:3.0, Realtek RTL8029AS, 10 Mbps, PCI card, BNC + RJ-45, no AUI. The ISA characterization in the initial brief sentence conflicts with both the pinned board and documentary evidence; do not use ISA geometry.

## Reference items

| ID | Category | URL/path | What it shows | Quality / variant match | Licence / model coverage |
|---|---|---|---|---|---|
| P1 | Photo | `reference/images/ovislink_top.jpg` | Near-orthogonal populated face: PCB, controller, boot-ROM socket, connectors, silkscreen, PCI fingers | 3330×2398; high detail; exact REV:3.0 | User/project-provided; use for all component placement and lettering |
| P2 | Photo | `reference/images/ovislink_bottom.jpg` | Solder side, traces, vias, edge connector and bracket attachment; unit barcode 29090306960 | 3452×2516; clear; same model/revision, second unit | User/project-provided; backside surface/holes/traces |
| P3 | Photo | `reference/images/ovislink_top_dark.jpg` | Populated face and thickness/connector context | 3664×3024; darker; exact | User/project-provided; supplementary geometry |
| P4 | Photo | `reference/images/ovislink_bottom_dark.jpg` | Solder side at an angle | 4096×3072; dark; exact | User/project-provided; supplementary backside geometry |
| P5 | Photo | `reference/images/ovislink_top_angle.jpg` | Populated side, connector and bracket profile | 4000×3000; oblique, some shadows; exact | User/project-provided; edge/profile |
| P6 | Photo | `reference/images/ovislink_bottom_unit2.jpg` | Bottom of second same-revision physical unit | 3072×4096; clear; exact model, different barcode | User/project-provided; cross-check backside only |
| P7 | Photo | `reference/images/ovislink_bracket.jpg` | Bracket face, OvisLink engraving and connector cutouts | 3816×999; detail view; exact | User/project-provided; bracket face/marking |
| P8 | Photo | `reference/images/ovislink_bracket_angle.jpg` | Bracket bends, mounting ear and connector depth | 4096×3072; oblique; exact | User/project-provided; bracket construction |
| D1 | Layout drawing | `reference/images/ovislink_layout.svg` (same artwork as TRW image 1) | Top-side PCB outline, component placement, PCI fingers, connectors and bracket silhouette | SVG page dimensions 86.109×57.860 mm metadata are inconsistent with photo/brief board extent; drawing should not be trusted for scale absent reconciliation. Exact card | The Retro Web image credit `evasive`, CC BY-SA 4.0 per page; attribution/share-alike. Covers plan layout, not side/section views |
| D2 | Datasheet | `reference/rtl8029as.pdf`; extracted text `reference/extracted/rtl8029as.txt` | Realtek RTL8029AS 100-pin PQFP/package outline; 14×20 mm body, 0.5 mm lead pitch, controller architecture | Primary manufacturer document mirrored by TRW; chip exact | Realtek copyright/all rights reserved; reference only, no redistribution claim. Package/mechanical chip geometry |
| D3 | Card setting sheet | `reference/mtl-setting-manual.pdf`; extracted `reference/extracted/mtl-setting-manual.txt` | LE-8029R Rev 3.0 schematic-style placement, jumpers/connectors/LED functions; states half-height, half-length and PCI | Exact model/revision family and matches visible features; source calls card LE-8029R, not LE-8029AS; good corroboration with naming caveat | The Retro Web doc, no explicit licence found; reference only |
| D4 | Standard drawing reference | `reference/pci-spec-2.1.pdf` | PCI 2.1 mechanical card, bracket and edge-connector figures | Standard applicable to 1997–99 PCI context; not a drawing of this PCB | PCI-SIG specification copyright; reference only. Validates interface class/mechanical envelope, not board-specific dimensions |
| W1 | Catalog/page | `reference/ovislink.html`; [The Retro Web card 11087](https://theretroweb.com/expansioncards/s/ovislink-le-8029as-rev-3-0) | Exact title/revision, Realtek chip, 32-bit PCI, half-height/half-length, 10 Mbps, BNC/RJ45, 28-pin socket, 1999 associated card document; 9 submitted images | Community catalog; exact card entry. Page disclaims possible errors | Page images credited to individual uploaders; image 1 specifically CC BY-SA 4.0. Web content terms not treated as an asset licence |

## Dimensions

| Measurement | Value | Unit | Source IDs | Verified (2+ independent sources)? |
|---|---:|---|---|---|
| PCB length | 132.8 | mm | Brief's reported physical measurement; P1/P2 visual corroboration only | No; measurement method/raw measurement record unavailable |
| PCB height | 70.1 | mm | Brief's reported physical measurement; P1/P2 visual corroboration only | No; measurement method/raw measurement record unavailable |
| PCB thickness | Not established | mm | P3/P5 show edge only | No |
| RTL8029AS package body | 14×20 | mm | D2 | Datasheet primary source; not independently cross-checked |
| Overall bracket profile/cutouts | Not measured | mm | P7/P8, D4 standard context | No card-specific dimensioned drawing |
| SVG declared page extent | 86.109×57.860 | mm | D1 | Not accepted as physical board dimensions; conflicts with board scale/outline and brief values |

The PCB measurements are not silently replaced with standard PCI envelopes. No card-specific orthographic dimension drawing was found. Mechanical/articulation is N/A (fixed expansion card).

## Direct visual observations

P1 shows a green PCB and split PCI edge contacts; 100-pin square RTL8029AS QFP with sticker, large 28-pin BOOT ROM socket footprint/populated socket, EEPROM, crystal, through-hole magnetic/network components, capacitors/resistors, silk `OVISLINK` and `MADE IN TAIWAN REV:3.0`. Bracket presents RJ-45 and BNC connectors and is engraved OvisLink. No AUI connector is visible. P2/P6 show mostly solder joints/traces/vias and two same-revision barcode labels. Some component labels/date codes are ambiguous; do not infer missing component identities from other variants.
