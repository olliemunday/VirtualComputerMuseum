# Diamond Monster 3D — finished card

1997 retail Diamond Monster 3D, PCB **22150002-002**, assembly **23150002-402**, FCC ID **FTUPCI2184M**, 86Box `diamond_monster_3d`. Unheatsinked Rev A component side with EtronTech RAM, one FBI **500-0003-03**, one TMU **500-0004-02**, 2 MB framebuffer + 2 MB texture, ICS5342 GENDAC and 14.31818 MHz crystal. The back uses the same-part-number Rev E as its reference because no Rev A back is available. P1 (upper) is the female monitor output; P2 (lower) is the male pass-through input. The model has the light-blue and dark connector housings seen on the Rev A: blue output insert, recessed dark input insert and exposed pins. Both have steel shells and four hex jackscrews in total. No separate VGA BIOS ROM or 2D VGA controller is visible; neither was added.

Both faces include traces, vias, artwork and labels, with 3D packages, leads, passives, connector solder joints and mounting holes. The unpopulated pad group near the Diamond wordmark represents the requested header provision; its identification as SLI is unverified. There is no fitted header or invented top-edge connector.

## Dimensions and confidence

| Part | Model dimensions | Basis |
|---|---|---|
| Bare PCB, length × height × thickness | 174.06 × 106.27 × 1.60 mm | Length and height are photo estimates, not measurements of a physical board. Thickness is nominal, from PCI 1.57 mm class. |
| Bracket inner face to far board edge | 174.56 mm | Same photo estimate plus assumed 0.50 mm PCB-to-bracket clearance. |
| PCI connector | 1.27 mm pitch, 5 V notch in positions 50–51; estimated notch center 104.5 mm from bracket inner face | Pitch/key type from PCI 2.2; model datum registered from the photo, not by equating the two offset callouts in R6. Selective plating follows the photographs on both faces. |
| Full-height bracket | 120.02 mm tall; plate 18.42 mm wide; 0.864 mm stock | PCI 2.2 Fig. 5-12 dimensions and zinc-plated steel note; connector openings, tongue shape and offset/return details estimated from the bracket photo. |
| FBI / TMU | 32.0 × 32.0 × 3.55 mm / 28.15 × 28.15 × 3.40 mm | Bodies estimated from the registered Rev A photo. Standing heights estimated; pin counts 240 / 208 are sourced (S40–42). |
| ICS5342 | 24.23 mm square body, 4.38 mm installed height | S26 PLCC-68 outline: body 24.13–24.33 mm, height 4.20–4.57 mm. |
| Eight EtronTech SOJ-40 | 26.04 × 10.16 × 3.43 mm | S39 nominal body plan; estimated standing height below the 3.66 mm maximum. |
| Complete assembly, length × height × width | 185.99 × 125.32 × 18.87 mm | Mesh bounds, including the external VGA shells and bracket return. Not the raw PCI board envelope. |

Scale derivation: In a 1600 × 1034 px inspection copy of Fritz's stripped component-side photo (S14), the repeated gold-finger centers fit a pitch of **10.66 px per 1.27 mm** (~8.394 px/mm). The PCB outline runs x ≈ 102–1563, y ≈ 106–998; 1461 / 8.394 and 892 / 8.394 give the dimensions above. They happen to be close to the 174.63 × 106.68 mm short-card maximum but are not taken from it. The Rev A photo was registered to this outline for package placement, and the back was registered by its PCB edges, mounting holes and PCI key. Precision in the mesh counts/bounds is not an accuracy claim for the real card.

## Remaining deviations

1. The solder-side serial label, certification marks and small stamps reproduce the same-P/N Rev E donor, not a confirmed back of the Rev A serial; some small parts and solder geometry are simplified.
2. FBI/TMU and connector depths, bracket bends and the small-component heights are estimated. Steel and solder are cleaner than the photographed examples, and the studio reflections make the mask and chip bodies look lighter than in the reference photos.
3. The chip lettering is typeset as geometry rather than a match to the factory stamp. Some tiny legends and mould marks are not reproduced. No internal PCB layers, loose pass-through lead or hidden wiring are modelled.

## Artwork and export

Only the two **CC0** Fritzchens Fritz photos were used as image inputs to the deliverables: [FrontsideB](https://commons.wikimedia.org/wiki/File:3Dfx@Voodoo_Graphics_FrontsideB.jpg) (`fritz-voodoo-frontsideB.jpg`; S14) and [BacksideA](https://commons.wikimedia.org/wiki/File:3Dfx@Voodoo_Graphics_BacksideA.jpg) (`fritz-voodoo-backsideA.jpg`; S15). They were registered and color-graded; the front's handwritten E was removed and replaced with a geometry A. The PCB surface textures are packed in Blender. TRW, Falconfly and all other photos were private visual reference only; none is baked into the export. Trademarks remain with their owners.

`M3D_Root` is the sole card root, at the bracket inner face / PCI finger-bottom plane / PCB mid-plane. All card meshes are `M3D_*`, parented to it; component side = −X (away from CPU), case rear = +Y and up = +Z in Blender. Both the orientation and the seating datum are preserved in the metres, Y-up GLB. Raw board bounds were checked against the PCI short-card envelope, and component-side and rear protrusion were checked against the PCI height allowances inboard of the bracket; no specific tower installation or rear-opening fit was validated. The part was exported standalone because no target tower slot was specified; no tower or `3d-web` source was edited.

From this card directory, rebuild, export and render with:

```sh
/opt/homebrew/bin/blender --background --factory-startup --python-exit-code 1 --python scripts/build.py
```

Add `-- --no-render` to build and export only. The GLB contains 28 card nodes (27 meshes, 153,900 source mesh triangles, and the root), position/normal data compressed with Draco, two embedded WebP textures, and no studio cameras/lights. The `.blend` includes a separate studio collection. All seven final PNGs are in `model/final/`.
