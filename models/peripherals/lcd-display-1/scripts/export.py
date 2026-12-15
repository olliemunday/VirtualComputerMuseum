"""Optimise, bake and export the generic 15" TFT LCD monitor (LCD1_) as a Draco GLB with PNG textures.

  Blender -b lcd-display-1.blend --factory-startup -P scripts/export.py -- [--work DIR] [--no-copy] [--no-save]
                                                                          [--check-render PNG]

Never saves over the source .blend: it only writes a copy, lcd-display-1.optimised.blend, next to it (unless --no-save).
Paths come from this script's location:
  textures/lcd-display-1_{silver,graphite}_{basecolor,mr}.png  baked atlases (embedded in the GLB)
  WORK/lcd-display-1.glb   WORK defaults to a new temp dir
  3d-web/public/lcd-display-1.glb (unless --no-copy). Run 3d-web/build.sh afterwards for the ?v= hash.
  --check-render PNG: re-import the GLB into an empty scene and render a small EEVEE front 3/4 view to PNG.

What it does:
  1. drops LCD1_Stage (camera, lights); applies the BEVEL modifiers; un-parents with transforms kept and applies them,
     so the 4 deg head tilt is baked into the vertices
  2. drops never-seen faces: the back caps of the OSD buttons, power button and LED (inside the bezel)
  3. only Silver_Plastic and Graphite_Plastic vary over the surface (10 cm colour / roughness noise): those two are
     baked. Their sub-mm bump (noise scale 2600-9000) is far below a texel, so no normal map (it would be noise).
     Button_Plastic, Black_Plastic and Nickel lose their bump / tiny roughness noise and become factor materials.
     Bake = emission rewire (colour and roughness sources -> Emission, EMIT bake), plus AO, part of it in the colour.
     Metallic is constant per material, packed in B of the metal-roughness texture.
  4. joins the static parts into 'Body'; keeps 'Display' (0-1 UV, plain dark gloss), 'Power Button', 'Power LED'
  5. moves the origin to the base footprint centre, floor at z=0 (glTF: y=0, front +Z)
"""
import bpy, bmesh, math, os, sys, time, shutil, tempfile
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.dirname(HERE)
TEX = os.path.join(MODEL, 'textures')
REPO = os.path.normpath(os.path.join(MODEL, '..', '..', '..'))
PUBLIC = os.path.join(REPO, '3d-web', 'public')
NAME = 'lcd-display-1'
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def arg(flag, default=None):
    return argv[argv.index(flag) + 1] if flag in argv else default


WORK = os.path.abspath(arg('--work') or tempfile.mkdtemp(prefix='lcd1-export-'))
os.makedirs(WORK, exist_ok=True)
os.makedirs(TEX, exist_ok=True)
GLB = os.path.join(WORK, NAME + '.glb')

PFX = 'LCD1_'
ROOT_NAME = 'LCD Display 1'
KEEP = {PFX + 'Screen': 'Display', PFX + 'Power_Button': 'Power Button', PFX + 'LED': 'Power LED'}
BACKCAP = {PFX + 'Buttons': 3.0, PFX + 'Power_Button': 3.0, PFX + 'LED': 2.5}   # mm behind the bezel face
# atlas key -> (procedural material, size)
BAKE = {'silver': (PFX + 'Silver_Plastic', 1024), 'graphite': (PFX + 'Graphite_Plastic', 1024)}
FLATTEN = [PFX + 'Button_Plastic', PFX + 'Black_Plastic', PFX + 'Nickel']
AO_DISTANCE = 0.02         # m
AO_IN_COLOR = 0.5          # share of the occlusion multiplied into the base colour (linear)
COL_SAMPLES, AO_SAMPLES = 8, 64
BAKE_MARGIN = 4

T0 = time.time()
D = bpy.data
scene = bpy.context.scene
vl = bpy.context.view_layer


def log(*a):
    print('[export %6.1fs]' % (time.time() - T0), *a, flush=True)


