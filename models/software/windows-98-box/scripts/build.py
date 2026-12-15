"""Build the packed Windows 98 display model, then render unpacking views.

Run with Blender in background mode. artwork.py generates the face textures.
Coordinates below are millimetres, with -Y forward and Z up; GLB is in metres.
"""
import math
import shutil
from pathlib import Path

import bpy
from mathutils import Matrix, Vector


ROOT = Path(__file__).resolve().parents[1]
NAME = ROOT.name
W, H, D, T = 203, 254, 51, 1.35
BW, BH, BT = 180, 217, 5.5
SW, SH, ST = 125, 126, 2.6
DW, DH, DT = 90, 94, 3.3
RIM = H - T

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'


def material(name, color=(1, 1, 1), rough=.5, metal=0, image=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (*color, 1)
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Specular IOR Level'].default_value = .30
    bsdf.inputs['Metallic'].default_value = metal
    mat.diffuse_color = (*color, 1)
    if image:
        tex = mat.node_tree.nodes.new('ShaderNodeTexImage')
        tex.image = bpy.data.images.load(str(ROOT / 'textures' / f'{image}.png'))
        mat.node_tree.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    return mat


# Each face owns its UVs; joined slabs retain one transform for the whole part.
class Part:
    def __init__(self):
        self.verts, self.faces, self.finish = [], [], []

    def add(self, verts, faces, finishes):
        offset = len(self.verts)
        self.verts.extend(verts)
        self.faces.extend([[i + offset for i in f] for f in faces])
        self.finish.extend(finishes)

    def slab(self, x0, x1, y0, y1, z0, z1, mat, **paint):
        verts = [(x,y,z) for z in (z0,z1) for y in (y0,y1) for x in (x0,x1)]
        faces = [(0,2,3,1),(4,5,7,6),(0,1,5,4),(3,2,6,7),(2,0,4,6),(1,3,7,5)]
        sides = ('down','up','front','back','left','right')
        self.add(verts, faces, [paint.get(side, (mat, None)) for side in sides])

    def prism(self, outline, y0, y1, mat, front=None, back=None):
        n = len(outline)
        verts = [(x,y,z) for y in (y0,y1) for x,z in outline]
        faces = [list(range(n)), list(reversed(range(n, 2*n)))]
        faces += [(i, i+n, (i+1)%n+n, (i+1)%n) for i in range(n)]
        self.add(verts, faces, [front or (mat,None), back or (mat,None)] + [(mat,None)]*n)

    def ring(self, inner, outer, y0, y1, edge, front, back, c=(0,0), n=128):
        verts = [(c[0]+r*math.cos(2*math.pi*i/n), y, c[1]+r*math.sin(2*math.pi*i/n))
                 for y in (y0,y1) for r in (inner, outer) for i in range(n)]
        faces, finishes = [], []
        for i in range(n):
            j = (i+1)%n
            faces += [(i,n+i,n+j,j), (2*n+i,2*n+j,3*n+j,3*n+i),
                      (n+i,3*n+i,3*n+j,n+j), (i,j,2*n+j,2*n+i)]
            finishes += [front, back, (edge,None), (edge,None)]
        self.add(verts, faces, finishes)

    def create(self, name, loc=(0,0,0), parent=None):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([tuple(v*.001 for v in co) for co in self.verts], [], self.faces)
        mesh.update()
        uv = mesh.uv_layers.new(name='Print UV')
        mats = list(dict.fromkeys(mat for mat,_ in self.finish))
        for mat in mats:
            mesh.materials.append(mat)
        for poly, (mat, fn) in zip(mesh.polygons, self.finish):
            poly.material_index = mats.index(mat)
            if fn:
                for loop in poly.loop_indices:
                    uv.data[loop].uv = fn(*self.verts[mesh.loops[loop].vertex_index])
        ob = bpy.data.objects.new(name, mesh)
        scene.collection.objects.link(ob)
        ob.parent = parent
        ob.location = Vector(loc)*.001
        return ob


def face(name, uv, rough=.43, metal=0):
    return material(name, rough=rough, metal=metal, image=name), uv


def front(w, h):
    return lambda x,y,z: (x/w+.5, z/h+.5)


def back(w, h):
    return lambda x,y,z: (.5-x/w, z/h+.5)


board = material('Uncoated board', (.52,.45,.35), .91)
edge = material('Bleached board edges', (.81,.79,.72), .83)
paper = material('Paper edges', (.90,.88,.81), .88)
ink = material('Book binding edge', (.075,.096,.13), .65)
traymat = material('Folded kraft insert', (.38,.29,.19), .94)
metal = material('Brushed shutter', (.66,.68,.71), .29, .85)
plastic = material('Floppy shell', (.35,.33,.24), .55)

box = Part()
box.slab(-W/2,W/2,-D/2,-D/2+T,0,RIM,edge,
         front=face('box_front',lambda x,y,z:(x/W+.5,z/RIM)))
box.slab(-W/2,W/2,D/2-T,D/2,0,RIM,board,
         back=face('box_back',lambda x,y,z:(.5-x/W,z/RIM)))
box.slab(-W/2,-W/2+T,-D/2+T,D/2-T,0,RIM,board,
         left=face('box_left',lambda x,y,z:(.5-y/D,z/RIM)))
box.slab(W/2-T,W/2,-D/2+T,D/2-T,0,RIM,board,
         right=face('box_right',lambda x,y,z:(.5+y/D,z/RIM)))
box.slab(-W/2+T,W/2-T,-D/2+T,D/2-T,0,T,edge,
         down=face('box_bottom',lambda x,y,z:(x/W+.5,.5-y/D)))
body = box.create('Win98_Box')

panel = Part()
panel.slab(-W/2,W/2,-D+T,T,0,T,board,
           up=face('box_top',lambda x,y,z:(x/W+.5,(y+D-T)/D)))
panel.prism([(-W/2+6,-17),(W/2-6,-17),(W/2-3,-13),(W/2-3,0),
             (-W/2+3,0),(-W/2+3,-13)], -D+2*T+.2,-D+3*T+.2,edge)
lid = panel.create('Win98_Box_Lid',(0,D/2-T,RIM),body)
flaps = []
for side, s in (('L',-1),('R',1)):
    flap = Part()
    # Taper the free edge, as on a die-cut tuck carton.
    outline = [(0,-D/2+4),(-s*39,-D/2+8),(-s*39,D/2-6),(0,D/2-3)]
    if s > 0:
        outline.reverse()
    flap.add([(x,y,z) for z in (-T-.12,-.12) for x,y in outline],
             [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],
             [(board,None),(edge,None)]+[(board,None)]*4)
    flaps.append(flap.create('Win98_Box_DustFlap_'+side,(s*(W/2-T),0,RIM),body))

tray = Part()
tray.slab(-96,96,-21,21,4.7,6,traymat)
tray.slab(-96,96,4.7,6,6,191,traymat)
tray.slab(-96,96,6,21,189.7,191,traymat)
for x in (-96,94.7):
    tray.slab(x,x+1.3,6,21,6,189.7,traymat)
tray.create('Win98_Insert')

book = Part()
book.slab(-BW/2+.65,BW/2,-BT/2,-BT/2+.28,-BH/2,BH/2,ink,
          front=face('book_front',front(BW,BH),.65))
book.slab(-BW/2+.65,BW/2,BT/2-.28,BT/2,-BH/2,BH/2,ink,
          back=face('book_back',back(BW,BH),.65))
book.slab(-BW/2,-BW/2+.65,-BT/2,BT/2,-BH/2,BH/2,ink,
          left=face('book_spine',lambda x,y,z:(.5-y/BT,z/BH+.5),.65))
book.slab(-BW/2+.65,BW/2-.4,-BT/2+.28,BT/2-.28,-BH/2+.4,BH/2-.4,paper)
guide = book.create('Win98_Book',(0,-16.8,6+BH/2))

sleeve = Part()
sx, sz, sy, p = SW/2, SH/2, ST/2, .32
notch = [(12*math.cos(i*math.pi/12),sz-8*math.sin(i*math.pi/12)) for i in range(13)]
sleeve.prism([(-sx,-sz),(sx,-sz),(sx,sz),*notch,(-sx,sz)],-sy,-sy+p,edge,
             front=face('sleeve_front',front(SW,SH),.65))
sleeve.slab(-sx,sx,sy-p,sy,-sz,sz,edge,back=face('sleeve_back',back(SW,SH),.65))
for x in (-sx,sx-p):
    sleeve.slab(x,x+p,-sy+p,sy-p,-sz,sz,edge)
sleeve.slab(-sx+p,sx-p,-sy+p,sy-p,-sz,-sz+p,edge)
wallet = sleeve.create('Win98_CDSleeve',(0,-9.8,6+SH/2))

disc = Part()
disc_edge = material('CD polycarbonate edge', (.56,.58,.60), .19, .33)
silver = material('CD data side', (.74,.80,.86), .16, .88)
disc.ring(7.5,60,-.6,.6,disc_edge,face('cd_label',front(120,120),.27,.38),(silver,None))
cd = disc.create('Win98_CD',(0,0,-2.3),wallet)

floppy = Part()
dx, dz, dy = DW/2,DH/2,DT/2
floppy.prism([(-dx,-dz+3),(-dx+3,-dz),(dx,-dz),(dx,dz),(-dx,dz)],-dy,dy,plastic)
floppy.ring(3.6,12.5,dy,dy+.12,metal,(metal,None),(metal,None),c=(0,2),n=64)
disk = floppy.create('Win98_BootDisk',(0,-5.3,6+dz+.32))
for x in (-40,40):
    cut = Part()
    cut.slab(x-2.3,x+2.3,-3,3,35,39.4,plastic)
    tool = cut.create('Punch tool',parent=disk)
    bpy.context.view_layer.update()
    mod = disk.modifiers.new('Write-protect and density aperture','BOOLEAN')
    mod.object = tool
    bpy.context.view_layer.objects.active = disk
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(tool,do_unlink=True)
shutter = Part()
for y0,y1 in ((-dy-.15,-dy-.02),(dy+.02,dy+.15)):
    for x0,x1,z0,z1 in ((-23,-10,-15,15),(1,23,-15,15),(-10,1,-15,-11),(-10,1,11,15)):
        shutter.slab(x0,x1,y0,y1,z0,z1,metal)
shutter.slab(-23,23,-dy-.15,dy+.15,-15.15,-15,metal)
shutter.create('Win98_BootDisk_Shutter',(0,0,-dz+15),disk)
label = Part()
label.prism([(-34,-24),(-32,-26),(32,-26),(34,-24),(34,24),(32,26),(-32,26),(-34,24)],
            -.055,0,paper,front=face('disk_label',front(68,52),.72))
label.create('Win98_BootDisk_Label',(0,-dy-.015,19),disk)

scene.world = bpy.data.worlds.new('Studio ambient')
scene.world.use_nodes = True
scene.world.node_tree.nodes['Background'].inputs[0].default_value = (.65,.68,.73,1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value = .45
scene.view_settings.view_transform = 'Standard'
bpy.ops.file.pack_all()
glb = ROOT / f'{NAME}.glb'
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / f'{NAME}.blend'))
bpy.ops.export_scene.gltf(filepath=str(glb), export_format='GLB', export_yup=True,
                          export_cameras=False, export_lights=False, export_image_format='WEBP',
                          export_image_quality=93)
