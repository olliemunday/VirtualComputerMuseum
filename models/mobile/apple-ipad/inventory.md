# Inventory (condensed; sources still in use only. Reconciled numbers: model-brief.md)
Paths under reference/. Variant: W = Wi-Fi A1219, G = 3G A1337 (same body; see differences below).

| id | cat | path | shows | quality | var | licence | areas |
|----|-----|------|-------|---------|-----|---------|-------|
| I1 | specs | extracted/apple_ipad_tech_specs.txt | official dims/weight | high | W+G | (c) Apple, ref only | overall |
| I2 | specs | extracted/ifixit_teardown_excerpt.txt | dims, A1219, glass ~1.18 mm, halves 350 g each | high | W | CC BY-NC-SA (facts only) | thickness |
| I3 | specs | extracted/wikipedia_ipad1_infobox.txt | rounded dims | med | W+G | CC BY-SA | cross-check |
| I4 | photo | images/IPad-WiFi-1stGen.jpg 2060x2520 | straight-on front; edge buttons, sleep button visible | high, near-ortho | W | PD (Evan-Amos) | front, bezel, corner radius, home button, side buttons |
| I5 | photo | images/IPad_model_A1337_without_display-3853.jpg 3360x4094 | straight-on front, display transparent | high | G | CC BY-SA 4.0 | front outline, home button |
| I6 | photo | images/IPad_model_A1337_without_display-3854.jpg 3653x4062 | straight-on back: logo, wordmark, text, antenna band | high, near-ortho | G | CC BY-SA 4.0 | back layout, logo/wordmark trace source |
| I7 | photo | images/IPad_model_A1337_without_display-3855.jpg 3840x2560 | close-up "iPad", 16GB badge, regulatory text/marks | high | G | CC BY-SA 4.0 | lettering, laser-etched text |
| I8 | photo | images/IPad_model_A1337_without_display-3856.jpg | right edge (landscape view): volume rocker + rotation lock near top | high | G | CC BY-SA 4.0 | right edge buttons, rim profile |
| I9 | photo | images/...-3857.jpg | oblique bottom edge: dock centred, 3 speaker slots right of dock | high | G | CC BY-SA 4.0 | bottom edge |
| I10 | photo | images/...-3858.jpg | right edge: long rocker + small round lock switch near top | high | G | CC BY-SA 4.0 | right edge |
| I11 | photo | images/...-3859.jpg | oblique top edge: sleep (near right corner), mic hole, 3.5 mm jack near left corner, black plastic antenna cap band | high | G | CC BY-SA 4.0 | top edge |
| I12 | photo | images/Volume_Speaker_of_The_1st_iPad.jpeg 1600x923 | bottom-edge close-up: 3 pill slots with fine mesh, dock at right, flat vertical rim, rounded back-to-rim edge, corner | high | G/unk | CC BY-SA 4.0 | speaker, rim profile, corner |
| I13 | photo | images/Original_iPad_wi-fi_and_wi-fi_3G.jpg | Wi-Fi (plain back) and 3G backs side by side, oblique | high | W+G | CC BY 2.0 Yutaka Tsutano | W vs G, taper |
| I14 | photo | images/IPad_First_Gen.jpg | bottom edge dock + slots, front glass, home button | high | W/unk | CC BY-SA 4.0 | bottom edge |
| I15 | photo | images/64_GB_iPad_underside_2.JPG | oblique back corner/edge roll-over (underside_1 removed) | med-high | G | CC BY-SA 3.0 BrokenSphere | back taper, qualitative |
| I16 | photo | images/Wikipedia_1st_gen_iPad_iPad_Mini_03_2013_6246.jpg | iPad 1 vs iPad mini, front, top edge context (6251 removed: near-duplicate) | med | W/unk | CC BY-SA 4.0 Mariordo | context, scale |
| I17 | photo | images/IPad_1_and_2_profile-no-background.jpg | low-angle edge strip (profile.jpg removed) | low-med | unk | CC BY 2.0 Scoble/Pattafix | profile only qualitative |
| I18 | photo | images/1st-Gen-iPad-WiFi-iBooks.jpg 3300x2460 | clean landscape Wi-Fi front on white, home button right, rim/corner | med-high | W | PD (Evan-Amos) | front cross-check |
| I19 | logo | Apple_logo_black.svg | generic Apple logo | med | era mismatch | PD, trademarked | kept, NOT for use (D L3) |
| I20 | logo | ipad1_back_apple_logo_traced.svg | our trace of I6 logo (248x293 px source, h/w 1.18, polygon, 2 loops); rendered and checked | med (jagged ~1 px) | G logo = same inlay | derived from CC BY-SA 4.0 photo; Apple trademark | back logo |
| I21 | logo | ipad1_back_ipad_wordmark_traced.svg | our trace of "iPad" from I7 (504x216 px, 8 loops incl. counters); rendered and checked | med | G text same | as above | wordmark |
| I23 | photo | images/IPad_model_A1337_-_back_cover_with_Wifi_antenna-4612.jpg 2514x3338 | inside of rear shell: flat rim wall/flange, ribbing, bottom dock + 3 slot cut-outs, top notch (3G antenna), right edge button cut-outs | high | G | CC BY-SA 4.0 Raimond Spekking | shell structure, 3G vs Wi-Fi |
| I24 | photo | images/IPad_Friends_-_Flickr_-_Yutaka_Tsutano.jpg 4752x3168 | Wi-Fi 64GB iPad on desk, oblique front + bottom-right edge slots, boxes | med | W | CC BY 2.0 | Wi-Fi confirmation, slot layout |
| I22 | script | scripts/trace_logo_wordmark.py | tracer (own code) | | | | |

