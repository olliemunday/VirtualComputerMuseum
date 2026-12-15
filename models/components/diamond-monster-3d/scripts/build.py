"""Diamond Monster 3D, 1997, PCI 5 V. Build, export and photograph in one run.

In the photo frame, u runs away from the bracket, t down, h out of the
component face. In the scene, -X faces the components, +Y is case rear,
and +Z is up. All mesh data and the GLB are in metres.
"""
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.geometry import delaunay_2d_cdt

HOME = Path(__file__).resolve().parent.parent
PFX = 'M3D_'
MM = .001
TH = 1.60
S = 10.66 / 1.27                  # px/mm, from S14's 32-bit PCI contacts
LEFT, TOP = 102., 106.
GAP = .50                        # PCB edge to the inner plane of the bracket
H = 892. / S
L = 1461. / S
BR_TOP = 5.30                    # top/outside of the bent screw foot
BR_TIP = BR_TOP + 120.02
BR_T = .864
PORT_H = 6.25                    # above the component face, chip-side of bracket
PORTS = [('P1_VGA_Out', 35.45, False), ('P2_VGA_In', 70.60, True)]
MATS = {}
UVS = {}


def V(u, t, h):
    return Vector((-(TH / 2 + h) * MM, -u * MM, (H - t) * MM))


def P(x, y):                     # S14 front pixels, also mirrored S15 pixels
    return GAP + (x-LEFT)/S, (y-TOP)/S


def K(x, y):                     # affine Rev A (S11) photo registration
    return P(LEFT+(x-154)*1461/1388, TOP+(y-66)*892/848)


def circle2(x, y, r, n=20, sy=1, phase=0):
    return [(x+r*math.cos(phase+math.tau*i/n), y+sy*r*math.sin(phase+math.tau*i/n)) for i in range(n)]


def rr(x0, x1, y0, y1, r, n=3):
    return [(x+r*math.cos(i*math.pi/2+j*math.pi/(2*n)), y+r*math.sin(i*math.pi/2+j*math.pi/(2*n)))
            for i, (x,y) in enumerate(((x1-r,y1-r), (x0+r,y1-r), (x0+r,y0+r), (x1-r,y0+r)))
            for j in range(n+1)]


def lin(c):
    return c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4


def mat(name, color, metal=0, rough=.5, image=None):
    rgba = tuple(lin(int(color[i:i+2], 16)/255) for i in (0,2,4))+(1,)
    m = bpy.data.materials.new(PFX+name)
    m.use_nodes = True
    m.diffuse_color = rgba
    bs = m.node_tree.nodes.get('Principled BSDF')
    for k, a in {'Base Color':rgba, 'Metallic':metal, 'Roughness':rough}.items():
        bs.inputs[k].default_value = a
    if image:
        tx = m.node_tree.nodes.new('ShaderNodeTexImage')
        tx.image = image
        tx.extension = 'EXTEND'
        tx.location = -360, 300
        m.node_tree.links.new(tx.outputs['Color'], bs.inputs['Base Color'])
    MATS[name] = m


class B:
    """Small bmesh solids batched by physical part or assembly."""
    def __init__(self, name):
        self.name = PFX+name
        self.bm = bmesh.new()
        self.mats = []

    def face(self, vs, m, smooth=False):
        f = self.bm.faces.new(vs)
        if m not in self.mats:
            self.mats.append(m)
        f.material_index = self.mats.index(m)
        f.smooth = smooth
        return f

    def rings(self, rings, m, cap=True, side=None, smooth=False):
        n = len(rings[0])
        rings = [[self.bm.verts.new(V(*p)) for p in r] for r in rings]
        for a, b in zip(rings, rings[1:]):
            for i in range(n):
                j = (i+1)%n
                self.face([a[i],a[j],b[j],b[i]], side or m, smooth)
        if cap:
            self.face(list(reversed(rings[0])), m)
            self.face(rings[-1], m)

    def extr(self, lp, a, b, m, axes='h', smooth=False):
        fn = {'h': lambda x,y,z:(x,y,z), 'u': lambda x,y,z:(z,x,y),
              't': lambda x,y,z:(x,z,y)}[axes]
        self.rings([[fn(x,y,q) for x,y in lp] for q in (a,b)], m, smooth=smooth)

    def box(self, u0,u1,t0,t1,h0,h1,m):
        self.extr([(u0,t0),(u1,t0),(u1,t1),(u0,t1)],h0,h1,m)

    def mould(self,u,t,w,d,a,b,m,r=.35,ch=.28):
        rings=[]
        for h,inset in ((a,ch),(a+ch,0),(b-ch,0),(b,ch)):
            rings.append([(x,y,h) for x,y in rr(u-w/2+inset,u+w/2-inset,t-d/2+inset,t+d/2-inset,r,2)])
        self.rings(rings,m)

    def cyl(self, u,t,r,h0,h1,m,n=16,sy=1):
        self.extr(circle2(u,t,r,n,sy),h0,h1,m,smooth=True)

    def bead(self,u,t,r,h,m):
        self.rings([[(x,y,z) for x,y in circle2(u,t,r*f,12)]
                    for f,z in ((1,0),(1,h*.37),(.75,h*.82),(.38,h))],m,smooth=True)

    def plate(self, loops, a,b, m0,m1,edge, axes='h', bevel_fn=None, holes=None, constraints=()):
        """Constrained triangulation of a plate and through-holes; extrude the perimeter."""
        verts, faces = [], []
        for lp in loops:
            faces.append(list(range(len(verts),len(verts)+len(lp))))
            verts.extend(Vector(p) for p in lp)
        co, _, fo, ix, _, _ = delaunay_2d_cdt(verts, list(constraints), faces, 2, 1e-6)
        ix = {original:k for k,row in enumerate(ix) for original in row}
        conv = {'h': lambda x,y,z:(x,y,z), 'u': lambda x,y,z:(z,x,y),
                't': lambda x,y,z:(x,z,y)}[axes]
        va,vb = [[self.bm.verts.new(V(*conv(p.x,p.y,bevel_fn(p,q) if bevel_fn else q)))
                  for p in co] for q in (a,b)]
        for f in fo:
            self.face([va[i] for i in reversed(f)],m0)
            self.face([vb[i] for i in f],m1)
        for li, lp in enumerate(faces):
            for k, j in enumerate(lp):
                i, j = ix[j], ix[lp[(k+1)%len(lp)]]
                if i != j:
                    self.face([va[i],va[j],vb[j],vb[i]], (holes or edge) if li else edge)

    def finish(self):
        bm = self.bm
        bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=1e-8)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        if any(m in UVS for m in self.mats):
            uv = bm.loops.layers.uv.new('UVMap')
            for f in bm.faces:
                fn = UVS.get(self.mats[f.material_index])
                if fn:
                    for l in f.loops:
                        l[uv].uv = fn(-l.vert.co.y/MM,H-l.vert.co.z/MM)
        me = bpy.data.meshes.new(self.name)
        bm.to_mesh(me)
        bm.free()
        for m in self.mats:
            me.materials.append(MATS[m])
        ob = bpy.data.objects.new(self.name,me)
        CARD.objects.link(ob)
        ob.parent = ROOT
        return ob


