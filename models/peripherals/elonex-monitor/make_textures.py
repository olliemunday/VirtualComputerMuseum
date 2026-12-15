from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import math

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "textures"
OUT.mkdir(exist_ok=True)

FONT_PATH = "/System/Library/Fonts/Supplemental/Arial.ttf"
BOLD_PATH = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"

def font(size, bold=False):
    return ImageFont.truetype(BOLD_PATH if bold else FONT_PATH, size)

def front_badge():
    source = Image.open(ROOT / "elonex-logo.jpeg").convert("RGB")
    dark = Image.new("L", source.size)
    dark.putdata([255 if sum(pixel) / 3 < 100 else 0 for pixel in source.get_flattened_data()])
    bounds = dark.getbbox()
    if bounds is None:
        raise ValueError("No dark logo boundary found in elonex-logo.jpeg")
    source.crop(bounds).save(OUT / "front_elonex.png")

def rear_label():
    im = Image.new("RGBA", (1600, 900), (198, 198, 184, 255))
    d = ImageDraw.Draw(im)
    d.text((265, 58), "ELONEX", font=font(245, True), fill=(22, 23, 21, 255))
    d.text((500, 310), "I N T E N T E L", font=font(65), fill=(30, 31, 28, 255))
    d.text((80, 425), "Data per computer", font=font(43), fill=(43, 43, 39, 255))
    d.text((80, 485), "Model / Modèle : 15-400006/08H2", font=font(43), fill=(43, 43, 39, 255))
    d.text((80, 545), "Rating : 100-240V ~ 50/60Hz  1.5A", font=font(43), fill=(43, 43, 39, 255))
    d.text((80, 605), "Made in China / Fabriqué en Chine", font=font(43), fill=(43, 43, 39, 255))
    for x in range(950, 1490, 7):
        if (x * 13) % 11 > 3:
            d.rectangle((x, 680, x + (3 if x % 4 else 5), 795), fill=(25, 26, 23, 255))
    d.text((1030, 807), "5N1500048901", font=font(31), fill=(35, 36, 32, 255))
    d.rounded_rectangle((5, 5, 1594, 894), radius=45, outline=(128, 129, 119, 255), width=6)
    im.save(OUT / "rear_serial.png")

