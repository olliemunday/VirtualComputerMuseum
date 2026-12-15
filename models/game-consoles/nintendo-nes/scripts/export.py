"""Bake the NES-001's procedural materials to PBR atlases and export a Draco + WebP GLB for 3d-web.

  blender -b <copy of NES-001_final.blend> --factory-startup -P scripts/export.py [-- [--skip-bake] [OUT.glb]]

Run it on a copy: the .blend is changed in memory only and never saved, so NES-001_final.blend stays as built.
Baked maps go to textures/: nes_<atlas>_basecolor.png (sRGB, prints and some AO included) and nes_<atlas>_orm.png
(R occlusion, G roughness, B metallic). --skip-bake rebuilds the atlas materials from those PNGs (the unwrap is
deterministic) and only exports. Default output: nintendo-nes.glb in a temp dir, copied to 3d-web/public/.
Run 3d-web/build.sh afterwards (the ?v= hash).

Orientation: the model is in metres, X width, front -Y, Z up, origin on the foot plane (X centred, Y within 1 mm of
the depth centre). export_yup=True gives glTF +Y up, front +Z, floor y = 0. That conversion is a -90 deg turn about
X, so node axes keep their meaning: the flap pivot still turns about its local X (-65 deg = open), buttons press
toward -Z. The port empties are re-seated with zero rotation, so in glTF their local +Z points out of the console.

Steps
  1. modifiers applied (bevels stay as geometry: about 31K tris, no decimation); hinge pins dropped (inside bores)
  2. faces no outside ray reaches are deleted (union of flap closed and flap at -65 deg); the flap, buttons and LED
     are not culled; print decals are not occluders
  3. port socket + pin block joined under each port empty; port 2 reuses port 1's mesh (instanced; the two
     draft sockets differ by under 0.1 mm, so port 2 moves by at most that)
  4. four atlases, one material each: upper 1024 (upper shell, band, grille, bay), lower 1024 (lower shell, panels,
     underside), flap 1024, small 512 (caps, sockets, jacks). Smart UV project + per-face texel weights, one pack.
     Base colour through Emission, roughness, metallic, AO (Cycles). No normal map: the only bump is a 0.45 mm noise
     at strength 0.035, below texel size. The print decals (wordmark, cap legends, numerals, rear/side legends,
     underside print) are baked selected-to-active onto the part under each one at 2x and composited by coverage,
     then the decal meshes are deleted.
  5. static parts merged into one `body` node; grille backing into `grille`; pull lip into `cartridge_flap`.
     Wired nodes are named by their computeum_part tag (survives three's sanitizeNodeName) and carry it as an extra.
  6. LED keeps its own untextured material `LED | status red` (emissive off; lit colour (1, 0.06, 0.03)).
"""
import bpy, bmesh, os, sys, math, random, shutil, tempfile
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

NAME = 'nintendo-nes'
HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.dirname(HERE)
TEX = os.path.join(MODEL, 'textures')
PUBLIC = os.path.normpath(os.path.join(MODEL, '..', '..', '..', '3d-web', 'public'))
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
SKIP_BAKE = '--skip-bake' in argv
argv = [a for a in argv if not a.startswith('--')]
TMP = tempfile.mkdtemp(prefix='nes-export-')
OUT = os.path.abspath(argv[0]) if argv else os.path.join(TMP, NAME + '.glb')
WEBP_QUALITY = 90
PFX = 'nes_'
AO_DISTANCE = 0.006      # metres
AO_IN_COLOR = 0.3        # share of the AO multiplied into base colour (three.js aoMap acts on indirect light only)
FLAP_OPEN = math.radians(-65)
INK_ROUGH = 0.75

scene = bpy.context.scene
O = bpy.data.objects
root = O['NES-001']
os.makedirs(TEX, exist_ok=True)


def log(*a):
    print('EXPORT', *a, flush=True)


def select_only(objs, active):
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = active


def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


def is_print(n):   # flat decal meshes 0.12 mm off their part: wordmark, legends, numerals, underside print
    return (n.endswith(' print') or '| print ' in n or n.endswith('| numeral')
            or ('| legend' in n and n != 'Rear I/O | legend strip'))


