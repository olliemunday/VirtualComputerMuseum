# Brief: Diamond Stealth 3D 4000 AGP (S3 ViRGE/GX2)

- **Subject**: Diamond Multimedia **Stealth 3D 4000**, AGP, S3 **ViRGE/GX2 (86C357)**, 4 MB SGRAM. 86Box device `s3_virge_gx2_agp_device` ("S3 ViRGE/GX2 AGP", DEVICE_AGP); BIOS variant `stealth3d_4000_agp` ("Diamond Stealth 3D 4000", ROM "DS3D4K v1.03 Brightness bug fix.bin", 32 KB). VGA DE-15 on the bracket. Confirm from photos whether the pinned board also has a TV-out (S-video / composite) or any other rear connector, and model only what that PCB has.
- **Variant notes**: This is the AGP ViRGE/GX2, not the ViRGE/DX or ViRGE/GX (86C375, PCI), not the Stealth 3D 2000 / 2000 Pro / 3000 (different chips and PCBs), not the Stealth 3D 4000 Pro if it is a different board, and not a generic 3Dfx/S3 reference card. Pin the Diamond PCB (FCC ID / part number / PCB revision) and the memory population (4 MB SGRAM) from photos. If 2 MB and 4 MB retail boards differ only by empty sites, model the 4 MB population and say so. Do not mix revisions.
- **Catalog note (record, do not edit)**: `3d-web/src/pc-build/catalog.json` currently lists a generic "S3 ViRGE/GX2 AGP (2 MB)" that uses the `virge357_agp` BIOS (ROM `flagpoint.VBI`), and the `pc-cubx-celeron` preset selects it. This model is the retail Diamond card and its matching BIOS is `stealth3d_4000_agp` at 4 MB. Say in `review.md` that the catalog should be switched to a Diamond entry when the model lands. Do not change `3d-web`.
- **Fidelity target**: game-ready
- **Scope**: both PCB sides, AGP edge fingers, bracket, DE-15 and any TV-out, S3 86C357, SGRAM, BIOS ROM, clock generator, jumpers, silk that identifies the card. Not inner layers, not a monitor or TV cable.
- **Intended use**: Computeum museum exhibit in `3d-web`. Real-world millimetres. Baked textures later; this stage is references only.
- **Modelling tool**: Blender later. Do not model.
- **Downloads**: permitted. Save into `reference/` (`images/`, `extracted/`, SVG logos). Do not invent files.
- **Working directory**: `/Volumes/Extreme Pro/Projects/Virtual iMac/models/components/diamond-stealth-3d-4000-agp/` replaces `./3d-gather/<slug>/`.
  - `brief.md`, `inventory.md`, `sources.md`, `REPORT.md`, `review.md` in this folder.
  - Downloads in `reference/`.
- **Mechanical reference**: AGP edge-finger and bracket geometry must come from a cited AGP specification or measured drawing, not from this repo's ISA/VLB notes. `../diamond-speedstar-pro-vlb/reference/NOTES.md` only fixes conventions for ISA cards; do not copy that outline. PCI cards in this project face the opposite way from ISA cards; establish and cite how the AGP card sits.
- **Logos**: Diamond wordmark and Stealth 3D 4000 mark as printed on this card, 1997. Try SVG. Trademarked; note limits.
- **Wikimedia**: User-Agent `Computeum/1.0 (https://olliemunday.co.uk)` (COMPUTEUM_CONTACT is unset). One corrected retry max on 403. Do not spoof a browser.
