"""Build a generic CD jewel case: the case, tray, lid, and four blank print nodes (front cover, inside of the cover, back
liner, CD label), each with one material of its own, so a package can put any image on them
(node.material.map = host.texture(...)). No artwork is in the model.
"""
from pathlib import Path
import math
import sys

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from geometry import Mesh

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'


def material(name, rgb, rough=.45, metal=0, alpha=1):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*rgb, alpha)
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    for key, value in {'Base Color': (*rgb, 1), 'Roughness': rough, 'Metallic': metal, 'Alpha': alpha}.items():
        bsdf.inputs[key].default_value = value
    if alpha < 1:
        mat.surface_render_method = 'BLENDED'
        mat.use_transparency_overlap = False
    return mat


clear = material('Clear polystyrene windows', (.78, .89, .96), .12, alpha=.037)
rim = material('Clear molded rims', (.70, .81, .88), .19, alpha=.40)
black = material('Charcoal polystyrene tray', (.031, .035, .04), .36)
rib = material('Molded tray highlights', (.052, .059, .066), .32)
paper = material('Cut paper', (.87, .86, .80), .69)
silver = material('CD data side', (.66, .77, .87), .26, .82)
hub = material('Polycarbonate hub', (.46, .51, .52), .24, .31)
# Print materials: white, so a PNG put in the map shows in its own colours. Written UVs cover the whole sheet.
cover_print = material('Front cover print', (1, 1, 1), .52)
liner_print = material('Back liner print', (1, 1, 1), .52)
inside_print = material('Cover inside print', (1, 1, 1), .52)
label_print = material('CD label print', (1, 1, 1), .40, .10)

# Nominal full-size case, 142 x 125 x 10.4 mm. Front faces -Y.
base = Mesh()
base.slab(-71, 71, 4.25, 5.2, 0, 125, clear)
base.slab(-71, 71, 1.15, 4.25, 0, 1.05, rim)
base.slab(-71, 71, 1.15, 4.25, 123.95, 125, rim)
for x in (-71, 69.95):
    base.slab(x, x+1.05, 1.15, 4.25, 1.05, 123.95, rim)
case = base.object('JewelCase_Case', bevel=.21)

tray = Mesh()
tray.slab(-69.9, 69.9, 2.62, 3.93, 1.14, 123.86, black)
tray.slab(-69.9, -58.2, -3.9, 2.62, 1.14, 123.86, black)
for i in range(15):
    x = -69.3+i*.71
    tray.slab(x, x+.26, -4.18, -3.9, 2.2, 122.8, rib)
for z0, z1 in ((1.14, 3.7), (121.3, 123.86)):
    tray.slab(-58, 69.9, .08, 2.62, z0, z1, black)
tray.slab(66.9, 69.9, .08, 2.62, 3.7, 121.3, black)
for x0, x1 in ((-57.8, -41), (52.5, 66.9)):
    for z0, z1 in ((4.0, 15.2), (109.8, 121.0)):
        tray.slab(x0, x1, .66, 2.62, z0, z1, black)
tray.object('JewelCase_Tray', parent=case, bevel=.28)

well = Mesh()
well.ring((59.85, 61.15), .55, 2.62, rib, rib, black)
well.ring((18, 19.2), 1.10, 2.62, black, rib, black)
well.ring((3.4, 7.4), -.75, 2.62, black, rib, black, steps=72)
for i in range(12):
    a = i*math.tau/12
    wedge = [(r*math.cos(a+b), r*math.sin(a+b)) for r, b in
             ((5.9, -.16), (7.85, -.16), (7.85, .16), (5.9, .16))]
    well.prism(wedge, -1.19, .31, rib)
well.object('JewelCase_TrayWell', (5.4, 0, 62.5), case, .12)

door = Mesh()
hinge_x = -60.4
x0, x1 = -59.0-hinge_x, 71-hinge_x
door.slab(x0, x1, -5.20, -4.26, 0, 125, clear)
for z0, z1 in ((0, 1.48), (123.52, 125)):
    door.slab(-1.9, x1, -4.26, 1.6, z0, z1, rim)
