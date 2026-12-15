# OVISLINK LE-8029AS REV:3.0

Finished visual model of the Taiwan-made, late-1990s 10 Mbps Ethernet card: conventional 32-bit PCI (5 V key), full-height bracket, RJ-45 and BNC, green and amber indicators, no AUI. The model follows P1 and P2 for the populated and solder faces, P7/P8 for the bracket, and D3 for placement and connector/jumper identification. It includes the RTL8029AS, empty 28-pin BOOT ROM socket, EEPROM, Myson transceiver, magnetics and DC/DC module, crystal, through-hole and surface-mount parts, jumpers and J2 header, and the unpopulated footprints visible in P1. Both board faces carry the original artwork and visible solder details; P2's `29090306960` label is a separate decal. No optional ROM, mating connectors, cables, internal circuit layers or connector mechanisms are included.

## R2: PCB scale

I downsized P1 (`ovislink_top.jpg`) and P2 (`ovislink_bottom.jpg`) to 1600 px wide, then rectified the main board body independently in each image, mirroring the P2 coordinates into the P1 frame. The four fiducials were the upper corners and the intersections of the lower shoulder line with the board sides; the latter were extrapolated past the finger tab and rounded transitions. P1 fiducials: `(299,412) (1502,421) (1502,998) (298,994)`; P2: `(1351,375) (77,385) (84,986) (1350,989)`, in the same physical order. The rectified rectangle width and height were the means of the respective opposing pixel edge lengths. This is a near-orthogonal photo estimate, not a calibrated scan.

In each rectified image I divided the distance between identifiable contact centers by the number of **pitch intervals**, counting visibly unplated positions as part of the grid and excluding the key from the fits. I averaged the long-bank (47 intervals) and short-bank (10 intervals) estimates and set one interval to **1.27 mm** (PCI 2.1, D4). Height was read from the top datum down to the two finger tips, not just to the board shoulder.

| Photo | Rectified board span | Pitch estimate | Photo-derived outline |
|---|---:|---:|---:|
| P1 component | 1203.5 px | 11.67 px | 130.9 x 70.3-70.5 mm |
| P2 solder | 1270.0 px | 12.18 px | 132.5 x 71.0-71.3 mm |

I used the brief's **132.8 x 70.1 mm** nominal length and height: the two photos support that size to within about 2 mm, but do not establish caliper accuracy. The D1 SVG's **86.109 x 57.860 mm** values are illustration page dimensions, not a valid physical scale. I used that drawing for layout corroboration only.

## Dimensions and seating

| Feature | Used | Basis |
|---|---|---|
| PCB, length x height x thickness | 132.8 x 70.1 x 1.6 mm | Reported outline cross-checked from photos as above; thickness is a PCI nominal, not a specimen measurement |
| PCI contact grid | 1.27 mm; 49 positions, key, 11 positions | D4 and P1/P2; omit unplated positions as photographed. Contact width, tip bevel and the board outline details are photo estimates. |
| RTL8029AS PQFP | 20 x 14 mm; 3.0 mm nominal seated height; 100 leads | D2 p. 41. Nominal lead pitch is 0.65 mm; 0.50 mm is the minimum in the datasheet, not the typ. value. |
| Bracket | 120.0 x 18.4 x 0.75 mm (height x max. width x sheet thickness) | Full-height class from D4; profile, thickness, port cutouts, lugs and screw-ear placement estimated from P1/P7/P8 and the standard |
| Complete card bounds, length x height x thickness | 145.05 x 120.00 x 18.40 mm | Evaluated geometry, including BNC nose and bracket ear |

The model is authored in metres. Append `OVIS_Card` or select `OVIS_Root` and descendants; the single root is at identity on the bracket inner face (`Y=0`), PCB mid-plane (`X=0`), and bottom of the finger laminate (`Z=0`). `+Y` is rearward; `+Z` is up out of the slot; parts are on `-X`, away from the CPU in the project seating frame. The PCB extends toward `-Y`, and only the rear connector noses project beyond the bracket exterior. The bracket and card bounds were checked against the full-height class, but no specific assembled chassis fit was tested.

## Files and rebuild

`ovislink-le8029as.blend` packs the three PCB/label images. `pc-nic-ovislink-le8029as.glb` is a standalone export in this card folder; no tower or `3d-web` files were changed. The GLB contains only the card, in metres, Y-up, with Draco compression and WebP images. `model/final/` contains the front and back, both three-quarter views, the edge-on bracket view, and close-ups of the ports and controller.

From this card folder (Blender 5.2.1):

```sh
blender --background --factory-startup --python-exit-code 1 --python scripts/build.py
```

The build command also renders and exports. To regenerate the existing surface textures from the source photos first, run `python3 scripts/prepare_surfaces.py` with NumPy and OpenCV installed. Photo-derived assets adapt the component and solder-side photographs credited to CircusCat on [The Retro Web, card 11087](https://theretroweb.com/expansioncards/s/ovislink-le-8029as-rev-3-0), listed as [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The images have been straightened, colour-adjusted, cropped and retouched for use on the card; retain attribution and the share-alike terms for the adapted imagery when distributing. OvisLink and other visible trade marks identify the object; no trademark licence is implied.

## Remaining differences

1. The bracket shape, connector depths and component standoffs are photo estimates, not measured fits; the steel and plating render cleaner than the specimen.
2. Rectified solder mask, silk, vias and pads preserve visible artwork, but occluded board regions are reconstructed and the smallest solder joints and pads are flat texture detail.
3. Bracket engraving and component markings use approximate lettering; the sticker, minor passives and connector interiors omit manufacturing microdetails.
