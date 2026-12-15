"""Sega Saturn, North American Model 1 (MK-80000, 1995, black, oval buttons) - procedural build.

Run:  blender --background --factory-startup --python <ROOT>/scripts/build.py
Saves <ROOT>/sega-saturn.blend and the decal sheets in <ROOT>/textures/src/.  No bake, no GLB (scripts/bake.py).

Sources (reference/): Sega service manual size 260 x 230 x 83 mm; US design patent D362,870 for the orthographic
proportions; Evan-Amos photos for everything else (the US Model 1 front, the same-shell Japanese Model 1 for the
rear, underside and inside).  Anything marked [?] in README.md is a best reading of those photos.

Frame: metres, Z up, origin = bottom centre.  Front (controller ports) = -Y, player's right = +X.
Everything is parented to the 'Saturn Root' empty.  Nodes the 3D app drives (hinged-lid.ts):
    'Saturn Lid'          origin on the hinge line at the rear of the lid, hinge along X: turn about X to open
    'Saturn Open Button'  sinks along -Z
    'Saturn Power Button', 'Saturn Reset Button', 'Saturn Cartridge Flap' (origin on its rear hinge),
    'Saturn Spindle' (origin on the motor axis), 'Saturn Power LED', 'Saturn Access LED' (own flat materials)
Lettering, logos, labels, panel lines and the lid's swoosh are drawn here into planar decal sheets (colour + height
in mm) that the procedural materials project from above / front / rear / below; bake.py bakes them into the atlases.
"""
import bpy, bmesh, math, os
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BLEND = os.path.join(ROOT, 'sega-saturn.blend')
SRC = os.path.join(ROOT, 'textures', 'src')
PFX = 'Saturn '
MM = 0.001
FONT_DIR = '/System/Library/Fonts/Supplemental/'
pi, sin, cos, rad = math.pi, math.sin, math.cos, math.radians

# ---------------------------------------------------------------- envelope (mm)
W2 = 130.0                 # half width
YF, YR = -115.0, 115.0     # front (centre of the bowed front), rear
BOW = 3.0                  # the front edge bows forward this much at the centre
ZD = 68.0                  # top deck at the side strips
ARCH = 4.5                 # the centre section (between the panel lines) arches up this much
XP = 95.0                  # panel lines between centre section and side strips
ZS, GAP = 45.0, 1.2        # seam between upper and lower case, and its width
XB = 54.0                  # half width of the controller-port bay
ZV0 = 24.0                # the seam drops to this height across the bay ("V" line of the front)
YBS = -66.0                # front corner blocks reach back to here
YRS = 62.0                 # rear corner blocks start here
RF, RR, RS = 10.0, 7.0, 5.0        # plan corner radii front / rear, top edge radius along the sides
BRY, BRZ = 9.0, 14.0       # front bullnose (elliptical): run in y, drop in z
LEAN = 3.0                 # the upper case's front face leans back this much from the seam up to the bullnose
RRT = 4.0                  # rear top edge radius
ZB0, RB = 1.5, 2.5         # underside between the corner pads; bottom edge radius
XREC = 127.0               # ribbed side recess of the lower case

# lid, well, drive
LID_C = (0.0, -8.0)        # the dome is highest about here
LID_WALL, LID_DOME, LID_SKIRT, LID_T = 1.5, 8.5, 3.0, 2.0
LID_GAP = 0.7
HINGE_Y = 55.6
Z_SHELF, Z_DISC, Z_KEY = 63.0, 58.5, 51.0
DISC_C = (0.0, -16.0)
TRAY_D, CART_H = 1.8, 3.0  # cartridge tray: sunk this far into the deck; the slot housing stands this high in it
CART_Y0, CART_Y1 = 90.9, 107.5

# fascia (gloss band with the buttons): straight ends on the panel lines, lower front corners rounded
XFA, FAS_RC = 94.4, 6.0
FAS_T = 1.7


def cr(d, R):
    """Drop of a quarter round of radius R at distance d in from its tangent edge."""
    return R - math.sqrt(max(R * R - (R - d) ** 2, 0.0)) if d < R else 0.0


def front_y(x):
    return YF + BOW * (x / W2) ** 2


def T(x):
    a = abs(x)
    return ZD + (ARCH * cos(pi * a / (2 * XP)) ** 2 if a < XP else 0.0)


def zv(x):
    a = abs(x)
    if a <= XB:
        return ZV0
    return ZS - (ZS - ZV0) * ((W2 - a) / (W2 - XB)) ** 1.55     # level at the corner, steepening towards the bay


def fas_rear(x):
    return -90.8 + 19.4 * (x / 94.7) ** 2


# ---------------------------------------------------------------- scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
coll = bpy.data.collections.new('Saturn')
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
    bmesh.ops.recalc_face_normals(cut_bm, faces=cut_bm.faces)
    cme = bpy.data.meshes.new('cut')
    cut_bm.to_mesh(cme)
    cut_bm.free()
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


