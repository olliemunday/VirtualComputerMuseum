"""pc-tower-atx-1: generic late-1990s beige ATX mid tower (empty case for the PC Builder) - procedural build.

Run:  blender --background --factory-startup --python <ROOT>/scripts/build.py
Builds everything from scratch with procedural (node) materials and saves <ROOT>/pc-tower-atx-1.blend.
No bake and no export here: scripts/bake.py bakes the materials to atlases and writes the GLB.

Frame (same as pc-tower-3 / pc-case-vionex): metres, Z up, front = -Y, rear = +Y, origin = floor centre.
The motherboard sits on the +X wall, component side facing -X; the U-shaped cover lifts off to open the -X side.
All dimensions below are mm.  Every object has an identity transform (mesh data is in the case frame).

Layout, top to bottom on the front: 2 x 5.25" bays, 2 x 3.5" external (floppy) bays, then power / reset / LEDs
and the bowed intake fascia.  Inside: one 3.5" cage carries the two floppy bays and three hard disk bays below
them; PSU top rear; ATX board area with standoffs, 7 slot openings and the ATX I/O aperture on the rear.

Mount empties (PC Builder, see README.md):
  Mount_Board         origin of a 305 x 213 mm board modelled like asus-tx97-xe.blend (PCB centre, +x to the PS/2
                      corner, +y to the rear edge, +z off the component side), rotated -90 deg about Y.
  Mount_Bay525_1/2    x centre, z = bay bottom, y = bezel face + 74 mm (the floppy GLB's origin convention).
  Mount_Bay35_1/2     same convention, external 3.5" bays.
  Mount_HDD_1/2/3     same convention, internal bays (drive front at the cage front, y = -200).

ob['bake'] = 0 marks parts bake.py leaves alone (LED lenses, text): they keep their flat material.
"""
import bpy, bmesh, math, os
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BLEND = os.path.join(ROOT, 'pc-tower-atx-1.blend')
PFX = 'ATX1 '
MM = 0.001

# ------------------------------------------------------------------ dimensions (mm)
HW = 97.0                    # chassis half width (steel); cover and bezel are 1 mm wider each side
H = 440.0                    # chassis height
YF, YR = -205.0, 215.0       # chassis front plate outer face, rear panel outer face
BEZ = -230.0                 # bezel front face
FACE = BEZ + 1.0             # front face of blank covers / fitted drives
BOW = 14.0                   # how far the lower fascia bulges out of the bezel face
CR = 3.0                     # corner radius of the cover and the bezel
GAP = 0.12                   # clearance between a blank cover / drive face and its neighbours
LIFT = 0.35                  # lettering stands this far off its surface (separate meshes must not z-fight)

# bays: z of each bay's bottom
# Bay openings are larger than the drives so nothing touches: a 5.25" drive is 146.05 x 41.3 mm, a 3.5" drive
# 101.6 x 25.4 mm. B* = bottom of the opening, P* = pitch, W* = width; a drive sits DZ* above the bottom.
B525 = {1: 377.6, 2: 335.0}; P525, W525, DZ525 = 42.6, 149.0, 0.65
B35 = {1: 305.0, 2: 278.0};  P35, W35, DZ35 = 27.0, 103.6, 0.8
BHDD = {1: 250.0, 2: 223.0, 3: 196.0}                       # internal bays: z of the drive's underside
CAGE35_Z0 = 193.0
WIN525 = (-W525 / 2, W525 / 2, B525[2], B525[1] + P525)
WIN35 = (-W35 / 2, W35 / 2, B35[2], B35[1] + P35)

# motherboard (TX97-XE frame, see docstring).  Board plane = tray - 6.35 mm standoff - half PCB.
TRAY_X = HW - 1.0
BOARD_X = TRAY_X - 6.35 - 0.8
BOARD_Y = 105.0              # board rear edge (+106.5) ends 1.5 mm inside the rear panel's inner face
BOARD_Z = 174.5              # board spans z 22 .. 327
ATX_HOLES = [(17.4, 9.8), (95.4, 9.7), (141.3, 9.6), (300.8, 32.3), (16.8, 164.6),
             (141.7, 164.7), (298.5, 164.7), (16.9, 201.4), (141.7, 201.5)]   # xl, yr (TX97 build.py HOLES)
BW, BD = 305.0, 213.0

# rear slot openings: opening n (1 = nearest the I/O block) spans z SLOT_Z(n) .. +SLOT_W
PITCH, SLOT_W = 20.32, 18.3
SLOT_Z = lambda n: BOARD_Z - 150.0 + (7 - n) * PITCH
SLOT_X0, SLOT_X1 = BOARD_X - 107.2, BOARD_X - 1.2
IO = (BOARD_X - 43.0, BOARD_X + 1.5, BOARD_Z - 5.0, BOARD_Z + 153.75)   # ATX I/O aperture 44.45 x 158.75

PSU = (-75.0, 75.0, 73.0, 213.0, 350.0, 436.0)   # x0 x1 y0 y1 z0 z1 (150 x 140 x 86)

FZ0, FZ1 = 8.0, 216.0        # bowed fascia extent in z
FHW = HW - 3.0               # and its half width (inside the bezel's rounded corners)
VENT_Z = [30.0 + k * 11.0 for k in range(9)]; VENT_H, VENT_X = 4.5, 68.0

# ------------------------------------------------------------------ scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1.0
try:
    FONT = bpy.data.fonts.load('/System/Library/Fonts/Supplemental/Arial Bold.ttf')
except Exception:
    FONT = None

# ------------------------------------------------------------------ materials (procedural; bake.py flattens them)
MATS = {}


def _new(name):
    m = bpy.data.materials.new(PFX + name)
    m.use_nodes = True
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    MATS[name] = m
    return m, nt, p


def flat(name, rgb, rough=0.5, metal=0.0, emit=None):
    m, nt, p = _new(name)
    p.inputs['Base Color'].default_value = (*rgb, 1.0)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    if emit:
        p.inputs['Emission Color'].default_value = (*emit, 1.0)
        p.inputs['Emission Strength'].default_value = 0.0      # off; the app lights LEDs at runtime
    m.diffuse_color = (*rgb, 1.0)


