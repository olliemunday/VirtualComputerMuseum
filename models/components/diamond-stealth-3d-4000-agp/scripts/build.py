"""Build, export and photograph the Rev G Diamond Stealth 3D 4000 in Blender 5.x.

Run: blender --background --factory-startup --python-exit-code 1 --python scripts/build.py
The construction frame is millimetres (u into the case, t down from board top,
h off the component face). Blender world is metres, component side -X, rear +Y.
"""
import math
import random
import struct
import json
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix
from mathutils.geometry import delaunay_2d_cdt


ROOT = Path(__file__).resolve().parent.parent
PFX = 'DS3D4K_'
SLUG = 'diamond-stealth-3d-4000-agp'
MM, TH = .001, 1.57
TOP, SHOULDER, FAR, NEAR = 91.5, 81.98, 174.0, 1.0
KEY, STEEL = 90.67, .80
TAB0, TAB1 = KEY - 23.68, KEY + 44.00
BR_TOP, BR_END = TOP - 101.60, TOP + 17.60
VGA_T, VGA_H = 74.0, 5.0
MATS, TEX = {}, {}


def V(u, t, h=0):
    return Vector((-(TH/2+h)*MM, -u*MM, (TOP-t)*MM))


def project(corners, target):
    eq, rhs = [], []
    for (x,y),(u,t) in zip(corners,target):
        eq.extend(((x,y,1,0,0,0,-u*x,-u*y),(0,0,0,x,y,1,-t*x,-t*y)))
        rhs.extend((u,t))
    return np.r_[np.linalg.solve(eq, rhs), 1].reshape(3,3)


FRONT = project([(105,88),(1353,113),(1380,748),(71,733)],
                [(NEAR,0),(FAR,0),(FAR,SHOULDER),(NEAR,SHOULDER)])
BACK = project([(24,58),(1306,58),(1367,735),(0,727)],
               [(FAR,0),(NEAR,0),(NEAR,SHOULDER),(FAR,SHOULDER)])


def pt(x, y, side=1):
    a,b,c = (FRONT if side == 1 else BACK) @ (x,y,1)
    return float(a/c), float(b/c)


def srgb(hexcol):
    return tuple(int(hexcol[i:i+2],16)/255 for i in (0,2,4))


def mat(name, color, metal=0, rough=.5, image=None):
    m = bpy.data.materials.new(PFX+name)
    m.use_nodes = True
    rgb = tuple(c/12.92 if c < .04045 else ((c+.055)/1.055)**2.4 for c in srgb(color))
    m.diffuse_color = (*rgb,1)
    nodes = m.node_tree.nodes
    bs = nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value = (*rgb,1)
    bs.inputs['Metallic'].default_value = metal
    bs.inputs['Roughness'].default_value = rough
    if image:
        tex = nodes.new('ShaderNodeTexImage')
        tex.image = image
        tex.location = (-340,260)
        m.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
        TEX[m.name] = image
    MATS[name] = m


class B:
    """Batch mutually related primitives into one exportable object."""
    def __init__(self,name):
        self.name = PFX+name
        self.bm = bmesh.new()
        self.mats = []

    def mi(self,m):
        m = MATS[m]
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def face(self,vs,m):
        f = self.bm.faces.new(vs)
        f.material_index = self.mi(m)
        return f

    def poly(self,pts,m):
        self.face([self.bm.verts.new(V(*p)) for p in pts],m)

    def bridge(self,a,b,m,smooth=False):
        for i in range(len(a)):
            j = (i+1)%len(a)
            if a[i] == a[j] or b[i] == b[j]:
                continue  # constrained triangulation can merge coincident arc/cut endpoints
            self.face((a[i],a[j],b[j],b[i]),m).smooth = smooth

    def prism(self,lower,upper,m,top=None,smooth=False):
        a,b = [[self.bm.verts.new(V(*p)) for p in ring] for ring in (lower,upper)]
        self.bridge(a,b,m,smooth)
        self.face(a,m)
        self.face(b,top or m)

    def slab(self,p,z0,z1,m,top=None,smooth=False):
        self.prism([(u,t,z0) for u,t in p],[(u,t,z1) for u,t in p],m,top,smooth)

    def box(self,u0,u1,t0,t1,z0,z1,m):
        self.slab([(u0,t0),(u1,t0),(u1,t1),(u0,t1)],z0,z1,m)

    def cyl(self,u,t,r,z0,z1,m,n=16):
        self.slab(circle(u,t,r,n),z0,z1,m,smooth=True)

    def layers(self,section,m,smooth=False,cap=True):
        rings = [[self.bm.verts.new(V(*p)) for p in ring] for ring in section]
        for a,b in zip(rings,rings[1:]):
            self.bridge(a,b,m,smooth)
        if cap:
            self.face(rings[0],m)
            self.face(rings[-1],m)

    def drilled(self,loops,projector,lo,hi,a,b,c,hole=None):
        points,faces = [],[]
        for lp in loops:
            faces.append(list(range(len(points),len(points)+len(lp))))
            points.extend(Vector(p) for p in lp)
        coords,_,tri,origin,_,_ = delaunay_2d_cdt(points,[],faces,2,1e-6)
        idx = {src:k for k,group in enumerate(origin) for src in group}
        v = [[self.bm.verts.new(V(*projector(*p,d))) for p in coords] for d in (lo,hi)]
        for f in tri:
            self.face([v[0][i] for i in f],a)
            self.face([v[1][i] for i in reversed(f)],b)
        for j,lp in enumerate(faces):
            self.bridge([v[0][idx[i]] for i in lp],[v[1][idx[i]] for i in lp],hole if j and hole else c)

    def finish(self):
        bm = self.bm
        bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
        uv = bm.loops.layers.uv.new('UVMap')
        for f in bm.faces:
            if self.mats[f.material_index].name in TEX:
                for l in f.loops:
                    l[uv].uv = (-l.vert.co.y/MM/176, l.vert.co.z/MM/93.5)
        mesh = bpy.data.meshes.new(self.name)
        bm.to_mesh(mesh)
        bm.free()
        for m in self.mats:
            mesh.materials.append(m)
        ob = bpy.data.objects.new(self.name,mesh)
        CARD.objects.link(ob)
        ob.parent = ANCHOR
        return ob


def circle(u,t,r,n=20,aspect=1):
    return [(u+r*math.cos(2*math.pi*k/n),t+aspect*r*math.sin(2*math.pi*k/n)) for k in range(n)]


def octagon(u,t,w,l,ch):
    a,b,c,d = u-w/2,u+w/2,t-l/2,t+l/2
    return [(a+ch,c),(b-ch,c),(b,c+ch),(b,d-ch),(b-ch,d),(a+ch,d),(a,d-ch),(a,c+ch)]


def arc(center,r,a,b,n=6):
    u,t = center
    return [(u+r*math.cos(a+(b-a)*k/n),t+r*math.sin(a+(b-a)*k/n)) for k in range(n+1)]


def outline():
    # Underside reliefs: I/O ear, contact tongue, keyed cut and outer retention ear.
    return [(NEAR,.35),(NEAR+.35,0),(FAR-.4,0),(FAR,.4),(FAR,SHOULDER-.4),
            (FAR-.4,SHOULDER),(151.1,SHOULDER),(151.1,TOP-.5),(150.6,TOP),
            (137.1,TOP),(136.6,TOP-.5)] + arc((135.645,SHOULDER+.05),.955,0,-math.pi) + [
            (TAB1,TOP-.5),(TAB1-.5,TOP),(KEY+.94,TOP)] + arc((KEY,TOP-8.10),.94,0,-math.pi) + [
            (KEY-.94,TOP),(TAB0+.48,TOP),(TAB0,TOP-.48),(TAB0,SHOULDER+1.5)] + arc(
            (TAB0-1.5,SHOULDER+1.5),1.5,0,-math.pi/2) + [
            (16.5,SHOULDER),(16.5,TOP-1.35),(16.1,TOP-.95),(NEAR,TOP-.95)]


