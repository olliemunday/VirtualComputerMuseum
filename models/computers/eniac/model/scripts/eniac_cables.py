"""ENIAC cabling and cable troughs (round 5 evidence: reference/CABLES.md).

Drawing / report backed (eniac_illustrative = 0):
  - inside-corner troughs: PX-3-266 90 deg wedge (7 in high, 45 deg chamfer at the
    inside corner, 6 1/2 in sloped ends), fitted to the model's run spacing, plus a
    straight filler to the leg trays (deviation: NOTES.md)
  - digit-tray shelf above the switch panels (Moore XI.2.1): 96 x 9 x 1 1/4 in trays
    stacked 4 high, 12-point terminals every 2 ft (cell centres); only from function
    table 1 panel 1 round the U to constant transmitter panel 2
  - plug styles: 2-point program plugs, 12-point digit plug boxes
Photo based (eniac_illustrative = 1): hanging program cables, thick digit cables on
the shelf, pale floor cables, corner jumpers. No real program's wiring is implied.

All geometry in inches. Builders write into an eniac_lib.MB (per material bmesh)
with FINAL coordinates (no MB mirroring): cell sets use cell local space (front
y=0, +Y out, viewer's right = local -X), shelf sets use rack local space, corner
pieces use U plan space (x, y inches, before the build's centring).
"""
import math, random
import bmesh
from mathutils import Vector, Matrix
from eniac_parts import COVER_Y, Z_PANEL, Z_TRAY1, Z_TRAY2, TRAY_Y

SEED = 1946

# ---------------------------------------------------------------- materials (keys into MAT)
RUBBER, PALE, BAKELITE, NICKEL, CRACKLE = "rubber", "pale", "knob", "nickel", "crackle"
R_THIN = 0.1875           # 3/8 in program cable (photo estimate, CABLES.md 3)
R_THICK = 0.45            # about 0.9 in digit cable bundle (army-reprogramming)
R_PALE = 0.85             # 1.7 in pale floor cable (classic shot: 1.5-2.5 in)


# ---------------------------------------------------------------- primitives (raw bmesh)
def spline(ctrl, step=1.5):
    """Centripetal Catmull-Rom through ctrl points, sampled about every `step` in."""
    P = [Vector(p) for p in ctrl]
    P = [P[0] + (P[0] - P[1])] + P + [P[-1] + (P[-1] - P[-2])]
    out = [P[1].copy()]
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        t0 = 0.0
        t1 = t0 + max((p1 - p0).length, 1e-4) ** 0.5
        t2 = t1 + max((p2 - p1).length, 1e-4) ** 0.5
        t3 = t2 + max((p3 - p2).length, 1e-4) ** 0.5
        n = max(2, int(math.ceil((p2 - p1).length / step)))
        for s in range(1, n + 1):
            t = t1 + (t2 - t1) * s / n
            a1 = p0 * ((t1 - t) / (t1 - t0)) + p1 * ((t - t0) / (t1 - t0))
            a2 = p1 * ((t2 - t) / (t2 - t1)) + p2 * ((t - t1) / (t2 - t1))
            a3 = p2 * ((t3 - t) / (t3 - t2)) + p3 * ((t - t2) / (t3 - t2))
            b1 = a1 * ((t2 - t) / (t2 - t0)) + a2 * ((t - t0) / (t2 - t0))
            b2 = a2 * ((t3 - t) / (t3 - t1)) + a3 * ((t - t1) / (t3 - t1))
            out.append(b1 * ((t2 - t) / (t2 - t1)) + b2 * ((t - t1) / (t2 - t1)))
    return out


