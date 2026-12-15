"""One-pass finished model of the OVISLINK LE-8029AS REV:3.0 PCI NIC.

Run from the card directory:
  blender --background --factory-startup --python scripts/build.py

The frame is metres, with the root at the PCI bracket inner face, at the
lower PCB datum. +Y points rearward, +Z is up, -X is the PCI component face.
Authoring uses a 180-degree rotated plan for convenient photo coordinates.
The board is 132.8 x 70.1 x 1.6 mm;
the dimensions are reconciled from the exact-board photos using PCI's 1.27 mm
finger pitch, not from the misleading SVG page size.
"""
import bpy, bmesh, math, os
from mathutils import Vector, Matrix
from mathutils.geometry import delaunay_2d_cdt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BLEND = os.path.join(ROOT, 'ovislink-le8029as.blend')
GLB = os.path.join(ROOT, 'pc-nic-ovislink-le8029as.glb')
PFX, MM = 'OVIS_', .001
L, H, T = 132.8, 70.1, 1.6
MATS = {}
CARD = None
ROOT_OB = None


def lin(v):
    v /= 255.0
    return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4


def mat(name, rgb, metal=0, rough=.5, image=None):
    m = bpy.data.materials.new(PFX + name); m.use_nodes = True
    bs = m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value = tuple(lin(x) for x in rgb) + (1,)
    bs.inputs['Metallic'].default_value, bs.inputs['Roughness'].default_value = metal, rough
    if image:
        tex = m.node_tree.nodes.new('ShaderNodeTexImage'); tex.image = image
        m.node_tree.links.new(tex.outputs['Color'], bs.inputs['Base Color'])
    MATS[name] = m; m.diffuse_color = tuple(lin(x) for x in rgb) + (1,); return m


def materials():
    mat('PCB Green', (27, 101, 57), rough=.37); mat('PCB Edge', (15, 57, 34), rough=.5)
    mat('Gold', (188, 145, 53), .72, .25); mat('Solder', (175, 178, 170), .82, .27)
    mat('IC Black', (16, 17, 17), rough=.45); mat('Socket', (10, 11, 11), rough=.62)
    mat('Connector Black', (7, 8, 8), rough=.5); mat('Connector White', (213, 211, 198), rough=.45)
    mat('Steel', (145, 149, 151), .92, .24); mat('Steel Dark', (55, 59, 60), .85, .32)
    mat('Ceramic', (177, 115, 54), rough=.53); mat('Crystal', (170, 177, 179), .88, .2)
    mat('White Silk', (220, 224, 209), rough=.42); mat('Red Label', (152, 38, 34), rough=.5)
    mat('Green LED', (52, 142, 53), .1, .22); mat('Amber LED', (185, 94, 15), .1, .25)
    mat('Paper', (228, 221, 199), rough=.82); mat('Trace', (67, 130, 68), rough=.35)
    mat('Carbon', (85, 76, 59), rough=.48); mat('Backplate Ink', (45, 45, 40), rough=.78)
    mat('Floor', (47, 51, 57), rough=.85)
    for side in ('top', 'bottom'):
        p = os.path.join(ROOT, 'model', 'surfaces', side + '.png')
        if os.path.exists(p):
            im = bpy.data.images.load(p); im.name = PFX + side + '_surface'; mat('Surface_' + side, (27, 101, 57), rough=.4, image=im)
        else:
            raise FileNotFoundError(f'{p} missing: run scripts/prepare_surfaces.py')


def add(ob, parent=True):
    CARD.objects.link(ob)
    for c in list(ob.users_collection):
        if c != CARD: c.objects.unlink(ob)
    if parent: ob.parent = ROOT_OB
    return ob