def finger_u(n):
    return KEY+n-23.5


def pcb():
    b = B('PCB')
    def board(u,t,h):
        if TAB0-.01 < u < TAB1+.01 and t > TOP-1.14:
            inset = (t-(TOP-1.14))/math.tan(math.radians(70))
            h += inset if h < 0 else -inset
        return u,t,h
    boundary = []
    loop = outline()
    for a,c in zip(loop,loop[1:]+loop[:1]):
        boundary.append(a)
        if min(a[1],c[1]) < TOP-1.14 < max(a[1],c[1]):
            q = ((TOP-1.14)-a[1])/(c[1]-a[1])
            boundary.append((a[0]+q*(c[0]-a[0]),TOP-1.14))
    holes = [(*pt(1320,149),1.48),(*pt(1343,710),1.82)]
    b.drilled([boundary]+[circle(*h) for h in holes],board,-TH,0,'MaskBack','MaskFront','FR4','HoleWall')
    ob = b.finish()
    ob['Construction'] = '1.57 mm FR-4, photo-scaled Rev G outline, 3.3 V AGP detail A/B'
    return ob


def fingers():
    b = B('AGP_Contacts_Both_Faces')
    for side in (1,-1):
        surf = 0 if side==1 else -TH
        h0,h1 = surf+side*.001,surf+side*.028
        for n in list(range(1,22))+list(range(26,67)):
            u = finger_u(n)
            low = (n%2==0) == (side==1)  # B even and A odd are the low contact row
            t0,t1 = TOP-(3.50 if low else 6.00), TOP-(1.14 if low else 3.70)
            b.slab(octagon(u,(t0+t1)/2,1.09,t1-t0,.045),h0,h1,'Gold')
            t2,t3 = ((TOP-6.14,t0+.014) if low else (t1-.014,TOP-1.14))
            b.box(u-.205,u+.205,t2,t3,h0,h1,'Gold')
    ob = b.finish()
    ob['Positions'] = '62 B (component) / 62 A (solder), 1.00 mm grid; 22-25 absent at voltage key'


def bevel_body(b,u,t,w,l,h,material='Mold',ch=.45):
    b.layers([[(x,y,z) for x,y in octagon(u,t,w+a,l+a,ch)]
              for z,a in ((.10,-.12),(.33,0),(h-.20,0),(h,-.35))],material)


def leads(b,u,t,w,l,nx,ny,pitch,h,extension=1.25):
    # Gull wings with a sloping web and flat solder toe.
    for along in (0,1):
        n,depth = (nx,l) if along==0 else (ny,w)
        for s in (-1,1):
            for k in range(n):
                q = (k-(n-1)/2)*pitch
                profile = [(depth/2-.16,h),(depth/2+.28,h),(depth/2+.69,.16),
                           (depth/2+extension,.13),(depth/2+extension,.055),
                           (depth/2+.62,.065),(depth/2+.19,h-.12),(depth/2-.16,h-.12)]
                def wing(d,z,j):
                    return (u+j,t+s*d,z) if along==0 else (u+s*d,t+j,z)
                b.prism(*[[wing(d,z,q+j) for d,z in profile] for j in (-pitch*.27,pitch*.27)],'Tin')
                a,c = depth/2+extension-.40,depth/2+extension+.20
                if along == 0:
                    b.box(u+q-pitch*.36,u+q+pitch*.36,t+min(s*a,s*c),t+max(s*a,s*c),.004,.041,'Pad')
                else:
                    b.box(u+min(s*a,s*c),u+max(s*a,s*c),t+q-pitch*.36,t+q+pitch*.36,.004,.041,'Pad')


def components():
    u,t = pt(743,497)
    b = B('U9_S3_ViRGE_GX2_86C357')
    b.slab(octagon(u,t,27.2,26.0,.48),.21,.83,'Carrier')
    b.layers([[(x,y,z) for x,y in octagon(u,t,w,w,ch)] for z,w,ch in
              ((.83,23.30,3.35),(1.12,23.30,3.35),(2.32,22.98,3.55),(2.58,22.44,3.58))],'Mold')
    b.poly([(u-12.9,t-12.4,.839),(u-11.5,t-12.4,.839),(u-9.5,t-10.7,.839),
            (u-10.0,t-9.5,.839),(u-12.9,t-11.5,.839)],'GoldPaint')
    b.finish()
    for name,px,py,flip in [('U1',1195,359,1),('U2',1194,603,1),('U10',1007,597,-1),('U11',1005,354,-1)]:
        u,t = pt(px,py)
        b = B(name+'_SEC_SGRAM')
        bevel_body(b,u,t,14,20,2.63,ch=.34)
        leads(b,u,t,14,20,20,30,.65,1.18,1.70)
        b.cyl(u-5.9,t-8.3,.55,2.631,2.65,'MoldDimple')
        b.finish()
        MARKS.append((u-2.5,t,2.655,'SEC  KOREA  805',1.28,13.2,1,90*flip,'ChipInk','CENTER'))
        MARKS.append((u-.50,t,2.655,'KM4132G271AQ-10',1.24,14.2,1,90*flip,'ChipInk','CENTER'))
    for name,x,y,w,l,n,pitch,c in [
        ('U14_LCX244',496,675,14.0,8.5,10,1.27,'LCX244'),('U8_LCX244',1041,182,12.7,7.0,10,1.27,'LCX244'),
        ('U12_Logic',678,204,9.0,4.0,7,1.27,None),('U6_Clock',876,210,10.0,4.0,8,1.27,None),
        ('U4_SOT',549,453,3.0,3.1,3,.95,None)]:
        u,t = pt(x,y)
        b = B(name)
        bevel_body(b,u,t,w,l,1.63,ch=.24)
        leads(b,u,t,w,l,n,0,pitch,.83,.99) if name!='U4_SOT' else leads(b,u,t,w,l,0,n,pitch,.72,.93)
        b.cyl(u-w/2+.60,t-l/2+.50,.33,1.635,1.65,'MoldDimple')
        b.finish()
        if c:
            MARKS.extend([(u,t-.80,1.655,'P79AJ',1.24,7,1,0 if x<800 else 180,'ChipInk','CENTER'),
                          (u,t+.95,1.655,c,1.35,8,1,0 if x<800 else 180,'ChipInk','CENTER')])

    u,t = pt(1209,178)
    b = B('U7_Socketed_Video_BIOS_PLCC')
    outer,inner = octagon(u,t,22,18.4,1.8),octagon(u,t,17.7,14.3,1.18)
    b.slab(outer,.035,.83,'Socket')
    b.drilled([outer,inner],lambda x,y,z:(x,y,z),.83,4.1,'Socket','Socket','Socket')
    b.slab(octagon(u,t,15.9,12.55,1.13),1.65,3.80,'Mold')
    b.cyl(u-6.5,t-4.5,.48,3.8,3.821,'MoldDimple')
    for along in (0,1):
        for k in range(8):
            q = (k-3.5)*1.27
            for s in (-1,1):
                if along:
                    a,c = sorted((u+s*7.93,u+s*8.89))
                    b.box(a,c,t+q-.24,t+q+.24,2.48,3.42,'Tin')
                else:
                    a,c = sorted((t+s*6.19,t+s*7.23))
                    b.box(u+q-.24,u+q+.24,a,c,2.48,3.42,'Tin')
    b.finish()

    u,t = pt(595,359)
    b = B('Y1_14MHz_Crystal')
    def capsule(w,l):
        r = w/2
        return arc((u,t-l/2+r),r,math.pi,2*math.pi,9)+arc((u,t+l/2-r),r,0,math.pi,9)
    b.slab(capsule(5.55,11.6),.045,.26,'Pad')
    b.layers([[(x,y,z) for x,y in capsule(w,l)] for z,w,l in
              ((.22,5.6,11.75),(.54,5.6,11.75),(.85,4.9,11.1),(3.23,4.9,11.1),(3.55,4.25,10.5))],'Crystal')
    b.finish()
    MARKS.append((u,t,3.56,'R143MAB',1.10,8.75,1,90,'DarkInk','CENTER'))

    u,t = pt(797,124)
    b = B('P4_Feature_Header')
    b.slab(octagon(u,t,43.6,5.45,.25),.035,2.41,'Socket')
    r = B('P4_Solder_Tails')
    for j in (-1,1):
        for k in range(17):
            a,c = u+(k-8)*2.54,t+j*1.27
            b.box(a-.53,a+.53,c-.53,c+.53,2.40,2.57,'Socket')
            b.prism([(x,y,2.52) for x,y in octagon(a,c,.64,.64,.07)],
                    [(x,y,6.50) for x,y in octagon(a,c,.53,.53,.07)],'HeaderPin')
            r.cyl(a,c,.81,-TH-.09,-TH-.006,'Pad')
            r.layers([[(x,y,h) for x,y in circle(a,c,rad,10)] for h,rad in
                      ((-TH-.02,.63),(-TH-.27,.51),(-TH-.63,.29))],'Solder',True)
    b.finish()
    r.finish()


