"""Nintendo GameCube, DOL-001 in Indigo (2001) - procedural build.

Run:  blender --background --factory-startup --python <ROOT>/scripts/build.py
Saves <ROOT>/nintendo-gamecube.blend and the decal sheets in <ROOT>/textures/src/.  No bake, no GLB (scripts/bake.py).

Sources (reference/REFERENCE.md): published size 150 x 161 x 110 mm; everything else measured off the Evan-Amos
photos in reference/photos/ with a camera fitted to the box corners (top face, faceplate and side wall of
Console-FR; rear from Console-BL and the flat rear photo; disc bay from Console-FL-Open).  The camera fit puts the
shell at 150 x 156 mm in plan: the bulged controller faceplate makes up the rest of the 161 mm depth.

Frame: metres, Z up, origin = bottom centre.  Front (controller ports) = -Y, player's right = +X.
Everything is parented to the 'GameCube Root' empty.  Nodes an app can drive:
    'GameCube Lid'           origin on the hinge line at the rear, hinge along X: turn about -X to open (about 60 deg)
    'GameCube Open Button', 'GameCube Power Button', 'GameCube Reset Button'   sink along -Z
    'GameCube Spindle'       origin on the motor axis
    'GameCube Power LED'     the crescent lens in front of the lid (own flat material, emission off)
Lettering, logos and labels are drawn here into planar decal sheets (colour + height in mm) that the procedural
materials project from above / front / rear / below; bake.py bakes them into the atlases.
"""
import bpy, bmesh, math, os
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BLEND = os.path.join(ROOT, 'nintendo-gamecube.blend')
SRC = os.path.join(ROOT, 'textures', 'src')
PFX = 'GameCube '
MM = 0.001
FONT_DIR = '/System/Library/Fonts/Supplemental/'
pi, sin, cos, rad = math.pi, math.sin, math.cos, math.radians

# ---------------------------------------------------------------- envelope (mm)
W2 = 75.0                       # half width
YF, YR = -78.0, 78.0            # shell front and rear (the faceplate bulges forward of YF)
ZT, ZB = 110.0, 1.5             # top; underside (the feet stand ZB proud)
RV, RT, RBT = 6.0, 3.0, 2.0     # vertical corner radius, top edge radius, bottom edge radius
ZS = 22.6                       # seam between upper and lower shell

# top face
LID_X, LID_YR = 58.0, 74.65                     # lid half width, rear edge
LID_FC, LID_FR = (0.0, 237.5), 300.0            # the front seam is an arc bowing forward: centre, radius (y = -62.5 at x = 0)
LID_T, LID_GAP, SEAM_GAP = 2.9, 0.25, 0.3       # lid thickness; lid / opening clearances either side of the nominal outline
PLATE_R = 40.0                                  # the round nameplate (as wide as a game disc)
BTN = {'Power': (-58.5, 40.7), 'Reset': (-58.5, -53.5), 'Open': (58.5, -53.5)}
BTN_R, WELL_R, NOTCH_R = 7.6, 8.1, 10.4         # button cap, its well, the lid's cut-out round it
HINGE = (0.0, 72.0, 105.0)
LED_X, LED_SAG = 16.0, 2.3                      # crescent lens in a bite out of the lid's front edge: half chord, depth

# disc bay (measured from two rectified photos, see README)
HC = (2.5, -8.5)                                # disc / spindle axis
DISH_R, HOLE_R, BRIDGE_R = 51.0, 45.0, 63.5     # dish round the disc, hole down to the drive, back of the rear bridge
EXT_U = (-35.0, 28.0)                           # the hole runs back to the bridge between these (relative to HC)
Z_LEDGE = ZT - 3.3                              # lid seat = the bay's general floor
Z_DISH, Z_PIT, Z_COVER = 101.8, 92.5, 96.0      # dish floor, bottom of the hole, top of the drive cover
Z_TABLE, Z_CAP = 100.3, 105.3                   # turntable (disc seat), top of the spindle cap
LATCH = (43.2, 46.8, -58.0, -52.8)              # lid latch slot in the front seat, beside Open: x0, x1, y0, y1
BOSS = (HC[0] + 48.0 * math.cos(math.radians(227.0)), HC[1] + 48.0 * math.sin(math.radians(227.0)))   # boss on the dish floor

# faceplate: a slice of a cylinder about X
FP_X, FP_Z0, FP_Z1 = 58.3, 24.7, 85.8
FP_YC, FP_ZC, FP_RAD = 20.25, 55.25, 103.75
PORT_X, PORT_Z = (-43.0, -14.3, 14.3, 43.0), 67.0
SLOT_X, SLOT_Z0, SLOT_Z1, SLOT_W = (-28.65, 28.65), 35.0, 41.5, 39.5

# side walls
VENT_Y, VENT_Z, VENT_P, VENT_H, VENT_N = 3.7, 60.8, 6.7, 2.55, 8      # grille centre, pitch, half hole, cells per side

# rear
Y_PANEL = 75.0                  # the rear panel sits this far back between the corner posts
POST_X = 66.0
CAV_X, CAV_Z0, CAV_Z1, CAV_Y = 58.4, 70.0, 97.0, 64.0    # handle bay; its roof carries the lid hinge
AV = (-51.0, 54.0, 17.7, 53.0)  # AV recess x0, x1, z0, z1
HANDLE_C, HANDLE_R, HANDLE_T, HANDLE_Z = (0.0, 27.2), 75.8, 5.0, (72.0, 100.0)


def fp_y(z):
    """Front surface of the faceplate at height z."""
    return FP_YC - math.sqrt(FP_RAD ** 2 - (z - FP_ZC) ** 2)


# ---------------------------------------------------------------- scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
coll = bpy.data.collections.new('GameCube')
scene.collection.children.link(coll)
ROOT_OB = bpy.data.objects.new(PFX + 'Root', None)
ROOT_OB.empty_display_size = 0.05
coll.objects.link(ROOT_OB)


def lin(hexcol):
    def f(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    h = hexcol.lstrip('#')
    return tuple(f(int(h[i:i + 2], 16)) for i in (0, 2, 4))


# ---------------------------------------------------------------- geometry helpers
def loft(bm, rings, close=True, cap0=True, cap1=True):
    vr = [[bm.verts.new(Vector(p) * MM) for p in r] for r in rings]
    n = len(vr[0])
    for a, b in zip(vr, vr[1:]):
        for i in range(n if close else n - 1):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap0:
        bm.faces.new(vr[0][::-1])
    if cap1:
        bm.faces.new(vr[-1])
    return vr


def fan(bm, ring_verts, apex):
    a = bm.verts.new(Vector(apex) * MM)
    n = len(ring_verts)
    for i in range(n):
        bm.faces.new((ring_verts[i], ring_verts[(i + 1) % n], a))


def box(bm, x0, x1, y0, y1, z0, z1):
    c = Vector(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)) * MM
    s = Matrix.Diagonal((abs(x1 - x0) * MM, abs(y1 - y0) * MM, abs(z1 - z0) * MM, 1))
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(c) @ s)


def cyl(bm, c, r, z0, z1, axis='Z', seg=32, r2=None):
    rot = {'Z': Matrix.Identity(4), 'X': Matrix.Rotation(pi / 2, 4, 'Y'), 'Y': Matrix.Rotation(-pi / 2, 4, 'X')}[axis]
    mid = {'Z': (c[0], c[1], (z0 + z1) / 2), 'Y': (c[0], (z0 + z1) / 2, c[1]), 'X': ((z0 + z1) / 2, c[0], c[1])}[axis]
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r * MM, radius2=(r if r2 is None else r2) * MM,
                          depth=abs(z1 - z0) * MM, matrix=Matrix.Translation(Vector(mid) * MM) @ rot)


def prism(bm, pts, z0, z1, plane='XY', at=0.0):
    """Closed prism of a 2D outline. plane XY: extruded z0..z1. plane XZ: outline in (x, z), extruded y0=z0..y1=z1."""
    if plane == 'XY':
        rings = [[(x, y, z0) for x, y in pts], [(x, y, z1) for x, y in pts]]
    elif plane == 'XZ':
        rings = [[(x, z0, z) for x, z in pts], [(x, z1, z) for x, z in pts]]
    else:   # YZ, extruded along x
        rings = [[(z0, y, z) for y, z in pts], [(z1, y, z) for y, z in pts]]
    loft(bm, rings)


