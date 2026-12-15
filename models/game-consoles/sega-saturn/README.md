# Sega Saturn (US Model 1, MK-80000)

Built 2026-11-20. Procedural Blender model, baked PBR, hinged CD lid. Not yet wired into `3d-web`.

## Model

| File | What |
|---|---|
| `scripts/build.py` | Builds everything from code (bmesh, real boolean holes, node materials, decal sheets). Writes `sega-saturn.blend` + `textures/src/sheet_*`. |
| `scripts/bake.py` | Bakes 3 atlases (basecolor / normal / ORM with AO) and exports `sega-saturn.glb` (WebP, Draco). |
| `scripts/render.py` | Preview renders of the .blend or the GLB. Never saves. |
| `sega-saturn.glb` | Result: 36k triangles, 857 KB. Atlases: body 2048, lid 2048, gloss 1024. |

```bash
blender --background --factory-startup --python scripts/build.py
blender -b sega-saturn.blend -P scripts/bake.py            # optional sizes: -- 4096 2048 1024 (body lid gloss)
blender -b --factory-startup -P scripts/render.py -- OUT_DIR front34 rear34 under open --glb "$PWD/sega-saturn.glb"
```

Frame: metres, Z up in Blender, origin bottom centre, front (controller ports) = Blender −Y = glTF +Z. 260 × 230 × 83 mm.

### Nodes (all children of `Saturn Root`)
`Saturn Upper Case`, `Saturn Lower Case`, `Saturn Fascia`, `Saturn Lid`, `Saturn Open Button`, `Saturn Power Button`, `Saturn Reset Button`, `Saturn Power LED`, `Saturn Access LED`, `Saturn Cartridge Flap`, `Saturn Controller Ports`, `Saturn Rear Connectors`, `Saturn Drive`, `Saturn Spindle`, `Saturn Feet`.

### Interaction hooks
- **Lid**: `Saturn Lid` origin sits on the rear hinge line, hinge along X. Fits `3d-web/src/hinged-lid.ts` as is. Suggested spec:
  `lid: { nodes: ['Saturn Lid'], button: 'Saturn Open Button', openDegrees: 55, pressDepth: 0.0012 }`
  Checked in Blender on the exported GLB at 55° (clears the cartridge slot housing). Not yet tried in the 3D app.
- **Buttons**: origins at button tops, press = move down (glTF −Y) about 1.2 mm.
- **LEDs**: `Saturn Power LED` (green) and `Saturn Access LED` (amber) have their own materials, so the app can switch emission.
- **Cartridge flap**: origin on its rear hinge, can swing if wanted.
- **Disc well**: spindle + lens modelled under the lid. No disc mesh; `Saturn Spindle` is the place to parent one.

### Approximations **[?]**
- Rear and underside details come from the Japanese Model 1 and US Model 2 photos (same shell). No US Model 1 rear/underside photo found.
- Rating label text adapted from the MK-80000A label. Bottom caution label wording is generic.
- LED positions on the fascia lip, disc well shape and lid underside: no open-lid reference found.
- Logos are vector art from `reference/*.svg` (SEGA logo, Saturn emblem, SEGA SATURN wordmark), read at build time by `svg_shapes()` in `build.py`. Other lettering uses substitute fonts: Copperplate (fascia legends), Arial (labels, button text).
- Edges: seam chamfers only, no other geometric bevels.

---

# Reference brief (research phase)

Everything below is the research brief written before the build.
Labels: **[SRC]** = from a cited source, **[OBS]** = read off public-domain photos (Evan-Amos set), **[?]** = not confirmed, check before modelling.

## 0. Focus (set by user): US Model 1 (MK-80000) is the build target
- **Decided: build the North American black Model 1, MK-80000** (oval buttons, access light, 1995 launch). Built, see top.
- Model 2 (MK-80000A: round buttons, no access light) and the Japanese grey/white consoles are reference only. The Model 1 shell shape is shared with the Japanese grey HST-3200/3210.
- Photo coverage: US Model 2 has full exterior + teardown + rear (Evan-Amos). US Model 1 has front views only on Commons, so use the Japanese Model 1 set for hidden geometry (same shell) and swap colour, legends and labels. Which legends/labels differ on NA Model 1 is **[?]**.
- US-specific features seen in photos **[OBS]**: matt black ABS, 2-pin AC inlet, UL-marked label on the rear, Model 2 shows "SEGA" on the lower front centre and a Saturn ring-planet symbol on the lid.
- Japanese grey Model 1 and white Model 2 are kept as secondary references.

