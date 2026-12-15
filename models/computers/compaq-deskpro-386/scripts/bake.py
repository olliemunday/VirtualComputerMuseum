"""Bake the procedural source materials to texture atlases and export a GLB.

Run headless:  blender -b compaq-deskpro-386.blend -P scripts/bake.py -- [size]
Produces textures/deskpro386_{front,body,monitor,keyboard,mouse}_{basecolor,normal,orm}.png,
a baked 'DP386_Export' collection in the .blend and compaq-deskpro-386.glb.

Each source part carries ob['atlas'] ('Front', 'Body', 'Monitor', 'Keyboard', 'Mouse', or a
decal sheet: 'Decal', 'MonitorDecal', 'KeyboardDecal').  Parts of one atlas are joined for
unwrapping/baking, then split back into individual objects (same names, origins and parent)
that share the atlas material.  Faces that use a decal sheet material (key legends) keep that
material and their original 'UVMap'; the baked atlas is mapped through 'BakeUV'.
The CRT glass and display keep simple glTF-friendly materials and their own UVs.
"""
import bpy, math, sys, os, time
import numpy as np

ROOT = '/Volumes/Extreme Pro/Projects/Virtual iMac/models/computers/compaq-deskpro-386'
TEX = ROOT + '/textures'
PFX = 'DP386_'
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
SIZE0 = int(argv[0]) if argv else 4096
ATLASES = ('Front', 'Body', 'Monitor', 'Keyboard', 'Mouse')
ATLAS_SIZE = {'Mouse': SIZE0 // 2}
DECAL_ATLASES = ('Decal', 'MonitorDecal', 'KeyboardDecal')
# untagged meshes (cables) bake into the atlas of their collection
COLL_ATLAS = {PFX + 'Keyboard': 'Keyboard', PFX + 'Mouse': 'Mouse', PFX + 'Monitor': 'Monitor'}
# occlusion for texel budgeting is judged within each product, not across the desk
VIS_GROUP = {'Front': 'unit', 'Body': 'unit', 'Monitor': 'monitor', 'Keyboard': 'keyboard', 'Mouse': 'mouse'}
KEEP = (PFX + 'Monitor_CRT_Glass', PFX + 'Monitor_Display')
from mathutils import Matrix
import bmesh

scene = [s for s in bpy.data.scenes if not s.name.endswith('DecalAtlas')][0]
bpy.context.window.scene = scene
vl = scene.view_layers[0]
T0 = time.time()


def log(*a):
    print('[bake %6.1fs]' % (time.time() - T0), *a, flush=True)


# ---- cycles on GPU
scene.render.engine = 'CYCLES'
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for dv in prefs.devices:
        dv.use = True
    scene.cycles.device = 'GPU'
except Exception as e:
    log('GPU unavailable', e)

# ---- collections
src = bpy.data.collections.get(PFX + 'Model') or bpy.data.collections.get(PFX + 'Source')
src.name = PFX + 'Source'
SRC_COLLS = [src] + [bpy.data.collections[n] for n in COLL_ATLAS if n in bpy.data.collections]
old = bpy.data.collections.get(PFX + 'Export')
if old:
    for o in list(old.objects):
        me = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if me is not None and me.users == 0:
            bpy.data.meshes.remove(me)
    bpy.data.collections.remove(old)
exp = bpy.data.collections.new(PFX + 'Export')
scene.collection.children.link(exp)


def lc(coll, layer=None):
    layer = layer or vl.layer_collection
    if layer.collection == coll:
        return layer
    for c in layer.children:
        r = lc(coll, c)
        if r:
            return r


for c in SRC_COLLS:
    lc(c).exclude = False
vl.update()     # excluded collections keep stale (identity) world matrices until re-evaluated
stage = bpy.data.collections.get(PFX + 'Stage')

SRC_OBJS = [o for c in SRC_COLLS for o in c.objects]
# source objects get a _src suffix so the exported parts keep the clean names
for o in SRC_OBJS:
    if not o.name.endswith('_src'):
        o.name = o.name + '_src'
base = lambda o: o.name[:-4]


def atlas_of(o):
    a = o.get('atlas')
    if a is None and o.type == 'MESH':
        a = COLL_ATLAS.get(o.users_collection[0].name)
    return a


# export empties mirror the source hierarchy
EMPTY = {}
for o in SRC_OBJS:
    if o.type == 'EMPTY':
        e = bpy.data.objects.new(base(o), None)
        e.empty_display_type = o.empty_display_type
        e.empty_display_size = o.empty_display_size
        exp.objects.link(e)
        EMPTY[o.name] = e
for o in SRC_OBJS:
    if o.type == 'EMPTY':
        e = EMPTY[o.name]
        if o.parent and o.parent.name in EMPTY:
            e.parent = EMPTY[o.parent.name]
        e.matrix_world = o.matrix_world.copy()


def exp_parent(o):
    return EMPTY.get(o.parent.name) if o.parent else None


roots = [e for e in EMPTY.values() if e.parent is None]

# decal sheet materials read the original 'UVMap' explicitly (the atlas bake adds 'BakeUV')
DECAL_MATS = set()
for o in SRC_OBJS:
    if atlas_of(o) in DECAL_ATLASES:
        DECAL_MATS.update(m.name for m in o.data.materials if m)
for mn in DECAL_MATS:
    nt = bpy.data.materials[mn].node_tree
    uvn = nt.nodes.get('DECAL_UV') or nt.nodes.new('ShaderNodeUVMap')
    uvn.name = 'DECAL_UV'
    uvn.uv_map = 'UVMap'
    for n in nt.nodes:
        if n.bl_idname == 'ShaderNodeTexImage':
            nt.links.new(uvn.outputs[0], n.inputs['Vector'])


def plain_copy(o, mat=None):
    d = o.copy()
    d.data = o.data.copy()
    d.name = base(o)
    d.data.name = d.name
    if mat is not None:
        d.data.materials.clear()
        d.data.materials.append(mat)
    exp.objects.link(d)
    d.parent = exp_parent(o)
    d.matrix_world = o.matrix_world.copy()
    for k in o.keys():
        d[k] = o[k]
    return d


# ---- duplicate + join per atlas (parts in world space, face attr remembers the part)
joined, members = {}, {}
for gname in ATLASES:
    parts = sorted([o for o in SRC_OBJS if o.type == 'MESH' and atlas_of(o) == gname
                    and o.name[:-4] not in KEEP], key=lambda o: o.name)
    if not parts:
        continue
    members[gname] = parts
    dups = []
    for i, o in enumerate(parts):
        d = o.copy()
        d.data = o.data.copy()
        d.parent = None
        d.data.transform(o.matrix_world)
        d.matrix_world = Matrix.Identity(4)
        a = d.data.attributes.new('src_part', 'INT', 'FACE')
        a.data.foreach_set('value', [i] * len(d.data.polygons))
        exp.objects.link(d)
        dups.append(d)
    for o in bpy.data.objects:
        o.select_set(False)
    for d in dups:
        d.select_set(True)
    vl.objects.active = dups[0]
    bpy.ops.object.join()
    ob = vl.objects.active
    ob.name = PFX + gname + '_atlas'
    ob.data.name = ob.name
    joined[gname] = ob
    log('joined', gname, len(parts), 'parts', len(ob.data.polygons), 'faces')

# decals: plain copies (they use the decal sheets, no bake)
for o in [o for o in SRC_OBJS if atlas_of(o) in DECAL_ATLASES]:
    plain_copy(o)

# CRT glass keeps its transmissive material; the display gets a flat glTF material
glass = bpy.data.objects.get(PFX + 'Monitor_CRT_Glass_src')
if glass:
    plain_copy(glass)
disp = bpy.data.objects.get(PFX + 'Monitor_Display_src')
if disp:
    dm = bpy.data.materials.get(PFX + 'Monitor_Display_Export') or bpy.data.materials.new(PFX + 'Monitor_Display_Export')
    dm.use_nodes = True
    b = dm.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.016, 0.021, 0.019, 1.0)    # srgb(34, 40, 38)
    b.inputs['Roughness'].default_value = 0.35
    plain_copy(disp, dm)

