# Microsoft Windows 95 retail box (composite full-version CD edition, US, 1995)

A procedural model of the box and everything in it. It follows the same pattern as `../windows-31-box`. Each part is a separate glTF node, so a three.js app can animate the unboxing. The exported scene is in the packed rest pose, with no shrinkwrap.

**This is a composite.** The US CD retail box was sold as an Upgrade only (see `reference/README.md`). We use:
- the 1996 US CD Upgrade box for geometry and layout;
- the German 1997 full box's "for PCs without Windows" line, in English;
- the 1995 inserts.

Say so on any placard.

## Rebuild

```
cd models/software/windows-95-box
blender -b --factory-startup -P scripts/build.py     # Blender 5.2, about 15 s
```

The script writes:
- `windows-95-box.blend`
- `windows-95-box.glb` (Draco + WEBP, about 0.84 MB), copied to `3d-web/public/`
- `textures/*.png`
- `renders/preview.png`, `renders/front.png` (front-on), `renders/back.png` (back and COA side)
- `renders/contents.png` (opened, parts laid out; these transforms are render-only)
- `renders/cd_closeup.png` (the CD slid out of its sleeve), `renders/disk_closeup.png` (the boot disk with its shutter open)

The script also prints the GLB node tree with translations and rotations. It asserts that no node name collides with three.js GLTFLoader's `<mesh>_<k>` names for multi-primitive meshes.

## Artwork

Everything is drawn in-script, and no scan is used as a texture:
- **Logos** come from `reference/logos/`:
  - `Windows_Logo_(1992-2001).svg` is the waving flag. Curves 0–3 are the panes, 4–45 the trail squares and 46 the frame.
  - `Windows_95_stacked_logo.svg` is used for the corner tiles.
  - `Microsoft_logo_(1987).svg` is the corporate logo.
  - Only the Start button and the taskbar use the flag alone (no trail).
- **Box-front lockups** are set in fonts (Franklin Gothic Book "Microsoft" and "95", Heavy "Windows"). "Microsoft" and "Windows" are fitted to widths measured on the scans, because the box tracking is tighter than `Windows_95_logo.svg`. "95" is fitted by height, to about the cap height of the "W".
- **CD disc:** two textures.
  - `cd_label.png` is the base colour: a silver base with a faint gold/rainbow tint, the flag trail and frame in light-grey ink, and black type.
  - `cd_label_mr.png` is the glTF metallic-roughness map (G = roughness, B = metallic). The silver areas are metal; the ink and hub are not.
- **Wordmark lockups** (box front, book, sleeve, disc) all use one layout. It is measured off the front scan with numpy, from the bounding boxes of the black and white pixels, and scaled per item.
- **Sky:** clouds thin out behind the white type, as on the scan. The tones are tuned to the scan's statistics: pale blue with big soft cumulus. numpy fbm clouds with fixed seeds per face. The art scene is rendered transparent and alpha-composited over the sky. The big flag casts a soft blurred drop shadow.
- **Back of box:** a vector Windows 95 desktop (640×480 px proportions) with:
  - desktop icons;
  - a My Computer window;
  - the Start menu open with the Programs submenu;
  - the taskbar.

## Axes and units
- glTF is Y-up, in metres. The box front faces **+Z** and the bottom centre is at the origin.
- Every node has scale 1.
- Box: 198 W × 241 H × 46 D mm, board 1.5 mm. The outside is printed gloss; the inside (`Board_Chipboard_Inside`) is grey board.

## Nodes (three.js axes)

