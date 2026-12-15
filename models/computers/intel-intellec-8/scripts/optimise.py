"""Web-optimised GLB from the baked scene (source .blend untouched).

  blender -b intel-intellec-8.blend -P scripts/optimise.py -- [quality]

Writes textures/optimised/*.png (downscaled atlases), intel-intellec-8.optimised.blend and
intel-intellec-8.optimised.glb (WebP textures, Draco meshes). Run after scripts/bake.py.
Sizes: the plain-colour Body and Front atlases drop to 2048; the Panel atlas keeps its full
4096 width so the 1.8 mm panel lettering stays sharp.
"""
import bpy, os, sys

ROOT = '/Volumes/Extreme Pro/Projects/Virtual iMac/models/computers/intel-intellec-8'
OUT = ROOT + '/intel-intellec-8.optimised.glb'
OPT_BLEND = ROOT + '/intel-intellec-8.optimised.blend'
OPT_TEX = ROOT + '/textures/optimised'
PFX = 'INT8_'
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
QUALITY = int(argv[0]) if argv else 82
SCALE = {   # image-name fragment: target width (height keeps the aspect)
    'intellec8_body_': 2048,
    'intellec8_front_': 2048,
    'intellec8_panel_': 4096,
    'intellec8_decals': 2048,
}

os.makedirs(OPT_TEX, exist_ok=True)
exp = bpy.data.collections[PFX + 'Export']
used = {n.image for o in exp.objects if o.type == 'MESH' for m in o.data.materials if m
        for n in m.node_tree.nodes if n.bl_idname == 'ShaderNodeTexImage' and n.image}
for im in used:
    key = next((k for k in SCALE if im.name.startswith(k)), None)
    if key is None:
        continue
    w, h = im.size
    tw = SCALE[key]
    if tw < w:
        im.scale(tw, max(1, round(h * tw / w)))
    base = os.path.splitext(im.name)[0]
    im.filepath_raw = '%s/%s.png' % (OPT_TEX, base)
    im.file_format = 'PNG'
    im.save()
    print('[opt] %s %dx%d -> %dx%d' % (im.name, w, h, im.size[0], im.size[1]))

bpy.ops.wm.save_as_mainfile(filepath=OPT_BLEND, copy=True)
for o in bpy.data.objects:
    o.select_set(False)
for o in exp.objects:
    o.select_set(True)
bpy.context.view_layer.objects.active = [o for o in exp.objects if o.parent is None][0]
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=True, use_active_scene=True,
                          export_apply=True, export_yup=True, export_tangents=False,
                          export_image_format='WEBP', export_image_quality=QUALITY,
                          export_cameras=False, export_lights=False, export_animations=False,
                          export_draco_mesh_compression_enable=True,
                          export_draco_mesh_compression_level=10,
                          export_draco_position_quantization=14,
                          export_draco_normal_quantization=10,
                          export_draco_texcoord_quantization=12)
print('[opt] exported', OUT, os.path.getsize(OUT) // 1024, 'KB')
