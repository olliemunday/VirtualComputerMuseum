"""Preview renders of the exported GLB (re-imported into an empty scene).

Run headless:  blender -b -P scripts/render.py -- OUT_DIR [width] [samples]
Approximates the 3d-web look: no world light, the baked lightmaps (emissive) carry the room
lighting, the unlit SkyDome shows the panorama, plus one dim warm spot over the table.
Writes OUT_DIR/frutiger-aero_main.png (three cam (1.5, 1.5, 5.2) -> (-0.5, 1.2, -1)),
OUT_DIR/frutiger-aero_left.png (2.8, 1.6, 4.5) -> (-3.5, 1.3, 0.5), OUT_DIR/frutiger-aero_close.png
(1.6, 1.4, 2.4) -> (0, 1.0, 0) and OUT_DIR/frutiger-aero_pano.jpg (the dome panorama at 2048 x 1024).
The near-zone exterior (meadow, grass, trees, lake) is unlit + baked like the room: it shows as is.
"""
import bpy, sys, math
from mathutils import Vector

GLB = '/Volumes/Extreme Pro/Projects/Virtual iMac/3d-web/public/frutiger-aero.glb'
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = argv[0] if argv else '/tmp'
W = int(argv[1]) if len(argv) > 1 else 1600
SAMPLES = int(argv[2]) if len(argv) > 2 else 128

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=GLB)
scene.render.engine = 'CYCLES'
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for dv in prefs.devices:
        dv.use = True
    scene.cycles.device = 'GPU'
except Exception:
    pass
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = True
vt = [i.identifier for i in scene.view_settings.bl_rna.properties['view_transform'].enum_items]
for cand in ('Khronos PBR Neutral', 'AgX'):   # the app's default tone mapping (Neutral, exposure ~1)
    if cand in vt:
        scene.view_settings.view_transform = cand
        break
try:
    scene.view_settings.view_transform = 'Khronos PBR Neutral'
except TypeError:
    pass
print('VIEW', scene.view_settings.view_transform)
# three.js has no GI: emissive lightmaps must not light each other. Diffuse sees only the spot,
# glossy surfaces reflect the emissive room and dome once (like an env map would).
scene.cycles.diffuse_bounces = 0
scene.cycles.glossy_bounces = 1
scene.cycles.transmission_bounces = 4
scene.cycles.transparent_max_bounces = 8
for m in bpy.data.materials:
    m.cycles.emission_sampling = 'NONE'
# unlit plants: three multiplies COLOR_0 (baked light) into the base colour; make sure the import does too
for m in bpy.data.materials:
    if not m.name.startswith('FA_Veg_') or not m.node_tree:
        continue
    nt = m.node_tree
    if any(n.bl_idname == 'ShaderNodeVertexColor' for n in nt.nodes):
        continue
    for ti in [n for n in nt.nodes if n.bl_idname == 'ShaderNodeTexImage']:
        links = [l for l in ti.outputs['Color'].links]
        if not links:
            continue
        vc = nt.nodes.new('ShaderNodeVertexColor')
        mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'
        mx.inputs['Factor'].default_value = 1.0
        A = [x for x in mx.inputs if x.name == 'A' and x.type == 'RGBA'][0]
        B = [x for x in mx.inputs if x.name == 'B' and x.type == 'RGBA'][0]
        Rs = [x for x in mx.outputs if x.type == 'RGBA'][0]
        nt.links.new(ti.outputs['Color'], A); nt.links.new(vc.outputs['Color'], B)
        for l in links:
            nt.links.new(Rs, l.to_socket)
        print('VC hooked', m.name)
w = bpy.data.worlds.new('dark')
w.use_nodes = True
w.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.0
scene.world = w

sd = bpy.data.lights.new('TableSpot', 'SPOT')
sd.energy = 60
sd.color = (1.0, 0.92, 0.8)
sd.spot_size = math.radians(60)
sp = bpy.data.objects.new('TableSpot', sd)
scene.collection.objects.link(sp)
sp.location = (0.3, -0.8, 2.9)      # Blender coords (three (0.3, 2.9, 0.8))
sp.rotation_euler = (math.radians(15), 0, 0)
dome = bpy.data.objects.get('SkyDome')
if dome:
    dome.visible_shadow = False
    dome.visible_diffuse = False

for o in bpy.data.objects:
    if o.type == 'MESH':
        o.visible_shadow = False        # baked: no extra shadows from the preview spot on the outside
for name, loc, tgt, lens in (('main', (1.5, -5.2, 1.5), (-0.5, 1.0, 1.2), 20),
                             ('left', (2.8, -4.5, 1.6), (-3.5, -0.5, 1.3), 20),
                             ('close', (1.6, -2.4, 1.4), (0.0, 0.0, 1.0), 24)):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_end = 50
    c = bpy.data.objects.new(name, cd)
    scene.collection.objects.link(c)
    c.location = loc
    c.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    scene.camera = c
    scene.render.resolution_x = W
    scene.render.resolution_y = W * 9 // 16
    scene.render.filepath = '%s/frutiger-aero_%s.png' % (OUT, name)
    bpy.ops.render.render(write_still=True)
    print('RENDERED', scene.render.filepath)
import subprocess
SKY = '/Volumes/Extreme Pro/Projects/Virtual iMac/models/scenes/frutiger-aero/textures/frutiger-aero_sky.jpg'
subprocess.run(['sips', '-Z', '2048', SKY, '--out', '%s/frutiger-aero_pano.jpg' % OUT], check=True, capture_output=True)
