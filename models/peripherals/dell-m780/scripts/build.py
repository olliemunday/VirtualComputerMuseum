"""Dell M780 exterior finish. Blender 5.2.1; X right, Y rear, Z up.

Build in millimetres for readability; all mesh coordinates stored in metres.
See NOTES.md for photographic estimates and their limits.
"""
from bisect import bisect_right
from math import atan, cos, sin, pi, sqrt, radians
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

import bpy
import bmesh
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

ROOT = Path(__file__).resolve().parents[1]
MM = 0.001
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
bpy.context.preferences.filepaths.save_version = 0


def collection(name):
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c


cab = collection('01 · Cabinet and tube')
ctrl = collection('02 · Controls and badges')
stand = collection('03 · Tilt-swivel base')
rear = collection('04 · Rear I/O and plates')
studio = collection('Review only · Cameras and light')


def mat(name, rgb, roughness=.5, metal=0, coat=0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    def linear(c):
        c = c / 255
        return c / 12.92 if c <= .04045 else ((c + .055) / 1.055)**2.4
    rgba = tuple(linear(c) for c in rgb) + (1,)
    m.diffuse_color = rgba
    p = m.node_tree.nodes.get('Principled BSDF')
    for key, val in [('Base Color', rgba), ('Roughness', roughness),
                     ('Metallic', metal), ('Coat Weight', coat), ('Coat Roughness', .25)]:
        p.inputs[key].default_value = val
    return m


putty = mat('ABS · estimated mid putty', (192, 188, 176), .49)
button_mat = mat('ABS · molded keys', (199, 195, 183), .44)
ink = mat('Badge and small markings · grey', (99, 102, 101))
seal_mat = mat('Recessed tube-edge light seal · black', (13, 14, 15), .82)
display_mat = mat('Display · dark off-state, emissive-ready', (46, 51, 55), .62)
picture_bsdf=display_mat.node_tree.nodes.get('Principled BSDF')
picture_bsdf.inputs['Specular IOR Level'].default_value = .08
picture_bsdf.inputs['Emission Color'].default_value = (1,1,1,1)
picture_bsdf.inputs['Emission Strength'].default_value = 0

# A single optical sheet: specular Fresnel reflection, clear straight-through
# transmission. A solid refraction BSDF on one open interface would turn the
# face into a prism; there is intentionally no second glass surface/rim.
glass = bpy.data.materials.new('CRT Glass · clear thin-sheet Fresnel')
glass.diffuse_color=(.034,.044,.051,1)  # solid-viewport swatch; shader below is clear
glass.use_nodes=True
nodes=glass.node_tree.nodes
nodes.clear()
output=nodes.new('ShaderNodeOutputMaterial'); output.location=(440,80)
mix=nodes.new('ShaderNodeMixShader'); mix.location=(220,80)
fresnel=nodes.new('ShaderNodeFresnel'); fresnel.location=(-50,235)
fresnel.inputs['IOR'].default_value=1.46
through=nodes.new('ShaderNodeBsdfTransparent'); through.location=(-50,85)
reflection=nodes.new('ShaderNodeBsdfGlossy'); reflection.location=(-50,-55)
reflection.inputs['Roughness'].default_value=.125
for a,b in [(fresnel.outputs[0],mix.inputs[0]),(through.outputs[0],mix.inputs[1]),
            (reflection.outputs[0],mix.inputs[2]),(mix.outputs[0],output.inputs['Surface'])]:
    glass.node_tree.links.new(a,b)
inside = mat('Aperture baffles · matte black', (15, 15, 14), .92)
pad = mat('Three contact pads', (78, 73, 65), .81)
plate = mat('Rating label substrate', (179, 184, 195), .63)
layout = mat('Rating label · layout linework', (92, 99, 115), .7)
white = mat('Blank cheek sticker', (221, 222, 219), .73)
metal = mat('Connector metal', (168, 172, 173), .29, .69)
socket_plastic = mat('Connector thermoplastic · graphite', (47, 47, 45), .48)


def link(name, data, coll):
    ob = bpy.data.objects.new(name, data)
    coll.objects.link(ob)
    return ob


def mesh(name, verts, faces, material, coll, smooth=False, weld=False, normals=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(a*MM for a in p) for p in verts], [], faces)
    me.update()
    if weld or normals:
        bm = bmesh.new()
        bm.from_mesh(me)
        if weld:
            bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-7)
        if normals:
            bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(me)
        bm.free()
    if material:
        me.materials.append(material)
    for p in me.polygons:
        p.use_smooth = smooth
    return link(name, me, coll)


def active_apply(ob, mod):
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=mod.name)


def cutoff(ob, cutter):
    mod = ob.modifiers.new('Through opening', 'BOOLEAN')
    mod.operation = 'DIFFERENCE'
    mod.solver = 'EXACT'
    mod.object = cutter
    active_apply(ob, mod)
    bpy.data.objects.remove(cutter, do_unlink=True)


def bevel(ob, width, segments=3):
    mod = ob.modifiers.new('Molded edge roll', 'BEVEL')
    mod.width = width*MM
    mod.segments = segments
    mod.harden_normals = True
    mod = ob.modifiers.new('Face-weighted normals', 'WEIGHTED_NORMAL')
    mod.keep_sharp = True


def box(name, loc, dims, material, coll, edge=0):
    v = [(loc[0]+x*dims[0]/2, loc[1]+y*dims[1]/2, loc[2]+z*dims[2]/2)
         for x,y,z in [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),
                       (-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]]
    ob = mesh(name,v,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)], material, coll)
    if edge:
        bevel(ob,edge)
    return ob


def loft(name, rings, material, coll, caps=True, closed=False, smooth=True):
    n = len(rings[0])
    faces = []
    for j in range(len(rings) if closed else len(rings)-1):
        a,b = j*n, ((j+1)%len(rings))*n
        faces.extend((a+i,a+(i+1)%n,b+(i+1)%n,b+i) for i in range(n))
    if caps and not closed:
        faces += [tuple(range(n-1,-1,-1)), tuple(range((len(rings)-1)*n,len(rings)*n))]
    ob = mesh(name,[p for row in rings for p in row],faces,material,coll,smooth)
    if caps and not closed:
        for f in ob.data.polygons[-2:]:
            f.use_smooth = False
    return ob


def ellipse(rx, ry, a, n):
    return [(rx*cos(2*pi*i/n),ry*sin(2*pi*i/n),a) for i in range(n)]


def spin(name, rows, center, material, coll, axis='Z', n=48):
    x,y,z = center
    def tf(a,b,c):
        if axis == 'Y':
            return x+a,y+c,z+b
        if axis == 'X':
            return x+c,y+a,z+b
        return x+a,y+b,z+c
    return loft(name,[[tf(*p) for p in ellipse(a,b,c,n)] for a,b,c in rows],material,coll)