def surface(name, rgb, rough, metal, kind):
    """kind: 'plastic' (fine moulded grain), 'paint' (orange peel), 'steel' (rolled sheet streaks)."""
    m, nt, p = _new(name)
    L = nt.links.new
    m.diffuse_color = (*rgb, 1.0)
    p.inputs['Metallic'].default_value = metal

    def coords(scale):
        tc, mp = nt.nodes.new('ShaderNodeTexCoord'), nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = scale
        L(tc.outputs['Object'], mp.inputs['Vector'])
        return mp.outputs['Vector']

    def noise(vec, scale, detail=2.0):
        n = nt.nodes.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value, n.inputs['Detail'].default_value = scale, detail
        L(vec, n.inputs['Vector'])
        return n.outputs['Fac']

    def remap(fac, lo, hi):
        r = nt.nodes.new('ShaderNodeMapRange')
        r.inputs['From Min'].default_value, r.inputs['From Max'].default_value = 0.3, 0.7
        r.inputs['To Min'].default_value, r.inputs['To Max'].default_value = lo, hi
        L(fac, r.inputs['Value'])
        return r.outputs['Result']

    def tint(fac, lo, hi):
        mx = nt.nodes.new('ShaderNodeMix')
        mx.data_type = 'RGBA'
        mx.inputs[6].default_value = (*[c * lo for c in rgb], 1.0)
        mx.inputs[7].default_value = (*[min(c * hi, 1.0) for c in rgb], 1.0)
        L(fac, mx.inputs[0])
        return mx.outputs[2]

    def bump(height, strength, dist):
        b = nt.nodes.new('ShaderNodeBump')
        b.inputs['Strength'].default_value, b.inputs['Distance'].default_value = strength, dist
        L(height, b.inputs['Height'])
        L(b.outputs['Normal'], p.inputs['Normal'])

    uni = coords((1, 1, 1))
    if kind == 'steel':
        streak = noise(coords((350, 350, 5)), 1.0, 4.0)
        L(tint(remap(streak, 0.0, 1.0), 0.93, 1.06), p.inputs['Base Color'])
        L(remap(noise(uni, 14.0, 3.0), rough - 0.09, rough + 0.09), p.inputs['Roughness'])
        bump(streak, 0.25, 0.0002)
    else:
        L(tint(remap(noise(uni, 5.0, 3.0), 0.0, 1.0), 0.95, 1.04), p.inputs['Base Color'])
        L(remap(noise(uni, 60.0, 2.0), rough - 0.05, rough + 0.05), p.inputs['Roughness'])
        if kind == 'plastic':
            bump(noise(uni, 1100.0, 1.0), 0.6, 0.0003)
        else:
            bump(noise(uni, 650.0, 2.0), 0.35, 0.0005)


surface('Beige plastic', (0.66, 0.60, 0.47), 0.52, 0.0, 'plastic')
surface('Beige plastic dark', (0.55, 0.49, 0.38), 0.50, 0.0, 'plastic')
surface('Beige paint', (0.63, 0.575, 0.45), 0.48, 0.0, 'paint')
surface('Steel', (0.56, 0.57, 0.58), 0.40, 0.85, 'steel')
surface('Steel bright', (0.74, 0.75, 0.76), 0.28, 0.9, 'steel')
surface('PSU steel', (0.50, 0.51, 0.52), 0.46, 0.8, 'steel')
surface('Black plastic', (0.035, 0.035, 0.035), 0.42, 0.0, 'plastic')
surface('Label white', (0.82, 0.82, 0.78), 0.55, 0.0, 'paint')
flat('Dark', (0.012, 0.012, 0.012), 0.9)
flat('Rubber', (0.02, 0.02, 0.02), 0.95)
flat('Brass', (0.72, 0.53, 0.20), 0.35, 1.0)
flat('Red plastic', (0.50, 0.03, 0.02), 0.5)
flat('Fan grey', (0.08, 0.08, 0.085), 0.5)
flat('Badge blue', (0.03, 0.06, 0.16), 0.3, 0.6)
flat('Wire white', (0.75, 0.75, 0.72), 0.6)
flat('Wire green', (0.05, 0.35, 0.10), 0.6)
flat('Wire red', (0.55, 0.04, 0.03), 0.6)
flat('Wire blue', (0.05, 0.12, 0.5), 0.6)
flat('Legend ink', (0.16, 0.14, 0.11), 0.6)
flat('Label ink', (0.03, 0.03, 0.03), 0.6)
flat('Badge silver', (0.80, 0.80, 0.80), 0.3, 1.0)
flat('LED green', (0.10, 0.45, 0.12), 0.25, emit=(0.1, 1.0, 0.15))
flat('LED amber', (0.55, 0.30, 0.04), 0.25, emit=(1.0, 0.5, 0.05))

COLLS = {}


def coll(name):
    if name not in COLLS:
        c = bpy.data.collections.new(name)
        scene.collection.children.link(c)
        COLLS[name] = c
    return COLLS[name]


C_COVER, C_BEZEL, C_CHASSIS = '01 Cover and screws', '02 Front bezel', '03 Chassis'
C_REAR, C_CAGES, C_SLOTS, C_MOUNTS = '04 Rear panel and PSU', '05 Drive cages', '06 Slot brackets', '07 Mounts'


