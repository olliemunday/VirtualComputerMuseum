#!/usr/bin/env python3
"""Make the four images of a jewel case package from scans: only cropped and resampled, nothing is redrawn.

    uv run --no-project --with pillow --with numpy python3 3d-web/tools/jewel-art.py OUT_DIR \
        --front front.png [--inside inside.png] --back traycard.png --disc disc.png [--card-width 150] [--size 2048]

OUT_DIR gets front.png, inside.png, back.png, disc.png (the names the jewel case script expects; give --inside only if
there is a scan of it). Needs the generic model's proportions (models/software/jewel-case/README.md):
  front, inside  square (120.6 mm sheet): resized to size x size
  back           the traycard, cropped to 139.4 x 118 mm: a real card is about 150 mm wide with a folded spine strip each
                 side, so (card-width - 139.4) / 2 mm is cut off both sides; --card-width 139.4 keeps it all.
                 Pass --card-height if the scan is not 118 mm tall (default 118: the output is then 139.4 : 118).
  disc           the disc is found against the scan background (the colour of the top-left corner), squared edge to edge
Each output stays under 8 MB (the app's texture limit); if one does not, it is saved as a JPEG-quality PNG at a smaller size.
"""
import argparse
from pathlib import Path
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
ap = argparse.ArgumentParser()
ap.add_argument('out')
ap.add_argument('--front', required=True)
ap.add_argument('--inside')
ap.add_argument('--back', required=True)
ap.add_argument('--disc', required=True)
ap.add_argument('--card-width', type=float, default=150, help='width of the traycard scan in mm (default 150)')
ap.add_argument('--card-height', type=float, default=118, help='height of the traycard scan in mm (default 118)')
ap.add_argument('--size', type=int, default=2048)
a = ap.parse_args()
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
LIMIT = 8 << 20


def save(im, name):
    size = im.size
    while True:
        im.save(out / name, optimize=True)
        if (out / name).stat().st_size < LIMIT:
            break
        size = (round(size[0] * .85), round(size[1] * .85))
        im = im.resize(size, Image.LANCZOS)
    print(name, im.size, (out / name).stat().st_size // 1024, 'KB')


def load(p):
    return Image.open(p).convert('RGB')


S = a.size
save(load(a.front).resize((S, S), Image.LANCZOS), 'front.png')
if a.inside:
    save(load(a.inside).resize((S, S), Image.LANCZOS), 'inside.png')

tray = load(a.back)
w, h = tray.size
cut = round(w * max(a.card_width - 139.4, 0) / 2 / a.card_width)
tray = tray.crop((cut, 0, w - cut, h))
# the model's liner is 139.4 x 118 mm: trim or pad nothing, but warn when the scan's shape is off
shape = tray.size[0] / tray.size[1]
if abs(shape / (139.4 / 118) - 1) > .03:
    print(f'warning: back card is {shape:.3f}:1 after cropping, the liner is {139.4 / 118:.3f}:1 (check --card-width / --card-height)')
save(tray.resize((S, round(S * 118 / 139.4)), Image.LANCZOS), 'back.png')

disc = load(a.disc)
arr = np.asarray(disc).astype(int)
bg = arr[:8, :8].reshape(-1, 3).mean(0)
ys, xs = np.where(np.abs(arr - bg).sum(2) > 30)
cx, cy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
r = ((xs.max() - xs.min()) + (ys.max() - ys.min())) / 4
print('disc centre', round(cx), round(cy), 'radius', round(r))
save(disc.crop((round(cx - r), round(cy - r), round(cx + r), round(cy + r))).resize((S, S), Image.LANCZOS), 'disc.png')
