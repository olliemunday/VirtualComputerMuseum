"""Finished procedural model: Diamond Stealth64 Video 2001 PCI, 2 MB.

Run with Blender 5.x:
  blender --background --factory-startup --python scripts/build.py

Frame: metres in the scene, but helpers accept millimetres.  The root origin is
the inner face of the PCI bracket, at the PCB mid-plane and the bottom of the
edge-finger tab.  Components face -X (away from the CPU), +Y is toward the
bracket, and +Z is up from the fingers. Helpers take componentward x, inward
distance u from the bracket, and height z, so world = (-x,-u,z) in mm.
"""
import bpy, bmesh, math, os
from mathutils import Vector, Matrix
from mathutils.geometry import delaunay_2d_cdt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BLEND = os.path.join(ROOT, 'diamond-stealth64-video-2001.blend')
GLB = os.path.join(ROOT, 'pc-gpu-stealth64-video-2001.glb')
FINAL = os.path.join(ROOT, 'model', 'final')
PFX = 'DS64_'
MM = 0.001
L = 135.0                 # estimated from vgamuseum-front.jpg finger pitch
H = 97.0                  # estimated from vgamuseum-front.jpg finger pitch
TH = 1.57                 # PCI 2.1 nominal 0.062 in
BR_T = 0.86               # PCI 2.1 figure 5-12 estimate
GAP = 1.02
A = 106.25 - BR_T         # key datum measured from outside the bracket
RECESS = 8.35
F = TH / 2

MATS = {}
ROOT_OB = None
CARD = None
TEXTS = []


def srgb(hexcol):
    h = hexcol.lstrip('#')
    def f(v):
        v /= 255.0
        return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
    return tuple(f(int(h[i:i+2], 16)) for i in (0, 2, 4))


def material(name, color, metallic=0.0, rough=.45):
    m = bpy.data.materials.new(PFX + name)
    m.diffuse_color = (*srgb(color), 1)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*srgb(color), 1)
    p.inputs['Metallic'].default_value = metallic
    p.inputs['Roughness'].default_value = rough
    MATS[name] = m
    return m


def V(x, u, z):
    return Vector((-x * MM, -u * MM, z * MM))


class B:
    def __init__(self, name):
        self.name = PFX + name
        self.bm = bmesh.new()
        self.mats = []

    def mi(self, name):
        m = MATS[name]
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def box(self, x0, x1, u0, u1, z0, z1, mat, top=None):
        vs = [self.bm.verts.new(V(*p)) for p in (
            (x0,u0,z0),(x1,u0,z0),(x1,u1,z0),(x0,u1,z0),
            (x0,u0,z1),(x1,u0,z1),(x1,u1,z1),(x0,u1,z1))]
        i = self.mi(mat)
        for q in ((0,1,2,3),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
            self.bm.faces.new([vs[k] for k in q]).material_index = i
        self.bm.faces.new([vs[k] for k in (4,5,6,7)]).material_index = self.mi(top or mat)

    def cyl_x(self, x0, x1, u, z, r, mat, n=16):
        lo = [self.bm.verts.new(V(x0, u+r*math.cos(2*math.pi*k/n), z+r*math.sin(2*math.pi*k/n))) for k in range(n)]
        hi = [self.bm.verts.new(V(x1, u+r*math.cos(2*math.pi*k/n), z+r*math.sin(2*math.pi*k/n))) for k in range(n)]
        i = self.mi(mat)
        for k in range(n):
            self.bm.faces.new([lo[k],lo[(k+1)%n],hi[(k+1)%n],hi[k]]).material_index = i
        self.bm.faces.new(list(reversed(lo))).material_index = i
        self.bm.faces.new(hi).material_index = i

    def cyl_u(self, x, u0, u1, z, r, mat, n=16):
        lo = [self.bm.verts.new(V(x+r*math.cos(2*math.pi*k/n), u0, z+r*math.sin(2*math.pi*k/n))) for k in range(n)]
        hi = [self.bm.verts.new(V(x+r*math.cos(2*math.pi*k/n), u1, z+r*math.sin(2*math.pi*k/n))) for k in range(n)]
        i = self.mi(mat)
        for k in range(n):
            self.bm.faces.new([lo[k],hi[k],hi[(k+1)%n],lo[(k+1)%n]]).material_index = i
        self.bm.faces.new(list(reversed(lo))).material_index = i
        self.bm.faces.new(hi).material_index = i

    def cyl_z(self, x, u, z0, z1, r, mat, n=16):
        lo = [self.bm.verts.new(V(x+r*math.cos(2*math.pi*k/n), u+r*math.sin(2*math.pi*k/n), z0)) for k in range(n)]
        hi = [self.bm.verts.new(V(x+r*math.cos(2*math.pi*k/n), u+r*math.sin(2*math.pi*k/n), z1)) for k in range(n)]
        i = self.mi(mat)
        for k in range(n):
            self.bm.faces.new([lo[k],lo[(k+1)%n],hi[(k+1)%n],hi[k]]).material_index = i
        self.bm.faces.new(list(reversed(lo))).material_index = i
        self.bm.faces.new(hi).material_index = i

    def bead(self, x, u, z, r, h, mat):
        # Low-poly dipped tantalum capacitor, with its base on the component face.
        rings = 5; n = 12; i = self.mi(mat); prev = None
        for j in range(rings + 1):
            ph = math.pi/2 * j/rings
            rr, zz = r*math.cos(ph), z + .45 + (h-.45)*math.sin(ph)
            ring = [self.bm.verts.new(V(x+rr*math.cos(2*math.pi*k/n), u+rr*.72*math.sin(2*math.pi*k/n), zz)) for k in range(n)] if j < rings else [self.bm.verts.new(V(x,u,z+h))]
            if prev is None:
                self.bm.faces.new(list(reversed(ring))).material_index = i
            elif len(ring) == 1:
                for k in range(n): self.bm.faces.new([prev[k],prev[(k+1)%n],ring[0]]).material_index = i
            else:
                for k in range(n): self.bm.faces.new([prev[k],prev[(k+1)%n],ring[(k+1)%n],ring[k]]).material_index = i
            prev = ring

    def plate(self, loops, project, lo, hi, mat, edges=None):
        """Extrude planar contours with real apertures, in any of the three planes."""
        co, faces = [], []
        for lp in loops:
            faces.append(list(range(len(co), len(co)+len(lp))))
            co.extend(Vector(p) for p in lp)
        vo, _, fo, ov, _, _ = delaunay_2d_cdt(co, [], faces, 2, 1e-6)
        vi = {s:i for i, src in enumerate(ov) for s in src}
        a, b = [[self.bm.verts.new(project(d,*v)) for v in vo] for d in (lo,hi)]
        i = self.mi(mat)
        j = self.mi(edges or mat)
        for f in fo:
            self.bm.faces.new([a[k] for k in f]).material_index = i
            self.bm.faces.new([b[k] for k in reversed(f)]).material_index = i
        for lp in faces:
            for k, l in zip(lp,lp[1:]+lp[:1]):
                s,t = vi[k],vi[l]
                if s != t: self.bm.faces.new([a[s],a[t],b[t],b[s]]).material_index = j

    def ribbon(self, x, points, width, mat, outward=1):
        # Connected 45-degree bus routing. Miter the elbows to avoid overdraw.
        pts = [Vector(p) for p in points]
        vec = [(q-p).normalized() for p,q in zip(pts,pts[1:])]
        normals = [Vector((-v.y,v.x)) for v in vec]
        offs = [normals[0]] + [(a+b)/max(.30,1+a.dot(b)) for a,b in zip(normals,normals[1:])] + [normals[-1]]
        l,r = [[self.bm.verts.new(V(x,*(p+s*width/2*n))) for p,n in zip(pts,offs)] for s in (-1,1)]
        for k in range(len(pts)-1):
            verts=[l[k],l[k+1],r[k+1],r[k]]
            self.bm.faces.new(verts if outward==1 else verts[::-1]).material_index = self.mi(mat)

    def tube_u(self, u0,u1,x,z,r,ri,mat,n=24):
        self.plate([circle2(x,z,r,n),circle2(x,z,ri,n)],lambda u,x,z:V(x,u,z),u0,u1,mat)

    def finish(self):
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts, dist=1e-7)
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me); self.bm.free()
        for m in self.mats: me.materials.append(m)
        ob = bpy.data.objects.new(self.name, me); CARD.objects.link(ob); ob.parent = ROOT_OB
        return ob