def evaluated_mesh(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    return bpy.data.meshes.new_from_object(ob.evaluated_get(dg))


# ------------------------------------------------------------------ mesh builder
class B:
    def __init__(self, name, collection, material):
        self.name, self.coll, self.mats, self.bm, self._cut = name, collection, [material], bmesh.new(), None

    @property
    def cut(self):
        """Builder for shapes that are cut out of this part (boolean difference) in done()."""
        if self._cut is None:
            self._cut = B(self.name + ' cutter', None, self.mats[0])
        return self._cut

    def mi(self, m):
        if m is None:
            return 0
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def box(self, x0, x1, y0, y1, z0, z1, m=None):
        mi, bm = self.mi(m), self.bm
        (x0, x1), (y0, y1), (z0, z1) = sorted((x0, x1)), sorted((y0, y1)), sorted((z0, z1))
        v = [bm.verts.new((x * MM, y * MM, z * MM)) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
        for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
            bm.faces.new([v[i] for i in q]).material_index = mi
        return self

    @staticmethod
    def _p(axis, a, u, w):
        return {'x': (a, u, w), 'y': (u, a, w), 'z': (u, w, a)}[axis]

    def prism(self, axis, pts, a0, a1, m=None):
        """Convex polygon `pts` (in the two other axes) extruded along `axis` from a0 to a1."""
        mi, bm = self.mi(m), self.bm
        r0 = [bm.verts.new(Vector(self._p(axis, a0, u, w)) * MM) for u, w in pts]
        r1 = [bm.verts.new(Vector(self._p(axis, a1, u, w)) * MM) for u, w in pts]
        n = len(pts)
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((r0[i], r0[j], r1[j], r1[i])).material_index = mi
        bm.faces.new(r0).material_index = mi
        bm.faces.new(list(reversed(r1))).material_index = mi
        return self

    def cyl(self, axis, c, r, a0, a1, m=None, seg=24, r_in=0.0, r1=None):
        """Cylinder along `axis` from a0 to a1 (ring when r_in > 0, cone frustum when r1 is given)."""
        mi, bm = self.mi(m), self.bm
        r1 = r if r1 is None else r1

        def ring(a, rr):
            return [bm.verts.new(Vector(self._p(axis, a, c[0] + rr * math.cos(2 * math.pi * i / seg),
                                                c[1] + rr * math.sin(2 * math.pi * i / seg))) * MM) for i in range(seg)]
        o0, o1 = ring(a0, r), ring(a1, r1)
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((o0[i], o0[j], o1[j], o1[i])).material_index = mi
        if r_in > 0:
            i0, i1 = ring(a0, r_in), ring(a1, r_in)
            for i in range(seg):
                j = (i + 1) % seg
                bm.faces.new((i0[i], i1[i], i1[j], i0[j])).material_index = mi
                bm.faces.new((o0[i], i0[i], i0[j], o0[j])).material_index = mi
                bm.faces.new((o1[i], o1[j], i1[j], i1[i])).material_index = mi
        else:
            bm.faces.new(o0).material_index = mi
            bm.faces.new(list(reversed(o1))).material_index = mi
        return self

    def slot(self, axis, c, r, a0, a1, length, along=0, m=None, n=5):
        """Stadium-shaped screw slot along `axis`; `length` overall, running along c[along]."""
        h = max(length / 2 - r, 0.0)
        pts = [(h + r * math.cos(math.radians(-90 + 180 * i / n)), r * math.sin(math.radians(-90 + 180 * i / n))) for i in range(n + 1)]
        pts += [(-h + r * math.cos(math.radians(90 + 180 * i / n)), r * math.sin(math.radians(90 + 180 * i / n))) for i in range(n + 1)]
        if along == 1:
            pts = [(-w, u) for u, w in pts]
        return self.prism(axis, [(c[0] + u, c[1] + w) for u, w in pts], a0, a1, m)

    def hexholes(self, cx, cz, radius, y0, y1, r=2.1, m=None):
        """Staggered round-hole vent pattern in an XZ sheet."""
        for row in range(-12, 13):
            for col in range(-12, 13):
                x, z = cx + col * 5.6 + (row % 2) * 2.8, cz + row * 4.85
                if math.hypot(x - cx, z - cz) <= radius:
                    self.cyl('y', (x, z), r, y0, y1, m, seg=8)
        return self

    def screw(self, axis, c, r, a_seat, a_top, m=None):
        """Hex washer-head screw: flange, hex head and a Phillips recess. a_top is the outer end."""
        d = 1 if a_top > a_seat else -1
        self.cyl(axis, c, r * 1.25, a_seat, a_seat + d * 0.5, m, seg=16)
        self.cyl(axis, c, r, a_seat + d * 0.5, a_top, m, seg=6)
        for along in (0, 1):
            h, w = (r * 0.62, r * 0.13) if along == 0 else (r * 0.13, r * 0.62)
            pts = [(c[0] - h, c[1] - w), (c[0] + h, c[1] - w), (c[0] + h, c[1] + w), (c[0] - h, c[1] + w)]
            self.prism(axis, pts, a_top - d * 0.2, a_top + d * 0.03, 'Dark')
        return self

    def plate(self, x0, x1, z0, z1, y0, y1, holes=(), m=None):
        """Sheet in the XZ plane, y0..y1 thick, with rectangular through holes (hx0, hx1, hz0, hz1). One manifold shell."""
        mi, bm = self.mi(m), self.bm
        clip = lambda v, a, b: min(max(v, a), b)
        xs = sorted({x0, x1, *[clip(v, x0, x1) for h in holes for v in h[:2]]})
        zs = sorted({z0, z1, *[clip(v, z0, z1) for h in holes for v in h[2:]]})

        def filled(i, j):
            if not (0 <= i < len(xs) - 1 and 0 <= j < len(zs) - 1):
                return False
            cx, cz = (xs[i] + xs[i + 1]) / 2, (zs[j] + zs[j + 1]) / 2
            return not any(h[0] < cx < h[1] and h[2] < cz < h[3] for h in holes)
        V = {}

        def vert(i, j, k):
            if (i, j, k) not in V:
                V[(i, j, k)] = bm.verts.new((xs[i] * MM, (y0, y1)[k] * MM, zs[j] * MM))
            return V[(i, j, k)]
        for i in range(len(xs) - 1):
            for j in range(len(zs) - 1):
                if not filled(i, j):
                    continue
                for k in (0, 1):
                    bm.faces.new((vert(i, j, k), vert(i + 1, j, k), vert(i + 1, j + 1, k), vert(i, j + 1, k))).material_index = mi
                for (ni, nj), (a, b) in (((i - 1, j), ((i, j), (i, j + 1))), ((i + 1, j), ((i + 1, j), (i + 1, j + 1))),
                                         ((i, j - 1), ((i, j), (i + 1, j))), ((i, j + 1), ((i, j + 1), (i + 1, j + 1)))):
                    if not filled(ni, nj):
                        bm.faces.new((vert(*a, 0), vert(*b, 0), vert(*b, 1), vert(*a, 1))).material_index = mi
        return self

    def shell_y(self, outer, inner, y0, y1, m=None):
        """Sheet whose XZ section runs between two polylines (same point count), extruded from y0 to y1."""
        mi, bm = self.mi(m), self.bm
        mk = lambda pts, y: [bm.verts.new((x * MM, y * MM, z * MM)) for x, z in pts]
        o0, o1, i0, i1 = mk(outer, y0), mk(outer, y1), mk(inner, y0), mk(inner, y1)
        n = len(outer)
        for i in range(n - 1):
            for quad in ((o0[i], o0[i + 1], o1[i + 1], o1[i]), (i0[i], i1[i], i1[i + 1], i0[i + 1]),
                         (o0[i], i0[i], i0[i + 1], o0[i + 1]), (o1[i], o1[i + 1], i1[i + 1], i1[i])):
                bm.faces.new(quad).material_index = mi
        for k in (0, n - 1):
            bm.faces.new((o0[k], o1[k], i1[k], i0[k])).material_index = mi
        return self

    def done(self, chamfer=None, edge_bevel=None, bake=True, solid=True):
        """chamfer: 1-segment bevel (mm) on every sharp edge.  edge_bevel = (mm, fn(edge) -> bool): rounded bevel
        on the chosen sharp edges.  Then the cutter (self.cut) is subtracted; the exact solver's self-union also
        merges the part's own touching / overlapping shells, so no coplanar faces are left inside a part
        (solid=False skips this for open surfaces).  Shading: smooth, sharp over 35 deg."""
        bm = self.bm
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.normal_update()
        sharp = lambda e: len(e.link_faces) == 2 and e.calc_face_angle(0.0) > 0.6
        if edge_bevel:
            w, fn = edge_bevel
            es = [e for e in bm.edges if sharp(e) and fn(e)]
            bmesh.ops.bevel(bm, geom=es, offset=w * MM, offset_type='OFFSET', segments=4, profile=0.5, affect='EDGES')
        if chamfer:
            es = [e for e in bm.edges if sharp(e)]
            bmesh.ops.bevel(bm, geom=es, offset=chamfer * MM, offset_type='OFFSET', segments=1, profile=0.5,
                            affect='EDGES', clamp_overlap=True)
        me = bpy.data.meshes.new(self.name)
        bm.to_mesh(me)
        bm.free()
        for m in self.mats:
            me.materials.append(MATS[m])
        ob = bpy.data.objects.new(self.name, me)
        coll(self.coll).objects.link(ob)
        if solid and self._cut is None:
            self.cut.box(9000, 9001, 9000, 9001, 9000, 9001)      # nothing to cut: self-union only
        if self._cut is not None:
            cb = self._cut.bm
            bmesh.ops.recalc_face_normals(cb, faces=cb.faces[:])
            cme = bpy.data.meshes.new(self.name + ' cutter')
            cb.to_mesh(cme)
            cb.free()
            cob = bpy.data.objects.new(self.name + ' cutter', cme)
            scene.collection.objects.link(cob)
            mod = ob.modifiers.new('cut', 'BOOLEAN')
            mod.operation, mod.object, mod.solver = 'DIFFERENCE', cob, 'EXACT'
            mod.use_self = True               # parts are built from touching / overlapping boxes
            me2 = evaluated_mesh(ob)
            ob.modifiers.clear()
            ob.data = me2
            me2.name = self.name
            bpy.data.meshes.remove(me)
            bpy.data.objects.remove(cob)
            bpy.data.meshes.remove(cme)
            me = me2
        for p in me.polygons:
            p.use_smooth = True
        me.set_sharp_from_angle(angle=math.radians(35))
        if not bake:
            ob['bake'] = 0
        return ob


def text(name, body, size, x, y, z, collection, material, face='front', align='CENTER', line=1.0):
    """Flat lettering as a mesh. face 'front': reads from the front (-Y); 'left': reads from the open (-X) side."""
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body, cu.size, cu.align_x, cu.align_y, cu.space_line, cu.resolution_u = body, size * MM, align, 'CENTER', line, 2
    if FONT:
        cu.font = FONT
    tmp = bpy.data.objects.new(name + ' tmp', cu)
    scene.collection.objects.link(tmp)
    tmp.location = (x * MM, y * MM, z * MM)
    tmp.rotation_euler = (math.radians(90), 0, 0) if face == 'front' else (math.radians(90), 0, math.radians(-90))
    me = evaluated_mesh(tmp)
    me.transform(tmp.matrix_world)
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)
    me.name = name
    me.materials.append(MATS[material])
    ob = bpy.data.objects.new(name, me)
    coll(collection).objects.link(ob)
    ob['bake'] = 0
    return ob


def tube(name, pts, radius, collection, material):
    """Round wire along a smooth path through `pts` (mm)."""
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.resolution_u, cu.use_fill_caps = '3D', radius * MM, 1, 5, True
    sp = cu.splines.new('BEZIER')
    sp.bezier_points.add(len(pts) - 1)
    for bp, p in zip(sp.bezier_points, pts):
        bp.co = Vector(p) * MM
        bp.handle_left_type = bp.handle_right_type = 'AUTO'
    tmp = bpy.data.objects.new(name + ' tmp', cu)
    scene.collection.objects.link(tmp)
    me = evaluated_mesh(tmp)
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)
    me.name = name
    me.materials.append(MATS[material])
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    coll(collection).objects.link(ob)
    return ob


