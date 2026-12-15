# pc-tower-atx-3

Generic ATX mid tower of the early Windows XP years (about 2002-2004), empty, for the PC Builder.
Black steel shell with a bubbly silver bezel: fat rounded pillars, arched hood, domed lower door, glossy blue swoosh,
round intake holes, black control pill with blue power light ring, front USB and audio ports. CPU vent in the side
panel. 206 x 487 x 442 mm (W x D x H, plus feet); the steel box is 196 x 431 x 421.
The bezel skin is one function, `surf(x, z)` in `scripts/build.py`; the area round the bays stays flat for drives.

Build: `blender -b --factory-startup --python scripts/build.py`
Writes `pc-tower-atx-3.blend`. Procedural, flat materials, no textures or bake. No GLB export yet.
Not yet copied to `3d-web/public/` or added to `src/pc-build/catalog.json`.

## Frame
Same as pc-tower-atx-2 (same chassis, mounts and node names, new skin): metres, Z up, front = -Y, origin = floor
centre. Board on the +X wall, component side facing -X. Dimensions are constants in `scripts/build.py`.

## Mounts (Blender frame, mm)
| Empty | Position | Notes |
|---|---|---|
| `Mount_Board` | (88.2, 115.5, 174), -90° about Y | TX97-XE frame. Rear PCB edge at y = 221.5 for a 212 mm deep board; depth d needs y = 221.5 - d/2. |
| `Mount_Bay525_1` / `_2` | (0, -157, 370 / 328) | two CD bays; x centre, z bay floor, y = cover front + 74 |
| `Mount_Bay35_1` / `_2` | (0, -157, 296 / 270.6) | two external floppy bays |
| `Mount_BayHDD_1` / `_2` / `_3` | (0, -127, 232 / 198 / 164) | internal hard disk bays under the floppies, same cage |

## Node names the app can use
- Cover: `Left side panel`; screws `Case Screw - Left Upper` / `Case Screw - Left Lower`.
- Power: `Power button`, `Reset button`, `Power button - blue light ring`, `Power LED - lens`, `Disk Activity LED - lens`.
- Bay blanks: `5.25 Bay N blank cover`, `3.5 Bay N blank cover` (N = 1, 2).
- Slots: `Expansion slot N - bracket` / `- bracket screw tab` / `- bracket screw` (N = 1..7, 1 by the I/O).
- `ATX I/O shield`: cut for the TX97-XE ports; hide for a board with its own.
- Front ports (display only): `Front USB port 1` / `2`, `Front headphone jack`, `Front microphone jack`.
