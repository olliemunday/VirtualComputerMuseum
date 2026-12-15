"""GLB export of hard-drive-ide-1.blend (Draco, JPEG label). Never saves the .blend.
Usage: blender -b hard-drive-ide-1.blend --python build_glb.py -- OUT.glb
Then copy OUT.glb to 3d-web/public/hard-drive-ide-1.glb (catalog.json hdd[].model).
"""
import bpy, sys

OUT = sys.argv[sys.argv.index('--') + 1]
TEX_MAX = 1024

for o in list(bpy.data.objects):
    if o.type in ('CAMERA', 'LIGHT'):
        bpy.data.objects.remove(o)
for i in bpy.data.images:
    if i.source == 'FILE' and i.size[0] and max(i.size) > TEX_MAX:
        f = TEX_MAX / max(i.size)
        i.scale(int(i.size[0] * f), int(i.size[1] * f))

bpy.ops.export_scene.gltf(
    filepath=OUT, export_format='GLB', use_selection=False,
    export_apply=True, export_cameras=False, export_lights=False,
    export_image_format='JPEG', export_jpeg_quality=90,
    export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
    export_draco_position_quantization=14, export_draco_normal_quantization=10,
    export_draco_texcoord_quantization=12,
    export_yup=True, export_extras=True)
print('HDD1 exported', OUT)
