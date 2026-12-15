"""Bake nintendo-gamecube.blend's procedural materials to texture atlases and export the GLB.

Run:  blender -b <ROOT>/nintendo-gamecube.blend -P <ROOT>/scripts/bake.py -- [body] [lid] [trim]     (atlas edges, default 2048 2048 2048)
Writes textures/gamecube_{body,lid,trim}_{basecolor,normal,orm}.png and nintendo-gamecube.glb (WebP textures, Draco meshes).
The .blend is not saved.

Atlases (ob['atlas'], set by build.py):
    body   the shell, disc bay, drive, spindle, rear sockets
    lid    the lid with its nameplate
    trim   faceplate, controller sockets, buttons, handle, feet
Each atlas's parts are joined into one temporary mesh for unwrapping and baking; the UVs are copied back to the
separate parts (names, origins and parenting untouched), which then share the atlas material.
Ambient occlusion goes into the ORM red channel and, at reduced strength, into the base colour.  It is baked with
the lid off for the body (so the disc well is lit when the lid opens) and with the body hidden for the lid.
Parts with ob['bake'] = 0 (the power LED lens) keep their flat material.
"""
import bpy, bmesh, math, os, sys, time
import numpy as np
from bpy_extras import mesh_utils

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TEX = os.path.join(ROOT, 'textures')
GLB = os.path.join(ROOT, 'nintendo-gamecube.glb')
WEBP_QUALITY = 88
PFX = 'GameCube '
argv = [int(a) for a in (sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])]
SIZE = dict(zip(('body', 'lid', 'trim'), argv + [2048, 2048, 2048][len(argv):]))
AO_IN_COLOR = 0.35           # how much of the occlusion is multiplied into the base colour
AO_DISTANCE = 0.06           # metres
HSCALE = 2e-4                # metres of bump relief that bake to 1.0 in the height pass
MINOR_AREA, MINOR_SCALE = 2.5e-4, 0.45   # UV islands under this area (m2: slot walls, ribs, pins) get fewer texels

os.makedirs(TEX, exist_ok=True)
scene = bpy.context.scene
vl = scene.view_layers[0]
T0 = time.time()
S = 0                        # edge of the atlas being worked on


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
        me = ob.data.copy()
        me.transform(ob.matrix_world)                # parts carry their own origins (the lid's is on its hinge)
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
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
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    job = bpy.data.objects.new('bake ' + key, me)
    scene.collection.objects.link(job)
    # loop order must survive the join so UVs can be sliced back per part
    lv = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get('vertex_index', lv)
    off = 0
    for ob, n in zip(parts, counts):
        l = np.empty(n, np.int32)
        ob.data.loops.foreach_get('vertex_index', l)
        seg = lv[off:off + n]
        assert np.array_equal(seg - seg.min(), l - l.min()), ob.name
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


def dilate(h, inside, n=24):
    """Carry the heights out past the island edges, so differentiating puts no ridge along a UV border."""
    h, m = h * inside, inside.copy()
    for _ in range(n):
        acc, cnt = np.zeros_like(h), np.zeros(h.shape, np.float32)
        for ax, d in ((0, 1), (0, -1), (1, 1), (1, -1)):
            acc += np.roll(h * m, d, ax)
            cnt += np.roll(m, d, ax)
        new = (~m) & (cnt > 0)
        if not new.any():
            break
        h[new] = acc[new] / cnt[new]
        m = m | new
    return h