def fascia_bow(x, z):
    t = min(max((z - FZ0) / (FZ1 - FZ0), 0.0), 1.0)
    return BOW * math.cos(math.pi * x / (2 * FHW)) * math.sin(math.pi * t) ** 0.35


def empty(name, m4, size=0.02):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type, e.empty_display_size = 'ARROWS', size
    e.matrix_world = m4
    coll(C_MOUNTS).objects.link(e)
    return e


T = lambda x, y, z: Matrix.Translation((x * MM, y * MM, z * MM))
near = lambda a, b: abs(a - b * MM) < 1e-6


# ------------------------------------------------------------------ 01 cover and its screws
def cover_profile(off):
    xo, zt, r, seg = HW + 1 - off, H + 1 - off, CR - off, 5
    pts = [(-xo, 0.0)]
    pts += [(-xo + r + r * math.cos(math.pi - math.pi / 2 * i / seg), zt - r + r * math.sin(math.pi - math.pi / 2 * i / seg)) for i in range(seg + 1)]
    pts += [(xo - r + r * math.cos(math.pi / 2 - math.pi / 2 * i / seg), zt - r + r * math.sin(math.pi / 2 - math.pi / 2 * i / seg)) for i in range(seg + 1)]
    return pts + [(xo, 0.0)]


def build_cover():
    b = B('One-piece top and side panel', C_COVER, 'Beige paint')
    b.shell_y(cover_profile(0), cover_profile(1), YF, YR)
    b.box(-HW - 1, -HW + 6, YR, YR + 1, 0, H - 4)          # rear flanges the screws go through
    b.box(HW - 6, HW + 1, YR, YR + 1, 0, H - 4)
    b.box(-HW + 4, HW - 4, YR, YR + 1, H - 5, H + 1)
    for s in (-1, 1):                                      # stamped vent slots low on both sides
        for col in range(3):
            for row in range(12):
                b.cut.slot('x', (-150.0 + col * 42.0, 40.0 + row * 8.0), 1.5, s * (HW - 0.6), s * (HW + 1.6), 34.0, 0)
    for x, z in ((-HW + 2.5, 220.0), (HW - 2.5, 340.0), (0.0, H - 2.0)):
        b.cut.cyl('y', (x, z), 2.0, YR - 0.5, YR + 1.5, seg=12)
    b.done()
    for nm, x, z in (('Left', -HW + 2.5, 220.0), ('Right', HW - 2.5, 340.0), ('Top', 0.0, H - 2.0)):
        s = B(f'Case Screw - {nm}', C_COVER, 'Steel bright')
        s.screw('y', (x, z), 3.4, YR + 1, YR + 3.4)
        s.cyl('y', (x, z), 1.6, YR - 6, YR + 1, seg=10)
        s.done()


