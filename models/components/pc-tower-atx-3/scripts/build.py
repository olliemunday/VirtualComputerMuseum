"""Build pc-tower-atx-3.blend: a generic ATX mid tower of the early Windows XP years (about 2002-2004), for the
PC Builder. Black steel shell, silver bezel with a bowed lower door, a glossy blue swoosh, blue power light,
front USB and audio ports, side panel CPU vent.

Run:  blender -b --python scripts/build.py        (from models/components/pc-tower-atx-3; rebuilds the .blend from nothing)

Frame (same as pc-tower-3): metres, Z up, front = -Y, origin at the bottom centre of the chassis. All numbers below in mm.
  Chassis 194 x 430 x 420 (x -97..97, y -205..225, z 0..420); panels 1 mm outside it; bezel y -233..-205.
  The board hangs on the right wall (x = +96), parts facing -X; the left side panel comes off.

Mounts (empties, a part's root goes there with an identity transform; names as in src/pc-build/catalog.json):
  Mount_Board        board frame of models/components/asus-tx97-xe (origin = PCB centre, +x up the case, +y to the rear, +z off
                     the tray): (88.2, 115.5, 174), -90 deg about Y. Rear PCB edge at y = 221.5 for a 212 mm deep board;
                     a board of another depth d needs y = 221.5 - d/2.
  Mount_Bay525_1/2   two 5.25" bays (CD), top first. x = bay centre, z = bay floor, y = cover front + 74 (pc-tower-3 rule).
  Mount_Bay35_1/2    two external 3.5" bays (floppy), same rule (floppy-drive-1 fits flush).
  Mount_BayHDD_1..3  three internal 3.5" hard disk bays under the floppy bays; z = bay floor, y = drive depth centre.
Rear openings: 'Expansion slot N - bracket' / '- bracket screw tab' / '- bracket screw', N = 1 (top, by the I/O) .. 7,
  0.8" pitch; opening centre = TX97 ISA slot centre + 8 = PCI slot centre - 7 (PCI4 / ISA1 share opening 4).
'ATX I/O shield' is cut for the TX97-XE ports (PS/2, USB, serial / parallel); hide it for a board with its own.
Cover: 'Left side panel', screws 'Case Screw - Left Upper' / 'Case Screw - Left Lower'.
"""
import bpy, bmesh, math, os
from mathutils import Matrix, Vector, Quaternion

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, 'pc-tower-atx-3.blend')
MM = 0.001

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1.0

# ---------------------------------------------------------------- materials
MATS = {}


def mat(name, col, metal=0.0, rough=0.5, emit=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (*col, 1.0)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1.0)
        b.inputs['Emission Strength'].default_value = 0.0
    m.diffuse_color = (*col, 1.0)
    MATS[name] = m
    return name


PAINT = mat('Case - Black Powder-Coated Steel', (0.02, 0.02, 0.022), 0.0, 0.55)
ABS = mat('Case - Silver Painted ABS Plastic', (0.70, 0.72, 0.74), 0.55, 0.36)
ABS_DARK = mat('Case - Gloss Black ABS Accent', (0.012, 0.012, 0.014), 0.0, 0.12)
AQUA = mat('Accent - Glossy Aqua Blue Plastic', (0.03, 0.30, 0.80), 0.0, 0.08, emit=(0.1, 0.5, 1.0))
CHROME = mat('Buttons - Chrome Plated Plastic', (0.86, 0.87, 0.88), 1.0, 0.08)
USB_W = mat('Connector - White Plastic', (0.85, 0.85, 0.82), 0.0, 0.5)
JACK_G = mat('Connector - Lime Green Audio Jack', (0.35, 0.65, 0.20), 0.0, 0.45)
JACK_P = mat('Connector - Pink Audio Jack', (0.85, 0.45, 0.55), 0.0, 0.45)
STEEL = mat('Chassis - Galvanised Steel', (0.62, 0.64, 0.66), 1.0, 0.42)
ZINC = mat('Rear - Zinc-Plated Steel', (0.70, 0.71, 0.72), 1.0, 0.35)
BRACKET = mat('Rear - Slot Bracket Bright Zinc', (0.80, 0.81, 0.82), 1.0, 0.28)
FASTENER = mat('Fasteners - Silver Zinc-Plated Steel', (0.78, 0.78, 0.76), 1.0, 0.3)
BRASS = mat('Chassis - Brass Standoffs', (0.8, 0.6, 0.25), 1.0, 0.35)
BLACK = mat('Connector - Black Plastic', (0.025, 0.025, 0.025), 0.0, 0.45)
FAN = mat('Fan - Black Plastic', (0.02, 0.02, 0.02), 0.0, 0.5)
SHADOW = mat('Interior - Shadow Black', (0.004, 0.004, 0.004), 0.0, 0.9)
RUBBER = mat('Feet - Black Rubber', (0.015, 0.015, 0.015), 0.0, 0.85)
BUTTON = mat('Buttons - Silver Plastic', (0.78, 0.79, 0.80), 0.6, 0.25)
RED = mat('PSU - Red Voltage Selector', (0.55, 0.03, 0.02), 0.0, 0.5)
NICKEL = mat('Connector - Nickel Shell', (0.75, 0.74, 0.70), 1.0, 0.3)
LENS_G = mat('Indicators - Blue Lens', (0.05, 0.25, 0.75), 0.0, 0.15, emit=(0.1, 0.45, 1.0))
LENS_A = mat('Indicators - Red Lens', (0.55, 0.05, 0.04), 0.0, 0.15, emit=(1.0, 0.1, 0.05))

