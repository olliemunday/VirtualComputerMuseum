"""ASUS PVI-486SP3 (PCB REV 1.22, 1995) Baby AT 486 motherboard - procedural build for Blender 5.x.

Run:  /Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup \
          --python <ROOT>/scripts/build.py
Builds every PVI_ datablock from scratch and saves <ROOT>/asus-pvi-486sp3.blend.
No bake, no export, no render.

All positions come from reference/SPECS.md (measured off reference/top.png, +-1 mm).
Board coordinates used in the tables below (the photo frame):
    u = mm from the rear (DIN / bracket) edge toward the front, t = mm from the SIMM / PSU edge toward the
    slot edge, z = mm above the PCB top.
Scene frame: metres; origin = PCB centre at mid thickness; +x toward the SIMM edge (t = 0),
+y toward the rear edge (u = 0), +z up from the component side.   x = 109 - t, y = 127 - u.
(Same axis convention as the TX97-XE build: +y = rear, +z = component side.)

HEIGHTS ARE PROVISIONAL (SPECS section 6): no photo shows them.  Every height lives in the
H_* constants below so they can be corrected in one place.

Texturing: the PCB top/bottom use reference/top.png / bottom.png.  bottom.png is already mirrored to line up
with top.png through the board, so both faces share the same planar UV.  Low parts (chips, labels, crystal,
coin cell) get their TOP face UV-projected onto top.png so the markings come from the photo.
Movable part: PVI_Socket3_Lever (origin on the pivot, rotate about local Y to lift).
"""
import bpy, bmesh, math, os
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REF = os.path.join(ROOT, 'reference')
BLEND = os.path.join(ROOT, 'asus-pvi-486sp3.blend')
PFX = 'PVI_'
MM = 0.001

# ------------------------------------------------------------------ board
BW, BD, BT = 254.0, 218.0, 1.6          # u extent, t extent, thickness
HOLES = [(5.0, 5.0, 1.9), (249.2, 5.0, 2.0), (9.8, 78.5, 2.0), (163.0, 77.5, 2.0), (163.0, 200.5, 2.0),
         (4.5, 212.5, 1.75), (82.9, 8.8, 1.6), (95.3, 9.1, 1.6)]
SLOT_HOLES = [(10.5, 8.7, 'u', 0.5, 1.9),         # H2 oval
              (9.5, 200.5, 't', 1.25, 2.25)]       # H6 keyhole slot

# ------------------------------------------------------------------ provisional heights (mm)
H_ISA = 14.0
H_PCI = 11.4
H_VLB = 13.0
SIMM_TILT, SIMM_SEAT_Z = 22.0, 2.0      # angled 72-pin sockets: lean from vertical (deg), contact-edge height
H_S3 = 9.0
H_DIN, DIN_ZC, DIN_R = 21.0, 11.0, 6.8
H_ATP = 14.0
H_SOCK, H_DIP = 3.4, 4.0                 # DIP socket, DIP body on top of it
H_PQFP = 3.4
H_HDR_BASE, H_HDR_PIN = 2.5, 9.0
H_TO220 = 4.6
H_ECAP = 11.0


# ------------------------------------------------------------------ helpers
def V(u, t, z):
    return Vector(((BD / 2 - t) * MM, (BW / 2 - u) * MM, (BT / 2 + z) * MM))


