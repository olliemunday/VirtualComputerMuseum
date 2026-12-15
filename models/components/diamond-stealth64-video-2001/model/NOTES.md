# Diamond Stealth64 Video 2001 PCI

Game-ready exhibit model of FAB# 22030093-003 (FCC ID FTUPCI765TV), S3 Trio64V+ 86C765, Diamond BIOS V1.06 (`stealth64v_2001_pci`). The photographed -003 has 1 MB: two soldered Samsung SOJ-40 chips and two empty brown sockets. The model retains those sockets and fills them with matching-capacity packages, for four 256K × 16 parts and 2 MB, per the requested 86Box setup and S3 table 7-1. It is not the four-soldered-chip -004 fab.

Both faces are modeled: green solder mask and cut laminate, PCI pads, routed trace bundles and solder joints, mounting holes, ICs, discrete devices, oscillator crystal, pin headers, BIOS label and board markings. The full-height zinc-plated steel bracket has a screw slot and retaining tongue, one female VGA DE-15 and the separate J20 3.5 mm jack below it. J13 is the shared feature/LPB connector; J7 and J18 are modeled separately. No optional MVP 1100 module, audio codec, cable, or internal PCB layers are included. Reference photos and logos were not packed or projected; all visible marks and routing are geometry created for the model.

## Dimensions and source

| Feature | Value in model | Evidence |
|---|---|---|
| PCB length × height | 135 × 97 mm, estimated ±5 mm | Single nearly orthogonal `vgamuseum-front.jpg` (-002). Inventory ratio: 24.0 px per 1.27 mm ≈ 18.90 px/mm; 2551 px in length and ~1840 px from top edge to fingers. Not cross-checked on a second photo or against hardware. -003 photos locate components and cut details, not the absolute scale. |
| Laminate thickness | 1.57 mm nominal | PCI 2.1 fig. 5-1, nominal 1.57 ± 0.20 mm; not measured on this card. |
| Edge contacts | 1.27 mm pitch; 0.927 mm visible width; key datum 106.25 mm from bracket outer face | PCI 2.1 figs. 5-8 and 5-24, and review R3–R4. Both faces plated where gold is visible in the -003 photos. Fig. 5-30's separate 0.508 mm callout was not used as visible width or averaged. |
| PCI bracket | 120.02 mm overall height; 18.42 mm width; 0.86 mm stock; 1.02 mm PCB-to-inner-face gap | PCI 2.1 figs. 5-8 and 5-12; nominal standard dimensions, not measured hardware. Mounting flange, connector offsets and tongue shape adapted to the photos. |
| GPU package | 28 × 28 mm body; 30.60 mm lead-tip span; 3.80 mm above PCB; 0.50 mm pitch | S3 Trio64V+ datasheet fig. 2-1; single datasheet, not measurements of the installed package. |
| Other packages | SOJ body 10.3 × 27.9 mm; socketed chip top 5.65 mm; DIP-28 top 5.35 mm; crystal top 3.35 mm | Layout and footprints estimated from the -003 front. Heights, connector projection and standoffs estimated from package appearance and the MVP-equipped side view; no bare-card edge measurement. |

The dimensions above distinguish photo estimates and published nominal dimensions. No physical card was measured. The 174.63 × 106.68 mm PCI short-card limit was used as an envelope check, not to size the PCB.

## Remaining differences from reference

1. The outline, cut radii and hole locations are estimates, and the socket fill is the requested 2 MB configuration rather than the pictured 1 MB specimen. The populated sockets use matching-style Samsung markings; no photo confirms the exact markings of the added packages.
2. DE-15/jack depth, bracket bends and SOJ/ROM heights are approximations; mating surfaces have recessed openings, but no functional threads or spring contacts. No fit test was done in an assembled tower.
3. PCB traces and tiny markings are simplified; they are not an electrical netlist or facsimile. The Diamond and S3 chip lettering and paper labels are redrawn, with no attempt to reproduce photo wear or glare.

## Handoff

`DS64_Root` is the sole mounting empty. All card geometry uses the `DS64_` prefix and is parented to it. The Blender origin is at the bracket inner face, the PCB mid-plane and the bottom of the fingers. Blender axes: +Y toward the rear/bracket, +Z up from the PCI slot, −X toward the component side (away from the CPU). The studio lights and cameras are in their own collection and are not exported.

Verified bounds: 148.12 mm length × 120.02 mm height × 18.42 mm width across the complete assembly. The card has 85 meshes and one root empty (99,335 triangles), plus 11 studio objects in the Blend only.

Run from this card's directory with Blender 5.2:

```sh
blender --background --factory-startup --python-exit-code 1 --python scripts/build.py
```

The command saves the Blend, exports `pc-gpu-stealth64-video-2001.glb` in metres with Y-up, applied modifiers and Draco level 6 (WebP selected; no image textures), and renders seven PNGs in `model/final/`. The GLB is standalone in this folder; the catalog did not have a model binding for this card and no `3d-web` sources or tower exporter were edited.
