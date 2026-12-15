"""Optimise, bake and export the SGI Indigo2 (teal) + CM2198MSG monitor, keyboard and mouse as a Draco + WebP GLB.

  blender -b <COPY of sgi-indigo2.blend> --factory-startup --python scripts/export.py -- [--work DIR] [--no-copy] [--check-render]

The script never saves the .blend (it rewires materials and joins objects in the open file), so it is safe on the
source file too, but a copy is the habit. Paths come from this script's location, not the .blend's:
  textures/sgi-indigo2_{case,monitor,peripherals}_basecolor.png   baked atlases (embedded in the GLB as WebP)
  WORK/sgi-indigo2.glb                                            WORK defaults to a new temp dir
  3d-web/public/sgi-indigo2.glb (unless --no-copy). Run 3d-web/build.sh afterwards for the ?v= hash.
  --check-render: re-import the GLB into an empty scene and render renders/final/glb_preview.png.

What it does:
  1. drops collection 'sgi-indigo2_render' (cameras, lights, floor); exports only the 'sgi-indigo2' hierarchy
  2. decal trim: printed decals are closed slabs 0.1-0.25 mm proud and 0.1-0.4 mm embedded. In the decal objects
     below, faces of print materials that do not face outward and lie within 0.6 mm of the host surface (bottoms,
     side walls) or lie fully inside the host are deleted; every outward-facing top is kept. Host = all other faces.
  3. every LED object gets its own material copy (<object>_mat) so the scene can light each LED on its own
  4. joins static detail into the named parts the scene wiring uses (see MERGE); the kept names are in KEEP
  5. three atlases, one per group (case teal / monitor granite / peripherals granite): smart-project UVs on those
     faces only, Cycles bake of base colour (16 samples, averages the sub-mm noise) and AO (light share in colour).
     All other materials stay plain factor materials (they are flat colours in the source).
     The teal's 0.3 mm noise bump and the granite's sub-mm speckle are below a texel at web sizes: they average out.
  6. one UV set per mesh (UVMap), monitor_screen keeps its own 0..1 UVs and material 'screen_glass'
  7. glTF +Y up: front faces +Z, floor at y=0, origin = case footprint centre (the root empty sits there already)
"""
import bpy, bmesh, math, os, sys, time, shutil, tempfile
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.dirname(HERE)
TEX = os.path.join(MODEL, 'textures')
REPO = os.path.normpath(os.path.join(MODEL, '..', '..', '..'))
PUBLIC = os.path.join(REPO, '3d-web', 'public')
NAME = 'sgi-indigo2'
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def arg(flag, default=None):
    return argv[argv.index(flag) + 1] if flag in argv else default


WORK = os.path.abspath(arg('--work') or tempfile.mkdtemp(prefix='sgi-export-'))
os.makedirs(WORK, exist_ok=True)
os.makedirs(TEX, exist_ok=True)
GLB = os.path.join(WORK, NAME + '.glb')

DECAL_OBJS = ['keyboard_legends', 'rear_labels', 'monitor_rear_print', 'monitor_strip_print', 'logo_indigo2',
              'keyboard_badge', 'monitor_wordmark', 'keyboard_feet', 'mouse_details']
PRINT_MATS = {'print_black', 'print_cream', 'print_dark', 'print_legend', 'label_white'}
DECAL_NEAR = 0.0006        # m: a non-outward print face this close to the host is never visible
DECAL_DEEP = 0.001         # m: a print face fully inside the host (down to this depth) is never visible

LED_OBJS = ['power_led', 'bay_525_led', 'floppy_bay_led', 'system_disk_bay_led', 'monitor_led_power',
            'monitor_led_status', 'keyboard_leds']
