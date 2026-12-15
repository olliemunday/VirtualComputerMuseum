"""ENIAC front panels and type-specific covers, data-driven per unit type.

Layouts are authored as seen by a viewer standing in front of the cell
(MB(mirror=True)): x from -11.5 (viewer's left) to +11.5, z relative to the
panel bottom. Evidence per type is in the TYPES docstrings and NOTES.md.
"""
import math
from eniac_lib import MB, Cutters, solid_box, cut_into
from eniac_parts import (COVER_Y, Z_D, Z_PANEL, Z_A, Z_N, SHORT_PANEL, PLATE_H1, PLATE_H2,
                         cover, flat_plate, name_plate_rivets)

PW = 11.5           # panel box half width
PANEL_Y0 = COVER_Y - 0.15


class Front:
    def __init__(self, mb, tiles, z0, z1):
        self.mb, self.tiles, self.z0, self.z1 = mb, tiles, z0, z1
        self.cut = Cutters(mb)
        self.k = 0

    def Z(self, z):
        return self.z0 + z

    # ------------------------------------------------------------ elements
    def plate(self, x, z, w, h, tile, d=0.06):
        z = self.Z(z)
        self.mb.box("labels", x - w / 2, x + w / 2, -0.02, d, z - h / 2, z + h / 2, tile=self.tiles[tile])

    def knob(self, x, z, s=2.4, tile="decade", r=0.4, aux=False):
        """Legend plate + bakelite pointer knob (fortsill-20)."""
        self.plate(x, z, s, s, tile)
        zz = self.Z(z) - s * 0.06
        mb = self.mb
        mb.cyl_y("knob", x, zz, 0.04, 0.42, r, seg=12, r_front=r * 0.82)
        self.k += 1
        a = math.radians((self.k * 67) % 300 - 150)          # pointer angles vary
        L = r * 2.3
        mb.obox("knob", (x + math.sin(a) * L * 0.25, 0.6, zz + math.cos(a) * L * 0.25),
                (r * 0.55, 0.4, L), 'Y', a)
        if aux:                                              # small round clear/repeat knob
            mb.cyl_y("knob", x + s * 0.33, self.Z(z) + s * 0.3, 0.04, 0.34, 0.2, seg=10)

    def knob_row(self, xs, z, **kw):
        for x in xs:
            self.knob(x, z, **kw)

    def neon(self, x, z, w=1.3, h=3.2, cols=2, rows=5):
        """Neon window: pocket, slotted grille, lamp sheet (fortsill-20)."""
        z = self.Z(z)
        self.cut.box(x - w / 2, x + w / 2, -0.5, 0.2, z - h / 2, z + h / 2)
        mb = self.mb
        g = solid_box(x - w / 2 - 0.02, x + w / 2 + 0.02, -0.26, -0.18, z - h / 2 - 0.02, z + h / 2 + 0.02, sx=mb.sx)
        c = Cutters(mb)
        sw = (w - 0.25) / cols
        sh = (h - 0.3) / rows
        for i in range(cols):
            for j in range(rows):
                cx = x - w / 2 + 0.125 + sw * (i + 0.5)
                cz = z - h / 2 + 0.15 + sh * (j + 0.5)
                c.box(cx - sw * 0.32, cx + sw * 0.32, -0.4, 0.0, cz - sh * 0.3, cz + sh * 0.3)
        cut_into(mb, "crackle", g, c)
        mb.box("neon", x - w / 2 + 0.05, x + w / 2 - 0.05, -0.46, -0.42, z - h / 2 + 0.05, z + h / 2 - 0.05)

    def jack(self, x, z, r=0.22):
        z = self.Z(z)
        self.cut.cyl_y(x, z, -0.6, 0.2, r, seg=10)
        self.mb.ring_y("nickel", x, z, -0.03, 0.09, r - 0.03, r + 0.14, seg=10)

    def jack_row(self, xs, z, **kw):
        for x in xs:
            self.jack(x, z, **kw)

    def rib(self, z, x0=-10.6, x1=10.6):
        z = self.Z(z)
        self.mb.box("crackle", x0, x1, -0.04, 0.3, z - 0.28, z + 0.28, bevel=0.06)
        for x in (x0 + 0.5, x1 - 0.5, (x0 + x1) / 2):
            self.mb.cyl_y("nickel", x, z, 0.28, 0.36, 0.11, seg=8, smooth=False)

    def meter(self, x, z, r=1.3, tile="meter"):
        z = self.Z(z)
        self.cut.cyl_y(x, z, -0.45, 0.2, r, seg=24)
        self.mb.cyl_y("labels", x, z, -0.47, -0.3, r + 0.07, seg=24, tile=self.tiles[tile], smooth=False)
        self.mb.ring_y("nickel", x, z, -0.03, 0.22, r - 0.1, r + 0.22, seg=24)

    def scope(self, x, z, r=2.4):
        self.meter(x, z, r, tile="crt")

    def button(self, x, z, r=0.3, mat="knob"):
        self.mb.cyl_y(mat, x, self.Z(z), -0.03, 0.4, r, seg=12, r_front=r * 0.9)

    def key_switch(self, x, z):
        self.mb.cyl_y("nickel", x, self.Z(z), 0.03, 0.18, 0.32, seg=10)
        self.mb.obox("nickel", (x, 0.45, self.Z(z)), (0.16, 0.6, 0.55), 'Y', 0.0)

    # ------------------------------------------------------------ finish
    def finish(self):
        mb = self.mb
        box = solid_box(-PW, PW, PANEL_Y0, 0.0, self.z0, self.z1, bevel=0.12, sx=mb.sx)
        cut_into(mb, "crackle", box, self.cut)
        for x in (-PW + 0.45, PW - 0.45):                 # panel fixing screws
            for z in (self.z0 + 0.45, self.z1 - 0.45):
                mb.cyl_y("nickel", x, z, -0.03, 0.06, 0.15, seg=8, smooth=False)