def circle2(u, z, r, n=24):
    return [(u+r*math.cos(2*math.pi*k/n), z+r*math.sin(2*math.pi*k/n)) for k in range(n)]


def outline():
    c = .381
    p = [(GAP,0),(16,0),(16,RECESS-.65),(16.65,RECESS),(A-64.35,RECESS),
         (A-63.7,RECESS-.65),(A-63.7,c),(A-63.7+c,0),(A-.94-c,0),(A-.94,c)]
    p += [(A+.94*math.cos(math.pi-k*math.pi/10), RECESS+.94*math.sin(k*math.pi/10)) for k in range(11)]
    p += [(A+.94,c),(A+.94+c,0),(A+15.44-c,0),(A+15.44,c),(A+15.44,RECESS-.5),
          (A+15.94,RECESS),(GAP+L-.35,RECESS),(GAP+L,RECESS+.35),(GAP+L,H-.35),
          (GAP+L-.35,H),(GAP+.35,H),(GAP,H-.35)]
    return p


def build_pcb():
    outer = outline()
    holes = [circle2(*p) for p in ((4.9,92.6,1.59),(131.6,93.1,1.59),(5.0,4.8,1.59),
             (71.7,92.7,.62),(90.0,92.7,.62),(71.7,61.4,.62),(90.0,61.4,.62))]
    loops = [outer] + holes
    co=[]; faces=[]; n=0
    for lp in loops:
        co += [Vector(p) for p in lp]; faces.append(list(range(n,n+len(lp)))); n += len(lp)
    vo, _, fo, ov, _, _ = delaunay_2d_cdt(co, [], faces, 2, 1e-6)
    remap={}
    for i,src in enumerate(ov):
        for s in src: remap[s]=i
    b=B('PCB'); bm=b.bm
    front=[bm.verts.new(V(TH/2,p.x,p.y)) for p in vo]
    back=[bm.verts.new(V(-TH/2,p.x,p.y)) for p in vo]
    it,ib,ie,ih=b.mi('PCB_Green'),b.mi('PCB_Back'),b.mi('PCB_Edge'),b.mi('Tin')
    for f in fo:
        bm.faces.new([front[k] for k in f]).material_index=it
        bm.faces.new([back[k] for k in reversed(f)]).material_index=ib
    for li,lp in enumerate(faces):
        for k in range(len(lp)):
            a,c=remap[lp[k]],remap[lp[(k+1)%len(lp)]]
            if a != c: bm.faces.new([front[a],front[c],back[c],back[a]]).material_index = ie if li==0 else ih
    return b.finish()


def build_fingers():
    b=B('PCI_Fingers')
    for side, present in ((1,B_PINS),(-1,A_PINS)):
        for n in BANK_PINS:
            u = pin_u(n)
            cap = .22 if n in (12,13,52,53) else 0
            poly = [(u-.4635,1.05+cap),(u-.32,.78+cap),(u+.32,.78+cap),
                    (u+.4635,1.05+cap),(u+.4635,RECESS-.35),(u+.30,RECESS-.19),
                    (u-.30,RECESS-.19),(u-.4635,RECESS-.35)]
            b.plate([poly],V,side*(F+.008),side*(F+.026),'Gold' if n in present else 'ContactDark')
    return b.finish()


BANK_PINS = list(range(1,50)) + list(range(52,63))
B_PINS = {3,4,5,6,11,12,13,*range(15,25),*range(26,31),*range(32,36),37,38,*range(43,50),
          52,53,55,56,57,58,59,61,62}
A_PINS = {1,3,4,5,6,8,10,12,13,*range(15,19),20,*range(22,27),*range(28,33),
          *range(34,39),42,43,44,46,47,48,49,52,54,55,56,57,58,59,61,62}


def pin_u(n):
    return A - 62.87 + (n-1)*1.27


