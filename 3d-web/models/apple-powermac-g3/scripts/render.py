"""Preview renders of the Power Mac G3 build (does not save the .blend).

    exec(open(ROOT + '/scripts/render.py').read()); render(['front', 'side_angle'], OUT)

Cameras roughly match the reference photos so renders can be compared side by side.
"""
import bpy, math, os
from mathutils import Vector

VIEWS = {
    # name: (camera location m, look-at m, lens mm, (res_x, res_y), background rgb)
    'front':      ((0.0, -0.94, 0.21), (0.0, 0.0, 0.21), 50, (600, 800), (0.42, 0.42, 0.43)),
    'front_ortho': ((0.0, -2.0, 0.216), (0.0, 0.0, 0.216), 0, (600, 800), (0.42, 0.42, 0.43)),
    'side_angle': ((-0.88, -0.62, 0.50), (0.0, -0.02, 0.20), 50, (640, 853), (1, 1, 1)),
    'rear_angle': ((-0.45, 0.95, 0.36), (0.0, 0.02, 0.21), 50, (800, 800), (1, 1, 1)),
    'side':       ((1.6, 0.0, 0.215), (0.0, 0.0, 0.215), 50, (800, 760), (0.75, 0.78, 0.85)),
    'side_left':  ((-1.6, 0.0, 0.215), (0.0, 0.0, 0.215), 50, (800, 760), (0.75, 0.78, 0.85)),
    'back_top':   ((0.62, 0.78, 0.95), (0.0, 0.05, 0.25), 50, (700, 700), (0.55, 0.42, 0.30)),
    'rear':       ((0.0, 1.55, 0.215), (0.0, 0.0, 0.215), 50, (600, 800), (0.42, 0.42, 0.43)),
    'top':        ((0.0, 0.0, 1.6), (0.0, 0.0, 0.2), 50, (600, 800), (0.42, 0.42, 0.43)),
    # camera fitted to reference/front.png (960 x 1280) from the photo's keystone and silhouette:
    # 336 mm from the front, 267 mm up, pitched down 7.7 deg, f = 921 px -> overlays the photo
    'front_photo': ((0.0, -0.5700, 0.2675), (0.0, 0.4211, 0.1339), 34.54, (960, 1280),
                    (0.53, 0.54, 0.58), {'sensor_fit': 'HORIZONTAL'}),
}


EXPOSURE = [-1.3]


def _setup(samples):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'METAL'
        prefs.get_devices()
        for d in prefs.devices:
            d.use = True
        sc.cycles.device = 'GPU'
    except Exception:
        pass
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 16
    sc.cycles.transmission_bounces = 16
    sc.cycles.transparent_max_bounces = 16
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.look = 'None'
    sc.view_settings.exposure = EXPOSURE[0]
    sc.render.film_transparent = False
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'


HDRI = {'name': None, 'strength': 1.0, 'rot': 0.0}   # e.g. render(..., hdri='studio') uses Blender's studio light


def _hdri_path(name):
    d = bpy.utils.system_resource('DATAFILES', path='studiolights/world')
    return os.path.join(d, name + '.exr')


def _world(bg):
    """camera rays see the photo's backdrop colour; lighting comes from a neutral grey dome
    (or one of Blender's bundled studio-light HDRIs when HDRI['name'] is set)"""
    w = bpy.data.worlds.get('PMG3_preview_world') or bpy.data.worlds.new('PMG3_preview_world')
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    seen = nt.nodes.new('ShaderNodeBackground')
    seen.inputs['Color'].default_value = (*bg, 1)
    seen.inputs['Strength'].default_value = 1.0
    amb = nt.nodes.new('ShaderNodeBackground')
    if HDRI['name']:
        env = nt.nodes.new('ShaderNodeTexEnvironment')
        env.image = bpy.data.images.load(_hdri_path(HDRI['name']), check_existing=True)
        tc = nt.nodes.new('ShaderNodeTexCoord')
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Rotation'].default_value = (0, 0, math.radians(HDRI['rot']))
        nt.links.new(tc.outputs['Generated'], mp.inputs['Vector'])
        nt.links.new(mp.outputs['Vector'], env.inputs['Vector'])
        nt.links.new(env.outputs['Color'], amb.inputs['Color'])
        amb.inputs['Strength'].default_value = HDRI['strength']
    else:
        amb.inputs['Color'].default_value = (0.5, 0.5, 0.5, 1)
        amb.inputs['Strength'].default_value = 0.6
    lp = nt.nodes.new('ShaderNodeLightPath')
    mix = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(lp.outputs['Is Camera Ray'], mix.inputs[0])
    nt.links.new(amb.outputs[0], mix.inputs[1])
    nt.links.new(seen.outputs[0], mix.inputs[2])
    out = nt.nodes.new('ShaderNodeOutputWorld')
    nt.links.new(mix.outputs[0], out.inputs[0])
    bpy.context.scene.world = w


def _lights():
    objs = []
    for name, loc, energy, size in (('key', (-1.2, -1.4, 1.6), 260.0, 1.2),
                                    ('fill', (1.5, -0.6, 0.8), 90.0, 1.5),
                                    ('rim', (0.6, 1.6, 1.4), 140.0, 1.2),
                                    ('top', (0.0, 0.0, 2.2), 90.0, 2.0)):
        ld = bpy.data.lights.new('PMG3_preview_' + name, 'AREA')
        ld.energy = energy
        ld.size = size
        lo = bpy.data.objects.new('PMG3_preview_' + name, ld)
        lo.location = loc
        d = Vector((0, 0, 0.2)) - Vector(loc)
        lo.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        bpy.context.scene.collection.objects.link(lo)
        objs.append(lo)
    # floor
    me = bpy.data.meshes.new('PMG3_preview_floor')
    s = 3.0
    me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    fl = bpy.data.objects.new('PMG3_preview_floor', me)
    m = bpy.data.materials.new('PMG3_preview_floor')
    m.use_nodes = True
    m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.35, 0.35, 0.36, 1)
    m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.8
    me.materials.append(m)
    bpy.context.scene.collection.objects.link(fl)
    objs.append(fl)
    return objs


def render(views, out_dir, samples=48, scale=1.0, floor=True, hdri=None, hdri_strength=1.0, hdri_rot=0.0):
    os.makedirs(out_dir, exist_ok=True)
    _setup(samples)
    HDRI.update(name=hdri, strength=hdri_strength, rot=hdri_rot)
    extra = _lights()
    if not floor:
        extra[-1].hide_render = True
    if hdri:
        for ob in extra[:-1]:
            ob.hide_render = True
    sc = bpy.context.scene
    cd = bpy.data.cameras.new('PMG3_preview_cam')
    cam = bpy.data.objects.new('PMG3_preview_cam', cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    done = []
    for v in views:
        loc, at, lens, res, bg = VIEWS[v][:5]
        extra_cam = VIEWS[v][5] if len(VIEWS[v]) > 5 else {}
        cd.sensor_fit = extra_cam.get('sensor_fit', 'AUTO')
        _world(bg)
        cam.location = loc
        d = Vector(at) - Vector(loc)
        cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        if lens == 0:
            cd.type = 'ORTHO'
            cd.ortho_scale = 0.50
        else:
            cd.type = 'PERSP'
            cd.lens = lens
        cd.clip_start = 0.01
        sc.render.resolution_x = int(res[0] * scale)
        sc.render.resolution_y = int(res[1] * scale)
        sc.render.filepath = os.path.join(out_dir, v + '.png')
        bpy.ops.render.render(write_still=True)
        done.append(sc.render.filepath)
    return done