class B:
    """Batch geometry by assembly; working dimensions are in mm."""
    def __init__(self, name):
        self.name, self.bm, self.mats = name, bmesh.new(), []

    def face(self, verts, material):
        if material not in self.mats: self.mats.append(material)
        self.bm.faces.new(verts).material_index = self.mats.index(material)

    def prism(self, loops, a, b, axis, front, back=None, side=None):
        points, faces = [], []
        for lp in loops:
            faces.append(list(range(len(points), len(points) + len(lp))))
            points.extend(Vector(p) for p in lp)
        vo, _, fo, orig, _, _ = delaunay_2d_cdt(points, [], faces, 2, 1e-6)
        ids = {old: i for i, source in enumerate(orig) for old in source}
        def vertex(p, at):
            x,y,z = (at,p.x,p.y) if axis=='X' else ((p.x,at,p.y) if axis=='Y' else (p.x,p.y,at))
            return self.bm.verts.new((x*MM,y*MM,z*MM))
        va, vb = [[vertex(p,pos) for p in vo] for pos in (a,b)]
        for f in fo:
            self.face([va[k] for k in f], front)
            self.face([vb[k] for k in reversed(f)], back or front)
        for lp in faces:
            for k, j in zip(lp, lp[1:]+lp[:1]):
                i,j=ids[k],ids[j]
                if i!=j: self.face([va[i],va[j],vb[j],vb[i]],side or front)

    def box(self, x0,x1,y0,y1,z0,z1,m):
        vs=[self.bm.verts.new((x*MM,y*MM,z*MM)) for x in (x0,x1) for y in (y0,y1) for z in (z0,z1)]
        for f in ((0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)):
            self.face([vs[i] for i in f],m)

    def finish(self, uv=False):
        bmesh.ops.recalc_face_normals(self.bm, faces=list(self.bm.faces))
        if uv:
            layer = self.bm.loops.layers.uv.new('UVMap')
            for f in self.bm.faces:
                for l in f.loops: l[layer].uv=(l.vert.co.y/(L*MM),l.vert.co.z/(H*MM))
        me=bpy.data.meshes.new(PFX+self.name); self.bm.to_mesh(me); self.bm.free()
        for m in self.mats: me.materials.append(MATS[m])
        return add(bpy.data.objects.new(PFX+self.name,me))


def ring(x,y,r,n=24):
    return [(x+r*math.cos(k*math.tau/n),y+r*math.sin(k*math.tau/n)) for k in range(n)]


def bevel(o, mm):
    b=o.modifiers.new('Edge radii','BEVEL'); b.width=mm*MM; b.segments=2
    return o


def cube(name, loc, dims, material, bevel=0, parent=True):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object; o.name = PFX + name; o.dimensions = tuple(v * MM for v in dims)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True); o.data.materials.append(MATS[material])
    if bevel:
        b = o.modifiers.new('edge radius', 'BEVEL'); b.width = bevel * MM; b.segments = 2
    return add(o, parent)


def cylinder(name, loc, radius, depth, material, axis='X', verts=20, bevel=0, parent=True):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius * MM, depth=depth * MM, location=loc)
    o = bpy.context.object; o.name = PFX + name
    if axis == 'Y': o.rotation_euler[0] = math.pi / 2
    elif axis == 'X': o.rotation_euler[1] = math.pi / 2
    o.data.materials.append(MATS[material])
    if bevel:
        b = o.modifiers.new('edge radius', 'BEVEL'); b.width = bevel * MM; b.segments = 2
    return add(o, parent)


def text(name, body, loc, size, material='White Silk', face='X', extrude=.015, align='CENTER'):
    c = bpy.data.curves.new(PFX + name, 'FONT'); c.body = body; c.align_x = align; c.size = size * MM; c.extrude = extrude * MM; c.resolution_u=3; c.materials.append(MATS[material])
    o = bpy.data.objects.new(PFX + name, c); CARD.objects.link(o); o.parent = ROOT_OB; o.location = loc
    if face == 'X': o.rotation_euler = Matrix(((0,0,1),(1,0,0),(0,1,0))).to_euler()
    elif face == 'NEG_X': o.rotation_euler = Matrix(((0,0,-1),(-1,0,0),(0,1,0))).to_euler()
    elif face == 'NEG_Y': o.rotation_euler[0] = math.pi / 2
    return o