def drop_inner(ob):
    """Delete the faces of a case half that face the other half inside the seam core (nobody can see them)."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)

    def inner():
        return [f for f in bm.faces if abs(f.normal.z) > 0.9 and ZV0 - 2 < f.calc_center_median().z / MM < ZS + 2]
    for co, no in (((124, 0, 0), (1, 0, 0)), ((-124, 0, 0), (1, 0, 0)), ((0, 98, 0), (0, 1, 0)), ((0, -106, 0), (0, 1, 0))):
        fs = inner()
        geom = list({v for f in fs for v in f.verts}) + list({e for f in fs for e in f.edges}) + fs
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector(co) * MM, plane_no=no, dist=1e-7)
    kill = []
    for f in inner():
        c = f.calc_center_median() / MM
        if abs(c.x) < 124 and -106 < c.y < 98:
            kill.append(f)
    bmesh.ops.delete(bm, geom=kill, context='FACES')
    bm.to_mesh(ob.data)
    bm.free()
    shade(ob)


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


def svg_art(sh, fname, pick, c, w, rgb, rot=0.0):
    """Ink paths pick (indices) of an SVG onto sheet sh, scaled to w mm wide and centred on c."""
    paths = [svg_shapes(fname)[i] for i in pick]
    allp = np.concatenate([q for p in paths for q in p])
    lo, hi = allp.min(0), allp.max(0)
    k, cen = w / (hi[0] - lo[0]), (lo + hi) / 2
    cr_, sr = cos(rad(rot)), sin(rad(rot))
    for p in paths:
        polys = []
        for q in p:
            d = (q - cen) * k
            polys.append(np.stack([d[:, 0] * cr_ - d[:, 1] * sr + c[0], d[:, 0] * sr + d[:, 1] * cr_ + c[1]], 1))
        sh.ink_polys(polys, rgb)


def sega_logo(sh, c, w, rgb=WHITE):
    """The SEGA logotype from reference/SEGA_logo.svg (letter strokes only: no backdrop, no (R) mark)."""
    svg_art(sh, 'SEGA_logo.svg', range(1, 10), c, w, rgb)


def planet_logo(sh, c, w, rgb=SILVER):
    """The Saturn emblem from reference/Sega_Saturn_logo.svg, w mm wide over the ring."""
    svg_art(sh, 'Sega_Saturn_logo.svg', range(4), c, w, rgb)


def saturn_wordmark(sh, c, w, rgb=SILVER):
    """The "SEGA SATURN" lettering from reference/Sega_Saturn_logo_with_text.svg (its last ten paths)."""
    n = len(svg_shapes('Sega_Saturn_logo_with_text.svg'))
    svg_art(sh, 'Sega_Saturn_logo_with_text.svg', range(n - 10, n), c, w, rgb)


def draw_sheets():
    # ---- top (x, y): lid print, fascia legends, panel lines, lid swoosh, button and flap lettering
    top = Sheet('top', 260, 230, 10, 130, 115)                # the case: panel lines, SEGA logo by the front corner
    lid = Sheet('lid', 260, 230, 10, 130, 115)                # the lid: print, slashes, swoosh
    trim = Sheet('trim', 260, 230, 10, 130, 115)              # gloss band, buttons, cartridge flap
    # sizes and places measured off the US Model 1 photos (reference/photos/us-model1-*): wordmark = 37 % of the
    # lid's width, emblem = 11 %, legends a quarter of the OPEN button's height
    saturn_wordmark(lid, (0.0, -31.0), 55.0)
    lid.ink(text('TM', 'Arial Bold.ttf', 0.9, (28.4, -29.4), align='L'), SILVER)
    planet_logo(lid, (0.0, 33.0), 17.5)
    lid.ink(text('TM', 'Arial Bold.ttf', 0.7, (8.6, 29.6), align='L'), SILVER)
    trim.ink(text('POWER', 'Copperplate.ttc', 2.0, (-42.5, -99.6), track=1.35), WHITE)
    trim.ink(text('ACCESS', 'Copperplate.ttc', 2.0, (42.5, -99.6), track=1.35), WHITE)
    sega_logo(top, (-112.0, -100.6), 19.0)                     # on the deck's front edge, left of the gloss band
    top.ink(text('TM', 'Arial Bold.ttf', 0.8, (-101.6, -98.7), align='L'), WHITE)
    ring = [tuple(q) for q in offset(LID, 4.2) if q[1] > -62.0]      # the bevel line round the lid's sides and rear
    top.relief(stroke(ring, 1.0), -0.45)
    for sx_ in (-1, 1):                                        # panel lines
        top.relief(stroke([(sx_ * XP, -111.5), (sx_ * XP, 114)], 0.8), -0.5)
        top.relief(stroke([(sx_ * XP, -20), (sx_ * 129, -20)], 0.8), -0.5)
    for k in (-1, 0, 1):                                       # the three finger slashes on the lid
        lid.relief(stroke([(k * 9.5 - 2.0, -79.6), (k * 9.5 + 2.0, -73.6)], 1.3), 0.45)
    # the swoosh: one straight, symmetric glossy groove, widest in the middle, tapering to a point at both ends.
    X, Y = lid.grid()
    yc = 2.0                                                  # straight centre line
    def sstep(t):
        t = np.clip(t, 0, 1)
        return t * t * (3 - 2 * t)
    with np.errstate(invalid='ignore'):
        xs, xm, xe = -65.0, 0.0, 65.0
        t = np.where(X < xm, (X - xs) / (xm - xs), (xe - X) / (xe - xm))
        prof = np.sin(np.clip(t, 0, 1) * math.pi / 2) ** 0.75
        wid = 8.5 * prof
        dep = 2.0 * prof
        half = np.maximum(wid / 2, 1e-3)
        u = (Y - yc) / half
        groove = dep * np.clip(1 - u * u, 0, 1) ** 0.6 * (wid > 0.05)
    lid.hgt -= groove.astype(np.float32)
    trim.relief(text('POWER', 'Arial Bold.ttf', 1.6, (-66.1, -95.7), track=1.1, rot=BTN_ROT), 0.25)
    trim.relief(text('RESET', 'Arial Bold.ttf', 1.6, (66.9, -95.7), track=1.1, rot=BTN_ROT), 0.25)
    trim.relief(text('OPEN', 'Arial Bold.ttf', 2.3, (0.0, -99.7), track=1.2, sx=1.25), 0.25)
    # cartridge door: a pill-shaped recess with the lettering standing in its front half, and the flaps' parting line
    yp = (CART_Y0 + CART_Y1) / 2
    trim.relief(poly(rrect((0.0, yp), 72.0, 6.6, 3.2)), -0.6)
    trim.relief(stroke([(-34.0, yp + 1.5), (34.0, yp + 1.5)], 0.35), -1.0)
    r = trim.cover(text('CARTRIDGE INPUT', 'Arial Bold.ttf', 1.9, (0.0, yp - 2.4), track=1.35, sx=1.3))
    trim.hgt[r[0]:r[1], r[2]:r[3]] += r[4] * 0.35

    # ---- front (x, z)
    fr = Sheet('front', 260, 90, 10, 130, 0)
    for sx_, n in ((-1, '1'), (1, '2')):
        fr.relief(text('CONTROL', 'Arial Bold.ttf', 1.5, (sx_ * 46.2, 20.4), track=1.1), 0.3)
        fr.relief(text(n, 'Arial Bold.ttf', 2.6, (sx_ * 46.2, 15.6)), 0.3)

    # ---- rear (u = -x, z): the rating label and moulded legends
    re = Sheet('rear', 260, 90, 10, 130, 0)
    lx0, lx1, lz0, lz1 = -58.0, 30.0, 8.5, 39.5                # label, in u
    re.ink(rect(lx0, lz0, lx1, lz1), (0.60, 0.61, 0.62))
    re.ink(stroke(rrect(((lx0 + lx1) / 2, (lz0 + lz1) / 2), lx1 - lx0 - 2.4, lz1 - lz0 - 2.4, 0.6), 0.3, closed=True), INK)
    sega_logo(re, (lx0 + 12.5, lz1 - 6.2), 17.0, INK)
    A, AB = 'Arial.ttf', 'Arial Bold.ttf'
    saturn_wordmark(re, (lx0 + 38.5, lz1 - 6.2), 26.0, INK)
    re.ink(text('Model No.: MK-80000', A, 2.5, (lx0 + 3.5, lz1 - 13.0), align='L'), INK)
    re.ink(text('Power Source: AC 120V 60Hz 25W', A, 2.5, (lx0 + 3.5, lz1 - 17.6), align='L'), INK)
    re.ink(text('SEGA Enterprises, Ltd.', A, 2.5, (lx0 + 3.5, lz1 - 22.2), align='L'), INK)
    re.ink(text('Serial No.', A, 2.5, (lx0 + 3.5, lz1 - 27.2), align='L'), INK)
    re.ink(rect(lx0 + 19.5, lz1 - 28.6, lx0 + 52.0, lz1 - 23.8), (0.93, 0.93, 0.92))
    re.ink(text('MADE IN JAPAN', A, 1.3, (lx0 + 55.0, lz0 + 2.2), align='L'), INK)
    for ux, pre in ((lx0 + 56.5, ''), (lx1 - 7.0, 'C')):       # listing marks
        cc = (ux, lz1 - 12.5)
        re.ink(stroke(ellipse(cc, 4.4, 4.4, n=40), 0.5, closed=True), INK)
        re.ink(text('UL', AB, 3.0, (cc[0], cc[1] - 1.5), shear=-0.25), INK)
        if pre:
            re.ink(text(pre, AB, 1.6, (cc[0] - 6.6, cc[1] - 3.6)), INK)
    for i, s in enumerate(('LISTED', '8F85', 'ENTERTAINMENT', 'MULTIPLAYER')):
        re.ink(text(s, A, 1.2, (lx0 + 62.6, lz1 - 6.6 - i * 2.2), align='L'), INK)
    re.ink(stroke(rrect((lx1 - 15.2, lz0 + 6.6), 26.0, 5.0, 0.3), 0.2, closed=True), INK)
    re.ink(text('U.S. Pat. Nos. 5,371,792; 5,460,374', A, 1.0, (lx1 - 27.4, lz0 + 7.6), align='L'), INK)
    re.relief(text('AC IN', AB, 1.8, (57.5, 35.5), track=1.1), 0.3)
    re.relief(text('COMMUNICATION', AB, 1.3, (52.5, 7.4), track=1.05), 0.3)
    re.relief(text('CONNECTOR', AB, 1.3, (52.5, 5.2), track=1.05), 0.3)
    re.relief(text('A/V OUT', AB, 1.3, (80.0, 5.6), track=1.05), 0.3)
    door = rrect((-99.0, 23.0), 52.0, 31.0, 1.5)               # battery door outline (u = -x)
    re.relief(stroke(door, 0.7, closed=True), -0.5)
    re.relief(text('OPEN', AB, 1.5, (-113.0, 31.0), track=1.1), 0.3)
    re.relief(poly([(-116.0, 29.2), (-110.0, 29.2), (-113.0, 26.4)]), 0.3)

    # ---- bottom (u = x, v = -y: read from the front with the console on its back): the caution label
    bo = Sheet('bottom', 260, 230, 8, 130, 115)
    bx0, bx1, by0, by1 = -40.0, 40.0, -8.0, 30.0
    bo.ink(rect(bx0, by0, bx1, by1), (0.12, 0.12, 0.12))
    bo.ink(stroke(rrect((0, (by0 + by1) / 2), 76.5, by1 - by0 - 3.5, 0.6), 0.3, closed=True), WHITE)
    lines = ['CAUTION: TO PREVENT ELECTRIC SHOCK, DO NOT REMOVE COVER.',
             'NO USER-SERVICEABLE PARTS INSIDE. REFER SERVICING TO',
             'QUALIFIED SERVICE PERSONNEL.',
             'This device complies with Part 15 of the FCC Rules. Operation is',
             'subject to the following two conditions: (1) this device may not',
             'cause harmful interference, and (2) this device must accept any',
             'interference received, including interference that may cause',
             'undesired operation.']
    for i, s in enumerate(lines):
        bo.ink(text(s, AB if i < 3 else A, 1.55, (bx0 + 4.0, by1 - 6.2 - i * 3.5), align='L'), WHITE)
    bo.ink(text('670-8458', A, 1.3, (bx1 - 4.0, by0 + 3.2), align='R'), WHITE)
    return {s.name: s.images() for s in (top, lid, trim, fr, re, bo)}


# ---------------------------------------------------------------- materials
def decal_group(imgs, kind):
    """Node group: projects the four decal sheets by root-space position, picked by the face direction."""
    g = bpy.data.node_groups.new(PFX + 'Decals ' + kind, 'ShaderNodeTree')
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
    w_front = math_('MULTIPLY', side, math_('LESS_THAN', NY, -0.5))
    w_rear = math_('MULTIPLY', side, math_('GREATER_THAN', NY, 0.5))
    k = 1000.0
    maps = {'top': (math_('MULTIPLY_ADD', X, k / 260, 0.5), math_('MULTIPLY_ADD', Y, k / 230, 0.5), w_top),
            'front': (math_('MULTIPLY_ADD', X, k / 260, 0.5), math_('MULTIPLY', Z, k / 90), w_front),
            'rear': (math_('MULTIPLY_ADD', X, -k / 260, 0.5), math_('MULTIPLY', Z, k / 90), w_rear),
            'bottom': (math_('MULTIPLY_ADD', X, k / 260, 0.5), math_('MULTIPLY_ADD', Y, -k / 230, 0.5), w_bot)}
    if kind != 'shell':
        maps = {kind: maps['top']}
    col = alpha = height = None
    for name, (u, v, w) in maps.items():
        uv = N('ShaderNodeCombineXYZ')
        L(u, uv.inputs[0])
        L(v, uv.inputs[1])
        ci, hi = imgs[name]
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


# ---------------------------------------------------------------- outlines shared by several parts
LID = spline(mirror_x([(0, -88), (20, -87.1), (40, -84.5), (52, -80.5), (60, -74), (65, -64), (69, -48), (72.5, -25),
                       (75, 0), (75.5, 15), (75, 30), (73, 41), (68, 49), (60, 52.8), (40, 54.2), (20, 54.7), (0, 54.8)]), 120)
# cartridge tray: a shallow trapezoid sunk into the deck, open to the rear, its front edge bowed like the lid's rear
TRAY = round_poly([(x, 82.5 - 4.0 * (x / 63.5) ** 2) for x in np.linspace(-63.5, 63.5, 15)] + [(71.5, 121.0), (-71.5, 121.0)], 4.0)
CART = rrect((0.0, (CART_Y0 + CART_Y1) / 2), 116.0, CART_Y1 - CART_Y0, 2.5)        # the slot housing standing in it
BTN_ROT = 28.0                                                 # both lens buttons lean the same way
BTN = {'Power': almond((-66.5, -95.0), 11.4, 5.2, rot=rad(BTN_ROT)),
       'Reset': almond((66.5, -95.0), 11.4, 5.2, rot=rad(BTN_ROT)),
       'Open': round_poly([(19.6, -93.6), (-19.6, -93.6), (-18.6, -101.0)]
                          + [(x, -104.0 + 3.0 * (x / 18.6) ** 2) for x in np.linspace(-15.5, 15.5, 9)] + [(18.6, -101.0)], 2.2)}
PORT = [(-13.5, 4.6), (-13.5, 0.2), (-11.3, -4.6), (11.3, -4.6), (13.5, 0.2), (13.5, 4.6)]     # controller socket (x, z)
Y_BAY = front_y(0) + 2.5
Y_REAR_BAY = 110.0
SIDE_VENTS = [(80.8 - g * 22.0 + (i - 2) * 2.9) for g in range(5) for i in range(5)]         # slot centres along y
REAR_VENTS = [(52 - g * 30 + (i - 2) * 5.0) for g in range(4) for i in range(5)]             # slot centres along x
BOT_VENTS = [(-90, -42), (-90, 0), (-90, 42), (60, -50), (60, -8), (92, -50), (92, -8), (92, 34)]
SCREWS = [(-116, -100), (116, -100), (-112, 70), (-58, 26), (64, 76)]


def stations(extra=()):
    xs = set()
    for d in (0, .08, .3, .7, 1.25, 1.9, 2.7, 3.6, 4.3, 5, 6, 7, 8.5, 10):
        xs.update((round(W2 - d, 3), round(d - W2, 3)))
    x = -116.0
    while x <= 116.0:
        xs.add(x)
        x += 4.0
    xs.update((XP, -XP, XB, -XB, 0.0))
    xs.update(extra)
    return sorted(xs)


# ---------------------------------------------------------------- upper case
def upper_profile(x):
    d = W2 - abs(x)
    yf, yr = front_y(x) + cr(d, RF), YR - cr(d, RR)
    zt, zb = T(x) - cr(d, RS), ZS + GAP / 2
    zvb = min(zv(x) + GAP / 2, zb - 0.02)
    P = [(yf + 0.5, zvb), (yf, zvb + 0.5)]
    for i in range(11):
        th = pi / 2 * (1 - i / 10)
        P.append((yf + LEAN + BRY * (1 - sin(th)), zt - BRZ * (1 - cos(th))))
    y0, y1 = yf + LEAN + BRY, yr - RRT
    for i in range(1, 10):
        P.append((y0 + (y1 - y0) * i / 10, zt))
    for i in range(6):
        th = pi / 2 * i / 5
        P.append((y1 + RRT * sin(th), zt - RRT * (1 - cos(th))))
    P += [(yr, zb + 0.5), (yr - 0.5, zb), (YBS, zb), (YBS, zvb)]
    return [(x, y, z) for y, z in P]


R_AVG = (BRY + BRZ) / 2


def z_fas(x):
    """Height of the band's lower edge on the front face: nearly level, lifting a little towards the ends."""
    return 61.0 + 2.5 * (x / XFA) ** 2