# ---------------------------------------------------------------- collections
ROOT = bpy.data.collections.new('ATX Case')
scene.collection.children.link(ROOT)


def coll(name):
    c = bpy.data.collections.new(name)
    ROOT.children.link(c)
    return c


C_CHASSIS = coll('01 Chassis')
C_BEZEL = coll('02 Front Bezel and Bays')
C_FEET = coll('03 Rubber Feet')
C_SCREWS = coll('04 Case Screws')
C_LEDS = coll('05 Indicator LEDs')
C_REAR = coll('08 Rear Panel, PSU and I-O')
C_INNER = coll('09 Internal Chassis')
C_MOUNTS = coll('10 Mounts')


# ---------------------------------------------------------------- mesh builder (mm in, metres out)
def ax(axis, u, v, t):
    """(u, v) in the plane, t along `axis`. x: (t,u,v) u=y v=z; y: (u,t,v) u=x v=z; z: (u,v,t)."""
    return (t, u, v) if axis == 'x' else (u, t, v) if axis == 'y' else (u, v, t)


class B:
    def __init__(s):
        s.bm = bmesh.new()
        s.vc = {}
        s.mats = []

    def v(s, p):
        k = (round(p[0], 3), round(p[1], 3), round(p[2], 3))
        if k not in s.vc:
            s.vc[k] = s.bm.verts.new(k)
        return s.vc[k]

    def f(s, pts, m):
        vs = []
        for p in pts:
            v = s.v(p)
            if v not in vs:
                vs.append(v)
        if len(vs) < 3:
            return
        try:
            face = s.bm.faces.new(vs)
        except ValueError:
            return
        if m not in s.mats:
            s.mats.append(m)
        face.material_index = s.mats.index(m)

    def box(s, x0, x1, y0, y1, z0, z1, m):
        p = lambda x, y, z: (x, y, z)
        s.f([p(x0, y0, z0), p(x1, y0, z0), p(x1, y1, z0), p(x0, y1, z0)], m)
        s.f([p(x0, y0, z1), p(x1, y0, z1), p(x1, y1, z1), p(x0, y1, z1)], m)
        s.f([p(x0, y0, z0), p(x1, y0, z0), p(x1, y0, z1), p(x0, y0, z1)], m)
        s.f([p(x0, y1, z0), p(x1, y1, z0), p(x1, y1, z1), p(x0, y1, z1)], m)
        s.f([p(x0, y0, z0), p(x0, y1, z0), p(x0, y1, z1), p(x0, y0, z1)], m)
        s.f([p(x1, y0, z0), p(x1, y1, z0), p(x1, y1, z1), p(x1, y0, z1)], m)
        return s

    def _c(s, axis, c, r, a, t):
        u, v = r * math.cos(a), r * math.sin(a)
        o = ax(axis, u, v, t)
        return (c[0] + o[0], c[1] + o[1], c[2] + o[2])

    def cyl(s, axis, c, r, length, n, m, r2=None, cap_m=None):
        """Cylinder centred on c, along `axis`; r at the -t end, r2 (default r) at the +t end."""
        r2 = r if r2 is None else r2
        h = length / 2
        an = [2 * math.pi * i / n + math.pi / n for i in range(n)]
        lo = [s._c(axis, c, r, a, -h) for a in an]
        hi = [s._c(axis, c, r2, a, h) for a in an]
        s.f(lo, cap_m or m)
        s.f(hi, cap_m or m)
        for i in range(n):
            j = (i + 1) % n
            s.f([lo[i], lo[j], hi[j], hi[i]], m)
        return s

    def ring(s, axis, c, r_in, r_out, length, n, m, square=False):
        """Annulus prism; square=True gives a square outer edge of half-side r_out (a fan frame)."""
        h = length / 2
        an = [2 * math.pi * i / n for i in range(n)]

        def ro(a):
            return r_out / max(abs(math.cos(a)), abs(math.sin(a))) if square else r_out
        for i in range(n):
            a, b = an[i], an[(i + 1) % n]
            il, ih = [s._c(axis, c, r_in, a, -h), s._c(axis, c, r_in, b, -h)], [s._c(axis, c, r_in, a, h), s._c(axis, c, r_in, b, h)]
            ol, oh = [s._c(axis, c, ro(a), a, -h), s._c(axis, c, ro(b), b, -h)], [s._c(axis, c, ro(a), a, h), s._c(axis, c, ro(b), b, h)]
            s.f([il[0], il[1], ol[1], ol[0]], m)
            s.f([ih[0], ih[1], oh[1], oh[0]], m)
            s.f([il[0], il[1], ih[1], ih[0]], m)
            s.f([ol[0], ol[1], oh[1], oh[0]], m)
        return s

    def plate(s, axis, t0, t1, rect, holes, m):
        """Flat plate t0..t1 thick over rect (u0,u1,v0,v1) with rectangular holes [(u0,u1,v0,v1)]: one closed skin."""
        u0, u1, v0, v1 = rect
        cl = lambda x, a, b: min(max(x, a), b)
        us = sorted({u0, u1} | {cl(h[i], u0, u1) for h in holes for i in (0, 1)})
        vs = sorted({v0, v1} | {cl(h[i], v0, v1) for h in holes for i in (2, 3)})

        def solid(i, j):
            if i < 0 or j < 0 or i >= len(us) - 1 or j >= len(vs) - 1:
                return False
            cu, cv = (us[i] + us[i + 1]) / 2, (vs[j] + vs[j + 1]) / 2
            return not any(h[0] < cu < h[1] and h[2] < cv < h[3] for h in holes)
        for i in range(len(us) - 1):
            for j in range(len(vs) - 1):
                if not solid(i, j):
                    continue
                a, b, c, d = us[i], us[i + 1], vs[j], vs[j + 1]
                for t in (t0, t1):
                    s.f([ax(axis, a, c, t), ax(axis, b, c, t), ax(axis, b, d, t), ax(axis, a, d, t)], m)
                for (di, dj, e) in ((-1, 0, [(a, c), (a, d)]), (1, 0, [(b, c), (b, d)]), (0, -1, [(a, c), (b, c)]), (0, 1, [(a, d), (b, d)])):
                    if not solid(i + di, j + dj):
                        s.f([ax(axis, *e[0], t0), ax(axis, *e[1], t0), ax(axis, *e[1], t1), ax(axis, *e[0], t1)], m)
        return s

    def done(s, name, c, bevel=0.0, smooth=False, dissolve=True):
        bm = s.bm
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        if dissolve:
            bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(0.5), verts=bm.verts[:], edges=bm.edges[:], delimit={'MATERIAL'})
        lo = Vector((min(v.co[i] for v in bm.verts) for i in range(3)))
        hi = Vector((max(v.co[i] for v in bm.verts) for i in range(3)))
        ctr = (lo + hi) / 2
        bmesh.ops.translate(bm, verts=bm.verts[:], vec=-ctr)
        bmesh.ops.scale(bm, verts=bm.verts[:], vec=(MM, MM, MM))
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        for m in s.mats:
            me.materials.append(MATS[m])
        o = bpy.data.objects.new(name, me)
        o.location = ctr * MM
        c.objects.link(o)
        if smooth:
            for p in me.polygons:
                p.use_smooth = True
            if hasattr(me, 'set_sharp_from_angle'):
                me.set_sharp_from_angle(angle=math.radians(35))
        if bevel:
            b = o.modifiers.new('Bevel', 'BEVEL')
            b.width, b.segments, b.limit_method, b.angle_limit = bevel * MM, 2, 'ANGLE', math.radians(40)
            b.harden_normals = True
            for p in me.polygons:
                p.use_smooth = True
        return o


