"""Creative Sound Blaster 16 CT1740, non-PnP ISA16 - one-pass procedural model.

Run with Blender 5.x:
  blender --background --factory-startup --python scripts/build.py

The frame follows the expansion-card convention in the Diamond SpeedStar notes:
origin is the bracket inner face, at the PCB mid-plane, with +x toward the
component side, +y toward the bracket and +z upward in the case.
"""
import bpy, bmesh, math, os, random, sys, json, struct
from mathutils import Vector, Matrix
from mathutils.geometry import delaunay_2d_cdt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BLEND = os.path.join(ROOT, 'sound-blaster-16-ct1740.blend')
PFX = 'SB16_'
MM = 0.001

# Estimated from DOS Days overhead photo, calibrated by ISA finger pitch.  See NOTES.md.
L_PCB, T_BOT, T_REC, TH = 209.0, 106.0, 98.38, 1.6
U_BR, BR_T = 209.0, 0.7
DSUB_T, IO_X = 87.0, 7.1
JACKS = [('LineIn',19.0), ('MicIn',32.0), ('SpeakerOut',62.0)]
WHEEL_T = 46.5
BR_TOP, BR_TIP = -4.7, 114.6        # top bend inner plane to bottom; gauge adds 0.7 mm

# ISA contact geometry from ../diamond-speedstar-pro-vlb/reference/NOTES.md.
# A1 is 26.0 mm inboard of the bracket inner face; 16-bit extension is to the far end.
ISA8 = (103.0, 185.4)
ISA16 = (50.2, 97.9)
# Visible populated fingers on PH01/PH02, not the other card's plated positions.
ISA_A = [*range(2,10), 11, *range(22,32)]
ISA_B = [1,2,3,4,7,9,*range(13,19),21,23,29,30,31]
ISA_C = list(range(11,20))
ISA_D = [3,*range(8,17),18]
HOLES = [(4.9,4.5,1.65),(4.9,93.4,1.65),(21.7,91.5,1.6),(20.8,13.0,1.6),
         (33.8,46.0,1.55),(73.5,72.0,1.55),(149.5,92.0,1.65),(189.4,94.6,1.25),
         (190.6,4.9,1.55),(204.7,5.0,1.65),(204.7,102.6,1.4)]

MATS = {}
COLL = None
ROOT_OB = None

def lin(h):
    h = h.lstrip('#')
    def f(x):
        x /= 255.0
        return x / 12.92 if x <= 0.04045 else ((x + .055) / 1.055) ** 2.4
    return tuple(f(int(h[i:i+2], 16)) for i in (0, 2, 4))

def material(name, colour, metal=0.0, rough=.5):
    m = bpy.data.materials.new(PFX + name)
    m.diffuse_color = (*lin(colour), 1)
    m.use_nodes = True
    bs = m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value = (*lin(colour), 1)
    bs.inputs['Metallic'].default_value = metal
    bs.inputs['Roughness'].default_value = rough
    MATS[name] = m
    return m

def V(u, t, x):
    # u = along board; t = from top edge down; x = normal from PCB mid-plane.
    # For drop-in compatibility with build.py of the SpeedStar, x = height off component face.
    return Vector(((x + TH/2) * MM, (u - U_BR) * MM, (T_BOT - t) * MM))

