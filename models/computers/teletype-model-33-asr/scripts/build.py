"""Teletype Model 33 ASR (late-1960s production), console unit only - procedural build.

Run:  /Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup \
          --python <ROOT>/scripts/build.py
Rebuilds every TTY33_ datablock, renders the legends into textures/tty33_atlas.png and saves
teletype-model-33-asr.blend.  No pedestal stand, no copyholder.

Sizes come from reference/SPECS.md:
  * overall 22 W x 18-1/2 D x 8-3/8 H (Bulletin 310B); main (KSR) cover 18-5/8 wide, so the
    punch/reader wing is 3-3/8 wide
  * front elevation from photo 01, keyboard pitch/stagger from crop 40 (3/4" pitch)
  * side profile re-measured off photo 05 at 53 px/in on the wing's left wall: cover slope 18.9 deg
    from the fascia top (2.75") to ~8.0" at the rear, lid from y_F 5.0 to 13.9, window 6.75-10.5,
    platen axis at y_F 9.8 / z 7.0, punch hump 8.0" tall, reader 3.9" deep (all +-1/2")

Frame: x right as the operator sees it, y away from the operator, z up, metres; the origin is the
centre of the 22 x 18.5 footprint on the underside of the base pan.  In the tables below
x_L = inches from the unit's left edge, y_F = inches back from the front face, z = inches up.
TTY33_Root is the parent to move.  Keys travel along their local -z, the lid's origin is on its
rear hinge line (rotate about local x), the mode knob turns about local y.
"""
import bpy, bmesh, math, os, random
from mathutils import Vector

ROOT = '/Volumes/Extreme Pro/Projects/Virtual iMac/models/computers/teletype-model-33-asr'
TEX = ROOT + '/textures'
BLEND = ROOT + '/teletype-model-33-asr.blend'
ATLAS_PATH = TEX + '/tty33_atlas.png'
PAPER_PATH = TEX + '/tty33_paper.png'
PFX = 'TTY33_'
MM = 0.001
IN = 25.4
FONTS = '/System/Library/Fonts/Supplemental/'

# ------------------------------------------------------------------ overall (inches)
W_IN, D_IN, H_IN = 22.0, 18.5, 8.375
WING = 3.375                 # punch/reader wing; the main cover runs x_L 3.375 -> 22
RIM = 0.63                   # top of the visible base-pan band = underside of the covers


def X(xl):
    return (xl - W_IN / 2) * IN


def Y(yf):
    return (yf - D_IN / 2) * IN


# ------------------------------------------------------------------ main cover side profile
SLOPE = 0.342                # rise per inch of depth (18.9 deg)
ALPHA = math.atan(SLOPE)
Y_FRONT = 0.05               # cover front face; the fascia stands 1.2 mm proud of it
Z_FASCIA_TOP = 2.75


def zc(yf):
    """Height (in) of the cover's sloped top at depth yf."""
    return Z_FASCIA_TOP + SLOPE * (yf - Y_FRONT)


SN = Vector((0.0, -math.sin(ALPHA), math.cos(ALPHA)))   # slope normal
SV = Vector((0.0, math.cos(ALPHA), math.sin(ALPHA)))    # up the slope


def sp(xl, yf, h=0.0):
    """Point (mm) on the cover slope, h mm above it."""
    return Vector((X(xl), Y(yf), zc(yf) * IN)) + SN * h


def isect(p, d, q, e):
    """Intersection of the 2D lines p + t d and q + u e."""
    den = d[0] * e[1] - d[1] * e[0]
    t = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / den
    return (p[0] + t * d[0], p[1] + t * d[1])


REAR_P, REAR_D = (18.44, 2.64), (-0.156, 1.0)           # rear face leans 9 deg forward
COVER_C = isect((Y_FRONT, Z_FASCIA_TOP), (1.0, SLOPE), REAR_P, REAR_D)
REAR_G = (18.44 + 0.156 * 0.34, 2.3)
REAR_H = (18.40, RIM)
COVER_PROF = ([(Y_FRONT, RIM), (Y_FRONT, Z_FASCIA_TOP), COVER_C, REAR_G, REAR_H], [0, 0.4, 2.7, 1.2, 0])
COVER_DRAFT = 0.06           # right wall leans in 0.06" per inch of height

# ------------------------------------------------------------------ lid
LID_X0, LID_X1 = 3.9, 17.1
LID_YF, LID_YR = 5.03, 13.9
LID_SINK = 0.2               # the lid's underside sits this far inside the cover
LID_LEAN = math.radians(13.0)
LID_B = (LID_YF, zc(LID_YF) - LID_SINK)
LID_S = (LID_YF + (H_IN - LID_B[1]) * math.tan(LID_LEAN), H_IN)
LID_PROF = ([LID_B, LID_S, (LID_YR, H_IN), (LID_YR, zc(LID_YR) - LID_SINK)], [0, 0.85, 0.8, 0])
WIN_X0, WIN_X1 = 5.75, 15.25
WIN_YF, WIN_YR = 6.85, 10.5
HINGE = (10.5, LID_YR, zc(LID_YR))

# ------------------------------------------------------------------ keyboard (inches, well frame)
WELL_X0, WELL_W = 4.4, 12.0
WELL_YF = 1.0                # front edge of the well
WELL_D = 4.5                 # along the slope; the rear 0.25" lies under the lid
WELL_STEP = 3.5              # mm, deck below the cover surface
WELL_FLOOR = 6.0             # mm
PITCH = 0.75
KEY_H = 18.0                 # mm above the deck
KEY_R0, KEY_R1, KEY_RT = 7.4, 6.7, 5.6
ROW_S = [3.45, 2.70, 1.95, 1.20]      # row centres, inches up the slope from the well's front edge
SPACE = (6.17, 0.48, 2.97, 0.60)      # centre x, centre s, width, depth


def _row(x0, keys):
    return [(k[0], x0 + PITCH * i) + tuple(k[1:]) for i, k in enumerate(keys)]


# (name, x in the well, kind, main, upper)   kind: L letter, N digit/symbol pair, W word(s)
KEYS = [
    _row(1.60, [('1', 'N', '1', '!'), ('2', 'N', '2', '"'), ('3', 'N', '3', '#'), ('4', 'N', '4', '$'),
                ('5', 'N', '5', '%'), ('6', 'N', '6', '&'), ('7', 'N', '7', "'"), ('8', 'N', '8', '('),
                ('9', 'N', '9', ')'), ('0', 'N', '0', None), ('COLON', 'N', ':', '*'),
                ('MINUS', 'N', '-', '='), ('HEREIS', 'W', 'HERE', 'IS')]),
    _row(1.23, [('ESC', 'W', 'ESC', None), ('Q', 'L', 'Q', None), ('W', 'L', 'W', None), ('E', 'L', 'E', 'WRU'),
                ('R', 'L', 'R', 'TAPE'), ('T', 'L', 'T', 'TAPE'), ('Y', 'L', 'Y', None), ('U', 'L', 'U', None),
                ('I', 'L', 'I', 'TAB'), ('O', 'L', 'O', '<-'), ('P', 'L', 'P', '@'),
                ('LINEFEED', 'W', 'LINE', 'FEED'), ('RETURN', 'W', 'RE-', 'TURN')]),
    [('CTRL', 1.39, 'W', 'CTRL', None)]
    + _row(2.19, [('A', 'L', 'A', None), ('S', 'L', 'S', 'X-OFF'), ('D', 'L', 'D', 'EOT'), ('F', 'L', 'F', 'RU'),
                  ('G', 'L', 'G', 'BELL'), ('H', 'L', 'H', None), ('J', 'L', 'J', None), ('K', 'L', 'K', 'VT'),
                  ('L', 'L', 'L', 'FORM'), ('SEMICOLON', 'N', ';', '+'), ('RUBOUT', 'W', 'RUB', 'OUT')])
    + [('REPT', 10.62, 'W', 'REPT', None), ('BREAK', 11.36, 'W', 'BREAK', None)],
    [('SHIFT_L', 1.77, 'W', 'SHIFT', None)]
    + _row(2.59, [('Z', 'L', 'Z', None), ('X', 'L', 'X', None), ('C', 'L', 'C', None), ('V', 'L', 'V', None),
                  ('B', 'L', 'B', None), ('N', 'L', 'N', '^'), ('M', 'L', 'M', None), ('COMMA', 'N', ',', '<'),
                  ('PERIOD', 'N', '.', '>'), ('SLASH', 'N', '/', '?')])
    + [('SHIFT_R', 10.14, 'W', 'SHIFT', None)],
]
ALL_KEYS = [(k, r) for r, row in enumerate(KEYS) for k in row]

# ------------------------------------------------------------------ wing (inches)
PUNCH_TOP = isect((13.7, 8.0), (1.0, 0.03), REAR_P, REAR_D)
PUNCH_PROF = ([(5.0, RIM), (5.0, 5.0), (8.2, 6.6), (8.9, 3.86), (10.96, 3.86), (12.1, 7.5), (13.7, 8.0),
               PUNCH_TOP, REAR_G, REAR_H], [0, 0.3, 0.3, 0.3, 0.3, 0.4, 1.5, 2.6, 1.2, 0])
PB = (5.0, 5.0)              # punch control block: front top corner, top rises at GAMMA
GAMMA = math.atan2(1.6, 3.2)
PN = Vector((0.0, -math.sin(GAMMA), math.cos(GAMMA)))
PV = Vector((0.0, math.cos(GAMMA), math.sin(GAMMA)))
REEL = (14.1, 4.6, 3.2)      # tape supply roll: y_F, z, radius
SLOT_X0, SLOT_X1 = 1.15, 2.25
TAPE_X0, TAPE_X1 = 1.2, 2.2

READER_PROF = ([(0.0, RIM), (0.0, 2.95), (3.9, 3.75), (3.9, RIM)], [0, 0.35, 0.3, 0])
RB = (0.0, 2.95)
BETA = math.atan2(0.8, 3.9)
RN = Vector((0.0, -math.sin(BETA), math.cos(BETA)))
RV = Vector((0.0, math.cos(BETA), math.sin(BETA)))


