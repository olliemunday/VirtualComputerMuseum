"""Atari Pong (1972) upright arcade cabinet - base blockout.

Run:  blender -b --python build.py    (saves ../atari-pong.blend)

Main masses only; details (trim, decals, coin door parts, window shape, wood
texture) get added later.

Size from Atari's factory flyer: 26 in W x 50 in H x 24 in D (660 x 1270 x 610 mm).
Side profile read off reference/pong-flyer-arcade-museum.jpg and the production photos:
flat back, flat top with small overhang, vertical lower front with coin door,
yellow control deck sloping up and back to a notch, then the yellow bezel leaning
forward up to the top.  Profile numbers are estimates; check against a measured unit.

Build coords (mm): x = right as seen from the front, y = depth back from the
front plane (0 = front, D = rear), z = up from the floor.
World: metres, front faces -Y, centred on x/y, standing on z = 0.
"""
import bpy, bmesh, math, os
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = ROOT + '/atari-pong.blend'
PFX = 'Pong_'
MM = 0.001

W, H, D = 660.0, 1270.0, 610.0
T = 19.0             # side / wood panel thickness
TOP_T = 18.0         # top slab thickness
XI = W / 2 - T       # inner half width (between the sides)

# Side profile as (y, z) mm, y from the front plane.  Front plane = top slab front.
Y_LOW = 40.0         # lower body front sits this far behind the top front
Y_NOTCH = 180.0      # deck / bezel junction
Z_NOTCH = 880.0
Z_DECK_FRONT = 650.0
Z_KICK = 110.0       # height where the kick plate meets the lower front
Y_KICK_FOOT = 90.0   # kick plate foot, further back at the floor

# --------------------------------------------------------------------------- helpers
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 1.0
    col = bpy.data.collections.new('atari-pong')
    sc.collection.children.link(col)
    return col

