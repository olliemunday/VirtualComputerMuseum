# Diamond Stealth 3D 4000 AGP · Rev G

Game-ready reconstruction of Diamond P/N **23220001-406**: S3 ViRGE/GX2 **86C357**, four Samsung SEC SGRAM packages (4 MB), socketed video BIOS, clock and crystal, logic, P4 feature header, populated passives and vacant footprints, reverse solder/pads and labels, 3.3 V keyed AGP edge, full-height steel bracket and one blue VGA DE-15. The DE-15 has a recessed three-row 15-position insert, shell and two hollow jackscrew posts. No TV-out or second port; no separate jumper shunt was identifiable on the exact board. The P4 header is **2 × 17**, counted from both photos (the gather report's 2 × 13 tally was not used).

## Scale and sources

- **No card-specific dimensions were physically measured.** Only the two 1400 px kothnaaken Rev G previews from The Retro Web were used for the card's appearance. The Rev C/F images and full-size files were not used. No contributor photo pixels are distributed in the model. Diamond/S3 markings are reconstructed for identification; this is not a grant of trademark rights.
- **Photo estimate method:** Rectified the component and mirrored solder views into the same board plane using straight top, side and shoulder lines (source points in `scripts/build.py`). The midpoints of the long bank run about x=786–1086 in the front preview and x=638–318 in the rear, spanning 40 intervals at the AGP 1.00 mm pitch, or about 7.5 and 8.0 px/mm locally. The rear shows the key and board-to-backplate gap more clearly. Anchoring the rectified views to the key and the long bank gives a 173 mm PCB span; the rectified bank checks to about 39.7–40.6 mm in the two views. The photos and the 9.52 mm nominal tab-to-shoulder relief give a 91.5 mm board height. Expect roughly ±2–3 mm on the outer outline and more uncertainty where the bracket obscures it. The matching height of the blank retention ear, the lower I/O ear, and both outer open mounting holes are from the Rev G view, not the maximum outline in the standard.
- **Actual mechanical drawing used:** Intel, [*Accelerated Graphics Port Interface Specification, Preliminary Draft of Revision 2.0*](https://www.dcs.ed.ac.uk/home/ecole/agp/agp2.pdf), §5.1–5.2, pp. 195–197, Figs. 5‑1/5‑2, and p. 203, Fig. 5‑8. This is the complete Edinburgh draft, not the truncated AGP 1.0 file or the inaccessible final 2.0 lead. Nominal values used: 1.57 mm board thickness; 1.00 mm staggered contact pitch, 1.09 mm wide lands and 0.41 mm stems; 62 positions on each face (1–21 then 26–66); 1.88 mm key width with radiused crown, 9.04 mm total depth; 1.14 mm nominal bevel relief at 70°; 23.68/44.00 mm key-to-tongue ends; 101.60 mm mounting shelf to bottom of contacts. Key W is 90.67 mm inboard of bracket inner face in the model (91.47 mm drawing datum less the model's 0.80 mm steel). Geometry is for AGP, not copied from the ISA or PCI contact patterns.
- **Orientation:** Fig. 5‑1 is the solder view (bracket right); Detail B in Fig. 5‑2 is the component view (bracket left), as in the Rev G photo. In the project's seating frame the component side is **−X, away from the CPU**, with +Y rear and +Z out of the slot. Intel §5.1 describes replacing a planar PCI opening with AGP in ATX. No specific case or motherboard placement was altered or test-fitted.

| Part | Model dimensions in mm | Basis |
| --- | --- | --- |
| Bare PCB | **173.0 L × 91.5 H × 1.57 T** | Length and height photo estimates; thickness Intel nominal |
| Complete card | **179.16 L × 120.00 H × 18.15 T** | Model bounds including VGA jackscrews, bracket screw tab and tongue; not dimensions of a measured specimen |
| Bracket | 120.0 overall height × 18.15 wide × 0.80 steel; 13.9 inward tab depth | Full-height class and Intel shelf datum; all other values and relief/bend shapes estimated from the photos and common ATX retainer practice |
| GPU | 27.2 × 26.0 carrier, ~23.3 square molded cap, 2.58 total height off board | Footprint estimated from photo; BGA shape from visible carrier and lack of peripheral leads; installed height estimated, balls hidden and not modelled |
| 4 × SGRAM | Each 14 × 20 molded body, 2.63 installed height; 100 gull-wing leads at ~0.65 pitch | [Samsung KM4132G271AQ‑10 datasheet listing](https://www.alldatasheet.com/datasheet-pdf/pdf/37264/SAMSUNG/KM4132G271AQ-10.html) and the [same-family QFP100 body/pin drawing reference](https://citylan.it/index.php/DRAM_132k_x_32_x_2); footprint cross-check against photo, installed height estimated |
| Video ROM, header, and crystal | Socket ~22 × 18.4 × 4.1; header 2.54 pitch and 6.5 high; crystal 5.6 × 11.75 × 3.55 high | Photo placements and package estimates; header uses conventional 0.1″ pitch |
| VGA | ~30.85 flange length, 25.0 jackscrew centers and ~16.2 × 8.22 shell | Representative DE‑15 dimensions; body depth, installed elevation and exact connector manufacturer features estimated |
| Open PCB holes | Ø2.96 and Ø3.64, near the far upper and lower corners | Photo estimates; bracket fastener shanks are not exposed, so their hidden PCB bores are not separately modelled |

The board is under Intel's 174.63 mm short-card and 107.96 mm height references, with components inside the 14.47 mm component / 2.667 mm solder-side allowance. The longer overall assembly includes the bracket and the intended exterior port projection; do not use those extents as the expansion-slot cavity envelope.

## Remaining differences

1. Trace artwork and solder/via density follow the photographs visually, not the electrical routing or a scan. Unreadable fine silk, small pad variations, cosmetic wear, and exact barcode encoding are omitted or simplified. The period Diamond wordmark is relettered from the photograph, not a licensed logo SVG.
2. The exact stamped bracket, spring/bend details, small screws and DE‑15 insert depth are inferred because there is no edge/profile or bracket-face close-up. Threaded interfaces are represented without modeled helical threads.
3. Semiconductor and discrete package heights, fine package stamps and some passives are provisional. The S3 datasheet lead was not usable; the installed 86C357 body and its carrier are photographic estimates, not a package drawing.

## Build and export

`DS3D4K_Root` is an identity empty at bracket inner face × bottom of fingers × PCB mid-plane. All model meshes are `DS3D4K_<Part>` and parented directly to it. Studio cameras/lights are outside the asset collection. The standalone GLB is intentionally retained in this card folder rather than installed in `3d-web` or any tower exporter. The `stealth3d_4000_agp`/4 MB catalog follow-up in `review.md` remains separate.

From the card folder, the following builds the `.blend`, exports selected `DS3D4K_` objects in metres / glTF Y-up with applied transforms, Draco level 6 and WebP textures, and renders the seven final PNGs:

```sh
/opt/homebrew/bin/blender --background --factory-startup --python-exit-code 1 --python scripts/build.py
```

Blender 5.2.1: **31 card objects** (30 meshes + root), **148,598 triangles** before Draco. The render rig adds one camera and six lights (38 scene objects total).