def pb(xl, s, h=0.0):
    """Point on the punch control block's top, s inches up from its front edge."""
    return Vector((X(xl), Y(PB[0]), PB[1] * IN)) + PV * (s * IN) + PN * h


def rp(xl, s, h=0.0):
    """Point on the reader's sloped top, s inches up from its front edge."""
    return Vector((X(xl), Y(RB[0]), RB[1] * IN)) + RV * (s * IN) + RN * h


# ------------------------------------------------------------------ paper
PLATEN = (9.8, 7.0, 0.75)    # y_F, z, radius
ROLL = (14.9, 8.6, 2.25)
PAPER_X0, PAPER_X1 = 6.25, 14.75

# ------------------------------------------------------------------ colours (sRGB 0-255)
BODY = (168, 154, 116)
LID = (217, 200, 164)
DECK = (201, 188, 159)
KEY = (138, 147, 160)
LEGEND = (239, 230, 207)
FASCIA = (184, 184, 180)
PLATE = (176, 176, 172)
PAPER = (240, 236, 224)
TAPE = (232, 217, 176)
INK = (24, 24, 26)
PRINT = (52, 50, 60)
NAMEPLATE = (198, 198, 192)

RNG = random.Random(33)

LISTING = """
TELETYPE MODEL 33 ASR

READY
LIST

10 REM  TABLE OF SQUARES AND CUBES
20 PRINT "N", "N*N", "N*N*N"
30 FOR N = 1 TO 8
40 PRINT N, N*N, N*N*N
50 NEXT N
60 END

READY
RUN

N              N*N            N*N*N
 1              1              1
 2              4              8
 3              9              27
 4              16             64
 5              25             125
 6              36             216
 7              49             343
 8              64             512

READY
TAPE
THE QUICK BROWN FOX JUMPS OVER THE LAZY DOG 0123456789

READY
""".strip('\n').split('\n')


# ==================================================================== mesh helpers
def basis(axis):
    a = Vector(axis).normalized()
    t = Vector((0, 0, 1)) if abs(a.z) < 0.9 else Vector((1, 0, 0))
    u = t.cross(a).normalized()
    return a, u, a.cross(u)


class MB:
    """Mesh builder; vertices in mm, converted to metres about an origin."""

    def __init__(s):
        s.v, s.f, s.fm, s.fs, s.mats, s.uv = [], [], [], [], [], {}

    def mi(s, mat):
        if mat not in s.mats:
            s.mats.append(mat)
        return s.mats.index(mat)

    def loop(s, pts):
        i0 = len(s.v)
        s.v.extend(Vector(p) for p in pts)
        return list(range(i0, i0 + len(pts)))

    def face(s, idx, mat, smooth=False, uv=None):
        if uv is not None:
            s.uv[len(s.f)] = list(uv)
        s.f.append(list(idx))
        s.fm.append(s.mi(mat))
        s.fs.append(smooth)

    def poly(s, pts, mat, toward, uv=None, smooth=False):
        """A planar polygon wound so that its normal points along `toward`."""
        pts = [Vector(p) for p in pts]
        n = Vector((0, 0, 0))
        for i in range(len(pts)):
            n += pts[i].cross(pts[(i + 1) % len(pts)])
        if n.dot(Vector(toward)) < 0:
            pts = pts[::-1]
            uv = uv[::-1] if uv is not None else None
        s.face(s.loop(pts), mat, smooth, uv)

    def box(s, x0, x1, y0, y1, z0, z1, mat, fm=None, skip=()):
        fm = fm or {}
        i = s.loop([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                    (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)])
        faces = {'-z': [0, 3, 2, 1], '+z': [4, 5, 6, 7], '-y': [0, 1, 5, 4],
                 '+y': [2, 3, 7, 6], '-x': [0, 4, 7, 3], '+x': [1, 2, 6, 5]}
        for k, f in faces.items():
            if k not in skip:
                s.face([i[j] for j in f], fm.get(k, mat))

    def slab(s, o, U, V, N, u0, u1, v0, v1, h0, h1, mat):
        """A box in an oblique frame: origin o, unit axes U, V, N."""
        o, U, V, N = Vector(o), Vector(U), Vector(V), Vector(N)
        s.prism([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], o, U, V, N, h0, h1, mat)

    def prism(s, pts, origin, U, V, Hd, h0, h1, mat, mat0=None, mat1=None, caps=(True, True), smooth=False):
        """Extrude the 2D outline pts (in the U, V plane at origin) from h0 to h1 along Hd."""
        o, U, V, Hd = Vector(origin), Vector(U), Vector(V), Vector(Hd)
        area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                   for i in range(len(pts)))
        if area * U.cross(V).dot(Hd) < 0:
            pts = pts[::-1]
        a = s.loop([o + U * p[0] + V * p[1] + Hd * h0 for p in pts])
        b = s.loop([o + U * p[0] + V * p[1] + Hd * h1 for p in pts])
        n = len(a)
        for i in range(n):
            j = (i + 1) % n
            s.face([a[i], a[j], b[j], b[i]], mat, smooth)
        if caps[0]:
            s.face(a[::-1], mat0 or mat)
        if caps[1]:
            s.face(b, mat1 or mat)

    def tube(s, c, axis, secs, n, mat, cap0=True, cap1=True, smooth=True, mat1=None, flute=None):
        """Lathe along axis from c; secs = [(h, r), ...]; r = 0 at either end closes to a point.
        flute = (count, depth) scallops the radius."""
        c = Vector(c)
        a, u, v = basis(axis)
        rings = []
        for h, r in secs:
            if r < 1e-6:
                rings.append(s.loop([c + a * h]))
            else:
                pts = []
                for k in range(n):
                    t = 2 * math.pi * k / n
                    rr = r - (flute[1] * (0.5 - 0.5 * math.cos(flute[0] * t)) if flute else 0.0)
                    pts.append(c + a * h + u * (rr * math.cos(t)) + v * (rr * math.sin(t)))
                rings.append(s.loop(pts))
        for ra, rb in zip(rings, rings[1:]):
            for k in range(n):
                j = (k + 1) % n
                if len(ra) == 1 and len(rb) == 1:
                    continue
                if len(ra) == 1:
                    s.face([ra[0], rb[j], rb[k]], mat, smooth)
                elif len(rb) == 1:
                    s.face([ra[k], ra[j], rb[0]], mat, smooth)
                else:
                    s.face([ra[k], ra[j], rb[j], rb[k]], mat, smooth)
        if cap0 and len(rings[0]) > 1:
            s.face(rings[0][::-1], mat)
        if cap1 and len(rings[-1]) > 1:
            s.face(rings[-1], mat1 or mat)
        return rings

    def sweep(s, prof, x0, x1, mat, r0=0.0, r1=0.0, k0=0.0, k1=0.0, nseg=5, matb=None):
        """Extrude the side profile prof = [(y, z), ...] (front-bottom, over the top, to rear-bottom;
        the closing edge is the underside) from x0 to x1, rounding the two ends over.
        r0 / r1: radius at the left / right end, a number or f(i, point) -> mm.
        k0 / k1: draft; that end leans inward by k per unit of height above the first point."""
        n = len(prof)
        P = [Vector(p) for p in prof]

        def enorm(a, b):
            t = (P[b] - P[a]).normalized()
            return Vector((-t.y, t.x))

        dirs = []
        for i in range(n):
            if i == 0:
                dirs.append(enorm(0, 1))
            elif i == n - 1:
                dirs.append(enorm(n - 2, n - 1))
            else:
                a, b = enorm(i - 1, i), enorm(i, i + 1)
                dirs.append((a + b) / (1.0 + a.dot(b)))
        zref = P[0].y

        def ring(xe, sg, r, k, th):
            out = []
            for i in range(n):
                ri = r(i, P[i]) if callable(r) else r
                q = P[i] - dirs[i] * (ri * (1 - math.cos(th)))
                out.append((xe - sg * k * (q.y - zref) - sg * ri * (1 - math.sin(th)), q.x, q.y))
            return s.loop(out)

        rings = [ring(x0, -1, r0, k0, math.pi / 2 * j / nseg) for j in (range(nseg, -1, -1) if r0 else [0])]
        rings += [ring(x1, 1, r1, k1, math.pi / 2 * j / nseg) for j in (range(nseg + 1) if r1 else [0])]
        for ra, rb in zip(rings, rings[1:]):
            for i in range(n):
                j = (i + 1) % n
                s.face([ra[i], ra[j], rb[j], rb[i]], (matb or mat) if i == n - 1 else mat, i != n - 1)
        s.face(rings[0][::-1], mat)
        s.face(rings[-1], mat)

    def ribbon(s, pts, x0, x1, mat, rect=None, along='v', span=1.0, smooth=True):
        """A strip of width x0..x1 following pts = [(y, z), ...].  With rect, the strip is mapped onto
        that atlas rectangle: its length runs along `along` over the fraction `span` of the rectangle."""
        L = [0.0]
        for a, b in zip(pts, pts[1:]):
            L.append(L[-1] + (Vector(b) - Vector(a)).length)
        rows = [s.loop([(x0, p[0], p[1]), (x1, p[0], p[1])]) for p in pts]
        for i in range(len(pts) - 1):
            uvs = None
            if rect:
                t0, t1 = span * L[i] / L[-1], span * L[i + 1] / L[-1]
                if along == 'v':
                    uvs = [uv(rect, 0, t0), uv(rect, 1, t0), uv(rect, 1, t1), uv(rect, 0, t1)]
                else:
                    uvs = [uv(rect, t0, 1), uv(rect, t0, 0), uv(rect, t1, 0), uv(rect, t1, 1)]
            s.face([rows[i][0], rows[i][1], rows[i + 1][1], rows[i + 1][0]], mat, smooth, uvs)
        return L[-1]

    def decal(s, rect, c, U, V, w, h, mat, lift=0.15):
        """A quad showing atlas rectangle `rect`, centred at c, w x h mm, lifted off the surface."""
        c, U, V = Vector(c), Vector(U).normalized(), Vector(V).normalized()
        N = U.cross(V)
        c = c + N * lift
        pts = [c - U * w / 2 - V * h / 2, c + U * w / 2 - V * h / 2, c + U * w / 2 + V * h / 2, c - U * w / 2 + V * h / 2]
        s.poly(pts, mat, N, uv=[uv(rect, 0, 0), uv(rect, 1, 0), uv(rect, 1, 1), uv(rect, 0, 1)])

    def build(s, name, coll, parent=None, origin=(0.0, 0.0, 0.0), smooth=35.0, pofs=(0.0, 0.0, 0.0)):
        """origin: the object's origin in the frame the vertices were given in; pofs: the parent's
        origin in that same frame (so children of an offset parent land in the right place)."""
        o = Vector(origin)
        me = bpy.data.meshes.new(PFX + name)
        me.from_pydata([tuple((v - o) * MM) for v in s.v], [], s.f)
        for m in s.mats:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', s.fm)
        me.polygons.foreach_set('use_smooth', s.fs)
        if s.uv:
            uvl = me.uv_layers.new(name='UVMap')
            for fi, uvs in s.uv.items():
                for k, li in enumerate(me.polygons[fi].loop_indices):
                    uvl.data[li].uv = uvs[k]
        me.validate()
        if smooth:
            me.set_sharp_from_angle(angle=math.radians(smooth))
        me.update()
        ob = bpy.data.objects.new(PFX + name, me)
        coll.objects.link(ob)
        ob.parent = parent
        ob.location = (o - Vector(pofs)) * MM
        return ob


