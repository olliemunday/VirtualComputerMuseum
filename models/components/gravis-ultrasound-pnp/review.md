# Review — Gravis UltraSound PnP rev 3.0

## Blocker findings

None for a game-ready exterior blockout. The missing exact solder-side evidence is a major fidelity limitation, but the visible top-side board, standard ISA convention, and fixed-card nature allow a conservative game-ready approximation.

## Major findings

### R-01 — Exact underside is unverified

- **Severity**: major
- **Conflict**: scope requires both PCB sides, but I01 is only the exact rev 3.0 component side. I04 is rev 1.0 and includes an aftermarket memory adapter, so its trace/pad/component layout cannot be transferred to rev 3.0.
- **Sources**: I01/S03, I04/S04, brief scope.
- **Options**: (A) model only visible rev 3.0 top and standard ISA edge/bracket, leaving underside conservative; (B) obtain a clean, straight-on rev 3.0 solder-side scan/photo; (C) infer underside from rev 1.0, risking wrong pads/traces and wrong revision details.
- **Recommendation**: A for current game-ready use; B for a later high-confidence update; never C for visible distinctive detail.

### R-02 — Dimensions are reported but not cross-verified

- **Severity**: major
- **Conflict**: TRW reports 209 × 107 mm, but no independent dimensioned drawing or second measurement was found. The source labels dimensions as width/length, which is ambiguous for a card shown in landscape orientation.
- **Sources**: S01/S02, inventory dimensions table.
- **Options**: (A) use 209 × 107 mm provisionally and label it unverified; (B) measure a physical board or obtain a dimensioned mechanical drawing; (C) scale from the photo alone.
- **Recommendation**: A now, B before CAD-accurate work; avoid C except for proportional placement.

### R-03 — Base PnP vs Pro population must remain explicit

- **Severity**: major
- **Conflict**: sources and photos cover both PnP and PnP Pro under the same FCC ID and board family. I01's rev 3.0 board has empty SIMM sockets and no visible factory RAM array, while I02 is a populated rev 1.0 Pro. The base `gus_pnp` target should not inherit Pro RAM.
- **Sources**: brief, I01/S03, I02/S06, S07, S10.
- **Options**: (A) model I01 as standard PnP with empty sockets; (B) model Pro with 512 KB RAM; (C) make a hybrid.
- **Recommendation**: A; it matches the pinned target and visible rev 3.0 population.

### R-04 — No era-matched SVG silk mark

- **Severity**: minor
- **Conflict**: available Advanced Gravis SVG is late-1990s and is not the printed 1995 `ULTRASOUND PLUG & PLAY` board marking. The exact mark is visible as raster silk in I01 but no usable vector was found.
- **Sources**: I01/S03, I07/S15, S17.
- **Options**: (A) recreate text from the photo as approximate geometry; (B) use no vector mark and rely on raster/reference; (C) use the later Advanced Gravis SVG.
- **Recommendation**: A only if a readable museum close-up is needed; otherwise B. Do not use C for exact-era fidelity.

## Minor findings

- R-05: Connector depth, bracket thickness, screw-hole spacing, and component heights are not dimensioned. Default: use project ISA edge/bracket conventions and conservative package dimensions from standard footprints.
- R-06: Revision 1 and revision 3 photos show family-level component changes. Default: use I01 exclusively for visible component placement.
- R-07: S09 datasheet download resolved to a DatasheetArchive-hosted PDF; permissions are unclear. Default: keep for research, do not redistribute.

## Review conclusion

The target variant is clear enough for a game-ready model if the modeler follows I01 and leaves the underside simple. The two evidence areas most likely to cause visible error are exact backside population/routing and overall mechanical dimensions.
