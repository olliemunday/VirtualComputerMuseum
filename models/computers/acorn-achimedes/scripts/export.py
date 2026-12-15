"""Export the A3010 hierarchy (A3010_Root and children; no stage lights or camera) to acorn-a3010.glb.

  Blender --background acorn-a3010.blend --python scripts/export.py
"""
import bpy, os

ROOT = os.path.dirname(bpy.data.filepath)
OUT = ROOT + '/acorn-a3010.glb'

root = bpy.data.objects['A3010_Root']
bpy.ops.object.select_all(action='DESELECT')
for ob in [root] + list(root.children_recursive):
    ob.hide_set(False)
    ob.select_set(True)
bpy.context.view_layer.objects.active = root
# extras carry the power rocker's on/off angles (A3010_Power_Switch_Rocker: off_deg / on_deg)
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=True, export_apply=True,
                          export_yup=True, export_extras=True, export_image_format='JPEG', export_image_quality=60, export_cameras=False, export_lights=False)
print('EXPORTED', OUT, os.path.getsize(OUT) // 1024, 'KB')