def spread(n, x0, x1):
    return [x0 + (x1 - x0) * i / (n - 1) for i in range(n)] if n > 1 else [(x0 + x1) / 2]


# ---------------------------------------------------------------- per-type fronts
def f_acc(F):
    """Accumulator: fortsill-20 (Acc 17) + PX-1-404/406 (5 + 2 neon windows)."""
    for x in spread(5, -6.4, 3.6):
        F.neon(x, 25.0)
    for x in (7.0, 8.6):
        F.neon(x, 25.0)
    for s in (-1, 1):                                    # side indicator neons (PX-1-404)
        for z in (19.6, 15.8):
            F.neon(s * 10.55, z, w=0.7, h=1.5, cols=1, rows=3)
    F.plate(-8.2, 18.6, 3.0, 5.6, "acc_hours")
    F.key_switch(-8.2, 16.5)
    for i, x in enumerate(spread(4, -4.7, 4.3)):
        F.knob(x, 19.0, s=2.6, tile="prog_%d" % (i + 1), aux=True)
    F.plate(7.6, 18.6, 2.0, 4.1, "sigfig")
    F.mb.cyl_y("knob", 7.6, F.Z(18.0), 0.04, 0.42, 0.38, seg=12, r_front=0.31)
    F.rib(15.7, -9.8, 9.8)
    for i, x in enumerate(spread(8, -8.75, 8.75)):
        F.knob(x, 12.9, s=2.35, tile="prog_%d" % (i + 5), aux=True)
    F.rib(10.2)
    F.knob_row(spread(8, -8.75, 8.75), 7.7, s=2.2, tile="repeat", r=0.36)
    F.jack_row(spread(4, -3.0, 3.0), 4.5)
    F.jack_row(spread(12, -10.0, 10.0), 2.2)


