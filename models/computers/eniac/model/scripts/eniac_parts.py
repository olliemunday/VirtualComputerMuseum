"""ENIAC structural parts shared by every cell: dust covers, housing, rear door,
top, plus the per-rack-unit trays / feet / brackets. Inches, local cell space
(see eniac_lib). Sources in comments; NOTES.md has the reasoning.
"""
import math
from eniac_lib import MB, Cutters, solid_box, cut_into

# ---------------------------------------------------------------- dimensions (in)
PITCH = 24.0            # cell pitch (PX-3-22, PX-3-202)
DEPTH = 24.0            # total cell depth incl. housing (decisions.md #1)
HEIGHT = 102.0          # rack frame (PX-3-22)
HW = 23.875 / 2         # housing half width (PX-3-211/212)
COVER_Y = -4.5          # front face of the dust-cover flanges; front panel face is y=0
# vertical stack, floor up (PX-3-22 chain 4/20/2/27/2/37/2/4 + 4 base = 102,
# PX-3-261 cover proportions, PX-3-245 trays, army-1946-two-women photo)
Z_BASE = (0.0, 4.0)             # 8 x 4 x 1/2 angle feet (PX-3-22, PX-3-23)
Z_KICK = (4.0, 8.0)             # kick cover
Z_BAND = (8.0, 24.0)            # flat plate behind the tray band
Z_BRACKET = (8.0, 10.0)         # lowest shelf bracket (PX-3-22, top at 10 in)
Z_TRAY1 = (10.0, 17.0)          # cable tray 7 in (PX-3-245)
Z_TRAY2 = (17.0, 24.0)
Z_D = (24.0, 34.375)            # lower cover (PX-3-261 D/O/P)
Z_L = (34.375, 36.5)            # 2 in strip (PX-3-249-2 L)
Z_PANEL = (36.5, 64.9375)       # tall front panel 28 7/16 (PX-3-247)
SHORT_PANEL = 15.3125           # PX-3-248, used by function-table panels (PX-3-261)
Z_N = (36.5 + SHORT_PANEL, 36.5 + SHORT_PANEL + 8.375)   # FT 8 3/8 cover N
Z_A = (64.9375, 95.625)         # upper cover ~30 in (PX-3-249 A)
Z_G = (95.625, 100.0)           # top cover G
Z_TOP = (100.0, 102.0)          # top angle 2 1/4 x 3 3/4 (PX-3-22)
DOOR_W, DOOR_H = 21.25, 92.4375                  # PX-3-214 (D2: 92 7/16)
DOOR_Z0 = 4.78
OPEN = 18.5                                      # square door openings (PX-3-214)
PLATE_W = 8.125                                  # name plate length (PX-3-283)
PLATE_H1, PLATE_H2 = 1.3125, 2.375               # one-line / two-line (PX-3-235)


# ---------------------------------------------------------------- dust covers
def cover(mb, z0, z1, raised=True, holes=(), jacks=(), neon_back=False, screws=True):
    """Framed dust cover (PX-3-249): 23 1/4 flange, 20 3/8 raised panel.
    holes: through holes (x, z, r) with an optional neon lamp sheet behind.
    jacks: blind jack sockets (x, z) with nickel rims."""
    y0 = COVER_Y
    fl = solid_box(-11.625, 11.625, y0 - 0.25, y0, z0 + 0.06, z1 - 0.06, bevel=0.03, sx=mb.sx)
    c = Cutters(mb)
    for (x, z, r) in holes:                  # flange holes a touch smaller than the panel's
        c.cyl_y(x, z, y0 - 0.4, y0 + 0.4, r * 0.6, seg=8)
    cut_into(mb, "crackle", fl, c)
    if raised and z1 - z0 > 2.6:
        rp = solid_box(-10.1875, 10.1875, y0 - 0.02, y0 + 0.2, z0 + 0.6, z1 - 0.6, bevel=0.07, sx=mb.sx)
        c = Cutters(mb)
        for (x, z, r) in holes:
            c.cyl_y(x, z, y0 - 0.4, y0 + 0.4, r, seg=8)
        for (x, z) in jacks:
            c.cyl_y(x, z, y0 + 0.05, y0 + 0.4, 0.2, seg=10)
        cut_into(mb, "crackle", rp, c)
        for (x, z) in jacks:
            mb.ring_y("nickel", x, z, y0 + 0.16, y0 + 0.27, 0.17, 0.32, seg=10)
    if holes and neon_back:
        xs = [h[0] for h in holes]
        zs = [h[1] for h in holes]
        mb.box("neon", min(xs) - 0.6, max(xs) + 0.6, y0 - 0.56, y0 - 0.46, min(zs) - 0.6, max(zs) + 0.6)
    if screws:
        for sx in (-11.0, 11.0):
            for sz in (z0 + 0.35, z1 - 0.35):
                mb.cyl_y("nickel", sx, sz, y0 - 0.02, y0 + 0.07, 0.16, seg=8, smooth=False)