def artwork(fname, side):
    """Register CC0 Fritz images, remove the backing, and grade the solder mask.
    The image covers only the PCB mesh faces. All volume is modelled separately.
    S15 is upside-down with respect to the PCB coordinate frame; flip V in UV.
    """
    path = HOME/'reference'/'images'/fname
    source = bpy.data.images.load(str(path))
    source.scale(1600,1034)
    w,h = source.size
    p = np.empty(w*h*4,np.float32)
    source.pixels.foreach_get(p)
    p = p.reshape(h,w,4)
    gray=(p[:,:,0]+p[:,:,1]+p[:,:,2])/3
    weight=np.clip((p[:,:,1]-gray)*6,0,1)
    p[:,:,0] *= 1-.10*weight
    p[:,:,1] *= 1+.11*weight
    p[:,:,2] *= 1-.48*weight
    p[:,:,3] = 1
    if side == 'Front':
        # Remove the handwritten E, keeping the silk's revision box. Rev A added in mesh ink.
        a=p[h-250:h-223,431:480,:].copy()
        clean=np.median(a[:,0:13,:],axis=1,keepdims=True)
        p[h-247:h-223,447:468,:]=clean[3:,:,:]
    bpy.data.images.remove(source)
    name=PFX+'CC0_PCB_'+side
    image=bpy.data.images.new(name,w,h,alpha=False)
    image.pixels.foreach_set(np.clip(p,0,1).ravel())
    image.update()
    image.pack()
    return image


def setup():
    global CARD, ROOT
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene
    sc.unit_settings.system='METRIC'
    sc.unit_settings.length_unit='MILLIMETERS'
    bpy.context.preferences.filepaths.save_version=0
    CARD=bpy.data.collections.new(PFX+'Card')
    sc.collection.children.link(CARD)
    ROOT=bpy.data.objects.new(PFX+'Root',None)
    CARD.objects.link(ROOT)
    ROOT.empty_display_size=.010
    ROOT['86Box internal name']='diamond_monster_3d'
    ROOT['Assembly']='23150002-402 · 22150002-002 · © 1997 Rev A (front)'
    ROOT['Bus']='PCI 32-bit 5 V; -X component side'
    ROOT['Memory']='2 MiB framebuffer + 2 MiB texture'
    front=artwork('fritz-voodoo-frontsideB.jpg','Front')
    back=artwork('fritz-voodoo-backsideA.jpg','Back')
    for name, image in (('MaskFront',front),('MaskBack',back),('PaperID',back)):
        mat(name,'215437',rough=.42 if name!='PaperID' else .77,image=image)
    UVS['MaskFront']=lambda u,t: ((LEFT+(u-GAP)*S+.5)/1600,1-(TOP+t*S+.5)/1034)
    UVS['MaskBack']=UVS['PaperID']=lambda u,t: ((LEFT+(u-GAP)*S+.5)/1600,1-(927-t*S+.5)/1034)
    for name,color,metal,rough in (
        ('Laminate','a79465',0,.78),('Gold','c69a51',.89,.29),('Zinc','c2c4c4',.92,.32),
        ('Nickel','bcb9ae',.93,.24),('Tin','bbbdb7',.83,.32),('SteelDark','626461',.8,.37),
        ('Chip','282927',0,.73),('ChipInset','20211f',0,.78),('MouldLine','2b2c2a',0,.69),
        ('BlueRear','1d498e',0,.39),('BlueFace','18469e',0,.35),('BlackFace','151818',0,.5),
        ('SocketHole','090d14',0,.64),('RedLine','80554d',0,.6),('Ceramic','b49c79',0,.64),
        ('CeramicPale','c4baa8',0,.53),('Resistor','292a28',0,.63),('Ferrite','535755',0,.65),
        ('Tantalum','ce9a47',0,.6),('TantMark','8e5930',0,.6),('CanBase','222222',0,.62),
        ('SilveryInk','bdc0b5',.10,.66),('CanInk','403e36',0,.78),('DarkInk','253426',0,.78),
        ('Black','191a19',0,.75),('SolderMask','235637',0,.53),('PaperEdge','d2d1c9',0,.8)):
        mat(name,color,metal,rough)