def lin(hexcol):
    def f(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    h = hexcol.lstrip('#')
    return tuple(f(int(h[i:i + 2], 16)) for i in (0, 2, 4))


MATS = {}
PHOTO = set()        # material names whose faces get the planar board-photo UV


def mat(name, color, metal=0.0, rough=0.5, image=None, photo=False):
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
        PHOTO.add(m.name)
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
    """Mesh builder working in board coordinates (u, t, z)."""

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

    def box(self, u0, u1, t0, t1, z0, z1, m, top=None):
        vs = [self.bm.verts.new(V(*p)) for p in [
            (u0, t0, z0), (u1, t0, z0), (u1, t1, z0), (u0, t1, z0),
            (u0, t0, z1), (u1, t0, z1), (u1, t1, z1), (u0, t1, z1)]]
        i = self.mi(m)
        for q in [(0, 1, 2, 3), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
            self.bm.faces.new([vs[k] for k in q]).material_index = i
        f = self.bm.faces.new([vs[k] for k in (4, 5, 6, 7)])
        f.material_index = self.mi(top) if top else i
        if top:
            self.up.append(f)

    def _ring(self, axis, c, r, a, n):
        out = []
        for k in range(n):
            ang = 2 * math.pi * k / n
            p, q = r * math.cos(ang), r * math.sin(ang)
            if axis == 'z':
                out.append((c[0] + p, c[1] + q, a))
            elif axis == 't':
                out.append((c[0] + p, a, c[1] + q))
            else:                                   # 'u'
                out.append((a, c[0] + p, c[1] + q))
        return out

    def cyl(self, c, r, a0, a1, m, n=16, top=None, axis='z', smooth=True):
        """Cylinder along `axis` from a0 to a1.  c = (u, t) for z, (u, z) for t, (t, z) for u."""
        p0, p1 = self._ring(axis, c, r, a0, n), self._ring(axis, c, r, a1, n)
        i = self.mi(m)
        v0 = [self.bm.verts.new(V(*p)) for p in p0]
        v1 = [self.bm.verts.new(V(*p)) for p in p1]
        for k in range(n):
            j = (k + 1) % n
            f = self.bm.faces.new([v0[k], v0[j], v1[j], v1[k]])
            f.material_index, f.smooth = i, smooth
        self.face(p0, m)
        self.face(p1, top or m, up=bool(top) and axis == 'z')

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
            if names and names[f.material_index] in PHOTO:
                for l in f.loops:
                    u = BW / 2 - l.vert.co.y / MM
                    t = BD / 2 - l.vert.co.x / MM
                    l[uv].uv = (u / BW, 1.0 - t / BD)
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


def circle2(cu, ct, r, n=20):
    return [(cu + r * math.cos(2 * math.pi * k / n), ct + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def stadium(cu, ct, along, half, r, n=10):
    loc = []                                    # stadium along a local 'a' axis, then mapped to (u, t)
    for s in (1, -1):
        for k in range(n):
            ang = -math.pi / 2 + math.pi * k / (n - 1) + (0 if s > 0 else math.pi)
            loc.append((s * half + r * math.cos(ang), r * math.sin(ang)))
    if along == 'u':
        return [(cu + a, ct + c) for a, c in loc]
    return [(cu + c, ct + a) for a, c in loc]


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

    mat('PCB_Top', '#3a3a2c', rough=0.35, image=top, photo=True)
    mat('PCB_Bottom', '#3a3a2c', rough=0.35, image=bot, photo=True)
    mat('PCB_Edge', '#b9a76a', rough=0.6)
    mat('PhotoTop', '#303030', rough=0.55, image=top, photo=True)     # part tops projected from the photo
    mat('Black', '#101012', rough=0.5)
    mat('ChipBlack', '#1b1c1f', rough=0.6)
    mat('White', '#e2ddcc', rough=0.5)        # PCI slots
    mat('Cream', '#e6dcc0', rough=0.5)        # SIMM sockets, Socket 3
    mat('Brown', '#4a2c1a', rough=0.5)        # VLB slot
    mat('Nylon', '#ebe8de', rough=0.45)       # AT power connector
    mat('Blue', '#2a5bb8', rough=0.45)        # jumper caps
    mat('Tin', '#c9c9c4', metal=1.0, rough=0.35)
    mat('Steel', '#b8b8b8', metal=1.0, rough=0.3)
    mat('Gold', '#d6a544', metal=1.0, rough=0.3)
    mat('CapSleeve', '#17181c', rough=0.4)
    mat('CapTop', '#c8c8c8', metal=1.0, rough=0.3)
    mat('Tantalum', '#e08a1e', rough=0.35)
    mat('Dark', '#050505', rough=0.8)


# ------------------------------------------------------------------ PCB
def build_pcb():
    outer = [(0, 0), (BW, 0), (BW, BD), (0, BD)]
    loops = [outer] + [circle2(u, t, r) for u, t, r in HOLES] + [stadium(*s) for s in SLOT_HOLES]
    co, faces, n = [], [], 0
    for lp in loops:
        co += [Vector(p) for p in lp]
        faces.append(list(range(n, n + len(lp))))
        n += len(lp)
    vo, _, fo, ov, _, _ = delaunay_2d_cdt(co, [], faces, 2, 1e-6)   # 2 = inside, holes removed, triangles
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
def slot_u(b, u0, u1, tc, w, h, sw, floor, sections, m, pitch, ch):
    """Card-edge housing running along u, centred on t = tc.  sections = [(u_start, n_positions), ...]."""
    b.box(u0, u1, tc - w / 2, tc - sw / 2, 0, h, m)
    b.box(u0, u1, tc + sw / 2, tc + w / 2, 0, h, m)
    b.box(u0, u1, tc - sw / 2, tc + sw / 2, 0, floor, m)
    edges = [u0] + [v for s, n in sections for v in (s, s + n * pitch)] + [u1]
    for k in range(0, len(edges), 2):           # end blocks and key bars
        b.box(edges[k], edges[k + 1], tc - sw / 2, tc + sw / 2, floor, h, m)
    for s, n in sections:
        for k in range(n):
            uc = s + (k + 0.5) * pitch
            for sg in (-1, 1):
                ta, tb = tc + sg * sw / 2, tc + sg * (sw / 2 - 0.35)
                b.box(uc - pitch * 0.3, uc + pitch * 0.3, min(ta, tb), max(ta, tb), floor, ch, 'Gold')


# Slot pitch is fixed by the 0.8" (20.32 mm) bracket standard; the photo reads ~20.5 (rectification stretch).
# ISA4 is anchored at its measured t; PCI3 keeps its measured 14.8 mm offset from ISA1 (shared bracket).
PITCH = 20.32
ISA_T = {n: 212.5 - (4 - n) * PITCH for n in (1, 2, 3, 4)}
PCI_T = {n: ISA_T[1] - 14.8 - (3 - n) * PITCH for n in (1, 2, 3)}


def build_slots():
    c = coll('Slots')
    for n, tc in ISA_T.items():                 # 16-bit ISA: separate 62- and 36-contact housings
        b = B(f'ISA{n}', c)
        slot_u(b, 18.5, 102.0, tc, 8.4, H_ISA, 2.2, 4.0, [(18.5 + 2.4, 31)], 'Black', 2.54, H_ISA - 1.5)
        slot_u(b, 106.0, 158.0, tc, 8.4, H_ISA, 2.2, 4.0, [(106.0 + 3.1, 18)], 'Black', 2.54, H_ISA - 1.5)
        b.finish()
    b = B('VLB', c)                             # VESA local bus extension in line with ISA1
    slot_u(b, 160.5, 241.5, ISA_T[1] - 0.75, 9.0, H_VLB, 1.9, 3.5, [(160.5 + 3.67, 58)], 'Brown', 1.27, H_VLB - 1.2)
    b.finish()
    for n, tc in PCI_T.items():                 # 32-bit 5 V PCI: 49 + key + 11 positions, key toward the front
        b = B(f'PCI{n}', c)
        s = 36.0 + 3.63
        slot_u(b, 36.0, 122.0, tc, 8.0, H_PCI, 1.9, 3.5, [(s, 49), (s + 51 * 1.27, 11)], 'White', 1.27, H_PCI - 1.2)
        b.finish()


SIMM_TC = {1: 20.75, 2: 31.0}           # slot line (t) of each socket
SIMM_U0, SIMM_U1 = 15.5, 129.5


def simm_frame(tc):
    """(a, b) module coordinates -> (t, z): a = mm up the module from its contact edge, b = mm off its mid-plane
    toward the chip side.  The module leans SIMM_TILT from vertical toward the PSU edge (t = 0), chips facing up."""
    s, c = math.sin(math.radians(SIMM_TILT)), math.cos(math.radians(SIMM_TILT))
    return lambda a, bb: (tc - a * s + bb * c, SIMM_SEAT_Z + a * c + bb * s)


def ubox(b, u0, u1, prof, m):
    """Prism along u with a convex (t, z) profile."""
    n = len(prof)
    v0 = [b.bm.verts.new(V(u0, t, z)) for t, z in prof]
    v1 = [b.bm.verts.new(V(u1, t, z)) for t, z in prof]
    i = b.mi(m)
    for k in range(n):
        j = (k + 1) % n
        b.bm.faces.new([v0[k], v0[j], v1[j], v1[k]]).material_index = i
    b.bm.faces.new(v0).material_index = i
    b.bm.faces.new(list(reversed(v1))).material_index = i


def build_memory():
    """72-pin SIMM sockets, the 22-degree angled type (reference photo pshipkov_rev122.jpg shows modules fitted, leaning
    toward the PSU edge).  The module's contact edge seats SIMM_SEAT_Z above the PCB; the housing holds its
    bottom 2.6 mm, which is under the 3.2 mm clear band between the contacts and the chips."""
    c = coll('Memory')
    hw = 1.27 / 2 + 0.15                        # slot half-width
    for n, tc in SIMM_TC.items():
        P = simm_frame(tc)
        b = B(f'SIMM{n}', c)
        u0, u1 = SIMM_U0, SIMM_U1
        t_lo, t_hi = tc - 3.75, tc + 3.75
        lip_f = P(2.6, hw)                      # chip-side lip
        wall_f = (t_hi, lip_f[1] + (t_hi - lip_f[0]) * math.tan(math.radians(SIMM_TILT)))
        back_top = P(5.0, -hw)                  # back-side support
        bot_f, bot_b = P(-0.4, hw), P(-0.4, -hw)
        # housing, as three convex prisms: chip-side wall, slot floor, back support
        t_x = bot_f[0] + (bot_f[0] - lip_f[0]) / (lip_f[1] - bot_f[1]) * bot_f[1]    # chip face extended to z 0
        ubox(b, u0 + 3, u1 - 3, [(t_x, 0.0), (t_hi, 0.0), wall_f, lip_f], 'Cream')
        ubox(b, u0 + 3, u1 - 3, [(bot_b[0], 0.0), (t_x, 0.0), bot_f, bot_b], 'Cream')
        ubox(b, u0 + 3, u1 - 3, [(t_lo, 0.0), (bot_b[0], 0.0), bot_b, back_top, (t_lo, back_top[1])], 'Cream')
        # contact springs at the module's pin positions (pin 1 toward the rear, u small)
        um = (u0 + u1) / 2
        for p in range(72):
            u = um - 53.975 + 6.35 + p * 1.27 + (5.08 if p >= 36 else 0.0)
            for side in (1, -1):
                q = [P(0.4, side * (hw - 0.35)), P(0.4, side * hw), P(2.3, side * hw), P(2.3, side * (hw - 0.35))]
                ubox(b, u - 0.35, u + 0.35, q if side > 0 else list(reversed(q)), 'Gold')
        # end posts: lean with the module and sit behind it, a peg through each module hole, a tin latch at each end
        for ue, s in ((um - 53.975, 1), (um + 53.975, -1)):
            ua, ub = (u0, ue + 5.3) if s > 0 else (ue - 5.3, u1)
            top_b = P(12.0, -hw - 1.6)          # keeps SIMM1's posts clear of PS8/PS9 (t <= 13.5)
            ubox(b, ua, ub, [(top_b[0], 0.0), (bot_b[0], 0.0), bot_b, P(12.0, -hw), top_b], 'Cream')
            hu = ue + s * 3.5                   # module hole (u), 9.55 mm up the module, dia 3.1
            ubox(b, hu - 1.0, hu + 1.0, [P(8.55, -hw), P(8.55, hw + 0.4), P(10.55, hw + 0.4), P(10.55, -hw)], 'Cream')
            ul = ue - s * 1.0                   # latch just past the module end, hooking over its chip face
            ubox(b, min(ul, ul - s * 0.5), max(ul, ul - s * 0.5),
                 [P(7.0, -hw), P(7.0, hw + 1.2), P(15.0, hw + 1.2), P(15.0, -hw)], 'Tin')
            ubox(b, min(ul, ue + s * 1.5), max(ul, ue + s * 1.5),
                 [P(13.8, hw), P(13.8, hw + 1.2), P(15.0, hw + 1.2), P(15.0, hw)], 'Tin')
        b.finish()


# ------------------------------------------------------------------ Socket 3
def build_socket3():
    c = coll('CPU socket')
    U0, US, U1, T0, T1 = 138.5, 146.0, 200.5, 0.5, 56.0    # cam strip U0..US, main body US..U1
    WU0, WU1, WT0, WT1 = 160.5, 184.5, 16.5, 43.0          # open centre window
    b = B('Socket3', c)
    b.box(U0, US, T0, T1, 0, H_S3, 'Cream', top='PhotoTop')            # "Socket 3" strip, lettering from photo
    b.box(US, U1, T0, WT0, 0, H_S3, 'Cream')
    b.box(US, U1, WT1, T1, 0, H_S3, 'Cream')
    b.box(US, WU0, WT0, WT1, 0, H_S3, 'Cream')
    b.box(WU1, U1, WT0, WT1, 0, H_S3, 'Cream')
    b.box(WU0, WU1, WT0, WT1, 0, 0.6, 'Cream')                          # window floor
    P, N = 2.54, 19
    cu, ct = (US + U1) / 2, (T0 + T1) / 2
    for i in range(N):
        for j in range(N):
            pu, pt = cu + (i - (N - 1) / 2) * P, ct + (j - (N - 1) / 2) * P
            if WU0 - 1.0 < pu < WU1 + 1.0 and WT0 - 1.0 < pt < WT1 + 1.0:
                continue
            b.face([(pu + 0.5 * math.cos(a), pt + 0.5 * math.sin(a), H_S3 + 0.02)
                    for a in (k * math.pi / 3 for k in range(6))], 'Dark', up=True)
    b.finish()
    # lever: lies along the cam strip (t direction), pivot at the SIMM end, handle at the slot end
    pu, pt, pz = 137.3, 2.0, H_S3 - 3.0
    l = B('Socket3_Lever', c, origin=(pu, pt, pz))
    l.cyl((pu, pz), 0.8, pt, 52.0, 'Steel', n=8, axis='t')
    l.cyl((52.0, pz), 0.8, pu, 132.5, 'Steel', n=8, axis='u')
    l.box(131.0, 134.0, 48.0, 56.0, pz - 1.4, pz + 1.6, 'Cream')       # handle grip
    l.finish()


# ------------------------------------------------------------------ power
TANTALUMS = [(23.6, 15.0), (29.0, 15.0), (39.6, 15.0), (49.6, 15.0), (70.4, 108.0), (237.0, 125.0),
             (211.0, 164.0), (244.4, 202.4)]


def to220_flat(b, u_tab0, u_tab1, u_body0, u_body1, u_leg0, u_leg1, t0, t1):
    b.box(u_tab0, u_tab1, t0, t1, 0, 1.3, 'Tin')
    b.box(u_body0, u_body1, t0, t1, 0, H_TO220, 'ChipBlack', top='PhotoTop')
    tm = (t0 + t1) / 2
    for k in (-1, 0, 1):
        b.box(u_leg0, u_leg1, tm + k * 2.54 - 0.4, tm + k * 2.54 + 0.4, 0.3, 1.0, 'Tin')


def build_power():
    c = coll('Power')
    b = B('AT_Power_PS8_PS9', c)                # 12 pins at 3.96 mm, ribbed back wall on the board-edge side
    u0, u1, t0, t1 = 14.5, 63.5, 2.5, 13.5
    b.box(u0, u1, t0, t1, 0, 3.0, 'Nylon')
    b.box(u0, u1, t0, t0 + 2.0, 3.0, H_ATP, 'Nylon')
    us = u0 + (u1 - u0 - 11 * 3.96) / 2
    for k in range(12):
        uc = us + k * 3.96
        b.box(uc - 0.57, uc + 0.57, 8.2, 9.34, 3.0, H_ATP - 2.0, 'Tin')
        if k < 11:                                                     # locking ribs between the pins
            b.box(uc + 1.98 - 0.5, uc + 1.98 + 0.5, t0 + 2.0, t0 + 3.6, 3.0, H_ATP - 1.0, 'Nylon')
    b.box(u0 + 24.0, u0 + 25.0, t0 + 2.0, t1, 3.0, 6.0, 'Nylon')       # P8 / P9 divider
    b.finish()

    b = B('Regulators_TO220', c)                # lying flat, screwed through the tab
    to220_flat(b, 80.0, 87.0, 72.5, 80.5, 71.0, 72.5, 3.0, 13.0)       # U8, tab toward the front
    to220_flat(b, 91.0, 98.5, 98.0, 108.0, 108.0, 114.0, 3.0, 13.0)    # Q4, tab toward the rear
    b.finish()

    b = B('Electrolytic', c)
    b.cyl((131.5, 10.5), 3.25, 0.3, H_ECAP, 'CapSleeve', top='CapTop')
    b.finish()

    b = B('Tantalums', c)
    for uc, tc in TANTALUMS:
        b.cyl((uc, tc), 2.2, 0.3, 4.6, 'Tantalum', n=12)
    b.finish()


# ------------------------------------------------------------------ chips
def qfp(b, u0, u1, t0, t1, nu, nt, h, lead=1.6):
    """Outer extents include the leads.  nu leads on each t-facing side, nt on each u-facing side."""
    b.box(u0 + lead, u1 - lead, t0 + lead, t1 - lead, 0.15, h, 'ChipBlack', top='PhotoTop')
    pu, pt = (u1 - u0 - 2 * lead - 1.0) / (nu - 1), (t1 - t0 - 2 * lead - 1.0) / (nt - 1)
    for k in range(nu):
        uc = u0 + lead + 0.5 + k * pu
        b.box(uc - pu * 0.28, uc + pu * 0.28, t0, t0 + lead, 0, 0.5, 'Tin')
        b.box(uc - pu * 0.28, uc + pu * 0.28, t1 - lead, t1, 0, 0.5, 'Tin')
    for k in range(nt):
        tc = t0 + lead + 0.5 + k * pt
        b.box(u0, u0 + lead, tc - pt * 0.28, tc + pt * 0.28, 0, 0.5, 'Tin')
        b.box(u1 - lead, u1, tc - pt * 0.28, tc + pt * 0.28, 0, 0.5, 'Tin')


def soic(b, u0, u1, t0, t1, leads, n, h=1.8):
    """Gull-wing SO package; `leads` = 't' (leads on the t-facing sides) or 'u'."""
    L = 1.1
    if leads == 't':
        b.box(u0, u1, t0 + L, t1 - L, 0.1, h, 'ChipBlack', top='PhotoTop')
        p = (u1 - u0 - 1.0) / max(1, n - 1)
        for k in range(n):
            uc = u0 + 0.5 + k * p
            b.box(uc - 0.22, uc + 0.22, t0, t0 + L, 0, 0.5, 'Tin')
            b.box(uc - 0.22, uc + 0.22, t1 - L, t1, 0, 0.5, 'Tin')
    else:
        b.box(u0 + L, u1 - L, t0, t1, 0.1, h, 'ChipBlack', top='PhotoTop')
        p = (t1 - t0 - 1.0) / max(1, n - 1)
        for k in range(n):
            tc = t0 + 0.5 + k * p
            b.box(u0, u0 + L, tc - 0.22, tc + 0.22, 0, 0.5, 'Tin')
            b.box(u1 - L, u1, tc - 0.22, tc + 0.22, 0, 0.5, 'Tin')


def dip(b, u0, u1, t0, t1, n, axis, socket):
    """DIP with n pins per side, long axis along `axis`.  Extents are the socket (or lead span) outline."""
    z0 = H_SOCK if socket else 0.6
    if socket:
        b.box(u0, u1, t0, t1, 0, H_SOCK, 'Black')
    if axis == 'u':
        bu0, bu1, bt0, bt1 = u0 + 1.0, u1 - 1.0, t0 + 1.1, t1 - 1.1
        b.box(bu0, bu1, bt0, bt1, z0, z0 + H_DIP, 'ChipBlack', top='PhotoTop')
        um = (u0 + u1) / 2
        for k in range(n):
            uc = um + (k - (n - 1) / 2) * 2.54
            for ta, tb in ((bt0 - 0.7, bt0), (bt1, bt1 + 0.7)):
                b.box(uc - 0.3, uc + 0.3, ta, tb, z0 - (0 if socket else 0.6), z0 + 1.6, 'Tin')
    else:
        bu0, bu1, bt0, bt1 = u0 + 1.1, u1 - 1.1, t0 + 1.0, t1 - 1.0
        b.box(bu0, bu1, bt0, bt1, z0, z0 + H_DIP, 'ChipBlack', top='PhotoTop')
        tm = (t0 + t1) / 2
        for k in range(n):
            tc = tm + (k - (n - 1) / 2) * 2.54
            for ua, ub in ((bu0 - 0.7, bu0), (bu1, bu1 + 0.7)):
                b.box(ua, ub, tc - 0.3, tc + 0.3, z0 - (0 if socket else 0.6), z0 + 1.6, 'Tin')


def build_chips():
    c = coll('Chips')
    b = B('SiS_85C496', c)
    qfp(b, 148.5, 178.5, 95.5, 126.0, 52, 52, H_PQFP)
    b.finish()
    b = B('SiS_85C497', c)
    qfp(b, 172.0, 205.5, 166.5, 199.5, 52, 52, H_PQFP)
    b.finish()
    b = B('SuperIO_FDC37C665GT', c)
    qfp(b, 10.5, 28.5, 107.5, 131.0, 20, 30, H_PQFP)
    b.finish()

    b = B('Cache_SRAM', c)                      # TAG + 8 data SRAMs, DIP-28 in sockets
    dip(b, 216.5, 250.5, 29.0, 38.0, 14, 'u', True)
    for k in range(8):
        t0 = 39.0 + 10.0 * k
        dip(b, 216.5, 250.5, t0, t0 + 9.0, 14, 'u', True)
    b.finish()

    b = B('BIOS_Award', c)                      # DIP-32 in a socket, label from the photo
    dip(b, 211.5, 253.5, 182.0, 198.0, 16, 'u', True)
    b.finish()

    b = B('KBC_AMIKEY2', c)                     # DIP-40
    dip(b, 3.0, 18.0, 143.0, 196.0, 20, 't', False)
    b.finish()

    b = B('Small_ICs', c)
    soic(b, 18.0, 30.0, 75.0, 86.0, 't', 10)               # GD75232 U2
    soic(b, 18.0, 30.0, 90.5, 101.5, 't', 10)              # GD75232 U3
    soic(b, 4.0, 12.0, 84.0, 93.0, 'u', 7)                 # U1
    for u0 in (62.0, 77.0, 95.0, 110.0):                   # 74F245 U11-U14
        soic(b, u0, u0 + 13.0, 76.5, 88.0, 't', 10)
    soic(b, 202.0, 215.0, 12.5, 21.0, 't', 7)              # U20
    soic(b, 200.5, 213.0, 34.0, 45.0, 't', 8)              # U21
    soic(b, 222.0, 234.0, 120.5, 126.0, 't', 8)            # AV9155
    soic(b, 216.5, 234.0, 129.5, 137.0, 't', 10)           # VT8228N
    soic(b, 128.0, 141.6, 131.6, 141.6, 't', 8)            # U15 (approx.)
    soic(b, 142.0, 152.0, 138.0, 144.0, 't', 7)            # U16 (approx.)
    soic(b, 197.0, 206.0, 105.0, 109.0, 't', 4)            # U22 (approx.)
    soic(b, 30.0, 39.0, 157.0, 164.0, 't', 7)              # U6 (approx.)
    b.finish()

    b = B('Crystals', c)
    b.box(239.0, 251.5, 129.5, 137.5, 0.2, 3.8, 'Tin', top='PhotoTop')     # Y2 14.318 MHz, lying flat
    b.cyl((140.0, 1.5), 1.5, 3.0, 12.0, 'Tin', n=10, axis='u')             # Y1
    b.cyl((173.5, 1.5), 1.5, 219.0, 228.0, 'Tin', n=10, axis='u')          # Y3 32.768 kHz
    b.finish()

    b = B('Battery_CR2032', c)
    b.cyl((240.0, 168.0), 11.25, 0, 2.0, 'Black', n=32)
    b.cyl((240.0, 168.0), 10.0, 2.0, 5.2, 'Steel', n=32, top='PhotoTop')
    b.box(250.0, 252.5, 165.0, 171.0, 0, 5.8, 'Black')
    b.box(248.5, 251.0, 166.5, 169.5, 5.4, 5.8, 'Tin')
    b.finish()


# ------------------------------------------------------------------ connectors
def build_connectors():
    c = coll('Connectors')
    b = B('Keyboard_DIN', c)                    # 5-pin DIN, right angle, shell faces the rear panel
    tc = 28.5
    b.box(0.0, 12.0, 19.5, 37.5, 0, H_DIN, 'Steel')
    b.cyl((tc, DIN_ZC), DIN_R, -2.5, 0.0, 'Steel', n=24, axis='u')
    b.cyl((tc, DIN_ZC), 5.4, -2.52, -2.5, 'Dark', n=24, axis='u')
    for k in range(5):                                                 # 180-degree pin circle
        a = math.pi * (k / 4.0)
        b.cyl((tc + 3.5 * math.cos(a), DIN_ZC + 3.5 * math.sin(a) - 1.0), 0.5, -2.6, -2.5, 'Tin', n=6, axis='u')
    b.finish()
    b = B('Ferrite_L1_L4', c)
    for tcb in (60.5, 64.0, 67.5, 71.0):
        b.cyl((tcb, 1.7), 1.6, 3.5, 10.0, 'Black', n=10, axis='u')
    b.finish()


# ------------------------------------------------------------------ headers and jumpers
def pins(b, u0, t0, nu, nt):
    """Open 2.54 mm pin header; (u0, t0) is the centre of the first pin."""
    b.box(u0 - 1.27, u0 + (nu - 1) * 2.54 + 1.27, t0 - 1.27, t0 + (nt - 1) * 2.54 + 1.27, 0, H_HDR_BASE, 'Black')
    for i in range(nu):
        for j in range(nt):
            u, t = u0 + i * 2.54, t0 + j * 2.54
            b.box(u - 0.32, u + 0.32, t - 0.32, t + 0.32, H_HDR_BASE, H_HDR_PIN, 'Gold')


def hdr(b, u0, u1, t0, t1, nu, nt):
    """Pin header centred in a measured outline."""
    pins(b, (u0 + u1) / 2 - (nu - 1) * 1.27, (t0 + t1) / 2 - (nt - 1) * 1.27, nu, nt)


def cap(b, u0, t0, i, j, along, m='Blue'):
    u, t = u0 + i * 2.54, t0 + j * 2.54
    if along == 't':
        b.box(u - 1.2, u + 1.2, t - 1.2, t + 2.54 + 1.2, H_HDR_BASE, H_HDR_PIN + 0.1, m)
    else:
        b.box(u - 1.2, u + 2.54 + 1.2, t - 1.2, t + 1.2, H_HDR_BASE, H_HDR_PIN + 0.1, m)


def build_headers():
    c = coll('Headers & jumpers')
    for name, u0, u1, t0, t1, nu, nt in (('Floppy_CN5', 25.0, 70.0, 45.0, 52.5, 17, 2),
                                         ('IDE_Primary_CN6', 77.0, 130.0, 45.0, 52.5, 20, 2),
                                         ('IDE_Secondary_CN7', 77.0, 130.0, 60.0, 67.0, 20, 2),
                                         ('Parallel_CN4', 37.5, 70.0, 60.0, 67.0, 13, 2),
                                         ('Serial2_CN3', 16.0, 30.0, 55.5, 60.0, 5, 2),
                                         ('Serial1_CN2', 16.0, 30.0, 65.5, 71.0, 5, 2),
                                         ('PS2Mouse_CN1', 3.5, 9.0, 43.0, 55.0, 2, 5)):
        b = B(name, c)
        hdr(b, u0, u1, t0, t1, nu, nt)
        b.finish()

    b = B('Header_FrontPanel_J2', c)
    pins(b, 213.6, 209.2, 10, 2)
    b.finish()

    b = B('Jumpers', c)
    # CPU SEL JP18-JP24: 6 x 8 grid
    pins(b, 235.5, 9.6, 6, 8)
    for j in (0, 1, 2, 3, 7):
        cap(b, 235.5, 9.6, 0, j, 'u')
    for j in (0, 1, 2):
        cap(b, 235.5, 9.6, 4, j, 'u')
    # cache size JP15-JP17
    pins(b, 209.3, 23.9, 3, 3)
    for j in range(3):
        cap(b, 209.3, 23.9, 0, j, 'u')
    pins(b, 214.4, 121.4, 1, 3)                 # JP25
    cap(b, 214.4, 121.4, 0, 1, 't')
    pins(b, 245.5, 120.4, 3, 3)                 # JP26-JP28
    cap(b, 245.5, 120.4, 1, 0, 'u')
    cap(b, 245.5, 120.4, 1, 1, 'u')
    cap(b, 245.5, 120.4, 0, 2, 'u')
    pins(b, 245.5, 149.2, 3, 2)                 # JP29 / JP30
    cap(b, 245.5, 149.2, 0, 0, 'u')
    cap(b, 245.5, 149.2, 0, 1, 'u')
    pins(b, 213.5, 200.1, 3, 2)                 # JP32 / JP33
    cap(b, 213.5, 200.1, 0, 0, 'u')
    cap(b, 213.5, 200.1, 0, 1, 'u')
    pins(b, 5.4, 94.5, 3, 1)                    # JP1
    cap(b, 5.4, 94.5, 1, 0, 'u')
    pins(b, 119.2, 5.0, 1, 3)                   # JP7
    cap(b, 119.2, 5.0, 0, 1, 't')
    pins(b, 17.2, 199.1, 1, 3)                  # JP8
    cap(b, 17.2, 199.1, 0, 1, 't')
    pins(b, 61.5, 158.2, 3, 2)                  # JP9 / JP10
    cap(b, 61.5, 158.2, 1, 0, 'u')
    cap(b, 61.5, 158.2, 1, 1, 'u')
    pins(b, 115.4, 180.5, 3, 1)                 # JP14
    cap(b, 115.4, 180.5, 0, 0, 'u')
    b.finish()


# ------------------------------------------------------------------ presentation
def build_presentation():
    c = coll('Presentation')
    sun = bpy.data.objects.new(PFX + 'Sun', bpy.data.lights.new(PFX + 'Sun', 'SUN'))
    sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(35), math.radians(10), math.radians(25))
    c.objects.link(sun)
    cam = bpy.data.objects.new(PFX + 'Camera', bpy.data.cameras.new(PFX + 'Camera'))
    cam.location = (0.14, -0.27, 0.27)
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
    build_socket3()
    build_power()
    build_chips()
    build_connectors()
    build_headers()
    build_presentation()
    tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == 'MESH' for p in o.data.polygons)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND, relative_remap=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_mainfile()
    print(f'PVI build OK: {sum(1 for o in bpy.data.objects if o.type == "MESH")} mesh objects, {tris} triangles -> {BLEND}')


main()
