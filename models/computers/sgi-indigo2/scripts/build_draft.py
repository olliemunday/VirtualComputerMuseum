"""SGI Indigo2 (teal, IP22) + 17in CRT + keyboard + mouse - DRAFT build.

Run headless (clean file, only this model):
  blender -b --factory-startup --python scripts/build_draft.py -- [--save] [--render]

Units: metres.  Blender axes: X right, -Y = FRONT, Z up, floor z=0, origin at the
centre of the base footprint.  The glTF exporter (+Y up) maps this to front +Z,
floor y=0.  Dimensions: model-brief.md + decisions.md (M1 monitor, M3 peripherals,
M4 case 470x470x127 mm, seam at 28%).  All materials procedural (M2).
"""
import bpy, bmesh, math, sys, os
from mathutils import Vector, Matrix

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
NAME = 'sgi-indigo2'

# ---------------------------------------------------------------- dimensions
W, D = 0.470, 0.470          # case width / depth (M4)
HF = 0.123                   # case height at front/rear edge of the lid
CROWN = 0.004                # lid crown -> 0.127 at the middle (M4: 5.0 in)
FT = 0.016                   # stand wedge height (estimate, m4: 0.5-1 in)
Z0 = FT                      # case underside
YF = -D / 2                  # front plane (rib fronts)
BZ = 0.028                   # depth of the front bezel zone
YC = YF + BZ                 # chassis front face behind the bezel
SEAM = -W / 2 + 0.28 * W     # bezel seam at 28% of the width (M4)
G = 0.00075                  # half seam gap (1.5 mm real gap)
PITCH, RIBH = 0.0072, 0.0046 # front rib pitch / rib height
RIBD = 0.006                 # rib depth (proud of the groove floor)

# ---------------------------------------------------------------- scene setup
def setup_scene():
    sc = bpy.context.scene
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    sc.name = NAME
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 1.0
    col = bpy.data.collections.new(NAME)
    sc.collection.children.link(col)
    rcol = bpy.data.collections.new(NAME + '_render')   # cameras, lights, floor
    sc.collection.children.link(rcol)
    tmp = bpy.data.collections.new(NAME + '_tmp')
    sc.collection.children.link(tmp)
    return sc, col, rcol, tmp

SC, COL, RCOL, TMP = setup_scene()

# ---------------------------------------------------------------- materials
def lin(h):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1.0,)