def spline(pts, n):
    """Closed Catmull-Rom through pts, resampled to n points evenly along its length."""
    P = np.array(pts, float)
    m = len(P)
    out = []
    for i in range(m):
        p0, p1, p2, p3 = P[i - 1], P[i], P[(i + 1) % m], P[(i + 2) % m]
        for t in np.linspace(0, 1, 16, endpoint=False):
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out = np.array(out)
    seg = np.linalg.norm(np.roll(out, -1, 0) - out, axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    tt = np.linspace(0, s[-1], n, endpoint=False)
    cl = np.vstack([out, out[:1]])
    return np.stack([np.interp(tt, s, cl[:, 0]), np.interp(tt, s, cl[:, 1])], 1)


def mirror_x(half):
    """half: points with x >= 0 from the front centre round to the rear centre. Returns the closed CCW outline."""
    return list(half) + [(-x, y) for x, y in half[-2:0:-1]]


def offset(pts, d):
    """Offset a closed CCW outline outward by d."""
    P = np.array(pts, float)
    t = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    return P + d * np.stack([t[:, 1], -t[:, 0]], 1)


def ellipse(c, a, b, rot=0.0, n=40, p=2.0):
    """Superellipse outline (p=2: ellipse; larger: squarer), CCW."""
    out = []
    for i in range(n):
        th = 2 * pi * i / n
        ct, st = cos(th), sin(th)
        x = a * abs(ct) ** (2 / p) * (1 if ct >= 0 else -1)
        y = b * abs(st) ** (2 / p) * (1 if st >= 0 else -1)
        out.append((c[0] + x * cos(rot) - y * sin(rot), c[1] + x * sin(rot) + y * cos(rot)))
    return out


def almond(c, a, b, rot=0.0, n=40, e=0.8):
    """Lens outline with pointed-ish tips (e=0.5: ellipse, 1: parabolic lens), CCW."""
    out = []
    for i in range(n):
        th = 2 * pi * i / n
        x, y = a * cos(th), b * abs(sin(th)) ** (2 * e) * (1 if sin(th) >= 0 else -1)
        out.append((c[0] + x * cos(rot) - y * sin(rot), c[1] + x * sin(rot) + y * cos(rot)))
    return out


def round_poly(pts, r, n=5, min_turn=rad(15)):
    """Round the corners of a closed CCW polygon (only those turning more than min_turn)."""
    P = [np.array(p, float) for p in pts]
    out = []
    for i, p in enumerate(P):
        a, b = P[i - 1] - p, P[(i + 1) % len(P)] - p
        la, lb = np.linalg.norm(a), np.linalg.norm(b)
        ang = math.acos(max(-1.0, min(1.0, float(a @ b) / (la * lb))))
        if pi - ang < min_turn:
            out.append(tuple(p))
            continue
        t = min(r / math.tan(ang / 2), la * 0.45, lb * 0.45)
        p0, p1 = p + a / la * t, p + b / lb * t
        for k in range(n + 1):
            s = k / n
            out.append(tuple((1 - s) ** 2 * p0 + 2 * s * (1 - s) * p + s * s * p1))
    return out


def tagger(bm):
    """tag(i): give material slot i to every face made since the last call (creation order is not index order)."""
    seen = set(bm.faces)

    def tag(i):
        for f in bm.faces:
            if f not in seen:
                f.material_index = i
                seen.add(f)
    return tag


def finish(name, bm, mats, origin=None, sharp=38, atlas='body', bake=1):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(PFX + name)
    bm.to_mesh(me)
    bm.free()
    for m in mats if isinstance(mats, (list, tuple)) else [mats]:
        me.materials.append(m)
    ob = bpy.data.objects.new(PFX + name, me)
    coll.objects.link(ob)
    ob.parent = ROOT_OB
    ob['atlas'], ob['bake'], ob['sharp'] = atlas, bake, sharp
    if origin:
        me.transform(Matrix.Translation(-Vector(origin) * MM))
        ob.location = Vector(origin) * MM
    shade(ob)
    return ob


def shade(ob):
    me = ob.data
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=rad(ob['sharp']))
    me.update()


def boolean(ob, cut_bm, op='DIFFERENCE'):
    """Cut cut_bm out of ob.  New faces take the cutter faces' material slot (same slot list as ob)."""
    bmesh.ops.recalc_face_normals(cut_bm, faces=cut_bm.faces)
    cme = bpy.data.meshes.new('cut')
    cut_bm.to_mesh(cme)
    cut_bm.free()
    for m in ob.data.materials:
        cme.materials.append(m)
    cob = bpy.data.objects.new('cut', cme)
    coll.objects.link(cob)
    m = ob.modifiers.new('b', 'BOOLEAN')
    m.object, m.operation, m.solver = cob, op, 'EXACT'
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.remove(m)
    old, name = ob.data, ob.data.name
    ob.data = me
    bpy.data.meshes.remove(old)
    me.name = name
    bpy.data.objects.remove(cob)
    bpy.data.meshes.remove(cme)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-6)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    bm.to_mesh(me)
    bm.free()
    shade(ob)


def set_origin(ob, origin):
    ob.data.transform(Matrix.Translation(-Vector(origin) * MM))
    ob.location = Vector(origin) * MM


