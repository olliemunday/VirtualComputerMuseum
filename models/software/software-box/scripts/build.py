"""Build the generic retail software box: a carton with a hinged lid, two dust flaps, a guide book, a paper CD sleeve and a CD.

Run with Blender in background mode. Coordinates below are millimetres, with -Y forward and Z up; the GLB is in metres.
Every printed face is its own node with one plain white material of its own and UVs over the whole sheet, so a package puts
its own image on it (node.map = host.texture(...)). The face is left out of the board mesh and is a separate one-face
object in the same place, so nothing overlaps. The size is fixed (W x H x D below): another size is another GLB.
"""
import math
import shutil
from pathlib import Path

import bpy
from mathutils import Vector


ROOT = Path(__file__).resolve().parents[1]
NAME = ROOT.name
W, H, D, T = 203, 254, 51, 1.35          # carton: width, height, depth, board thickness
BW, BH, BT = 180, 217, 5.5               # guide book
SW, SH, ST = 125, 126, 2.6               # paper CD sleeve
RIM = H - T

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'


def material(name, color=(1, 1, 1), rough=.5, metal=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (*color, 1)
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Specular IOR Level'].default_value = .30
    bsdf.inputs['Metallic'].default_value = metal
    mat.diffuse_color = (*color, 1)
    return mat


SIDES = ('down', 'up', 'front', 'back', 'left', 'right')
SLAB_FACES = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (3, 2, 6, 7), (2, 0, 4, 6), (1, 3, 7, 5)]


def slab_verts(x0, x1, y0, y1, z0, z1):
    return [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]


# Each face owns its UVs; joined slabs retain one transform for the whole part.
class Part:
    def __init__(self):
        self.verts, self.faces, self.finish = [], [], []

    def add(self, verts, faces, finishes):
        offset = len(self.verts)
        self.verts.extend(verts)
        self.faces.extend([[i + offset for i in f] for f in faces])
        self.finish.extend(finishes)

    def slab(self, x0, x1, y0, y1, z0, z1, mat, skip=()):
        """A box; the sides named in `skip` are left out (a print sheet takes their place)."""
        keep = [i for i, s in enumerate(SIDES) if s not in skip]
        self.add(slab_verts(x0, x1, y0, y1, z0, z1), [SLAB_FACES[i] for i in keep], [(mat, None)] * len(keep))

    def sheet(self, box, side, mat, uv):
        """One face of the slab `box` = (x0, x1, y0, y1, z0, z1), the same four corners and winding as slab()."""
        verts = slab_verts(*box)
        face = SLAB_FACES[SIDES.index(side)]
        self.add([verts[i] for i in face], [(0, 1, 2, 3)], [(mat, uv)])

    def prism(self, outline, y0, y1, mat, omit_front=False):
        n = len(outline)
        verts = [(x, y, z) for y in (y0, y1) for x, z in outline]
        faces = [list(range(n)), list(reversed(range(n, 2 * n)))]
        faces += [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)]
        if omit_front:
            faces = faces[1:]
        self.add(verts, faces, [(mat, None)] * len(faces))

    def polygon(self, outline, y, mat, uv):
        """The front (-Y) face of a prism(): the outline at depth y, same winding."""
        n = len(outline)
        self.add([(x, y, z) for x, z in outline], [list(range(n))], [(mat, uv)])

    def ring(self, inner, outer, y0, y1, edge, back, omit_front=False, c=(0, 0), n=128):
        verts = [(c[0] + r * math.cos(2 * math.pi * i / n), y, c[1] + r * math.sin(2 * math.pi * i / n))
                 for y in (y0, y1) for r in (inner, outer) for i in range(n)]
        faces, finishes = [], []
        for i in range(n):
            j = (i + 1) % n
            if not omit_front:
                raise NotImplementedError
            faces += [(2 * n + i, 2 * n + j, 3 * n + j, 3 * n + i), (n + i, 3 * n + i, 3 * n + j, n + j), (i, j, 2 * n + j, 2 * n + i)]
            finishes += [back, (edge, None), (edge, None)]
        self.add(verts, faces, finishes)

    def annulus(self, inner, outer, y, mat, uv, n=128):
        """The front (-Y) face of a ring() at depth y."""
        verts = [(r * math.cos(2 * math.pi * i / n), y, r * math.sin(2 * math.pi * i / n)) for r in (inner, outer) for i in range(n)]
        faces = [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)]
        self.add(verts, faces, [(mat, uv)] * n)

    def create(self, name, loc=(0, 0, 0), parent=None):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([tuple(v * .001 for v in co) for co in self.verts], [], self.faces)
        mesh.update()
        uv = mesh.uv_layers.new(name='Print UV')
        mats = list(dict.fromkeys(mat for mat, _ in self.finish))
        for mat in mats:
            mesh.materials.append(mat)
        for poly, (mat, fn) in zip(mesh.polygons, self.finish):
            poly.material_index = mats.index(mat)
            if fn:
                for loop in poly.loop_indices:
                    uv.data[loop].uv = fn(*self.verts[mesh.loops[loop].vertex_index])
        ob = bpy.data.objects.new(name, mesh)
        scene.collection.objects.link(ob)
        ob.parent = parent
        ob.location = Vector(loc) * .001
        return ob