def rr(w,h,r):
    """Rounded rectangle, with straight sections sampled for bowing."""
    pts=[]
    for step in range(4):
        a = step*pi/2
        cx,cz = [(w/2-r,h/2-r),(-w/2+r,h/2-r),(-w/2+r,-h/2+r),(w/2-r,-h/2+r)][step]
        arc=[(cx+r*cos(a+pi/2*j/6),cz+r*sin(a+pi/2*j/6)) for j in range(7)]
        if pts:
            x,z=pts[-1]
            xx,zz=arc[0]
            pts.extend((x+(xx-x)*j/16,z+(zz-z)*j/16) for j in range(1,16))
        pts.extend(arc)
    x,z=pts[-1]
    xx,zz=pts[0]
    pts.extend((x+(xx-x)*j/16,z+(zz-z)*j/16) for j in range(1,16))
    return pts


def face_y(x,z):
    return -159+5.5*(x/210)**2+6*((z-240)/182)**2


def sash_ring(w,h,r,zc,depth=None,lift=0,bow=(7,11),taper=5):
    ring=[]
    for x,z in rr(w,h,r):
        x *= 1-taper/w*max(0,-z/(h/2))**2
        zz=zc+z-(x/(w/2))**2*(bow[0] if z>=0 else -bow[1])*abs(z/(h/2))
        y = face_y(x,zz)+lift if depth is None else depth
        ring.append((x,y,zz))
    return ring


outer_face=sash_ring(415,365,5,237.5,lift=1.1)
inner_face=sash_ring(353,269,7,247,lift=.35,bow=(4,5),taper=4)
face_steps=[]
for t in (i/14 for i in range(1,14)):
    ring=[]
    for (a,b,c),(d,e,f) in zip(inner_face,outer_face):
        x,z=a+t*(d-a),c+t*(f-c)
        ring.append((x,face_y(x,z)+.35+.75*t**8,z))
    face_steps.append(ring)
bezel = loft('Bezel · bowed frame with relieved opening', [
    outer_face,
    sash_ring(419,369,6,237.3,lift=3.0),
    sash_ring(420,370,6,237,depth=-126),
    sash_ring(419,369,6,237,depth=-95.0),
    sash_ring(406,356,7,237,depth=-95.0),
    sash_ring(336,255,6,247,depth=-132,bow=(3,4),taper=3),
    sash_ring(328,249,5,247,lift=11.4,bow=(3,4),taper=3),
    sash_ring(331,251,5,247,lift=9.1,bow=(3,4),taper=3),
    sash_ring(350,267,7,247,lift=.65,bow=(4,5),taper=4),
    inner_face,*face_steps,
],putty,cab,caps=False,closed=True)

# Tessellate the front span first so boolean edge normals cannot pull across
# the full height of the chin from the tiny dish or indicator cutout.
mod=bezel.modifiers.new('Pre-tessellate front frame before cutting','TRIANGULATE')
active_apply(bezel,mod)

# Nested radial quads give the glass a smooth compound curve without a planar cap.
def glass_y(x,z):
    return -150.8 + 5.1*(x/170)**2 + 4.3*((z-247)/129)**2


perimeter = sash_ring(340,258,6,247,depth=0,bow=(3,4),taper=3)
rings = [[(x*s,glass_y(x*s,247+(z-247)*s),247+(z-247)*s) for x,_,z in perimeter]
          for s in (.025,.12,.24,.36,.48,.60,.72,.84,.94,1)]

def radial_surface(name, rings, material, coll):
    """One open compound surface: a centre fan plus stitched perimeter rings."""
    verts=[(0, glass_y(0,247), 247)] + [p for ring in rings for p in ring]
    n=len(rings[0]); faces=[]
    faces.extend((0,1+i,1+(i+1)%n) for i in range(n))
    for j in range(len(rings)-1):
        a=1+j*n; b=1+(j+1)*n
        faces.extend((a+(i+1)%n,a+i,b+i,b+(i+1)%n) for i in range(n))
    return mesh(name,verts,faces,material,coll,smooth=True,normals=False)

glass_ob=radial_surface('CRT Glass', rings, glass, cab)


# Hollow hood: constrained tessellation makes the aperture edges explicit. Each
# patch is oriented outward and stitched before adding wall thickness.
def seq(a,b,n):
    return [a+(b-a)*i/n for i in range(n+1)]


def grille(xs, ys, w, h):
    return [[(x-w/2,y-h/2),(x+w/2,y-h/2),(x+w/2,y+h/2),(x-w/2,y+h/2)]
            for x in xs for y in ys]


def carry_profile():
    t0,t1=.018,.204
    # Convert from a nearly horizontal world-space grip to the tapered side
    # panel coordinates. Square at the parting line, spoon-shaped at the tail.
    pts=[(t0,356),(t0,369),(.060,368.7),(.112,368.2),(.160,367.5),
         (.184,365.8),(.198,363.5),(t1,360),(.197,356.6),(.183,354.1),
         (.160,353.3),(.113,353.9),(.061,355)]
    return [(t,side_z_parameter(t,z)) for t,z in pts]


class Skin:
    def __init__(self):
        self.v,self.f=[],[]

    def patch(self, fn, us, vs, holes=(), reverse=False):
        # Boundary ordered CCW. Constraints and test loops are in 2D panel space.
        border=([(u,vs[0]) for u in us[:-1]]+[(us[-1],v) for v in vs[:-1]]+
                [(u,vs[-1]) for u in us[:0:-1]]+[(us[0],v) for v in vs[:0:-1]])
        points=[]
        edges=[]
        bounds=[]
        for loop in [border,*holes]:
            k=len(points)
            points.extend(loop)
            edges.extend((k+i,k+(i+1)%len(loop)) for i in range(len(loop)))
            if loop is not border:
                bounds.append((min(p[0] for p in loop),max(p[0] for p in loop),
                               min(p[1] for p in loop),max(p[1] for p in loop)))

        def in_hole(x,y,margin=0):
            for (a,b,c,d),loop in zip(bounds,holes):
                if a-margin<x<b+margin and c-margin<y<d+margin:
                    if margin or len(loop)==4:
                        return True
                    hit=False
                    for i,(p,q) in enumerate(loop):
                        r,s=loop[i-1]
                        if (q>y)!=(s>y) and x<(r-p)*(y-q)/(s-q)+p:
                            hit=not hit
                    if hit:
                        return True
            return False

        points.extend((u,v) for u in us[1:-1] for v in vs[1:-1] if not in_hole(u,v,.002))
        coords,_,faces,*_=delaunay_2d_cdt([Vector(p) for p in points],edges,[],0,1e-6,False)
        a=len(self.v)
        self.v.extend(fn(*p) for p in coords)
        for f in faces:
            x,y=(sum(coords[i][j] for i in f)/len(f) for j in (0,1))
            if not in_hole(x,y):
                self.f.append(tuple(a+i for i in (f[::-1] if reverse else f)))

    def build(self,name,coll,material=putty,thick=2.2):
        ob=mesh(name,self.v,self.f,material,coll,smooth=True,weld=True,normals=False)
        mod=ob.modifiers.new('Wall thickness and aperture reveals','SOLIDIFY')
        mod.thickness=thick*MM
        mod.offset=-1
        # Keep every aperture reveal distinct from the smoothly molded outer
        # skin, otherwise its shading bleeds across the perforation grid.
        ob.data.materials.append(material)
        mod.material_offset_rim=1
        active_apply(ob,mod)
        for p in ob.data.polygons:
            if p.material_index==1:
                p.use_smooth=False
        ob.data.materials.pop(index=1)
        return ob