def P(px,py):
    """Exact -003 face photo, normalized to the chosen outline; not metrology."""
    return GAP + (px-210)*L/1375, H-(py-99)*H/998


GPU = P(918,754)
RAM = [(P(px,298)[0], P(px,298)[1], sock) for px,sock in ((928,True),(1112,True),(1293,False),(1473,False))]
BIOS = P(1371,718)
HEAD = [('J13_Feature_LPB',*P(329,148),17,{(13,1)}),
        ('J7_MPEG',*P(383,260),17,set()),('J18_Aux',*P(388,937),10,set())]


def gull(b, u,z, du,dz, h=2.2, reach=1.30, width=.20):
    def v(a,b,x): return V(F+x,u+du*a-dz*b,z+dz*a+du*b)
    # Bent lead cross-section, terminating in a flat foot soldered to its pad.
    lp=[(-.10,h+.08),(.40,h+.08),(.62,h-.13),(reach-.34,.21),(reach,.19),
        (reach,.04),(reach-.42,.04),(.48,h-.24),(.35,h-.08),(-.10,h-.08)]
    a,c=[[b.bm.verts.new(v(r,s,x)) for r,x in lp] for s in (-width/2,width/2)]
    i=b.mi('Tin')
    for k in range(len(a)):
        j=(k+1)%len(a); b.bm.faces.new([a[k],a[j],c[j],c[k]]).material_index=i
    b.bm.faces.new(a).material_index=i; b.bm.faces.new(c[::-1]).material_index=i


def build_ics():
    u,z=GPU
    b=B('U1_Trio64Vplus')
    b.box(F+.40,F+3.80,u-14,u+14,z-14,z+14,'ChipBlack')
    for k in range(52):
        q=(k-25.5)*.50
        for s in (-1,1):
            gull(b,u+q,z+s*14,0,s); gull(b,u+s*14,z+q,s,0)
    for du,dz,r in ((-11,-9,1.25),(9,8.5,1.12),(-12.4,-12.2,.4)):
        b.cyl_x(F+3.79,F+3.806,u+du,z+dz,r,'MoldMark')
    b.finish()

    for i,(u,z,sock) in enumerate(RAM):
        b=B(('U9','U11','U8','U10')[i]+('_Socketed_SOJ40' if sock else '_Soldered_SOJ40'))
        base=2.85 if sock else .30
        if sock:
            for s in (-1,1):
                b.box(F,F+4.05,u+s*7.0-1.15,u+s*7.0+1.15,z-17.3,z+17.3,'SOJSocket')
                b.box(F,F+3.9,u-5.84,u+5.84,z+s*16.15-1.1,z+s*16.15+1.1,'SOJSocket')
                b.box(F+.25,F+1.65,u-5.85,u+5.85,z-14.9,z+14.9,'SOJSocket')
        b.box(F+base,F+base+2.8,u-5.15,u+5.15,z-13.95,z+13.95,'ChipBlack')
        b.cyl_x(F+base+2.795,F+base+2.810,u+2.9,z-11.9,.74,'MoldMark',12)
        for k in range(20):
            zz=z+(k-9.5)*1.27
            for s in (-1,1):
                a,c=sorted((u+s*4.95,u+s*(6.38 if sock else 5.95)))
                b.box(F+base-.2,F+base+1.05,a,c,zz-.22,zz+.22,'Tin')
                a,c=sorted((u+s*5.48,u+s*5.95))
                if not sock: b.box(F+.012,F+base,a,c,zz-.23,zz+.23,'Tin')
        b.finish()
        add_text('SEC',u-1.4,z,1.7,F+base+2.815,'ChipPrint',f'DRAM_SEC_{i}',angle=90)
        add_text('KM416C254BJ-5',u+1.2,z,1.34,F+base+2.815,'ChipPrint',f'DRAM_Part_{i}',angle=90)

    u,z=BIOS
    b=B('U2_DIP28_BIOS_V106')
    b.box(F+.06,F+1.95,u-8.2,u+8.2,z-20.1,z+20.1,'Socket')
    b.box(F+1.94,F+5.35,u-7.0,u+7.0,z-19.1,z+19.1,'ROM')
    for k in range(14):
        zz=z+(k-6.5)*2.54
        for s in (-1,1):
            a,c=sorted((u+s*6.9,u+s*8.35))
            b.box(F+1.84,F+3.25,a,c,zz-.29,zz+.29,'Tin')
    b.plate([roundrect(u,z,10.9,27.7,1.6)],V,F+5.35,F+5.407,'Turquoise')
    b.plate([roundrect(u-2.65,z-6.2,3.6,11.8,.65)],V,F+5.409,F+5.432,'Paper')
    b.finish()
    add_text('Stealth64 Video',u+2.7,z+.15,2.25,F+5.428,'Paper','ROM_Label',angle=-90)
    add_text('2001 Series',u+.43,z+3.75,1.64,F+5.428,'Paper','ROM_Series',angle=-90)
    add_text('DIAMOND',u-3.0,z+7.0,1.18,F+5.428,'Paper','ROM_Diamond',angle=-90)
    add_text('V1.06',u-2.65,z-6.2,1.94,F+5.446,'ROM','ROM_Version',angle=-90)


def roundrect(u,z,w,h,r):
    return [(u+su*(w/2-r)+r*math.cos(math.radians(a+k*22.5)),
             z+sz*(h/2-r)+r*math.sin(math.radians(a+k*22.5)))
            for su,sz,a in ((1,1,0),(-1,1,90),(-1,-1,180),(1,-1,270)) for k in range(5)]


def header_pins(u,z,n,missing):
    for k in range(n):
        for j in range(2):
            if (k,j) not in missing: yield u+2.54*k,z+(j-.5)*2.54