# Photo-space placement for individually visible passives. Groups preserve the arrays;
# an entry is x, y, orientation (1 rotates 90 degrees), and package family.
FR_PASS = [
    (203,127,1,'s'),(230,128,1,'s'),(228,175,1,'s'),(387,124,0,'c'),(386,149,0,'c'),
    (375,190,1,'c'),(397,189,1,'c'),(586,126,1,'c'),(605,126,1,'c'),(602,144,0,'s'),
    (633,205,1,'c'),(749,209,1,'s'),(766,209,1,'s'),(798,209,1,'s'),(822,210,1,'c'),
    (922,213,1,'c'),(944,213,1,'s'),(979,225,0,'c'),(982,246,0,'c'),(1009,243,0,'s'),
    (1101,181,1,'c'),(1090,282,1,'c'),(912,350,1,'c'),(1289,324,0,'c'),(1292,347,0,'c'),
    (1294,370,0,'c'),(1294,388,0,'c'),(1176,466,0,'c'),(1208,489,0,'c'),(1310,494,0,'s'),
    (1310,510,0,'s'),(1296,690,0,'c'),(1261,714,0,'c'),(1209,713,0,'c'),(1176,713,0,'c'),
    (1121,704,0,'s'),(1078,702,0,'s'),(921,714,0,'c'),(869,731,0,'s'),(839,730,0,'c'),
    (596,300,0,'c'),(503,321,0,'s'),(516,336,0,'c'),(555,329,1,'t'),(627,359,0,'s'),
    (689,358,0,'c'),(813,359,0,'s'),(831,359,0,'s'),(594,417,0,'c'),(594,438,0,'s'),
    (476,431,0,'t'),(463,456,1,'c'),(536,502,1,'s'),(593,490,0,'c'),(590,541,0,'c'),
    (604,560,1,'s'),(605,581,1,'s'),(571,649,1,'c'),(570,681,0,'c'),(569,706,0,'s'),(600,692,1,'s'),
    (273,542,1,'c'),(293,544,1,'c'),(264,578,1,'s'),(293,577,1,'s'),(255,624,0,'s'),
    (270,645,1,'c'),(270,665,1,'c'),(275,694,1,'c'),(273,713,1,'s'),(318,649,0,'c'),
    (318,668,0,'s'),(318,690,0,'c'),(320,712,0,'s'),(362,650,0,'f'),(362,680,0,'f'),(362,711,0,'f'),
    (410,650,0,'c'),(410,683,0,'c'),(409,711,0,'c'),(232,564,0,'c'),(233,585,0,'c'),
    (233,604,0,'c'),(225,643,0,'c'),(232,665,0,'c'),(233,686,0,'c'),(234,707,0,'c'),
    (206,477,1,'c'),(221,493,0,'c'),(191,196,1,'s'),(192,217,1,'c'),(193,236,1,'s'),
]
FR_PASS += [(x+(y-204)*.05,y,0,'c' if x%4 else 's')
            for y,cols in [(204,[224,248,272,296]),(226,[225,249,274,298]),
                           (246,[226,250,274,298]),(267,[228,251,275,300]),
                           (288,[225,248,270,292,314,335,357,379]),(309,[225,248,270,292,314,335,357,379])]
            for x in cols]
FR_PASS += [(x,y,o,'r') for x,y,o in [(500,400,0),(549,401,0),(441,459,0),(883,402,1),
    (886,448,1),(886,507,1),(899,547,1),(888,584,1),(876,647,1),(1312,550,1),
    (1314,586,1),(1316,626,1),(1317,662,1),(937,470,0),(937,483,0)]]

BK_PASS = [
    (211,231,0,'c'),(273,302,0,'c'),(479,282,0,'c'),(265,352,0,'c'),(323,356,0,'c'),
    (371,403,0,'c'),(406,402,0,'c'),(265,473,0,'c'),(180,514,0,'r'),(269,578,0,'c'),
    (326,579,0,'c'),(230,590,0,'r'),(283,614,0,'c'),(369,613,0,'c'),(387,680,0,'c'),
    (380,483,0,'c'),(420,485,0,'c'),(463,415,0,'c'),(472,435,0,'c'),(481,461,0,'c'),
    (514,419,1,'r'),(522,448,1,'r'),(542,621,0,'c'),(573,622,0,'c'),(497,719,0,'c'),(534,717,0,'c'),
    (649,326,0,'s'),(728,325,0,'c'),(688,642,0,'c'),(675,664,1,'c'),(741,624,1,'c'),(791,615,1,'c'),
    (899,658,1,'s'),(897,306,1,'s'),(822,270,0,'s'),(867,267,0,'c'),(832,522,0,'c'),
    (929,442,0,'s'),(818,455,0,'s'),(708,705,0,'c'),(1032,466,0,'s'),(1071,490,0,'s'),(1104,491,0,'c'),
    (1067,626,0,'c'),(1071,647,0,'c'),(1070,674,0,'c'),(1072,699,0,'c'),
    (1210,546,0,'s'),(1213,562,0,'s'),(1214,582,0,'c'),(1218,606,0,'s'),(1218,624,0,'s'),
    (1215,643,0,'s'),(1217,661,0,'s'),(1218,677,0,'s'),(1218,698,0,'c'),(959,102,0,'s'),
    (995,92,0,'c'),(1016,92,0,'c'),(1038,92,0,'c'),(1051,110,0,'c'),(1096,113,1,'c'),
    (1120,114,1,'c'),(1138,116,1,'c'),(1105,153,0,'c'),(1133,153,0,'s'),(1158,153,0,'c'),
]
for x,y,n,dx,dy in [(470,220,4,20,0),(759,339,3,19,0),(809,361,3,20,0),(811,387,4,21,0),
                     (944,525,3,0,21),(970,526,3,0,21),(1039,523,4,0,24),(1062,525,4,0,24),
                     (941,598,2,24,0),(952,693,3,15,0),(1015,159,3,22,0),(1016,180,3,25,0),
                     (1016,194,3,24,0),(1180,178,3,19,0),(1185,195,3,19,0)]:
    BK_PASS += [(x+k*dx,y+k*dy,int(bool(dy)),'c' if k%3 else 's') for k in range(n)]
