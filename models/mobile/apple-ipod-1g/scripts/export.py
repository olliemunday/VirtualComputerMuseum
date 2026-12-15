"""Bake the iPod 1G's procedural materials to PBR atlases and export a Draco + WebP GLB for 3d-web.

  blender -b apple-ipod-1g.blend --factory-startup -P scripts/export.py [-- [--skip-bake] [OUT.glb]]

The .blend is opened, changed in memory only and never saved. Baked maps go to textures/:
  ipod1g_<atlas>_basecolor.png (sRGB) and ipod1g_<atlas>_orm.png (R occlusion, G roughness, B metallic).
--skip-bake rebuilds the atlas materials from those PNGs (same UVs: the unwrap is deterministic) and only exports.
Default output: apple-ipod-1g.glb in the scratch temp dir, copied to 3d-web/public/. Run 3d-web/build.sh afterwards.

Orientation: modelled in metres, origin at the base centre, front at -Y, Z up. export_yup=True gives glTF Y up,
front +Z, base on y = 0. No transforms are applied (every part sits at the root's origin).

Optimisation
  * faces that no outside ray can reach (button side walls in the 0.2 mm gaps, port and insert interiors) are
    deleted; tested with the hold slider at hold-on and hold-off; Wheel (spins), HoldSwitch (slides), Screen and
    Front_Clear are not culled, and Front_Clear counts as see-through for the test
  * one material per mesh node: the stage-2 material slots are baked into four atlases
      body_back 1024, body_front 1024, wheel (Wheel + 5 buttons) 1024, small (hold slider, orange patch, ports) 512
    smart UV project, then island texel weights (WEIGHTS: more for the rear print and top-band print, less for
    the seam plate and wheel well that barely show), then one pack per atlas
  * Screen: plain grey-green LCD material, faintly emissive, no pixel grid (the VM texture replaces it); UVs kept
  * Front_Clear: its two clear materials kept by name, as KHR_materials_transmission + ior, single-sided
  * node names unchanged; Draco geometry (16-bit positions so the 0.1 mm screen pocket and the flush orange
    patch stay put), WebP q90 textures
Traps handled: square bake target is the active image node before unwrapping and correct_aspect=False;
ipodtext.png is re-pointed at the model folder (its //relative path breaks when the .blend is opened elsewhere);
metal base colour is baked through Emission (a Diffuse bake returns base x (1 - metallic)).
"""
import bpy, bmesh, os, sys, math, random, shutil, tempfile
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

NAME = 'apple-ipod-1g'
HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.dirname(HERE)
TEX = os.path.join(MODEL, 'textures')
PUBLIC = os.path.normpath(os.path.join(MODEL, '..', '..', '..', '3d-web', 'public'))
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
SKIP_BAKE = '--skip-bake' in argv
argv = [a for a in argv if not a.startswith('--')]
TMP = tempfile.mkdtemp(prefix='ipod1g-export-')
OUT = os.path.abspath(argv[0]) if argv else os.path.join(TMP, NAME + '.glb')
WEBP_QUALITY = 90
PFX = 'ipod1g_'
AO_DISTANCE = 0.004      # metres
AO_IN_COLOR = 0.3        # share of the AO also multiplied into base colour (three.js applies aoMap to indirect light only)

ATLASES = {  # name -> (objects, size, final material name)
    'body_back': (['Body_Back'], 1024, 'iPod_Body_Back'),
    'body_front': (['Body_Front'], 1024, 'iPod_Body_Front'),
    'wheel': (['Wheel', 'Button_Menu', 'Button_Back', 'Button_Forward', 'Button_PlayPause', 'Button_Select'], 1024,
              'iPod_Wheel_Buttons'),
    'small': (['HoldSwitch', 'HoldSwitch_Indicator', 'Port_FireWire', 'Port_Headphone'], 512, 'iPod_Small_Parts'),
}
NODES = ['Screen', 'Wheel', 'Button_Menu', 'Button_Back', 'Button_Forward', 'Button_PlayPause', 'Button_Select',
         'HoldSwitch', 'HoldSwitch_Indicator', 'Port_FireWire', 'Port_Headphone', 'Body_Front', 'Body_Back', 'Front_Clear']

