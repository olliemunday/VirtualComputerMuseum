# Computeum | NES-001 exterior (finish stage)

Open `NES-001_final.blend`. It opens with the cartridge flap closed. To inspect the bay, select **Cartridge flap pivot** and set X Rotation to **−65°** (0° closes it). The flap turns on its two hinge pins. This is an inspection range, not a measured hinge stop.

## Build chain (reproducible)

`build_draft.py` does not reproduce the hand corrections saved in the draft, so the frozen draft plus a finish script is the source of truth:

```
Blender -b NES-001_draft.blend --python scripts/build_final.py            # writes NES-001_final.blend
Blender -b NES-001_final.blend --python scripts/render_views.py -- renders/final [view ...]
```

- `build_final.py` opens the draft, edits it in memory and saves `NES-001_final.blend`. It refuses to overwrite the draft, and the draft on disk stays unchanged. Pass `-- /path/test.blend` to build somewhere else.
- At the end the script runs its checks and prints them as `[final]` lines. It also writes any failures to the root custom property `finish_checks_failed`, which reads `none` for this build.
- `build_final.py` checks the draft's MD5 (`9a3f8479bda87535208c1f41a8db5014`) and stops if the draft has changed. The old→new object name map is its `RENAME` dict.
- `render_views.py` adds a temporary camera, lights and world in memory only and never saves. Views: front, back, left, right, top, under, q34, q34_rear, plus close-ups flap, flap_open, power, ports, grille, rear, side_av, side_vents, and the bay views bay_open_top (flap open and hidden from render, straight down), bay_open_low (flap open, eye between sill and roof) and flap_hinge (flap open, upper shell hidden to show the left pin). Review renders use EEVEE raytracing so the deep bay stays dark.

## Finish stage — 29 Nov 2026

- **Wordmark.** The draft stacked "SYSTEM" under "ENTERTAINMENT" and stretched the row 2.4× wide. It now reads on one line as on the production door: "ENTERTAINMENT SYSTEM™" under "Nintendo®", 3.4 mm letters, 74.5 mm to the end of "M" (about 1.87× the Nintendo width in both FL and FR). The Nintendo height is reduced ×0.90 to match the photo width/height ratio of about 8. The 2 loose vertices and the zero-area SVG triangles were removed.
- **Flap step and left edge.** The flap now sits 0.9 mm behind the shell front and 1.2 mm below the shell top, its inner faces unchanged. This gives the visible step at the left edge, the groove along the rear top edge, and the ledge below the flap seen in FL/FR. The upper-shell edge bevel went from 0.86 mm to 1.3 mm with 4 segments (now applied into the mesh; see the bay amendment).
- **Pull lip.** Rebuilt as a tapered finger ridge on the flap's lower edge: x −33.6…−5.6 mm (41–60 % of the flap width, as in both front photos), 1.4 mm proud and 2.35 mm tall. Its ends blend into the flap face.
- **Grille.** Pixel profiles across the vent in FR and BR both show **21 slats / 20 gaps**, plus a thin border gap at each black crown block, so the draft count was already right. The ribs are now a 3.6 mm rib + 2.3 mm gap (5.9 mm pitch) with 1.15 mm end borders. They sit 0.2 mm into a re-seated dark backing, which removes the 0.03 mm coplanar contacts.
- **POWER / RESET.** Real pockets with 0.5 mm clearance, cut through the control panel into the lower shell, with dark walls. Measured from the panel face (Y −97.34), each pocket is 7.3 mm deep (floor at Y −90.0) and each cap stands 4.9 mm proud. The cap is 7.8 mm long overall, so it sits 2.8 mm into its pocket and its back face stops 4.5 mm short of the floor, leaving room for press travel. The cap colour is toned down to mid grey, near the lower shell, as in the photos. The legends are parented to their caps.
- **Status LED.** A separate `Status LED` lens recessed 0.4 mm in a 4.9 mm square hole. The new `LED | status red` material has Emission Strength 0 (off); about 4 reads as lit.
- **Controller ports.** Each is a 9.9 mm-deep keyed cup that follows the draft socket outline, with a 7-hole pin block (4 + 3, 2.5 mm holes, 3.6 mm deep) set 3.75 mm back. A 1.4 mm dark gap runs round the block. The lower shell is opened behind each cup, inside the cup wall. An empty, `Controller port 1` / `2`, sits at each socket mouth centre with local Z pointing out of the console (plug anchor).
- **Rear panel.** The AC adapter is a real square opening (10.4 mm) with the barrel and pin inside. CH3/CH4 is a dark slot with the ribbed slider recessed. The RF out is a **white** RCA insulator ring with a real bore. A darker legend strip now carries regenerated legends **AC ADAPTER / CH3-CH4 / RF SWITCH**, hyphenated as in BL/BR.
- **Side A/V panel.** Real bores in the audio and video jacks; the legends now sit 0.12 mm off the panel.
- **Tone.** The lower shell moved from linear 0.212 to 0.272, a neutral mid grey. The upper is 0.585/0.572/0.535. These come from same-light photo pairs, converted sRGB→linear: flap front 0.743 vs lower front 0.53 gives a ratio of about 2.1, against 2.7 in the draft. All ABS materials have a faint procedural micro-texture bump (Noise → Bump). Materials remain procedural.
- **Hygiene.** Every print (door, caps, numerals, rear/side legends, underside print) sits 0.12 mm off its surface. The bay returns (since replaced by the open bay) and the underside cover grip were nudged off shared planes, and the unused empty material slots were dropped. Objects were renamed for scene wiring (list below).

