"""Bake pc-tower-atx-1's procedural materials to two texture atlases and export the GLB.

Run:  blender -b <ROOT>/pc-tower-atx-1.blend -P <ROOT>/scripts/bake.py -- [size]      (size: atlas edge, default 4096)
Writes textures/atx1_{exterior,interior}_{basecolor,normal,orm}.png and pc-tower-atx-1.glb (WebP textures, Draco
meshes), and copies the GLB to 3d-web/public/pc-case-atx-1.glb.  The .blend is not saved.

Atlases: 'exterior' = cover + front bezel, 'interior' = chassis, rear panel, PSU, cages, slot brackets.
Each atlas's parts are joined into one temporary mesh for unwrapping and baking; the UVs are copied back to the
separate parts (names, materials slots and mounts untouched), which then share the atlas material.
Ambient occlusion goes into the ORM red channel and, at reduced strength, into the base colour. The interior's
occlusion is baked with the cover off.  Parts with ob['bake'] = 0 (LED lenses, lettering) keep their flat material.
"""
import bpy, bmesh, math, os, shutil, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TEX = os.path.join(ROOT, 'textures')
GLB = os.path.join(ROOT, 'pc-tower-atx-1.glb')
PUBLIC = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(ROOT))), '3d-web', 'public', 'pc-case-atx-1.glb')   # what catalog.json loads
WEBP_QUALITY = 85
PFX = 'ATX1 '
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
S = int(argv[0]) if argv else 4096
ATLASES = {'exterior': ('01 Cover and screws', '02 Front bezel'),
           'interior': ('03 Chassis', '04 Rear panel and PSU', '05 Drive cages', '06 Slot brackets')}
COVER = 'One-piece top and side panel'
AO_IN_COLOR = 0.4            # how much of the occlusion is multiplied into the base colour
AO_DISTANCE = 0.20           # metres
HSCALE = 2e-4                # metres of bump relief that bake to 1.0 in the height pass

os.makedirs(TEX, exist_ok=True)
scene = bpy.context.scene
vl = scene.view_layers[0]
T0 = time.time()


def log(*a):
    print('[bake %6.1fs]' % (time.time() - T0), *a, flush=True)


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
if scene.world is None:
    scene.world = bpy.data.worlds.new('World')
scene.world.light_settings.distance = AO_DISTANCE
scene.cycles.use_denoising = False


def only(ob):
    for o in vl.objects:
        o.select_set(False)
    ob.select_set(True)
    vl.objects.active = ob


def new_img(name, colorspace, float_buffer=False):
    im = bpy.data.images.new(name, S, S, alpha=False, float_buffer=float_buffer)
    im.colorspace_settings.name = colorspace
    return im


def px(im):
    a = np.empty(S * S * 4, np.float32)
    im.pixels.foreach_get(a)
    return a.reshape(S, S, 4)


def save(im, arr, fname):
    im.pixels.foreach_set(arr.reshape(-1))
    im.filepath_raw = os.path.join(TEX, fname)
    im.file_format = 'PNG'
    im.save()


# ---------------------------------------------------------------- join one atlas's parts into a bake mesh
def join(key, parts):
    bm = bmesh.new()
    mats, counts = [], []
    for ob in parts:
        nf = len(bm.faces)
        bm.from_mesh(ob.data)
        bm.faces.ensure_lookup_table()
        remap = []
        for slot in ob.data.materials:
            slot = slot or next(m for m in ob.data.materials if m)      # empty slot left by a boolean
            if slot not in mats:
                mats.append(slot)
            remap.append(mats.index(slot))
        for f in bm.faces[nf:]:
            f.material_index = remap[f.material_index]
        counts.append(len(ob.data.loops))
    me = bpy.data.meshes.new('bake ' + key)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    while me.uv_layers:                       # wires bring a UV layer from their curve; BakeUV must be the only one
        me.uv_layers.remove(me.uv_layers[0])
    job = bpy.data.objects.new('bake ' + key, me)
    scene.collection.objects.link(job)
    # loop order must survive the join so UVs can be sliced back per part
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', co)
    lv = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get('vertex_index', lv)
    jco, off = co.reshape(-1, 3)[lv], 0
    for ob, n in zip(parts, counts):
        c = np.empty(len(ob.data.vertices) * 3, np.float32)
        ob.data.vertices.foreach_get('co', c)
        l = np.empty(n, np.int32)
        ob.data.loops.foreach_get('vertex_index', l)
        assert np.allclose(jco[off:off + n], c.reshape(-1, 3)[l], atol=1e-6), ob.name
        off += n
    assert off == len(me.loops)
    return job, counts


