"""ASUS TX97-XE (PCB REV 3.01, 1997) bare motherboard - procedural build for Blender 5.x.

Run:  /Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup \
          --python <ROOT>/scripts/build.py
Builds every TX97_ datablock from scratch and saves <ROOT>/asus-tx97-xe.blend.
No bake, no export, no render.  The old ASUS_TX97-XE.blend is not touched.

All positions come from reference/SPECS.md (measured off reference/top.png, +-1 mm).
Board coordinates used in the tables below:
    xl = mm from the left (ISA) edge, yr = mm in from the rear (I/O) edge, z = mm above the PCB top.
Scene frame: metres; origin = PCB centre at mid thickness; +x toward the PS/2 corner,
+y toward the rear (I/O) edge, +z up from the component side.   x = xl-152.5, y = 106.5-yr.

HEIGHTS ARE PROVISIONAL (SPECS section 8): no photo shows them.  Every height lives in the
H_* constants below so they can be corrected in one place once datasheets are checked.

Texturing: the PCB top/bottom use reference/top.png / bottom.png.  Low parts (chips, labels,
battery) get their TOP face UV-projected onto top.png so the markings come from the photo.
Movable parts: TX97_Socket7_Lever (origin on the cam axis, rotate about local Y) and the
TX97_DIMMn_Ejector_L/R objects (origin on their pivots, rotate about local Y).
"""
import bpy, bmesh, math, os
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REF = os.path.join(ROOT, 'reference')
BLEND = os.path.join(ROOT, 'asus-tx97-xe.blend')
PFX = 'TX97_'
MM = 0.001

# ------------------------------------------------------------------ board
BW, BD, BT = 305.0, 213.0, 1.6
HOLE_R = 2.0
HOLES = [(17.4, 9.8), (95.4, 9.7), (141.3, 9.6), (300.8, 32.3), (16.8, 164.6),
         (141.7, 164.7), (298.5, 164.7), (16.9, 201.4), (141.7, 201.5)]   # H1 is a slot

# ------------------------------------------------------------------ provisional heights (mm)
H_ISA = 13.5
H_PCI = 11.4
H_SIMM, H_SIMM_POST = 7.5, 15.0
H_DIMM, H_DIMM_EJ = 9.0, 13.0
H_S7 = 5.0
H_ATX = 12.8
H_BOXHDR = 9.0
H_DSUB_STACK = 30.0
H_USB = 15.6
H_PS2 = 27.0
H_ECAP = 12.0
IO_FACE = -2.5          # yr of the USB / PS/2 faces and the D-sub flange (overhangs the rear edge)
DSUB_SHELL = 6.0        # how far the D-sub shells stand out past the flange


# ------------------------------------------------------------------ helpers
def V(xl, yr, z):
    return Vector(((xl - BW / 2) * MM, (BD / 2 - yr) * MM, (BT / 2 + z) * MM))