# ------------------------------------------------------------------ 02 front bezel
def build_bezel():
    b = B('Front bezel', C_BEZEL, 'Beige plastic')
    b.plate(-HW - 1, HW + 1, 0, H + 1, BEZ, YF, holes=(WIN525, WIN35))
    for z in (276.4, 219.0, 426.0):                                    # moulded accent grooves
        b.cut.box(-HW + 5, HW - 5, BEZ - 1, BEZ + 0.7, z, z + 1.2)
    b.cut.cyl('y', (72, 258), 12.6, BEZ - 1, BEZ + 1.6, seg=40)        # power button well
    b.cut.cyl('y', (72, 234), 5.6, BEZ - 1, BEZ + 2.2, seg=24)         # reset button well
    for z in (262.0, 250.0):                                           # LED windows
        b.cut.box(-78.4, -68.6, BEZ - 1, BEZ + 1.2, z - 0.4, z + 3.9)
    side = lambda e: all(near(abs(p.co.x), HW + 1) for p in e.verts)
    top = lambda e: all(near(p.co.z, H + 1) for p in e.verts)
    front = lambda e: all(near(p.co.y, BEZ) for p in e.verts)
    b.done(edge_bevel=(CR, lambda e: (front(e) and (side(e) or top(e))) or (side(e) and top(e))))

    # bowed lower fascia: a height field over the bezel face with the intake slots sunk into it
    b = B('Lower front fascia - bowed intake panel', C_BEZEL, 'Beige plastic')
    xs = sorted({-FHW + 2 * FHW * i / 44 for i in range(45)} | {s * v for s in (-1, 1) for v in (VENT_X, VENT_X + 1.2)})
    zs = {FZ0 + (FZ1 - FZ0) * j / 26 for j in range(27)} | {FZ0 + 1.5, FZ0 + 4, FZ1 - 1.5, FZ1 - 4}
    for z in VENT_Z:
        zs |= {z - 1.0, z, z + VENT_H, z + VENT_H + 1.0}
    zs = sorted(zs)

    def sunk(x, z):
        return abs(x) <= VENT_X + 1e-6 and any(vz - 1e-6 <= z <= vz + VENT_H + 1e-6 for vz in VENT_Z)

    def fy(x, z):
        bow = fascia_bow(x, z)
        return BEZ - 0.6 - bow + (max(min(4.5, bow + 0.2), 0.0) if sunk(x, z) else 0.0)
    grid = [[b.bm.verts.new((x * MM, fy(x, z) * MM, z * MM)) for z in zs] for x in xs]
    skirt = lambda i, j: b.bm.verts.new((xs[i] * MM, (BEZ + 0.4) * MM, zs[j] * MM))
    nx, nz = len(xs) - 1, len(zs) - 1
    sx = {j: [skirt(i, j) for i in range(nx + 1)] for j in (0, nz)}
    sz = {i: [sx[0][i]] + [skirt(i, j) for j in range(1, nz)] + [sx[nz][i]] for i in (0, nx)}
    for j in (0, nz):
        for i in range(nx):
            b.bm.faces.new((grid[i][j], grid[i + 1][j], sx[j][i + 1], sx[j][i]))
    for i in (0, nx):
        for j in range(nz):
            b.bm.faces.new((grid[i][j], grid[i][j + 1], sz[i][j + 1], sz[i][j]))
    dark = b.mi('Dark')
    for i in range(len(xs) - 1):
        for j in range(len(zs) - 1):
            f = b.bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
            if all(sunk(xs[a], zs[c]) for a in (i, i + 1) for c in (j, j + 1)):
                f.material_index = dark
    b.done(solid=False)

    for n in (1, 2):
        z = B525[n]
        b = B(f'5.25 Bay {n} blank cover', C_BEZEL, 'Beige plastic')
        b.box(-W525 / 2 + GAP, W525 / 2 - GAP, FACE, FACE + 3, z + GAP / 2, z + P525 - GAP / 2)
        for gz in (z + 5.0, z + P525 - 5.7):                               # moulded lines
            b.cut.box(-W525 / 2 + 6, W525 / 2 - 6, FACE - 1, FACE + 0.45, gz, gz + 0.7)
        b.done(chamfer=0.2)
        z = B35[n]
        b = B(f'3.5 Bay {n} blank cover', C_BEZEL, 'Beige plastic')
        b.box(-W35 / 2 + GAP, W35 / 2 - GAP, FACE, FACE + 3, z + GAP / 2, z + P35 - GAP / 2)
        b.cut.box(-W35 / 2 + 6, W35 / 2 - 6, FACE - 1, FACE + 0.45, z + P35 / 2 - 0.35, z + P35 / 2 + 0.35)
        b.done(chamfer=0.2)

    b = B('Power button', C_BEZEL, 'Beige plastic dark')
    b.cyl('y', (72, 258), 11.8, BEZ - 1.6, BEZ + 6, seg=40)
    b.done(chamfer=0.7)
    b = B('Reset button', C_BEZEL, 'Beige plastic dark')
    b.cyl('y', (72, 234), 4.9, BEZ + 0.6, BEZ + 6, seg=24)
    b.done(chamfer=0.3)
    B('Power LED - clear rectangular lens', C_BEZEL, 'LED green').box(-78, -69, BEZ - 0.5, BEZ + 2, 262, 265.5).done(chamfer=0.25, bake=False)
    B('Disk Activity LED - clear rectangular lens', C_BEZEL, 'LED amber').box(-78, -69, BEZ - 0.5, BEZ + 2, 250, 253.5).done(chamfer=0.25, bake=False)
    text('Front bezel - legend POWER', 'POWER', 2.3, -66.0, BEZ - LIFT, 263.7, C_BEZEL, 'Legend ink', align='LEFT')
    text('Front bezel - legend HDD', 'HDD', 2.3, -66.0, BEZ - LIFT, 251.7, C_BEZEL, 'Legend ink', align='LEFT')
    text('Front bezel - legend RESET', 'RESET', 2.1, 72.0, BEZ - LIFT, 225.0, C_BEZEL, 'Legend ink')

    b = B('Case badge', C_BEZEL, 'Badge blue')
    b.box(-80, -54, BEZ - 0.7, BEZ + 0.5, 226, 242)
    b.box(-79.3, -54.7, BEZ - 0.8, BEZ - 0.7, 226.7, 227.5, 'Badge silver')
    b.done(chamfer=0.3)
    text('Case badge - lettering', 'VIONEX', 4.2, -67.0, BEZ - 0.7 - LIFT, 235.6, C_BEZEL, 'Badge silver')
    text('Case badge - sub lettering', 'ATX  SYSTEMS', 1.7, -67.0, BEZ - 0.7 - LIFT, 230.4, C_BEZEL, 'Badge silver')