## Cartridge bay and flap hinge — 29 Nov 2026 (amendment)

The draft bay was a shallow blind recess: a throat floor raised to the sill, side returns and a flat black "back shadow" plane 33 mm behind the opening. It is replaced by a real open cavity (section 4b of `build_final.py`).

- **Cavity.** One box cut (exact boolean) through the upper shell, the seam land and the top of the lower shell: X −90.4…49.9, Y −91.6…49.0, Z 45.4…83.0. The faces it leaves get `ABS | bay liner dark grey`. Before cutting, each target is bisected 0.5 mm outside the hole. Without that, the solver bridges the hole to corners on bevelled edges and the shell bevel bulges up to 0.11 mm out of the shell.
- **Upper-shell bevel is now applied.** Bevel's clamp overlap shrinks a whole object's bevel to fit its tightest spot. With the bay and hinge-bore cuts, that shrank the upper shell's 1.3 mm bevel to about 0.5 mm. So the upper shell's Bevel (1.3 mm, 4 segments) is applied into its mesh before the cuts; WeightedNormal stays live, and the cut edges are crisp.
  - The lower shell and seam land keep a live bevel. They measure 0.50 and 0.25 mm against nominal 0.52 and 0.25.
  - The charcoal band's nominal 0.5 mm bevel has always been clamped to about 0.22 mm by its 0.46 mm trim grooves. This was true before the amendment; the hinge bore does not change it.
  - A new check measures these widths, and `finish_checks_failed` reports any change.
- **Clear space (estimate):**
  - 138.3 mm wide between the liner walls (X −89.4…48.9, centred on the flap pivot X).
  - Tray top at Z 47.0, 9.9 mm below the sill top (56.9).
  - Roof liner underside at Z 82.0, so 35.0 mm clear above the tray behind the opening; up to the flap underside (85.9) under the opening.
  - From the front wall (Y −91.6), 129.6 mm to the connector face (Y 38.0) and 139.6 mm to the back wall (Y 48.0). Measured from the flap's inner face (Y −95.9), that is about 144 mm.
  - A 120 × 133 × 17 mm cartridge lies on the tray, its front end just behind the front wall and its rear edge about 4 mm into the connector slot.
