"""Render the exterior panorama, bake the room's textures + lighting, export the GLB.

Run headless:
  blender -b frutiger-aero.blend -P scripts/bake.py -- [--atlas 4096] [--light 2048]
          [--pano 8192] [--pano-samples 256] [--light-samples 768] [--no-save]
  --pano 0 reuses textures/frutiger-aero_sky.jpg.

1. Panorama: the room and the near zone's own objects are hidden (their shadows kept) and FA_PanoCam
   renders an equirectangular 360 view of the modelled landscape under the physical sky FA_Sky + sun
   (Cycles, denoised, Khronos PBR Neutral view baked in: the JPEG is shown unlit and not tone-mapped)
   -> textures/frutiger-aero_sky.jpg. --pano-only stops after it.
1b. Near zone (FA_Near): the terrain gets top-down Cycles renders of the lit meadow (grass, flowers, shadows)
   as unlit textures; instanced grass / flowers, shrubs, rocks and trees get their lighting baked into
   vertex colours (unlit: albedo x COLOR_0); Water_Lake shows the panorama's own lake (emissive). The near
   textures are written scene-linear x exposure (view Standard), so the app's Neutral tone mapping
   (near identity below ~0.75, the default) turns them into the panorama's colours.
2. Room atlases (Floor, Shell, Props): parts are joined per atlas, unwrapped into 'BakeUV' and baked:
   basecolor, normal, ORM (AO, roughness, metallic), emission, and diffuse lighting (direct +
   indirect from the sun/sky through the open windows, the ring light, LEDs and aurora panel; glass
   hidden; the meadow and lake outside bounce light in). The lighting is denoised (coverage-masked blur,
   edge-stopped so sun patches stay sharp). lightmap = basecolor * lighting * K + emission, stored as
   the glTF emissive map, with K set so the white walls read ~0.7 (headroom for the sun patches).
3. Export collection FA_Export: baked parts (same names/origins as the source), glass (Glass*),
   fishbowl water, ring lights (plain emissive), the aurora screen (emissive image), the near zone
   (TerrainNear_*, Water_Lake, Near* instanced plants via EXT_mesh_gpu_instancing, NearShrub_*,
   NearRock_*, NearTree_*) and SkyDome (inward sphere r = 38 m round the pano point,
   KHR_materials_unlit) -> 3d-web/public/frutiger-aero.glb; the near-zone materials are then patched
   to KHR_materials_unlit (alpha MASK for foliage).
"""
import bpy, bmesh, sys, os, math, time, subprocess
import numpy as np
from mathutils import Matrix, Vector

ROOT = '/Volumes/Extreme Pro/Projects/Virtual iMac/models/scenes/frutiger-aero'
TEX = ROOT + '/textures'
GLB = '/Volumes/Extreme Pro/Projects/Virtual iMac/3d-web/public/frutiger-aero.glb'
os.makedirs(TEX, exist_ok=True)

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def arg(name, default):
    if name in argv:
        return type(default)(argv[argv.index(name) + 1])
    return default


S = arg('--atlas', 4096)
SL = arg('--light', S // 2)
PANO = arg('--pano', 8192)
PANO_SAMPLES = arg('--pano-samples', 24)
LIGHT_SAMPLES = arg('--light-samples', 384)
SAVE = '--no-save' not in argv
PANO_AT = Vector((0.0, -1.5, 1.4))
DOME_R = 38.0
ATLASES = ('Shell', 'Floor', 'Props', 'Plants')
ATLAS_SIZE = {'Plants': 2048}
PANO_EXPOSURE = arg('--pano-exposure', -0.6)
PANO_VIEW = 'Khronos PBR Neutral'
NEAR_RES = arg('--near', 2048)
PANO_ONLY = '--pano-only' in argv
EMIT_STRENGTH = 1.25        # lightmap stored /1.25: 8-bit headroom for sunlit floor (KHR_materials_emissive_strength)
T0 = time.time()

scene = bpy.context.scene
vl = scene.view_layers[0]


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

C_ROOM = bpy.data.collections['FA_Room']
C_EXT = bpy.data.collections['FA_Exterior']
C_NEAR = bpy.data.collections['FA_Near']
NEAR = list(C_NEAR.objects)
ROOM_OBJS = [o for o in C_ROOM.objects]

# clean a previous run
old = bpy.data.collections.get('FA_Export')
if old:
    for o in list(old.objects):
        me = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if me is not None and me.users == 0:
            bpy.data.meshes.remove(me)
    bpy.data.collections.remove(old)
for o in ROOM_OBJS:
    if o.name.endswith('_src'):
        o.name = o.name[:-4]
exp = bpy.data.collections.new('FA_Export')
scene.collection.children.link(exp)


def srgb(a):
    a = np.clip(a, 0, 1)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(a, 1 / 2.4) - 0.055)


def save_jpg(arr, name, quality=88):
    """arr: HxWx3 or 4 floats already in the file's encoding. Writes TEX/name.jpg, returns path."""
    h, w = arr.shape[:2]
    im = bpy.data.images.new(name + '_out', w, h, alpha=False, float_buffer=False)
    im.colorspace_settings.name = 'Non-Color'
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., :3] = np.clip(arr[..., :3], 0, 1)
    im.pixels.foreach_set(rgba.ravel())
    png = '%s/%s.png' % (TEX, name)
    jpg = '%s/%s.jpg' % (TEX, name)
    im.filepath_raw = png
    im.file_format = 'PNG'
    im.save()
    bpy.data.images.remove(im)
    subprocess.run(['sips', '-s', 'format', 'jpeg', '-s', 'formatOptions', str(quality), png, '--out', jpg],
                   check=True, capture_output=True)
    os.remove(png)
    return jpg