# ------------------------------------------------------------------ 03 chassis
def build_chassis():
    b = B('Bottom panel', C_CHASSIS, 'Steel')
    b.box(-HW, HW, YF, YR, 0, 1)
    for x in (-60.0, -20.0, 20.0, 60.0):                               # underside intake slots at the front
        for k in range(4):
            b.cut.slot('z', (x, -185.0 + k * 9.0), 1.6, -0.5, 1.5, 30.0, 0)
    b.done(chamfer=0.2)

    b = B('Chassis - right wall and motherboard tray', C_CHASSIS, 'Steel')
    b.box(TRAY_X, HW, YF + 1, YR - 1, 1, H)
    for z in (40.0, 90.0, 140.0, 240.0, 290.0):                        # cable / lightening holes ahead of the board
        for y in (-185.0, -165.0):
            b.cut.cyl('x', (y, z), 5.0, TRAY_X - 0.5, HW + 0.5, seg=20)
    b.done()

    b = B('Chassis - front plate', C_CHASSIS, 'Steel')
    b.plate(-HW, HW, 1, H, YF, YF + 1, holes=(WIN525, WIN35))
    b.cut.hexholes(0, 95, 39.0, YF - 0.5, YF + 1.5)
    for sx in (-1, 1):
        for sz in (-1, 1):
            b.cut.cyl('y', (sx * 35.75, 95 + sz * 35.75), 2.3, YF - 0.5, YF + 1.5, seg=12)
    b.done()

    b = B('Chassis - frame rails', C_CHASSIS, 'Steel')
    b.box(-HW, -HW + 18, YF + 1, YR - 1, H - 1, H)         # top left rail (folded L)
    b.box(-HW, -HW + 1, YF + 1, YR - 1, H - 14, H)
    b.box(-HW + 17, -HW + 18, YF + 1, YR - 1, H - 6, H)
    b.box(HW - 18, TRAY_X, YF + 1, YR - 1, H - 1, H)       # top right rail
    b.box(HW - 18, HW - 17, YF + 1, YR - 1, H - 6, H)
    b.box(-HW, -HW + 1, YF + 1, YR - 1, 1, 14)             # bottom left lip
    b.box(-HW, -HW + 10, YF + 1, YR - 1, 13, 14)
    b.box(-HW, TRAY_X, 0, 16, H - 1, H)                    # top cross brace
    b.box(-HW, TRAY_X, 0, 1, H - 9, H)
    b.box(-HW, TRAY_X, 15, 16, H - 9, H)
    b.box(-HW, -HW + 1, YF + 1, YF + 14, 14, H - 14)       # front left post (folded)
    b.box(-HW, -HW + 12, YF + 13, YF + 14, 14, H - 14)
    b.box(-HW, -HW + 1, YR - 14, YR - 1, 14, H - 14)       # rear left post
    b.box(-HW, -HW + 12, YR - 14, YR - 13, 14, H - 14)
    b.done(chamfer=0.2)

    b = B('Chassis - tray ribs and cable tie loops', C_CHASSIS, 'Steel')
    for z in (12.0, 334.0):                                # pressed ribs clear of the board area
        b.box(TRAY_X - 1.8, TRAY_X, YF + 12, YR - 12, z, z + 7)
    for z in (60.0, 180.0, 300.0):                         # tie loops in front of the board
        b.box(TRAY_X - 3.0, TRAY_X - 2.2, -150, -138, z, z + 5)
        b.box(TRAY_X - 3.0, TRAY_X, -150, -148.8, z, z + 5)
        b.box(TRAY_X - 3.0, TRAY_X, -139.2, -138, z, z + 5)
    b.done(chamfer=0.25)

    b = B('Motherboard standoffs - brass hex', C_CHASSIS, 'Brass')
    for xl, yr in ATX_HOLES:
        c = (BOARD_Y + BD / 2 - yr, BOARD_Z + xl - BW / 2)
        b.cyl('x', c, 3.0, BOARD_X + 0.8, TRAY_X, seg=6)
        b.cyl('x', c, 1.3, BOARD_X + 0.7, BOARD_X + 0.9, 'Dark', seg=10)     # threaded bore
    b.done()

    b = B('PC speaker - 57 mm cone and magnet', C_CHASSIS, 'Black plastic')
    c = (-54, 150)
    b.cyl('y', c, 28.5, YF + 1, YF + 4, seg=32)
    b.cyl('y', c, 27.0, YF + 4, YF + 13, seg=32, r1=13.0)
    b.cyl('y', c, 14.0, YF + 13, YF + 22, m='Steel', seg=24)
    for sx, sz in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        b.box(c[0] + sx * 24 - 3, c[0] + sx * 24 + 3, YF + 1, YF + 2, c[1] + sz * 24 - 3, c[1] + sz * 24 + 3, 'Steel')
    b.done()
    B('Power switch - ATX momentary switch body', C_CHASSIS, 'Black plastic').box(63, 81, YF + 1, YF + 22, 249, 267).done(chamfer=0.4)
    B('Reset switch - body', C_CHASSIS, 'Black plastic').box(67, 77, YF + 1, YF + 14, 229, 239).done(chamfer=0.4)
    B('Front panel LED holders', C_CHASSIS, 'Black plastic').box(-80, -67, YF + 1, YF + 9, 248, 268).done(chamfer=0.4)

    # front panel wiring: down the front plate, along the floor to the lower front corner of the board
    for i, (m, sx, sz) in enumerate((('Wire white', 72, 258), ('Wire green', 72, 234), ('Wire red', -73, 258), ('Wire blue', -73, 252))):
        o = i * 2.2
        tube(f'Front panel wire {i + 1}', [(sx, YF + (22 if sx > 0 else 9), sz), (sx * 0.9, YF + 26, sz - 14),
                                           ((67 + o) * (1 if sx > 0 else -1), YF + 6, 200), (60 + o if sx > 0 else -30 + o, YF + 5, 170 if sx > 0 else 186),
                                           (58 + o, YF + 5, 120), (70 + o, YF + 5, 30),
                                           (78 + o, YF + 14, 6), (84 + o / 2, -150, 4 + o / 2), (88 - o / 2, -60, 5 + o), (90 - o / 2, -20, 14 + o * 1.5)],
             0.75, C_CHASSIS, m)

    for nm, x, y in (('Front Left', -75, -170), ('Front Right', 75, -170), ('Rear Left', -75, 180), ('Rear Right', 75, 180)):
        b = B(f'Rubber Foot - {nm}', C_CHASSIS, 'Rubber')
        b.cyl('z', (x, y), 10.5, -8, 0.5, seg=28, r1=12.5)
        b.done(chamfer=0.6)

    b = B('Chassis - rivets', C_CHASSIS, 'Steel bright')
    for x in (-88.0, 88.0):
        for z in (30.0, 150.0, 270.0, 400.0):
            b.cyl('y', (x, z), 2.2, YF + 1, YF + 1.7, seg=12, r1=1.4)       # front plate, inside
            b.cyl('y', (x, z), 2.2, YR, YR + 0.7, seg=12, r1=1.4)           # rear panel, outside
    b.done()