def mat(name, hexc, rough=0.5, metal=0.0, speck=None, bump=0.0, emit=None, spec=0.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = lin(hexc)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    if 'Specular IOR Level' in p.inputs:
        p.inputs['Specular IOR Level'].default_value = spec
    if speck:   # procedural speckle (granite / textured plastic)
        n = nt.nodes.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value = speck[0]
        n.inputs['Detail'].default_value = 2.0
        r = nt.nodes.new('ShaderNodeValToRGB')
        r.color_ramp.elements[0].position = speck[2]
        r.color_ramp.elements[0].color = lin(speck[1])
        r.color_ramp.elements[1].position = speck[2] + 0.04
        r.color_ramp.elements[1].color = lin(hexc)
        nt.links.new(n.outputs['Fac'], r.inputs['Fac'])
        nt.links.new(r.outputs['Color'], p.inputs['Base Color'])
    if bump:
        n2 = nt.nodes.new('ShaderNodeTexNoise')
        n2.inputs['Scale'].default_value = 1500.0
        b = nt.nodes.new('ShaderNodeBump')
        b.inputs['Strength'].default_value = bump
        b.inputs['Distance'].default_value = 0.0002
        nt.links.new(n2.outputs['Fac'], b.inputs['Height'])
        nt.links.new(b.outputs['Normal'], p.inputs['Normal'])
    if emit:
        p.inputs['Emission Color'].default_value = lin(emit)
        p.inputs['Emission Strength'].default_value = 2.0
    m.diffuse_color = lin(hexc)
    return m

M = {
    'teal':    mat('indigo2_teal', '#3A7F7C', 0.55, bump=0.15),
    'dark':    mat('indigo2_dark', '#1E1E20', 0.6),
    'granite': mat('peripheral_granite', '#B8B6B0', 0.6, speck=(900.0, '#6E6C68', 0.30)),
    'keylt':   mat('key_light', '#D6D2C8', 0.55),
    'keydk':   mat('key_dark', '#9A978F', 0.55),
    'silver':  mat('badge_silver', '#C8C8CC', 0.3, metal=1.0),
    'print':   mat('print_cream', '#E8E4D2', 0.5),
    'glass':   mat('screen_glass', '#0B0D0E', 0.06, spec=0.8),
    'ledg':    mat('led_green', '#1BD63A', 0.3, emit='#1BD63A'),
    'leda':    mat('led_amber', '#FFA21A', 0.3, emit='#FFA21A'),
    'floor':   mat('render_floor', '#9A9A96', 0.8),
}

# ---------------------------------------------------------------- mesh helpers
def mk(name, verts, faces, m=None, col=None, uv=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me); bm.free()
    if m: me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    (col or COL).objects.link(o)
    return o

BOXF = [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]

def box(name, x0, x1, y0, y1, z0, z1, m=None, col=None):
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    return mk(name, v, BOXF, m, col)

def hexa(name, front4, y0, y1, m=None, col=None):
    """Prism along Y from a front quad given as 4 (x, z) points."""
    v = [(x, y0, z) for x, z in front4] + [(x, y1, z) for x, z in front4]
    f = [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    return mk(name, v, f, m, col)

def prism_x(name, prof, x0, x1, m=None, col=None):
    """Prism along X from a convex-or-simple (y, z) profile."""
    n = len(prof)
    v = [(x0, y, z) for y, z in prof] + [(x1, y, z) for y, z in prof]
    f = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    f += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return mk(name, v, f, m, col)

def prism_y(name, prof, y0, y1, m=None, col=None):
    """Prism along Y from an (x, z) profile."""
    n = len(prof)
    v = [(x, y0, z) for x, z in prof] + [(x, y1, z) for x, z in prof]
    f = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    f += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return mk(name, v, f, m, col)

def cyl_y(name, cx, cz, r, y0, y1, m=None, seg=24, col=None):
    prof = [(cx + r * math.cos(2 * math.pi * i / seg), cz + r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
    return prism_y(name, prof, y0, y1, m, col)

def cyl_z(name, cx, cy, r, z0, z1, m=None, seg=48, col=None):
    v = [(cx + r * math.cos(2 * math.pi * i / seg), cy + r * math.sin(2 * math.pi * i / seg), z) for z in (z0, z1) for i in range(seg)]
    f = [tuple(range(seg)), tuple(range(2 * seg - 1, seg - 1, -1))]
    f += [(i, (i + 1) % seg, seg + (i + 1) % seg, seg + i) for i in range(seg)]
    return mk(name, v, f, m, col)

def hull(name, pts, m=None, col=None):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    for p in pts: bm.verts.new(p)
    res = bmesh.ops.convex_hull(bm, input=bm.verts[:])
    bmesh.ops.delete(bm, geom=[g for g in res['geom_interior']], context='VERTS')
    bmesh.ops.dissolve_limit(bm, angle_limit=0.001, verts=bm.verts[:], edges=bm.edges[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me); bm.free()
    if m: me.materials.append(m)
    o = bpy.data.objects.new(name, me); (col or COL).objects.link(o)
    return o

def apply_mods(o):
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    old = o.data
    o.modifiers.clear()
    o.data = me
    bpy.data.meshes.remove(old)
    me.name = o.name

def bevel(o, w, seg=3, ang=35):
    md = o.modifiers.new('bev', 'BEVEL')
    md.width = w; md.segments = seg
    md.limit_method = 'ANGLE'; md.angle_limit = math.radians(ang)
    md.harden_normals = False
    apply_mods(o)

def cut(o, cutters, union=False):
    for c in cutters:
        if c.name not in TMP.objects:
            for cc in c.users_collection: cc.objects.unlink(c)
            TMP.objects.link(c)
        md = o.modifiers.new('bool', 'BOOLEAN')
        md.operation = 'UNION' if union else 'DIFFERENCE'
        md.solver = 'EXACT'
        md.object = c
        if hasattr(md, 'material_mode'): md.material_mode = 'TRANSFER'
        apply_mods(o)
    for c in cutters:
        bpy.data.objects.remove(c, do_unlink=True)

def join(objs, name, keep=None):
    """Merge meshes (world space) into one object; materials unioned."""
    mats, bm = [], bmesh.new()
    for o in objs:
        me = o.data.copy()
        me.transform(o.matrix_world)
        remap = []
        for mm in me.materials:
            if mm not in mats: mats.append(mm)
            remap.append(mats.index(mm))
        for p in me.polygons:
            p.material_index = remap[p.material_index] if remap else 0
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    out = keep or bpy.data.meshes.new(name)
    bm.to_mesh(out); bm.free()
    out.materials.clear()
    for mm in mats: out.materials.append(mm)
    for o in objs:
        old = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if old.users == 0: bpy.data.meshes.remove(old)
    ob = bpy.data.objects.new(name, out); COL.objects.link(ob)
    out.name = name
    return ob

def set_origin(o, p):
    p = Vector(p)
    o.data.transform(Matrix.Translation(-p))
    o.location = p

def parent(child, par):
    bpy.context.view_layer.update()
    mw = child.matrix_world.copy()
    child.parent = par
    child.matrix_parent_inverse = par.matrix_world.inverted()
    child.matrix_world = mw

def empty(name, loc, size=0.05):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = 'PLAIN_AXES'; e.empty_display_size = size
    e.location = loc; COL.objects.link(e)
    return e

def text_mesh(name, body, size, loc, m, extrude=0.0004, shear=0.0, spacing=1.0, rot=(math.pi / 2, 0, 0), align='LEFT'):
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = body; cu.size = size; cu.extrude = extrude
    cu.shear = shear; cu.space_character = spacing; cu.align_x = align
    cu.align_y = 'CENTER'
    o = bpy.data.objects.new(name + '_font', cu); TMP.objects.link(o)
    o.location = loc; o.rotation_euler = rot
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    me.transform(o.matrix_world)
    bpy.data.objects.remove(o, do_unlink=True); bpy.data.curves.remove(cu)
    me.materials.clear(); me.materials.append(m)
    ob = bpy.data.objects.new(name, me); COL.objects.link(ob)
    return ob

def cube_badge(name, cx, z, yfront, r, m):
    """Placeholder SGI cube badge: hex plate + three raised rhombus bars (hand-built, m6)."""
    parts = [cyl_y(name + '_plate', cx, z, r, yfront + 0.0008, yfront + 0.0025, m, seg=6)]
    for k in range(3):
        a = math.radians(90 + 120 * k)
        c, s = math.cos(a - math.pi / 2), math.sin(a - math.pi / 2)
        L, T = r * 0.78, r * 0.16
        pts = [(-T, 0.12 * r), (T, 0.12 * r), (T, L), (-T, L)]
        q = [(cx + px * c - py * s, z + px * s + py * c) for px, py in pts]
        parts.append(hexa(name + '_bar%d' % k, q, yfront, yfront + 0.0009, m))
    return join(parts, name)

# ================================================================ CASE
root = empty(NAME, (0, 0, 0), 0.2)

# main body: side profile with crowned lid, extruded across the width
yb0, yb1 = YC, D / 2
ycen, yhalf = (yb0 + yb1) / 2, (yb1 - yb0) / 2
prof = [(yb0, Z0), (yb1, Z0)]
N = 24
for i in range(N + 1):
    y = yb1 - (yb1 - yb0) * i / N
    t = (y - ycen) / yhalf
    prof.append((y, Z0 + HF + CROWN * (1 - t * t)))
body = prism_x('case_body', prof, -W / 2, W / 2, M['teal'])
bevel(body, 0.003, 3, 30)

# behind-the-flap features on the chassis front face (closed flap hides them)
BAY_D = 0.030
X525_0 = SEAM + 0.040                      # 5.25in bay, left of the flap region
X35_1 = W / 2 - 0.022                      # 3.5in bays at right
BAYS = {
    'bay_525':          (X525_0, X525_0 + 0.146, Z0 + 0.068, Z0 + 0.111),
    'floppy_bay':       (X35_1 - 0.102, X35_1, Z0 + 0.080, Z0 + 0.106),
    'system_disk_bay':  (X35_1 - 0.102, X35_1, Z0 + 0.044, Z0 + 0.070),
}
GRILLES = [(X525_0 + 0.004 + k * 0.048, X525_0 + 0.044 + k * 0.048, Z0 + 0.016, Z0 + 0.058) for k in range(3)]
PWR = (SEAM + 0.017, Z0 + 0.088)
RST = (SEAM + 0.017, Z0 + 0.064)
cutters = []
for k, (x0, x1, z0, z1) in BAYS.items():
    cutters.append(box('c_' + k, x0, x1, YC - 0.01, YC + BAY_D, z0, z1, M['dark'], TMP))
for i, (x0, x1, z0, z1) in enumerate(GRILLES):
    cutters.append(box('c_grille%d' % i, x0, x1, YC - 0.01, YC + 0.006, z0, z1, M['dark'], TMP))
cutters.append(cyl_y('c_pwr', PWR[0], PWR[1], 0.0078, YC - 0.01, YC + 0.012, M['dark'], col=TMP))
cutters.append(cyl_y('c_rst', RST[0], RST[1], 0.0032, YC - 0.01, YC + 0.010, M['dark'], col=TMP))
cutters.append(box('c_lockbar', SEAM + 0.040, SEAM + 0.075, YC - 0.01, YC + 0.008, Z0 + 0.004, Z0 + 0.010, M['dark'], TMP))
cut(body, cutters)

# left vent block (fixed chassis): groove floor + horizontal ribs (comb)
VX0, VX1 = -W / 2, SEAM - G
vparts = [box('vent_core', VX0, VX1, YF + RIBD, YC, Z0 + 0.001, Z0 + HF - 0.001, M['teal'])]
rib_z = []
z = Z0 + 0.0035
while z + RIBH <= Z0 + HF - 0.001:
    rib_z.append((z, z + RIBH)); z += PITCH
for i, (za, zb) in enumerate(rib_z):
    vparts.append(box('vrib%d' % i, VX0, VX1, YF, YF + RIBD, za, zb, M['teal']))
vent = join(vparts, 'case_vent_block')

case = join([body, vent], 'case')
parent(case, root)

# chassis-side details
pb = cyl_y('power_button', PWR[0], PWR[1], 0.0062, YC - 0.0015, YC + 0.011, M['teal'])
parent(pb, case)
rs = cyl_y('reset', RST[0], RST[1], 0.0022, YC + 0.003, YC + 0.009, M['dark'])
parent(rs, case)
for k, (x0, x1, z0, z1) in BAYS.items():
    face = box(k, x0 + 0.001, x1 - 0.001, YC + 0.008, YC + BAY_D, z0 + 0.001, z1 - 0.001, M['dark'])
    if k == 'floppy_bay':     # real slot + eject + LED
        cut(face, [box('c_slot', x0 + 0.012, x0 + 0.080, YC + 0.004, YC + 0.020, z0 + 0.011, z0 + 0.0145, M['dark'], TMP)])
        led = box(k + '_led', x1 - 0.012, x1 - 0.008, YC + 0.0065, YC + 0.0085, z0 + 0.005, z0 + 0.0075, M['ledg']); parent(led, face)
    elif k == 'bay_525':      # CD-ROM style tray line slot
        cut(face, [box('c_tray', x0 + 0.008, x1 - 0.008, YC + 0.004, YC + 0.012, z0 + 0.020, z0 + 0.0215, M['dark'], TMP)])
    else:
        led = box(k + '_led', x1 - 0.012, x1 - 0.008, YC + 0.0065, YC + 0.0085, z0 + 0.010, z0 + 0.0125, M['ledg']); parent(led, face)
    parent(face, case)

# hex-mesh grilles + lockbar slot: dark inserts at the back of their recesses (mesh pattern = finish stage)
gp = [box('grille%d' % i, x0 + 0.001, x1 - 0.001, YC + 0.003, YC + 0.006, z0 + 0.001, z1 - 0.001, M['dark']) for i, (x0, x1, z0, z1) in enumerate(GRILLES)]
gp.append(box('lockbar', SEAM + 0.0405, SEAM + 0.0745, YC + 0.005, YC + 0.008, Z0 + 0.0045, Z0 + 0.0095, M['dark']))
grl = join(gp, 'hex_grilles'); parent(grl, case)

# placeholder logos on the vent block (geometry, not imported art - M2/m6)
badge = cube_badge('badge_cube', -W / 2 + 0.026, Z0 + 0.104, YF - 0.0016, 0.0085, M['silver'])
parent(badge, case)
wm = text_mesh('wordmark_siliconGraphics', 'SiliconGraphics', 0.0085, (-W / 2 + 0.037, YF - 0.0002, Z0 + 0.104), M['print'], shear=0.15)
parent(wm, case)

# ================================================================ BEZEL (separate hinged flap)
BX0, BX1 = SEAM + G, W / 2
BYB = YC - 0.003                       # back of the flap (3 mm clear of chassis face)
ZT = Z0 + HF - 0.001
zd0, zd1 = Z0 + HF * 0.93, Z0 + HF * 0.58  # diagonal sweep: seam (top) -> right edge

def xdiag(zz):
    t = (zd0 - zz) / (zd0 - zd1)
    return BX0 + (BX1 - BX0) * max(0.0, min(1.0, t))

bparts = [box('bez_slab', BX0, BX1, YF + RIBD, BYB, Z0 + 0.001, ZT, M['teal'])]
for i, (za, zb) in enumerate(rib_z):
    if zb > zd0: continue
    xa, xb = xdiag(za), xdiag(zb)
    bparts.append(hexa('brib%d' % i, [(BX0, za), (xa, za), (xb, zb), (BX0, zb)], YF, YF + RIBD, M['teal']))
# smooth upper-right panel bounded by the diagonal
bparts.append(hexa('bez_panel', [(BX0, zd0), (BX1, zd1), (BX1, ZT), (BX0, ZT)], YF, YF + RIBD, M['teal']))
bezel = join(bparts, 'bezel')
bevel(bezel, 0.0008, 1, 50)
set_origin(bezel, ((BX0 + BX1) / 2, YF, Z0 + 0.001))   # hinge line: bottom front edge
parent(bezel, case)
ind = text_mesh('logo_indigo2', 'INDIGO', 0.019, (W / 2 - 0.135, YF - 0.0002, Z0 + HF * 0.80), M['print'], extrude=0.0003, shear=0.25, spacing=1.9)
ind_xmax = max(v.co.x for v in ind.data.vertices)
two = text_mesh('logo_indigo2_sup', '2', 0.010, (ind_xmax + 0.004, YF - 0.0002, Z0 + HF * 0.86), M['print'], extrude=0.0003, shear=0.25)
logo = join([ind, two], 'logo_indigo2')
parent(logo, bezel)

# ================================================================ STAND WEDGES (two clip-on mouldings)
stand = empty('stand', (0, 0, 0), 0.05); parent(stand, root)
for side, sx in (('L', -1), ('R', 1)):
    xc = sx * (W / 2 - 0.045)
    wprof = [(xc - 0.030, 0.0), (xc + 0.030, 0.0), (xc + 0.020, FT), (xc - 0.020, FT)]
    wd = prism_y('stand_wedge_' + side, wprof, YF + 0.03, D / 2 - 0.03, M['teal'])
    bevel(wd, 0.002, 2, 30)
    parent(wd, stand)

# ================================================================ MONITOR (generic 17in CRT, M1 +/-10%)
MW, MHT, MD = 0.406, 0.394, 0.432
MZ = Z0 + HF + CROWN + 0.0005            # base sits on the lid crown
MYF = YF + 0.015                         # monitor bezel front
BASE_Y = MYF + 0.19
mon = empty('monitor', (0, BASE_Y, MZ), 0.08); parent(mon, root)

PL_H, BOSS_H = 0.024, 0.026
plate = prism_x('monitor_base', [(BASE_Y - 0.13, MZ), (BASE_Y + 0.13, MZ), (BASE_Y + 0.13, MZ + PL_H),
                                   (BASE_Y - 0.10, MZ + PL_H), (BASE_Y - 0.13, MZ + 0.008)], -0.15, 0.15, M['granite'])
bevel(plate, 0.003, 2, 30)
boss = cyl_z('monitor_swivel', 0, BASE_Y, 0.095, MZ + PL_H, MZ + PL_H + BOSS_H, M['granite'])
bevel(boss, 0.004, 3, 30)
parent(plate, mon); parent(boss, mon)

HB = MZ + PL_H + BOSS_H                  # head underside
HH = MHT - PL_H - BOSS_H                 # 0.344
FB = 0.11                                # front bezel box depth
head_front = box('mon_bezel', -MW / 2, MW / 2, MYF, MYF + FB, HB, HB + HH, M['granite'])
bevel(head_front, 0.010, 4, 30)
SW, SH = 0.330, 0.2475                   # 4:3 opening (17in tube, ~15.9in viewable)
SZC = HB + 0.0565 + SH / 2
hw, hh = SW / 2, SH / 2
cutter = hull('c_scr', [(sx * a, MYF + y, SZC + sz * b) for (a, b, y) in
                        ((hw + 0.014, hh + 0.014, -0.006), (hw, hh, 0.012), (hw, hh, 0.036))
                        for sx in (-1, 1) for sz in (-1, 1)], M['dark'], TMP)
cut(head_front, [cutter])
tail = hull('mon_tail', [(sx * a, MYF + y, HB + z) for (a, y, zs) in
                         ((0.186, FB - 0.010, (0.014, HH - 0.012)), (0.130, MD, (0.022, HH - 0.105)))
                         for sx in (-1, 1) for z in zs], M['granite'])
bevel(tail, 0.012, 3, 25)
body_m = join([head_front, tail], 'monitor_body')
set_origin(body_m, (0, BASE_Y, HB))      # tilt-swivel pivot on top of the boss
parent(body_m, mon)

# screen: separate domed 4:3 mesh, own material, UV 0..1 upright (u right, v up seen from front)
NU, NV, BUL = 24, 18, 0.010
ysc = MYF + 0.026
sv, sf, suv = [], [], []
sw, sh = hw - 0.0002, hh - 0.0002
for j in range(NV + 1):
    for i in range(NU + 1):
        u, v = i / NU, j / NV
        nx, nz = 2 * u - 1, 2 * v - 1
        sv.append((nx * sw, ysc - BUL * (1 - 0.5 * (nx * nx + nz * nz)), SZC + nz * sh))
        suv.append((u, v))
for j in range(NV):
    for i in range(NU):
        a = j * (NU + 1) + i
        sf.append((a, a + 1, a + NU + 2, a + NU + 1))
me = bpy.data.meshes.new('monitor_screen')
me.from_pydata(sv, [], sf)
uvl = me.uv_layers.new(name='UVMap')
for p in me.polygons:
    for li in p.loop_indices:
        uvl.data[li].uv = suv[me.loops[li].vertex_index]
# normals must face the viewer (-Y)
for p in me.polygons:
    pass
me.update()
if me.polygons[0].normal.y > 0:
    bm = bmesh.new(); bm.from_mesh(me)
    for f in bm.faces: f.normal_flip()
    bm.to_mesh(me); bm.free()
me.materials.append(M['glass'])
for p in me.polygons: p.use_smooth = True
scr = bpy.data.objects.new('monitor_screen', me); COL.objects.link(scr)
parent(scr, body_m)

# front controls: power button + two LEDs at lower right of the chin, cube badge lower left
yfr = MYF
mpb = cyl_y('monitor_power_button', 0.160, HB + 0.024, 0.0055, yfr - 0.003, yfr + 0.004, M['granite'])
parent(mpb, body_m)
l1 = cyl_y('monitor_led_power', 0.140, HB + 0.024, 0.0018, yfr - 0.0012, yfr + 0.003, M['ledg'], seg=12)
l2 = cyl_y('monitor_led_status', 0.130, HB + 0.024, 0.0018, yfr - 0.0012, yfr + 0.003, M['leda'], seg=12)
parent(l1, body_m); parent(l2, body_m)
mb = cube_badge('monitor_badge', -0.160, HB + 0.026, yfr - 0.0016, 0.0075, M['silver'])
parent(mb, body_m)

# ================================================================ KEYBOARD (M3 estimate, granite stand-in)
KW, KD, KHF, KHB = 0.470, 0.165, 0.016, 0.026
KX, KY = 0.0, YF - 0.065 - KD / 2
ky0, ky1 = KY - KD / 2, KY + KD / 2
kb = prism_x('keyboard', [(ky0, 0.0), (ky1, 0.0), (ky1, KHB), (ky0 + 0.006, KHF), (ky0, KHF - 0.004)],
             KX - KW / 2, KX + KW / 2, M['granite'])
bevel(kb, 0.004, 3, 30)
set_origin(kb, (KX, KY, 0.0))
parent(kb, root)

def ktop(y):
    return KHF + (KHB - KHF) * (y - ky0) / KD

U = 0.019
GAP = 0.0012
MAINX = KX - KW / 2 + 0.0165
NAVX = MAINX + 15.5 * U
NUMX = NAVX + 3.5 * U
ROWY = lambda r: ky0 + 0.014 + (r + 0.5) * U + (0.5 * U if r >= 5 else 0)
L, Dk = 'L', 'D'
rows = {
    5: [(1, Dk), (-1, 0), *[(1, Dk)] * 4, (-.5, 0), *[(1, Dk)] * 4, (-.5, 0), *[(1, Dk)] * 4],
    4: [*[(1, L)] * 13, (2, Dk)],
    3: [(1.5, Dk), *[(1, L)] * 12, (1.5, L)],
    2: [(1.75, Dk), *[(1, L)] * 11, (2.25, Dk)],
    1: [(2.25, Dk), *[(1, L)] * 10, (2.75, Dk)],
    0: [(1.5, Dk), (-1, 0), (1.5, Dk), (7, L), (1.5, Dk), (-1, 0), (1.5, Dk)],
}
keys = []   # (x_left_units_abs, row, width_u, height_rows, kind)
for r, lst in rows.items():
    xu = 0.0
    for wu, kind in lst:
        if wu < 0: xu += -wu; continue
        keys.append((MAINX + xu * U, ROWY(r), wu, 1, kind)); xu += wu
nav = {5: [0, 1, 2], 4: [0, 1, 2], 3: [0, 1, 2], 1: [1], 0: [0, 1, 2]}
for r, cols in nav.items():
    for c in cols: keys.append((NAVX + c * U, ROWY(r), 1, 1, Dk))
for r, cols in {4: [0, 1, 2, 3], 3: [0, 1, 2], 2: [0, 1, 2], 1: [0, 1, 2]}.items():
    for c in cols: keys.append((NUMX + c * U, ROWY(r), 1, 1, L if r < 4 else Dk))
keys.append((NUMX + 3 * U, (ROWY(3) + ROWY(2)) / 2, 1, 2, Dk))   # +
keys.append((NUMX + 3 * U, (ROWY(1) + ROWY(0)) / 2, 1, 2, Dk))   # Enter
keys.append((NUMX, ROWY(0), 2, 1, L)); keys.append((NUMX + 2 * U, ROWY(0), 1, 1, L))
kparts = []
for i, (xl, yc, wu, hr, kind) in enumerate(keys):
    w, d = wu * U - GAP * 2, hr * U - GAP * 2
    zb = ktop(yc) - 0.002
    zt = ktop(yc) + 0.0075
    ins = 0.0022
    x0, x1, y0, y1 = xl + GAP, xl + GAP + w, yc - d / 2, yc + d / 2
    pts = [(x0, y0, zb), (x1, y0, zb), (x1, y1, zb), (x0, y1, zb),
           (x0 + ins, y0 + ins, zt), (x1 - ins, y0 + ins, zt), (x1 - ins, y1 - ins * 0.6, zt + 0.0006), (x0 + ins, y1 - ins * 0.6, zt + 0.0006)]
    kparts.append(mk('key%d' % i, pts, BOXF, M['keylt'] if kind == L else M['keydk']))
kk = join(kparts, 'keyboard_keys')
set_origin(kk, (KX, KY, 0.0)); parent(kk, kb)
kleds = [box('kled%d' % i, NUMX + i * U + 0.004, NUMX + i * U + 0.008, ky1 - 0.016, ky1 - 0.012, KHB - 0.0015, KHB + 0.0006, M['ledg']) for i in range(3)]
kl = join(kleds, 'keyboard_leds'); parent(kl, kb)

# ================================================================ MOUSE (M3 estimate, 3-button)
MX, MYc = 0.315, KY + 0.005
ML, MWd, MHt = 0.102, 0.061, 0.036
bm = bmesh.new()
bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=1.0)
bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0), plane_no=(0, 0, 1), clear_inner=True)
bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary])
for v in bm.verts:
    x, y, zz = v.co
    hump = 1.0 - 0.18 * y          # slightly higher towards the palm (-y)
    v.co = Vector((x * MWd / 2 * (1 - 0.12 * y), y * ML / 2, zz * MHt * hump))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