BK_PASS += [(x+(y-285)*.045,y,1,'s' if (x+y)%3==0 else 'c') for y,cols in [
    (286,[1201,1220,1240]),(303,[1200,1220,1240]),(320,[1085,1109,1133,1155,1177,1200,1220,1240]),
    (339,[1085,1109,1133,1155,1177,1200,1220,1240]),(358,[1132,1155,1177,1200,1220,1240]),
    (378,[1132,1155,1177,1200,1220,1240]),(398,[1132,1155,1177,1200,1220,1240]),
    (421,[1132,1155,1177,1200,1220,1240]),(445,[1132,1155,1177,1200,1220,1240]),
    (489,[1125,1148,1171,1194,1217,1240]),(509,[1125,1148,1171,1194,1217,1240])] for x in cols]


def passives():
    sizes = {'c':(2.15,1.04,.63,'Ceramic'),'s':(1.77,.88,.42,'Resistor'),
             't':(3.55,2.75,1.52,'Tantalum'),'f':(4.15,3.03,1.66,'Ferrite'),'r':(3.26,2.00,.68,'Resistor')}
    for side,items in ((1,FR_PASS),(-1,BK_PASS)):
        b = B('Component_SMD' if side==1 else 'Reverse_SMD')
        for x,y,vertical,kind in items:
            u,t = pt(x,y,side)
            w,l,h,m = sizes[kind]
            base = 0 if side==1 else -TH
            def detail(a,c,d,e,low,high,material,cut=.05):
                if vertical:
                    p = octagon(u+(d+e)/2,t+(a+c)/2,e-d,c-a,cut)
                else:
                    p = octagon(u+(a+c)/2,t+(d+e)/2,c-a,e-d,cut)
                b.slab(p,base+side*low,base+side*high,material)
            if kind=='r':
                detail(-w*.45,w*.45,-l*.32,l*.32,.035,h,m)
                for q in (-1,-.333,.333,1):
                    for s in (-1,1):
                        e = sorted((s*l*.32,s*l*.54))
                        detail(q*w*.36-.18,q*w*.36+.18,*e,.004,.27,'Tin')
            else:
                detail(-w*.36,w*.36,-l*.473,l*.473,.045,h,m,.10)
                for s in (-1,1):
                    a,c = sorted((s*w*.32,s*w*.5))
                    detail(a,c,-l*.5,l*.5,.052,h-.032,'Tin')
                    a,c = sorted((s*w*.31,s*w*.61))
                    detail(a,c,-l*.54,l*.54,.006,.069,'Pad')
                if kind=='t':
                    detail(w*.12,w*.22,-l*.43,l*.43,h+.001,h+.012,'TantStripe',.02)
        b.finish()


def empty_sites():
    b = B('Unpopulated_Footprints')
    for px,py,w,l,nx,ny,pitch in [(484,180,14.8,12.8,17,17,.74),(312,418,14.0,19.1,20,28,.64)]:
        u,t = pt(px,py)
        for along in (0,1):
            n,depth = (nx,l) if along==0 else (ny,w)
            for s in (-1,1):
                for k in range(n):
                    q = (k-(n-1)/2)*pitch
                    c,d = sorted((s*depth/2,s*(depth/2+1.73)))
                    if along==0:
                        b.box(u+q-.23,u+q+.23,t+c,t+d,.012,.075,'Pad')
                    else:
                        b.box(u+c,u+d,t+q-.23,t+q+.23,.012,.075,'Pad')
        b.cyl(u,t,1.80,.006,.022,'DarkPad')
        b.cyl(u,t,.56,.022,.039,'Pad')
    for x,y in [(797,274),(853,275),(797,329),(851,328),(434,519),(500,514),
                (269,181),(290,183),(307,183),(328,184),(348,532),(418,531),
                (447,509),(467,511),(500,507),(252,608),(294,607)]:
        u,t = pt(x,y)
        b.cyl(u,t,.59,.004,.035,'Pad')
        b.cyl(u,t,.27,.035,.045,'DarkPad')
    b.finish()


def dshape(w,h):
    # Corners are clipped twice to avoid sharp stamped-shell corners.
    x,y,a = w/2,h/2,.57
    sw = x-1.46
    return [(-x+a,-y),(x-a,-y),(x-.14,-y+.17),(x,-y+a),
            (sw+.15,y-a),(sw-.12,y-.11),(sw-.61,y),(-sw+.61,y),
            (-sw+.12,y-.11),(-sw-.15,y-a),(-x,-y+a),(-x+.14,-y+.17)]


def outside(shape):
    return [(VGA_T+t,VGA_H+h) for t,h in shape]


def vga():
    b = B('P1_Blue_DE15_Housing')
    b.prism(*[[(u,t,h) for t,h in outside(octagon(0,0,w,l,ch))] for u,w,l,ch in
              ((.74,30.75,12.7,1.0),(15.5,30.75,12.7,1.0))],'VgaBlue')
    b.prism(*[[(u,t,h) for t,h in outside(octagon(0,.4,19.0,9.75,1.0))] for u in (14.7,17.0)],'VgaBlue')
    inner = outside(dshape(15.18,6.94))
    pins = [circle(VGA_T+(k-2)*2.29+o,VGA_H+h,.62,12) for h,o in ((-1.99,.19),(0,-.14),(1.99,.19)) for k in range(5)]
    b.drilled([inner]+pins,lambda t,h,u:(u,t,h),-2.66,-1.03,'VgaBlue','VgaBlue','VgaBlue','DarkSocket')
    b.finish()

    b = B('P1_DE15_Shell_and_Jackscrews')
    b.drilled([outside(octagon(0,0,30.85,12.5,.92)),outside(dshape(16.20,8.22))],
              lambda t,h,u:(u,t,h),.01,.88,'Zinc','Zinc','Zinc')
    for s in (-1,1):
        t = VGA_T+s*12.50
        outer, inner_hole = circle(t,VGA_H,2.62,6),circle(t,VGA_H,1.28,20)
        b.drilled([outer,inner_hole],lambda t,h,u:(u,t,h),-4.87,-.78,'Zinc','Zinc','Zinc','DarkSocket')
        b.drilled([circle(t,VGA_H,2.29,6),inner_hole],lambda t,h,u:(u,t,h),-5.16,-4.86,'Zinc','Zinc','Zinc','DarkSocket')
        b.slab(octagon(8.65,t,9.1,3.34,.62),11.37,11.67,'Zinc')
        b.cyl(13.3,t,1.59,11.59,12.33,'Zinc')
    b.drilled([outside(dshape(16.2,8.22)),inner],lambda t,h,u:(u,t,h),-4.94,.008,'Zinc','Zinc','Zinc')
    b.finish()

    b = B('P1_Recessed_15_Sockets')
    for rad,h,o in [(.45,-1.99,.19),(.45,0,-.14),(.45,1.99,.19)]:
        for k in range(5):
            t,z = VGA_T+(k-2)*2.29+o,VGA_H+h
            b.drilled([circle(t,z,.59,12),circle(t,z,rad,12)],lambda t,h,u:(u,t,h),-2.67,-1.16,
                      'PinBrass','PinBrass','PinBrass','PinBrass')
            b.poly([(-1.00,a,c) for a,c in circle(t,z,rad,12)],'DarkSocket')
    b.finish()


