# Microsoft MS-DOS 6.22 Upgrade retail box (US, 3.5" disks, 1994)

A procedural model of the box and everything in it. It follows the same pattern as `../windows-95-box` and `../windows-31-box`. Each part is a separate glTF node, so a three.js app can animate the unboxing. The exported scene is in the packed rest pose, with no shrinkwrap.

The box geometry and panel layout come from a 300 dpi flat scan of the Russian 6.22 Upgrade box. The text and colours come from photos of the US box. See `reference/README.md`.

## Rebuild

```
cd models/software/ms-dos-6.22-box
blender -b --factory-startup -P scripts/build.py     # Blender 5.2, about 30 s
```

The script writes:
- `ms-dos-6.22-box.blend`
- `ms-dos-6.22-box.glb` (Draco + WEBP, about 1.1 MB), copied to `3d-web/public/`. Then run `3d-web/build.sh` so the `?v=` hash in `src/glb-versions.gen.ts` updates.
- `textures/*.png`
- `renders/preview.png`, `renders/front.png` (front-on), `renders/back.png` (back and COA side)
- `renders/contents.png` (opened, parts laid out; these transforms are render-only)
- `renders/disk_closeup.png` (Disk 1 with its shutter open)

The script also prints the GLB node tree. It asserts that no node name collides with three.js GLTFLoader's `<mesh>_<k>` names for multi-primitive meshes, and that every node scale is 1.

## Artwork

Everything is drawn in-script, and no scan or photo is used as a texture.
- **"MS DOS" illustration** (box front, left side, and greyscale on the guide cover). It is built in numpy from rendered glyph masks (AppleGaramond Bold, fixed seeds):
  - "MS": a lavender wash, three layers of violet hatching, a doubled loose outline, and Catmull-Rom pen scribbles.
  - "DOS": 36 stacked offset copies make the side walls (extruded down-right), then a gradient face with a lit bevel and a soft drop shadow.
  - The result is stylised, not traced.
- **Wordmark:** AppleGaramond Light (an ITC Garamond Condensed substitute) for "MS-DOS 6.22"; Regular for the vertical "Microsoft" and "UPGRADE"; Italic for "Operating System". All glyphs are fitted to boxes measured on the scan.
- **Badges:**
  - the purple "The easy way to increase your disk space!" diamond (Helvetica Neue Condensed Bold);
  - the "FEATURES / DATA PROTECTION / TECHNOLOGY" shield, drawn as polygons in a top layer above the illustration.
- **Back:** vector screen captures:
  - ScanDisk and MemMaker in a text-mode grid, in Courier New Bold;
  - Backup for Windows as a Windows 3.1 window (the `Shot` class from the Win 3.1 build);
  - a beige PC "more disk space" illustration;
  - the purple-headed orange "More features in MS-DOS 6.22" panel;
  - the system requirements column, the UPC barcode and the 1987 Microsoft logo (`reference/logos/`).
- **Copy:** all box, card and leaflet copy is written fresh, following the meaning of the original. Legal body text is greeked into grey lines.

## Axes and units
- glTF is Y-up, in metres. The box front faces **+Z** and the bottom centre is at the origin.
- Every node has scale 1.
- Box: **203 W × 242 H × 49.5 D mm**, board 1.5 mm, measured from the 300 dpi scan. The outside is printed gloss; the inside is grey board.

## Nodes (three.js axes)