def fix_normals(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def apply_mods(ob):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    nm = old.name
    bpy.data.meshes.remove(old)
    me.name = nm
    return ob


def cut(ob, cutter):
    """Boolean-subtract cutter (an object) from ob; the cut faces keep the cutter's materials."""
    m = ob.modifiers.new('cut', 'BOOLEAN')
    m.operation = 'DIFFERENCE'
    m.object = cutter
    m.solver = 'EXACT'
    try:
        m.material_mode = 'TRANSFER'
    except Exception:
        pass
    apply_mods(ob)
    me = cutter.data
    bpy.data.objects.remove(cutter)
    bpy.data.meshes.remove(me)
    return ob


def bevel(ob, w=0.7, seg=2, angle=30.0):
    """Round the hard edges so they catch a highlight; the big faces keep their own normals."""
    for p in ob.data.polygons:
        p.use_smooth = True
    m = ob.modifiers.new('bevel', 'BEVEL')
    m.width = w * MM
    m.segments = seg
    m.limit_method = 'ANGLE'
    m.angle_limit = math.radians(angle)
    wn = ob.modifiers.new('wn', 'WEIGHTED_NORMAL')
    wn.keep_sharp = True
    wn.weight = 100
    return apply_mods(ob)


def fillet_poly(corners, radii, seg=10):
    out, n = [], len(corners)
    for i, (P, r) in enumerate(zip(corners, radii)):
        P, A, B = Vector(P), Vector(corners[i - 1]), Vector(corners[(i + 1) % n])
        if r <= 0:
            out.append((P.x, P.y))
            continue
        d1, d2 = (A - P).normalized(), (B - P).normalized()
        th = d1.angle(d2)
        t = r / math.tan(th / 2)
        T1, T2 = P + d1 * t, P + d2 * t
        C = P + (d1 + d2).normalized() * (r / math.sin(th / 2))
        a1, a2 = math.atan2(T1.y - C.y, T1.x - C.x), math.atan2(T2.y - C.y, T2.x - C.x)
        da = a2 - a1
        while da > math.pi:
            da -= 2 * math.pi
        while da < -math.pi:
            da += 2 * math.pi
        m = max(2, int(round(seg * abs(da) / (math.pi / 2))))
        for k in range(m + 1):
            a = a1 + da * k / m
            out.append((C.x + r * math.cos(a), C.y + r * math.sin(a)))
    return out


def rrect(x0, x1, y0, y1, r, seg=6):
    return fillet_poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], [r] * 4, seg)


def side_profile(spec, seg=12):
    """(corners, radii) in inches of (y_F, z) -> [(y mm, z mm)] in the root frame."""
    corners, radii = spec
    return [(Y(y), z * IN) for y, z in fillet_poly(corners, radii, seg)]


def chaikin(pts, n=2):
    pts = [Vector(p) for p in pts]
    for _ in range(n):
        out = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            out += [a * 0.75 + b * 0.25, a * 0.25 + b * 0.75]
        out.append(pts[-1])
        pts = out
    return [(p.x, p.y) for p in pts]


def tangent(c, r, e, side=1):
    """Point where the line from e touches the circle (c, r), and its angle on the circle."""
    c, e = Vector(c), Vector(e)
    v = e - c
    a = math.atan2(v.y, v.x) + side * math.acos(r / v.length)
    return c + Vector((math.cos(a), math.sin(a))) * r, a


# ==================================================================== materials
def lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _bsdf(key):
    m = bpy.data.materials.new(PFX + key)
    if m.node_tree is None:
        m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    out.location = (400, 0)
    b = nt.nodes.new('ShaderNodeBsdfPrincipled')
    nt.links.new(b.outputs[0], out.inputs[0])
    return m, nt, b


def material(key, rgb, rough=0.5, metal=0.0, spec=0.5, alpha=1.0):
    m, nt, b = _bsdf(key)
    b.inputs['Base Color'].default_value = tuple(lin(c) for c in rgb) + (1.0,)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    b.inputs['Specular IOR Level'].default_value = spec
    if alpha < 1.0:
        b.inputs['Alpha'].default_value = alpha
        try:
            m.surface_render_method = 'BLENDED'
        except Exception:
            pass
        m.use_backface_culling = False
    m.diffuse_color = tuple(lin(c) for c in rgb) + (alpha,)
    return m


