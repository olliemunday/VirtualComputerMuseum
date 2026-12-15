# Review: BBC Micro Model B + twin drive (reference pipeline, round 3)

Reviewer pass over brief.md, scope.md, inventory.md, REPORT.md, sources.md and the files in reference/ (service manual drawings, rear plate, underside, left 3/4, AND01 front, Cumana flat dual, issue 7 board, key-centre CSV). Severity: blocker = modelling would proceed on a wrong or unusable basis; major = likely visible error or legal exposure; minor = tidy or low risk.

Not independently verified: S27 text itself (the PDF could not be text-extracted here; no pdf tools in this environment), S01/S30 Science Museum snippets (403), S36 repo contents. Anything labelled "from sources.md/inventory.md" is a record check, not a re-measurement.

## Blockers

### B1. Port locations in brief.md do not match the hardware (scope blocker for rear plate)
- Conflict: brief.md lists "rear/side ports (cassette, RGB, video, 1MHz bus, user port, printer, Econet gap)". The rear plate photo (images/wc_BBC_Micro_Model_B_rear_ports.jpg, I17) shows only: UHF out, video out (BNC), RGB (DIN), RS423 (DIN), cassette (DIN), analogue in (15-pin D), Econet hole, plus two long vent slots between the sockets. The underside photo (images/ca_bbc_iss1_underneath.jpg, I08) shows 1MHz bus, user port, printer, disc drive and Tube connectors on a recessed strip under the front lip of the base, not on the rear. No source documents a mains inlet or fuse position; the rear edge of the I17 photo shows something at the far right but it is cropped.
- Sources: brief.md, I17, I08, S35 p81 drawing.
- Options: (a) rewrite the brief: rear = 7 items in the I17 order, underside front strip = 5 connectors (mostly hidden, model as dark recessed strip with labels only); (b) model the underside connectors as real cut-outs. Recommended: (a), with the left-to-right order (seen from behind) UHF, video, RGB, RS423, cassette, analogue in, Econet. Do not use the brief's order. Mains inlet/fuse position stays TBC (see M6).

### B2. Drive unit evidence is mislabelled and the scope is not decided
- Conflict: REPORT.md says no usable dual-drive photos and lists a "dual-drive stack" photo; inventory I07 says "boxed set + dual drive context". Checked: images/ca_bbc_b_dual_drives_6502_copro.jpg shows a boxed machine, manuals and leaflets only, no drive. I20/I29 Cumana "front/back/open" files are the disk interface board (correct in I29/REPORT, but I20 row in the inventory is still uncorrected). Meanwhile I09 (images/ch_cumana_flat_dual_drive.jpg) is called "poor (27 KB)" but is a clean straight front/top view of the Cumana flat dual: two horizontal slots, black bezel, per-drive "Drive 0 / Drive 1" labels, black lever latches. It is the best drive image in the set and is understated. Only dimensions are S09 (320 W x 51 H x 312 L, single source, magazine ad). AND01 (I21/I30) is a single drive, 640 px, no dims, and carries a "BBC microcomputer 100" label with the owl, so it is a different design from the Cumana. The brief says "Acorn-style twin drive (e.g. Cumana/Acorn dual drive)", which blends two designs.
- Options: (a) fix brief to "Cumana flat dual" only, trace form from I09, size from S09; (b) model a twin AND01-style pair, needs dims that do not exist; (c) drop the drive from this model and defer. Recommended: (a). Correct I07, I20, REPORT line 21 and the REPORT confidence reasoning (drive evidence is thin but not zero). Mark LEDs and rear panel as unverified: the datasheet claims a front LED per drive but I09 shows none visible.

## Major

### M1. Case width conflict: record is internally inconsistent and the reasoning is incomplete
- Stale values: inventory.md still contains the round 1 table (lines 21-35) with "Case depth 410 / Case width 345 / verified yes (3-4 sources)", directly above the round 2 correction (width 410-415, depth 345) and the round 3 table (width 415 with CONFLICT). sources.md S01 still reads "(H x D x W per snippet)" and S02 "L410 W345". These are the round 1 swapped values and could be picked up by a build script. REPORT.md itself is correct (415 W x 345 D x 73 H) and has no swapped values.
- Reading of sources: S01's "75 x 410 x 345" is most plausibly H x W x D (Science Museum convention), and S30's other listing "76 x 345 x 412" is the same order broken either way, so S01/S03 410 is a width, not a depth. S02's "L410" is ambiguous. S04 "409 x 358 x 78" gives depth 358 which exceeds 345 by 13 mm, possibly including front or rear protrusions.
- New cross-check (arithmetic, from I25 in inventory.md): the photo scale was set from 415 mm and gave a key pitch of 19.2 mm. If pitch is really 19.05 (S07, S37), the same pixels imply a width of 415 x 19.05 / 19.2 = about 412 mm. That sits between 410 (S01/S03) and 415 (S27), and is evidence against both 400 and 425. The row pitch of 19.4 mm in the same photo is more likely perspective than a true non-square pitch, because S07 and S37 say 19.05 both ways.
- S36's 400/425 figures come from a derived, partially "typical" analysis that is not independent of S27 and the Commons photos; the authors did not resolve them either.
- Resolution options: (a) 415 x 345 x 73 (official, but a B+ manual); (b) 412 mm (photo-consistent); (c) 410. Recommended: 415 mm outer width, 345 depth, 73 height as the base and treat 410-415 as a +/-5 mm uncertainty. Delete or mark SUPERSEDED the round 1 table and the S01/S02 stale labels, and put one canonical dimension table in the brief or inventory.

