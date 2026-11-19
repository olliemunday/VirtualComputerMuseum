"""16 MB 72-pin EDO SIMM (Dane-Elec NE03204C-42-T6: 8 x Vanguard VG2617405DJ-6, 4M x 4, single-sided, 1999)
- procedural build for Blender 5.x.

Run:  /Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup --python <ROOT>/scripts/build.py
Saves <ROOT>/simm-72pin-16mb.blend.  No bake, no export, no render.

Measured off reference/front.png (rectified, 20 px/mm; see reference/NOTES.md), +-0.2 mm:
    module 107.95 x 20.3 x 1.27 mm (JEDEC MO-116 length; 0.8" height), pin 1 at 6.35 mm from the notched end,
    72 contacts at 1.27 mm with the polarising centre notch between pins 36 and 37.
Photo frame used below: u = mm from the notched (pin 1) end, t = mm down from the top edge, z = mm off the PCB face.

Scene frame: metres; origin = middle of the contact edge, mid-thickness; +x along the module toward pin 72,
+z up from the contact edge toward the top edge, -y = the component (chip) side.   x = u - L/2, z = H - t.
Seating: the origin goes on the socket's floor line; the module stands in +z.
"""
import bpy, bmesh, math, os
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REF = os.path.join(ROOT, 'reference')
BLEND = os.path.join(ROOT, 'simm-72pin-16mb.blend')
PFX = 'SIMM16_'
MM = 0.001

L, H, T = 107.95, 20.3, 1.27
HOLES = [(3.5, 10.75, 1.55), (104.4, 10.75, 1.55)]
NOTCH_C = (L / 2, H, 1.6)                     # polarising notch, opens at the contact edge
CHIPS_U = [7.0, 18.9, 31.0, 43.2, 55.6, 67.5, 79.4, 91.5]
CHIP_W, CHIP_T0, CHIP_T1, H_CHIP = 7.7, 0.9, 17.1, 3.2     # SOJ-26/24 300 mil; height provisional


def V(u, t, z):
    """z > 0 = off the chip-side face (-y)."""
    return Vector(((u - L / 2) * MM, -(T / 2 + z) * MM, (H - t) * MM))