door.slab(x1-1.0, x1, -4.26, -.21, 1.48, 123.52, rim)
for z0, z1 in ((1.48, 5.1), (119.9, 123.52)):
    door.slab(-1.9, 2.8, -4.26, 1.55, z0, z1, rim)
for z in (5.1, 119.25):
    door.slab(-1.6, .75, -1.21, 1.19, z, z+.65, rim)
for x in (15, 93):
    for z0, z1 in ((1.52, 3.9), (121.1, 123.48)):
        door.slab(x, x+13, -3.53, -2.45, z0, z1, rim)
for z in (24, 94):
    door.slab(x1-3.46, x1-.97, -1.25, .55, z, z+6.8, rim)
lid = door.object('JewelCase_Lid_Hinge', (hinge_x, 0, 0), case, .19)

# Front cover: a 120.6 mm square sheet behind the lid window. Its own node and material (UV 0..1 over the sheet,
# seen from the front); the sheet behind it is the cover's inside, with its own material (UV 0..1, seen from the tray).
size = 120.6
cover = Mesh()
cover.slab(-size/2, size/2, -4.13, -3.94, -size/2, size/2, cover_print,
           front=(cover_print, lambda x, y, z: (x/size+.5, z/size+.5)))
cover.object('JewelCase_FrontCover', (5.57-hinge_x, 0, 62.5), lid, .05)
sheet = Mesh()
sheet.slab(-size/2, size/2, -3.92, -3.74, -size/2, size/2, inside_print,
           back=(inside_print, lambda x, y, z: (.5-x/size, z/size+.5)))
sheet.object('JewelCase_FrontInsertBack', (5.57-hinge_x, 0, 62.5), lid, .05)

# Back liner: the traycard, 139.4 x 118 mm behind the tray, printed side facing the back (UV 0..1, seen from behind).
liner = Mesh()
liner.slab(-69.7, 69.7, 4.02, 4.14, 3.50, 121.50, liner_print,
           back=(liner_print, lambda x, y, z: (.5-x/139.4, (z-3.5)/118)))
liner.object('JewelCase_BackLiner', parent=case)

# CD: the printed annulus is recessed 0.1 mm and its label is a thin ring of its own (UV 0..1 over 120 mm, seen from the front).
disc = Mesh()
for limits, y0, face, reverse in [((7.5, 19.5), -.60, hub, hub),
                                  ((19.5, 59.56), -.50, silver, silver),
                                  ((59.56, 60), -.60, hub, silver)]:
    disc.ring(limits, y0, .60, hub, face, reverse, steps=160)
cd = disc.object('JewelCase_CD', (5.4, .23, 62.5), case)
lab = Mesh()
lab.ring((19.5, 59.56), -.60, -.50, label_print, (label_print, lambda x, y, z: (x/120+.5, z/120+.5)), label_print, steps=160)
lab.object('JewelCase_CD_Label', parent=cd)
# Orientation marker: the app lays a disc in the hand label up and "shutter" away. A CD has no shutter, so a 1 mm cube
# buried inside the disc at the top of the print (where the label text reads upright from) stands in for it: held, the print
# stays the way up it is in the case instead of turning 180 degrees. Not visible.
mark = Mesh()
mark.slab(-.5, .5, -.2, .2, 39.5, 40.5, hub)
mark.object('JewelCase_CD_Shutter', parent=cd)

# Lay the case flat on the table, front up: the lid then opens like a clamshell. Origin at the bottom centre.
case.rotation_euler.x = -math.pi/2
case.location = (0, -.0625, .0052)

for ob in (case, lid, cd):
    ob.select_set(False)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'jewel-case.blend'))
bpy.ops.export_scene.gltf(filepath=str(ROOT/'jewel-case.glb'), export_format='GLB', export_yup=True)