def build_pcb():
    # Three real mounting holes. The lower far copper dot is not drilled through.
    outline=[(102.5,106),(1560,106),(1563,109),(1563,925),(1560,929),
             (1114,929),(1108,931),(1105,936),(1105,992),(1100,998),
             (987,998),(983,994),(983,937),(981,932),(978,929),(973,929),
             (969,932),(968,937),(968,994),(964,998),(446,998),(441,993),
             (441,938),(438,933),(433,930),(237,930),(231,932),(227,937),
             (227,991),(225,996),(220,998),(108,998),(102,994),(102,111)]
    loops=[[P(*xy) for xy in outline]]
    loops += [circle2(*P(x,y),r,26) for x,y,r in ((144,148,1.59),(1520,148,1.59),(144,955,1.59))]
    # Visible ten-pad unpopulated provision by the Diamond mark; no invented top-edge socket.
    footprint=[(202,126),(186,142),(218,142),(202,158),(234,158),
               (202,185),(186,201),(218,201),(202,217),(234,217)]
    loops += [circle2(*P(x,y),.185,10) for x,y in footprint]
    b=B('PCB')
    # Add crease vertices for the insertion bevel while retaining an extruded outline.
    ext=loops[0]
    new=[]; crease=[]
    for a,c in zip(ext,ext[1:]+ext[:1]):
        new.append(a)
        bound=H-1.22
        if min(a[1],c[1]) < bound < max(a[1],c[1]) and (a[0]+c[0])/2 > 36:
            f=(bound-a[1])/(c[1]-a[1]); crease.append(len(new)); new.append((a[0]+f*(c[0]-a[0]),bound))
    loops[0]=new
    def taper(p,h):
        d=max(0,(p.y-H+1.22)/1.22)*.42 if P(430,0)[0] < p.x < P(1110,0)[0] else 0
        return h-d if h==0 else h+d
    b.plate(loops,-TH,0,'MaskBack','MaskFront','Laminate',bevel_fn=taper,
            constraints=list(zip(crease[::2],crease[1::2])))
    ob=b.finish()
    ob['Outline basis']='S14 PCI-pitch scaled, estimated'
    b=B('Unpopulated_Header_Pads')
    for x,y in footprint:
        u,t=P(x,y)
        circles=[circle2(u,t,.365,12),circle2(u,t,.185,10)]
        b.plate(circles,0,.035,'Gold','Gold','Gold')
        b.plate(circles,-TH-.035,-TH,'Gold','Gold','Gold')
    ob=b.finish()
    ob['Identification']='Requested unpopulated SLI provision; pad function not verified from photo'


def build_fingers():
    # Unplated fingers remain unplated, from registered S14 (front) and S15 (back).
    fronts={3,4,5,6,9,11,12,13,15,16,17,19,20,21,22,23,24,26,27,28,29,30,32,33,34,35,
            37,38,44,45,46,47,48,49,52,53,55,56,57,58,59,61,62}
    backs={4,5,8,10,12,13,15,16,18,20,22,23,24,25,26,28,29,30,31,32,34,35,36,37,38,
           42,43,44,46,47,48,49,52,54,55,56,57,58,59,61,62}
    start=P(448,0)[0]
    for label, pins, h, sign in (('Component',fronts,0,1),('Solder',backs,-TH,-1)):
        b=B('PCI_Fingers_'+label)
        for i in sorted(pins):
            u=start+(i-1)*1.27
            ta=(P(0,931)[1] if i not in (12,13) else P(0,934)[1]); tb=H-1.33
            lp=rr(u-.387,u+.387,ta,tb,.23,2)
            b.extr(lp,h,h+sign*.028,'Gold')
        b.finish()['Contact_pitch_mm']=1.27


def print_mesh(name, specs):
    """Fit clean vector lettering to photo boxes; no baked populated-card photos."""
    fonts={}
    for f,name_ in (('heavy','Arial Black.ttf'),('narrow','Arial Narrow.ttf'),('mono','Courier New.ttf')):
        path=Path('/System/Library/Fonts/Supplemental')/name_
        fonts[f]=bpy.data.fonts.load(str(path),check_existing=True) if path.exists() else bpy.data.fonts.get('Bfont Regular')
    b=B(name)
    dg=bpy.context.evaluated_depsgraph_get()
    for txt,u,t,w,d,h,font,m,rot in specs:
        cu=bpy.data.curves.new('InkTemplate','FONT')
        cu.body=txt
        if fonts.get(font): cu.font=fonts[font]
        cu.resolution_u=4
        ob=bpy.data.objects.new('InkTemplate',cu)
        CARD.objects.link(ob)
        bpy.context.view_layer.update()
        me=bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        xx=[v.co.x for v in me.vertices]; yy=[v.co.y for v in me.vertices]
        if not xx: raise ValueError(txt)
        dx=max(xx)-min(xx); dy=max(yy)-min(yy)
        c,s=math.cos(math.radians(rot)),math.sin(math.radians(rot))
        vs=[]
        for v in me.vertices:
            a=((v.co.x-min(xx))/dx-.5)*w
            e=(.5-(v.co.y-min(yy))/dy)*d
            vs.append(b.bm.verts.new(V(u+c*a-s*e,t+s*a+c*e,h)))
        for p in me.polygons:
            f=b.face([vs[i] for i in p.vertices],m)
            if f.normal_update() is None and f.normal.x>0: f.normal_flip()
        bpy.data.meshes.remove(me)
        bpy.data.objects.remove(ob,do_unlink=True)
        bpy.data.curves.remove(cu)
    # Flat decals are not volumetric; explicitly orient them toward the component camera.
    for f in b.bm.faces:
        f.normal_update()
        if f.normal.x>0: f.normal_flip()
    return b.finish()