MERGE = {
    'case': ['hex_grilles', 'badge_cube', 'wordmark_siliconGraphics', 'rear_panel', 'rear_fan', 'rear_ports',
             'rear_labels'],
    'monitor_body': ['monitor_tilt', 'monitor_ports', 'monitor_control_strip', 'monitor_badge', 'monitor_wordmark',
                     'monitor_strip_print', 'monitor_rear_print'],
    'monitor_base': ['monitor_swivel'],
    'keyboard': ['keyboard_keys', 'keyboard_legends', 'keyboard_badge', 'keyboard_feet', 'keyboard_cable_boot'],
    'mouse': ['mouse_details'],
}
KEEP = ['sgi-indigo2', 'case', 'bezel', 'logo_indigo2', 'power_button', 'reset', 'power_led',
        'bay_525', 'bay_525_led', 'bay_525_eject', 'floppy_bay', 'floppy_bay_led', 'floppy_bay_eject',
        'system_disk_bay', 'system_disk_bay_led', 'stand', 'stand_wedge_L', 'stand_wedge_R',
        'monitor', 'monitor_base', 'monitor_body', 'monitor_screen', 'monitor_power_button', 'monitor_led_power',
        'monitor_led_status', 'keyboard', 'keyboard_leds', 'mouse', 'mouse_button_L', 'mouse_button_M',
        'mouse_button_R', 'cable_keyboard', 'cable_mouse', 'cable_video', 'cable_power', 'cable_monitor_power']
# atlas key -> (objects, procedural material baked, size, roughness)
GROUPS = {
    'case': (['case', 'bezel', 'power_button', 'stand_wedge_L', 'stand_wedge_R'], 'indigo2_teal', 2048, 0.55),
    'monitor': (['monitor_body', 'monitor_base', 'monitor_power_button'], 'peripheral_granite', 2048, 0.6),
    'peripherals': (['keyboard', 'mouse', 'mouse_button_L', 'mouse_button_M', 'mouse_button_R', 'cable_keyboard',
                     'cable_mouse', 'cable_video'], 'peripheral_granite', 1024, 0.6),
}
WEBP_QUALITY = 90
AO_DISTANCE = 0.03         # m
AO_IN_COLOR = 0.5          # share of the occlusion multiplied into the base colour (linear)
COL_SAMPLES, AO_SAMPLES = 16, 64
BAKE_MARGIN = 4            # px; packing margin is 6 px. Thousands of small islands (ribs, wells): wider margins halve the fill

T0 = time.time()
D = bpy.data
scene = bpy.context.scene
vl = bpy.context.view_layer
assert scene.name == 'sgi-indigo2', scene.name


def log(*a):
    print('[export %6.1fs]' % (time.time() - T0), *a, flush=True)


def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


def model_objects():
    return list(D.collections['sgi-indigo2'].all_objects)


def deselect():
    for o in vl.objects:
        o.select_set(False)


# ---------------------------------------------------------------- 1. scene clean-up
rig = D.collections.get('sgi-indigo2_render')
if rig:
    for o in list(rig.all_objects):
        D.objects.remove(o)
    D.collections.remove(rig)
for o in list(D.objects):
    if o not in model_objects():
        D.objects.remove(o)
for o in model_objects():
    assert not o.modifiers, o.name
    o.hide_set(False)
    o.hide_viewport = False
    o.hide_render = False
    o.hide_select = False
vl.update()
meshes0 = [o for o in model_objects() if o.type == 'MESH']
TRIS0 = sum(tris(o) for o in meshes0)
log('start', len(meshes0), 'meshes', TRIS0, 'tris')

# ---------------------------------------------------------------- 2. decal trim
decal_set = set(DECAL_OBJS)
hv, hp = [], []
for o in meshes0:
    me = o.data
    names = [m.name if m else '' for m in me.materials]
    co = np.empty(len(me.vertices) * 3, np.float64)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    M = np.array(o.matrix_world)
    co = co @ M[:3, :3].T + M[:3, 3]
    base = sum(len(v) for v in hv)
    hv.append(co)
    for p in me.polygons:
        if o.name in decal_set and names[p.material_index] in PRINT_MATS:
            continue
        hp.append([base + v for v in p.vertices])
hv = np.concatenate(hv)
host = BVHTree.FromPolygons([Vector(v) for v in hv], hp, all_triangles=False)
log('host BVH', len(hp), 'faces')