- **Parts:**
  - Liner walls (left, right, back, roof) are 1.5 mm solids seated 0.5 mm into the cut faces, so no faces coincide.
  - The sill is trimmed to a 3.35 mm lip that overhangs the front wall by 0.4 mm.
  - The tray is a plain plate with a 1.2 mm gap all round.
  - The connector block (100 × 8.4 × 10 mm, `ABS | socket moulding`) sits on the tray's back edge. It has one front-facing 92 × 2.2 × 6 mm slot (`Recess | deep neutral`), suggesting the 72-pin card edge (36 × 2.54 mm).
  - No pins, springs, PCB or RF shield (exterior scope).
- **Skin left.** At least 3.8 mm to the shell's +X face at 53.70. The roof is 6 mm under the top. The floor is 5 mm behind the POWER/RESET control pocket (Y −96.65; button pockets reach Y −90 only up to Z ~33). Nothing reaches the grille, charcoal band, ports or outer faces; outside-in probes confirm this.
- **Under the flap** the walls stop at Z 84.0, down from 85.35, because the flap's rear edge dips to about 84.5 at −65°.
- **Flap hinge.** `reference/round3/ifixit_nes_cartridge_cover_open_housing.jpg` shows the detached flap held in a hand.
  - One short round stub pin stands out along the flap's length at the end clear of the hand, on the rear edge of the top leg. The other end is hidden by the hand; its pin is assumed by symmetry.
  - So the flap turns about a transverse axis through its own rear top edge.
  - The draft pivot floated 1 mm above the flap top at (−20, −63.2, 88.83). It is now inside the top leg near its rear edge at **(−20, −64.6, 86.5)**; the axis is still local X.
  - The pins are `Cartridge flap | hinge pin left/right`, r 0.85 mm, children of the pivot. Each turns in an r 1.05 mm bore: one cut 2.35 mm into the upper-shell notch side (X −94.5), the other into the charcoal band (X 53.92).
  - Pin size and position are estimates. The modelled pins are probably thinner than the real ones: the shell's 1.3 mm edge bevel caps the size, and a bigger pin would break into the bevelled top and back edges of the notch.
  - The thin white stick visible near the flap's lower edge in that photo is unidentified (possibly a spring leg) and is not modelled.
- **Deviation.** The real bay has a spring-loaded tray that is pushed down, guide rails and a ZIF mechanism. Here the tray is shown fixed in the lowered position, with plain walls.

### Checks run by build_final.py (all pass)
- **Ray probes.** Run on evaluated geometry, bevels included. They confirm open pockets/holes at both caps (centre and clearance gap), the LED, the AC opening, the CH slot, the RF bore, both A/V bores, the gap round each pin block, and the pin holes.
- **Bay probes** (flap excluded):
  - Looking down through the opening lands on the tray (Z 47.0).
  - Rays from just behind the front wall run clear to the connector (Y 38.0) or back wall (Y 48.0) at three heights and three X positions.
  - Upward rays from the tray meet the roof liner (Z 82.0).
  - A ray into the connector slot reaches its 6 mm-deep back.
- **Shell intact.** Outside-in probes on the upper shell (top, +X side, front under the sill), the lower shell (bottom, front) and the seam land (front) over the cavity footprint all hit the outer surface.
- **Bay fit.** Two boxes on the tray, each 128.4 mm long up to the connector face, have no BVH overlap with any fixed part or the closed flap: a 120 × 17 mm cartridge section, and the brief's 122 × 20 mm minimum.
- **Bevel bulge and width.** No bevelled part's evaluated mesh grows past its base bounds. The edge-bevel widths on the upper shell, band, lower shell and seam land match the values above.
- **Flap sweep.** No evaluated intersection between flap parts and any fixed part at 66 poses, 0° to −65°.
- **Near-coplanar scan.** No same-facing face pairs closer than 0.1 mm between objects (BVH over evaluated meshes).
- **Envelope.** 256.0 × 203.2 × 89.0 mm (X ±128, Y −102.40…100.80, Z 0…89), origin at the foot plane.
- **Topology.** All closed parts are manifold, with no zero-area faces or loose vertices. A non-manifold part that is not a flat decal now counts as a failure. The only open meshes are the flat print decals (boundary edges by design). The two door-print meshes also keep 7 and 1 edges shared by three or more faces, left over from the SVG triangulation; this is harmless for a flat decal or bake source.