def lin(hexcol):
    def f(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    h = hexcol.lstrip('#')
    return tuple(f(int(h[i:i + 2], 16)) for i in (0, 2, 4))


MATS = {}
PHOTO = {}          # material name -> 'top' | 'bottom' (planar projection onto the board photo)


def mat(name, color, metal=0.0, rough=0.5, image=None, photo=None):
    m = bpy.data.materials.new(PFX + name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (*lin(color), 1)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    if image:
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = image
        t.location = (-320, 300)
        nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    m.diffuse_color = (*lin(color), 1)
    MATS[name] = m
    if photo:
        PHOTO[m.name] = photo
    return m


COLL = {}
ROOT_OB = None


def coll(name):
    if name not in COLL:
        c = bpy.data.collections.new(PFX + name)
        bpy.context.scene.collection.children.link(c)
        COLL[name] = c
    return COLL[name]


class B:
    """Mesh builder working in board coordinates (xl, yr, z)."""

    def __init__(self, name, collection, origin=None):
        self.name, self.coll = PFX + name, collection
        self.bm = bmesh.new()
        self.mats, self.up, self.origin = [], [], (V(*origin) if origin else None)

    def mi(self, name):
        m = MATS[name]
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def face(self, pts, m, smooth=False, up=False):
        f = self.bm.faces.new([self.bm.verts.new(V(*p)) for p in pts])
        f.material_index = self.mi(m)
        f.smooth = smooth
        if up:
            self.up.append(f)
        return f

    def box(self, x0, x1, y0, y1, z0, z1, m, top=None):
        vs = [self.bm.verts.new(V(*p)) for p in [
            (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
            (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]]
        i = self.mi(m)
        for q in [(0, 1, 2, 3), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
            self.bm.faces.new([vs[k] for k in q]).material_index = i
        f = self.bm.faces.new([vs[k] for k in (4, 5, 6, 7)])
        f.material_index = self.mi(top) if top else i

    def _ring(self, axis, c, r, a, n, ph=0.0):
        out = []
        for k in range(n):
            t = 2 * math.pi * k / n + ph
            u, v = r * math.cos(t), r * math.sin(t)
            if axis == 'z':
                out.append((c[0] + u, c[1] + v, a))
            elif axis == 'y':
                out.append((c[0] + u, a, c[1] + v))
            else:
                out.append((a, c[0] + u, c[1] + v))
        return out

    def cyl(self, c, r, a0, a1, m, n=16, top=None, axis='z', smooth=True, ph=0.0):
        """Cylinder along `axis` from a0 to a1.  c = (xl, yr) for z, (xl, z) for y, (yr, z) for x."""
        p0, p1 = self._ring(axis, c, r, a0, n, ph), self._ring(axis, c, r, a1, n, ph)
        i = self.mi(m)
        v0 = [self.bm.verts.new(V(*p)) for p in p0]
        v1 = [self.bm.verts.new(V(*p)) for p in p1]
        for k in range(n):
            j = (k + 1) % n
            f = self.bm.faces.new([v0[k], v0[j], v1[j], v1[k]])
            f.material_index, f.smooth = i, smooth
        self.face(p0, m)
        self.face(p1, top or m)

    def prism_y(self, pts, y0, y1, m):
        """Polygon given as (xl, z) points, extruded from yr=y0 to yr=y1."""
        n = len(pts)
        self.face([(x, y0, z) for x, z in pts], m)
        self.face([(x, y1, z) for x, z in pts], m)
        for k in range(n):
            (xa, za), (xb, zb) = pts[k], pts[(k + 1) % n]
            self.face([(xa, y0, za), (xb, y0, zb), (xb, y1, zb), (xa, y1, za)], m)

    def shell_y(self, outer, inner, yf, yb, depth, m, m_in):
        """Hollow connector shell: front rim at yr=yf, back at yr=yb, insert face `depth` behind the rim."""
        n = len(outer)
        for k in range(n):
            j = (k + 1) % n
            (ox, oz), (px, pz), (ix, iz), (jx, jz) = outer[k], outer[j], inner[k], inner[j]
            self.face([(ox, yf, oz), (px, yf, pz), (jx, yf, jz), (ix, yf, iz)], m)
            self.face([(ox, yf, oz), (px, yf, pz), (px, yb, pz), (ox, yb, oz)], m)
            self.face([(ix, yf, iz), (jx, yf, jz), (jx, yf + depth, jz), (ix, yf + depth, iz)], m)
        self.face([(x, yf + depth, z) for x, z in inner], m_in)

    def torus(self, xl, yr, R, r, m, nu=24, nv=10):
        i = self.mi(m)
        g = [[self.bm.verts.new(V(xl + (R + r * math.cos(2 * math.pi * b / nv)) * math.cos(2 * math.pi * a / nu),
                                   yr + (R + r * math.cos(2 * math.pi * b / nv)) * math.sin(2 * math.pi * a / nu),
                                   r + r * math.sin(2 * math.pi * b / nv)))
              for b in range(nv)] for a in range(nu)]
        for a in range(nu):
            for b in range(nv):
                f = self.bm.faces.new([g[a][b], g[(a + 1) % nu][b], g[(a + 1) % nu][(b + 1) % nv], g[a][(b + 1) % nv]])
                f.material_index, f.smooth = i, True

    def finish(self):
        bm = self.bm
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.normal_update()
        for f in self.up:
            if f.is_valid and f.normal.z < 0:
                f.normal_flip()
        uv = bm.loops.layers.uv.new('UVMap')
        names = [m.name for m in self.mats]
        for f in bm.faces:
            side = PHOTO.get(names[f.material_index]) if names else None
            if side:
                for l in f.loops:
                    u = l.vert.co.x / MM / BW + 0.5
                    l[uv].uv = ((1 - u) if side == 'bottom' else u, l.vert.co.y / MM / BD + 0.5)
        if self.origin:
            bmesh.ops.translate(bm, verts=bm.verts, vec=-self.origin)
        me = bpy.data.meshes.new(self.name)
        bm.to_mesh(me)
        bm.free()
        for m in self.mats:
            me.materials.append(m)
        ob = bpy.data.objects.new(self.name, me)
        if self.origin:
            ob.location = self.origin
        self.coll.objects.link(ob)
        ob.parent = ROOT_OB
        return ob


def circle2(cx, cy, r, n=20):
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


# ------------------------------------------------------------------ scene and materials
def setup():
    global ROOT_OB
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.length_unit = 'MILLIMETERS'
    ROOT_OB = bpy.data.objects.new(PFX + 'Root', None)
    ROOT_OB.empty_display_size = 0.02
    coll('PCB').objects.link(ROOT_OB)

    top = bpy.data.images.load(os.path.join(REF, 'top.png'))
    bot = bpy.data.images.load(os.path.join(REF, 'bottom.png'))
    top.name, bot.name = PFX + 'top', PFX + 'bottom'

    mat('PCB_Top', '#705e4f', rough=0.35, image=top, photo='top')
    mat('PCB_Bottom', '#6b5a48', rough=0.35, image=bot, photo='bottom')
    mat('PCB_Edge', '#8c8a5e', rough=0.6)
    mat('PhotoTop', '#303030', rough=0.55, image=top, photo='top')     # part tops projected from the photo
    mat('Black', '#101012', rough=0.5)
    mat('ChipBlack', '#1b1c1f', rough=0.6)
    mat('White', '#d9d9d2', rough=0.5)
    mat('Ivory', '#d5d2bd', rough=0.5)
    mat('Cream', '#cfccb8', rough=0.5)
    mat('Nylon', '#e4e2d6', rough=0.45)
    mat('Blue', '#1f4fa8', rough=0.45)
    mat('Tin', '#c9c9c4', metal=1.0, rough=0.35)
    mat('Nickel', '#c2c0b8', metal=1.0, rough=0.28)
    mat('Steel', '#b8b8b8', metal=1.0, rough=0.3)
    mat('Gold', '#d6a544', metal=1.0, rough=0.3)
    mat('Copper', '#b8693a', metal=1.0, rough=0.4)
    mat('GreenTape', '#3f7a4c', rough=0.5)
    mat('CapSleeve', '#17181c', rough=0.4)
    mat('CapTop', '#c8c8c8', metal=1.0, rough=0.3)
    mat('Dark', '#050505', rough=0.8)


# ------------------------------------------------------------------ PCB
def build_pcb():
    outer = [(0, 0), (BW, 0), (BW, BD), (0, BD)]
    loops = [outer]
    for k, (hx, hy) in enumerate(HOLES):
        if k == 0:      # H1: figure-8 slot, modelled as a 7 x 4 mm stadium
            pts = []
            for a in range(10):
                t = -math.pi / 2 + math.pi * a / 9
                pts.append((hx + 1.5 + HOLE_R * math.cos(t), hy + HOLE_R * math.sin(t)))
            for a in range(10):
                t = math.pi / 2 + math.pi * a / 9
                pts.append((hx - 1.5 + HOLE_R * math.cos(t), hy + HOLE_R * math.sin(t)))
            loops.append(pts)
        else:
            loops.append(circle2(hx, hy, HOLE_R))
    co, faces, n = [], [], 0
    for lp in loops:
        co += [Vector(p) for p in lp]
        faces.append(list(range(n, n + len(lp))))
        n += len(lp)
    vo, _, fo, ov, _, _ = delaunay_2d_cdt(co, [], faces, 4, 1e-6)
    remap = {}
    for i, src in enumerate(ov):
        for s in src:
            remap[s] = i
    b = B('PCB', coll('PCB'))
    bm = b.bm
    vt = [bm.verts.new(V(p.x, p.y, 0)) for p in vo]
    vb = [bm.verts.new(V(p.x, p.y, -BT)) for p in vo]
    it, ib, ie, ih = b.mi('PCB_Top'), b.mi('PCB_Bottom'), b.mi('PCB_Edge'), b.mi('Tin')
    for f in fo:
        bm.faces.new([vt[k] for k in f]).material_index = it
        bm.faces.new([vb[k] for k in reversed(f)]).material_index = ib
    for li, lp in enumerate(faces):
        for k in range(len(lp)):
            a, c = remap[lp[k]], remap[lp[(k + 1) % len(lp)]]
            f = bm.faces.new([vt[a], vt[c], vb[c], vb[a]])
            f.material_index = ie if li == 0 else ih
            f.smooth = li > 0
    return b.finish()


# ------------------------------------------------------------------ card slots and memory
def slot_body(b, x0, x1, y0, y1, h, slot_w, floor, sections, m, pitch, contact_h):
    """Housing with an open slot along yr.  sections = [(yr_start, n_positions), ...]; gaps become key bars."""
    xc = (x0 + x1) / 2
    b.box(x0, xc - slot_w / 2, y0, y1, 0, h, m)
    b.box(xc + slot_w / 2, x1, y0, y1, 0, h, m)
    b.box(xc - slot_w / 2, xc + slot_w / 2, y0, y1, 0, floor, m)
    edges = [y0] + [v for s, n in sections for v in (s, s + n * pitch)] + [y1]
    for k in range(0, len(edges), 2):       # end blocks and key bars
        b.box(xc - slot_w / 2, xc + slot_w / 2, edges[k], edges[k + 1], floor, h, m)
    for s, n in sections:
        for k in range(n):
            yc = s + (k + 0.5) * pitch
            for sgn in (-1, 1):
                xa, xb = xc + sgn * slot_w / 2, xc + sgn * (slot_w / 2 - 0.35)
                b.box(min(xa, xb), max(xa, xb), yc - pitch * 0.3, yc + pitch * 0.3, floor, contact_h, 'Gold')


def slot_body_x(b, x0, x1, y0, y1, h, slot_w, floor, sections, m, pitch, contact_h, yoff=0.0):
    """Same as slot_body but with the slot running along xl (memory sockets)."""
    yc = (y0 + y1) / 2 + yoff
    b.box(x0, x1, y0, yc - slot_w / 2, 0, h, m)
    b.box(x0, x1, yc + slot_w / 2, y1, 0, h, m)
    b.box(x0, x1, yc - slot_w / 2, yc + slot_w / 2, 0, floor, m)
    edges = [x0] + [v for s, n in sections for v in (s, s + n * pitch)] + [x1]
    for k in range(0, len(edges), 2):
        b.box(edges[k], edges[k + 1], yc - slot_w / 2, yc + slot_w / 2, floor, h, m)
    for s, n in sections:
        for k in range(n):
            xc = s + (k + 0.5) * pitch
            for sgn in (-1, 1):
                ya, yb = yc + sgn * slot_w / 2, yc + sgn * (slot_w / 2 - 0.3)
                b.box(xc - pitch * 0.3, xc + pitch * 0.3, min(ya, yb), max(ya, yb), floor, contact_h, 'Gold')


def build_slots():
    c = coll('Slots')
    for n, xc in zip((4, 3, 2, 1), (4.5, 24.8, 45.5, 66.2)):          # 16-bit ISA: 62 + 36 contacts
        b = B(f'ISA{n}', c)
        slot_body(b, xc - 4.5, xc + 4.5, 19.5, 160.0, H_ISA, 2.2, 4.0,
                  [(24.8, 31), (24.8 + 31 * 2.54 + 5.5, 18)], 'Black', 2.54, H_ISA - 1.5)
        b.finish()
    for n, xc in zip((4, 3, 2, 1), (80.7, 101.0, 121.7, 142.4)):      # 32-bit 5 V PCI: 49 + key + 11 positions
        b = B(f'PCI{n}', c)
        slot_body(b, xc - 4.0, xc + 4.0, 36.4, 122.5, H_PCI, 1.9, 3.5,
                  [(40.1, 49), (40.1 + 51 * 1.27, 11)], 'White', 1.27, H_PCI - 1.2)
        b.finish()


def build_memory():
    c = coll('Memory')
    for n, yc in zip((4, 3, 2, 1), (43.5, 53.7, 63.9, 74.1)):         # 72-pin SIMM, vertical
        b = B(f'SIMM{n}', c)
        x0, x1, xm = 189.0, 303.5, 246.25
        slot_body_x(b, x0 + 6, x1 - 6, yc - 3.8, yc + 3.8, H_SIMM, 1.5, 2.5,
                    [(xm - 1.5 - 36 * 1.27, 36), (xm + 1.5, 36)], 'Cream', 1.27, H_SIMM - 1.0, yoff=-0.8)
        for xa, xb, s in ((x0, x0 + 6, 1), (x1 - 6, x1, -1)):         # end posts with tin retention clips
            b.box(xa, xb, yc - 3.8, yc + 3.8, 0, H_SIMM, 'Cream')
            b.box(xa + 1.2, xb - 1.2, yc - 3.4, yc - 0.2, H_SIMM, H_SIMM_POST, 'Cream')
            xcl = xb - 1.2 if s > 0 else xa + 0.8
            b.box(xcl, xcl + 0.4, yc + 0.2, yc + 3.4, 1.0, H_SIMM_POST - 1.0, 'Tin')
            b.box(min(xcl, xcl + s * 2.0), max(xcl + 0.4, xcl + s * 2.0), yc + 0.2, yc + 3.4,
                  H_SIMM_POST - 1.4, H_SIMM_POST - 1.0, 'Tin')
        b.finish()
    for n, yc in ((2, 82.4), (1, 90.2)):                              # 168-pin DIMM: 44 | 30 | 10 contacts
        b = B(f'DIMM{n}', c)
        x0, x1 = 163.0, 297.5
        s3 = 289.0 - 10 * 1.27
        s2 = s3 - 3.3 - 30 * 1.27
        s1 = s2 - 3.3 - 44 * 1.27
        slot_body_x(b, x0, x1, yc - 3.7, yc + 3.7, H_DIMM, 1.6, 2.5,
                    [(s1, 44), (s2, 30), (s3, 10)], 'Black', 1.27, H_DIMM - 1.0)
        b.finish()
        for side, xa, xb, xp in (('L', 157.0, 163.0, 163.0), ('R', 297.5, 303.5, 297.5)):
            e = B(f'DIMM{n}_Ejector_{side}', c, origin=(xp, yc, 2.0))
            e.box(xa, xb, yc - 2.6, yc + 2.6, 1.0, H_DIMM_EJ, 'Ivory')
            e.box(min(xa, xb) - (2.0 if side == 'L' else 0), max(xa, xb) + (2.0 if side == 'R' else 0),
                  yc - 3.4, yc + 3.4, H_DIMM_EJ - 2.5, H_DIMM_EJ, 'Ivory')
            e.finish()


# ------------------------------------------------------------------ Socket 7
def build_socket7():
    c = coll('CPU socket')
    X0, X1, Y0, Y1 = 205.3, 266.3, 108.3, 161.0
    xs = X0 + 7.3                         # right edge of the cam / "Socket 7" strip
    cx, cy = (xs + X1) / 2, (Y0 + Y1) / 2
    w = 15.0                              # half-size of the open centre window (30 x 30 mm)
    b = B('Socket7', c)
    b.box(X0, xs, Y0, Y1, 0, H_S7, 'Ivory', top='PhotoTop')            # cam strip, lettering from the photo
    b.box(xs, X1, Y0, cy - w, 0, H_S7, 'Ivory')
    b.box(xs, X1, cy + w, Y1, 0, H_S7, 'Ivory')
    b.box(xs, cx - w, cy - w, cy + w, 0, H_S7, 'Ivory')
    b.box(cx + w, X1, cy - w, cy + w, 0, H_S7, 'Ivory')
    for yt in (Y0 + 12.0, Y1 - 17.0):                                  # cam housing tabs on the outer left
        b.box(X0 - 4.5, X0, yt, yt + 5.0, 0, H_S7 - 1.0, 'Ivory')
    P, N, K = 1.27, 37, 5                 # staggered SPGA: 37 x 37 half-pitch grid, 5 rings deep
    for i in range(N):
        for j in range(N):
            if (i + j) % 2:
                continue
            inner = K <= i < N - K and K <= j < N - K
            if inner and (i, j) != (K + 1, N - K - 2):                 # 320 + 1 inner key pin = 321
                continue
            px, py = cx + (i - (N - 1) / 2) * P, cy + (j - (N - 1) / 2) * P
            b.face([(px + 0.42 * math.cos(t), py + 0.42 * math.sin(t), H_S7 + 0.02)
                    for t in (k * math.pi / 3 for k in range(6))], 'Dark', up=True)
    b.finish()
    # lever: cam shaft runs along yr inside the strip, the arm lies along the rear side of the socket
    ax, az = X0 + 3.0, H_S7 - 1.2
    l = B('Socket7_Lever', c, origin=(ax, Y0 - 1.6, az))
    l.cyl((ax, az), 0.8, Y0 - 2.4, Y1 - 3.0, 'Steel', n=8, axis='y')
    l.cyl((Y0 - 1.6, az), 0.8, ax, X1 - 4.0, 'Steel', n=8, axis='x')
    l.box(X1 - 9.0, X1 - 4.0, Y0 - 3.0, Y0 - 0.2, az - 1.0, az + 1.4, 'Ivory')   # handle grip
    l.finish()


# ------------------------------------------------------------------ power
ECAPS = [(172, 101, 4.0), (224, 99, 4.0), (233, 99, 4.0), (271, 101, 4.0), (271, 110, 4.0),
         (276, 130, 4.0), (285, 130, 4.0), (279, 149, 4.0), (286.5, 152, 4.0), (266, 167, 4.0),
         (280, 20, 3.2), (278.5, 26, 3.2)]


def build_power():
    c = coll('Power')
    b = B('ATX_Power', c)                                              # 20-pin Mini-Fit Jr style header
    x0, x1, y0, y1, t = 291.6, 301.6, 114.0, 157.0, 0.7
    b.box(x0, x1, y0, y1, 0, 3.0, 'Nylon')
    b.box(x0, x0 + t, y0, y1, 3.0, H_ATX, 'Nylon')
    b.box(x1 - t, x1, y0, y1, 3.0, H_ATX, 'Nylon')
    b.box(x0 + t, x1 - t, y0, y0 + t, 3.0, H_ATX, 'Nylon')
    b.box(x0 + t, x1 - t, y1 - t, y1, 3.0, H_ATX, 'Nylon')
    xm = (x0 + x1) / 2
    b.box(xm - t / 2, xm + t / 2, y0 + t, y1 - t, 3.0, H_ATX, 'Nylon')
    p = (y1 - y0 - t) / 10
    for k in range(1, 10):
        b.box(x0 + t, x1 - t, y0 + k * p, y0 + k * p + t, 3.0, H_ATX, 'Nylon')
    for k in range(10):
        for xp in ((x0 + xm) / 2, (xm + x1) / 2):
            yp = y0 + t / 2 + (k + 0.5) * p
            b.box(xp - 0.55, xp + 0.55, yp - 0.55, yp + 0.55, 3.0, H_ATX - 2.5, 'Tin')
    b.box(x1, x1 + 1.6, (y0 + y1) / 2 - 3.5, (y0 + y1) / 2 + 3.5, H_ATX - 5.0, H_ATX - 1.0, 'Nylon')   # latch ramp
    b.finish()

    b = B('VRM_Toroid_L1', c)
    b.torus(282.0, 102.0, 4.0, 2.2, 'GreenTape')
    b.finish()
    b = B('VRM_Toroid_L2', c)
    b.torus(280.5, 140.0, 4.6, 2.5, 'Copper')
    b.finish()

    b = B('VRM_DPAKs', c)                                              # D2PAK regulators, tops from the photo
    for xc, yc in ((292, 103), (276, 120), (277, 161)):
        b.box(xc - 5.0, xc + 5.0, yc - 5.2, yc + 5.2, 0, 4.4, 'ChipBlack', top='PhotoTop')
    b.finish()

    b = B('Electrolytics', c)
    for xc, yc, r in ECAPS:
        b.cyl((xc, yc), r, 0.3, H_ECAP if r > 3.5 else 8.0, 'CapSleeve', top='CapTop')
    b.finish()


# ------------------------------------------------------------------ chips
def qfp(b, x0, x1, y0, y1, nx, ny, h, lead=1.5):
    """Outer extents include the leads.  nx leads on each yr-facing side, ny on each xl-facing side."""
    b.box(x0 + lead, x1 - lead, y0 + lead, y1 - lead, 0.15, h, 'ChipBlack', top='PhotoTop')
    px, py = (x1 - x0 - 2 * lead - 1.0) / (nx - 1), (y1 - y0 - 2 * lead - 1.0) / (ny - 1)
    for k in range(nx):
        xc = x0 + lead + 0.5 + k * px
        b.box(xc - px * 0.28, xc + px * 0.28, y0, y0 + lead, 0, 0.5, 'Tin')
        b.box(xc - px * 0.28, xc + px * 0.28, y1 - lead, y1, 0, 0.5, 'Tin')
    for k in range(ny):
        yc = y0 + lead + 0.5 + k * py
        b.box(x0, x0 + lead, yc - py * 0.28, yc + py * 0.28, 0, 0.5, 'Tin')
        b.box(x1 - lead, x1, yc - py * 0.28, yc + py * 0.28, 0, 0.5, 'Tin')


def build_chips():
    c = coll('Chips')
    for name, x0, x1, y0, y1 in (('NB_82439TX', 171.6, 197.7, 123.7, 150.1),
                                 ('SB_82371AB_PIIX4', 99.5, 126.2, 166.3, 193.5)):   # BGA-324
        b = B(name, c)
        b.box(x0, x1, y0, y1, 0.45, 1.05, 'ChipBlack', top='PhotoTop')
        i = 3.2
        pts = [(x0 + i + 2, y0 + i), (x1 - i - 2, y0 + i), (x1 - i, y0 + i + 2), (x1 - i, y1 - i - 2),
               (x1 - i - 2, y1 - i), (x0 + i + 2, y1 - i), (x0 + i, y1 - i - 2), (x0 + i, y0 + i + 2)]
        for k in range(8):                                             # octagonal mould cap
            (xa, ya), (xb, yb) = pts[k], pts[(k + 1) % 8]
            b.face([(xa, ya, 1.05), (xb, yb, 1.05), (xb, yb, 2.2), (xa, ya, 2.2)], 'ChipBlack')
        b.face([(x, y, 2.2) for x, y in pts], 'PhotoTop', up=True)
        b.finish()

    b = B('SuperIO_W83877AF', c)
    qfp(b, 158.2, 174.8, 50.3, 74.9, 26, 38, 3.4)
    b.finish()
    b = B('Cache_SRAM', c)
    qfp(b, 210.0, 236.7, 184.9, 205.9, 30, 20, 1.6)
    qfp(b, 245.3, 273.0, 184.9, 205.9, 30, 20, 1.6)
    b.finish()
    b = B('HWMon_LM78', c)
    qfp(b, 41.0, 53.7, 184.0, 198.0, 11, 11, 2.4)
    b.finish()

    b = B('KBC_HT6542B', c)                                            # DIP-40
    b.box(24.8, 76.6, 4.1, 17.9, 0.6, 4.4, 'ChipBlack', top='PhotoTop')
    for k in range(20):
        xc = 24.8 + 1.77 + k * 2.54
        b.box(xc - 0.6, xc + 0.6, 3.4, 4.1, 0, 2.6, 'Tin')
        b.box(xc - 0.6, xc + 0.6, 17.9, 18.6, 0, 2.6, 'Tin')
    b.finish()

    b = B('BIOS_Flash', c)                                             # DIP-32 in a socket, label from the photo
    b.box(22.3, 37.6, 169.6, 209.8, 0, 4.2, 'Black')
    b.box(22.8, 37.1, 170.4, 209.0, 4.2, 8.0, 'ChipBlack', top='PhotoTop')
    b.finish()

    b = B('Small_ICs', c)                                              # SOJ / SOIC / SSOP, tops from the photo
    for x0, x1, y0, y1, h in ((154.0, 172.9, 168.6, 174.8, 3.5),      # ISSI tag RAM (SOJ-28)
                              (133.0, 142.0, 123.0, 144.0, 2.6),      # ICS clock generator (SSOP-48)
                              (205.8, 218.7, 24.5, 36.6, 2.5),        # HT6571 RS-232
                              (240.7, 253.6, 24.5, 36.6, 2.5),
                              (149.6, 154.4, 121.5, 132.5, 3.5),      # 14.318 MHz HC-49/US can
                              ):
        b.box(x0, x1, y0, y1, 0.1, h, 'ChipBlack', top='PhotoTop')
    b.cyl((210.0, 1.0), 1.0, 90.0, 96.0, 'Tin', n=8, axis='x')         # 32.768 kHz watch crystal, lying flat
    b.finish()

    b = B('Battery_CR2032', c)
    b.cyl((74.3, 191.0), 11.2, 0, 1.6, 'Black', n=32)
    b.cyl((74.3, 191.0), 10.0, 1.6, 4.8, 'Steel', n=32, top='PhotoTop')
    b.box(84.3, 86.6, 188.0, 194.0, 0, 5.4, 'Black')
    b.box(82.5, 85.0, 189.5, 192.5, 5.0, 5.4, 'Tin')
    b.finish()


# ------------------------------------------------------------------ connectors
def box_header(b, x0, x1, y0, y1, n):
    """Shrouded 2-row header with n positions along xl; key notch on the front (+yr) wall."""
    t, xm = 1.0, (x0 + x1) / 2
    b.box(x0, x1, y0, y1, 0, 2.4, 'Black')
    b.box(x0, x1, y0, y0 + t, 2.4, H_BOXHDR, 'Black')
    b.box(x0, x0 + t, y0 + t, y1, 2.4, H_BOXHDR, 'Black')
    b.box(x1 - t, x1, y0 + t, y1, 2.4, H_BOXHDR, 'Black')
    b.box(x0 + t, xm - 2.2, y1 - t, y1, 2.4, H_BOXHDR, 'Black')
    b.box(xm + 2.2, x1 - t, y1 - t, y1, 2.4, H_BOXHDR, 'Black')
    ym = (y0 + y1) / 2
    for k in range(n):
        xp = xm + (k - (n - 1) / 2) * 2.54
        for yp in (ym - 1.27, ym + 1.27):
            b.box(xp - 0.32, xp + 0.32, yp - 0.32, yp + 0.32, 2.4, 8.0, 'Gold')


def dsub(b, xc, zc, wt, wb, screws, pins=None):
    h, f = 8.4, IO_FACE
    out = [(xc - wt / 2, zc + h / 2), (xc + wt / 2, zc + h / 2), (xc + wb / 2, zc - h / 2), (xc - wb / 2, zc - h / 2)]
    inn = [(xc - wt / 2 + 0.8, zc + h / 2 - 0.8), (xc + wt / 2 - 0.8, zc + h / 2 - 0.8),
           (xc + wb / 2 - 0.8, zc - h / 2 + 0.8), (xc - wb / 2 + 0.8, zc - h / 2 + 0.8)]
    b.shell_y(out, inn, f - DSUB_SHELL, f, 5.0 if pins else 1.0, 'Tin', 'Black')
    for s in (-1, 1):
        b.cyl((xc + s * screws / 2, zc), 2.5, f - 5.0, f, 'Tin', n=6, axis='y', smooth=False)
        b.cyl((xc + s * screws / 2, zc), 1.2, f - 5.02, f - 5.0, 'Dark', n=8, axis='y')
    if pins:
        for row, n, dz in ((0, 5, 1.42), (1, 4, -1.42)):
            for k in range(n):
                b.cyl((xc + (k - (n - 1) / 2) * 2.77, zc + dz), 0.5, f - DSUB_SHELL + 0.8, f - DSUB_SHELL + 5.0,
                      'Gold', n=6, axis='y')


def build_rear_io():
    c = coll('Connectors')
    f = IO_FACE
    b = B('IO_Parallel_Serial', c)                                     # DB25 over 2 x DE-9
    b.box(196.5, 256.5, f + 0.8, 18.8, 0, H_DSUB_STACK, 'Black')
    b.box(196.0, 257.0, f, f + 0.8, 0.5, H_DSUB_STACK, 'Tin')
    xc = 226.5
    dsub(b, xc, 23.0, 39.0, 36.4, 47.04)
    dsub(b, xc - 15.4, 7.5, 17.0, 14.6, 24.99, pins=True)
    dsub(b, xc + 15.4, 7.5, 17.0, 14.6, 24.99, pins=True)
    b.finish()

    b = B('IO_USB', c)                                                 # stacked USB type A
    x0, x1, d, t = 266.5, 279.7, 9.0, 0.35
    b.box(x0, x1, f + d, 17.0, 0, H_USB, 'Nickel')
    for z0, z1 in ((0, 1.8), (6.9, 9.0), (14.1, H_USB)):
        b.box(x0, x1, f, f + d, z0, z1, 'Nickel')
    for z0, z1 in ((1.8, 6.9), (9.0, 14.1)):
        b.box(x0, x0 + t, f, f + d, z0, z1, 'Nickel')
        b.box(x1 - t, x1, f, f + d, z0, z1, 'Nickel')
        b.box(x0 + 1.0, x1 - 1.0, f + 0.6, f + d, z1 - 2.4, z1 - 0.6, 'White')     # contact tongue
        for k in range(4):
            xp = (x0 + x1) / 2 + (k - 1.5) * 2.4
            b.box(xp - 0.5, xp + 0.5, f + 1.4, f + d, z1 - 2.6, z1 - 2.4, 'Gold')
    b.finish()

    b = B('IO_PS2', c)                                                 # stacked mini-DIN (mouse top, keyboard bottom)
    x0, x1 = 287.5, 300.8
    b.box(x0, x1, f, 17.0, 0, H_PS2, 'Nickel')
    for zc in (7.2, 20.2):
        b.cyl(((x0 + x1) / 2, zc), 5.6, f - 0.3, f, 'Black', n=24, axis='y')
        b.cyl(((x0 + x1) / 2, zc), 4.3, f - 0.35, f - 0.3, 'Dark', n=24, axis='y')
    b.finish()

    for name, x0, x1, y0, y1, n in (('Floppy', 147.5, 198.0, 181.0, 188.8, 17),
                                    ('IDE_Secondary', 147.5, 205.7, 191.6, 199.3, 20),
                                    ('IDE_Primary', 147.5, 205.7, 203.6, 212.0, 20)):
        b = B(name, c)
        box_header(b, x0, x1, y0, y1, n)
        b.finish()


# ------------------------------------------------------------------ headers and jumpers
def pins(b, xl0, yr0, nx, ny):
    """Open 2.54 mm pin header; (xl0, yr0) is the centre of the first pin."""
    b.box(xl0 - 1.27, xl0 + (nx - 1) * 2.54 + 1.27, yr0 - 1.27, yr0 + (ny - 1) * 2.54 + 1.27, 0, 2.5, 'Black')
    for i in range(nx):
        for j in range(ny):
            x, y = xl0 + i * 2.54, yr0 + j * 2.54
            b.box(x - 0.32, x + 0.32, y - 0.32, y + 0.32, 2.5, 8.5, 'Gold')


def cap(b, xl0, yr0, i, j, along):
    """Blue jumper cap over pin (i, j) and the next pin along 'x' or 'y'."""
    x, y = xl0 + i * 2.54, yr0 + j * 2.54
    if along == 'y':
        b.box(x - 1.2, x + 1.2, y - 1.2, y + 2.54 + 1.2, 2.5, 8.6, 'Blue')
    else:
        b.box(x - 1.2, x + 2.54 + 1.2, y - 1.2, y + 1.2, 2.5, 8.6, 'Blue')


def kk(b, x0, x1, y0, y1, wall):
    """White 3-pin fan header; `wall` = 'y0' or 'y1' side carrying the friction ramp."""
    b.box(x0, x1, y0, y1, 0, 3.2, 'Nylon')
    if wall == 'y0':
        b.box(x0 + 1.0, x1 - 1.0, y0, y0 + 1.0, 3.2, 11.0, 'Nylon')
    else:
        b.box(x0 + 1.0, x1 - 1.0, y1 - 1.0, y1, 3.2, 11.0, 'Nylon')
    xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
    for k in (-1, 0, 1):
        b.box(xm + k * 2.54 - 0.32, xm + k * 2.54 + 0.32, ym - 0.32, ym + 0.32, 3.2, 9.5, 'Tin')


def build_headers():
    c = coll('Headers & jumpers')
    b = B('Header_FrontPanel', c)
    pins(b, 3.5, 174.0, 2, 10)
    pins(b, 3.5, 169.9, 2, 1)         # IDE LED
    pins(b, 15.6, 184.6, 1, 5)        # IR
    b.finish()

    b = B('Fan_Headers', c)
    kk(b, 255.1, 262.8, 29.3, 35.6, 'y0')     # FANPWR3 (power supply fan)
    kk(b, 54.1, 61.3, 205.9, 211.7, 'y0')     # FANPWR1 (chassis fan)
    kk(b, 275.5, 283.0, 205.0, 211.0, 'y0')   # CPU fan (position approximate)
    kk(b, 88.5, 95.5, 48.0, 53.0, 'y0')       # 3-pin header by PCI 4, probably WOL (approximate)
    b.finish()

    b = B('Jumpers', c)
    pins(b, 151.3, 117.3, 3, 3)       # FS0-FS2 bus clock
    cap(b, 151.3, 117.3, 0, 1, 'y')
    cap(b, 151.3, 117.3, 2, 1, 'y')
    pins(b, 242.3, 168.0, 3, 3)       # BF0-BF2 multiplier
    cap(b, 242.3, 168.0, 0, 1, 'y')
    cap(b, 242.3, 168.0, 1, 1, 'y')
    pins(b, 286.9, 197.2, 4, 3)       # VID0-VID3 core voltage
    for i in (0, 1, 2):
        cap(b, 286.9, 197.2, i, 1, 'y')
    pins(b, 182.4, 64.6, 1, 3)        # M/IO
    cap(b, 182.4, 64.6, 0, 0, 'y')
    pins(b, 67.2, 209.2, 3, 1)        # RTCLR
    cap(b, 67.2, 209.2, 0, 0, 'x')
    b.finish()


# ------------------------------------------------------------------ presentation
def build_presentation():
    c = coll('Presentation')
    sun = bpy.data.objects.new(PFX + 'Sun', bpy.data.lights.new(PFX + 'Sun', 'SUN'))
    sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(35), math.radians(10), math.radians(25))
    c.objects.link(sun)
    cam = bpy.data.objects.new(PFX + 'Camera', bpy.data.cameras.new(PFX + 'Camera'))
    cam.location = (0.16, -0.30, 0.30)
    cam.rotation_euler = (math.radians(48), 0, math.radians(28))
    cam.data.lens = 50
    cam.data.clip_start, cam.data.clip_end = 0.01, 10
    c.objects.link(cam)
    bpy.context.scene.camera = cam
    w = bpy.data.worlds.new(PFX + 'World')
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.25, 0.25, 0.27, 1)
    bpy.context.scene.world = w


def main():
    setup()
    build_pcb()
    build_slots()
    build_memory()
    build_socket7()
    build_power()
    build_chips()
    build_rear_io()
    build_headers()
    build_presentation()
    tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == 'MESH' for p in o.data.polygons)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND, relative_remap=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_mainfile()
    print(f'TX97 build OK: {sum(1 for o in bpy.data.objects if o.type == "MESH")} mesh objects, {tris} triangles -> {BLEND}')


main()