scene = bpy.context.scene
O = bpy.data.objects
root = O['iPod_1G']
assert {c.name for c in root.children} == set(NODES), sorted(c.name for c in root.children)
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


# ---------------------------------------------------------------- 0. wordmark image path (trap)
img = bpy.data.images['ipodtext.png']
img.filepath = os.path.join(MODEL, 'reference', 'ipodtext.png')
img.reload()
assert os.path.exists(img.filepath) and img.size[0] > 0, 'ipodtext.png did not load'
for n in ('ipod1g_decal_back', 'ipod1g_decal_front', 'ipod1g_decal_logo', 'ipod1g_decal_top'):
    assert bpy.data.images[n].size[0] > 0 and bpy.data.images[n].packed_file, n

# ---------------------------------------------------------------- 1. delete faces never seen from outside
# Moving parts: the Wheel spins (its side walls line up with the button gaps in turn) and the HoldSwitch slides
# 2.15 mm toward +X for hold-off, so neither is culled, and every other face is kept if it is visible with the
# slider in either position.
meshes = [O[n] for n in NODES]
occl = [o for o in meshes if o.name != 'Front_Clear']
NO_CULL = {'Screen', 'Wheel', 'HoldSwitch'}
HOLD_OFF = Vector((0.00215, 0, 0))


def make_bvh(slider_shift):
    verts, polys = [], []
    for o in occl:
        mw, base = o.matrix_world, len(verts)
        off = slider_shift if o.name == 'HoldSwitch' else Vector()
        verts += [mw @ v.co + off for v in o.data.vertices]
        polys += [[base + i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(verts, polys)


bvhs = [make_bvh(Vector()), make_bvh(HOLD_OFF)]
rng = random.Random(7)
DIRS = [Vector((0, 0, 1))]
while len(DIRS) < 257:          # cosine-ish hemisphere set
    z = rng.random()
    r, a = math.sqrt(max(0.0, 1 - z * z)), rng.random() * 2 * math.pi
    DIRS.append(Vector((r * math.cos(a), r * math.sin(a), z)))
culled_tris = 0
for o in occl:
    if o.name in NO_CULL:
        continue
    me = o.data
    me.calc_loop_triangles()
    mw, n3 = o.matrix_world, o.matrix_world.to_3x3()
    seen = set()
    for lt in me.loop_triangles:
        if lt.polygon_index in seen:
            continue
        a, b, c = (mw @ me.vertices[i].co for i in lt.vertices)
        n = (n3 @ lt.normal).normalized()
        t = n.orthogonal().normalized()
        bt = n.cross(t)
        pts = [(a + b + c) / 3, (a * 4 + b + c) / 6, (a + b * 4 + c) / 6, (a + b + c * 4) / 6]
        while len(pts) < 16:
            u, v = rng.random(), rng.random()
            if u + v < 1:
                pts.append(a * u + b * v + c * (1 - u - v))
        if any(bvh.ray_cast(p + n * 2e-6, (t * d.x + bt * d.y + n * d.z).normalized(), 1.0)[0] is None
               for bvh in bvhs for p in pts for d in DIRS):
            seen.add(lt.polygon_index)
    hidden = [p.index for p in me.polygons if p.index not in seen]
    if hidden:
        tris = sum(len(me.polygons[i].vertices) - 2 for i in hidden)
        culled_tris += tris
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in hidden], context='FACES_ONLY')
        loose = [v for v in bm.verts if not v.link_faces]
        bmesh.ops.delete(bm, geom=loose, context='VERTS')
        bm.to_mesh(me)
        bm.free()
        me.update()
        log('culled', o.name, len(hidden), 'faces', tris, 'tris')
log('culled total tris', culled_tris)