def unwrap(job):
    me = job.data
    me.uv_layers.new(name='BakeUV')
    only(job)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers['BakeUV'].data.foreach_get('uv', uv)
    uv = uv.reshape(-1, 2)
    minor = 0
    for isl in mesh_utils.mesh_linked_uv_islands(me):
        if sum(me.polygons[i].area for i in isl) < MINOR_AREA:
            li = np.concatenate([np.arange(me.polygons[i].loop_start, me.polygons[i].loop_start + me.polygons[i].loop_total) for i in isl])
            c = uv[li].mean(0)
            uv[li] = c + (uv[li] - c) * MINOR_SCALE
            minor += 1
    me.uv_layers['BakeUV'].data.foreach_set('uv', uv.reshape(-1))
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(margin=4.0 / S, rotate=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    me.uv_layers['BakeUV'].data.foreach_get('uv', uv.reshape(-1))
    log('  ', minor, 'minor islands shrunk')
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
        elif what == 'one':
            e.inputs['Color'].default_value = (1, 1, 1, 1)
        else:
            v = p.inputs['Metallic'].default_value
            e.inputs['Color'].default_value = (v, v, v, 1.0)
        nt.links.new(e.outputs['Emission'], out.inputs['Surface'])


def bake(job, kind, samples, margin=4):
    scene.cycles.samples = samples
    bk = scene.render.bake
    bk.margin, bk.use_selected_to_active, bk.use_clear, bk.target = margin, False, True, 'IMAGE_TEXTURES'
    only(job)
    bpy.ops.object.bake(type=kind)


# ---------------------------------------------------------------- gather, join, unwrap
bpy.context.view_layer.update()
parts, jobs, counts = {}, {}, {}
for key in SIZE:
    S = SIZE[key]
    parts[key] = [o for o in bpy.data.objects if o.type == 'MESH' and o.get('atlas') == key and o.get('bake', 1)]
    jobs[key], counts[key] = join(key, parts[key])
    log(key, len(parts[key]), 'parts', len(jobs[key].data.polygons), 'faces: unwrapping at', S)
    uv = unwrap(jobs[key])
    off = 0
    for ob, n in zip(parts[key], counts[key]):
        while ob.data.uv_layers:
            ob.data.uv_layers.remove(ob.data.uv_layers[0])
        lay = ob.data.uv_layers.new(name='BakeUV')
        lay.data.foreach_set('uv', uv[off:off + n].reshape(-1))
        off += n
all_parts = [o for k in parts for o in parts[k]]
for o in all_parts:
    o.hide_render = True          # the joined copies stand in for them while baking

ng = bpy.data.node_groups.get('glTF Material Output')      # glTF occlusion socket
if ng is None:
    ng = bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
    ng.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')

# ---------------------------------------------------------------- bake each atlas
for key, job in jobs.items():
    S = SIZE[key]
    mats = [m for m in job.data.materials]
    prep_materials(mats)
    for other in jobs.values():
        other.hide_render = False
    col, met, rgh, nrm, aoi = (new_img(f'gamecube_{key}_{n}', cs) for n, cs in (
        ('basecolor', 'sRGB'), ('metal_tmp', 'Non-Color'), ('rough_tmp', 'Non-Color'), ('normal', 'Non-Color'), ('ao_tmp', 'Non-Color')))
    hgt = new_img(f'gamecube_{key}_height_tmp', 'Non-Color', float_buffer=True)
    emit(mats, 'base'); target(mats, col); bake(job, 'EMIT', 4); log(key, 'base colour')
    emit(mats, 'metal'); target(mats, met); bake(job, 'EMIT', 1); log(key, 'metallic')
    emit(mats, None)
    target(mats, rgh); bake(job, 'ROUGHNESS', 4); log(key, 'roughness')
    # Cycles' NORMAL pass leaves the bump out, so the relief is baked as height and differentiated here
    emit(mats, 'height'); target(mats, hgt); bake(job, 'EMIT', 4, margin=0)
    emit(mats, 'one'); target(mats, met2 := new_img(f'gamecube_{key}_inside_tmp', 'Non-Color')); bake(job, 'EMIT', 1, margin=0)
    log(key, 'bump height; texel %.3f mm' % (texel_size(job.data) * 1000))
    emit(mats, None)
    for k2, other in jobs.items():           # occluders: the lid only for itself, never over the body
        other.hide_render = (k2 != 'lid') if key == 'lid' else (k2 == 'lid')
    target(mats, aoi); bake(job, 'AO', 128); log(key, 'occlusion')

    ao = px(aoi)[:, :, 0]
    c = px(col)
    c[:, :, :3] *= (1.0 - AO_IN_COLOR * (1.0 - ao))[:, :, None]
    c[:, :, 3] = 1.0
    orm = np.ones((S, S, 4), np.float32)
    orm[:, :, 0], orm[:, :, 1], orm[:, :, 2] = ao, px(rgh)[:, :, 0], px(met)[:, :, 0]
    orm_im = new_img(f'gamecube_{key}_orm', 'Non-Color')
    save(col, c, f'gamecube_{key}_basecolor.png')
    save(orm_im, orm, f'gamecube_{key}_orm.png')
    height = dilate(px(hgt)[:, :, 0], px(met2)[:, :, 0] > 0.5) * HSCALE
    save(nrm, normal_from_height(height, texel_size(job.data)), f'gamecube_{key}_normal.png')
    for im in (met, rgh, aoi, hgt, met2):
        bpy.data.images.remove(im)

    # the atlas material every part of this atlas now shares
    am = bpy.data.materials.new(PFX + key.capitalize())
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
    for ob in parts[key]:
        me = ob.data
        me.materials.clear()
        me.materials.append(am)
        me.polygons.foreach_set('material_index', np.zeros(len(me.polygons), np.int32))
        me.update()

for job in jobs.values():
    me = job.data
    bpy.data.objects.remove(job)
    bpy.data.meshes.remove(me)
for o in all_parts:
    o.hide_render = False
for o in bpy.data.objects:                   # build.py's bookkeeping stays out of the GLB
    for k in ('atlas', 'bake', 'sharp'):
        if k in o:
            del o[k]

bpy.ops.export_scene.gltf(filepath=GLB, export_format='GLB', export_yup=True, export_apply=True, use_selection=False,
                          export_materials='EXPORT', export_image_format='WEBP', export_image_quality=WEBP_QUALITY,
                          export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
                          export_draco_position_quantization=14, export_draco_normal_quantization=10,
                          export_draco_texcoord_quantization=13, export_extras=False,
                          export_cameras=False, export_lights=False, export_animations=False)
log('exported', os.path.basename(GLB), os.path.getsize(GLB), 'bytes')