def bracket():
    b = B('Full_Height_Steel_Bracket')
    h0,h1 = -4.8,13.35
    plate = [(BR_TOP+.82,h0+.55),(BR_TOP+.82,h1-.30),(BR_TOP+1.15,h1),
             (TOP+7.8,h1),(TOP+11.0,h1-3.10),(BR_END-.65,h1-3.10),(BR_END,h1-3.75),
             (BR_END,h0+3.20),(BR_END-.66,h0+2.55),(TOP+11.6,h0+2.55),(TOP+8.10,h0),(BR_TOP+1.30,h0)]
    holes = [outside(dshape(16.87,8.90)),circle(VGA_T-12.5,VGA_H,1.64,20),
             circle(VGA_T+12.5,VGA_H,1.64,20),circle(TOP+6.0,3.9,1.89,24,1.08)]
    b.drilled([plate]+holes,lambda t,h,u:(u,t,h),-STEEL,0,'Steel','Steel','SteelEdge')
    # Angled return at base of the slotted screw tab, across the bracket width.
    b.prism([(u,t,h0+.50) for u,t in [(-.8,BR_TOP+.88),(0,BR_TOP+.88),(1.22,BR_TOP),(1.00,BR_TOP-.80),(.03,BR_TOP-.50)]],
            [(u,t,h1-.29) for u,t in [(-.8,BR_TOP+.88),(0,BR_TOP+.88),(1.22,BR_TOP),(1.00,BR_TOP-.80),(.03,BR_TOP-.50)]],'Steel')
    foot = [(1, h0+.50),(13.3,h0+.50),(13.9,h0+1.14),(13.9,h0+3.40),(7.25,h0+3.40)]
    foot += arc((7.25,h0+5.37),1.97,-math.pi/2,-3*math.pi/2)
    foot += [(13.9,h0+7.34),(13.9,h1-.90),(13.3,h1-.29),(1,h1-.29)]
    b.prism([(u,BR_TOP,h) for u,h in foot],[(u,BR_TOP-.8,h) for u,h in foot],'Steel')
    # Captured upper and lower board ears, behind the backplate.
    for u,t in [(5.80,4.5),(6.12,86.0)]:
        b.slab(octagon(u-1.8,t,8.05,6.10,.83),.015,.74,'Steel')
    b.finish()
    b = B('Bracket_Mount_Screws')
    for u,t in [(5.80,4.5),(6.12,86.0)]:
        for s in (-1,1):
            h = .74 if s==1 else -TH
            b.layers([[(a,c,h+s*d) for a,c in circle(u,t,r,24)] for r,d in
                      ((2.32,0),(2.24,.27),(1.77,.69),(1.21,.82))],'Zinc',True)
            for dx,dy in [(.92,.132),(.132,.92)]:
                b.poly([(u+a,t+c,h+s*.824) for a,c in [(-dx,-dy),(dx,-dy),(dx,dy),(-dx,dy)]],'DarkInk')
    b.finish()


def rear_solder():
    b = B('Through_Hole_Solder_and_Board_Locks')
    vga_pads = [(1264+14*i,629+19*j+(i%2)*4) for i in range(3) for j in range(5)]
    for x,y in vga_pads+[(1242,132),(1251,155),(1270,133),(1274,153),(1264,175),
                         (1287,227),(1302,258),(1271,440),(1285,446)]:
        u,t = pt(x,y,-1)
        b.cyl(u,t,.73,-TH-.045,-TH,'Pad')
        b.layers([[(a,c,-TH-d) for a,c in circle(u,t,r,12)] for d,r in [(0,.64),(.22,.56),(.57,.24)]],'Solder',True)
    for x,y,r in [(1282,125,1.40),(1291,173,1.55),(1313,267,1.64),
                  (1277,308,1.72),(1279,324,1.73),(1284,368,1.42),(1325,368,1.85),
                  (1319,467,1.86),(1319,521,1.86)]:
        u,t = pt(x,y,-1)
        b.cyl(u,t,r,-TH-(.154 if y==324 else .13),-TH,'Solder')
    b.finish()


MARKS = []


def trace_texture(side):
    """Author copper-under-mask artwork, without sampling or embedding photo pixels."""
    w,h = 2816,1496  # 16 pixels/mm
    pix = np.empty((h,w,4),dtype=np.float32)
    base = np.array(srgb('20583A' if side==1 else '235C3F'),dtype=np.float32)
    rng = np.random.default_rng(357 if side==1 else 2322)
    grain = rng.normal(0,.006,(h,w)).astype(np.float32)
    grain += .004*np.sin(np.arange(w)*1.7)[None,:]+.003*np.sin(np.arange(h)*1.94)[:,None]
    pix[:,:,:3] = base+grain[:,:,None]
    pix[:,:,3] = 1
    randomizer = random.Random(233 if side==1 else 406)

    def stroke(a,b,width,col):
        ax,ay,bx,by = a[0]*16,(TOP-a[1])*16,b[0]*16,(TOP-b[1])*16
        r = width*8
        x0,x1 = max(0,math.floor(min(ax,bx)-r-1)),min(w,math.ceil(max(ax,bx)+r+1))
        y0,y1 = max(0,math.floor(min(ay,by)-r-1)),min(h,math.ceil(max(ay,by)+r+1))
        if x1<=x0 or y1<=y0:
            return
        yy,xx = np.ogrid[y0:y1,x0:x1]
        dx,dy = bx-ax,by-ay
        q = ((xx-ax)*dx+(yy-ay)*dy)/max(.00001,dx*dx+dy*dy)
        q = np.clip(q,0,1)
        distance = np.sqrt((xx-ax-q*dx)**2+(yy-ay-q*dy)**2)
        alpha = np.clip(r+.60-distance,0,1)[:,:,None]
        cut = pix[y0:y1,x0:x1,:3]
        cut[:] = cut*(1-alpha)+alpha*np.array(col,dtype=np.float32)

    def route(points,width,c):
        for a,b in zip(points,points[1:]):
            stroke(a,b,width,c)

    shade = srgb('153C2B' if side==1 else '14372B')
    trace = srgb('57845A' if side==1 else '759167')
    hair = srgb('6C8D54' if side==1 else '82976A')
    via = srgb('A48751')
    dark = srgb('243A2E')

    def rail(points,w=.21,col=trace):
        route(points,w+.17,shade)
        route(points,w,col)

    def dot(p,size=.44):
        stroke(p,p,size+.12,shade)
        stroke(p,p,size,via)
        stroke(p,p,size*.44,dark)

    def bundle(x,y,n,length,stagger,bends,axis=0,spacing=.46,end=True):
        for i in range(n):
            a,b = x,y+i*spacing
            points = [(a,b)]
            for advance,rise in bends:
                a,b = a+advance+i*stagger,b+rise
                points.append((a,b))
            points.append((a+length+randomizer.uniform(-1.2,1.2),b))
            if axis:
                points = [(t,u) for u,t in points]
            rail(points,randomizer.uniform(.115,.185),hair if i%6==1 else trace)
            if end and i%3!=1:
                dot(points[-1],.36)

    # The AGP neck and the parallel bus bundles around the GPU/SGRAM form the strongest pattern.
    for i in list(range(1,22))+list(range(26,67)):
        u = finger_u(i)
        if side==-1 and i in (2,4,6,10,14,17,19,27,40,43,61):
            continue
        d = int(i%9) if side==1 else int((i*3)%11)
        p = [(u,TOP-6.0),(u,TOP-11.4-.76*d),
             (u+(.95 if i%3 else -1.25)*d,TOP-12.6-1.53*d)]
        rail(p,.16)
        dot(p[-1],.35)
    if side==1:
        for x,y,n,l,step,bend in [(11,8,9,18,.14,[(10,0),(9,9)]),(10,39,10,11,.27,[(9,0),(7,-7)]),
                                  (13,57,13,17,.12,[(10,0),(9,-9)]),(40,35,17,12,.25,[(8,0),(10,-10),(9,0)]),
                                  (49,75,19,12,.18,[(10,0),(12,-12),(5,0)]),(75,25,13,17,.20,[(8,-8),(11,0)]),
                                  (92,45,24,26,.14,[(14,0),(9,-9)]),(91,61,27,25,.16,[(12,0),(8,8),(8,0)]),
                                  (128,21,22,15,.15,[(10,0),(9,7)]),(134,62,18,10,.18,[(5,0),(7,-7)]),
                                  (135,10,12,10,.17,[(10,0),(6,6)])]:
            bundle(x,y,n,l,step,bend,spacing=.42)
        for t,u,n,l,st,b in [(10,32,14,8,.11,[(8,0),(8,8),(10,0)]),(28,44,15,8,.18,[(10,0),(8,8)]),
                             (45,58,20,11,.12,[(9,0),(8,8)]),(27,103,20,17,.16,[(9,0),(8,8)]),
                             (42,140,18,11,.19,[(12,0),(7,7)])]:
            bundle(t,u,n,l,st,b,axis=1,spacing=.38)
    else:
        for x,y,n,l,step,bend in [(5,9,12,24,.16,[(19,0),(10,10),(9,0)]),
                                  (9,24,19,26,.17,[(10,0),(10,-9),(13,0)]),(8,42,17,23,.13,[(21,0),(7,7),(16,0)]),
                                  (12,65,12,37,.19,[(10,0),(11,-11)]),(51,12,14,35,.19,[(12,12),(11,0),(8,-8)]),
                                  (61,36,17,30,.14,[(15,0),(11,11),(11,0)]),(65,62,15,34,.13,[(10,0),(12,12)]),
                                  (94,20,16,30,.15,[(13,0),(8,8),(11,0)]),(102,36,18,27,.14,[(8,0),(9,-9),(12,0)]),
                                  (101,65,18,27,.15,[(10,0),(8,-8),(11,0)]),(110,51,16,20,.17,[(10,0),(7,7),(10,0)]),
                                  (122,72,14,18,.16,[(9,0),(7,-7),(10,0)])]:
            bundle(x,y,n,l,step,bend,spacing=.37)
        for t,u,n,l,st,b in [(6,83,15,8,.07,[(8,0),(9,9),(3,0)]),(20,164,18,6,.13,[(12,0),(11,-11),(6,0)]),
                              (35,92,19,10,.12,[(10,0),(9,-9),(6,0)]),(36,97,14,8,.10,[(8,0),(8,8),(8,0)])]:
            bundle(t,u,n,l,st,b,axis=1,spacing=.33)
    for x,y,o,k in (FR_PASS if side==1 else BK_PASS):
        u,t = pt(x,y,side)
        for s in (-1,1):
            a = (u+s*.95*(not o),t+s*.95*o)
            d = randomizer.uniform(.6,2.8)*s
            c = (a[0]+d*(not o),a[1]+d*o)
            e = (c[0]+randomizer.choice((-1,1))*.68,c[1]-.64)
            rail([a,c,e],.14)
            if randomizer.randrange(3)!=0:
                dot(e,.34)
    for _ in range(130 if side==1 else 237):
        dot((randomizer.uniform(5,170),randomizer.uniform(4,80)),randomizer.uniform(.21,.38))
    # Matte solder-mask opening at the edge, while the contacts remain separate gold meshes.
    col = np.array(srgb('9E8860'),dtype=np.float32)
    y0,y1 = 0,round(16*7.08)
    x0,x1 = round(TAB0*16),round(TAB1*16)
    pix[y0:y1,x0:x1,:3] = col+grain[y0:y1,x0:x1,None]*1.35
    # Fill the broad copper-dense patches unique to the retention tab and the VGA ear.
    for x0,x1,y0,y1 in [(137.7,150.1,3.8,9.5),(1.0,15.0,3.15,9.5)]:
        xs,ys = slice(round(16*x0),round(16*x1)),slice(round(16*y0),round(16*y1))
        pix[ys,xs,:3] = np.array(srgb('163D2E'))+grain[ys,xs,None]
    name = 'Component' if side==1 else 'Solder'
    image = bpy.data.images.new(PFX+name+'_Authored_Mask',width=w,height=h,alpha=False)
    image.colorspace_settings.name = 'sRGB'
    image.pixels.foreach_set(pix.ravel())
    image.update()
    image.pack()
    return image


