"""UV-unwrap atari-1040st.blend and bake its procedural materials (incl. the drawn decal sheets) to PBR atlases.

Run (after scripts/build.py):
    /Applications/Blender.app/Contents/MacOS/Blender --background <ROOT>/atari-1040st.blend \
        --python <ROOT>/scripts/bake.py -- [case] [keys] [details]      (atlas edges, default 4096 2048 2048)
Writes textures/st1040_{case,keys,details}_{basecolor,normal,orm}.png, swaps every baked part to its atlas
material (BakeUV layer) and re-saves atari-1040st.blend (images referenced relative, not packed).
No GLB export here: optimisation/export is the next stage.

Atlases (ob['atlas'], set by build.py):
    case     the case shell, the F-key strip, blank TV panel, reset button (moulded labels/icons live here,
             hence 4096: at 2048 the 2-3 mm rear/left mouldings fall to ~3 px/mm)
    keys     all 95 keycaps incl. F1-F10 (printed legends)
    details  ports, rocker, IEC, floppy parts, badge, feet, screws, rating label
Parts with ob['bake'] = 0 (the two LED lenses) keep their flat material but still get a UV layer.
Each atlas's parts are joined into a temporary mesh for unwrapping and baking; the UVs are copied back to the
separate parts (names, origins and parenting untouched). Pattern from models/game-consoles/sega-saturn/scripts/bake.py.
ORM = occlusion (R), roughness (G), metallic (B); occlusion also goes into the base colour at reduced strength.
The normal map is derived from a baked height pass (Bump relief: plastic grain + moulded emboss sheets).
"""
import bpy, bmesh, math, os, sys, time
import numpy as np
from bpy_extras import mesh_utils

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TEX = os.path.join(ROOT, 'textures')
BLEND = os.path.join(ROOT, 'atari-1040st.blend')
PFX = 'st1040_'
argv = [int(a) for a in (sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])]
SIZE = dict(zip(('case', 'keys', 'details'), argv + [4096, 2048, 2048][len(argv):]))
AO_IN_COLOR = 0.3
AO_DISTANCE = 0.04           # metres
HSCALE = 2e-4                # metres of bump relief that bake to 1.0 in the height pass
MINOR_AREA, MINOR_SCALE = 2.5e-5, 0.4    # islands under this area (m2: pins, slot walls) get fewer texels
DIM = {'hidden': 0.2, 'down': 0.6, 'keyside': 0.3, 'keybottom': 0.1}   # texel weights by island kind

os.makedirs(TEX, exist_ok=True)
scene = bpy.context.scene
vl = scene.view_layers[0]
T0 = time.time()
S = 0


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
    im.filepath = '//textures/' + fname


# ---------------------------------------------------------------- join one atlas's parts into a bake mesh
def join(key, parts):
    bm = bmesh.new()
    mats, counts = [], []
    for ob in parts:
        nf = len(bm.faces)
        me = ob.data.copy()
        me.transform(ob.matrix_world)
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
        bm.faces.ensure_lookup_table()
        remap = []
        for slot in ob.data.materials:
            slot = slot or next(m for m in ob.data.materials if m)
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


PRIMARY = {}                 # atlas -> polygon indices in unscaled islands (texel size reference)


def texel_size(key, me):
    """Metres per texel, measured on the islands that kept full texel density."""
    idx = PRIMARY[key]
    uv = np.empty(len(me.loops) * 2, np.float64)
    me.uv_layers['BakeUV'].data.foreach_get('uv', uv)
    uv = uv.reshape(-1, 2)
    a3 = a2 = 0.0
    for i in idx:
        p = me.polygons[i]
        q = uv[p.loop_start:p.loop_start + p.loop_total]
        a2 += abs(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1])) / 2
        a3 += p.area
    return math.sqrt(a3 / a2) / S


