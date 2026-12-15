# Rigging the paper in the web app

Everything here is produced by `scripts/build.py`. The numbers are also stored as custom properties on the
objects, so they arrive as `userData` in three.js if the GLB is exported with custom properties (extras) on.

## The printed sheet: `TTY33_Paper`

The sheet's shape never changes. The print moves by scrolling its texture.

- Material `TTY33_paper_print`, with its own texture `textures/tty33_paper.png` (not the legend atlas).
- One texture tile is 8.5 × 8.5 inches of paper: **85 character cells across** (10 per inch) and
  **51 lines** (6 per inch). Any canvas size works; 1020 × 1020 gives 12 × 20 px cells.
- `u` runs 0 → 1 left to right across the sheet. Printable column `c` (0–71) starts at `u = (6.5 + c) / 85`.
- `v` is distance along the sheet, in tiles, from where it starts under the platen. Row `r` covers
  `v = r/51 … (r+1)/51`. **Row 3 is the line being printed**; rows 4, 5, … are older lines, up the sheet.
- The sheet is 37.2 rows long, so about 34 lines show: row 3 up to row 37. Rows above that are off the
  sheet. Set the texture to repeat in v.

The picture is stored upright, with the newest line at the bottom, as in the PNG. Use the canvas the same
way a glTF texture is used:

```js
const tex = new THREE.CanvasTexture(canvas);
tex.flipY = false;                    // same as textures loaded by GLTFLoader
tex.colorSpace = THREE.SRGBColorSpace;
tex.wrapT = THREE.RepeatWrapping;
paperMaterial.map = tex;              // material named TTY33_paper_print
```

With that, canvas row `R` counted from the **top** is tile row `50 - R`: the print line is canvas row 47,
and older lines are above it.

Two ways to feed the paper (this snippet is written from the UV layout and has not been run, because no
GLB has been exported yet):

1. **Redraw.** Keep the last 34 lines, draw them with the newest on canvas row 47, set `tex.needsUpdate`.
2. **Scroll.** `tex.offset.y += 1/51` moves everything one line up the sheet (animate it for a smooth line
   feed). The canvas then acts as a ring of 51 rows: after `n` line feeds, draw the new line on canvas row
   `(47 + n) % 51` and clear that row first, since it holds the line that left the sheet 51 feeds ago.

## Parts that move with it

| Object | Origin | Motion |
|---|---|---|
| `TTY33_Carriage` (type cylinder and ribbon spools) | at the print position | slides along x. Column `c` is at `x = -0.10287 + c × 0.00254` m (properties `column0_x_m`, `column_pitch_m`). Built at column 36 |
| `TTY33_Platen` | on its axis | turns about x. One line feed = 1/6" of surface = 12.5° (radius 0.77") |
| `TTY33_PlatenKnob` | on the same axis | turns with the platen |
| `TTY33_PaperRoll` | on its axis | turns about x. One line feed ≈ 4.2° at the full 2.25" radius. Scale y and z together to shrink the roll as paper is used |
| `TTY33_PaperRollCradle` | n/a | fixed: spindle, brackets and the feed down into the printer |

Blender's x is also x in glTF, so "about x" and "along x" hold in three.js.
To turn the platen in the direction the paper travels, the top of the platen moves toward the rear.

## Stand

`TTY33_Stand` and `TTY33_StandFeet` lie below the model origin. The origin is still the underside of the
console's base pan, and the floor is at z = −0.6223 m (−24.5"). Hide both objects to put the console on a desk.