def flat_plate(mb, z0, z1, y=COVER_Y):
    """Flat cover plate (no raised panel), e.g. behind the tray band or the panel."""
    mb.box("crackle", -11.625, 11.625, y - 0.25, y, z0 + 0.06, z1 - 0.06, bevel=0.03)


def name_plate_rivets(mb, z, h):
    for sx in (-3.875, 3.875):
        mb.cyl_y("nickel", sx, z, COVER_Y + 0.22, COVER_Y + 0.31, 0.09, seg=8, smooth=False)


# ---------------------------------------------------------------- common cell
def build_common(mb):
    """Everything identical in all 40 cells: housing, rear door, top, backing,
    kick/band/L/G covers. Front panels and type-specific covers live in fronts."""
    # backing sheet behind the covers (closes the gaps between covers)
    mb.box("crackle", -11.85, 11.85, COVER_Y - 1.0, COVER_Y - 0.8, Z_KICK[0] + 0.1, Z_KICK[1] - 0.05)
    mb.box("crackle", -11.85, 11.85, COVER_Y - 1.0, COVER_Y - 0.8, Z_D[0] + 0.05, Z_TOP[0] - 0.1)
    # housing side pieces (PX-3-213), 1/16 thick; 1/8 gap between cells
    for s in (-1, 1):
        mb.box("crackle", s * (HW - 0.0625), s * HW, -23.875, COVER_Y - 0.27, Z_KICK[0] + 0.02, Z_TOP[0] - 0.02)
    # top: housing top piece (PX-3-212) + front top angle 2 1/4 x 3 3/4 x 1/4 (PX-3-22)
    top = solid_box(-HW + 0.03, HW - 0.03, -23.875, -8.0, Z_TOP[0], 101.9, bevel=0.05)
    c = Cutters(mb)
    for hx in (-1.4, 1.4):                         # cable entrance holes (PX-3-216)
        c.cyl_z(hx, -16.0, 101.3, 102.3, 0.53, seg=14)
    cut_into(mb, "crackle", top, c)
    plate = solid_box(-2.75, 2.75, -17.25, -14.75, 101.88, 101.96, bevel=0.015, sx=mb.sx)
    c = Cutters(mb)
    for hx in (-1.4, 1.4):
        c.cyl_z(hx, -16.0, 101.3, 102.3, 0.5625, seg=14)
    cut_into(mb, "crackle", plate, c)
    for hx in (-2.45, 2.45):
        for hy in (-16.95, -15.05):
            mb.cyl_z("nickel", hx, hy, 101.93, 102.0, 0.09, seg=6)
    mb.box("crackle", -HW + 0.06, HW - 0.06, -8.25, COVER_Y - 0.04, 101.75, 102.0, bevel=0.03)  # angle, flat leg
    mb.box("crackle", -HW, HW, COVER_Y - 0.25, COVER_Y, 100.05, 101.9, bevel=0.03)  # angle, front leg
    # standard covers
    cover(mb, *Z_KICK)
    flat_plate(mb, *Z_BAND, y=TRAY_Y[0] - 0.35)       # recessed behind the trays
    cover(mb, *Z_L, raised=False)
    cover(mb, *Z_G)
    build_rear(mb)