def board():
    outline = [(0,0),(0,H-.6),(.6,H),(L-.7,H),(L,H-.7),(L,7.4),(122,7.4),
               (122,.6),(121.4,0),(107.25,0),(106.85,.4),(106.85,6.8)]
    outline += [(105.82+1.03*math.cos(k*math.pi/8),6.8+1.03*math.sin(k*math.pi/8)) for k in range(1,9)]
    outline += [(104.79,.4),(104.39,0),(42.2,0),(41.6,.6),(41.6,7.4),(14.5,7.4),(14.5,.7),(13.8,0)]
    holes = [ring(y,z,r) for y,z,r in [(5.1,65.1,1.86),(127.5,65.0,1.86),(6.7,48.8,1.58),(5.7,3.4,1.58)]]
    b=B('PCB')
    b.prism([outline]+holes,T/2,-T/2,'X','Surface_top','Surface_bottom','PCB Edge')
    return bevel(b.finish(uv=True),.12)


def holes_and_fingers():
    # Occupied positions counted in the P1/P2 finger crops, from bracket outward.
    groups = [('Component',.8,[2,3,4,5,8,10,11,12,14,15,16,19,20,21,22,23,25,26,27,28,29,30,31,32,33,34,36,37,43,44,45,46,47,48],[0,1,3,4,5,6,9,10]),
              ('Solder',-.835,[0,1,2,4,12,15,17,19,20,21,22,23,24,26,27,28,29,30,32,33,34,35,41,42,43,44,45,46,47,48],[0,2,3,4,5,6,9,10])]
    for face,x,long,short in groups:
        b=B('PCI_Fingers_'+face)
        for start, idx in [(43.55,long),(108.32,short)]:
            for i in idx:
                y=start+i*1.27; b.box(x,x+.035,y-.41,y+.41,.75,7.14,'Gold')
        b.finish()


def qfp():
    y,z=73.35,31.65
    # D2 p.41: 14 x 20 mm, 30+30+20+20 leads, 0.65 mm nominal pitch (0.5 min).
    cube('RTL8029AS',(2.53*MM,y*MM,z*MM),(2.54,20,14),'IC Black',.24)
    b=B('RTL8029AS_GullWings'); stroke=[(.8,2.4),(.95,2.4),(.95,1.45),(1.85,.6),(1.95,0),(1.78,0),(1.67,.54),(.8,1.36)]
    for axis,n,h,w in [('Z',30,7,0),('Y',20,10,1)]:
        for sign in (-1,1):
            profile=[(x,(z if axis=='Z' else y)+sign*(h+r)) for x,r in stroke]
            for i in range(n):
                pos=(y if axis=='Z' else z)+(i-(n-1)/2)*.65
                b.prism([profile],pos-.15,pos+.15,'Y' if axis=='Z' else 'Z','Solder')
    b.finish()
    cylinder('RTL_PinOneDimple',(3.804*MM,81.1*MM,36.3*MM),.69,.025,'Socket')
    cube('NetWare_Sticker',(3.83*MM,67.9*MM,31.75*MM),(.065,9,13.2),'Paper',.05)
    cube('NetWare_Red',(3.87*MM,67.9*MM,33.8*MM),(.035,8.6,8.5),'Red Label',.04)
    text('RTL_Label_Text','yes',(3.9*MM,67.9*MM,30.9*MM),4.6)
    text('NetWare_Tag','It runs with\nNet Ware',(3.9*MM,67.9*MM,27.45*MM),1.52,'Backplate Ink')
    text('RTL_Chip_Text','RTL8029AS\n8A10GT1\n9844C TAIWAN',(3.83*MM,77.4*MM,32.5*MM),1.53)