def absorb(ob, other):
    """Merge other's mesh into ob (both still at the root origin), keeping other's materials as extra slots."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    n, k = len(ob.data.materials), len(bm.faces)
    bm.from_mesh(other.data)
    bm.faces.ensure_lookup_table()
    for f in bm.faces[k:]:
        f.material_index += n
    for m in other.data.materials:
        ob.data.materials.append(m)
    bm.to_mesh(ob.data)
    bm.free()
    me = other.data
    bpy.data.objects.remove(other)
    bpy.data.meshes.remove(me)
    shade(ob)


def paint(bm, pred, idx=1):
    """Give material slot idx to the faces whose (centre in mm, normal) satisfy pred."""
    bm.normal_update()
    for f in bm.faces:
        if pred(f.calc_center_median() / MM, f.normal):
            f.material_index = idx


def ring_solid(bm, outer, inner, z0, z1):
    """Closed band between two outlines with the same point count (a frame / washer), z0..z1."""
    n = len(outer)
    V = lambda pts, z: [bm.verts.new(Vector((p[0], p[1], z)) * MM) for p in pts]
    o0, o1, i0, i1 = V(outer, z0), V(outer, z1), V(inner, z0), V(inner, z1)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((o0[i], o0[j], o1[j], o1[i]))
        bm.faces.new((i0[j], i0[i], i1[i], i1[j]))
        bm.faces.new((o1[i], o1[j], i1[j], i1[i]))
        bm.faces.new((o0[j], o0[i], i0[i], i0[j]))


def lathe(bm, c, prof, seg=48, axis='Z'):
    """Solid of revolution about a Z (c = x, y) or Y (c = x, z) axis.  prof: (r, h) from the base rim to the far end;
    r = 0 closes with a fan, the base is capped."""
    def pt(r, h, a):
        if axis == 'Z':
            return (c[0] + r * cos(a), c[1] + r * sin(a), h)
        return (c[0] + r * cos(a), h, c[1] + r * sin(a))
    rings = [[pt(r, h, 2 * pi * i / seg) for i in range(seg)] for r, h in prof if r > 0]
    vr = loft(bm, rings, cap0=True, cap1=prof[-1][0] > 0)
    if prof[-1][0] == 0:
        fan(bm, vr[-1], pt(0, prof[-1][1], 0))


def rr(x0, x1, y0, y1, r, n=6):
    return rrect(((x0 + x1) / 2, (y0 + y1) / 2), x1 - x0, y1 - y0, r, n=n)


def circ(c, r, n=48):
    return [(c[0] + r * cos(2 * pi * i / n), c[1] + r * sin(2 * pi * i / n)) for i in range(n)]


def arc(c, r, a0, a1, n):
    return [(c[0] + r * cos(rad(a0 + (a1 - a0) * i / n)), c[1] + r * sin(rad(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def off(pts, d):
    return [tuple(p) for p in offset(pts, d)]


# ---------------------------------------------------------------- decal sheets
class Sheet:
    """A planar decal sheet: colour (sRGB, straight alpha) and height (mm). Drawn in mm, u right, v up."""
    SS = 3

    def __init__(self, name, w, h, ppm, ox, oy):
        self.name, self.ppm, self.ox, self.oy = name, ppm, ox, oy
        self.w, self.h = w, h
        self.W, self.H = int(round(w * ppm)), int(round(h * ppm))
        self.col = np.zeros((self.H, self.W, 4), np.float32)
        self.hgt = np.zeros((self.H, self.W), np.float32)

    def cover(self, tris):
        """Coverage of a triangle list ((n,3,2), sheet mm) -> (r0, r1, c0, c1, cov) or None."""
        p = (np.asarray(tris, float) + (self.ox, self.oy)) * self.ppm
        c0, r0 = np.floor(p.min((0, 1))).astype(int) - 1
        c1, r1 = np.ceil(p.max((0, 1))).astype(int) + 1
        c0, r0, c1, r1 = max(c0, 0), max(r0, 0), min(c1, self.W), min(r1, self.H)
        if c1 <= c0 or r1 <= r0:
            return None
        S = self.SS
        loc = np.zeros(((r1 - r0) * S, (c1 - c0) * S), bool)
        q = (p - (c0, r0)) * S
        for t in q:
            x0, y0 = np.floor(t.min(0)).astype(int)
            x1, y1 = np.ceil(t.max(0)).astype(int) + 1
            x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, loc.shape[1]), min(y1, loc.shape[0])
            if x1 <= x0 or y1 <= y0:
                continue
            X, Y = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
            a, b, c = t
            e0 = (b[0] - a[0]) * (Y - a[1]) - (b[1] - a[1]) * (X - a[0])
            e1 = (c[0] - b[0]) * (Y - b[1]) - (c[1] - b[1]) * (X - b[0])
            e2 = (a[0] - c[0]) * (Y - c[1]) - (a[1] - c[1]) * (X - c[0])
            loc[y0:y1, x0:x1] |= ((e0 >= 0) & (e1 >= 0) & (e2 >= 0)) | ((e0 <= 0) & (e1 <= 0) & (e2 <= 0))
        cov = loc.reshape(r1 - r0, S, c1 - c0, S).mean((1, 3)).astype(np.float32)
        return r0, r1, c0, c1, cov

    def cover_polys(self, polys):
        """Even-odd coverage of closed outlines (list of (n,2), sheet mm) -> (r0, r1, c0, c1, cov) or None."""
        P = [(np.asarray(q, float) + (self.ox, self.oy)) * self.ppm for q in polys]
        allp = np.concatenate(P)
        c0, r0 = np.floor(allp.min(0)).astype(int) - 1
        c1, r1 = np.ceil(allp.max(0)).astype(int) + 1
        c0, r0, c1, r1 = max(c0, 0), max(r0, 0), min(c1, self.W), min(r1, self.H)
        if c1 <= c0 or r1 <= r0:
            return None
        S = self.SS
        E = np.concatenate([np.stack([q, np.roll(q, -1, 0)], 1) for q in P])      # (e, 2, 2)
        x1, y1, x2, y2 = E[:, 0, 0], E[:, 0, 1], E[:, 1, 0], E[:, 1, 1]
        xs = c0 + (np.arange((c1 - c0) * S) + 0.5) / S
        inside = np.zeros(((r1 - r0) * S, (c1 - c0) * S), bool)
        for j in range((r1 - r0) * S):
            py = r0 + (j + 0.5) / S
            m = (y1 > py) != (y2 > py)
            if not m.any():
                continue
            xi = x1[m] + (py - y1[m]) * (x2[m] - x1[m]) / (y2[m] - y1[m])
            inside[j] = (xs[:, None] < xi[None, :]).sum(1) % 2 == 1
        cov = inside.reshape(r1 - r0, S, c1 - c0, S).mean((1, 3)).astype(np.float32)
        return r0, r1, c0, c1, cov

    def ink_polys(self, polys, rgb, a=1.0):
        self._ink(self.cover_polys(polys), rgb, a)

    def ink(self, tris, rgb, a=1.0):
        self._ink(self.cover(tris), rgb, a)

    def _ink(self, r, rgb, a):
        if r is None:
            return
        r0, r1, c0, c1, cov = r
        k = (cov * a)[:, :, None]
        d = self.col[r0:r1, c0:c1]
        d[:, :, :3] = d[:, :, :3] * (1 - k) + np.array(rgb, np.float32) * k
        d[:, :, 3:] = d[:, :, 3:] * (1 - k) + k

    def erase(self, tris):
        r = self.cover(tris)
        if r is None:
            return
        r0, r1, c0, c1, cov = r
        self.col[r0:r1, c0:c1, 3] *= (1 - cov)

    def relief(self, tris, h):
        r = self.cover(tris)
        if r is None:
            return
        r0, r1, c0, c1, cov = r
        d = self.hgt[r0:r1, c0:c1]
        self.hgt[r0:r1, c0:c1] = np.maximum(d, cov * h) if h > 0 else np.minimum(d, cov * h)

    def grid(self):
        """World (sheet mm) coordinates of every texel centre: X, Y arrays."""
        return np.meshgrid((np.arange(self.W) + 0.5) / self.ppm - self.ox, (np.arange(self.H) + 0.5) / self.ppm - self.oy)

    def images(self):
        os.makedirs(SRC, exist_ok=True)
        ci = bpy.data.images.new(PFX + self.name + ' colour', self.W, self.H, alpha=True)
        ci.pixels.foreach_set(self.col.reshape(-1))
        ci.filepath_raw, ci.file_format = os.path.join(SRC, f'sheet_{self.name}_colour.png'), 'PNG'
        ci.save()
        hi = bpy.data.images.new(PFX + self.name + ' height', self.W, self.H, alpha=False, float_buffer=True)
        hi.colorspace_settings.name = 'Non-Color'
        hb = np.ones((self.H, self.W, 4), np.float32)
        k = np.ones((3, 3), np.float32) / 9.0            # soften the relief edges a little
        hp = np.pad(self.hgt, 1, mode='edge')
        hs = sum(hp[i:i + self.H, j:j + self.W] * k[i, j] for i in range(3) for j in range(3))
        hb[:, :, 0] = hb[:, :, 1] = hb[:, :, 2] = hs
        hi.pixels.foreach_set(hb.reshape(-1))
        hi.filepath_raw, hi.file_format = os.path.join(SRC, f'sheet_{self.name}_height.exr'), 'OPEN_EXR'
        hi.save()
        return ci, hi


_fonts, _cap = {}, {}


def font(fname):
    if fname not in _fonts:
        _fonts[fname] = bpy.data.fonts.load(fname if os.path.isabs(fname) else FONT_DIR + fname)
    return _fonts[fname]


def _raw_text(s, fname, track):
    cu = bpy.data.curves.new('tmp', 'FONT')
    cu.body, cu.font, cu.size, cu.space_character, cu.resolution_u = s, font(fname), 1.0, track, 5
    ob = bpy.data.objects.new('tmp', cu)
    scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = ob.evaluated_get(dg).to_mesh()
    me.calc_loop_triangles()
    co = np.array([v.co[:2] for v in me.vertices], float).reshape(-1, 2)
    tri = np.array([t.vertices[:] for t in me.loop_triangles], int).reshape(-1, 3)
    out = co[tri]
    ob.evaluated_get(dg).to_mesh_clear()
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    return out


def text(s, fname, cap, pos, track=1.0, sx=1.0, rot=0.0, align='C', shear=0.0):
    """Triangles of a text line: cap height `cap` mm, baseline through pos, turned rot degrees about pos."""
    if fname not in _cap:
        h = _raw_text('H', fname, 1.0)
        _cap[fname] = h[:, :, 1].max() - h[:, :, 1].min()
    t = _raw_text(s, fname, track) * (cap / _cap[fname])
    t[:, :, 0] += t[:, :, 1] * shear
    t[:, :, 0] *= sx
    x0, x1 = t[:, :, 0].min(), t[:, :, 0].max()
    t[:, :, 0] -= {'C': (x0 + x1) / 2, 'L': x0, 'R': x1}[align]
    return place(t, pos, rot)


def place(t, pos, rot=0.0):
    c, s = cos(rad(rot)), sin(rad(rot))
    t = np.asarray(t, float)
    return np.stack([t[:, :, 0] * c - t[:, :, 1] * s + pos[0], t[:, :, 0] * s + t[:, :, 1] * c + pos[1]], 2)


def poly(pts):
    """Triangle fan of a convex outline."""
    P = np.asarray(pts, float)
    return np.array([[P[0], P[i], P[i + 1]] for i in range(1, len(P) - 1)])


def rect(x0, y0, x1, y1):
    return poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])


def stroke(line, w, closed=False):
    """Triangles of a polyline drawn with round joins and caps, width w."""
    P = [np.array(p, float) for p in line]
    if closed:
        P.append(P[0])
    out = []
    for a, b in zip(P, P[1:]):
        d = b - a
        L = np.linalg.norm(d)
        if L < 1e-9:
            continue
        n = np.array([-d[1], d[0]]) / L * w / 2
        out += [[a + n, a - n, b - n], [a + n, b - n, b + n]]
    for p in P:
        out += list(poly(ellipse(p, w / 2, w / 2, n=12)))
    return np.array(out)


def rrect(c, w, h, r, rot=0.0, n=6):
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for i in range(n + 1):
            a = rad(a0 + 90 * i / n)
            pts.append((cx + r * cos(a), cy + r * sin(a)))
    cr_, sr = cos(rad(rot)), sin(rad(rot))
    return [(c[0] + x * cr_ - y * sr, c[1] + x * sr + y * cr_) for x, y in pts]


WHITE, SILVER, INK = (0.92, 0.92, 0.90), (0.72, 0.73, 0.74), (0.05, 0.05, 0.05)



REF = os.path.join(ROOT, 'reference')
_svg = {}


def svg_shapes(fname):
    """Outlines of an SVG in reference/, in file order: per path a list of closed (n,2) polygons (mm, y up).
    Filled by even-odd rasterising, not by Blender's curve fill (that drops slivers where a path touches itself)."""
    if fname not in _svg:
        import addon_utils
        from mathutils.geometry import interpolate_bezier
        addon_utils.enable('io_curve_svg')
        obs0, cols0 = set(bpy.data.objects), set(bpy.data.collections)
        bpy.ops.import_curve.svg(filepath=os.path.join(REF, fname))
        new = sorted((o for o in bpy.data.objects if o not in obs0), key=lambda o: o.name)
        out = []
        for ob in new:
            mw, polys = ob.matrix_world, []
            for sp in ob.data.splines:
                if sp.type == 'BEZIER':
                    bp, pts = sp.bezier_points, []
                    for i in range(len(bp)):
                        p, q = bp[i], bp[(i + 1) % len(bp)]
                        pts += interpolate_bezier(p.co, p.handle_right, q.handle_left, q.co, 17)[:-1]
                else:
                    pts = [Vector(pt.co[:3]) for pt in sp.points]
                if len(pts) > 2:
                    polys.append(np.array([(mw @ v)[:2] for v in pts], float) * 1000.0)
            out.append(polys)
        for ob in new:
            cu = ob.data
            bpy.data.objects.remove(ob)
            bpy.data.curves.remove(cu)
        for c in [c for c in bpy.data.collections if c not in cols0]:
            bpy.data.collections.remove(c)
        _svg[fname] = out
    return _svg[fname]