def annotations():
    for x,y,h,text,size,width,angle,material,align in [
        (693,270,.043,'DIAMOND',3.28,20.96,0,'LogoGreen','CENTER'),
        (692,291,.035,'M U L T I M E D I A',.75,20.30,0,'Silk','CENTER'),
        (459,281,.035,'©1997',2.60,9.85,0,'Silk','LEFT'),
        (647,317,.035,'Rev',1.72,3.98,0,'Silk','CENTER'),
        (691,324,.083,'G',2.45,2.22,0,'DarkInk','CENTER'),
        (1318,292,.035,'CE',4.12,6.3,0,'Silk','CENTER'),
        (713,647,.035,'BM BM-401 94V-0',1.16,15.8,0,'Silk','CENTER'),
        (798,687,.035,'MADE IN TAIWAN',1.27,15.2,0,'Silk','CENTER'),
        (822,645,.035,'0898',1.25,4.85,0,'Silk','CENTER'),
        (691,458,2.594,'S3',5.18,7.22,0,'GPUInk','CENTER'),
        (769,450,2.594,'ViRGE®/GX2',1.49,12.55,0,'GPUInk','CENTER'),
        (775,465,2.594,'On Board™',1.45,10.8,0,'GPUInk','CENTER'),
        (758,478,2.594,'N6P0GB',1.19,7.02,0,'GPUInk','CENTER'),
        (670,498,2.594,'86C357',1.63,7.75,0,'GPUInk','LEFT'),
        (669,517,2.594,'9743 C28635.00',1.40,16.3,0,'GPUInk','LEFT'),
        (668,535,2.594,'PHILIPPINES',1.36,12.4,0,'GPUInk','LEFT'),
    ]:
        MARKS.append((*pt(x,y),h,text,size,width,1,angle,material,align))
    for x,y,text in [(657,170,'U12'),(785,157,'P4'),(874,174,'U6'),(1025,126,'U8'),(1116,126,'U7'),
                      (999,714,'U10'),(1031,248,'U11'),(1261,688,'U2'),(1246,270,'U3'),
                      (745,607,'U9'),(533,619,'U14'),(377,335,'U13'),(829,248,'OSC1'),(481,505,'X2'),
                      (578,727,'C178'),(509,383,'RP10'),(549,383,'RP11'),(438,445,'RP9'),(888,386,'RP9'),
                      (872,531,'RP12'),(884,669,'RP6'),(975,474,'R84'),(977,489,'C116'),(903,418,'R118'),
                      (590,506,'C2'),(593,527,'C3'),(511,322,'R40'),(556,308,'FB7'),(516,322,'C114'),
                      (918,699,'C133'),(841,745,'C135'),(1080,719,'R42'),(1124,719,'R116'),
                      (1170,734,'C122'),(1210,730,'C25'),(1260,729,'C22')]:
        MARKS.append((*pt(x,y),.035,text,1.02,len(text)*.59,1,0,'Silk','CENTER'))

    b = B('Board_Silkscreen_Strokes')
    def stroke(coords,width,side=1,closed=False):
        height = .025 if side==1 else -TH-.025
        coords = [Vector(pt(x,y,side)) for x,y in coords]
        for a,c in zip(coords,coords[1:]+(coords[:1] if closed else [])):
            d = (c-a).normalized()
            k = Vector((d.y,-d.x))*width/2
            b.poly([(*p,height) for p in ((a+k,c+k,c-k,a-k) if side==1 else (a-k,c-k,c+k,a+k))],'HairSilk')
    for poly in [[(782,258),(867,258),(870,262),(870,341),(865,346),(782,346),(777,341),(777,263)],
                 [(434,520),(513,520),(516,524),(516,602),(510,612),(431,612),(428,607),(428,525)],
                 [(345,521),(407,521),(407,622),(345,622)],[(637,102),(953,106),(953,146),(637,143)],
                 [(1126,110),(1291,113),(1291,247),(1126,247)],[(226,634),(340,637),(341,725),(218,725)],
                 [(935,275),(1058,275),(1058,425),(936,425)],[(1133,275),(1249,275),(1249,427),(1133,427)],
                 [(951,524),(1057,524),(1057,670),(951,670)],[(1140,524),(1254,524),(1254,671),(1140,671)]]:
        stroke(poly,.15,closed=True)
    stroke([(158,68),(365,69),(365,156),(158,156)],.14,-1,True)
    for idx,(x,y) in enumerate([(616,149),(678,147),(732,147)]):
        stroke([(x+23*math.cos(a*math.tau/32),y+23*math.sin(a*math.tau/32)) for a in range(32)],.29,-1,True)
        MARKS.append((*pt(x,y,-1),-TH-.03,('QC','ICT','FT')[idx],1.84,4.24,-1,0,'Stamp','CENTER'))
    for x,y,text,sz,width in [(257,85,'Diamond Multimedia, Inc.',1.1,23.4),
            (286,105,'Tested To Comply',1.15,16.2),(283,123,'With FCC Standards',1.18,17.7),
            (263,141,'FOR HOME OR OFFICE USE',1.09,25.2),(189,113,'FCC',2.64,6.60),(1040,264,'0898',3.90,16.1)]:
        MARKS.append((*pt(x,y,-1),-TH-.038,text,sz,width,-1,0,'Stamp','CENTER'))
    for x,y,txt in [(651,311,'R79'),(725,312,'C4'),(893,326,'R81'),(845,507,'C23'),(1058,459,'R100'),
                    (1199,560,'C69'),(1138,436,'C183'),(952,88,'R106'),(1011,77,'C187'),(1046,78,'C189'),
                    (1057,111,'C188'),(1031,146,'C195'),(1030,217,'R115'),(673,633,'C96'),(721,696,'C127'),
                    (1193,705,'C138'),(507,403,'RP1'),(838,288,'R80'),(498,645,'C134'),(1181,667,'R85')]:
        MARKS.append((*pt(x,y,-1),-TH-.035,txt,1.0,len(txt)*.56,-1,0,'HairSilk','CENTER'))
    b.finish()

    b = B('Wordmark_Rev_G_and_Factory_Labels')
    u,t = pt(692,262)
    b.slab(octagon(u,t,22.55,5.60,.09),.010,.033,'Silk')
    u,t = pt(689,322)
    b.slab(octagon(u,t,6.15,5.40,.35),.010,.071,'Paper')
    u,t = pt(705,223,-1)
    b.slab(octagon(u,t,11.5,6.45,.80),-TH-.065,-TH-.01,'PaperWarm')
    MARKS.append((u,t,-TH-.076,'ASSEMBLED IN',1.3,10.12,-1,0,'DarkInk','CENTER'))
    u,t = pt(53,516,-1)
    u -= .64  # stay inside the PCB side edge after rectification
    b.slab(octagon(u,t,12.8,36.55,1.29),-TH-.090,-TH-.01,'PaperWarm')
    for y,txt,sz,width in [(-2.5,'S/N 1383200003076',1.07,23.4),(1.85,'P/N 23220001-406',1.20,23.65),
                           (4.62,'ST 3D 4000 AGP 4MB',.75,10.6)]:
        MARKS.append((u-y,t+(10.32 if y>4 else 0),-TH-.10,txt,sz,width,-1,90,'DarkInk','CENTER'))
    for k,q in enumerate((-4.3,-.36)):
        y = t-10.8-k*3.0
        rnd = random.Random(91+k)
        for i in range(64):
            r = rnd.choice((.105,.144,.175,.28))
            b.box(u-q-.75,u-q+.75,y,y+r,-TH-.101,-TH-.092,'DarkInk')
            y += r+rnd.choice((.13,.17,.23))
    b.finish()