def socket(name, y, z, length, width):
    b=B(name+'_Frame')
    def rect(a,b,c,d): return [(a,c),(b,c),(b,d),(a,d)]
    b.prism([rect(y-length/2,y+length/2,z-width/2,z+width/2),rect(y-length/2+1.7,y+length/2-1.7,z-width/2+3.4,z+width/2-3.4)],.8,4.25,'X','Socket')
    bevel(b.finish(),.23)
    b=B(name+'_ContactSlots')
    for i in range(14):
        yy = y+(i-6.5)*2.54
        for zz in (z-7.62,z+7.62):
            b.box(4.25,4.29,yy-.94,yy+.94,zz-1.2,zz+1.2,'Connector Black')
            b.box(4.29,4.48,yy-.58,yy+.58,zz-.49,zz+.81,'Solder')
    b.finish()


def package(name, y, z, length, width, height=4, pins=0, vertical=False, mark=None):
    cube(name,((.8+height/2)*MM,y*MM,z*MM),(height,length,width),'IC Black',.32)
    if pins:
        b=B(name+'_Pins')
        for i in range(pins//2):
            ds=(i-(pins//2-1)/2)*2.54
            for sign in (-1,1):
                yy,zz=(y+sign*(length/2+.36),z+ds) if vertical else (y+ds,z+sign*(width/2+.36))
                dy,dz=(.68,.27) if vertical else (.27,.68)
                b.box(.78,1.8,yy-dy,yy+dy,zz-dz,zz+dz,'Solder')
        b.finish()
    if mark:
        msg,size,rot=mark
        label=text(name+'_Mark',msg,((.828+height)*MM,y*MM,(z+.45)*MM),size)
        label.rotation_euler=(label.rotation_euler.to_matrix()@Matrix.Rotation(rot,3,'Z')).to_euler()


def components():
    qfp(); socket('BOOT_ROM',111.9,45.1,37.0,18)
    package('DC_DC_CFUS0509C',35.6,57.7,34.6,17.6,9.5,mark=('CFUS0509-C\n9841',3.05,math.pi))
    package('T1_LPT100_05',44.6,37.2,9.8,20.5,6.6,16,True,('GTS\nLPT100-05\n9845H',2.0,math.pi/2))
    package('FC22',29.6,19.3,21.7,10.7,5.3,16,False,('GTS\nFC-22\n9845YL',2.75,math.pi))
    package('U3_MTD392N',31.7,37.3,7.25,19.9,4.75,16,True,('MYSON\nMTD392N\n9846 ER',1.52,math.pi/2))
    package('RP1',37.8,33.8,2.5,12,3.75)
    package('U2_EEPROM',111.9,60.65,11.0,6.4,3.1,8,False,('AT93C46',1.28,math.pi))
    cube('X1_20MHz',(2.55*MM,64.35*MM,61.05*MM),(3.5,11.5,12.6),'Crystal',.8)
    cube('X1_Clip',(4.41*MM,64.35*MM,61.8*MM),(.4,12.8,.45),'Solder',.12)
    text('X1_Stamp','20.000 MHz',(4.32*MM,64.35*MM,59.2*MM),1.36,'Steel Dark')
    # D-shaped transistor case and three through-hole leads.
    b=B('Q1_TO92'); shape=[(75.85,65.55),(81.65,65.55)]+[(78.75+2.9*math.cos(k*math.pi/12),65.55-2.9*math.sin(k*math.pi/12)) for k in range(1,12)][::-1]
    b.prism([shape],1.55,5.8,'X','IC Black'); bevel(b.finish(),.15)
    b=B('ThroughHoleLeads')
    for k in range(3): b.box(.55,1.6,76.2+k*2.54-.21,76.2+k*2.54+.21,64.85,65.35,'Solder')
    for y,z in ((61.9,53.5),(66.9,53.5),(84.95,52.6),(84.95,65.6)): b.box(.55,1.65,y-.26,y+.26,z-.25,z+.25,'Solder')
    b.finish()
    cube('R19_WireLink',(1.8*MM,84.95*MM,59.1*MM),(.6,.62,13),'Solder',.2)
    for name,y,z,r,ht in [('C4',57.15,49.95,2.75,5.6),('C17',46.9,11.65,2.65,5.4),('C18',56.15,11.65,2.65,5.3),('C19',120.3,10.7,2.9,5.8),('C20',128.6,10.85,2.8,5.4)]:
        cylinder(name,((.8+ht/2)*MM,y*MM,z*MM),r,ht,'IC Black','X',24,.19)
        cylinder(name+'_Aluminium',((.83+ht)*MM,y*MM,z*MM),r-.37,.065,'Crystal','X',24,.035)
        s=B(name+'_Vent'); s.box(.863+ht,.893+ht,y-1.06,y+1.06,z-.045,z+.045,'Steel Dark'); s.box(.863+ht,.893+ht,y-.045,y+.045,z-.94,z+.94,'Steel Dark'); s.finish()
    for name,y,z,sy,sz in [('CAP',13.1,60.8,4.9,4.25),('C7',17.6,44.6,5.7,1.8)]:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=12,radius=MM,location=(3.45*MM,y*MM,z*MM)); o=bpy.context.object;o.name=PFX+name;o.scale=(2.45,sy,sz);o.data.materials.append(MATS['Ceramic']);add(o)
    for name,y,z,r,l,m in [('R10',22.0,34.6,1.52,8.7,'Paper'),('D3',25.55,34.6,.69,4.6,'Red Label')]:
        cylinder(name,(2.34*MM,y*MM,z*MM),r,l,m,'Z',20,.16)
        for s in (-1,1): cylinder(name+'_Lead_'+str(s),(1.95*MM,y*MM,(z+s*(l/2+.65))*MM),.25,1.45,'Solder','Z')
        for i,colour in enumerate(('Carbon','Ceramic','Trace','Carbon') if name=='R10' else ('IC Black',)):
            cylinder(name+'_Band_'+str(i),(2.34*MM,y*MM,(z+(i-1.5)*1.45)*MM),r+.015,.29,colour,'Z')
    b=B('SurfaceMount')
    for i,(y,t,vertical) in enumerate([(4.8,15,1),(7.6,15,1),(18.2,34.8,1),(18.4,40.5,1),(25.9,27.4,1),(51.5,24.8,1),(54.4,24.8,1),(54.6,33.15,1),(68.3,24.3,0),(83.7,25.1,0),(77.8,51.7,1),(63.7,51.6,1),(91.55,40.2,1),(71.4,11.8,1),(119.6,4.8,1),(119.6,13,1),(125.2,36.2,1),(128.1,36.2,1),(126.2,50.2,0),(45.7,48,1),(48.4,48,1),(50.8,48,1)]+[(x,58.2,1) for x in (18.9,21.3,24.2,27.0,29.9,32.3,35.4,37.3,39.7,42.4)]):
        z=H-t
        dy,dz=(.58,1.23) if vertical else (1.23,.58)
        b.box(.79,1.31,y-dy,y+dy,z-dz,z+dz,'Solder')
        dy,dz=(dy,dz*.55) if vertical else (dy*.55,dz)
        b.box(1.31,1.52,y-dy,y+dy,z-dz,z+dz,'Carbon' if i%3 else 'Ceramic')
    b.finish()
    b=B('JP1_JP2_J2_Headers')
    for i in range(2):
        t=54.3+i*2.54
        b.box(.8,2.02,11.1,17.7,t-.75,t+.75,'Socket')
        for y in (11.6,14.14,16.68): b.box(2.02,5.4,y-.26,y+.26,t-.26,t+.26,'Gold')
        b.box(2.04,6.15,13.0-i*2.54,17.65-i*2.54,t-.96,t+.96,'Socket')
    b.box(.8,2.36,122.4,128.45,55.3,57.6,'Socket')
    for y in (123.6,126.14):
        b.box(2.36,6.5,y-.27,y+.27,56.2,56.75,'Gold'); b.box(5.97,6.5,y-.27,y+.27,56.75,62.2,'Gold')
    b.finish()


def connectors():
    rj=[(.95,6),(12.65,6),(12.65,20.1),(.95,20.1)]
    cavity=[(2,7.25),(10.7,7.25),(10.7,10.3),(11.6,10.3),(11.6,15.9),(10.7,15.9),(10.7,18.85),(2,18.85)]
    b=B('RJ45_Housing'); b.prism([rj,cavity],-1.55,13,'Y','Connector Black'); bevel(b.finish(),.24)
    cube('RJ45_DepthStop',(6.8*MM,12.4*MM,13.05*MM),(10,.95,12.3),'Socket',.22)
    b=B('RJ45_SpringContacts')
    for i in range(8):
        z=9.38+i*1.02
        b.prism([[(2.05,3),(2.75,5.55),(2.75,10.2),(2.52,10.2),(2.52,5.55),(1.83,3)]],z-.14,z+.14,'Z','Gold')
    b.finish()
    xc,zc=6.8,32.45
    cube('BNC_NylonBody',(6.75*MM,8.05*MM,zc*MM),(12.2,15.4,15.6),'Connector White',.93)
    b=B('BNC_InsulatorCollar'); b.prism([ring(xc,zc,6.3,32),ring(xc,zc,4.14,32)],-3,.45,'Y','Connector White'); bevel(b.finish(),.22)
    b=B('BNC_BayonetShell'); b.prism([ring(xc,zc,4.65,40),ring(xc,zc,3.91,40)],-12.25,-2.4,'Y','Crystal'); bevel(b.finish(),.11)
    for x in (2.1,11.5): cylinder('BNC_BayonetStud',(x*MM,-9.2*MM,zc*MM),.74,1.35,'Crystal','X',16,.12)
    b=B('BNC_CentreInsulator'); b.prism([ring(xc,zc,2.75),ring(xc,zc,.63,16)],-7.25,-3.9,'Y','Connector White'); bevel(b.finish(),.09)
    b=B('BNC_FemaleCentre'); b.prism([ring(xc,zc,.63,16),ring(xc,zc,.37,16)],-7.18,-4.8,'Y','Gold'); b.finish()
    for name,x,m in [('Link',8.9,'Green LED'),('Activity',4.35,'Amber LED')]:
        cube('LED_'+name+'_Base',(x*MM,4.55*MM,42.2*MM),(3.6,8.9,3.9),'Socket',.45)
        cylinder('LED_'+name+'_Lens',(x*MM,-.8*MM,42.2*MM),1.48,2.05,m,'Y',24,.49)


def bracket():
    outer=[(-2.8,103.15),(12.5,103.15),(12.5,99.3),(14.5,97.3),(14.5,-6.95),
           (11,-10.3),(11,-15.35),(10.25,-16.1),(2.7,-16.1),(1.9,-15.35),(1.9,-10.95),
           (-3.9,-5.9),(-3.9,24.6),(-3.25,25.3),(-3.25,35),(-3.9,35.8),(-3.9,97.8),(-2.8,99)]
    ports=[[(.67,5.6),(12.93,5.6),(12.93,20.45),(.67,20.45)],ring(6.8,32.45,5.6),ring(4.35,42.2,1.61),ring(8.9,42.2,1.61)]
    b=B('Bracket_Plate'); b.prism([outer]+ports,-.75,0,'Y','Steel'); bevel(b.finish(),.115)
    ear=[(-3.9,-.75),(12.5,-.75),(12.5,8.8),(10.7,10.4),(4.4,10.4),(4.4,6.6),
         (3.96,5.6),(2.8,5.1),(1.64,5.6),(1.2,6.6),(1.2,10.4),(-2.25,10.4),(-3.9,8.7)]
    b=B('Bracket_SlottedScrewEar'); b.prism([ear],103.15,103.9,'Z','Steel'); bevel(b.finish(),.1)
    for i,(y,z) in enumerate(((6.7,48.8),(5.7,3.4))):
        b=B('Bracket_MountLug_'+str(i)); b.prism([[(-.28,z-2.75),(y+4,z-2.75),(y+4,z+2.75),(-.28,z+2.75)],ring(y,z,1.57)],-.86,-1.61,'X','Steel'); bevel(b.finish(),.11)
        cylinder('Bracket_ScrewHead_'+str(i),(1.34*MM,y*MM,z*MM),2.37,1,'Crystal','X',24,.33)
        cylinder('Bracket_ScrewTail_'+str(i),(-1.95*MM,y*MM,z*MM),1.42,.72,'Crystal','X',20,.1)
        b=B('Bracket_Phillips_'+str(i)); b.box(1.815,1.844,y-.22,y+.22,z-1.16,z+1.16,'Steel Dark'); b.box(1.815,1.844,y-1.16,y+1.16,z-.22,z+.22,'Steel Dark'); b.finish()
    label=text('Bracket_OvisLink','OvisLink',(9.5*MM,-.757*MM,84.75*MM),5,'Steel Dark','NEG_Y',0)
    label.rotation_euler=(label.rotation_euler.to_matrix()@Matrix.Rotation(-math.pi/2,3,'Z')).to_euler()


def markings():
    path=os.path.join(ROOT,'model','surfaces','barcode.png')
    im=bpy.data.images.load(path); im.name=PFX+'P2_Label'; mat('P2_Label',(228,220,193),rough=.72,image=im)
    me=bpy.data.meshes.new(PFX+'P2_Label'); pts=[(53.3,15.7),(93.9,17.5),(93.4,27.5),(53.1,25.8)]
    me.from_pydata([(-.853*MM,y*MM,z*MM) for y,z in pts],[],[(3,2,1,0)]); me.materials.append(MATS['P2_Label']); uv=me.uv_layers.new(name='UVMap')
    for l in me.loops: uv.data[l.index].uv=[(0,0),(1,0),(1,1),(0,1)][l.vertex_index]
    add(bpy.data.objects.new(PFX+'SerialLabel',me))
    text('Silk_BootROM','BOOT ROM',(.817*MM,111.9*MM,55.35*MM),1.36)


def point(ob, target): ob.rotation_euler=(Vector(target)-ob.location).to_track_quat('-Z','Y').to_euler()


def seat():
    r=Matrix.Rotation(math.pi,4,'Z')
    for o in ROOT_OB.children:
        o.matrix_basis=r@o.matrix_basis
    ROOT_OB['Part']='OVISLINK LE-8029AS REV:3.0'
    ROOT_OB['Bus']='32-bit conventional PCI, 5 V key, component face -X'
    ROOT_OB['Mount datum']='Bracket inner face Y=0; PCB mid-plane X=0; PCI finger tip Z=0'


def authored(pt): return Vector((-pt[0]*MM,-pt[1]*MM,pt[2]*MM))


def make_scene():
    global CARD, ROOT_OB
    bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; sc.unit_settings.system='METRIC'; sc.unit_settings.length_unit='MILLIMETERS'
    CARD=bpy.data.collections.new(PFX+'Card'); sc.collection.children.link(CARD); ROOT_OB=bpy.data.objects.new(PFX+'Root',None); ROOT_OB.empty_display_size=.02; CARD.objects.link(ROOT_OB)
    materials(); board(); holes_and_fingers(); components(); connectors(); bracket(); markings(); seat()
    # A separate studio collection prevents the floor/cameras/lights from being
    # selected for the standalone part export.
    studio=bpy.data.collections.new('Studio'); sc.collection.children.link(studio)
    bpy.ops.mesh.primitive_plane_add(size=1, location=authored((0,66,-19)))
    floor=bpy.context.object; floor.name='Studio Floor'; floor.scale=(2,2,2); floor.data.materials.append(MATS['Floor']); studio.objects.link(floor)
    for c in list(floor.users_collection):
        if c!=studio: c.objects.unlink(floor)
    world=bpy.data.worlds.new(PFX+'World'); sc.world=world; world.use_nodes=True; world.node_tree.nodes['Background'].inputs['Color'].default_value=(.085,.091,.105,1); world.node_tree.nodes['Background'].inputs['Strength'].default_value=.42
    for name,loc,en,size in [('Key',(125,31,163),2.15,130),('Rear Fill',(-109,57,92),1.75,112),('Port Fill',(35,-105,73),1.45,86),('Rim',(-33,133,142),1.5,88)]:
        data=bpy.data.lights.new(name,'AREA'); l=bpy.data.objects.new(name,data); studio.objects.link(l)
        data.energy=en; data.shape='DISK'; data.size=size*MM; l.location=authored(loc); point(l,authored((0,59,37)))
    data=bpy.data.cameras.new('Studio Camera'); camera=bpy.data.objects.new('Studio Camera',data); studio.objects.link(camera); sc.camera=camera
    sc.render.engine='BLENDER_EEVEE'; sc.render.resolution_percentage=100; sc.render.image_settings.file_format='PNG'; sc.view_settings.look='AgX - Medium High Contrast'
    sc.render.image_settings.color_mode='RGB'; sc.view_settings.exposure=-.7
    bpy.ops.file.pack_all()


def camera_view(loc,target,scale,width,height):
    sc=bpy.context.scene; camera=sc.camera
    camera.location=authored(loc); camera.data.type='ORTHO'; camera.data.ortho_scale=scale*MM; camera.data.clip_start=.001; camera.data.clip_end=3; point(camera,authored(target))
    sc.render.resolution_x=width; sc.render.resolution_y=height


def render(loc,target,scale,width,height,filename):
    camera_view(loc,target,scale,width,height); sc=bpy.context.scene
    sc.render.filepath=os.path.join(ROOT,'model','final',filename); bpy.ops.render.render(write_still=True)


def renders():
    os.makedirs(os.path.join(ROOT,'model','final'),exist_ok=True)
    render((175,60,44),(0,59,44),180,1360,1040,'front_component.png')
    render((-175,60,44),(0,59,44),180,1360,1040,'back_solder.png')
    render((147,-62,100),(0,57,42),185,1360,1040,'threequarter_component.png')
    render((-147,-62,96),(0,57,42),185,1360,1040,'threequarter_solder.png')
    render((6.3,-170,44),(6.3,0,44),136,760,1300,'edge_bracket.png')
    render((31,-110,54),(6.1,0,30),68,960,1070,'bracket_closeup.png')
    render((71,64,53),(2,72,33),48,1120,850,'controller_closeup.png')


def export():
    for o in bpy.context.selected_objects: o.select_set(False)
    for o in CARD.objects: o.hide_set(False); o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=GLB,export_format='GLB',use_selection=True,export_apply=True,export_yup=True,export_texcoords=True,export_normals=True,export_materials='EXPORT',export_image_format='WEBP',export_image_quality=88,export_draco_mesh_compression_enable=True,export_draco_mesh_compression_level=6,export_cameras=False,export_lights=False,export_animations=False)
    print('GLB',GLB,os.path.getsize(GLB),'bytes')


def main():
    make_scene()
    camera_view((147,-62,100),(0,57,42),185,1360,1040)
    bpy.context.scene.render.filepath='//model/final/threequarter_component.png'
    bpy.context.preferences.filepaths.save_version=0
    for o in bpy.context.selected_objects: o.select_set(False)
    ROOT_OB.select_set(True); bpy.context.view_layer.objects.active=ROOT_OB
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)
    export(); renders()
    bpy.context.view_layer.update()
    print('OVISLINK DONE',len(CARD.objects),'card objects including root;',len(bpy.context.scene.objects),'scene objects')
    depsgraph=bpy.context.evaluated_depsgraph_get()
    for objects in ([bpy.data.objects[PFX+'PCB']], list(ROOT_OB.children)):
        xyz=[o.matrix_world @ Vector(p) for o in objects for p in o.evaluated_get(depsgraph).bound_box]
        spans=[(round(min(v[i] for v in xyz)/MM,3),round(max(v[i] for v in xyz)/MM,3)) for i in range(3)]
        assert all(-150 < a < b < 150 for a,b in spans), spans
        print('BOUNDS mm:', spans)


if __name__=='__main__': main()
