# ENIAC panel run: model notes (finish pass, 2026-11-21)

Status: finished model. It has all 40 cells, real fronts for every type, baked procedural PBR textures, and no coplanar faces. Cable troughs and cables were added in the cabling pass (2026-11-21, see "Cabling and troughs"). The GLB `model/eniac.glb` is copied to `3d-web/public/eniac.glb` and `build.sh` has been run.

## Files
- `model/eniac.blend` is scene `ENIAC`, built only by the scripts. Do not hand-edit it, because a rebuild wipes it.
- `model/eniac.glb` is the export: Draco plus JPEG textures, 2,199,296 bytes.
- `model/textures/` holds the baked maps. They are generated, not taken from photos:
  - `eniac_crackle_{albedo,rough,normal}.png`: 1024 px, tileable.
  - `eniac_labels_atlas.png`: 2048 px.
- `model/final/final_*.png` are Eevee renders at 1600x1000:
  - front, side, top, 3q, rear
  - close_acc (Accumulator 5)
  - close_mult (Multiplier P2)
  - close_ct_prt (CT and Printer panels)
  - close_rear (Accumulator 5 rear doors)
  - close_cables (hanging cables, Accumulators 4-6)
  - corner (inside corner between Accumulators 9 and 10)
- `model/draft/` holds the old draft Workbench renders, kept for comparison.
- `model/scripts/`:

  | File | What it does |
  |---|---|
  | `eniac_build.py` | Driver: layout, materials, library, placement, stage, save, optional check and export. Renamed from `build_draft.py`. |
  | `eniac_lib.py` | Per-material bmesh builder `MB` (box, obox, cyl_y/z, ring_y), boolean helpers (MANIFOLD solver with EXACT fallback), UV helpers. |
  | `eniac_parts.py` | Shared structure: frame, base, housing, covers, rear doors, trays, rack unit, tray ends. Also holds all stack dimensions. |
  | `eniac_fronts.py` | `Front` class (knobs, neon, jacks, meters, scope, buttons, key switches, ribs) plus one function per panel type. |
  | `eniac_cables.py` | Cabling pass: tube sweep, plugs, inside-corner troughs, digit-tray shelf, hanging / shelf / floor cables and corner jumpers. |
  | `eniac_textures.py` | Crackle maps (numpy FFT band-pass ridge noise) and the label atlas (Workbench flat render of text in a throwaway scene). |
  | `eniac_check.py` | Coplanar scan, GLB export, GLB parser (size, triangles, bbox). |
  | `eniac_render.py` | Stage (floor, lights, cameras) and `render_all()`. |

### How to run
Run the commands below from `models/computers/eniac/`. The work runs in background Blender, never in the live interactive session. The build script refuses to run in an interactive session unless `eniac.blend` is the open file.

1. **Build** (about 40 s, plus about 20 s for export):
   `blender -b --python model/scripts/eniac_build.py`, or `exec(open(path).read())` through the Blender MCP `execute_blender_code_for_cli`. Env vars:

   | Var | Effect |
   |---|---|
   | `ENIAC_EXPORT=0` | Skip the GLB export. The default is 1. |
   | `ENIAC_CHECK=1` | Run the coplanar scan (about 8 minutes) over 87 groups (57 base groups plus 30 cabling groups): each of the 15 types as two adjacent cells plus a rack unit; each of the 40 placed cells with its name plate; each run-end tray piece with its rack unit and four cells; each hanging cable set with its cell and rack unit; each digit shelf (and its cables) with its rack unit and four cells; each inside corner with its world pieces, both rack units, shelves, cells and cables. All in world placement. `ENIAC_CHECK=new` scans only the cabling groups. |
   | `ENIAC_RESULT=/path.json` | Dump the stats and scan result as JSON. |

2. **Render**, as a separate call (each render takes about 10-25 s):
   `blender -b model/eniac.blend --python-expr "exec(open('model/scripts/eniac_render.py').read()); render_all()"`.
   `ENIAC_ONLY=front,close_acc` renders a subset.

