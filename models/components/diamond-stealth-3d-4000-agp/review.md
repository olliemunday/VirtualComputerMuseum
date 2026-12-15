# Review findings

## Blockers

- None for a game-ready reference package. Overall physical dimensions remain unverified, so the package is not suitable for CAD-accurate reconstruction.

## Major

- **M1 — Overall geometry is unscaled.** IMG-KF/IMG-KB show the whole board but contain no calibrated measurement. The AGP standards (AGP10/AGP20) only provide the standardized connector/card interface geometry, not this PCB outline or bracket dimensions. Options: use an exact-card physical measurement (recommended); or make an explicitly estimated game-ready outline by calibrating the preview to standard AGP finger pitch, then label estimates. Never treat the photo's apparent dimensions as directly measured.
- **M2 — Incomplete standard-document verification.** The AGP 1.0 PDF download was truncated and its extracted text did not contain the mechanical section; AGP 2.0 is identified via search results but was not locally inspected. Options: consult a complete specification's §5 mechanical figures (recommended); or limit claims to AGP keying/contact conventions and leave dimensions provisional.
- **M3 — Datasheet unavailable.** The S3 86C357 PDF fetch returned an unsupported content type. Chip dimensions/package and exact SEC SGRAM package details are therefore not independently verified. Options: obtain the datasheet from another supported source (recommended); or model visible package outlines from the photo without claiming exact part dimensions.

## Minor

- **m1 — Logo art is not vector.** Only the card silkscreen photos demonstrate the 1997 Diamond wordmark/Stealth identifier. Modern SVG leads were rejected as wrong-era. Default: reproduce only from the photo or use a texture/decal derived from a legally available source; do not substitute modern branding.
- **m2 — The product catalog is broader than the pinned board.** The Retro Web record contains conflicting generic specs and a gallery with other revisions. The exact target remains coherent in IMG-KF/IMG-KB and the brief. Default: trust the exact board labels, use family catalog data only as a cross-check, and exclude Rev C/F photos.
- **m3 — Image licensing is unspecified.** Contributor photos are not accompanied by a clear reuse licence in the checked record. Default: retain attribution and use only as modelling references; do not redistribute the images.
- **m4 — Project catalog follow-up.** As required by `brief.md`, `3d-web/src/pc-build/catalog.json` currently selects a generic 2 MB ViRGE/GX2 AGP device. When this model lands, the catalog should be switched to a Diamond entry using `stealth3d_4000_agp` and 4 MB. No repository catalog edits were made in this reference-gathering task.

## Consistency checks

- **Variant:** Rev G is visible on the exact front preview; reverse barcode label reads P/N 23220001-406. Rev C and Rev F gallery photos were correctly rejected and moved aside.
- **Chip/memory:** The front preview shows the 86C357 and four SEC SGRAM packages; 4 MB is supported by the pinned brief and card-family record. Do not infer card dimensions from chip count.
- **I/O:** Single DE-15 VGA is visible; no TV-out or other bracket connector is present.
- **Sides and scope:** Component and solder sides both have direct photo coverage. AGP edge and bracket are visible but lack close-ups and exact dimensions.
- **Dimension table:** No impossible sums or unit conversions are present; only standard AGP pitch and thickness values are stated, and neither is presented as a measured property of the full card. Overall dimensions remain missing.
- **Score:** Confidence remains 58/100. The package is useful for a game-ready reconstruction with assumptions, but not CAD-accurate.