# Width/height at longitudinal stations (front seam to rear edge).
stations = [(-94.3,209.1,52.8,421.6,6),(-75,208.2,53.6,421,8),
            (-58,205.4,56,418,14),(-35,198,65,408,21),
            (-7,185,80,390,25),(21,168,99,363,24),
            (46,151,109,328,12),(51,150.4,110,315,6),(57,150,111,312,5),
            (106,149,114,308,5),(176,147.5,120,302,5),
            (228,146,129,296,5),(260,144,137,290,6)]
positions=[p[0] for p in stations]


def section(y,k):
    # Non-overshooting Hermite interpolation, with a distinct deck shoulder.
    i=max(0,min(len(stations)-2,bisect_right(positions,y)-1))
    x0,x1=positions[i:i+2]; d=x1-x0
    a,b=stations[i][k],stations[i+1][k]
    slope=(b-a)/d
    def tangent(j):
        if j in (0,len(stations)-1):
            return slope
        s0=(stations[j][k]-stations[j-1][k])/(positions[j]-positions[j-1])
        s1=(stations[j+1][k]-stations[j][k])/(positions[j+1]-positions[j])
        return 2*s0*s1/(s0+s1) if s0*s1>0 else 0
    t=(y-x0)/d
    return (2*t**3-3*t*t+1)*a+(t**3-2*t*t+t)*d*tangent(i)+(-2*t**3+3*t*t)*b+(t**3-t*t)*d*tangent(i+1)


def hood(u,v,t):
    # u/v = signed section coordinates; one is +/-1 at the outside skin.
    y=positions[0]+(positions[-1]-positions[0])*t
    w,lo,hi,r=(section(y,k) for k in range(1,5))
    if v>0:
        z=lo+(hi-lo)*(v+1)/2 - (7+2*t)*u*u*v*v
    else:
        z=lo+(hi-lo)*(v+1)/2 + (11-8*t)*u*u*v*v
    x=u*(w-(2+7*t)*max(0,-v)**1.8)
    x-=u*r*(1-1/sqrt(2))*abs(v)**30
    z-=v*r*(1-1/sqrt(2))*abs(u)**30
    # The deck runs into a swept shoulder: the cheek/rail transition starts
    # farther forward at the skirt than at the upper corner. The low rear
    # edge rakes forward to clear the connector cassette.
    s=t/.41 if t<.41 else (1-t)/.59
    sweep=s*s*(3-2*s)
    y+=sweep*(10*u*u*max(0,v)**2-37*u*u*max(0,-v)**2)
    y+=t**4*(7-9*u*u-17*max(0,-v)**2)
    return x,y,z


def side_z_parameter(t,z):
    lo,hi=-1,1
    for _ in range(24):
        md=(lo+hi)/2
        if hood(1,md,t)[2]<z:
            lo=md
        else:
            hi=md
    return (lo+hi)/2


U=seq(-1,1,24)
V=seq(-1,1,26)
T=sorted(set(seq(0,1,45)+[(x-positions[0])/(positions[-1]-positions[0]) for x in positions]))
shell=Skin()
top_slots=grille(seq(-.70,.70,43),[.291],.016,.237)
# Match the hood curvature along the long slot rims, not just at their ends.
top_slots=[[(a,b),*[(c,t) for t in seq(b,d,9)],*[(a,t) for t in seq(d,b,9)[:-1]]]
           for [(a,b),(c,_),(_,d),*rest] in top_slots]
deck_vents=grille(seq(-.87,-.14,16)+seq(.14,.87,16),seq(.470,.948,20),.027,.011)
shell.patch(lambda u,t:hood(u,1,t),U,T,top_slots+deck_vents)
shell.patch(lambda u,t:hood(u,-1,t),U,T,reverse=True)
carry=carry_profile()
for side in (-1,1):
    shell.patch(lambda t,v:hood(side,v,t),T,V,[carry],reverse=(side<0))
back_vents=grille(seq(-.925,-.438,11)+seq(.438,.925,11),seq(-.887,.46,21),.024,.040)
shell.patch(lambda u,v:hood(u,v,1),U,V,back_vents,reverse=True)
shell.patch(lambda u,v:hood(u,v,0),U,V)
main_shell=shell.build('Rear hood · shoulder slots, deck arrays, carry slots and rear fields',cab)

# Hidden spigot bridges the narrow real parting line at the bezel/hood joint.
loft('Bezel and hood · concealed mating tongue',[
    sash_ring(412,359,6,237,depth=-97.7),sash_ring(412,359,6,237,depth=-91.7),
    sash_ring(405,350,6,237,depth=-91.7),sash_ring(405,350,6,237,depth=-97.7),
],putty,cab,caps=False,closed=True)

# Each carry opening has a molded return ending in its own black blind well.
# The putty return is deeper at the bevelled thumb end, not a metal insert.
for side in (-1,1):
    edge=[hood(side,v,t) for t,v in carry]
    reveal=[(x-side*1.4,y,z) for x,y,z in edge]
    deep=[]; floor=[]
    for x,y,z in edge:
        yt=(y+55)*.87-55
        zt=361+(z-361)*.62
        depth=8.4+3.0*max(0,min(1,(y+70)/45))
        deep.append((x-side*depth,yt,zt))
        floor.append((x-side*(depth+1.6),yt,zt))
    loft(f'Carry slot · molded return {side:+}',[reveal,deep],putty,cab,caps=False)
    loft(f'Carry slot · black well {side:+}',[deep,floor],inside,cab)


def baffle(name,fn,us,vs,reverse=False):
    skin=Skin()
    skin.patch(fn,us,vs,reverse=reverse)
    return skin.build(name,cab,inside,1.4)


def inset(fn,d):
    return lambda a,b:tuple(v+x for v,x in zip(fn(a,b),d))


baffle('Shoulder and deck vents · close black liner',inset(lambda u,t:hood(u,1,t),(0,0,-5.8)),
       seq(-.96,.96,14),sorted(set(seq(.12,.997,36)+[t for t in T if .12<t<.997])))
baffle('Rear fields · close black liner',inset(lambda u,v:hood(u,v,1),(0,-5.7,0)),
       seq(-.98,.98,14),seq(-.98,.57,18),True)

# Lower skirt and perforated rim. The plain rear closure is set back under
# the hood, providing the mounting plane for the two recessed connectors.
def lower(u,v,t):
    y=-84+309*t
    x=u*(151-14*t-5*max(0,-v))
    low=65+11*t
    z=(low+(v+1)/2*(44+12*t)+max(0,v)**4*(5+7*t)
       +3*abs(u)**5*max(0,-v))
    return x,y,z


rim=Skin()
tail=seq(0,1,24)
zgrid=seq(-1,1,8)
for side in (-1,1):
    rim.patch(lambda t,v:lower(side,v,t),tail,zgrid,
              grille(seq(.25,.963,35),[-.806,-.596,-.386,-.176,.034,.244],.0084,.112),reverse=(side<0))
rim.patch(lambda u,t:lower(u,-1,t),U,tail,
           grille([-.929,-.854,-.779,.779,.854,.929],seq(.13,.91,19),.045,.020),reverse=True)
