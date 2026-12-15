# TRS-80 Model I: prep the model for wiring (run once on radioshack-trs-80.optimised.blend).
#   blender -b radioshack-trs-80.optimised.blend --python trs80_wiring_prep.py [-- --save]
#
# 1. Screen: the old 'Display' was an exact copy of the glass (ECRAN) and z-fought with it. ECRAN becomes the
#    glass mesh 'CRT Glass' (the monitor empty it was named after becomes 'monitor'); a new single-sided
#    'Display' is made from the glass's inner surface, set 0.04 units (~1 mm) behind it, facing the viewer (-Y).
# 2. Keys: 'touches' (one mesh) is split into one object per key, key_<name>, origin at the key's centre,
#    under 'clavier'. 'espace' becomes key_space.
# 3. The PSU's mains lead (both zip-cord halves, plug and prongs) is removed.
# 4. 'trs80_power_button' is added on the printed POWER/ON circle on the keyboard's rear port plate.
import bpy, bmesh, sys
from mathutils import Vector, Matrix

SAVE = '--save' in sys.argv
D = bpy.data
if any(o.name.startswith('key_') for o in D.objects):
    raise SystemExit('already run: key_* objects exist')

def islands(bm):
    bm.verts.ensure_lookup_table()
    seen, res = set(), []
    for v in bm.verts:
        if v.index in seen:
            continue
        st, comp = [v], []
        seen.add(v.index)
        while st:
            x = st.pop(); comp.append(x)
            for e in x.link_edges:
                y = e.other_vert(x)
                if y.index not in seen:
                    seen.add(y.index); st.append(y)
        res.append(comp)
    return res

def set_origin_to_bounds(o):
    me = o.data
    lo = Vector([min(v.co[i] for v in me.vertices) for i in range(3)])
    hi = Vector([max(v.co[i] for v in me.vertices) for i in range(3)])
    c = (lo + hi) / 2
    me.transform(Matrix.Translation(-c))
    o.matrix_basis = o.matrix_basis @ Matrix.Translation(c)   # basis, not world: world is stale on new objects

report = {}

# ---- 1. glass + display -------------------------------------------------------------------------------
mon = D.objects['CRT Glass']            # the monitor's empty
mon.name = 'monitor'
glass = D.objects['ECRAN']
glass.name = 'CRT Glass'
old = D.objects.get('Display')
disp_mat = D.materials.get('Display')
if old:
    om = old.data
    D.objects.remove(old);
    if om.users == 0: D.meshes.remove(om)

mw = glass.matrix_world
bm = bmesh.new(); bm.from_mesh(glass.data)
isl = islands(bm)
def wy(comp): return [(mw @ v.co).y for v in comp]
big = sorted(isl, key=len, reverse=True)[:2]
# inner surface: the big island whose nearest point to the viewer (min y) is furthest back
inner = max(big, key=lambda c: min(wy(c)))
keep = set(v.index for v in inner)
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.index not in keep], context='VERTS')
# move 0.04 world units back (+Y), in the glass's local space
off_local = mw.inverted().to_3x3() @ Vector((0, 0.04, 0))
for v in bm.verts:
    v.co += off_local
bm.normal_update()
n3 = mw.to_3x3()
avg_y = sum((n3 @ f.normal).normalized().y for f in bm.faces) / len(bm.faces)
if avg_y > 0:
    bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
dme = D.meshes.new('Display')
bm.to_mesh(dme); bm.free()
dme.materials.clear(); dme.materials.append(disp_mat)
for p in dme.polygons: p.material_index = 0
# planar UVs over the face (u: world +x, v: world +z)
uv = dme.uv_layers[0] if dme.uv_layers else dme.uv_layers.new(name='UVMap')
ws = [mw @ v.co for v in dme.vertices]
x0, x1 = min(p.x for p in ws), max(p.x for p in ws)
z0, z1 = min(p.z for p in ws), max(p.z for p in ws)
for loop in dme.loops:
    p = ws[loop.vertex_index]
    uv.data[loop.index].uv = ((p.x - x0) / (x1 - x0), (p.z - z0) / (z1 - z0))
disp = D.objects.new('Display', dme)
for c in glass.users_collection: c.objects.link(disp)
disp.parent = glass.parent
disp.matrix_parent_inverse = glass.matrix_parent_inverse.copy()
disp.matrix_basis = glass.matrix_basis.copy()
report['display'] = dict(faces=len(dme.polygons), avg_normal_y_before=round(avg_y, 3),
                         y=[round(min(p.y for p in ws), 3), round(max(p.y for p in ws), 3)])

# ---- 2. keys -------------------------------------------------------------------------------------------
ROWS = [  # (body centre y, names left to right) - main block x < 4.5
    (4.97, ['1', '2', '3', '4', '5', '6', '7', '8', '9', '0', 'colon', 'minus', 'break']),
    (4.17, ['arrow_up', 'q', 'w', 'e', 'r', 't', 'y', 'u', 'i', 'o', 'p', 'at', 'arrow_left', 'arrow_right']),
    (3.38, ['arrow_down', 'a', 's', 'd', 'f', 'g', 'h', 'j', 'k', 'l', 'semicolon', 'return', 'clear']),
    (2.58, ['shift_left', 'z', 'x', 'c', 'v', 'b', 'n', 'm', 'comma', 'period', 'slash', 'shift_right']),
]
KEYPAD = [(4.57, ['num_7', 'num_8', 'num_9']), (3.76, ['num_4', 'num_5', 'num_6']),
          (2.95, ['num_1', 'num_2', 'num_3']), (2.13, ['num_0', 'num_decimal', 'num_enter'])]