def build_rear(mb):
    """Rear housing: removable door sheet 21 1/4 x 92 7/16 with three 18 1/2 in
    square openings (PX-3-214), air-intake frames with fins and filters behind
    them (PX-3-215, PX-3-233), hinges and quarter-turn latches (PX-3-233)."""
    yd = -24.0
    # surround (housing back frame) behind the door edges
    for s in (-1, 1):
        mb.box("crackle", s * 10.5, s * (HW - 0.09), yd + 0.25, yd + 0.45, Z_KICK[0] + 0.05, Z_TOP[0] - 0.06)
    mb.box("crackle", -10.45, 10.45, yd + 0.27, yd + 0.43, Z_KICK[0] + 0.07, DOOR_Z0 + 0.5)
    mb.box("crackle", -10.45, 10.45, yd + 0.27, yd + 0.43, DOOR_Z0 + DOOR_H - 0.5, Z_TOP[0] - 0.08)
    # door sheet with real openings
    bar = (DOOR_H - 3 * OPEN) / 4
    door = solid_box(-DOOR_W / 2, DOOR_W / 2, yd, yd + 0.2, DOOR_Z0, DOOR_Z0 + DOOR_H, bevel=0.06)
    c = Cutters(mb)
    oz = []
    for i in range(3):
        z0 = DOOR_Z0 + bar + i * (OPEN + bar)
        oz.append(z0)
        c.box(-OPEN / 2, OPEN / 2, yd - 0.2, yd + 0.4, z0, z0 + OPEN)
    cut_into(mb, "crackle", door, c)
    for z0 in oz:
        zc = z0 + OPEN / 2
        # air-intake frame 20 x 20 1/2 (PX-3-215) seen through the opening
        fy0, fy1 = yd + 0.5, yd + 0.8
        mb.box("crackle", -9.95, 9.95, fy0, fy1, zc - 10.25, zc - 9.15)
        mb.box("crackle", -9.95, 9.95, fy0, fy1, zc + 9.15, zc + 10.25)
        for s in (-1, 1):
            mb.box("crackle", s * 9.15, s * 10.0, fy0 + 0.02, fy1 - 0.02, zc - 9.3, zc + 9.3)
        # six fins tilted 40 deg, 19 31/32 long (PX-3-215)
        for k in range(6):
            fz = zc - 7.5 + k * 3.0
            mb.obox("crackle", (0.0, yd + 1.6, fz), (19.6, 2.9, 0.06), 'X', math.radians(40))
        # filter behind the fins (PX-3-233), dark mesh
        mb.box("chassis", -9.6, 9.6, yd + 2.6, yd + 2.75, zc - 9.6, zc + 9.6)
    # dark chassis plane behind the whole door (seen through the edge gaps)
    mb.box("chassis", -11.5, 11.5, yd + 2.9, yd + 3.0, Z_KICK[0] + 0.2, Z_TOP[0] - 0.2)
    # hinges, three per door on the right edge as seen from behind (local +X)
    for hz in (DOOR_Z0 + 8.0, DOOR_Z0 + DOOR_H / 2, DOOR_Z0 + DOOR_H - 8.0):
        mb.cyl_z("nickel", 10.92, yd - 0.18, hz - 1.6, hz + 1.6, 0.2, seg=10)
        mb.box("nickel", 9.6, 10.85, yd - 0.1, yd + 0.02, hz - 1.45, hz + 1.45)
        mb.box("nickel", 11.0, 11.8, yd + 0.17, yd + 0.27, hz - 1.4, hz + 1.4)
        mb.box("nickel", 10.82, 11.05, yd - 0.18, yd + 0.2, hz - 1.35, hz + 1.35)
    # quarter-turn latches with T handles on the opposite edge
    for hz in (DOOR_Z0 + DOOR_H * 0.3, DOOR_Z0 + DOOR_H * 0.7):
        mb.cyl_y("nickel", -9.75, hz, yd - 0.12, yd + 0.02, 0.5, seg=12)
        mb.cyl_y("nickel", -9.75, hz, yd - 0.45, yd - 0.1, 0.16, seg=8)
        mb.box("nickel", -9.95, -9.55, yd - 0.62, yd - 0.4, hz - 1.1, hz + 1.1, bevel=0.05)


# ---------------------------------------------------------------- rack unit (8 ft)
TRAY_Y = (-6.5, 0.0)    # 6 1/2 deep, front flush with the panel faces: keeps the 24 in
                        # footprint (decisions #1; PX-3-202 overall 23 5/16 incl. trough)