def build_misc():
    for name,u,z,n,missing in HEAD:
        b=B(name)
        b.box(F,F+2.38,u-1.32,u+(n-1)*2.54+1.32,z-2.55,z+2.55,'Socket')
        for a,c in header_pins(u,z,n,missing):
            b.box(F+2.30,F+2.86,a-.68,a+.68,c-.68,c+.68,'Socket')
            b.box(F+2.85,F+(7.75 if n==17 else 6.0),a-.30,a+.30,c-.30,c+.30,'PinGold')
        b.finish()

    b=B('Discrete_Components')
    u,z=P(727,510)
    lp=roundrect(u,z,11.5,4.65,2.26)
    b.plate([lp],V,F+.05,F+.55,'Tin')
    b.plate([roundrect(u,z,10.95,4.15,2.0)],V,F+.48,F+3.35,'Crystal')
    add_text('14.31818',u,z,1.23,F+3.366,'MoldMark','Y1_Marking')
    for px,py in ((1253,120),(791,324),(497,546),(499,590),(1112,534),(1484,572)):
        u,z=P(px,py)
        b.cyl_x(F,F+.46,u,z,2.14,'Socket')
        b.cyl_x(F+.45,F+4.6,u,z,1.95,'CapSleeve')
        b.cyl_x(F+4.59,F+4.70,u,z,1.78,'Crystal')
        for d in (-.44,.44): b.box(F+4.7,F+4.709,u-.9,u+.9,z+d-.11,z+d+.11,'MoldMark')
    for px,py in ((488,515),(482,634)):
        u,z=P(px,py)
        b.cyl_u(F+1.18,u-4.6,u+4.6,z,.23,'Tin',10)
        b.cyl_u(F+1.25,u-3.02,u+3.02,z,1.22,'Ferrite',16)
    for px,py in ((394,510),(394,581),(394,653)):
        u,z=P(px,py)
        b.box(F+.055,F+1.85,u-1.54,u+1.54,z-2.02,z+2.02,'Ferrite')
        for s in (-1,1): b.box(F+.02,F+.28,u-1.9,u+1.9,z+s*2.03-.38,z+s*2.03+.38,'Tin')

    # Hand-picked footprints on the -003 face. R/C/tantalum package categories, not a netlist.
    parts=[(px,340,'v','C' if i in (0,3) else 'R') for i,px in enumerate((240,267,293,319,346,373,399))]
    parts += [(px,py,o,m) for px,py,o,m in (
        (947,112,'h','C'),(1153,112,'h','C'),(1308,147,'h','C'),(1542,173,'v','C'),
        (1382,306,'v','R'),(1384,344,'v','C'),(1386,382,'v','R'),(1374,458,'h','C'),
        (1515,469,'v','C'),(1343,477,'v','R'),(734,334,'v','R'),(758,334,'v','R'),
        (724,457,'h','R'),(824,438,'v','R'),(652,511,'v','C'),(608,518,'v','T'),
        (565,527,'v','R'),(642,559,'v','C'),(676,560,'v','C'),(612,600,'v','T'),
        (557,588,'h','C'),(581,604,'v','R'),(647,606,'v','C'),(673,620,'v','C'),
        (699,626,'v','C'),(725,627,'v','C'),(555,675,'v','C'),(583,676,'v','R'),
        (661,685,'h','C'),(707,671,'v','C'),(578,730,'v','R'),(609,730,'v','R'),
        (687,730,'v','R'),(713,733,'v','C'),(444,764,'h','R'),(445,790,'h','R'),
        (694,778,'h','C'),(698,804,'h','C'),(584,829,'h','C'),(586,854,'h','R'),
        (418,856,'v','C'),(329,882,'v','R'),(352,882,'v','R'),(719,962,'v','R'),
        (811,951,'h','C'),(859,951,'h','C'),(954,953,'h','C'),(1000,956,'h','C'),
        (1065,966,'h','R'),(1109,966,'h','C'),(1137,966,'h','C'),(875,539,'v','C'),
        (898,531,'v','C'),(949,503,'v','C'),(1139,532,'v','R'),(1164,534,'v','R'),
        (1127,623,'h','C'),(1125,646,'h','C'),(1123,733,'v','C'),(1145,722,'v','C'),
        (1196,730,'h','R'),(1121,842,'h','C'),(1160,866,'h','C'),(1148,906,'h','R'),
        (1206,906,'h','R'))]
    for px,py,orient,kind in parts:
        u,z=P(px,py); l,w,h={'C':(2.6,1.25,.76),'R':(2.3,1.14,.57),'T':(5.8,3.25,1.75)}[kind]
        a,c=(l,w) if orient=='h' else (w,l)
        b.box(F+.005,F+.09,u-a/2-.28,u+a/2+.28,z-c/2-.21,z+c/2+.21,'SolderPad')
        b.box(F+.09,F+h,u-a/2,u+a/2,z-c/2,z+c/2,{'C':'Ceramic','R':'Ferrite','T':'Tantalum'}[kind])
        for s in (-1,1):
            if orient=='h': b.box(F+.09,F+h+.012,u+s*a/2-.23,u+s*a/2+.12,z-c/2,z+c/2,'Tin')
            else: b.box(F+.09,F+h+.012,u-a/2,u+a/2,z+s*c/2-.23,z+s*c/2+.12,'Tin')
    u,z=P(486,854)
    b.box(F+.18,F+1.87,u-4.9,u+4.9,z-1.67,z+1.67,'ChipBlack')
    for k in range(8):
        for s in (-1,1): gull(b,u+(k-3.5)*1.27,z+s*1.67,0,s,.98,.94,.35)
    add_text('CD4052BCM',u,z,.94,F+1.884,'ChipPrint','U7_Marking')
    for px,py in ((724,385),(724,423),(982,499),(1201,697),(1202,766),(1204,801),(1084,923),(694,886)):
        u,z=P(px,py)
        b.box(F+.055,F+.76,u-1.07,u+1.07,z-1.55,z+1.55,'Ferrite')
        for k in range(4):
            for s in (-1,1): b.box(F+.02,F+.45,u+s*1.2-.35,u+s*1.2+.35,z+(k-1.5)*.76-.16,z+(k-1.5)*.76+.16,'Tin')
    b.finish()