def f_mult(F, p3=False):
    """High-speed multiplier panel (PX-1-407): 8 switch columns, a 4-row and a
    2-row block, two jack rows; panel 3 adds neon pairs in both top corners."""
    xs = spread(8, -8.75, 8.75)
    F.rib(25.2, -8.9, 8.9) if p3 else F.rib(25.2, -9.9, 9.9)
    for z in (22.7, 20.2):
        F.knob_row(xs, z, s=2.3, tile="decade")
    for z in (17.7, 15.2):
        F.knob_row(xs, z, s=2.1, tile="decade", r=0.32)
    F.rib(13.3)
    for z in (11.0, 8.6):
        F.knob_row(xs, z, s=2.1, tile="decade", r=0.32)
    F.jack_row(spread(5, -9.6, -3.6) + spread(4, 4.2, 9.6), 4.5)
    F.jack_row(spread(16, -10.2, 10.2), 2.2, r=0.2)
    if p3:
        for s in (-1, 1):
            for dx in (-0.5, 0.5):
                F.neon(s * 10.45 + dx, 25.7, w=0.85, h=2.6, cols=1, rows=4)


def f_div(F):
    """Divider and square rooter: no front photo or schematic found. Plausible
    mix of accumulator-style neons and program switches (assumption)."""
    for x in spread(6, -7.0, 7.0):
        F.neon(x, 25.0, w=1.2)
    xs = spread(8, -8.75, 8.75)
    F.knob_row(xs, 19.6, s=2.35, tile="prog_1")
    F.rib(17.4)
    F.knob_row(xs, 15.0, s=2.35, tile="decade")
    F.knob_row(xs, 11.6, s=2.35, tile="decade")
    F.rib(9.3)
    F.knob_row(spread(4, -6.0, 6.0), 7.0, s=2.2, tile="repeat", r=0.36)
    F.jack_row(spread(12, -10.0, 10.0), 4.4)
    F.jack_row(spread(12, -10.0, 10.0), 2.2)


def f_ft(F, p=1):
    """Function table panels (PX-1-404 layout compressed into the short 15 5/16
    panel that PX-3-261 shows for the function table)."""
    if p == 1:
        F.neon(9.9, 12.6, w=0.9, h=2.2, cols=1, rows=4)
        F.knob_row(spread(6, -9.0, 4.0), 11.3, s=2.25, tile="decade", r=0.34)
        F.knob_row(spread(6, -9.0, 4.0), 7.9, s=2.25, tile="decade", r=0.34)
        F.neon(9.9, 8.0, w=0.9, h=3.6, cols=1, rows=6)
        F.jack_row(spread(6, -9.0, 4.0), 4.6, r=0.2)
        F.jack_row(spread(8, -9.6, 9.6), 2.0, r=0.2)
    else:
        for x in (8.4, 9.9):
            F.neon(x, 12.4, w=0.9, h=2.6, cols=1, rows=4)
        F.knob_row(spread(4, -5.6, 2.6), 11.6, s=2.25, tile="decade", r=0.34)
        F.knob_row(spread(4, -5.6, 2.6), 8.6, s=2.25, tile="decade", r=0.34)
        F.neon(-9.6, 7.0, w=1.0, h=3.6, cols=1, rows=6)
        F.knob_row(spread(6, -5.6, 9.4), 5.2, s=2.0, tile="decade", r=0.3)
        F.jack_row(spread(8, -9.6, 9.6), 2.0, r=0.2)


def f_ct(F, p=1):
    """Constant transmitter panels (PX-1-412), each fitted to one 24 in cell (W1)."""
    if p == 1:
        F.neon(10.4, 26.4, w=0.8, h=1.8, cols=1, rows=3)
        pairs = spread(5, -8.8, 8.8)
        xs = [c + d for c in pairs for d in (-1.0, 1.0)]
        for r in range(6):
            F.knob_row(xs, 23.4 - 2.15 * r, s=1.95, tile="decade", r=0.3)
        F.rib(10.0)
        for c in pairs:
            for j, z in enumerate((7.8, 6.0, 4.2, 2.4)):
                F.jack_row([c - 0.9, c, c + 0.9] if j % 2 == 0 else [c - 0.45, c + 0.45], z, r=0.18)
    elif p == 2:
        for x in (-4.0, 4.0):
            F.neon(x, 23.6, w=1.5, h=2.4, cols=2, rows=4)
            F.neon(x, 20.9, w=1.5, h=2.4, cols=2, rows=4)
        g1, g2 = spread(5, -9.3, -1.9), spread(5, 1.9, 9.3)
        for z in (15.2, 11.3):
            F.knob_row(g1 + g2, z, s=1.75, tile="decade", r=0.28)
        F.jack_row(spread(4, -3.0, 3.0), 4.0, r=0.2)
    else:
        F.neon(0.0, 9.0, w=1.0, h=3.0, cols=1, rows=5)