def fas_span(x, grow=0.0):
    """Band extent at x as surface distance L (0 = where the deck meets the front bullnose, <0 back over the deck,
    >0 down the bullnose): rear edge, front edge.  The band wraps over the bullnose onto the front face; its ends are
    straight cuts on the panel lines, with the two lower front corners rounded."""
    yf, zt = front_y(x) + LEAN, T(x)
    lr = (yf + BRY) - fas_rear(x) - grow
    lf = math.acos(max(-1.0, 1 - (zt - z_fas(x)) / BRZ)) * R_AVG + grow
    rc = FAS_RC + grow
    d = abs(x) - (XFA + grow - rc)
    if d > 0:
        lf -= rc - math.sqrt(max(rc * rc - d * d, 0.0))
    return lr, lf


def fascia_ring(x, grow=0.0, o_out=0.0, o_in=-FAS_T):
    """Cross-section loop (in the yz plane at x) of the gloss band: its outer skin offset by o_out along the
    surface normal, and back along the inner skin at o_in.  grow widens it all round."""
    yf, zt = front_y(x) + LEAN, T(x)
    y0 = yf + BRY
    lr, lf = fas_span(x, grow)
    skin = []
    for j in range(19):
        L = lr + (lf - lr) * j / 18
        if L <= 0:
            skin.append((y0 - L, zt, 0.0, 1.0))
        else:
            th = L / R_AVG
            ny, nz = -BRZ * sin(th), BRY * cos(th)
            l = math.hypot(ny, nz)
            skin.append((yf + BRY * (1 - sin(th)), zt - BRZ * (1 - cos(th)), ny / l, nz / l))
    outer = [(x, y + ny * o_out, z + nz * o_out) for y, z, ny, nz in skin]
    inner = [(x, y + ny * o_in, z + nz * o_in) for y, z, ny, nz in skin]
    return outer + inner[::-1]