# hide everything that must not take part in the bake
for o in SRC_OBJS:
    o.hide_render = True
if stage:
    for o in stage.objects:
        o.hide_render = True

# ---- visibility: islands nobody can ever see get almost no texture space
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras import mesh_utils
import random

BVHS = {}
for vg in set(VIS_GROUP[g] for g in joined):
    _verts, _polys = [], []
    for g, _o in joined.items():
        if VIS_GROUP[g] != vg:
            continue
        off = len(_verts)
        _verts += [v.co.copy() for v in _o.data.vertices]
        _polys += [tuple(i + off for i in p.vertices) for p in _o.data.polygons]
    BVHS[vg] = BVHTree.FromPolygons(_verts, _polys)
_rnd = random.Random(1)
DIRS = []
while len(DIRS) < 120:
    v = Vector((_rnd.uniform(-1, 1), _rnd.uniform(-1, 1), _rnd.uniform(-1, 1)))
    if 0.2 < v.length < 1:
        DIRS.append(v.normalized())


def face_visible(p, bvh):
    """Fraction of the hemisphere above the face that can see the outside world."""
    n = p.normal
    o = p.center + n * 0.0003
    tot = esc = 0
    for d in DIRS:
        if d.dot(n) < 0.15:
            continue
        tot += 1
        if bvh.ray_cast(o, d, 3.0)[0] is None:
            esc += 1
    return esc / max(tot, 1)