def f_prt(F, p=1):
    """Printer panels (PX-1-413): P1/P3 one 4x2 switch block, P2 four blocks and a
    centre window. The rest of each face is blank on the schematic."""
    if p in (1, 3):
        for z in (21.6, 19.1):
            F.knob_row(spread(4, -3.75, 3.75), z, s=2.3, tile="decade", r=0.34)
    else:
        for bx in (-5.6, 5.6):
            for bz in (21.6, 15.8):
                for z in (bz, bz - 2.1):
                    F.knob_row(spread(4, bx - 2.85, bx + 2.85), z, s=1.8, tile="decade", r=0.28)
        F.neon(0.0, 18.6, w=1.0, h=3.4, cols=1, rows=5)


def f_mp(F):
    """Master programmer (army-1946-two-women): dense decade-switch grid."""
    xs = spread(10, -9.9, 9.9)
    for z in (25.0, 22.6, 20.2):
        F.knob_row(xs, z, s=2.0, tile="decade", r=0.3)
    F.rib(18.4)
    for z in (16.3, 13.9):
        F.knob_row(xs, z, s=2.0, tile="decade", r=0.3)
    F.rib(12.0)
    F.knob_row(xs, 9.9, s=2.0, tile="decade", r=0.3)
    F.jack_row(xs, 5.2, r=0.2)
    F.jack_row(xs, 2.6, r=0.2)


def f_init(F):
    """Initiating unit (army-1946-two-women): placard, three meters, white card."""
    F.plate(-2.2, 25.2, 7.4, 3.4, "placard")
    for x in (-6.3, -1.9, 2.5):
        F.meter(x, 20.0, 1.35)
        F.button(x, 16.6, 0.36)
    F.knob(8.0, 19.4, s=2.2, tile="decade", r=0.34)
    F.knob(8.0, 15.4, s=2.2, tile="decade", r=0.34)
    F.plate(-2.0, 12.4, 6.6, 3.4, "card_init")
    for x in spread(4, -6.6, 3.0):
        F.plate(x, 8.3, 1.9, 1.7, "white_sq")
    for x in (6.6, 9.0):
        F.button(x, 11.4, 0.34)
        F.button(x, 8.3, 0.34)
    F.jack_row(spread(8, -9.6, 9.6), 3.2)


def f_cyc(F):
    """Cycling unit (army-1946-two-women): round scope window, white card."""
    F.scope(-1.4, 21.8, 2.6)
    F.plate(-1.4, 14.6, 6.2, 4.6, "card_cyc")
    for x in (-8.0, 5.4):
        F.plate(x, 9.8, 1.9, 1.7, "white_sq")
    for x in (-6.0, -1.4, 3.2):
        F.knob(x, 7.0, s=2.0, tile="decade", r=0.3)
    F.plate(-1.0, 3.9, 14.0, 0.8, "white_strip")
    F.jack_row(spread(6, -9.0, 9.0), 1.8)
    F.button(8.6, 14.6, 0.36)
    F.button(8.6, 19.0, 0.36)


# ---------------------------------------------------------------- type table
def _grid(x0, x1, nx, z0, z1, nz, r=0.13):
    return [(x, z, r) for x in spread(nx, x0, x1) for z in spread(nz, z0, z1)]