shutil.copyfile(glb,ROOT.parents[2]/'3d-web'/'public'/glb.name)

floor = Part()
floor.slab(-10000,10000,-10000,10000,-4,-.05,material('Studio floor',(.10,.11,.13),.84))
floor.create('Studio floor')


def aim(obj, point):
    obj.rotation_euler = (Vector(point)-obj.location).to_track_quat('-Z','Y').to_euler()


for name,pos,energy,size in [('Key',(-.5,-.6,.8),20,.62),('Fill',(.7,-.36,.6),9,.7),('Rim',(.22,.54,.7),13,.51)]:
    light = bpy.data.lights.new(name,'AREA')
    light.energy, light.size = energy, size
    ob = bpy.data.objects.new(name,light)
    scene.collection.objects.link(ob)
    ob.location = pos
    aim(ob,(.07,0,.10))

cam = bpy.data.objects.new('Camera',bpy.data.cameras.new('Camera'))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.clip_start = .01
scene.render.engine = 'BLENDER_EEVEE'
scene.view_settings.exposure = -1.7
scene.render.resolution_x, scene.render.resolution_y = 1280, 960
(ROOT / 'renders').mkdir(exist_ok=True)


def shoot(name,pos,target,lens):
    cam.location = pos
    cam.data.lens = lens
    aim(cam,target)
    scene.render.filepath = str(ROOT/'renders'/f'{name}.png')
    bpy.ops.render.render(write_still=True)


shoot('preview',(.34,-.67,.34),(0,0,.121),58)
shoot('front',(0,-.72,.121),(0,0,.121),65)
shoot('back',(.36,.72,.36),(0,0,.121),62)
lid.rotation_euler.x = -2
flaps[0].rotation_euler.y = -math.pi/2
flaps[1].rotation_euler.y = math.pi/2


def lay(obj,x,y,height,twist=0):
    obj.matrix_world = (Matrix.Translation((x,y,height*.001/2+.00022)) @
                        Matrix.Rotation(twist,4,'Z') @ Matrix.Rotation(-math.pi/2,4,'X'))


lay(guide,.218,.035,BT,.05)
lay(wallet,.393,-.11,ST,-.07)
lay(disk,.408,.138,DT+.4,.12)
cd.location.z += .119
bpy.context.view_layer.update()
shoot('contents',(.19,-.63,.84),(.175,-.006,.075),44)
