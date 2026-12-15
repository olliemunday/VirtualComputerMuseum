# pc-tower-atx-1

Generic late-1990s beige ATX mid tower, empty, for the PC Builder. 198 x 446 x 441 mm (W x D x H, plus feet).

Two steps, both headless:

1. `blender --background --factory-startup --python scripts/build.py` builds the geometry with procedural
   node materials and saves `pc-tower-atx-1.blend`. No bake, no export.
2. `blender -b pc-tower-atx-1.blend -P scripts/bake.py -- 4096` bakes two atlases (`exterior` = cover + bezel,
   `interior` = everything else) to `textures/atx1_*_{basecolor,normal,orm}.png` and writes
   `pc-tower-atx-1.glb` (WebP textures, Draco meshes). About 90 s on the GPU. The .blend is not changed.

Occlusion is in the ORM red channel and, at 40 %, in the base colour; the interior's is baked with the cover off.
LED lenses and lettering (`ob['bake'] = 0`) keep flat materials so the app can light or restyle them.
The bake also installs the GLB as `3d-web/public/pc-case-atx-1.glb` (WebP textures, Draco meshes, about 3 MB).
Catalog: case `generic-atx-tower` ("Vionex ATX mid tower") in `src/pc-build/catalog.json`; `hddMount` puts the hard disk in `Mount_HDD_1`.

## Frame
Same as pc-tower-3 / pc-case-vionex: metres, Z up, front = -Y, origin = floor centre. Board on the +X wall,
component side facing -X. All dimensions are constants at the top of `scripts/build.py`.

## Mounts (Blender frame, mm)
| Empty | Position | Notes |
|---|---|---|
| `Mount_Board` | (88.85, 105, 174.5), -90° about Y | TX97-XE frame: PCB centre of a 305 x 213 board, +x to PS/2 corner, +y to rear edge. Rear edge lands 1.5 mm inside the rear panel. A deeper board (244 mm) needs its root offset so the rear edge stays at +106.5. |
| `Mount_Bay525_1` / `_2` | (0, -155, 378.25 / 335.65) | x centre, z drive underside, y = drive face + 74 (floppy GLB convention) |
| `Mount_Bay35_1` / `_2` | (0, -155, 305.8 / 278.8) | external floppy bays |
| `Mount_HDD_1` / `_2` / `_3` | (0, -126, 250 / 223 / 196) | internal bays under the floppies, same cage |

## Bay sizes (checked 2026-11-19, no drive touches the case)
| Bay | Opening W x H | Drive envelope | Clearance |
|---|---|---|---|
| 5.25" | 149 x 42.6 | 146.05 x 41.3 x 203 | 1.5 mm each side, 0.65 mm top and bottom |
| 3.5" external | 103.6 x 27 | 101.6 x 25.4 (`floppy-drive-1.glb`) | 1 mm each side, 0.8 mm top and bottom |
| 3.5" internal | cage 103.6 wide, 27 pitch | 101.6 x 25.4 x 146 (`hard-drive-ide-1.glb`) | 1 mm each side, 1.6 mm between drives |

A drive rests 0.2 mm above the ledges folded in from the cage walls (5.25" bay 2: 0.85 mm above the cage floor).
The hard disk stands 3 mm past the rear of the 3.5" cage, so that cage's rear lips fold outward.

Rear slot opening n (1 nearest the I/O block) spans board x -150 + (7 - n) * 20.32 .. +18.3 mm, matching the
TX97-XE slots (ISA4 = opening 7, ISA1 / PCI4 share opening 4, PCI1 = opening 1).

## Board fit (checked 2026-11-19 with asus-tx97-xe.blend at `Mount_Board`)
- Only contacts: PCB on the nine standoffs, rear connectors through the blank I/O shield (both intended).
- Clearances: floor 21 mm, PSU 23 mm, PCB underside to tray 6.3 mm, PCB front edge to 3.5" cage 54.5 mm (23.5 mm for a 244 mm deep board).
- Rear I/O block (x 58..88, z 218..323) is inside the aperture (x 45.9..90.4, z 169.5..328.3); D-subs stand 5 mm proud of the panel.
- ISA slots sit 2.0..2.7 mm above their opening's lower edge, PCI slots 17.2..18.0 mm (TX97-XE slot pitch is not an exact 20.32).
- Standoffs follow the TX97-XE's holes; a full-depth ATX board's front row (about 227 mm from the rear row) has none yet.

## Node names the app can use
- Cover: `One-piece top and side panel`; screws `Case Screw - Left` / `Right` / `Top` (same names as pc-tower-3).
- Power: `Power button`; `Reset button`; `Power LED - clear rectangular lens`; `Disk Activity LED - clear rectangular lens`.
- Bay blanks: `5.25 Bay 1 blank cover`, `5.25 Bay 2 blank cover`, `3.5 Bay 1 blank cover`, `3.5 Bay 2 blank cover`.
- Slots: `Expansion slot N - bracket`, `Expansion slot N - bracket screw tab` (N = 1..7); the screw stays.
- `ATX I/O shield - blank plate`: sits just inside the I/O aperture so a board's rear connectors poke through it. Hide it for a board that brings its own shield.