### M2. Height 73 mm vs a wedge: no front/rear heights, and S36's key-plane value contradicts the drawing
- 73 mm "including feet" (S27) is a single overall figure. Other values 65, 66, 75, 76, 78, 80 are explained in the inventory only as "front edge or rounding", which is a guess. The S35 exploded drawing (p79) and the left 3/4 photos (wc_BBC_Micro_left.jpeg) clearly show a wedge, rear tall and front low, with the keyboard recessed in the lid.
- S36 derives the key plane at about 79 mm above the table. That is above the stated 73 mm overall height, which is impossible for a wedge in which the rear is the tallest point and the keys are lower than the rear lid. S36 models a flat top with upright front and rear; the report already warns not to trust it, but inventory line 87 still lists "about 79 mm" in the dimensions table. Remove it from the table.
- Options: (a) assume rear top = 73 mm incl feet, front top height estimated from the S35 drawing and left photos using proportion, and flag front height as +/-8 mm; (b) measure a real machine; (c) use 65/66 (S02/S03) as the front lip height, which is a plausible reading but unproven. Recommended: (a) now, with front height recorded as an estimate in the model script header, then (b) to close it. Reviewer prior (not sourced): the front lip is roughly 40 to 55 mm; replace with measurement. Slope angle then follows from depth and the two heights, do not model a nominal angle.

### M3. Variant statement conflicts between brief and evidence
- brief.md says "issue 7-era case, 1981-84" and "Acorn/BBC badges"; it also says "black function keys red" (typo). Evidence: the front fascia carries only "British Broadcasting Corporation / Microcomputer System" and the owl; there is no Acorn logo on the front (inventory I24, REPORT). Acorn appears only as text on the rear plate ("Designed by Acorn Computers Limited, Cambridge, England (c)1981 Registered design") and on a keyboard PCB (I18). The Acorn branding photo is not a case badge. The only issue 7 evidence is a PCB photo (ca_bbc_iss7.jpg); no case or keyboard type is proven for issue 7. All good photos show Type 1 (Futaba) keyboards and the early fascia text. Deskthority (S16) says Type 2+ are SMK; I19 downloaded an SMK photo that does not match the model.
- Options: (a) declare variant "early Type 1 Model B, Futaba keys, 1981-82 fascia", drop "issue 7" and "Acorn badge" from the brief; (b) keep issue 7 and add a keyboard type check. Recommended: (a). Scope text "Acorn logo" becomes "rear plate Acorn text, optional". Fix the typo ("function keys red, other keys black"). Function keys in the photos are red-orange; BREAK is dark (I01, left.jpeg), consistent with inventory.
- Minor sub-issue: scope.md says "MOS 1.20, BASIC II" which is software and does not confirm hardware issue; fine for emulator, not a case variant source.

### M4. Licence exposure for realtime web use
- Owl and fascia mark: BBC/Acorn trademark and copyright; the vector (domesday86) is under a site-level CC BY-SA 4.0 footer that does not clearly cover the mark itself (inventory I23 notes this). Rear plate "Acorn Computers Limited" wordmark and the Cumana label logos are trademarks too. For a museum reproduction this is usually tolerated but is not licensed.
- CC BY-SA photos: I17 (rear ports, CC BY-SA 2.0), Cumana/AND01 (CC BY-SA 3.0), Econet and KBD (CC BY-SA 4.0 per metadata). Using them only as measurement references creates no obligation, but projecting them into baked textures would make the texture an adaptation under share-alike. Several rows are "PD per Commons (verify)" (I15) or have unverified rights (S11, I07, I08, I09 copyright, reference only, all rights reserved).
- Copyright, reference only: service manual drawings (S35, S27), Cumana datasheet ad, Centre for Computing History and classicacorn photos. Science Museum photos are CC BY-NC-SA per S01; non-commercial, avoid.
- MIT: dbhq key centres (S37, fork, (c) 2023 Dominic Beesley, S36 repo): positions are factual data but credit anyway.
- Options: (a) textures hand-painted or procedural, using only CC0/PD photos (A BBC microcomputer CC0, Acorn BBC Microcomputer PD) for colour sampling; owl and legends re-traced as vector, with a trademark notice; credits.txt lists every used and reference-only source; (b) include CC BY-SA photo-derived textures and attach the share-alike licence to the texture files. Recommended: (a). credits.txt does not exist yet in the model folder (brief requires it); it needs: per source, author, licence (CC0, PD, CC BY-SA 2.0/3.0/4.0, MIT), "reference only, not redistributed" for copyrighted items, a trademark line ("BBC, the owl mark, Acorn and Cumana are trademarks of their owners; this model is an unofficial museum reproduction"), the CC BY-SA attribution text for I17 and the drive photos if used even indirectly, and the MIT notice.