def text_meshes():
    fontroot = Path('/System/Library/Fonts/Supplemental')
    fonts = {}
    for role,n in [('strong','Arial Bold.ttf'),('mono','Courier New Bold.ttf'),('normal','Arial.ttf')]:
        if (fontroot/n).is_file():
            fonts[role] = bpy.data.fonts.load(str(fontroot/n))
    bins = {k:B(k) for k in ('Component_Print','Solder_Print','Package_Identification')}
    for u,t,h,txt,height,width,side,angle,m,align in MARKS:
        c = bpy.data.curves.new('Mark','FONT')
        c.body,c.size,c.resolution_u = txt,1,6
        font = fonts.get('mono' if m=='ChipInk' else 'strong' if m in ('LogoGreen','GPUInk','Stamp') else 'normal')
        if font:
            c.font = font
        o = bpy.data.objects.new('Mark',c)
        bpy.context.scene.collection.objects.link(o)
        graph = bpy.context.evaluated_depsgraph_get()
        temp = o.evaluated_get(graph).to_mesh()
        if len(temp.vertices):
            xs = [v.co.x for v in temp.vertices]
            ys = [v.co.y for v in temp.vertices]
            x0 = min(xs) if align=='LEFT' else (min(xs)+max(xs))/2
            y0 = (min(ys)+max(ys))/2
            fx,fy = width/max(.0001,max(xs)-min(xs)),height/max(.0001,max(ys)-min(ys))
            a = math.radians(angle)
            ca,sa = math.cos(a),math.sin(a)
            b = bins['Solder_Print' if side<0 else ('Package_Identification' if h>.1 else 'Component_Print')]
            vs = []
            for v in temp.vertices:
                x,y = (v.co.x-x0)*fx,(v.co.y-y0)*fy
                vs.append(b.bm.verts.new(V(u+side*(ca*x-sa*y),t-(sa*x+ca*y),h)))
            for p in temp.polygons:
                b.face([vs[i] for i in p.vertices],m)
        o.evaluated_get(graph).to_mesh_clear()
        bpy.data.objects.remove(o,do_unlink=True)
        bpy.data.curves.remove(c)
    for b in bins.values():
        b.finish()


def setup():
    global CARD, ANCHOR, SCENE
    bpy.ops.wm.read_factory_settings(use_empty=True)
    SCENE = bpy.context.scene
    SCENE.name = 'Diamond Stealth 3D 4000 AGP | Rev G'
    SCENE.unit_settings.system = 'METRIC'
    SCENE.unit_settings.length_unit = 'MILLIMETERS'
    CARD = bpy.data.collections.new(PFX+'Card')
    SCENE.collection.children.link(CARD)
    ANCHOR = bpy.data.objects.new(PFX+'Root',None)
    ANCHOR.empty_display_type = 'ARROWS'
    ANCHOR.empty_display_size = .014
    CARD.objects.link(ANCHOR)
    ANCHOR['Identity'] = 'Diamond Stealth 3D 4000 AGP / Rev G / 23220001-406'
    ANCHOR['Mount'] = 'At y=0 bracket inner face, z=0 contact edge, x=0 PCB mid-plane; -X component'
    ANCHOR['Memory'] = '4 MB SGRAM; 4 x Samsung SEC'
    ANCHOR['Video out'] = 'Single VGA DE-15; no TV-out'
    mat('MaskFront','20583A',rough=.52,image=trace_texture(1))
    mat('MaskBack','235C3F',rough=.48,image=trace_texture(-1))
    for n,c,me,r in [
        ('FR4','B2A874',0,.64),('HoleWall','978957',.51,.48),('Gold','DDB361',.82,.30),
        ('GoldPaint','D8B977',.38,.48),('Carrier','1B4635',0,.48),('Mold','242625',0,.58),
        ('MoldDimple','191C1A',0,.58),('Socket','1B1C1B',0,.47),('Tin','CAC3B0',.78,.39),
        ('Solder','B9B9AD',.71,.34),('Pad','A8A388',.53,.43),('DarkPad','302519',.27,.56),
        ('Crystal','CBC2AF',.84,.27),('HeaderPin','B5A476',.76,.42),('Ceramic','98816A',0,.52),
        ('Resistor','2B2E2C',0,.49),('Tantalum','CC9034',0,.52),('TantStripe','D7B36D',0,.52),
        ('Ferrite','2C3844',0,.53),('VgaBlue','264A86',0,.36),('Zinc','C5C6C2',.87,.29),
        ('Steel','C5C8C7',.90,.27),('SteelEdge','ADB0B0',.83,.40),('DarkSocket','111C32',0,.58),
        ('PinBrass','BAA47B',.78,.39),('Silk','D4D9C4',0,.77),('HairSilk','AAB79C',0,.72),
        ('Stamp','B5C5AA',0,.77),('LogoGreen','214737',0,.62),('Paper','DCE0D3',0,.74),
        ('PaperWarm','DCD8C9',0,.76),('DarkInk','41443F',0,.74),('ChipInk','92958A',0,.72),
        ('GPUInk','B2B7AD',0,.67)]:
        mat(n,c,me,r)