## Wi-Fi A1219 vs 3G A1337
| feature | Wi-Fi | 3G | evidence |
|---|---|---|---|
| back top | plain aluminium | black plastic antenna band across top of back, wraps over top edge between sleep button and jack (about 62% of width on back) | I6, I11, I13 |
| back text | Model A1219 (text not close-up read) | Model A1337, IMEI, FCC ID BCG-E2328A | I7 |
| weight | 680 g | 730 g | I1 |
| SIM tray | none | on left edge (portrait) per general knowledge: NOT verified in our photos | -- |
| everything else (glass, bezel, home button, dock, speaker slots, buttons) | identical | identical | I4/I5, I13 |
Model rule: build Wi-Fi: no antenna band, no SIM tray.

## Variant IDs
Wi-Fi A1219: FCC ID BCG-E2381A (secondary, via theapplewiki search result; EMC 2311). 3G A1337: BCG-E2328A (printed on our I7 photo; EMC 2328).

## Colours (measured from photos, uncorrected lighting; use as a starting point, tune in render)
| surface | sample | RGB / hex | source |
|---|---|---|---|
| black glass bezel | mean | (24,27,26) #181b1a top; (20,22,20) #141614 left | I4 |
| home button face (dark) | mean | (18,19,19) #121313 | I4 |
| screen (off, reflection) | mean | (74,80,84) #4a5054 | I4 (reflective, not a base colour) |
| aluminium back, diffuse regions | mean | (155,154,152) #9b9a98 to (163,162,159) #a3a29f; edge shading down to #94938f | I6 |
| aluminium rim highlight (front view) | mean | (223,221,219) #dfdddb (specular) | I4 |
| back Apple logo (black glass inlay) | mean | (33,33,31) #21211f | I6 |
| engraved text | dark grey-brown, matte, fine laser etch | ~#3a3532 est., visual only | I7 |
Finish: satin bead-blasted/anodised aluminium with a fine matte grain visible in I7; neutral to slightly warm grey. Metalness 1, roughness about 0.45 (ESTIMATE).