## Named parts for scene wiring

Root empty `NES-001`, with custom property `computeum_part` on the wired parts:

| Object | `computeum_part` | Notes |
|---|---|---|
| `Power button` (+ child `Power button \| legend`) | power_button | press +Y world, ~2 mm travel (estimate) |
| `Reset button` (+ legend) | reset_button | as above |
| `Status LED` | status_led | material `LED \| status red`, drive Emission Strength |
| `Cartridge flap pivot` (empty) | cartridge_flap_pivot | at (−20, −64.6, 86.5) on the pin axis; rotate local X; −65° = open for inspection |
| `Cartridge flap` (+ `pull lip`, `hinge pin left/right`, prints as siblings under the pivot) | cartridge_flap | |
| `Cartridge bay \| floor tray` | cartridge_tray | tray top Z 47.0; a cartridge lies on it |
| `Cartridge bay \| connector slot` | cartridge_connector | slot face Y 38.0, slot Z 55.0…57.2 |
| `Controller port 1` / `Controller port 2` (empties) | controller_port_1/2 | children: `socket`, `pin block`, `numeral` |
| `Grille` (+ `Grille \| dark backing`) | grille | 21 ribs |

The other objects: `Upper shell`, `Upper shell | right shoulder`, `Lower shell`, `Shell seam | dark land`, `Charcoal band` (+ `controller panel`, `number strip`), `Control panel`, `Cartridge bay | …` (sill, left wall, right wall, back wall, roof liner, floor tray, connector slot), `Rear I/O | …` (panel, legend strip, AC adapter barrel/pin, channel switch + ribs 1–3, RF jack, three legends), `Side A/V | …` (panel, audio/video jack collar + insert, two legends), `Foot | front left/front right/rear left/rear right`, `Underside | …` (accessory cover, rim, grip, surround, rating label + print, secondary label, blank label area).

## Known deviations from the references