def fascia_solid(bm, grow, o_out, o_in):
    xt, rc = XFA + grow, FAS_RC + grow
    half = [xt - rc + rc * math.sin(pi / 2 * i / 10) for i in range(1, 10)] + [xt - 0.02]   # dense round the corners
    mid = list(np.linspace(-(xt - rc), xt - rc, 45))
    xs = [-x for x in half[::-1]] + mid + half
    vr = loft(bm, [fascia_ring(x, grow, o_out, o_in) for x in xs])
    inner = {v for r in vr for v in r[len(r) // 2:]}
    for f in bm.faces:                                         # slot 1 = the skin nobody sees
        f.material_index = 1 if all(v in inner for v in f.verts) and len(f.verts) == 4 else 0
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def build_upper(M):
    bm = bmesh.new()
    loft(bm, [upper_profile(x) for x in stations()])
    ob = finish('Upper Case', bm, M['shell'])

    # cartridge tray: sunk into the deck with sloped walls, its floor following the deck's arch
    def capped(bm, outline, zf, scales=(0.6, 0.2)):
        """Rings closing an outline in to its centre at height zf(x): returns the ring list for loft + the apex."""
        c = np.mean(outline, 0)
        rings = [[(c[0] + (x - c[0]) * s, c[1] + (y - c[1]) * s, zf(c[0] + (x - c[0]) * s)) for x, y in outline] for s in scales]
        return rings, (c[0], c[1], zf(c[0]))

    bm = bmesh.new()
    inner = offset(TRAY, -1.6)
    rings = [[(x, y, 100.0) for x, y in TRAY], [(x, y, T(x) + 0.02) for x, y in TRAY],
             [(x, y, T(x) - TRAY_D) for x, y in inner]]
    more, apex = capped(bm, inner, lambda x: T(x) - TRAY_D)
    vr = loft(bm, rings + more, cap0=True, cap1=False)
    fan(bm, vr[-1], apex)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    boolean(ob, bm)

    # the slot housing standing in the tray: a rounded bar, lower at its two ends, hollow where the door sits
    bm = bmesh.new()
    top = lambda x: T(x) - TRAY_D + CART_H
    rings = [[(x, y, T(x) - TRAY_D - 1.0) for x, y in CART], [(x, y, top(x) - 0.5) for x, y in CART],
             [(x, y, top(x)) for x, y in offset(CART, -0.5)]]
    more, apex = capped(bm, offset(CART, -0.5), top)
    vr = loft(bm, rings + more, cap0=True, cap1=False)
    fan(bm, vr[-1], apex)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    boolean(ob, bm, 'UNION')

    # pockets: gloss band, lid well, cartridge door, vents
    bm = bmesh.new()
    fascia_solid(bm, 0.25, 6.0, -FAS_T - 0.25)
    prism(bm, offset(LID, LID_GAP), Z_SHELF, 100.0)
    box(bm, -47.0, 47.0, CART_Y0 + 1.0, CART_Y1 - 1.0, 62.0, 100.0)
    for sx_ in (-1, 1):                                        # the housing's two ends sit lower than the door
        box(bm, sx_ * 47.9, sx_ * 60.0, CART_Y0 - 1.0, CART_Y1 + 1.0, T(52.8) - TRAY_D + CART_H - 1.1, 100.0)
    for y in SIDE_VENTS:
        for sx_ in (-1, 1):
            box(bm, sx_ * 124.0, sx_ * 134.0, y - 0.8, y + 0.8, 48.5, 58.0)
    for x in REAR_VENTS:
        box(bm, x - 1.2, x + 1.2, 109.0, 120.0, 51.0, 61.0)
    boolean(ob, bm)
    bm = bmesh.new()                                           # the disc recess
    cyl(bm, DISC_C, 63.0, Z_DISC, 70.0, seg=96)
    boolean(ob, bm)
    bm = bmesh.new()                                           # keyhole over the turntable and the pickup's travel
    key = [(DISC_C[0] + 21 * cos(a), DISC_C[1] + 21 * sin(a)) for a in np.linspace(rad(124.8), rad(360 + 55.2), 40)]
    key += [(12.0, DISC_C[1] + 46.0), (9.0, DISC_C[1] + 49.0), (-9.0, DISC_C[1] + 49.0), (-12.0, DISC_C[1] + 46.0)]
    prism(bm, key, Z_KEY, 60.0)
    boolean(ob, bm)
    drop_inner(ob)
    return ob


def build_fascia(M):
    bm = bmesh.new()
    fascia_solid(bm, 0.0, 0.0, -FAS_T)
    ob = finish('Fascia', bm, [M['gloss'], M['gloss']], atlas='gloss', sharp=30)
    bm = bmesh.new()
    for o in BTN.values():
        prism(bm, offset(o, 0.35), 40.0, 100.0)
    boolean(ob, bm)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index == 1], context='FACES')
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.materials.pop(index=1)
    shade(ob)
    return ob