rim.patch(lambda u,t:lower(u,1,t),U,tail)
rim.patch(lambda u,v:lower(u,v,0),U,zgrid)
skirt=rim.build('Lower skirt · side vents and underside vent rim',cab)


def seat_side_liner(ob):
    # Tuck only the unperforated tail behind the inset panel. The liner
    # still covers the last vent (Y < 215 mm) and keeps its wall thickness.
    for v in ob.data.vertices:
        y=v.co.y/MM
        if y>218:
            v.co.y-=(y-218)*(1.5/7)*MM
    ob.data.update()


for side in (-1,1):
    liner=baffle(f'Side grille · close black liner {side:+}',inset(lambda t,v:lower(side,v,t),(-side*5.7,0,0)),
                 seq(.15,1,22),seq(-1,.45,10),side<0)
    seat_side_liner(liner)
baffle('Underside vent rim · close black liner',inset(lambda u,t:lower(u,-1,t),(0,0,5.5)),
        U,seq(.06,.98,24),True)

# Recess the back face 0.5 mm from the skirt's Y=225 lip. The casing
# engages the 2.2 mm skirt wall behind that lip without reaching the
# outer skin. Match its tapered sides and bowed underside, not a box.
bay_face_y=224.5
bay_port_shift=bay_face_y-225.4


def bay_profile(y):
    bottom=[(x-.65*u,y,z+.95) for u in U for x,_,z in [lower(u,-1,1)]]
    side=[(x-.65,y,z+.95*max(0,-v)) for v in zgrid[1:-1]
          for x,_,z in [lower(1,v,1)]]
    side.append((lower(1,1,1)[0]-.65,y,142.8))
    return bottom+side+[(-x,y,z) for x,y,z in reversed(side)]


def connector_panel():
    return loft('Connector bay · inset casing',
                [bay_profile(y) for y in (bay_face_y-5.4,bay_face_y)],
                putty,rear,smooth=False)


def connector_rim():
    # The rim follows the same bow, stops short of the tapered corners,
    # and stays behind the skirt lip even at its rearmost point.
    span=128/lower(1,-1,1)[0]
    profile=[(x,z) for u in [-span,*[u for u in U if abs(u)<span],span]
             for x,_,z in [lower(u,-1,1)]]
    rings=[[(x,y,z+dz) for y,dz in [(219.4,.85),(224.74,.85),
                                     (224.74,3.25),(219.4,3.25)]] for x,z in profile]
    ob=loft('Connector bay · lower rim',rings,putty,rear,smooth=False)
    bevel(ob,.35)
    return ob


bay=connector_panel()
connector_rim()

# Thin left sticker follows the hood surface; no equivalent on the right.
sticker=Skin()
sticker.patch(lambda t,v:tuple(a+b for a,b in zip(hood(-1,v,t),(-.23,0,0))),
              seq(.023,.159,20),seq(-.911,-.878,3),reverse=True)
sticker.build('Left cheek · blank sticker',cab,white,.13)

# The shallow cap has a large-radius bearing face and an oblate shoulder.
# The concave bearing in the lens shares its centre of curvature.
dome_r,dome_depth,dome_top=74,35,71
dome_tip=dome_top-dome_depth
bearing_r=185
pivot_z=dome_tip+bearing_r
socket_gap=3.2
mouth=radians(19)
cup_mat=mat('Socket interior · shaded putty', (87, 81, 72), .82)
under=[(2,4.2),(10,4.2),(20,5.8),(36,8.5),(42,9.1),(49,19),(57,27),(75,23.5),
       (91,17.6),(104,12.1),(110.6,7),(111.4,4.2),(112.2,2.9)]


def bearing_section(a,offset=0):
    return ((bearing_r+offset)*sin(a),pivot_z-(bearing_r+offset)*cos(a))


roll_r=1.3
roll_x,roll_z=bearing_section(mouth,socket_gap+roll_r)
socket_r,_=bearing_section(mouth,socket_gap)
lip=[(roll_x-roll_r*sin(a),roll_z+roll_r*cos(a)) for a in seq(0,mouth,12)[:-1]]
cup=[bearing_section(a,socket_gap) for a in seq(mouth,radians(.25),48)]
# One straight radial slope, tangent to the outer rim and the existing socket lip.
slope=.594
pitch=atan(slope)


def face_z(r):
    return roll_z+roll_r/cos(pitch)-slope*(r-roll_x)


rim_x,rim_z=115,6.4
rim_r=(face_z(rim_x)-rim_z)/(1/cos(pitch)-slope)
rim=[(rim_x-rim_r+rim_r*sin(a),rim_z+rim_r*cos(a)) for a in seq(pi/2,pitch,16)]
crest=[(roll_x+roll_r*sin(a),roll_z+roll_r*cos(a)) for a in seq(pitch,0,10)[:-1]]
face=[(r,face_z(r)) for r in seq(rim[-1][0],crest[0][0],25)[1:-1]]
lens=[(113.3,2.8),(114.2,3.3),(114.8,4.5)]+rim+face+crest
base_segments=120
base=spin('Stand Base',[(r,r,z) for r,z in under+lens+lip+cup],
          (0,0,0),putty,stand,n=base_segments)
base.data.materials.append(cup_mat)
# Keep the rolled lip putty-colored; the shading break is down inside the cup.
recess_start=(len(under)+len(lens)+len(lip)+2)*base_segments
for face in base.data.polygons:
    if min(face.vertices)>=recess_start:
        face.material_index=1
base_details=[]
print(f'STAND, mm: dome Ø{2*dome_r} × {dome_depth} deep; '
      f'cradle Ø{2*socket_r:.2f} at the mouth, Ø{2*roll_x:.2f} at the crest; '
      f'gap {socket_gap}; crest Z {roll_z+roll_r:.2f}',flush=True)


def profile_z(profile,r):
    i=bisect_right([x for x,z in profile],r)
    a,z0=profile[i-1]; b,z1=profile[i]
    return z0+(z1-z0)*(r-a)/(b-a)


def annulus(name,center,ri,ro,z0,z1,material=putty,n=48):
    x,y=center
    return loft(name,[[(x+a,y+b,z) for a,b,z in ellipse(r,r,z,n)]
                      for r,z in [(ri,z0),(ro,z0),(ro,z1),(ri,z1)]],
                material,stand,caps=False,closed=True)


for i,a in enumerate([radians(90),radians(210),radians(330)],1):
    loc=(78*cos(a),78*sin(a))
    base_details.append(annulus('Contact pad · molded seat',loc,6.0,7.7,1.2,profile_z(under,72),n=32))
    base_details.append(spin(f'Contact foot {i}/3',[(5.7,5.7,0),(6.35,6.35,.65),(6.35,6.35,3.2)],
                             (*loc,0),pad,stand,n=32))

# Preserve the triangle's original vertex heights independently of the new face.
index_profile=[(98,21.45),(104,18.5),(109.3,15.05)]
index_rows=[]
for y in (-100.7,-102,-104,-105,-106.1):
    w=1.6*(y+106.1)/5.4
    index_rows.append([(x,y,profile_z(index_profile,sqrt(x*x+y*y))+.15) for x in (-w,w)])