def build_vga_bracket():
    cx,vz,jz=6.35,53.0,27.8
    by_u=lambda u,x,z: V(x,u,z)
    x0,x1=cx-9.21,cx+9.21
    top=100.33; bot=top-120.02
    def d_shape(long,short,w,r):
        # section in bracket plane; broad side points toward components
        return [(cx+dx,vz+dz) for dx,dz in ((w/2,long/2-r),(w/2-r,long/2),
            (-w/2+r,short/2),(-w/2,short/2-r),(-w/2,-short/2+r),
            (-w/2+r,-short/2),(w/2-r,-long/2),(w/2,-long/2+r))]

    b=B('Steel_PCI_Bracket')
    plate=[(x0,top-BR_T),(x1,top-BR_T),(x1,bot+9),(cx+5.25,bot+5.6),
           (cx+5.25,bot+1.08),(cx+4.45,bot),(cx-4.45,bot),(cx-5.25,bot+1.08),
           (cx-5.25,bot+5.6),(x0,bot+9)]
    b.plate([plate,d_shape(17.55,15.25,10.05,1.03),circle2(cx,jz,3.12),circle2(cx,bot+10.9,1.94),
             circle2(cx,vz-12.5,1.66),circle2(cx,vz+12.5,1.66)],by_u,-BR_T,0,'Bracket')
    # Outward-bent flange with an edge-open screw slot.
    tab=[(x0,-.85),(x1,-.85),(x1,-11.45),(x1-.75,-12.1),(cx+2.07,-12.1),
         (cx+2.07,-7.85)]
    tab += [(cx+2.07*math.cos(k*math.pi/8),-7.85+2.07*math.sin(k*math.pi/8)) for k in range(1,9)]
    tab += [(cx-2.07,-12.1),(x0+.75,-12.1),(x0,-11.45)]
    b.plate([tab],lambda z,x,u:V(x,u,z),top-BR_T,top,'Bracket')
    b.box(x0,x1,-1.02,0,top-BR_T-.25,top,'Bracket')
    b.finish()

    b=B('P1_VGA_DE15')
    b.plate([roundrect(cx,vz,12.1,31.0,1.25)],by_u,.56,3.2,'VGA_Blue')
    b.plate([roundrect(cx,vz,11.30,20.1,1.3)],by_u,3.14,13.65,'VGA_Blue')
    for zz in (vz-12.5,vz+12.5):
        b.box(F+.02,11.70,1.06,12.55,zz-2.7,zz+2.7,'VGA_Blue')
        b.cyl_x(11.66,12.36,9.88,zz,1.95,'Tin',18)
        b.box(12.34,12.37,8.96,10.8,zz-.19,zz+.19,'DarkMetal')
        b.box(12.34,12.37,9.69,10.07,zz-.92,zz+.92,'DarkMetal')
        b.tube_u(-5.18,-.76,cx,zz,2.51,1.13,'Tin',6)
        b.cyl_u(cx,-1.03,1.15,zz,1.33,'Tin',18)
        b.tube_u(-5.12,-.98,cx,zz,1.35,1.16,'DarkMetal',18)
    b.plate([d_shape(17.30,15.0,9.76,1.0),d_shape(15.87,13.75,8.35,.75)],by_u,-6.24,1.0,'Tin')
    pin_holes=[circle2(cx+(j-1)*2.26,vz+(k-2)*2.29+(j-1)*.74,.50,12) for j in range(3) for k in range(5)]
    b.plate([d_shape(15.82,13.69,8.31,.74)]+pin_holes,by_u,-5.95,-4.83,'VGA_Blue')
    for lp in pin_holes:
        xx=sum(p[0] for p in lp)/len(lp); zz=sum(p[1] for p in lp)/len(lp)
        b.tube_u(-5.85,-4.3,xx,zz,.505,.398,'DarkMetal',12)
        b.cyl_u(xx,-4.46,-4.21,zz,.48,'DarkMetal',12)
    b.finish()

    b=B('J20_3p5mm_Jack')
    b.plate([roundrect(4.57,jz,7.55,10.4,.77)],by_u,.14,13.62,'Plastic')
    b.tube_u(-2.84,1.28,cx,jz,2.92,1.76,'Tin')
    b.tube_u(-2.70,-1.61,cx,jz,3.68,2.69,'Tin',18)
    b.tube_u(-2.81,.31,cx,jz,1.79,1.62,'DarkMetal')
    b.cyl_u(cx,-.62,.17,jz,1.76,'Plastic',20)
    b.finish()


def add_text(body,u,z,size,x,mat,name,angle=0,back=False,bold=False):
    cu=bpy.data.curves.new(PFX+name,'FONT'); cu.body=body; cu.align_x='CENTER'; cu.align_y='CENTER'
    cu.size=size*MM; cu.resolution_u=4
    if bold: cu.offset=.033*MM
    cu.materials.append(MATS[mat])
    ob=bpy.data.objects.new(PFX+name,cu); CARD.objects.link(ob); ob.parent=ROOT_OB
    s=-1 if back else 1
    ob.rotation_euler=(Matrix(((0,0,-s),(-s,0,0),(0,1,0))) @ Matrix.Rotation(math.radians(angle),3,'Z')).to_euler()
    ob.location=V(x,u,z)
    TEXTS.append(ob); return ob