PRINTS = [o for o in O if o.type == 'MESH' and is_print(o.name)]
assert len(PRINTS) == 12, sorted(p.name for p in PRINTS)
FLAP_PARTS = ['Cartridge flap', 'Cartridge flap | pull lip']
MOVING = set(FLAP_PARTS) | {'Power button', 'Reset button', 'Status LED'}
pivot = O['Cartridge flap pivot']
log('prints', sorted(p.name for p in PRINTS))

# ---------------------------------------------------------------- 1. apply modifiers, drop hinge pins
dg = bpy.context.evaluated_depsgraph_get()
for o in [o for o in O if o.type == 'MESH']:
    if not o.modifiers:
        continue
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    old = o.data
    o.modifiers.clear()
    o.data = me
    me.name = o.name
    if old.users == 0:
        bpy.data.meshes.remove(old)
for n in ('Cartridge flap | hinge pin left', 'Cartridge flap | hinge pin right'):
    bpy.data.objects.remove(O[n], do_unlink=True)
bpy.context.view_layer.update()
start_tris = sum(tris(o) for o in O if o.type == 'MESH')
log('tris after modifiers', start_tris)

# ---------------------------------------------------------------- 2. delete faces no outside ray reaches
solids = [o for o in O if o.type == 'MESH' and o not in PRINTS]


def flap_desc(o):
    p = o
    while p:
        if p == pivot:
            return True
        p = p.parent
    return False


def make_bvh():
    bpy.context.view_layer.update()
    verts, polys = [], []
    for o in solids:
        mw, base = o.matrix_world, len(verts)
        verts += [mw @ v.co for v in o.data.vertices]
        polys += [[base + i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(verts, polys)


bvhs = [make_bvh()]
pivot.rotation_euler.x = FLAP_OPEN
bvhs.append(make_bvh())
pivot.rotation_euler.x = 0.0
bpy.context.view_layer.update()

rng = random.Random(7)
DIRS = [Vector((0, 0, 1))]
while len(DIRS) < 160:
    z = rng.random()
    r, a = math.sqrt(max(0.0, 1 - z * z)), rng.random() * 2 * math.pi
    DIRS.append(Vector((r * math.cos(a), r * math.sin(a), z)))
culled = 0
for o in solids:
    if o.name in MOVING:
        continue
    me = o.data
    me.calc_loop_triangles()
    mw, n3 = o.matrix_world, o.matrix_world.to_3x3()
    seen = set()
    for lt in me.loop_triangles:
        if lt.polygon_index in seen:
            continue
        a, b, c = (mw @ me.vertices[i].co for i in lt.vertices)
        n = (n3 @ lt.normal)
        if n.length < 1e-12:
            continue
        n.normalize()
        t = n.orthogonal().normalized()
        bt = n.cross(t)
        pts = [(a + b + c) / 3, (a * 4 + b + c) / 6, (a + b * 4 + c) / 6, (a + b + c * 4) / 6]
        while len(pts) < 12:
            u, v = rng.random(), rng.random()
            if u + v < 1:
                pts.append(a * u + b * v + c * (1 - u - v))
        if any(bvh.ray_cast(p + n * 2e-6, (t * d.x + bt * d.y + n * d.z).normalized(), 2.0)[0] is None
               for bvh in bvhs for p in pts for d in DIRS):
            seen.add(lt.polygon_index)
    hidden = [p.index for p in me.polygons if p.index not in seen]
    if hidden:
        k = sum(len(me.polygons[i].vertices) - 2 for i in hidden)
        culled += k
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in hidden], context='FACES_ONLY')
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
        bm.to_mesh(me)
        bm.free()
        me.update()
        log('culled', o.name, len(hidden), 'faces', k, 'tris')
empty_now = [o for o in solids if not o.data.polygons]
for o in empty_now:
    log('removed (fully hidden)', o.name)
    bpy.data.objects.remove(o, do_unlink=True)
log('culled total tris', culled)

# ---------------------------------------------------------------- 3. ports: zero empty rotation, join, instance
for k in (1, 2):
    e = O[f'Controller port {k}']
    kids = {c: c.matrix_world.copy() for c in e.children}
    e.rotation_euler = (0, 0, 0)
    bpy.context.view_layer.update()
    for c, m in kids.items():
        c.matrix_world = m
    bpy.context.view_layer.update()
    sock, pins = O[f'Controller port {k} | socket'], O[f'Controller port {k} | pin block']
    select_only([sock, pins], sock)
    bpy.ops.object.join()
    sock = bpy.context.view_layer.objects.active
    sock.data.transform(e.matrix_world.inverted() @ sock.matrix_world)
    sock.matrix_parent_inverse = Matrix.Identity(4)
    sock.matrix_basis = Matrix.Identity(4)
    sock.name = f'controller_port_{k}_socket'
    sock.data.name = sock.name
