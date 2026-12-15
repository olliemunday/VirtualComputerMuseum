"""Check renders of hard-drive-ide-1.blend. Never saves the .blend.
Usage: blender -b hard-drive-ide-1.blend --python render.py -- OUT_DIR
Writes OUT_DIR/top.png (label side, connectors toward the camera) and OUT_DIR/bottom.png (PCB side).
"""
import bpy, sys, os, math
from mathutils import Vector

OUT = sys.argv[sys.argv.index('--') + 1]
sc = bpy.context.scene
for eng in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
    try:
        sc.render.engine = eng
        break
    except TypeError:
        pass
sc.render.resolution_x, sc.render.resolution_y = 1400, 1000
sc.render.image_settings.file_format = 'PNG'
sc.view_settings.view_transform = 'Standard'

w = bpy.data.worlds.new('chk')
w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (0.55, 0.57, 0.6, 1)
w.node_tree.nodes['Background'].inputs[1].default_value = 0.35
sc.world = w

cam = bpy.data.objects.new('chk_cam', bpy.data.cameras.new('chk_cam'))
cam.data.lens = 70
sc.collection.objects.link(cam)
sc.camera = cam


def light(loc, energy):
    d = bpy.data.lights.new('chk_l', 'AREA')
    d.energy, d.size = energy, 0.3
    o = bpy.data.objects.new('chk_l', d)
    o.location = loc
    o.rotation_euler = (Vector((0, 0, 0.012)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    sc.collection.objects.link(o)
    return o


def shot(name, loc, up_flip=False):
    cam.location = loc
    q = (Vector((0, 0, 0.012)) - Vector(loc)).to_track_quat('-Z', 'Y')
    cam.rotation_euler = q.to_euler()
    sc.render.filepath = os.path.join(OUT, name)
    bpy.ops.render.render(write_still=True)


root = bpy.data.objects['HDD1_Root']
l1, l2 = light((0.25, 0.3, 0.35), 12), light((-0.3, 0.1, 0.25), 5)
shot('top.png', (0.13, 0.27, 0.2))
shot('rear.png', (0.03, 0.3, 0.045))
root.rotation_euler = (0, math.pi, 0)          # flip: PCB up
shot('bottom.png', (0.13, 0.27, 0.2))