def build_silk():
    x=F+.023
    b=B('Diamond_Silkscreen_Badge')
    b.plate([[(126.2,9.0),(135.1,9.0),(135.1,39.4),(129.2,39.4),(128.55,40.00),(127.9,39.4),(126.2,39.4)]],V,F+.013,F+.021,'Silk')
    b.plate([[(129.4,20.0),(129.94,20.5),(129.4,21.0),(128.86,20.5)]],V,F+.024,F+.025,'Silk')
    b.plate([roundrect(128.85,44.0,3.0,5.65,.45)],V,F+.017,F+.026,'Paper')
    b.finish()
    add_text('DIAMOND',129.9,24.2,5.5,x+.018,'BadgeGreen','Diamond_Wordmark',-90,bold=True)
    add_text('M U L T I M E D I A',124.9,24.0,2.09,x,'Silk','Multimedia',-90,bold=True)
    add_text('®',133.25,18.0,1.05,x+.016,'BadgeGreen','Diamond_Registered')
    add_text('STEALTH64 VIDEO 2001',133.85,68.7,2.55,x,'Silk','Stealth64_Edge',-90)
    add_text('REV D',129.9,50.3,1.65,x,'Silk','Revision',-90)
    add_text('P',128.85,44.0,2.45,x+.016,'ROM','Assembly_Sticker',-90)
    for name,body,px,py,size in (
        ('FCC','FCC ID:FTUPCI765TV',432,983,2.18),('Copyright','© 1995',1360,965,2.72),
        ('CE','CE',266,936,5.45),('Feature','FEATURE CONNECTOR',489,199,2.03),
        ('LPB','LPB CONNECTOR',559,224,1.83),('MPEG','MPEG CONNECTOR  J7',583,311,2.02),
        ('J13','J13',543,112,1.36),('J18','J18',581,887,1.37),('J20','J20',265,752,1.44),
        ('Pin23','23',627,110,1.48),('Pin33','33',758,108,1.48),('Y1','Y1',737,549,1.35),
        ('U1','U1',901,950,1.36),('U2','U2',1402,506,1.25),('U7','U7',482,804,1.32),
        ('U8','U8',1358,146,1.35),('U10','U10',1443,147,1.35),('C13','C13',1324,133,1.23),
        ('RP1','RP1',1018,500,1.20),('RP7','RP7',690,382,1.26),('RP6','RP6',691,423,1.26),
        ('RP8','RP8',704,916,1.24),('RP3','RP3',1084,895,1.18),('P1','P1',380,425,1.38),
        ('C30','C30',448,555,1.34),('C22','C22',445,609,1.34),('C20','C20',1142,594,1.24),
        ('R23','R23',771,458,1.26),('R27','R27',695,329,1.24),('R29','R29',706,337,1.18),
        ('C17','C17',808,971,1.24),('C9','C9',859,969,1.18),('C62','C62',1122,985,1.21),
        ('C19','C19',1286,111,1.27),('C29','C29',997,109,1.23),('C31','C31',1114,109,1.23)):
        u,z=P(px,py); add_text(body,u,z,size,x,'Silk','Silk_'+name,bold=True)
    add_text('FAB# 22030093-003',3.75,46.10,1.72,-x,'Etch','Back_Fab',-90,True)
    add_text('94V-0',7.9,44.0,1.58,-x,'Etch','Back_94V',-90,True)
    u,z=GPU; xx=F+3.822
    for txt,du,dz,s in (('Trio64V+',4.5,4.96,3.15),('P1E3BF',3.6,1.42,2.10),
                         ('86C765',-5.75,-1.5,1.98),('9640 M8968',-3.36,-3.90,1.89),('TAIWAN',-5.77,-6.20,1.94)):
        add_text(txt,u+du,z+dz,s,xx,'ChipPrint','GPU_'+txt,bold=True)
    # The photo shows the plain S3 logotype; redraw that two-glyph mark, not
    # the different, striped standalone logo supplied in the reference SVG.
    add_text('S3',u-5.45,z+3.75,7.62,xx,'ChipPrint','GPU_S3',bold=True)
    add_text('®',u-1.20,z+5.75,1.20,xx,'ChipPrint','GPU_Registered')
    add_text('™',u+10.42,z+5.52,1.20,xx,'ChipPrint','GPU_Trademark')
    b=B('Silkscreen_Lines')
    for z,u1,u2 in ((86.25,12.5,41),(84.15,12.5,56)):
        b.ribbon(x,[(u1,z+1.22),(u1,z),(u1+4,z)],.19,'Silk')
        b.ribbon(x,[(u2-4,z),(u2,z),(u2,z+1.22)],.19,'Silk')
    u,z=GPU; b.ribbon(xx,[(u+.17,z+3.29),(u+10.0,z+3.29)],.24,'ChipPrint')
    b.finish()