| Node | Parent | Pivot | Open / motion |
|---|---|---|---|
| `DOS622_Box` | – | (0,0,0) bottom centre | Glued bottom, open top. One closed carton mesh (no internal faces) |
| `DOS622_Box_Lid` | Box | top **back** edge (0, 0.2405, −0.0233) | Top tuck panel (barcode sticker) plus a 20 mm tongue inside the front wall. `rotation.x` → about −2.0 rad |
| `DOS622_Box_DustFlap_L` | Box | (−0.100, 0.2405, 0) | `rotation.z` → +π/2 |
| `DOS622_Box_DustFlap_R` | Box | (0.100, 0.2405, 0) | `rotation.z` → −π/2 |
| `DOS622_Insert` | – | bbox centre | Chipboard tray plate (3.1 mm) plus a folded Π-profile back spacer (to 200 mm). Static |
| `DOS622_UsersGuide` | – | centre | 185 × 234 × 13.0 mm, perfect bound, spine −X. Lifts out along +Y |
| `DOS622_License` | – | centre | License Agreement leaflet with the Product ID, 178 × 190 × 0.4 mm |
| `DOS622_RegCard` | – | centre | Microsoft Support Network / registration card, 190 × 137 mm, perforated |
| `DOS622_Coupon` | – | centre | Conversion Disk Offer, 184 × 138 mm |
| `DOS622_DiskPack` | – | pack centre | Empty pivot for the pack and its disks |
| `DOS622_DiskPack_Film` | DiskPack | (0,0,0) | Clear shrink film (alpha-blended, double-sided), 98 × 101 × 12.1 mm. Hide or fade it to "open" the pack; the disks stay |
| `DOS622_DiskPack_Sticker` | DiskPack_Film | sticker centre | "ATTENTION!" seal sticker (hides with the film) |
| `DOS622_Disk_1` … `_3` | DiskPack | disk centre | 90 × 94 × 3.3 mm, stacked front to back (Disk 1 at the front). Label faces +Z, shutter on the bottom edge. Slide out along +Y |
| `DOS622_Disk_N_Shutter` | Disk_N | shutter centre | Opens with `position.x` += 0.0114 (the window then lines up with the head window) |
| `DOS622_Disk_N_Label` | Disk_N | label centre | Paper label, `Disk_N_Label` material |

Depth stack, front to back: tongue, guide, license, reg card, coupon, disk pack, back spacer. All three disks share `DOS622_DiskBody` and `DOS622_DiskShutter`.

## Geometry quality
- **Real holes:**
  - Write-protect window (open, as on distribution disks) and HD hole are cut right through the shell (exact boolean).
  - The head window is a real recess with a media floor.
  - The shutter sits in a real 0.2 mm recess that runs over the bottom edge, so it can slide open.
  - The shutter window is a real hole.
  - The hub is a ring with a spindle hole, set 0.3 mm deep in a well on the back.
- **No coincident or near-coplanar faces:**
  - The carton is a single manifold.
  - The lid tongue runs into the panel, and the guide's page block runs into its C-profile cover.
  - The spacer feet run into the tray plate.
  - Labels and stickers stand off 0.12 mm or more, and the shutter stands 0.1 mm clear of its recess floor.

## Choices and assumptions
- **Opening:** reverse-tuck top with two dust flaps and a glued bottom, as on the sibling boxes. No photo shows the flaps.
- **Sides:**
  - Left (−X): diamond, shield, vertical wordmark and a small illustration (US photo velasco_001).
  - Right (+X): wordmark plus the Certificate of Authenticity panel. This layout comes from the Russian scan, because no photo of the US COA side was found.
- **Bottom:** plain white, as no scan of the bottom was found.
- **Disk pack:** the disks sit in a clear sealed pack with an "ATTENTION!" sticker, as on the 6.22 Step-Up photo. No US Upgrade photo shows the pack.
- **Insert:** no photo shows any inner structure, so the tray and spacer are a guess.

### Invented or borrowed numbers (flag on review)
- **Real:** UPC 0 93007 25271 8 (Product ID 93007-25271, Eli's Software Encyclopedia; that page is labelled NFR).
- **Invented:**
  - back "0494 Part No. 47362", guide "Part No. 47366", leaflet "Part No. 47364";
  - Product ID "18573-174-0372915";
  - top sticker "147-095-622", "1053001107960622", "TEAM:DOS14A";
  - disk "Disk Assy 147-095-501/502/503".
- **Numbers on screen:** the MemMaker figures are illustrative.

## Known gaps
- The illustration and the hologram are stylised.
- The back text is not the original copy (see Artwork).
- There is no inside print on the box. The perforation on the reg card is printed, not cut.