def normal_from_height(h, ts):
    du = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * ts)
    dv = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * ts)
    n = np.stack([-du, -dv, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    out = np.ones((S, S, 4), np.float32)
    out[:, :, :3] = n * 0.5 + 0.5
    return out


def dilate(h, inside, n=24):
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


def island_kind(key, me, isl, dark_idx):
    area = sum(me.polygons[i].area for i in isl)
    if area < MINOR_AREA:
        return MINOR_SCALE
    nz = sum(me.polygons[i].normal.z * me.polygons[i].area for i in isl) / max(area, 1e-12)
    dark = sum(me.polygons[i].area for i in isl if me.polygons[i].material_index in dark_idx) / max(area, 1e-12)
    if dark > 0.5:
        return DIM['hidden']
    if key == 'keys':
        if nz < -0.5:
            return DIM['keybottom']
        if nz < 0.75:
            return DIM['keyside']
    elif nz < -0.5:
        return DIM['down']
    return 1.0


def unwrap(key, job):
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
    dark_idx = {i for i, m in enumerate(me.materials) if m and m.name in ('dark_interior',)}
    prim, counts = [], {}
    for isl in mesh_utils.mesh_linked_uv_islands(me):
        k = island_kind(key, me, isl, dark_idx)
        counts[k] = counts.get(k, 0) + 1
        if k == 1.0:
            prim.extend(isl)
            continue
        li = np.concatenate([np.arange(me.polygons[i].loop_start, me.polygons[i].loop_start + me.polygons[i].loop_total) for i in isl])
        c = uv[li].mean(0)
        uv[li] = c + (uv[li] - c) * k
    PRIMARY[key] = prim
    me.uv_layers['BakeUV'].data.foreach_set('uv', uv.reshape(-1))
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(margin=4.0 / S, rotate=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    me.uv_layers['BakeUV'].data.foreach_get('uv', uv.reshape(-1))
    log('   islands by texel weight', counts)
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
    """Route base colour ('base'), metallic ('metal'), bump relief ('height', HSCALE units) or 1 ('one') to an
    emission shader; None restores the BSDF."""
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
    uv = unwrap(key, jobs[key])
    off = 0
    for ob, n in zip(parts[key], counts[key]):
        while ob.data.uv_layers:
            ob.data.uv_layers.remove(ob.data.uv_layers[0])
        lay = ob.data.uv_layers.new(name='BakeUV')
        lay.data.foreach_set('uv', uv[off:off + n].reshape(-1))
        off += n
# unbaked parts (LED lenses) still get a UV layer
for ob in bpy.data.objects:
    if ob.type == 'MESH' and not ob.get('bake', 1):
        while ob.data.uv_layers:
            ob.data.uv_layers.remove(ob.data.uv_layers[0])
        ob.data.uv_layers.new(name='BakeUV')
        only(ob)
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
        bpy.ops.object.mode_set(mode='OBJECT')
all_parts = [o for k in parts for o in parts[k]]
for o in all_parts:
    o.hide_render = True          # the joined copies stand in for them while baking

ng = bpy.data.node_groups.get('glTF Material Output')      # glTF occlusion socket
if ng is None:
    ng = bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
    ng.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')

# ---------------------------------------------------------------- bake each atlas (every atlas stays visible)
for key, job in jobs.items():
    S = SIZE[key]
    mats = [m for m in job.data.materials]
    prep_materials(mats)
    col, met, rgh, nrm, aoi = (new_img(f'{PFX}{key}_{n}', cs) for n, cs in (
        ('basecolor', 'sRGB'), ('metal_tmp', 'Non-Color'), ('rough_tmp', 'Non-Color'), ('normal', 'Non-Color'), ('ao_tmp', 'Non-Color')))
    hgt = new_img(f'{PFX}{key}_height_tmp', 'Non-Color', float_buffer=True)
    ins = new_img(f'{PFX}{key}_inside_tmp', 'Non-Color')
    emit(mats, 'base'); target(mats, col); bake(job, 'EMIT', 4); log(key, 'base colour')
    emit(mats, 'metal'); target(mats, met); bake(job, 'EMIT', 1); log(key, 'metallic')
    emit(mats, None)
    target(mats, rgh); bake(job, 'ROUGHNESS', 4); log(key, 'roughness')
    emit(mats, 'height'); target(mats, hgt); bake(job, 'EMIT', 4, margin=0)
    emit(mats, 'one'); target(mats, ins); bake(job, 'EMIT', 1, margin=0)
    ts = texel_size(key, job.data)
    log(key, 'bump height; texel %.3f mm' % (ts * 1000))
    emit(mats, None)
    target(mats, aoi); bake(job, 'AO', 128); log(key, 'occlusion')

    ao = px(aoi)[:, :, 0]
    c = px(col)
    c[:, :, :3] *= (1.0 - AO_IN_COLOR * (1.0 - ao))[:, :, None]
    c[:, :, 3] = 1.0
    orm = np.ones((S, S, 4), np.float32)
    orm[:, :, 0], orm[:, :, 1], orm[:, :, 2] = ao, px(rgh)[:, :, 0], px(met)[:, :, 0]
    orm_im = new_img(f'{PFX}{key}_orm', 'Non-Color')
    save(col, c, f'{PFX}{key}_basecolor.png')
    save(orm_im, orm, f'{PFX}{key}_orm.png')
    height = dilate(px(hgt)[:, :, 0], px(ins)[:, :, 0] > 0.5) * HSCALE
    save(nrm, normal_from_height(height, ts), f'{PFX}{key}_normal.png')
    for im in (met, rgh, aoi, hgt, ins):
        bpy.data.images.remove(im)

    # the atlas material every part of this atlas now shares
    am = bpy.data.materials.new(PFX + key)
    am.use_nodes = True
    nt = am.node_tree
    p = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    tex = {}
    for nm, im in (('col', col), ('orm', orm_im), ('nrm', nrm)):
        tex[nm] = nt.nodes.new('ShaderNodeTexImage')
        tex[nm].image = im
        uvn = nt.nodes.new('ShaderNodeUVMap')
        uvn.uv_map = 'BakeUV'
        nt.links.new(uvn.outputs['UV'], tex[nm].inputs['Vector'])
    sep = nt.nodes.new('ShaderNodeSeparateColor')
    nmap = nt.nodes.new('ShaderNodeNormalMap')
    nmap.uv_map = 'BakeUV'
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
bpy.ops.outliner.orphans_purge(do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=BLEND, relative_remap=True)
log('saved', os.path.basename(BLEND))