mme = bpy.data.meshes.new('mouse'); bm.to_mesh(mme); bm.free()
mme.materials.append(M['granite'])
for p in mme.polygons: p.use_smooth = True
mouse = bpy.data.objects.new('mouse', mme); COL.objects.link(mouse)
mouse.location = (MX, MYc, 0.0)
# button split grooves (real cuts) on the front (+y, towards the case) end
gw = 0.0010
mcut = [box('c_mg0', MX - 0.0105 - gw, MX - 0.0105 + gw, MYc + 0.012, MYc + 0.06, 0.012, 0.05, M['dark'], TMP),
        box('c_mg1', MX + 0.0105 - gw, MX + 0.0105 + gw, MYc + 0.012, MYc + 0.06, 0.012, 0.05, M['dark'], TMP),
        box('c_mg2', MX - 0.04, MX + 0.04, MYc + 0.012 - gw, MYc + 0.012 + gw, 0.012, 0.05, M['dark'], TMP)]
cut(mouse, mcut)
parent(mouse, root)

# ================================================================ render helpers (separate collection)
def look(cam, loc, tgt):
    cam.location = loc
    cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()

def camera(name, loc, tgt, ortho=None, lens=50):
    cd = bpy.data.cameras.new(name)
    if ortho: cd.type = 'ORTHO'; cd.ortho_scale = ortho
    else: cd.lens = lens
    cd.clip_start = 0.01; cd.clip_end = 50
    c = bpy.data.objects.new(name, cd); RCOL.objects.link(c)
    look(c, loc, tgt)
    return c