def build_buttons(M):
    obs = []
    for name, o in BTN.items():
        c = np.mean(o, 0)
        zt = T(c[0]) + (1.5 if name == 'Open' else 1.7)
        bm = bmesh.new()
        rings = [[(x, y, zt - 6.0) for x, y in o], [(x, y, zt - 0.9) for x, y in o]]
        for s, dz in ((0.97, -0.45), (0.9, -0.15), (0.72, 0.0), (0.4, 0.0 if name == 'Open' else 0.12)):
            rings.append([(c[0] + (x - c[0]) * s, c[1] + (y - c[1]) * s, zt + dz) for x, y in o])
        vr = loft(bm, rings, cap1=False)
        fan(bm, vr[-1], (c[0], c[1], zt + (0.0 if name == 'Open' else 0.18)))
        obs.append(finish(name + ' Button', bm, M['button'], atlas='gloss', sharp=50, origin=(c[0], c[1], zt)))
    return obs


def build_leds(M):
    for name, sx_ in (('Power', -1), ('Access', 1)):
        x0 = sx_ * 43.5
        th = rad(40)
        bm = bmesh.new()
        rings = []
        for o in (0.05, 0.42):
            ring = []
            for dx, dt in ((-1.9, -0.05), (1.9, -0.05), (1.9, 0.05), (-1.9, 0.05)):
                x, t = x0 + dx, th + dt
                yf, zt = front_y(x) + LEAN, T(x)
                ny, nz = -BRZ * sin(t), BRY * cos(t)
                l = math.hypot(ny, nz)
                ring.append((x, yf + BRY * (1 - sin(t)) + ny / l * o, zt - BRZ * (1 - cos(t)) + nz / l * o))
            rings.append(ring)
        loft(bm, rings)
        finish(name + ' LED', bm, M[name + ' LED'], bake=0, atlas='none')