def load(path, colorspace):
    name = os.path.basename(path)
    im = bpy.data.images.get(name)
    if im:
        bpy.data.images.remove(im)
    im = bpy.data.images.load(path)
    im.colorspace_settings.name = colorspace
    return im


# ======================================================== aurora screen image (numpy)
def aurora_image(w=2048, h=1024):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = x / w, 1 - y / h                      # v up
    top = np.array([0.04, 0.32, 0.72]); bot = np.array([0.005, 0.06, 0.22])
    img = bot + (top - bot) * (v[..., None] ** 1.3)
    rng = np.random.default_rng(3)

    def band(c, amp, f, ph, wid, col, k):
        cy = c + amp * np.sin(u * f * 2 * np.pi + ph) + 0.03 * np.sin(u * 11 + ph * 2)
        d = (v - cy) / wid
        g = np.exp(-d * d) * (0.55 + 0.45 * np.sin(u * 3 + ph)) ** 2
        return g[..., None] * np.array(col) * k

    for c, amp, f, ph, wid, col, k in ((0.46, 0.12, 0.55, 0.3, 0.09, (0.45, 1.0, 0.75), 0.9),
                                       (0.52, 0.10, 0.62, 1.7, 0.05, (0.35, 0.85, 1.0), 1.1),
                                       (0.40, 0.15, 0.48, 2.6, 0.022, (0.85, 1.0, 0.95), 1.4),
                                       (0.58, 0.07, 0.8, 4.0, 0.14, (0.15, 0.6, 1.0), 0.5),
                                       (0.35, 0.09, 0.7, 5.1, 0.012, (1.0, 1.0, 1.0), 1.2)):
        img = img + band(c, amp, f, ph, wid, col, k)
    # glossy top highlight + soft vignette + faint sparkles
    img = img + (np.clip((v - 0.62) / 0.38, 0, 1) ** 1.5)[..., None] * 0.22
    vig = 1 - 0.35 * (((u - 0.5) * 2) ** 4 + ((v - 0.5) * 2) ** 4)
    img = img * vig[..., None]
    sp = rng.random((h, w)) > 0.9993
    img[sp] += 0.6
    return np.clip(img, 0, 1.2).astype(np.float32)


aur = aurora_image()
aur_path = save_jpg(srgb(aur), 'frutiger-aero_aurora', 90)
AUR_IMG = load(aur_path, 'sRGB')
M_AUR = bpy.data.materials['FA_AuroraScreen']
nt = M_AUR.node_tree
b = nt.nodes['BSDF']
for n in [n for n in nt.nodes if n.bl_idname in ('ShaderNodeTexImage', 'ShaderNodeUVMap')]:
    nt.nodes.remove(n)
ti = nt.nodes.new('ShaderNodeTexImage'); ti.image = AUR_IMG
uvn = nt.nodes.new('ShaderNodeUVMap'); uvn.uv_map = 'UVMap'
nt.links.new(uvn.outputs[0], ti.inputs['Vector'])
nt.links.new(ti.outputs[0], b.inputs['Base Color'])
nt.links.new(ti.outputs[0], b.inputs['Emission Color'])
b.inputs['Emission Strength'].default_value = 1.0
b.inputs['Roughness'].default_value = 0.05
scr = bpy.data.objects['AuroraScreen']
me = scr.data
for l in list(me.uv_layers):
    me.uv_layers.remove(l)
uvl = me.uv_layers.new(name='UVMap')
for p in me.polygons:
    for li in p.loop_indices:
        co = me.vertices[me.loops[li].vertex_index].co
        uvl.data[li].uv = (co.x / 2.56 + 0.5, co.y / 1.38 + 0.5)

# ======================================================== 1. panorama
SKY_JPG = TEX + '/frutiger-aero_sky.jpg'
scene.world = bpy.data.worlds['FA_Sky']
bpy.data.objects['FA_Sun'].hide_render = False
scene.cycles.volume_bounces = 4
scene.cycles.max_bounces = 8


def near_mode(mode):
    """What the near-zone objects do in a render: 'pano' / 'ortho' (own objects camera-invisible, shadows kept),
    'bake' (everything solid, grass instances off)."""
    for o in NEAR:
        k = o.get('near')
        o.visible_camera = True
        o.hide_render = False
        if k == 'water':
            o.hide_render = True
        elif k in ('veg', 'veg_group'):
            o.hide_render = mode != 'vc'
        elif k == 'veg_solo':
            o.visible_camera = mode not in ('pano', 'ortho')
        elif k == 'terrain':
            o.visible_camera = True
    for o in C_EXT.objects:
        o.hide_render = False
        if o.get('cloud'):
            o.hide_render = mode in ('bake', 'vc')
        if mode in ('bake', 'vc') and o.name not in ('TerrainFar', 'LakeBody') and not o.name.startswith('Scatter'):
            o.hide_render = True
        if mode in ('bake', 'vc') and o.name.startswith('Scatter'):
            o.hide_render = True
    lb = bpy.data.objects['LakeBody']
    lb.hide_render = mode == 'ortho'