def box(name, c, x0, x1, y0, y1, z0, z1, m, **kw):
    return B().box(x0, x1, y0, y1, z0, z1, m).done(name, c, **kw)


def screw(name, c, axis, pos, m=FASTENER, r=3.4, head=2.6, sign=1):
    """Hex-head screw: head centred `head/2` out from pos along sign*axis, short shank going in. Origin on its axis."""
    b = B()
    o = ax(axis, 0, 0, sign * head / 2)
    b.cyl(axis, (pos[0] + o[0], pos[1] + o[1], pos[2] + o[2]), r, head, 6, m)
    o = ax(axis, 0, 0, -sign * 3)
    b.cyl(axis, (pos[0] + o[0], pos[1] + o[1], pos[2] + o[2]), 1.6, 6, 8, m)
    return b.done(name, c, dissolve=False)


def fan(name_prefix, c, centre, depth, size=80):
    """An axial fan with its axis along Y: square frame, hub, 7 blades."""
    cx, cy, cz = centre
    B().ring('y', centre, size / 2 - 3, size / 2, depth, 32, FAN, square=True).done(f'{name_prefix} - frame', c, dissolve=False)
    b = B()
    b.cyl('y', centre, 13, depth * 0.6, 20, FAN)
    for k in range(7):
        a0 = 2 * math.pi * k / 7
        a1 = a0 + 0.62
        t = depth * 0.22
        b.f([b._c('y', centre, 13, a0, -t), b._c('y', centre, size / 2 - 5, a0 + 0.1, -t),
             b._c('y', centre, size / 2 - 5, a1 + 0.1, t), b._c('y', centre, 13, a1, t)], FAN)
    b.done(f'{name_prefix} - hub and blades', c, dissolve=False)