# ---------------------------------------------------------------- lid
def dome(s):
    return LID_DOME * max(1 - (1 - s) ** 3.0, 0.0) ** (1 / 1.8)


def build_lid(M):
    C = LID_C
    bm = bmesh.new()
    S = [0.0, 0.004, 0.012, 0.028, 0.05, 0.08, 0.12, 0.17, 0.23, 0.3, 0.38, 0.47, 0.57, 0.68, 0.8, 0.92]
    rings = [[(x, y, T(x) - LID_SKIRT) for x, y in LID]]
    for s in S:
        rings.append([(C[0] + (x - C[0]) * (1 - s), C[1] + (y - C[1]) * (1 - s),
                       T(C[0] + (x - C[0]) * (1 - s)) + LID_WALL + dome(s)) for x, y in LID])
    vo = loft(bm, rings, cap0=False, cap1=False)
    fan(bm, vo[-1], (C[0], C[1], T(C[0]) + LID_WALL + dome(1.0)))
    IN = offset(LID, -LID_T)
    rin = [[(x, y, T(x) - LID_SKIRT) for x, y in IN], [(x, y, T(x) - 0.6) for x, y in IN]]
    for s in S[3:]:
        rin.append([(C[0] + (x - C[0]) * (1 - s), C[1] + (y - C[1]) * (1 - s),
                     max(T(C[0] + (x - C[0]) * (1 - s)) + LID_WALL + dome(s) - LID_T, T(x) - 0.6)) for x, y in IN])
    vi = loft(bm, rin, cap0=False, cap1=False)
    fan(bm, vi[-1], (C[0], C[1], T(C[0]) + LID_WALL + dome(1.0) - LID_T))
    n = len(LID)
    for i in range(n):                                         # the rim joining outer and inner skins
        bm.faces.new((vo[0][i], vo[0][(i + 1) % n], vi[0][(i + 1) % n], vi[0][i]))
    for f in bm.faces:
        f.material_index = 0
    for ring in vi:
        for v in ring:
            for f in v.link_faces:
                f.material_index = 1
    for i in range(n):
        for f in vo[0][i].link_faces:
            if all(v in vo[0] or v in vo[1] for v in f.verts):
                f.material_index = 0

    # underside: a stiffening ring and four ribs
    def under(x, y):
        s = 1 - max(abs(x - C[0]) / 75.0, abs(y - C[1]) / 71.0)
        return T(x) + LID_WALL + dome(max(min(s * 1.2, 1.0), 0.0)) - LID_T

    tag = tagger(bm)
    for r0, r1 in ((23.0, 24.6),):
        rr = []
        for r, dz in ((r0, 0.3), (r0, -2.2), (r1, -2.2), (r1, 0.3)):
            rr.append([(DISC_C[0] + r * cos(a), DISC_C[1] + r * sin(a), under(DISC_C[0] + r * cos(a), DISC_C[1] + r * sin(a)) + dz)
                       for a in np.linspace(0, 2 * pi, 48, endpoint=False)])
        vr = loft(bm, rr + rr[:1], cap0=False, cap1=False)
    for a in (45, 135, 225, 315):
        ca, sa = cos(rad(a)), sin(rad(a))
        rib = []
        for r in (24.0, 34.0, 44.0, 52.0):
            x, y = DISC_C[0] + r * ca, DISC_C[1] + r * sa
            z = under(x, y)
            rib.append([(x - sa * 0.8, y + ca * 0.8, z + 0.3), (x - sa * 0.8, y + ca * 0.8, z - 1.6),
                        (x + sa * 0.8, y - ca * 0.8, z - 1.6), (x + sa * 0.8, y - ca * 0.8, z + 0.3)])
        loft(bm, rib)
    tag(1)
    hz = T(0) - 0.2
    return finish('Lid', bm, [M['lid'], M['lid_in']], origin=(0.0, HINGE_Y, hz), atlas='lid', sharp=40)


# ---------------------------------------------------------------- lower case
def lower_profile(x):
    d, a = W2 - abs(x), abs(x)
    yf, yr = front_y(x) + cr(d, RF), YR - cr(d, RR)
    zt = ZS - GAP / 2
    zvt = min(zv(x) - GAP / 2, zt - 0.02)
    e = cr(d, RB)
    zbf = (ZB0 if a < 55 else 0.0 if a > 56 else ZB0 * (56 - a)) + e
    zbr = (ZB0 if a < 61 else 0.0 if a > 62 else ZB0 * (62 - a)) + e
    P = [(yf, zvt - 0.5), (yf + 0.5, zvt), (YBS, zvt), (YBS, zt), (yr - 0.5, zt), (yr, zt - 0.5)]
    for i in range(5):
        th = pi / 2 * i / 4
        P.append((yr - RB * (1 - cos(th)), zbr + RB * (1 - sin(th))))
    P += [(YRS + 1.0, zbr), (YRS, ZB0 + e), (YBS, ZB0 + e), (YBS - 1.0, zbf)]
    for i in range(5):
        th = pi / 2 * (1 - i / 4)
        P.append((yf + 2.0 + RB * (1 - cos(th)), zbf + RB * (1 - sin(th))))
    return [(x, y, z) for y, z in P]