def svg_polys(fname, pick, c, w, rot=0.0):
    """Outlines of paths `pick` of an SVG in reference/, scaled to w mm wide over all of them, centred on c."""
    paths = [svg_shapes(fname)[i] for i in pick]
    allp = np.concatenate([q for p in paths for q in p])
    lo, hi = allp.min(0), allp.max(0)
    k, cen = w / (hi[0] - lo[0]), (lo + hi) / 2
    cr_, sr = cos(rad(rot)), sin(rad(rot))
    out = []
    for p in paths:
        polys = []
        for q in p:
            d = (q - cen) * k
            polys.append(np.stack([d[:, 0] * cr_ - d[:, 1] * sr + c[0], d[:, 0] * sr + d[:, 1] * cr_ + c[1]], 1))
        out.append(polys)
    return out


def _relief_polys(self, polys, h):
    r = self.cover_polys(polys)
    if r is None:
        return
    r0, r1, c0, c1, cov = r
    d = self.hgt[r0:r1, c0:c1]
    self.hgt[r0:r1, c0:c1] = np.maximum(d, cov * h) if h > 0 else np.minimum(d, cov * h)


Sheet.relief_polys = _relief_polys
LOGO, NINTENDO = 'Nintendo_GameCube_Official_Logo.svg', 'Nintendo_logo.svg'
A, AB, ABI = 'Arial.ttf', 'Arial Bold.ttf', 'Arial Bold Italic.ttf'


def arc_text(sh, s, c, r, mid, cap=2.1, step=13.0, h=-0.3):
    """Letters round centre c, baseline radius r, tops outward, read clockwise, centred on angle mid (degrees)."""
    n = len(s)
    for i, ch in enumerate(s):
        a = mid + ((n - 1) / 2 - i) * step
        sh.relief(text(ch, AB, cap, (c[0] + r * cos(rad(a)), c[1] + r * sin(rad(a))), rot=a - 90), h)


def draw_sheets():
    # ---- lid, from above (x, y): the moulded legends, the Nintendo oval and the nameplate print
    lid = Sheet('lid', 150, 160, 12, 75, 80)
    lid.proj = 'top'
    arc_text(lid, 'POWER', BTN['Power'], NOTCH_R + 2.0, 35)
    arc_text(lid, 'RESET', BTN['Reset'], NOTCH_R + 2.0, 42)
    arc_text(lid, 'OPEN', BTN['Open'], NOTCH_R + 2.0, 138)
    for polys in svg_polys(NINTENDO, range(0, 10), (37.0, 66.5), 27.5, rot=180):     # reads from behind the console
        lid.relief_polys(polys, -0.35)
    for i, polys in enumerate(svg_polys(LOGO, range(0, 16), (0.0, 1.0), 36.0)):      # 0-7 GAMECUBE, 8-15 NINTENDO
        lid.ink_polys(polys, (0.86, 0.86, 0.86) if i < 8 else (0.50, 0.50, 0.51))

    # ---- lid, from below (u = x, v = -y): the caution label by the front edge
    lu = Sheet('lidu', 150, 160, 12, 75, 80)
    lu.proj = 'bottom'
    lu.ink(rect(-24.0, 44.0, 40.0, 56.0), (0.60, 0.61, 0.62))
    for i, (s, f) in enumerate((('DO NOT TOUCH THE LENS.', AB), ('INSERT DISC / MEMORY CARD SECURELY.', AB),
                                ('NE PAS TOUCHER LA LENTILLE. INSERER LE', A), ('DISQUE / LA CARTE DE MEMOIRE CORRECTEMENT.', A))):
        lu.ink(text(s, f, 1.35, (-22.0, 53.0 - i * 2.5), align='L'), INK)
    lu.ink(rect(-46.5, 44.0, -28.0, 56.0), (0.60, 0.61, 0.62))
    for i, s in enumerate(('READ THE INSTRUCTION', 'BOOKLET BEFORE', 'SETUP OR USE.')):
        lu.ink(text(s, AB, 1.0, (-45.3, 53.0 - i * 2.4), align='L'), INK)

    # ---- faceplate, from the front (x, z): player dots and the slot legends
    fa = Sheet('face', 120, 66, 16, 60, -22)
    fa.proj = 'front'
    for n, px_ in enumerate(PORT_X, 1):
        for k in range(n):
            d = poly(ellipse((px_ + (k - (n - 1) / 2) * 2.6, 80.0), 0.6, 0.6, n=16))
            fa.relief(d, -0.35)
            fa.ink(d, (0.33, 0.33, 0.32), 0.7)
    for sx_, s in zip(SLOT_X, ('SLOT A', 'SLOT B')):
        fa.relief(text(s, ABI, 1.9, (sx_, 30.4), track=1.15), -0.3)

    # ---- rear (u = -x, z): the moulded legends
    re = Sheet('rear', 150, 112, 12, 75, 0)
    re.proj = 'rear'
    re.relief(text('DIGITAL AV OUT', AB, 2.0, (-6.0, 55.4), track=1.1), 0.25)
    re.relief(text('ANALOG AV OUT', AB, 2.0, (30.0, 55.4), track=1.1), 0.25)
    re.relief(text('DC12V IN', AB, 2.0, (41.5, 61.7), track=1.1, align='R'), 0.25)

    # ---- underside (u = x, v = -y): expansion bay covers, rating label, serial sticker
    bo = Sheet('bottom', 150, 160, 10, 75, 80)
    bo.proj = 'bottom'
    for cvr in (rrect((0.0, 46.0), 96.0, 32.0, 2.0), rrect((-19.0, 9.0), 58.0, 30.0, 2.0), rrect((32.0, 9.0), 32.0, 30.0, 2.0)):
        bo.relief(stroke(cvr, 0.8, closed=True), -0.6)
    for c_ in ((0.0, 30.6), (-19.0, 23.4), (32.0, 23.4)):                  # finger notches on the covers
        bo.relief(poly(ellipse(c_, 6.0, 2.2, n=24)), -0.8)
    lx0, lx1, lv0, lv1 = -30.0, 36.0, -50.0, -14.0
    bo.ink(rect(lx0, lv0, lx1, lv1), (0.15, 0.15, 0.16))
    for polys in svg_polys(LOGO, range(0, 16), (lx0 + 17.0, lv1 - 5.5), 26.0):
        bo.ink_polys(polys, WHITE)
    bo.ink(text('DOL-001(USA)', AB, 1.7, (lx0 + 34.0, lv1 - 4.6), align='L'), WHITE)
    bo.ink(text('RATING: DC12V 39W', A, 1.3, (lx0 + 34.0, lv1 - 7.6), align='L'), WHITE)
    for i, s in enumerate(('THIS DEVICE COMPLIES WITH PART 15 OF THE FCC RULES. OPERATION IS',
                           'SUBJECT TO THE FOLLOWING TWO CONDITIONS: (1) THIS DEVICE MAY NOT',
                           'CAUSE HARMFUL INTERFERENCE, AND (2) THIS DEVICE MUST ACCEPT ANY',
                           'INTERFERENCE RECEIVED, INCLUDING INTERFERENCE THAT MAY CAUSE',
                           'UNDESIRED OPERATION.', '', 'NINTENDO OF AMERICA INC.        MADE IN JAPAN')):
        if s:
            bo.ink(text(s, A, 1.15, (lx0 + 3.0, lv1 - 13.5 - i * 2.9), align='L'), WHITE)
    sx0, sx1, sv0, sv1 = 18.0, 58.0, -66.0, -55.0
    bo.ink(rect(sx0, sv0, sx1, sv1), (0.90, 0.90, 0.88))
    rng, u = np.random.default_rng(7), sx0 + 3.0
    while u < sx1 - 3.5:
        w_ = float(rng.choice((0.25, 0.25, 0.5, 0.75)))
        bo.ink(rect(u, sv0 + 3.6, u + w_, sv1 - 1.4), INK)
        u += w_ + float(rng.choice((0.25, 0.5, 0.75)))
    bo.ink(text('DS 3 1 4 1 5 9 2 6 5', A, 1.3, ((sx0 + sx1) / 2, sv0 + 1.3)), INK)
    sheets = (lid, lu, fa, re, bo)
    return {s.name: (s, *s.images()) for s in sheets}