# key: (library name, front fn, short panel, plate z, two-line plate)
TYPES = {
    "Acc":   ("Accumulator", f_acc, False, 69.2, False),
    "Mult":  ("Multiplier", f_mult, False, 69.2, True),
    "Mult3": ("Multiplier3", lambda F: f_mult(F, True), False, 69.2, True),
    "Div":   ("DividerSquareRooter", f_div, False, 69.2, False),
    "FT1":   ("FunctionTableP1", lambda F: f_ft(F, 1), True, 69.2, True),
    "FT2":   ("FunctionTableP2", lambda F: f_ft(F, 2), True, 69.2, True),
    "CT1":   ("ConstantTransmitterP1", lambda F: f_ct(F, 1), False, 69.2, True),
    "CT2":   ("ConstantTransmitterP2", lambda F: f_ct(F, 2), False, 69.2, True),
    "CT3":   ("ConstantTransmitterP3", lambda F: f_ct(F, 3), False, 69.2, True),
    "Prt1":  ("PrinterP1", lambda F: f_prt(F, 1), False, 69.2, True),
    "Prt2":  ("PrinterP2", lambda F: f_prt(F, 2), False, 69.2, True),
    "Prt3":  ("PrinterP3", lambda F: f_prt(F, 3), False, 69.2, True),
    "MP":    ("MasterProgrammer", f_mp, False, 76.4, True),
    "Cyc":   ("CyclingUnit", f_cyc, False, 68.4, False),
    "Init":  ("InitiatingUnit", f_init, False, 69.2, False),
}


def build_type(key, mb, tiles):
    """Front panel + type-specific covers (D, J backing, A or N/B or H/R/F/Q)."""
    name, fn, short, pz, two = TYPES[key]
    # lower cover D: jack strips per PX-3-261 (D, O, P)
    dj = {"Cyc": [(x, 32.4) for x in spread(6, 5.0, 9.4)],
          "FT2": [(x, 32.4) for x in spread(5, 5.0, 9.4)],
          "FT1": [(x, 32.4) for x in spread(14, -9.4, 9.4)],
          "Init": [(x, 32.4) for x in spread(5, -8.0, 8.0)],
          "MP": [(x, 32.4) for x in spread(5, -8.0, 8.0)]}.get(key, [])
    cover(mb, *Z_D, jacks=dj)
    pz0, pz1 = Z_PANEL
    if short:
        pz1 = pz0 + SHORT_PANEL
        cover(mb, *Z_N)
        upper = (Z_N[1], Z_A[1])
    else:
        upper = Z_A
    flat_plate(mb, pz0, pz1)                       # J frame behind the panel box
    # upper covers
    if key == "MP":     # PX-3-261: H, R (neon grid), F, Q (neon grid) from the top
        q, f, r = (Z_A[0], 71.6), (71.6, 81.2), (81.2, 90.4)
        cover(mb, *q, holes=_grid(-8.6, 8.6, 5, q[0] + 1.4, q[1] - 1.4, 5), neon_back=True)
        cover(mb, *f)
        cover(mb, *r, holes=_grid(-8.6, 8.6, 10, r[0] + 1.3, r[1] - 1.3, 10), neon_back=True)
        cover(mb, 90.4, Z_A[1])
    elif key == "Cyc":  # PX-3-261: neon row 20 13/16 below the top of cover A
        zr = Z_A[1] - 20.8125
        holes = [(x, zr, 0.15) for x in spread(16, -8.0, 8.0)] + [(-1.5, zr - 2.875, 0.15), (1.5, zr - 2.875, 0.15)]
        cover(mb, *upper, holes=holes, neon_back=True)
    elif key == "FT1":  # PX-3-261: two rows of small holes on cover B, panel 1
        zr = upper[0] + 16.0
        holes = [(x, zr, 0.14) for x in spread(14, -8.0, 8.0)] + [(x, zr - 1.3, 0.14) for x in spread(10, -4.0, 8.0)]
        cover(mb, *upper, holes=holes, neon_back=True)
    else:
        cover(mb, *upper)
    name_plate_rivets(mb, pz, PLATE_H2 if two else PLATE_H1)
    F = Front(mb, tiles, pz0, pz1)
    fn(F)
    F.finish()
    return name
