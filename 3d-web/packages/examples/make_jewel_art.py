#!/usr/bin/env python3
"""Draw the placeholder front and back art for examples/jewel-case (replace these PNGs with a title's own scans).

    uv run --no-project --with pillow python3 3d-web/packages/examples/make_jewel_art.py

front.png and inside.png 1200 x 1200 (the 120.6 mm cover and its inside), back.png 1394 x 1180 (the 139.4 x 118 mm traycard,
seen from behind), disc.png 1200 x 1200 (the 120 mm CD label, disc edge to edge).
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

out = Path(__file__).resolve().parent / 'jewel-case' / 'art'
out.mkdir(parents=True, exist_ok=True)
FONT = '/System/Library/Fonts/Helvetica.ttc'
NAVY, TEAL, WHITE, GREY = (18, 38, 82), (0, 150, 160), (255, 255, 255), (200, 210, 225)


def font(size, bold=False):
    return ImageFont.truetype(FONT, size, index=1 if bold else 0)


def centred(d, w, y, text, f, fill):
    d.text(((w - d.textlength(text, font=f)) / 2, y), text, font=f, fill=fill)


# Front: a square cover.
im = Image.new('RGB', (1200, 1200), NAVY)
d = ImageDraw.Draw(im)
d.rectangle((0, 0, 1200, 90), fill=TEAL)
d.text((50, 22), 'EXAMPLE', font=font(46, True), fill=WHITE)
d.ellipse((380, 250, 820, 690), fill=TEAL)
d.ellipse((480, 350, 720, 590), fill=NAVY)
d.rectangle((560, 430, 640, 510), fill=WHITE)
centred(d, 1200, 760, 'Example Software', font(110, True), WHITE)
centred(d, 1200, 900, 'Version 1.0 for Windows', font(56), GREY)
d.rectangle((0, 1110, 1200, 1200), fill=TEAL)
d.text((50, 1132), 'CD-ROM', font=font(46, True), fill=WHITE)
im.save(out / 'front.png', optimize=True)

# Back: the liner, wider than tall.
im = Image.new('RGB', (1394, 1180), WHITE)
d = ImageDraw.Draw(im)
d.rectangle((0, 0, 1394, 150), fill=NAVY)
d.text((60, 40), 'Example Software', font=font(72, True), fill=WHITE)
d.text((60, 210), 'System requirements', font=font(52, True), fill=NAVY)
for i, line in enumerate(['PC with a 486 or faster processor', '8 MB of memory', '40 MB of free disk space',
                          'CD-ROM drive, VGA display', 'Windows 95 or later']):
    d.text((90, 300 + i * 80), '- ' + line, font=font(44), fill=(60, 60, 70))
d.rectangle((60, 780, 1334, 1130), outline=GREY, width=4)
d.text((100, 820), 'Replace this art: any PNG set on the Back liner shows here.', font=font(40), fill=(110, 110, 120))
d.rectangle((1000, 860, 1280, 1100), fill=(235, 238, 245))
for x in range(1020, 1270, 14):
    d.rectangle((x, 880, x + (6 if x % 28 else 9), 1080), fill=NAVY)
im.save(out / 'back.png', optimize=True)

# Inside of the cover: plain with a line of text.
im = Image.new('RGB', (1200, 1200), WHITE)
d = ImageDraw.Draw(im)
d.text((70, 80), 'Setting up Example Software', font=font(60, True), fill=NAVY)
for i, line in enumerate(['1. Insert the compact disc into your CD-ROM drive.', '2. Click Install Example Software.', '3. Follow the instructions on the screen.']):
    d.text((70, 220 + i * 80), line, font=font(40), fill=(60, 60, 70))
im.save(out / 'inside.png', optimize=True)

# CD label: the disc fills the square; the centre hole is not drawn (the model has the hub there).
im = Image.new('RGB', (1200, 1200), (222, 223, 218))
d = ImageDraw.Draw(im)
d.ellipse((6, 6, 1194, 1194), fill=(190, 196, 206))
d.ellipse((330, 330, 870, 870), fill=NAVY)
d.ellipse((470, 470, 730, 730), fill=(222, 223, 218))
centred(d, 1200, 930, 'Example Software', font(80, True), NAVY)
centred(d, 1200, 1030, 'Version 1.0', font(44), (70, 80, 100))
im.save(out / 'disc.png', optimize=True)