def shrink_hidden(ob, bvh):
    me = ob.data
    uv = me.uv_layers['BakeUV'].data
    hidden = 0
    islands = mesh_utils.mesh_linked_uv_islands(me)
    for isl in islands:
        polys = [me.polygons[i] for i in isl]
        area = sum(p.area for p in polys) or 1e-12
        mnames = [me.materials[p.material_index].name for p in polys]
        k = 1.0
        if all(n in DECAL_MATS for n in mnames):
            k = 0.02            # legend faces keep their decal sheet; atlas texels unused
        elif all('Interior_Black' in n for n in mnames):
            k = 0.1             # featureless black backing
        elif sum(p.area for p in polys if p.normal.z < -0.9 and p.center.z < 0.03) > 0.8 * area:
            k = 0.35            # underside
        else:
            vis = sum(face_visible(p, bvh) * p.area for p in polys) / area
            if vis < 0.3:
                k = max(0.07, vis / 0.3)   # interior, or only glimpsed through vents / gaps
        if k < 0.5:
            hidden += 1
        if k != 1.0:
            li = [l for p in polys for l in p.loop_indices]
            cx = sum(uv[l].uv.x for l in li) / len(li)
            cy = sum(uv[l].uv.y for l in li) / len(li)
            for l in li:
                uv[l].uv.x = cx + (uv[l].uv.x - cx) * k
                uv[l].uv.y = cy + (uv[l].uv.y - cy) * k
    log(ob.name, len(islands), 'islands,', hidden, 'hidden')


