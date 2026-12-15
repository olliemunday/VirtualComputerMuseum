"""SGI Indigo2 (teal, IP22) + 17in CRT + keyboard + mouse - FINISH build.

Extends scripts/build_draft.py (kept untouched).  Adds: SVG-derived logos (INDIGO2
1993 PD script, SiliconGraphics wordmark, SGI cube badge; reference/logos/, written by
scripts/make_logo_svgs.py), full rear panel with real port holes + stickers + printed
port icons, side ribs, lid lip, bezel split/tabs, hex-mesh grilles, monitor rear
fins/vents/ports + control strip + tilt rocker, full-detail keyboard (wells, sculpted
dished keycaps, legends, LEDs, feet, tilt legs) and mouse (lofted shell, buttons, ball,
ring, pads), cables with plugs.  No UV / bake / export here (next stage).

Run headless (clean file, only this model):
  blender -b --factory-startup --python scripts/build_finish.py -- [--save] [--render] [--views a,b]

Units: metres.  Blender axes: X right, -Y = FRONT, Z up, floor z=0, origin at the
centre of the base footprint.  The glTF exporter (+Y up) maps this to front +Z,
floor y=0.  Dimensions: model-brief.md + decisions.md (M1 monitor, M3 peripherals,
M4 case 470x470x127 mm, seam at 28%).  All materials procedural; no photo pixels.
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
LIPZ = Z0 + HF - 0.004       # top of vent block / bezel: the lid lip overhangs them

# ---------------------------------------------------------------- scene setup
def setup_scene():
    sc = bpy.context.scene
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    sc.name = NAME
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    for m_ in list(bpy.data.materials):       # factory 'Material' would ship in the .blend
        bpy.data.materials.remove(m_)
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
    # teal tuned by eye against Rules666 front/back + HCM (reference only, no sampling);
    # within the brief's #3A7F7C +/-15 band, a little more saturated than the draft
    'teal':    mat('indigo2_teal', '#2F8A84', 0.55, bump=0.15),
    'dark':    mat('indigo2_dark', '#1E1E20', 0.6),
    'dark2':   mat('drive_button_dark', '#2C2C2E', 0.5),
    'black':   mat('plastic_black', '#121214', 0.55),
    'steel':   mat('rear_steel', '#9C9E9A', 0.42, metal=0.85),
    'chrome':  mat('wire_chrome', '#C4C6C8', 0.25, metal=1.0),
    'pdark':   mat('print_dark', '#505154', 0.5),
    'rubber':  mat('rubber_feet', '#2A2A2A', 0.85),
    'granite': mat('peripheral_granite', '#B8B6B0', 0.6, speck=(900.0, '#6E6C68', 0.30)),
    'keylt':   mat('key_light', '#D6D2C8', 0.55),
    'keydk':   mat('key_dark', '#9A978F', 0.55),
    'silver':  mat('badge_silver', '#E6E6E8', 0.30, metal=0.40),
    'badge':   mat('badge_champagne', '#CBB898', 0.32, metal=0.65),   # cube emblem (warm metal, photo)
    'legend':  mat('print_legend', '#3A3A3D', 0.5),
    'printblk': mat('print_black', '#101012', 0.92, spec=0.15),   # matte: no light-grey sheen on the steel
    'label':   mat('label_white', '#EDEDEA', 0.45),
    'cable':   mat('cable_grey', '#A9A7A1', 0.55),
    'cableblk': mat('cable_black', '#1A1A1C', 0.5),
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

def cut(o, cutters, union=False, selfx=False, op=None):
    for c in cutters:
        if c.name not in TMP.objects:
            for cc in c.users_collection: cc.objects.unlink(c)
            TMP.objects.link(c)
        md = o.modifiers.new('bool', 'BOOLEAN')
        md.operation = op or ('UNION' if union else 'DIFFERENCE')
        md.solver = 'EXACT'
        md.use_self = selfx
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
        idx = [remap[p.material_index] if remap else 0 for p in me.polygons]
        n0 = len(bm.faces)
        bm.from_mesh(me)          # appending from_mesh does not keep material indices: set them here
        bm.faces.ensure_lookup_table()
        for k in range(len(idx)):
            bm.faces[n0 + k].material_index = idx[k]
        bpy.data.meshes.remove(me)
    out = keep or bpy.data.meshes.new(name)
    out.materials.clear()                 # slots first: materials.clear() resets face indices
    for mm in mats: out.materials.append(mm)
    bm.to_mesh(out); bm.free()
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

# ================================================================ FINISH HELPERS
def cut_many(o, cutters, name='c_join', selfx=False):
    """One boolean for many cutters (joined first).  selfx when cutters overlap."""
    if not cutters: return
    j = join(cutters, name) if len(cutters) > 1 else cutters[0]
    cut(o, [j], selfx=selfx)

def union_all(objs, name):
    """N-ary exact union (removes hidden overlaps of decal strokes etc.)."""
    base = objs[0]
    if len(objs) > 1:
        uc = bpy.data.collections.new(name + '_u'); SC.collection.children.link(uc)
        for o in objs[1:]:
            for c in o.users_collection: c.objects.unlink(o)
            uc.objects.link(o)
        md = base.modifiers.new('u', 'BOOLEAN')
        md.operation = 'UNION'; md.solver = 'EXACT'
        md.operand_type = 'COLLECTION'; md.collection = uc
        if hasattr(md, 'material_mode'): md.material_mode = 'TRANSFER'
        apply_mods(base)
        for o in list(uc.objects):
            me = o.data; bpy.data.objects.remove(o, do_unlink=True)
            if me.users == 0: bpy.data.meshes.remove(me)
        bpy.data.collections.remove(uc)
        clean_mesh(base)
    base.name = name; base.data.name = name
    return base

def clean_mesh(o, planar=True):
    """Drop boolean slivers (zero-area faces) and merge exactly coplanar triangle fans
    (0.01 deg: the lid crown facets differ by ~0.17 deg and must stay separate)."""
    bmc = bmesh.new(); bmc.from_mesh(o.data)
    bmesh.ops.dissolve_degenerate(bmc, dist=1e-5, edges=bmc.edges[:])
    if planar:
        bmesh.ops.dissolve_limit(bmc, angle_limit=math.radians(0.01), verts=bmc.verts[:], edges=bmc.edges[:], delimit={'MATERIAL'})
    bmc.to_mesh(o.data); bmc.free()

def front_frame(yface):
    """Decal frame on a -Y facing plane: u -> x, v -> z, depth outward (-Y)."""
    return lambda u, v, d: (u, yface - d, v)

def slope_frame(yc, zc, alpha):
    """Decal frame on a surface rising toward +Y at angle alpha (keyboard top)."""
    ca, sa = math.cos(alpha), math.sin(alpha)
    return lambda u, v, d: (u, yc + (v - zc) * ca - d * sa, zc + (v - zc) * sa + d * ca)

def hex_field(name, x0, x1, z0, z1, ya, yb, pitch, af, m):
    """Honeycomb of pointy-top hex prisms along Y (one mesh), centred in the rect."""
    r = af / math.sqrt(3); rowh = pitch * math.sqrt(3) / 2
    cs, j, z = [], 0, z0 + r
    while z + r <= z1 + 1e-9:
        x = x0 + af / 2 + (pitch / 2 if j % 2 else 0.0)
        while x + af / 2 <= x1 + 1e-9:
            cs.append((x, z)); x += pitch
        z += rowh; j += 1
    if not cs: return None
    ox = (x0 + x1) / 2 - (min(c[0] for c in cs) + max(c[0] for c in cs)) / 2
    oz = (z0 + z1) / 2 - (min(c[1] for c in cs) + max(c[1] for c in cs)) / 2
    V, F = [], []
    for cx, cz in cs:
        b = len(V)
        ring = [(cx + ox + r * math.cos(math.radians(90 + 60 * k)), cz + oz + r * math.sin(math.radians(90 + 60 * k))) for k in range(6)]
        V += [(px, ya, pz) for px, pz in ring] + [(px, yb, pz) for px, pz in ring]
        F.append(tuple(range(b, b + 6))); F.append(tuple(range(b + 11, b + 5, -1)))
        F += [(b + k, b + (k + 1) % 6, b + 6 + (k + 1) % 6, b + 6 + k) for k in range(6)]
    return mk(name, V, F, m, TMP)

def tube_y(name, cx, cz, ro, ri, y0, y1, m, seg=16, col=None):
    V = []
    for y in (y0, y1):
        for r in (ro, ri):
            V += [(cx + r * math.cos(2 * math.pi * i / seg), y, cz + r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
    o_f, i_f, o_b, i_b = 0, seg, 2 * seg, 3 * seg
    F = []
    for i in range(seg):
        j = (i + 1) % seg
        F += [(o_f + i, o_f + j, o_b + j, o_b + i), (i_f + i, i_b + i, i_b + j, i_f + j),
              (o_f + i, i_f + i, i_f + j, o_f + j), (o_b + i, o_b + j, i_b + j, i_b + i)]
    return mk(name, V, F, m, col)

def torus_y(name, cx, cz, R, r, yc, m, seg=32, tseg=6, col=None):
    V = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        rad = Vector((math.cos(a), 0, math.sin(a)))
        for k in range(tseg):
            b = 2 * math.pi * k / tseg
            p = Vector((cx, yc, cz)) + rad * (R + r * math.cos(b)) + Vector((0, 1, 0)) * r * math.sin(b)
            V.append(tuple(p))
    F = [(i * tseg + k, i * tseg + (k + 1) % tseg, ((i + 1) % seg) * tseg + (k + 1) % tseg, ((i + 1) % seg) * tseg + k)
         for i in range(seg) for k in range(tseg)]
    return mk(name, V, F, m, col)

def grid_slab(name, P, off, m, col=None):
    """Closed slab from a grid of points P[i][j] and its copy offset by `off`."""
    ni, nj = len(P), len(P[0])
    V = [tuple(P[i][j]) for i in range(ni) for j in range(nj)] + [tuple(P[i][j] + off) for i in range(ni) for j in range(nj)]
    ix = lambda i, j, s: s * ni * nj + i * nj + j
    F = []
    for i in range(ni - 1):
        for j in range(nj - 1):
            F.append((ix(i, j, 0), ix(i + 1, j, 0), ix(i + 1, j + 1, 0), ix(i, j + 1, 0)))
            F.append((ix(i, j, 1), ix(i, j + 1, 1), ix(i + 1, j + 1, 1), ix(i + 1, j, 1)))
    bd = [(i, 0) for i in range(ni)] + [(ni - 1, j) for j in range(1, nj)] + \
         [(i, nj - 1) for i in range(ni - 2, -1, -1)] + [(0, j) for j in range(nj - 2, 0, -1)]
    for k in range(len(bd)):
        a, b = bd[k], bd[(k + 1) % len(bd)]
        F.append((ix(*a, 0), ix(*b, 0), ix(*b, 1), ix(*a, 1)))
    return mk(name, V, F, m, col)

def quad_prism(name, corners, m, col=None):
    """8 explicit corners in BOXF order (bottom 0-3, top 4-7)."""
    return mk(name, corners, BOXF, m, col)

def dsub_pts(cx, cz, L1, L2, t, vertical):
    """D-sub shell outline (x, z): long side L1, short side L2, thickness t."""
    if vertical:
        return [(cx - t / 2, cz - L1 / 2), (cx + t / 2, cz - L2 / 2), (cx + t / 2, cz + L2 / 2), (cx - t / 2, cz + L1 / 2)]
    return [(cx - L1 / 2, cz + t / 2), (cx - L2 / 2, cz - t / 2), (cx + L2 / 2, cz - t / 2), (cx + L1 / 2, cz + t / 2)]

# ---------------------------------------------------------------- SVG / flat-shape decals
# Logos come from SVG files in reference/logos/ (scripts/make_logo_svgs.py): imported with
# Blender's SVG importer as 2D filled curves, triangulated, then extruded here between
# decal depths and mapped onto the target surface through a frame(u, v, d) function.
LOGOS = os.path.join(ROOT, 'reference', 'logos')

def _fill2d(cobj):
    """Evaluate a 2D filled curve / font object -> (verts [(x, y)], faces) in world XY."""
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    me = bpy.data.meshes.new_from_object(cobj.evaluated_get(dg))
    me.transform(cobj.matrix_world)
    bmf = bmesh.new(); bmf.from_mesh(me)
    bmesh.ops.remove_doubles(bmf, verts=bmf.verts[:], dist=1e-7)
    bmesh.ops.dissolve_degenerate(bmf, dist=1e-7, edges=bmf.edges[:])
    bmf.verts.index_update()
    V = [(v.co.x, v.co.y) for v in bmf.verts]
    F = []
    for f in bmf.faces:            # drop collinear (zero-area) fill triangles: their long
        if f.calc_area() > 1e-13:  # edge then becomes the outline edge, same geometry
            F.append(tuple(v.index for v in f.verts))
    bmf.free(); bpy.data.meshes.remove(me)
    return V, F

def svg_shapes(fname, res=3):
    """Import reference/logos/<fname> -> {svg path id: (V, F)} in importer units (y up).
    Importer leftovers (collection, curves, SVGMat materials) are removed again."""
    objs0, cols0, mats0 = set(bpy.data.objects), set(bpy.data.collections), set(bpy.data.materials)
    bpy.ops.import_curve.svg(filepath=os.path.join(LOGOS, fname))
    new = [o for o in bpy.data.objects if o not in objs0]
    out = {}
    for o in new:
        if o.type != 'CURVE': continue
        cu = o.data
        cu.dimensions = '2D'; cu.fill_mode = 'BOTH'; cu.resolution_u = res
        cu.extrude = 0.0; cu.bevel_depth = 0.0
        out[o.name] = _fill2d(o)
    for o in new:
        cu = o.data; bpy.data.objects.remove(o, do_unlink=True)
        if cu is not None and cu.users == 0: bpy.data.curves.remove(cu)
    for c in set(bpy.data.collections) - cols0: bpy.data.collections.remove(c)
    for m_ in set(bpy.data.materials) - mats0: bpy.data.materials.remove(m_)
    return out

def text_shapes(body, size, res=2, align='LEFT'):
    """Built-in font text -> 2D fills (key legends / sticker fine print only, never logos).
    Baseline at y = 0, left (or centre) at x = 0."""
    cu = bpy.data.curves.new('txt', 'FONT')
    cu.body = body; cu.size = size; cu.resolution_u = res
    cu.align_x = align; cu.align_y = 'BOTTOM_BASELINE'; cu.fill_mode = 'BOTH'
    o = bpy.data.objects.new('txt', cu); SC.collection.objects.link(o)
    V, F = _fill2d(o)
    bpy.data.objects.remove(o, do_unlink=True); bpy.data.curves.remove(cu)
    return V, F

def shapes_bbox(shapes):
    xs = [x for V, F in shapes for x, y in V]; ys = [y for V, F in shapes for x, y in V]
    return min(xs), min(ys), max(xs), max(ys)

def xform2d(shapes, s, ax, ay, ox, oy):
    """Uniform scale s about (ax, ay), then move that point to (ox, oy)."""
    return [([(ox + (x - ax) * s, oy + (y - ay) * s) for x, y in V], F) for V, F in shapes]

def flat_decal(name, shapes, frame, d0, d1, mf, ms=None, col=None):
    """2D fills -> closed slab: front faces at depth d0 (material mf), back at d1 and the
    side walls (material ms, default mf).  frame(u, v, d) maps onto the surface."""
    V3, F3, MI = [], [], []
    for V, F in shapes:
        b, n = len(V3), len(V)
        V3 += [frame(u, v, d0) for u, v in V] + [frame(u, v, d1) for u, v in V]
        cnt = {}
        for f in F:
            for i in range(len(f)):
                k = tuple(sorted((f[i], f[(i + 1) % len(f)]))); cnt[k] = cnt.get(k, 0) + 1
        for f in F:
            F3.append(tuple(b + i for i in f)); MI.append(0)
            F3.append(tuple(b + n + i for i in reversed(f))); MI.append(1)
            for i in range(len(f)):
                a, c = f[i], f[(i + 1) % len(f)]
                if cnt[tuple(sorted((a, c)))] == 1:
                    F3.append((b + c, b + a, b + n + a, b + n + c)); MI.append(1)
    me = bpy.data.meshes.new(name); me.from_pydata(V3, [], F3)
    me.materials.append(mf)
    two = ms is not None and ms != mf
    if two: me.materials.append(ms)
    for p, mi in zip(me.polygons, MI): p.material_index = mi if two else 0
    bm_ = bmesh.new(); bm_.from_mesh(me)
    bmesh.ops.delete(bm_, geom=[v for v in bm_.verts if not v.link_faces], context='VERTS')
    bmesh.ops.recalc_face_normals(bm_, faces=bm_.faces[:])
    bm_.to_mesh(me); bm_.free()
    o = bpy.data.objects.new(name, me); (col or COL).objects.link(o)
    DECALS.add(name)
    return o
DECALS = set()   # flat_decal objects: no boolean cleanup (tiny but valid edges)

def rear_frame(yface):
    """Decal frame on the +Y facing rear panel, read from behind: u -> -x, v -> z."""
    return lambda u, v, d: (-u, yface + d, v)

SVG_CUBE = svg_shapes('sgi_cube_badge.svg', res=1)            # ring0..5 (straight segments)
SVG_WORD = svg_shapes('siliconGraphics_wordmark.svg', res=3)  # silicon, graphics
SVG_WORD_R = {3: SVG_WORD, 2: svg_shapes('siliconGraphics_wordmark.svg', res=2), 1: svg_shapes('siliconGraphics_wordmark.svg', res=1)}   # small copies
SVG_IND = svg_shapes('indigo2_logo_1993.svg', res=2)         # 7 brush-script glyph paths
CUBE_BB = shapes_bbox(list(SVG_CUBE.values()))
WORD_BB = shapes_bbox(list(SVG_WORD.values()))
IND_BB = shapes_bbox(list(SVG_IND.values()))

def cube_logo(name, cx, cz, H, frame, d0, d1, mf, ms=None, col=None):
    """SGI cube badge (SVG), centred at (cx, cz), overall height H."""
    bx0, by0, bx1, by1 = CUBE_BB
    sh = xform2d(list(SVG_CUBE.values()), H / (by1 - by0), (bx0 + bx1) / 2, (by0 + by1) / 2, cx, cz)
    return flat_decal(name, sh, frame, d0, d1, mf, ms, col)

def word_logo(name, x0, zcap, height, frame, d0, d1, mf, ms=None, parts=('silicon', 'graphics'), gap=None, col=None, res=3):
    """'SiliconGraphics' wordmark (SVG).  height = full wordmark bbox height; zcap = centre
    of the capital/ascender band.  gap: if given, 'Graphics' starts gap after 'Silicon'
    ends (monitor style "Silicon <cube> Graphics"); x0 = left of Silicon."""
    bx0, by0, bx1, by1 = WORD_BB
    s = height / (by1 - by0)
    capc = (SVG_CAPS[0] + SVG_CAPS[1]) / 2
    out = []
    W_ = SVG_WORD_R[res]
    for p in parts:
        sh = [W_[p]]
        if p == 'graphics' and gap is not None:
            sx0 = shapes_bbox([SVG_WORD['silicon']])[2]; gx0 = shapes_bbox([SVG_WORD['graphics']])[0]
            out += xform2d(sh, s, gx0, capc, x0 + (sx0 - bx0) * s + gap, zcap)
        else:
            out += xform2d(sh, s, bx0, capc, x0, zcap)
    return flat_decal(name, out, frame, d0, d1, mf, ms, col)
SVG_CAPS = (shapes_bbox([SVG_WORD['silicon']])[1], WORD_BB[3])   # 'Silicon' has no descender

def indigo_logo(name, x0, zc, width, frame, d0, d1, m, col=None):
    """INDIGO2 brush script (SGI 1993, public domain SVG), left x0, bbox centre zc."""
    bx0, by0, bx1, by1 = IND_BB
    sh = xform2d(list(SVG_IND.values()), width / (bx1 - bx0), bx0, (by0 + by1) / 2, x0, zc)
    return flat_decal(name, sh, frame, d0, d1, m, None, col)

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
    cutters.append(box('c_grille%d' % i, x0, x1, YC - 0.01, YC + 0.016, z0, z1, M['dark'], TMP))   # deep: hex holes see a dark cavity
cutters.append(box('c_vslot', X35_1 - 0.102 - 0.012, X35_1 - 0.102 - 0.007, YC - 0.01, YC + 0.02, Z0 + 0.044, Z0 + 0.106, M['dark'], TMP))  # narrow vertical slot (Fig 2-5)
cutters.append(cyl_y('c_pwr', PWR[0], PWR[1], 0.0078, YC - 0.01, YC + 0.012, M['dark'], col=TMP))
cutters.append(cyl_y('c_rst', RST[0], RST[1], 0.0032, YC - 0.01, YC + 0.010, M['dark'], col=TMP))
cutters.append(box('c_lockbar', SEAM + 0.040, SEAM + 0.075, YC - 0.01, YC + 0.008, Z0 + 0.004, Z0 + 0.010, M['dark'], TMP))
cut(body, cutters)

# left vent block (fixed chassis): groove floor + horizontal ribs (comb)
VX0, VX1 = -W / 2, SEAM - G
# finish: parts overlap slightly and are unioned (no coincident internal faces)
vparts = [box('vent_core', VX0, VX1, YF + RIBD - 0.0004, YC + 0.0005, Z0 + 0.001, LIPZ, M['teal'])]
rib_z = []
z = Z0 + 0.0035
while z + RIBH <= LIPZ:
    rib_z.append((z, z + RIBH)); z += PITCH
for i, (za, zb) in enumerate(rib_z):
    vparts.append(box('vrib%d' % i, VX0, VX1, YF, YF + RIBD, za, zb, M['teal']))

case = union_all([body] + vparts, 'case')

# lid lip: the top cover's front edge overhangs the vent block and bezel tops by 3 mm
lip = prism_x('c_lip', [(YC - 0.003, LIPZ + 0.0005), (YC + 0.010, LIPZ + 0.0005),
                        (YC + 0.010, Z0 + HF - 0.0006), (YC - 0.003, Z0 + HF - 0.0006)],
              -W / 2 + 0.003, W / 2 - 0.003, M['teal'])
bevel(lip, 0.0006, 1, 50)
cut(case, [lip], union=True)

# side ribs (estimated, mirror the front pitch): the whole left side is ribbed front to
# back (Wegner photo, Guide Fig 2-3/2-10, rear photo); right side only a short wrap
# behind the bezel's lower ribbed zone (Fig 2-3).
GAPS = [(rib_z[i][1], rib_z[i + 1][0]) for i in range(len(rib_z) - 1)]
ZD1 = Z0 + HF * 0.58
sg = [box('c_sideL%d' % i, -W / 2 - 0.003, -W / 2 + 0.0028, YF - 0.003, D / 2 + 0.003, za, zb, M['teal'], TMP)
      for i, (za, zb) in enumerate(GAPS) if zb < LIPZ - 0.001]
sg += [box('c_sideR%d' % i, W / 2 - 0.0028, W / 2 + 0.003, YC - 0.001, YC + 0.040, za, zb, M['teal'], TMP)
       for i, (za, zb) in enumerate(GAPS) if zb < ZD1 - 0.001]
cut_many(case, sg, 'c_side_ribs')

# ---------------------------------------------------------------- REAR PANEL
# Positions by eye from commons_SGI_Indigo2_back.jpg (fit by width, ~ortho; viewer-left
# = case +X).  Port order and positions are ESTIMATED.  Pixel -> model mapping:
def fx(px): return W / 2 - (px - 55) * 0.000251
def fz(py): return Z0 + (620 - py) * 0.000251
YR = D / 2 - 0.005                                    # steel panel face, 5 mm inside the teal frame
PX0, PX1, PZ0, PZ1 = fx(1840), fx(95), fz(595), fz(185)
cut(case, [box('c_rear_pocket', PX0, PX1, D / 2 - 0.030, D / 2 + 0.01, PZ0, PZ1, M['teal'], TMP)])
parent(case, root)
rpanel = box('rear_panel', PX0 + 0.0005, PX1 - 0.0005, D / 2 - 0.026, YR, PZ0 + 0.0005, PZ1 - 0.0005, M['steel'])

def hole_cyl(n, cx, cz, r, depth, m=None, seg=24):
    return cyl_y(n, cx, cz, r, YR - depth, YR + 0.003, m or M['dark'], seg, TMP)
def hole_poly(n, pts, depth, m=None):
    return prism_y(n, pts, YR - depth, YR + 0.003, m or M['dark'], TMP)
def hole_box(n, x0, x1, z0, z1, depth, m=None):
    return box(n, x0, x1, YR - depth, YR + 0.003, z0, z1, m or M['dark'], TMP)

hc, rparts, fparts = [], [], []      # panel cutters, port parts, fan parts
# fan: 92 mm class, guard rings + spokes, hub + 7 pitched blades
FCX, FCZ, FR = fx(310), fz(385), 0.0435
hc.append(hole_cyl('c_fan', FCX, FCZ, FR, 0.019, seg=40))
fparts.append(cyl_y('fan_hub', FCX, FCZ, 0.0185, YR - 0.0195, YR - 0.0095, M['black'], 32))
for k in range(7):
    a0, span = math.radians(k * 360 / 7), math.radians(36)
    P = [[Vector((FCX + r * math.cos(a0 + span * j / 3), YR - 0.0105 - 0.005 * j / 3, FCZ + r * math.sin(a0 + span * j / 3)))
          for j in range(4)] for r in (0.0180, 0.0295, 0.0410)]
    fparts.append(grid_slab('fan_blade%d' % k, P, Vector((0, -0.0009, 0)), M['black']))
for R in (0.0405, 0.0325, 0.0245, 0.0165):
    fparts.append(torus_y('fan_ring', FCX, FCZ, R, 0.0008, YR - 0.0025, M['chrome'], 40, 6))
fparts.append(cyl_y('fan_disc', FCX, FCZ, 0.010, YR - 0.0035, YR - 0.0015, M['chrome'], 24))
for k in range(4):
    a = math.radians(45 + 90 * k); d = Vector((math.cos(a), math.sin(a))); nn = Vector((-d.y, d.x)) * 0.0008
    c0, c1 = Vector((FCX, FCZ)) + d * 0.009, Vector((FCX, FCZ)) + d * 0.0465
    fparts.append(hexa('fan_spoke', [tuple(c0 - nn), tuple(c1 - nn), tuple(c1 + nn), tuple(c0 + nn)], YR - 0.0033, YR - 0.0017, M['chrome']))
for sx in (-1, 1):
    for sz in (-1, 1):
        rparts.append(cyl_y('screw', FCX + sx * 0.041, FCZ + sz * 0.041, 0.0034, YR - 0.0004, YR + 0.0012, M['steel'], 12))
# AC inlet (IEC C14, portrait): black housing proud of the panel, keyed recess, 3 pins
ACX0, ACX1, ACZ0, ACZ1 = fx(610), fx(520), fz(470), fz(350)
acx, acz = (ACX0 + ACX1) / 2, (ACZ0 + ACZ1) / 2
def iec_key(n):
    w, h, c = 0.0145, 0.0200, 0.004
    pts = [(-w / 2, -h / 2), (w / 2 - c, -h / 2), (w / 2, -h / 2 + c), (w / 2, h / 2 - c), (w / 2 - c, h / 2), (-w / 2, h / 2)]
    return prism_y(n, [(acx + u, acz + v) for u, v in pts], YR - 0.011, YR + 0.005, M['black'], TMP)
ach = box('ac_housing', ACX0, ACX1, YR - 0.0005, YR + 0.0025, ACZ0, ACZ1, M['black'])
bevel(ach, 0.0008, 1, 50)
cut(ach, [iec_key('c_ac_h')])
rparts.append(ach)
hc.append(iec_key('c_ac'))
for (px, pz, pw, ph) in ((acx - 0.0025, acz + 0.0035, 0.0015, 0.0040), (acx - 0.0025, acz - 0.0035, 0.0015, 0.0040), (acx + 0.0035, acz, 0.0040, 0.0015)):
    rparts.append(box('ac_pin', px - pw / 2, px + pw / 2, YR - 0.0115, YR - 0.004, pz - ph / 2, pz + ph / 2, M['steel']))
# serial 1/2 (top pair) and keyboard/mouse (bottom pair): 8/6-pin mini-DIN
for (px, py) in ((715, 265), (797, 265), (715, 362), (797, 362)):
    cx, cz = fx(px), fz(py)
    hc.append(hole_cyl('c_din', cx, cz, 0.0063, 0.011))
    rparts.append(cyl_y('din_insert', cx, cz, 0.0046, YR - 0.0115, YR - 0.004, M['black'], 20))
    rparts.append(cyl_y('din_screw', cx, cz + 0.0105, 0.0022, YR - 0.0003, YR + 0.001, M['steel'], 10))   # screw straight above (photo)
def dsub(tag, cx, cz, L1, L2, t, vertical, post, depth=0.010, coax=0):
    hc.append(hole_poly('c_' + tag, dsub_pts(cx, cz, L1, L2, t, vertical), depth))
    ins = prism_y(tag + '_insert', dsub_pts(cx, cz, L1 - 0.0024, L2 - 0.0024, t - 0.0024, vertical), YR - depth - 0.0005, YR - 0.0035, M['black'])
    if coax:
        cut_many(ins, [cyl_y('c_coax%d' % i, cx + (0.004 + 0.0065 * i) * (0 if vertical else 1), cz, 0.0021, YR - 0.008, YR - 0.002, M['dark'], 12, TMP) for i in range(coax)], 'c_coax')
    rparts.append(ins)
    for s in (-1, 1):
        px, pz = (cx, cz + s * post) if vertical else (cx + s * post, cz)
        rparts.append(cyl_y(tag + '_post', px, pz, 0.0026, YR - 0.0005, YR + 0.0040, M['steel'], 6))
dsub('aui', fx(877.5), fz(305), 0.0249, 0.0214, 0.0084, True, 0.0167)       # AUI Ethernet DA-15
dsub('par', fx(982.5), fz(332.5), 0.0385, 0.0350, 0.0084, True, 0.0235)     # parallel DB-25
# 10BASE-T RJ45
rjx, rjz = (fx(1030) + fx(975)) / 2, fz(525)
hc.append(hole_box('c_rj', rjx - 0.00585, rjx + 0.00585, rjz - 0.003, rjz + 0.005, 0.016))
hc.append(hole_box('c_rjn', rjx - 0.003, rjx + 0.003, rjz - 0.0055, rjz - 0.0025, 0.016))
rparts.append(box('rj_contacts', rjx - 0.0050, rjx + 0.0050, YR - 0.0165, YR - 0.0060, rjz + 0.0025, rjz + 0.0052, M['black']))
# SCSI (50-pin high density)
dsub('scsi', fx(1317.5), fz(535), 0.0345, 0.0315, 0.0072, False, 0.0215)
# audio: mic in, line in, line out, headphone, digital (5 x 3.5 mm)
for k in range(5):
    cx, cz = fx(1560 + 50 * k), fz(515)
    hc.append(hole_cyl('c_audio', cx, cz, 0.0031, 0.012, seg=16))
    rparts.append(tube_y('audio_bush', cx, cz, 0.0046, 0.0031, YR - 0.0004, YR + 0.0012, M['black'], 16))
# graphics option slot cage (4 rows): blank covers top/bottom, connectors, 13W3 monitor out
GX0, GX1, GZ0, GZ1 = fx(1705), fx(1295), Z0 + 0.0400, Z0 + 0.1055
hc.append(hole_box('c_gcage', GX0, GX1, GZ0, GZ1, 0.007, M['steel']))
rh = (GZ1 - GZ0) / 4
covers = []
for row in range(4):
    rz0, rz1 = GZ0 + row * rh + 0.0007, GZ0 + (row + 1) * rh - 0.0007
    cv = box('slot_cover%d' % row, GX0 + 0.002, GX1 - 0.002, YR - 0.0075, YR - 0.0045, rz0, rz1, M['steel'])
    if row in (0, 3):
        rparts.append(box('slot_bulge', GX0 + 0.014, GX1 - 0.014, YR - 0.0046, YR - 0.0036, rz0 + 0.004, rz1 - 0.004, M['steel']))
    covers.append(cv)
r13 = GZ0 + 1.5 * rh                  # 13W3 row (third from top)
r2 = GZ0 + 2.5 * rh                   # second row: two D connectors
gcut = []
for (tag, cx, cz, L1, L2, t, post, coax) in (('w13', fx(1465), r13, 0.0385, 0.0350, 0.0084, 0.0235, 3),
                                             ('gfx_a', fx(1450), r2, 0.0200, 0.0175, 0.0070, 0.0, 0),
                                             ('gfx_b', fx(1612), r2, 0.0220, 0.0195, 0.0070, 0.0, 0)):
    gcut.append((dsub_pts(cx, cz, L1, L2, t, False), 0.016))
    ins = prism_y(tag + '_insert', dsub_pts(cx, cz, L1 - 0.0024, L2 - 0.0024, t - 0.0024, False), YR - 0.0165, YR - 0.0095, M['black'])
    if coax:
        cut_many(ins, [cyl_y('c_coax%d' % i, cx + 0.002 + 0.0055 * i, cz, 0.0019, YR - 0.014, YR - 0.008, M['dark'], 12, TMP) for i in range(coax)], 'c_coax')
    rparts.append(ins)
    if post:
        for s in (-1, 1):
            rparts.append(cyl_y(tag + '_post', cx + s * post, cz, 0.0026, YR - 0.0050, YR - 0.0005, M['steel'], 6))
for cx, r in ((fx(1610), 0.0050), (fx(1660), 0.0042)):
    gcut.append(([(cx + r * math.cos(2 * math.pi * i / 20), r13 + r * math.sin(2 * math.pi * i / 20)) for i in range(20)], 0.014))
for i, (pts, dep) in enumerate(gcut):
    hc.append(hole_poly('c_g%d' % i, pts, dep))
for cv in covers:
    cut_many(cv, [prism_y('c_cv', pts, YR - dep, YR + 0.003, M['dark'], TMP) for pts, dep in gcut], 'c_cv')
rparts += covers
cut_many(rpanel, hc, 'c_rear_ports', selfx=True)
# perforated vent strips either side of the graphics cage (real hex holes)
hx = [hex_field('c_hexA', fx(1275), fx(1220), Z0 + 0.0414, GZ1, YR - 0.008, YR + 0.003, 0.0040, 0.0031, M['dark']),
      hex_field('c_hexB', fx(1800), fx(1730), Z0 + 0.0360, GZ1, YR - 0.008, YR + 0.003, 0.0040, 0.0031, M['dark'])]
cut_many(rpanel, [h for h in hx if h], 'c_rear_hex')
parent(rpanel, case)
rfan = join(fparts, 'rear_fan'); parent(rfan, rpanel)
rports = join(rparts, 'rear_ports'); parent(rports, rpanel)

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
        ej = box(k + '_eject', x1 - 0.024, x1 - 0.014, YC + 0.0068, YC + 0.0085, z0 + 0.004, z0 + 0.0075, M['dark2']); parent(ej, face)
    elif k == 'bay_525':      # CD-ROM style tray line slot + eject + busy LED
        cut(face, [box('c_tray', x0 + 0.008, x1 - 0.008, YC + 0.004, YC + 0.012, z0 + 0.020, z0 + 0.0215, M['dark'], TMP)])
        ej = box(k + '_eject', x1 - 0.022, x1 - 0.010, YC + 0.0068, YC + 0.0085, z0 + 0.006, z0 + 0.0095, M['dark2']); parent(ej, face)
        led = box(k + '_led', x1 - 0.030, x1 - 0.026, YC + 0.0065, YC + 0.0085, z0 + 0.0065, z0 + 0.009, M['leda']); parent(led, face)
    else:
        led = box(k + '_led', x1 - 0.012, x1 - 0.008, YC + 0.0065, YC + 0.0085, z0 + 0.010, z0 + 0.0125, M['ledg']); parent(led, face)
    parent(face, case)
pled = cyl_y('power_led', PWR[0], Z0 + 0.104, 0.0016, YC - 0.001, YC + 0.0005, M['ledg'], 12)
parent(pled, case)

# hex-mesh grilles (real holes into a 10 mm deep dark cavity) + lockbar slot insert
gp = []
for i, (x0, x1, z0, z1) in enumerate(GRILLES):
    g = box('grille%d' % i, x0 + 0.001, x1 - 0.001, YC + 0.003, YC + 0.006, z0 + 0.001, z1 - 0.001, M['dark'])
    hf = hex_field('c_hex%d' % i, x0 + 0.0025, x1 - 0.0025, z0 + 0.0025, z1 - 0.0025, YC + 0.002, YC + 0.007, 0.0050, 0.0040, M['dark'])
    cut(g, [hf])
    gp.append(g)
gp.append(box('lockbar', SEAM + 0.0405, SEAM + 0.0745, YC + 0.005, YC + 0.008, Z0 + 0.0045, Z0 + 0.0095, M['dark']))
grl = join(gp, 'hex_grilles'); parent(grl, case)

# vent-block emblems (SVG-derived, sized/placed from the Rules666 front photo): raised
# champagne-metal cube badge and a raised silver "SiliconGraphics" wordmark with dark
# sides (the photo's dark outline).  Both bridge the rib gaps like the real stuck-on emblem.
FR_V = front_frame(YF)
badge = cube_logo('badge_cube', -0.2131, Z0 + 0.1050, 0.0175, FR_V, 0.0016, -0.0001, M['badge'])
bevel(badge, 0.00035, 2, 60)        # rounded tube rims on the front edges
parent(badge, case)
_wmh = 0.049 * (WORD_BB[3] - WORD_BB[1]) / (WORD_BB[2] - WORD_BB[0])
wm = word_logo('wordmark_siliconGraphics', -0.2003, Z0 + 0.1065, _wmh, FR_V, 0.0012, -0.0001, M['silver'], M['black'])
parent(wm, case)

# ================================================================ BEZEL (separate hinged flap)
BX0, BX1 = SEAM + G, W / 2
BYB = YC - 0.003                       # back of the flap (3 mm clear of chassis face)
ZT = LIPZ                              # lid lip overhangs the flap top
zd0, zd1 = Z0 + HF * 0.93, Z0 + HF * 0.58  # diagonal sweep: seam (top) -> right edge

def xdiag(zz):
    t = (zd0 - zz) / (zd0 - zd1)
    return BX0 + (BX1 - BX0) * max(0.0, min(1.0, t))

bparts = [box('bez_slab', BX0, BX1, YF + RIBD - 0.0004, BYB, Z0 + 0.001, ZT, M['teal'])]
for i, (za, zb) in enumerate(rib_z):
    if zb > zd0: continue
    xa, xb = xdiag(za), xdiag(zb)
    bparts.append(hexa('brib%d' % i, [(BX0, za), (xa, za), (xb, zb), (BX0, zb)], YF, YF + RIBD, M['teal']))
# smooth upper-right panel bounded by the diagonal
bparts.append(hexa('bez_panel', [(BX0, zd0), (BX1, zd1), (BX1, ZT), (BX0, ZT)], YF, YF + RIBD, M['teal']))
bezel = union_all(bparts, 'bezel')
bevel(bezel, 0.0008, 1, 50)
# release tabs on the flap's back, top corners (Guide Fig 2-3), 0.5 mm clear of the chassis
tabs = [box('c_tab%d' % i, xa, xb, BYB - 0.001, BYB + 0.0025, ZT - 0.014, ZT - 0.004, M['teal'], TMP)
        for i, (xa, xb) in enumerate(((BX0 + 0.006, BX0 + 0.018), (BX1 - 0.018, BX1 - 0.006)))]
cut(bezel, [join(tabs, 'c_tabs')], union=True)
# grooves: right-end rib wrap, horizontal split line (photo, ~44% height), lower-right slot
GSPLIT = min(GAPS, key=lambda g: abs((g[0] + g[1]) / 2 - (Z0 + 0.44 * HF)))
bc = [box('c_bR%d' % i, W / 2 - 0.0028, W / 2 + 0.003, YF - 0.003, BYB + 0.003, za, zb, M['teal'], TMP)
      for i, (za, zb) in enumerate(GAPS) if zb < zd1 - 0.001]
zs = (GSPLIT[0] + GSPLIT[1]) / 2
bc.append(box('c_split', BX0 - 0.002, BX1 + 0.002, YF - 0.003, YF + 0.014, zs - 0.0007, zs + 0.0007, M['dark'], TMP))
bc.append(box('c_lrslot', 0.089, 0.215, YF - 0.003, YF + 0.004, rib_z[1][0] + 0.0016, rib_z[1][0] + 0.0030, M['dark'], TMP))
cut_many(bezel, bc, 'c_bezel_grooves', selfx=True)
set_origin(bezel, ((BX0 + BX1) / 2, YF, Z0 + 0.001))   # hinge line: bottom front edge
parent(bezel, case)
# INDIGO2 brush script: Commons "SGI Indigo2 logo.svg" (SGI 1993, PD), screen print.
# Left edge / width / height from the Rules666 front photo (I at x 0.132, 94 mm wide).
logo = indigo_logo('logo_indigo2', 0.1322, Z0 + 0.1078, 0.0940, FR_V, 0.00025, -0.0001, M['print'])
parent(logo, bezel)

# ================================================================ STAND WEDGES (two clip-on mouldings)
stand = empty('stand', (0, 0, 0), 0.05); parent(stand, root)
for side, sx in (('L', -1), ('R', 1)):
    xc = sx * (W / 2 - 0.045)
    wprof = [(xc - 0.030, 0.0), (xc + 0.030, 0.0), (xc + 0.020, FT), (xc - 0.020, FT)]
    wd = prism_y('stand_wedge_' + side, wprof, YF + 0.03, D / 2 - 0.03, M['teal'])
    bevel(wd, 0.002, 2, 30)
    parent(wd, stand)

# ================================================================ MONITOR (granite CRT, shape after reference/images/monitor/)
# Shape from the CM2198MSG photos (reference/extracted/monitor_photo_notes.md). User decision
# (round 3): it is a 21 in CRT, so the M1 envelope is superseded: 0.500 W x 0.420 H x 0.500 D
# (photo ratios W:H ~1.19, D:H ~1.2), glass 0.400 x 0.300 (19.7 in visible, 4:3).
# Standard connectors (13W3, IEC, mini-DIN) and screws keep real size; positions scale.
# Parts: deep bezel shell (stepped sloped screen frame, chin logo), collar + semicircular hood,
# boxy tail (ribbed top, ~30 side louvres, leaning rear face with 13 vents, label, bottom
# connector bay), control strip tray under the chin, wedge plinth + short swivel neck.
MW, MHT, MD = 0.500, 0.420, 0.500
KXS = MW / 0.406                         # x scale for photo-read strip / bay positions (fit at 0.406 W)
MZ = Z0 + HF + CROWN + 0.0005            # base sits on the lid crown
MYF = YF + 0.015                         # monitor bezel front
BASE_Y = MYF + 0.22                      # swivel axis, over the plinth's flat top (plinth centred on the lid)
mon = empty('monitor', (0, BASE_Y, MZ), 0.08); parent(mon, root)
MTOP = MZ + MHT
HB = MZ + 0.062                          # tail underside = swivel top = tilt-swivel pivot height
HBZ = MZ + 0.040                         # bezel shell underside (hangs lower, over the plinth)
FB = 0.160                               # bezel box depth (0.32 D, side photos)
YCL = MYF + FB + 0.035                   # collar end = tail front
TX = 0.222                               # tail half-width (0.89 W)
TT0, TT1 = HB + 0.274, HB + 0.257        # tail top at its front / rear edge
YR0 = MYF + MD                           # rear face, top edge
RLEAN = 0.046                            # rear face bottom edge sits this much further forward
def yrear(z): return YR0 - RLEAN * (TT1 - z) / (TT1 - HB)
def ttop(y): return TT0 + (TT1 - TT0) * (y - YCL) / (YR0 - YCL)

# base: wedge plinth (thin front tip rising to a flat top under the tail, sloped rear face,
# trapezoid in front view) + short round swivel neck
PY0, PY1 = MYF + 0.080, MYF + 0.325       # plinth 0.61 W x 0.49 D, roughly centred on the lid
plate = hull('monitor_base', [(sx * a, y, MZ + z) for (a, y, z) in
                              ((0.152, PY0, 0.0), (0.152, PY1, 0.0), (0.146, PY0 + 0.003, 0.013),
                               (0.138, PY0 + 0.127, 0.046), (0.138, PY1 - 0.030, 0.046)) for sx in (-1, 1)], M['granite'])
bevel(plate, 0.003, 2, 30)
boss = cyl_z('monitor_swivel', 0, BASE_Y, 0.065, MZ + 0.028, HB + 0.004, M['granite'])
bevel(boss, 0.003, 2, 30)
parent(plate, mon); parent(boss, mon)

# bezel shell: top edge 6 mm lower at the front than at the split line (front face aspect 1.34)
head_front = hull('mon_bezel', [(sx * MW / 2, y, z) for (y, zt) in ((MYF, MTOP - 0.006), (MYF + FB, MTOP))
                                for z in (HBZ, zt) for sx in (-1, 1)], M['granite'])
bevel(head_front, 0.009, 4, 30)
SW, SH = 0.400, 0.300                    # 4:3 glass, 0.50 m (19.7 in) visible diagonal
SZC = HBZ + 0.040 + SH / 2               # chin 0.040 to the glass, top border 0.034 (photo: about equal)
hw, hh = SW / 2, SH / 2
# stepped inner frame: 1.5 mm step ledge, then a sloped frame down to the glass (wide at the sides,
# narrow at top and bottom; the chin face band carries the logo)
def frame_ring(a, bt, bb, y): return [(sx * a, MYF + y, SZC + bz) for sx in (-1, 1) for bz in (bt, -bb)]
cutter = hull('c_scr', frame_ring(hw + 0.0275, hh + 0.0096, hh + 0.0083, -0.006) + frame_ring(hw, hh, hh, 0.016)
              + frame_ring(hw, hh, hh, 0.036), M['dark'], TMP)
step = box('c_step', -hw - 0.026, hw + 0.026, MYF - 0.006, MYF + 0.0015, SZC - hh - 0.010, SZC + hh + 0.010, M['granite'], TMP)
cut(head_front, [step, cutter])
# collar behind the split line: tapers from bezel size to the tail section
collar = hull('mon_collar', [(sx * a, y, z) for (a, y, zs) in ((MW / 2 - 0.004, MYF + FB - 0.004, (HBZ + 0.004, MTOP - 0.012)),
                                                                (TX, YCL, (HB, TT0)))
                             for z in zs for sx in (-1, 1)], M['granite'])
bevel(collar, 0.006, 2, 25)
# semicircular hood on the collar (half-disc in plan, vertical wall, big rounded top edge)
HA, HD, HTOP, RF = 0.175, 0.106, MTOP - 0.008, 0.058
hp, yh0 = [], MYF + FB - 0.004
for (off, z) in [(0.0, TT0 - 0.020)] + [(RF * (1 - math.cos(math.radians(p))), HTOP - RF + RF * math.sin(math.radians(p))) for p in range(0, 91, 15)]:
    for i in range(25):
        t = math.pi * i / 24
        hp.append(((HA - off) * math.cos(t), yh0 + (HD - off) * math.sin(t), z))
hood = hull('mon_hood', hp, M['granite'])
def yhood(x): return yh0 + HD * math.sqrt(max(0.0, 1 - (x / HA) ** 2)) if abs(x) < HA else None
# tail: boxy, flat ribbed top falling slightly to the rear, leaning rear face
tail = hull('mon_tail', [(sx * TX, y, z) for (y, z) in ((YCL - 0.004, HB), (YCL - 0.004, TT0), (YR0, TT1), (YR0 - RLEAN, HB))
                         for sx in (-1, 1)], M['granite'])
bevel(tail, 0.016, 3, 25)
tc = []
# top: fine front-to-back ribs behind the hood
for k in range(-18, 19):
    xk = k * 0.0103
    yhk = yhood(xk)
    ys = max(YCL + 0.014, (yhk + 0.006) if yhk is not None else -9.0)
    ye = YR0 - 0.023
    tc.append(quad_prism('c_rib',
              [(xk - 0.0021, ys, ttop(ys) - 0.003), (xk + 0.0021, ys, ttop(ys) - 0.003), (xk + 0.0021, ye, ttop(ye) - 0.003), (xk - 0.0021, ye, ttop(ye) - 0.003),
               (xk - 0.0021, ys, ttop(ys) + 0.008), (xk + 0.0021, ys, ttop(ys) + 0.008), (xk + 0.0021, ye, ttop(ye) + 0.008), (xk - 0.0021, ye, ttop(ye) + 0.008)],
              M['granite'], TMP))
# sides: one louvre field of 30 horizontal slots over nearly the whole side
for j in range(30):
    z0 = HB + 0.019 + j * 0.0074
    yb = yrear(z0) - 0.019
    for sx in (-1, 1):
        x0, x1 = sorted((sx * (TX - 0.004), sx * (TX + 0.010)))
        tc.append(box('c_slot', x0, x1, YCL + 0.016, yb, z0, z0 + 0.0032, M['dark'], TMP))
# rear: 13 wide louvre slots across the upper part
for j in range(13):
    z0 = HB + 0.148 + j * 0.0070
    tc.append(box('c_vent', -(TX - 0.034), TX - 0.034, yrear(z0) - 0.004, yrear(z0) + 0.012, z0, z0 + 0.0034, M['dark'], TMP))
cut_many(tail, tc, 'c_tail_slots')
# rear connector bay (bottom): AC inlet + SERIAL at +X (left seen from behind), 13W3 on a
# raised plate at -X, plate screws.  Bay floor is vertical; the rear face leans over it.
MBY = yrear(HB + 0.016) - 0.012          # bay floor
MBX0, MBX1, MBZ0, MBZ1 = -0.138 * KXS, 0.132 * KXS, HB + 0.016, HB + 0.078
MACX, MACZ = 0.1145 * KXS, HB + 0.060    # AC inlet (portrait)
MSRX, MSRZ = 0.112 * KXS, HB + 0.029     # SERIAL mini connector
M13X, M13Z = -0.0623 * KXS, HB + 0.065   # 13W3 socket centre
M13Y = MBY + 0.004                       # raised plate face
mc = [box('c_mbay', MBX0, MBX1, MBY, YR0 + 0.010, MBZ0, MBZ1, M['granite'], TMP),
      box('c_mac', MACX - 0.0105, MACX + 0.0105, MBY - 0.010, MBY + 0.002, MACZ - 0.0135, MACZ + 0.0135, M['dark'], TMP),
      box('c_mser', MSRX - 0.0068, MSRX + 0.0068, MBY - 0.006, MBY + 0.002, MSRZ - 0.0050, MSRZ + 0.0050, M['dark'], TMP),
      prism_y('c_m13', dsub_pts(M13X, M13Z, 0.0385, 0.0350, 0.0084, False), M13Y - 0.013, M13Y + 0.002, M['dark'], TMP)]
cut_many(tail, mc, 'c_mon_bay', selfx=True)
m13p = box('m13_plate', -0.089 * KXS, -0.023 * KXS, MBY - 0.001, M13Y, M13Z - 0.0095, M13Z + 0.0095, M['granite'])
bevel(m13p, 0.0008, 1, 50)
cut(m13p, [prism_y('c_m13p', dsub_pts(M13X, M13Z, 0.0385, 0.0350, 0.0084, False), M13Y - 0.013, M13Y + 0.002, M['dark'], TMP)])
mparts = [m13p, prism_y('m13_insert', dsub_pts(M13X, M13Z, 0.0361, 0.0326, 0.0060, False), M13Y - 0.0045, M13Y - 0.0095, M['black'])]
for s in (-1, 1):
    mparts.append(cyl_y('m13_post', M13X + s * 0.0235, M13Z, 0.0026, M13Y - 0.0005, M13Y + 0.0035, M['steel'], 6))
for (px, pz, pw, ph) in ((MACX, MACZ - 0.0045, 0.0040, 0.0015), (MACX, MACZ + 0.0045, 0.0040, 0.0015), (MACX - 0.004, MACZ, 0.0015, 0.0040)):
    mparts.append(box('mac_pin', px - pw / 2, px + pw / 2, MBY - 0.0100, MBY - 0.004, pz - ph / 2, pz + ph / 2, M['steel']))
mparts.append(box('mser_insert', MSRX - 0.0052, MSRX + 0.0052, MBY - 0.0058, MBY - 0.0030, MSRZ - 0.0034, MSRZ + 0.0034, M['black']))
for (sx_, sz_) in ((0.0454, HB + 0.067), (-0.0152, HB + 0.067), (-0.0974, HB + 0.068), (0.070, HB + 0.025), (-0.030, HB + 0.025)):
    mparts.append(cyl_y('mbay_screw', sx_ * KXS, sz_, 0.0030, MBY - 0.0005, MBY + 0.0012, M['steel'], 10))
for sx in (-1, 1):                        # rear cover screws, upper corners
    zz = HB + 0.226
    mparts.append(cyl_y('mrear_screw', sx * (TX - 0.024), zz, 0.0034, yrear(zz) - 0.002, yrear(zz) + 0.0010, M['steel'], 12))
# tilt rocker between the swivel neck and the tail (arc profile, axis X; mostly hidden)
rock = prism_x('monitor_tilt', [(BASE_Y + 0.052 * math.cos(math.radians(a)), HB + 0.046 + 0.052 * math.sin(math.radians(a)))
                                for a in range(215, 326, 10)], -0.060, 0.060, M['granite'])
body_m = join([head_front, collar, hood, tail], 'monitor_body')
set_origin(body_m, (0, BASE_Y, HB))      # tilt-swivel pivot on top of the swivel neck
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

parent(rock, body_m)
mports = join(mparts, 'monitor_ports'); parent(mports, body_m)

# control strip (photos): centred tray under the chin, front set 4 mm back from the bezel face.
# Left -> right: square window, 1 key, 8 keys (icon/LED marks above), 2 keys, 1 key with
# label + indicators, then two taller block keys at the right end (door, power = outer one).
# x positions/sizes read at 0.406 W are scaled by KXS; heights follow the strip height (0.05 bezel H).
K_ = KXS
SZ0, SZ1, SYF = HBZ - 0.0200, HBZ - 0.0005, MYF + 0.004
sp = [box('mstrip_tray', -0.139 * K_, 0.0945 * K_, SYF, MYF + 0.070, SZ0, SZ1, M['granite'])]
bevel(sp[0], 0.0015, 2, 30)
db = box('mstrip_door', 0.0950 * K_, 0.1120 * K_, SYF - 0.0015, MYF + 0.070, SZ0 - 0.001, SZ1, M['granite'])
bevel(db, 0.0008, 1, 50); sp.append(db)
SKZ = HBZ - 0.0125                       # key row centre
KEYS = [(-0.0889, -0.0794)] + [(-0.0614 + i * 0.0115 - 0.0049, -0.0614 + i * 0.0115 + 0.0049) for i in range(8)] + \
       [(0.0436, 0.0527), (0.0543, 0.0634), (0.0725, 0.0820)]
for (x0, x1) in KEYS:
    kb = box('mstrip_key', x0 * K_, x1 * K_, SYF - 0.0018, SYF + 0.002, SKZ - 0.0024, SKZ + 0.0024, M['granite'])
    bevel(kb, 0.0006, 1, 50); sp.append(kb)
sp.append(box('mstrip_window', -0.1003 * K_, -0.0921 * K_, SYF - 0.0003, SYF + 0.001, SKZ - 0.0036, SKZ + 0.0031, M['black']))
strip = join(sp, 'monitor_control_strip')
parent(strip, body_m)
mpb = box('monitor_power_button', 0.1125 * K_, 0.1350 * K_, SYF - 0.0024, MYF + 0.068, SZ0 - 0.001, SZ1 - 0.0003, M['granite'])
bevel(mpb, 0.0008, 1, 50)
parent(mpb, body_m)
l1 = cyl_y('monitor_led_power', 0.0895 * K_, HBZ - 0.0050, 0.0011, SYF - 0.0004, SYF + 0.001, M['ledg'], seg=12)
l2 = cyl_y('monitor_led_status', 0.0858 * K_, HBZ - 0.0050, 0.0011, SYF - 0.0004, SYF + 0.001, M['leda'], seg=12)
parent(l1, body_m); parent(l2, body_m)
FR_M = front_frame(MYF)
# "Silicon [cube] Graphics" centred on the chin (photo (2)): cube 0.031 W high, 'Silicon'
# 0.063 W wide ending 0.023 W left of centre, 'Graphics' starting 0.023 W right of it.
MCZ = HBZ + 0.0163                       # photo: 0.0137 below the inner-frame bottom
mb = cube_logo('monitor_badge', 0.0, MCZ, 0.031 * MW, FR_M, 0.0012, -0.0001, M['silver'], M['pdark'])
bevel(mb, 0.0003, 1, 60)
parent(mb, body_m)
_sw = shapes_bbox([SVG_WORD['silicon']]); _gw = shapes_bbox([SVG_WORD['graphics']])
_ms = 0.063 * MW / (_sw[2] - _sw[0])                 # SVG units -> m
mw = word_logo('monitor_wordmark', -0.023 * MW - 0.063 * MW, MCZ, _ms * (WORD_BB[3] - WORD_BB[1]), FR_M, 0.0003, -0.0001, M['pdark'],
               gap=0.046 * MW)
parent(mw, body_m)

# ================================================================ 2D shape helpers (icons, labels, legends)
def rect2d(x0, y0, x1, y1):
    return ([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], [(0, 1, 2, 3)])

def ring2d(outer, inner):
    """Band between two closed polylines with the same point count."""
    n = len(outer)
    return (list(outer) + list(inner), [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)])

def ell_pts(cx, cy, rx, ry, n=16, a0=0.0, a1=360.0, closed=True):
    k = n if closed else n + 1
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(k)]

def ellring2d(cx, cy, rx, ry, w, n=16):
    return ring2d(ell_pts(cx, cy, rx, ry, n), ell_pts(cx, cy, rx - w, ry - w, n))

def rectring2d(x0, y0, x1, y1, w):
    return ring2d([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], [(x0 + w, y0 + w), (x1 - w, y0 + w), (x1 - w, y1 - w), (x0 + w, y1 - w)])

def arcband2d(cx, cy, r0, r1, a0, a1, n=8):
    o = ell_pts(cx, cy, r1, r1, n, a0, a1, False); i = ell_pts(cx, cy, r0, r0, n, a0, a1, False)
    V = o + i
    return (V, [(k, k + 1, n + 2 + k, n + 1 + k) for k in range(n)])

def poly2d(pts):
    return (list(pts), [tuple(range(len(pts)))])

TXT_CACHE = {}
CAPH = 0.682            # Bfont cap height / size
def txt(body, size, x, y, align='LEFT', res=1):
    """Text fill at baseline (x, y) (align LEFT/CENTER), cached per string."""
    key = (body, res, align)
    if key not in TXT_CACHE:
        TXT_CACHE[key] = text_shapes(body, 1.0, res, align)
    V, F = TXT_CACHE[key]
    return ([(x + u * size, y + v * size) for u, v in V], F)

def cone_y(name, cx, cz, r0, r1, y0, y1, m, seg=12, col=None):
    V = [(cx + r * math.cos(2 * math.pi * i / seg), y, cz + r * math.sin(2 * math.pi * i / seg)) for r, y in ((r0, y0), (r1, y1)) for i in range(seg)]
    F = [tuple(range(seg)), tuple(range(2 * seg - 1, seg - 1, -1))] + [(i, (i + 1) % seg, seg + (i + 1) % seg, seg + i) for i in range(seg)]
    return mk(name, V, F, m, col)

def tube_z(name, cx, cy, ro, ri, z0, z1, m, seg=24, col=None):
    V = []
    for zz in (z0, z1):
        for r in (ro, ri):
            V += [(cx + r * math.cos(2 * math.pi * i / seg), cy + r * math.sin(2 * math.pi * i / seg), zz) for i in range(seg)]
    F = []
    for i in range(seg):
        j = (i + 1) % seg
        F += [(i, j, 2 * seg + j, 2 * seg + i), (seg + i, 3 * seg + i, 3 * seg + j, seg + j),
              (i, seg + i, seg + j, j), (2 * seg + i, 2 * seg + j, 3 * seg + j, 3 * seg + i)]
    return mk(name, V, F, m, col)

# ================================================================ KEYBOARD
# SGI PS/2-style granite keyboard shipped with Indigo2 / Indy (Guide p57 Fig 9; Indy and
# Patterson photos): 101-key ANSI layout, sloped wedge case with a rear lip, keys in
# recessed wells (one per cluster), row-sculpted keycaps with a cylindrical dish,
# geometry legends, LED window over the numpad, cube + SiliconGraphics print at top left
# (Indy photo), rubber feet + folding tilt legs, captive cable to the rear keyboard port.
# Sizes: M3 estimate (standard 19 mm pitch); 0.468 x 0.172 m case.
KW, KD = 0.468, 0.172
KHF, KHB = 0.019, 0.034                 # case height at the front deck edge / rear lip top
KZ = 0.0020                             # underside height (rubber feet)
KX, KY = 0.0, YF - 0.065 - KD / 2
ky0, ky1 = KY - KD / 2, KY + KD / 2
KLIP = 0.010                            # rear lip depth
KTF, KTB = ky0 + 0.008, ky1 - KLIP      # sloped deck span
KDB = KZ + KHB - 0.003                  # deck height at the back (lip stands 3 mm proud)
def ktop(y):
    return KZ + KHF + (KDB - KZ - KHF) * (y - KTF) / (KTB - KTF)
KALPHA = math.atan2(KDB - KZ - KHF, KTB - KTF)
kprof = [(ky0 + 0.004, KZ), (ky1 - 0.004, KZ), (ky1, KZ + 0.004), (ky1, KZ + KHB), (ky1 - KLIP + 0.0025, KZ + KHB),
         (KTB, KDB), (KTF, KZ + KHF), (ky0, KZ + KHF - 0.006), (ky0, KZ + 0.004)]
kb = prism_x('keyboard', kprof, KX - KW / 2, KX + KW / 2, M['granite'])
bevel(kb, 0.0025, 2, 30)

U, KG = 0.0190, 0.0004                  # key pitch, half gap between key bottoms
MAINX = KX - 23 * U / 2
NAVX = MAINX + 15.5 * U
NUMX = NAVX + 3.5 * U
WELL_Y0 = ky0 + 0.015
WM = 0.0022                             # well margin around the key bottoms
def ROWY(r):
    return WELL_Y0 + WM + (r + 0.5) * U + (0.5 * U if r >= 5 else 0)
L_, D_ = 'L', 'D'
def _k(w, kind, *lab): return (w, kind, lab)
ROWS = {
    5: [_k(1, D_, 'Esc'), (-1,)] + [_k(1, D_, 'F%d' % i) for i in range(1, 5)] + [(-.5,)] +
       [_k(1, D_, 'F%d' % i) for i in range(5, 9)] + [(-.5,)] + [_k(1, D_, 'F%d' % i) for i in range(9, 13)],
    4: [_k(1, L_, a, b) for a, b in (('~', '`'), ('!', '1'), ('@', '2'), ('#', '3'), ('$', '4'), ('%', '5'), ('^', '6'),
                                     ('&', '7'), ('*', '8'), ('(', '9'), (')', '0'), ('_', '-'), ('+', '='))] + [_k(2, D_, 'Backspace')],
    3: [_k(1.5, D_, 'Tab')] + [_k(1, L_, c) for c in 'QWERTYUIOP'] + [_k(1, L_, '{', '['), _k(1, L_, '}', ']'), _k(1.5, L_, '|', '\\')],
    2: [_k(1.75, D_, 'Caps\nLock')] + [_k(1, L_, c) for c in 'ASDFGHJKL'] + [_k(1, L_, ':', ';'), _k(1, L_, '"', "'"), _k(2.25, D_, 'Enter')],
    1: [_k(2.25, D_, 'Shift')] + [_k(1, L_, c) for c in 'ZXCVBNM'] + [_k(1, L_, '<', ','), _k(1, L_, '>', '.'), _k(1, L_, '?', '/'), _k(2.75, D_, 'Shift')],
    0: [_k(1.5, D_, 'Ctrl'), (-1,), _k(1.5, D_, 'Alt'), _k(7, L_), _k(1.5, D_, 'Alt'), (-1,), _k(1.5, D_, 'Ctrl')],
}
keys = []   # (x_left, y_centre, width_u, height_rows, kind, legend, row)
for r, lst in ROWS.items():
    xu = 0.0
    for it in lst:
        if len(it) == 1: xu += -it[0]; continue
        wu, kind, lab = it
        keys.append((MAINX + xu * U, ROWY(r), wu, 1, kind, lab, r)); xu += wu
NAV = {5: ['Print\nScreen', 'Scroll\nLock', 'Pause'], 4: ['Insert', 'Home', 'Page\nUp'], 3: ['Delete', 'End', 'Page\nDown'],
       1: [None, '#UP', None], 0: ['#LEFT', '#DOWN', '#RIGHT']}
for r, labs in NAV.items():
    for c, lab in enumerate(labs):
        if lab: keys.append((NAVX + c * U, ROWY(r), 1, 1, D_, (lab,), r))
NUM = {4: ['Num\nLock', '/', '*', '-'], 3: ['7', '8', '9'], 2: ['4', '5', '6'], 1: ['1', '2', '3']}
for r, labs in NUM.items():
    for c, lab in enumerate(labs):
        keys.append((NUMX + c * U, ROWY(r), 1, 1, L_ if (r < 4) else D_, (lab,), r))
keys.append((NUMX + 3 * U, (ROWY(3) + ROWY(2)) / 2, 1, 2, D_, ('+',), 2))
keys.append((NUMX + 3 * U, (ROWY(1) + ROWY(0)) / 2, 1, 2, D_, ('Enter',), 0))
keys.append((NUMX, ROWY(0), 2, 1, L_, ('0',), 0)); keys.append((NUMX + 2 * U, ROWY(0), 1, 1, L_, ('.',), 0))

# recessed wells, one per cluster (single boolean); row 0 keeps deck-level blanks either
# side of the Alt keys (Patterson photo)
def well(n, x0, x1, y0, y1):
    return quad_prism(n, [(x0, y0, ktop(y0) - 0.009), (x1, y0, ktop(y0) - 0.009), (x1, y1, ktop(y1) - 0.009), (x0, y1, ktop(y1) - 0.009),
                          (x0, y0, ktop(y0) + 0.01), (x1, y0, ktop(y0) + 0.01), (x1, y1, ktop(y1) + 0.01), (x0, y1, ktop(y1) + 0.01)], M['pdark'], TMP)
def rowspan(r0, r1): return ROWY(r0) - U / 2 - WM, ROWY(r1) + U / 2 + WM
wc = [well('c_w_main', MAINX - WM, MAINX + 15 * U + WM, ROWY(1) - U / 2 - 0.0005, ROWY(4) + U / 2 + WM)]
for a, b in ((0, 1.5), (2.5, 12.5), (13.5, 15)):
    wc.append(well('c_w_r0', MAINX + a * U - WM, MAINX + b * U + WM, *rowspan(0, 0)))
for a, b in ((0, 1), (2, 6), (6.5, 10.5), (11, 15)):          # Esc | F1-F4 | F5-F8 | F9-F12
    wc.append(well('c_w_f', MAINX + a * U - WM, MAINX + b * U + WM, *rowspan(5, 5)))
wc.append(well('c_w_navf', NAVX - WM, NAVX + 3 * U + WM, *rowspan(5, 5)))
wc.append(well('c_w_nav', NAVX - WM, NAVX + 3 * U + WM, *rowspan(3, 4)))
wc.append(well('c_w_arr0', NAVX - WM, NAVX + 3 * U + WM, *rowspan(0, 0)))
wc.append(well('c_w_arr1', NAVX + U - WM, NAVX + 2 * U + WM, ROWY(1) - U / 2 - 0.0005, ROWY(1) + U / 2 + WM))
wc.append(well('c_w_num', NUMX - WM, NUMX + 4 * U + WM, *rowspan(0, 4)))
cut_many(kb, wc, 'c_kwells', selfx=True)

# row-sculpted keycaps: per-row top height offset and top tilt (deg, + = rises to the back),
# cylindrical dish across the key; skirt tapers from an 18.2 mm base to a ~13 mm top.
ROWPROF = {5: (0.0016, 11.0), 4: (0.0010, 8.0), 3: (0.0004, 4.0), 2: (0.0, 1.0), 1: (0.0003, -3.0), 0: (0.0007, -6.0)}
KINS_S, KINS_F, KINS_B = 0.0026, 0.0032, 0.0016
DISH = 0.0006
def key_geom(xl, yc, wu, hr, row):
    dh, ang = ROWPROF[row]; tl = math.tan(math.radians(ang))
    x0, x1 = xl + KG, xl + wu * U - KG
    y0, y1 = yc - hr * U / 2 + KG, yc + hr * U / 2 - KG
    zb = ktop(yc) - 0.0035
    ztc = ktop(yc) + 0.0080 + dh
    tx0, tx1, ty0, ty1 = x0 + KINS_S, x1 - KINS_S, y0 + KINS_F, y1 - KINS_B
    tyc = (ty0 + ty1) / 2
    h = (U - 2 * KG - 2 * KINS_S) / 2
    def ztop_fn(x, y):
        d = max(0.0, min(x - tx0, tx1 - x))
        f = 1.0 - (1.0 - d / h) ** 2 if d < h else 1.0
        return ztc + tl * (y - tyc) - DISH * f
    xs = sorted(set([round(v, 7) for v in (tx0 + h / 2, tx0 + h, tx1 - h, tx1 - h / 2) if tx0 + 0.0012 < v < tx1 - 0.0012]))
    ct, cb = 0.0011, 0.0016
    fx_ = [tx0 + ct] + xs + [tx1 - ct]
    bx = lambda x: x0 + cb + (x - tx0 - ct) / (tx1 - tx0 - 2 * ct) * (x1 - x0 - 2 * cb)
    T = [(x, ty0) for x in fx_] + [(tx1, ty0 + ct), (tx1, ty1 - ct)] + [(x, ty1) for x in reversed(fx_)] + [(tx0, ty1 - ct), (tx0, ty0 + ct)]
    B = [(bx(x), y0) for x in fx_] + [(x1, y0 + cb), (x1, y1 - cb)] + [(bx(x), y1) for x in reversed(fx_)] + [(x0, y1 - cb), (x0, y0 + cb)]
    n = len(T); k = len(fx_)
    V = [(x, y, ztop_fn(x, y)) for x, y in T] + [(x, y, zb) for x, y in B]
    # T: front row 0..k-1, right side k, k+1, back row k+2..2k+1 (reversed), left side 2k+2, 2k+3
    F = [(i, i + 1, 2 * k - i, 2 * k + 1 - i) for i in range(k - 1)]              # dished top strips
    F.append((k - 1, k, k + 1, k + 2))                                            # right top cap
    F.append((n - 1, 0, 2 * k + 1, n - 2))                                        # left top cap
    F += [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)]             # skirt
    F.append(tuple(range(2 * n - 1, n - 1, -1)))                                  # base
    return V, F, ztop_fn, (tx0, tx1, ty0, ty1)

kV, kF, kMI, LEG = [], [], [], []
for (xl, yc, wu, hr, kind, lab, row) in keys:
    V, F, zf, tb = key_geom(xl, yc, wu, hr, row)
    b = len(kV); kV += V; kF += [tuple(b + i for i in f) for f in F]; kMI += [0 if kind == L_ else 1] * len(F)
    LEG.append((lab, zf, tb, wu))
kme = bpy.data.meshes.new('keyboard_keys'); kme.from_pydata(kV, [], kF)
kme.materials.append(M['keylt']); kme.materials.append(M['keydk'])
for p, mi in zip(kme.polygons, kMI): p.material_index = mi
_bk = bmesh.new(); _bk.from_mesh(kme); bmesh.ops.recalc_face_normals(_bk, faces=_bk.faces[:]); _bk.to_mesh(kme); _bk.free()
kk = bpy.data.objects.new('keyboard_keys', kme); COL.objects.link(kk)

# legends: built-in font fills conformed to each key's dished top (+0.1 mm proud, 0.2 mm
# embedded); arrows are drawn triangles.  Top-left placement as on the Patterson photo.
def arrow2d(cx, cy, s, d):
    pts = {'#UP': [(0, 1), (-0.8, -0.6), (0.8, -0.6)], '#DOWN': [(0, -1), (0.8, 0.6), (-0.8, 0.6)],
           '#LEFT': [(-1, 0), (0.6, -0.8), (0.6, 0.8)], '#RIGHT': [(1, 0), (-0.6, 0.8), (-0.6, -0.8)]}[d]
    return poly2d([(cx + u * s, cy + v * s) for u, v in pts])
# Sizes (round 3, user: lettering fills most of the cap top as on the Wegner / Indy photos):
# single letters / digits cap height ~0.6 of the 13 mm flat top; shifted pairs as large as two
# rows allow; words scaled to span the cap width (two lines where the real keys wrap).
def _tw(body, r):                                       # text width at size 1
    bx = shapes_bbox([txt(body, 1.0, 0.0, 0.0, res=r)]); return bx[2] - bx[0]
DESC = 0.21                                             # Bfont descender / size
legs = []
for i, (lab, zf, (tx0, tx1, ty0, ty1), wu) in enumerate(LEG):
    if not lab: continue
    sh, mgn = [], 0.0010
    aw, ah = tx1 - tx0 - 2 * mgn, ty1 - ty0 - 2 * mgn     # usable top area
    if len(lab) == 2:                                   # shifted symbol over the base symbol
        s_ = min((ah - 0.0005) / (2 * CAPH + 0.30), aw / max(_tw(lab[0], 2), _tw(lab[1], 2)))   # 0.15 descender room each
        sh += [txt(lab[0], s_, tx0 + mgn, ty1 - mgn - CAPH * s_, res=2), txt(lab[1], s_, tx0 + mgn, ty0 + mgn + 0.15 * s_, res=2)]
    elif lab[0].startswith('#'):
        sh.append(arrow2d((tx0 + tx1) / 2, (ty0 + ty1) / 2, 0.0040, lab[0]))
    elif len(lab[0]) == 1:
        s_ = min(0.60 * (tx1 - tx0) / CAPH, aw / _tw(lab[0], 3), (ah - DESC * 0.0115) / CAPH)
        sh.append(txt(lab[0], s_, tx0 + mgn, ty1 - mgn - CAPH * s_, res=3))     # res 3: big glyphs need smoother curves
    else:                                               # words (F-keys, modifiers, nav)
        lines = lab[0].split('\n'); n = len(lines)
        wmax = max(_tw(ln, 1) for ln in lines)
        if lab[0].startswith('F') and len(lab[0]) <= 3:
            wmax = _tw('F12', 1)                         # uniform F-key size
        s_ = min(0.0075, 0.92 * aw / wmax, ah / (CAPH + (n - 1) * 1.0 + DESC))
        for j, ln in enumerate(lines):
            sh.append(txt(ln, s_, tx0 + mgn, ty1 - mgn - CAPH * s_ - j * 1.0 * s_, res=1))
    fr = (lambda z_: (lambda u, v, d: (u, v, z_(u, v) + d)))(zf)
    legs.append(flat_decal('kleg%d' % i, sh, fr, 0.0001, -0.0004, M['legend'], col=TMP))   # deeper embed: big glyph chords over the dish
klg = join(legs, 'keyboard_legends'); DECALS.add('keyboard_legends')

# top strip (behind the F-row): LED window over the numpad + print at top left
ys_ = (ROWY(5) + U / 2 + WM + KTB) / 2           # strip centre line
FR_KS = slope_frame(ys_, ktop(ys_), KALPHA)
v0 = ktop(ys_)                                    # v = v0 + distance up the slope
win = flat_decal('kled_window', [rect2d(NUMX - 0.002, v0 - 0.0055, NUMX + 4 * U + 0.002, v0 + 0.0060)], FR_KS, 0.0004, -0.0002, M['pdark'], col=TMP)
ledp = []
for i, (lab, lx) in enumerate((('Num Lock', NUMX + 0.6 * U), ('Caps Lock', NUMX + 2.0 * U), ('Scroll Lock', NUMX + 3.4 * U))):
    ledp.append(flat_decal('kled%d' % i, [rect2d(lx - 0.0024, v0 - 0.0040, lx + 0.0024, v0 - 0.0018)], FR_KS, 0.0009, 0.0002, M['ledg'], col=TMP))
    ledp.append(flat_decal('kledl%d' % i, [txt(lab, 0.0017, lx, v0 + 0.0012, 'CENTER')], FR_KS, 0.00055, 0.0002, M['print'], col=TMP))
kl = join([ledp[k] for k in range(0, len(ledp), 2)], 'keyboard_leds')
kbad = [win] + [ledp[k] for k in range(1, len(ledp), 2)]
# cube + SiliconGraphics print (SVG), top left above Esc (Indy photo), screen printed
KCH = 0.0080
kbad.append(cube_logo('kb_cube', MAINX + KG + KCH * 0.45, v0, KCH, FR_KS, 0.00015, -0.0002, M['pdark'], col=TMP))
_kwh = 0.042 * (WORD_BB[3] - WORD_BB[1]) / (WORD_BB[2] - WORD_BB[0])
kbad.append(word_logo('kb_word', MAINX + KG + KCH * 0.9 + 0.0030, v0, _kwh, FR_KS, 0.00015, -0.0002, M['pdark'], col=TMP, res=2))
kbt = join(kbad, 'keyboard_badge'); DECALS.add('keyboard_badge')

# feet: 4 rubber pads; 2 folding tilt legs (folded) in underside recesses
kf, kcut = [], []
for sx in (-1, 1):
    kf.append(cyl_z('kpad', sx * (KW / 2 - 0.035), ky0 + 0.022, 0.0060, 0.0, KZ + 0.0004, M['rubber'], 16))
    kf.append(cyl_z('kpad', sx * (KW / 2 - 0.035), ky1 - 0.020, 0.0060, 0.0, KZ + 0.0004, M['rubber'], 16))
    lx = sx * (KW / 2 - 0.090)
    kcut.append(box('c_kleg', lx - 0.020, lx + 0.020, ky1 - 0.038, ky1 - 0.010, KZ - 0.002, KZ + 0.0035, M['pdark'], TMP))
    kf.append(box('kleg', lx - 0.018, lx + 0.018, ky1 - 0.036, ky1 - 0.012, KZ + 0.0006, KZ + 0.0030, M['granite']))
    pin = prism_x('kleg_pin', [(ky1 - 0.0145 + 0.0011 * math.cos(2 * math.pi * i / 8), KZ + 0.0019 + 0.0011 * math.sin(2 * math.pi * i / 8)) for i in range(8)],
                  lx - 0.0195, lx + 0.0195, M['steel'])
    kf.append(pin)
    kf.append(box('kleg_grip', lx - 0.012, lx + 0.012, ky1 - 0.036, ky1 - 0.033, KZ + 0.0002, KZ + 0.0030, M['granite']))
for sx, yy in ((-0.15, ky0 + 0.035), (0.0, ky0 + 0.035), (0.15, ky0 + 0.035), (-0.10, ky1 - 0.050), (0.0, ky1 - 0.050), (0.10, ky1 - 0.050)):
    kcut.append(cyl_z('c_kscrew', sx, yy, 0.0017, KZ - 0.002, KZ + 0.0035, M['pdark'], 12, TMP))     # case screw holes
cut_many(kb, kcut, 'c_klegs')
# underside product sticker (reads when the keyboard is flipped toward the user)
def FR_KB(cx, cy):
    return lambda u, v, d: (cx + u, cy - v, KZ - d)
_fb = FR_KB(0.0, KY + 0.012)
kf.append(flat_decal('klabel', [rect2d(-0.032, -0.018, 0.032, 0.018)], _fb, 0.0002, -0.0002, M['label'], col=TMP))
_kl = [txt('Model RT6856T', 0.0024, -0.027, 0.004), rect2d(-0.027, -0.0125, -0.006, -0.0105)]
_kl += [rect2d(-0.027, -0.0025 - 0.0035 * j, 0.010 - 0.006 * j, -0.0010 - 0.0035 * j) for j in range(2)]
_kl += [rect2d(0.012 + 0.0011 * j, -0.014, 0.012 + 0.0011 * j + 0.0005 * (1 + j % 2), -0.004) for j in range(16)]
kf.append(flat_decal('klabel_print', _kl, _fb, 0.0003, 0.0001, M['legend'], col=TMP))
_kw = 0.030 * (WORD_BB[3] - WORD_BB[1]) / (WORD_BB[2] - WORD_BB[0])
kf.append(word_logo('klabel_word', -0.027, 0.0115, _kw, _fb, 0.0003, 0.0001, M['legend'], col=TMP, res=2))
kfe = join(kf, 'keyboard_feet')
# cable strain relief (rear face, left: Indy photo)
KCX, KCZ = MAINX + 0.045, KZ + 0.013
kboot = cone_y('keyboard_cable_boot', KCX, KCZ, 0.0045, 0.0029, ky1 - 0.001, ky1 + 0.016, M['granite'], 16)
set_origin(kb, (KX, KY, 0.0)); parent(kb, root)
for o in (kk, klg, kl, kbt, kfe, kboot): parent(o, kb)

# ================================================================ MOUSE (SGI 3-button, PS/2 era)
# Lofted soap-bar shell (superellipse plan, palm hump behind centre, low button nose),
# three separate buttons with 1.2 mm gaps, seam groove between upper shell and base,
# underside with ball, twist-lock ring cover and four glide pads, cable boot at the nose.
# Sizes M3 estimate (100 x 60 x 34 mm).  Buttons point away from the user (+Y).
MX, MYc = 0.312, KY + 0.004
ML, MWd, MHt = 0.100, 0.060, 0.034
MZB = 0.0025                                   # underside plane (glide pads below)
MA, MBb = MWd / 2, ML / 2
def m_outline(th, s=1.0):
    c, sn = math.cos(th), math.sin(th)
    y = MBb * math.copysign(abs(sn) ** (2 / 2.6), sn)
    x = MA * math.copysign(abs(c) ** (2 / 2.6), c) * (1 - 0.07 * y / MBb)
    return MX + x * s, MYc + y * s
def m_htop(x, y):
    yn, xn = (y - MYc) / MBb, (x - MX) / MA
    return MHt * (1 - 0.32 * (yn + 0.22) ** 2) * (1 - 0.20 * xn * xn)
MRINGS = [(1.000, 0.00), (1.000, 0.15), (0.998, 0.35), (0.990, 0.52), (0.975, 0.66), (0.945, 0.78), (0.895, 0.87),
          (0.810, 0.930), (0.680, 0.970), (0.500, 0.990), (0.300, 0.998), (0.130, 1.0)]
NTH = 56
mV, mF = [], []
for s, t in MRINGS:
    for i in range(NTH):
        x, y = m_outline(2 * math.pi * i / NTH, s)
        mV.append((x, y, MZB + t * (m_htop(x, y) - MZB)))
apex = len(mV); mV.append((MX, MYc, m_htop(MX, MYc)))
for r in range(len(MRINGS) - 1):
    for i in range(NTH):
        a, b2 = r * NTH + i, r * NTH + (i + 1) % NTH
        mF.append((a, b2, b2 + NTH, a + NTH))
top0 = (len(MRINGS) - 1) * NTH
mF += [(top0 + i, top0 + (i + 1) % NTH, apex) for i in range(NTH)]
mF.append(tuple(range(NTH - 1, -1, -1)))
mouse = mk('mouse', mV, mF, M['granite'])
# seam groove (upper shell / base) at z = 9 mm: ring cutter hugging the wall
MSZ = 0.0090
sz_ = 0.996
gout = [m_outline(2 * math.pi * i / NTH, sz_ * 1.08) for i in range(NTH)]
gin = [m_outline(2 * math.pi * i / NTH, sz_ * (1 - 0.0007 / MA)) for i in range(NTH)]
gV = [(x, y, MSZ - 0.0004) for x, y in gout + gin] + [(x, y, MSZ + 0.0004) for x, y in gout + gin]
gF = []
for i in range(NTH):
    j = (i + 1) % NTH; o0, i0, o1, i1 = 0, NTH, 2 * NTH, 3 * NTH
    gF += [(o0 + i, o0 + j, o1 + j, o1 + i), (i0 + i, i1 + i, i1 + j, i0 + j), (o0 + i, i0 + i, i0 + j, o0 + j), (o1 + i, o1 + j, i1 + j, i1 + i)]
mcut = [mk('c_mseam', gV, gF, M['pdark'], TMP)]
# underside: ball pocket + ring-cover recess
MBX, MBY_ = MX, MYc - 0.008
mcut.append(cyl_z('c_mball', MBX, MBY_, 0.0118, -0.001, 0.023, M['black'], 24, TMP))
mcut.append(cyl_z('c_mring', MBX, MBY_, 0.0174, -0.001, MZB + 0.0007, M['pdark'], 32, TMP))
cut_many(mouse, mcut, 'c_mouse', selfx=True)
# buttons: shell copies intersected with button boxes; button zone removed from the shell
MBY0, MBZ0 = MYc + MBb - 0.040, 0.0135
mbtns = []
for nme, (bx0, bx1) in (('mouse_button_L', (MX - 0.05, MX - MA / 3 - 0.0006)), ('mouse_button_M', (MX - MA / 3 + 0.0006, MX + MA / 3 - 0.0006)),
                        ('mouse_button_R', (MX + MA / 3 + 0.0006, MX + 0.05))):
    b = bpy.data.objects.new(nme, mouse.data.copy()); COL.objects.link(b)
    cut(b, [box('c_' + nme, bx0, bx1, MBY0 + 0.0012, MYc + 0.07, MBZ0 + 0.0005, 0.06, M['granite'], TMP)], op='INTERSECT')
    mbtns.append(b)
cut(mouse, [box('c_mzone', MX - 0.05, MX + 0.05, MBY0, MYc + 0.07, MBZ0, 0.06, M['pdark'], TMP)])
# underside parts: ball, ring cover with grip tabs, glide pads, cable boot
mdet = []
bmb = bmesh.new(); bmesh.ops.create_uvsphere(bmb, u_segments=16, v_segments=10, radius=0.0110)
bmesh.ops.translate(bmb, verts=bmb.verts[:], vec=(MBX, MBY_, 0.0110))
bme = bpy.data.meshes.new('mball'); bmb.to_mesh(bme); bmb.free(); bme.materials.append(M['rubber'])
mball = bpy.data.objects.new('mball', bme); COL.objects.link(mball); mdet.append(mball)
mdet.append(tube_z('mring', MBX, MBY_, 0.0170, 0.0121, MZB - 0.0005, MZB + 0.0006, M['pdark'], 32))
for a in (0, 180):
    ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
    mdet.append(box('mring_tab', MBX + ca * 0.0145 - 0.0015, MBX + ca * 0.0145 + 0.0015, MBY_ + sa * 0.0145 - 0.0015, MBY_ + sa * 0.0145 + 0.0015,
                    MZB - 0.0009, MZB - 0.0003, M['pdark']))
for sx in (-1, 1):
    for sy in (-1, 1):
        cxp, cyp = MX + sx * 0.0160, MYc + sy * 0.0330
        mdet.append(box('mpad', cxp - 0.0045, cxp + 0.0045, cyp - 0.0020, cyp + 0.0020, 0.0, MZB + 0.0003, M['rubber']))
_fm = lambda u, v, d: (MX + u, MYc - 0.036 - v, MZB - d)          # underside sticker (behind the ball ring)
mdet.append(flat_decal('mlabel', [rect2d(-0.0095, -0.0040, 0.0095, 0.0040)], _fm, 0.0002, -0.0002, M['label'], col=TMP))
_ml = [rect2d(-0.008, -0.0008 - 0.0013 * j, 0.004 - 0.002 * j, -0.0003 - 0.0013 * j) for j in range(2)]
_mw = 0.016 * (WORD_BB[3] - WORD_BB[1]) / (WORD_BB[2] - WORD_BB[0])
mdet.append(flat_decal('mlabel_print', _ml, _fm, 0.0003, 0.0001, M['legend'], col=TMP))
mdet.append(word_logo('mlabel_word', -0.008, 0.0022, _mw, _fm, 0.0003, 0.0001, M['legend'], col=TMP, res=2))
mdet.append(cone_y('mboot', MX, MSZ + 0.0002, 0.0034, 0.0024, MYc + MBb - 0.004, MYc + MBb + 0.011, M['granite'], 12))
mdd = join(mdet, 'mouse_details')
set_origin(mouse, (MX, MYc, 0.0)); parent(mouse, root)
for b in mbtns: set_origin(b, (MX, MYc, 0.0)); parent(b, mouse)
parent(mdd, mouse)

# ================================================================ MONITOR PRINT (strip marks, rear label, bay legends)
# Control-strip icon / LED marks, the rear regulatory label (white sticker, fine print as
# built-in font + bars: SGI cube + wordmark SVGs) and the connector-bay legends (photo (5)).
FR_S = front_frame(SYF)
sp_sh = []
for i in range(8):                                   # LED mark + tiny icon above each of the 8 keys
    cx = (-0.0614 + i * 0.0115) * K_
    sp_sh += [rect2d(cx - 0.0036, HBZ - 0.0056, cx - 0.0016, HBZ - 0.0044),
              rectring2d(cx + 0.0003, HBZ - 0.0063, cx + 0.0035, HBZ - 0.0037, 0.0003)]
for cx in (0.0481 * K_, 0.0589 * K_):
    sp_sh.append(rect2d(cx - 0.0018, HBZ - 0.0055, cx + 0.0018, HBZ - 0.0045))
sp_sh += [rect2d(-0.0858 * K_, HBZ - 0.0055, -0.0825 * K_, HBZ - 0.0045), rect2d(0.0732 * K_, HBZ - 0.0056, 0.0813 * K_, HBZ - 0.0044)]
msp = flat_decal('monitor_strip_print', sp_sh, FR_S, 0.0001, -0.0001, M['printblk'])
parent(msp, body_m)

_k = RLEAN / (TT1 - HB); _c = 1 / math.sqrt(1 + _k * _k)
def rear_tilt_frame(off):
    """Decal frame on the leaning monitor rear face, read from behind: u -> -x, v -> z."""
    return lambda u, v, d: (-u, yrear(v) + (d + off) * _c, v - (d + off) * _k * _c)
FR_MR, FR_ML = rear_tilt_frame(0.0), rear_tilt_frame(0.0003)
LZ0, LZ1 = HB + 0.095, HB + 0.141            # label 0.45..0.63 of the rear face height from the top
L_ = KXS                                     # label x layout read at 0.406 W
mro = [flat_decal('mlab_plate', [rect2d(-0.070 * L_, LZ0, 0.068 * L_, LZ1)], FR_MR, 0.0003, -0.0002, M['label'], col=TMP)]
mro.append(cube_logo('mlab_cube', -0.0635 * L_, LZ1 - 0.0048, 0.0050, FR_ML, 0.00012, -0.0001, M['legend'], col=TMP))
_lw = 0.029 * (WORD_BB[3] - WORD_BB[1]) / (WORD_BB[2] - WORD_BB[0])
mro.append(word_logo('mlab_word', -0.0600 * L_, LZ1 - 0.0043, _lw, FR_ML, 0.00012, -0.0001, M['legend'], col=TMP, res=1))
lp = [txt('COLOR DISPLAY', 0.0021, -0.0665 * L_, LZ1 - 0.0130), txt('CM2198MSG', 0.0025, -0.0665 * L_, LZ1 - 0.0168),
      txt('P/N061-0003-001', 0.0021, -0.0200 * L_, LZ0 + 0.0150), rect2d(-0.0200 * L_, LZ1 - 0.0050, 0.0060 * L_, LZ1 - 0.0035),
      rect2d(0.0280 * L_, LZ0 + 0.0045, 0.0520 * L_, LZ0 + 0.0060)]
for j in range(5):                                   # left column: ratings / approvals as bars
    lp.append(rect2d(-0.0665 * L_, LZ1 - 0.0215 - j * 0.0036, (-0.0665 + (0.024 if j % 2 == 0 else 0.016)) * L_, LZ1 - 0.0203 - j * 0.0036))
for j in range(7):                                   # middle and right columns: fine print as bars
    lp.append(rect2d(-0.0200 * L_, LZ1 - 0.0087 - j * 0.0033, (0.0200 - (0.006 if j % 3 == 2 else 0.0)) * L_, LZ1 - 0.0079 - j * 0.0033))
    lp.append(rect2d(0.0280 * L_, LZ1 - 0.0052 - j * 0.0041, (0.0640 - (0.010 if j % 2 else 0.0)) * L_, LZ1 - 0.0043 - j * 0.0041))
lp += [rectring2d(-0.0218 * L_, LZ0 + 0.0020, 0.0230 * L_, LZ1 - 0.0015, 0.0003), rectring2d(0.0262 * L_, LZ0 + 0.0020, 0.0660 * L_, LZ1 - 0.0015, 0.0003)]
mro.append(flat_decal('mlab_print', lp, FR_ML, 0.00012, -0.0001, M['legend'], col=TMP))
FR_MB = rear_frame(MBY)                              # bay floor (vertical)
bp = [txt('SERIAL', 0.0026, -MSRX, HB + 0.0365, 'CENTER'),
      rectring2d(-M13X - 0.0034, HB + 0.0462, -M13X + 0.0034, HB + 0.0508, 0.0004), rect2d(-M13X - 0.0013, HB + 0.0448, -M13X + 0.0013, HB + 0.0456)]
mro.append(flat_decal('mbay_print', bp, FR_MB, 0.00012, -0.0001, M['printblk'], col=TMP))
mrp = join(mro, 'monitor_rear_print'); DECALS.add('monitor_rear_print')
parent(mrp, body_m)

# ================================================================ CABLES + PLUGS
# Captive PS/2 keyboard and mouse cables to the rear mini-DINs (bottom pair: keyboard
# fx(715), mouse fx(797); rear photo), routed round the case sides on the desk; 13W3 video
# cable monitor -> graphics board; power cords (case, monitor) as short stubs behind.
def catmull(pts, n=8):
    """Uniform Catmull-Rom through pts (ends duplicated), n samples per span."""
    P = [Vector(pts[0])] + [Vector(p) for p in pts] + [Vector(pts[-1])]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(n):
            t = k / n; t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P[-2])
    return out

def cable_tube(name, pts, r, m, bres=1, res=8):
    """Round tube along a Catmull-Rom path; the centreline is clamped to z >= r so the
    cable lies on the desk instead of dipping through it where the spline overshoots."""
    path = [Vector((p.x, p.y, max(p.z, r + 0.0001))) for p in catmull(pts, res)]
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.twist_mode = 'MINIMUM'
    sp = cu.splines.new('POLY'); sp.points.add(len(path) - 1)
    for pt, p in zip(sp.points, path):
        pt.co = (p.x, p.y, p.z, 1.0)
    cu.bevel_mode = 'ROUND'; cu.bevel_depth = r; cu.bevel_resolution = bres; cu.use_fill_caps = True
    o = bpy.data.objects.new(name, cu); SC.collection.objects.link(o)
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); me.transform(o.matrix_world)
    bpy.data.objects.remove(o, do_unlink=True); bpy.data.curves.remove(cu)
    _bc = bmesh.new(); _bc.from_mesh(me); bmesh.ops.remove_doubles(_bc, verts=_bc.verts[:], dist=1e-6); _bc.to_mesh(me); _bc.free()
    me.materials.clear(); me.materials.append(m)
    ob = bpy.data.objects.new(name, me); COL.objects.link(ob)
    return ob

def minidin_plug(n, cx, cz, y0, sgn=1):
    """PS/2 plug seated in a rear-panel mini-DIN: metal shell + overmould + boot (+Y)."""
    yy = lambda d: y0 + sgn * d
    return [cyl_y(n + '_shell', cx, cz, 0.0058, yy(-0.003), yy(0.0025), M['steel'], 16),
            cyl_y(n + '_mould', cx, cz, 0.0068, yy(0.002), yy(0.028), M['granite'], 16),
            cone_y(n + '_boot', cx, cz, 0.0050, 0.0028, yy(0.027), yy(0.040), M['granite'], 12)]

def w13_plug(n, cx, cz, y0, m_hood):
    """13W3 plug: D shell into the socket, hood, two knurled thumbscrews (+Y)."""
    out = [prism_y(n + '_shell', dsub_pts(cx, cz, 0.0372, 0.0337, 0.0074, False), y0 - 0.0085, y0 + 0.002, M['steel'])]
    h = hull(n + '_hood', [(cx + sx * a, y0 + y, cz + sz * b) for (a, b, y) in ((0.0255, 0.0085, 0.0015), (0.0255, 0.0085, 0.016), (0.012, 0.0062, 0.034))
                           for sx in (-1, 1) for sz in (-1, 1)], m_hood)
    bevel(h, 0.0012, 2, 30); out.append(h)
    for s in (-1, 1):
        out.append(cyl_y(n + '_screw', cx + s * 0.0235, cz, 0.0034, y0 + 0.0035, y0 + 0.018, M['black'], 12))
    return out

def iec_plug(n, cx, cz, y0, landscape=False):
    """IEC C13 connector seated in an inlet (+Y): core + body + boot."""
    w, h = (0.0270, 0.0200) if landscape else (0.0215, 0.0280)
    cw, ch = (0.0205, 0.0125) if landscape else (0.0137, 0.0192)
    out = [box(n + '_core', cx - cw / 2, cx + cw / 2, y0 - 0.009, y0 + 0.004, cz - ch / 2, cz + ch / 2, M['cableblk'])]
    b = box(n + '_body', cx - w / 2, cx + w / 2, y0 + 0.003, y0 + 0.030, cz - h / 2, cz + h / 2, M['cableblk'])
    bevel(b, 0.002, 2, 30); out.append(b)
    out.append(cone_y(n + '_boot', cx, cz, 0.0062, 0.0042, y0 + 0.029, y0 + 0.042, M['cableblk'], 12))
    return out

R_PS2 = 0.0022
KBX_P, MSX_P, DINZ = fx(715), fx(797), fz(362)
YP = YR + 0.040                                    # plug boot end (cable start) behind the panel
ck = [cable_tube('cable_keyboard_run', [
    (KCX, ky1 + 0.016, KCZ), (KCX - 0.004, ky1 + 0.034, R_PS2), (-0.205, -0.262, R_PS2), (-0.252, -0.236, R_PS2),
    (-0.262, -0.120, R_PS2), (-0.262, 0.140, R_PS2), (-0.250, 0.282, R_PS2), (-0.170, 0.302, R_PS2), (0.025, 0.300, R_PS2),
    (KBX_P - 0.002, 0.298, 0.012), (KBX_P, YP + 0.014, 0.050), (KBX_P, YP + 0.003, DINZ - 0.003), (KBX_P, YP - 0.001, DINZ)], R_PS2, M['granite'])]
ck += minidin_plug('kplug', KBX_P, DINZ, YR)
cable_k = join(ck, 'cable_keyboard')
cm_ = [cable_tube('cable_mouse_run', [
    (MX, MYc + MBb + 0.011, MSZ + 0.0002), (MX + 0.002, MYc + MBb + 0.030, R_PS2), (0.300, -0.262, R_PS2), (0.262, -0.222, R_PS2),
    (0.262, 0.120, R_PS2), (0.252, 0.300, R_PS2), (0.180, 0.338, R_PS2), (0.090, 0.345, R_PS2), (0.056, 0.334, 0.006),
    (MSX_P, 0.300, 0.045), (MSX_P, YP + 0.003, DINZ - 0.003), (MSX_P, YP - 0.001, DINZ)], R_PS2, M['granite'])]
cm_ += minidin_plug('mplug', MSX_P, DINZ, YR)
cable_m = join(cm_, 'cable_mouse')
# 13W3 video: monitor bay socket (M13X, M13Z, raised plate) -> graphics board 13W3 (fx(1465), r13)
W13X, W13Z = fx(1465), r13
cv = [cable_tube('cable_video_run', [
    (M13X, M13Y + 0.033, M13Z), (M13X - 0.003, M13Y + 0.072, M13Z - 0.012), (-0.098, 0.340, 0.185), (-0.112, 0.348, 0.115),
    (-0.118, 0.312, 0.086), (W13X, YR + 0.040, W13Z + 0.001), (W13X, YR + 0.033, W13Z)], 0.0040, M['cable'], 2)]
cv += w13_plug('vplug_m', M13X, M13Z, M13Y, M['granite'])
cv += w13_plug('vplug_c', W13X, W13Z, YR, M['granite'])
cable_v = join(cv, 'cable_video')
# power cords: case AC inlet and monitor AC inlet -> cut stubs on the desk behind
cp = [cable_tube('cable_power_run', [
    (acx, YR + 0.042, acz), (acx + 0.002, YR + 0.072, acz - 0.014), (acx + 0.008, 0.328, 0.017), (acx + 0.014, 0.345, 0.0085),
    (acx + 0.024, 0.385, 0.0035), (acx + 0.045, 0.470, 0.0035), (acx + 0.060, 0.560, 0.0035)], 0.0035, M['cableblk'], 1)]   # lies over the mouse cable
cp += iec_plug('pplug_c', acx, acz, YR + 0.0025)
cable_p = join(cp, 'cable_power')
cmp_ = [cable_tube('cable_monitor_power_run', [
    (MACX, MBY + 0.042, MACZ), (MACX + 0.006, MBY + 0.080, MACZ - 0.022), (0.165, 0.335, 0.150), (0.185, 0.358, 0.060),
    (0.198, 0.405, 0.0035), (0.210, 0.495, 0.0035), (0.220, 0.585, 0.0035)], 0.0035, M['cableblk'], 1)]
cmp_ += iec_plug('pplug_m', MACX, MACZ, MBY)
cable_mp = join(cmp_, 'cable_monitor_power')
for o in (cable_k, cable_m, cable_v, cable_p, cable_mp): parent(o, root)

# ================================================================ REAR LABELS + PORT ICONS
# Stickers (white plates) and printed port icons placed from the rear photo (rearL/rearR
# crops): system label (cube + SiliconGraphics + INDIGO2 SVGs + address), barcode and
# model/regulatory labels, blank plate; icons: serial 1/2, keyboard, mouse, NETWORK,
# SCSI, audio, AC rating.  Fine print = built-in font / thin bars (not logos).
FR_R = rear_frame(YR)
def U_(px): return -fx(px)                       # rear-frame u (reads left -> right from behind)
lab_objs, icon_sh = [], []
def plate(n, px0, px1, py0, py1, m=None, t=0.0003):
    x0, x1 = sorted((fx(px0), fx(px1))); z0, z1 = sorted((fz(py0), fz(py1)))
    return box(n, x0, x1, YR - 0.0002, YR + t, z0, z1, m or M['label'])
FR_L = rear_frame(YR + 0.0003)                  # on top of a sticker
# system label
lab_objs.append(plate('lab_sys', 680.8, 910.1, 420.7, 554.8))
lab_objs.append(cube_logo('lab_sys_cube', U_(737), fz(449), 0.0060, FR_L, 0.00012, -0.0001, M['legend'], col=TMP))
_lwh = (fx(758) - fx(868)) * (WORD_BB[3] - WORD_BB[1]) / (WORD_BB[2] - WORD_BB[0])
lab_objs.append(word_logo('lab_sys_word', U_(758), fz(449), _lwh, FR_L, 0.00012, -0.0001, M['legend'], col=TMP, res=2))
lab_objs.append(indigo_logo('lab_sys_indigo', U_(712.6), fz(487.8), fx(712.6) - fx(878), FR_L, 0.00012, -0.0001, M['legend'], col=TMP))
sysl = [txt(t_, 0.0021, U_(795.5), fz(py) - 0.0008, 'CENTER') for t_, py in (('Silicon Graphics Mfg. S.A.', 516), ('MADE IN SWITZERLAND', 540.7))]
sysl += [rect2d(U_(722), fz(530.2), U_(785), fz(527.4)), rect2d(U_(791), fz(530.2), U_(869), fz(527.4))]   # address line as bars
lab_objs.append(flat_decal('lab_sys_txt', sysl, FR_L, 0.00012, -0.0001, M['legend'], col=TMP))
# barcode sticker (bars + serial digits)
lab_objs.append(plate('lab_bar', 992.8, 1197, 186.0, 210.4))
bars, xb, k = [], U_(1000), 0
while xb < U_(1150):
    wbar = 0.00018 * (1 + (k * 7) % 3)
    bars.append(rect2d(xb, fz(200.5), xb + wbar, fz(189)))
    xb += wbar + 0.00022 * (1 + (k * 5) % 2); k += 1
bars.append(txt('0800690767FC', 0.0019, U_(1095), fz(208.5), 'CENTER'))
lab_objs.append(flat_decal('lab_bar_print', bars, FR_L, 0.00012, -0.0001, M['legend'], col=TMP))
# model / regulatory label
lab_objs.append(plate('lab_model', 1036.6, 1173.8, 214.0, 441.8))
mp = [txt('Model No: CMNB007Y75', 0.0019, U_(1105), fz(234), 'CENTER'), rect2d(U_(1040), fz(241.5), U_(1170), fz(240.5))]
for j, py in enumerate((262, 274, 286, 298, 310)):
    mp.append(rect2d(U_(1046), fz(py + 3), U_(1046) + (0.030 if j < 4 else 0.016), fz(py)))
mp += [txt('VCCI', 0.0020, U_(1080), fz(352), 'CENTER'), txt('CISPR 22', 0.0020, U_(1135), fz(352), 'CENTER'),
       ellring2d(U_(1080), fz(378), 0.0030, 0.0030, 0.0006, 16), ellring2d(U_(1135), fz(378), 0.0030, 0.0030, 0.0006, 16),
       rectring2d(U_(1085), fz(415), U_(1125), fz(392), 0.0005), rect2d(U_(1050), fz(437), U_(1160), fz(428))]
lab_objs.append(flat_decal('lab_model_print', mp, FR_L, 0.00012, -0.0001, M['legend'], col=TMP))
# blank cover plate between RJ45 and SCSI
lab_objs.append(plate('blank_plate', 1073, 1139, 491, 535, M['steel'], 0.0007))
# printed port icons on the steel panel
def circ_num(n_, px, py):
    return [ellring2d(U_(px), fz(py), 0.0024, 0.0024, 0.0004, 16), txt(n_, 0.0026, U_(px), fz(py) - 0.0009, 'CENTER')]
icon_sh += circ_num('2', 673.7, 225.3) + circ_num('1', 756.3, 225.3)
ku, kz = U_(675), fz(322.7)                       # keyboard icon: outline + key rows
icon_sh += [rectring2d(ku - 0.0040, kz - 0.0018, ku + 0.0040, kz + 0.0018, 0.0004)] + \
           [rect2d(ku - 0.0030, kz + s_ - 0.0002, ku + 0.0030, kz + s_ + 0.0002) for s_ in (-0.0007, 0.0, 0.0007)]
mu, mz = U_(758.4), fz(320.6)                     # mouse icon: body, button split, tail
icon_sh += [ellring2d(mu, mz, 0.0021, 0.0031, 0.0004, 16), rect2d(mu - 0.0017, mz + 0.0007, mu + 0.0017, mz + 0.0011),
            rect2d(mu - 0.0002, mz + 0.0011, mu + 0.0002, mz + 0.0027), rect2d(mu - 0.0002, mz + 0.0031, mu + 0.0002, mz + 0.0045)]
def net_icon(cx, cz, s=1.0):
    return [rect2d(cx - 0.0002 * s, cz - 0.0012 * s, cx + 0.0002 * s, cz + 0.0012 * s), rect2d(cx - 0.0014 * s, cz - 0.0002 * s, cx + 0.0014 * s, cz + 0.0002 * s),
            rect2d(cx - 0.0016 * s, cz - 0.0012 * s, cx - 0.0010 * s, cz - 0.0006 * s), rect2d(cx + 0.0010 * s, cz - 0.0012 * s, cx + 0.0016 * s, cz - 0.0006 * s)]
icon_sh += [txt('NETWORK', 0.0016, U_(866), fz(204) - 0.0006, 'CENTER')] + net_icon(U_(900), fz(203))
icon_sh += [txt('NETWORK', 0.0016, U_(1000), fz(469.5) - 0.0006, 'CENTER')] + net_icon(U_(1027), fz(468.5))
su, sz2 = U_(1322.7), fz(497)                    # SCSI diamond icon
dpo = [(su, sz2 + 0.0030), (su + 0.0030, sz2), (su, sz2 - 0.0030), (su - 0.0030, sz2)]
dpi = [(su, sz2 + 0.0022), (su + 0.0022, sz2), (su, sz2 - 0.0022), (su - 0.0022, sz2)]
icon_sh += [ring2d(dpo, dpi), rect2d(su - 0.0002, sz2 - 0.0012, su + 0.0016, sz2 + 0.0002)]
for k in range(5):                               # audio icons under the jacks
    au, az = U_(1565.7 + 49.2 * k), fz(546)
    if k == 0:                                   # microphone
        icon_sh += [ellring2d(au, az + 0.0008, 0.0009, 0.0013, 0.0004, 12), rect2d(au - 0.0002, az - 0.0016, au + 0.0002, az - 0.0005)]
    elif k == 3:                                 # headphones
        icon_sh += [arcband2d(au, az, 0.0014, 0.0018, 0, 180, 8), rect2d(au - 0.0019, az - 0.0012, au - 0.0011, az + 0.0002),
                    rect2d(au + 0.0011, az - 0.0012, au + 0.0019, az + 0.0002)]
    else:                                        # line in / out / digital: waves + arrow
        icon_sh += [arcband2d(au - 0.0004, az, 0.0007, 0.0010, -50, 50, 4), arcband2d(au - 0.0004, az, 0.0014, 0.0017, -50, 50, 4),
                    rect2d(au - 0.0022, az - 0.0002, au + 0.0010, az + 0.0002)]
pu, pz = U_(568), fz(535.7)                      # AC: plug pictogram + rating text
icon_sh += [rectring2d(pu - 0.0028, pz - 0.0012, pu - 0.0004, pz + 0.0012, 0.0003), rect2d(pu + 0.0002, pz - 0.0004, pu + 0.0026, pz + 0.0004)]
icon_sh += [txt(t_, 0.0017, U_(561), fz(py) - 0.0006, 'CENTER') for t_, py in (('100-120/200-240V~', 554.8), ('8/4 A', 566.8), ('50/60 Hz', 578))]
lab_objs.append(flat_decal('rear_icons_print', icon_sh, FR_R, 0.00012, -0.0001, M['printblk'], col=TMP))
rlab = join(lab_objs, 'rear_labels'); DECALS.add('rear_labels')
parent(rlab, rpanel)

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
    'frontpanel': camera('cam_frontpanel', (-0.22, -0.80, 0.20), (0.0, -0.235, 0.075), lens=42),
    'flapopen':   camera('cam_flapopen', (-0.10, -0.70, 0.26), (0.03, -0.235, 0.06), lens=40),
    'rear':  camera('cam_rear', (0, 3, 0.075), (0, 0, 0.075), ortho=0.50),
    'monitor': camera('cam_monitor', (0.92, 1.22, 0.86), (0.0, 0.03, 0.34), lens=50),
    'kbdmouse': camera('cam_kbdmouse', (0.30, -0.85, 0.36), (0.06, -0.39, 0.01), lens=40),
    # close-ups (round 2)
    'logo_emblem': camera('cam_logo_emblem', (-0.180, -1.0, Z0 + 0.104), (-0.180, 0, Z0 + 0.104), ortho=0.095),
    'logo_indigo': camera('cam_logo_indigo', (0.180, -1.0, Z0 + 0.104), (0.180, 0, Z0 + 0.104), ortho=0.13),
    'logo_monitor': camera('cam_logo_monitor', (0.0, -1.0, MCZ), (0.0, 0, MCZ), ortho=0.12),
    # monitor views (round 3, after the monitor photos)
    'mon_front':  camera('cam_mon_front', (0.0, -3.0, MZ + 0.205), (0.0, 0.0, MZ + 0.205), ortho=0.64),
    'mon_3q':     camera('cam_mon_3q', (-0.72, -1.12, MZ + 0.46), (0.0, MYF + 0.23, MZ + 0.20), lens=45),
    'mon_side':   camera('cam_mon_side', (3.0, MYF + 0.25, MZ + 0.205), (0.0, MYF + 0.25, MZ + 0.205), ortho=0.64),
    'mon_rear':   camera('cam_mon_rear', (0.0, 3.0, MZ + 0.205), (0.0, 0.0, MZ + 0.205), ortho=0.64),
    'mon_rear3q': camera('cam_mon_rear3q', (0.80, 1.10, MZ + 0.50), (0.0, MYF + 0.29, MZ + 0.18), lens=45),
    'mon_strip':  camera('cam_mon_strip', (0.0, -1.0, HBZ - 0.005), (0.0, 0.0, HBZ - 0.005), ortho=0.36),
    'mon_bay':    camera('cam_mon_bay', (0.0, 3.0, HB + 0.052), (0.0, 0.0, HB + 0.052), ortho=0.40),
    'mon_base':   camera('cam_mon_base', (0.46, BASE_Y - 0.22, MZ + 0.050), (0.0, BASE_Y - 0.01, MZ + 0.040), lens=35),
    'kbd_top':    camera('cam_kbd_top', (0.0, KY, 2.0), (0.0, KY, 0.0), ortho=0.50),
    'kbd_3q':     camera('cam_kbd_3q', (-0.26, KY - 0.36, 0.26), (-0.06, KY + 0.01, 0.02), lens=50),
    'kbd_close':  camera('cam_kbd_close', (-0.13, KY - 0.15, 0.13), (-0.13, KY + 0.012, 0.03), lens=50),
    'kbd_under':  camera('cam_kbd_under', (0.0, KY, -2.0), (0.0, KY, 0.0), ortho=0.50),
    'mouse_top':  camera('cam_mouse_top', (MX, MYc, 2.0), (MX, MYc, 0.0), ortho=0.14),
    'mouse_3q':   camera('cam_mouse_3q', (MX + 0.15, MYc - 0.17, 0.13), (MX, MYc + 0.004, 0.014), lens=55),
    'mouse_under': camera('cam_mouse_under', (MX, MYc, -2.0), (MX, MYc, 0.0), ortho=0.14),
    'rear_labels': camera('cam_rear_labels', (0.030, 3.0, Z0 + 0.062), (0.030, 0.0, Z0 + 0.062), ortho=0.20),
    'cables':     camera('cam_cables', (0.85, 0.95, 0.55), (0.0, 0.05, 0.06), lens=40),
}
UNDER = ('kbd_under', 'mouse_under')
# objects hidden per view (close-ups), name prefixes
HIDE = {'frontpanel': ('keyboard', 'mouse', 'cable'), 'flapopen': ('keyboard', 'mouse', 'cable'), 'rear': ('monitor', 'cable_video', 'cable_monitor'),
        'rear_labels': ('monitor', 'cable'), 'logo_emblem': ('cable',), 'logo_indigo': ('cable',),
        'mon_strip': ('keyboard', 'mouse', 'cable_keyboard', 'cable_mouse'), 'mon_base': ('keyboard', 'mouse', 'cable_keyboard', 'cable_mouse')}
fl = box('render_floor', -3, 3, -3, 3, -0.02, -0.001, M['floor'], RCOL)
def light(name, kind, loc, tgt, energy, size=1.0):
    ld = bpy.data.lights.new(name, kind); ld.energy = energy
    if kind == 'AREA': ld.size = size
    if kind == 'SUN': ld.angle = math.radians(8)
    o = bpy.data.objects.new(name, ld); RCOL.objects.link(o); look(o, loc, tgt)
light('key_sun', 'SUN', (-2, -3, 4), (0, 0, 0), 1.6)
light('fill_area', 'AREA', (2.5, -2.0, 1.5), (0, 0, 0.2), 110, 2.0)
light('rim_area', 'AREA', (0.5, 3, 2), (0, 0, 0.2), 70, 2.0)
light('under_area', 'AREA', (0.1, -0.5, -1.2), (0.1, -0.38, 0.0), 30, 1.5)
bpy.data.objects['under_area'].hide_render = True
w = SC.world or bpy.data.worlds.new('world'); SC.world = w
w.use_nodes = True
w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.55, 0.57, 0.6, 1)
w.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.35

bpy.data.collections.remove(TMP)
# smoothing: smooth faces + sharp edges by angle (glTF exporter splits normals there).
# Large boolean-cut flats use 20 deg so 3-segment bevels stay sharp and long boolean
# triangles do not pick up interpolated bevel normals (shading stripes on the lid).
HARD20 = ('case', 'bezel', 'rear_panel', 'stand_wedge_L', 'stand_wedge_R', 'keyboard', 'monitor_base', 'monitor_control_strip')
for o in COL.objects:
    if o.type == 'MESH':
        me = o.data
        if o.name != 'monitor_screen' and o.name not in DECALS: clean_mesh(o, planar=False)
        for p in me.polygons: p.use_smooth = True
        if o.name != 'monitor_screen':
            ang = 50 if o.name.startswith('mouse') or o.name == 'keyboard_keys' else (65 if o.name == 'rear_fan' or o.name.startswith('cable') else (20 if o.name in HARD20 else 35))
            me.set_sharp_from_angle(angle=math.radians(ang))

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

# ---- self-checks: draft names + parents kept, pivots, tri budget, mesh health, dims
DRAFT_PARENTS = {
    'case': NAME, 'bezel': 'case', 'logo_indigo2': 'bezel', 'power_button': 'case', 'reset': 'case',
    'bay_525': 'case', 'floppy_bay': 'case', 'system_disk_bay': 'case', 'floppy_bay_led': 'floppy_bay',
    'system_disk_bay_led': 'system_disk_bay', 'hex_grilles': 'case', 'badge_cube': 'case',
    'wordmark_siliconGraphics': 'case', 'stand': NAME, 'stand_wedge_L': 'stand', 'stand_wedge_R': 'stand',
    'monitor': NAME, 'monitor_base': 'monitor', 'monitor_swivel': 'monitor', 'monitor_body': 'monitor',
    'monitor_screen': 'monitor_body', 'monitor_power_button': 'monitor_body', 'monitor_led_power': 'monitor_body',
    'monitor_led_status': 'monitor_body', 'monitor_badge': 'monitor_body', 'keyboard': NAME,
    'keyboard_keys': 'keyboard', 'keyboard_leds': 'keyboard', 'mouse': NAME}
bad = [(n, p, (bpy.data.objects[n].parent.name if n in bpy.data.objects and bpy.data.objects[n].parent else None))
       for n, p in DRAFT_PARENTS.items() if n not in bpy.data.objects or not bpy.data.objects[n].parent or bpy.data.objects[n].parent.name != p]
print('CHECK names/parents:', 'OK' if not bad else bad)
bpy.context.view_layer.update()
bz = bpy.data.objects['bezel'].matrix_world.translation; mbp = bpy.data.objects['monitor_body'].matrix_world.translation
print('CHECK pivots: bezel hinge', [round(v, 4) for v in bz], 'monitor pivot', [round(v, 4) for v in mbp])
TRIS, HEALTH = {}, {}
for o in COL.objects:
    if o.type != 'MESH': continue
    TRIS[o.name] = sum(len(p.vertices) - 2 for p in o.data.polygons)
    bmc = bmesh.new(); bmc.from_mesh(o.data)
    nm = sum(1 for e in bmc.edges if not e.is_manifold)
    zf = sum(1 for f in bmc.faces if f.calc_area() < 1e-11)
    bmc.free()
    if nm or zf: HEALTH[o.name] = (nm, zf)
print('CHECK tris per object:', dict(sorted(TRIS.items(), key=lambda kv: -kv[1])))
print('CHECK tri total: %d (budget ~80000) %s' % (INFO['tris'], 'OK' if INFO['tris'] < 80000 else 'OVER'))
print('CHECK non-manifold edges / zero-area faces:', HEALTH or 'none')
def sub_dims(names):
    mn, mx = Vector((9, 9, 9)), Vector((-9, -9, -9))
    for n in names:
        o = bpy.data.objects[n]
        for c in o.bound_box:
            p = o.matrix_world @ Vector(c); mn = Vector(map(min, mn, p)); mx = Vector(map(max, mx, p))
    return [round(v, 4) for v in (mx - mn)]
mon_names = [o.name for o in COL.objects if o.type == 'MESH' and (o.name.startswith('monitor'))]
DIMS = {'case (brief 0.470 x 0.470 x 0.127)': obj_dims('case'),
        'monitor (21 in decision: ~0.50 W x 0.50 D x 0.42 H)': sub_dims(mon_names),
        'keyboard incl. keys (M3 0.468 x 0.172, ~0.04 with keys)': sub_dims(['keyboard', 'keyboard_keys', 'keyboard_feet']),
        'mouse incl. buttons (brief 0.102 L x 0.061 W x 0.036 H -> x,y,z = W,L,H)': sub_dims(['mouse', 'mouse_button_L', 'mouse_button_M', 'mouse_button_R'])}
print('CHECK dims (x, y, z m):', DIMS)

if '--save' in ARGS:
    bpy.context.preferences.filepaths.save_version = 0      # no .blend1 side copies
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
    out = os.path.join(ROOT, 'renders', 'final')
    os.makedirs(out, exist_ok=True)
    views = list(CAMS)
    if '--views' in ARGS:
        views = ARGS[ARGS.index('--views') + 1].split(',')
    bez = bpy.data.objects['bezel']
    for k in views:
        c = CAMS[k]
        hidden = [o for o in COL.objects if any(o.name.startswith(p) for p in HIDE.get(k, ()))]
        for o in hidden: o.hide_render = True
        if k == 'flapopen': bez.rotation_euler.x += math.radians(80)   # flap-open pose test
        if k in UNDER: fl.hide_render = True; bpy.data.objects['under_area'].hide_render = False
        SC.camera = c
        r.filepath = os.path.join(out, 'final_%s.png' % k)
        bpy.ops.render.render(write_still=True)
        if k == 'flapopen': bez.rotation_euler.x -= math.radians(80)
        if k in UNDER: fl.hide_render = False; bpy.data.objects['under_area'].hide_render = True
        for o in hidden: o.hide_render = False
    SC.camera = CAMS['3q']
    if '--save' in ARGS:
        bpy.ops.wm.save_mainfile()