def texel_size(me):
    """Metres per texel: smart_project keeps one scale for every island."""
    a3 = sum(p.area for p in me.polygons)
    uv = np.empty(len(me.loops) * 2, np.float64)
    me.uv_layers['BakeUV'].data.foreach_get('uv', uv)
    uv, a2 = uv.reshape(-1, 2), 0.0
    for p in me.polygons:
        q = uv[p.loop_start:p.loop_start + p.loop_total]
        a2 += abs(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1])) / 2
    return math.sqrt(a3 / a2) / S


def normal_from_height(h, ts):
    """Tangent-space normal map (OpenGL convention) from a height map in metres, texel size ts metres."""
    du = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * ts)
    dv = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * ts)
    n = np.stack([-du, -dv, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    out = np.ones((S, S, 4), np.float32)
    out[:, :, :3] = n * 0.5 + 0.5
    return out


def unwrap(job):
    me = job.data
    me.uv_layers.new(name='BakeUV')
    only(job)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.pack_islands(margin=6.0 / S, rotate=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers['BakeUV'].data.foreach_get('uv', uv)
    return uv.reshape(-1, 2)


# ---------------------------------------------------------------- material rewiring for the bake passes
def prep_materials(mats):
    for m in mats:
        nt = m.node_tree
        if 'BAKE_IMG' in nt.nodes:
            continue
        n = nt.nodes.new('ShaderNodeTexImage')
        n.name = 'BAKE_IMG'
        e = nt.nodes.new('ShaderNodeEmission')
        e.name = 'BAKE_EMIT'
        h = nt.nodes.new('ShaderNodeMath')
        h.name, h.operation = 'BAKE_H', 'MULTIPLY'


def target(mats, im):
    for m in mats:
        n = m.node_tree.nodes['BAKE_IMG']
        n.image = im
        for o in m.node_tree.nodes:
            o.select = False
        n.select = True
        m.node_tree.nodes.active = n


def emit(mats, what):
    """Route base colour ('base'), metallic ('metal') or bump relief ('height', in HSCALE units) to an emission
    shader; None restores the BSDF."""
    for m in mats:
        nt = m.node_tree
        p = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output)
        e = nt.nodes['BAKE_EMIT']
        for l in list(e.inputs['Color'].links):
            nt.links.remove(l)
        if what is None:
            nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
            continue
        if what == 'base':
            s = p.inputs['Base Color']
            if s.is_linked:
                nt.links.new(s.links[0].from_socket, e.inputs['Color'])
            else:
                e.inputs['Color'].default_value = s.default_value[:]
        elif what == 'height':
            e.inputs['Color'].default_value = (0, 0, 0, 1)
            nl = p.inputs['Normal'].links
            if nl and nl[0].from_node.type == 'BUMP' and nl[0].from_node.inputs['Height'].is_linked:
                bn, h = nl[0].from_node, nt.nodes['BAKE_H']
                h.inputs[1].default_value = bn.inputs['Strength'].default_value * bn.inputs['Distance'].default_value / HSCALE
                nt.links.new(bn.inputs['Height'].links[0].from_socket, h.inputs[0])
                nt.links.new(h.outputs[0], e.inputs['Color'])
        else:
            v = p.inputs['Metallic'].default_value
            e.inputs['Color'].default_value = (v, v, v, 1.0)
        nt.links.new(e.outputs['Emission'], out.inputs['Surface'])


def bake(job, kind, samples):
    scene.cycles.samples = samples
    bk = scene.render.bake
    bk.margin, bk.use_selected_to_active, bk.use_clear, bk.target = 4, False, True, 'IMAGE_TEXTURES'
    only(job)
    bpy.ops.object.bake(type=kind)


# ---------------------------------------------------------------- gather, join, unwrap
parts, jobs, counts, uvs = {}, {}, {}, {}
for key, colls in ATLASES.items():
    parts[key] = [o for c in colls for o in bpy.data.collections[c].objects if o.type == 'MESH' and o.get('bake', 1)]
    jobs[key], counts[key] = join(key, parts[key])
    log(key, len(parts[key]), 'parts', len(jobs[key].data.polygons), 'faces: unwrapping')
    uvs[key] = unwrap(jobs[key])
    off = 0
    for ob, n in zip(parts[key], counts[key]):
        while ob.data.uv_layers:
            ob.data.uv_layers.remove(ob.data.uv_layers[0])
        lay = ob.data.uv_layers.new(name='BakeUV')
        lay.data.foreach_set('uv', uvs[key][off:off + n].reshape(-1))
        off += n
all_parts = [o for k in parts for o in parts[k]]
for o in all_parts:
    o.hide_render = True          # the joined copies stand in for them while baking

# glTF occlusion socket
ng = bpy.data.node_groups.get('glTF Material Output')
if ng is None:
    ng = bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
    ng.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')

# ---------------------------------------------------------------- bake each atlas
for key, job in jobs.items():
    mats = [m for m in job.data.materials]
    prep_materials(mats)
    for other in jobs.values():
        other.hide_render = False
    col, met, rgh, nrm, aoi = (new_img(f'atx1_{key}_{n}', cs) for n, cs in (
        ('basecolor', 'sRGB'), ('metal_tmp', 'Non-Color'), ('rough_tmp', 'Non-Color'), ('normal', 'Non-Color'), ('ao_tmp', 'Non-Color')))
    hgt = new_img(f'atx1_{key}_height_tmp', 'Non-Color', float_buffer=True)
    emit(mats, 'base'); target(mats, col); bake(job, 'EMIT', 4); log(key, 'base colour')
    emit(mats, 'metal'); target(mats, met); bake(job, 'EMIT', 1); log(key, 'metallic')
    emit(mats, None)
    target(mats, rgh); bake(job, 'ROUGHNESS', 4); log(key, 'roughness')
    # Cycles' NORMAL pass leaves the bump out, so the relief is baked as height and differentiated here
    emit(mats, 'height'); target(mats, hgt); bake(job, 'EMIT', 4); log(key, 'bump height')
    emit(mats, None)
    if key == 'interior':         # cover off: hide the exterior copy, keep the real bezel parts as occluders
        jobs['exterior'].hide_render = True
        for o in parts['exterior']:
            o.hide_render = o.name == COVER
    target(mats, aoi); bake(job, 'AO', 96); log(key, 'occlusion')
    for o in parts['exterior']:
        o.hide_render = True

    ao = px(aoi)[:, :, 0]
    c = px(col)
    c[:, :, :3] *= (1.0 - AO_IN_COLOR * (1.0 - ao))[:, :, None]
    c[:, :, 3] = 1.0
    orm = np.ones((S, S, 4), np.float32)
    orm[:, :, 0], orm[:, :, 1], orm[:, :, 2] = ao, px(rgh)[:, :, 0], px(met)[:, :, 0]
    orm_im = new_img(f'atx1_{key}_orm', 'Non-Color')
    save(col, c, f'atx1_{key}_basecolor.png')
    save(orm_im, orm, f'atx1_{key}_orm.png')
    save(nrm, normal_from_height(px(hgt)[:, :, 0] * HSCALE, texel_size(job.data)), f'atx1_{key}_normal.png')
    for im in (met, rgh, aoi, hgt):
        bpy.data.images.remove(im)

    # the atlas material every part of this atlas now shares
    am = bpy.data.materials.new(PFX + key.capitalize() + ' atlas')
    am.use_nodes = True
    nt = am.node_tree
    p = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    tex = {}
    for nm, im in (('col', col), ('orm', orm_im), ('nrm', nrm)):
        tex[nm] = nt.nodes.new('ShaderNodeTexImage')
        tex[nm].image = im
    sep = nt.nodes.new('ShaderNodeSeparateColor')
    nmap = nt.nodes.new('ShaderNodeNormalMap')
    gl = nt.nodes.new('ShaderNodeGroup')
    gl.node_tree = ng
    L = nt.links.new
    L(tex['col'].outputs['Color'], p.inputs['Base Color'])
    L(tex['orm'].outputs['Color'], sep.inputs['Color'])
    L(sep.outputs[0], gl.inputs['Occlusion'])
    L(sep.outputs[1], p.inputs['Roughness'])
    L(sep.outputs[2], p.inputs['Metallic'])
    L(tex['nrm'].outputs['Color'], nmap.inputs['Color'])
    L(nmap.outputs['Normal'], p.inputs['Normal'])
    zero = None
    for ob in parts[key]:
        me = ob.data
        me.materials.clear()
        me.materials.append(am)
        zero = np.zeros(len(me.polygons), np.int32)
        me.polygons.foreach_set('material_index', zero)
        me.update()

for job in jobs.values():
    me = job.data
    bpy.data.objects.remove(job)
    bpy.data.meshes.remove(me)
for o in all_parts:
    o.hide_render = False

# web export, as the other PC Builder parts (export_parts_glb.py): WebP textures + Draco meshes
bpy.ops.export_scene.gltf(filepath=GLB, export_format='GLB', export_yup=True, export_apply=True, use_selection=False,
                          export_materials='EXPORT', export_image_format='WEBP', export_image_quality=WEBP_QUALITY,
                          export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
                          export_draco_texcoord_quantization=14, export_extras=True,
                          export_cameras=False, export_lights=False, export_animations=False)
log('exported', os.path.basename(GLB), os.path.getsize(GLB), 'bytes')
if os.path.isdir(os.path.dirname(PUBLIC)):
    shutil.copyfile(GLB, PUBLIC)
    log('installed', PUBLIC)