def atlas_material(key, img, rough, metal=0.0, decal=False):
    """decal=True: the texture's alpha is used, so only the ink of a legend shows on the part below."""
    m, nt, b = _bsdf(key)
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = img
    tex.location = (-400, 0)
    nt.links.new(tex.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if decal:
        nt.links.new(tex.outputs['Alpha'], b.inputs['Alpha'])
        try:
            m.surface_render_method = 'BLENDED'
        except Exception:
            pass
    return m


def make_materials(img, pimg):
    return {
        'body': material('body', BODY, 0.35),                    # main, punch and reader covers
        'lid': material('lid', LID, 0.25),
        'deck': material('deck', DECK, 0.4),
        'key': material('key', KEY, 0.45),
        'plate': material('plate_grey', PLATE, 0.4),             # right plate, deflector, lever
        'fascia': material('fascia_aluminium', FASCIA, 0.32, 1.0),
        'chrome': material('chrome', (225, 225, 225), 0.15, 1.0),
        'steel': material('steel', (150, 150, 146), 0.38, 1.0),  # reader gate, spindle
        'rim': material('base_pan', (156, 154, 144), 0.5),
        'knob': material('platen_knob', (142, 145, 150), 0.5),
        'dark': material('interior', (20, 20, 20), 0.8),
        'rubber': material('rubber', (26, 26, 26), 0.85),
        'bumper': material('bumper', (146, 118, 88), 0.7),
        'paper': material('paper', PAPER, 0.85),
        'core': material('roll_core', (170, 140, 100), 0.8),
        'tape': material('tape', TAPE, 0.75),
        'white': material('type_cylinder', (224, 222, 214), 0.5),
        'clear': material('clear_plastic', (235, 238, 240), 0.08, alpha=0.28),
        'window': material('copy_window', (150, 160, 162), 0.05, alpha=0.14),
        'amber': material('chad_box', (222, 176, 92), 0.12, alpha=0.4),
        'a_key': atlas_material('legend_keys', img, 0.45),
        'a_lid': atlas_material('legend_lid', img, 0.25, decal=True),
        'a_body': atlas_material('legend_body', img, 0.35, decal=True),
        'a_metal': atlas_material('legend_fascia', img, 0.32, 1.0, decal=True),
        'a_paper': atlas_material('paper_print', pimg, 0.85),    # own texture; see PAPER_RIG.md
        'a_tape': atlas_material('tape_punched', img, 0.75),
        'a_plate': atlas_material('nameplate', img, 0.4, 0.6),
    }


# ==================================================================== legend atlas
AW = AH = 2048
PAD = 8
CELL = 160                   # key-top cell, px
KCOLS = 12
KPM = CELL / 13.6            # key cells: px per mm
RECT = {}                    # id: (x0, y0, x1, y1) in atlas px, y up
for _i, (_k, _r) in enumerate(ALL_KEYS):
    _c, _rr = _i % KCOLS, _i // KCOLS
    RECT['key_' + _k[0]] = (PAD + _c * CELL, AH - PAD - (_rr + 1) * CELL, PAD + (_c + 1) * CELL, AH - PAD - _rr * CELL)
# The paper print is one square tile, 8.5 x 8.5 inches: 85 character cells across (10 per inch) and
# 51 lines (6 per inch).  It is drawn here and then cropped out into its own texture (PAPER_PATH),
# which the Paper mesh maps with plain 0..1 UVs so the web app can swap in a canvas and scroll it.
PAPER_TILE = 8.5 * IN        # mm, both ways
PAPER_COLS, PAPER_ROWS = 85, 51
PAPER_MARGIN = 6.5           # character cells left of column 0
PAPER_COLUMNS = 72           # printable columns
PRINT_ROW = 3                # tile row (from the sheet's start under the platen) being printed
PAPER_PX = 952
RECT['paper'] = (8, 270, 8 + PAPER_PX, 270 + PAPER_PX)
RECT['logo'] = (1320, 904, 1896, 1224)       # 36 x 20 mm at 16 px/mm
RECT['knob'] = (1320, 660, 1800, 890)        # 48 x 23 mm at 10 px/mm
RECT['plate'] = (1320, 550, 1720, 646)       # 50 x 12 mm at 8 px/mm
LABELS = ['REL.', 'OFF', 'B.SP.', 'ON', 'START', 'STOP', 'FREE']
for _i, _t in enumerate(LABELS):             # 14 x 4.5 mm at 16 px/mm
    RECT['lab_' + _t] = (1320 + (_i % 3) * 232, 460 - (_i // 3) * 80, 1320 + (_i % 3) * 232 + 224, 532 - (_i // 3) * 80)
FASCIA_PPM = 6.0
LETTER_PITCH = 1.53 * IN
RECT['fascia'] = (8, 200, 8 + 1706, 246)     # 284.3 x 7.67 mm
TAPE_PPM = 4.0
RECT['tape'] = (8, 90, 968, 192)             # 240 x 25.5 mm


def uv(id_, fu, fv):
    x0, y0, x1, y1 = RECT[id_]
    return ((x0 + fu * (x1 - x0)) / AW, (y0 + fv * (y1 - y0)) / AH)


class Draw:
    """2D drawing in atlas pixels (y up), rendered with an orthographic camera."""

    def __init__(s, sc):
        s.sc, s.coll, s.S = sc, sc.collection, 2.0 / AW
        s.polys, s.mats, s.capr = {}, {}, {}
        s.vl = sc.view_layers[0]

    def mat(s, c):
        c = tuple(int(round(v)) for v in c)
        if c not in s.mats:
            m = bpy.data.materials.new(PFX + 'atlas_ink_%d' % len(s.mats))
            if m.node_tree is None:
                m.use_nodes = True
            nt = m.node_tree
            nt.nodes.clear()
            o = nt.nodes.new('ShaderNodeOutputMaterial')
            e = nt.nodes.new('ShaderNodeEmission')
            e.inputs[0].default_value = tuple(lin(v) for v in c) + (1.0,)
            nt.links.new(e.outputs[0], o.inputs[0])
            s.mats[c] = m
        return s.mats[c]

    def poly(s, pts, c, layer=1):
        s.polys.setdefault((tuple(c), layer), []).append([(float(x), float(y)) for x, y in pts])

    def rect(s, x0, y0, x1, y1, c, layer=1):
        s.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], c, layer)

    def disc(s, cx, cy, r, c, layer=1, n=48):
        s.poly([(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)], c, layer)

    def line(s, x0, y0, x1, y1, w, c, layer=2):
        d = Vector((x1 - x0, y1 - y0))
        n = Vector((-d.y, d.x)).normalized() * (w / 2)
        a, b = Vector((x0, y0)), Vector((x1, y1))
        s.poly([a - n, b - n, b + n, a + n], c, layer)

    def font(s, fn):
        return bpy.data.fonts.load(FONTS + fn, check_existing=True)

    def cap_ratio(s, fn):
        if fn not in s.capr:
            cu = bpy.data.curves.new('capm', 'FONT')
            cu.body = 'H'
            cu.font = s.font(fn)
            cu.size = 1.0
            ob = bpy.data.objects.new('capm', cu)
            s.coll.objects.link(ob)
            s.vl.update()
            ys = [v[1] for v in ob.evaluated_get(s.vl.depsgraph).bound_box]
            s.capr[fn] = max(ys) - min(ys)
            bpy.data.objects.remove(ob)
            bpy.data.curves.remove(cu)
        return s.capr[fn]

    def width(s, ob):
        s.vl.update()
        xs = [v[0] for v in ob.evaluated_get(s.vl.depsgraph).bound_box]
        return (max(xs) - min(xs)) / s.S

    def text(s, body, x, y, cap, c, fn='Arial.ttf', align='CENTER', spacing=1.0, layer=2, fit=None, sx=1.0):
        """Text with its baseline at y px and capital height cap px; fit = width to letter-space to."""
        cu = bpy.data.curves.new('t', 'FONT')
        cu.body = body
        cu.font = s.font(fn)
        cu.size = cap / s.cap_ratio(fn) * s.S
        cu.align_x = align
        cu.align_y = 'TOP_BASELINE'
        cu.space_character = spacing
        cu.resolution_u = 5
        cu.materials.append(s.mat(c))
        ob = bpy.data.objects.new('t', cu)
        ob.location = (x * s.S, y * s.S, layer * 0.004)
        ob.scale = (sx, 1.0, 1.0)
        s.coll.objects.link(ob)
        if fit:
            w1 = s.width(ob)
            cu.space_character = spacing + 1.0
            w2 = s.width(ob)
            cu.space_character = spacing + (fit - w1) / max(1e-6, w2 - w1)
        return ob

    def finish(s):
        for (c, layer), polys in s.polys.items():
            me = bpy.data.meshes.new('atlas_polys')
            verts, faces = [], []
            for p in polys:
                i0 = len(verts)
                verts.extend((x * s.S, y * s.S, layer * 0.004) for x, y in p)
                faces.append(list(range(i0, i0 + len(p))))
            me.from_pydata(verts, [], faces)
            me.materials.append(s.mat(c))
            s.coll.objects.link(bpy.data.objects.new('atlas_polys', me))


def ground(D, id_, c):
    x0, y0, x1, y1 = RECT[id_]
    D.rect(x0 - PAD / 2, y0 - PAD / 2, x1 + PAD / 2, y1 + PAD / 2, c, 0)
    return x0, y0, x1, y1


def draw_keys(D):
    for k, _r in ALL_KEYS:
        name, _x, kind, main, upper = k
        x0, y0, x1, y1 = ground(D, 'key_' + name, KEY)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if kind == 'L':
            if upper == '<-':
                D.text(main, cx, cy - 36, 44, LEGEND)
                D.line(cx - 15, cy + 28, cx + 15, cy + 28, 3.5, LEGEND)
                D.line(cx - 15, cy + 28, cx - 6, cy + 36, 3.5, LEGEND)
                D.line(cx - 15, cy + 28, cx - 6, cy + 20, 3.5, LEGEND)
            elif upper == '^':
                D.text(main, cx, cy - 36, 44, LEGEND)
                D.line(cx, cy + 16, cx, cy + 42, 3.5, LEGEND)
                D.line(cx, cy + 42, cx - 8, cy + 33, 3.5, LEGEND)
                D.line(cx, cy + 42, cx + 8, cy + 33, 3.5, LEGEND)
            elif upper:
                D.text(main, cx, cy - 36, 44, LEGEND)
                D.text(upper, cx, cy + 20, 17 if len(upper) > 4 else 19, LEGEND, 'Arial Bold.ttf')
            else:
                D.text(main, cx, cy - 23, 46, LEGEND)
        elif kind == 'N':
            if upper:
                D.text(main, cx, cy - 42, 38, LEGEND)
                D.text(upper, cx, cy + 8, 34, LEGEND)
            else:
                D.text(main, cx, cy - 20, 40, LEGEND)
        else:
            if upper:
                D.text(main, cx, cy + 5, 21, LEGEND, 'Arial Bold.ttf')
                D.text(upper, cx, cy - 26, 21, LEGEND, 'Arial Bold.ttf')
            else:
                D.text(main, cx, cy - 10, 20 if len(main) > 4 else 22, LEGEND, 'Arial Bold.ttf')


def draw_fascia(D):
    x0, y0, x1, y1 = ground(D, 'fascia', FASCIA)
    cy = (y0 + y1) / 2
    cap = 4.8 * FASCIA_PPM
    for i, ch in enumerate('TELETYPE'):
        D.text(ch, x0 + 37 + i * LETTER_PITCH * FASCIA_PPM, cy - cap / 2, cap, INK, 'Arial Bold.ttf', sx=1.3)
    x0, y0, x1, y1 = ground(D, 'knob', FASCIA)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 - 20
    D.text('OFF', cx, cy + 96, 19, INK, 'Arial Bold.ttf')
    D.text('LINE', cx - 132, cy + 26, 19, INK, 'Arial Bold.ttf')
    D.text('LOCAL', cx + 142, cy + 26, 19, INK, 'Arial Bold.ttf')


def draw_logo(D):
    x0, y0, x1, y1 = ground(D, 'logo', LID)
    k = 16.0 * 33.0 / 340.0                  # emblem drawn on a 340 x 120 grid, 33 mm wide
    ex, ey = (x0 + x1) / 2 - 170 * k, y0 + 40

    def p(x, y):
        return (ex + x * k, ey + (120 - y) * k)

    D.poly([p(8, 0), p(332, 0), p(340, 50), p(0, 50)], INK, 1)
    D.poly([p(66, 48), p(274, 48), p(274, 120), p(66, 120)], INK, 1)
    for cx in (62, 278):
        D.disc(p(cx, 80)[0], p(cx, 80)[1], 52 * k, LID, 2)
    D.disc(p(170, 68)[0], p(170, 68)[1], 36 * k, LID, 2)
    wave = [(146, 84), (156, 84), (156, 52), (172, 52), (172, 84), (186, 84), (186, 60), (195, 60)]
    for a, b in zip(wave, wave[1:]):
        (ax, ay), (bx, by) = p(*a), p(*b)
        ex2 = 2.6 * k * (1 if bx > ax else -1 if bx < ax else 0)
        ey2 = 2.6 * k * (1 if by > ay else -1 if by < ay else 0)
        D.line(ax - ex2, ay - ey2, bx + ex2, by + ey2, 5.2 * k, INK, 3)
    top = p(0, 0)[1]
    D.text('TELETYPE', (x0 + x1) / 2, top + 15 * k, 0.18 * 120 * k, INK, 'Arial Bold.ttf', fit=308 * k)


def draw_plate(D):
    x0, y0, x1, y1 = ground(D, 'plate', NAMEPLATE)
    cx = (x0 + x1) / 2
    D.rect(x0 + 4, y0 + 4, x1 - 4, y1 - 4, INK, 1)
    D.rect(x0 + 7, y0 + 7, x1 - 7, y1 - 7, NAMEPLATE, 2)
    D.text('TELETYPE', cx, y1 - 36, 20, INK, 'Arial Bold.ttf', layer=3, fit=190)
    D.text('MODEL  33 ASR', cx, y1 - 60, 13, INK, 'Arial Bold.ttf', layer=3)
    D.text('TELETYPE CORPORATION   SKOKIE, ILLINOIS   MADE IN U.S.A.', cx, y0 + 16, 8, INK, 'Arial.ttf', layer=3)


def draw_labels(D):
    for t in LABELS:
        x0, y0, x1, y1 = ground(D, 'lab_' + t, BODY)
        D.text(t, (x0 + x1) / 2, (y0 + y1) / 2 - 13, 26, LEGEND, 'Arial Bold.ttf')


def draw_paper(D):
    x0, y0, x1, y1 = ground(D, 'paper', PAPER)
    fn = 'Andale Mono.ttf'
    cw, pitch = (x1 - x0) / PAPER_COLS, (y1 - y0) / PAPER_ROWS
    cap = cw / 0.6 * D.cap_ratio(fn)
    for i, ln in enumerate(reversed(LISTING)):          # row PRINT_ROW is the newest line
        if ln and PRINT_ROW + i < PAPER_ROWS:
            D.text(ln[:PAPER_COLUMNS], x0 + PAPER_MARGIN * cw, y0 + (PRINT_ROW + i + 0.22) * pitch, cap, PRINT, fn, 'LEFT')


def draw_tape(D):
    x0, y0, x1, y1 = ground(D, 'tape', TAPE)
    hole = (58, 50, 42)
    pitch = 0.1 * IN * TAPE_PPM
    tracks = [0.092, 0.192, 0.292, 0.492, 0.592, 0.692, 0.792, 0.892]
    n = int((x1 - x0) / pitch)
    for i in range(n):
        x = x0 + (i + 0.5) * pitch
        D.disc(x, y0 + 0.392 * IN * TAPE_PPM, 0.023 * IN * TAPE_PPM, hole, 1, 10)
        code = RNG.randrange(32, 96) | (0x80 if RNG.random() < 0.5 else 0)
        if i < 6 or i % 23 == 0:
            code = 0
        for b, t in enumerate(tracks):
            if code >> b & 1:
                D.disc(x, y0 + t * IN * TAPE_PPM, 0.036 * IN * TAPE_PPM, hole, 1, 12)


def build_atlas():
    sc = bpy.data.scenes.new(PFX + 'atlas')
    D = Draw(sc)
    D.rect(0, 0, AW, AH, BODY, -1)
    draw_keys(D)
    draw_fascia(D)
    draw_logo(D)
    draw_plate(D)
    draw_labels(D)
    draw_paper(D)
    draw_tape(D)
    D.finish()
    cam = bpy.data.cameras.new('atlas_cam')
    cam.type = 'ORTHO'
    cam.ortho_scale = 2.0
    co = bpy.data.objects.new('atlas_cam', cam)
    co.location = (1.0, AH / AW, 5.0)
    sc.collection.objects.link(co)
    sc.camera = co
    sc.render.resolution_x, sc.render.resolution_y = AW, AH
    sc.render.resolution_percentage = 100
    sc.render.dither_intensity = 0.0
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.look = 'None'
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.filepath = ATLAS_PATH
    try:
        sc.render.engine = 'BLENDER_EEVEE'
        if hasattr(sc, 'eevee'):
            sc.eevee.taa_render_samples = 16
        bpy.ops.render.render(write_still=True, scene=sc.name)
    except Exception as ex:
        print('atlas render with EEVEE failed:', ex)
        sc.render.engine = 'CYCLES'
        sc.cycles.samples = 24
        sc.cycles.use_denoising = False
        bpy.ops.render.render(write_still=True, scene=sc.name)
    for ob in list(sc.collection.objects):
        data = ob.data
        bpy.data.objects.remove(ob)
        for blk in (bpy.data.meshes, bpy.data.curves, bpy.data.cameras):
            if data is not None and data.name in blk and blk[data.name] == data:
                blk.remove(data)
                break
    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)
    bpy.data.scenes.remove(sc)
    return decal_alpha()