def tube(bm, pts, r, sides=6, caps=True, smooth=True):
    """Swept tube along pts (parallel-transport frames). Faces point outwards."""
    pts = [Vector(p) for p in pts]
    n = len(pts)
    T = []
    for i in range(n):
        t = pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]
        T.append(t.normalized())
    ref = Vector((0, 0, 1)) if abs(T[0].z) < 0.9 else Vector((1, 0, 0))
    N = T[0].cross(ref).normalized()
    rings = []
    for i in range(n):
        if i:
            ax = T[i - 1].cross(T[i])
            if ax.length > 1e-9:
                N = Matrix.Rotation(T[i - 1].angle(T[i]), 3, ax.normalized()) @ N
            N = (N - T[i] * N.dot(T[i])).normalized()
        B = T[i].cross(N)
        rings.append([bm.verts.new(pts[i] + (N * math.cos(2 * math.pi * k / sides) +
                                             B * math.sin(2 * math.pi * k / sides)) * r)
                      for k in range(sides)])
    faces = []
    for i in range(n - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(sides):
            j = (k + 1) % sides
            f = bm.faces.new((a[k], a[j], b[j], b[k]))
            f.smooth = smooth
            faces.append(f)
    if caps:
        faces.append(bm.faces.new(rings[0][::-1]))
        faces.append(bm.faces.new(rings[-1]))
    return faces


def cyl(bm, p0, p1, r, seg=8, smooth=True):
    return tube(bm, [p0, p1], r, seg, True, smooth)


def obox(bm, c, axes, half):
    """Box centred at c with unit axes (u, v, w) and half sizes."""
    c = Vector(c)
    u, v, w = (Vector(a) for a in axes)
    vs = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                vs.append(bm.verts.new(c + u * (sx * half[0]) + v * (sy * half[1]) + w * (sz * half[2])))
    idx = ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))
    fs = [bm.faces.new([vs[i] for i in q]) for q in idx]
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def box(bm, x0, x1, y0, y1, z0, z1):
    return obox(bm, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), ((1, 0, 0), (0, 1, 0), (0, 0, 1)),
                (abs(x1 - x0) / 2, abs(y1 - y0) / 2, abs(z1 - z0) / 2))


def prism(bm, poly, z0, z1):
    bot = [bm.verts.new((x, y, z0)) for x, y in poly]
    top = [bm.verts.new((x, y, z1)) for x, y in poly]
    fs = [bm.faces.new(bot), bm.faces.new(top)]
    for i in range(len(poly)):
        j = (i + 1) % len(poly)
        fs.append(bm.faces.new((bot[i], bot[j], top[j], top[i])))
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def spread(n, x0, x1):
    return [x0 + (x1 - x0) * i / (n - 1) for i in range(n)] if n > 1 else [(x0 + x1) / 2]


# ---------------------------------------------------------------- plugs
def plug2(mb, x, z, y_face, axis=(0, 1, 0)):
    """2-point program plug (Moore XI.3.1) in a jack whose rim front is at y_face:
    nickel pin + collar, black bakelite body. Returns the cable start point (inside)."""
    a = Vector(axis)
    base = Vector((x, 0, z)) + a * y_face
    cyl(mb.bm(NICKEL), base - a * 0.28, base + a * 0.12, 0.09, 6, smooth=False)       # pin into the jack
    cyl(mb.bm(NICKEL), base + a * 0.06, base + a * 0.22, 0.29, 8)                     # collar
    cyl(mb.bm(BAKELITE), base + a * 0.16, base + a * 1.08, 0.245, 8)                   # body
    return base + a * 0.9


def plug12(mb, c, out, side):
    """12-point digit plug box (Moore XI.2.1): black body with a nickel band.
    c = point on the socket face, out = unit normal out of the face, side = unit
    vector along the tray. Returns the cable start point (inside the body)."""
    c, out, side = Vector(c), Vector(out), Vector(side)
    up = out.cross(side).normalized()
    if up.z < 0:
        up = -up
    obox(mb.bm(BAKELITE), c + out * 0.55, (side, out, up), (0.75, 0.6, 0.5))      # face -0.05 .. +1.15
    obox(mb.bm(NICKEL), c + out * 0.45, (side, out, up), (0.79, 0.08, 0.535))
    return c + out * 0.85