## 1. Pick the variant first

| Variant | Model no. | Case | Buttons | Notes |
|---|---|---|---|---|
| **Model 1, Japan (recommended)** | HST-3200 / HST-3210 | Grey, black cartridge flap, glossy black front fascia | Blue ovals: Power, Open, Access/Reset **[?]** | Best photo coverage, all 6 sides + teardown set |
| Model 1, NA/EU | MK-80000 / MK-80200-50 | Black | Same oval layout | Evan-Amos NA set, front view only |
| Model 2, Japan | HST-3220 | White ("mist grey"), no gloss fascia | Round Power/Reset, rectangular Open | Cheaper board, same outer size |
| Model 2, NA/EU | MK-80000A / MK-80200A-50 | Black | Round Power, rect Open, LED between | Full US disassembly + rear view with battery door off |

HST-3200 = CD logic on a separate SH-1 board. HST-3210 = moved to main board. Case looks the same from outside. **[SRC: RetroTech wiki]**
Museum scene fit: grey JP Model 1 is the iconic one. Decide with the user before building.

## 2. Overall size **[SRC]**
- 260 W × 230 D × 83 H mm (Sega PAL service manual spec table, same on all models).
- Weight about 1.66 kg (Dimensions.com, uncited). Mains-powered, power supply inside.
- Dimensions.com also lists a front/top/side drawing set for the Saturn (page link in SOURCES.md). Not yet inspected for scale accuracy.

## 3. Anatomy, top to bottom (JP Model 1, from photos)

### 3.1 Case shell **[OBS]**
- Two-part shell: grey upper case + grey lower case, seam runs round the whole body about one third up the side. Sega's PAL manual says the top case comes off after 6 screws; iFixit counts 5 black base screws on a US unit (one under a sticker). Counts differ by region/revision, check the underside photo **[SRC: Sega manual, iFixit]**.
- Front is lower than the rear; the body is wedge-like with the **front corners cut into angled "foot" blocks** either side of a recessed centre.
- Front centre: stepped recess holding **two controller ports** (Saturn 9-pin, flat trapezoid sockets, small raised "INPUT 1 / 2" legends).
- Both sides (US Model 1 photo set, `us-model1-ebay-07/13`): five groups of five short vent slots on the upper flank, in the rear 58 % only (behind the panel line). Front part of the flank is plain.
- Case grain: light matte texture, not glossy.

### 3.2 The lid (CD compartment cover) **[OBS + SRC]**
- Rounded, slightly domed panel, set into a shallow recess in the top. It is **not flat**: surface curves down toward the front edge and the plan shape is a soft rounded-trapezoid, narrower at the rear, wide at the front with a curved front edge.
- A **glossy dark crescent / swoosh inlay** sits in the upper right of the lid, plus a flat recess line leading to it. This is a signature feature, model it as a separate dark glossy part with a tapered slot shape.
- Printed on lid: "SEGA" wordmark near rear centre, "SEGA SATURN" logo with planet swirl below it (white on grey Model 1).
- Three small raised slash marks "///" near the front edge, finger-grip detail. Mk2 black has them too.
- Panel gap round lid is thin and even. Lid sits flush with surrounding top.
- Mechanism **[SRC: Sega service manual via RetroTech wiki]**: lid is spring-loaded. Parts: lid spring bracket (2 screws), spring, **oil damper** (2 screws), a release lever that frees a boss to remove the lid. The Open button flips a white lever + spring + steel plate behind the fascia to release it **[SRC: Racketboy forum]**. A door-close detection switch tells the CD drive the lid is shut.
- Hinge side and open angle: **[?]** Logic says hinge at the rear edge (button at front, spring/damper behind), front edge rises. No open-lid photo found yet. See gaps.

### 3.3 Disc area (no tray) **[OBS]**
The Saturn has **no sliding tray**. The disc sits directly on the drive spindle in a well under the lid.
- With the top case removed (Breakdown-02): CD drive is a black plastic deck on **four tall black posts** (rubber-mounted), with a round black turntable/spindle, a long black laser sled track and two white round guide pins on the right.
- Under the deck: a silver shield plate with louvred vent slots (Breakdown-03), then the main board, then lower shell.
- Inside the lid underside there should be a **disc clamp / stabiliser** **[?]**, not visible in any photo found. Needs an open-lid reference.
- Well opening in the top case is a rounded shape matching the lid. Depth: the deck top sits just under the top-case surface **[?]**.