decal_report = {}
for name in DECAL_OBJS:
    o = D.objects[name]
    me = o.data
    names = [m.name if m else '' for m in me.materials]
    mw = o.matrix_world
    m3 = mw.to_3x3()
    before = tris(o)
    bm = bmesh.new(); bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    sd = {}

    def signed(v):
        if v.index not in sd:
            w = mw @ v.co
            loc, nrm, idx, dist = host.find_nearest(w, 0.01)
            sd[v.index] = (None, None) if loc is None else ((w - loc).dot(nrm), nrm)
        return sd[v.index]

    kill, tops_before, tops_after = [], 0, 0
    for f in bm.faces:
        if names[f.material_index] not in PRINT_MATS:
            continue
        c = mw @ f.calc_center_median()
        loc, nh, idx, dist = host.find_nearest(c, 0.01)
        if loc is None:
            continue
        nf = (m3 @ f.normal).normalized()
        dot = nf.dot(nh)
        s = [signed(v)[0] for v in f.verts]
        if any(x is None for x in s):
            continue
        outward = dot >= 0.5
        tops_before += outward
        inside = max(s) < 0 and min(s) > -DECAL_DEEP
        near = max(abs(x) for x in s) <= DECAL_NEAR
        if inside or (near and not outward):
            kill.append(f)
        else:
            tops_after += outward
    bmesh.ops.delete(bm, geom=kill, context='FACES_ONLY')
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context='VERTS')
    loose_e = [e for e in bm.edges if not e.link_faces]
    bmesh.ops.delete(bm, geom=loose_e, context='EDGES')
    bm.to_mesh(me); bm.free(); me.update()
    decal_report[name] = (before, tris(o), tops_before, tops_after)
    log('decal %-20s tris %6d -> %6d  outward faces %d kept %d' % (name, before, tris(o), tops_before, tops_after))

# ---------------------------------------------------------------- 3. LED materials: one per LED object
for name in LED_OBJS:
    o = D.objects[name]
    for slot in o.material_slots:
        if slot.material and slot.material.name.startswith('led_'):
            m = slot.material.copy()
            m.name = name + '_mat'
            slot.link = 'DATA'
            slot.material = m

# ---------------------------------------------------------------- 4. join static detail into the named parts
for target, parts in MERGE.items():
    deselect()
    t = D.objects[target]
    for p in parts:
        D.objects[p].select_set(True)
    t.select_set(True)
    vl.objects.active = t
    bpy.ops.object.join()
    log('joined', parts, '->', target)
for o in model_objects():
    if o.type == 'MESH':
        o.data.name = o.name
names_now = sorted(o.name for o in model_objects())
assert names_now == sorted(KEEP), (set(names_now) ^ set(KEEP))
meshes = [o for o in model_objects() if o.type == 'MESH']

# ---------------------------------------------------------------- 5. atlases: unwrap, bake, rewire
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


def set_bake_target(mats, target_mat, im):
    """Every material gets an active BAKE_IMG node; the baked material points at im, all others at the dummy."""
    for m in mats:
        nt = m.node_tree
        n = nt.nodes.get('BAKE_IMG') or nt.nodes.new('ShaderNodeTexImage')
        n.name = 'BAKE_IMG'
        n.image = im if m.name == target_mat else dummy
        for x in nt.nodes:
            x.select = False
        n.select = True
        nt.nodes.active = n


def bake(objs, kind, samples, **kw):
    scene.cycles.samples = samples
    bk = scene.render.bake
    bk.margin, bk.use_selected_to_active, bk.use_clear, bk.target = BAKE_MARGIN, False, False, 'IMAGE_TEXTURES'
    deselect()
    for o in objs:
        o.select_set(True)
    vl.objects.active = objs[0]
    bpy.ops.object.bake(type=kind, margin=BAKE_MARGIN, use_clear=False, **kw)


def px(im):
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(a)
    return a.reshape(im.size[1], im.size[0], 4)


def srgb_to_lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


