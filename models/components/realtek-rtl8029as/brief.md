# Brief: Realtek RTL8029AS PCI NE2000 card

- **Subject**: one exact PCI Ethernet card whose controller is a **Realtek RTL8029AS** (NE2000-compatible). 86Box device `ne2kpci` ("Realtek RTL8029AS"). This chip was used on many no-name boards. You must pin **one** PCB and use only photos of that PCB.
- **How to pick the board**: choose the best-documented common card, not a rare OEM. Prefer, in order: a board with both-sides high-resolution photos; a published layout or FCC ID; RJ-45 (the connector a Windows 95/98 machine actually used). BNC and AUI may be present if that is the pinned board; do not add them because another RTL8029AS card has them. Record vendor, FCC ID or PCB revision, and year. If you cannot name a single board, stop mixing photos and say so in the report. Do not model a generic "average" of several cards.
- **Not this card**: RTL8019 (ISA), RTL8029 (non-AS) if the PCB differs, RTL8139/8139C+ (different chip, different board), NE2000 ISA, 3Com, Intel PRO/100.
- **Fidelity target**: game-ready
- **Scope**: both PCB sides, PCI edge fingers, bracket, the rear connector(s) that board has, RTL8029AS, EEPROM, isolation magnetics, crystal, silk. Not inner layers, not a patch cable.
- **Intended use**: Computeum museum exhibit in `3d-web`. Real-world millimetres. PCI cards face the opposite way from ISA cards. See `../diamond-speedstar-pro-vlb/reference/NOTES.md`.
- **Modelling tool**: Blender later. Do not model.
- **Downloads**: permitted. Save into `reference/` (`images/`, `extracted/`, SVG logos). Do not invent files.
- **Working directory**: `/Volumes/Extreme Pro/Projects/Virtual iMac/models/components/realtek-rtl8029as/` replaces `./3d-gather/<slug>/`.
  - `brief.md`, `inventory.md`, `sources.md`, `REPORT.md`, `review.md` in this folder.
  - Downloads in `reference/`.
- **Logos**: only marks that are actually on the pinned board (Realtek, or the card vendor). Try SVG if a wordmark is on the card or bracket. Trademarked; note limits.
- **Wikimedia**: User-Agent `Computeum/1.0 (https://olliemunday.co.uk)` (COMPUTEUM_CONTACT is unset). One corrected retry max on 403. Do not spoof a browser.

## Pinned board (added during gather)
**OVISLINK LE-8029AS REV:3.0**, Taiwan, c. 1997–1999. Silk reads `OVISLINK` (top right) and
`MADE IN TAIWAN 8029 REV:3.0`. Controller marked `RTL8029AS / 8A10GT1 / 9844C TAIWAN`.
Fitted with BNC + RJ-45 (no AUI), 28-pin socket silk `BOOT ROM`, LEDs green/amber, bracket
engraved `OvisLink`. Board 132.8 x 70.1 mm (measured, see inventory). No FCC ID found on the
PCB or in any source; identified by vendor + PCB revision only. Source of truth for this card:
The Retro Web card ID 11087 (https://theretroweb.com/expansioncards/s/ovislink-le-8029as-rev-3-0).
All photos below are of this board; the two bottom-side photos are of a second physical unit of
the same model (barcode 29080321053 vs 29090306960).