src = D.objects['touches']
smw = src.matrix_world
bm = bmesh.new(); bm.from_mesh(src.data)
isl = islands(bm)
def wbox(comp):
    ps = [smw @ v.co for v in comp]
    return (Vector([min(p[i] for p in ps) for i in range(3)]), Vector([max(p[i] for p in ps) for i in range(3)]))
bodies = [c for c in isl if len(c) > 300]
small = [c for c in isl if len(c) <= 300]
groups = []
for b in bodies:
    lo, hi = wbox(b)
    groups.append(dict(lo=lo, hi=hi, c=(lo + hi) / 2, verts=set(v.index for v in b)))
for s in small:
    lo, hi = wbox(s); c = (lo + hi) / 2
    hit = [g for g in groups if g['lo'].x <= c.x <= g['hi'].x and g['lo'].y <= c.y <= g['hi'].y]
    assert len(hit) == 1, ('cap not matched', c, len(hit))
    hit[0]['verts'] |= set(v.index for v in s)
assert len(groups) == 64, len(groups)
def name_for(g):
    x, y = g['c'].x, g['c'].y
    table = ROWS if x < 4.5 else KEYPAD
    row = min(table, key=lambda r: abs(r[0] - y))
    assert abs(row[0] - y) < 0.2, (x, y)
    same = sorted((h for h in groups if (h['c'].x < 4.5) == (x < 4.5) and abs(h['c'].y - row[0]) < 0.2),
                  key=lambda h: h['c'].x)
    assert len(same) == len(row[1]), (row[0], len(same))
    return row[1][same.index(g)]
names = [name_for(g) for g in groups]
assert len(set(names)) == 64
bm.free()
made = []
for g, nm in zip(groups, names):
    b2 = bmesh.new(); b2.from_mesh(src.data); b2.verts.ensure_lookup_table()
    bmesh.ops.delete(b2, geom=[v for v in b2.verts if v.index not in g['verts']], context='VERTS')
    me = D.meshes.new('key_' + nm)
    b2.to_mesh(me); b2.free()
    for m in src.data.materials: me.materials.append(m)
    o = D.objects.new('key_' + nm, me)
    for c in src.users_collection: c.objects.link(o)
    o.parent = src.parent
    o.matrix_parent_inverse = src.matrix_parent_inverse.copy()
    o.matrix_basis = src.matrix_basis.copy()
    set_origin_to_bounds(o)
    made.append(o.name)
sm = src.data
D.objects.remove(src)
if sm.users == 0: D.meshes.remove(sm)
sp = D.objects['espace']
sp.name = 'key_space'; sp.data.name = 'key_space'
set_origin_to_bounds(sp)
report['keys'] = len(made) + 1

# ---- 3. mains lead -------------------------------------------------------------------------------------
lead = ['CABLE_ALIM1', 'CABLE_ALIM_2', 'PRISE', 'PATTE1', 'PATTE2']
for n in lead:
    o = D.objects[n]; me = o.data
    D.objects.remove(o)
    if me.users == 0: D.meshes.remove(me)
report['removed'] = lead

# ---- 4. power button -----------------------------------------------------------------------------------
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
# Ray from behind the keyboard on to the printed ON circle (found from a rear render), straight at the plate.
hit, loc, nor, _, hobj, _ = bpy.context.scene.ray_cast(dg, Vector((4.84, 10.0, -0.19)), Vector((0, -1, 0)))
assert hit, 'power button ray missed'
report['button_hit'] = dict(obj=hobj.name, loc=[round(a, 3) for a in loc], nor=[round(a, 3) for a in nor])
R, H, SINK, BEV = 0.14, 0.13, 0.02, 0.025
bm = bmesh.new()
geom = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=32, radius1=R, radius2=R, depth=H)
bmesh.ops.translate(bm, verts=bm.verts, vec=Vector((0, 0, H / 2 - SINK)))   # base at z=-SINK, top at H-SINK
top = [e for e in bm.edges if all(abs(v.co.z - (H - SINK)) < 1e-5 for v in e.verts)]
bmesh.ops.bevel(bm, geom=top, offset=BEV, segments=3, profile=0.5, affect='EDGES')
me = D.meshes.new('trs80_power_button')
bm.to_mesh(me); bm.free()
for p in me.polygons: p.use_smooth = True
me.materials.append(D.materials['Mat.006'])
btn = D.objects.new('trs80_power_button', me)
kb = D.objects['clavier']
for c in kb.users_collection or [bpy.context.scene.collection]: c.objects.link(btn)
z = Vector(nor).normalized()
rot = z.to_track_quat('Z', 'Y' if abs(z.z) > 0.9 else 'X').to_matrix().to_4x4()
btn.matrix_world = Matrix.Translation(loc) @ rot
btn.parent = kb
btn.matrix_parent_inverse = kb.matrix_world.inverted()
print('PREP', report)
if SAVE:
    bpy.ops.wm.save_mainfile()
    print('PREP saved', bpy.data.filepath)
