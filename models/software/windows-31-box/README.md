# Microsoft Windows 3.1 retail box (1992, US)

A procedural model of the box and everything in it. Each part is a separate glTF node, so a three.js app can animate the unboxing. The exported scene is in the packed rest pose: everything sits inside the closed box (there is no shrinkwrap).

## Rebuild

```
cd models/software/windows-31-box
blender -b -P scripts/build.py        # Blender 5.2, takes about 10 s
```

The script writes:
- `windows-31-box.blend`
- `windows-31-box.glb` (Draco + WEBP, about 0.91 MB)
- `textures/*.png`
- `renders/preview.png` (closed box)
- `renders/contents.png` (box open, contents laid out; these transforms are render-only)
- `renders/disk_closeup.png` (Disk 1 at about 0.5 m)
- `renders/back.png` (3/4 view of the back and the COA spine)

### Artwork

All artwork is rendered inside the script (Workbench ortho "art scenes"). The scans are used only as layout reference.

**Logos** are imported with `import_curve.svg` from `reference/logos/`:
- The packaging flag (`Windows_Logo_(1992-2001).svg`) is used on the box front, spine and top, the lockups and the HCL cover. It gets a two-step grey drop shadow.
- The real condensed "Microsoft WINDOWS" wordmark comes from curves 47–62 of `Microsoft_Windows_for_Workgroups_logo_with_wordmark.svg`:
  - 47–53 are "W INDOWS".
  - 54–62 are the rotated "Microsoft".
  - Its flag (0–46) and "FOR WORKGROUPS" (63–75) are not used.
- The 1987 Microsoft logo (`Microsoft_logo_(1987).svg`) is used everywhere a corporate logo appears.

**Spines:** the right spine (+X, `Box_Spine`) has the lockup, vertical wordmark, flag and an info box. The left spine (−X, `Box_Spine_COA`) has the wordmark plus the Certificate of Authenticity panel (drawn hologram disc and sticker).

**Back of box:** the Program Manager and File Manager screenshots are drawn as vector Windows 3.1 UI at roughly 640×480 pixel proportions.

**Fonts** come from `fonts/`:
- AppleGaramond (Regular, Italic, Bold): headings, intro, bullets, titles, lockup caps, "NEW!".
- Helvetica: disk labels, barcode labels, fine print.
- Helvetica Neue Condensed Bold: back-of-box headings.
- Helvetica Neue at 84% width: the system-requirements list.

## Axes and units

- glTF is Y-up, in metres. The box front faces **+Z**. The box's bottom centre is at the origin.
- Every node has scale 1.
- Dimensions in mm: box 235 W × 292 H × 70 D, board 1.5 mm (white print outside, grey-brown chipboard inside).

## Nodes

| Node | Parent | Origin / pivot | Notes |
|---|---|---|---|
| `Win31_Box` | – | box bottom centre (0,0,0) | Printed carton with a glued bottom, open at the top. |
| `Win31_Box_Lid` | Win31_Box | top **back** edge hinge (0, 0.292, −0.035) | Top tuck panel (carries the barcode label) plus the tuck tongue that sits inside the front wall. **Open: `rotation.x` → about −2.0 rad.** |
| `Win31_Box_DustFlap_L` | Win31_Box | left inner top edge (−0.116, 0.2905, 0) | Folded under the lid. **Open: `rotation.z` → +π/2.** |
| `Win31_Box_DustFlap_R` | Win31_Box | right inner top edge (0.116, 0.2905, 0) | **Open: `rotation.z` → −π/2.** |
| `Win31_Insert` | – | its bounding-box centre | One chipboard filler: a bottom riser (55 mm), two side U-spacers and a back spacer. |
| `Win31_UsersGuide` | – | centre | 187.3 × 228.6 × 29.5 mm, perfect bound. Spine faces −X. |
| `Win31_GettingStarted` | – | centre | 187.3 × 215.4 × 7.1 mm |
| `Win31_HCL` | – | centre | Hardware Compatibility List booklet, 140 × 216 × 1.8 mm |
| `Win31_RegCard` | – | centre | Registration card 178 × 127 mm (business-reply back) |
| `Win31_Coupon` | – | centre | 3.5" low-density disk coupon, 152 × 102 mm |
| `Win31_DiskPacket` | – | centre | Sealed manila license envelope, 190 × 106 × 11.6 mm, open at the top under the flap |
| `Win31_DiskPacket_Flap` | Win31_DiskPacket | fold line on the top back edge | Folded over the top and down the front, with the seal sticker. **Open: `rotation.x` → about −2.8 rad.** |
| `Win31_Disk_1` … `_6` | Win31_DiskPacket | disk centre | 90 × 94 × 3.3 mm, two stacks of three. All six share one mesh. The label side faces +Z and the shutter edge is +Y. |
| `Win31_Disk_N_Shutter` | Win31_Disk_N | shutter centre | Metal shutter (one mesh shared by all six). **Slide: `position.x` += about 0.018.** |
| `Win31_Disk_N_Label` | Win31_Disk_N | label centre | Paper label with its own material (`Disk_N_Label`) |

Opening angles are given in three.js / glTF axes. Contents slide out upward (+Y) once the lid and dust flaps are open. To take the disks out, open the packet flap, then move the disks out along +Y relative to the packet.

## Assumptions

- **Construction:** reverse-tuck top end. The lid is hinged at the back, with a 22 mm tuck tongue and two dust flaps. The bottom is glued.
- **Depth stack** (front to back): User's Guide, Getting Started, HCL, reg card, coupon, disk packet, chipboard back spacer.
- **User's Guide thickness:** the PDF has 678 pages; at 0.085 mm per leaf that gives 29.5 mm.
- **Box depth:** 70 mm. The top scan suggests about 68 mm and the spine scan about 56 mm (they come from different boxes).
- **Back of box:** the copy is original, plausible Windows 3.1 wording. The WfW 3.11 back was used only for layout.