def lin(hexcol):
    def f(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    h = hexcol.lstrip('#')
    return tuple(f(int(h[i:i + 2], 16)) for i in (0, 2, 4))


MATS, PHOTO = {}, set()


def mat(name, color, metal=0.0, rough=0.5, image=None):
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
        PHOTO.add(m.name)
    m.diffuse_color = (*lin(color), 1)
    MATS[name] = m
    return m


ROOT_OB = None
COLL = None


class B:
    def __init__(self, name):
        self.name = PFX + name
        self.bm = bmesh.new()
        self.mats, self.up = [], []

    def mi(self, name):
        m = MATS[name]
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def box(self, u0, u1, t0, t1, z0, z1, m, top=None):
        vs = [self.bm.verts.new(V(*p)) for p in [
            (u0, t0, z0), (u1, t0, z0), (u1, t1, z0), (u0, t1, z0),
            (u0, t0, z1), (u1, t0, z1), (u1, t1, z1), (u0, t1, z1)]]
        i = self.mi(m)
        for q in [(0, 1, 2, 3), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
            self.bm.faces.new([vs[k] for k in q]).material_index = i
        f = self.bm.faces.new([vs[k] for k in (4, 5, 6, 7)])
        f.material_index = self.mi(top) if top else i

    def finish(self):
        bm = self.bm
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        uv = bm.loops.layers.uv.new('UVMap')
        names = [m.name for m in self.mats]
        for f in bm.faces:
            if names and names[f.material_index] in PHOTO:
                for l in f.loops:
                    u = l.vert.co.x / MM + L / 2
                    t = H - l.vert.co.z / MM
                    l[uv].uv = (u / L, 1.0 - t / H)
        me = bpy.data.meshes.new(self.name)
        bm.to_mesh(me)
        bm.free()
        for m in self.mats:
            me.materials.append(m)
        ob = bpy.data.objects.new(self.name, me)
        COLL.objects.link(ob)
        ob.parent = ROOT_OB
        return ob


def outline():
    pts = [(0.0, 0.0), (L, 0.0), (L, H)]
    cu, ct, r = NOTCH_C                                         # centre notch, a half circle into the board
    for k in range(13):
        a = math.pi * k / 12
        pts.append((cu + r * math.cos(a), ct - r * math.sin(a)))
    pts.append((2.05, H))                                       # pin-1 corner notch: 2.05 mm in, from t ~14.3 down
    for k in range(9):
        a = 0.0 - (math.pi / 2) * k / 8                         # fillet, centre (0, 16.35), r 2.05
        pts.append((2.05 * math.cos(a), 16.35 + 2.05 * math.sin(a)))
    return pts


def circle2(cu, ct, r, n=20):
    return [(cu + r * math.cos(2 * math.pi * k / n), ct + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def setup():
    global ROOT_OB, COLL
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.length_unit = 'MILLIMETERS'
    COLL = bpy.data.collections.new(PFX + 'Module')
    sc.collection.children.link(COLL)
    ROOT_OB = bpy.data.objects.new(PFX + 'Root', None)
    ROOT_OB.empty_display_size = 0.01
    COLL.objects.link(ROOT_OB)
    front = bpy.data.images.load(os.path.join(REF, 'front.png'))
    back = bpy.data.images.load(os.path.join(REF, 'back.png'))
    front.name, back.name = PFX + 'front', PFX + 'back'
    mat('PCB_Front', '#2e8b3a', rough=0.35, image=front)
    mat('PCB_Back', '#2e8b3a', rough=0.35, image=back)
    mat('PCB_Edge', '#a8b57a', rough=0.6)
    mat('PhotoTop', '#222326', rough=0.55, image=front)
    mat('ChipBlack', '#1b1c1f', rough=0.6)
    mat('Tin', '#c9c9c4', metal=1.0, rough=0.35)


def build_pcb():
    loops = [outline()] + [circle2(*h) for h in HOLES]
    co, faces, n = [], [], 0
    for lp in loops:
        co += [Vector(p) for p in lp]
        faces.append(list(range(n, n + len(lp))))
        n += len(lp)
    vo, _, fo, ov, _, _ = delaunay_2d_cdt(co, [], faces, 2, 1e-6)
    remap = {}
    for i, src in enumerate(ov):
        for s in src:
            remap[s] = i
    b = B('PCB')
    bm = b.bm
    vf = [bm.verts.new(V(p.x, p.y, 0)) for p in vo]           # chip side
    vb = [bm.verts.new(V(p.x, p.y, -T)) for p in vo]          # back
    i_f, i_b, i_e, i_h = b.mi('PCB_Front'), b.mi('PCB_Back'), b.mi('PCB_Edge'), b.mi('Tin')
    for f in fo:
        bm.faces.new([vf[k] for k in f]).material_index = i_f
        bm.faces.new([vb[k] for k in reversed(f)]).material_index = i_b
    for li, lp in enumerate(faces):
        for k in range(len(lp)):
            a, c = remap[lp[k]], remap[lp[(k + 1) % len(lp)]]
            if a == c:
                continue
            f = bm.faces.new([vf[a], vf[c], vb[c], vb[a]])
            f.material_index = i_e if li == 0 else i_h
    return b.finish()


def build_chips():
    b = B('DRAM_x8')
    for u0 in CHIPS_U:
        u1 = u0 + CHIP_W
        b.box(u0 + 0.35, u1 - 0.35, CHIP_T0, CHIP_T1, 0.25, H_CHIP, 'ChipBlack', top='PhotoTop')
        for k in range(13):                                     # J-leads, 24 of 26 positions (middle pair absent)
            if k == 6:
                continue
            tc = (CHIP_T0 + CHIP_T1) / 2 + (k - 6) * 1.27
            for ua, ub in ((u0, u0 + 0.35), (u1 - 0.35, u1)):
                b.box(ua, ub, tc - 0.22, tc + 0.22, 0.0, 1.4, 'Tin')
    return b.finish()


def build_contacts():
    """Tin fingers raised 0.03 mm so they catch light; positions from the JEDEC pitch (pin 1 at 6.35 mm)."""
    b = B('Contacts')
    for side in (1, -1):
        for p in range(72):
            u = 6.35 + p * 1.27 + (5.08 if p >= 36 else 0.0)
            z0, z1 = (0.0, 0.03) if side > 0 else (-T - 0.03, -T)
            b.box(u - 0.45, u + 0.45, H - 2.9, H - 0.25, z0, z1, 'Tin')
    return b.finish()


def main():
    setup()
    build_pcb()
    build_chips()
    build_contacts()
    tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == 'MESH' for p in o.data.polygons)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND, relative_remap=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_mainfile()
    print(f'SIMM build OK: {sum(1 for o in bpy.data.objects if o.type == "MESH")} mesh objects, {tris} triangles -> {BLEND}')


main()