bpy.context.view_layer.update()
s1, s2 = O['controller_port_1_socket'], O['controller_port_2_socket']


def max_gap(a, b):   # largest distance from a vertex of a to the nearest vertex of b, and back
    from mathutils.kdtree import KDTree
    g = 0.0
    for x, y in ((a, b), (b, a)):
        kd = KDTree(len(y.vertices))
        for i, v in enumerate(y.vertices):
            kd.insert(v.co, i)
        kd.balance()
        g = max(g, max(kd.find(v.co)[2] for v in x.vertices))
    return g


gap = max_gap(s1.data, s2.data)
log('port meshes', len(s1.data.vertices), len(s2.data.vertices), len(s1.data.polygons), len(s2.data.polygons),
    f'max vertex gap {gap * 1000:.4f} mm')
SHARED_PORTS = (len(s1.data.vertices) == len(s2.data.vertices) and len(s1.data.polygons) == len(s2.data.polygons)
                and gap < 1.5e-4     # the two ports differ by < 0.1 mm (draft placement); invisible
                and [m.name for m in s1.data.materials] == [m.name for m in s2.data.materials])
if SHARED_PORTS:
    old = s2.data
    s2.data = s1.data
    bpy.data.meshes.remove(old)
log('port meshes instanced:', SHARED_PORTS)

# ---------------------------------------------------------------- 4. atlases
BAY = ['Cartridge bay | left wall', 'Cartridge bay | right wall', 'Cartridge bay | back wall',
       'Cartridge bay | roof liner', 'Cartridge bay | floor tray', 'Cartridge bay | connector slot']
UNDER = [o.name for o in O if o.name.startswith('Underside |') and o not in PRINTS]
FEET = [o.name for o in O if o.name.startswith('Foot |')]
REAR_SMALL = ['Rear I/O | AC adapter barrel', 'Rear I/O | AC adapter pin', 'Rear I/O | RF jack',
              'Rear I/O | channel switch', 'Rear I/O | channel switch rib 1', 'Rear I/O | channel switch rib 2',
              'Rear I/O | channel switch rib 3', 'Side A/V | audio jack collar', 'Side A/V | audio jack insert',
              'Side A/V | video jack collar', 'Side A/V | video jack insert']
ATLASES = {  # name -> (objects, size, material name)
    'upper': (['Upper shell', 'Upper shell | right shoulder', 'Charcoal band', 'Charcoal band | controller panel',
               'Charcoal band | number strip', 'Grille', 'Grille | dark backing', 'Cartridge bay | sill',
               'Shell seam | dark land'] + BAY, 1024, 'NES | upper'),
    'lower': (['Lower shell', 'Control panel', 'Rear I/O | panel', 'Rear I/O | legend strip', 'Side A/V | panel']
              + UNDER + FEET, 1024, 'NES | lower'),
    'flap': (FLAP_PARTS, 1024, 'NES | flap'),
    'small': (['Power button', 'Reset button', 'controller_port_1_socket'] + REAR_SMALL, 512, 'NES | small'),
}
for key, (names, S, _) in ATLASES.items():
    ATLASES[key] = ([n for n in names if n in O], S, _)
in_atlas = {n for v in ATLASES.values() for n in v[0]}
left_out = [o.name for o in O if o.type == 'MESH' and o not in PRINTS and o.name not in in_atlas
            and o.name not in ('Status LED', 'controller_port_2_socket')]
assert not left_out, left_out


def face_w(o, n, mat):
    """Texel weight for a face of o (n = world normal; front -Y, top +Z, bottom -Z)."""
    nm = o.name
    if 'bay liner' in mat or mat.startswith('Recess'):
        return 0.3
    if nm in BAY:
        return 0.35
    if nm == 'Charcoal band | number strip':
        return 4.5
    if nm == 'Rear I/O | legend strip':
        return 4.5
    if nm == 'Side A/V | panel':
        return 2.5
    if nm == 'Underside | rating label':
        return 1.6
    if nm in UNDER or nm in FEET:
        return 0.45
    if nm == 'Lower shell' and n.z < -0.9:
        return 0.35
    if nm in ('Power button', 'Reset button'):
        return 4.0 if n.y < -0.9 else 1.0
    if nm == 'Cartridge flap':
        return 1.6 if n.y < -0.9 else 1.0
    return 1.0


