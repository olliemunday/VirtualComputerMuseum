# Source registry: AMD PCnet-32 VLB

Date gathered: 2026-11-24. Round 1 plus one targeted follow-up pass. URLs are normalised and each examined source is listed, including rejected and failed sources.

## Sources examined

| ID | Source | Status | Reason / result | Round |
|---|---|---|---|---:|
| S01 | https://theretroweb.com/expansioncards/s/cnet-technology-inc-cn10ebt-vl-utp-bnc | used | Best exact board candidate found: CNET CN10EBT/VL, 32-bit VLB, UTP+BNC/AUI, catalogued with AMD Am79C965; page has one Micro House layout asset and one manual. | 1 |
| S02 | https://theretroweb.com/expansioncard/documentation/41415.pdf | used | One-page CNET CN10EBT/VL layout/manual. Gives bus, ports, no boot ROM, LEDs and silk labels N1415/N1415A/CN1/CN2. Downloaded as `reference/cnet-cn10ebt-vl-jumper-manual.pdf`. | 1 |
| S03 | https://theretroweb.com/expansioncard/image/41415-1.svg | used | Micro House vector layout, not a photograph and not dimensioned. Downloaded as `reference/cnet-cn10ebt-vl-layout.svg`; useful for port/LED/board outline evidence. | 1 |
| S04 | https://theretroweb.com/chip/documentation/am79c965-66c24a7e6969d347126123.pdf | used | AMD Am79C965 PCnet-32 preliminary datasheet, May 1994, 219 pages. Downloaded as `reference/am79c965-datasheet.pdf`; establishes VLB capability, package, EEPROM, AUI and 10BASE-T functions. | 1 |
| S05 | https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/18565.pdf | failed | AMD-hosted PCnet-32-KT evaluation-kit PDF is highly relevant and identifies the 1994 evaluation board, but direct download failed with HTTP/2 internal error; one corrected HTTP/1.1 retry timed out. Search-result text was retained as evidence; needs manual retrieval if board photos are required. | 1 |
| S06 | https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/18219.pdf | failed | AMD-hosted Am79C965A datasheet direct download failed after one corrected HTTP/1.1 retry. Equivalent preliminary datasheet S04 was successfully downloaded. | 1 |
| S07 | https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/user-guides/16850.pdf | recorded | AMD Am79C960 PCnet-ISA technical manual, May 1992. Search result confirms Am79C960 is ISA, not the VLB PCnet-32 device; not used as board evidence. | 1 |
| S08 | https://www.linuxdoc.org/HOWTO/Ethernet-HOWTO-7.html | used | Historical Ethernet HOWTO distinguishes 32-bit VLB/EISA/PCI cards and describes PCnet families; contextual only, no exact board photography. | 1 |
| S09 | https://www.vogons.org/viewtopic.php?t=86205 | used | Vogons thread confirms real AMD Am79C960 PCnet-ISA hardware and configuration; explicitly ISA-only context, used to prevent confusing it with the VLB target. No exact CNET board photos. | 1 |
| S10 | https://www.vogons.org/viewtopic.php?p=696034 | used | VOGONS VLB specification discussion; contextual bus history only. Attachment no longer available in page text. | 1 |
| S11 | https://www.bitsavers.org/pdf/vesa/VLB/VL_Bus_2.0_199311.pdf.PDF | used | VESA VL-Bus 2.0 standard, dated November 1993. Mechanical/electrical standard context; project-specific edge dimensions remain governed by the local Diamond notes. | 1 |
| S12 | https://fccid.io/ | rejected | FCC ID search is relevant in principle, but no FCC ID for CNET CN10EBT/VL was found in the targeted search. No filing could be tied to this board. | 1 |
| S13 | https://fcc.gov/oet/ea/fccid | rejected | Official FCC search page examined; no exact CNET CN10EBT/VL filing surfaced. | 1 |
| S14 | https://fccid.co/api/files/s1/iio_eth0011_testreport_64855_4c8b716f59.pdf | rejected | CNET CN100TX 100TX test report, different PCI-era model; variant mismatch. | 1 |
| S15 | https://datasheet4u.com/datasheets/AMD/Am79C965/1300911 | used | Secondary index corroborates Am79C965 as PCnet-32 and distinguishes Am79C960 as PCnet-ISA; no board evidence. | 1 |
| S16 | https://www.datasheetarchive.com/?q=pcnet32 | used | Index corroborates PCnet-32-KT evaluation kit and related documentation; no photographs. | 1 |
| S17 | https://www.datasheetarchive.com/?q=am79c965 | used | Index corroborates Am79C965 datasheets and PCnet-32-KT references. | 1 |
| S18 | https://intel.github.io/tsffs/simics/model-builder-user-guide/example-models.html | recorded | Software documentation describing an AM79C960 ISA model; not physical-board evidence. | 1 |
| S19 | https://86box.readthedocs.io/en/stable/hardware/network.html | recorded | 86Box networking documentation; does not document the physical `pcnetvlb` PCB. | 1 |
| S20 | https://theretroweb.com/expansioncard/documentation/41415.pdf | used | Interface terminology cross-check: page title/model record says UTP & BNC, while the manual text labels CN1 as AUI and CN2 as UTP. This is retained as an unresolved connector-variant conflict. | 2 |

## Queries run

- `The Retro Web PCnet-32 VLB Am79C960 Ethernet card photos`
- `"Am79C960" "VLB" Ethernet card`
- `"Am79C960" VL-Bus card photo`
- `"PCnet-32" VLB Ethernet card "Am79C960"`
- `site:vogons.org Am79C960 VLB`
- `site:forum.vcfed.org Am79C960 VLB`
- `AMD PCnet-32 board photo Am79C965 evaluation kit`
- `CNET CN10EBT/VL PCB photo FCC ID VLB Ethernet`
- `"CN10EBT/VL" photo card`
- `"PCnet-32-KT" board card photos`
- `86Box pcnetvlb Am79C965 source`

## Download and licence notes

- `reference/cnet-cn10ebt-vl-jumper-manual.pdf`: The Retro Web/Micro House scan. No explicit redistribution licence was stated. Reference-only; do not publish or redistribute without permission.
- `reference/cnet-cn10ebt-vl-layout.svg`: The Retro Web/Micro House vector layout. No explicit redistribution licence was stated. Reference-only; do not publish or redistribute without permission.
- `reference/am79c965-datasheet.pdf`: AMD datasheet mirrored by The Retro Web. Copyright remains with AMD; reference-only and retain attribution.
- No photographs were downloaded because no exact, high-resolution, both-sides photo set was found. No Wikimedia Commons asset was located, so no Commons API download was attempted.
- No browser spoofing was used. No blocked site received more than one corrected retry; AMD direct-host failures are recorded as failed.