# ---------------------------------------------------------------- materials
def decal_group(key, names):
    """Node group: projects the named decal sheets by root-space position, each picked by the face direction."""
    g = bpy.data.node_groups.new(PFX + 'Decals ' + key, 'ShaderNodeTree')
    for nm, ty in (('Color', 'NodeSocketColor'), ('Alpha', 'NodeSocketFloat'), ('Height', 'NodeSocketFloat')):
        g.interface.new_socket(nm, in_out='OUTPUT', socket_type=ty)
    N, L = g.nodes.new, g.links.new
    out = N('NodeGroupOutput')
    tc = N('ShaderNodeTexCoord')
    tc.object = ROOT_OB
    pos = N('ShaderNodeSeparateXYZ')
    L(tc.outputs['Object'], pos.inputs[0])
    nrm = N('ShaderNodeSeparateXYZ')
    L(N('ShaderNodeNewGeometry').outputs['Normal'], nrm.inputs[0])

    def math_(op, a, b=None, c=None):
        n = N('ShaderNodeMath')
        n.operation = op
        for i, v in enumerate((a, b, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L(v, n.inputs[i])
        return n.outputs[0]

    X, Y, Z = pos.outputs
    NY, NZ = nrm.outputs[1], nrm.outputs[2]
    w_top = math_('GREATER_THAN', NZ, 0.42)
    w_bot = math_('LESS_THAN', NZ, -0.6)
    side = math_('SUBTRACT', math_('SUBTRACT', 1.0, w_top), w_bot)
    proj = {'top': (X, 1, Y, 1, w_top), 'bottom': (X, 1, Y, -1, w_bot),
            'front': (X, 1, Z, 1, math_('MULTIPLY', side, math_('LESS_THAN', NY, -0.5))),
            'rear': (X, -1, Z, 1, math_('MULTIPLY', side, math_('GREATER_THAN', NY, 0.5)))}
    col = alpha = height = None
    for name in names:
        sh, ci, hi = IMGS[name]
        us, su, vs, sv, w = proj[sh.proj]
        uv = N('ShaderNodeCombineXYZ')
        L(math_('MULTIPLY_ADD', us, su * 1000.0 / sh.w, sh.ox / sh.w), uv.inputs[0])
        L(math_('MULTIPLY_ADD', vs, sv * 1000.0 / sh.h, sh.oy / sh.h), uv.inputs[1])
        tcn, thn = N('ShaderNodeTexImage'), N('ShaderNodeTexImage')
        tcn.image, thn.image = ci, hi
        tcn.extension = thn.extension = 'CLIP'
        thn.interpolation = 'Cubic'
        L(uv.outputs[0], tcn.inputs[0])
        L(uv.outputs[0], thn.inputs[0])
        a = math_('MULTIPLY', tcn.outputs['Alpha'], w)
        h = math_('MULTIPLY', thn.outputs['Color'], w)
        if col is None:
            col, alpha, height = tcn.outputs['Color'], a, h
        else:
            mx = N('ShaderNodeMix')
            mx.data_type = 'RGBA'
            L(a, mx.inputs[0])
            L(col, mx.inputs[6])
            L(tcn.outputs['Color'], mx.inputs[7])
            col, alpha, height = mx.outputs[2], math_('MAXIMUM', alpha, a), math_('ADD', height, h)
    L(col, out.inputs['Color'])
    L(alpha, out.inputs['Alpha'])
    L(height, out.inputs['Height'])
    return g


DECALS = {}


def mat(name, color, rough=0.5, metal=0.0, grain=0.0, grain_scale=900.0, mottle=0.0, decals='shell', ior=1.5, scoop_gloss=None):
    """Principled material: base colour (+ decal sheets), roughness (+ low-frequency mottle), bump = decal
    relief + moulded grain (mm).  The bump height carries a +3 mm offset so the height bake stays positive."""
    m = bpy.data.materials.new(PFX + name)
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes.new, nt.links.new
    p = nt.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*lin(color), 1)
    p.inputs['Metallic'].default_value = metal
    p.inputs['Roughness'].default_value = rough
    p.inputs['IOR'].default_value = ior
    m.diffuse_color = (*lin(color), 1)
    hsum = None
    if decals:
        d = N('ShaderNodeGroup')
        d.node_tree = DECALS[decals]
        mx = N('ShaderNodeMix')
        mx.data_type = 'RGBA'
        mx.inputs[6].default_value = (*lin(color), 1)
        L(d.outputs['Alpha'], mx.inputs[0])
        L(d.outputs['Color'], mx.inputs[7])
        L(mx.outputs[2], p.inputs['Base Color'])
        hsum = d.outputs['Height']
    if grain or mottle:
        tc = N('ShaderNodeTexCoord')
        tc.object = ROOT_OB
    if grain:
        nz = N('ShaderNodeTexNoise')
        nz.inputs['Scale'].default_value = grain_scale
        nz.inputs['Detail'].default_value = 2.0
        L(tc.outputs['Object'], nz.inputs['Vector'])
        g = N('ShaderNodeMath')
        g.operation = 'MULTIPLY'
        g.inputs[1].default_value = grain
        L(nz.outputs['Fac'], g.inputs[0])
        if hsum is None:
            hsum = g.outputs[0]
        else:
            a = N('ShaderNodeMath')
            L(hsum, a.inputs[0])
            L(g.outputs[0], a.inputs[1])
            hsum = a.outputs[0]
    off = N('ShaderNodeMath')                                  # every material bakes a height, flat ones included
    off.inputs[0].default_value = 0.0
    off.inputs[1].default_value = 3.0
    if hsum is not None:
        L(hsum, off.inputs[0])
    b = N('ShaderNodeBump')
    b.inputs['Strength'].default_value = 1.0
    b.inputs['Distance'].default_value = MM
    L(off.outputs[0], b.inputs['Height'])
    L(b.outputs['Normal'], p.inputs['Normal'])
    if mottle:
        nz = N('ShaderNodeTexNoise')
        nz.inputs['Scale'].default_value = 22.0
        nz.inputs['Detail'].default_value = 3.0
        L(tc.outputs['Object'], nz.inputs['Vector'])
        r = N('ShaderNodeMath')
        r.operation = 'MULTIPLY_ADD'
        r.inputs[1].default_value = mottle * 2
        r.inputs[2].default_value = rough - mottle
        L(nz.outputs['Fac'], r.inputs[0])
        L(r.outputs[0], p.inputs['Roughness'])
    if scoop_gloss is not None:                                # polished where the decal relief is sunk (the lid's swoosh)
        f = N('ShaderNodeMath')
        f.operation, f.use_clamp = 'MULTIPLY', True
        f.inputs[1].default_value = -4.0
        L(d.outputs['Height'], f.inputs[0])
        mr = N('ShaderNodeMix')
        mr.data_type = 'FLOAT'
        L(f.outputs[0], mr.inputs[0])
        rs = p.inputs['Roughness']
        if rs.is_linked:
            L(rs.links[0].from_socket, mr.inputs[2])
        else:
            mr.inputs[2].default_value = rough
        mr.inputs[3].default_value = scoop_gloss
        L(mr.outputs[0], rs)
    return m


def flat(name, color, rough=0.3, metal=0.0, emit=None):
    m = bpy.data.materials.new(PFX + name)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*lin(color), 1)
    p.inputs['Metallic'].default_value = metal
    p.inputs['Roughness'].default_value = rough
    if emit:
        p.inputs['Emission Color'].default_value = (*lin(emit), 1)
        p.inputs['Emission Strength'].default_value = 0.0
    m.diffuse_color = (*lin(color), 1)
    return m


# ---------------------------------------------------------------- outlines
def front_y(x):
    """The front seam (lid opening) at x."""
    return LID_FC[1] - math.sqrt(LID_FR ** 2 - x * x)


def bite_y(x):
    """The lid's own front edge across the lens: a shallow arc set LED_SAG back from the seam at the centre."""
    s = front_y(0.0) + LED_SAG - front_y(LED_X)
    r = (LED_X ** 2 + s * s) / (2 * s)
    return front_y(0.0) + LED_SAG - r + math.sqrt(r * r - x * x)


def lid_outline(yr=LID_YR, led=True):
    """The lid in plan, CCW: straight sides and rear, a round bite taken out by each of the three buttons, the front
    edge a shallow arc.  led: also the crescent bite for the power lens (the lid has it, the opening does not)."""
    n = NOTCH_R
    c = BTN['Reset']
    e = abs(c[0]) - LID_X                                         # button centres sit this far outside the side edges
    a_side = math.degrees(math.atan2(math.sqrt(n * n - e * e), e))
    lo, hi = -89.0, 0.0                                           # where the notch circle meets the front arc
    for _ in range(40):
        a = (lo + hi) / 2
        d = math.hypot(c[0] + n * cos(rad(a)) - LID_FC[0], c[1] + n * sin(rad(a)) - LID_FC[1])
        lo, hi = (lo, a) if d < LID_FR else (a, hi)
    a_front = (lo + hi) / 2
    x0 = c[0] + n * cos(rad(a_front))
    pts = arc(c, n, a_side, a_front, 12)
    xs = list(np.linspace(x0, -LED_X, 9)[1:]) + list(np.linspace(-LED_X, LED_X, 13)[1:]) + list(np.linspace(LED_X, -x0, 9)[1:-1])
    pts += [(x, bite_y(x) if led and abs(x) < LED_X - 1e-6 else front_y(x)) for x in xs]
    pts += arc(BTN['Open'], n, 180 - a_front, 180 - a_side, 12)
    pts += [(LID_X, yr), (-LID_X, yr)]
    pts += arc(BTN['Power'], n, a_side, -a_side, 16)
    return round_poly(pts, 1.2, n=3, min_turn=rad(25))


def hc(u, v):
    return (HC[0] + u, HC[1] + v)


def up_ang(u, r):
    """Angle (degrees, upper half) of the point at abscissa u on the circle of radius r about HC."""
    return math.degrees(math.acos(u / r))


def dish_outline():
    """The dish round the disc, CCW: a full circle except behind the hole, where the rear bridge stands."""
    u0, u1, ri = EXT_U[0] + 2.0, EXT_U[1] - 2.0, HOLE_R - 1.0
    return arc(HC, DISH_R, up_ang(u0, DISH_R), 360 + up_ang(u1, DISH_R), 88) + arc(HC, ri, up_ang(u1, ri), up_ang(u0, ri), 28)