def build_lower(M):
    bm = bmesh.new()
    loft(bm, [lower_profile(x) for x in stations((55, -55, 56, -56, 61, -61, 62, -62))])
    ob = finish('Lower Case', bm, M['shell'])
    bm = bmesh.new()
    for sx_ in (-1, 1):                                        # ribbed side recesses
        box(bm, sx_ * XREC, sx_ * 140.0, YBS, YRS, -5.0, 60.0)
    box(bm, -XB, XB, -125.0, Y_BAY, 3.6, 60.0)                 # controller-port bay
    box(bm, -118.0, 66.0, Y_REAR_BAY, 125.0, 3.6, 60.0)        # rear connector bay
    boolean(ob, bm)
    bm = bmesh.new()
    for sx_ in (-1, 1):
        prism(bm, [(sx_ * 24.5 + x, 15.6 + z) for x, z in PORT], Y_BAY - 1.0, Y_BAY + 10.0, plane='XZ')
    box(bm, -63.0, -42.0, Y_REAR_BAY - 9.0, Y_REAR_BAY + 1.0, 11.0, 19.5)       # communication connector
    cyl(bm, (-80.0, 15.5), 7.2, Y_REAR_BAY - 9.0, Y_REAR_BAY + 1.0, axis='Y')   # A/V out
    prism(bm, rrect((-78.0, 34.6), 23.0, 13.6, 2.0), Y_REAR_BAY - 10.0, Y_REAR_BAY + 1.0, plane='XZ')   # AC inlet
    for cx, cy in BOT_VENTS:
        for i in range(7):
            box(bm, cx - 9.0, cx + 9.0, cy + (i - 3) * 4.2 - 1.0, cy + (i - 3) * 4.2 + 1.0, -2.0, 6.0)
    for cx, cy in SCREWS:
        cyl(bm, (cx, cy), 3.2, -2.0, 9.0, seg=20)
    boolean(ob, bm)

    # ribs in the side recesses, and the core that closes the seam between the two cases
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    y = YBS + 2.2
    while y < YRS - 1.5:
        for sx_ in (-1, 1):
            box(bm, sx_ * (XREC - 0.8), sx_ * (XREC + 1.5), y - 0.8, y + 0.8, 2.3, ZS - GAP / 2 - 0.12)
        y += 3.2
    bm.to_mesh(ob.data)
    bm.free()
    drop_inner(ob)
    # seam core: walls set just inside the outline, so the gap between the two cases never shows daylight
    bm = bmesh.new()
    bm.from_mesh(ob.data)

    def wall(a, b, z0a, z1a, z0b, z1b, out):
        vs = [bm.verts.new(Vector(p) * MM) for p in ((a[0], a[1], z0a), (b[0], b[1], z0b), (b[0], b[1], z1b), (a[0], a[1], z1a))]
        f = bm.faces.new(vs)
        f.normal_update()
        if f.normal.dot(Vector(out)) < 0:
            f.normal_flip()
    for sx_ in (-1, 1):
        wall((sx_ * 125.3, YBS), (sx_ * 125.3, 108.0), 42.5, 47.5, 42.5, 47.5, (sx_, 0, 0))
        wall((sx_ * 125.3, -109.0), (sx_ * 125.3, YBS), zv(125.3) - 3.0, zv(125.3) + 3.0, 42.5, 47.5, (sx_, 0, 0))
    wall((-125.3, 108.0), (125.3, 108.0), 42.5, 47.5, 42.5, 47.5, (0, 1, 0))
    xs = [x for x in stations() if abs(x) <= 126.0]
    for a, b in zip(xs, xs[1:]):
        wall((a, front_y(a) + 4.6), (b, front_y(b) + 4.6), zv(a) - 2.0, zv(a) + 2.0, zv(b) - 2.0, zv(b) + 2.0, (0, -1, 0))
    bm.to_mesh(ob.data)
    bm.free()
    shade(ob)
    return ob


# ---------------------------------------------------------------- small parts
def frame(bm, outer, inner, y0, y1, plane='XZ'):
    """A tube between two outlines of equal point count (a connector shell)."""
    def p3(p, y):
        return (p[0], y, p[1]) if plane == 'XZ' else (p[0], p[1], y)
    rings = [[p3(p, y0) for p in outer], [p3(p, y1) for p in outer], [p3(p, y1) for p in inner], [p3(p, y0) for p in inner]]
    loft(bm, rings + rings[:1], cap0=False, cap1=False)


def build_ports(M):
    """Controller sockets, front."""
    bm = bmesh.new()
    tag = tagger(bm)
    for sx_ in (-1, 1):
        c = (sx_ * 24.5, 15.6)
        i_ = [(c[0] + x * 0.93, c[1] + z * 0.84) for x, z in PORT]
        frame(bm, [(c[0] + x * 0.985, c[1] + z * 0.96) for x, z in PORT], i_, Y_BAY + 8.0, Y_BAY + 1.3)
        tag(0)
        box(bm, c[0] - 12.4, c[0] + 12.4, Y_BAY + 7.0, Y_BAY + 8.4, c[1] - 4.2, c[1] + 4.2)     # back wall
        box(bm, c[0] - 10.2, c[0] + 10.2, Y_BAY + 1.2, Y_BAY + 7.5, c[1] - 0.2, c[1] + 1.5)     # contact tongue
        tag(1)
        for k in range(9):
            x = c[0] + (k - 4) * 2.05
            box(bm, x - 0.6, x + 0.6, Y_BAY + 1.6, Y_BAY + 7.2, c[1] - 0.65, c[1] - 0.18)
        tag(2)
    return finish('Controller Ports', bm, [M['nickel'], M['insert'], M['gold']], sharp=30)


def build_rear(M):
    """Rear connectors: AC inlet, communication connector, A/V out."""
    bm = bmesh.new()
    tag = tagger(bm)
    y = Y_REAR_BAY                                             # communication connector: shell + tongue
    o = rrect((-52.5, 15.25), 20.6, 8.1, 0.8)
    frame(bm, o, [(-52.5 + (x + 52.5) * 0.93, 15.25 + (z - 15.25) * 0.84) for x, z in o], y - 8.0, y + 0.45)
    cyl(bm, (-80.0, 15.5), 6.9, y - 8.0, y + 0.45, axis='Y', seg=32)
    tag(0)
    box(bm, -62.0, -43.0, y - 8.4, y - 7.0, 11.6, 19.0)
    box(bm, -60.6, -44.4, y - 7.5, y - 1.2, 14.2, 16.0)
    cyl(bm, (-80.0, 15.5), 5.9, y - 1.6, y + 0.9, axis='Y', seg=32)                 # DIN insert
    prism(bm, rrect((-78.0, 34.6), 21.8, 12.4, 1.6), y - 9.6, y - 7.4, plane='XZ')  # AC inlet floor
    tag(1)
    for k in range(8):
        x = -52.5 + (k - 3.5) * 1.9
        box(bm, x - 0.55, x + 0.55, y - 7.2, y - 1.6, 16.0, 16.45)
    tag(2)
    for x in (-83.0, -73.0):                                   # AC blades
        box(bm, x - 0.9, x + 0.9, y - 8.0, y - 1.5, 31.6, 37.6)
    for x in (-93.0, -63.0):                                   # the inlet's two screws
        cyl(bm, (x, 34.6), 1.9, y - 0.3, y + 0.75, axis='Y', seg=16)
    tag(0)
    o = rrect((-78.0, 34.6), 37.0, 16.8, 2.2)                  # inlet plate
    frame(bm, o, rrect((-78.0, 34.6), 22.6, 13.2, 1.9), y - 6.0, y + 0.5)
    tag(3)
    box(bm, 105.0, 121.0, YR - 0.6, YR + 0.9, 37.2, 39.4)
    tag(3)
    return finish('Rear Connectors', bm, [M['nickel'], M['insert'], M['gold'], M['grey']], sharp=30)