def build_circuit():
    b=B('SolderMask_Tracework')
    def run(side,points,width=.22,ends=True):
        x=side*(F+.009)
        b.ribbon(x,points,width,'Route',side)
        if ends:
            for u,z in (points[0],points[-1]):
                b.cyl_x(side*(F+.009),side*(F+.017),u,z,.25,'ViaRing',10)
                b.cyl_x(side*(F+.017),side*(F+.022),u,z,.121,'ContactDark',10)

    # Component face: trace banks hand-routed from the visible bundle directions.
    for i in range(24):
        u=60+i*2.15; t=57.8+.48*i
        run(1,[(u,63.8),(u,62.+.35*i),(u-2.10,t-.35),(u-2.1,55.5-.10*i)],.17)
    for i in range(13):
        u=61.0+i*.52; s=67+i*.95
        run(1,[(u,50.5),(u,54.1+i*.41),(s,54.1+i*.41+(s-u)*.54),(s,59.55+i*.53)],.165)
    for i in range(16):
        u=87.4+.64*i; z=48.3-1.65*i
        run(1,[(85.7,z),(u+2.0,z),(u+6.5,z+4.5),(104.2+i*.46,z+4.5),(107.9+i*.52,z+8.2)],.157)
    for i in range(16):
        u=56.7+i*.44; z=34.3+i*.88
        run(1,[(u,z),(u-5.0,z),(u-10.5,z+5.5),(38.0-i*.50,z+5.5)],.16)
    for i in range(16):
        u=18.9+i*2.49
        run(1,[(u,80.4),(u,78.6),(u+10.8,67.8),(47.6+i*.446,67.8),(49.7+i*.446,65.7)],.18)
    for i in range(13):
        u=105.0+i*.66; z=49.45+1.03*i
        run(1,[(u+6,z),(u+3,z+3),(u+3,57.0+i*.74),(u-1.6,61.6+i*.74),(u-1.6,65.9+i*.39)],.17)
    for i in range(19):
        u=57.45+i*1.54
        run(1,[(u,18.53+i%3*.7),(u,14.9+i%3*.7),(u+3.1,11.8+i%3*.7),(u+3.1,9.0)],.18)
    for i in range(14):
        z=11.6+i*.42; u=84.7+i*1.47
        run(1,[(u,9.0),(u,z),(u+5,z+5),(123.2,z+5),(127.4,z+9.2)],.17)

    # Solder face: fan-out from the DIP area, header rails, and the lower PCI buses.
    for i in range(11):
        u=123.3+i*.86; z=91.8-i*.66
        run(-1,[(u,10.5+i*.40),(u,84.2-i*.67),(u-6.2,z),(112.8-i*.83,z),
                (107.2-i*.83,z-5.6),(86.5-i*1.85,z-5.6),(80.8-i*1.85,z-11.3)],.29)
    u,z=BIOS
    for i in range(14):
        a=z+(i-6.5)*2.54; e=91.0-i*.8
        run(-1,[(u+7.80,a),(e+7.8,a),(e+3.2,a+3.9),(e,a+3.9)],.3)
        run(-1,[(u-7.80,a),(u-10.5,a),(u-12.65,a-2.0),(82.0+i%5*1.9,a-2.0)],.27)
    for i in range(12):
        u=58.7+i*.46; q=32.3+i*.71
        run(-1,[(u,78.1-i*.91),(u,61.3-i*.63),(u-3.3,58.0-i*.63),
                (u-3.3,q+4.1),(u-7.0,q+.5),(48.5+i*.52,q+.5)],.27)
    for i in range(11):
        u=102+i*.65; q=52.0+i*.83
        run(-1,[(u,76-i*.44),(u-6.0,q+8.0),(u-10.0,q+8.0),(u-18.8,q-.8),(u-23.4,q-.8)],.26)
    for i in range(9):
        u=11.1+i*.90
        run(-1,[(u,68.5-i*.91),(u,54.3-i*.64),(u+3.45,50.85-i*.64),
                (u+3.45,34.8-i*.46),(u+8.1,30.15-i*.46),(u+14.1,24.15-i*.46)],.26)
    for i in range(9):
        z=11.0+i*.65
        run(-1,[(44.2+i*2.0,9.0),(44.2+i*2.0,z),(54.3+i*2.0,z+10.1),
                (68.6+i*1.25,z+10.1),(74.3+i*1.25,z+15.8)],.23)
    for i in range(15):
        u=68.5+i*1.52; z=10.8+i%5*.56
        run(-1,[(u,9.0),(u,z),(u+8.55,z+8.55),(u+11.6,z+8.55),
                (u+15.0,z+11.95),(u+15.0,z+13.7)],.21)
    for i in range(7):
        z=78.6-i*.50
        run(-1,[(6.0+i*.25,z-3.8),(29.8+i*.31,z-3.8),(33.6+i*.31,z),(53.8+i*.42,z)],.30)
    for side,pins in ((1,B_PINS),(-1,A_PINS)):
        for n in sorted(pins):
            u=pin_u(n); z=8.70+(.40 if n%4==0 else 0)
            run(side,[(u,8.13),(u,z)],.30,False)
            b.cyl_x(side*(F+.01),side*(F+.024),u,z,.30,'ViaRing',10)
            b.cyl_x(side*(F+.024),side*(F+.031),u,z,.133,'ContactDark',10)
    b.finish()

    b=B('Solder_Joints')
    def solder(u,z,r=.64,h=.7):
        b.cyl_x(-F-.11,-F-.01,u,z,r,'SolderPad',12)
        b.cyl_x(-F-h,-F-.08,u,z,r*.72,'Tin',12)
        b.cyl_x(-F-h-.085,-F-h+.02,u,z,r*.44,'Crystal',12)
    for _,u,z,n,missing in HEAD:
        for a,c in header_pins(u,z,n,missing): solder(a,c)
    u,z=BIOS
    for i in range(14):
        for s in (-1,1): solder(u+s*7.8,z+(i-6.5)*2.54,.73,.72)
    for col in range(3):
        for k in range(5): solder(7.65+col*2.54,51.9+(k-2)*2.42+(col-1)*.64,.64,.70)
    for z in (40.5,65.5):
        b.cyl_x(-F-1.31,-F-.08,9.88,z,1.89,'Tin',20)
        b.box(-F-1.33,-F-1.30,9.01,10.75,z-.21,z+.21,'DarkMetal')
    for u,z in ((3.5,27.4),(6.0,29.5),(8.9,27.4),(11.2,29.5),(13.8,27.4),
                (40,59),(47,59),(63,58),(75,58),(58,44),(45,42),(25,46)):
        solder(u,z,.72)
    b.finish()


def setup():
    global ROOT_OB,CARD
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene; sc.unit_settings.system='METRIC'; sc.unit_settings.length_unit='MILLIMETERS'
    sc.render.engine='BLENDER_EEVEE'; sc.render.resolution_x=1600; sc.render.resolution_y=1280; sc.render.resolution_percentage=100
    sc.render.image_settings.file_format='PNG'; sc.render.film_transparent=False
    sc.world=bpy.data.worlds.new(PFX+'Neutral_Studio'); sc.world.use_nodes=True
    bg=sc.world.node_tree.nodes.get('Background'); bg.inputs['Color'].default_value=(.19,.19,.19,1); bg.inputs['Strength'].default_value=.75
    sc.view_settings.view_transform='AgX'
    CARD=bpy.data.collections.new(PFX+'Card'); sc.collection.children.link(CARD)
    ROOT_OB=bpy.data.objects.new(PFX+'Root',None); ROOT_OB.empty_display_type='ARROWS'; ROOT_OB.empty_display_size=.02; CARD.objects.link(ROOT_OB)
    material('PCB_Green','#206040',.03,.39); material('PCB_Back','#285f45',.02,.42); material('PCB_Edge','#9ba783',0,.55)
    material('Route','#153d31',.05,.43); material('ViaRing','#947949',.35,.41); material('SolderPad','#7d866f',.40,.43)
    material('ContactDark','#30312a',.12,.58); material('Gold','#ddb45b',.68,.30); material('PinGold','#a68a5f',.66,.33)
    material('Tin','#bfc5c6',.74,.28); material('ChipBlack','#242427',0,.53); material('MoldMark','#17171a',0,.64)
    material('SOJSocket','#66584d',0,.61); material('Socket','#272527',0,.57); material('Plastic','#16171a',0,.43)
    material('ROM','#493c3a',0,.54); material('Turquoise','#0a899e',0,.65); material('Paper','#eee9dd',0,.66)
    material('VGA_Blue','#125aaf',.03,.31); material('Crystal','#afb3b6',.72,.32); material('Tantalum','#cfaa54',0,.53)
    material('CapSleeve','#333237',0,.42); material('Ceramic','#ae865f',.03,.53); material('Ferrite','#38373a',0,.60)
    material('Silk','#e8e4cf',0,.64); material('BadgeGreen','#174934',0,.61); material('Etch','#93a591',0,.53)
    material('ChipPrint','#a5afb2',0,.67); material('Bracket','#c4c6c9',.81,.31); material('DarkMetal','#262629',.55,.40)


