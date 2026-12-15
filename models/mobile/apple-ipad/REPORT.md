# Reference Report: Apple iPad 1st gen Wi-Fi (A1219)
- Target: iPad (1st gen) Wi-Fi A1219, April 2010
- Scope: exterior only (glass, bezel, display, home button, buttons/ports/slots, back logo + text)
- Use: game-ready three.js exhibit mesh (Computeum), no emulator
- Date: 2026-11-21 | Round 3 (R1 50, R2 64)

## Confidence: 66/100 — workable with assumptions

| Category | Max | Score | Reason |
|---|---|---|---|
| Dimensional data | 25 | 20 | Overall dims verified (Apple, iFixit, Wikipedia). Bezels, corner radius, home button measured from calibrated photos; side button positions agree across 2 photos. Top-edge features, slot positions +-4-8 mm; rim chamfer, back round-over, convexity still unmeasured |
| Ortho/technical drawings | 20 | 5 | None public (Apple legacy drawing 404, patents blocked, no CAD found). Credit for near-orthographic front (I4/I5) and back (I6) photos only |
| Photo coverage | 20 | 16 | Front, back, bottom, right, top (oblique), speaker close-up, rear shell interior, Wi-Fi unit. Still no clean left edge or true side elevation |
| Detail/small features + SVG | 10 | 7 | Traced iPad-1 logo and wordmark SVGs, readable regulatory text (3G unit), speaker mesh. Jack/mic/sleep only oblique |
| Materials/colours | 10 | 8 | Measured RGB for glass, aluminium, logo, home button; finish described (satin, fine grain). Values uncorrected for lighting |
| Mechanical | 5 | 5 | N/A, full |
| Reliability/variant | 10 | 8 | Apple/iFixit specs; Wi-Fi front photo; 3G vs Wi-Fi differences and both FCC IDs documented (A1219 ID from a secondary source). Most photos are still 3G units |
Caps: none. Computed 69, kept conservative at 66.

## What we have
- Dimensions: 242.8 x 189.7 x 13.4 mm, 680 g; measured bezels 18.4 sides / 20.4 top / 20.0 bottom mm; glass corner r ~10.3 mm; home button ~10.8 mm.
- Edge features: right edge rocker 36-58 mm and lock 28-32 mm from top (2 photos); bottom dock centred plus 3 mesh pill slots right of dock; top sleep/jack/mic (rough).
- Wi-Fi vs 3G table; FCC IDs BCG-E2381A (A1219, secondary) / BCG-E2328A (A1337).
- Measured colour table; traced SVGs of back logo and "iPad".
- 27 reference images with licences.

## What's missing (ranked)
1. Rim chamfer, back round-over radius, back convexity: no side elevation, no dimensioned drawing or CAD (none public).
2. Clean top-edge and left-edge photos: sleep (conflict 19-27 vs 11-19 mm), jack, mic positions +-8 mm.
3. Wi-Fi A1219 straight-on back with legible text.
4. FCC exhibit photos (bot-blocked; do not bypass).
5. Colour accuracy (needs a calibrated reference or physical unit).

## How to raise the score (ranked, est. gain)
1. Physical unit: calipers/profile gauge for rim chamfer, round-over, top-edge positions, plus a straight-on side photo (+6 to +8).
2. User downloads FCC BCG-E2381A / E2328A external-photo PDFs in a browser and drops them into reference/ (+3).
3. A Wi-Fi back photo with text (+2).
4. Dimensioned case-maker drawing if one surfaces (rare) (+3).

## Conflicts & caveats
- Speaker slots: accepted, 3 pill slots right of the dock from the front (confirmed in several photos, also iFixit text).
- Sleep button position conflict (front photo vs oblique) unresolved; front photo preferred.
- Pixel measurements +-1-2 mm; corner radius single-source; colour values are photo-derived and lit.
- 3G unit differences: antenna band, top-edge plastic cap, SIM tray (location not verified; Apple support page is generic and conflicting); Wi-Fi has none. Rear-shell interior (I23) shows the 3G-only top notch.
- A1219 FCC ID (BCG-E2381A) from a secondary source (theapplewiki via search), not verified on FCC.
- Traced SVGs are polygon approximations; Apple trademarks, museum reference use. iFixit content CC BY-NC-SA.

## Source list
sources.md (S1-S31), inventory.md (I1-I24).

## Post-review re-score (2026-11-21): ~68/100
Conflicts resolved in decisions.md; gaps unchanged (rim chamfer, back round-over, top-edge positions: flagged estimates).