CAMS = {
    'front': camera('cam_front', (0, -3, 0.27), (0, 0, 0.27), ortho=0.82),
    'side':  camera('cam_side', (3, -0.12, 0.27), (0, -0.12, 0.27), ortho=0.95),
    'top':   camera('cam_top', (0, -0.12, 3), (0, -0.12, 0), ortho=0.95),
    '3q':    camera('cam_3q', (-0.95, -1.45, 0.95), (0.0, -0.12, 0.22), lens=45),
}
fl = box('render_floor', -3, 3, -3, 3, -0.02, -0.001, M['floor'], RCOL)
def light(name, kind, loc, tgt, energy, size=1.0):
    ld = bpy.data.lights.new(name, kind); ld.energy = energy
    if kind == 'AREA': ld.size = size
    if kind == 'SUN': ld.angle = math.radians(8)
    o = bpy.data.objects.new(name, ld); RCOL.objects.link(o); look(o, loc, tgt)
light('key_sun', 'SUN', (-2, -3, 4), (0, 0, 0), 1.6)
light('fill_area', 'AREA', (2.5, -2.0, 1.5), (0, 0, 0.2), 110, 2.0)
light('rim_area', 'AREA', (0.5, 3, 2), (0, 0, 0.2), 70, 2.0)
w = SC.world or bpy.data.worlds.new('world'); SC.world = w
w.use_nodes = True
w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.55, 0.57, 0.6, 1)
w.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.35