def build_flap(M):
    """Cartridge slot door: one bar filling the housing, its top following the deck's arch (the pill-shaped
    recess and the lettering are relief on the trim sheet)."""
    bm = bmesh.new()
    y0, y1 = CART_Y0 + 1.25, CART_Y1 - 1.25
    top = lambda x: T(x) - TRAY_D + CART_H + 0.25
    rings = []
    for x in np.linspace(-46.7, 46.7, 25):
        z = top(x)
        rings.append([(x, y0, z - 4.0), (x, y0, z - 0.5), (x, y0 + 0.6, z), (x, y1 - 0.6, z), (x, y1, z - 0.5), (x, y1, z - 4.0)])
    loft(bm, rings)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return finish('Cartridge Flap', bm, M['flap'], origin=(0.0, y1, top(0.0) - 0.5), sharp=30)


def build_drive(M):
    bm = bmesh.new()
    tag = tagger(bm)
    cx, cy = DISC_C
    box(bm, cx - 30.0, cx + 30.0, cy - 30.0, cy + 56.0, Z_KEY - 3.0, Z_KEY + 1.1)       # deck
    box(bm, cx - 9.5, cx + 9.5, cy + 24.5, cy + 43.5, Z_KEY + 0.8, Z_KEY + 5.4)         # pickup
    cyl(bm, (cx, cy + 34.0), 4.0, Z_KEY + 5.0, Z_KEY + 6.0, seg=24)
    tag(0)
    cyl(bm, (cx, cy + 34.0), 2.5, Z_KEY + 5.6, Z_KEY + 6.6, seg=24, r2=2.1)              # lens
    tag(1)
    ob = finish('Drive', bm, [M['drive'], M['lens']], sharp=30)

    bm = bmesh.new()                                           # turntable: platter, hub, three clamp balls
    tag = tagger(bm)
    prof = [(14.6, Z_KEY + 0.9), (14.6, 59.6), (13.9, 60.3), (7.5, 60.3), (7.5, 62.6), (6.6, 63.4), (2.4, 63.4), (2.4, 62.2)]
    seg = 48
    rings = [[(cx + r * cos(a), cy + r * sin(a), z_) for a in np.linspace(0, 2 * pi, seg, endpoint=False)] for r, z_ in prof]
    vr = loft(bm, rings, cap0=True, cap1=False)
    fan(bm, vr[-1], (cx, cy, 62.2))
    tag(0)
    for k in range(3):
        a = rad(90 + k * 120)
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=1.25 * MM,
                                  matrix=Matrix.Translation(Vector((cx + 7.3 * cos(a), cy + 7.3 * sin(a), 61.6)) * MM))
    cyl(bm, (cx, cy), 1.5, 62.0, 63.0, seg=16)
    tag(1)
    sp = finish('Spindle', bm, [M['drive'], M['nickel']], origin=(cx, cy, 60.3), sharp=30)
    return ob, sp


def build_feet(M):
    bm = bmesh.new()
    for sx_ in (-1, 1):
        for cy in (-97.0, 93.0):
            prism(bm, rrect((sx_ * 97.0, cy), 22.0, 11.0, 1.2), -1.2, 0.5)
    return finish('Feet', bm, M['rubber'], sharp=40)


# ---------------------------------------------------------------- build
_imgs = draw_sheets()
DECALS = {k: decal_group(_imgs, k) for k in ('shell', 'lid', 'trim')}
M = {
    'shell': mat('Case', '#18181a', rough=0.56, grain=0.022, grain_scale=1100.0, mottle=0.035),
    'gloss': mat('Gloss', '#0b0b0c', rough=0.11, mottle=0.03, decals='trim'),
    'lid': mat('Lid', '#171718', rough=0.4, grain=0.012, grain_scale=1300.0, mottle=0.03, decals='lid', scoop_gloss=0.1),
    'lid_in': mat('Lid Inside', '#1a1a1b', rough=0.5, grain=0.015, decals=None),
    'button': mat('Button', '#252527', rough=0.36, mottle=0.03, decals='trim'),
    'flap': mat('Flap', '#191a1b', rough=0.44, grain=0.012, grain_scale=1400.0, decals='trim'),
    'nickel': mat('Nickel', '#b9b9b6', rough=0.34, metal=1.0, decals=None, mottle=0.05),
    'gold': mat('Gold', '#c9a04a', rough=0.3, metal=1.0, decals=None),
    'insert': mat('Insert', '#0c0c0c', rough=0.5, decals=None),
    'grey': mat('Inlet', '#232324', rough=0.5, decals=None, grain=0.01),
    'rubber': mat('Rubber', '#131313', rough=0.9, decals=None, grain=0.03, grain_scale=500.0),
    'drive': mat('Drive', '#111112', rough=0.48, decals=None, grain=0.012),
    'lens': mat('Lens', '#16263f', rough=0.06, decals=None, ior=1.6),
    'Power LED': flat('Power LED', '#030a04', rough=0.15, emit='#30ff50'),
    'Access LED': flat('Access LED', '#0c0502', rough=0.15, emit='#ff7a1e'),
}
build_upper(M)
build_fascia(M)
build_buttons(M)
build_leds(M)
build_lid(M)
build_lower(M)
build_ports(M)
build_rear(M)
build_flap(M)
build_drive(M)
build_feet(M)

for o in coll.objects:
    o.select_set(False)
tris = sum(len(p.vertices) - 2 for o in coll.objects if o.type == 'MESH' for p in o.data.polygons)
print('SATURN built:', len([o for o in coll.objects if o.type == 'MESH']), 'meshes,', tris, 'triangles')
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
