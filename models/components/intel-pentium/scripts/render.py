"""Check renders: blender -b intel-pentium.blend -P scripts/render.py"""
import bpy, math, os
from mathutils import Vector
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x, sc.render.resolution_y = 1400, 1000
sc.view_settings.view_transform = "AgX"
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.56, 0.6, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.35
# table
bpy.ops.mesh.primitive_plane_add(size=0.6, location=(0, 0, 0))
t = bpy.context.object; m = bpy.data.materials.new("table"); m.use_nodes = True
m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.32, 0.22, 0.14, 1)
m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.6
t.data.materials.append(m)
def light(loc, e, s):
    d = bpy.data.lights.new("l", "AREA"); d.energy = e; d.size = s
    o = bpy.data.objects.new("l", d); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector((0, 0, 0.003)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
light((0.12, -0.15, 0.25), 2.0, 0.25); light((-0.2, 0.05, 0.15), 0.6, 0.3)
cd = bpy.data.cameras.new("c"); cd.lens = 70; cam = bpy.data.objects.new("c", cd)
sc.collection.objects.link(cam); sc.camera = cam
def shoot(loc, target, path):
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)
chip = [o for o in sc.objects if o.name.startswith("intel")][0]
shoot((0.0, -0.13, 0.12), (0, 0, 0.004), os.path.join(ROOT, "renders/preview.png"))
# underside: flip chip pins-up beside view
t.hide_render = True
chip.rotation_euler = (math.radians(180), 0, 0); chip.location.z = 0.006
w.node_tree.nodes["Background"].inputs[1].default_value = 0.45
shoot((0.05, -0.11, 0.12), (0, 0, 0.004), os.path.join(ROOT, "renders/underside.png"))
