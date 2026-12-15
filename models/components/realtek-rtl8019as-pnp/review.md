# Reference review — Realtek RTL8019AS ISA Ethernet card (NE2000 PnP)

Review covers gathered evidence only. No model was made.

## Blocker findings

### R1 — No exact board can be pinned
- **Severity:** blocker
- **Conflict:** The brief requires a single physical ISA PCB with clearly visible RTL8019AS and high-resolution photos of both sides. No qualifying candidate was found. Vendor, model, PCB revision, year and silk therefore remain unknown.
- **Sources:** `brief.md`; `sources.md` Round 1 and Round 2; The Retro Web catalog search.
- **Options:** (a) locate an attributable both-sides photo pair and pin that exact board (recommended); (b) choose a board from a single-side or generic NE2000 photo, which cannot satisfy the brief.
- **Recommended option:** (a). Do not model until exact board identity and both sides are evidenced.

### R2 — No board dimensions or exact mechanical drawing
- **Severity:** major
- **Conflict:** No physical dimensions, bracket drawing, side view, or exact card mechanical source was gathered. The sibling ISA note is permitted for interface conventions only and cannot supply this card's length or layout.
- **Sources:** `../diamond-speedstar-pro-vlb/reference/NOTES.md`; `sources.md`.
- **Options:** (a) obtain direct measurements or a dimensioned drawing of the pinned card (recommended); (b) assume generic ISA-card dimensions, fabricating board-specific geometry.
- **Recommended option:** (a); keep scale and outline unknown.

### R3 — Chip datasheet not retrieved
- **Severity:** major
- **Conflict:** The RTL8019AS datasheet is needed for controller package dimensions and markings, but searches did not locate a usable document. No package geometry is claimed.
- **Sources:** `sources.md` datasheet searches.
- **Options:** (a) retrieve a verifiable Realtek datasheet or reputable archival copy (recommended); (b) estimate from an image or another controller datasheet.
- **Recommended option:** (a); do not substitute RTL8029AS or unrelated package data.

## Review conclusion

The target bus remains ISA as specified: the project target is 86Box ISA `ne2kpnp` and the requested controller is RTL8019AS. No photographed physical card was established; do not drift to PCI RTL8029AS or treat this card family as one pinned variant. R1 blocks modeling.