def rear_connector_panel():
    """All connector detail is printed; no raised socket or lettering geometry."""
    scale = 8  # pixels per millimetre; panel is 294 x 63 mm.
    width, height = 294 * scale, 63 * scale
    im = Image.new("RGB", (width, height), (190, 185, 163))
    d = ImageDraw.Draw(im)

    def box(x, z, w, h):
        x += 147  # Model X is centred; texture X starts at the left panel edge.
        return ((x - w / 2) * scale, (154.5 - z - h / 2) * scale,
                (x + w / 2) * scale, (154.5 - z + h / 2) * scale)

    def rounded(x, z, w, h, radius, fill, outline=None, line=1):
        d.rounded_rectangle(box(x, z, w, h), radius=radius * scale,
                            fill=fill, outline=outline, width=line * scale)

    def screw(x, z, radius=2.15):
        cx, cy = ((x + 147) * scale, (154.5 - z) * scale)
        r = radius * scale
        d.ellipse((cx-r-2, cy-r-2, cx+r+2, cy+r+2), fill=(104, 105, 96))
        d.ellipse((cx-r, cy-r, cx+r, cy+r), fill=(179, 181, 174),
                  outline=(91, 94, 88), width=2)
        d.arc((cx-r+3, cy-r+3, cx+r-3, cy+r-3), 195, 335,
              fill=(224, 224, 212), width=3)
        d.line((cx-r*0.72, cy, cx+r*0.72, cy), fill=(49, 52, 48), width=5)
        d.line((cx-r*0.65, cy-3, cx+r*0.65, cy-3), fill=(118, 121, 113), width=2)

    # IEC C14 power inlet: painted rim, dark well, and three flat contact graphics.
    rounded(102, 126, 43, 32, 4, (93, 94, 84), (63, 65, 58))
    rounded(102, 126, 39, 28, 3.4, (32, 34, 31), (135, 134, 117), 1)
    rounded(102, 126, 34.5, 23.5, 2.6, (16, 19, 18), (48, 51, 46), 1)
    for x in (92, 112):
        rounded(x, 126, 2.4, 7.4, 0.3, (176, 178, 165), (66, 70, 63))
        d.line(box(x - 0.55, 126, 0.25, 6), fill=(218, 218, 199), width=2)
    rounded(102, 134, 7.4, 2.4, 0.3, (177, 179, 165), (66, 70, 63))
    for x in (73.5, 130.5):
        screw(x, 126, 2.5)

    # D-sub mounting plates, recessed inserts, sockets, and captive screws.
    for name, x, stretch, blue in (("DE-9", -31, 1.0, True),
                                   ("DB-25", -88, 1.48, False)):
        print("Drawing D-sub", name, x)
        rounded(x, 125, 51 * stretch, 41, 1.8, (159, 160, 148), (110, 112, 103))
        rounded(x, 125, 49.8 * stretch, 39.8, 1.5, (172, 173, 160), (199, 199, 180))
        label_font = font(42)
        bounds = d.textbbox((0, 0), name, font=label_font)
        tx = (x + 147) * scale - (bounds[2] - bounds[0]) / 2
        ty = (154.5 - 140.5) * scale - (bounds[3] - bounds[1]) / 2 - bounds[1]
        d.text((tx, ty), name, font=label_font, fill=(78, 80, 72))
        shell_w = 31 * stretch
        shell_h = 12
        rounded(x, 125, shell_w + 2, shell_h + 2, 3.0, (76, 80, 75), (203, 205, 194), 1)
        rounded(x, 125, shell_w, shell_h, 2.5, (184, 186, 175), (82, 85, 79), 1)
        rounded(x, 125, shell_w - 3.4, shell_h - 3.1, 1.8,
                (30, 100, 143) if blue else (30, 32, 29), (63, 66, 60), 1)
        rows = (5, 4) if name == "DE-9" else (13, 12)
        for row, count in enumerate(rows):
            for index in range(count):
                px = x + (index - (count - 1) / 2) * 2.75
                pz = 125 + (0.5 - row) * 3
                cx, cy = (px + 147) * scale, (154.5 - pz) * scale
                d.ellipse((cx-6.5, cy-6.5, cx+6.5, cy+6.5), fill=(178, 158, 94))
                d.ellipse((cx-4.1, cy-4.1, cx+4.1, cy+4.1), fill=(21, 30, 29))
                d.point((cx-1, cy-2), fill=(103, 113, 100))
        for dx in (-20 * stretch, 20 * stretch):
            screw(x + dx, 125)

    # Factory service aperture and covered cable exit.
    rounded(0, 101, 11, 3, 0.5, (40, 43, 37), (120, 120, 105))
    d.line(box(0, 102, 9.5, 0.2), fill=(101, 101, 87), width=2)
    cx, cy = (-134 + 147) * scale, (154.5 - 123) * scale
    radius = 5.8 * scale
    d.ellipse((cx-radius-2, cy-radius-2, cx+radius+2, cy+radius+2), fill=(111, 110, 94))
    d.ellipse((cx-radius, cy-radius, cx+radius, cy+radius), fill=(25, 28, 25))
    for name, x, expected in (("DB-25", -88, (30, 32, 29)),
                              ("DE-9", -31, (30, 100, 143)),
                              ("IEC", 102, (16, 19, 18))):
        pixel = im.getpixel((round((x + 147) * scale), round((154.5 - 125) * scale)))
        assert pixel == expected, (name, pixel, expected)
    im.save(OUT / "rear_connector_panel.png")
    print("Rear connector artwork verified: DB-25, DE-9, and IEC")


if __name__ == "__main__":
    front_badge()
    rear_label()
    rear_connector_panel()