# ---- unwrap into a fresh 'BakeUV' (an existing 'UVMap' is kept for decal faces)
for gname, ob in joined.items():
    S = ATLAS_SIZE.get(gname, SIZE0)
    for o in bpy.data.objects:
        o.select_set(False)
    ob.select_set(True)
    vl.objects.active = ob
    for l in [l for l in ob.data.uv_layers if l.name != 'UVMap']:
        ob.data.uv_layers.remove(l)
    lay = ob.data.uv_layers.new(name='BakeUV')
    ob.data.uv_layers.active = lay
    lay.active_render = True
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    shrink_hidden(ob, BVHS[VIS_GROUP[gname]])
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(margin=6.0 / S * 2, rotate=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    log('unwrapped', gname)


# ---- bake helpers
def new_img(name, colorspace, S):
    im = bpy.data.images.get(name)
    if im:
        bpy.data.images.remove(im)
    im = bpy.data.images.new(name, S, S, alpha=False, float_buffer=False)
    im.colorspace_settings.name = colorspace
    return im


def set_target(ob, img):
    for m in ob.data.materials:
        nt = m.node_tree
        n = nt.nodes.get('BAKE') or nt.nodes.new('ShaderNodeTexImage')
        n.name = 'BAKE'
        n.image = img
        for x in nt.nodes:
            x.select = False
        n.select = True
        nt.nodes.active = n


def bsdf_of(nt):
    return nt.nodes.get('BSDF') or [n for n in nt.nodes if n.bl_idname == 'ShaderNodeBsdfPrincipled'][0]


def emit_mode(ob, what):
    """Route base colour / metallic through an emission shader (None restores)."""
    for m in ob.data.materials:
        nt = m.node_tree
        out = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'][0]
        bsdf = bsdf_of(nt)
        em = nt.nodes.get('BAKE_EMIT') or nt.nodes.new('ShaderNodeEmission')
        em.name = 'BAKE_EMIT'
        for l in list(em.inputs[0].links):
            nt.links.remove(l)
        if what is None:
            nt.links.new(bsdf.outputs[0], out.inputs[0])
            continue
        if what == 'color':
            sock = bsdf.inputs['Base Color']
            if sock.links:
                nt.links.new(sock.links[0].from_socket, em.inputs[0])
            else:
                em.inputs[0].default_value = sock.default_value
        else:
            v = bsdf.inputs['Metallic'].default_value
            em.inputs[0].default_value = (v, v, v, 1)
        nt.links.new(em.outputs[0], out.inputs[0])


def bake(ob, kind, img, samples):
    for o in bpy.data.objects:
        o.select_set(False)
    ob.select_set(True)
    vl.objects.active = ob
    set_target(ob, img)
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    scene.render.bake.margin = 8
    scene.render.bake.use_clear = True
    scene.render.bake.use_selected_to_active = False
    if kind == 'NORMAL':
        scene.render.bake.normal_space = 'TANGENT'
    bpy.ops.object.bake(type=kind)
    log('baked', ob.name, img.name)


def px(img):
    S = img.size[0]
    a = np.empty(S * S * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(S, S, 4)


def save(img, name):
    img.filepath_raw = '%s/%s.png' % (TEX, name)
    img.file_format = 'PNG'
    img.save()


# glTF occlusion socket
ng = bpy.data.node_groups.get('glTF Material Output')
if not ng:
    ng = bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
    ng.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
    ng.nodes.new('NodeGroupInput')

for gname, ob in joined.items():
    S = ATLAS_SIZE.get(gname, SIZE0)
    key = 'deskpro386_' + gname.lower()
    col = new_img(key + '_basecolor', 'sRGB', S)
    emit_mode(ob, 'color')
    bake(ob, 'EMIT', col, 64)
    met = new_img(key + '_metal_tmp', 'Non-Color', S)
    emit_mode(ob, 'metal')
    bake(ob, 'EMIT', met, 1)
    emit_mode(ob, None)
    rgh = new_img(key + '_rough_tmp', 'Non-Color', S)
    bake(ob, 'ROUGHNESS', rgh, 8)
    nrm = new_img(key + '_normal', 'Non-Color', S)
    bake(ob, 'NORMAL', nrm, 8)
    aoi = new_img(key + '_ao_tmp', 'Non-Color', S)
    bake(ob, 'AO', aoi, 128)
    orm = new_img(key + '_orm', 'Non-Color', S)
    a = px(aoi)
    o = np.ones((S, S, 4), dtype=np.float32)
    o[..., 0] = np.clip(a[..., 0] * 1.15, 0, 1)
    o[..., 1] = px(rgh)[..., 0]
    o[..., 2] = px(met)[..., 0]
    orm.pixels.foreach_set(o.ravel())
    for im, nm in ((col, key + '_basecolor'), (nrm, key + '_normal'), (orm, key + '_orm')):
        save(im, nm)
    for im in (met, rgh, aoi):
        bpy.data.images.remove(im)
    for m in ob.data.materials:
        for nn in ('BAKE', 'BAKE_EMIT'):
            if nn in m.node_tree.nodes:
                m.node_tree.nodes.remove(m.node_tree.nodes[nn])
    # final baked material, mapped through 'BakeUV'
    mname = PFX + gname + '_Baked'
    m = bpy.data.materials.get(mname)
    if m:
        bpy.data.materials.remove(m)
    m = bpy.data.materials.new(mname)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    uvn = nt.nodes.new('ShaderNodeUVMap')
    uvn.uv_map = 'BakeUV'
    tc = nt.nodes.new('ShaderNodeTexImage')
    tc.image = col
    nt.links.new(tc.outputs[0], bsdf.inputs['Base Color'])
    to = nt.nodes.new('ShaderNodeTexImage')
    to.image = orm
    sep = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(to.outputs[0], sep.inputs[0])
    nt.links.new(sep.outputs[1], bsdf.inputs['Roughness'])
    nt.links.new(sep.outputs[2], bsdf.inputs['Metallic'])
    gl = nt.nodes.new('ShaderNodeGroup')
    gl.node_tree = ng
    nt.links.new(sep.outputs[0], gl.inputs['Occlusion'])
    tn = nt.nodes.new('ShaderNodeTexImage')
    tn.image = nrm
    nm = nt.nodes.new('ShaderNodeNormalMap')
    nm.uv_map = 'BakeUV'
    nt.links.new(tn.outputs[0], nm.inputs['Color'])
    nt.links.new(nm.outputs[0], bsdf.inputs['Normal'])
    for t in (tc, to, tn):
        nt.links.new(uvn.outputs[0], t.inputs['Vector'])
    # slot 0 = baked atlas, decal sheet slots stay; remap faces
    olds = list(ob.data.materials)
    news = [m] + [x for x in olds if x.name in DECAL_MATS]
    remap = [news.index(x) if x.name in DECAL_MATS else 0 for x in olds]
    idx = np.empty(len(ob.data.polygons), dtype=np.int32)
    ob.data.polygons.foreach_get('material_index', idx)
    idx = np.array(remap, dtype=np.int32)[idx]
    ob.data.materials.clear()
    for x in news:
        ob.data.materials.append(x)
    ob.data.polygons.foreach_set('material_index', idx)
    ob.data.update()

# ---- split each atlas mesh back into its parts
for gname, ob in joined.items():
    bm0 = bmesh.new()
    bm0.from_mesh(ob.data)
    mats = list(ob.data.materials)
    for i, o in enumerate(members[gname]):
        b2 = bm0.copy()
        lay = b2.faces.layers.int.get('src_part')
        bmesh.ops.delete(b2, geom=[f for f in b2.faces if f[lay] != i], context='FACES')
        bmesh.ops.delete(b2, geom=[v for v in b2.verts if not v.link_faces], context='VERTS')
        used = sorted({f.material_index for f in b2.faces})
        for f in b2.faces:
            f.material_index = used.index(f.material_index)
        inv = o.matrix_world.inverted()
        bmesh.ops.transform(b2, matrix=inv, verts=b2.verts)
        me = bpy.data.meshes.new(base(o))
        b2.to_mesh(me)
        b2.free()
        me.attributes.remove(me.attributes['src_part'])
        for u in used:
            me.materials.append(mats[u])
        if 'UVMap' in me.uv_layers and not any(mats[u].name in DECAL_MATS for u in used):
            me.uv_layers.remove(me.uv_layers['UVMap'])
        me.uv_layers.active = me.uv_layers['BakeUV']
        me.uv_layers['BakeUV'].active_render = True
        p = bpy.data.objects.new(base(o), me)
        exp.objects.link(p)
        p.parent = exp_parent(o)
        p.matrix_world = o.matrix_world.copy()
        for k in o.keys():
            p[k] = o[k]
    bm0.free()
    me = ob.data
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(me)
    log('split', gname, len(members[gname]), 'parts')

# restore visibility: show baked export, park the procedural source
for o in SRC_OBJS:
    o.hide_render = False
if stage:
    for o in stage.objects:
        o.hide_render = False
for c in SRC_COLLS:
    lc(c).exclude = True
scene.cycles.samples = 96
scene.cycles.use_denoising = True
bpy.ops.wm.save_mainfile()
log('saved blend')

# ---- GLB
for o in bpy.data.objects:
    o.select_set(False)
for o in exp.objects:
    o.select_set(True)
vl.objects.active = roots[0]
bpy.ops.export_scene.gltf(filepath=ROOT + '/compaq-deskpro-386.glb', export_format='GLB',
                          use_selection=True, use_active_scene=True, export_apply=True, export_yup=True,
                          export_tangents=True, export_image_format='JPEG', export_image_quality=88,
                          export_cameras=False, export_lights=False,
                          export_draco_mesh_compression_enable=True,
                          export_draco_mesh_compression_level=6,
                          export_draco_position_quantization=14,
                          export_draco_normal_quantization=12,
                          export_draco_texcoord_quantization=12)
log('exported glb', os.path.getsize(ROOT + '/compaq-deskpro-386.glb') // 1024, 'KB')
