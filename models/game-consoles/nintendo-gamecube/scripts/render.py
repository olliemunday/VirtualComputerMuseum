"""Preview renders of nintendo-gamecube.blend (or of a GLB). Never saves.

Usage: blender -b nintendo-gamecube.blend -P scripts/render.py -- OUT_DIR [view ...] [--open DEG] [--glb FILE] [--size W H] [--samples N]
Views: front34 front34r rear34 rear34l top front rear side under open well buttons photo bay lidu hub (default: front34).
"""
import bpy, math, os, sys
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:]
out = argv[0]
opts = {'open': 0.0, 'size': (1400, 1000), 'samples': 48, 'glb': None}
views, i = [], 1
while i < len(argv):
    a = argv[i]
    if a == '--open':
        opts['open'] = float(argv[i + 1]); i += 2
    elif a == '--size':
        opts['size'] = (int(argv[i + 1]), int(argv[i + 2])); i += 3
    elif a == '--samples':
        opts['samples'] = int(argv[i + 1]); i += 2
    elif a == '--glb':
        opts['glb'] = argv[i + 1]; i += 2
    else:
        views.append(a); i += 1
views = views or ['front34']

if opts['glb']:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=opts['glb'])
scene = bpy.context.scene

lid = next((o for o in bpy.data.objects if o.name.startswith('GameCube Lid')), None)
VIEWS = {  # camera position (mm), target (mm), lens
    'front34': ((-430, -560, 520), (0, 0, 50), 85),
    'front34r': ((430, -560, 520), (0, 0, 50), 85),
    'rear34': ((430, 560, 480), (0, 0, 55), 85),
    'rear34l': ((-430, 560, 480), (0, 0, 55), 85),
    'top': ((0, -1, 1000), (0, 0, 55), 110),
    'front': ((0, -900, 80), (0, 0, 55), 110),
    'rear': ((0, 900, 90), (0, 0, 55), 110),
    'side': ((-900, 0, 80), (0, 0, 55), 110),
    'under': ((-300, -430, -430), (0, 0, 50), 85),
    'open': ((430, -560, 600), (0, 0, 75), 85),
    'well': ((80, -300, 520), (0, 0, 95), 85),
    'buttons': ((-150, -330, 330), (-20, -20, 108), 120),
    'photo': ((1384, -1123, 1230), (-32.8, 27.5, 55), 279.4),     # the Evan-Amos FL-Open photo's camera (use --size 1160 1240)
    'bay': ((3, -60, 640), (3, -6, 100), 90),
    'hub': ((150, -190, 300), (4, 4, 98), 130),                   # drive close-up
    'lidu': ((-60, -430, 120), (0, 10, 150), 85),                # up at the lid's underside
}

scene.render.engine = 'CYCLES'
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    scene.cycles.device = 'GPU'
except Exception as e:
    print('GPU unavailable', e)
scene.cycles.samples = opts['samples']
scene.cycles.use_denoising = True
scene.render.resolution_x, scene.render.resolution_y = opts['size']
scene.render.film_transparent = False
scene.view_settings.view_transform = 'Standard'
scene.view_settings.exposure = -1.0

w = bpy.data.worlds.new('studio')
w.use_nodes = True
w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.75, 0.75, 0.75, 1)
w.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.35
scene.world = w


def light(name, loc, size, power, target=(0, 0, 0.05)):
    d = bpy.data.lights.new(name, 'AREA')
    d.size, d.energy = size, power
    o = bpy.data.objects.new(name, d)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    scene.collection.objects.link(o)


light('key', (-0.5, -0.45, 0.8), 0.9, 22)
light('fill', (0.7, -0.2, 0.5), 0.7, 8)
light('rim', (0.1, 0.8, 0.6), 0.8, 14)
fm = bpy.data.meshes.new('floor')
fm.from_pydata([(-3, -3, -0.0015), (3, -3, -0.0015), (3, 3, -0.0015), (-3, 3, -0.0015)], [], [(0, 1, 2, 3)])
fo = bpy.data.objects.new('floor', fm)
fmat = bpy.data.materials.new('floor')
fmat.use_nodes = True
fmat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.8, 0.8, 0.8, 1)
fmat.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.6
fm.materials.append(fmat)
scene.collection.objects.link(fo)

cam_d = bpy.data.cameras.new('cam')
cam = bpy.data.objects.new('cam', cam_d)
scene.collection.objects.link(cam)
scene.camera = cam
os.makedirs(out, exist_ok=True)
for v in views:
    pos, tgt, lens = VIEWS[v]
    ang = opts['open'] if opts['open'] else (48.0 if v == 'photo' else 55.0 if v in ('open', 'well', 'bay', 'lidu', 'hub') else 0.0)
    if lid:
        lid.rotation_mode = 'XYZ'
        lid.rotation_euler = (-math.radians(ang), 0, 0)
    fo.hide_render = v == 'under'
    cam.location = Vector(pos) * 0.001
    cam.rotation_euler = (Vector(tgt) * 0.001 - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cam_d.lens = lens
    scene.render.filepath = os.path.join(out, v + '.png')
    bpy.ops.render.render(write_still=True)
    print('rendered', scene.render.filepath)
