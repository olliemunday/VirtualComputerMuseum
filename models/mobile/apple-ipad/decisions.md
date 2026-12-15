# Decisions (override raw sources)

User answers:
- **F2 back taper**: estimate. Edge band ~7-8 mm at the rim, tapering to 13.4 mm at back centre. Flag as estimate in NOTES.md.
- **F3 sleep button**: use straight-on Wi-Fi photo (I4): centre ~23 mm from top-right corner, +-4 mm.
- **F5 screen**: use spec. Active area 197.05 x 147.8 mm (1024x768 at 132 ppi). Derive bezels: side ~18.95 mm, top/bottom ~20.7 mm, so glass 185.7 x 238.4 + 4.0/4.4 mm rim = 189.7 x 242.8.
- **L1 back logo**: keep traced Apple logo and "iPad" wordmark SVGs; credit the source CC BY-SA 4.0 photos with attribution and ShareAlike note in credits.txt (wordmark and logo textures are an adaptation under that licence).

Defaults applied (minor/major items, user may object):
- **F1**: re-measure wordmark position from I6 (3854): "iPad" ~48 mm above bottom; the ~17 mm figure is the FCC/CE row. Back text block order/heights re-measured from I6.
- **F4**: brief corrected: speaker is 3 pill slots on the bottom edge to the RIGHT of the centred dock connector as seen from the front (offsets 43.5, 54.7, 65.4 mm from the dock centre), not bottom-left.
- **F6**: back small print generic, "Model A1219", no FCC digits (Wi-Fi FCC ID unverified).
- **F7**: no unit-specific etching ("DEW21 MARKTPARTNER") or dirt in textures.
- **F8**: jack and mic positions +-8 mm; use best estimate, flag.
- **F9/F11**: left edge, rim chamfer, home button recess depth, hole depths are assumptions. Wi-Fi model: plain aluminium back, no antenna band, no SIM tray.
- **F10**: aluminium roughness ~0.45, metalness 1; colours from inventory are a starting point to tune in the render.
- **L2**: delete the CC BY-NC-SA iFixit photo, keep facts with attribution.
- **L3**: trademarks: follow the iPhone 4 precedent, add non-affiliation line to credits.txt. Do not use generic modern Apple_logo_black.svg.
- **F12**: fix filename mismatches between sources.md and disk during condense.

Condense stage 2026-11-21 (removed: reason):
- removed 64_GB_iPad_underside_1.JPG: redundant with I6 (3G back, darker, same view).
- removed Wikipedia_1st_gen_iPad_iPad_Mini_03_2013_6251.jpg: near-duplicate of 6246, lower resolution.
- removed IPad_1_and_2_profile.jpg: crowd photo, duplicate source of the kept no-background strip.
- removed IPad_1_vs_iPad_2.jpg: iPad 2 content and a sticker over the back, no unique info.
- removed IPad_in_Black_Case.jpg, IPad_with_extensive_fingerprints_and_smudges.jpg, 64_GB_iPad_in_case_1.JPG: in a case, edges hidden.
- removed IPad_-_iPhone_keyboard.jpg, Size_comparison_between_an_Macbook_iPad_and_iPhone.jpg: no useful geometry beyond I4/I14.
- removed ifixit_teardown_03_JHQxSrLtoRqEKrfA.jpg: CC BY-NC-SA photo (L2), not needed.
- no PDFs or docs to extract: reference/extracted/ already held the three text extracts (verified non-empty); no downloaded originals deleted for that reason.
- kept, not for use: reference/Apple_logo_black.svg (L3 era mismatch).
- re-measured from I6 (F1): wordmark 12.8 x 5.6 mm centre 48.7 mm above bottom; logo 30.5 x 36.0 mm centre 110.8 mm from top; small print y 26.9-33.9 mm; symbol row y 20.0-24.2 mm; scales 16.4 px/mm horizontal, 15.97 px/mm vertical. Supersedes 108 mm logo estimate.

## Checkpoint B feedback (2026-11-21)
- User: back needs to be more rounded and stick out more. Keep overall depth 13.4 mm: shorten the rim wall, bigger roll-over radius, dome the whole back smoothly from the edge to a centre apex (no flat centre, no creases).
- User (finish stage): Home Button must be flush with the glass front surface, not inset/recessed. Keep it a separate named object; a tiny gap/seam ring around it is fine, face at same z as glass front (13.4 mm).
- User: Home Button edge/lip stays flush with glass (z 13.4), but restore the earlier concave dish curve across the face (was 0.15 mm deep at centre). No renders wanted; user inspects the .blend.