def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


def deselect():
    vl.update()
    for o in vl.objects:
        if o:
            o.select_set(False)


def model_objects():
    return list(D.collections[PFX + 'Model'].all_objects)


# ---------------------------------------------------------------- 1. clean-up, modifiers, transforms
stage = D.collections.get(PFX + 'Stage')
if stage:
    for o in list(stage.all_objects):
        D.objects.remove(o)
    D.collections.remove(stage)
for o in list(D.objects):
    if o not in model_objects():
        D.objects.remove(o)
for o in model_objects():
    o.hide_set(False)
    o.hide_viewport = o.hide_render = o.hide_select = False
vl.update()
meshes = [o for o in model_objects() if o.type == 'MESH']
for o in meshes:
    if o.data.users > 1:
        o.data = o.data.copy()
    if o.modifiers:
        deselect(); o.select_set(True); vl.objects.active = o
        for m in list(o.modifiers):
            bpy.ops.object.modifier_apply(modifier=m.name)
TRIS0 = sum(tris(o) for o in meshes)
log('start', len(meshes), 'meshes', TRIS0, 'tris (modifiers applied)')

# head-local depth of each vertex before un-parenting (for the back-cap trim): d = local y + PIV_D
for o in meshes:
    mw = o.matrix_world.copy()
    o.parent = None
    o.matrix_world = mw
deselect()
for o in meshes:
    o.select_set(True)
vl.objects.active = meshes[0]

# ---------------------------------------------------------------- 2. never-seen faces (done in head space first)
for name, dmin in BACKCAP.items():
    o = D.objects[name]
    me = o.data
    bm = bmesh.new(); bm.from_mesh(me)
    # mesh coords are head-local: y = (d - 88 mm) * 1e-3
    kill = [f for f in bm.faces if all((v.co.y * 1000 + 88.0) >= dmin for v in f.verts)]
    bmesh.ops.delete(bm, geom=kill, context='FACES')
    bm.to_mesh(me); bm.free(); me.update()
    log('back caps %-18s -%d faces' % (name, len(kill)))

bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
for o in list(model_objects()):
    if o.type == 'EMPTY':
        D.objects.remove(o)
vl.update()

# origin: base footprint centre, floor at z = 0
base = D.objects[PFX + 'Base']
bc = np.array([v.co[:] for v in base.data.vertices])
allz = min(min(v.co.z for v in o.data.vertices) for o in meshes)
shift = Vector(((bc[:, 0].min() + bc[:, 0].max()) / 2, (bc[:, 1].min() + bc[:, 1].max()) / 2, allz))
for o in meshes:
    o.data.transform(Matrix.Translation(-shift))
log('origin shift (mm)', tuple(round(x * 1000, 2) for x in shift))

# ---------------------------------------------------------------- 3a. flatten tiny-detail materials
def bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


for mn in FLATTEN:
    m = D.materials[mn]
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type not in ('BSDF_PRINCIPLED', 'OUTPUT_MATERIAL'):
            nt.nodes.remove(n)

# ---------------------------------------------------------------- 3b. join static parts
keep_objs = {D.objects[k] for k in KEEP}
static = [o for o in meshes if o not in keep_objs]
# the silver and graphite faces each get one atlas, so the joined Body carries both
deselect()
body = D.objects[PFX + 'Rear_Cover']
for o in static:
    o.select_set(True)
vl.objects.active = body
bpy.ops.object.join()
body.name = 'Body'
for old, new in KEEP.items():
    D.objects[old].name = new
for o in model_objects():
    o.data.name = o.name
meshes = [o for o in model_objects() if o.type == 'MESH']
log('nodes', sorted(o.name for o in meshes))

# merge coincident verts per material island and drop loose bits
deselect(); body.select_set(True); vl.objects.active = body
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.delete_loose()
bpy.ops.object.mode_set(mode='OBJECT')

