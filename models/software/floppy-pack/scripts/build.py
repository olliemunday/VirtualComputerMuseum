"""3.5" floppy pack: a stack of 22 disks lying flat (label up). The package script
hides the disks above its count.
Each disk is the real stock disk model (3d-web/public/3.5-floppy.glb: same meshes, materials and textures), so a disk looks the same in the pack and out of it.
Run from the model folder:  blender -b -P scripts/build.py     Output: floppy-pack.glb (+ copy in 3d-web/public/)."""
import bpy, bmesh, math, os, shutil
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, "..", "..", "..", "3d-web", "public", "3.5-floppy.glb")
OUT = os.path.join(ROOT, "floppy-pack.glb")
PUB = os.path.join(ROOT, "..", "..", "..", "3d-web", "public", "floppy-pack.glb")
N, T, DW, DH, PAD, MM = 22, 3.3, 90.0, 94.0, 0.8, 0.001

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
bpy.context.view_layer.update()
root = bpy.data.objects["Floppy35"]
case = bpy.data.objects["Floppy35_Case"]
# split the shell and the label face apart so the label is its own part (the package script puts each disk's name on it)
bpy.ops.object.select_all(action='DESELECT'); bpy.context.view_layer.objects.active = case; case.select_set(True)
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.separate(type='MATERIAL'); bpy.ops.object.mode_set(mode='OBJECT')
parts = [o for o in bpy.data.objects if o.type == 'MESH']
for o in parts:
    mn = o.material_slots[0].material.name if o.material_slots and o.material_slots[0].material else ""
    o.name = {"Shell": "Shell", "Label": "Label", "Media": "Disk", "Shutter": "Shutter", "Slider": "Slider"}.get(mn.split(".")[0], o.name)
bpy.context.view_layer.update()
# stock disk: thickness along z, long side along y; centre it on x/y and stack along z
src = {o.name: o for o in parts}
xs = [v.co.x for o in parts for v in o.data.vertices]; ys = [(o.matrix_world @ v.co).y for o in parts for v in o.data.vertices]
cy = (min(ys) + max(ys)) / 2
for n in range(1, N + 1):
    pr = bpy.data.objects.new("Pack_Disk_%d" % n, None); bpy.context.scene.collection.objects.link(pr)
    pr.location = (0, -cy, (PAD + (n - 1) * T) * MM)
    for nm, o in src.items():
        c = o.copy(); c.name = "Pack_Disk_%d_%s" % (n, nm)
        bpy.context.scene.collection.objects.link(c)
        c.parent = pr; c.matrix_parent_inverse.identity(); c.matrix_basis = o.matrix_world.copy()
for o in list(src.values()) + [root]:
    bpy.data.objects.remove(o)

def mat(name, color, rough, alpha=1.0, metal=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    b.inputs["Alpha"].default_value = alpha
    if alpha < 1:
        for a, v in (("surface_render_method", 'BLENDED'), ("blend_method", 'BLEND')):
            if hasattr(m, a): setattr(m, a, v)
    return m

bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', export_apply=True, export_image_format='WEBP',
                          export_image_quality=90, export_yup=True)
shutil.copy(OUT, PUB)
print("wrote", OUT, os.path.getsize(OUT) // 1024, "KB")