def _tray(mb, z0):
    """One 96 in cable tray, 7 x 6 1/2 (PX-3-245 C): front with three rows of
    cable slots broken by 5 3/4 in solid sections at each cell centre, three
    shelves inside, bottom with 3 1/2 in round cutouts every 24 in."""
    yb, yf = TRAY_Y
    L = 47.97
    H = 6.95                                     # 7 in nominal, 0.05 joint between trays
    front = solid_box(-L, L, yf - 0.125, yf, z0, z0 + H, bevel=0.04)
    c = Cutters(mb)
    for row in range(3):
        zc = z0 + 1.25 + row * 2.25
        edges = [-47.4]
        for cx in (-36, -12, 12, 36):
            edges += [cx - 2.875, cx + 2.875]
        edges.append(47.4)
        for a, b in zip(edges[0::2], edges[1::2]):
            c.box(a, b, yf - 0.4, yf + 0.2, zc - 0.55, zc + 0.55)
    cut_into(mb, "crackle", front, c)
    bot = solid_box(-L + 0.17, L - 0.17, yb + 0.03, yf - 0.1, z0, z0 + 0.1)
    c = Cutters(mb)
    for cx in (-36, -12, 12, 36):
        c.cyl_z(cx, (yb + yf) / 2 - 0.5, z0 - 0.2, z0 + 0.3, 1.75, seg=16)
    cut_into(mb, "crackle", bot, c)
    mb.box("crackle", -L + 0.17, L - 0.17, yb + 0.03, yf - 0.1, z0 + H - 0.1, z0 + H)   # top
    mb.box("crackle", -L + 0.22, L - 0.22, yb, yb + 0.1, z0 + 0.05, z0 + H - 0.05)      # back
    for k in (1, 2):                                                                 # shelves
        mb.box("crackle", -L + 0.27, L - 0.27, yb + 0.05, yf - 0.08, z0 + k * 2.25 + 0.1, z0 + k * 2.25 + 0.18)


def build_rack_unit(mb):
    """Per-rack-unit parts, x -48..48: two trays, jack (load) plates, feet, brackets."""
    _tray(mb, Z_TRAY1[0])
    _tray(mb, Z_TRAY2[0])
    yf = TRAY_Y[1]
    # jack plate on the upper tray at each cell centre (army-1946-two-women), 5 x 6 jacks
    for cx in (-36, -12, 12, 36):
        z0 = Z_TRAY2[0] + 0.35
        pl = solid_box(cx - 2.5, cx + 2.5, yf - 0.05, yf + 0.25, z0, z0 + 6.3, bevel=0.04)
        c = Cutters(mb)
        jx = [cx - 1.8 + 0.9 * i for i in range(5)]
        jz = [z0 + 0.65 + 1.0 * j for j in range(6)]
        for x in jx:
            for z in jz:
                c.cyl_y(x, z, yf + 0.05, yf + 0.5, 0.17, seg=8)
        cut_into(mb, "crackle", pl, c)
        for x in jx:
            for z in jz:
                mb.ring_y("nickel", x, z, yf + 0.2, yf + 0.3, 0.14, 0.27, seg=8)
    # feet: front and back 8 x 4 x 1/2 angle, 8 ft long (PX-3-23), wrinkled black
    L = 47.97
    mb.box("crackle", -L, L, COVER_Y - 0.1, COVER_Y + 0.4, 0.0, 4.0, bevel=0.06)
    mb.box("crackle", -L, L, -12.0, COVER_Y - 0.05, 0.0, 0.5)
    mb.box("crackle", -L, L, -23.875, -23.375, 0.0, 4.0, bevel=0.06)
    mb.box("crackle", -L, L, -23.4, -15.5, 0.0, 0.5)
    # lowest shelf brackets carrying the trays (PX-3-22, PX-3-223), at the uprights
    for bx in (-47.75, -24.0, 0.0, 24.0):
        mb.box("crackle", bx - 0.1, bx + 0.1, -8.9375, TRAY_Y[1] - 0.3, Z_BRACKET[0] + 0.05, Z_BRACKET[1] - 0.02)
        mb.box("crackle", bx - 0.6, bx + 0.6, -8.8, TRAY_Y[1] - 0.5, Z_BRACKET[0], Z_BRACKET[0] + 0.25)


def build_tray_end(mb):
    """Tray end panel 6 13/16 square (PX-3-269), both trays, for run ends (+X end)."""
    yb, yf = TRAY_Y
    for z0 in (Z_TRAY1[0], Z_TRAY2[0]):
        mb.box("crackle", 48.01, 48.11, yb, yf, z0 + 0.02, z0 + 6.93, bevel=0.02)   # 0.035 in clear of the tray plate
