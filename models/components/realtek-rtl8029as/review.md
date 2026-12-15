# Reference review — OVISLINK LE-8029AS REV:3.0

Review covers the gathered evidence, not a 3D model. No modeling or rendering was performed.

## Major findings

### R1 — ISA vs PCI bus conflict
- **Severity:** major
- **What conflicts:** The brief's opening subject line says “10 Mbps ISA Ethernet”; its pinned board designation and physical photos show PCI edge contacts. The exact The Retro Web entry W1 and revision-3 card sheet D3 identify 32-bit PCI. The Realtek RTL8029AS itself is a PCI controller (D2).
- **Sources:** `brief.md` lines 1, 17–25; P1/P2; W1; D2; D3.
- **Options:** (a) retain exact pinned board and interpret scope as PCI (recommended); (b) change target to some ISA board, which would violate pinned-variant constraint and be unsupported by the gathered photos.
- **Recommended option:** (a). Never apply ISA dimensions or connector geometry.

### R2 — PCB size / drawing scale inconsistency
- **Severity:** major
- **What conflicts:** Brief reports measured board size 132.8×70.1 mm, but no measurement record or method is available. D1 SVG declares page dimensions 86.109×57.860 mm; it is a placement illustration and does not substantiate that physical size. PCI card catalog gives only form factor, not this card's dimensions.
- **Sources:** brief lines 21–22; D1; P1/P2; W1; D3; D4.
- **Options:** (a) keep the brief measurement explicitly provisional and await direct caliper measurement (recommended); (b) use the SVG page dimensions as the physical size (not supported); (c) use generic PCI envelope dimensions as exact board dimensions (not supported).
- **Recommended option:** (a); do not scale D1 by its page size. Dimensions remain unverified by two independent sources.

### R3 — Card name mismatch in Rev 3 documentation
- **Severity:** minor
- **What conflicts:** W1 names OVISLINK LE-8029AS REV:3.0; D3 labels a card LE-8029R REV. 3.0. The setting-sheet drawing shows matching 41907 artwork, boot ROM, JP1/JP2 and connector arrangement; photos align with these.
- **Sources:** W1, D3, P1/P7.
- **Options:** (a) treat D3 as same Rev 3 card documentation with alternate/short model suffix (recommended); (b) exclude D3 entirely.
- **Recommended option:** (a), limited to documented layout and functions; flag uncertainty in attribution.

## Minor findings

### R4 — Photos include two physical units
- **Severity:** minor
- **What conflicts:** P2 and P6/P4 show differing underside barcode labels, 29090306960 vs 29080321053; possible manufacturing/population variation. Board revision and layout match.
- **Sources:** P2, P4, P6.
- **Options:** (a) use P1 and P2 as canonical main-unit faces, other-unit photo only as corroboration (recommended); (b) merge details from both without checking.
- **Recommended option:** (a).

### R5 — Marking/logo rights and exact vector unavailable
- **Severity:** minor
- **What conflicts:** OVISLINK silkscreen and engraved OvisLink mark are clear in photos, but no isolated era-specific wordmark SVG was found. The available CC BY-SA 4.0 SVG is a board-layout drawing, not a logo.
- **Sources:** P1, P7, D1, L1.
- **Options:** (a) reproduce marks from exact-board photographic evidence and treat as trademarks (recommended); (b) use an unrelated/current logo SVG.
- **Recommended option:** (a); don't substitute a different-era/brand logo.

## Review conclusion

Use only the pinned PCI OVISLINK LE-8029AS REV:3.0 board. The evidence supports game-ready visual reconstruction, but overall size and bracket mechanics remain provisional until exact physical measurements are recorded. No FCC identity, unrelated NIC source, or generic ISA-card evidence should be used.