density = {}
atlas_mats = {}
for key, (onames, src_mat, S, rough) in GROUPS.items():
    objs = [D.objects[n] for n in onames]
    # UVs: one 'UVMap' per mesh, zero everywhere, then smart-project + pack only the faces of src_mat
    for o in objs:
        me = o.data
        while me.uv_layers:
            me.uv_layers.remove(me.uv_layers[0])
        uv = me.uv_layers.new(name='UVMap')
        uv.data.foreach_set('uv', np.zeros(len(me.loops) * 2, np.float32))
    deselect()
    for o in objs:
        o.select_set(True)
    vl.objects.active = objs[0]
    bpy.ops.object.mode_set(mode='EDIT')
    for o in objs:
        bm = bmesh.from_edit_mesh(o.data)
        idx = [i for i, m in enumerate(o.data.materials) if m and m.name == src_mat]
        for f in bm.faces:          # deselect everything first: deselecting a face also drops its shared verts
            f.select = False
        for f in bm.faces:
            if f.material_index in idx:
                f.select = True
        bmesh.update_edit_mesh(o.data)
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.select_all(action='SELECT')     # no sync select: only the selected (atlas) faces are in UV space
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method='FRACTION', margin=(BAKE_MARGIN + 2) / S)
    # the first pack leaves some faces (big concave n-gons such as the keyboard deck) with zero UV area:
    # give each of those its own planar projection before scaling and packing
    fixed = 0
    for o in objs:
        bm = bmesh.from_edit_mesh(o.data)
        ul = bm.loops.layers.uv.active
        for f in bm.faces:
            if not f.select:
                continue
            q = [l[ul].uv.copy() for l in f.loops]
            a = 0.5 * abs(sum(q[i].x * q[i - 1].y - q[i - 1].x * q[i].y for i in range(len(q))))
            if a > 1e-10:
                continue
            nrm = f.normal if f.normal.length > 0 else Vector((0, 0, 1))
            t = nrm.orthogonal().normalized()
            bt = nrm.cross(t).normalized()
            for l in f.loops:
                l[ul].uv = (l.vert.co.dot(t) + 5.0 + fixed, l.vert.co.dot(bt) + 5.0)   # own spot: no overlap
            fixed += 1
        bmesh.update_edit_mesh(o.data)
    log('atlas %s: %d faces re-projected' % (key, fixed))
    if fixed:
        bpy.ops.uv.select_all(action='SELECT')
        bpy.ops.uv.average_islands_scale()
        bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method='FRACTION', margin=(BAKE_MARGIN + 2) / S)
    bpy.ops.object.mode_set(mode='OBJECT')
    # texel density over the atlas faces
    a2 = a3 = z3 = 0.0
    lo, hi = np.array([9.0, 9.0]), np.array([-9.0, -9.0])
    for o in objs:
        me = o.data
        idx = {i for i, m in enumerate(me.materials) if m and m.name == src_mat}
        uv = np.empty(len(me.loops) * 2, np.float64)
        me.uv_layers['UVMap'].data.foreach_get('uv', uv)
        uv = uv.reshape(-1, 2)
        sc = np.array(o.matrix_world.to_scale())
        for p in me.polygons:
            if p.material_index not in idx:
                continue
            q = uv[p.loop_start:p.loop_start + p.loop_total]
            lo, hi = np.minimum(lo, q.min(0)), np.maximum(hi, q.max(0))
            ua = abs(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1])) / 2
            a2 += ua
            a3 += p.area * abs(sc[0] * sc[1] * sc[2]) ** (2 / 3)
            z3 += p.area * (ua < 1e-12)
    density[key] = S * math.sqrt(a2 / a3) / 1000 if a3 else 0
    log('atlas %-12s %d px  %.2f m2  uv fill %.0f%%  %.2f px/mm  zero-uv area %.4f m2  uv box %s..%s' % (
        key, S, a3, a2 * 100, density[key], z3, lo.round(3), hi.round(3)))

    # bake base colour (sRGB bytes) and AO (non-colour float); alpha marks the baked texels
    mats = {m for o in objs for m in o.data.materials if m}
    col = D.images.new(key + '_col', S, S, alpha=True)
    col.generated_color = (0, 0, 0, 0)
    ao = D.images.new(key + '_ao', S, S, alpha=True, float_buffer=True)
    ao.colorspace_settings.name = 'Non-Color'
    ao.generated_color = (0, 0, 0, 0)
    set_bake_target(mats, src_mat, col)
    bake(objs, 'DIFFUSE', COL_SAMPLES, pass_filter={'COLOR'})
    set_bake_target(mats, src_mat, ao)
    bake(objs, 'AO', AO_SAMPLES)
    c, a = px(col), px(ao)
    mask = (c[:, :, 3] > 0.5) & (a[:, :, 3] > 0.5)
    lin = srgb_to_lin(c[:, :, :3]) * (1 - AO_IN_COLOR + AO_IN_COLOR * a[:, :, :1])
    out = lin_to_srgb(lin)
    out[~mask] = out[mask].mean(0)          # outside the islands: the mean colour, so mips do not darken edges
    fin = D.images.new(NAME + '_' + key + '_basecolor', S, S, alpha=False)
    rgba = np.ones((S, S, 4), np.float32)
    rgba[:, :, :3] = out
    fin.pixels.foreach_set(rgba.reshape(-1))
    fin.filepath_raw = os.path.join(TEX, NAME + '_' + key + '_basecolor.png')
    fin.file_format = 'PNG'
    fin.save()
    log('saved', fin.filepath_raw, 'mean AO %.2f' % float(a[mask][:, 0].mean()))
    D.images.remove(col); D.images.remove(ao)

    am = D.materials.new(NAME + '_' + key)
    am.use_nodes = True
    nt = am.node_tree
    p = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = fin
    nt.links.new(t.outputs['Color'], p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = 0.0
    atlas_mats[key] = (src_mat, am)
    for o in objs:
        for slot in o.material_slots:
            if slot.material and slot.material.name == src_mat:
                slot.material = am

for m in D.materials:
    if m.use_nodes and 'BAKE_IMG' in m.node_tree.nodes:
        m.node_tree.nodes.remove(m.node_tree.nodes['BAKE_IMG'])
D.images.remove(dummy)
for o in meshes:
    if o.name not in {n for g in GROUPS.values() for n in g[0]} and o.name != 'monitor_screen':
        while o.data.uv_layers:
            o.data.uv_layers.remove(o.data.uv_layers[0])
leftover = [o.name for o in meshes for m in o.data.materials if m and m.name in ('indigo2_teal', 'peripheral_granite')]
assert not leftover, leftover
scr = D.objects['monitor_screen']
assert [m.name for m in scr.data.materials] == ['screen_glass'] and len(scr.data.uv_layers) == 1

# ---------------------------------------------------------------- 6. export
deselect()
for o in model_objects():
    o.select_set(True)
vl.objects.active = D.objects['sgi-indigo2']
bpy.ops.export_scene.gltf(filepath=GLB, export_format='GLB', use_selection=True, export_apply=False, export_yup=True,
                          export_materials='EXPORT', export_image_format='WEBP', export_image_quality=WEBP_QUALITY,
                          export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
                          export_draco_position_quantization=16, export_draco_normal_quantization=10,
                          export_draco_texcoord_quantization=14, export_extras=False,
                          export_cameras=False, export_lights=False, export_animations=False)
TRIS1 = sum(tris(o) for o in meshes)
log('EXPORTED', GLB, os.path.getsize(GLB), 'bytes', TRIS1, 'tris (was %d)' % TRIS0, len(meshes), 'mesh nodes',
    'density px/mm', {k: round(v, 2) for k, v in density.items()})
for o in sorted(meshes, key=tris, reverse=True):
    log('  %-24s %6d tris  mats %s' % (o.name, tris(o), [m.name for m in o.data.materials if m]))
if '--no-copy' not in argv:
    shutil.copy2(GLB, os.path.join(PUBLIC, NAME + '.glb'))
    log('COPIED', os.path.join(PUBLIC, NAME + '.glb'))

# ---------------------------------------------------------------- 7. optional preview render of the GLB
if '--check-render' in argv:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=GLB)
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1100
    sc.view_settings.view_transform = 'Standard'
    w = bpy.data.worlds.new('w'); sc.world = w
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.32, 0.33, 0.35, 1)
    w.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.8
    bpy.ops.mesh.primitive_plane_add(size=6)
    fl = bpy.context.object
    fm = bpy.data.materials.new('floor'); fm.use_nodes = True
    fm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.25, 0.26, 0.28, 1)
    fl.data.materials.append(fm)
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(-35))
    sc.collection.objects.link(sun)
    area = bpy.data.objects.new('fill', bpy.data.lights.new('fill', 'AREA'))
    area.data.energy, area.data.size = 150, 1.5
    area.location = (-0.9, -1.0, 1.0)
    sc.collection.objects.link(area)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    cam.data.lens = 45
    cam.location = (0.95, -1.45, 0.95)
    sc.collection.objects.link(cam)
    tgt = bpy.data.objects.new('tgt', None); tgt.location = (0.0, -0.08, 0.2)
    sc.collection.objects.link(tgt)
    cn = cam.constraints.new('TRACK_TO'); cn.target = tgt; cn.track_axis = 'TRACK_NEGATIVE_Z'; cn.up_axis = 'UP_Y'
    sc.camera = cam
    out = os.path.join(MODEL, 'renders', 'final', 'glb_preview.png')
    sc.render.filepath = out
    bpy.ops.render.render(write_still=True)
    log('RENDERED', out)
