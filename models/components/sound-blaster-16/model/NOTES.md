# Creative Sound Blaster 16 — CT1740

Non-PnP ISA16, component silk **049251**, fab legend **CT409F**, modeled from the yargoro front/back photos (PH01–02). Uses the common photographed non-ASP configuration: empty ASP socket and empty Wave Blaster header. PH06 and PH10 show the alternate CT1740 with a soldered CT1748A and no socket; it is not modeled. The visible mixer mark is CT1745A, per PH01. This is not a CT1750 or a later SB16 board.

The model includes both boardsides, ISA finger tabs with side-specific plating, CT1741, CT1745A, CT1746B, Yamaha YMF262-M and YAC512-M, CT1701, TEA2025B, regulators, logic, crystals, jumpers, Panasonic CD-ROM and audio headers, passives and fasteners. PH05 and the secondary oblique `_4` photo show **three** external 3.5 mm jacks, not four as stated in the photo inventory. TH99 agrees: line in and mic in above the thumbwheel, speaker out below it, then a female DA-15 game port. The jacks have black external collars with recessed gold contacts. The wheel is fixed geometry.

## Dimensions and evidence

All sizes are in mm. No physical CT1740 was measured for this model.

| Feature | Model size | Basis |
|---|---:|---|
| PCB length, far edge to bracket inner face | **209 (estimated, ±8)** | DOS Days PH04 calibrated at 2.54 mm finger pitch; Commons PH03 gave about 202. PH04 also yields 106 mm height, within 1 mm of the generic 106.68 mm ISA height, so it was preferred. No published CT1740 length. See `../review.md` R2 and `../reference/extracted/measurements.md`. |
| PCB height to finger bottom; FR4 thickness | **106 × 1.6 (estimated)** | PH04 height; conventional FR4 thickness, not measured here. PH03 height estimate was 104. |
| ISA interface | 2.54 pitch, 7.62 tab depth, 26.0 inner face to A1, 23.6 to tab end | IBM 5150 TRM / JayesonLS via `../../diamond-speedstar-pro-vlb/reference/NOTES.md`; outline outside the interface and plating population are photo-derived. The ISA16 extension is separate from the 8-bit tab; no VLB geometry. |
| ISA steel bracket | 120 foot-to-tip × 18.4 wide × 0.7 thick | Project ISA convention; CT1740 cut-outs, tongue taper, foot profile and mating depths estimated from PH01–05. |
| DA-15 flange, fastener pitch, female mating profile | 39.1 × 12.6; 33.32; ≈24.6 | Drawing DR04 (JAE SJ103075, representative connector, not a Creative PCB-mount part drawing). |
| Yamaha packages | YMF262-M 16 × 8.5 × 2.1 typ body, nominal 12 lead span; YAC512-M 10.2 × 5.3 × 1.9 typ body, 7.8 span | Yamaha drawings DR02/DR03; 1.27 lead pitch. The modeled tops sit 2.2 and 2.1 above the PCB, respectively. |
| TEA2025B | 20 × 8.5 body, 2.54 lead pitch; ≈4.6 seated | Published ST datasheet extract for footprint; height estimated from distributor listing. |
| Creative packages and ASP socket | CT1741 ≈16.5 square, 3.8 seated; CT1745A ≈24.2 square, 3.05 seated; CT1746B ≈27.7 square, 3.4 seated; socket ≈31 square, 5.5 high | PH01 visual scale; body outlines, lead counts and heights provisional. Capacitor heights (6.9–10.7), jack bodies and stand-off heights also estimated. |

Build check: **52 card objects** (51 meshes + root; studio excluded), 167,202 evaluated mesh vertices, **291,548 triangles**. Blender XYZ bounds in mm: `(-2.95, -209, -8.6)` to `(17.1, 5.27, 111.4)`; assembled length × height × across-slot width **214.27 × 120 × 20.05**. Actual case mating was not tested.

## Remaining deviations

1. Component layout is traced, not a scan. Miniature passives, via routing and solder are representative rather than an electrical netlist; some fine silk, cap printing and minor discrete details are omitted. The green mask and manufacturing wear are approximated with clean materials rather than photo textures.
2. Creative IC and socket packages, bracket apertures, rear connector bodies and wheel hardware use estimated dimensions. The 3.5 mm sleeves, DA-15 fasteners and part edges are simplified. Connector internals beyond the visible openings, plugs, daughterboard and inner copper are out of scope.
3. The solder-side paper label is redrawn and condensed. It follows the PH02 label placement and fab mark but uses the CT1740 model designation and IBACT-SB16 from PH07, per review R1; it does not reproduce the CT1730-model sticker on the PH02 specimen. No photo or retail-box badge is embedded.

## Frame and export

`SB16_Root` is identity at the bracket inner face / finger bottom / PCB mid-plane. All `SB16_*` card meshes are direct children. Blender metres, +X component side (toward CPU), +Y rear/bracket, +Z up. Scene cameras and lights are separate. `pc-sound-ct1740.glb` is a standalone part left in this card directory because a tower slot and runtime registration were not established. No tower exporter or `3d-web` sources were modified.

From the card folder:

```sh
/opt/homebrew/bin/blender --background --factory-startup --python-exit-code 1 --python scripts/build.py
# Standalone export only (no scene save or renders):
/opt/homebrew/bin/blender --background --factory-startup --python-exit-code 1 --python scripts/build.py -- --export-only
```

GLB uses selection only, applied modifiers, metres, Y-up and Draco level 6. The exporter requests WebP per the project preset, but this asset has no image textures. Export checked for a single identity root and all 52 nodes. Seven final PNGs are under `final/`: flat component and solder faces, both three-quarter views, top edge-on, bracket and DA-15 close-ups.