if PANO > 0:
    for o in ROOM_OBJS:
        o.hide_render = True
    near_mode('pano')
    scene.camera = bpy.data.objects['FA_PanoCam']
    r = scene.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = PANO, PANO // 2, 100
    scene.cycles.samples = PANO_SAMPLES
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.03
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = PANO_VIEW
    scene.view_settings.look = 'None'
    scene.view_settings.exposure = PANO_EXPOSURE
    scene.render.film_transparent = False
    r.image_settings.file_format = 'JPEG'
    r.image_settings.quality = 90
    r.filepath = SKY_JPG
    log('pano render', PANO, 'x', PANO // 2)
    bpy.ops.render.render(write_still=True)
    log('pano done', os.path.getsize(SKY_JPG) // 1024, 'KB')
    for o in ROOM_OBJS:
        o.hide_render = False
    if PANO_ONLY:
        sys.exit(0)

# ======================================================== 1b. near zone
EXPO = 2.0 ** PANO_EXPOSURE
VC_GAIN = 2.0          # albedo maps x2, vertex lighting /2 (COLOR_0 stays in 0..1)
NEAR_EXPORT = []       # (object, kind) to export
UNLIT_MATS = set()     # material names patched to KHR_materials_unlit in the GLB
MASK_MATS = set()


def clip_to_dome(ob, rmax=37.85):
    """Near-zone geometry stays inside the 38 m sky dome (faceted): drop faces with a vertex beyond rmax."""
    bm_ = bmesh.new(); bm_.from_mesh(ob.data)
    mw = ob.matrix_world
    dead = [f for f in bm_.faces if any((mw @ v.co - PANO_AT).length > rmax for v in f.verts)]
    bmesh.ops.delete(bm_, geom=dead, context='FACES')
    bm_.to_mesh(ob.data); bm_.free()


def near_terrain_render():
    for o in ROOM_OBJS:
        o.hide_render = False
        o.visible_camera = False           # the building still shades the meadow
        if o.get('special') in ('glass', 'water'):
            o.hide_render = True
    near_mode('ortho')
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'
    scene.view_settings.exposure = PANO_EXPOSURE
    scene.cycles.samples = arg('--near-samples', 32)
    scene.cycles.use_denoising = True
    for name, res in (('TerrainNear_Inner', NEAR_RES), ('TerrainNear_Outer', NEAR_RES)):
        ob = bpy.data.objects[name]
        x0, x1, y0, y1 = ob['bake_rect']
        cd = bpy.data.cameras.new('Ortho_' + name)
        cd.type = 'ORTHO'
        cd.ortho_scale = max(x1 - x0, y1 - y0)
        cd.clip_start = 1.0
        cd.clip_end = 400
        co = bpy.data.objects.new('Ortho_' + name, cd)
        bpy.data.collections['FA_Rig'].objects.link(co)
        co.location = ((x0 + x1) / 2, (y0 + y1) / 2, 120.0)
        co.rotation_euler = (0, 0, 0)
        scene.camera = co
        scene.render.resolution_x = scene.render.resolution_y = res
        scene.render.image_settings.file_format = 'JPEG'
        scene.render.image_settings.quality = 90
        key = 'frutiger-aero_meadow_' + name.split('_')[1].lower()
        scene.render.filepath = '%s/%s.jpg' % (TEX, key)
        log('ortho', name)
        bpy.ops.render.render(write_still=True)
        m = bpy.data.materials.new('FA_' + name)
        m.use_nodes = True
        nt = m.node_tree
        bs = nt.nodes['Principled BSDF']
        ti = nt.nodes.new('ShaderNodeTexImage'); ti.image = load(scene.render.filepath, 'sRGB')
        ti.extension = 'EXTEND'
        uvn = nt.nodes.new('ShaderNodeUVMap'); uvn.uv_map = 'BakeUV'
        nt.links.new(uvn.outputs[0], ti.inputs['Vector']); nt.links.new(ti.outputs[0], bs.inputs['Base Color'])
        ob.name = name + '_src'
        d = ob.copy(); d.data = ob.data.copy(); d.name = name; d.data.name = name
        for l in [l for l in d.data.uv_layers if l.name != 'BakeUV']:
            d.data.uv_layers.remove(l)
        d.data.materials.clear(); d.data.materials.append(m)
        clip_to_dome(d)
        NEAR_EXPORT.append(d)
        UNLIT_MATS.add(m.name)
    for o in ROOM_OBJS:
        o.visible_camera = True


def lin2srgb(a):
    return srgb(a)


def srgb2lin(a):
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


VEG_MAT = {}


def veg_material(m):
    """Unlit export copy of an asset material: base colour map x VC_GAIN (alpha kept), nothing else."""
    if m.name in VEG_MAT:
        return VEG_MAT[m.name]
    bs = [n for n in m.node_tree.nodes if n.bl_idname == 'ShaderNodeBsdfPrincipled'][0]
    src = None
    lk = bs.inputs['Base Color'].links
    nd = lk[0].from_node if lk else None
    while nd is not None and nd.bl_idname != 'ShaderNodeTexImage':
        ins = [i for i in nd.inputs if i.links]
        nd = ins[0].links[0].from_node if ins else None
    src = nd.image if nd else None
    has_alpha = bool(bs.inputs['Alpha'].links)
    nm = 'FA_Veg_' + m.name
    mm = bpy.data.materials.new(nm); mm.use_nodes = True
    nt = mm.node_tree; b2 = nt.nodes['Principled BSDF']
    if src is not None:
        w, h = src.size
        a = np.empty(w * h * 4, dtype=np.float32); src.pixels.foreach_get(a); a = a.reshape(h, w, 4)
        lin = srgb2lin(a[..., :3]) if src.colorspace_settings.name == 'sRGB' else a[..., :3]
        out = np.ones((h, w, 4), dtype=np.float32)
        out[..., :3] = srgb(np.clip(lin * VC_GAIN, 0, 1))
        out[..., 3] = a[..., 3] if has_alpha else 1.0
        im = bpy.data.images.new(nm, w, h, alpha=has_alpha)
        im.pixels.foreach_set(out.ravel())
        im.filepath_raw = '%s/veg_%s.png' % (TEX, m.name)
        im.file_format = 'PNG'
        im.save()
        ti = nt.nodes.new('ShaderNodeTexImage'); ti.image = im
        nt.links.new(ti.outputs[0], b2.inputs['Base Color'])
        if has_alpha:
            nt.links.new(ti.outputs[1], b2.inputs['Alpha'])
            MASK_MATS.add(nm)
    else:
        b2.inputs['Base Color'].default_value = bs.inputs['Base Color'].default_value
    mm.use_backface_culling = False
    UNLIT_MATS.add(nm)
    VEG_MAT[m.name] = mm
    return mm


def bake_vc(ob):
    """Diffuse lighting (direct + indirect, no colour) -> vertex colours, scaled to the panorama exposure."""
    me = ob.data
    for ca in list(me.color_attributes):
        me.color_attributes.remove(ca)
    ca = me.color_attributes.new('Light', 'FLOAT_COLOR', 'POINT')
    me.color_attributes.active_color = ca
    for o in bpy.data.objects:
        o.select_set(False)
    ob.select_set(True)
    vl.objects.active = ob
    scene.render.bake.target = 'VERTEX_COLORS'
    scene.cycles.samples = 64
    bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT'})
    a = np.empty(len(me.vertices) * 4, dtype=np.float32); ca.data.foreach_get('color', a); a = a.reshape(-1, 4)
    a[:, :3] = np.clip(a[:, :3] * EXPO / VC_GAIN, 0, 1)
    a[:, 3] = 1
    ca.data.foreach_set('color', a.ravel())
    scene.render.bake.target = 'IMAGE_TEXTURES'


def near_veg():
    for o in ROOM_OBJS:
        o.hide_render = False
        o.visible_camera = True
        if o.get('special') in ('glass', 'water'):
            o.hide_render = True
    near_mode('vc')
    done = set()
    groups = [o for o in NEAR if o.get('near') == 'veg_group']
    solos = [o for o in NEAR if o.get('near') == 'veg_solo']
    for o in solos:
        if o.get('decimate'):
            dm = o.modifiers.new('Dec', 'DECIMATE'); dm.ratio = o['decimate']
            dg = bpy.context.evaluated_depsgraph_get()
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
            o.modifiers.clear(); o.data = me
    for e in groups:
        kids = [c for c in e.children]
        if not kids:
            continue
        me = kids[0].data
        if me.name not in done:
            bake_vc(kids[len(kids) // 2])
            done.add(me.name)
            for i, m in enumerate(me.materials):
                me.materials[i] = veg_material(m)
        NEAR_EXPORT.append(e)
        NEAR_EXPORT.extend(kids)
    for o in solos:
        if o.data.name not in done:           # (the two near trees share one mesh: lit once)
            bake_vc(o)
            done.add(o.data.name)
            for i, m in enumerate(o.data.materials):
                o.data.materials[i] = veg_material(m)
        NEAR_EXPORT.append(o)
    log('near vegetation baked', len(done), 'meshes')


def inv_neutral(lin):
    """Approximate inverse of Khronos PBR Neutral (toe + shoulder; desaturation ignored)."""
    c = lin.copy()
    peak = c.max(-1, keepdims=True)
    st, d = 0.76, 0.24
    hi = peak > st
    pin = d * d / np.maximum(1 - np.minimum(peak, 0.995), 1e-4) - d + st
    c = np.where(hi, c * pin / np.maximum(peak, 1e-6), c)
    m = c.min(-1, keepdims=True)
    m_in = np.where(m < 0.04, np.sqrt(np.maximum(m, 0) / 6.25), m + 0.04)
    off = np.where(m_in < 0.08, m_in - 6.25 * m_in * m_in, 0.04)
    return c + off


def near_water():
    """Water_Lake: emissive = the panorama's own lake (a crop of the sky JPEG, Neutral undone), UVs = view direction."""
    ob = bpy.data.objects['Water_Lake']
    sky = bpy.data.images.load(SKY_JPG)
    W_, H_ = sky.size
    a = np.empty(W_ * H_ * 4, dtype=np.float32); sky.pixels.foreach_get(a); a = a.reshape(H_, W_, 4)[..., :3]
    u0, u1, v0, v1 = 0.18, 0.82, 0.15, 0.5        # back half, below the horizon (v up)
    crop = a[int(v0 * H_):int(v1 * H_), int(u0 * W_):int(u1 * W_)]
    lin = inv_neutral(srgb2lin(crop))
    path = save_jpg(srgb(np.clip(lin, 0, 1)), 'frutiger-aero_water', 90)
    bpy.data.images.remove(sky)
    ob.name = 'Water_Lake_src'
    d = ob.copy(); d.data = ob.data.copy(); d.name = 'Water_Lake'; d.data.name = 'Water_Lake'
    me = d.data
    uvl = me.uv_layers.new(name='UVMap')
    for p_ in me.polygons:
        for li in p_.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            v = co - PANO_AT
            az = math.atan2(v.y, v.x)
            el = math.atan2(v.z, math.hypot(v.x, v.y))
            u = (0.75 - az / (2 * math.pi)) % 1.0
            vv = 0.5 + el / math.pi
            uvl.data[li].uv = ((u - u0) / (u1 - u0), (vv - v0) / (v1 - v0))
    m = bpy.data.materials.new('FA_Water_Lake'); m.use_nodes = True
    nt = m.node_tree; bs = nt.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value = (0.015, 0.035, 0.045, 1)
    bs.inputs['Roughness'].default_value = 0.08
    ti = nt.nodes.new('ShaderNodeTexImage'); ti.image = load(path, 'sRGB'); ti.extension = 'EXTEND'
    nt.links.new(ti.outputs[0], bs.inputs['Emission Color'])
    bs.inputs['Emission Strength'].default_value = 1.0
    me.materials.clear(); me.materials.append(m)
    clip_to_dome(d)
    d.hide_render = False
    NEAR_EXPORT.append(d)


near_terrain_render()
near_veg()
near_water()
log('near zone done')

# ======================================================== 2. bake setup
# lighting: the same physical sky + sun as the panorama; the meadow / lake round the room bounce light in
scene.world = bpy.data.worlds['FA_Sky']
bpy.data.objects['FA_Sun'].hide_render = False
near_mode('bake')
for o in ROOM_OBJS:
    o.hide_render = False
    o.visible_camera = True
scene.view_settings.view_transform = 'Standard'
scene.view_settings.look = 'None'
scene.view_settings.exposure = 0
scene.cycles.use_denoising = False
scene.cycles.use_adaptive_sampling = False
scene.cycles.sample_clamp_indirect = 8.0
scene.cycles.max_bounces = 6
scene.render.bake.margin = 16
scene.render.bake.use_clear = True
scene.render.bake.use_selected_to_active = False
# brighter emitters for the lighting bake (the emission pass itself is compressed to 0..1 below)
for o in ROOM_OBJS:
    if o.get('special') in ('glass', 'water'):
        o.hide_render = True

parts_of = {g: sorted([o for o in ROOM_OBJS if o.type == 'MESH' and o.get('atlas') == g], key=lambda o: o.name) for g in ATLASES}
for o in ROOM_OBJS:
    o.name = o.name + '_src'
base = lambda o: o.name[:-4]

joined = {}
for g, parts in parts_of.items():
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
    ob.name = 'FA_%s_atlas' % g
    ob.data.name = ob.name
    joined[g] = ob
    mats = ob.data.materials
    for i, m in enumerate(mats):
        if m is None:          # e.g. faces a boolean cutter (no material) left behind
            mats[i] = bpy.data.materials['FA_Ceiling'] if g == 'Shell' else next(x for x in mats if x)
    log('joined', g, len(parts), 'parts', len(ob.data.polygons), 'faces')

for o in parts_of['Shell'] + parts_of['Floor'] + parts_of['Props']:
    o.hide_render = True

for g, ob in joined.items():
    for o in bpy.data.objects:
        o.select_set(False)
    ob.select_set(True)
    vl.objects.active = ob
    if g != 'Plants':          # scanned plants keep their own UVs for their textures
        for l in list(ob.data.uv_layers):
            ob.data.uv_layers.remove(l)
    lay = ob.data.uv_layers.new(name='BakeUV')
    ob.data.uv_layers.active = lay
    lay.active_render = True
    if g == 'Floor':
        # top-down planar: tile tops tile the atlas, grout strips land in the joints
        me = ob.data
        for p_ in me.polygons:
            for li in p_.loop_indices:
                co = me.vertices[me.loops[li].vertex_index].co
                lay.data[li].uv = ((co.x + 3.6) / 7.2, (co.y + 6.3) / 7.2)
        log('unwrapped', g, '(planar)')
        continue
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(margin=8.0 / ATLAS_SIZE.get(g, S) * 2, rotate=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    log('unwrapped', g)


def new_img(name, size):
    im = bpy.data.images.get(name)
    if im:
        bpy.data.images.remove(im)
    im = bpy.data.images.new(name, size, size, alpha=False, float_buffer=True)
    im.colorspace_settings.name = 'Non-Color'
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


def emit_mode(ob, what):
    for m in ob.data.materials:
        nt = m.node_tree
        out = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'][0]
        bsdf = nt.nodes['BSDF']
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


def bake(ob, kind, img, samples, **kw):
    for o in bpy.data.objects:
        o.select_set(False)
    ob.select_set(True)
    vl.objects.active = ob
    set_target(ob, img)
    scene.cycles.samples = samples
    scene.render.bake.margin = 16 if img.size[0] >= 2048 else 8
    if kind == 'NORMAL':
        scene.render.bake.normal_space = 'TANGENT'
    bpy.ops.object.bake(type=kind, **kw)
    log('baked', ob.name, kind, img.size[0])


def px(img):
    n = img.size[0]
    a = np.empty(n * n * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(n, n, 4)


def up(a, f):
    if f == 1:
        return a
    a = np.repeat(np.repeat(a, f, 0), f, 1)
    # soften the blocks (separable 3-tap)
    a = (np.roll(a, 1, 0) + 2 * a + np.roll(a, -1, 0)) / 4
    return (np.roll(a, 1, 1) + 2 * a + np.roll(a, -1, 1)) / 4


ng = bpy.data.node_groups.get('glTF Material Output')
if not ng:
    ng = bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
    ng.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
    ng.nodes.new('NodeGroupInput')

K = None
BAKED = {}
S0, SL0 = S, SL
for g in ATLASES:
    ob = joined[g]
    key = 'frutiger-aero_' + g.lower()
    S = ATLAS_SIZE.get(g, S0)
    SL = S * SL0 // S0
    f = S // SL
    emi = new_img(key + '_emit', S); emit_mode(ob, None); bake(ob, 'EMIT', emi, 4)
    col = new_img(key + '_col', S); emit_mode(ob, 'color'); bake(ob, 'EMIT', col, 16)
    met = new_img(key + '_met', S); emit_mode(ob, 'metal'); bake(ob, 'EMIT', met, 1)
    emit_mode(ob, None)
    rgh = new_img(key + '_rgh', S); bake(ob, 'ROUGHNESS', rgh, 4)
    nrm = new_img(key + '_nrm', S); bake(ob, 'NORMAL', nrm, 8)
    aoi = new_img(key + '_ao', SL); bake(ob, 'AO', aoi, 96)
    lit = new_img(key + '_lit', SL)
    bake(ob, 'DIFFUSE', lit, LIGHT_SAMPLES, pass_filter={'DIRECT', 'INDIRECT'})

    C = px(col)[..., :3]
    Lr = px(lit)[..., :3]
    # denoise: coverage-masked Gaussian (sigma ~1.6 texels) on the lighting, edge-stopped on luminance
    cov = (px(col)[..., :3].sum(-1) > 0.02)[::f, ::f].astype(np.float32) if f > 1 else (px(col)[..., :3].sum(-1) > 0.02).astype(np.float32)
    def gblur(a, sig=1.6):
        k = np.exp(-0.5 * (np.arange(-4, 5) / sig) ** 2); k /= k.sum()
        for ax in (0, 1):
            a = sum(np.roll(a, i - 4, ax) * k[i] for i in range(9))
        return a
    lum = Lr @ np.array([0.3, 0.59, 0.11], dtype=np.float32)
    wsum = gblur(cov[..., None] * np.ones((1, 1, 1), np.float32))
    Lb = gblur(Lr * cov[..., None]) / np.maximum(wsum, 1e-4)
    lb = Lb @ np.array([0.3, 0.59, 0.11], dtype=np.float32)
    keep = np.clip(np.abs(lum - lb) / np.maximum(lb, 1e-3) - 0.35, 0, 1)[..., None]   # sharp sun-patch edges stay
    Lr = np.where(cov[..., None] > 0, Lb * (1 - keep) + Lr * keep, Lr)
    L = up(Lr, f)
    A = up(px(aoi)[..., :1], f)[..., 0]
    E = px(emi)[..., :3]
    cover = C.sum(-1) > 0.02
    if K is None:                      # the Shell sets the exposure: median interior wall lighting -> t = 1
        lum = L[..., 0] * 0.3 + L[..., 1] * 0.59 + L[..., 2] * 0.11
        K = 1.0 / max(np.median(lum[cover]), 1e-4)
        log('lightmap scale K =', K, 'median', np.median(lum[cover]))
    t = L * K                          # soft shoulder, sun patches roll off to white
    Ed = 1 - np.exp(-E * 0.5)
    LM = C * (1.12 * t / (t + 0.6)) + Ed     # wall t = 1 -> 0.7: leaves headroom so sun patches read
    o = np.ones((S, S, 3), dtype=np.float32)
    o[..., 0] = np.clip(A * 1.1, 0, 1)
    o[..., 1] = px(rgh)[..., 0]
    o[..., 2] = px(met)[..., 0]
    paths = {
        'basecolor': save_jpg(srgb(C), key + '_basecolor', 90),
        'normal': save_jpg(px(nrm)[..., :3], key + '_normal', 92),
        'orm': save_jpg(o, key + '_orm', 90),
        'lightmap': save_jpg(srgb(LM / EMIT_STRENGTH), key + '_lightmap', 90),
    }
    for im in (emi, col, met, rgh, nrm, aoi, lit):
        bpy.data.images.remove(im)
    for m in ob.data.materials:
        for nn in ('BAKE', 'BAKE_EMIT'):
            if nn in m.node_tree.nodes:
                m.node_tree.nodes.remove(m.node_tree.nodes[nn])
    # final baked material
    mname = 'FA_%s_Baked' % g
    m = bpy.data.materials.get(mname)
    if m:
        bpy.data.materials.remove(m)
    m = bpy.data.materials.new(mname)
    m.use_nodes = True
    m.use_backface_culling = True
    nt = m.node_tree
    bs = nt.nodes['Principled BSDF']
    uvn = nt.nodes.new('ShaderNodeUVMap'); uvn.uv_map = 'BakeUV'
    tc = nt.nodes.new('ShaderNodeTexImage'); tc.image = load(paths['basecolor'], 'sRGB')
    nt.links.new(tc.outputs[0], bs.inputs['Base Color'])
    to = nt.nodes.new('ShaderNodeTexImage'); to.image = load(paths['orm'], 'Non-Color')
    sep = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(to.outputs[0], sep.inputs[0])
    nt.links.new(sep.outputs[1], bs.inputs['Roughness'])
    nt.links.new(sep.outputs[2], bs.inputs['Metallic'])
    gl = nt.nodes.new('ShaderNodeGroup'); gl.node_tree = ng
    nt.links.new(sep.outputs[0], gl.inputs['Occlusion'])
    tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = load(paths['normal'], 'Non-Color')
    nm = nt.nodes.new('ShaderNodeNormalMap'); nm.uv_map = 'BakeUV'
    nt.links.new(tn.outputs[0], nm.inputs['Color'])
    nt.links.new(nm.outputs[0], bs.inputs['Normal'])
    te = nt.nodes.new('ShaderNodeTexImage'); te.image = load(paths['lightmap'], 'sRGB')
    nt.links.new(te.outputs[0], bs.inputs['Emission Color'])
    bs.inputs['Emission Strength'].default_value = EMIT_STRENGTH
    for t in (tc, to, tn, te):
        nt.links.new(uvn.outputs[0], t.inputs['Vector'])
    ob.data.materials.clear()
    ob.data.materials.append(m)
    ob.data.polygons.foreach_set('material_index', np.zeros(len(ob.data.polygons), dtype=np.int32))
    ob.data.update()
    BAKED[g] = m

# ---- split each atlas back into its parts (same names, origins)
for g, ob in joined.items():
    bm0 = bmesh.new()
    bm0.from_mesh(ob.data)
    for i, o in enumerate(parts_of[g]):
        b2 = bm0.copy()
        lay = b2.faces.layers.int.get('src_part')
        bmesh.ops.delete(b2, geom=[f for f in b2.faces if f[lay] != i], context='FACES')
        bmesh.ops.delete(b2, geom=[v for v in b2.verts if not v.link_faces], context='VERTS')
        bmesh.ops.transform(b2, matrix=o.matrix_world.inverted(), verts=b2.verts)
        me = bpy.data.meshes.new(base(o))
        b2.to_mesh(me)
        b2.free()
        me.attributes.remove(me.attributes['src_part'])
        for l in [l for l in me.uv_layers if l.name != 'BakeUV']:
            me.uv_layers.remove(l)
        me.materials.append(BAKED[g])
        p = bpy.data.objects.new(base(o), me)
        exp.objects.link(p)
        p.matrix_world = o.matrix_world.copy()
    bm0.free()
    me = ob.data
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(me)
    log('split', g)

# ---- specials: glass, water, aurora screen
for o in ROOM_OBJS:
    if o.get('special'):
        d = o.copy()
        d.data = o.data.copy()
        d.name = base(o)
        d.data.name = d.name
        exp.objects.link(d)
        d.hide_render = False
        d.matrix_world = o.matrix_world.copy()
        if o.get('special') == 'ring':
            mr = bpy.data.materials.get('FA_RingLightGL') or bpy.data.materials.new('FA_RingLightGL')
            mr.use_nodes = True
            bs = mr.node_tree.nodes['Principled BSDF']
            bs.inputs['Base Color'].default_value = (1.0, 0.98, 0.95, 1)
            bs.inputs['Emission Color'].default_value = (1.0, 0.97, 0.92, 1)
            bs.inputs['Emission Strength'].default_value = 1.0
            bs.inputs['Roughness'].default_value = 0.4
            d.data.materials.clear(); d.data.materials.append(mr)

# ---- sky dome: inward sphere, equirect UVs matching FA_PanoCam (+Y at u = 0.5, +X at u = 0.75)
NU, NV = 128, 64
verts, faces, uvs = [], [], []
for i in range(NV + 1):
    th = -math.pi / 2 + math.pi * i / NV
    for j in range(NU + 1):
        ph = -math.pi + 2 * math.pi * j / NU
        verts.append((DOME_R * math.cos(th) * math.sin(ph), DOME_R * math.cos(th) * math.cos(ph), DOME_R * math.sin(th)))
        uvs.append((j / NU, i / NV))
for i in range(NV):
    for j in range(NU):
        a, b_ = i * (NU + 1) + j, i * (NU + 1) + j + 1
        c, d = a + NU + 1, b_ + NU + 1
        # wound so normals face the centre
        if i == 0:
            faces.append((a, c, d))
        elif i == NV - 1:
            faces.append((a, c, b_))
        else:
            faces.append((a, c, d, b_))
me = bpy.data.meshes.new('SkyDome')
me.from_pydata(verts, [], faces)
uvl = me.uv_layers.new(name='UVMap')
for p in me.polygons:
    for li in p.loop_indices:
        uvl.data[li].uv = uvs[me.loops[li].vertex_index]
for p in me.polygons:
    p.use_smooth = True
me.update()
# make sure normals point inward
p0 = me.polygons[len(me.polygons) // 2]
if p0.normal.dot(p0.center) > 0:
    me.flip_normals()
dome = bpy.data.objects.new('SkyDome', me)
exp.objects.link(dome)
dome.location = PANO_AT
md = bpy.data.materials.get('FA_SkyDome') or bpy.data.materials.new('FA_SkyDome')
md.use_nodes = True
nt = md.node_tree
for n in list(nt.nodes):
    nt.nodes.remove(n)
out = nt.nodes.new('ShaderNodeOutputMaterial')
bg = nt.nodes.new('ShaderNodeBackground')
ti = nt.nodes.new('ShaderNodeTexImage')
ti.image = load(SKY_JPG, 'sRGB')
ti.interpolation = 'Linear'
nt.links.new(ti.outputs[0], bg.inputs['Color'])
nt.links.new(bg.outputs[0], out.inputs['Surface'])
md.use_backface_culling = True
me.materials.append(md)
dome.visible_shadow = False
dome.hide_render = True          # never part of any Cycles bake/render here

# ---- near zone into the export
for o in NEAR_EXPORT:
    if exp not in o.users_collection:
        exp.objects.link(o)
    o.hide_render = False
VEG_MESHES = {o.data.name for o in NEAR_EXPORT if o.type == 'MESH' and o.data.color_attributes}
for o in exp.objects:
    if o.type == 'MESH' and o.data.name not in VEG_MESHES:
        for ca in list(o.data.color_attributes):
            o.data.color_attributes.remove(ca)

# ---- park the source, export
for o in ROOM_OBJS + NEAR:
    o.hide_set(True)
for o in bpy.data.objects:
    o.select_set(False)
for o in exp.objects:
    o.hide_set(False)
    o.select_set(True)
vl.objects.active = dome
bpy.ops.export_scene.gltf(filepath=GLB, export_format='GLB', use_selection=True, export_yup=True,
                          export_apply=True, export_image_format='AUTO', export_lights=False,
                          export_cameras=False, export_extras=False, export_gpu_instances=True,
                          export_vertex_color='ACTIVE', export_draco_mesh_compression_enable=True,
                          export_draco_mesh_compression_level=6, export_draco_position_quantization=20,
                          export_draco_normal_quantization=10, export_draco_texcoord_quantization=12,
                          export_draco_color_quantization=10)
log('exported', GLB, os.path.getsize(GLB) // 1024, 'KB')


def patch_glb(path):
    """KHR_materials_unlit + alpha MASK on the near-zone materials (the exporter only knows Background-shader unlit)."""
    import json, struct
    b = open(path, 'rb').read()
    n = struct.unpack('<I', b[12:16])[0]
    j = json.loads(b[20:20 + n])
    rest = b[20 + n:]
    for m in j.get('materials', []):
        if m.get('name') in UNLIT_MATS:
            m.setdefault('extensions', {})['KHR_materials_unlit'] = {}
            for k in ('normalTexture', 'occlusionTexture', 'emissiveTexture', 'emissiveFactor'):
                m.pop(k, None)
            pb = m.setdefault('pbrMetallicRoughness', {})
            pb.pop('metallicRoughnessTexture', None)
            pb['metallicFactor'] = 0.0
            pb['roughnessFactor'] = 1.0
            if m['name'] in MASK_MATS:
                m['alphaMode'] = 'MASK'
                m['alphaCutoff'] = 0.5
                m['doubleSided'] = True
            else:
                m.pop('alphaMode', None)
    ext = set(j.get('extensionsUsed', [])) | {'KHR_materials_unlit'}
    j['extensionsUsed'] = sorted(ext)
    js = json.dumps(j, separators=(',', ':')).encode()
    js += b' ' * ((4 - len(js) % 4) % 4)
    total = 12 + 8 + len(js) + len(rest)
    out = b[:8] + struct.pack('<I', total) + struct.pack('<I', len(js)) + b'JSON' + js + rest
    open(path, 'wb').write(out)
    tris = 0
    acc = j['accessors']
    meshes_inst = {}
    for nd in j['nodes']:
        if 'mesh' in nd:
            cnt = 1
            e = nd.get('extensions', {}).get('EXT_mesh_gpu_instancing')
            if e:
                cnt = acc[e['attributes']['TRANSLATION']]['count']
            meshes_inst[nd['mesh']] = meshes_inst.get(nd['mesh'], 0) + cnt
    uniq = 0
    for mi, cnt in meshes_inst.items():
        t = sum(acc[p['indices']]['count'] // 3 for p in j['meshes'][mi]['primitives'])
        tris += t * cnt
        uniq += t
    log('GLB triangles drawn', tris, 'unique', uniq, 'nodes', len(j['nodes']), 'materials', len(j['materials']))


patch_glb(GLB)
for o in C_EXT.objects:
    o.hide_render = False
if SAVE:
    bpy.ops.wm.save_as_mainfile(filepath=ROOT + '/frutiger-aero.blend', compress=True)
log('BAKE OK')