def lead(b,u,t,side,extent,width,lift,end,m='Tin',kind='gull'):
    # Cross-section in the radial/vertical plane of the lead; sweep once across its width.
    if kind=='j':
        shape=[(-.15,lift),(.27,lift),(.50,lift-.29),(.50,.48),(.34,.16),
               (.09,.055),(-.40,.055),(-.40,.21),(.04,.21),(.24,.35),(.30,.57),(.30,lift-.32),(.14,lift-.15),(-.15,lift-.15)]
    else:
        # toe, knee and entry to the moulding, not flat rectangles.
        shape=[(-.14,lift),(.42,lift),(.66,lift-.2),(extent-.42,.28),(extent-.17,.19),
               (extent,.19),(extent,.045),(extent-.24,.045),(extent-.52,.17),(.52,lift-.33),(.33,lift-.145),(-.14,lift-.145)]
    if side==0: b.extr([(t-a,h) for a,h in shape],u-width/2,u+width/2,m,'u')
    if side==1: b.extr([(u+a,h) for a,h in shape],t-width/2,t+width/2,m,'t')
    if side==2: b.extr([(t+a,h) for a,h in shape],u-width/2,u+width/2,m,'u')
    if side==3: b.extr([(u-a,h) for a,h in shape],t-width/2,t+width/2,m,'t')