def look_at(cam, target):
    cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler()


def camera(name, loc, target, scale, rig):
    data=bpy.data.cameras.new(PFX+name); data.type='ORTHO'; data.ortho_scale=scale; data.clip_start=.001; data.clip_end=4.0
    ob=bpy.data.objects.new(PFX+name,data); rig.objects.link(ob); ob.location=Vector(loc); look_at(ob,target); return ob


def lighting():
    sc=bpy.context.scene
    rig=bpy.data.collections.new(PFX+'Studio'); sc.collection.children.link(rig)
    def area(name,loc,energy,size,color):
        d=bpy.data.lights.new(PFX+name,'AREA'); d.energy=energy; d.shape='DISK'; d.size=size; d.color=color
        o=bpy.data.objects.new(PFX+name,d); rig.objects.link(o); o.location=loc; look_at(o,(0,-.065,.045))
    area('Key',(-.20,-.045,.195),1.24,.29,(1,.985,.96))
    area('Fill',(.22,-.070,.125),.98,.32,(.92,.96,1.0))
    area('Rim',(-.04,.185,.10),.86,.24,(1,.98,.96))
    area('BottomBounce',(-.08,-.105,-.195),.43,.27,(.94,.96,1.0))
    return rig


def make_views(rig):
    return {nm:camera('Camera_'+nm,loc,tgt,scale,rig) for nm,loc,tgt,scale in (
        ('component-front',(-.28,-.062,.040),(-.004,-.062,.040),.176),
        ('solder-back',(.28,-.064,.040),(0,-.064,.040),.176),
        ('component-3q',(-.245,.155,.153),(-.005,-.063,.042),.194),
        ('solder-3q',(.239,-.182,.111),(0,-.066,.044),.182),
        ('edge-on',(-.014,-.067,-.28),(-.004,-.067,.025),.174),
        ('bracket-close',(-.027,.275,.044),(-.006,.007,.040),.139),
        ('connector-close',(-.024,.133,.065),(-.006,.004,.050),.061),
    )}


def render_views(cams):
    sc=bpy.context.scene
    for nm,cam in cams.items():
        sc.camera=cam
        sc.render.resolution_x,sc.render.resolution_y={'bracket-close':(900,1500),'connector-close':(1080,1400),'edge-on':(1600,680)}.get(nm,(1600,1280))
        sc.render.filepath=os.path.join(FINAL,nm+'.png')
        bpy.ops.render.render(write_still=True)


def convert_texts():
    bpy.context.view_layer.objects.active=None
    for ob in list(TEXTS):
        if ob.type=='FONT':
            bpy.context.view_layer.objects.active=ob; ob.select_set(True); bpy.ops.object.convert(target='MESH'); ob.select_set(False)


def export_glb():
    sel=[]
    for ob in bpy.context.scene.objects:
        if ob==ROOT_OB or ob.parent==ROOT_OB or (ob.parent and ob.parent==ROOT_OB): sel.append(ob)
    for ob in bpy.context.view_layer.objects: ob.select_set(ob in sel)
    bpy.context.view_layer.objects.active=ROOT_OB
    bpy.ops.export_scene.gltf(filepath=GLB,export_format='GLB',use_selection=True,export_apply=True,export_yup=True,export_texcoords=True,export_normals=True,export_materials='EXPORT',export_image_format='WEBP',export_image_quality=88,export_draco_mesh_compression_enable=True,export_draco_mesh_compression_level=6,export_cameras=False,export_lights=False,export_animations=False)


def main():
    os.makedirs(FINAL,exist_ok=True); setup()
    pcb=build_pcb(); build_fingers(); build_ics(); build_misc(); build_vga_bracket(); build_silk(); build_circuit()
    convert_texts()
    cams=make_views(lighting()); sc=bpy.context.scene; sc.camera=cams['component-3q']
    bpy.context.view_layer.update()
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                sp=area.spaces.active; sp.region_3d.view_perspective='CAMERA'; sp.overlay.show_overlays=False
                sp.shading.color_type='MATERIAL'; sp.clip_start=.0005
    ROOT_OB['Identity']='FAB# 22030093-003 | BIOS V1.06 | stealth64v_2001_pci | 2 MB'
    ROOT_OB['Mount']='Inner bracket face at PCB mid-plane and bottom of fingers; component side -X'
    card=[o for o in CARD.objects if o.type=='MESH']
    assert len(card)==len(ROOT_OB.children) and len(CARD.objects)==len(card)+1
    assert all(abs(d-v*MM)<1e-7 for d,v in zip(pcb.dimensions,(TH,L,H)))
    assert abs(bpy.data.objects[PFX+'Steel_PCI_Bracket'].dimensions.z/MM - 120.02) < 1e-4
    points=[o.matrix_world @ Vector(p) for o in card for p in o.bound_box]
    dims=[(max(p[i] for p in points)-min(p[i] for p in points))/MM for i in range(3)]
    tris=sum(len(p.vertices)-2 for o in card for p in o.data.polygons)
    print(f'DS64 VERIFIED: {len(card)} mesh objects + root, {tris} triangles; assembly XYZ mm {dims}; PCB {L} x {H} x {TH} mm',flush=True)
    bpy.context.preferences.filepaths.save_version=0
    sc.render.filepath='//model/final/component-3q.png'
    bpy.ops.wm.save_as_mainfile(filepath=BLEND,relative_remap=True)
    export_glb(); render_views(cams)
    print('BLEND',BLEND); print('GLB',GLB); print('RENDERS',FINAL)


if __name__ == '__main__':
    main()