index_verts=[p for row in index_rows[:-1] for p in row]+[index_rows[-1][0]]
index_faces=[(2*i,2*i+2,2*i+3,2*i+1) for i in range(3)]+[(6,8,7)]
base_details.append(mesh('Front lip · small index triangle',index_verts,index_faces,ink,stand,normals=False))


# Continue the shallow bearing with a rounded shoulder that meets the plain
# cabinet underside without a neck, saddle or adapter plate.
join=radians(19.5)
dome=[bearing_section(a) for a in seq(radians(.25),join,48)]
r,z=dome[-1]
p0,p1,p2,p3=[Vector(p) for p in ((r,z),(r+5*cos(join),z+5*sin(join)),
                                (dome_r,dome_top-12),(dome_r,dome_top))]
for t in seq(0,1,24)[1:]:
    u=1-t
    dome.append(u**3*p0+3*u*u*t*p1+3*u*t*t*p2+t**3*p3)
# The shoulder turns into the cabinet on the inside of the bearing sphere.
assert all(r*r+(z-pivot_z)**2<=(bearing_r+.001)**2 for r,z in dome)
top=spin('Stand Top',[(r,r,z-pivot_z) for r,z in dome],(0,0,0),putty,cab,n=base_segments)
top.location.z=pivot_z*MM


def bezel_y(x,z):
    hit,loc,*_=bezel.ray_cast(Vector((x*MM,-.19,z*MM)),Vector((0,1,0)))
    assert hit, (x,z)
    return loc.y/MM


# The three OSD keys sit in a shallow, tapered dish molded into the chin.
def dish_cutter():
    rings=[]
    for rx,rz,d in [(56,7.1,-6),(56,7.1,-.3),(51,5.1,.55),(40,3.7,1.55),(23,2.55,2.25),(5,.85,2.5)]:
        rings.append([(x,bezel_y(x,73+z)+d,73+z) for x,z,_ in ellipse(rx,rz,0,64)])
    return loft('Temporary OSD dish cutter',rings,None,ctrl)


cutoff(bezel,dish_cutter())
led_x,led_z=94,75
led_y=bezel_y(led_x,led_z)
cutoff(bezel,spin('Temporary LED cutter',[(1.95,1.95,-25),(1.75,1.75,62)],
                  (led_x,led_y,led_z),None,ctrl,axis='Y',n=24))
spin('Power indicator · off, recessed behind through-hole',[(1.25,1.25,0),(1.55,1.55,1.2)],
     (led_x,led_y+2.7,led_z),socket_plastic,ctrl,axis='Y',n=20)
spin('Power indicator · black blind cup',[(2.68,2.68,0),(2.82,2.82,1.4)],
     (led_x,led_y+4,led_z),inside,ctrl,axis='Y',n=24)


def key(name,x,z,rx,rz):
    y=bezel_y(x,z)
    spin(name+' · clearance',( (rx+.45,rz+.45, .25),(rx+.45,rz+.45,-.43)),
         (x,y,z),inside,ctrl,axis='Y',n=32)
    spin(name,[(rx-.85,rz-.85,-3.5),(rx-.22,rz-.22,-2.9),(rx,rz,-1.6),(rx-.3,rz-.3,.4)],
         (x,y,z),button_mat,ctrl,axis='Y',n=32)
    return y-3.56


key('MENU / EXIT key',-23,73,3.8,3.9)
key('Return icon key',23,73,3.8,3.9)

# Cut a blind circular well, including a small roll at the mouth. Sample the
# chin before cutting so the rim follows its slope on both sides of the key.
power_x,power_z=108,75
power_y=bezel_y(power_x,power_z)
well_rows=[(7.65,-3),(7.65,-.08),(7.53,.18),(7.23,.56),(7.02,1.06),
           (6.98,4.65),(6.68,5.3),(6.24,5.45)]
well=[]
for r,depth in well_rows:
    rim=[]
    for a,b,_ in ellipse(r,r,0,72):
        x,z=power_x+a,power_z+b
        rim.append((x,bezel_y(x,z)+depth,z))
    well.append(rim)
cutoff(bezel,loft('Temporary circular power well',well,None,ctrl))
power_face=power_y-1.03
spin('Power key',[(5.73,5.73,-1.03),(6.12,6.12,-.87),(6.4,6.4,-.54),
                  (6.52,6.52,-.05),(6.53,6.53,1.22),(6.38,6.38,2.4),
                  (6.18,6.18,4.7)],(power_x,power_y,power_z),button_mat,ctrl,axis='Y',n=72)


def rocker(sign):
    # Clipped half ellipse with a narrow vertical split; identical left/right faces.
    rings=[]
    for rx,rz,dy in [(11.2,5.1,-.48),(10.65,4.65,.25),(10.65,4.65,-1.8),(9.93,4.03,-3.42)]:
        points=[(sign*(.53+(rx-.53)*cos(a)),rz*sin(a)+73) for a in seq(-pi/2,pi/2,18)]
        rings.append([(x,bezel_y(x,z)+dy,z) for x,z in points])
    loft('Rocker clearance',rings[:2],inside,ctrl)
    loft('Rocker · '+('plus' if sign>0 else 'minus'),rings[1:],button_mat,ctrl)


rocker(-1)
rocker(1)


def curve_stroke(name,points,r,material,coll):
    cr=bpy.data.curves.new(name,'CURVE')
    cr.dimensions='3D'
    cr.bevel_depth=r*MM
    cr.bevel_resolution=2
    cr.use_fill_caps=True
    sp=cr.splines.new('POLY')
    sp.points.add(len(points)-1)
    for q,p in zip(sp.points,points):
        q.co=(*[v*MM for v in p],1)
    cr.materials.append(material)
    return link(name,cr,coll)


def text(name,body,loc,size,material,coll,back=False):
    cr=bpy.data.curves.new(name, 'FONT')
    cr.body,cr.size=body,size*MM
    cr.align_x,cr.align_y='CENTER','CENTER'
    cr.resolution_u=5
    cr.materials.append(material)
    ob=link(name,cr,coll)
    ob.location=tuple(x*MM for x in loc)
    ob.rotation_euler=(pi/2,0,pi if back else 0)


def front_mark(name,pts,dy=-.13,r=.14):
    return curve_stroke(name,[(x,bezel_y(x,z)+dy,z) for x,z in pts],r,ink,ctrl)


text('MENU / EXIT legend','MENU\nEXIT',(-23,bezel_y(-23,63.5)-.18,63.5),2.52,ink,ctrl)
for x in [-5.6,5.6]:
    front_mark('Rocker minus/plus horizontal',[(x-1.35,73),(x+1.35,73)],-3.54,.17)
front_mark('Rocker plus vertical',[(5.6,71.65),(5.6,74.35)],-3.55,.17)
for x in [-5.6,5.6]:
    front_mark('Brightness / contrast ring',[(x+1.6*cos(a),63.5+1.6*sin(a)) for a in seq(0,2*pi,24)])
for i in range(8):
    a=2*pi*i/8
    front_mark('Brightness icon ray',[(-5.6+d*cos(a),63.5+d*sin(a)) for d in (2.2,2.8)])
