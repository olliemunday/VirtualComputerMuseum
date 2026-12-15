# Review — corrected Sound Blaster PCI 64 ES1370 / CTE370

## Findings

- **Major — no board-specific dimensioned evidence.** PCI standard geometry exists (S02/S18/S19), but the CTE370 outline has no authoritative dimensions. The ~123–125 mm PCB length in `inventory.md` is an explicitly photo-derived estimate, not a verified value. Recommended: scale the exact front/back photos consistently from PCI edge geometry and mark total dimensions as estimated pending physical measurement.
- **Minor — exact retail CT-number unresolved.** Creative's sheet names the product and CTE370 board (S03); The Retro Web supplies SBE370 alias and matching board/chip evidence (S04/S06/S07). No source establishes a CTxxxx retail number. Recommended: model the CTE370 Rev A artifact and avoid asserting a CT model number.
- **Minor — exact silk/logo vector unavailable.** Generic Creative/Sound Blaster logos in `reference/logos/` are not verified board artwork. Recommended: reproduce only visible silk from exact photos; do not paste generic logo SVGs as exact marks.
- **Resolved — previous identity conflict.** CT4730 maps to AudioPCI 64V (EV1938/ES1373), and SB0150 maps to PCI512/CT4790; neither is the ES1370 PCI 64. Sources S21–S22 and S25/S42. No candidate photos are mixed into the exact-board evidence.

## Coverage / licensing

Exact component and solder sides are high resolution (S06/S07); bracket/3/4 views are supplementary close-family references. No areas in scope have zero evidence, but bracket depth is not fully exact-board pinned. The Creative press sheet is reference-only; photos' CC licenses and unknown seller-image rights are recorded in `inventory.md`. No physical dimensions are claimed as verified.