def vent_rows(cx, cz, r, pitch=6.6, slot=4.2):
    """Horizontal slots filling a circle: [(x0,x1,z0,z1)] for a plate normal to Y."""
    out = []
    n = int(r // pitch)
    for k in range(-n, n + 1):
        dz = k * pitch
        half = math.sqrt(max(r * r - dz * dz, 0)) - 2
        if half > 4:
            out.append((cx - half, cx + half, cz + dz - slot / 2, cz + dz + slot / 2))
    return out


def empty(name, pos, quat=None, size=20):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type, e.empty_display_size = 'ARROWS', size * MM
    e.location = Vector(pos) * MM
    if quat is not None:
        e.rotation_mode = 'QUATERNION'
        e.rotation_quaternion = Quaternion(quat)
    C_MOUNTS.objects.link(e)
    return e


# ---------------------------------------------------------------- dimensions
W = 97.0                      # chassis half width
YF, YR = -205.0, 225.0        # chassis front / rear outer faces
H = 420.0                     # chassis height
BZ = -233.0                   # bezel front face
COVER_Y = -231.0              # front face of the bay blank covers (and of a fitted drive)
XB = 88.2                     # board plane (PCB centre) on the right wall
BOARD_C = (XB, 115.5, 174.0)  # Mount_Board; rear PCB edge y = 221.5
PITCH = 20.32
SLOT_Z = [BOARD_C[2] - 17.7 - n * PITCH for n in range(7)]          # opening centres, 1..7
BAY525 = [(370.0, 412.0), (328.0, 370.0)]                            # z floor / top, bay 1 (top) and 2
BAY35 = [(296.0, 321.4), (270.6, 296.0)]
HDD_Z = [232.0, 198.0, 164.0]                                        # bay floors
PSU = (-75.0, 75.0, 84.0, 223.4, 333.0, 419.0)

# ---------------------------------------------------------------- 01 chassis: steel box, painted panels
box('Chassis - bottom panel', C_CHASSIS, -W, W, YF, YR, 0, 1, STEEL)
box('Chassis - right wall and motherboard tray', C_CHASSIS, W - 1, W, YF + 1, YR - 1, 1, H, STEEL)
box('Chassis - top left rail', C_CHASSIS, -W, -W + 14, YF + 1, YR - 1, H - 1.2, H, STEEL)
box('Chassis - top left rail lip', C_CHASSIS, -W, -W + 1.2, YF + 1, YR - 1, H - 12, H - 1.2, STEEL)
box('Chassis - bottom left rail lip', C_CHASSIS, -W, -W + 1.2, YF + 1, YR - 1, 1, 12, STEEL)
b = B()                                                # every panel is its own part with a rear lip
b.box(-W - 1, W + 1, YF, YR, H, H + 1, PAINT)
b.box(-W + 8, W - 6, YR, YR + 1, H - 6, H + 1, PAINT)
b.done('Top panel', C_CHASSIS, bevel=0.4)
b = B()
b.box(W, W + 1, YF, YR, 0, H, PAINT)
b.box(W - 6, W + 1, YR, YR + 1, 0, H, PAINT)
b.done('Right side panel', C_CHASSIS, bevel=0.4)
b = B()                                                # the removable cover: CPU vent (side duct era), rear screw flange
b.plate('x', -W - 1, -W, (YF, YR, 0, H), vent_rows(95, 262, 42), PAINT)
b.box(-W - 1, -W + 8, YR, YR + 1, 0, H, PAINT)
b.done('Left side panel', C_CHASSIS, bevel=0.4)

# front steel panel: both external bay windows and an 80 mm intake pattern
front_holes = [(-74.5, 74.5, BAY525[1][0] - 0.5, BAY525[0][1] + 0.5), (-51.5, 51.5, BAY35[1][0] - 0.6, BAY35[0][1] + 0.6)]
front_holes += vent_rows(0, 75, 37)
B().plate('y', YF, YF + 1, (-W, W, 0, H), front_holes, STEEL).done('Chassis - front panel with bay windows', C_CHASSIS)

# ---------------------------------------------------------------- 02 bezel, bay covers, buttons
# One bubbly moulding: a flat pocket round the bays, a fat rounded pillar each side, an arched hood over the top and
# a big dome for the lower door. surf(x, z) is its front skin; everything on the face rides on it.
XO, PL = 103.0, 76.0                  # bezel half width; half width of the middle (bays, door) between the pillars
DZ0, DZ1, DOME = 8.0, 214.0, 28.0     # lower door dome: z span and how far it bulges
ZT0, NA = 414.0, 6                    # the hood starts here; rows in its arc
bezel_holes = [(-74.5, 74.5, BAY525[1][0] - 0.4, BAY525[0][1] + 0.4), (-51.3, 51.3, BAY35[1][0] - 0.4, BAY35[0][1] + 0.4)]


def dome(z):
    return math.sin(math.pi * (z - DZ0) / (DZ1 - DZ0)) ** 0.7 if DZ0 < z < DZ1 else 0.0


def surf(x, z):
    """y of the bezel skin (below the hood)."""
    a = abs(x)
    if a <= PL:
        return BZ - DOME * (1 - (a / PL) ** 2) ** 0.8 * dome(z)
    t = (a - PL) / (XO - PL)                                    # pillar: swells forward, then rolls back to the chassis
    return BZ - 12.0 * math.sin(math.pi * t) + (YF - BZ) * t ** 3


def ztop(x):
    return H + 4.0 + 18.0 * (1 - (x / XO) ** 2)                 # arched crown, highest in the middle


def span(a, b, n):
    return [a + (b - a) * i / n for i in range(n + 1)]


gx = sorted({round(v, 3) for v in span(-XO, -PL, 8) + span(-PL, PL, 24) + span(PL, XO, 8) + [-74.5, 74.5, -51.3, 51.3]})
gz = sorted({round(v, 3) for v in [0.0, DZ0 + 2, DZ0 + 5, DZ1 - 5, DZ1 - 2] + span(DZ0, DZ1, 22)
             + [222, 240, 258, 270.2, 296, 321.8, 327.6, 370, 412.4, ZT0]})
NJ = len(gz) + NA


def pt(i, j):
    x = gx[i]
    if j < len(gz):
        return (x, surf(x, gz[j]), gz[j])
    w = (j - len(gz) + 1) / NA * math.pi / 2                    # hood: a quarter ellipse back to the chassis face
    y0 = surf(x, ZT0)
    return (x, y0 + (YF - y0) * (1 - math.cos(w)), ZT0 + (ztop(x) - ZT0) * math.sin(w))


def solid(i, j):
    if i < 0 or j < 0 or i >= len(gx) - 1 or j >= NJ - 1:
        return False
    if j >= len(gz) - 1:
        return True
    cx, cz = (gx[i] + gx[i + 1]) / 2, (gz[j] + gz[j + 1]) / 2
    return not any(h[0] < cx < h[1] and h[2] < cz < h[3] for h in bezel_holes)


back = lambda p: (p[0], YF, p[2])
b = B()
for i in range(len(gx) - 1):
    for j in range(NJ - 1):
        if not solid(i, j):
            continue
        q = [pt(i, j), pt(i + 1, j), pt(i + 1, j + 1), pt(i, j + 1)]
        b.f(q, ABS)
        b.f([back(p) for p in q], ABS)
        for di, dj, e in ((-1, 0, (q[0], q[3])), (1, 0, (q[1], q[2])), (0, -1, (q[0], q[1])), (0, 1, (q[3], q[2]))):
            if not solid(i + di, j + dj):                       # bay window walls, underside
                b.f([e[0], e[1], back(e[1]), back(e[0])], ABS)
b.done('Front bezel', C_BEZEL, dissolve=False, smooth=True)
for n, (z0, z1) in enumerate(BAY525, 1):
    box(f'5.25 Bay {n} blank cover', C_BEZEL, -74, 74, COVER_Y, COVER_Y + 4, z0 + 0.3, z1 - 0.3, ABS, bevel=0.8)
for n, (z0, z1) in enumerate(BAY35, 1):
    box(f'3.5 Bay {n} blank cover', C_BEZEL, -50.8, 50.8, COVER_Y, COVER_Y + 4, z0 + 0.3, z1 - 0.3, ABS, bevel=0.8)

# intake: a honeycomb of round bubbles low on the door
b = B()
for z, n in ((28.0, 6), (41.0, 7), (54.0, 6), (67.0, 7)):
    for k in range(n):
        x = (k - (n - 1) / 2) * 13.0
        rim = [(x + 4.4 * math.cos(a), z + 4.4 * math.sin(a)) for a in span(0, 2 * math.pi, 12)[:-1]]
        rim = [(u, surf(u, v) - 0.4, v) for u, v in rim]
        for m in range(12):
            b.f([(x, surf(x, z) - 0.4, z), rim[m], rim[(m + 1) % 12]], SHADOW)
b.done('Front intake - bubble holes', C_BEZEL, dissolve=False)

# the swoosh: a raised blue band sweeping up across the dome from the left, thinning as it climbs
sw = lambda x: (x + PL) / (2 * PL)
sw_mid = lambda x: 102 + 72 * sw(x) ** 1.8
sw_half = lambda x: 11.0 - 8.0 * sw(x)
b = B()
sx = span(-PL + 4, PL - 4, 24)
for i in range(len(sx) - 1):
    a, c2 = sx[i], sx[i + 1]
    za0, za1, zc0, zc1 = sw_mid(a) - sw_half(a), sw_mid(a) + sw_half(a), sw_mid(c2) - sw_half(c2), sw_mid(c2) + sw_half(c2)
    p = lambda x, z, d: (x, surf(x, z) + d, z)
    b.f([p(a, za0, -1.2), p(c2, zc0, -1.2), p(c2, zc1, -1.2), p(a, za1, -1.2)], AQUA)
    b.f([p(a, za0, -1.2), p(c2, zc0, -1.2), p(c2, zc0, 0.3), p(a, za0, 0.3)], AQUA)
    b.f([p(a, za1, -1.2), p(c2, zc1, -1.2), p(c2, zc1, 0.3), p(a, za1, 0.3)], AQUA)
for x in (sx[0], sx[-1]):
    z0, z1 = sw_mid(x) - sw_half(x), sw_mid(x) + sw_half(x)
    b.f([(x, surf(x, z0) - 1.2, z0), (x, surf(x, z0) + 0.3, z0), (x, surf(x, z1) + 0.3, z1), (x, surf(x, z1) - 1.2, z1)], AQUA)
b.done('Front accent - blue swoosh', C_BEZEL, dissolve=False, smooth=True)

# control pod between the door and the floppy bays: a gloss black pill, ports left, lights middle, buttons right
CZ, PR, PXC = 242.0, 17.0, 57.0
pill = [(PXC + PR * math.cos(a), CZ + PR * math.sin(a)) for a in span(-math.pi / 2, math.pi / 2, 14)]
pill += [(-PXC + PR * math.cos(a), CZ + PR * math.sin(a)) for a in span(math.pi / 2, 3 * math.pi / 2, 14)]
b = B()
b.f([(x, BZ - 0.8, z) for x, z in pill], ABS_DARK)
for m in range(len(pill)):
    (x0, z0), (x1, z1) = pill[m], pill[(m + 1) % len(pill)]
    b.f([(x0, BZ - 0.8, z0), (x1, BZ - 0.8, z1), (x1, BZ + 0.2, z1), (x0, BZ + 0.2, z0)], ABS_DARK)
b.done('Control pod - gloss black pill', C_BEZEL, dissolve=False)
B().ring('y', (PXC, BZ - 1.2, CZ), 12.2, 15.0, 1.6, 32, AQUA).done('Power button - blue light ring', C_LEDS, dissolve=False, smooth=True)
B().cyl('y', (PXC, BZ - 2.1, CZ), 11.6, 5.0, 32, CHROME).done('Power button', C_BEZEL, bevel=0.8, dissolve=False)
B().cyl('y', (30, BZ - 1.4, CZ), 4.2, 3.0, 20, BUTTON).done('Reset button', C_BEZEL, bevel=0.4, dissolve=False)
for n, x0 in enumerate((-64.0, -47.0), 1):              # two USB-A sockets: nickel shell, dark mouth, white tongue
    b = B()
    b.box(x0, x0 + 14.0, BZ - 1.2, BZ, CZ - 3.6, CZ + 3.6, NICKEL)
    b.box(x0 + 0.8, x0 + 13.2, BZ - 1.3, BZ - 1.2, CZ - 2.8, CZ + 2.8, SHADOW)
    b.box(x0 + 1.4, x0 + 12.6, BZ - 1.4, BZ - 1.3, CZ + 0.2, CZ + 2.0, USB_W)
    b.done(f'Front USB port {n}', C_BEZEL, dissolve=False)
for nm, x, m in (('Front headphone jack', -22.0, JACK_G), ('Front microphone jack', -11.0, JACK_P)):
    b = B()
    b.ring('y', (x, BZ - 1.2, CZ), 1.8, 3.6, 1.6, 20, m)
    b.cyl('y', (x, BZ - 0.9, CZ), 1.8, 0.2, 12, SHADOW)
    b.done(nm, C_BEZEL, dissolve=False, smooth=True)
B().cyl('y', (12, BZ - 1.2, CZ), 2.6, 2.4, 16, LENS_G).done('Power LED - lens', C_LEDS, dissolve=False, smooth=True)
B().cyl('y', (1, BZ - 1.2, CZ), 2.6, 2.4, 16, LENS_A).done('Disk Activity LED - lens', C_LEDS, dissolve=False, smooth=True)

# ---------------------------------------------------------------- 03 feet
for nm, x, y in (('Front Left', -75, -180), ('Front Right', 75, -180), ('Rear Left', -75, 200), ('Rear Right', 75, 200)):
    B().cyl('z', (x, y, -2.5), 11, 7, 24, RUBBER, r2=12).done(f'Rubber Foot - {nm}', C_FEET, dissolve=False, smooth=True)

# ---------------------------------------------------------------- 04 cover screws (rear, along Y)
screw('Case Screw - Left Upper', C_SCREWS, 'y', (-W + 3.5, YR + 1, 330), r=4.2, head=3.2)
screw('Case Screw - Left Lower', C_SCREWS, 'y', (-W + 3.5, YR + 1, 90), r=4.2, head=3.2)

# ---------------------------------------------------------------- 08 rear panel, PSU, I/O, slots
IO_X = (XB - 42.5, XB + 2.0)                                   # ATX I/O aperture 158.75 x 44.45
IO_Z = (BOARD_C[2] - 4.4, BOARD_C[2] + 154.4)
SLOT_X = (XB - 104.0, XB - 3.0)
RFAN = (-30.0, 211.5, 262.0)
rear_holes = [(-70, 70, 338, 414), (IO_X[0], IO_X[1], IO_Z[0], IO_Z[1])]
rear_holes += [(SLOT_X[0], SLOT_X[1], z - 6.3, z + 6.3) for z in SLOT_Z]
rear_holes += vent_rows(RFAN[0], RFAN[2], 37)
B().plate('y', YR - 1, YR, (-W, W, 0, H), rear_holes, STEEL).done('Rear panel - stamped steel with cutouts', C_REAR)

# I/O shield, cut for the TX97-XE port blocks (board frame x = up the case, height off the PCB = toward -X)
bz = lambda bx: BOARD_C[2] + bx
io_holes = [(XB - 28.7, XB - 0.4, bz(134.3), bz(148.7)),       # PS/2 keyboard + mouse
            (XB - 16.9, XB - 0.4, bz(113.3), bz(127.7)),       # USB x2
            (XB - 31.9, XB - 0.4, bz(42.3), bz(105.7))]        # parallel over COM1 / COM2
B().plate('y', YR - 1.6, YR - 0.8, (IO_X[0] - 2, IO_X[1] + 2, IO_Z[0] - 2, IO_Z[1] + 2), io_holes, BRACKET).done('ATX I/O shield', C_REAR)

XE = XB - 107.2                                                # far end of a slot bracket
for n, z in enumerate(SLOT_Z, 1):
    box(f'Expansion slot {n} - bracket', C_REAR, XE - 1.2, XB - 1.2, YR - 2, YR - 1, z - 9.2, z + 9.2, BRACKET)
    box(f'Expansion slot {n} - bracket screw tab', C_REAR, XE - 1.2, XE, YR - 14, YR - 2, z - 9.2, z + 9.2, BRACKET)
    screw(f'Expansion slot {n} - bracket screw', C_REAR, 'x', (XE - 1.2, YR - 8, z), sign=-1)

# power supply (ATX PS/2 size 150 x 140 x 86), top rear
px0, px1, py0, py1, pz0, pz1 = PSU
b = B()
b.box(px0, px1, py0, py1, pz0, pz1, ZINC)
for k in range(9):                                             # intake slots on the inner (front) face
    b.box(-55, 55, py0 - 0.2, py0, pz0 + 12 + k * 7.5, pz0 + 16 + k * 7.5, SHADOW)
b.done('PSU - steel housing', C_REAR, dissolve=False)
PF = (-28.0, py1 + 0.1, 376.0)
B().cyl('y', PF, 37, 0.2, 40, SHADOW).done('PSU - fan opening shadow', C_REAR, dissolve=False)
b = B()
b.cyl('y', (PF[0], py1 - 4, PF[2]), 13, 6, 20, FAN)
for k in range(7):
    a0 = 2 * math.pi * k / 7
    b.f([b._c('y', (PF[0], py1 - 4, PF[2]), 13, a0, -2), b._c('y', (PF[0], py1 - 4, PF[2]), 34, a0 + 0.1, -2),
         b._c('y', (PF[0], py1 - 4, PF[2]), 34, a0 + 0.72, 2), b._c('y', (PF[0], py1 - 4, PF[2]), 13, a0 + 0.62, 2)], FAN)
b.done('PSU - fan hub and blades', C_REAR, dissolve=False)
b = B()                                                        # wire finger guard
for r in (9, 17, 25, 33, 39):
    b.ring('y', (PF[0], py1 + 1.0, PF[2]), r - 0.7, r + 0.7, 1.2, 40, NICKEL)
for a in (45, 135):
    ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
    for sgn in (-1, 1):
        p0 = (PF[0] + sgn * 9 * ca, PF[2] + sgn * 9 * sa)
        p1 = (PF[0] + sgn * 43 * ca, PF[2] + sgn * 43 * sa)
        nx, nz = -sa * 0.7, ca * 0.7
        b.f([(p0[0] - nx, py1 + 1.7, p0[1] - nz), (p0[0] + nx, py1 + 1.7, p0[1] + nz),
             (p1[0] + nx, py1 + 1.7, p1[1] + nz), (p1[0] - nx, py1 + 1.7, p1[1] - nz)], NICKEL)
b.done('PSU - fan wire guard', C_REAR, dissolve=False, smooth=True)
b = B()
b.box(34, 64, py1 - 12, py1 + 2.2, 344, 368, BLACK)            # IEC C14 inlet: body, recess, three pins
b.box(37, 61, py1 + 2.2, py1 + 2.3, 347, 365, SHADOW)
for x, z in ((43, 352.5), (55, 352.5), (49, 360)):
    b.box(x - 1, x + 1, py1 - 4, py1 + 1.6, z - 2.6, z + 2.6, NICKEL)
b.done('PSU - IEC C14 mains inlet', C_REAR, dissolve=False)
b = B()
b.box(38, 60, py1 - 2, py1 + 1.2, 374, 386, BLACK)
b.box(41, 50, py1 + 1.2, py1 + 2.6, 376.5, 383.5, RED)
b.done('PSU - 115/230 V selector switch', C_REAR, dissolve=False)
b = B()
b.box(40, 58, py1 - 2, py1 + 1.6, 392, 410, BLACK)
b.box(42.5, 55.5, py1 + 1.6, py1 + 3.4, 394.5, 407.5, BLACK)
b.done('PSU - mains rocker switch', C_REAR, dissolve=False)
for n, (x, z) in enumerate(((-72.5, 335.5), (72.5, 335.5), (-72.5, 409.0), (72.5, 409.0)), 1):
    screw(f'PSU Mounting Screw {n}', C_REAR, 'y', (x, YR, z))

# rear 80 mm exhaust fan, beside the I/O shield
fan('Rear exhaust fan', C_REAR, RFAN, 25)
for n, (dx, dz) in enumerate(((-35.7, -35.7), (35.7, -35.7), (-35.7, 35.7), (35.7, 35.7)), 1):
    screw(f'Rear fan screw {n}', C_REAR, 'y', (RFAN[0] + dx, YR, RFAN[2] + dz), r=2.8, head=1.8)

# ---------------------------------------------------------------- 09 internals: cages, shelf, ledge, standoffs
box('Chassis - PSU support shelf', C_INNER, 58, W - 1, py0, YR - 1, pz0 - 1.4, pz0, STEEL)
box('Chassis - expansion slot screw ledge', C_INNER, XE, XE + 1.2, YR - 15, YR - 2, SLOT_Z[6] - 13, SLOT_Z[0] + 13, STEEL)


def cage_wall(name, x0, x1, y0, y1, z0, z1, bays, sign):
    """A drive cage side: steel plate with two screw slots per bay, plus a rail ledge under each bay (toward the middle)."""
    holes = []
    for zf, zt in bays:
        zm = zf + min(10.0, (zt - zf) * 0.4)
        for yc in (y0 + 0.28 * (y1 - y0), y0 + 0.72 * (y1 - y0)):
            holes.append((yc - 14, yc + 14, zm - 1.8, zm + 1.8))
    b = B().plate('x', x0, x1, (y0, y1, z0, z1), holes, STEEL)
    xin = x0 if sign > 0 else x1
    for zf, _ in bays:
        if any(lo < zf and hi > zf - 1.01 for lo, hi in bays):
            continue                                            # the bay below reaches this floor: no room for a ledge
        b.box(min(xin, xin - sign * 3.5), max(xin, xin - sign * 3.5), y0 + 4, y1 - 4, zf - 1.0, zf, STEEL)
    return b.done(name, C_INNER, dissolve=True)


CY0 = YF + 1                                                    # cages start at the front panel
c525 = [(z0, z1) for z0, z1 in BAY525]
cage_wall('5.25" drive cage - left wall with rails', -76.2, -75.0, CY0, -40, 327, 415, c525, -1)
cage_wall('5.25" drive cage - right wall with rails', 75.0, 76.2, CY0, -40, 327, 415, c525, 1)
box('5.25" drive cage - floor plate', C_INNER, -76.2, 76.2, CY0, -40, 325.8, 327, STEEL)
box('5.25" drive cage - right wall brace', C_INNER, 76.2, W - 1, CY0, CY0 + 1.2, 327, 415, STEEL)
c35 = [(z0, z1) for z0, z1 in BAY35] + [(z, z + 25.4) for z in HDD_Z]
cage_wall('3.5" drive cage - left wall with rails', -52.6, -51.4, CY0, -56, 160, 325.8, c35, -1)
cage_wall('3.5" drive cage - right wall with rails', 51.4, 52.6, CY0, -56, 160, 325.8, c35, 1)
box('3.5" drive cage - floor plate', C_INNER, -52.6, 52.6, CY0, -56, 158.8, 160, STEEL)

# ATX standoffs: (mm down from the top PCB edge, mm in from the rear PCB edge)
b = B()
top, rear = BOARD_C[2] + 152.4, 221.5
for t, r in ((33.02, 6.35), (10.16, 130.81), (10.16, 237.49), (165.1, 6.35), (165.1, 130.81), (165.1, 237.49),
             (297.18, 6.35), (297.18, 130.81), (297.18, 237.49)):
    b.cyl('x', ((W - 1 + XB + 0.8) / 2, rear - r, top - t), 3.2, (W - 1) - (XB + 0.8), 6, BRASS)
b.done('Motherboard standoffs', C_INNER, dissolve=False)

# PC speaker on the front panel, and the front 80 mm fan position (frame only, no fan fitted)
b = B()
b.cyl('y', (-60, CY0 + 6, 150), 24, 12, 24, BLACK, r2=14)
b.cyl('y', (-60, CY0 + 15, 150), 13, 6, 20, ZINC)
b.done('PC speaker', C_INNER, dissolve=False, smooth=True)
B().ring('y', (0, CY0 + 2, 75), 38, 41, 4, 32, STEEL, square=True).done('Front fan mount - 80 mm frame', C_INNER, dissolve=False)

# ---------------------------------------------------------------- 10 mounts
empty('Mount_Board', BOARD_C, (0.707107, 0.0, -0.707107, 0.0), size=40)
for n, (z0, _) in enumerate(BAY525, 1):
    empty(f'Mount_Bay525_{n}', (0, COVER_Y + 74, z0))
for n, (z0, _) in enumerate(BAY35, 1):
    empty(f'Mount_Bay35_{n}', (0, COVER_Y + 74, z0))
for n, z in enumerate(HDD_Z, 1):
    empty(f'Mount_BayHDD_{n}', (0, -127, z))

bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)

# ---------------------------------------------------------------- report
tris = 0
for o in sorted(scene.objects, key=lambda o: o.name):
    if o.type == 'MESH':
        ps = [o.matrix_world @ Vector(c) for c in o.bound_box]
        bb = [round(min(p[i] for p in ps) * 1000, 1) for i in range(3)] + [round(max(p[i] for p in ps) * 1000, 1) for i in range(3)]
        tris += sum(len(p.vertices) - 2 for p in o.data.polygons)
        print('OBJ', o.name, '|', bb, '|', len(o.data.polygons))
    else:
        print('EMPTY', o.name, '|', [round(v * 1000, 1) for v in o.location])
print('TOTAL objects', len(scene.objects), 'tris', tris, '->', OUT)