## Dimensions
Scale rule: horizontal px/mm from body width 189.7 mm (I4: 1932 px incl rim = 10.18 px/mm). Vertical scale from same photo is ~2% smaller (perspective/crop): treat all pixel numbers as +-0.5 mm best case, +-1-2 mm realistic.

| measurement | value | unit | sources | verified>=2 |
|---|---|---|---|---|
| height | 242.8 | mm | I1, I2 (I3 243) | yes |
| width | 189.7 | mm | I1, I2 (I3 190) | yes |
| depth | 13.4 | mm | I1, I2 (I3 13) | yes |
| weight Wi-Fi | 680 | g | I1, I3 | yes |
| display | 9.7 in, 1024x768, 132 ppi | | I1 | single |
| active area | 147.8 x 197.05 (spec, D F5; pixel measure 148.9 x 198 overruled) | mm | spec 132 ppi | decision |
| front glass thickness | ~1.18 | mm | I2 | no |
| side bezel (glass edge to active area) | 18.95 (D F5; pixel 18.4 overruled) | mm | spec-derived | decision |
| top bezel | 20.675 (D F5; pixel 20.4 overruled) | mm | spec-derived | decision |
| bottom bezel | 20.675 (D F5; pixel 20.0 overruled) | mm | spec-derived | decision |
| visible aluminium rim width on front (outside glass) | ~2.0 (20-22 px) | mm | I4 pixel | measured, low |
| glass outline corner radius | 10.3 (+-0.7); fit r=105 px, circle model matched inset at dy=20 and 60 px | mm | I4 pixel | single |
| aluminium outer corner radius | ~12 (ASSUMPTION: glass r + ~2 mm rim) | mm | derived | no |
| home button diameter | ~10.8 | mm | I4 pixel (bounding ~110 px) | single |
| home button centre | ~10 mm above glass bottom edge, ~10 mm below active-area bottom, horizontally centred | mm | I4 | single |
| dock connector | centred on bottom edge (centre offset ~0), slot width ~22.7 | mm | I9, I14 (oblique, +-2) | yes (2 photos for centring), width single |
| speaker slots (3 pill slots w/ mesh) | pitch ~10.9, width ~8.7 (width:pitch 0.8 confirmed in I12); centres ~43, 54, 65 mm right of centre as seen from front | mm | I14 estimate; I9 gives ~37 mm for first slot (oblique, perspective) | partial, +-4 mm |
| volume rocker | ~36-58 mm from top edge, on right edge | mm | I4 pixel (39-58), I10 fraction (36-58) | yes |
| rotation lock switch | ~28-32 mm from top edge, small round switch, right edge | mm | I4 (~31.5), I10 (~27-32) | yes |
| sleep/wake | top edge near right corner, ~19-27 mm from right corner, width ~9 | mm | I4 (front, straight-on); I11 oblique suggests ~11-19: conflict | no (conflict) |
| 3.5 mm jack | top edge, nearest the left corner, ~25-31 mm from left corner (LOW confidence, oblique) | mm | I11 | no |
| mic hole | top edge, inboard of jack, ~34-40 mm from left corner (LOW confidence) | mm | I11 | no |
| back "iPad" wordmark | 12.8 x 5.6, centred, centre 48.7 mm above bottom (re-measured, I6) | mm | I6 | measured |
| back Apple logo | 30.5 x 36.0 mm, centred, centre ~110.8 mm from top (re-measured, +-1.5) | mm | I6 | measured |
| 16GB capacity badge | rounded rectangle under wordmark | | I7 | -- |
| rear shell wall (inside) | flat rim wall with flange, ~2-4 mm thick (ESTIMATE from I23 at ~6.9 px/mm) | mm | I23 | no |
| thickness profile | rim is a flat vertical band, back rolls over into rim with a rounded edge; no thickness numbers, back appears slightly convex; "steps" inside rear case (iFixit) not exterior | | I12, I17, I2 | qualitative |

Note: wordmark/logo rows above updated in the condense stage; rim/taper estimate per decisions F2. Full reconciled table: model-brief.md.
