# Review: NES-001 reference pack (Round 4)

Reviewed: brief.md, inventory.md, REPORT.md, sources.md, CHECKPOINT.md, decisions.md, and images PH-001 (FL), PH-005 (BL), PH-007 (Deconstruction-02), NES_patented_design.png (patent sheet 1). Round 3/4 iFixit and Game-Tech images listed in sources.md were not opened. Nothing downloaded. model/ not touched.

## Blocker

**B1. Cartridge slot / open-flap geometry has no measured or unobstructed evidence.**
- Conflict: scope needs the cartridge bay opening, recess and door hinge (brief.md). Evidence is only the un-dimensioned patent Fig. 2 (`reference/NES_patented_design.png`, `reference/round3/nes_patent_sheet-2.png`) plus occluded or non-NA iFixit photos. REPORT.md lists both top-view and dimension gaps as "Critical". Round 4 found nothing new.
- Sources: REPORT.md (Critical 1 and 2), inventory.md (Exposed cartridge slot 72%), sources.md R4 search rows.
- Options: (a) model a broad recess from patent Fig. 2 at estimated scale, labelled approximate; (b) photograph a physical NA NES-001 with flap raised plus calipers; (c) model the door closed only and drop open-state geometry.
- Recommend: (a) now so the pipeline can proceed, with (b) as a follow-up. Do not claim measured slot dimensions.

**B2. Images from unlicensed sites sit in the pack and would ship with the app.**
- Conflict: brief needs a museum web app. Reuse rights are "not established" for iFixit (R3-PH-001 to 009), Game-Tech (R4-PH-001/002), ConsoleArtisan and schiller.net text (sources.md R3/R4). iFixit content is generally CC BY-NC-SA, which the NC clause would block for a museum site. This is my understanding, not verified on the live page.
- Sources: sources.md R3 and R4 tables; inventory.md R3/R4 sections.
- Options: (a) keep them as private reference only and never derive textures, crops or GLB data from them; (b) get written permission; (c) remove them from the repo before publishing.
- Recommend: (a) plus (c) for anything published. Only the patent and Evan-Amos photos may feed textures, and only after M3 is closed.

## Major

**M1. Variant contamination: European Edition evidence used for NA flap and hinge.**
- inventory.md R3-PH-001 and R3-PH-002 are flagged "Close/different: European Edition imprint", and sources.md (iFixit cover guide) says the cover guide is European Edition. These images are still used for "flap pose", "flap underside" and "hinge" coverage. This contradicts inventory.md Variant Match ("all registered photos confirm NA NES-001 ... No PAL ... mixed in").
- Options: (a) mark R3-PH-001/002 comparison-only and remove them from the hinge and flap coverage rows; (b) keep, with a variant caveat in each row.
- Recommend: (a).

**M2. PH-007 is misdescribed: it is an interior view, not an exterior underside.**
- Image `Nintendo-Entertainment-System-NES-Deconstruction-02.jpg` shows the lower shell with the metal shield, wiring harness and blue cartridge connector housing. The power, reset and controller-port openings are seen from inside the shell. inventory.md calls it "exterior underside" and uses it as exterior coverage for power/reset, controller ports, feet and labels. Brief scope excludes internals.
- Options: (a) relabel as internal reference; (b) find a true exterior underside shot for feet and label geometry.
- Recommend: (a) and (b). Feet and underside label rows then drop to "no evidence".

**M3. Eject control in brief and inventory is not on the NES-001 front face.**
- brief.md scope lists "power/reset/eject controls". inventory.md lists "power/reset/eject buttons" with an "eject" grey button. PH-001 (NES-Console-FL.jpg) shows only POWER and RESET on the front face. The cartridge door and latch are the eject function. Only the NES-001 front face was checked, not every view.
- Options: (a) remove eject button from scope; (b) keep and mark it unverified.
- Recommend: (a), after checking PH-001 at full resolution.

**M4. Public-domain licence claimed for Evan-Amos and Wikimedia files without captured licence evidence.**
- sources.md and inventory.md assert "public domain" for PH-001 to PH-007 and LG-001. No file-page licence text is recorded. Wikimedia uploads by this photographer are often under CC BY-SA or similar, not PD. I could not confirm from here.
- Options: (a) open each Commons file page and record the licence line and author; (b) if CC BY-SA, add attribution and share-alike in the app credits.
- Recommend: (a) before any texture or image is published.

**M5. NES wordmark and Nintendo marks: copyright PD does not clear trademark.**
- sources.md and inventory.md mark `NES_logo.svg` "public domain" and note the Nintendo trademark. PD copyright on the SVG file does not license the marks. Logo is still needed for the brief's marking scope. The "Nintendo" arc text and FCC/model label are still missing (inventory.md logo notes).
- Options: (a) use for museum-style identification with a trademark credit and disclaimer; (b) skip the logo and model it as flat unbranded decals; (c) ask Nintendo.
- Recommend: (a) with disclaimer. Record the trademark limit in credits.