front_mark('Contrast split',[(5.6,62),(5.6,65)])
front_mark('Return key icon',[(24.1,64.4),(24.1,63.2),(21.5,63.2),(22.25,63.9),(21.5,63.2),(22.25,62.5)])
curve_stroke('Power symbol · broken ring',[(power_x+1.45*cos(a),power_face+.08,power_z+1.45*sin(a))
             for a in seq(radians(126),radians(414),24)],.15,ink,ctrl)
curve_stroke('Power symbol · stem',[(power_x,power_face+.08,power_z+d) for d in (.6,2.15)],.15,ink,ctrl)


def svg_badge(name,width,x,y,z,back=False):
    # This SVG uses absolute M/L/C/Z. Sample its cubics, keep the D counter,
    # and fill from the paths; disregard the SVG's paint and metadata.
    tree=ET.parse(ROOT/'reference/dell-wordmark.svg')
    path=next(n for n in tree.iter() if n.tag.endswith('}path')).attrib['d']
    tokens=iter(re.findall(r'[MLCZz]|-?\d+(?:\.\d+)?',path))
    loops=[]
    def xy():
        return Vector((float(next(tokens)),float(next(tokens))))
    for cmd in tokens:
        if cmd=='M':
            loops.append([xy()])
        elif cmd=='L':
            loops[-1].append(xy())
        elif cmd=='C':
            a=loops[-1][-1]
            b,c,d=xy(),xy(),xy()
            loops[-1].extend((1-t)**3*a+3*(1-t)**2*t*b+3*(1-t)*t*t*c+t**3*d for t in seq(0,1,8)[1:])
        elif cmd.lower()=='z':
            if (loops[-1][-1]-loops[-1][0]).length<.005:
                loops[-1].pop()
        else:
            raise ValueError(cmd)
    pts=[]
    edges=[]
    for loop in loops:
        s=len(pts)
        pts.extend(loop)
        edges.extend((s+i,s+(i+1)%len(loop)) for i in range(len(loop)))
    coords,_,faces,*_=delaunay_2d_cdt(pts,edges,[],0,.0001,False)
    def contains(px,py,loop):
        hit=False
        for i,(a,b) in enumerate(loop):
            c,d=loop[i-1]
            if (b>py)!=(d>py) and px<(c-a)*(py-b)/(d-b)+a:
                hit=not hit
        return hit
    faces=[f for f in faces if sum(contains(*(sum(coords[i][j] for i in f)/len(f) for j in (0,1)),l)
                                     for l in loops)%2]
    verts=[]
    for a,b in coords:
        dx,dz=(a-119.99955)*width/236.7261,(36.9729-b)*width/236.7261
        xx,zz=x+(-dx if back else dx),z+dz
        yy=rear_y(xx,zz,.23) if back else bezel_y(xx,zz)-.21
        verts.append((xx,yy,zz))
    mesh(name,verts,[f[::-1] for f in faces],ink,ctrl,normals=False)


def rear_y(x,z,d=0):
    hit,loc,*_=main_shell.ray_cast(Vector((x*MM,.34,z*MM)),Vector((0,-1,0)))
    assert hit,(x,z)
    return loc.y/MM+d


svg_badge('Bezel · SVG DELL letterforms',26,0,0,98)
svg_badge('Rear · SVG DELL letterforms',48,0,0,265,True)

# Rear-centre blind molding lands follow the raked backing panel.
flutes=Skin()
for x in seq(-55,55,18):
    flutes.patch(lambda a,z:(a,rear_y(a,z,.72),z),seq(x-1.05,x+1.05,2),seq(148,170.5,8),reverse=True)
flutes.build('Lower rear centre · blind flute lands',cab,putty,1.5)

# Rating layout only: simplified production identifiers, no regulatory seal,
# invented body copy, barcode or serial. Fit the blank art to the surface.
label=Skin()
label.patch(lambda x,z:(x,rear_y(x,z,.40),z),seq(-57,57,30),seq(172,242,26),reverse=True)
label.build('Rating plate · July 1999 Tijuana layout, serial and barcode blank',rear,plate,.19)


def label_line(name,x,z,w,h):
    skin=Skin()
    skin.patch(lambda a,b:(a,rear_y(a,b,.61),b),seq(x-w/2,x+w/2,max(1,int(w/5))),
               seq(z-h/2,z+h/2,max(1,int(h/5))),reverse=True)
    mesh(name,skin.v,skin.f,layout,rear,normals=False)


for z in [231,191]:
    label_line('Rating plate · horizontal divider',0,z,109,.32)
label_line('Rating plate · column divider',3,211,.32,39.6)
for i,w in enumerate([36,27,42,38,41,29,34,21]):
    label_line('Rating plate · copy block placeholder',52-w/2,222-i*3.25,w,.44)
for i,(x,z,w,h) in enumerate([(-13,222,16,5),(-31,222,11,5),(-46,220,10,7),
                               (-9,213,8,5),(-23,212,13,6),(-42,210,15,6),
                               (-14,202,14,6),(-32,201,8,6),(-47,200,8,5)]):
    for zz in (z-h/2,z+h/2):
        label_line('Rating plate · symbol cell rule',x,zz,w,.29)
    for xx in (x-w/2,x+w/2):
        label_line('Rating plate · symbol cell rule',xx,z,.29,h)


def rating_text(body,x,z,size):
    # The characters follow the compound panel instead of hovering on a plane.
    text('Rating plate · '+body,body,(x,0,z),size,layout,rear,True)
    ob=rear.objects['Rating plate · '+body]
    bpy.context.view_layer.update()
    me=bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    for v in me.vertices:
        a,_,b=ob.matrix_world@v.co
        v.co=(a,rear_y(a/MM,b/MM,.66)*MM,b)
    name=ob.name
    bpy.data.objects.remove(ob,do_unlink=True)
    link(name,me,rear)


rating_text('DELL COMPUTER CORPORATION',34,237.2,2.25)
rating_text('MODEL NO.: M780',-42,234.7,2.35)
rating_text('RATING: 1.2 A',43,227,2.35)
rating_text('CHASSIS: CHC',42,194.1,2.13)
rating_text('MADE IN TIJUANA, MEXICO',-32,187.5,2.02)
rating_text('BH68-30701A-04',-42,184.1,2.02)
rating_text('JULY 1999',-32,176.8,2.35)

# Rear view left is global +X. The grouped I/O all fits under the rear deck.
def iec_profile(cx,y,cz,w,h):
    return [(cx+a*w,y,cz+b*h) for a,b in [(-.5,-.5),(.5,-.5),(.5,.17),(.32,.5),(-.32,.5),(-.5,.17)]]


iec_x,iec_z=82,100
io_z=100


def cut_bay_ports(bay):
    cutoff(bay,loft('Temporary IEC bay cut',[iec_profile(iec_x,y,iec_z,28.8,20.2)
                                             for y in (216,231)],None,rear,smooth=False))
    cutoff(bay,box('Temporary HD-15 panel opening',(0,222.6,io_z),(28,12,12.1),None,rear))


def seat_bay_ports(ports):
    # Keep the existing flange, jackpost and pin recess depths to the new face.
    for ob in ports:
        for v in ob.data.vertices:
            v.co.y+=bay_port_shift*MM
        ob.data.update()