# ------------------------------------------------------------------ 04 rear panel, PSU, I/O
def build_rear():
    px0, px1, py0, py1, pz0, pz1 = PSU
    holes = [(px0 + 6, px1 - 6, pz0 + 4, pz1 - 4), IO]
    holes += [(SLOT_X0, SLOT_X1, SLOT_Z(n), SLOT_Z(n) + SLOT_W) for n in range(1, 8)]
    b = B('Rear panel - stamped steel with cutouts', C_REAR, 'Steel')
    b.plate(-HW, HW, 1, H, YR - 1, YR, holes=holes)
    cx, cz = -52.0, 250.0
    b.cut.hexholes(cx, cz, 37.0, YR - 1.5, YR + 0.5)
    for sx in (-1, 1):
        for sz in (-1, 1):
            b.cut.cyl('y', (cx + sx * 35.75, cz + sz * 35.75), 2.3, YR - 1.5, YR + 0.5, seg=12)
    b.done()

    b = B('Rear panel - padlock loop', C_REAR, 'Steel')
    b.box(-HW + 14, -HW + 30, YR, YR + 14, 320, 321.2)
    b.cut.cyl('z', (-HW + 22, YR + 8), 3.2, 319, 322, seg=16)
    b.done(chamfer=0.2)

    # blank I/O shield: sits just inside the aperture so a board's rear connectors poke through it
    b = B('ATX I/O shield - blank plate', C_REAR, 'Steel bright')
    b.box(IO[0], IO[1], YR - 1.6, YR - 1.1, IO[2], IO[3])
    b.plate(IO[0] + 1.5, IO[1] - 1.5, IO[2] + 1.5, IO[3] - 1.5, YR - 1.1, YR - 0.8,
            holes=((IO[0] + 2.7, IO[1] - 2.7, IO[2] + 2.7, IO[3] - 2.7),))             # pressed rim
    b.done()

    # PSU: main housing, an open rear chamber with the fan, and the face plate with its fan cut-out
    fx, fz, y = -27.0, (pz0 + pz1) / 2, py1 + 1
    b = B('PSU - steel housing', C_REAR, 'PSU steel')
    b.box(px0, px1, py0, py1 - 22, pz0, pz1)
    b.box(px0, px1, py1 - 22, py1, pz0, pz0 + 1)
    b.box(px0, px1, py1 - 22, py1, pz1 - 1, pz1)
    b.box(px0, px0 + 1, py1 - 22, py1, pz0 + 1, pz1 - 1)
    b.box(px1 - 1, px1, py1 - 22, py1, pz0 + 1, pz1 - 1)
    b.box(px0 + 1, px1 - 1, py1 - 22, py1 - 21.6, pz0 + 1, pz1 - 1, 'Dark')
    b.box(px0 - 0.3, px0 + 0.5, py0 + 22, py1 - 30, pz0 + 16, pz1 - 12, 'Label white')   # rating label
    for row in range(7):                                               # intake slots, towards the drive bays
        for col in range(4):
            b.slot('y', (px0 + 22 + col * 28.0, pz0 + 16 + row * 9.0), 1.6, py0 - 0.3, py0 + 0.5, 22.0, 0, 'Dark')
    b.done()
    b = B('PSU - rear face plate', C_REAR, 'PSU steel')
    b.box(px0, px1, py1, py1 + 1, pz0, pz1)
    b.cut.cyl('y', (fx, fz), 36.0, py1 - 0.5, py1 + 1.5, seg=48)
    b.done()
    b = B('PSU - fan', C_REAR, 'Fan grey')
    b.cyl('y', (fx, fz), 15.0, py1 - 19, py1 - 5, seg=28)
    b.cyl('y', (fx, fz), 35.5, py1 - 20, py1 - 2, seg=40, r_in=34.0)
    for k in range(7):
        a = 2 * math.pi * k / 7
        pt = lambda r, da, yy: (fx + r * math.cos(a + da), yy, fz + r * math.sin(a + da))
        q = [pt(14.5, -0.42, py1 - 7), pt(14.5, 0.42, py1 - 16), pt(33.0, 0.62, py1 - 15), pt(33.0, -0.10, py1 - 6)]
        v0 = [b.bm.verts.new(Vector(p) * MM) for p in q]
        v1 = [b.bm.verts.new(Vector((p[0], p[1] - 0.8, p[2])) * MM) for p in q]
        b.bm.faces.new(v0)
        b.bm.faces.new(list(reversed(v1)))
        for i in range(4):
            j = (i + 1) % 4
            b.bm.faces.new((v0[i], v1[i], v1[j], v0[j]))
    b.done()
    text('PSU - fan hub label', 'DC 12V\n0.14A', 2.4, fx, py1 - 5 + LIFT, fz, C_REAR, 'Badge silver').data.transform(
        Matrix.Translation((fx * MM, 0, 0)) @ Matrix.Scale(-1, 4, (1, 0, 0)) @ Matrix.Translation((-fx * MM, 0, 0)))   # reads from behind
    B('Chassis - PSU support shelf', C_REAR, 'Steel').box(20, TRAY_X, py0 - 3, YR - 1, pz0 - 1, pz0).done(chamfer=0.2)

    b = B('PSU - wire fan guard', C_REAR, 'Steel bright')
    for r in (9.0, 18.0, 27.0, 35.5):
        b.cyl('y', (fx, fz), r + 0.7, y + 0.8, y + 2.2, seg=48, r_in=r - 0.7)
    for ang in (0, 90):
        pts = [(fx - 38, fz - 0.8), (fx + 38, fz - 0.8), (fx + 38, fz + 0.8), (fx - 38, fz + 0.8)]
        if ang:
            pts = [(fx - (w - fz), fz + (u - fx)) for u, w in pts]
        b.prism('y', pts, y + 0.1, y + 1.3)
    for sx in (-1, 1):
        for sz in (-1, 1):
            b.screw('y', (fx + sx * 35.75, fz + sz * 35.75), 2.4, y, y + 1.6)
    b.done()

    b = B('PSU - IEC C14 mains inlet', C_REAR, 'Black plastic')
    b.plate(27, 59, pz0 + 10, pz0 + 34, y - 13, y + 1.6, holes=((30, 56, pz0 + 13, pz0 + 31),))
    b.box(30, 56, y - 14, y - 12, pz0 + 13, pz0 + 31)
    for px in (36.0, 43.0, 50.0):
        up = 3 if px == 43.0 else 0
        b.box(px - 0.9, px + 0.9, y - 12, y - 1, pz0 + 19 + up, pz0 + 25 + up, m='Steel bright')
    b.done()
    b = B('PSU - 115/230 V selector switch', C_REAR, 'Red plastic')
    b.box(34, 52, y, y + 0.8, pz0 + 44, pz0 + 54, m='Black plastic')
    b.box(36, 44, y + 0.8, y + 2.0, pz0 + 46, pz0 + 52)
    b.done(chamfer=0.2)
    text('PSU - selector legend', '230', 2.4, 47.5, y + 0.8 + LIFT, pz0 + 49, C_REAR, 'Badge silver').data.transform(
        Matrix.Translation((47.5 * MM, 0, 0)) @ Matrix.Scale(-1, 4, (1, 0, 0)) @ Matrix.Translation((-47.5 * MM, 0, 0)))
    b = B('PSU - mains rocker switch', C_REAR, 'Black plastic')
    b.box(34, 52, y, y + 1.2, pz0 + 60, pz0 + 76)
    b.prism('x', [(y + 1.2, pz0 + 62), (y + 3.6, pz0 + 62), (y + 1.6, pz0 + 74), (y + 1.2, pz0 + 74)], 36, 50)
    b.done(chamfer=0.2)
    for i, (sx, sz) in enumerate(((px0 + 3, pz0 + 6), (px1 - 3, pz0 + 6), (px0 + 3, pz1 - 6), (px1 - 3, pz1 - 6)), 1):
        B(f'PSU Mounting Screw {i}', C_REAR, 'Steel bright').screw('y', (sx, sz), 3.3, YR, YR + 2.4).done()

    lx, ly, lz = px0 - 0.3 - LIFT, py1 - 34, pz1 - 18
    text('PSU - rating label title', 'SWITCHING POWER SUPPLY', 3.2, lx, ly, lz, C_REAR, 'Label ink', face='left', align='LEFT')
    text('PSU - rating label text',
         'MODEL: VX-235ATX          MAX OUTPUT 235W\n'
         'AC INPUT: 115V~ 6A / 230V~ 3A   50-60Hz\n'
         'DC OUTPUT   +3.3V   +5V   +12V   -5V   -12V   +5VSB\n'
         'MAX LOAD     14A     22A     8A    0.5A   0.8A    0.72A\n'
         '+3.3V & +5V COMBINED LOAD 125W MAX\n'
         'CAUTION: HAZARDOUS AREA. DO NOT REMOVE THIS COVER.\n'
         'NO USER SERVICEABLE COMPONENTS INSIDE.',
         1.9, lx, ly, lz - 26, C_REAR, 'Label ink', face='left', align='LEFT', line=1.35)
    b = B('PSU - housing screws', C_REAR, 'Steel bright')
    for yy in (py0 + 8, py1 - 8):
        for zz in (pz0 + 6, pz1 - 6):
            b.screw('x', (yy, zz), 2.3, px0, px0 - 1.4)
    b.done()
    b = B('PSU - cable grommet and harness stub', C_REAR, 'Black plastic')
    b.cyl('y', (px1 - 30, pz0 + 22), 10.0, py0 - 4, py0 + 1, seg=24)
    b.cyl('y', (px1 - 30, pz0 + 22), 7.0, py0 - 22, py0 - 4, seg=20)
    b.done(chamfer=0.5)