| Node | Parent | Pivot | Open / motion |
|---|---|---|---|
| `Win95_Box` | – | (0,0,0) bottom centre | Glued bottom, open top |
| `Win95_Box_Lid` | Box | top **back** edge (0, 0.241, −0.023) | Top tuck panel (barcode sticker) plus a 20 mm tongue inside the front wall. `rotation.x` → about −2.0 rad |
| `Win95_Box_DustFlap_L` | Box | left inner top edge (−0.0975, 0.2395, 0) | `rotation.z` → +π/2 |
| `Win95_Box_DustFlap_R` | Box | (0.0975, 0.2395, 0) | `rotation.z` → −π/2 |
| `Win95_Insert` | – | bbox centre (0, 0.1008, 0) | Chipboard tray: 6 mm riser plus a back spacer. Static |
| `Win95_Book` | – | centre (0, 0.120, 0.016) | 186 × 228 × 7 mm, spine faces −X. Lifts out along +Y |
| `Win95_RegCard` | – | centre | 184 × 122 × 0.6 mm folded yellow card |
| `Win95_CDSleeve` | – | centre (0, 0.0695, 0.0099) | 125 × 127 × 2.4 mm card sleeve, **open on its top (+Y) edge** |
| `Win95_CD` | CDSleeve | disc centre (0, −0.0028, 0) | Label faces +Z. Slides out along `position.y` by about +0.13 |
| `Win95_BootDisk` | – | centre (0, 0.0533, 0.0065) | 90 × 94 × 3.3 mm. Label faces +Z, shutter on the bottom edge (as in the DSP photo) |
| `Win95_BootDisk_Shutter` | BootDisk | shutter centre (−0.0016, −0.0315, 0) | Opens with `position.x` += 0.0114 (the window then lines up with the media) |
| `Win95_BootDisk_Label` | BootDisk | label centre | Paper label (`BootDisk_Label` material) |

Depth stack, front to back: tongue, book, reg card, CD sleeve, boot disk, back spacer.

## Choices and assumptions
- **Opening:** reverse-tuck top, as on the Win 3.1 box. The lid is hinged at the back and has two dust flaps; the bottom is glued. No scan shows the flaps. The crease on the top face fits a tuck end.
- **Front:** dropped "Upgrade", the IE line, the tagline and the starburst. The black band is shortened to about 14 mm. Added "for PCs without Windows".
- **Spines:** "Upgrade" dropped. The COA sticker is on the right panel (+X), with 1995-style hotline text.
- **Top:** dropped "Special upgrade offer.". Added "for PCs without Windows" under the wordmark.
- **Bottom:** plain white, as in the DMF scan.
- **Back:**
  - The 1996 layout is kept, but the copy is rewritten for 1995: no IE or CarPoint, and Microsoft Exchange instead of Windows Messaging.
  - The system requirements drop the MS-DOS/Windows prerequisite and add the 3.5" drive for the boot disk. The "55 MB" figure is an estimate.
  - A "This package contains" block replaces the IE Starter Kit block.
  - © 1995.
- **No offers insert:** the 1995 Supplemental Offers form is bound into the book. The loose inserts are from 1996–97.
- **Reg card:** the size is taken from the fold-out in the booklet scan. The business-reply address is generic.

### Invented or borrowed numbers (flag on review)
- **Invented:**
  - Back: "0895 Part No. 66090".
  - Top sticker: "654-00095", "W95 EN NA FULL CD RETAIL" and UPC 0 93007 00095 4.
- **Copied from the upgrade box sticker:** the PO, WO and TEAM lines.
- **Borrowed from the 1995 Upgrade sleeve:**
  - sleeve back: "050-052-908", "Part No. 66095";
  - disc: "Disc Assy. 050-052-901 / 0895 Part No. 66671".
- **Unverified:** the boot disk "000-13159" (a retail variant listed on eBay).
- **Left blank:** the CD KEY sticker, as in the scan.

## Known gaps
- The gold disc print and the COA guilloché are stylised.
- The back screenshot's icons are simplified shapes.
- There is no inside print on the box, and the sleeve flap cut-outs are not modelled.

- `reference/logos/windows95.svg` (user-supplied) → `windows95_wordmark.svg`: flag group cut out, then `scripts/svg_clean.py` (absolute path commands; outlines that end a hair off their start are snapped shut, otherwise Blender's curve fill tears the "9" and "5"). The build places the whole "Microsoft / Windows 95" from it; its layout matches the box scan to ~0.3 mm.
