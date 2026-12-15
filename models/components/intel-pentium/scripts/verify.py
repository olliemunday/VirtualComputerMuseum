"""blender -b -P scripts/verify.py : re-import the Draco glb and measure it"""
import bpy, os
from mathutils import Vector
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, "intel-pentium.glb"))
pts = [o.matrix_world @ v.co for o in bpy.context.scene.objects if o.type == "MESH" for v in o.data.vertices]
lo = Vector([min(p[i] for p in pts) for i in range(3)]); hi = Vector([max(p[i] for p in pts) for i in range(3)])
tris = sum(len(p.vertices) - 2 for o in bpy.context.scene.objects if o.type == "MESH" for p in o.data.polygons)
print("VERIFY min_mm", [round(x*1000, 3) for x in lo], "max_mm", [round(x*1000, 3) for x in hi], "tris", tris,
      "images", [(i.name, i.size[:]) for i in bpy.data.images])
