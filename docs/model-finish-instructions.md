# Finish-stage instructions: one card, straight to a finished model

Do not draft and iterate. Build the finished model in one pass, then render and verify. Work only inside the card's folder, plus the one export file named below.

## 0. Read first, in this order
1. The card folder's `brief.md` — subject, variant, scope, conventions.
2. `model-brief.md` if it exists; otherwise the card folder's `REPORT.md`, `inventory.md`, `review.md`. The `review.md` findings and any `decisions.md` win over raw photos when they conflict.
3. `../diamond-speedstar-pro-vlb/reference/NOTES.md` — the project's seating frame, bracket convention, and how textures are mapped. This is the pattern to copy, not the card to copy: the SpeedStar is a VLB/ISA card and its outline, edge fingers, and bracket measurements must not be transferred to a PCI or AGP card.
4. `../diamond-speedstar-pro-vlb/scripts/build.py` — the procedural Blender pattern: `B` helper class (boxes, cylinders, domes), materials, PCB extrusion from an outline, edge fingers, root empty, prefix naming. Reuse the approach and the code style; do not reuse its dimensions.
5. `pc-tower-3/scripts/export_parts_glb.py` (under `models/components/`) for how a card GLB is exported as a part: root at the origin, `export_apply`, Draco, WebP textures, metres, Y-up. Look at its GPU section.

## 1. What to build
A real-world-scale card at the fidelity of the gathered references, finished in this pass:
- PCB with correct outline (PCI/AGP key, notch, finger tab, mounting holes), 1.6 mm (or the measured thickness), material colours from the references.
- Edge fingers with the right pitch and plating side for the bus. PCI: fingers on the component-side face like the real card; AGP: same rule with the AGP key. Do not copy ISA fingers.
- Full-height bracket in steel, 120 mm class for PCI, matching the real card's rear connector layout, screw tab. For a PCI/AGP card the component side faces away from the CPU (see NOTES.md); for AGP confirm from evidence and state it.
- Every visible component from the inventory and the best photos: the main chip (correct package, body size, height from a datasheet if present, else estimated and noted), memory chips, BIOS ROM, crystal, codec or controller ICs, capacitors, resistors, headers, jumpers, connectors (DE-15, jacks, RJ-45, BNC, VGA pass-through), screw posts, labels.
- Silk print on the PCB: use the card's own silk layout. If no flat scan exists, put the identifying silk (vendor, model, revision, part number visible in the photos) as geometry or a texture built from the photo crops you have. Do not invent silk text that is not on the card.
- Name objects `<PREFIX>_<Part>` with one root empty `<PREFIX>_Root` at the origin (bracket inner face, bottom of fingers, PCB mid-plane, as in NOTES.md). Collision proxies: keep the card within its bus's maximum envelope and out of the case opening bounds.

Use the measured or estimated dimensions from the report; where a dimension is estimated, keep it and record it as estimated in `model/NOTES.md`. Do not inflate a card to the standard maximum if the board is smaller.

## 2. Build method
- Write `scripts/build.py` (headless, `--factory-startup --python`), save `<card>.blend` into the card folder. Copy the helper style from the SpeedStar script.
- Run: `blender --background --factory-startup --python scripts/build.py` (Blender is at /opt/homebrew/bin/blender and /Applications/Blender.app/Contents/MacOS/Blender).
- Verify the run: no Python errors, object counts sane, dimensions correct. Re-run after fixes until clean.

## 3. Render and verify
- Render front, back, 3/4 (component and solder side), and edge-on views to `model/final/*.png` with a simple three-point or studio setup and a neutral background. Add close-ups of the bracket and the main connector.
- Compare renders against the reference photos. Fix obvious mismatches (proportions, connector placement, chip size, bracket shape) before finishing. Report remaining deviations honestly in `model/NOTES.md`.
- Write `model/NOTES.md`: what was built, dimensions used (measured vs estimated, with source), what is omitted, remaining deviations, and how the object is named/rooted for the exporter.

## 4. Export the part
- Copy the GPU export block from `models/components/pc-tower-3/export_parts_glb.py` into `models/components/pc-tower-3/export_parts_glb.py` only if the project expects the card to appear in the tower; otherwise export standalone the same way as `seatless()` into `3d-web/public/` with the file name the exporter would use. Do not modify any other file in `3d-web`. If uncertain, export to the card folder and say so.
- Use the SpeedStar card as the naming precedent (e.g. `pc-gpu-<shortname>.glb`) and list the export command in NOTES.md. Do not edit `glb-versions.gen.ts` or any `3d-web` source.

## 5. Report back
Return: output paths (.blend, .glb if exported, renders, NOTES.md), the build's final object count and dimensions, what is measured vs estimated, and the top three deviations from the references. Keep it short. Do not ask questions unless something in the brief is genuinely contradictory.