# ---------------------------------------------------------------- 3c. atlases: unwrap, bake, rewire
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
    scene.world = D.worlds.new('World')
scene.world.light_settings.distance = AO_DISTANCE
scene.cycles.use_denoising = False
scene.tool_settings.use_uv_select_sync = False
scene.tool_settings.mesh_select_mode = (False, False, True)
dummy = D.images.new('bake_dummy', 16, 16)

me = body.data
while me.uv_layers:
    me.uv_layers.remove(me.uv_layers[0])
uvl = me.uv_layers.new(name='UVMap')
uvl.data.foreach_set('uv', np.zeros(len(me.loops) * 2, np.float32))


def px(im):
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(a)
    return a.reshape(im.size[1], im.size[0], 4)


def srgb_to_lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def unwrap(src_mat, S):
    """Smart-project + pack only the faces of src_mat into the 0-1 square (other faces keep their UVs)."""
    idx = {i for i, m in enumerate(me.materials) if m and m.name == src_mat}
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(me)
    for f in bm.faces:
        f.select = False
    for f in bm.faces:
        if f.material_index in idx:
            f.select = True
    bmesh.update_edit_mesh(me)
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method='FRACTION', margin=(BAKE_MARGIN + 2) / S)
    bpy.ops.object.mode_set(mode='OBJECT')
    uv = np.empty(len(me.loops) * 2, np.float64)
    me.uv_layers['UVMap'].data.foreach_get('uv', uv)
    uv = uv.reshape(-1, 2)
    a2 = a3 = 0.0
    for p in me.polygons:
        if p.material_index in idx:
            q = uv[p.loop_start:p.loop_start + p.loop_total]
            a2 += abs(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1])) / 2
            a3 += p.area
    return a2, a3


def set_bake_target(target_mat, im):
    for m in me.materials:
        nt = m.node_tree
        n = nt.nodes.get('BAKE_IMG') or nt.nodes.new('ShaderNodeTexImage')
        n.name = 'BAKE_IMG'
        n.image = im if m.name == target_mat else dummy
        for x in nt.nodes:
            x.select = False
        n.select = True
        nt.nodes.active = n


def emit_rewire(m, input_name):
    """Point the material output at an Emission shader fed by whatever drives BSDF.<input_name>."""
    nt = m.node_tree
    b = bsdf(m)
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    em = nt.nodes.get('BAKE_EMIT') or nt.nodes.new('ShaderNodeEmission')
    em.name = 'BAKE_EMIT'
    em.inputs['Strength'].default_value = 1.0
    for l in list(em.inputs['Color'].links):
        nt.links.remove(l)
    src = b.inputs[input_name]
    if src.is_linked:
        nt.links.new(src.links[0].from_socket, em.inputs['Color'])
    else:
        v = src.default_value
        em.inputs['Color'].default_value = (v[0], v[1], v[2], 1) if hasattr(v, '__len__') else (v, v, v, 1)
    nt.links.new(em.outputs[0], out.inputs['Surface'])


def emit_restore(m):
    nt = m.node_tree
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    nt.links.new(bsdf(m).outputs[0], out.inputs['Surface'])
    if 'BAKE_EMIT' in nt.nodes:
        nt.nodes.remove(nt.nodes['BAKE_EMIT'])


def bake(kind, samples, **kw):
    scene.cycles.samples = samples
    bk = scene.render.bake
    bk.margin, bk.use_selected_to_active, bk.use_clear, bk.target = BAKE_MARGIN, False, False, 'IMAGE_TEXTURES'
    deselect(); body.select_set(True); vl.objects.active = body
    bpy.ops.object.bake(type=kind, margin=BAKE_MARGIN, use_clear=False, **kw)