bpy.data.collections.remove(TMP)
for o in COL.objects:
    if o.type == 'MESH':
        for p in o.data.polygons:
            if o.name not in ('mouse', 'monitor_screen'): p.use_smooth = False

# ---------------------------------------------------------------- report / save / render
def bbox_all():
    bpy.context.view_layer.update()
    mn, mx = Vector((9, 9, 9)), Vector((-9, -9, -9))
    for o in COL.objects:
        if o.type != 'MESH': continue
        for c in o.bound_box:
            p = o.matrix_world @ Vector(c)
            mn = Vector(map(min, mn, p)); mx = Vector(map(max, mx, p))
    return mn, mx

def obj_dims(n):
    o = bpy.data.objects[n]
    ps = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return [round(max(p[i] for p in ps) - min(p[i] for p in ps), 4) for i in range(3)]

INFO = {'objects': sorted(o.name for o in COL.objects),
        'case': obj_dims('case'), 'bezel': obj_dims('bezel'), 'monitor_body': obj_dims('monitor_body'),
        'monitor_screen': obj_dims('monitor_screen'), 'keyboard': obj_dims('keyboard'), 'mouse': obj_dims('mouse'),
        'keys': len(keys), 'bbox': [list(map(lambda v: round(v, 4), b)) for b in bbox_all()],
        'tris': sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in COL.objects if o.type == 'MESH')}
print('INFO', INFO)

if '--save' in ARGS:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, NAME + '.blend'))

if '--render' in ARGS:
    r = SC.render
    try:
        r.engine = 'BLENDER_EEVEE'
    except Exception:
        r.engine = 'BLENDER_WORKBENCH'
    try:
        SC.eevee.taa_render_samples = 32
    except Exception:
        pass
    SC.view_settings.view_transform = 'Standard'
    r.resolution_x, r.resolution_y = 1600, 1200
    out = os.path.join(ROOT, 'renders', 'draft')
    os.makedirs(out, exist_ok=True)
    for k, c in CAMS.items():
        SC.camera = c
        r.filepath = os.path.join(out, 'draft_%s.png' % k)
        bpy.ops.render.render(write_still=True)
    SC.camera = CAMS['3q']
    if '--save' in ARGS:
        bpy.ops.wm.save_mainfile()