def print_node(name, owner, box=None, side=None, uv=None):
    """A white one-face print object at the owner's own transform (child of it, same local frame)."""
    part = Part()
    part.sheet(box, side, material(name, rough=.5), uv)
    return part.create(name, parent=owner)


def front(w, h):
    return lambda x, y, z: (x / w + .5, z / h + .5)


def back(w, h):
    return lambda x, y, z: (.5 - x / w, z / h + .5)


board = material('Uncoated board', (.52, .45, .35), .91)
edge = material('Bleached board edges', (.81, .79, .72), .83)
paper = material('Paper edges', (.90, .88, .81), .88)
ink = material('Book binding edge', (.075, .096, .13), .65)
traymat = material('Folded kraft insert', (.38, .29, .19), .94)

# ---- Carton: the five printed walls are left out of the board and added back as print nodes ----
walls = {
    'Front': ((-W / 2, W / 2, -D / 2, -D / 2 + T, 0, RIM), 'front', lambda x, y, z: (x / W + .5, z / RIM), edge),
    'Back': ((-W / 2, W / 2, D / 2 - T, D / 2, 0, RIM), 'back', lambda x, y, z: (.5 - x / W, z / RIM), board),
    'Left': ((-W / 2, -W / 2 + T, -D / 2 + T, D / 2 - T, 0, RIM), 'left', lambda x, y, z: (.5 - y / D, z / RIM), board),
    'Right': ((W / 2 - T, W / 2, -D / 2 + T, D / 2 - T, 0, RIM), 'right', lambda x, y, z: (.5 + y / D, z / RIM), board),
    'Bottom': ((-W / 2 + T, W / 2 - T, -D / 2 + T, D / 2 - T, 0, T), 'down', lambda x, y, z: (x / W + .5, .5 - y / D), edge),
}
carton = Part()
for box, side, _, mat in walls.values():
    carton.slab(*box, mat, skip=(side,))
body = carton.create('SoftwareBox')
for key, (box, side, uv, _) in walls.items():
    print_node('SoftwareBox_' + key, body, box, side, uv)

# ---- Lid on the back hinge, with the top print on it ----
lid_box = (-W / 2, W / 2, -D + T, T, 0, T)
panel = Part()
panel.slab(*lid_box, board, skip=('up',))
panel.prism([(-W / 2 + 6, -17), (W / 2 - 6, -17), (W / 2 - 3, -13), (W / 2 - 3, 0), (-W / 2 + 3, 0), (-W / 2 + 3, -13)],
            -D + 2 * T + .2, -D + 3 * T + .2, edge)
lid = panel.create('SoftwareBox_Lid', (0, D / 2 - T, RIM), body)
print_node('SoftwareBox_Top', lid, lid_box, 'up', lambda x, y, z: (x / W + .5, (y + D - T) / D))

# ---- Dust flaps, tapered on the free edge ----
for side, s in (('L', -1), ('R', 1)):
    flap = Part()
    outline = [(0, -D / 2 + 4), (-s * 39, -D / 2 + 8), (-s * 39, D / 2 - 6), (0, D / 2 - 3)]
    if s > 0:
        outline.reverse()
    flap.add([(x, y, z) for z in (-T - .12, -.12) for x, y in outline],
             [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)],
             [(board, None), (edge, None)] + [(board, None)] * 4)
    flap.create('SoftwareBox_DustFlap_' + side, (s * (W / 2 - T), 0, RIM), body)

