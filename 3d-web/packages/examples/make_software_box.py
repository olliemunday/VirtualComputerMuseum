#!/usr/bin/env python3
"""Make examples/software-box: the placeholder art, the self-contained main.js, the model and the .cpkg.
    uv run --no-project --with pillow python3 3d-web/packages/examples/make_software_box.py
main.js = common/box.js + software-box.main.js (a built-in package gets box.js put in front by packages/build.py; an imported
package must carry it). model.glb is public/software-box.glb (models/software/software-box).
Image sizes (6 px per mm, the shape of each print node; see models/software/software-box/README.md):
front/back 1218 x 1522, left/right 306 x 1522, top/bottom 1218 x 306, book front/back 900 x 1085, book spine 28 x 1085,
sleeve 750 x 756, disc 1200 x 1200.
"""
import shutil, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

here = Path(__file__).resolve().parent
web = here.parents[1]
out = here / 'software-box'
art = out / 'art'
art.mkdir(parents=True, exist_ok=True)
FONT = '/System/Library/Fonts/Helvetica.ttc'
NAVY, TEAL, WHITE, GREY, PAPER = (18, 38, 82), (0, 150, 160), (255, 255, 255), (200, 210, 225), (236, 232, 220)


def font(size, bold=False):
    return ImageFont.truetype(FONT, size, index=1 if bold else 0)


def centred(d, w, y, text, f, fill):
    d.text(((w - d.textlength(text, font=f)) / 2, y), text, font=f, fill=fill)


def panel(name, size, bg, lines, band=None, vertical=False):
    im = Image.new('RGB', size, bg)
    d = ImageDraw.Draw(im)
    w, h = size
    if band:
        d.rectangle((0, 0, w, h // 14), fill=band)
        d.rectangle((0, h - h // 14, w, h), fill=band)
    if vertical:   # a narrow face: text turned to read down the face
        txt = Image.new('RGBA', (h, w), (0, 0, 0, 0))
        td = ImageDraw.Draw(txt)
        td.text((h * .06, w * .2), lines[0][0], font=font(int(w * .55), True), fill=lines[0][1])
        im.paste(txt.rotate(-90, expand=True), (0, 0), txt.rotate(-90, expand=True))
    else:
        for y, text, size_, fill, bold in lines:
            centred(d, w, y, text, font(size_, bold), fill)
    im.save(art / f'{name}.png', optimize=True)


panel('front', (1218, 1522), NAVY, [(420, 'EXAMPLE', 200, WHITE, True), (700, 'Software', 150, TEAL, True),
      (900, 'Version 1.0 for Windows', 70, GREY, False), (1330, 'CD-ROM', 70, WHITE, True)], TEAL)
panel('back', (1218, 1522), PAPER, [(300, 'Example Software', 110, NAVY, True), (520, 'Replace art/back.png', 60, NAVY, False),
      (620, 'with the back of the box.', 60, NAVY, False)], TEAL)
panel('left', (306, 1522), NAVY, [('EXAMPLE SOFTWARE', WHITE)], TEAL, vertical=True)
panel('right', (306, 1522), NAVY, [('EXAMPLE SOFTWARE', WHITE)], TEAL, vertical=True)
panel('top', (1218, 306), NAVY, [(70, 'EXAMPLE SOFTWARE', 140, WHITE, True)])
panel('bottom', (1218, 306), PAPER, [(100, 'Example Software', 100, NAVY, True)])
panel('book_front', (900, 1085), PAPER, [(300, 'Guide', 150, NAVY, True), (520, 'Example Software', 70, NAVY, False)], TEAL)
panel('book_back', (900, 1085), PAPER, [(300, 'Back cover', 90, NAVY, False)], TEAL)
panel('book_spine', (28, 1085), NAVY, [('GUIDE', WHITE)], vertical=True)
panel('sleeve_front', (750, 756), PAPER, [(240, 'Example Software', 70, NAVY, True), (360, 'CD-ROM', 60, NAVY, False)], TEAL)
panel('sleeve_back', (750, 756), PAPER, [(300, 'Back of the sleeve', 60, NAVY, False)], TEAL)
disc = Image.new('RGB', (1200, 1200), (0, 0, 0))
d = ImageDraw.Draw(disc)
d.ellipse((0, 0, 1199, 1199), fill=WHITE)
d.ellipse((0, 0, 1199, 1199), outline=NAVY, width=16)
d.ellipse((560, 560, 640, 640), fill=PAPER)
centred(d, 1200, 330, 'EXAMPLE SOFTWARE', font(90, True), NAVY)
centred(d, 1200, 450, 'CD-ROM', font(60), NAVY)
disc.save(art / 'disc.png', optimize=True)

glb = web / 'public' / 'software-box.glb'
if not glb.is_file():
    sys.exit(f'{glb} is missing: build models/software/software-box first')
shutil.copyfile(glb, out / 'model.glb')
(out / 'main.js').write_text((here.parent / 'common' / 'box.js').read_text() + '\n' + (here / 'software-box.main.js').read_text())
subprocess.run([sys.executable, str(web / 'tools' / 'pack-cpkg.py'), str(out)], check=True)