cut_bay_ports(bay)
ports_start=set(rear.objects)
loft('IEC inlet · open molded socket',[
    iec_profile(iec_x,220,iec_z,30,21),iec_profile(iec_x,225.2,iec_z,31,22),
    iec_profile(iec_x,227.35,iec_z,26,17),iec_profile(iec_x,220.4,iec_z,25.4,16.4)],
    socket_plastic,rear,caps=False,closed=True,smooth=False)
loft('IEC inlet · black pin floor',[iec_profile(iec_x,219.6,iec_z,25.9,16.9),
                                   iec_profile(iec_x,220.65,iec_z,25.9,16.9)],inside,rear,smooth=False)
for x,z in [(82,105),(75.3,98),(88.7,98)]:
    box('IEC inlet · contact',(x,222.84,z),(2.3,5.25,1.15),metal,rear,.3)


def d_shape(y,w,h):
    return [(a*w,y,io_z+b*h) for a,b in [(-.43,-.5),(.43,-.5),(.48,-.42),
            (.5,.34),(.44,.5),(-.44,.5),(-.5,.34),(-.48,-.42)]]


box('HD-15 · recessed mounting flange',(0,224.65,io_z),(32,2.75,13.9),metal,rear,.52)
loft('HD-15 · female D-shell',[d_shape(y,w,h) for y,w,h in
     [(225.24,18.7,10.9),(229.5,18.7,10.9),(230.0,18.1,10.3),
      (229.9,16.6,8.7),(226.02,16.45,8.55)]],metal,rear,caps=False,closed=True,smooth=False)
insert=loft('HD-15 · female contact insert',[d_shape(226.24,16.7,8.82),d_shape(228.65,16.30,8.42)],
            socket_plastic,rear,smooth=False)
for row in range(3):
    for col in range(5):
        x=(col-2)*2.28+(.57 if row==1 else -.24)
        z=io_z+(row-1)*2.19
        cutoff(insert,spin('Temporary female signal bore',[(.54,.54,-2),(.54,.54,1.0),(.72,.72,1.6)],
                           (x,227.2,z),None,rear,axis='Y',n=14))
loft('HD-15 · black contact backing',[d_shape(225.77,16.7,8.82),d_shape(226.35,16.7,8.82)],
     inside,rear,smooth=False)
for x in (-12.5,12.5):
    def bore_ring(r,y,n=24):
        return [(x+a,y,io_z+b) for a,b,_ in ellipse(r,r,0,n)]
    def hex_ring(r,y):
        return [(x+r*cos(a),y,io_z+r*sin(a)) for a in seq(0,2*pi,6)[:-1]]
    jack=loft('HD-15 · female hex jackpost',[hex_ring(r,y) for r,y in [(2.58,225.9),(2.58,229.1),(2.30,229.4)]],
              metal,rear,smooth=False)
    cutoff(jack,loft('Temporary jackpost bore',[bore_ring(r,y) for r,y in [(1.11,226.6),(1.11,229.08),(1.38,229.52)]],
                    None,rear,smooth=False))
    loft('HD-15 · black jackpost floor',[bore_ring(1.14,y) for y in (226.63,226.95)],inside,rear,smooth=False)
seat_bay_ports(set(rear.objects)-ports_start)

# Freeze the small markings as geometry; no external fonts/SVG are needed
# when opening the saved blend. Render helpers are separate from the asset tree.
bpy.context.view_layer.update()
dg=bpy.context.evaluated_depsgraph_get()
for ob in list(bpy.data.objects):
    if ob.type in {'CURVE','FONT'}:
        me=bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        result=link(ob.name+' · mesh',me,ob.users_collection[0])
        result.matrix_world=ob.matrix_world.copy()
        bpy.data.objects.remove(ob,do_unlink=True)


def model_bounds():
    dg=bpy.context.evaluated_depsgraph_get()
    points=[o.matrix_world@Vector(p) for c in [cab,ctrl,stand,rear] for o in c.objects
            for p in o.evaluated_get(dg).bound_box]
    return [(min(p[i] for p in points),max(p[i] for p in points)) for i in range(3)]


# Anchor the depth to the verified outside box without altering the measured
# longitudinal splits: compensate for the small fraction lost at the curved lip.
bpy.context.view_layer.update()
bounds=model_bounds()
ext=[b-a for a,b in bounds]
delta_y=(.426-ext[1])/MM
assert abs(delta_y)<4.0, bounds
for c in [cab,ctrl]:
    for ob in c.objects:
        if ob.type!='MESH':
            continue
        inv=ob.matrix_world.inverted()
        for v in ob.data.vertices:
            p=ob.matrix_world@v.co
            if p.y<-.095:
                t=min(1,(-.095-p.y)/(-.095-bounds[1][0]))
                p.y-=delta_y*MM*t
                v.co=inv@p
        ob.data.update()

# Build the picture surface after the depth correction so it remains a true
# normal offset of the final compound glass. The derivative includes the tiny
# Y stretch above; all glass vertices lie in its linear region.
gap=3.2
glass_scale=1+delta_y/(-95-bounds[1][0]/MM)


def glass_offset(p,d):
    x,y,z=p/MM
    normal=Vector((-glass_scale*10.2*x/170**2,1,-glass_scale*8.6*(z-247)/129**2)).normalized()
    return p/MM+d*normal


gv=[v.co.copy() for v in glass_ob.data.vertices]
dv=[glass_offset(p,gap) for p in gv]
df=[tuple(f.vertices) for f in glass_ob.data.polygons]
display=mesh('Display',dv,df,display_mat,cab,smooth=True,normals=False)
assert all(abs((v.co-p).length/MM-gap)<.0001 for p,v in zip(gv,display.data.vertices))

# Project the glass's parameter positions onto a normalized rectangular UV
# grid. The concealed outer part of the curved sheet provides the overscan.
x0,x1=min(p.x for p in gv),max(p.x for p in gv)
z0,z1=min(p.z for p in gv),max(p.z for p in gv)
uv=display.data.uv_layers.new(name='Display UV 0..1')
for loop in display.data.loops:
    p=gv[loop.vertex_index]
    uv.data[loop.index].uv=((p.x-x0)/(x1-x0),(p.z-z0)/(z1-z0))

# Opaque return only at the extreme, concealed perimeter. Join the two cut
# edges directly and give the return thickness outward, not into the picture.
edge=gv[-len(perimeter):]
seal_front=[glass_offset(p,0) for p in edge]
seal_back=[glass_offset(p,gap+.2) for p in edge]
loft('Display Seal',[seal_front,seal_back,
     [(1.009*x,y,247+1.009*(z-247)) for x,y,z in seal_back],
     [(1.009*x,y,247+1.009*(z-247)) for x,y,z in seal_front]],
     seal_mat,cab,caps=False,closed=True)

# Keep the plastic face smooth up to the LED bore and the power well. The
# inner reveal and floor retain their geometric normals.
normals=[(0,0,0)]*len(bezel.data.loops)
for p in bezel.data.polygons:
    x,y,z=(a/MM for a in p.center)
    nominal_y=-95+(face_y(x,z)+.35+95)*glass_scale
    if (74<x<117 and 64<z<88 and y<-147 and p.normal.y<-.88 and y-nominal_y<.65):
        for i in p.loop_indices:
            xx,_,zz=(a/MM for a in bezel.data.vertices[bezel.data.loops[i].vertex_index].co)
            normals[i]=Vector((11*xx/210**2,-1,12*(zz-240)/182**2)).normalized()