## Structure
- Units are metres; the scripts author in inches.
- Z is up and the floor is z=0. The origin is the centre of the U plan bounding box.
- Cell local frame: the front panel face is at y=0, the front faces +Y, and the back is at y=-24 in.
- Hierarchy:
  - `ENIAC` contains `ENIAC_Run_Bottom`, `ENIAC_Run_Left` and `ENIAC_Run_Top`.
  - Each run contains `ENIAC_RackUnit_<B|L|T><n>` empties. Each of these instances `ENIAC_Lib_RackUnit` (trays, jack plates, feet, bracket) and spans 4 cells.
  - The cell empties are children of the rack units: `ENIAC_Acc_01..20`, `ENIAC_FT<n>_P<1|2>`, `ENIAC_Mult_P1..3`, `ENIAC_CT_P1..3`, `ENIAC_Prt_P1..3`, `ENIAC_MP_P1..2`, `ENIAC_DivSqrt`, `ENIAC_Cycling`, `ENIAC_Initiating`.
  - Each cell empty instances its type library. Its child mesh `<cell>_NamePlate` carries the plate lettering through atlas UVs.
  - Custom props: `eniac_type` and `eniac_plate`.
  - Tray end plates (PX-3-269) sit only at the two open run ends (`ENIAC_Bottom_TrayEnd_R`, `ENIAC_Top_TrayEnd_L`). The four ends at the inside corners now meet corner troughs.
  - Cabling (see "Cabling and troughs"): `ENIAC_Trough_DigitShelf_<B1..T3>` and `ENIAC_Cable_Shelf_<rack>` under rack units, `ENIAC_Cable_Hang_<cell>` under cells, and collection `ENIAC_Cabling` (empty `ENIAC_Cabling`) holding `ENIAC_Trough_Corner_{BL,TL}_*`, `ENIAC_Cable_Floor_{BL,TL}_*` and `ENIAC_Cable_Jumper_{BL,TL}_*`. Every new object has the custom prop `eniac_illustrative` (1 = photo-based illustration, 0 = drawing/report backed).
- `_ENIAC_Library` is excluded from the view layer. It contains:
  - `ENIAC_Lib_Common`
  - `ENIAC_Lib_RackUnit`
  - `ENIAC_Lib_TrayEnd_R` / `_L`
  - `ENIAC_Lib_Trough_DigitShelf`, `ENIAC_Lib_Cable_Shelf_0..2`, `ENIAC_Lib_Cable_Hang_<Acc|Mult|Div|FT1|FT2|MP|Init|Cyc>_<n>` (12 hanging sets)
  - One `ENIAC_Lib_<Type>` per front type, with Common linked as a child: Acc, Mult, Mult3, Div, FT1, FT2, CT1-3, Prt1-3, MP, Cyc, Init.
  - Meshes are merged per material, and the GLB reuses meshes for instances.
- `ENIAC_Stage` holds the floor, lights and cameras (tagged `eniac_view`). It is not exported.
- Materials (Principled):

  | Material | Setup |
  |---|---|
  | `ENIAC_WrinkledBlack` | Crackle albedo, roughness and normal maps (normal strength 0.6), world-scale box UVs with a 0.30 m tile. |
  | `ENIAC_Labels` | Atlas texture, roughness 0.62. |
  | `ENIAC_Bakelite` | Knobs. |
  | `ENIAC_Nickel` | Jack rims, hinges, latches, screws. |
  | `ENIAC_Neon` | Emissive orange, strength 2.5, exported with KHR_materials_emissive_strength. |
  | `ENIAC_ChassisDark` | Seen through the rear filters and grilles. |
  | `ENIAC_CableRubber` | Dark rubber cables, roughness 0.5. Plug bodies reuse `ENIAC_Bakelite`, collars and bands reuse `ENIAC_Nickel`, troughs and the shelf reuse `ENIAC_WrinkledBlack`. |
  | `ENIAC_CablePale` | Pale fabric floor cables, roughness 0.85. |