def build_ics():
    ink=[]
    def label(txt,u,t,w,d,h,font='mono',m='SilveryInk',rot=0):
        ink.append((txt,u,t,w,d,h+.013,font,m,rot))
    for tag,x,y,d,h,n,lines in (
        ('U4_FBI_QFP240',759,625,32.0,3.55,60,['500-0003-03','BC2822.1 FBI','9721 20001','TAIWAN 1001']),
        ('U12_TMU_QFP208',739,332,28.15,3.40,52,['500-0004-02','BC2801.1 TMU','9720 20001','TAIWAN 1001'])):
        u,t=K(x,y)
        b=B(tag)
        b.mould(u,t,d,d,.26,h,'Chip',.50,.40)
        b.cyl(u-d*.385,t-d*.375,1.32,h,h+.009,'ChipInset',20)
        b.cyl(u+d*.375,t+d*.376,1.38,h,h+.009,'ChipInset',20)
        b.cyl(u-d*.426,t+d*.425,.35,h,h+.012,'ChipInset',14)
        for i in range(n):
            p=(i-(n-1)/2)*.50
            for side,du,dt in [(0,p,-d/2),(1,d/2,p),(2,p,d/2),(3,-d/2,p)]:
                lead(b,u+du,t+dt,side,2.00,.23,1.43,None)
        b.finish()['Pins']=n*4
        label('3Dfx',u+.2,t-d*.22,d*.72,d*.185,h,'heavy',rot=-14)
        label('interactive',u+d*.34,t-d*.135,d*.25,d*.043,h,'narrow',rot=-18)
        for i,line in enumerate(lines):
            label(line,u-d*.085,t+d*(.105+i*.073),d*.63*(len(line)/13),d*.049,h)
    u,t=K(452,418)
    b=B('U10_Front_ICS5342_PLCC68')
    b.mould(u,t,24.23,24.23,.17,4.38,'Chip',1.02,.32)
    b.cyl(u-9.9,t-9.9,.63,4.38,4.39,'ChipInset')
    for i in range(17):
        p=(i-8)*1.27
        for side,du,dt in [(0,p,-12.115),(1,12.115,p),(2,p,12.115),(3,-12.115,p)]:
            lead(b,u+du,t+dt,side,.5,.46,2.82,None,kind='j')
    b.finish()['Pins']=68
    label('ICS',u+3,t-6,4,2.4,4.38,'heavy',rot=90)
    label('GENDAC™',u+3,t+3,11.0,1.94,4.38,'narrow',rot=90)
    label('ICS5342-3',u+.6,t-2,11.7,1.25,4.38,rot=90)
    label('9724/A4710140',u-1.8,t-.65,15,1.25,4.38,rot=90)
    banks=[('U15',1024,292),('U16',1160,292),('U14',1298,292),('U13',1434,292),
           ('U9',1064,622),('U6',1184,622),('U8',1306,622),('U7',1426,622)]
    for ident,x,y in banks:
        u,t=K(x,y)
        b=B(ident+'_EtronTech_SOJ40')
        b.mould(u,t,10.16,26.04,.68,3.43,'Chip',.29,.22)
        b.cyl(u+3.33,t+10.73,.50,3.43,3.44,'ChipInset',14)
        b.cyl(u-3.35,t-10.67,.39,3.43,3.441,'ChipInset',14)
        for k in range(20):
            tt=t+(k-9.5)*1.27
            lead(b,u+5.08,tt,1,.51,.39,2.32,None,kind='j')
            lead(b,u-5.08,tt,3,.51,.39,2.32,None,kind='j')
        b.finish()['Pins']=40
        label('EtronTech',u-1.1,t,14.,1.65,3.43,'heavy',rot=-90)
        label('EM614163A-50',u+.68,t,14.35,1.07,3.43,rot=-90)
        label('VB21F81217',u+2.20,t,11.8,.96,3.43,rot=-90)
    for ident,x,y,n,w,d,flip in [('U3_F04',436,658,14,8.65,3.85,False),
                                ('U11_Analog_Switch',265,600,20,8.40,4.15,True)]:
        u,t=(P(x,1033-y) if flip else K(x,y)); b=B(ident)
        if flip:
            b.mould(u,t,d,w,-TH-1.48,-TH-.10,'Chip',.20,.12)
            for k in range(n//2):
                tt=t+(k-(n/2-1)/2)*.76
                for sign in (-1,1):
                    a=u+sign*d/2; c=u+sign*(d/2+.87)
                    b.box(min(a,c),max(a,c),tt-.14,tt+.14,-TH-.31,-TH-.045,'Tin')
                    b.box(a-.12,a+.12,tt-.14,tt+.14,-TH-.74,-TH-.20,'Tin')
        else:
            b.mould(u,t,w,d,.17,1.57,'Chip',.22,.14)
            for k in range(n//2):
                p=u+(k-3)*1.27
                lead(b,p,t-d/2,0,1.15,.33,.92,None)
                lead(b,p,t+d/2,2,1.15,.33,.92,None)
            label('F04',u+.18,t-.58,2.3,.69,1.57)
            label('XAG529',u+.25,t+.67,5.,.83,1.57)
        b.finish()
    u,t=K(488,188)
    label('A',u,t,1.40,2.40,0,'heavy','DarkInk')
    print_mesh('Package_Markings_and_Rev_A',ink)


def discrete(b,u,t,d,w,rotation,m,back=False,height=None):
    # Chip resistors/capacitors: two plated terminations plus a smaller inner body.
    length=d; ht=height or (.72 if d>=3 else .50)
    h0,h1=(-TH-ht,-TH-.025) if back else (.025,ht)
    if rotation:
        b.mould(u,t,w,length*.72,h0+.055,h1-.038,m,.10,.065)
        for s in (-1,1):
            b.mould(u,t+s*length*.405,w+.07,length*.19,h0,h1,'Tin',.10,.065)
    else:
        b.mould(u,t,length*.72,w,h0+.055,h1-.038,m,.10,.065)
        for s in (-1,1):
            b.mould(u+s*length*.405,t,length*.19,w+.07,h0,h1,'Tin',.10,.065)


def build_misc():
    ink=[]
    b=B('Front_Passives')
    for x,y in ((408,234),(518,276),(894,158),(1154,470),(1399,468),(1369,135),
                (349,603),(490,608),(567,610),(1212,808)):
        u,t=K(x,y)
        b.mould(u,t,5.65,5.2,0,.5,'CanBase',.57,.12)
        b.rings([[(a,c,h) for a,c in circle2(u,t,r,24)] for r,h in
                 ((2.37,.42),(2.52,.61),(2.52,4.04),(2.39,4.22),(2.2,4.27))],'Tin',smooth=True)
        b.box(u+1.30,u+1.93,t-1.1,t+1.0,4.272,4.283,'CanInk')
        for s in (-1,1):
            c=u+s*2.95
            b.box(c-.43,c+.43,t-.63,t+.63,.015,.24,'Tin')
        for i,txt in enumerate(('01','10','16V')):
            ink.append((txt,u-.23,t-1.0+i*.98,1.13 if i<2 else 1.60,.62,4.286,'mono','CanInk',0))
    for x,y in ((406,276),(350,633),(565,554),(1046,470),(1277,472),(1164,136),(1365,808)):
        u,t=K(x,y)
        discrete(b,u,t,4.05,3.18,False,'Tantalum',height=1.92)
        b.box(u+1.09,u+1.39,t-1.37,t+1.37,1.891,1.902,'TantMark')
    for x,y,d,w,axis,m in (
        (314,254,4,1.5,0,'Ferrite'),(309,281,3.8,1.6,0,'Ceramic'),(308,306,4,1.5,0,'Ferrite'),
        (345,280,3.8,1.45,1,'Resistor'),(346,303,3.8,1.45,1,'Resistor'),(457,276,3.9,1.55,0,'Ferrite'),
        (552,303,3.7,1.37,1,'Ceramic'),(332,365,2.7,1.3,1,'Resistor'),(328,393,2.2,1.1,0,'CeramicPale'),
        (294,430,3.4,1.5,1,'Ferrite'),(312,430,3.4,1.5,1,'Ceramic'),(331,430,3.4,1.5,1,'CeramicPale'),
        (187,486,4,1.65,0,'Ferrite'),(243,486,4,1.65,0,'Ferrite'),(319,469,3.8,1.53,0,'Ceramic'),
        (316,490,3.9,1.52,0,'Resistor'),(316,510,3.9,1.52,0,'Ceramic'),(314,531,3.9,1.52,0,'Ceramic'),
        (314,550,3.9,1.52,0,'Ceramic'),(350,572,4,1.52,0,'Ferrite'),(408,598,4,1.49,1,'Ceramic'),
        (428,598,4,1.49,1,'Ceramic'),(383,658,3.1,1.42,1,'Ceramic'),
        (496,661,3.75,1.57,1,'Resistor'),(521,662,3.75,1.57,1,'Resistor'),
        (496,743,3.7,1.57,1,'CeramicPale'),(521,743,3.7,1.57,1,'CeramicPale'),
        (470,800,3.7,1.57,1,'Resistor'),(496,800,3.7,1.57,1,'Resistor'),(521,800,3.7,1.57,1,'Resistor'),
        (744,106,3.8,1.8,0,'Resistor'),(773,148,3.8,1.8,0,'Resistor')):
        u,t=K(x,y)
        discrete(b,u,t,d,w,axis,m)
    for x,y in ((731,173),(917,450),(917,478)):
        u,t=K(x,y)
        b.mould(u,t,2.14,3.15,.04,.66,'Resistor',.14,.10)
        for s in (-1,1):
            for k in range(4):
                xx=u+(k-1.5)*.60; tt=t+s*1.31
                b.box(xx-.14,xx+.14,tt-.36,tt+.36,.045,.64,'Tin')
    b.finish()
    b=B('Y1_14_31818_Crystal')
    u,t=K(421,549)
    b.mould(u,t,11.5,4.74,.03,.32,'CanBase',2.16,.10)
    b.mould(u,t,11.34,4.58,.30,.82,'Nickel',2.15,.16)
    b.mould(u,t,10.66,4.10,.80,3.62,'Tin',1.90,.22)
    b.finish()
    ink.append(('14.31818',u,t,7.28,1.35,3.64,'narrow','CanInk',0))
    print_mesh('Discrete_Markings',ink)

    # Populated SMT on S15, sampled in that image's original (upside-down) frame.
    b=B('Back_Passives')
    vert_groups=[(176,[260,286,314]),(224,[260,286,314]),(274,[260,286,314]),
                 (215,[1099,1120,1243,1266,1350,1374,1476,1499]),(338,[686]),(355,[851]),
                 (375,[882]),(418,[882,1179]),(413,[1271,1299]),(422,[712]),(437,[947,967,999]),
                 (454,[883]),(476,[1080,1101,1142,1205,1226,1249,1270,1297,1334,1356,1463,1484]),
                 (504,[628,648,669,691,711,731,753,776,796]),(461,[524,544,565]),(506,[485,568,588]),
                 (566,[588,686,708,752,773]),(615,[495,518,540,562,667]),(687,[666,717]),
                 (738,[620,641,664,685,712,734,789,810]),(680,[1418,1504]),
                 (719,[1344]),(757,[1465]),(781,[1505]),(547,[223])]
    horiz_groups=[(174,[653]),(194,[653]),(236,[798,837]),(257,[724,798,837]),(275,[724]),
                  (264,[638]),(285,[638]),(280,[844]),(302,[844]),(336,[638]),(358,[638]),
                  (436,[638]),(455,[638,383]),(440,[383]),(479,[383]),(520,[299,346]),
                  (551,[345,402]),(574,[347,402]),(598,[347,1057,1100,1161,1201]),
                  (617,[349,635]),(568,[804]),(588,[804]),(557,[633]),(577,[633]),
                  (635,[802]),(651,[802]),(682,[629,803]),(706,[629,803]),(769,[1079,1223,1367]),
                  (790,[1079,1223,1367]),(611,[1401,1483]),(632,[1401,1483]),(809,[1467]),(833,[1467]),(822,[1398])]
    count=0
    for axis,groups in ((True,vert_groups),(False,horiz_groups)):
        for y,xs in groups:
            for x in xs:
                u,t=P(x,927-y+TOP)
                m=('Resistor' if (x+y)%11<3 else 'CeramicPale' if (x+y)%11<6 else 'Ceramic')
                discrete(b,u,t,3.18 if x<405 or y<300 else 2.85,1.50,axis,m,True)
                count+=1
    b.finish()['Populated_SMT_count']=count


def dshape(t,h,w,b,depth,r=.65):
    # Wide side toward the PCB, as visible on the original bracket face.
    pts=[Vector(p) for p in ((t-w/2,h-depth/2),(t+w/2,h-depth/2),
                             (t+b/2,h+depth/2),(t-b/2,h+depth/2))]
    result=[]
    for i,p in enumerate(pts):
        a=p+(pts[i-1]-p).normalized()*r
        c=p+(pts[(i+1)%4]-p).normalized()*r
        for j in range(4):
            f=j/3
            result.append(tuple((1-f)**2*a+2*f*(1-f)*p+f*f*c))
    return result


def tube_u(b, levels, material, smooth=False):
    n=len(levels[0][1]); rr_=[[b.bm.verts.new(V(u,t,h)) for t,h in lp] for u,lp in levels]
    for a,c in zip(rr_,rr_[1:]+rr_[:1]):
        for i in range(n):
            j=(i+1)%n
            b.face([a[i],a[j],c[j],c[i]],material,smooth)


def build_bracket():
    b=B('Full_Height_PCI_Bracket')
    w0,w1=PORT_H-9.21,PORT_H+9.21
    outer=[(BR_TOP,w0+2.3),(BR_TOP,w1-2.5),(BR_TOP+4.1,w1-2.5),(BR_TOP+6.7,w1),
           (BR_TIP-9.25,w1),(BR_TIP-6.4,w1-3.75),(BR_TIP-.5,w1-3.75),(BR_TIP,w1-4.4),
           (BR_TIP,w0+4.4),(BR_TIP-.55,w0+3.75),(BR_TIP-6.4,w0+3.75),
           (BR_TIP-10,w0),(BR_TOP+7.1,w0),(BR_TOP+4.65,w0+2.3)]
    loops=[outer,circle2(BR_TIP-11.4,PORT_H,2.05,24)]
    for _,t,_ in PORTS:
        loops.append(dshape(t,PORT_H,17.0,14.1,8.40,.84))
        loops.extend(circle2(t+s*12.5,PORT_H,1.54,16) for s in (-1,1))
    b.plate(loops,-BR_T,0,'Zinc','Zinc','Zinc','u')
    # Bent outward at the chassis screw ledge: rounded return and open screw slot.
    radius=.88; cy=BR_TOP+radius; cu=-radius
    p=[]
    for r,order in ((radius,range(7)),(max(.10,radius-BR_T),range(6,-1,-1))):
        for k in order:
            a=k*math.pi/12
            p.append((cu+r*math.cos(a),cy-r*math.sin(a)))
    b.rings([[(u,t,h) for u,t in p] for h in (w0+2.3,w1-2.5)],'Zinc')
    c=PORT_H-3.6
    foot=[(-.89,w0+2.3),(-.89,w1-2.5),(-9.7,w1-2.5),(-11.43,w1-4.0),
          (-11.43,c+2.10),(-7.7,c+2.10)]
    foot.extend((-7.7+2.10*math.cos(a),c+2.10*math.sin(a)) for a in (1.18,.79,.39,0,-.39,-.79,-1.18,-math.pi/2))
    foot.extend([(-11.43,c-2.10),(-11.43,w0+.18),(-10.62,w0-.45),(-4.0,w0-.27),(-3.0,w0+2.3)])
    b.extr(foot,BR_TOP,BR_TOP+BR_T,'Zinc','t')
    return b.finish()


def build_ports():
    for name,t,male in PORTS:
        b=B(name)
        plastic='BlackFace' if male else 'BlueRear'
        b.mould(7.69,t,14.05,30.80,.05,12.44,plastic,.68,.40)
        b.mould(8.85,t,11.7,16.70,12.37,13.55,plastic,.76,.24)
        for s in (-1,1):
            tt=t+s*12.5
            b.box(1.2,8.4,tt-2.05,tt+2.05,12.45,12.83,'Nickel')
            b.cyl(9.99,tt,1.94,12.45,12.28+.63,'Nickel',18)
            b.cyl(9.99,tt,.85,12.91,12.94,'SteelDark',12)
            b.box(9.2,10.78,tt-.17,tt+.17,12.93,12.96,'Nickel')
        outer=dshape(t,PORT_H,16.61,13.74,7.86,.92)
        inner=dshape(t,PORT_H,15.49,12.64,6.65,.78)
        flange=rr(t-15.32,t+15.32,PORT_H-5.58,PORT_H+5.58,1.25,4)
        b.plate([flange,inner],.06,.80,'Nickel','Nickel','Nickel','u')
        # Drawn shell, with rolled lip and deep opening on the male input.
        tube_u(b,[(.065,outer),(-5.67,outer),(-5.93,dshape(t,PORT_H,16.38,13.62,7.61,.84)),
                  (-5.93,inner),(-5.68,inner),(.065,inner)],'Nickel')
        contacts=[(t+(k-2)*1.98+off,PORT_H+h) for off,h in ((-.72,-1.96),(.18,0),(-.76,1.96)) for k in range(5)]
        face=-1.22 if male else -5.21
        loops=[inner]+[circle2(a,c,.41 if not male else .29,14) for a,c in contacts]
        b.plate(loops,face,face+1.25,'BlackFace' if male else 'BlueFace', plastic,
                'BlackFace' if male else 'BlueFace','u',holes='SocketHole' if not male else 'BlackFace')
        for a,c in contacts:
            if male:
                b.rings([[(u,y,z) for y,z in circle2(a,c,r,10)] for u,r in
                         ((-.10,.265),(-4.85,.265),(-5.19,.105))],'Gold',smooth=True)
            else:
                b.extr(circle2(a,c,.388,14),-4.11,-4.01,'SocketHole','u')
                tube_u(b,[(-4.30,circle2(a,c,.379,12)),(-4.01,circle2(a,c,.379,12)),
                          (-4.01,circle2(a,c,.238,12)),(-4.30,circle2(a,c,.238,12))],'Tin')
        for s in (-1,1):
            tt=t+s*12.50
            tube_u(b,[(-BR_T,circle2(tt,PORT_H,2.56,6)),(-5.38,circle2(tt,PORT_H,2.56,6)),
                      (-5.82,circle2(tt,PORT_H,2.19,6)),(-5.82,circle2(tt,PORT_H,1.30,18)[::3]),
                      (-2.06,circle2(tt,PORT_H,1.12,6))],'Nickel')
            tube_u(b,[(-5.83,circle2(tt,PORT_H,1.52,20)),(-5.83,circle2(tt,PORT_H,1.22,20)),
                      (-2.45,circle2(tt,PORT_H,1.10,20)),(-2.45,circle2(tt,PORT_H,1.36,20))],'SteelDark')
            for j in range(4):
                a=-5.45+j*.50
                tube_u(b,[(a,circle2(tt,PORT_H,1.245,16)),(a+.10,circle2(tt,PORT_H,1.075,16)),
                          (a+.20,circle2(tt,PORT_H,1.245,16))],'SteelDark')
            b.extr(circle2(tt,PORT_H,1.1,16),-2.41,-2.18,'SocketHole','u')
        b.finish()['Port']='DE-15 male pass-through input' if male else 'DE-15 female monitor out'
    b=B('VGA_Through_Hole_Solder')
    for _,t,_ in PORTS:
        for i in range(3):
            for k in range(5):
                u=GAP+7.45+i*2.51
                tt=t+(k-2)*2.31+(i%2)*1.15
                b.rings([[(x,y,h) for x,y in circle2(u,tt,r,12)] for r,h in
                         ((.69,-TH),(.62,-TH-.22),(.36,-TH-.45),(.19,-TH-.65))],'Tin',smooth=True)
        for s in (-1,1):
            u=GAP+10.0; tt=t+s*12.50
            b.rings([[(x,y,h) for x,y in circle2(u,tt,r,16)] for r,h in ((1.7,-TH),(1.51,-TH-.24),(1.04,-TH-.71))],
                    'Tin',smooth=True)
    b.finish()


def build_sticker():
    # A separate thin paper stock piece exactly over the S15 assembly-ID artwork.
    u0,t0=P(740,113)
    u1,t1=P(1057,216)
    b=B('Assembly_ID_Label')
    b.plate([rr(u0,u1,t0,t1,1.30,5)],-TH-.09,-TH-.018,'PaperID','PaperID','PaperEdge')
    b.finish()


def bounds(objects):
    vv=[o.matrix_world@v.co for o in objects if o.type=='MESH' for v in o.data.vertices]
    return [[min(v[i] for v in vv)/MM for i in range(3)], [max(v[i] for v in vv)/MM for i in range(3)]]


def export():
    ROOT.parent=None
    ROOT.matrix_world=Matrix.Identity(4)
    bpy.ops.object.select_all(action='DESELECT')
    for ob in CARD.objects:
        ob.select_set(True)
    bpy.context.view_layer.objects.active=ROOT
    file=HOME/'pc-gpu-monster3d.glb'
    bpy.ops.export_scene.gltf(filepath=str(file),export_format='GLB',use_selection=True,export_apply=True,
        export_yup=True,export_texcoords=True,export_normals=True,export_materials='EXPORT',
        export_image_format='WEBP',export_image_quality=88,
        export_draco_mesh_compression_enable=True,export_draco_mesh_compression_level=6,
        export_cameras=False,export_lights=False,export_animations=False,export_extras=True)
    print('PARTS EXPORT',file.name,len(CARD.objects),'objects',file.stat().st_size,'bytes',flush=True)


def studio():
    sc=bpy.context.scene
    rig=bpy.data.collections.new('Studio — not exported')
    sc.collection.children.link(rig)
    world=bpy.data.worlds.new('Neutral gray backdrop')
    world.use_nodes=True
    bg=world.node_tree.nodes.get('Background'); bg.inputs[0].default_value=(.19,.194,.198,1); bg.inputs[1].default_value=.47
    sc.world=world
    sc.render.engine='CYCLES'
    sc.cycles.samples=24
    sc.cycles.use_denoising=True
    sc.cycles.adaptive_threshold=.035
    sc.view_settings.view_transform='AgX'
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGB'
    sc.render.resolution_percentage=100

    focus=V(84,62,0)
    def area(name,pos,power,size,size_y):
        d=bpy.data.lights.new(name,'AREA'); d.energy=power; d.shape='RECTANGLE'; d.size=size; d.size_y=size_y
        o=bpy.data.objects.new(name,d); rig.objects.link(o); o.location=pos
        o.rotation_euler=(focus-o.location).to_track_quat('-Z','Y').to_euler()
    area('Softbox · key',(-.26,-.120,.27),8.2,.32,.18)
    area('Softbox · fill',(-.14,.19,.105),5.6,.26,.16)
    area('Softbox · back',(.23,-.12,.25),8.6,.30,.18)
    area('Softbox · graze',(.13,-.24,-.078),4.1,.25,.10)

    specs=[
        ('front',(-1,0,0),V(81.4,64.7,0),.211,1680,1170),
        ('back',(1,0,0),V(81.4,64.7,0),.211,1680,1170),
        ('three-quarter-component',(-.89,.54,.54),V(85,62,1),.211,1750,1240),
        ('three-quarter-solder',(.89,.48,.53),V(85,62,1),.211,1750,1240),
        ('edge-on',(0,0,1),V(81.4,30,5.7),.199,1680,555),
        ('bracket',(0,1,0),V(0,65.3,PORT_H),.137,710,1580),
        ('vga-ports',(-.27,1,.17),V(0,53.0,PORT_H),.081,1100,1450)]
    cameras=[]
    for name, direction, p, scale, w,h in specs:
        camera=bpy.data.cameras.new(name); camera.type='ORTHO'; camera.ortho_scale=scale
        camera.clip_start=.001
        ob=bpy.data.objects.new(name,camera); rig.objects.link(ob)
        ob.location=p+Vector(direction).normalized()*.42
        if name=='edge-on':
            # Keep rear left in the top-edge inspection view; camera +Y maps toward -X.
            ob.rotation_euler=(0,0,-math.pi/2)
        else:
            ob.rotation_euler=(p-ob.location).to_track_quat('-Z','Y').to_euler()
        cameras.append((ob,w,h))
    sc.camera=cameras[2][0]
    sc.render.resolution_x,sc.render.resolution_y=cameras[2][1:]
    for screen in bpy.data.screens:
        for a in screen.areas:
            if a.type=='VIEW_3D':
                a.spaces.active.region_3d.view_perspective='CAMERA'
                a.spaces.active.overlay.show_overlays=False
    return cameras


def render(cameras):
    sc=bpy.context.scene
    final=HOME/'model'/'final'
    final.mkdir(parents=True,exist_ok=True)
    for camera,w,h in cameras:
        sc.camera=camera
        sc.render.resolution_x=w; sc.render.resolution_y=h
        sc.render.filepath=str(final/(camera.name+'.png'))
        bpy.ops.render.render(write_still=True)


def main():
    setup()
    build_pcb()
    build_fingers()
    build_bracket()
    build_ports()
    build_ics()
    build_misc()
    build_sticker()
    bpy.context.view_layer.update()
    models=list(CARD.objects)
    lo,hi=bounds(models)
    pci=bounds([bpy.data.objects[PFX+'PCB']])
    assert hi[0] <= 3.48 and lo[0] >= -16.35 and L <= 174.63 and H <= 106.68
    assert abs(bpy.data.objects[PFX+'Full_Height_PCI_Bracket'].dimensions.z/MM-120.02)<.03
    assert all(o.parent==ROOT and o.name.startswith(PFX) for o in models if o!=ROOT)
    tris=sum(len(p.vertices)-2 for o in models if o.type=='MESH' for p in o.data.polygons)
    print(f'CARD VERIFIED: {len(models)} objects including root, {tris} triangles',flush=True)
    print('PCB (mm):', [round(y-x,3) for x,y in zip(*pci)], 'ASSEMBLY bounds (mm):',lo,hi,
          'ASSEMBLY dimensions (mm):',[round(y-x,3) for x,y in zip(lo,hi)],flush=True)
    export()
    bpy.ops.object.select_all(action='DESELECT')
    ROOT.select_set(True)
    bpy.context.view_layer.objects.active=ROOT
    cameras=studio()
    bpy.context.scene.render.filepath='//model/final/three-quarter-component.png'
    bpy.ops.wm.save_as_mainfile(filepath=str(HOME/'diamond-monster-3d.blend'),compress=True)
    if '--no-render' not in sys.argv:
        render(cameras)


main()