# ------------------------------------------------------------------ 05 drive cages
def build_cages():
    cy1 = -40.0
    z0, z1 = B525[2], B525[1] + P525
    b = B('5.25" drive cage - walls with rails', C_CAGES, 'Steel')
    for s in (-1, 1):
        b.box(s * W525 / 2, s * (W525 / 2 + 1.2), YF + 1, cy1, z0 - 1, z1 + 1)
        b.box(s * (W525 / 2 + 1.2), s * (W525 / 2 + 11), YF + 1, YF + 2, z0 - 1, z1 + 1)       # front mounting flange
        for n in (1, 2):
            if n == 1:                                                      # ledge under the drive (bay 2 has the floor plate)
                b.box(s * (W525 / 2 - 5), s * W525 / 2, YF + 5, cy1 - 5, B525[n] - 0.4, B525[n] + 0.4)
            # side mounting: two rows (10 and 21.8 mm up), 79.2 mm apart, slotted fore and aft
            for dz in (10.0, 21.8):
                for dy in (52.5, 131.7):
                    b.cut.slot('x', (FACE + dy, B525[n] + DZ525 + dz), 1.9, s * (W525 / 2 - 0.5), s * (W525 / 2 + 1.7), 11.0, 0)
    b.done()
    b = B('5.25" drive cage - top and floor plates', C_CAGES, 'Steel')
    b.box(-W525 / 2, W525 / 2, YF + 1, cy1, z1 + 0.2, z1 + 1)
    b.box(-W525 / 2, W525 / 2, YF + 1, cy1, z0 - 1, z0 - 0.2)
    b.box(-W525 / 2, W525 / 2, cy1 - 0.8, cy1, z1 + 0.2, z1 + 7)                   # rear lip, folded up clear of the drive
    b.done()
    b = B('5.25" drive cage - rivets', C_CAGES, 'Steel bright')
    for s in (-1, 1):
        for z in (z0 + 8, (z0 + z1) / 2, z1 - 8):
            b.cyl('y', (s * (W525 / 2 + 6), z), 2.2, YF + 2, YF + 2.7, seg=12, r1=1.4)
    b.done()

    cy1 = -56.0
    b = B('3.5" drive cage - walls with rails', C_CAGES, 'Steel')
    for s in (-1, 1):
        xa, xb = s * (W35 / 2 - 0.5), s * (W35 / 2 + 1.7)
        b.box(s * W35 / 2, s * (W35 / 2 + 1.2), YF + 1, cy1, CAGE35_Z0, B525[2] - 1)
        b.box(s * (W35 / 2 + 1.2), s * (W35 / 2 + 11), YF + 1, YF + 2, CAGE35_Z0, B35[2] - 2)   # front mounting flange
        b.box(s * W35 / 2, s * (W35 / 2 + 7), cy1 - 0.8, cy1, CAGE35_Z0, B525[2] - 1)         # rear lip, folded outward
        # side mounting, 6.35 mm up: floppy 35 / 65 / 95 mm behind the bezel face, hard disk 16 / 76 / 117.5 mm
        # each drive rests 0.2 mm above a ledge folded in from the wall
        for z in (v + DZ35 for v in B35.values()):
            b.box(s * (W35 / 2 - 4), s * W35 / 2, YF + 5, cy1 - 5, z - 1.0, z - 0.2)
            for dy in (35.0, 65.0, 95.0):
                b.cut.slot('x', (FACE + dy, z + 6.35), 1.8, xa, xb, 9.0, 0)
        for z in BHDD.values():
            b.box(s * (W35 / 2 - 4), s * W35 / 2, YF + 5, cy1 - 5, z - 1.0, z - 0.2)
            for dy in (16.0, 76.0, 117.5):
                b.cut.slot('x', (YF + 5 + dy, z + 6.35), 1.8, xa, xb, 9.0, 0)
            b.cut.box(xa, xb, YF + 5 + 30, YF + 5 + 62, z + 12.5, z + 19.5)                     # lightening windows
            b.cut.box(xa, xb, YF + 5 + 88, YF + 5 + 108, z + 12.5, z + 19.5)
    b.done()
    B('3.5" drive cage - floor plate', C_CAGES, 'Steel').box(-W35 / 2 - 1.2, W35 / 2 + 1.2, YF + 1, cy1, CAGE35_Z0 - 1, CAGE35_Z0).done()
    b = B('3.5" drive cage - rivets', C_CAGES, 'Steel bright')
    for s in (-1, 1):
        for z in (CAGE35_Z0 + 8, 245.0, B35[2] - 8):
            b.cyl('y', (s * (W35 / 2 + 6), z), 2.2, YF + 2, YF + 2.7, seg=12, r1=1.4)
    b.done()


# ------------------------------------------------------------------ 06 expansion slot brackets
def build_slots():
    ledge_x = SLOT_X0 - 1.0
    b = B('Chassis - expansion slot screw ledge', C_SLOTS, 'Steel')
    b.box(ledge_x, SLOT_X0, YR - 14, YR - 1, SLOT_Z(7) - 2, SLOT_Z(1) + SLOT_W + 2)
    b.done()
    for n in range(1, 8):
        z = SLOT_Z(n)
        zc = z + SLOT_W / 2
        b = B(f'Expansion slot {n} - bracket', C_SLOTS, 'Steel bright')
        b.box(SLOT_X0, SLOT_X1 - 6, YR - 2, YR - 1, z - 0.6, z + SLOT_W + 0.6)
        b.prism('y', [(SLOT_X1 - 6, z - 0.6), (SLOT_X1 + 1.3, z + 4.2), (SLOT_X1 + 1.3, z + SLOT_W - 4.2),
                      (SLOT_X1 - 6, z + SLOT_W + 0.6)], YR - 2, YR - 1)                          # tapered tongue
        b.done()
        b = B(f'Expansion slot {n} - bracket screw tab', C_SLOTS, 'Steel bright')
        b.box(ledge_x - 1.0, ledge_x, YR - 14, YR - 1, z - 0.6, z + SLOT_W + 0.6)
        b.cut.box(ledge_x - 1.5, ledge_x + 0.5, YR - 15, YR - 7.5, zc - 2.2, zc + 2.2)           # open screw notch
        b.done()
        s = B(f'Expansion slot {n} - bracket screw', C_SLOTS, 'Steel bright')
        s.screw('x', (YR - 7.5, zc), 3.4, ledge_x - 1.0, ledge_x - 3.6)
        s.done()


# ------------------------------------------------------------------ 07 mounts
def build_mounts():
    empty('Mount_Board', T(BOARD_X, BOARD_Y, BOARD_Z) @ Matrix.Rotation(math.radians(-90), 4, 'Y'), 0.03)
    for n in (1, 2):
        empty(f'Mount_Bay525_{n}', T(0, FACE + 74, B525[n] + DZ525))
        empty(f'Mount_Bay35_{n}', T(0, FACE + 74, B35[n] + DZ35))
    for n in (1, 2, 3):
        empty(f'Mount_HDD_{n}', T(0, YF + 5 + 74, BHDD[n]))


build_cover()
build_bezel()
build_chassis()
build_rear()
build_cages()
build_slots()
build_mounts()

bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
meshes = [o for o in bpy.data.objects if o.type == 'MESH']
print('ATX1 BUILT', len(meshes), 'meshes', sum(len(o.data.polygons) for o in meshes), 'faces',
      len([o for o in bpy.data.objects if o.type == 'EMPTY']), 'mounts')