## Layout (PX-3-202, per decisions.md, unchanged from the draft)
The script asserts the counts: 20 Acc, 3 Mult, 1 Div, 6 FT, 3 CT, 3 Prt, 2 MP, 1 Cyc and 1 Init, for 40 cells.
- **Bottom run, left to right (fronts +Y):** Acc 9-3, Div, Acc 2, Acc 1, FT1 P2, FT1 P1, MP P2, MP P1, Cyc, Init.
- **Left leg, top to bottom (fronts +X):** Acc 14-11, Mult P3, P2, P1, Acc 10.
- **Top run, left to right (fronts -Y):** Acc 15, 16, FT2 P1, P2, Acc 17, 18, FT3 P1, P2, Acc 19, 20, CT P1-3, Prt P1-3.

## Vertical stack (inches, floor up)
Sources: PX-3-22 for the frame, PX-3-261 for the front elevation, and the army-1946 photos for the stacking order.

| Part | z (in) | Notes |
|---|---|---|
| Base angle / feet (PX-3-23) | 0-4 | front and back L angles |
| Kick cover | 4-8 | |
| Tray bracket | 8-10 | only the lowest PX-3-22 bracket is modelled |
| Tray 1 | 10-16.95 | three slot rows; the bottom has 3.5 in holes |
| Tray 2 | 17-23.95 | 5x6 jack plates at cell centres |
| Band plate | 8-24 | recessed behind the trays at y -6.85 |
| D cover | 24-34.375 | jack strips on Cyc, FT1, FT2, Init, MP |
| L cover | 34.375-36.5 | |
| Front panel | 36.5-64.94 | FT panels are short (15 5/16 in); N cover above, 51.8-60.2 |
| Name plate | about 69.2 | MP is on the F cover at 76.4; Cyc is at 68.4 |
| A cover | 64.94-95.63 | MP Q/F/R/H neon grids; Cyc neon row; FT1 hole rows |
| G cover | 95.63-100 | |
| Housing top | 100-102 | two cable-entrance holes; PX-3-216 plate |

The rear door is 21.25 x 92.44 in from z 4.78. It has three openings 18.5 in wide, each with a louvred intake (six fins at 40 deg) and a filter. There are three hinges on local +X and two quarter-turn T-latches on -X.

## Cabling and troughs (cabling pass, 2026-11-21)
Evidence: `reference/CABLES.md`. Script: `eniac_cables.py`. No real program's wiring is shown: ENIAC was re-plugged for every problem.

**Accurate (drawing / report backed, `eniac_illustrative=0`):**
- **Inside-corner troughs** (`ENIAC_Trough_Corner_BL/TL`, both 7 in tray levels): the PX-3-266 90 deg piece. It has 45 deg sloped ends 6 1/2 in long (D 4 19/32 x sqrt 2), a chamfered room side with a screwed front cover (cover B), and a straight filler on to the leg trays. Joints are 0.04-0.07 in clear of the tray plates.
  - **Deviation:** the model's bottom run starts 3 5/16 in from the leg's front plane (PX-3-202 overall), so the drawn wedge (E 24 1/16, F 14 7/8) would overlap the first 7.2 in of the bottom-run tray. The fitted wedge keeps D, the 45 deg geometry and the 7 in height, but E is 13 7/8 in and F (the chamfer) 4 11/16 in. A 9 3/8 in filler closes the gap to the leg. The 3.3 in chamfer leg matches the "about 3-4 in each way" chamfer scaled from PX-3-202.
  - Two floor posts under each corner piece are an assumption (no support is drawn).
