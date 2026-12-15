"""Build the NES-001 exterior draft in a new Blender scene; no rendering.

The saved draft also has hand corrections outside this generator. Build to an
alternate file with `blender -b --python build_draft.py -- /path/to/test.blend`
to preserve them.
"""
import math
from pathlib import Path
import sys
import tempfile
import xml.etree.ElementTree as ET

import bmesh
import bpy
from mathutils import Matrix, Vector


HERE = Path(__file__).resolve().parent
OUT = Path(sys.argv[sys.argv.index('--') + 1]).resolve() if '--' in sys.argv else HERE.parent / 'NES-001_draft.blend'
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.name = 'Computeum | NES-001 exterior draft'
scene.unit_settings.system = 'METRIC'
scene.unit_settings.length_unit = 'MILLIMETERS'
scene.unit_settings.scale_length = 1


def collection(name):
    col = bpy.data.collections.new(name)
    scene.collection.children.link(col)
    return col


shell = collection('01 | Two-tone enclosure')
door = collection('02 | Cartridge flap and bay')
front = collection('03 | Front controls and controller sockets')
io = collection('04 | Rear RF and right-side AV')
bottom = collection('05 | Underside')
work = collection('Temporary cutters')


def move(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj


def empty(name, col, loc=(0, 0, 0)):
    obj = bpy.data.objects.new(name, None)
    col.objects.link(obj)
    obj.location = loc
    obj.empty_display_type = 'PLAIN_AXES'
    obj.empty_display_size = 10
    return obj


root = empty('NES-001 | asset origin at foot plane', shell)
root['stage'] = 'Draft / exterior only'
root['nominal size (mm)'] = '256 W × 203.2 D × 89 H (feet and button projection included)'
root['orientation'] = 'X = width; front = −Y; Z up'
hinge = empty('Flap pivot | rotate local X to inspect', door, (-20, -62.2, 87.8))
hinge['draft inspection'] = 'Closed at 0°. Try −65° about local X; not a measured stop or a finished rig.'


def linear(c):
    return c / 12.92 if c < .04045 else ((c + .055) / 1.055)**2.4


def material(name, hex_color, roughness=.65, metal=0):
    rgba = tuple(linear(int(hex_color[i:i+2], 16)/255) for i in (0, 2, 4)) + (1,)
    m = bpy.data.materials.new(name)
    m.diffuse_color = rgba
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = rgba
    p.inputs['Roughness'].default_value = roughness
    p.inputs['Metallic'].default_value = metal
    return m


light = material('ABS | warm light grey', 'C8C5BD')
lower = material('ABS | medium warm grey', '7F7D7B')
button = material('ABS | button grey', 'A4A19B', .52)
char = material('ABS | charcoal stripe', '252427', .51)
black = material('ABS | socket moulding', '39373A')
shadow = material('Recess | deep neutral', '181719', .86)
bay_grey = material('ABS | bay liner draft', '777471')
rubber = material('Rubber | feet', '333132', .87)
ink = material('Ink | console red', 'A92F34', .73)
led = material('Tinted lens | power off', '531C22', .29)
silver = material('Jack | plated metal', 'DBD7C7', .29, .7)
red = material('RCA | audio red', 'BA2828')
yellow = material('RCA | video yellow', 'DCAC35')
paper = material('Underside label | placeholder stock', '3B3938', .85)
label_ink = material('Underside label | print', 'B5B1A7', .85)


def activate(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def apply(obj, mod):
    activate(obj)
    bpy.ops.object.modifier_apply(modifier=mod.name)


def mesh(name, verts, faces, col, mat=None, center=True):
    pivot = (sum((Vector(p) for p in verts), Vector()) / len(verts)) if center else Vector()
    data = bpy.data.meshes.new(name)
    data.from_pydata([Vector(v) - pivot for v in verts], [], faces)
    bm = bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(data)
    bm.free()
    data.update()
    if mat:
        data.materials.append(mat)
    obj = bpy.data.objects.new(name, data)
    col.objects.link(obj)
    obj.location = pivot
    return obj


def loft(name, a, b, col, mat=None):
    n = len(a)
    return mesh(name, a+b, [tuple(reversed(range(n))), tuple(range(n, 2*n))] +
                [(i, (i+1)%n, (i+1)%n+n, i+n) for i in range(n)], col, mat)


def box(name, x1, x2, y1, y2, z1, z2, col, mat=None, bevel=0):
    def ring(z):
        return [(x1,y1,z),(x2,y1,z),(x2,y2,z),(x1,y2,z)]
    obj = loft(name, ring(z1), ring(z2), col, mat)
    return edge(obj, bevel) if bevel else obj


def edge(obj, amt, segments=2):
    b = obj.modifiers.new('Draft moulded edge', 'BEVEL')
    b.width = amt
    b.segments = segments
    b.limit_method = 'ANGLE'
    b.harden_normals = True
    for p in obj.data.polygons:
        p.use_smooth = True
    n = obj.modifiers.new('Keep panel normals flat', 'WEIGHTED_NORMAL')
    n.keep_sharp = True
    n.weight = 35
    return obj


def join(seq, name):
    activate(seq[0])
    for obj in seq[1:]:
        obj.select_set(True)
    if len(seq) > 1:
        bpy.ops.object.join()
    seq[0].name = name
    return seq[0]


def subtract(obj, cutters):
    cut = join(cutters, 'Boolean cutter')
    b = obj.modifiers.new('Recesses', 'BOOLEAN')
    b.object = cut
    b.operation = 'DIFFERENCE'
    b.solver = 'EXACT'
    apply(obj, b)
    bpy.data.objects.remove(cut, do_unlink=True)


def print_text(name, string, at, axis, width, col, mat=ink):
    # Local X reads right; local Y reads up on the printed face.
    rot = {'front': (90, 0, 0), 'back': (90, 0, 180), 'right': (90, 0, 90),
           'bottom': (180, 0, 0)}[axis]
    d = bpy.data.curves.new(name, 'FONT')
    d.body = string
    d.align_x = 'CENTER'
    d.align_y = 'CENTER'
    d.resolution_u = 4
    d.materials.append(mat)
    obj = bpy.data.objects.new(name, d)
    col.objects.link(obj)
    bpy.context.view_layer.update()
    d.size *= width / obj.dimensions.x
    activate(obj)
    bpy.ops.object.convert(target='MESH')
    obj.location = at
    obj.rotation_euler = tuple(math.radians(v) for v in rot)
    return obj


def front_profile(name, outline, y1, y2, col, mat=None):
    return loft(name, [(x,y1,z) for x,z in outline], [(x,y2,z) for x,z in outline], col, mat)


def circle(h, v, radius, sides=20):
    return [(h+radius*math.cos(i*math.tau/sides), v+radius*math.sin(i*math.tau/sides))
            for i in range(sides)]


# Photo and patent layout. Build in mm, then convert to metre-space before save.
F, B = -99.2, 100.8
stripe_l, stripe_r = 53.7, 95.4
flap_l, flap_y, flap_z = -94.5, -62.0, 54.2
split = 46.7


def rect(x1, x2, y1, y2, z):
    return [(x1,y1,z), (x2,y1,z), (x2,y2,z), (x1,y2,z)]


def upper(name, a, b, mat):
    return loft(name, rect(max(a,-128), min(b,128), F, B, split+.45),
                rect(max(a,-127.15), min(b,127.15), F+.4, B-.4, 89), shell, mat)


hood = upper('Upper shell | light ABS main moulding', -128, stripe_l, light)
subtract(hood, [box('Door wrap opening', flap_l, stripe_l+1, F-5, flap_y, flap_z, 92, work)])
edge(hood, .86, 3)
edge(upper('Upper shell | right shoulder', stripe_r+.25,128,light), .86, 3)
stripe = upper('Charcoal trim | crown, front and rear', stripe_l+.22, stripe_r, char)
subtract(stripe, [box('Vent bed',stripe_l+1.25,stripe_r-1.25,-61.7,62.2,83.5,94,work)])
# Short mould lines on the trim, independent of the vent row.
for n, y in enumerate((-80.2, 81.0), 1):
    subtract(stripe, [box('Trim relief',stripe_l-1,stripe_r+1,y-.23,y+.23,88.55,91,work)])
edge(stripe, .5)
rib_objs = []
for i in range(21):
    y = -59.7 + i*5.98
    rib_objs.append(box('Vent rib',stripe_l+.92,stripe_r-.92,y-1.75,y+1.75,83.62,88.68,shell,light))
edge(join(rib_objs, 'Top grille | 21 transverse ribs, draft pitch'), .4)
box('Vent pocket | dark backing',stripe_l+1.48,stripe_r-1.48,-61.48,61.98,83.53,83.83,shell,shadow)
box('Shell split | dark joining land',-127.3,127.3,F+.55,B-.55,46.35,47.45,shell,shadow,.25)

# Real aperture with a deliberately short blind recess. No representational internals.
# The cut roof/front region is longer than the wrap flange thickness; use a broad sill,
# plain side returns and a shadow stop under the rear roof edge.
box('Cartridge bay | sill',flap_l+.4,stripe_l-.25,F+.58,-56.8,flap_z-.32,flap_z+2.7,door,light,.48)
box('Cartridge bay | left return',flap_l+.43,flap_l+5.1,F+1.3,-56.7,flap_z+1.0,86.16,door,bay_grey,.45)
box('Cartridge bay | right return',stripe_l-4.8,stripe_l-.35,F+1.3,-56.7,flap_z+1.0,86.16,door,bay_grey,.45)
box('Cartridge bay | broad throat floor',flap_l+4.9,stripe_l-4.6,F+5.1,-57,56.7,61.3,door,bay_grey,.55)
box('Cartridge bay | blind opening shadow (extent not measured)',flap_l+4.85,stripe_l-4.55,-63.25,-61.8,60.4,87,door,shadow,.25)
box('Cartridge bay | simple upper reveal',flap_l+4.85,stripe_l-4.55,-65.7,-61.6,81.2,87.0,door,bay_grey,.35)

def wrap(x):
    return [(x,y,z) for y,z in [(F+.26,54.9),(F+.26,87.70),(F+1.35,88.83),
            (-62.66,88.83),(-62.66,85.92),(F+3.26,85.92),(F+3.26,54.9)]]


flap_parts = [edge(loft('Cartridge flap | L-profile cover',wrap(flap_l+.57),wrap(stripe_l-.43),door,light),.62,3),
              box('Cartridge flap | finger lip',-30.5,-.2,F-.49,F+1.15,54.87,56.06,door,light,.45)]

# Lower shell: wide at seam, sloped in X towards the floor; side walls almost vertical in Y.
# Keep a flat band above the taper as in the patent front elevation.
verts = [*rect(-113,113,F+.45,B-.45,3.3), *rect(-128,128,F,B,35.5), *rect(-128,128,F,B,split)]
faces = [(3,2,1,0),(8,9,10,11)] + [(a+i,a+(i+1)%4,a+4+(i+1)%4,a+4+i) for a in (0,4) for i in range(4)]
pan = mesh('Lower shell | tapered base with external pockets',verts,faces,shell,lower)
cuts = [box('Control pocket',-101.2,-24.5,F-2,F+2.55,14.4,44.6,work),
        box('Front port trim inset',stripe_l-.05,stripe_r+.1,F-2,F+3.1,-1,47,work),
        box('Rear connector well',48.5,109.5,B-6.85,B+3,-1,34.8,work),
        box('Rear lower notch',-30,-13,B-5.4,B+2,-1,13.6,work),
        box('Right AV well',118.9,131,20.5,79.4,13.0,34.9,work),
        box('Right base opening',108,131,-38,-22,-1,12.3,work),
        box('Left base opening',-131,-108,-3,13,-1,11.7,work)]
for sign, ys in [(-1,(-31,)), (1,(-12,39))]:
    x1, x2 = (85,131) if sign==1 else (-131,-85)
    for y0 in ys:
        for i in range(5):
            y = y0+i*4.0
            cuts.append(box('Lower edge vent',x1,x2,y-.92,y+.92,-1,6.5,work))
subtract(pan, cuts)
edge(pan, .74, 3)

# Front controls and two seven-contact, keyed NES sockets.
box('Control bay | inset backing',-101.08,-24.62,F+1.86,F+2.62,14.52,44.48,front,lower,.28)
for x, name in [(-74.4,'POWER'),(-45.0,'RESET')]:
    box(f'{name} | dark button well',x-13.6,x+13.6,F+.9,F+2.1,17.2,33.35,front,shadow,.9)
    box(f'{name} | button cap',x-12.3,x+12.3,-102.4,F+1.42,18.1,32.45,front,button,1.38)
    print_text(f'{name} | draft legend',name,(x,-102.425,21.7),'front',19.3,front)
box('Power indicator | square well',-95.2,-89.3,F+1.01,F+2.15,20.4,26.3,front,shadow,.44)
box('Power indicator | dark red lens',-94.44,-90.06,F+.72,F+1.1,21.15,25.55,front,led,.25)

# PH-004 and D299,726 fig. 3: a short number lip under the shell seam,
# stepping back onto the continuous recessed stripe around both ports.
label_z0, label_z1 = split-4.44, split-.04
label_y, label_back = F+.01, F+.74
plate_top = split-.40
label_l, label_r = stripe_l+.22+.8, stripe_r-.8
label_outline = [(label_l+.28,label_z0),(label_r-.28,label_z0),
                 (label_r,label_z0+.28),(label_r,label_z1-.16),(label_r-.16,label_z1),
                 (label_l+.16,label_z1),(label_l,label_z1-.16),(label_l,label_z0+.28)]
edge(front_profile('Controller stripe | top panel',label_outline,label_y,label_back,front,char),.13)
plate = box('Controller stripe | lower panel',stripe_l+.22,stripe_r,F+.51,F+3.95,3.45,plate_top,front,char)

# Match the proportions of the existing red numeral artwork; same height and baseline.
numeral_outlines = [
    [(-.5,.8),(.02,1),(.5,1),(.5,0),(.03,0),(.03,.72),(-.5,.63)],
    [(-.5,1),(.36,1),(.5,.88),(.5,.53),(.36,.42),(-.26,.42),(-.26,.23),
     (.5,.23),(.5,0),(-.5,0),(-.5,.52),(-.38,.65),(.26,.65),(.26,.77),(-.5,.77)],
]
numeral_height = 2.9
numeral_base = (label_z0+label_z1-numeral_height)/2
plate_cuts = []
for i, x in enumerate((64.1,84.9),1):
    profile = [(x-6.0,13),(x+5.95,13),(x+7.45,15.1),(x+7.45,29.0),
               (x+1.8,35.2),(x-3.9,35.2),(x-7.45,32.6),(x-7.45,15.3)]
    outer = [(x+(a-x)*1.18,24+(z-24)*1.12) for a,z in profile]
    socket = front_profile(f'Controller {i} | keyed collar',outer,F-.15,F+1.6,front,black)
    subtract(socket, [front_profile('Collar bore',profile,F-1,F+2.05,work)])
    edge(socket,.52)
    insert = front_profile(f'Controller {i} | seven recessed contacts',profile,F+.75,F+2.35,front,shadow)
    holes = [front_profile('Contact recess',circle(x+dx,z,1.48,12),F+.1,F+1.78,work)
             for dx,zs in [(-2.35,(17.4,21.7,26.0,30.3)),(2.25,(17.4,21.7,26.0))] for z in zs]
    subtract(insert, holes)
    edge(insert,.23)
    # Through-cut with a small clearance around the collar, not just its contact bore.
    aperture = [(x+(a-x)*1.016,24+(z-24)*1.016) for a,z in outer]
    plate_cuts.append(front_profile('Stripe socket aperture',aperture,F-1,F+4.4,work))
    width = (1.75,3.8)[i-1]
    mesh(f'Controller {i} | numeral',
         [(x+u*width,label_y-.03,numeral_base+v*numeral_height) for u,v in numeral_outlines[i-1]],
         [tuple(range(len(numeral_outlines[i-1])))[::-1]],front,ink)
subtract(plate, plate_cuts)
edge(plate,.32)

# Rear and side connectors. Rings are actual blind-socket silhouettes with backing.
def tubular(name, h, v, axis, depth1, depth2, outer, inner, mat, sides=20):
    def point(dep, r, i):
        t = i*math.tau/sides
        a,b = h+r*math.cos(t), v+r*math.sin(t)
        return (a,dep,b) if axis == 'back' else (dep,a,b)
    vs = [point(d,r,i) for d,r in [(depth1,outer),(depth2,outer),(depth2,inner),(depth1,inner)]
          for i in range(sides)]
    fs = [(j*sides+i,j*sides+(i+1)%sides,((j+1)%4)*sides+(i+1)%sides,((j+1)%4)*sides+i)
          for j in range(4) for i in range(sides)]
    return edge(mesh(name, vs, fs,io,mat),.16)


box('Rear I/O | inset fascia',48.67,109.33,B-7.12,B-6.45,3.4,34.48,io,lower,.46)
box('Rear power input | dark square surround',94.7,105.35,B-6.55,B-5.72,21.9,33.3,io,shadow,.68)
tubular('Rear | AC adapter barrel socket',100.05,27.4,'back',B-5.75,B-3.9,4.18,2.95,black)
tubular('Rear | AC adapter centre contact',100.05,27.4,'back',B-5.9,B-4.85,1,.66,silver,12)
box('Rear CH 3 / CH 4 | recessed switch surround',76.5,87.5,B-6.5,B-5.63,23.2,30.5,io,shadow,.48)
box('Rear CH 3 / CH 4 | slider',79.8,85.5,B-5.75,B-4.85,24.0,29.6,io,black,.42)
for x in (81.1,82.65,84.2):
    box('Switch grip',x-.17,x+.17,B-5.05,B-4.54,24.65,29,io,shadow,.11)
tubular('Rear | RF output ring',63.85,27.35,'back',B-6.37,B-3.45,4.76,2.34,silver,24)
box('Rear | RF socket shadow',61.4,66.3,B-6.45,B-6.33,24.9,29.8,io,shadow,.1)
for x,z,t,w in [(100.05,16.8,'AC ADAPTER',13.8),(82,16.8,'CH3  CH4',12.1),(63.85,16.8,'RF SWITCH',14.5)]:
    print_text('Rear legend | '+t,t,(x,B-6.42,z),'back',w,io)

box('Right A/V | recessed fascia',118.7,119.35,21,79,13.45,34.52,io,lower,.44)
for y, label, m in [(43.5,'AUDIO',red),(62.7,'VIDEO',yellow)]:
    tubular(label+' | RCA collar',y,26.3,'right',119.24,122.05,4.86,3.46,silver,24)
    tubular(label+' | RCA insert',y,26.3,'right',119.38,122.19,3.54,1.60,m,20)
    box(label+' | socket shadow',119.31,119.54,y-1.85,y+1.85,24.45,28.15,io,shadow,.28)
    print_text('Right legend | '+label,label,(119.39,y,17.9),'right',12.0,io)

# Underside broad mouldings and placeholders, using patent fig. 6 for arrangement.
for n, (x,y) in enumerate([(x,y) for y in (-71.8,73.2) for x in (-99.2,99.2)],1):
    edge(loft(f'Foot {n} | rubber',[(a,b,0) for a,b in circle(x,y,7.9,24)],
              [(a,b,3.5) for a,b in circle(x,y,8.5,24)],bottom,rubber),.7)
box('Underside | low cover surround',-66,23,-45,11,2.3,3.6,bottom,lower,.48)
box('Underside | accessory cover silhouette',-63,20,-42.4,8.7,1.94,2.65,bottom,black,.48)
box('Underside | accessory cover face',-61.95,18.95,-41.35,7.65,1.68,2.12,bottom,lower,.39)
box('Underside | cover grip inset',-34.7,1.9,-25.2,-10.1,1.62,1.82,bottom,bay_grey,.4)
box('Underside | data label region',3.3,75.7,33.6,77.1,3.12,3.65,bottom,paper,.55)
box('Underside | secondary label region',-94,-36.9,21,46.0,3.14,3.65,bottom,paper,.47)
box('Underside | serial label placeholder',-80.6,-36.9,54,72.7,3.11,3.65,bottom,button,.43)
print_text('Underside | model identifier','MODEL NO. NES-001',(39.5,59.6,3.075),'bottom',49,bottom,label_ink)


def door_wordmark():
    # The supplied SVG is a composite; match the print rather than apply the retail lockup whole.
    import addon_utils
    addon_utils.enable('io_curve_svg', default_set=False)
    file = HERE.parent / 'reference/logos/NES_logo.svg'
    ns = '{http://www.w3.org/2000/svg}'
    out = []
    for group_id, label, width, height, xleft, zbase in [('g48','Nintendo',40.4,5.9,-88.5,69.2),
                                                       ('g76','Entertainment System',78.3,4.15,-88.5,62.4)]:
        tree = ET.parse(file)
        svg = tree.getroot()
        ET.register_namespace('',ns[1:-1])
        group = next(g for g in svg if g.get('id')==group_id)
        for item in list(svg):
            if item is not group:
                svg.remove(item)
        for item in list(group):
            if item.get('id') in {'path76','path50'}:
                group.remove(item)
        with tempfile.TemporaryDirectory() as tmp:
            filename = str(Path(tmp) / 'door_print.svg')
            tree.write(filename)
            before = set(bpy.data.objects)
            assert bpy.ops.import_curve.svg(filepath=filename) == {'FINISHED'}
            objs = sorted(set(bpy.data.objects)-before,key=lambda obj: obj.name)
        assert objs, f'No marking paths imported: {label}'
        for obj in objs:
            obj.data.resolution_u = 6
            move(obj,door)
        bpy.context.view_layer.update()
        matrices = {obj: obj.matrix_world.copy() for obj in objs}
        points = [matrices[obj] @ Vector(co) for obj in objs for co in obj.bound_box]
        x0,x1 = min(v.x for v in points),max(v.x for v in points)
        y0,y1 = min(v.y for v in points),max(v.y for v in points)
        s = Matrix.Diagonal((width/(x1-x0), height/(y1-y0), 1, 1))
        trans = Matrix.Translation((xleft,F+.215,zbase)) @ Matrix.Rotation(math.pi/2,4,'X') @ \
                s @ Matrix.Translation((-x0,-y0,0))
        for obj in objs:
            activate(obj)
            bpy.ops.object.convert(target='MESH')
            obj.matrix_world = trans @ matrices[obj]
            bpy.ops.object.transform_apply(location=False,rotation=True,scale=True)
            obj.data.materials.clear()
            obj.data.materials.append(ink)
            for p in obj.data.polygons:
                p.material_index = 0
        obj = join(objs, 'SVG door print | '+label)
        obj['source'] = f'reference/logos/NES_logo.svg : {group_id}; adapted to photographed imprint'
        out.append(obj)
    return out


flap_parts += door_wordmark()
bpy.data.collections.remove(work)
for c in list(scene.collection.children):
    if not c.objects and not c.children:
        bpy.data.collections.remove(c)

for obj in list(scene.objects):
    obj.location *= .001
    if obj.type == 'MESH':
        obj.data.transform(Matrix.Scale(.001, 4))
        for m in obj.modifiers:
            if m.type == 'BEVEL':
                m.width *= .001
    elif obj.type == 'EMPTY':
        obj.empty_display_size *= .001

bpy.context.view_layer.update()
for obj in list(scene.objects):
    if obj != root:
        parent = hinge if obj in flap_parts else root
        mat = obj.matrix_world.copy()
        obj.parent = parent
        obj.matrix_world = mat

scene['source basis'] = 'Evan-Amos NES-001 photos and US design patent D299,726; see model/NOTES.md'
scene['scope'] = 'Exterior only. Cartridge recess and hinge pivot are intentionally approximate.'
activate(hinge)
bpy.ops.object.select_all(action='DESELECT')
for screen in bpy.data.screens:
    for a in screen.areas:
        if a.type == 'VIEW_3D':
            v = a.spaces.active
            v.clip_start = .0003
            v.clip_end = 20
            v.overlay.show_floor = False
            v.overlay.show_axis_x = False
            v.overlay.show_axis_y = False
            v.overlay.show_extras = False
            v.shading.color_type = 'MATERIAL'
            v.shading.show_cavity = True
            v.shading.cavity_type = 'BOTH'
            v.region_3d.view_location = (0,0,.043)
            v.region_3d.view_distance = .48
            v.region_3d.view_rotation = Vector((.195,-.355,.255)).to_track_quat('Z','Y')
            v.region_3d.view_perspective = 'ORTHO'

bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(OUT), compress=True)