def dims(objects):
    xyz = [v.co for o in objects if o.type=='MESH' for v in o.data.vertices]
    return tuple(round((max(v[i] for v in xyz)-min(v[i] for v in xyz))/MM,3) for i in range(3))


def export():
    dest = ROOT/'pc-gpu-ds3d4k.glb'
    ANCHOR.parent = None
    ANCHOR.matrix_world = Matrix.Identity(4)
    for ob in bpy.context.view_layer.objects:
        ob.select_set(ob in CARD.objects.values())
    bpy.context.view_layer.objects.active = ANCHOR
    bpy.ops.export_scene.gltf(filepath=str(dest),export_format='GLB',use_selection=True,export_apply=True,
        export_yup=True,export_texcoords=True,export_normals=True,export_materials='EXPORT',
        export_image_format='WEBP',export_image_quality=88,export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,export_cameras=False,export_lights=False,export_animations=False)
    with dest.open('rb') as f:
        magic,version,size,jslen,kind = struct.unpack('<4sIIII',f.read(20))
        assert magic==b'glTF' and version==2 and size==dest.stat().st_size and kind==0x4e4f534a
        payload = json.loads(f.read(jslen))
    assert ANCHOR.name in [payload['nodes'][i]['name'] for i in payload['scenes'][0]['nodes']]
    assert len(payload['nodes'])==len(CARD.objects)
    assert {'KHR_draco_mesh_compression','EXT_texture_webp'} <= set(payload['extensionsUsed'])
    print('GLB verified:',dest.stat().st_size,'bytes,',len(payload['nodes']),'nodes',flush=True)


VIEWS = [
    ('front',(-1,0,0),(-.003,-.084,.045),.204,(1800,1170)),
    ('back',(1,0,0),(-.003,-.084,.045),.204,(1800,1170)),
    ('three-quarter-component',(-.94,.43,.37),(-.001,-.080,.042),.202,(1800,1260)),
    ('three-quarter-solder',(.98,.35,.32),(-.002,-.082,.043),.194,(1800,1260)),
    ('edge-on',(-.075,0,1),(-.003,-.082,.046),.208,(1800,630)),
    ('bracket-closeup',(-.78,.77,.25),(-.003,-.016,.042),.134,(1160,1530)),
    ('vga-closeup',(-.18,1,.12),(-.004,.001,.0175),.048,(1420,1100)),
]


def rig():
    global CAM
    studio = bpy.data.collections.new('Studio | render only')
    SCENE.collection.children.link(studio)
    camera = bpy.data.cameras.new('Orthographic product camera')
    CAM = bpy.data.objects.new(camera.name,camera)
    studio.objects.link(CAM)
    SCENE.camera = CAM
    camera.type = 'ORTHO'
    camera.clip_start = .0005
    camera.clip_end = 5

    def aim(o,target):
        o.rotation_euler = (Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()

    for name,pos,target,power,size,size_y in [
            ('01 Large key',(-.21,-.107,.265),(0,-.095,.045),9,.25,.19),
            ('02 Back softbox',(.20,-.15,.165),(0,-.10,.042),8,.23,.16),
            ('03 Rear strip',(-.055,.16,.135),(0,-.02,.053),6,.17,.09),
            ('04 Low fill',(-.15,-.045,-.105),(0,-.07,.031),2.1,.24,.15),
            ('05 Overhead strip',(.01,-.17,.21),(0,-.09,.043),3,.24,.075),
            ('06 Reverse bounce',(.16,-.058,-.085),(0,-.09,.048),1.75,.23,.17)]:
        d = bpy.data.lights.new(name,'AREA')
        d.shape = 'RECTANGLE'
        d.energy,d.size,d.size_y = .24*power,size,size_y
        o = bpy.data.objects.new(name,d)
        studio.objects.link(o)
        o.location = pos
        aim(o,target)
    world = bpy.data.worlds.new('Neutral studio with separate camera backdrop')
    world.use_nodes = True
    n = world.node_tree.nodes
    l = world.node_tree.links
    out = n.get('World Output')
    env = n.get('Background')
    env.inputs[0].default_value = (.40,.42,.45,1)
    env.inputs[1].default_value = .27
    bg = n.new('ShaderNodeBackground')
    bg.inputs[0].default_value = (.227,.234,.243,1)
    ray = n.new('ShaderNodeLightPath')
    mix = n.new('ShaderNodeMixShader')
    l.new(ray.outputs['Is Camera Ray'],mix.inputs[0])
    l.new(env.outputs[0],mix.inputs[1])
    l.new(bg.outputs[0],mix.inputs[2])
    l.new(mix.outputs[0],out.inputs['Surface'])
    SCENE.world = world
    SCENE.render.engine = 'CYCLES'
    SCENE.cycles.samples = 28
    SCENE.cycles.use_denoising = True
    SCENE.cycles.adaptive_threshold = .055
    SCENE.cycles.max_bounces = 5
    SCENE.view_settings.view_transform = 'AgX'
    SCENE.view_settings.look = 'AgX - Medium High Contrast'
    SCENE.render.image_settings.file_format = 'PNG'
    SCENE.render.resolution_percentage = 100


def frame(spec):
    name,direction,center,scale,res = spec
    CAM.location = Vector(center)+.45*Vector(direction).normalized()
    orient = (Vector(center)-CAM.location).to_track_quat('-Z','Y')
    CAM.rotation_euler = orient.to_euler()
    CAM.data.ortho_scale = scale
    SCENE.render.resolution_x,SCENE.render.resolution_y = res
    SCENE.render.filepath = '//model/final/'+name+'.png'
    return orient


def main():
    setup()
    board = pcb()
    fingers()
    components()
    passives()
    empty_sites()
    vga()
    bracket()
    rear_solder()
    annotations()
    text_meshes()
    pieces = [o for o in CARD.objects if o.type=='MESH']
    xyz = dims(pieces)
    print('BOARD (X thickness, Y length, Z height):',dims([board]),flush=True)
    triangles = 0
    for ob in pieces:
        assert ob.name.startswith(PFX) and ob.parent==ANCHOR
        assert not ob.data.validate(verbose=True),ob.name
        ob.data.calc_loop_triangles()
        triangles += len(ob.data.loop_triangles)
    assert 170<xyz[1]<182 and 118<xyz[2]<123 and xyz[0]<20.9,xyz
    print('CARD:',len(CARD.objects),'objects incl. root;',triangles,'triangles; X,Y,Z mm',xyz,flush=True)
    export()
    rig()
    orient = frame(VIEWS[2])
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space = area.spaces.active
                space.region_3d.view_rotation = orient
                space.region_3d.view_location = Vector(VIEWS[2][2])
                space.region_3d.view_distance = .222
                space.region_3d.view_perspective = 'ORTHO'
                space.shading.color_type = 'MATERIAL'
                space.clip_start = .001
                space.overlay.show_extras = False
                space.overlay.show_floor = False
                space.overlay.show_axis_x = space.overlay.show_axis_y = False
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/(SLUG+'.blend')),relative_remap=True)
    (ROOT/'model'/'final').mkdir(parents=True,exist_ok=True)
    for spec in VIEWS:
        frame(spec)
        bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    main()