### 3.4 Cartridge slot (rear top) **[OBS]**
- Shallow trapezoid tray sunk into the deck behind the lid (wider at the rear, open to the rear edge). The slot housing stands in it: door with a pill-shaped recess and "CARTRIDGE INPUT", lower pad at each end. (Earlier note said raised platform: wrong, see `us-model1-ebay-04`.)
- Black hinged **flap** (separate part) with ribbed end tabs, legend "CARTRIDGE INPUT" along it, sits proud of the surface.
- Slot is 134-pin edge connector CN1 for RAM/ROM carts **[SRC]**.

### 3.5 Front fascia and buttons (Model 1 JP) **[OBS]**
- Glossy **smoked-black curved band** that follows the front curve of the lid, tapering to the ends. Silver-white micro legends "POWER" (left) and "ACCESS" (right).
- Three blue buttons: left round-oval (Power), centre wide oval (Open), right round-oval (Access/Reset **[?]**). Soft translucent blue. Oval buttons are the Model 1 identifier; Model 2 changed to round + rectangular.
- Separate Power lamp and Access lamp on Model 1 **[SRC]**.

### 3.6 Rear (JP Model 1) **[OBS]**
- Label plate (HST-3210, serial, AC 100V 50/60Hz 12W) centre, vent slot groups above, silver/black printed sticker.
- Right: 2-pin AC inlet (top), rectangular expansion/comms port and round 8-pin **A/V multi-out** below it.
- Left (rear-left corner): **battery door** with a small flip lever, CR2032 behind **[SRC: iFixit: press the plastic lever]**.
- Rear lower edge has stepped cuts where the two halves meet.

### 3.7 Underside **[OBS]**
- Five screw bosses (one hidden under a label), many parallel vent slot groups left/right, large rectangular dark safety label centre, small raised bosses and ribs, **two dark rubber feet pads** visible at the front corners; rear feet **[?]**.
- Controller ports appear as cut-outs at the front edge.

### 3.8 Internals (only if the lid/tray area is shown open) **[OBS]**
Power supply board along the left, brass/orange. Power button + plunger left front. Main board green, CPUs and VDPs in the middle, backup battery holder top right. Pictured in detail by Evan-Amos Breakdown 02–05 and Mk2 V1/V2 02–05.

## 4. Colour and material notes
- Model 1 JP grey: mid-light warm grey, matte ABS, slight yellowing with age (do not bake in yellowing unless wanted). Colour must be sampled from the PD photos, no official Pantone found **[?]**.
- Fascia: gloss black plastic. Buttons: translucent blue. Flap: dark grey/black.
- Model 2: matt black (NA) or white (JP). Logo printed white (Mk1 grey) or silver.
- Per project quality bar: baked PBR textures, real holes for vents/ports, no near-coplanar faces. See memory note 3D model quality bar.

## 5. Suggested build order (when you say go)
1. Block lower shell, upper shell, seam, front foot wedges (scale 260×230×83).
2. Front recess + 2 controller ports, fascia, buttons.
3. Lid recess, lid dome, swoosh inlay, grip marks, logos (bake as decal).
4. Cartridge platform + flap.
5. Rear: label, vents, inlet, AV port, battery door; underside vents, screw bosses, feet.
6. Optional: open-lid state with CD deck on posts, spindle, disc.

## 6. Gaps still open
- **No open-lid photo or hinge detail** found. Ben Heck Saturn teardown (element14) and a YouTube teardown likely show it.
- Sega Retro (segaretro.org) is behind a bot wall; not scraped. Open it in a normal browser for console pages and photos.
- Dimensions.com drawings not viewed yet.
- Patent USD362870 (Oikawa, filed 1994-05-06, "Video game machine", 7 orthographic views) most likely the shipped Saturn shape. Not confirmed. PDF link in SOURCES.md.
- Exact sizes of lid, fascia, ports: derive from patent FIG. 6 (top) plus Evan-Amos top/front photos once downloaded. Do not guess.

See `reference/SOURCES.md` for links and `reference/commons-manifest.json` for 80 licensed photo URLs.
