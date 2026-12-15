# Review: Apple iPad 1st gen Wi-Fi (A1219) reference set

Reviewed: brief.md, inventory.md, REPORT.md, sources.md, reference/extracted/*, and images I4 (front), I6 (back), I11 (top edge, oblique), I14 (bottom edge). Image checks below were done by eye on downscaled copies plus simple pixel ratios; they are not new calibrated measurements.

Summary: 0 blockers, 5 major, 7 minor. Overall dims are solid. The geometry that decides whether the model looks right (edge thickness, back taper, back text placement) is the weakest part. Brief and inventory disagree on speaker side and need a brief fix.

## Checks that passed

- Overall 242.8 x 189.7 x 13.4 mm: Apple (I1) and iFixit (I2) agree, Wikipedia rounds the same. Units are mm throughout, weights in g.
- Bezel + active area: the sum is not literally 189.7 x 242.8. Values are measured to the glass edge: short axis 148.9 + 2 x 18.4 = 185.7, plus ~2.0 rim per side = 189.7. Long axis 198 + 20.4 + 20.0 = 238.4, plus ~2.2 rim per side = 242.8. It closes within 0.4 mm, but the rim width is itself a low-confidence measure from the same photo, so this is a consistency check, not independent confirmation. See F5.
- Vertical photo scale: I4 body is 762 x ~957 px (aspect 1.256 vs real 1.280), so the 2% vertical compression noted in inventory is real and was corrected for.
- Home button 10 mm above glass edge and 10 mm below active area: consistent with the 20.0 mm bottom bezel.
- Speaker slots, dock: I14 re-measured by eye (dock centre 519 px; slot centres 705/753/799 px; scale ~4.28 px/mm) gives offsets 43.5/54.7/65.4 mm, pitch 11, width ~8.9, dock width ~22.9. This matches the inventory (43/54/65, 10.9, 8.7, 22.7).
- Back logo width: ~125 px of 772 px body in I6 = ~30.7 mm, matches the 30.3 mm estimate.

## Major

### F1. "iPad" wordmark vertical position is wrong in inventory
- Conflict: inventory says wordmark ~17 mm above bottom edge. In I6 the wordmark centre is about 190 px above the body bottom (~970 px) at ~3.9 to 4.1 px/mm, so about 47-49 mm above the bottom. The ~17 mm figure fits the FCC/CE symbol row near the bottom, not the wordmark. Order from bottom in I6: symbols (~21 mm), regulatory text (~28-35 mm), 16GB badge (~40 mm), wordmark (~48 mm).
- Sources: inventory.md dimensions table; I6 (3854), I7 (3855).
- Options: (a) re-measure the whole bottom text block from I6 and replace the inventory row; (b) place by eye in the model. Recommended: (a), a ten-minute pixel measure, and record each element (wordmark, badge, text block, symbol row) as mm from bottom.

### F2. Rim/edge thickness and back convexity are unmeasured but drive the silhouette
- Conflict: 13.4 mm is the maximum depth. I14 shows the aluminium edge band as only ~20 px at ~4.3 px/mm (about 5 mm at the bottom edge, perspective-limited), well under 13.4. The back is described as "slightly convex" with a rounded roll into the rim; inventory also calls the rim "flat vertical band". No radius, chamfer or edge-thickness number exists. REPORT lists this as missing item 1.
- Sources: I12, I14, I17, I23; REPORT.md "What's missing".
- Options: (a) build with estimated edge thickness ~7-8 mm tapering to 13.4 mm at back centre, flag as ESTIMATE; (b) get a straight-on side photo or physical measure (REPORT: +6 to +8 points); (c) ask user to measure a unit. Recommended: (a) now, (b) if the user has or can find a side elevation. Do not treat the thickness as 13.4 mm uniformly (a slab would look wrong in profile).

### F3. Sleep button position: 19-27 mm vs 11-19 mm from right corner
- Conflict: I4 (Wi-Fi, straight-on) gives ~19-28 mm (re-checked: button spans ~77-113 px from the right body edge at ~4.0 px/mm). I11 is an oblique shot of a 3G unit with strong foreshortening, so its ~11-19 estimate is lower quality. The 3G has a black antenna cap across this edge, which could also shift cut-outs, so I11 is not a clean proxy for the Wi-Fi unit.
- Sources: I4, I11, inventory.md.
- Options: (a) use I4: centre ~23 mm, width ~9; (b) average the two; (c) wait for a top-edge photo. Recommended: (a), mark +-4 mm. Edge buttons are ~9 mm wide so a 4 mm error is barely visible at exhibit scale.

### F4. Brief is stale on speaker side and some positions
- Conflict: brief.md says "speaker grille (bottom left)". Photos (I9, I12, I14, I24) and iFixit text all show three pill slots right of the dock when viewed from the front (re-verified in I14). REPORT accepted the photos. The brief also lists "volume rocker + rotation lock (right edge)" without the measured offsets.
- Sources: brief.md; inventory I9/I12/I14; REPORT.md "Conflicts".
- Options: (a) edit the brief to "bottom right of dock, 3 pill slots"; (b) leave and rely on inventory. Recommended: (a), so later stages (build, QA) do not follow the old wording. Note: another agent/stage owns brief.md, so this review does not edit it.

### F5. Active-area numbers are measured but the spec fixes them exactly
- Conflict: 132 ppi and 1024 x 768 give exactly 197.05 x 147.8 mm (also 9.70 in diagonal). Measured is 198 x 148.9, about 1 mm larger on each axis. Inventory cites a "spec ~148 x 197 from a Wikipedia snippet (R1)" but the saved Wikipedia extract does not contain it, so that cross-check is not traceable. Measured 198 vs 148.9 also gives aspect 1.330 (close to 4:3, but the width 148.9 is 0.7% over 148.5).
- Sources: inventory.md dimensions table (active area); apple_ipad_tech_specs.txt (ppi, resolution).
- Options: (a) take the active area from spec (197.05 x 147.8), keep glass outer extents fixed, and derive bezels: side ~18.95, top/bottom ~20.7 each, then re-centre the home button at ~10 mm from glass edge; (b) keep measured values. Recommended: (a). The `display` mesh then has an exact 4:3 UV with no stretch.

## Minor

### F6. Variant: back text comes from a 3G unit and the Wi-Fi FCC ID is doubtful
- Conflict: the wordmark, 16GB badge, regulatory block and logo were traced/read from A1337 photos (I6, I7). The Wi-Fi back must say "Model A1219", have no IMEI, and use A1219's FCC ID. Inventory gives BCG-E2381A for A1219 (secondary source, not fetched, EMC 2311). The A1337 pairing is EMC 2328 <-> BCG-E2328A, so by the same pattern EMC 2311 would suggest BCG-E2311A, not E2381A. The ID is therefore likely mis-transcribed or unverified. The direct FCC lookup failed (S12, S15, S16).
- Options: (a) model the regulatory block as generic small print with "Model A1219" only and no FCC ID digits; (b) use BCG-E2381A as is; (c) user pulls FCC grant PDF. Recommended: (a). At game scale the text is ~1.5 mm tall and illegible anyway. Do not ship an unverified regulatory ID as fact.

### F7. Unit-specific markings in the back photo
- I6 shows a "DEW21 MARKTPARTNER" label above the logo and dirt marks. Do not copy these into textures or the logo trace. Check the traced SVGs (I20, I21) contain none (they were traced from the logo and the "iPad" crop only).

### F8. Top-edge jack and mic positions are low confidence
- Jack ~25-31 mm and mic ~34-40 mm from the left corner, from one oblique 3G photo (I11). +-8 mm. Recommended: build at those values, note ESTIMATE; order (corner, jack, mic, then sleep at far right) is clear from I11.

### F9. Scope gaps (no evidence)
- Left edge (portrait): no photo. Wi-Fi has no SIM tray, so presumably plain; Wi-Fi top edge is plain aluminium, while all top-edge photos are 3G with the black cap.
- Glass-to-rim step/gap, glass edge chamfer, home button recess depth and glyph (rounded-square icon): only front view.
- Hole depths (jack, mic, dock, slots) and dock internals: only visible at the opening. Fine for game-ready if holes are modelled as shallow cavities.
- Antenna band: correctly excluded for Wi-Fi (rule in inventory).
- Options: accept and flag as plain/assumed in NOTES.md. Recommended: accept; none of this is visible at exhibit distance.

### F10. Material and colour values are estimates
- Aluminium roughness ~0.45 and engraved text #3a3532 are marked ESTIMATE. Colours were sampled from lit photos, uncorrected. Recommended: use as start, tune against I13 and I6 side by side in the render stage. Also the 3G back colour in I6 (#9b9a98 to #a3a29f) is a unit with visible wear.

### F11. Photo set is mostly 3G; Wi-Fi coverage is thin
- Only I4 (front), I13 and I24 are confirmed Wi-Fi. The Wi-Fi back text photo is missing (REPORT item 3). Mitigation already in place (same body). Recommended: accept.

### F12. Minor data hygiene
- Inventory says 27 images; file list and sources differ in naming (e.g. `IPad_^_Friends_...` in sources vs `IPad_Friends_...` on disk). Several images are "unreviewed" (I15 to I18) yet cited for taper/profile. Recommended: tidy in credits.txt when written.

## Licence issues for web use

### L1 (major). Attribution and ShareAlike on the CC BY-SA photos and their derivatives
- Conflict: I5-I12, I14, I16, I23 (and the Wikipedia infobox text) are CC BY-SA 4.0 / 3.0. The traced logo and wordmark SVGs (I20, I21) are derived from I6/I7 (CC BY-SA 4.0). If those traces are baked into a texture in a distributed GLB, that texture is an adaptation: attribution and SA apply to it, which may conflict with the rest of the museum assets. Measurements, dimensions and colour values taken from photos are facts and low risk. `credits.txt` is required in the brief but does not exist yet.
- Options: (a) ship traces and credit/licence them (author, title, licence, link, "changed"); (b) redraw logo and wordmark from the PD Apple_logo_black.svg geometry and a font/hand-built outline, using photos only as measurement; (c) drop back graphics. Recommended: (b), cheap and removes the SA coupling; still list all photos used for measurement in credits.txt (BY-SA ones as reference, with attribution as courtesy). Authors on file: Evan-Amos (I4, PD claim), Raimond Spekking (I23, BY-SA 4.0), BrokenSphere (BY-SA 3.0), Yutaka Tsutano (BY 2.0), Scoble (BY 2.0).

### L2 (minor). iFixit content is CC BY-NC-SA
- The teardown excerpt (text) and one photo (`ifixit_teardown_03_*.jpg`) are in the repo. NC may conflict with any commercial use of Computeum. Only the facts (dims, A1219 id) are used. Recommended: delete the iFixit photo from reference/ (not needed), keep facts only with attribution in credits.txt.

### L3 (minor). Apple trademarks
- Apple logo and "iPad" wordmark on the back are trademarks. Museum/reference use is already the pattern in the project (iPhone 4 neighbour). Recommended: keep, add a non-affiliation line in credits and the exhibit text; do not use Apple_logo_black.svg for the model's logo (era mismatch, per inventory I19).

## Dependence on unverified values (summary)

Estimated or single-source values the model depends on: rim ~2.0 mm; aluminium corner radius ~12 mm; glass corner radius 10.3 mm (single photo); edge thickness/back taper (none); wordmark and badge positions (F1); logo centre ~108 mm from top (+-2; I6 gives roughly 106-111 depending on scale choice); jack/mic positions (+-8 mm); sleep position (+-4 mm); dock width 22.7 (+-2); FCC ID (F6); colours and roughness (F10).

## Recommended next actions

1. Re-measure the back text block from I6 (F1).
2. Fix active area from ppi and derive bezels (F5).
3. Decide edge-thickness estimate and flag it (F2).
4. Update brief speaker wording (F4) and sleep position choice (F3).
5. Redraw back logo/wordmark instead of shipping photo traces (L1); write credits.txt; drop the iFixit photo (L2).