DECAL_INK = [('logo', LID, INK), ('fascia', FASCIA, INK), ('knob', FASCIA, INK)] + [('lab_' + t, BODY, LEGEND) for t in LABELS]


def decal_alpha():
    """Rewrite the rendered atlas as RGBA.  Inside each decal rectangle the colour becomes the ink
    colour throughout and the alpha becomes the ink coverage, so a decal shows no background patch
    and no fringe; everywhere else stays opaque."""
    import numpy as np
    src = bpy.data.images.load(ATLAS_PATH)
    px = np.empty(AW * AH * 4, dtype=np.float32)
    src.pixels.foreach_get(px)
    px = px.reshape(AH, AW, 4)
    px[:, :, 3] = 1.0
    for rid, bg, ink in DECAL_INK:
        x0, y0, x1, y1 = RECT[rid]
        x0, y0, x1, y1 = x0 - PAD // 2, y0 - PAD // 2, x1 + PAD // 2, y1 + PAD // 2
        bgv, inkv = np.array(bg, dtype=np.float32) / 255.0, np.array(ink, dtype=np.float32) / 255.0
        blk = px[y0:y1, x0:x1, :3]
        a = np.linalg.norm(blk - bgv, axis=2) / np.linalg.norm(inkv - bgv)
        px[y0:y1, x0:x1, 3] = np.clip(a, 0.0, 1.0)
        px[y0:y1, x0:x1, :3] = inkv
    bpy.data.images.remove(src)
    x0, y0, x1, y1 = RECT['paper']                       # the paper tile becomes its own texture
    tile = np.ascontiguousarray(px[y0:y1, x0:x1])
    pimg = bpy.data.images.new('tmp_paper', x1 - x0, y1 - y0, alpha=False)
    pimg.pixels.foreach_set(tile.ravel())
    pimg.filepath_raw = PAPER_PATH
    pimg.file_format = 'PNG'
    pimg.save()
    bpy.data.images.remove(pimg)
    img = bpy.data.images.new(os.path.basename(ATLAS_PATH), AW, AH, alpha=True)
    img.alpha_mode = 'STRAIGHT'
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = ATLAS_PATH
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)
    img = bpy.data.images.load(ATLAS_PATH)
    img.name = os.path.basename(ATLAS_PATH)
    img.alpha_mode = 'STRAIGHT'
    pimg = bpy.data.images.load(PAPER_PATH)
    pimg.name = os.path.basename(PAPER_PATH)
    return img, pimg