# ---- Folded kraft insert the items stand in ----
tray = Part()
tray.slab(-96, 96, -21, 21, 4.7, 6, traymat)
tray.slab(-96, 96, 4.7, 6, 6, 191, traymat)
tray.slab(-96, 96, 6, 21, 189.7, 191, traymat)
for x in (-96, 94.7):
    tray.slab(x, x + 1.3, 6, 21, 6, 189.7, traymat)
tray.create('SoftwareBox_Insert')

# ---- Guide book: front, back and spine are print nodes ----
book = Part()
b_front = (-BW / 2 + .65, BW / 2, -BT / 2, -BT / 2 + .28, -BH / 2, BH / 2)
b_back = (-BW / 2 + .65, BW / 2, BT / 2 - .28, BT / 2, -BH / 2, BH / 2)
b_spine = (-BW / 2, -BW / 2 + .65, -BT / 2, BT / 2, -BH / 2, BH / 2)
book.slab(*b_front, ink, skip=('front',))
book.slab(*b_back, ink, skip=('back',))
book.slab(*b_spine, ink, skip=('left',))
book.slab(-BW / 2 + .65, BW / 2 - .4, -BT / 2 + .28, BT / 2 - .28, -BH / 2 + .4, BH / 2 - .4, paper)
guide = book.create('SoftwareBox_Book', (0, -16.8, 6 + BH / 2))
print_node('SoftwareBox_Book_Front', guide, b_front, 'front', front(BW, BH))
print_node('SoftwareBox_Book_Back', guide, b_back, 'back', back(BW, BH))
print_node('SoftwareBox_Book_Spine', guide, b_spine, 'left', lambda x, y, z: (.5 - y / BT, z / BH + .5))

# ---- Paper CD sleeve with the CD in it ----
sx, sz, sy, p = SW / 2, SH / 2, ST / 2, .32
notch = [(12 * math.cos(i * math.pi / 12), sz - 8 * math.sin(i * math.pi / 12)) for i in range(13)]
s_outline = [(-sx, -sz), (sx, -sz), (sx, sz), *notch, (-sx, sz)]
s_back = (-sx, sx, sy - p, sy, -sz, sz)
sleeve = Part()
sleeve.prism(s_outline, -sy, -sy + p, edge, omit_front=True)
sleeve.slab(*s_back, edge, skip=('back',))
for x in (-sx, sx - p):
    sleeve.slab(x, x + p, -sy + p, sy - p, -sz, sz, edge)
sleeve.slab(-sx + p, sx - p, -sy + p, sy - p, -sz, -sz + p, edge)
wallet = sleeve.create('SoftwareBox_CDSleeve', (0, -9.8, 6 + SH / 2))
front_print = Part()
front_print.polygon(s_outline, -sy, material('SoftwareBox_Sleeve_Front', rough=.5), front(SW, SH))
front_print.create('SoftwareBox_Sleeve_Front', parent=wallet)
print_node('SoftwareBox_Sleeve_Back', wallet, s_back, 'back', back(SW, SH))

disc = Part()
disc_edge = material('CD polycarbonate edge', (.56, .58, .60), .19, .33)
silver = material('CD data side', (.74, .80, .86), .16, .88)
disc.ring(7.5, 60, -.6, .6, disc_edge, (silver, None), omit_front=True)
cd = disc.create('SoftwareBox_CD', (0, 0, -2.3), wallet)
label = Part()
label.annulus(7.5, 60, -.6, material('SoftwareBox_CD_Label', rough=.3), front(120, 120))
label.create('SoftwareBox_CD_Label', parent=cd)

glb = ROOT / f'{NAME}.glb'
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / f'{NAME}.blend'))
bpy.ops.export_scene.gltf(filepath=str(glb), export_format='GLB', export_yup=True,
                          export_cameras=False, export_lights=False)
shutil.copyfile(glb, ROOT.parents[2] / '3d-web' / 'public' / glb.name)