# ---------------------------------------------------------------- A1: inside-corner trough (U plan)
def corner_trough(mb, xe, xi, yo, yi, ye, mirror=None):
    """PX-3-266 90 deg corner wedge + straight filler, both tray levels, U plan inches.
    Bottom run tray band y yo..yi ends at x = xe (+X side); leg tray band x
    xi-6.5..xi starts at y = ye (+Y side). mirror(x, y) -> (x, y) maps to the
    other inside corner. Also two floor posts (assumption) under it."""
    xo = xi - (yi - yo)
    a = xe - xi                     # chamfer leg at the inside corner (room side)
    b = xe - xo                     # back leg = a + 6 1/2 (45 deg ends of length 6 1/2 x sqrt2/sqrt2)
    A, B, C, D = (xe, yo), (xe, yi), (xi, yi + a), (xo, yo + b)
    E, F = (xi, ye), (xo, ye)
    M = mirror or (lambda x, y: (x, y))
    poly = [M(*p) for p in (A, B, C, E, F, D)]
    sgn = -1.0 if mirror else 1.0
    for (z0, z1) in ((Z_TRAY1[0], Z_TRAY1[0] + 6.95), (Z_TRAY2[0], Z_TRAY2[0] + 6.95)):
        prism(mb.bm(CRACKLE), poly, z0, z1)
        zc, hz = (z0 + z1) / 2, (z1 - z0) / 2 - 0.3
        # front cover B on the chamfer (PX-3-266: about 6 3/4 high x F wide, 4 screws)
        bx, by = M(*B)
        cx_, cy_ = M(*C)
        u = Vector((cx_ - bx, cy_ - by, 0))
        L = u.length
        u.normalize()
        n = Vector((1, sgn, 0)).normalized()
        mid = Vector(((bx + cx_) / 2, (by + cy_) / 2, zc))
        covers = [(mid, u, n, L / 2 - 0.22)]
        # cover on the filler front (leg side of the straight piece)
        ex, ey = M(*E)
        n2 = Vector((1, 0, 0))
        u2 = Vector((0, 1, 0))
        covers.append((Vector((xi, (cy_ + ey) / 2, zc)), u2, n2, abs(ey - cy_) / 2 - 0.3))
        for (m, uu, nn, hu) in covers:
            obox(mb.bm(CRACKLE), m + nn * 0.03, (uu, nn, Vector((0, 0, 1))), (hu, 0.06, hz))
            for su in (-1, 1):
                for sz in (-1, 1):
                    p = m + uu * (su * (hu - 0.4)) + Vector((0, 0, sz * (hz - 0.4)))
                    cyl(mb.bm(NICKEL), p + nn * 0.05, p + nn * 0.14, 0.12, 6, smooth=False)
    # floor posts under the corner piece (not drawn anywhere: assumption)
    pxc = (xo + xi) / 2
    for py in (yo + 4.0, (yi + a + ye) / 2):
        x, y = M(pxc, py)
        box(mb.bm(CRACKLE), x - 1.75, x + 1.75, y - 1.75, y + 1.75, 0.0, 0.25)
        box(mb.bm(CRACKLE), x - 0.625, x + 0.625, y - 0.625, y + 0.625, 0.1, Z_TRAY1[0] + 0.4)


# ---------------------------------------------------------------- B3: digit-tray shelf (rack local)
SHELF_PLATE_Z0 = 70.45
SHELF_Z0 = 70.75          # just above the name plates (69.2, two-line top 70.39): see NOTES.md
SHELF_PITCH = 1.3125
SHELF_T = 1.25             # Moore XI: tray 96 x 9 x 1 1/4
SHELF_N = 4                # 4-5 slats in army-reprogramming
SHELF_Y = (-4.0, 4.9)      # 9 in deep, standing 0.3 in off the cover face (cover front -4.3)
CELLS = (-36.0, -12.0, 12.0, 36.0)


def shelf_tray_z(k):
    z0 = SHELF_Z0 + k * SHELF_PITCH
    return z0, z0 + SHELF_T