## Minor

### m1. Key layout: 74 keys, 6 rows, 19.05 vs 19.2
- Checked: the CSV has 74 centres; rows by y: 11 (f0-f9 plus BREAK), 16, 16, 15, 15 and 1 (spacebar); y step 19.05, extent 300.0 x 95.25 mm. This agrees with the 6-row, 74-switch statement and the photo layout. S07's 73 is the design spec, S04's 74 counts BREAK. Pitch 19.2 (I25) is within the photo error and also circular, because the scale came from the 415 mm width (see M1).
- Residual risk: S37 is a Cherry MX replica, not the Type 1 Futaba plate. Spacebar and the wider keys (Return, Shift, Shift Lock, Tab) have real sizes not captured by centres alone. Recommended: use the CSV centres, 19.05 pitch, and take key widths from I26 and I25; state the pitch as 19.05 (spec) in the script.

### m2. Fascia and left-panel details inconsistent across photos
- Vent slots counted as 6 (I01) and 7 (I15/I25) in the inventory; the left photo shows 7 slots. Recommended 7, check on I26.
- The ribbed black block left of the keyboard is described as a "cassette motor/LED slider panel" (I01) and as an empty/blank panel (I15). Photos show a raised ribbed block. Function not documented in the references; model as a ribbed block, no feature claims.

### m3. Wedge profile and rear plate agree qualitatively with the drawings
- S35 p79 shows the wedge (tall rear, low front), lid and lower case split near the base, front lip, keyboard recess, and rear plate recessed below the lid overhang; I17 matches (black plate, recessed, slots under the lid lip). The drawing does not show rear port positions numerically, so port spacing must be scaled from I17 (perspective view, slight foreshortening) against the 415 mm width; record the estimate. Feet: 4 stick-on domes confirmed by parts list and visible in the underside photo; height 5 mm is a typical value, not measured.
- Underside: the I08 photo shows feet near the front corners and a screw row along the connector strip; screw count under the lid (2 rear, 2 under, S08) not independently seen.

### m4. S27 is the B+ manual
- The 415 x 345 x 73 figures come from B+ service manual Sec 2. The B+ shares the case in the report's reading, but no Model B source confirms it. S01/S03 (410 x 345) give some cross-support. Low risk, note it in the model header.

### m5. Colours
- Case: #c7b094 (I25) vs #d8c5a7 (I26) vs a greenish grey cast in left.jpeg; function key #c02c24 vs #e96a4a; key black #100e0f. All uncalibrated, aged. RAL codes are forum hearsay (S38). Recommended: pick a single base (warm beige, about #cdb99b), record it as an estimate, and keep key colours as two named parameters.

## Unverified or estimated values the model will depend on (summary)
- Front height, slope angle, rear plate port x positions, vent slot sizes, front lip profile, bevel radii: estimates only.
- Feet: diameter and height 5 mm: unverified. Count 4: verified.
- Case width 410-415, with 412 photo-implied: estimate band, +/-5 mm.
- Key pitch 19.05: spec and CSV; photo 19.2 is an error value, not a second measurement.
- Key plane height, key travel, key cap heights: not documented (S36 79 mm rejected).
- Cumana dual 320 x 51 x 312: single source, one ad; front LED and rear panel layout: not seen.
- Colours: sampled, not calibrated.
- Mains inlet/fuse position and the right side panel: not documented in any reference.

## Suggested actions before modelling
1. Rewrite brief.md: variant (early Type 1 B), ports (rear 7 items, underside strip 5 connectors), drive = Cumana flat dual, remove "Acorn badge" and "issue 7", fix the red-key typo.
2. Mark the round 1 tables in inventory.md and the S01/S02 notes in sources.md as SUPERSEDED; add one canonical table (W 415, D 345, H 73 rear incl feet, front TBC).
3. Correct I07, I09 and I20 descriptions and the drive paragraph in REPORT.md.
4. Create credits.txt with the sources above; keep all CR items out of baked textures.