bezel.data.normals_split_custom_set(normals)

asset=link('DELL M780 · asset origin',None,cab)
asset.empty_display_type='PLAIN_AXES'
asset.empty_display_size=.025
asset['Verified overall box (mm)']='420 × 426 × 422'
asset['Pose']='Photographic rest pose; asset origin at the base centre on the floor'
base.parent=asset
pivot=link('Tilt Pivot',None,stand)
pivot.empty_display_type='SPHERE'
pivot.empty_display_size=.013
pivot.parent=base
pivot.location=(0,0,pivot_z*MM)
pivot['Use']='Rotate local X to tilt the cabinet and its dome. No rated travel or stop is assumed.'
bpy.context.view_layer.update()
for c in [cab,ctrl,stand,rear]:
    for ob in list(c.objects):
        if ob not in (asset,base,pivot):
            world=ob.matrix_world.copy()
            ob.parent=base if ob in base_details else pivot
            ob.matrix_world=world
bpy.context.view_layer.update()

assert base.parent==asset and top.parent==pivot and pivot.parent==base
assert all(ob.parent==pivot for c in (cab,ctrl,rear) for ob in c.objects if ob!=asset)
assert all(ob.parent==base for ob in base_details)
assert (top.matrix_world.translation-pivot.matrix_world.translation).length<1e-7
test=(display.matrix_world.translation.copy(),base.matrix_world.copy())
dome_mark=Vector((0,dome_r*MM,(dome_top-pivot_z)*MM))
dome_rest=top.matrix_world@dome_mark
pivot.rotation_euler.x=.1  # arbitrary nonzero QA pose, not a limit
bpy.context.view_layer.update()
assert (display.matrix_world.translation-test[0]).length>.001 and base.matrix_world==test[1]
assert ((top.matrix_world@dome_mark)-dome_rest).length>.001
assert (top.matrix_world.translation-pivot.matrix_world.translation).length<1e-7
pivot.rotation_euler.x=0

bpy.context.view_layer.update()
bounds=model_bounds()
ext=[b-a for a,b in bounds]
print('MODEL BOUNDS, mm:', [(round(a/MM,4),round(b/MM,4)) for a,b in bounds], flush=True)
assert all(abs(ext[i]-d)<.00002 for i,d in enumerate((.420,.426,.422))), bounds
assert abs(bounds[2][0])<1e-7
tris=0
for c in [cab,ctrl,stand,rear]:
    for ob in c.objects:
        if ob.type=='MESH':
            tris+=sum(max(0,len(p.vertices)-2) for p in ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.polygons)
print('EVALUATED TRIANGLES:',tris,flush=True)
for coll in [cab,ctrl,stand,rear]:
    for ob in coll.objects:
        if ob.type=='MESH' and len(ob.data.polygons)>3000:
            print('DENSE:',ob.name,len(ob.data.polygons),flush=True)


def aim(ob,point):
    ob.rotation_euler=(Vector(point)-ob.location).to_track_quat('-Z','Y').to_euler()


def area(name,loc,w,size,point=(0,.02,.2),spec=1):
    d=bpy.data.lights.new(name,'AREA')
    d.energy,d.shape,d.size=w,'DISK',size
    d.specular_factor=spec
    ob=link(name,d,studio)
    ob.location=loc
    aim(ob,point)


ground=mat('Review floor · neutral slate', (113,117,119),.89)
mesh('Review floor',[(-80000,-80000,-.25),(80000,-80000,-.25),(80000,80000,-.25),(-80000,80000,-.25)],
     [(0,1,2,3)],ground,studio,normals=False)
area('Neutral key',(-.65,-.40,.92),40,.72,spec=.28)
area('Neutral fill',(.63,-.33,.47),18,.58,spec=.22)
area('Neutral rear fill',(.04,.70,.89),37,.62,spec=.38)
area('Broad glass reflection',(.49,-.74,.38),5,.66,(0,-.15,.25),spec=.65)
area('Low rear bounce',(.13,.63,.27),3,.48,(0,.21,.116),spec=.18)
area('Low side bounce',(-.54,-.07,.13),1.7,.36,(0,0,.04),spec=.13)
scene.world=bpy.data.worlds.new('Neutral environment')
scene.world.use_nodes=True
scene.world.node_tree.nodes.get('Background').inputs[0].default_value=(.36,.36,.36,1)
scene.world.node_tree.nodes.get('Background').inputs[1].default_value=.36


def camera(name,loc,target,size):
    data=bpy.data.cameras.new(name)
    data.type,data.ortho_scale='ORTHO',size
    data.lens=55
    ob=link(name,data,studio)
    ob.location=loc
    aim(ob,target)
    return ob


views={
    'front':camera('01 Front',(0,-3,.266),(0,0,.211),.53),
    'left-side':camera('02 Left side',(-30,.054,1.70),(0,.054,.211),.54),
    'top':camera('03 Top',(0,.054,1.45),(0,.054,0),.53),
    'three-quarter':camera('04 Front left three-quarter',(-.80,-1.19,.65),(0,.035,.214),.60),
    'screen-edge':camera('05 Screen edge · recessed seal',(-.46,-.84,.23),(-.143,-.147,.136),.123),
    'stand-joint':camera('06 Stand · shallow dome and cradle',(-1.12,.26,.205),(0,.003,.052),.258),
    'rear-port':camera('07 Rear port · IEC and HD-15',(.07,.80,.193),(0,.225,.118),.270),
    'vent-field':camera('08 Vents · rear deck, shoulder and rib',(-.30,.54,.69),(-.028,.143,.312),.236),
}
views['top'].rotation_euler=(0,0,0)
views['stand-joint'].data.clip_start=.01
scene.render.engine='CYCLES'
scene.cycles.samples=40
scene.cycles.use_denoising=True
scene.render.resolution_x=1000
scene.render.resolution_y=1000
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGB'
scene.view_settings.view_transform='AgX'
scene.camera=views['three-quarter']

for ob in studio.objects:
    if ob.type=='MESH':
        ob.hide_set(True)

for screen in bpy.data.screens:
    for space in (a.spaces.active for a in screen.areas if a.type=='VIEW_3D'):
        space.region_3d.view_rotation=scene.camera.rotation_euler.to_quaternion()
        space.region_3d.view_distance=.8
        space.region_3d.view_location=(0,.04,.21)
        space.clip_start=.002
        space.shading.color_type='MATERIAL'
        space.overlay.show_extras=False
        space.overlay.show_floor=False
        space.overlay.show_axis_x=False
        space.overlay.show_axis_y=False

out=ROOT/'renders/final'
out.mkdir(exist_ok=True,parents=True)
scene.render.filepath='//renders/final/three-quarter.png'
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'dell-m780.blend'))
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
for name,cam in views.items():
    if args and name not in args:
        continue
    scene.camera=cam
    scene.render.filepath=str(out/(name+'.png'))
    bpy.ops.render.render(write_still=True)
