# 3D Gather Report: BBC Micro Model B + twin 5.25" drive
Target fidelity: game-ready | Scope: exterior only | Use: realtime web GLB | Date 2026-11-21 | Round 3

## Confidence: 64/100 - workable with assumptions   (previous: 58, change: +6; R1 46)
Keyboard layout, key pitch, fascia text and the official case form (exploded isometric drawings) are now well covered. The main case still has no side profile, front/rear heights or slope angle, the width has an unresolved 400/415/425 disagreement, and a round-2 mislabel is corrected: the Cumana photos are the disk interface board, not a drive, so drive evidence is thinner than thought. No cap binds (zero-evidence side profile and drive fronts would cap at 70).

| Category | Max | R1 | R2 | R3 | Reason |
|---|---|---|---|---|---|
| Dimensional data | 25 | 14 | 17 | 18 | Key pitch 19.05 and 6 rows now 2-source plus photo check; 415/410 x 345 x 73 still from B+ manual. No front/rear heights, slope, feet height, port positions; width conflict unresolved; drive dims single-source |
| Orthographic / technical drawings | 20 | 1 | 2 | 5 | Official exploded isometric case drawings (S35): wedge, rear plate holes, feet, vents. Not dimensioned, not orthographic |
| Reference photo coverage | 20 | 11 | 15 | 16 | Two new hi-res top/front photos (2490, 2048 px). No true side, no hi-res underside; drive photos low-res (Cumana files are the interface board) |
| Detail & small features (incl SVG logos) | 10 | 4 | 6 | 7 | Owl SVG (local conversion) plus traceable fascia-text crops; no wordmark vector; front has no Acorn logo |
| Materials / colours | 10 | 6 | 7 | 8 | Sampled sRGB (labelled sampled, uncalibrated); forum RAL for keys unverified; no official case colour code |
| Mechanical | 5 | 4 | 4 | 4 | Static exterior; drive door/latch and key travel undocumented |
| Reliability / variant | 10 | 6 | 7 | 6 | Official manual is B+ (shared case); Type 1 era photos; width conflict and Cumana mislabel lower trust |
| Total | 100 | 46 | 58 | 64 | No cap applies |

## What we have
- Dimensions: 415 (or 410) W x 345 D x 73 H incl feet (S27, S01, S03). Key pitch 19.05 mm (S07 spec; S37 KiCad replica 19.05 steps; photo estimate about 19.2 mm, estimated by 10-key Q..P span against 415 mm width), 6 rows, 74 switches incl BREAK, centre extent 300 x 95.25 mm (CSV in reference/extracted). 4 stick-on feet (S35 parts list).
- Drawings: S35 manual 9.2 and 9.3 (reference/extracted PNGs): exploded isometric of lid, wedge lower case, keyboard pocket, rear plate hole layout, PSU, feet.
- Photos: straight-on front, two new hi-res top/front (I25, I26), left 3/4, rear plate, Econet, keyboard close-ups, Type 1 PCB parts, issue 1/4/7 boards and underside, AND01 single drive (+ lid off), dual-drive stack, Cumana interface board (not a drive).
- Logos: owl SVG, fascia text crops. Variant: early Type 1 B; front reads "British Broadcasting Corporation / Microcomputer System" + owl, no Acorn on front; Acorn text only on rear plate.
- Colours (sampled sRGB, uncalibrated, aged beige): lid #c7b094 (another photo #d8c5a7), front lip #cebd9e, function key #c02c24 (#e96a4a in the CC0 photo), key black #100e0f. Forum RAL claims (S38, unverified): dark keys 8022, f-keys 2009 or 2005, olive arrows/copy 8014.
- Existing 3D/CAD: no full-size Model B case (only micro:bit cases and a miniature).

## What is missing (ranked)
1. Side profile: front/rear heights and slope angle. S35 shows the wedge qualitatively only; S36 key-plane height is derived from assumptions. No clean side-on photo on Commons.
2. Dimensioned case outline and rear-plate hole positions.
3. Drive unit: no usable dual-drive photo set and no AND01 dims; Cumana dual dims single-source.
4. Width resolution (400/415/425) and feet height: a tape measure on a real machine.
5. Official colour codes; wordmark vectors.

## How to raise the score
1. Measure a real Model B (front/rear height, slope, width, feet, key-top height, port positions): +8-10 (to about 73).
2. Side-on photo against a ruler (stardot request or museum visit): +4-5.
3. Photos/dims of a real dual drive with ruler: +2.
4. Pantone/RAL swatch against an unfaded interior of a real case: +1-2.

## Conflicts & caveats
- Round-2 I20 is wrong: "Cumana Floppy Disk System (front/back/open)" and -1/-2/-3 show the Cumana disk interface board, not the drive unit.
- Width: 415 (S27) vs 410 (S01/S03) vs S36 photo analyses implying about 400 and 425.1. S36 authors left it unresolved, and much of their geometry is "typical" not measured. S36 is not independent of S27/Commons photos. Its key plane about 79 mm and flat top assume 5 mm feet and a flat lid; do not treat as measured.
- Key pitch photo estimate has perspective error of a few per cent; S37 is a Cherry MX replica PCB, matches the spec.
- Colour samples depend on unknown white balance and age; forum RAL codes are hearsay.
- S27 is the B+ manual; case shared with Model B but not confirmed by a Model B source.
- Round-1 caveats stand (copyright images, rounded S05/S06, S02 weight error).
- Licences per Commons API metadata: A BBC microcomputer CC0; Acorn BBC Microcomputer PD; UMI/NTM CC BY 2.0; Type 1 parts PD; Cumana and AND01 CC BY-SA 3.0 (Chris Whytehead). Service manual pages copyright Acorn, reference only. dbhq repos MIT (keyboard repo is a fork). Check each file page before redistributing.

## Blocked / failed downloads (need user action)
- eBay https://www.ebay.co.uk/itm/178516136794 (Cumana dual drive): HTTP 403, one attempt, not retried; user could view manually.
- https://retro.russellventura.co.uk/bbc-model-b/: no response (curl 000), one attempt, not retried.
- Science Museum Group (co8033133, co8414730): HTTP 403 in round 2, not retried; dims from snippets only.
- Wikimedia: all round-3 requests 200 with descriptive UA (website only; COMPUTEUM_CONTACT unset). Bumble Bee Flickr still not fetched.

## Source list
See sources.md (S01-S42) and inventory.md.

## Re-score after review + condense: 68/100 — workable with assumptions (previous 64, +4)
Decisions resolved the port, drive, width and variant conflicts (reliability/variant up); rear port x positions, LED centres and keyboard offset now measured from photos. Still open: front height (~45 mm ±8) and slope (~4.6°) are estimates, no dimensioned case drawing, feet and drive details estimated, Cumana size single-source. Remaining gaps need a real machine or a side photo with ruler.