def build_shelf(mb):
    """Shelf plate + 4 stacked digit trays + 12-point terminals at cell centres + brackets."""
    y0, y1 = SHELF_Y
    cr = mb.bm(CRACKLE)
    box(cr, -47.9, 47.9, -4.1, 4.6, SHELF_PLATE_Z0, 70.7)          # shelf plate
    for k in range(SHELF_N):
        z0, z1 = shelf_tray_z(k)
        box(cr, -47.85, 47.85, y0, y1, z0, z1)
        for cx in CELLS:                                            # 12-point tray terminal
            box(mb.bm(NICKEL), cx - 0.7, cx + 0.7, y1 - 0.1, y1 + 0.08, z0 + 0.2, z0 + 1.05)
    for cx in CELLS:                                                # brackets on the cover
        for bx in (cx - 8.0, cx + 8.0):
            box(cr, bx - 0.2, bx + 0.2, -4.6, 4.3, 69.95, 70.55)
            box(cr, bx - 0.35, bx + 0.35, -4.65, -4.05, 66.2, 70.5)


SHELF_VARIANTS = {
    # (cell a, cell b, tray levels, y base, extra sag)
    0: [(-36.0, -12.0, (0, 1, 2), 6.9, 0.0), (12.0, 36.0, (0, 1), 6.9, 1.0)],
    1: [(-36.0, 12.0, (1, 2), 6.9, 1.5), (-12.0, 36.0, (0,), 9.2, 3.0)],
    2: [(-12.0, 12.0, (0, 1), 6.9, 0.0), (-36.0, 36.0, (2,), 9.6, 4.0)],
}


def build_shelf_cables(mb, v):
    """Illustrative thick digit cables between shelf terminals, sagging in front."""
    rng = random.Random("%d-shelf-%d" % (SEED, v))
    y1 = SHELF_Y[1]
    for (ca, cb, ks, yb, extra) in SHELF_VARIANTS[v]:
        d = 1.0 if cb > ca else -1.0
        span = abs(cb - ca)
        for i, k in enumerate(ks):
            z0, z1 = shelf_tray_z(k)
            zt = (z0 + z1) / 2
            s0 = plug12(mb, (ca, y1, zt), (0, 1, 0), (1, 0, 0))
            s1 = plug12(mb, (cb, y1, zt), (0, 1, 0), (1, 0, 0))
            sag = 3.0 + span / 24.0 * 1.6 + extra + rng.uniform(0.0, 1.2) + i * 1.3
            # the bundles run along the shelf: never below the shelf plate, so the name
            # plates under it (69.2 in) stay readable; low trays get shallow loops
            zlow = max(zt - sag, SHELF_PLATE_Z0 + R_THICK + 0.2)
            dz = zt - zlow
            y = yb + i * 0.85
            ctrl = [s0, (ca, y1 + 2.0, zt - 0.25 * dz), (ca + d * 2.2, y, zt - 0.7 * dz),
                    ((ca + cb) / 2 + rng.uniform(-2, 2), y + 0.4, zlow),
                    (cb - d * 2.2, y, zt - 0.7 * dz), (cb, y1 + 2.0, zt - 0.25 * dz), s1]
            tube(mb.bm(RUBBER), spline(ctrl, 2.0), R_THICK, 8, caps=False)


# ---------------------------------------------------------------- B1: hanging program cables (cell local)
# upper jacks per type, as authored in eniac_fronts (viewer x, z above the panel bottom)
_UP = {
    "Acc": [(x, 2.2) for x in spread(12, -10.0, 10.0)] + [(x, 4.5) for x in spread(4, -3.0, 3.0)],
    "Mult": [(x, 4.5) for x in spread(5, -9.6, -3.6) + spread(4, 4.2, 9.6)] +
            [(x, 2.2) for x in spread(16, -10.2, 10.2)],
    "Div": [(x, z) for z in (4.4, 2.2) for x in spread(12, -10.0, 10.0)],
    "FT1": [(x, 4.6) for x in spread(6, -9.0, 4.0)] + [(x, 2.0) for x in spread(8, -9.6, 9.6)],
    "FT2": [(x, 2.0) for x in spread(8, -9.6, 9.6)],
    "MP": [(x, z) for z in (5.2, 2.6) for x in spread(10, -9.9, 9.9)],
    "Init": [(x, 3.2) for x in spread(8, -9.6, 9.6)],
    "Cyc": [(x, 1.8) for x in spread(6, -9.0, 9.0)],
}
UPPER_KEY = {"Acc": "Acc", "Mult": "Mult", "Mult3": "Mult", "Div": "Div", "FT1": "FT1", "FT2": "FT2",
             "MP": "MP", "Init": "Init", "Cyc": "Cyc"}