def mat(name, rgb, metal=0.0, rough=0.6):
    m = bpy.data.materials.new(PFX + name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    m.diffuse_color = (*rgb, 1)
    return m

def to_world(x, y, z):
    return Vector((x * MM, (y - D / 2) * MM, z * MM))

def make_obj(name, bm, material, col, root):
    me = bpy.data.meshes.new(PFX + name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    ob = bpy.data.objects.new(PFX + name, me)
    col.objects.link(ob)
    ob.parent = root
    return ob

def extrude_profile(name, pts, x0, x1, material, col, root):
    """Polygon pts [(y,z)...] in the side plane, extruded along x from x0 to x1."""
    bm = bmesh.new()
    a = [bm.verts.new(to_world(x0, y, z)) for y, z in pts]
    b = [bm.verts.new(to_world(x1, y, z)) for y, z in pts]
    bm.faces.new(a[::-1])
    bm.faces.new(b)
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[j], a[i], b[i], b[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return make_obj(name, bm, material, col, root)

def box(name, x0, x1, y0, y1, z0, z1, material, col, root):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x = (x0 if v.co.x < 0 else x1) * MM
        v.co.y = ((y0 if v.co.y < 0 else y1) - D / 2) * MM
        v.co.z = (z0 if v.co.z < 0 else z1) * MM
    return make_obj(name, bm, material, col, root)

def line_normal(a, b):
    """Unit normal to a->b in (y,z), pointing toward +y (into the cabinet)."""
    dy, dz = b[0] - a[0], b[1] - a[1]
    ln = math.hypot(dy, dz)
    n = (-dz / ln, dy / ln)
    if n[0] < 0:
        n = (-n[0], -n[1])
    return n

def panel_line(name, a, b, x0, x1, n0, n1, material, col, root, s0=0.0, s1=1.0):
    """Slab along the line a->b (y,z), from offset n0 to n1 along the inward normal,
    running s0..s1 of the way along the line, spanning x0..x1."""
    n = line_normal(a, b)
    p = lambda s: (a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s)
    pa, pb = p(s0), p(s1)
    pts = [(pa[0] + n[0] * n0, pa[1] + n[1] * n0),
           (pb[0] + n[0] * n0, pb[1] + n[1] * n0),
           (pb[0] + n[0] * n1, pb[1] + n[1] * n1),
           (pa[0] + n[0] * n1, pa[1] + n[1] * n1)]
    return extrude_profile(name, pts, x0, x1, material, col, root)

def cut(ob, cutter):
    m = ob.modifiers.new('cut', 'BOOLEAN')
    m.object = cutter
    m.operation = 'DIFFERENCE'
    m.solver = 'EXACT'
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier='cut')
    bpy.data.objects.remove(cutter)

# --------------------------------------------------------------------------- build
col = reset()
root = bpy.data.objects.new('Atari_Pong', None)
col.objects.link(root)

wood = mat('Wood', (0.13, 0.06, 0.028), rough=0.55)
yellow = mat('Yellow', (0.95, 0.78, 0.05), rough=0.5)
black = mat('Black', (0.012, 0.012, 0.012), rough=0.45)
alu = mat('Aluminum', (0.78, 0.78, 0.8), metal=1.0, rough=0.35)

top_z = H - TOP_T
# side profile, front plane y=0
side_pts = [
    (D, 0.0),                       # back bottom
    (Y_KICK_FOOT, 0.0),             # kick foot
    (Y_LOW, Z_KICK),                # kick / lower front corner
    (Y_LOW, Z_DECK_FRONT),          # deck front edge
    (Y_NOTCH, Z_NOTCH),             # notch
    (18.0, top_z),                  # bezel top, just under the slab
    (D, top_z),                     # back top
]
extrude_profile('Side_L', side_pts, -W / 2, -XI, wood, col, root)
extrude_profile('Side_R', side_pts, XI, W / 2, wood, col, root)

# top slab, black, small overhang front/sides
box('Top', -W / 2, W / 2, 0, D, top_z, H, black, col, root)

# back panel
box('Back', -XI, XI, D - 12, D, 0, top_z, wood, col, root)

# lower front (wood, vertical) and kick plate
panel_line('LowerFront', (Y_LOW, Z_KICK), (Y_LOW, Z_DECK_FRONT), -XI, XI, 0, T, wood, col, root)
panel_line('Kick', (Y_KICK_FOOT, 0.0), (Y_LOW, Z_KICK), -XI, XI, 0, T, wood, col, root)

# control deck (yellow) sloping up/back, notch to deck front
deck_a, deck_b = (Y_LOW, Z_DECK_FRONT), (Y_NOTCH, Z_NOTCH)
panel_line('Deck', deck_a, deck_b, -XI, XI, 0, 12, yellow, col, root)
# control plate on the deck surface
panel_line('ControlPlate', deck_a, deck_b, -225, 225, -4, 0, alu, col, root, s0=0.22, s1=0.82)
# knobs: cylinders along the deck's outward normal
dy, dz = deck_b[0] - deck_a[0], deck_b[1] - deck_a[1]
nrm = line_normal(deck_a, deck_b)           # inward normal in (y, z)
ow = Vector((0.0, -nrm[0], -nrm[1])).normalized()   # outward, same axes as world
sk = 0.52
kp = (deck_a[0] + dy * sk, deck_a[1] + dz * sk)
for tag, kx in (('P1', -170.0), ('P2', 170.0)):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=24,
                          radius1=16 * MM, radius2=14 * MM, depth=26 * MM)
    ob = make_obj('Knob_' + tag, bm, black, col, root)
    ob.rotation_euler = Vector((0, 0, 1)).rotation_difference(ow).to_euler()
    ob.location = to_world(kx, kp[0], kp[1]) + ow * 13 * MM

# bezel (yellow) from notch up to the top, with screen window
bez_a, bez_b = (Y_NOTCH, Z_NOTCH), (18.0, top_z)
bez = panel_line('Bezel', bez_a, bez_b, -XI, XI, 0, 12, yellow, col, root)
cutter = panel_line('_cut', bez_a, bez_b, -190, 190, -40, 30, yellow, col, root, s0=0.13, s1=0.76)
cut(bez, cutter)

# CRT block behind the window
box('CRT', -210, 210, 200, 460, 900, 1190, black, col, root)

# coin door (black), proud of the lower front
box('CoinDoor', -175, 175, Y_LOW - 6, Y_LOW + 40, 230, 580, black, col, root)

# --------------------------------------------------------------------------- save
bb_min = Vector((1e9, 1e9, 1e9)); bb_max = Vector((-1e9, -1e9, -1e9))
for ob in col.objects:
    if ob.type != 'MESH':
        continue
    for v in ob.data.vertices:
        w = ob.matrix_world @ v.co
        bb_min = Vector(map(min, bb_min, w)); bb_max = Vector(map(max, bb_max, w))
print('SIZE_MM', [round((bb_max[i] - bb_min[i]) / MM, 1) for i in range(3)])
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print('SAVED', OUT)