baked = {}
for key, (src_mat, S) in BAKE.items():
    a2, a3 = unwrap(src_mat, S)
    log('atlas %-9s %d px  %.3f m2  fill %.0f%%  %.2f px/mm' % (key, S, a3, a2 * 100, S * math.sqrt(a2 / a3) / 1000))
    m = D.materials[src_mat]
    b = bsdf(m)
    metal = b.inputs['Metallic'].default_value
    imgs = {}
    for ch, inp, cs in (('col', 'Base Color', 'sRGB'), ('rough', 'Roughness', 'Non-Color')):
        im = D.images.new(key + '_' + ch, S, S, alpha=True, float_buffer=True)
        im.colorspace_settings.name = 'Linear Rec.709' if ch == 'col' else 'Non-Color'
        im.generated_color = (0, 0, 0, 0)
        set_bake_target(src_mat, im)
        emit_rewire(m, inp)
        bake('EMIT', COL_SAMPLES)
        emit_restore(m)
        imgs[ch] = im
    ao = D.images.new(key + '_ao', S, S, alpha=True, float_buffer=True)
    ao.colorspace_settings.name = 'Non-Color'
    ao.generated_color = (0, 0, 0, 0)
    set_bake_target(src_mat, ao)
    bake('AO', AO_SAMPLES)
    c, r, a = px(imgs['col']), px(imgs['rough']), px(ao)
    mask = (c[:, :, 3] > 0.5) & (a[:, :, 3] > 0.5)
    lin = c[:, :, :3] * (1 - AO_IN_COLOR + AO_IN_COLOR * a[:, :, :1])
    out = lin_to_srgb(lin)
    out[~mask] = out[mask].mean(0)
    rough = r[:, :, 0].copy()
    rough[~mask] = rough[mask].mean()
    files = {}
    for ch, rgb, cs in (('basecolor', out, 'sRGB'),
                        ('mr', np.stack([np.ones_like(rough), rough, np.full_like(rough, metal)], -1), 'Non-Color')):
        fin = D.images.new(NAME + '_' + key + '_' + ch, S, S, alpha=False)
        fin.colorspace_settings.name = cs
        rgba = np.ones((S, S, 4), np.float32)
        rgba[:, :, :3] = rgb
        fin.pixels.foreach_set(rgba.reshape(-1))
        fin.filepath_raw = os.path.join(TEX, fin.name + '.png')
        fin.file_format = 'PNG'
        fin.save()
        files[ch] = fin
    log('baked %s: colour mean %s  rough %.3f..%.3f  metal %.2f  AO mean %.2f' % (
        key, out[mask].mean(0).round(3), rough[mask].min(), rough[mask].max(), metal, float(a[mask][:, 0].mean())))
    for im in (imgs['col'], imgs['rough'], ao):
        D.images.remove(im)
    baked[key] = (m, files, metal)

for m in me.materials:
    if 'BAKE_IMG' in m.node_tree.nodes:
        m.node_tree.nodes.remove(m.node_tree.nodes['BAKE_IMG'])
D.images.remove(dummy)

# rewire the two baked materials to image textures (same names, so nothing else changes)
for key, (m, files, metal) in baked.items():
    nt = m.node_tree
    b = bsdf(m)
    for n in list(nt.nodes):
        if n.type not in ('BSDF_PRINCIPLED', 'OUTPUT_MATERIAL'):
            nt.nodes.remove(n)
    tc = nt.nodes.new('ShaderNodeTexImage'); tc.image = files['basecolor']
    nt.links.new(tc.outputs['Color'], b.inputs['Base Color'])
    tm = nt.nodes.new('ShaderNodeTexImage'); tm.image = files['mr']
    sep = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(tm.outputs['Color'], sep.inputs['Color'])
    nt.links.new(sep.outputs['Green'], b.inputs['Roughness'])
    nt.links.new(sep.outputs['Blue'], b.inputs['Metallic'])