# ---------------------------------------------------------------- 2. bake setup
for o in O:
    if o.users_collection and o.users_collection[0].name == 'Render_Setup':
        o.hide_render = True
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.world.light_settings.distance = AO_DISTANCE
bk = scene.render.bake
bk.use_selected_to_active, bk.use_clear, bk.target = False, True, 'IMAGE_TEXTURES'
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
    """Route a Principled input into Emission (channel 'base'/'metal'), or restore the BSDF (None)."""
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


def new_img(name, size, colorspace):
    old = bpy.data.images.get(name)
    if old:
        bpy.data.images.remove(old)
    im = bpy.data.images.new(name, size, size, alpha=False)
    im.colorspace_settings.name = colorspace
    return im


def px(im):
    s = im.size[0]
    a = np.empty(s * s * 4, np.float32)
    im.pixels.foreach_get(a)
    return a.reshape(s, s, 4)


def bake(objs, kind, samples, margin):
    select_only(objs, objs[0])
    scene.cycles.samples = samples
    bk.margin = margin
    bpy.ops.object.bake(type=kind)


def save(im, arr, fname):
    if arr is not None:
        im.pixels.foreach_set(arr.reshape(-1))
    im.filepath_raw = os.path.join(TEX, fname)
    im.file_format = 'PNG'
    im.save()


# texel weights (linear UV scale per island, max over its faces), applied before packing.
# n = world face normal (front is -Y, top +Z, back +Y), mat = stage-2 material name.
WEIGHTS = {
    # front plate: only a 1.5 mm ring shows through the clear skin; rear face carries the small print
    'body_back': lambda n, mat: 0.25 if n.y < -0.9 else (1.6 if n.y > 0.9 else 1.0),
    # wheel-well floor/walls show only through the button gaps; top band carries the port print
    'body_front': lambda n, mat: 0.35 if mat == 'iPod_Wheel_Well' else (2.0 if n.z > 0.9 else 1.0),
    # button and wheel tops carry the legends; side walls are mostly inside the well
    'wheel': lambda n, mat: 1.0 if n.y < -0.7 else 0.5,
}


def weight_islands(o, fn):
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
        w = max(fn((n3 @ f.normal).normalized(), o.material_slots[f.material_index].material.name.split(':', 1)[1])
                for f in faces)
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


# ---------------------------------------------------------------- 3. per atlas: single-user mats, unwrap, bake
for key, (names, S, mat_name) in ATLASES.items():
    objs = [O[n] for n in names]
    copies = {}
    for o in objs:   # materials are shared across atlases (port plastics, white shell): copy per atlas
        for s in o.material_slots:
            if s.material.name not in copies:
                copies[s.material.name] = s.material.copy()
                copies[s.material.name].name = f'{key}:{s.material.name}'
            s.material = copies[s.material.name]
    mats = list(copies.values())
    sq = new_img(f'{PFX}{key}_square', S, 'Non-Color')
    target(mats, sq)                                   # trap 1: square active image before unwrapping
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
    if WEIGHTS.get(key):
        for o in objs:
            weight_islands(o, WEIGHTS[key])
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method='FRACTION', margin=6.0 / S)
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.data.images.remove(sq)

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
        O['Front_Clear'].hide_render = True          # clear skin would grey the white front in the AO
        target(mats, aoi); bake(objs, 'AO', 128, margin); log(key, 'occlusion')
        O['Front_Clear'].hide_render = False
        ao = px(aoi)[:, :, 0]
        c = px(col)
        c[:, :, :3] *= (1.0 - AO_IN_COLOR * (1.0 - ao))[:, :, None]
        c[:, :, 3] = 1.0
        orm = np.ones((S, S, 4), np.float32)
        orm[:, :, 0], orm[:, :, 1], orm[:, :, 2] = ao, px(rgh)[:, :, 0], px(met)[:, :, 0]
        orm_im = new_img(f'{PFX}{key}_orm', S, 'Non-Color')
        save(col, c, fcol)
        save(orm_im, orm, form)
        for im in (met, rgh, aoi):
            bpy.data.images.remove(im)
        log(key, 'saved', fcol, form, S)

    # the one atlas material every part of this atlas now uses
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
    for o in objs:
        me = o.data
        me.materials.clear()
        me.materials.append(am)
        me.polygons.foreach_set('material_index', np.zeros(len(me.polygons), np.int32))
        me.update()