def hole_outline(d=0.0):
    """The hole down to the drive, CCW: a circle that runs back, between two flats, to the bridge.  d: inset."""
    u0, u1, r, rb = EXT_U[0] + d, EXT_U[1] - d, HOLE_R - d, DISH_R - 1.0 - d
    return arc(HC, r, up_ang(u0, r), 360 + up_ang(u1, r), 80) + arc(HC, rb, up_ang(u1, rb), up_ang(u0, rb), 20)


def ribbon(line, w):
    """Closed outline (CCW) of a polyline stroked w wide."""
    P = [np.array(p, float) for p in line]
    L, R = [], []
    for i, p in enumerate(P):
        t = P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]
        t /= np.linalg.norm(t)
        nrm = np.array((-t[1], t[0]))
        L.append(tuple(p + nrm * w / 2))
        R.append(tuple(p - nrm * w / 2))
    out = R + L[::-1]
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(out, out[1:] + out[:1]))
    return out if area > 0 else out[::-1]


def sector_wedge(bm, a0, a1, sec, n=24):
    """Solid swept about HC from angle a0 to a1 (degrees); sec: closed (r, z) section, CCW seen with r to the right."""
    rings = [[(HC[0] + r * cos(rad(a0 + (a1 - a0) * i / n)), HC[1] + r * sin(rad(a0 + (a1 - a0) * i / n)), z) for r, z in sec]
             for i in range(n + 1)]
    loft(bm, rings)


def body_rings():
    rings = []

    def ring(d, z):
        rings.append([(x, y, z) for x, y in rrect((0.0, 0.0), 2 * (W2 - d), (YR - YF) - 2 * d, RV - d, n=8)])
    for t in (0, 30, 60, 90):
        ring(RBT * (1 - sin(rad(t))), ZB + RBT * (1 - cos(rad(t))))
    for t in (0, 30, 60, 90):
        ring(RT * (1 - cos(rad(t))), ZT - RT + RT * sin(rad(t)))
    return rings


def scoop_cutter(bm, sx):
    """The finger scoop under a side grille: a lens between the grille's bottom line and an arc sagging below it,
    its floor running from flush along the arc to 4.5 mm deep under the grille."""
    cy, cz, R, zt = 3.75, 56.45, 35.95, 33.0
    n = 18
    ys = np.linspace(-23.3, 30.8, n + 1)
    V = lambda x, y, z: bm.verts.new(Vector((sx * x, y, z)) * MM)
    ain, tin, aout, tout = [], [], [], []
    for y in ys:
        za = cz - math.sqrt(R * R - (y - cy) ** 2)
        ain.append(V(W2 + 0.25, y, za))
        tin.append(V(W2 - 4.5 * (zt - za) / 12.5, y, zt))
        aout.append(V(W2 + 1.5, y, za))
        tout.append(V(W2 + 1.5, y, zt))
    for i in range(n):
        j = i + 1
        bm.faces.new((ain[i], ain[j], tin[j], tin[i]))
        bm.faces.new((aout[j], aout[i], tout[i], tout[j]))
        bm.faces.new((tin[i], tin[j], tout[j], tout[i]))
        bm.faces.new((ain[j], ain[i], aout[i], aout[j]))
    bm.faces.new((ain[0], tin[0], tout[0], aout[0]))
    bm.faces.new((tin[n], ain[n], aout[n], tout[n]))


# ---------------------------------------------------------------- shell
def build_body(M):
    bm = bmesh.new()
    loft(bm, body_rings())
    ob = finish('Body', bm, [M['indigo'], M['dark']], sharp=40)

    def cut(fn, dark=None):
        b = bmesh.new()
        fn(b)
        if dark:
            paint(b, dark)
        boolean(ob, b)

    # top: lid opening (open to the rear) down to the lid seat, button wells
    cut(lambda b: prism(b, off(lid_outline(YR + 4.0, led=False), SEAM_GAP), Z_LEDGE, ZT + 1.0))
    cut(lambda b: [cyl(b, c, WELL_R, ZT - 3.5, ZT + 1.0, seg=48) for c in BTN.values()], lambda c, n: c.z < ZT - 3.4)
    # disc bay: the dish round the disc, the hole down to the drive (dark floor), the bridge behind the hole sloping
    # into it, the hinge trough behind the bridge with the damper rack's slot, the stepped channel beside Power
    cut(lambda b: prism(b, dish_outline(), Z_DISH, Z_LEDGE + 1.0))
    cut(lambda b: prism(b, hole_outline(), Z_PIT, Z_LEDGE + 1.0), lambda c, n: c.z < Z_PIT + 0.1)
    a0, a1 = up_ang(EXT_U[1] - 2.0, DISH_R), up_ang(EXT_U[0] + 2.0, DISH_R)
    cut(lambda b: sector_wedge(b, a0 + 0.6, a1 - 0.6, [(DISH_R - 2.0, Z_LEDGE - 2.6), (DISH_R + 7.0, Z_LEDGE),
                                                       (DISH_R + 7.0, Z_LEDGE + 1.2), (DISH_R - 2.0, Z_LEDGE + 1.2)]))
    trough = arc(HC, BRIDGE_R, 130.0, 50.0, 28) + [(48.5, 40.0), (48.5, YR + 2.0), (-46.5, YR + 2.0), (-46.5, 40.0)]
    cut(lambda b: prism(b, trough, 98.0, Z_LEDGE + 1.0), lambda c, n: c.z < 98.1)
    cut(lambda b: box(b, 35.0, 40.4, 50.0, 63.0, 86.0, 99.0), lambda c, n: True)
    chan = ribbon([(-43.0, 60.0), (-43.0, 44.0), (-43.3, 36.0), (-44.6, 28.0), (-47.0, 20.0), (-48.6, 12.0), (-49.2, 4.0)], 6.0)
    cut(lambda b: prism(b, chan, Z_LEDGE - 3.0, Z_LEDGE + 1.0))
    # pocket right of the bridge (the damper side): leaves the right-hand seat as a narrow raised tongue
    cut(lambda b: prism(b, [(41.5, 13.0), (51.2, 24.0), (51.2, 44.0), (40.0, 44.0), (40.0, 30.0)], 99.0, Z_LEDGE + 1.0),
        lambda c, n: c.z < 99.1)
    # small moulded details: a slot in each side seat, the latch's slot by Open, a peg hole behind Reset,
    # the round boss with its hole on the dish floor
    cut(lambda b: [box(b, sx * 54.6 - 0.9, sx * 54.6 + 0.9, -38.0, -29.0, Z_LEDGE - 2.0, Z_LEDGE + 1.0) for sx in (-1, 1)],
        lambda c, n: c.z < Z_LEDGE - 1.9)
    cut(lambda b: box(b, LATCH[0], LATCH[1], LATCH[2], LATCH[3], Z_LEDGE - 3.7, Z_LEDGE + 1.0), lambda c, n: c.z < Z_LEDGE - 3.6)
    cut(lambda b: cyl(b, (-55.5, -40.5), 0.9, Z_LEDGE - 1.5, Z_LEDGE + 1.0, seg=16), lambda c, n: c.z < Z_LEDGE - 1.4)
    b = bmesh.new()
    cyl(b, BOSS, 2.2, Z_DISH - 0.3, Z_DISH + 0.5, seg=24)
    boolean(ob, b, op='UNION')
    cut(lambda b: cyl(b, BOSS, 0.8, Z_DISH - 1.2, Z_DISH + 1.0, seg=16), lambda c, n: c.z < Z_DISH - 1.1)

    # rear: panel set back between the corner posts, handle bay, AV recess, sockets, vent slots
    cut(lambda b: prism(b, round_poly([(-POST_X, 8.0), (POST_X, 8.0), (POST_X, ZT + 2), (-POST_X, ZT + 2)], 3.0), Y_PANEL, YR + 2.0, plane='XZ'))
    cut(lambda b: box(b, -CAV_X, CAV_X, CAV_Y, YR + 2.0, CAV_Z0, CAV_Z1))
    cut(lambda b: prism(b, rr(AV[0], AV[1], AV[2], AV[3], 3.0), Y_PANEL - 2.5, Y_PANEL + 1.0, plane='XZ'))

    def rear_holes(b):
        prism(b, round_poly([(-6.0, 46.75), (18.0, 46.75), (15.5, 37.25), (-3.5, 37.25)], 1.0, n=3), CAV_Y, Y_PANEL, plane='XZ')   # digital AV
        prism(b, rr(-41.0, -19.0, 37.0, 47.0, 1.0), CAV_Y, Y_PANEL, plane='XZ')                                                    # analog AV
        for i in range(10):
            cx = 15.4 - 6.09 * i
            box(b, cx - 1.6, cx + 1.6, CAV_Y, Y_PANEL, 20.0, 30.5)
        prism(b, rr(-56.5, -43.5, 57.7, 67.7, 3.0), 66.0, Y_PANEL + 1.0, plane='XZ')                                               # DC 12V in
    cut(rear_holes, lambda c, n: c.y < 66.2 and abs(n.y) > 0.9)

    # sides: grilles (real pockets with a dark floor), finger scoops, the cover tab notch on the left
    def vents(b):
        for sx in (-1, 1):
            for i in range(VENT_N):
                for j in range(VENT_N):
                    cy, cz = VENT_Y + (i - (VENT_N - 1) / 2) * VENT_P, VENT_Z + (j - (VENT_N - 1) / 2) * VENT_P
                    x0, x1 = sorted((sx * (W2 - 7.5), sx * (W2 + 1.0)))
                    box(b, x0, x1, cy - VENT_H, cy + VENT_H, cz - VENT_H, cz + VENT_H)
    cut(vents, lambda c, n: abs(c.x) < W2 - 7.4)
    for sx in (-1, 1):
        cut(lambda b: scoop_cutter(b, sx))
    cut(lambda b: prism(b, arc((-23.5, 1.0), 9.0, 0, 180, 16), -W2 - 1.0, -W2 + 1.5, plane='YZ'))

    # seam between the shells; faceplate recess and the controller socket bores behind it; screw wells underneath
    cut(lambda b: ring_solid(b, off(BODY, 1.0), off(BODY, -0.7), ZS - 0.4, ZS + 0.4))
    cut(lambda b: prism(b, rr(-FP_X - 0.3, FP_X + 0.3, FP_Z0 - 0.3, FP_Z1 + 0.3, 1.5), YF - 2.0, YF + 1.2, plane='XZ'))
    cut(lambda b: [cyl(b, (x, PORT_Z), 7.3, YF - 1.0, YF + 16.0, axis='Y', seg=40) for x in PORT_X], lambda c, n: True)
    cut(lambda b: [cyl(b, (sx * 62.0, sy * 65.0), 3.2, -1.0, 13.0, seg=24) for sx in (-1, 1) for sy in (-1, 1)], lambda c, n: c.z > 12.5)
    return ob


