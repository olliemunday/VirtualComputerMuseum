# Reference inventory: CNET CN10EBT/VL

## Board identity

The pinned candidate is the CNET Technology, Inc. CN10EBT/VL (UTP & BNC), a one-slot 32-bit VLB Ethernet card. The Retro Web associates it with AMD Am79C965 PCnet-32. The requested Am79C960 number is a separate ISA device in AMD documentation; this mismatch is the main identity caveat.

## Gathered items

| ID | Category | Path / URL | What it shows | Quality | Variant match | Licence | Model areas covered |
|---|---|---|---|---|---|---|---|
| I01 | Board record | S01 | CNET model, VLB bus, UTP+BNC/AUI, Am79C965, no boot ROM | Curated database record; no board photo | Exact model record, physical revision unverified | Site terms / reference only | Identity, interfaces, controller family |
| I02 | Layout drawing | `reference/cnet-cn10ebt-vl-layout.svg` / S03 | Micro House outline and connector/finger layout; labels N1415/N1415A, CN1/CN2, LEDS1&2 | Vector; schematic/layout rather than orthographic photo; not dimensioned | Exact model according to S01/S02 | No explicit licence; reference only | PCB outline, ports, LED region, silk |
| I03 | Manual/layout PDF | `reference/cnet-cn10ebt-vl-jumper-manual.pdf` / S02 | Text/specification and one layout page; two diagnostic LEDs; CN1 AUI and CN2 UTP; no boot ROM | Clear one-page scan/text, no component-side photo | Exact model | No explicit licence; reference only | Interfaces, labels, port functions |
| I04 | Controller datasheet | `reference/am79c965-datasheet.pdf` / S04 | Am79C965 PCnet-32 VLB capability, 160-pin PQFP, EEPROM, AUI and 10BASE-T | High-resolution PDF, technical primary-family source | Exact silicon family, not board revision | AMD copyright; reference only | Controller package/function, likely surrounding functional blocks |
| I05 | AMD evaluation-kit record | S05 | PCnet-32-KT and KT/2, February 1994, 10BASE-T and optional 10BASE2, EEPROM/LED | Search-result text only; PDF download failed | Close family, different board unless proven | AMD copyright | Variant history and functional block expectations |
| I06 | VLB mechanical reference | `../diamond-speedstar-pro-vlb/reference/NOTES.md` | Project VLB tab, key notch, ISA 8-bit tab, fingers, bracket, scale conventions | Existing project measurement notes; mechanically reliable for shared standard | Shared VLB/ISA geometry, not CNET PCB length/layout | Project-owned notes | Edge fingers, notch, bracket, scale |

## Dimensions

| Measurement | Value | Unit | Source ID(s) | Verified by >=2 sources? |
|---|---:|---|---|---|
| CNET PCB overall length | unknown | mm | — | No |
| CNET PCB overall height | unknown | mm | — | No |
| PCB thickness | 1.6 (project standard/reference) | mm | I06 | No, not measured on CNET |
| VLB tab, key notch, ISA 8-bit tab and finger pitch | use project reference geometry | mm | I06 | Yes within project reference, not CNET-specific photo |
| Bracket dimensions | use project reference geometry | mm | I06 | Yes within project reference, not CNET-specific photo |
| Component heights and placements | unknown | mm | — | No |

## Coverage and omissions

- Present: exact model record, a vector layout, port functions, no-boot-ROM claim, controller-family datasheet, common VLB/ISA mechanical reference.
- Absent: high-resolution component-side and solder-side photographs, side/thickness photograph, dimensioned mechanical drawing, PCB revision, manufacturing year, FCC filing, component reference designators and values, magnetics/transformer identity, crystal location, EEPROM location, jumper locations, bracket close-up, exact silk transcription beyond the layout labels.
- The available drawing does not establish whether the catalogued board has the same revision as a physical board using the `pcnetvlb` emulation device.