- **Tray-bottom holes:** the 3 1/2 in holes at 12/36/60/84 in were already modelled. The pale floor cables enter the trays through them.
- **Digit-tray shelf** (`ENIAC_Trough_DigitShelf_<rack>`): 4 trays of 96 x 9 x 1 1/4 in (Moore XI intro, XI.2.1) on a shelf plate with brackets on the A covers, and 12-point terminals at every cell centre (2 ft pitch). It runs from function table 1 panel 1 round the U to constant transmitter panel 2 (Moore XI.2.1). That is exactly rack units B1-B3, L1-L2 and T1-T3, so MP, Cycling, Initiating, CT P3 and the printer have none. This matches army-1946-two-women, where Initiating and Cycling show no slats. army-reprogramming shows 4-5 slats.
  - **Deviation:** in the 1946 photos the stack sits directly on top of the switch panels. In the model it sits at z 70.45-75.94, just above the name plates (69.2 in, from the Aberdeen arl-03 photo), so that no plate is hidden. It hides the lower of the two FT1 cover hole rows (74.9 in). The shelf front stands 4.9 in out from the panel faces, so it is the one new part that sticks out past the 24 in footprint (decisions #1), on the room side only. The plan bbox is unchanged.
- **Plug styles:** program cables have 2-point plugs (nickel pin and collar, black bakelite body). Digit cables have 12-point plug boxes (black body with a nickel band) on the tray terminals.

**Illustrative (photo-based, `eniac_illustrative=1`, deterministic seed 1946):**
- **Hanging program cables** (`ENIAC_Cable_Hang_<cell>`): 3/8 in dark rubber, 6-sided. 2-5 per cell run from the jacks at the switch-panel base down to the jack plate on the upper tray of the same cell. They hang in U loops 2-11 in below the plate (about 2-3 1/2 ft long), each cable in its own plate column. There are 12 shared sets on 20 cells, and the tour cells always get one.
- **Shelf cables** (`ENIAC_Cable_Shelf_<rack>`): 0.9 in dark bundles of 1-3 cables between shelf terminals, sagging along the front of the shelf. They never dip below the shelf plate, so the name plates stay readable. There are 3 shared variants on 7 of the 8 shelf rack units (T2 has none).
- **Pale floor cables** (`ENIAC_Cable_Floor_BL/TL`): 1.7 in, 8-sided. Each rises out of a tray hole (Accumulator 8 / Accumulator 16), runs along the floor within about 10 in of the fronts round the inside corner, and enters a tray hole on the leg (Accumulator 10 / Accumulator 14). The middle of the room stays clear.
- **Corner jumpers** (`ENIAC_Cable_Jumper_BL/TL`): one thick cable between the top shelf trays of the bottom/top run and the leg at each inside corner (Moore: jumper cables join tray ends).
- The spiral cable (arl-02) is not modelled.

## Resolved questions
- **PX-3-22 heights.** The stack is top-down. The chain 4/20/2/27/2/37/2/4 plus the 4 in base closes to 102 in. The measured bracket heights are about 78, 49 and 12 in, against 78, 49 and 10 in from the chain. I used the chain values. Only the lowest bracket (the tray support) is modelled; the other two are hidden behind covers.
- **Tray position.** Two stacked 7 in trays sit at 10-24 in, recessed into the 24 in footprint (y -6.5..0). The earlier "no tray above the panel" note is superseded for 1946: the cabling pass adds the digit-tray shelf above the switch panels (Moore XI.2.1, army-reprogramming). It is a 9 in deep stack of 1 1/4 in trays, not the Fort Sill tray that was dropped.
- **FT panel height.** The short 15 5/16 in panel follows PX-3-261. PX-1-404 draws it full height, so the two sources conflict; PX-3-261 is the more specific elevation. The FT layout is compressed to fit.
- **Name plates.** They now sit just above the panel (arl-03 photo), not at the top as in the draft. Two-line plates are 2.375 in tall; one-line plates are 1.3125 in.
- **PX-3-202 "13" label.** It is the housing box depth. The full depth is about 23 5/16 in including the trough, plus 5 3/4 in of filters. I kept 24 in (decisions #1).
- **Leg position.** The "0'-5 approx" note reads as leg-corner clearance. The leg stays centred between the runs, with about 12.7 in at each end.

## Front evidence per type
- **Accumulator:** high confidence, from many photos (arl-03 and others) and PX-1-404.
- **Multiplier P1-3:** medium-high confidence, from PX-1-404 and photos. P3 has a shortened rib.
- **Function table P1/P2:** medium confidence, from PX-3-261, PX-1-404 and photos. Short panel, N cover, D jack strip.
- **Master programmer:** medium confidence, from photos and PX-1-404. Neon grids on the Q, F, R and H covers.
- **Cycling:** medium confidence, from photos. Scope, meter, switches and a neon row.
- **Initiating:** medium confidence, from photos. Buttons, key switch and placard; the placard wording is approximate.
- **Constant transmitter P1-3 and Printer P1-3:** low-medium confidence. Fitted into 24 in cells from PX-1-404 (W1).
- **Divider and square rooter:** low confidence. Invented from accumulator-like parts, because I found no source for it.

## Known deviations (measured)
- **Plan bbox (from the GLB):** 412.28 x 266.62 in against 411.3 x 265.4 in, so +0.98 x +1.22 in. The extra comes from the rear latch handles (0.62 in proud) and the tray end plates. The front-panel and jack-plate protrusions stay inside the footprint; the jack plates are +0.25 in.
- **Height:** 102.0 in. Cell pitch is 24 in, cell depth 24 in, housing width 23 7/8 in.
- **Node names:** all 40 cell names are unchanged. The only removed nodes are `ENIAC_Bottom_TrayEnd_L`, `ENIAC_Left_TrayEnd_L`, `ENIAC_Left_TrayEnd_R` and `ENIAC_Top_TrayEnd_R` (now corner troughs). Nothing in `3d-web/src` uses them.
- **GLB:** 612 nodes, 484 mesh nodes and 169 unique meshes (was 475 / 379 / 116 before cabling). Size 10.472 x 6.772 x 2.591 m.

## Assumptions
- CT P3, Printer P1 and Printer P3 are drawn on PX-3-202 as shallow, front-only cells about 5 in deep, with no housing. Only Printer P2 has a housing and filters. **All of them are modelled full depth (24 in).** This needs a decision from the user.
- Every rear door uses the three-opening variant. Which cells get the two-opening variant is unknown. The hinge style is approximate.
- Neon colour and strength are artistic choices. Knob, jack and neon counts follow the photos where they are readable; otherwise they repeat per type.
- Label text is approximate where the photos are not legible.
- No photo-derived textures are used. All maps are procedural.

## Coplanar check
`eniac_check.coplanar_scan` counts triangle pairs from different faces that meet all of these:
- parallel within 0.5 deg
- every vertex of each triangle within 0.5 mm of the other's plane
- overlapping in that plane
- sharing no vertex

It reports same-facing pairs (z-fight risk) and opposite-facing pairs (hidden contact) separately. The finish pass fixed two bugs in the scan itself, and both had caused false results:
- **Plane test.** It compared plane offsets for faces whose normals were only nearly parallel. The result then depended on the frame: the MP cell gave 0 pairs locally and 86 in world placement.
- **Projection.** On 45-deg bevels, two triangles could be projected onto different 2D axes.

With the scan fixed, one real issue showed up: the tray end plates (PX-3-269) touched the tray front plates, 0.13 mm apart, on opposite faces. They now sit 0.035 in clear.

## Stats
| Measure | Value |
|---|---|
| Unique triangles | 127,556 (101,752 before cabling) |
| Instanced (rendered) triangles | 533,856 (481,036 before) |
| GLB size | 2,199,296 bytes (2.20 MB; 1.98 MB before) |
| Mesh compression | Draco level 6, quantisation 14/10/12 |
| Textures | JPEG q92: three at 1024 px, one 2048 px atlas |
| Coplanar scan | 0 same-facing and 0 opposite-facing pairs (tolerance 0.5 mm, 0.5 deg). Cabling pass: the full run over 87 groups found 0 pairs in the 57 base groups and 576 in the shelf/corner groups, all from overlapping shelf-bracket faces. After the fix, `ENIAC_CHECK=new` over the 30 cabling groups found 0. |
| blend file | about 1.26 MB |

## Remaining work
- Decide on the shallow CT P3, Printer P1 and Printer P3 cells (see Assumptions).
- Not modelled:
  - outside (back) corner bends and the synchronizing trunk at the back (no drawing)
  - the top static trough (no photo of the housing top), the front/bottom power trough as a separate part
  - spiral cables, adaptors, load boxes, the portable function tables and the card reader/punch
  - rear filter boxes
  - hidden PX-3-22 brackets 1 and 2
- Rear door two-opening variant and its assignment.
- 3d-web: done (scene, tour `src/eniac-tour.ts`). After a rebuild, copy the GLB to `3d-web/public/` and run `build.sh`.
- Optional LOD: one cell is about 2.5k to 12k triangles. Far-view proxies could replace the fronts.