class B:
    def __init__(self, name):
        self.name = PFX + name
        self.bm = bmesh.new()
        self.mats = []
    def mi(self, n):
        m = MATS[n]
        if m not in self.mats: self.mats.append(m)
        return self.mats.index(m)
    def faces(self, pts, faces, mat):
        vs=[self.bm.verts.new(V(*p)) for p in pts]; i=self.mi(mat)
        for f in faces: self.bm.faces.new([vs[k] for k in f]).material_index=i
    def plate(self, outer, holes, axes, lo, hi, mat, back=None, edge=None, hole_edge=None):
        """Extrude a planar outline with genuine through holes; axes map 2D points into V."""
        co=[]; loops=[]
        for lp in [outer]+holes:
            loops.append(list(range(len(co),len(co)+len(lp)))); co += [Vector(p) for p in lp]
        vo,_,fo,ov,_,_=delaunay_2d_cdt(co,[],loops,2,1e-6)
        remap={s:k for k,src in enumerate(ov) for s in src}
        a=[self.bm.verts.new(V(*axes(p.x,p.y,lo))) for p in vo]
        b=[self.bm.verts.new(V(*axes(p.x,p.y,hi))) for p in vo]
        for f in fo:
            self.bm.faces.new([a[k] for k in reversed(f)]).material_index=self.mi(back or mat)
            self.bm.faces.new([b[k] for k in f]).material_index=self.mi(mat)
        for li,lp in enumerate(loops):
            for k in range(len(lp)):
                p,q=remap[lp[k]],remap[lp[(k+1)%len(lp)]]
                if p!=q: self.bm.faces.new((a[p],a[q],b[q],b[p])).material_index=self.mi((hole_edge if li else edge) or mat)
    def ring_u(self,t,x,ro,ri,u0,u1,mat,n=32,outer=None):
        self.plate(outer or circle2(t,x,ro,n),[circle2(t,x,ri,n)],lambda a,b,c:(c,a,b),u0,u1,mat)
    def line(self, a, b, width, x, mat):
        dx,dy=b[0]-a[0],b[1]-a[1]; d=math.hypot(dx,dy)
        if d<.00001: return
        px,py=-dy/d*width/2,dx/d*width/2
        self.faces([(a[0]+px,a[1]+py,x),(b[0]+px,b[1]+py,x),(b[0]-px,b[1]-py,x),(a[0]-px,a[1]-py,x)],[(0,1,2,3) if x<0 else (3,2,1,0)],mat)
    def path(self, pts, width, x, mat):
        for a,b in zip(pts,pts[1:]): self.line(a,b,width,x,mat)
    def box(self, u0, u1, t0, t1, x0, x1, mat, top=None):
        vs = [self.bm.verts.new(V(*p)) for p in ((u0,t0,x0),(u1,t0,x0),(u1,t1,x0),(u0,t1,x0),
                                                  (u0,t0,x1),(u1,t0,x1),(u1,t1,x1),(u0,t1,x1))]
        i = self.mi(mat)
        for q in ((0,1,2,3),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
            self.bm.faces.new([vs[k] for k in q]).material_index = i
        self.bm.faces.new([vs[k] for k in (4,5,6,7)]).material_index = self.mi(top) if top else i
    def cyl(self, u, t, r, x0, x1, mat, n=20, tscale=1.0):
        # Cylinder axis normal to the board, circular face in u/t coordinates.
        lo = [self.bm.verts.new(V(u+r*math.cos(a), t+tscale*r*math.sin(a), x0)) for a in (2*math.pi*k/n for k in range(n))]
        hi = [self.bm.verts.new(V(u+r*math.cos(a), t+tscale*r*math.sin(a), x1)) for a in (2*math.pi*k/n for k in range(n))]
        i = self.mi(mat)
        for k in range(n): self.bm.faces.new((lo[k],lo[(k+1)%n],hi[(k+1)%n],hi[k])).material_index=i
        self.bm.faces.new(lo).material_index=i; self.bm.faces.new(hi).material_index=i
    def cyl_u(self, t, z, r, u0, u1, mat, n=20):
        # Bracket connector cylinder: axis along u, face in t/z (z is case-up).
        lo = [self.bm.verts.new(V(u0, t+r*math.cos(a), z+r*math.sin(a))) for a in (2*math.pi*k/n for k in range(n))]
        hi = [self.bm.verts.new(V(u1, t+r*math.cos(a), z+r*math.sin(a))) for a in (2*math.pi*k/n for k in range(n))]
        i = self.mi(mat)
        for k in range(n): self.bm.faces.new((lo[k],lo[(k+1)%n],hi[(k+1)%n],hi[k])).material_index=i
        self.bm.faces.new(lo).material_index=i; self.bm.faces.new(hi).material_index=i
    def dome(self, u, t, r, h, mat, n=16, rings=5):
        i = self.mi(mat); prev = None
        for j in range(rings+1):
            ph = math.pi/2*j/rings
            rr, xx = r*math.cos(ph), .6+(h-.6)*math.sin(ph)
            ring = [self.bm.verts.new(V(u+rr*math.cos(2*math.pi*k/n), t+.75*rr*math.sin(2*math.pi*k/n), xx)) for k in range(n)] if j<rings else [self.bm.verts.new(V(u,t,h))]
            if prev is None: self.bm.faces.new(list(reversed(ring))).material_index=i
            elif len(ring)==1:
                for k in range(n): self.bm.faces.new((prev[k],prev[(k+1)%n],ring[0])).material_index=i
            else:
                for k in range(n): self.bm.faces.new((prev[k],prev[(k+1)%n],ring[(k+1)%n],ring[k])).material_index=i
            prev=ring
    def finish(self, bevel=0, planar=False):
        if not planar: bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        me = bpy.data.meshes.new(self.name); self.bm.to_mesh(me); self.bm.free()
        for m in self.mats: me.materials.append(m)
        ob = bpy.data.objects.new(self.name, me); COLL.objects.link(ob); ob.parent=ROOT_OB
        if bevel:
            mod=ob.modifiers.new('Edge tooling','BEVEL'); mod.width=bevel*MM; mod.segments=2; mod.limit_method='ANGLE'
            mod=ob.modifiers.new('Face normals','WEIGHTED_NORMAL'); mod.keep_sharp=True; mod.weight=40
        return ob

def circle2(cu, ct, r, n=20):
    return [(cu+r*math.cos(2*math.pi*k/n), ct+r*math.sin(2*math.pi*k/n)) for k in range(n)]

def isa_u(n): return 183.0 - 2.54*(n-1)
def ext_u(n): return 96.25 - 2.54*(n-1)

def card_outline():
    c=.65; a,b=ISA8; e,f=ISA16
    return [(0,.45),(.45,0),(208.5,0),(209,.5),(209,105.5),(208.5,106),(196.0,106),(195.3,105.3),
            (195.3,99.05),(194.65,T_REC),(b+.65,T_REC),(b,99.03),(b,T_BOT-c),(b-c,T_BOT),
            (a+c,T_BOT),(a,T_BOT-c),(a,99.03),(a-.65,T_REC),(f+.65,T_REC),(f,99.03),(f,T_BOT-c),
            (f-c,T_BOT),(e+c,T_BOT),(e,T_BOT-c),(e,99.03),(e-.65,T_REC),(.5,T_REC),(0,T_REC-.5)]

def setup():
    global COLL, ROOT_OB
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene; sc.unit_settings.system='METRIC'; sc.unit_settings.length_unit='MILLIMETERS'
    COLL=bpy.data.collections.new(PFX+'Card'); sc.collection.children.link(COLL)
    ROOT_OB=bpy.data.objects.new(PFX+'Root',None); ROOT_OB.empty_display_size=.02; COLL.objects.link(ROOT_OB)
    material('PCB_Top','#10664b',rough=.37); material('PCB_Bottom','#207550',rough=.44); material('PCB_Edge','#8b9a72',rough=.62)
    material('Gold','#d6a63c',metal=1,rough=.28); material('GoldDark','#806229',metal=1,rough=.4)
    material('Chip','#181b1c',rough=.52); material('ChipMark','#d8d8cc',rough=.44); material('Socket','#252728',rough=.62)
    material('Tin','#bfc3bf',metal=1,rough=.34); material('Steel','#c7cbca',metal=1,rough=.24); material('Black','#101112',rough=.45)
    material('Jack','#161718',rough=.34); material('Ceramic','#d5c8a7',rough=.55); material('CapBlack','#17191a',rough=.48)
    material('CapSilver','#b9bcbc',metal=1,rough=.3); material('Tantalum','#c58f26',rough=.45); material('Crystal','#b7bcc0',metal=1,rough=.28)
    material('Silk','#dce4d4',rough=.55); material('Label','#e6e4cf',rough=.7); material('Solder','#aaa89b',metal=1,rough=.42)
    for n,c,m,r in [('MaskTrace','#397d55',.12,.42),('RearTrace','#16513a',.12,.5),('Via','#829368',.46,.42),
                    ('SolderBright','#b9c0b9',.88,.27),('BlackTab','#292c28',0,.63),('CapStripe','#829193',.1,.48),
                    ('PlasticCream','#e7dfc0',0,.52),('CaseBlue','#202a30',0,.53),('Film','#a78664',0,.51),
                    ('ChipInk','#a1a6a1',0,.55),('StickerInk','#4c4d3f',0,.62),('SocketBeige','#524a3b',0,.52)]:
        material(n,c,m,r)

def build_pcb():
    b=B('PCB'); b.plate(card_outline(),[circle2(*h) for h in HOLES],lambda a,b,c:(a,b,c),-TH,0,'PCB_Top','PCB_Bottom','PCB_Edge')
    return b.finish()

def build_fingers():
    b=B('ISAFingers')
    for a,c in (ISA8,ISA16):
        b.box(a+.85,c-.85,T_REC-.1,104.95,0,.014,'BlackTab'); b.box(a+.85,c-.85,T_REC-.1,104.95,-TH-.014,-TH,'BlackTab')
    for nums,pos,back in ((ISA_A,isa_u,False),(ISA_B,isa_u,True),(ISA_C,ext_u,False),(ISA_D,ext_u,True)):
        for n in nums:
            u=pos(n); b.box(u-.79,u+.79,98.0,104.7,-TH-.037 if back else .015,-TH-.015 if back else .037,'Gold')
    return b.finish()

def rect(u0,u1,t0,t1,c=0):
    if not c: return [(u0,t0),(u1,t0),(u1,t1),(u0,t1)]
    return [(u0+c,t0),(u1-c,t0),(u1,t0+c),(u1,t1-c),(u1-c,t1),(u0+c,t1),(u0,t1-c),(u0,t0+c)]

def gull(b,u,t,vertical,sign,width,reach,h):
    # Lead profile: short shoulder, sloped leg, and foot on the pad.
    profile=[(-.12,h),(reach*.28,h),(reach*.66,.12),(reach,.12),(reach,.27),
             (reach*.74,.27),(reach*.40,h+.14),(-.12,h+.14)]
    pts=[]
    for offset in (-width/2,width/2):
        pts += [(u+sign*r,t+offset,x) if vertical else (u+offset,t+sign*r,x) for r,x in profile]
    b.faces(pts,[tuple(range(7,-1,-1)),tuple(range(8,16))]+[(j,(j+1)%8,(j+1)%8+8,j+8) for j in range(8)],'Tin')

def chip(b,u,t,l,w,h,n,pitch,span,vert=False,four=False,lead=.34):
    a,c=(w/2,l/2) if vert else (l/2,w/2)
    b.plate(rect(u-a,u+a,t-c,t+c,.37),[],lambda a,b,c:(a,b,c),.16,h,'Chip')
    b.cyl(u-a+.76,t+c-.7,.31,h,h+.012,'Socket',12)
    for k in range(n):
        d=(k-(n-1)/2)*pitch
        for s in (-1,1):
            if vert or four: gull(b,u+s*a,t+d,True,s,lead,(span-2*a)/2,min(.9,h*.43))
            if not vert or four: gull(b,u+d,t+s*c,False,s,lead,(span-2*c)/2,min(.9,h*.43))

MARKS=[]
KEEP=[]
THROUGH=[]

def build_ics():
    b=B('ASP_Socket')
    b.plate(rect(21,52,2.7,33.7,1.6),[],lambda a,b,c:(a,b,c),0,1.15,'Socket')
    b.plate(rect(21,52,2.7,33.7,1.6),[rect(23.4,49.6,5.1,31.3,1.1)],lambda a,b,c:(a,b,c),1.16,5.5,'SocketBeige')
    b.cyl(36.5,18.2,7.4,1.15,1.26,'SocketBeige',32)
    for k in range(17):
        u,t=36.5+(k-8)*1.27,18.2+(k-8)*1.27
        for s in (-1,1):
            gull(b,u,18.2+s*13.5,False,-s,.39,2.2,4.15); gull(b,36.5+s*13.5,t,True,-s,.39,2.2,4.15)
    for u,t in ((23.3,5),(49.7,5),(23.3,31.4),(49.7,31.4)): b.cyl(u,t,.7,5.5,5.515,'Black',12)
    b.finish(.13); KEEP.append((21,52,2.7,33.7))
    specs=[
        ('DSP_CT1741',32.9,45.8,16.5,16.5,3.8,11,1.27,18.2,False,True,.39,'CT1741 V405\n© CREATIVE\nTECHNOLOGY'),
        ('Mixer_CT1745A',72.5,18.9,24.2,24.2,3.05,25,.8,27.5,False,True,.34,'CREATIVE\n© CREATIVE\nTECHNOLOGY\nCT1745A  ’92\n9326'),
        ('Bus_CT1746B',73.6,72.3,27.7,27.7,3.4,40,.65,32.0,False,True,.29,'CREATIVE\n© CREATIVE TECH 92\nCT1746B-067  JAPAN\n9326ED027'),
        ('YMF262M_OPL3',148.2,81.3,16,8.5,2.2,12,1.27,12,False,False,.4,'YAMAHA   JAPAN\nYMF262-M\n9319 EAOC'),
        ('YAC512M_DAC',126.8,77.2,10.2,5.3,2.1,8,1.27,7.8,False,False,.4,'YAC512-M\n318CA'),
        ('Panasonic_CT1701',115.4,46.4,18.2,7.5,2.45,14,1.27,10.9,False,False,.37,'CREATIVE\n© CREATIVE TECH 92\nCT1701'),
        ('PowerAmp_TEA2025B',166.0,36.4,20,8.5,4.59,8,2.54,10.2,True,False,.55,'TEA2025B\nMALAYSIA'),
        ('U1',10.5,11,9.0,4.1,1.7,7,1.27,7.0,False,False,.35,'LS122'),
        ('U2',10.5,22.4,9.0,4.1,1.7,7,1.27,7.0,False,False,.35,'LS74A'),
        ('U3',27.5,75.0,10.1,7.1,2.2,8,1.27,10.0,True,False,.35,'CREATIVE\n004713010'),
        ('U5',32.3,89.3,13.2,7.4,2.2,10,1.27,10.6,False,False,.35,'T74LS244\nKOREA'),
        ('U21',68.4,49.2,9,4.1,1.7,7,1.27,7.0,False,False,.35,'T74LS32'),
        ('U10',120.4,23.9,9,4.1,1.7,7,1.27,7.0,False,False,.35,'3403'),
        ('U11',128.2,56.6,9,4.1,1.7,7,1.27,7.0,False,False,.35,'3403'),
        ('U22',150.5,54.6,9,4.1,1.7,7,1.27,7.0,False,False,.35,'3403'),
        ('U15',150.7,67.2,9,4.1,1.7,7,1.27,7.0,False,False,.35,'3403'),
        ('U18',167.1,68.1,13.2,7.4,2.2,10,1.27,10.6,False,False,.35,'T74LS244\nKOREA'),
        ('U19',167.0,85.6,13.2,7.4,2.2,10,1.27,10.6,False,False,.35,'T74LS245\nKOREA'),
        ('U20',181.3,78.1,11.5,7.4,2.2,9,1.27,10.6,True,False,.35,''),
        ('U12',130.6,88.0,9,4.1,1.7,7,1.27,7.0,False,False,.35,'74HCT04'),
    ]
    for name,u,t,l,w,h,n,pitch,span,vert,four,lead,legend in specs:
        b=B(name); chip(b,u,t,l,w,h,n,pitch,span,vert,four,lead); b.finish(.07)
        a,c=(span/2,l/2) if vert else (l/2,span/2)
        if four: a=c=span/2
        KEEP.append((u-a-.32,u+a+.32,t-c-.32,t+c+.32))
        if legend:
            scale=1.62 if four else (1.13 if l>14 else .88)
            a0,c0=(l/2,w/2)
            if vert: MARKS.append((name,legend,u+.6,t+a0-.65,h+.02,scale,-90,'ChipInk'))
            else: MARKS.append((name,legend,u-a0+(2.8 if four else .66),t-c0+(4.2 if four else 1.5),h+.02,scale,0,'ChipInk'))

def header(name,u,t,n,rows,pitch,vert=False,shroud=False,cream=False):
    b=B(name); ln=(n-1)*pitch/2+1.45; w=(rows-1)*pitch/2+1.35
    a,c=(w,ln) if vert else (ln,w)
    m='PlasticCream' if cream else 'Socket'
    b.box(u-a,u+a,t-c,t+c,0,2.05,m)
    if shroud:
        rim=rect(u-a-.9,u+a+.9,t-c-.9,t+c+.9,.6)
        b.plate(rim,[rect(u-a+.08,u+a-.08,t-c+.08,t+c-.08,.4)],lambda a,b,c:(a,b,c),2.06,8.6 if vert else 5.8,m)
        if vert: b.box(u-a,u+a,t-.55,t+.55,2.06,8.6,m)
    for k in range(n):
        for j in range(rows):
            d=(k-(n-1)/2)*pitch; e=(j-(rows-1)/2)*pitch
            uu,tt=(u+e,t+d) if vert else (u+d,t+e)
            b.box(uu-.31,uu+.31,tt-.31,tt+.31,2,7.1 if not cream else 4.8,'Gold'); THROUGH.append((uu,tt,.49))
    b.finish(.09); KEEP.append((u-a-1,u+a+1,t-c-1,t+c+1))

def jumpers(name,u,t,n,closed):
    b=B(name)
    for k in range(n):
        tt=t+k*2.54
        b.box(u-2.42,u+2.42,tt-1.12,tt+1.12,0,1.95,'Socket')
        for uu in (u-1.27,u+1.27):
            b.box(uu-.28,uu+.28,tt-.28,tt+.28,1.95,6.3,'Gold'); THROUGH.append((uu,tt,.53))
        if k in closed:
            b.box(u-2.38,u+2.38,tt-1.11,tt+1.11,2.1,6.65,'Socket')
            b.box(u-.8,u+.8,tt-.37,tt+.37,6.65,6.7,'GoldDark')
    b.finish(.11); KEEP.append((u-2.7,u+2.7,t-1.6,t+2.54*(n-1)+1.55))

def build_misc():
    header('WaveBlaster_CN6',128.7,15.0,13,2,2.54)
    header('PanasonicCD_CN7',8.0,59.4,20,2,2.54,vert=True,shroud=True)
    header('PCSpeaker_CN8',130.7,4.7,2,1,2.54)
    header('CDAudio_CN9',140.2,4.9,4,1,2.5,shroud=True,cream=True)
    jumpers('DMA_IRQ_MPU_Jumpers',45.0,76.2,7,{0,2,3,4,6})
    jumpers('ASP_Joystick_IO_Jumpers',99.6,57.8,5,{0,1,2,3,4})
    jumpers('OutputSelect_Jumpers',179.1,60.8,2,{0,1})
    jumpers('Factory_Jumpers',194.0,23.9,5,{0,1,2,3})
    b=B('Crystals')
    for name,u,t,a,c,h,text in [('X1',30.1,62.6,7.2,5,4.5,'24.000'),('X2',85.0,46.4,9.7,6.2,4.3,'RAKON\n46.61512MHz\nAEG-3'),
                                ('X3',107.6,84.1,6.7,5.1,4.0,'RAKON\n14.31818')]:
        b.plate(rect(u-a,u+a,t-c,t+c,1.0),[],lambda a,b,c:(a,b,c),.4,h,'Crystal')
        b.plate(rect(u-a-.35,u+a+.35,t-c-.25,t+c+.25,1.0),[],lambda a,b,c:(a,b,c),.1,.48,'Tin')
        if name!='X2':
            b.box(u-.34,u+.34,t-c-.15,t+c+.15,h-.02,h+.21,'Tin')
            for tt in (t-1.95,t+1.95):
                b.box(u+a,u+a+3,tt-.22,tt+.22,.05,.6,'Tin'); THROUGH.append((u+a+2.65,tt,.56))
        MARKS.append((name,text,u-a+1.1,t-c+2.2,h+.225,1.05,0,'StickerInk'))
        KEEP.append((u-a-.55,u+a+2.7,t-c-.4,t+c+.4))
    b.finish(.21)

    b=B('VoltageRegulators'); screws=B('PCB_Fasteners')
    for u,s,n in [(154.5,1,'AN7805'),(184.7,-1,'AN7809')]:
        t=14.0; screw=u-s*4.2
        b.box(u-5.8,u+5.8,t-4.9,t+4.9,0,.95,'Tin')
        b.box(min(u-s*1.8,u+s*7.0),max(u-s*1.8,u+s*7.0),t-4.9,t+4.9,.96,3.9,'Chip')
        for tt in (t-2.54,t,t+2.54): gull(b,u+s*6.9,tt,True,s,.78,6,1.6); THROUGH.append((u+s*12,tt,.62))
        screws.cyl(screw,t,2.12,.95,1.87,'Steel',20); screws.cyl(screw,t,1.65,1.85,2.45,'Steel',20)
        for du,dt in ((1.6,.37),(.37,1.6)): screws.box(screw-du/2,screw+du/2,t-dt/2,t+dt/2,2.451,2.464,'Black')
        screws.cyl(screw,t,2.0,-TH-.67,-TH,'Tin',20); screws.cyl(screw,t,1.7,-TH-2.15,-TH-.65,'Tin',6)
        KEEP.append((u-7,u+7,t-5.5,t+5.5)); MARKS.append((n,n,u+.1,t+3.1,3.93,.94,-90,'ChipInk'))
    for t in (5.,102.6):
        screws.cyl(204.7,t,2.12,-TH-.78,-TH,'Steel',20); screws.cyl(204.7,t,1.55,-TH-.98,.67,'Tin',16)
        screws.cyl(204.7,t,2.02,.18,.85,'Tin',20)
        for du,dt in ((1.6,.38),(.38,1.6)): screws.box(204.7-du/2,204.7+du/2,t-dt/2,t+dt/2,.852,.863,'Black')
    b.finish(.14); screws.finish(.09)

    b=B('Electrolytics'); s=B('ComponentOutlines')
    # Black radial electrolytics traced in clusters from the 049251 front photograph.
    caps=[(91,6,1.9),(95,6,1.9),(95.5,11,1.95),(91,15,1.85),(95.6,15.4,1.9),(96.5,23.5,2.2),(96.2,29,2.0),
          (96.6,33.9,1.95),(96.0,38.1,1.95),(100.0,40,2.15),(104.0,40.6,2.05),(103.5,45.7,2.0),(103.6,50.1,2.0),
          (108.0,54.7,1.95),(110.8,32.8,1.92),(115.5,32.9,1.92),(120,33.3,1.92),(124.4,34,2.02),
          (117.1,7,1.92),(137.0,8,1.94),(142,8,1.94),(148.9,20.4,1.85),(154.0,20.7,1.85),(159.6,21.2,3.0),
          (166,22.3,1.67),(148.1,25.1,1.9),(153.7,26.0,3.04),(148.5,29.8,1.88),(148.7,34.2,1.84),(154.5,36.7,2.35),
          (148.9,39.5,1.9),(151.1,43.8,3.0),(159.4,41.2,2.9),(158.5,46.8,2.9),(147.4,48,1.95),(151.6,48,1.95),
          (143.2,54.0,1.9),(163.6,56.1,1.93),(168.5,56.6,2.05),(173.6,56.8,1.94),
          (184.8,21.5,2.95),(175.1,28.1,2.9),(181.0,28.7,2.9),(174.6,37.2,2.9),(184.1,37.2,3.8),
          (174.3,44.5,2.9),(184.2,46.2,3.8),(190.4,43.6,1.8),(194.6,44.3,1.8),(194.4,48.5,1.8),
          (200.1,10.4,1.9),(204.9,10.7,1.8),(54.1,38.0,2.05),(52.8,93.6,3.6)]
    for i,(u,t,r) in enumerate(caps):
        h=6.9 if r<2.3 else (8.5 if r<3.3 else 10.7)
        b.cyl(u,t,r*.89,0,.58,'Socket',20); b.cyl(u,t,r,.58,h-.24,'CapBlack',20)
        b.cyl(u,t,r*.96,h-.24,h,'CaseBlue',20); b.cyl(u,t,r*.78,h-.012,h+.015,'CapSilver',20)
        # Negative stripe follows the sleeve surface; scored vent on the large cans.
        a0=.65+i*.64
        for j in range(3):
            a,z=a0+j*.12,a0+(j+1)*.12
            b.faces([(u+r*1.009*math.cos(a),t+r*1.009*math.sin(a),x) for x in (.75,h-.31)]+[(u+r*1.009*math.cos(z),t+r*1.009*math.sin(z),x) for x in (h-.31,.75)],[(0,1,2,3)],'CapStripe')
        if r>2.4:
            s0=r*.51
            for d in (.7,2.25): b.line((u-s0*math.cos(d),t-s0*math.sin(d)),(u+s0*math.cos(d),t+s0*math.sin(d)),.13,h+.019,'CapStripe')
        s.path(circle2(u,t,r+.48,15)+[(u+r+.48,t)],.16,.022,'Silk')
        for du in (-r*.39,r*.39): THROUGH.append((u+du,t,.52 if r<2.3 else .66))
        KEEP.append((u-r-.35,u+r+.35,t-r-.35,t+r+.35))
    b.finish(); s.finish(planar=True)

def on_board(u,t,allow_components=False):
    return (1.5<u<206.5 and 1.4<t<97.5
            and not any(math.hypot(u-a,t-b)<r+.9 for a,b,r in HOLES)
            and (allow_components or not any(a<u<b and c<t<d for a,b,c,d in KEEP)))

def build_passives():
    smd=B('SMT_Resistors_Capacitors'); silk=B('SMT_PadOutlines'); rng=random.Random(1740)
    # Tight analog filter bands, left-side decouplers, and connector-side passive column.
    sets=[(100,115,6,38,4.4,2.95),(124,145,20,75,4.15,3.1),(146,191,18,96,4.6,2.8),
          (96,125,55,94,4.8,3.35),(43,95,36,96,5.3,4.35),(15,22,9,95,4.4,4.7),
          (45,50,55,73,4.2,3.05),(190,195,63,97,3.3,2.45)]
    pts=[]
    for u0,u1,t0,t1,du,dt in sets:
        nu=round((u1-u0)/du)+1; nt=round((t1-t0)/dt)+1
        for j in range(nt):
            for i in range(nu):
                u,t=u0+i*du+rng.uniform(-.33,.33),t0+j*dt+rng.uniform(-.36,.36)
                if not on_board(u,t) or (u>195 and 12<t<102) or rng.random()<.20: continue
                if any(math.hypot(u-a,t-b)<2.1 for a,b in pts): continue
                if any(not on_board(u+a,t+b) for a,b in ((1.2,0),(-1.2,0),(0,.9),(0,-.9))): continue
                pts.append((u,t)); a,c=(.91,.57) if (i+j)%5!=0 else (.6,.99)
                m=rng.choice(('Film','Film','Ceramic','Chip','Chip'))
                smd.box(u-a,u+a,t-c,t+c,.09,.64,m)
                for side in (-1,1):
                    uu=u+side*a*.9 if a>c else u; tt=t if a>c else t+side*c*.9
                    da,dc=(.27,c+.03) if a>c else (a+.03,.27)
                    smd.box(uu-da,uu+da,tt-dc,tt+dc,.02,.52,'Tin')
                for side in (-1,1): silk.line((u-a-.36,t+side*(c+.28)),(u+a+.36,t+side*(c+.28)),.125,.023,'Silk')
    # Ferrite blocks L2/L3 and OPS filter at the positions visible in PH01.
    for u,t in ((63.9,36.4),(63.9,41.6),(184.7,61.1),(184.8,66.6),(179.1,89.1)):
        smd.box(u-2.15,u+2.15,t-1.51,t+1.51,.14,1.96,'Chip')
        for uu in (u-1.91,u+1.91): smd.box(uu-.54,uu+.54,t-1.54,t+1.54,.04,1.91,'Tin')
    smd.finish(); silk.finish(planar=True)

def build_back_details():
    b=B('Rear_MaskTraces'); f=B('Front_MaskTraces'); via=B('Vias_and_Solder'); rng=random.Random(409)
    def route(obj, pts, x, material, width):
        if all(on_board(u,t,True) for u,t in pts): obj.path(pts,width,x,material)
    # Redrawn, visually representative routing at solder-mask level. Not a netlist.
    for base,u0,u1,k,n in [(8,15,196,1,7),(27,7,194,0,12),(53,12,198,1,9),(69,12,195,0,12),(86,17,192,1,11)]:
        for j in range(n):
            t=base+.52*j; d=(6 if k else -7); a=u0+rng.uniform(0,13); c=u1-rng.uniform(0,14)
            p=a+27+rng.uniform(-4,4); q=c-44+rng.uniform(-4,4)
            route(b,[(a,t),(p,t),(p+abs(d),t+d),(q,t+d),(q+9,t+d+(4 if k else -6)),(c,t+d+(4 if k else -6))],-TH-.006,'RearTrace',rng.choice((.16,.21,.29,.36)))
    for j in range(120):
        u,t=rng.uniform(5,187),rng.uniform(4,95); l=rng.uniform(5,28); d=rng.choice((-1,1))*rng.uniform(1.2,5.1)
        pts=[(u,t),(u+.37*l,t),(u+.37*l+abs(d),t+d),(min(204,u+l+abs(d)),t+d)]
        route(b,pts,-TH-.009,'RearTrace',rng.uniform(.13,.27))
        for uu,tt in (pts[0],pts[-1]):
            if on_board(uu,tt,True): via.cyl(uu,tt,rng.uniform(.29,.46),-TH-.12,-TH,'Via',9)
    for nums,pos,dy in ((ISA_A,isa_u,-1),(ISA_B,isa_u,1),(ISA_C,ext_u,-1),(ISA_D,ext_u,1)):
        for j,n in enumerate(nums):
            u=pos(n); dx=(1 if n%3 else -1)*(1.3+j*.12); t=96.9-(j%6)*2.7; x=.011 if dy<0 else -TH-.013
            pts=[(u,98.1),(u,97.2),(u+dx,97.2-abs(dx)),(u+dx,t-abs(dx))]
            (f if dy<0 else b).path(pts,.19,x,'MaskTrace' if dy<0 else 'RearTrace')
    for u0,t0,n,s in [(57,94,32,-1),(92,73,21,1),(55,44,24,-1),(24,57,10,1),(142,26,21,1)]:
        for j in range(n):
            u=u0+j*.53; t=t0-(j%4)*.49; d=3+j*.13
            route(f,[(u,t),(u,t-3),(u+s*d,t-3-d),(u+s*d,t-8-d)],.009,'MaskTrace',.155)
    # Real through-hole joints register to the parts above; other vias are representational.
    for k in range(100):
        u,t=rng.uniform(5,203),rng.uniform(4,96)
        if on_board(u,t): via.cyl(u,t,.28,.001,.036,'Via',9)
    for u,t,r in THROUGH:
        if on_board(u,t,True):
            via.cyl(u,t,r,-TH-.135,-TH,'Tin',12)
            via.cyl(u,t,r*.65,-TH-r*.86,-TH-.12,'SolderBright',12)
    b.finish(planar=True); f.finish(planar=True); via.finish()

def d_profile(t,x,length,h,c=.8):
    a=length/2; b=h/2
    return [(t-a+c,x+b),(t+a-c,x+b),(t+a,x+b-c),(t+a-1.0,x-b+c),
            (t+a-1.0-c,x-b),(t-a+1.0+c,x-b),(t-a+1.0,x-b+c),(t-a,x+b-c)]

def build_bracket():
    b=B('Bracket'); x0,x1=IO_X-9.2,IO_X+9.2
    outer=[(BR_TOP,x0),(BR_TOP,x1),(104.6,x1),(108.7,x1-4.9),(113.9,x1-4.9),
           (BR_TIP,x1-5.6),(BR_TIP,x0+5.0),(113.7,x0+4.2),(107.2,x0+4.2),(104.2,x0)]
    apertures=[circle2(t,IO_X,3.67,32) for _,t in JACKS]
    apertures += [rect(WHEEL_T-6.25,WHEEL_T+6.25,IO_X-2.65,IO_X+2.65,.4),d_profile(DSUB_T,IO_X,25.15,8.37)]
    apertures += [circle2(DSUB_T+s*16.66,IO_X,1.56,16) for s in (-1,1)]
    b.plate(outer,apertures,lambda t,x,u:(u,t,x),U_BR,U_BR+BR_T,'Steel')
    fold=[(U_BR-10.5,x0),(U_BR-.04,x0),(U_BR+BR_T,x0+.63),(U_BR+BR_T,x1-.77),
          (U_BR-.12,x1),(U_BR-10.5,x1),(U_BR-10.5,x1-5.0),(U_BR-5.7,x1-5.0),
          (U_BR-4.55,x1-5.9),(U_BR-4.15,x1-6.8),(U_BR-4.55,x1-7.7),(U_BR-5.7,x1-8.6),(U_BR-10.5,x1-8.6)]
    b.plate(fold,[],lambda u,x,t:(u,t,x),BR_TOP-BR_T,BR_TOP-.006,'Steel'); b.finish(.075)

    for name,t in JACKS:
        b=B('AudioJack_'+name)
        b.plate(d_profile(t,IO_X,11.8,10.8,.45),[circle2(t,IO_X,2.48,24)],lambda t,x,u:(u,t,x),U_BR-13.5,U_BR-.09,'Jack')
        b.ring_u(t,IO_X,3.51,1.82,U_BR-.08,U_BR+2.3,'Jack')
        b.ring_u(t,IO_X,2.28,1.76,U_BR+.2,U_BR+1.82,'GoldDark')
        b.ring_u(t,IO_X,2.02,1.76,U_BR+.8,U_BR+1.95,'Gold')
        b.cyl_u(t,IO_X,1.76,U_BR-4.4,U_BR-4.25,'Black',24)
        for a in (-3.65,2.1,4.15):
            b.box(U_BR-14.85,U_BR-12.5,t+a-.42,t+a+.42,0,.78,'Tin'); THROUGH.append((U_BR-14.6,t+a,.67))
        b.finish(.1)

    b=B('VolumeThumbwheel'); u=U_BR-6.3
    b.box(u-5.7,u+3.6,WHEEL_T-4.7,WHEEL_T+4.7,0,3.7,'Socket')
    b.cyl(u,WHEEL_T,8.25,IO_X-2.23,IO_X+2.23,'Jack',68)
    b.cyl(u,WHEEL_T,5.75,IO_X+2.22,IO_X+2.54,'Black',40)
    b.cyl(u,WHEEL_T,1.25,IO_X+2.53,IO_X+2.72,'Socket',16)
    b.box(u-.65,u+.65,WHEEL_T-.125,WHEEL_T+.125,IO_X+2.72,IO_X+2.75,'Black')
    for j in range(72):
        a=2*math.pi*j/72
        def p(r,d,x): return (u+r*math.cos(a+d),WHEEL_T+r*math.sin(a+d),x)
        pts=[p(r,d,x) for x in (IO_X-2.16,IO_X+2.16) for r,d in [(8.13,-.023),(8.48,-.019),(8.48,.019),(8.13,.023)]]
        b.faces(pts,[(0,1,2,3),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],'Socket')
    for tt in (-2.5,0,2.5):
        b.box(u-7.2,u-5.5,WHEEL_T+tt-.28,WHEEL_T+tt+.28,0,.58,'Tin'); THROUGH.append((u-7,WHEEL_T+tt,.55))
    b.finish()

    b=B('DA15_GamePort'); t=DSUB_T; x=IO_X
    b.plate(rect(t-19.55,t+19.55,x-6.3,x+6.3,.95),
            [d_profile(t,x,24.06,7.32)]+[circle2(t+s*16.66,x,1.58,16) for s in (-1,1)],lambda t,x,u:(u,t,x),U_BR-1.04,U_BR-.08,'Steel')
    b.plate(d_profile(t,x,24.89,8.16),[d_profile(t,x,23.35,6.64,.58)],lambda t,x,u:(u,t,x),U_BR-.08,U_BR+5.27,'Steel')
    sockets=[(t+(k-(n-1)/2)*2.77,x+(1 if n==8 else -1)*1.42) for n in (8,7) for k in range(n)]
    b.plate(d_profile(t,x,23.31,6.60,.56),[circle2(tt,xx,.7,14) for tt,xx in sockets],lambda t,x,u:(u,t,x),U_BR+1.1,U_BR+5.19,'Socket')
    b.box(U_BR-15,U_BR-1.04,t-17.2,t+17.2,0,12.2,'Jack')
    for tt,xx in sockets:
        b.ring_u(tt,xx,.69,.43,U_BR+2.0,U_BR+3.65,'GoldDark',12)
    for s in (-1,1):
        z=t+s*16.66
        b.ring_u(z,x,2.45,1.22,U_BR+BR_T,U_BR+4.6,'Steel',18,outer=circle2(z,x,2.55,6))
        for k in range(3): b.ring_u(z,x,1.23,1.10,U_BR+2.73+k*.48,U_BR+2.88+k*.48,'Tin',16)
        b.cyl_u(z,x,1.14,U_BR+.5,U_BR+.64,'Black',16)
    for n in (8,7):
        for k in range(n): THROUGH.append((U_BR-(13.9 if n==8 else 11.4),t+(k-(n-1)/2)*2.77,.7))
    b.finish(.05)

def text_obj(name,text,u,t,x,size,angle=0,mat='Silk',back=False,bold=False):
    cu=bpy.data.curves.new(PFX+name,'FONT'); cu.body=text; cu.size=size*MM
    cu.align_x='LEFT'; cu.space_line=.92; cu.resolution_u=3
    if bold: cu.offset=.043*MM
    ob=bpy.data.objects.new(PFX+name,cu); COLL.objects.link(ob); ob.parent=ROOT_OB
    flip=-1 if back else 1
    bas=Matrix(((0,0,flip),(flip,0,0),(0,1,0)))
    rot=bas @ Matrix.Rotation(math.radians(angle),3,'Z')
    ob.rotation_mode='QUATERNION'; ob.rotation_quaternion=rot.to_quaternion()
    ob.location=V(u,t,x); cu.materials.append(MATS[mat]); return ob

def join_type(name,objs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active=objs[0]
    bpy.ops.object.convert(target='MESH'); bpy.ops.object.join()
    ob=bpy.context.object; ob.name=PFX+name; ob.data.name=ob.name; ob.select_set(False)

def build_silk():
    items=[('CT1740',10.0,3.95,2.87),('SOUND BLASTER 16',41,4.1,3.60),('049251',16,97.12,1.75),
           ('© COPYRIGHT CREATIVE TECHNOLOGY LTD 1992',107,96.28,1.89),('PC_SPK',121,3.2,1.48),
           ('CD_IN',145,3.4,1.42),('JP11',129,2.23,1.22),('P2',184,6.4,1.28),('P3',148.7,6.4,1.28),
           ('P1',192,97.2,1.15),('S1',194.6,17.0,1.05),('S3',194.0,55.3,1.05),('JP1-7',42.0,73.68,1.31),
           ('JP8-10',96.0,71.0,1.25),('JP17',95.3,56.0,1.29),('U7',59.6,33.2,1.30),('U4',23.0,55.8,1.20),
           ('U8',55.2,85.6,1.30),('U16',139.6,88.6,1.30),('U13',118.4,77.3,1.30),('U19',158.0,91.5,1.23),
           ('U10',114.0,28.8,1.12),('U11',121.2,60.3,1.13),('U15',144.5,71.0,1.13),('U18',157.5,73.6,1.12),
           ('U20',175.2,73.3,1.13),('U21',62.7,44.8,1.13),('U22',143.8,58.8,1.13),('X1',38.0,57.0,1.13),
           ('X3',114.8,79.9,1.13),('R26',103.2,92.4,1.17),('C27',89.5,91.35,1.17),('L2',68.0,36.3,1.14),
           ('L3',68.0,42.1,1.14),('MSEL',39.1,76.4,1.29),('DAS0',39.1,79.0,1.27),('DAS1',39.1,81.6,1.27),
           ('DBS0',39.1,84.1,1.27),('DBS1',39.1,86.7,1.27),('IS0',39.5,89.3,1.29),('IS1',39.5,92,1.29),
           ('IFSD',92.4,58.35,1.31),('APSD',92.4,60.95,1.31),('JYEN',92.4,63.6,1.31),('IOS0',92.4,66.2,1.31),
           ('IOS1',92.4,68.8,1.31)]
    silk=[text_obj('SilkTemp',s,u,t,.033,size,bold=j<2) for j,(s,u,t,size) in enumerate(items)]
    silk += [text_obj('SilkTemp',s,u,t,.033,1.23,90) for s,u,t in (('SPK OUT',197,69),('OPSL',175.3,66),('OPSR',181.7,66),('RP4',157.5,86))]
    join_type('Component_Silkscreen',silk)
    marks=[text_obj(n+'_Ink',s,u,t,x,sz,90 if a==-90 else a,m) for n,s,u,t,x,sz,a,m in MARKS]
    join_type('Package_Legends',marks)

    b=B('FCC_PaperLabel'); b.plate(rect(32.0,80.5,13.1,25.4,1.1),[],lambda a,b,c:(a,b,c),-TH-.059,-TH-.005,'Label'); b.finish()
    label=[('MODEL NO. CT1740',79,15.75,1.02),('THIS DEVICE COMPLIES WITH PART 15 OF THE FCC RULES.',79,17.65,.89),
           ('OPERATION IS SUBJECT TO THE FOLLOWING TWO CONDITIONS:',79,19.21,.85),
           ('THIS DEVICE MAY NOT CAUSE HARMFUL INTERFERENCE AND',79,20.67,.85),
           ('MUST ACCEPT ANY INTERFERENCE RECEIVED.',79,22.14,.85),('CREATIVE LABS, INC.',50.6,17.9,1.16),
           ('FCC ID: IBACT-SB16',50.6,20.5,1.20),('SOUND BLASTER 16',50.6,23.1,1.13)]
    rear=[text_obj('LabelInk',s,u,t,-TH-.063,sz,mat='StickerInk',back=True) for s,u,t,sz in label]
    rear += [text_obj('RearFab','CT409F',48.5,7.65,-TH-.019,3.15,mat='Black',back=True),
             text_obj('RearFab','94V0  2993',191,63.7,-TH-.023,1.65,mat='Via',back=True)]
    join_type('SolderSide_Legends',rear)

def part_bounds():
    bpy.context.view_layer.update()
    dst=[]
    for o in COLL.objects:
        if o.type=='MESH': dst += [o.matrix_world @ Vector(p) for p in o.bound_box]
    lo=Vector(tuple(min(p[i] for p in dst) for i in range(3))); hi=Vector(tuple(max(p[i] for p in dst) for i in range(3)))
    return dst,lo,hi

def checks():
    assert ROOT_OB.matrix_world==Matrix.Identity(4)
    assert all(o is ROOT_OB or (o.parent is ROOT_OB and o.name.startswith(PFX)) for o in COLL.objects)
    pcb=bpy.data.objects[PFX+'PCB']
    assert all(abs(a-b)<1e-6 for a,b in zip(pcb.dimensions,Vector((TH,L_PCB,T_BOT))*MM))
    dg=bpy.context.evaluated_depsgraph_get(); tris=0; verts=0
    for o in COLL.objects:
        if o.type!='MESH': continue
        ev=o.evaluated_get(dg); me=ev.to_mesh(); me.calc_loop_triangles()
        assert len(me.vertices)>0 and len(me.loop_triangles)>0, o.name
        verts+=len(me.vertices); tris+=len(me.loop_triangles); ev.to_mesh_clear()
    _,lo,hi=part_bounds()
    pr=lambda v: tuple(round(x/MM,3) for x in v)
    print(f'SB16 CHECK: {len(COLL.objects)} card objects ({len(COLL.objects)-1} meshes + root); {verts} evaluated vertices, {tris} triangles; bounds mm {pr(lo)} to {pr(hi)}; envelope {pr(hi-lo)}',flush=True)

def add_camera(studio,name,direction,target,scale,ratio,roll=0):
    cam=bpy.data.cameras.new('View_'+name); ob=bpy.data.objects.new('View_'+name,cam); studio.objects.link(ob)
    q=(-Vector(direction)).to_track_quat('-Z','Y'); q=q @ Matrix.Rotation(math.radians(roll),3,'Z').to_quaternion()
    ob.location=Vector(target)+Vector(direction).normalized()*.42; ob.rotation_euler=q.to_euler()
    cam.type='ORTHO'; cam.ortho_scale=scale; cam.clip_start=.005; cam.clip_end=3
    return (name,ob,ratio)

def render_setup():
    sc=bpy.context.scene
    try: sc.render.engine='BLENDER_EEVEE'
    except TypeError: sc.render.engine='BLENDER_EEVEE_NEXT'
    sc.render.resolution_percentage=100; sc.render.image_settings.file_format='PNG'; sc.render.film_transparent=False
    sc.view_settings.view_transform='AgX'; sc.view_settings.exposure=-.65
    world=sc.world or bpy.data.worlds.new('Studio neutral'); sc.world=world; world.use_nodes=True
    bg=world.node_tree.nodes['Background']; bg.inputs['Color'].default_value=(.018,.024,.032,1); bg.inputs['Strength'].default_value=.42
    studio=bpy.data.collections.new('Studio · excluded from part'); sc.collection.children.link(studio)
    target=(.001,-.100,.053)
    for label,loc,energy,w,h,aim in [
        ('Key',(.24,-.17,.29),13,.30,.21, target),('Front fill',(.15,.12,.075),6,.21,.20, target),
        ('Solder softbox',(-.23,-.047,.22),10,.27,.26,target),('Rim',(-.07,-.255,.18),7,.28,.105,target),
        ('Connector softbox',(.048,.22,.14),7,.17,.27,(.008,-.005,.045))]:
        ld=bpy.data.lights.new('Studio_'+label,'AREA'); lo=bpy.data.objects.new('Studio_'+label,ld); studio.objects.link(lo)
        lo.location=loc; ld.energy=energy; ld.shape='RECTANGLE'; ld.size=w; ld.size_y=h
        lo.rotation_euler=(Vector(aim)-lo.location).to_track_quat('-Z','Y').to_euler(); lo.hide_set(True)
    views=[
        add_camera(studio,'front',(1,0,0),(0,-.102,.051),.244,(1600,990)),
        add_camera(studio,'back',(-1,0,0),(0,-.102,.051),.244,(1600,990)),
        add_camera(studio,'component_3q',(1,.51,.64),(.002,-.100,.052),.238,(1600,1040),-9),
        add_camera(studio,'solder_3q',(-1,.48,.48),(0,-.102,.051),.239,(1600,1040),10),
        add_camera(studio,'edge_on',(0,0,1),(.005,-.101,.046),.240,(1600,570),90),
        add_camera(studio,'bracket_close',(.065,1,.083),(.007,0,.052),.151,(1536,730),90),
        add_camera(studio,'game_port_close',(.28,1,-.08),(.008,.000,.022),.063,(1440,900),90),
    ]
    sc.camera=views[2][1]; sc.render.resolution_x,sc.render.resolution_y=views[2][2]
    return views

def render_all(views):
    sc=bpy.context.scene; final=os.path.join(ROOT,'model','final'); os.makedirs(final,exist_ok=True)
    for n,cam,ratio in views:
        sc.camera=cam; sc.render.resolution_x,sc.render.resolution_y=ratio
        sc.render.filepath=os.path.join(final,n+'.png'); bpy.ops.render.render(write_still=True)

def export_part():
    path=os.path.join(ROOT,'pc-sound-ct1740.glb'); ROOT_OB.matrix_world=Matrix.Identity(4)
    bpy.ops.object.select_all(action='DESELECT')
    for o in COLL.objects: o.select_set(True)
    bpy.context.view_layer.objects.active=ROOT_OB
    bpy.ops.export_scene.gltf(filepath=path,export_format='GLB',use_selection=True,export_apply=True,
                              export_yup=True,export_texcoords=True,export_normals=True,export_materials='EXPORT',
                              export_image_format='WEBP',export_image_quality=88,
                              export_draco_mesh_compression_enable=True,export_draco_mesh_compression_level=6,
                              export_cameras=False,export_lights=False,export_animations=False)
    with open(path,'rb') as fh:
        magic,ver,size,length,kind=struct.unpack('<4sIIII',fh.read(20)); doc=json.loads(fh.read(length))
    assert magic==b'glTF' and ver==2 and kind==0x4E4F534A and size==os.stat(path).st_size
    assert 'KHR_draco_mesh_compression' in doc['extensionsUsed']
    roots=doc['scenes'][doc.get('scene',0)]['nodes']; assert len(roots)==1
    root=doc['nodes'][roots[0]]; assert root['name']==PFX+'Root' and 'translation' not in root
    assert len(doc['nodes'])==len(COLL.objects) and not doc.get('cameras')
    print(f'SB16 GLB CHECK: {len(doc["nodes"])} nodes, {size:,} bytes, root {root["name"]}; {path}',flush=True)
    bpy.ops.object.select_all(action='DESELECT')

def main():
    setup(); build_pcb(); build_fingers(); build_ics(); build_misc(); build_bracket()
    build_passives(); build_back_details(); build_silk(); checks()
    if '--' in sys.argv and '--export-only' in sys.argv[sys.argv.index('--')+1:]:
        export_part(); return
    views=render_setup(); export_part()
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.scene.render.filepath='//model/final/component_3q.png'
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                sp=area.spaces.active; sp.clip_start=.001; sp.clip_end=10
                sp.overlay.show_floor=False; sp.overlay.show_axis_x=False; sp.overlay.show_axis_y=False
                sp.overlay.show_extras=False; sp.shading.color_type='MATERIAL'
                sp.region_3d.view_distance=.34; sp.region_3d.view_location=(0,-.102,.051)
                sp.region_3d.view_rotation=views[2][1].rotation_euler.to_quaternion()
                sp.region_3d.view_perspective='ORTHO'
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)
    render_all(views)

if __name__=='__main__': main()