def build_lid(M):
    L = lid_outline()
    bm = bmesh.new()
    loft(bm, [[(x, y, ZT - LID_T) for x, y in off(L, -LID_GAP)], [(x, y, ZT - 0.4) for x, y in off(L, -LID_GAP)],
              [(x, y, ZT) for x, y in off(L, -LID_GAP - 0.4)]])
    box(bm, -45.0, 47.0, 72.4, LID_YR - LID_GAP, 100.0, ZT - LID_T + 0.1)          # the lip turned down behind the hinge
    zu = ZT - LID_T
    # under the lid: the ring that holds the nameplate, the two hinge arms, the damper's toothed rack on the right arm
    ring_solid(bm, circ((0.0, 0.0), 42.4, 72), circ((0.0, 0.0), 41.2, 72), zu - 1.6, zu + 0.1)
    for sx in (-1, 1):
        box(bm, sx * 42.5 - 2.5, sx * 42.5 + 2.5, 59.0, 73.5, 99.6, zu + 0.1)
    hy, hz = HINGE[1], HINGE[2]
    teeth = 9
    for i in range(teeth * 2):                                                  # rack: an arc about the hinge axis
        f0, f1 = rad(200.0 + 62.0 * i / (teeth * 2)), rad(200.0 + 62.0 * (i + 1) / (teeth * 2))
        ro = 17.0 if i % 2 else 15.6
        prism(bm, [(hy + 13.0 * cos(f0), hz + 13.0 * sin(f0)), (hy + 13.0 * cos(f1), hz + 13.0 * sin(f1)),
                   (hy + ro * cos(f1), hz + ro * sin(f1)), (hy + ro * cos(f0), hz + ro * sin(f0))], 36.2, 40.1, plane='YZ')
    ob = finish('Lid', bm, M['lid'], sharp=40, atlas='lid')
    bm = bmesh.new()                                                            # nameplate release tabs
    for sx in (-1, 1):
        box(bm, sx * 13.0 - 2.5, sx * 13.0 + 2.5, 30.5, 34.5, zu - 1.1, zu + 0.1)
    absorb(ob, finish('Clips', bm, M['socket'], sharp=40, atlas='lid'))
    b = bmesh.new()
    cyl(b, (0.0, 0.0), PLATE_R + 0.4, ZT - 1.6, ZT + 1.0, seg=96)
    boolean(ob, b)
    bm = bmesh.new()
    lathe(bm, (0.0, 0.0), [(PLATE_R, ZT - 1.5), (PLATE_R, ZT - 0.3), (PLATE_R - 0.3, ZT), (0.0, ZT)], seg=96)
    absorb(ob, finish('Plate', bm, M['plate'], sharp=30, atlas='lid'))
    set_origin(ob, HINGE)
    return ob


def build_buttons(M):
    z0 = ZT - 3.4
    prof = {'Power': [(BTN_R, z0), (BTN_R, ZT - 0.1), (BTN_R - 0.35, ZT + 0.35), (5.5, ZT + 0.6), (0.0, ZT + 0.75)],
            'Reset': [(BTN_R, z0), (BTN_R, ZT - 0.7), (BTN_R - 0.3, ZT - 0.4), (0.0, ZT - 0.4)],
            'Open': [(BTN_R, z0), (BTN_R, ZT - 0.5), (BTN_R - 0.3, ZT - 0.2), (5.2, ZT - 0.2), (3.6, ZT - 0.55), (0.0, ZT - 0.7)]}
    for name, c in BTN.items():
        bm = bmesh.new()
        lathe(bm, c, prof[name], seg=48)
        ob = finish(name + ' Button', bm, M['power' if name == 'Power' else 'button'], sharp=30, atlas='trim')
        set_origin(ob, (c[0], c[1], ZT))


def build_led(M):
    # the crescent between the front seam and the bite in the lid's edge, standing on the lid seat
    g = 0.38
    xs = [x for x in np.linspace(-LED_X, LED_X, 41) if bite_y(x) + LID_GAP - g - (front_y(x) - SEAM_GAP + g) > 0.45]
    out = [(x, front_y(x) - SEAM_GAP + g) for x in xs] + [(x, bite_y(x) + LID_GAP - g) for x in xs[::-1]]
    bm = bmesh.new()
    loft(bm, [[(x, y, Z_LEDGE + 0.4) for x, y in out], [(x, y, ZT - 0.5) for x, y in out], [(x, y, ZT - 0.3) for x, y in off(out, -0.18)]])
    return finish('Power LED', bm, M['Power LED'], sharp=30, bake=0)


def build_faceplate(M):
    bm = bmesh.new()
    prof = [(YF + 1.0, FP_Z0)] + [(fp_y(z), z) for z in np.linspace(FP_Z0, FP_Z1, 25)] + [(YF + 1.0, FP_Z1)]
    prism(bm, prof, -FP_X, FP_X, plane='YZ')
    ob = finish('Faceplate', bm, M['face'], sharp=35, atlas='trim')
    b = bmesh.new()
    for x in PORT_X:                                                # dished round each socket
        cyl(b, (x, PORT_Z), 11.8, fp_y(PORT_Z) - 1.8, fp_y(PORT_Z) + 1.8, axis='Y', seg=48, r2=7.0)
    boolean(ob, b)
    b = bmesh.new()
    for x in PORT_X:
        cyl(b, (x, PORT_Z), 7.35, YF - 14.0, YF + 8.0, axis='Y', seg=48)
    zs = (SLOT_Z0 + SLOT_Z1) / 2
    for x in SLOT_X:                                                # memory card slots: the flap sits back in its frame
        prism(b, rr(x - SLOT_W / 2, x + SLOT_W / 2, SLOT_Z0, SLOT_Z1, 0.8), YF - 14.0, fp_y(zs) + 1.5, plane='XZ')
    boolean(ob, b)
    return ob


def build_ports(M):
    """Controller sockets: a black cup behind each faceplate hole, with the key block at the bottom."""
    yf = fp_y(PORT_Z) + 1.3
    bm = bmesh.new()
    for x in PORT_X:
        lathe(bm, (x, PORT_Z), [(7.05, YF + 8.0), (7.05, yf), (5.4, yf), (5.4, yf + 8.5), (0.0, yf + 8.5)], seg=40, axis='Y')
        box(bm, x - 3.2, x + 3.2, yf + 2.5, yf + 8.6, PORT_Z - 4.7, PORT_Z - 2.7)
    return finish('Controller Ports', bm, M['socket'], sharp=35, atlas='trim')


def build_handle(M):
    z0, z1 = HANDLE_Z
    rm = HANDLE_R - HANDLE_T / 2
    sec = rrect((0.0, (z0 + z1) / 2), HANDLE_T, z1 - z0, 2.0, n=4)             # (radial offset, z)
    bm = bmesh.new()
    rings = []
    for i in range(49):
        a = rad(90 + 53 - 106 * i / 48)
        rings.append([(HANDLE_C[0] + (rm + dr) * cos(a), HANDLE_C[1] + (rm + dr) * sin(a), z) for dr, z in sec])
    loft(bm, rings)
    return finish('Handle', bm, M['black'], sharp=35, atlas='trim')