def weight_islands(o):
    me = o.data
    bm = bmesh.new()
    bm.from_mesh(me)
    uv = bm.loops.layers.uv.active
    bm.faces.ensure_lookup_table()
    par = list(range(len(bm.faces)))

    def find(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    for e in bm.edges:
        if len(e.link_faces) != 2:
            continue
        l1 = next(l for l in e.link_faces[0].loops if l.edge == e)
        l2 = next(l for l in e.link_faces[1].loops if l.edge == e)
        if l1.vert == l2.vert:
            same = ((l1[uv].uv - l2[uv].uv).length < 1e-7 and
                    (l1.link_loop_next[uv].uv - l2.link_loop_next[uv].uv).length < 1e-7)
        else:
            same = ((l1[uv].uv - l2.link_loop_next[uv].uv).length < 1e-7 and
                    (l1.link_loop_next[uv].uv - l2[uv].uv).length < 1e-7)
        if same:
            par[find(e.link_faces[0].index)] = find(e.link_faces[1].index)
    n3 = o.matrix_world.to_3x3()
    islands = {}
    for f in bm.faces:
        islands.setdefault(find(f.index), []).append(f)
    for faces in islands.values():
        w = max(face_w(o, (n3 @ f.normal).normalized(),
                       o.material_slots[f.material_index].material.name.split(':', 1)[1]) for f in faces)
        if abs(w - 1.0) < 1e-6:
            continue
        loops = [l for f in faces for l in f.loops]
        us = [l[uv].uv[0] for l in loops]
        vs = [l[uv].uv[1] for l in loops]
        cu, cv = (min(us) + max(us)) / 2, (min(vs) + max(vs)) / 2
        for l in loops:
            l[uv].uv = (cu + (l[uv].uv[0] - cu) * w, cv + (l[uv].uv[1] - cv) * w)
    bm.to_mesh(me)
    bm.free()
    me.update()


# bake setup
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
if scene.world is None:
    scene.world = bpy.data.worlds.new('World')
scene.world.light_settings.distance = AO_DISTANCE
bk = scene.render.bake
bk.target = 'IMAGE_TEXTURES'
bk.margin_type = 'EXTEND'

ng = bpy.data.node_groups.get('glTF Material Output')
if ng is None:
    try:
        from io_scene_gltf2.blender.com.material_helpers import create_settings_group
        ng = create_settings_group('glTF Material Output')
    except Exception:
        ng = bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
        ng.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')


def principled(nt):
    return next(n for n in nt.nodes if n.bl_idname == 'ShaderNodeBsdfPrincipled')


def output(nt):
    outs = [n for n in nt.nodes if n.bl_idname == 'ShaderNodeOutputMaterial']
    return next((n for n in outs if n.is_active_output), outs[0])


def emit(mats, channel):
    """Route a Principled input into Emission ('base'/'metal'), or restore the BSDF (None)."""
    for m in mats:
        nt = m.node_tree
        p, out = principled(nt), output(nt)
        if channel is None:
            nt.links.new(p.outputs[0], out.inputs['Surface'])
            continue
        e = nt.nodes.get('BAKE_EMIT') or nt.nodes.new('ShaderNodeEmission')
        e.name = 'BAKE_EMIT'
        e.inputs['Strength'].default_value = 1.0
        src = p.inputs['Base Color' if channel == 'base' else 'Metallic']
        for l in list(e.inputs['Color'].links):
            nt.links.remove(l)
        if src.is_linked:
            nt.links.new(src.links[0].from_socket, e.inputs['Color'])
        elif channel == 'base':
            e.inputs['Color'].default_value = src.default_value
        else:
            v = src.default_value
            e.inputs['Color'].default_value = (v, v, v, 1)
        nt.links.new(e.outputs[0], out.inputs['Surface'])


def target(mats, im):
    for m in mats:
        nt = m.node_tree
        t = nt.nodes.get('BAKE_TARGET') or nt.nodes.new('ShaderNodeTexImage')
        t.name = 'BAKE_TARGET'
        t.image = im
        for n in nt.nodes:
            n.select = False
        t.select = True
        nt.nodes.active = t


def new_img(name, size, colorspace, alpha=False):
    old = bpy.data.images.get(name)
    if old:
        bpy.data.images.remove(old)
    im = bpy.data.images.new(name, size, size, alpha=alpha)
    im.colorspace_settings.name = colorspace
    return im


def px(im):
    s = im.size[0]
    a = np.empty(s * s * 4, np.float32)
    im.pixels.foreach_get(a)
    return a.reshape(s, s, 4)


def bake(objs, kind, samples, margin, active=None, s2a=False):
    select_only(objs, active or objs[0])
    scene.cycles.samples = samples
    bk.margin = margin
    bk.use_selected_to_active = s2a
    bk.use_clear = not s2a
    if s2a:
        bk.use_cage = False
        bk.cage_extrusion = 0.00025
        bk.max_ray_distance = 0.0005
    bpy.ops.object.bake(type=kind)


def save(im, arr, fname):
    if arr is not None:
        im.pixels.foreach_set(arr.reshape(-1))
    im.filepath_raw = os.path.join(TEX, fname)
    im.file_format = 'PNG'
    im.save()


# which part each print sits on: nearest surface among the atlas parts
def nearest_part(pr):
    best = None
    cands = [O[n] for v in ATLASES.values() for n in v[0]]
    pts = [pr.matrix_world @ v.co for v in list(pr.data.vertices)[::max(1, len(pr.data.vertices) // 40)]]
    for c in cands:
        inv = c.matrix_world.inverted()
        d = 0.0
        for p in pts:
            ok, loc, nrm, _ = c.closest_point_on_mesh(inv @ p)
            d = max(d, ((c.matrix_world @ loc) - p).length if ok else 1.0)
        if best is None or d < best[0]:
            best = (d, c.name)
    return best


PRINT_ON = {}
for pr in PRINTS:
    d, part = nearest_part(pr)
    assert d < 0.0006, (pr.name, part, d)
    PRINT_ON.setdefault(part, []).append(pr)
    log('print', pr.name, 'on', part, f'{d * 1000:.2f} mm')
for pr in PRINTS:
    pr.hide_render = True

density = {}
for key, (names, S, mat_name) in ATLASES.items():
    objs = [O[n] for n in names]
    copies = {}
    for o in objs:
        for s in o.material_slots:
            if s.material.name not in copies:
                copies[s.material.name] = s.material.copy()
                copies[s.material.name].name = f'{key}:{s.material.name}'
            s.material = copies[s.material.name]
    mats = list(copies.values())
    sq = new_img(f'{PFX}{key}_square', S, 'Non-Color')
    target(mats, sq)                                   # square active image before unwrapping
    for o in objs:
        me = o.data
        while me.uv_layers:
            me.uv_layers.remove(me.uv_layers[0])
        me.uv_layers.new(name='UVMap')
    select_only(objs, objs[0])
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0, area_weight=0.0,
                             correct_aspect=False, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    for o in objs:
        weight_islands(o)
    select_only(objs, objs[0])
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method='FRACTION', margin=6.0 / S)
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.data.images.remove(sq)

    # texel density under each print (px per mm)
    for part, prs in PRINT_ON.items():
        if part not in names:
            continue
        o = O[part]
        mw = o.matrix_world
        lo = Vector((min(min((p.matrix_world @ v.co)[i] for v in p.data.vertices) for p in prs) for i in range(3)))
        hi = Vector((max(max((p.matrix_world @ v.co)[i] for v in p.data.vertices) for p in prs) for i in range(3)))
        uvl = o.data.uv_layers.active.data
        wa = ua = 0.0
        for pl in o.data.polygons:
            c = mw @ pl.center
            if all(lo[i] - 0.001 <= c[i] <= hi[i] + 0.001 for i in range(3)):
                wa += pl.area
                uvs = [uvl[li].uv for li in pl.loop_indices]
                ua += abs(sum(uvs[i].x * uvs[i - 1].y - uvs[i - 1].x * uvs[i].y for i in range(len(uvs)))) / 2
        if wa > 0:
            density[part] = math.sqrt(ua * S * S / wa) / 1000
            log('density', part, f'{density[part]:.2f} px/mm')

    fcol, form = f'{PFX}{key}_basecolor.png', f'{PFX}{key}_orm.png'
    if SKIP_BAKE:
        col = bpy.data.images.load(os.path.join(TEX, fcol))
        orm_im = bpy.data.images.load(os.path.join(TEX, form))
        orm_im.colorspace_settings.name = 'Non-Color'
    else:
        margin = 8 if S >= 1024 else 4
        col, met, rgh, aoi = (new_img(f'{PFX}{key}_{n}', S, cs) for n, cs in (
            ('basecolor', 'sRGB'), ('metal_tmp', 'Non-Color'), ('rough_tmp', 'Non-Color'), ('ao_tmp', 'Non-Color')))
        emit(mats, 'base'); target(mats, col); bake(objs, 'EMIT', 4, margin); log(key, 'base colour')
        emit(mats, 'metal'); target(mats, met); bake(objs, 'EMIT', 1, margin); log(key, 'metallic')
        emit(mats, None)
        target(mats, rgh); bake(objs, 'ROUGHNESS', 4, margin); log(key, 'roughness')
        hide_for_ao = [] if key == 'flap' else [O[n] for n in FLAP_PARTS]   # bay is seen with the flap open
        for o in hide_for_ao:
            o.hide_render = True
        target(mats, aoi); bake(objs, 'AO', 96, margin); log(key, 'occlusion')
        for o in hide_for_ao:
            o.hide_render = False
        c = px(col)
        rg = px(rgh)[:, :, 0]
        # prints: selected-to-active from the decals onto the part under them, at 2x, misses left transparent
        tgt_parts = [n for n in names if n in PRINT_ON]
        if tgt_parts:
            pim = new_img(f'{PFX}{key}_print_tmp', 2 * S, 'sRGB', alpha=True)
            pim.pixels.foreach_set(np.zeros(4 * S * S * 4, np.float32))
            for pr in PRINTS:
                pr.hide_render = False
            for part in tgt_parts:
                srcs = PRINT_ON[part]
                for pr in srcs:   # emission = ink colour
                    emit([s.material for s in pr.material_slots], 'base')
                emit(mats, 'base')
                target(mats, pim)
                bake(srcs + [O[part]], 'EMIT', 1, 0, active=O[part], s2a=True)
                for pr in srcs:
                    emit([s.material for s in pr.material_slots], None)
                log(key, 'print bake on', part, [p.name for p in srcs])
            emit(mats, None)
            for pr in PRINTS:
                pr.hide_render = True
            p2 = px(pim)
            pr_ = p2.reshape(S, 2, S, 2, 4).mean(axis=(1, 3))
            a = pr_[:, :, 3:4]
            log(key, 'print coverage px', int((a > 0.5).sum()))
            c[:, :, :3] = c[:, :, :3] * (1 - a) + pr_[:, :, :3]
            rg = rg * (1 - a[:, :, 0]) + INK_ROUGH * a[:, :, 0]
            bpy.data.images.remove(pim)
        ao = px(aoi)[:, :, 0]
        c[:, :, :3] *= (1.0 - AO_IN_COLOR * (1.0 - ao))[:, :, None]
        c[:, :, 3] = 1.0
        orm = np.ones((S, S, 4), np.float32)
        orm[:, :, 0], orm[:, :, 1], orm[:, :, 2] = ao, rg, px(met)[:, :, 0]
        orm_im = new_img(f'{PFX}{key}_orm', S, 'Non-Color')
        save(col, c, fcol)
        save(orm_im, orm, form)
        for im in (met, rgh, aoi):
            bpy.data.images.remove(im)
        log(key, 'saved', fcol, form, S)

    am = bpy.data.materials.new(mat_name)
    am.use_nodes = True
    nt = am.node_tree
    p = principled(nt)
    tcol, torm = nt.nodes.new('ShaderNodeTexImage'), nt.nodes.new('ShaderNodeTexImage')
    tcol.image, torm.image = col, orm_im
    sep = nt.nodes.new('ShaderNodeSeparateColor')
    gl = nt.nodes.new('ShaderNodeGroup')
    gl.node_tree = ng
    L = nt.links.new
    L(tcol.outputs['Color'], p.inputs['Base Color'])
    L(torm.outputs['Color'], sep.inputs['Color'])
    L(sep.outputs[0], gl.inputs['Occlusion'])
    L(sep.outputs[1], p.inputs['Roughness'])
    L(sep.outputs[2], p.inputs['Metallic'])
    p.inputs['IOR'].default_value = 1.5
    am.use_backface_culling = True     # glTF doubleSided false: culled holes only face hidden space
    for o in objs:
        me = o.data
        me.materials.clear()
        me.materials.append(am)
        me.polygons.foreach_set('material_index', np.zeros(len(me.polygons), np.int32))
        me.update()

# ---------------------------------------------------------------- 5. drop decals, merge, rename
for pr in PRINTS:
    bpy.data.objects.remove(pr, do_unlink=True)


def join(names, into, new_name):
    objs = [O[n] for n in names if n in O]
    select_only(objs, O[into])
    if len(objs) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = new_name
    o.data.name = new_name
    return o


join(FLAP_PARTS, 'Cartridge flap', 'cartridge_flap')
join(['Grille', 'Grille | dark backing'], 'Grille', 'grille')
O['Cartridge bay | floor tray'].name = 'cartridge_tray'
O['Cartridge bay | connector slot'].name = 'cartridge_connector'
O['Power button'].name = 'power_button'
O['Reset button'].name = 'reset_button'
O['Status LED'].name = 'status_led'
pivot.name = 'cartridge_flap_pivot'
O['Controller port 1'].name = 'controller_port_1'
O['Controller port 2'].name = 'controller_port_2'
KEEP = {'NES-001', 'cartridge_flap_pivot', 'cartridge_flap', 'grille', 'cartridge_tray', 'cartridge_connector',
        'power_button', 'reset_button', 'status_led', 'controller_port_1', 'controller_port_2',
        'controller_port_1_socket', 'controller_port_2_socket'}
static = [o.name for o in O if o.type == 'MESH' and o.name not in KEEP]
body = join(static, 'Upper shell', 'body')
for o in [o for o in O if o.parent is None and o != root]:
    log('stray root object (not exported):', o.name, o.type)
for o in O:     # every exported node parented directly or indirectly under NES-001; matrices kept
    if o.type == 'MESH' and o.parent is None:
        mw = o.matrix_world.copy()
        o.parent = root
        o.matrix_world = mw
for o in list(O):
    for k in list(o.keys()):
        del o[k]
PART = {'NES-001': 'root', 'body': 'body', 'grille': 'grille', 'cartridge_tray': 'cartridge_tray',
        'cartridge_connector': 'cartridge_connector', 'power_button': 'power_button', 'reset_button': 'reset_button',
        'status_led': 'status_led', 'cartridge_flap_pivot': 'cartridge_flap_pivot', 'cartridge_flap': 'cartridge_flap',
        'controller_port_1': 'controller_port_1', 'controller_port_2': 'controller_port_2'}
for n, v in PART.items():
    O[n]['computeum_part'] = v
for me in bpy.data.meshes:
    for k in list(me.keys()):
        del me[k]

# LED: plain material, emissive colour kept for reference (strength 0 = off)
led = O['status_led'].data.materials[0]
assert led.name == 'LED | status red'
led.use_backface_culling = True

# ---------------------------------------------------------------- 6. export
tree = [root] + list(root.children_recursive)
select_only(tree, root)
bpy.ops.export_scene.gltf(
    filepath=OUT, export_format='GLB', use_selection=True, export_apply=True,
    export_yup=True, export_extras=True, export_cameras=False, export_lights=False,
    export_materials='EXPORT', export_image_format='WEBP', export_image_quality=WEBP_QUALITY,
    export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
    export_draco_position_quantization=16, export_draco_normal_quantization=10,
    export_draco_texcoord_quantization=14)

meshes = [o for o in tree if o.type == 'MESH']
uniq = {o.data.name: o for o in meshes}
total = sum(tris(o) for o in uniq.values())
drawn = sum(tris(o) for o in meshes)
mats = sorted({s.material.name for o in meshes for s in o.material_slots if s.material})
log('EXPORTED', OUT, os.path.getsize(OUT) // 1024, 'KB', 'tris unique', total, 'drawn', drawn,
    'start', start_tris, 'materials', mats)
for o in tree:
    log('NODE', o.name, o.type, 'parent', o.parent.name if o.parent else None,
        tris(o) if o.type == 'MESH' else '', [s.material.name for s in o.material_slots] if o.type == 'MESH' else '')
for k, v in density.items():
    log('DENSITY', k, f'{v:.2f} px/mm')
if not argv and os.path.isdir(PUBLIC):
    shutil.copy2(OUT, os.path.join(PUBLIC, NAME + '.glb'))
    log('COPIED', os.path.join(PUBLIC, NAME + '.glb'))
