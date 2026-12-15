"""Final renders of atari-1040st.blend (after scripts/bake.py) -> renders/final/*.png.

Run:  /Applications/Blender.app/Contents/MacOS/Blender --background \
          <ROOT>/atari-1040st.blend --python <ROOT>/scripts/render.py
Same four views as the draft (front, side_right, top, three_quarter) plus close-ups: keyboard/function strip,
rear ports, left end, right-end floppy, underside. Adds a temporary camera rig and lights; the .blend is NOT
re-saved.
"""
import bpy, math, os
from mathutils import Vector

ROOT = '/Volumes/Extreme Pro/Projects/Virtual iMac/models/computers/atari-1040st'
OUT = ROOT + '/renders/final'
os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene
C = Vector((0.0, 0.0, 0.035))

try:
    sc.render.engine = 'BLENDER_EEVEE'
except Exception:
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 64
sc.render.film_transparent = False
sc.view_settings.view_transform = 'AgX'
w = sc.world or bpy.data.worlds.new('World')
sc.world = w
try:
    w.use_nodes = True
except Exception:
    pass
bg = w.node_tree.nodes.get('Background')
bg.inputs['Color'].default_value = (0.62, 0.64, 0.68, 1.0)
bg.inputs['Strength'].default_value = 0.45


def light(name, kind, loc, energy, size=0.5, target=C):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy
    if kind == 'AREA':
        ld.size = size
    ob = bpy.data.objects.new(name, ld)
    sc.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return ob


light('_key', 'AREA', (0.6, -0.9, 1.0), 25, 0.8)
light('_fill', 'AREA', (-0.9, -0.4, 0.5), 8, 0.8)
light('_rim', 'AREA', (0.2, 1.0, 0.6), 10, 0.8)

cd = bpy.data.cameras.new('_cam')
cam = bpy.data.objects.new('_cam', cd)
sc.collection.objects.link(cam)
sc.camera = cam


def shoot(name, loc, ortho=None, lens=50, rot=None, target=C, res=(1600, 1000), up='Y'):
    sc.render.resolution_x, sc.render.resolution_y = res
    cam.location = loc
    cam.rotation_euler = rot if rot else (Vector(target) - Vector(loc)).to_track_quat('-Z', up).to_euler()
    if ortho:
        cd.type = 'ORTHO'
        cd.ortho_scale = ortho
    else:
        cd.type = 'PERSP'
        cd.lens = lens
    sc.render.filepath = OUT + '/' + name + '.png'
    bpy.ops.render.render(write_still=True)


# the draft's four views
shoot('front', (0.0, -2.0, 0.035), ortho=0.52)
shoot('side_right', (2.0, 0.0, 0.035), ortho=0.34)
shoot('top', (0.0, 0.0, 2.0), ortho=0.52, rot=(0.0, 0.0, 0.0))   # front at the bottom of the image
shoot('three_quarter', (0.62, -0.78, 0.48), lens=50)

# close-ups
shoot('closeup_keyboard_strip', (0.10, -0.36, 0.26), lens=55, target=(0.01, -0.03, 0.055))
light('_rear_fill', 'AREA', (-0.3, 1.2, 0.3), 14, 0.8, target=(0.0, 0.145, 0.03))
shoot('closeup_rear_ports', (0.0, 2.0, 0.035), ortho=0.49, target=(0.0, 0.145, 0.035), res=(1800, 420))
shoot('closeup_left_end', (-2.0, 0.0, 0.035), ortho=0.31, target=(-0.2375, 0.0, 0.035), res=(1600, 520))
shoot('closeup_right_floppy', (0.50, 0.02, 0.14), lens=70, target=(0.2375, 0.07, 0.045))
light('_under_key', 'AREA', (0.4, -0.6, -1.0), 30, 1.0, target=(0.0, 0.0, 0.0))
light('_under_fill', 'AREA', (-0.6, 0.4, -0.8), 12, 1.0, target=(0.0, 0.0, 0.0))
shoot('closeup_underside', (0.0, 0.0, -2.0), ortho=0.52, rot=(math.pi, 0.0, math.pi))
print('RENDER DONE')