# variants per upper-jack key: number of cables in each
HANG_VARIANTS = {"Acc": (3, 5, 2, 4), "Mult": (4, 2), "Div": (3,), "FT1": (4,), "FT2": (3,),
                 "MP": (5,), "Init": (2,), "Cyc": (3,)}
LOW_Z0 = Z_TRAY2[0] + 0.35 + 0.65         # lower jack plate rows (eniac_parts.build_rack_unit)
LOW_FACE = TRAY_Y[1] + 0.3                 # jack rim front on the tray jack plate
UP_FACE = 0.09                             # jack rim front on the panels


def build_hang_set(mb, key, v):
    """n cables from the jacks at the switch-panel base to the jack plate on the
    upper tray of the same cell, hanging in soft U loops (army-1946-two-women,
    arl-02). Deterministic per (key, v)."""
    n = HANG_VARIANTS[key][v]
    rng = random.Random("%d-hang-%s-%d" % (SEED, key, v))
    ups = sorted(rng.sample(_UP[key], n), key=lambda j: -j[0])      # local x = -viewer x
    cols = sorted(rng.sample(range(5), n))
    z0 = Z_PANEL[0]
    for k, ((vx, zu), c) in enumerate(zip(ups, cols)):
        xu, zu = -vx, z0 + zu
        xl = -1.8 + 0.9 * c
        zl = LOW_Z0 + rng.randrange(6) * 1.0
        s0 = plug2(mb, xu, zu, UP_FACE)
        s1 = plug2(mb, xl, zl, LOW_FACE)
        yb = 2.3 + 0.7 * k + rng.uniform(-0.12, 0.12)
        sag = rng.uniform(2.0, 11.0)
        zb = zl - 2.6 - sag
        xm = (xu + xl) / 2 + rng.uniform(-1.2, 1.2)
        ctrl = [s0, (xu, 1.9, zu - 0.35), (xu * 0.75 + xm * 0.25, yb, zu - 5.5),
                (xm, yb, zb), (xl, max(yb * 0.8, 2.0), zl - 2.7), (xl, 2.05, zl - 0.25), s1]
        pts = spline(ctrl, 1.6)
        tube(mb.bm(RUBBER), pts, R_THIN, 6, caps=False)


# ---------------------------------------------------------------- B2: floor cable + corner jumper (U plan)
def floor_cable(mb, pts, mirror=None):
    """Pale cable rising out of a tray-bottom hole, along the floor, into another."""
    M = mirror or (lambda x, y: (x, y))
    ctrl = [(*M(x, y), z) for (x, y, z) in pts]
    sm = spline(ctrl, 2.0)
    for p in sm:                                   # rest on the floor, never below it
        p.z = max(p.z, R_PALE + 0.05)
    tube(mb.bm(PALE), sm, R_PALE, 8, caps=True)


def corner_jumper(mb, a_face, b_face, ctrl_mid, mirror=None):
    """Thick digit jumper between two shelf terminals across an inside corner.
    a_face / b_face: (point on terminal face, outward normal, along-tray vector)."""
    M = mirror or (lambda x, y: (x, y))
    sgn = -1.0 if mirror else 1.0

    def mv(v):
        return (v[0], v[1] * sgn, v[2])

    def mp(p):
        return (*M(p[0], p[1]), p[2])
    s0 = plug12(mb, mp(a_face[0]), mv(a_face[1]), mv(a_face[2]))
    s1 = plug12(mb, mp(b_face[0]), mv(b_face[1]), mv(b_face[2]))
    ctrl = [s0] + [mp(p) for p in ctrl_mid] + [s1]
    tube(mb.bm(RUBBER), spline(ctrl, 2.0), R_THICK, 8, caps=False)