# ---------------------------------------------------------------- 4. kept nodes: Display, Power Button, Power LED
disp = D.objects['Display']
assert len(disp.data.polygons) == 1 and len(disp.data.uv_layers) == 1, 'Display must stay one quad with one UV'
dm = D.materials.new('Display')
dm.use_nodes = True
b = bsdf(dm)
b.inputs['Base Color'].default_value = (0.01, 0.01, 0.011, 1)
b.inputs['Roughness'].default_value = 0.15
b.inputs['Metallic'].default_value = 0.0
disp.data.materials.clear()
disp.data.materials.append(dm)
for nm in ('Power Button', 'Power LED'):
    o = D.objects[nm]
    while o.data.uv_layers:
        o.data.uv_layers.remove(o.data.uv_layers[0])
    deselect(); o.select_set(True); vl.objects.active = o
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')

root = D.objects.new(ROOT_NAME, None)
D.collections[PFX + 'Model'].objects.link(root)
for o in meshes:
    mw = o.matrix_world.copy()
    o.parent = root
    o.matrix_world = mw
bpy.ops.outliner.orphans_purge(do_recursive=True)

if '--no-save' not in argv:
    opt = os.path.join(MODEL, NAME + '.optimised.blend')
    bpy.ops.wm.save_as_mainfile(filepath=opt, copy=True)
    log('saved copy', opt)

# ---------------------------------------------------------------- 5. export
deselect()
for o in model_objects():
    o.select_set(True)
vl.objects.active = root
bpy.ops.export_scene.gltf(filepath=GLB, export_format='GLB', use_selection=True, export_apply=False, export_yup=True,
                          export_materials='EXPORT', export_image_format='AUTO', export_texcoords=True,
                          export_normals=True, export_draco_mesh_compression_enable=True,
                          export_draco_mesh_compression_level=6, export_draco_position_quantization=16,
                          export_draco_normal_quantization=10, export_draco_texcoord_quantization=14,
                          export_extras=False, export_cameras=False, export_lights=False, export_animations=False)
meshes = [o for o in model_objects() if o.type == 'MESH']
TRIS1 = sum(tris(o) for o in meshes)
log('EXPORTED', GLB, os.path.getsize(GLB), 'bytes', TRIS1, 'tris (was %d)' % TRIS0)
for o in sorted(meshes, key=tris, reverse=True):
    log('  %-14s %6d tris  mats %s' % (o.name, tris(o), [m.name for m in o.data.materials if m]))
if '--no-copy' not in argv:
    shutil.copy2(GLB, os.path.join(PUBLIC, NAME + '.glb'))
    log('COPIED', os.path.join(PUBLIC, NAME + '.glb'))

# ---------------------------------------------------------------- optional check render of the GLB
chk = arg('--check-render')
if chk:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=GLB)
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_x, sc.render.resolution_y = 900, 900
    sc.view_settings.view_transform = 'Standard'
    w = bpy.data.worlds.new('w'); sc.world = w
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.32, 0.33, 0.35, 1)
    w.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.8
    bpy.ops.mesh.primitive_plane_add(size=4)
    fm = bpy.data.materials.new('floor'); fm.use_nodes = True
    fm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.25, 0.26, 0.28, 1)
    bpy.context.object.data.materials.append(fm)
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(-35))
    sc.collection.objects.link(sun)
    area = bpy.data.objects.new('fill', bpy.data.lights.new('fill', 'AREA'))
    area.data.energy, area.data.size = 60, 1.0
    area.location = (0.6, -0.8, 0.6)
    sc.collection.objects.link(area)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    cam.data.lens = 50
    cam.location = (-0.55, -0.85, 0.45)
    sc.collection.objects.link(cam)
    tgt = bpy.data.objects.new('tgt', None); tgt.location = (0.0, 0.0, 0.19)
    sc.collection.objects.link(tgt)
    cn = cam.constraints.new('TRACK_TO'); cn.target = tgt; cn.track_axis = 'TRACK_NEGATIVE_Z'; cn.up_axis = 'UP_Y'
    sc.camera = cam
    sc.render.filepath = chk
    bpy.ops.render.render(write_still=True)
    log('RENDERED', chk)