- **Legend fonts.** POWER/RESET and the rear/side legends use a generic sans (Blender's built-in font for the regenerated rear legends), not Nintendo's squarish legend face. The door wordmark comes from the supplied SVG.
- **Port bezels.** The photos show a slightly raised rounded-rectangle bezel round each port and a near-black socket. Here the cups sit straight in the charcoal panel, and the socket moulding renders dark grey.
- **Controller socket outline** is the draft's keyed octagon (big top-right chamfer). The pin layout matches the photos (left column 4, right column 3 at the lower rows); outline proportions are visual estimates.
- **Lower-shell sides** are single tapered planes. FR shows a short vertical band under the seam before the chamfer starts.
- **Rear wall notch and side vents** stay at their draft positions and sizes; they are roughly consistent with BL/BR but not measured.
- **Render tone.** The review renders use simple studio lights; their brightness is not a colour reference. Use the material values above. The orthographic side views (left/right) get only fill light, so they look darker than the photos.

## Assumptions (estimates, flag before relying on them)

- **Cartridge bay and flap**, per the user decision: an estimate based on patent D299,726 fig. 2 and the size of a 120 × 133 × 17 mm cartridge. No internal dimension was measured; the bay's width, depth, tray height and roof height are plausible values (section above). The pivot position follows the iFixit flap photo; pin size and exact axis are estimates. The 0.9 / 1.2 mm flap step, the 0.6–0.7 mm flap gaps and the −65° open pose are visual estimates. No tray spring, rails, latch or contacts.
- **No eject button**, per the user decision: the front has only POWER and RESET.
- The button pocket depth, 2 mm press travel, LED recess, port cup depth, pin-hole size/depth and the rear opening depths are plausible estimates. None was measured.
- **Feet and underside** have no photo evidence, so they stay simple estimates. There are four round rubber pads, an accessory-cover outline and blank label areas; the only text is "MODEL NO. NES-001". No serial, FCC or rating text is invented.
- **Overall size** is still the practical baseline of 256 × 203.2 × 89 mm. The width/depth conflict between sources is unresolved.
- iFixit/Game-Tech/round3/round4 photos were used as reference only. Nothing is derived into textures. The NES logo SVG is a Nintendo trademark; credit it and add a disclaimer if published.

## Remaining (later stages)

- UV unwrap, bake (base colour incl. prints, normal from bevels and micro-texture, AO, roughness), and decide whether the prints stay decals or bake into textures. They are bake sources at a 0.12 mm offset.
- Optimise for web (decimate bevels, merge by material, draw-call count), export GLB and test in 3d-web.
- Optional fidelity: port bezels, a squarish legend font, a vertical band on the lower-shell sides, and a measured unit for the slot, feet and underside.

---

## Draft history (kept for reference)

### Draft contents
- Original North American front-loader: light upper ABS, darker tapered lower shell, shell split, charcoal band, transverse top grille with a dark backing, and simplified lower-edge vents.
- Separate wraparound cartridge flap, pull lip, and front-facing recess beneath. Door lettering adapted from `reference/logos/NES_logo.svg` (Nintendo and Entertainment System paths, badge and white fill removed), stored as meshes. Nintendo marks remain trademarks.
- POWER and RESET caps, legends and indicator; two numbered, keyed seven-contact controller sockets. No eject button or D-sub hardware.
- Rear AC adapter, RF and channel selector in a recessed panel; composite video and mono audio on the right-side RCA panel, as in the production photos.
- Four feet, underside cover silhouette and label regions; only the model identifier printed.

### Scale and evidence
- Nominal closed envelope **256 W × 203.2 D × 89 H mm**, including feet and button projection. X is width, −Y is front, Z is up, origin at the foot plane, metre scene units displayed in mm.
- 256 mm is the inventory's best-fit width (DIM-001), near DIM-002's 254 mm. Museum records list 260 and 263 mm. 203.2 mm comes from DIM-001/002, versus 205 mm in DIM-003/004. 89 mm rounds 88.9 mm and agrees with DIM-004.
- Form cross-checked against Evan-Amos PH-003–006, the deconstruction photos, D299,726 figs. 1–8 and R3-PH-007.

### Slot and flap limits
No clean North American open-flap photo or numeric slot dimension exists in the pack. Patent fig. 2 and the partly occluded iFixit photo support the overall opening and wraparound flap. The draft modelled only a shallow blind recess with a sill, side returns, throat floor and shadow stop. That is superseded by the open bay (amendment above).

### Corrective passes — 27 Nov 2026
- POWER/RESET legends were set to 2.80 mm high; the controller numerals were redrawn at 2.90 mm on a 4.40 mm number band, a chamfered lip 0.50 mm proud.
- The cartridge sill front was stepped, and the side returns, floor and rear reveal were trimmed. The flap pivot moved into the top rear edge area.
- The lower-shell bevel was reduced from 0.74 to 0.52 mm to reopen the side A/V recess.
- The draft was built with Blender 5.2.1's background Python API. `build_draft.py` does not include all the hand corrections.

### Review amendments (2026-11-29)
- `decisions.md`: the slot/flap stays a patent-based estimate; the eject button is out of scope; iFixit/Game-Tech are reference only.
- The finish-stage gap list (grille count/pitch, flap step, pull lip, LED, feet/underside, lower-shell tone) is addressed above.