# ==================================================================== base pan
def build_base(M, coll, root):
    mb = MB()
    top = RIM * IN + 2.0
    main = fillet_poly([(X(WING + 0.08), Y(0.1)), (X(21.9), Y(0.1)), (X(21.9), Y(18.28)), (X(0.12), Y(18.28)),
                        (X(0.12), Y(5.05)), (X(WING + 0.08), Y(5.05))],
                       [5, 8, 30, 10, 5, 0], 6)
    mb.prism(main, (0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.0, top, M['rim'])
    mb.prism(rrect(X(0.15), X(3.3), Y(0.1), Y(3.85), 5), (0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.0, top, M['rim'])
    ob = bevel(mb.build('BasePan', coll, root), 2.0, 3)
    mb = MB()
    mb.decal('plate', (X(11.0), Y(18.28), 8.5), (-1, 0, 0), (0, 0, 1), 50.0, 12.0, M['a_plate'], 0.2)
    mb.build('ModelPlate', coll, root)
    return ob


# ==================================================================== main cover
def cover_r(i, p):
    yf, z = p.x / IN + D_IN / 2, p.y / IN
    if yf <= 9.0:
        return 7.0
    if yf <= 14.5:
        return 7.0 + 13.0 * (yf - 9.0) / 5.5
    if z >= 4.5:
        return 20.0 + 10.0 * min(1.0, max(0.0, (8.0 - z) / 2.0))
    return 12.0 + 18.0 * min(1.0, max(0.0, (z - 2.5) / 2.0))


def build_cover(M, coll, root):
    mb = MB()
    mb.sweep(side_profile(COVER_PROF, 14), X(WING), X(W_IN), M['body'], r0=3.0, r1=cover_r, k1=COVER_DRAFT, nseg=6)
    ob = fix_normals(mb.build('Cover', coll, root))
    # keyboard well
    c = MB()
    c.prism(rrect(0, WELL_W * IN, 0, WELL_D * IN, 9.0), sp(WELL_X0, WELL_YF), (1, 0, 0), SV, SN,
            -WELL_FLOOR, 40.0, M['body'], M['dark'])
    cut(ob, c.build('cut', coll, root))
    # opening under the lid (dark inside), then the paper-roll recess behind it
    c = MB()
    c.box(X(5.0), X(16.0), Y(5.6), Y(12.4), 3.0 * IN, 12 * IN, M['dark'])
    cut(ob, c.build('cut', coll, root))
    c = MB()
    c.box(X(5.6), X(15.4), Y(12.3), Y(16.6), 6.2 * IN, 12 * IN, M['body'])
    cut(ob, c.build('cut', coll, root))
    bevel(ob, 0.7, 2)
    # rubber bumpers on the lower rear
    mb = MB()
    for xl in (5.5, 17.5):
        mb.tube((X(xl), Y(18.3), 1.3 * IN), (0, 1, 0), [(0, 7.5), (5.0, 7.5), (6.5, 6.0), (6.5, 0)], 16, M['bumper'], cap1=False)
    mb.build('Bumpers', coll, root)
    return ob


def build_fascia(M, coll, root):
    yf = Y(Y_FRONT)
    z0, z1 = 0.72 * IN, 2.6 * IN
    mb = MB()
    mb.box(X(3.55), X(21.6), yf - 1.2, yf + 1.0, z0, z1, M['fascia'])
    ob = bevel(mb.build('Fascia', coll, root), 0.4, 2)
    zm = (z0 + z1) / 2
    mb = MB()
    cx = X(5.0) + 3.5 * LETTER_PITCH
    mb.decal('fascia', (cx, yf - 1.2, zm), (1, 0, 0), (0, 0, 1), 1706 / FASCIA_PPM, 46 / FASCIA_PPM, M['a_metal'])
    mb.decal('knob', (X(19.35), yf - 1.2, zm + 2.0), (1, 0, 0), (0, 0, 1), 48.0, 23.0, M['a_metal'])
    mb.build('FasciaLegends', coll, root)
    # LINE / OFF / LOCAL knob
    mb = MB()
    mb.tube((0, 0, 0), (0, -1, 0), [(0, 9.0), (1.6, 9.0), (1.6, 7.6), (12.5, 7.2), (13.6, 6.5), (14.0, 5.6), (14.0, 0)],
            28, M['chrome'], cap1=False, flute=(28, 0.35))
    mb.box(-0.5, 0.5, -14.15, -13.9, 0.5, 5.4, M['dark'])
    mb.build('ModeKnob', coll, root, origin=(0, 0, 0)).location = Vector((X(19.35), yf - 1.2, zm)) * MM
    return ob


def build_right_plate(M, coll, root):
    yf0, yf1 = 0.75, 13.9
    L = (yf1 - yf0) / math.cos(ALPHA) * IN
    o = sp(0, yf0)
    o.x = 0.0
    pts = fillet_poly([(X(17.3), 0), (X(21.3), 0), (X(20.75), L), (X(17.3), L)], [5, 5, 5, 5], 5)
    mb = MB()
    mb.prism(pts, o, (1, 0, 0), SV, SN, -0.5, 1.6, M['plate'])
    ob = bevel(mb.build('RightPlate', coll, root), 0.5, 2)
    mb = MB()
    for s_ in (11.0, L - 11.0):
        c = o + Vector((X(19.2), 0, 0)) + SV * s_ + SN * 1.6
        mb.tube(c, SN, [(0, 3.4), (0.8, 3.2), (1.3, 2.2), (1.4, 0)], 14, M['chrome'], cap1=False)
        u = Vector((0.7, 0, 0)) + SV * 0.7
        mb.slab(c + SN * 1.2, u.normalized(), SN.cross(u).normalized(), SN, -2.4, 2.4, -0.35, 0.35, 0.0, 0.25, M['dark'])
    mb.build('RightPlateScrews', coll, root)
    return ob


# ==================================================================== keyboard
def build_keyboard(M, coll, root):
    kb = bpy.data.objects.new(PFX + 'Keyboard', None)
    coll.objects.link(kb)
    kb.parent = root
    kb.location = sp(WELL_X0, WELL_YF) * MM
    kb.rotation_euler = (ALPHA, 0.0, 0.0)
    kb.empty_display_size = 0.05
    Wd, Dd = WELL_W * IN, WELL_D * IN
    # deck plate with a hole per key
    mb = MB()
    mb.prism(rrect(0.4, Wd - 0.4, 0.4, Dd - 0.4, 8.6), (0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1),
             -WELL_FLOOR, -WELL_STEP, M['deck'])
    deck = mb.build('Deck', coll, kb)
    c = MB()
    for k, r in ALL_KEYS:
        c.tube((k[1] * IN, ROW_S[r] * IN, -12.0), (0, 0, 1), [(0, KEY_R0 + 0.9), (16.0, KEY_R0 + 0.9)], 24, M['dark'])
    sx, ss, sw, sd = (v * IN for v in SPACE)
    c.prism(rrect(sx - sw / 2 - 1.0, sx + sw / 2 + 1.0, ss - sd / 2 - 1.0, ss + sd / 2 + 1.0, 5.2),
            (0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1), -12.0, 4.0, M['dark'])
    cut(deck, c.build('cut', coll, kb))
    deck.data.set_sharp_from_angle(angle=math.radians(35.0))
    # keys: origin at deck level on the key's axis, travel along local -z
    n = 24
    secs = [(-2.0, KEY_R0), (0.0, KEY_R0), (KEY_H - 1.8, KEY_R1), (KEY_H - 0.6, KEY_R1 - 0.4), (KEY_H, KEY_RT)]
    for k, r in ALL_KEYS:
        mb = MB()
        rings = mb.tube((0, 0, 0), (0, 0, 1), secs, n, M['key'], cap0=False, cap1=False)
        # the lathe's u/v axes are not x/y: read the rim back so the legend sits square to the keyboard
        rid = 'key_' + k[0]
        x0, y0, x1, y1 = RECT[rid]
        uvs = []
        for vi in rings[-1]:
            p = mb.v[vi]
            uvs.append(((x0 + x1) / 2 / AW + p.x * KPM / AW, (y0 + y1) / 2 / AH + p.y * KPM / AH))
        mb.face(rings[-1], M['a_key'], False, uvs)
        mb.build('Key_' + k[0], coll, kb, origin=(0, 0, 0)).location = Vector((k[1] * IN, ROW_S[r] * IN, -WELL_STEP)) * MM
    mb = MB()
    mb.prism(rrect(-sw / 2, sw / 2, -sd / 2, sd / 2, 4.5), (0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1), -2.0, 11.5, M['key'])
    sb = bevel(mb.build('SpaceBar', coll, kb), 1.6, 3)
    sb.location = Vector((sx, ss, -WELL_STEP)) * MM
    return kb


# ==================================================================== lid
def build_lid(M, coll, root):
    hinge = Vector((X(HINGE[0]), Y(HINGE[1]), HINGE[2] * IN))
    mb = MB()
    mb.sweep(side_profile(LID_PROF, 12), X(LID_X0), X(LID_X1), M['lid'], r0=18.0, r1=18.0, k0=0.05, k1=0.05, nseg=7)
    lid = fix_normals(mb.build('Lid', coll, root, origin=hinge))
    c = MB()                                  # the opening: window in front, paper slot and roll behind
    c.box(X(WIN_X0), X(WIN_X1), Y(WIN_YF), Y(LID_YR + 1.0), 3.0 * IN, 10 * IN, M['lid'])
    cut(lid, c.build('cut', coll, root))
    bevel(lid, 0.8, 2)
    zt = H_IN * IN
    mb = MB()
    mb.box(X(WIN_X0) + 0.3, X(WIN_X1) - 0.3, Y(WIN_YF) + 0.3, Y(WIN_YR), zt - 4.0, zt - 0.8, M['window'])
    mb.build('LidWindow', coll, lid, pofs=hinge)
    mb = MB()                                 # cutting edge along the rear of the window
    mb.box(X(WIN_X0) + 0.3, X(WIN_X1) - 0.3, Y(WIN_YR), Y(WIN_YR + 0.12), zt - 5.0, zt + 0.6, M['chrome'])
    bevel(mb.build('CuttingEdge', coll, lid, pofs=hinge), 0.4, 2)
    # wordmark on the front face
    t = Vector((0.0, LID_S[0] - LID_B[0], LID_S[1] - LID_B[1])).normalized()
    cy = Vector((X(5.7), Y(LID_B[0]), LID_B[1] * IN)) + t * (0.50 * (LID_S[1] - LID_B[1]) / t.z * IN)
    mb = MB()
    mb.decal('logo', cy, (1, 0, 0), t, 36.0, 20.0, M['a_lid'])
    mb.build('Logo', coll, lid, pofs=hinge)
    return lid


# ==================================================================== paper, platen, interior
def paper_path():
    """(y_F, z) in inches: round the front of the platen, under the window to the cutting edge, then up."""
    pc, r = Vector((PLATEN[0], PLATEN[1])), PLATEN[2] + 0.02
    edge = Vector((WIN_YR + 0.22, H_IN - 0.035))
    tp, a = tangent(pc, r, edge, 1)
    pts = []
    a0 = math.radians(215.0)
    n = max(2, int((a0 - a) / math.radians(6.0)))
    for k in range(n + 1):
        t = a0 + (a - a0) * k / n
        pts.append(pc + Vector((math.cos(t), math.sin(t))) * r)
    d0 = (edge - tp).normalized()
    end, d1 = Vector((12.4, 11.3)), Vector((0.5, 0.866))
    c1, c2 = edge + d0 * 1.0, end - d1 * 1.3
    for k in range(17):
        t = k / 16.0
        pts.append(edge * (1 - t) ** 3 + c1 * 3 * t * (1 - t) ** 2 + c2 * 3 * t * t * (1 - t) + end * t ** 3)
    return [(Y(p.x), p.y * IN) for p in pts]


def col_x(c):
    """x (mm) of the centre of print column c."""
    return X(PAPER_X0) + (PAPER_MARGIN + c + 0.5) * PAPER_TILE / PAPER_COLS


def build_paper(M, coll, root):
    """The printed sheet.  u runs 0..1 across the 8.5" width; v is the distance along the sheet from
    its start under the platen, in tiles of 8.5", so the print texture can simply be scrolled in v."""
    mb = MB()
    pts = paper_path()
    L = [0.0]
    for a, b in zip(pts, pts[1:]):
        L.append(L[-1] + (Vector(b) - Vector(a)).length)
    assert L[-1] < 0.95 * PAPER_TILE, L[-1]
    x0, x1 = X(PAPER_X0), X(PAPER_X1)
    rows = [mb.loop([(x0, p[0], p[1]), (x1, p[0], p[1])]) for p in pts]
    for i in range(len(pts) - 1):
        v0, v1 = L[i] / PAPER_TILE, L[i + 1] / PAPER_TILE
        mb.face([rows[i][0], rows[i][1], rows[i + 1][1], rows[i + 1][0]], M['a_paper'], True,
                [(0.0, v0), (1.0, v0), (1.0, v1), (0.0, v1)])
    paper = mb.build('Paper', coll, root, smooth=60.0)
    paper['tile_mm'] = PAPER_TILE
    paper['cols'], paper['rows'] = PAPER_COLS, PAPER_ROWS
    paper['margin_cols'], paper['print_cols'] = PAPER_MARGIN, PAPER_COLUMNS
    paper['print_row'] = PRINT_ROW
    paper['sheet_rows'] = L[-1] / PAPER_TILE * PAPER_ROWS
    # supply roll (origin on its axis, turns about local x), then its spindle, cradle and feed
    ry, rz, rr = ROLL[0], ROLL[1] * IN, ROLL[2] * IN
    mb = MB()
    mb.tube((X(PAPER_X0), Y(ry), rz), (1, 0, 0), [(0, 13.0), (0, rr), ((PAPER_X1 - PAPER_X0) * IN, rr),
                                                   ((PAPER_X1 - PAPER_X0) * IN, 13.0)], 48, M['paper'], False, False)
    for xl, sg in ((PAPER_X0, -1), (PAPER_X1, 1)):
        mb.tube((X(xl), Y(ry), rz), (sg, 0, 0), [(-2.0, 13.0), (0.6, 13.0), (0.6, 9.5), (-2.0, 9.5)], 24, M['core'], False, False)
    roll = mb.build('PaperRoll', coll, root, origin=(0.0, Y(ry), rz))
    roll['radius_mm'] = rr
    mb = MB()
    mb.tube((X(5.75), Y(ry), rz), (1, 0, 0), [(0, 0), (0, 4.0), (9.5 * IN, 4.0), (9.5 * IN, 0)], 12, M['steel'], False, False)
    for xl in (5.68, 15.2):
        mb.box(X(xl), X(xl + 0.12), Y(ry - 0.45), Y(ry + 0.45), 6.1 * IN, rz + 7.0, M['body'])
    tp, _a = tangent((ry, ROLL[1]), ROLL[2] + 0.01, (11.0, 6.3), 1)
    mb.ribbon([(Y(tp.x), tp.y * IN), (Y(11.0), 6.3 * IN)], X(PAPER_X0), X(PAPER_X1), M['paper'])
    mb.build('PaperRollCradle', coll, root)
    return paper


def build_interior(M, coll, root):
    py, pz, pr = Y(PLATEN[0]), PLATEN[1] * IN, PLATEN[2] * IN
    mb = MB()                                             # platen: origin on its axis, turns about local x
    mb.tube((X(5.9), py, pz), (1, 0, 0), [(0, 0), (0, pr), (9.2 * IN, pr), (9.2 * IN, 0)], 32, M['rubber'], False, False)
    mb.build('Platen', coll, root, origin=(0.0, py, pz))
    mb = MB()
    mb.tube((X(5.2), Y(8.45), 6.15 * IN), (1, 0, 0), [(0, 0), (0, 5.0), (10.6 * IN, 5.0), (10.6 * IN, 0)], 12, M['steel'], False, False)
    mb.box(X(5.1), X(15.9), Y(6.0), Y(11.6), 3.1 * IN, 5.6 * IN, M['dark'])       # mechanism mass
    mb.build('Interior', coll, root)
    # carriage (type cylinder, ribbon spools): origin at the print position, slides along x
    cx = col_x(PAPER_COLUMNS // 2)
    mb = MB()
    for dx in (-30.0, 30.0):                                                       # ribbon spools
        mb.tube((cx + dx, Y(8.0), 6.2 * IN), (0, -0.25, 1), [(0, 0), (0, 24.0), (2.0, 24.0), (2.0, 11.0), (10.0, 11.0),
                                                             (10.0, 24.0), (12.0, 24.0), (12.0, 0)], 28, M['dark'], False, False)
    mb.tube((cx, Y(8.75), 6.35 * IN), (0, -0.25, 1), [(0, 0), (0, 9.5), (20.0, 9.5), (21.5, 7.5), (21.5, 0)], 20, M['white'], False, False)
    mb.box(cx - 46.0, cx + 46.0, Y(7.5), Y(8.9), 5.6 * IN, 6.2 * IN, M['dark'])    # carriage
    car = mb.build('Carriage', coll, root, origin=(cx, Y(8.75), 6.35 * IN))
    car['column'] = PAPER_COLUMNS // 2
    car['column0_x_m'] = col_x(0) * MM
    car['column_pitch_m'] = PAPER_TILE / PAPER_COLS * MM
    # platen knob on the left, through the lid's side wall
    mb = MB()
    mb.tube((0, 0, 0), (-1, 0, 0), [(-70.0, 5.0), (0.0, 5.0), (0.0, 11.0), (4.0, 11.0)], 16, M['knob'], cap1=False)
    mb.tube((4.0, 0, 0), (-1, 0, 0), [(0, 16.0), (0.0, 19.0), (18.0, 19.0), (20.0, 17.5), (20.0, 0)], 80, M['knob'],
            cap0=False, cap1=False, flute=(20, 1.5))
    mb.build('PlatenKnob', coll, root, origin=(0, 0, 0)).location = Vector((X(3.55), py, pz)) * MM


# ==================================================================== punch
def build_punch(M, coll, root):
    mb = MB()
    mb.sweep(side_profile(PUNCH_PROF, 12), X(0.0), X(WING), M['body'], r0=6.0, r1=4.0, k0=0.03, nseg=5)
    ob = fix_normals(mb.build('Punch', coll, root))
    c = MB()                                   # slot for the tape roll, open over the top and down the rear
    sl = [(10.9, 4.0), (12.0, 4.0), (12.0, 1.8), (19.0, 1.8), (19.0, 9.0), (10.9, 9.0)]
    c.prism([(Y(y), z * IN) for y, z in sl], (X(SLOT_X0), 0, 0), (0, 1, 0), (0, 0, 1), (1, 0, 0), 0.0,
            (SLOT_X1 - SLOT_X0) * IN, M['body'])
    cut(ob, c.build('cut', coll, root))
    c = MB()                                   # recess in the front face where the tape leaves
    c.box(X(1.05), X(2.35), Y(4.8), Y(5.4), 3.5 * IN, 4.55 * IN, M['body'], {'+y': M['dark']})
    cut(ob, c.build('cut', coll, root))
    bevel(ob, 0.7, 2)
    # tape deflector and guide tab
    mb = MB()
    mb.tube((X(1.7), Y(5.0), 4.62 * IN), (0, -1, 0), [(-1.0, 11.5), (0.5, 11.5), (6.5, 0)], 4, M['plate'], smooth=False)
    mb.box(X(0.5), X(0.92), Y(4.78), Y(5.02), 3.85 * IN, 4.2 * IN, M['body'])
    bevel(mb.build('Punch_Deflector', coll, root), 0.4, 2)
    # supply roll and the run of blank tape down to the punch block
    ry, rz, rr = REEL
    mb = MB()
    w = (TAPE_X1 - TAPE_X0) * IN
    mb.tube((X(TAPE_X0), Y(ry), rz * IN), (1, 0, 0), [(0, 25.0), (0, rr * IN), (w, rr * IN), (w, 25.0)], 64, M['tape'], False, False)
    mb.tube((X(TAPE_X0), Y(ry), rz * IN), (1, 0, 0), [(0.5, 0), (0.5, 25.0), (w - 0.5, 25.0), (w - 0.5, 0)], 24, M['core'], False, False)
    end = (8.72, 4.6)
    tp, _a = tangent((ry, rz), rr, end, 1)
    mb.ribbon([(Y(tp.x), tp.y * IN), (Y(end[0]), end[1] * IN)], X(TAPE_X0), X(TAPE_X1), M['tape'])
    mb.build('Punch_TapeReel', coll, root)
    # four plunger buttons, each its own object, standing square to the block's top
    rows = {'front': 1.9, 'rear': 2.7}
    for name, xl, s_ in (('REL', 0.85, rows['rear']), ('OFF', 2.5, rows['rear']),
                         ('BSP', 0.85, rows['front']), ('ON', 2.5, rows['front'])):
        mb = MB()
        mb.tube((0, 0, 0), (0, 0, 1), [(-0.5, 7.6), (1.6, 7.6), (2.6, 6.6), (2.6, 4.3)], 20, M['body'], cap1=False)
        mb.tube((0, 0, 0), (0, 0, 1), [(1.0, 4.0), (13.0, 4.0)], 16, M['clear'], cap0=False, cap1=False)
        mb.tube((0, 0, 0), (0, 0, 1), [(13.0, 4.0), (14.0, 3.6), (14.4, 2.4), (14.4, 0)], 16, M['chrome'], cap0=False, cap1=False)
        mb.tube((0, 0, 0), (0, 0, 1), [(1.0, 1.6), (13.0, 1.6)], 10, M['chrome'], cap0=False, cap1=False)
        b = mb.build('Punch_' + name, coll, root, origin=(0, 0, 0))
        b.location = pb(xl, s_) * MM
        b.rotation_euler = (GAMMA, 0.0, 0.0)
    mb = MB()
    for t, xl, s_ in (('B.SP.', 0.85, 1.38), ('ON', 2.5, 1.38), ('REL.', 0.85, 3.14), ('OFF', 2.5, 3.14)):
        mb.decal('lab_' + t, pb(xl, s_), (1, 0, 0), PV, 14.0, 4.5, M['a_body'])
    mb.build('Punch_Labels', coll, root)
    return ob


# ==================================================================== reader
def build_reader(M, coll, root):
    mb = MB()
    mb.sweep(side_profile(READER_PROF, 10), X(0.05), X(3.33), M['body'], r0=6.0, r1=5.0, k0=0.03, nseg=5)
    ob = fix_normals(mb.build('Reader', coll, root))
    slot_x, slot_s = (0.52, 0.86), (1.25, 2.05)
    c = MB()
    c.slab(rp(0, 0), (1, 0, 0), RV, RN, X(slot_x[0]), X(slot_x[1]), slot_s[0] * IN, slot_s[1] * IN, -9.0, 20.0, M['dark'])
    cut(ob, c.build('cut', coll, root))
    bevel(ob, 0.7, 2)
    o = rp(0, 0)
    o.x = 0.0
    # tape gate, latch and the clear tape lid
    mb = MB()
    mb.prism(rrect(X(0.42), X(2.95), 2.72 * IN, 3.72 * IN, 2.0, 3), o, (1, 0, 0), RV, RN, -0.5, 1.2, M['steel'])
    for xl in (0.75, 2.6):
        mb.tube(o + Vector((X(xl), 0, 0)) + RV * (3.0 * IN) + RN * 1.2, RN, [(0, 2.6), (4.0, 2.6), (4.6, 2.0), (4.6, 0)], 12,
                M['steel'], cap1=False)
    mb.slab(o, (1, 0, 0), RV, RN, X(2.72), X(2.95), 3.3 * IN, 3.7 * IN, 1.2, 9.0, M['plate'])
    bevel(mb.build('Reader_Gate', coll, root), 0.3, 2)
    mb = MB()
    mb.prism(rrect(X(1.02), X(2.42), 2.85 * IN, 3.62 * IN, 3.0, 4), o, (1, 0, 0), RV, RN, 2.4, 7.5, M['clear'])
    bevel(mb.build('Reader_TapeLid', coll, root), 0.8, 2)
    # START / STOP / FREE lever: its own object, slides along local y
    mb = MB()
    mb.box(-3.2, 3.2, -3.6, 3.6, -7.0, 8.0, M['plate'])
    lv = bevel(mb.build('Reader_Lever', coll, root, origin=(0, 0, 0)), 0.6, 2)
    lv.location = rp((slot_x[0] + slot_x[1]) / 2, (slot_s[0] + slot_s[1]) / 2) * MM
    lv.rotation_euler = (BETA, 0.0, 0.0)
    mb = MB()
    mb.decal('lab_START', rp(0.88, 2.25), (1, 0, 0), RV, 14.0, 4.5, M['a_body'])
    mb.decal('lab_STOP', rp(1.32, 1.65), (1, 0, 0), RV, 14.0, 4.5, M['a_body'])
    mb.decal('lab_FREE', rp(0.88, 1.05), (1, 0, 0), RV, 14.0, 4.5, M['a_body'])
    mb.build('Reader_Labels', coll, root)
    return ob


# ==================================================================== chad box and punched tape
def build_chad_box(M, coll, root):
    x0, x1, y0, y1 = X(0.9), X(2.9), Y(8.0), Y(14.5)
    z1 = RIM * IN - 1.0
    z0 = z1 - 7.5 * IN
    mb = MB()
    mb.box(x0, x1, y0, y1, z0, z1, M['amber'])
    mb.box(x0 + 1.5, x1 - 1.5, y0 + 1.5, y1 - 1.5, z0 + 1.5, z0 + 38.0, M['paper'])
    return mb.build('ChadBox', coll, root)


STAND_H = 24.5               # floor to the underside of the base pan
STAND_X0, STAND_X1 = 3.9, 21.65
STAND_YF, STAND_YR = 11.6, 18.1
FOOT_YF, FOOT_YR = 0.6, 18.35
FOOT_W = 1.6


def build_stand(M, coll, root):
    """Pedestal: a slab enclosure under the rear of the unit on two long feet.  It lies below z = 0;
    the floor is at z = -STAND_H."""
    zf = -STAND_H * IN
    ft = zf + 0.9 * IN                                    # top of the feet under the enclosure
    x0, x1, lw, ah = X(STAND_X0), X(STAND_X1), 1.5 * IN, 1.8 * IN
    mb = MB()
    out = fillet_poly([(x0, ft), (x0 + lw, ft), (x0 + lw, ft + ah), (x1 - lw, ft + ah), (x1 - lw, ft), (x1, ft),
                       (x1, -1.0), (x0, -1.0)], [0, 0, 30, 30, 0, 0, 0, 0], 8)
    mb.prism(out, (0, 0, 0), (1, 0, 0), (0, 0, 1), (0, 1, 0), Y(STAND_YF), Y(STAND_YR), M['body'])
    mb.box(x0 + 22.0, x1 - 22.0, Y(STAND_YR), Y(STAND_YR) + 1.5, ft + ah + 30.0, -40.0, M['body'])   # rear panel
    for sx in (-1, 1):
        mb.tube((X((STAND_X0 + STAND_X1) / 2) + sx * 190.0, Y(STAND_YR) + 1.5, -60.0), (0, 1, 0),
                [(0, 0), (0, 3.5), (1.2, 3.5), (1.2, 0)], 10, M['steel'], False, False)
    stand = mb.build('Stand', coll, root)
    fix_normals(stand)
    bevel(stand, 1.5, 2)
    mb = MB()
    prof = [(Y(FOOT_YF), zf), (Y(FOOT_YR), zf), (Y(FOOT_YR), ft), (Y(STAND_YF - 0.4), ft), (Y(FOOT_YF), zf + 0.4 * IN)]
    for xa in (x0, x1 - FOOT_W * IN):
        mb.prism(prof, (0, 0, 0), (0, 1, 0), (0, 0, 1), (1, 0, 0), xa, xa + FOOT_W * IN, M['fascia'])
    feet = mb.build('StandFeet', coll, root)
    fix_normals(feet)
    bevel(feet, 1.2, 2)
    return stand


def build_tape(M, coll, root):
    """Punched tape from the punch, through the reader gate and down the front of the reader."""
    pts = [(5.3, 4.08), (4.6, 4.0)]
    for s_ in (3.85, 3.2, 2.4, 1.5, 0.75):
        p = rp(0, s_, 1.7)
        pts.append((p.y / IN + D_IN / 2, p.z / IN))
    pts += [(-0.1, 2.9), (-0.52, 2.35), (-0.66, 1.6), (-0.68, 0.45)]
    pts = chaikin(pts, 3)
    mb = MB()
    mm = [(Y(y), z * IN) for y, z in pts]
    L = sum((Vector(b) - Vector(a)).length for a, b in zip(mm, mm[1:]))
    mb.ribbon(mm, X(TAPE_X0), X(TAPE_X1), M['a_tape'], 'tape', 'u', min(1.0, L / 240.0))
    return mb.build('Tape', coll, root, smooth=60.0)


# ==================================================================== stage
def look_at(ob, target):
    ob.rotation_euler = (Vector(target) - ob.location).to_track_quat('-Z', 'Y').to_euler()


def build_stage(scene):
    st = bpy.data.collections.new(PFX + 'Stage')
    scene.collection.children.link(st)
    cam = bpy.data.objects.new(PFX + 'Camera', bpy.data.cameras.new(PFX + 'Camera'))
    st.objects.link(cam)
    cam.location = (-0.62, -0.98, 0.66)
    cam.data.lens = 50
    cam.data.clip_start = 0.01
    look_at(cam, (0.0, 0.0, 0.09))
    scene.camera = cam
    for name, loc, size, energy in (('Key', (-0.9, -1.2, 1.4), 1.0, 26.0),
                                    ('Fill', (1.3, -0.9, 0.7), 1.3, 10.0),
                                    ('Rim', (0.5, 1.3, 1.1), 1.0, 18.0)):
        li = bpy.data.lights.new(PFX + name, 'AREA')
        li.size = size
        li.energy = energy
        ob = bpy.data.objects.new(PFX + name, li)
        st.objects.link(ob)
        ob.location = loc
        look_at(ob, (0.0, 0.0, 0.1))
    world = scene.world or bpy.data.worlds.new(PFX + 'World')
    scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld')
    bg = nt.nodes.new('ShaderNodeBackground')
    bg.inputs['Strength'].default_value = 0.3
    nt.links.new(bg.outputs[0], out.inputs[0])
    try:
        hdr = bpy.utils.system_resource('DATAFILES', path='studiolights/world/studio.exr')
        env = nt.nodes.new('ShaderNodeTexEnvironment')
        env.image = bpy.data.images.load(hdr, check_existing=True)
        nt.links.new(env.outputs[0], bg.inputs['Color'])
    except Exception:
        bg.inputs['Color'].default_value = (0.5, 0.5, 0.5, 1.0)
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 128
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 1600, 1200
    return st


# ==================================================================== main
def reset(scene):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    for blk in (bpy.data.meshes, bpy.data.materials, bpy.data.curves, bpy.data.cameras, bpy.data.lights,
                bpy.data.fonts, bpy.data.images):
        for b in list(blk):
            try:
                blk.remove(b)
            except Exception:
                pass
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.length_unit = 'MILLIMETERS'


def main():
    scene = bpy.context.scene
    reset(scene)
    os.makedirs(TEX, exist_ok=True)
    img, pimg = build_atlas()
    M = make_materials(img, pimg)
    coll = bpy.data.collections.new(PFX + 'Model')
    scene.collection.children.link(coll)
    root = bpy.data.objects.new(PFX + 'Root', None)
    coll.objects.link(root)
    root.empty_display_size = 0.1

    build_base(M, coll, root)
    build_cover(M, coll, root)
    build_fascia(M, coll, root)
    build_right_plate(M, coll, root)
    build_keyboard(M, coll, root)
    build_lid(M, coll, root)
    build_paper(M, coll, root)
    build_interior(M, coll, root)
    build_punch(M, coll, root)
    build_reader(M, coll, root)
    build_chad_box(M, coll, root)
    build_tape(M, coll, root)
    build_stand(M, coll, root)
    build_stage(scene)
    for blk in (bpy.data.fonts, bpy.data.materials, bpy.data.meshes):
        for b in list(blk):
            if b.users == 0:
                blk.remove(b)
    bpy.context.view_layer.update()
    tris, out = 0, {}
    mn, mx = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    skip = (PFX + 'ChadBox', PFX + 'Tape', PFX + 'PaperRoll', PFX + 'PaperRollCradle', PFX + 'Paper', PFX + 'Stand', PFX + 'StandFeet')
    for o in coll.objects:
        if o.type == 'MESH':
            n = sum(len(p.vertices) - 2 for p in o.data.polygons)
            tris += n
            out[o.name] = n
            if o.name in skip:
                continue
            for v in o.data.vertices:
                w = o.matrix_world @ v.co
                mn, mx = Vector(map(min, mn, w)), Vector(map(max, mx, w))
    img.filepath = '//textures/' + os.path.basename(ATLAS_PATH)
    pimg.filepath = '//textures/' + os.path.basename(PAPER_PATH)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)
    return {'tris': tris, 'objects': len(out),
            'size_in (no roll, tape, chad box)': tuple(round((mx[i] - mn[i]) * 1000 / IN, 2) for i in range(3)),
            'min_in': tuple(round(mn[i] * 1000 / IN, 2) for i in range(3)),
            'heaviest': sorted(out.items(), key=lambda kv: -kv[1])[:8]}


RESULT = main()
print('RESULT', RESULT)