def build_drive(M):
    # the black cover seen down the hole, with the raised island round the turntable and beside the pickup's track
    zc = Z_COVER
    bm = bmesh.new()
    co = hole_outline(0.45)
    loft(bm, [[(x, y, Z_PIT + 0.5) for x, y in co], [(x, y, zc - 0.4) for x, y in co], [(x, y, zc) for x, y in off(co, -0.4)]])
    isl = arc(HC, 20.0, 109.0, 300.0, 30) + [hc(*q) for q in ((17.0, -13.0), (22.5, -6.0), (25.5, 4.0), (26.0, 16.0), (25.5, 39.5),
                                                                (12.0, 45.5), (-6.5, 46.5))]
    isl = round_poly(isl, 3.0, n=4, min_turn=rad(25))
    ob = finish('Drive', bm, [M['drive'], M['dark']], sharp=30)
    b = bmesh.new()                                                             # (joined by a boolean: later cuts need one clean shell)
    loft(b, [[(x, y, zc - 0.2) for x, y in isl], [(x, y, zc + 1.1) for x, y in isl], [(x, y, zc + 1.5) for x, y in off(isl, -0.5)]])
    boolean(ob, b, op='UNION')
    b = bmesh.new()
    prism(b, [hc(*q) for q in rr(-4.0, 4.0, 16.5, 44.0, 1.0, n=3)], zc - 1.6, zc + 3.0)      # the pickup's track
    box(b, HC[0] - 31.5, HC[0] - 28.0, HC[1] + 33.0, HC[1] + 36.5, zc - 0.9, zc + 3.0)       # lid switch window
    paint(b, lambda c, n: c.z < zc - 0.8)
    boolean(ob, b)
    b = bmesh.new()                                                             # groove round the turntable
    ring_solid(b, circ(HC, 17.6, 64), circ(HC, 16.4, 64), zc + 1.0, zc + 3.0)
    boolean(ob, b)
    bm = bmesh.new()                                                            # pickup sled and its lens
    box(bm, HC[0] - 3.5, HC[0] + 3.5, HC[1] + 17.0, HC[1] + 26.0, zc - 1.4, zc + 1.2)
    box(bm, HC[0] - 3.5, HC[0] + 3.5, HC[1] + 26.0, HC[1] + 43.5, zc - 1.45, zc - 1.0)
    absorb(ob, finish('Sled', bm, M['socket'], sharp=40))
    lc = hc(0.0, 21.2)
    bm = bmesh.new()
    lathe(bm, lc, [(2.5, zc + 1.0), (2.5, zc + 1.7), (1.8, zc + 2.2), (0.0, zc + 2.5)], seg=20)
    absorb(ob, finish('Lens', bm, M['lens'], sharp=60))
    bm = bmesh.new()                                                            # bright parts: lens ring, hinge pin
    ring_solid(bm, circ(lc, 3.3, 24), circ(lc, 2.85, 24), zc + 1.0, zc + 1.6)
    cyl(bm, (HINGE[1], HINGE[2]), 1.2, -42.0, 42.0, axis='X', seg=16)
    absorb(ob, finish('Bright', bm, M['chrome'], sharp=40))
    bm = bmesh.new()                                                            # the lid latch in its slot
    box(bm, LATCH[0] + 0.5, LATCH[1] - 0.5, LATCH[2] + 0.5, LATCH[3] - 0.5, Z_LEDGE - 3.3, Z_LEDGE - 0.6)
    box(bm, LATCH[0] + 0.5, LATCH[1] - 0.5, LATCH[3] - 2.2, LATCH[3] - 0.5, Z_LEDGE - 0.7, Z_LEDGE - 0.15)
    absorb(ob, finish('Latch', bm, M['power'], sharp=40))
    # turntable and spindle: disc seat, hub, three clamp balls, the silver cap
    bm = bmesh.new()
    zt, zp = Z_TABLE, Z_CAP
    lathe(bm, HC, [(14.5, zc + 0.6), (14.5, zt), (14.2, zt + 0.25), (13.3, zt + 0.25), (13.1, zt), (8.2, zt), (7.5, zt + 0.5), (7.5, zt + 2.6), (6.4, zt + 3.9),
                   (4.7, zp - 0.5), (4.7, zp - 0.15), (4.45, zp), (0.0, zp)], seg=48)
    paint(bm, lambda c, n: (c.x - HC[0]) ** 2 + (c.y - HC[1]) ** 2 < 4.5 ** 2 and c.z > zp - 0.1, idx=2)
    for k in range(3):
        a = rad(90 + 120 * k)
        t = tagger(bm)
        lathe(bm, hc(7.3 * cos(a), 7.3 * sin(a)), [(0.75, zt + 1.0), (1.05, zt + 1.7), (0.75, zt + 2.4), (0.0, zt + 2.7)], seg=12)
        t(1)
    sp = finish('Spindle', bm, [M['drive'], M['chrome'], M['cap']], sharp=30, atlas='trim')
    set_origin(sp, (HC[0], HC[1], zt))
    return ob, sp


def build_rear_ports(M):
    bm = bmesh.new()
    prism(bm, rr(-40.6, -19.4, 37.4, 46.6, 0.8), 66.0, Y_PANEL - 1.7, plane='XZ')                                       # analog AV housing
    prism(bm, round_poly([(-5.5, 46.35), (17.5, 46.35), (15.1, 37.65), (-3.1, 37.65)], 0.8, n=3), 66.0, Y_PANEL - 1.7, plane='XZ')
    ob = finish('Rear Ports', bm, [M['socket'], M['dark']], sharp=35)
    b = bmesh.new()
    prism(b, rr(-38.8, -21.2, 39.2, 44.8, 0.6), 68.0, Y_PANEL, plane='XZ')
    prism(b, round_poly([(-3.4, 44.7), (15.4, 44.7), (13.6, 39.3), (-1.6, 39.3)], 0.6, n=3), 68.0, Y_PANEL, plane='XZ')
    paint(b, lambda c, n: c.y < 68.2)
    boolean(ob, b)
    bm = bmesh.new()
    box(bm, -36.6, -23.4, 67.5, Y_PANEL - 2.3, 41.4, 42.6)                        # contact tongues
    box(bm, -0.8, 12.8, 67.5, Y_PANEL - 2.3, 41.5, 42.5)
    for x in (-52.4, -47.6):                                                      # DC pins
        lathe(bm, (x, 62.7), [(1.1, 65.5), (1.1, 73.6), (0.0, 74.2)], seg=16, axis='Y')
    absorb(ob, finish('Contacts', bm, M['gold'], sharp=35))
    return ob


def build_feet(M):
    bm = bmesh.new()
    for sx in (-1, 1):
        box(bm, sx * 50.0 - 6.0, sx * 50.0 + 6.0, YF - 1.3, YF + 12.0, 0.0, ZB + 1.0)    # front pads wrap the bottom edge
        box(bm, sx * 50.0 - 6.0, sx * 50.0 + 6.0, YF - 1.3, YF + 1.0, 0.0, 6.5)
        box(bm, sx * 50.0 - 6.0, sx * 50.0 + 6.0, YR - 16.0, YR - 4.0, 0.0, ZB + 1.0)
    return finish('Feet', bm, M['rubber'], sharp=40, atlas='trim')


# ---------------------------------------------------------------- build
BODY = rrect((0.0, 0.0), 2 * W2, YR - YF, RV, n=8)
IMGS = draw_sheets()
DECALS = {'shell': decal_group('shell', ('rear', 'bottom')), 'lid': decal_group('lid', ('lid', 'lidu')),
          'face': decal_group('face', ('face',))}
INDIGO = '#463c8e'
M = {
    'indigo': mat('Indigo', INDIGO, rough=0.36, grain=0.004, grain_scale=2600.0, mottle=0.035),
    'plain': mat('Indigo Inside', INDIGO, rough=0.4, grain=0.004, grain_scale=2600.0, decals=None),
    'lid': mat('Lid', INDIGO, rough=0.36, grain=0.004, grain_scale=2600.0, mottle=0.035, decals='lid'),
    'plate': mat('Nameplate', '#09090a', rough=0.07, mottle=0.02, decals='lid'),
    'button': mat('Button', INDIGO, rough=0.36, decals=None),
    'power': mat('Power Button', '#c3c3c1', rough=0.42, grain=0.003, grain_scale=2600.0, decals=None),
    'face': mat('Faceplate', '#b7b7b2', rough=0.48, grain=0.004, grain_scale=2600.0, mottle=0.03, decals='face'),
    'black': mat('Handle', '#121213', rough=0.3, grain=0.006, grain_scale=1800.0, mottle=0.04, decals=None),
    'socket': mat('Socket', '#19191b', rough=0.5, decals=None),
    'dark': mat('Dark', '#060607', rough=0.85, decals=None),
    'drive': mat('Drive', '#131314', rough=0.52, grain=0.008, decals=None),
    'cap': mat('Spindle Cap', '#c9c9c5', rough=0.4, decals=None),
    'chrome': mat('Chrome', '#d6d6d4', rough=0.22, metal=1.0, decals=None),
    'gold': mat('Contacts', '#c9a04a', rough=0.3, metal=1.0, decals=None),
    'lens': mat('Lens', '#8496b0', rough=0.05, decals=None, ior=1.6),
    'rubber': mat('Rubber', '#111111', rough=0.9, decals=None, grain=0.02, grain_scale=600.0),
    'Power LED': flat('Power LED', '#54545e', rough=0.18, emit='#ff7a10'),
}
build_body(M)
build_lid(M)
build_buttons(M)
build_led(M)
build_faceplate(M)
build_ports(M)
build_handle(M)
build_drive(M)
build_rear_ports(M)
build_feet(M)

for o in coll.objects:
    o.select_set(False)
tris = sum(len(p.vertices) - 2 for o in coll.objects if o.type == 'MESH' for p in o.data.polygons)
print('GAMECUBE built:', len([o for o in coll.objects if o.type == 'MESH']), 'meshes,', tris, 'triangles')
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
