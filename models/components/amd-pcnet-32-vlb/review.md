# Reference review: CNET CN10EBT/VL

## Major findings

### R1 — major — Controller number conflicts with the brief
- **Conflict:** the brief requests Am79C960 on VLB, while AMD’s Am79C960 documentation identifies PCnet-ISA and AMD’s PCnet-32 VLB documentation identifies Am79C965. The Retro Web CNET page also lists Am79C965.
- **Sources:** `brief.md`; S04; S07; S01; S15.
- **Options:** (A) pin CNET CN10EBT/VL as the VLB PCnet-32 target and label the chip Am79C965; (B) search for a nonstandard board literally marked Am79C960 with VLB fingers; (C) pin an ISA Am79C960 board and violate the VLB requirement.
- **Recommendation:** A. This is the only option matching the VLB bus and PCnet-32 architecture; retain the mismatch as a visible caveat.

### R2 — major — No photographic evidence for either PCB side
- **Conflict:** scope requires both PCB sides and visible component layout, but available material is a vector layout only. The layout cannot establish populated parts, solder joints, board revision, connector construction or backside routing.
- **Sources:** S01–S03; `inventory.md` I02–I03.
- **Options:** (A) obtain owner/seller photos of a CN10EBT/VL; (B) use the Micro House drawing as a low-confidence blockout reference; (C) substitute another Am79C965 VLB board.
- **Recommendation:** A. If unavailable, use B only for a rough research placeholder and do not call the result game-ready.

### R3 — major — No dimensions or revision/year
- **Conflict:** there are no CNET-specific PCB dimensions, component envelopes, PCB revision or manufacturing year. Shared VLB/ISA geometry is available, but the card's own length and layout are explicitly required from its photos.
- **Sources:** I06; S01–S04; `brief.md`.
- **Options:** (A) measure a physical specimen or obtain a dimensioned scan; (B) infer proportions from the undimensioned SVG; (C) borrow the Diamond card's length/layout.
- **Recommendation:** A. B may support a labeled estimate; C is variant contamination and should not be used.

### R7 — major — Network connector variant is inconsistent
- **Conflict:** The Retro Web title and structured record call the card “UTP & BNC”, while the matching one-page manual labels CN1 as “AUI transceiver via DB-15 port” and CN2 as UTP. The available vector is not sufficient to resolve whether this is a database transcription error, a related board variant, or a connector substitution.
- **Sources:** S01; S02/S20; S03.
- **Options:** (A) obtain a clear bracket/connector photograph of the pinned specimen; (B) model AUI/DB-15 because it is explicit in the manual; (C) model BNC because it is explicit in the database title/record.
- **Recommendation:** A. Until then, preserve both as alternatives in the reference notes and do not lock the bracket geometry.

## Minor findings and defaults

### R4 — minor — Licence for Micro House assets is unstated
- **Sources:** S02–S03.
- **Default:** keep local reference copies with attribution and do not publish them or bake them into a distributable texture without permission.

### R5 — minor — Exact LED and component positions are not fully resolved
- **Sources:** S02 explicitly says LED locations are unidentified; S03 gives only a layout drawing.
- **Default:** represent LED positions and all unshown component locations as unknown until photographs are supplied.

### R6 — minor — AMD direct-host PDF failures
- **Sources:** S05–S06.
- **Default:** retain the successfully downloaded equivalent S04 and record the failed host attempts; do not repeat retries.

## Review conclusion

The gather package is internally consistent about the CNET model and its VLB/network interfaces, but it is not physically reconstructable at game-ready fidelity. The controller identity conflict and absence of exact two-sided photography are blockers for any model handoff; the report score of 29/100 is appropriate.