# ---------------------------------------------------------------- 4. Screen and Front_Clear materials
lcd = bpy.data.materials.new('iPod_Screen_LCD_web')
lcd.use_nodes = True
p = principled(lcd.node_tree)
g = tuple(((v / 255) / 12.92 if v / 255 <= 0.04045 else (((v / 255) + 0.055) / 1.055) ** 2.4) for v in (0x85, 0x8C, 0x78))
p.inputs['Base Color'].default_value = (*g, 1)
p.inputs['Roughness'].default_value = 0.6
p.inputs['Emission Color'].default_value = (*g, 1)
p.inputs['Emission Strength'].default_value = 0.1
scr = O['Screen'].data
old = scr.materials[0]
scr.materials.clear()
scr.materials.append(lcd)
old.name = 'iPod_Screen_LCD_procedural'
lcd.name = 'iPod_Screen_LCD'
assert scr.uv_layers and len(scr.uv_layers) == 1
# Front_Clear: KHR_materials_transmission (+ ior), not alpha blend. three.js alpha blend scales the specular by
# the alpha (the gloss would vanish), and only a MeshPhysicalMaterial (which GLTFLoader makes when it sees these
# extensions) can be handed to the scene's clearPlastic overlay (frost.ts screenGlassParts), like the G4's acrylic.
for name, trans, base in (('iPod_Clear_Acrylic', 1.0, 0.97), ('iPod_Clear_Acrylic_Edge', 0.6, 0.9)):
    m = bpy.data.materials[name]
    p = principled(m.node_tree)
    p.inputs['Base Color'].default_value = (base, base, base, 1)
    p.inputs['Transmission Weight'].default_value = trans
    p.inputs['Alpha'].default_value = 1.0
    p.inputs['Roughness'].default_value = 0.03
    p.inputs['IOR'].default_value = 1.49
    m.surface_render_method = 'DITHERED'
    m.use_backface_culling = True     # glTF doubleSided false: the skin has no inner faces to show
# stage-2 fix: the flat front piece below the wheel hole (a 33-gon) carried the edge material and read as a
# lighter patch; every flat front face of the skin gets the front material
fc = O['Front_Clear'].data
front_idx = [s.material.name for s in O['Front_Clear'].material_slots].index('iPod_Clear_Acrylic')
fixed = 0
for pl in fc.polygons:
    if pl.normal.y < -0.99 and pl.center.y < -9.5e-3 and pl.material_index != front_idx:
        pl.material_index = front_idx
        fixed += 1
fc.update()
log('Front_Clear front faces moved to iPod_Clear_Acrylic:', fixed)

# ---------------------------------------------------------------- 5. export the iPod_1G tree
select_only([root] + list(root.children), root)
bpy.ops.export_scene.gltf(
    filepath=OUT, export_format='GLB', use_selection=True, export_apply=True,
    export_yup=True, export_extras=False, export_cameras=False, export_lights=False,
    export_materials='EXPORT', export_image_format='WEBP', export_image_quality=WEBP_QUALITY,
    export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
    export_draco_position_quantization=16, export_draco_normal_quantization=10,
    export_draco_texcoord_quantization=14)

tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes)
mats = sorted({s.material.name for o in meshes for s in o.material_slots if s.material})
log('EXPORTED', OUT, os.path.getsize(OUT) // 1024, 'KB', 'tris', tris, 'materials', len(mats), mats)
for o in meshes:
    log('NODE', o.name, sum(len(p.vertices) - 2 for p in o.data.polygons), 'tris')
if not argv and os.path.isdir(PUBLIC):
    shutil.copy2(OUT, os.path.join(PUBLIC, NAME + '.glb'))
    log('COPIED', os.path.join(PUBLIC, NAME + '.glb'))