## Minor

- **m1.** REPORT.md width "best-fit" is 256 in inventory.md, but REPORT.md keeps the 254–263 range as unresolved. Inventory picks 256 from Dimensions.com (a non-museum website, licence "public domain" is unverified). Recommend: use 256 nominal with ±4 mm tolerance, note the choice in decisions.md.
- **m2.** Depth range 203–205 mm, best-fit 203 (inventory.md) vs 205 (SMG 2007-5024 and 2021-1610/1) vs 203.2 (Gametrog, Dimensions.com). Choice of minimum is unexplained. Recommend: 204 mm mean, or state why 203.
- **m3.** Height: 88.9, 89, 90 mm across sources. Fine. Recommend 89.
- **m4.** Width convention: Gametrog says "8 x 10 x 3.5 inch shell", which may be shell-only; SMG 263 mm "likely over-moulding ridges" is speculation. Ask museum or measure.
- **m5.** CHECKPOINT.md path is wrong (`3d-gather/...` missing `models/`), and it describes refs/photos/ and refs/logos/ paths that partly match. It says "all sources freely available and properly licensed" which M2 and B2 contradict. It lists Henry Ford as a dimension source, which inventory.md does not use. Stale: says 62/100 Round 1.
- **m6.** Top surface: inventory.md coverage table says "Not acquired, 30%", but its own R3-PH-007 and R3-TD-002 rows cover the top. Update the row.
- **m7.** Patent sheet naming: sources.md and inventory.md call `nes_patent_sheet-2.png` "Sheet 1" and `sheet-3.png` "Sheet 2", while the patent header on the image reads "Sheet 1 of 3". Use the file's own sheet number.
- **m8.** R4-PH-001 filename says "top_shell_flap_closed"; inventory describes it as "top shell set aside". Rename or fix caption.
- **m9.** Era: inventory says NA NES-001 "1985–1995". Front-loader production ended before 1995 (NES-101 1993). Verify the end year or drop it.
- **m10.** Patent Fig. 1 and 2 agree with PH-001 on front-face layout (cartridge door, POWER/RESET, LED, ports 1/2 at front right) and PH-005 on rear I/O (AC adapter, CH3-CH4 switch, RF switch, RCA). No conflict found. Positive check.
- **m11.** Rear vents are in brief scope ("side/rear vents") but no rear-vent row exists. PH-005 shows no rear vent. Add a "no rear vent visible" note or check the underside.

## Unverified values the model depends on

| Value | Source | Status |
|---|---|---|
| Width 256 mm | Dimensions.com | single web source, licence unverified; range 254–263 |
| Depth 203 mm | Gametrog / Dimensions.com | best-fit choice not justified; SMG says 205 |
| Height 89 mm | several | ok |
| Weight 2.27 kg | Dimensions.com only | single source; not needed for GLB |
| Slot / recess / tray / hinge dims | none | estimated only (B1) |
| Shell colour "NES grey" / dark-grey trim | visual only | no Pantone or calibrated value; photo colour may vary |
| ABS plastic material | "consensus", unverified | SMG says plastic "unidentified" |
| Red LED | inferred from PH-001 | LED too small to confirm colour at this resolution |
| Black rubber feet | inferred | no photo confirms (M2) |
| Controller port dimensions | none | visual only; no measurement |
| Side vent slot spacing | none | partial visual only |

## Scope coverage (brief.md, exterior only)

| Area | Evidence | Gap |
|---|---|---|
| Shell proportions / bevels | PH-001 to PH-006, patent | no measured bevel radius |
| Front cartridge door and hinge | patent Fig. 2, PH-001, R3-PH-002 (European, M1) | NA hinge detail unverified |
| Power / reset | PH-001, PH-007 (internal view, M2) | exterior shape and size unmeasured |
| Eject control | none | not on front face (M3) |
| Status LED | PH-001 | colour unconfirmed |
| Controller ports | PH-001, PH-007 internal | no dims |
| Rear I/O and labels | PH-005 | label text partly legible |
| Side / rear vents | PH-001, PH-003, PH-004 partial | no dims; no rear vent row (m11) |
| Underside feet and labels | none exterior (M2) | no exterior underside photo |
| Cartridge bay opening | patent Fig. 2 only | B1 |
| Nintendo markings | NES_logo.svg | "Nintendo" arc and FCC/model label missing (M5) |

## Summary by severity

- **Blocker (2):** B1 slot geometry unmeasured; B2 unlicensed images in pack.
- **Major (5):** M1 European-edition evidence used for NA flap; M2 PH-007 is interior; M3 eject control not on NES-001; M4 PD licence unverified; M5 trademark on logo.
- **Minor (11):** dimension choices, stale CHECKPOINT, naming, era, rear vents.

No findings were resolved by this review. Decisions needed from the user: B1 option (a) or (b); B2 keep-private vs remove; M3 eject scope.
