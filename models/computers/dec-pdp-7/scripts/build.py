"""DEC PDP-7 (1964-65), basic factory 3-bay cabinet with the curved operator table - procedural build.

Run:  /Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup \
          --python <ROOT>/scripts/build.py
Rebuilds every PDP7_ datablock, renders the panel legends into textures/pdp7_atlas.png and saves
dec-pdp-7.blend.  No Teletype, chair or option bays.

Sizes (mm) come from reference/SPECS.md, which in turn quotes DEC's Users Handbook F-75 (Fig 2, Fig 3)
and Maintenance Manual F-77A (Table 1-3, Fig 2-1, Fig 2-2):
  * cabinet 69-1/8 H x 61-3/4 W; bays 1 and 3 are 27-1/16 deep, bay 2 projects to 33-9/32
  * table 68-15/16 wide, top 27-7/16 above the floor, 8-sided outline measured off the floor plan
  * console and indicator panel lamp/switch counts and spacing from the manual figures (10.44 mm pitch)
  * bay-2 stack heights are measured off photos (+-25 mm); the top louvres are assumed (no reference)

Frame: x right as the operator sees it, y away from the operator (rear doors at +y), z up, floor at
z = 0, metres.  The cabinet body is centred on the origin; bay 2 and the table extend toward -y.
PDP7_Root is the parent to move.  Doors have their origins on the hinge edge; every console switch
is its own object with its origin on the pivot (rotate about local x).
"""
import bpy, math, os, random
from mathutils import Vector

ROOT = '/Volumes/Extreme Pro/Projects/Virtual iMac/models/computers/dec-pdp-7'
TEX = ROOT + '/textures'
BLEND = ROOT + '/dec-pdp-7.blend'
ATLAS_PATH = TEX + '/pdp7_atlas.png'
PFX = 'PDP7_'
MM = 0.001
IN = 25.4
FONTS = '/System/Library/Fonts/Supplemental/'

# ------------------------------------------------------------------ cabinet (mm)
H = 69.125 * IN             # 1755.8
W = 61.75 * IN              # 1568.5
END_T = 27.0                # removable end panels (1-1/16")
BAY_W = (W - 2 * END_T) / 3  # 504.8
D = 27.0625 * IN            # body depth of bays 1 and 3
PROJ = 33.28125 * IN - D    # bay 2 stands 158 mm proud
YF, YR = -D / 2, D / 2
YF2 = YF - PROJ             # structural front of bay 2
YP = YF2 - 3.0              # front face of the bay-2 rack panels
HW = W / 2
BX = BAY_W / 2              # half bay
PW = 19.0 * IN              # rack panel width (482.6)
PX = PW / 2
HEAD = 15.0                 # top frame rail
Z_BODY = 64.0               # underside of the body (casters below)
Z_RAIL = 84.0               # top of the base rail
Z_DOOR0 = 95.0
DOOR_T = 20.0
GAP = 3.0
PANEL_H = 5.25 * IN         # indicator / blank header panels of bays 1 and 3

# bay 2, z of each boundary
Z_TABLE = 27.4375 * IN      # table top (696.9)
TABLE_T = 38.0
Z_CON1 = Z_TABLE + 8.75 * IN        # console top
Z_RDR1 = Z_CON1 + 7.5 * IN          # reader top
Z_BLK1 = Z_RDR1 + 10.0 * IN         # blank panel top
Z_NAME1 = Z_BLK1 + 1.75 * IN        # nameplate top; the punch recess runs from here to the header
Z_KICK0, Z_KICK1 = 40.0, 205.0
DECTAPE = True     # fill the 10" slot above the reader with a Type 555 dual DECtape (else a blank panel)
LV_X, LV_Y0, LV_Y1, LV_D = 180.0, 40.0, 280.0, 12.0   # louvre pocket: half width, y extent, depth

# table outline, inches: x from the cabinet's left end, y forward of the front of bays 1 and 3
TABLE_IN = [(16.3, PROJ / IN + 0.12), (-3.6, 19.5), (4.2, 34.2), (16.3, 27.5),
            (45.45, 27.5), (57.55, 34.2), (65.35, 19.5), (45.45, PROJ / IN + 0.12)]
TABLE_R = [5.0, 15.0, 15.0, 100.0, 100.0, 15.0, 15.0, 5.0]

# ------------------------------------------------------------------ console / indicator layout (mm)
PITCH = 10.44
CON_H = 8.75 * IN
R1, R2, R3, R4, R5, RK = 32.0, 56.0, 80.0, 104.0, 131.0, 180.0   # rows, down from the panel top
XL, XR = 56.0, 278.5        # left 18-wide block, right 15-wide block
X_LINK, X_INSTR = 267.5, 393.3
STATES = [('FETCH', 313.5), ('DEFER', 334.5), ('EXECUTE', 356.0), ('BREAK', 376.7)]
PAIRS = [('TRAP', 198.0), ('EXTEND', 234.0), ('PUNCH FEED', 279.0), ('SINGLE STEP', 315.5),
         ('SINGLE INST', 352.0), ('REPEAT', 388.0), ('POWER', 425.0)]
KEYS = [('START', 60.7, None), ('STOP', 97.0, None), ('CONTINUE', 133.0, None),
        ('EXAMINE', 169.0, 'EXAMINE\nNEXT'), ('DEPOSIT', 205.0, 'DEPOSIT\nNEXT'), ('READ - IN', 242.0, None)]
X_KNOB1, X_KNOB2, X_LOCK = 311.0, 359.0, 431.0

IND_H = PANEL_H
I1, I2, I3 = 41.5, 66.5, 91.5
IX = 51.3

FASCIA = (232, 231, 224)
INK = (28, 28, 30)
ORANGE = (214, 104, 44)

RNG = random.Random(7)


def bits(n, p=0.45):
    return [RNG.random() < p for _ in range(n)]


LIT = {'MB': bits(18), 'AC': bits(18), 'MQ': bits(18, 0.2), 'PC': bits(15), 'MA': bits(15),
       'STATUS': [False, True, True], 'INSTR': bits(4), 'FETCH': [True], 'DEFER': [False],
       'EXECUTE': [False], 'BREAK': [False],
       'BREAK_STARTED': bits(16, 0.12), 'CHANNEL_ON': bits(16, 0.3), 'TT_BUFFER': bits(8),
       'PTP_BUFFER': bits(8, 0.3), 'PTR_BUFFER': bits(18, 0.35)}


# ==================================================================== mesh helpers
def basis(axis):
    a = Vector(axis).normalized()
    t = Vector((0, 0, 1)) if abs(a.z) < 0.9 else Vector((1, 0, 0))
    u = t.cross(a).normalized()
    return a, u, a.cross(u)


class MB:
    """Mesh builder; vertices in mm in the root frame, converted to metres about an origin."""

    def __init__(s):
        s.v, s.f, s.fm, s.fs, s.mats, s.uv = [], [], [], [], [], {}

    def mi(s, mat):
        if mat not in s.mats:
            s.mats.append(mat)
        return s.mats.index(mat)

    def loop(s, pts):
        i0 = len(s.v)
        s.v.extend(Vector(p) for p in pts)
        return list(range(i0, i0 + len(pts)))

    def face(s, idx, mat, smooth=False, uv=None):
        if uv is not None:
            s.uv[len(s.f)] = list(uv)
        s.f.append(list(idx))
        s.fm.append(s.mi(mat))
        s.fs.append(smooth)

    def poly(s, pts, mat, toward, uv=None, smooth=False):
        """A planar polygon wound so that its normal points along `toward`."""
        pts = [Vector(p) for p in pts]
        n = Vector((0, 0, 0))
        for i in range(len(pts)):
            n += pts[i].cross(pts[(i + 1) % len(pts)])
        if n.dot(Vector(toward)) < 0:
            pts = pts[::-1]
            uv = uv[::-1] if uv is not None else None
        s.face(s.loop(pts), mat, smooth, uv)

    def box(s, x0, x1, y0, y1, z0, z1, mat, fm=None, skip=(), inward=False):
        """Axis-aligned box; fm overrides the material per face ('-x', '+x', '-y', '+y', '-z', '+z')."""
        fm = fm or {}
        i = s.loop([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                    (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)])
        faces = {'-z': [0, 3, 2, 1], '+z': [4, 5, 6, 7], '-y': [0, 1, 5, 4],
                 '+y': [2, 3, 7, 6], '-x': [0, 4, 7, 3], '+x': [1, 2, 6, 5]}
        for k, f in faces.items():
            if k in skip:
                continue
            f = [i[j] for j in f]
            s.face(f[::-1] if inward else f, fm.get(k, mat))

    def prism(s, pts, origin, U, V, Hd, h0, h1, mat, mat0=None, mat1=None, caps=(True, True),
              smooth=False, inward=False):
        """Extrude the 2D outline pts (in the U, V plane at origin) from h0 to h1 along Hd."""
        o, U, V, Hd = Vector(origin), Vector(U), Vector(V), Vector(Hd)
        area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                   for i in range(len(pts)))
        if area * U.cross(V).dot(Hd) < 0:
            pts = pts[::-1]
        a = s.loop([o + U * p[0] + V * p[1] + Hd * h0 for p in pts])
        b = s.loop([o + U * p[0] + V * p[1] + Hd * h1 for p in pts])
        n = len(a)
        for i in range(n):
            j = (i + 1) % n
            q = [a[i], a[j], b[j], b[i]]
            s.face(q[::-1] if inward else q, mat, smooth)
        if caps[0]:
            s.face(a if inward else a[::-1], mat0 or mat)
        if caps[1]:
            s.face(b[::-1] if inward else b, mat1 or mat)

    def tube(s, c, axis, secs, n, mat, cap0=True, cap1=True, smooth=True, su=1.0, sv=1.0, mat1=None):
        """Lathe along axis from c; secs = [(h, r), ...]; r = 0 at either end closes to a point."""
        c = Vector(c)
        a, u, v = basis(axis)
        rings = []
        for h, r in secs:
            if r < 1e-6:
                rings.append(s.loop([c + a * h]))
            else:
                rings.append(s.loop([c + a * h + u * (r * su * math.cos(2 * math.pi * k / n))
                                     + v * (r * sv * math.sin(2 * math.pi * k / n)) for k in range(n)]))
        for ra, rb in zip(rings, rings[1:]):
            for k in range(n):
                j = (k + 1) % n
                if len(ra) == 1 and len(rb) == 1:
                    continue
                if len(ra) == 1:
                    s.face([ra[0], rb[j], rb[k]], mat, smooth)
                elif len(rb) == 1:
                    s.face([ra[k], ra[j], rb[0]], mat, smooth)
                else:
                    s.face([ra[k], ra[j], rb[j], rb[k]], mat, smooth)
        if cap0 and len(rings[0]) > 1:
            s.face(rings[0][::-1], mat)
        if cap1 and len(rings[-1]) > 1:
            s.face(rings[-1], mat1 or mat)

    def ball(s, c, r, mat, n=10, rings=5, axis=(0, 0, 1)):
        secs = [(r * math.sin(-math.pi / 2 + math.pi * k / rings), r * math.cos(-math.pi / 2 + math.pi * k / rings))
                for k in range(rings + 1)]
        secs[0], secs[-1] = (-r, 0.0), (r, 0.0)
        s.tube(c, axis, secs, n, mat, False, False)

    def dome(s, c, axis, r, h, mat, n=10, rings=3):
        secs = [(h * math.sin(math.pi / 2 * k / rings), r * math.cos(math.pi / 2 * k / rings)) for k in range(rings)]
        secs.append((h, 0.0))
        s.tube(c, axis, secs, n, mat, False, False)

    def build(s, name, coll, parent=None, origin=(0.0, 0.0, 0.0), smooth=35.0):
        o = Vector(origin)
        me = bpy.data.meshes.new(PFX + name)
        me.from_pydata([tuple((v - o) * MM) for v in s.v], [], s.f)
        for m in s.mats:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', s.fm)
        me.polygons.foreach_set('use_smooth', s.fs)
        if s.uv:
            uvl = me.uv_layers.new(name='UVMap')
            for fi, uvs in s.uv.items():
                for k, li in enumerate(me.polygons[fi].loop_indices):
                    uvl.data[li].uv = uvs[k]
        me.validate()
        if smooth:
            me.set_sharp_from_angle(angle=math.radians(smooth))
        me.update()
        ob = bpy.data.objects.new(PFX + name, me)
        coll.objects.link(ob)
        ob.parent = parent
        ob.location = o * MM
        return ob


def apply_mods(ob):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    nm = old.name
    bpy.data.meshes.remove(old)
    me.name = nm
    return ob


def bevel(ob, w=1.2, seg=2, angle=30.0):
    """Chamfer the hard edges so they catch a highlight; normals stay flat on the big faces."""
    for p in ob.data.polygons:
        p.use_smooth = True
    m = ob.modifiers.new('bevel', 'BEVEL')
    m.width = w * MM
    m.segments = seg
    m.limit_method = 'ANGLE'
    m.angle_limit = math.radians(angle)
    wn = ob.modifiers.new('wn', 'WEIGHTED_NORMAL')
    wn.keep_sharp = True
    wn.weight = 100
    return apply_mods(ob)


def fillet_poly(corners, radii, seg=10):
    out, n = [], len(corners)
    for i, (P, r) in enumerate(zip(corners, radii)):
        P, A, B = Vector(P), Vector(corners[i - 1]), Vector(corners[(i + 1) % n])
        if r <= 0:
            out.append((P.x, P.y))
            continue
        d1, d2 = (A - P).normalized(), (B - P).normalized()
        th = d1.angle(d2)
        t = r / math.tan(th / 2)
        T1, T2 = P + d1 * t, P + d2 * t
        C = P + (d1 + d2).normalized() * (r / math.sin(th / 2))
        a1, a2 = math.atan2(T1.y - C.y, T1.x - C.x), math.atan2(T2.y - C.y, T2.x - C.x)
        da = a2 - a1
        while da > math.pi:
            da -= 2 * math.pi
        while da < -math.pi:
            da += 2 * math.pi
        m = max(2, int(round(seg * abs(da) / (math.pi / 2))))
        for k in range(m + 1):
            a = a1 + da * k / m
            out.append((C.x + r * math.cos(a), C.y + r * math.sin(a)))
    return out


# ==================================================================== materials
def lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _bsdf(key):
    m = bpy.data.materials.new(PFX + key)
    if m.node_tree is None:
        m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    out.location = (400, 0)
    b = nt.nodes.new('ShaderNodeBsdfPrincipled')
    nt.links.new(b.outputs[0], out.inputs[0])
    return m, nt, b


def material(key, rgb, rough=0.5, metal=0.0, spec=0.5, emit=None, emit_strength=0.0):
    m, nt, b = _bsdf(key)
    b.inputs['Base Color'].default_value = tuple(lin(c) for c in rgb) + (1.0,)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    b.inputs['Specular IOR Level'].default_value = spec
    if emit:
        b.inputs['Emission Color'].default_value = tuple(lin(c) for c in emit) + (1.0,)
        b.inputs['Emission Strength'].default_value = emit_strength
    m.diffuse_color = tuple(lin(c) for c in rgb) + (1.0,)
    return m


def atlas_material(img):
    m, nt, b = _bsdf('atlas')
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = img
    tex.location = (-400, 0)
    nt.links.new(tex.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.45
    return m


def make_materials(img):
    return {
        'blue': material('blue_paint', (98, 134, 156), 0.42),          # doors, end panels, top
        'alu': material('aluminium', (196, 196, 192), 0.34, 1.0),       # frame extrusions, blank panel, bins
        'alu_dark': material('aluminium_shade', (158, 158, 152), 0.42, 1.0),
        'steel': material('stainless', (150, 146, 138), 0.3, 1.0),      # kick plate
        'chrome': material('chrome', (225, 225, 225), 0.12, 1.0),
        'fascia': material('fascia_paint', FASCIA, 0.45),               # off-white panel paint
        'black': material('black', (14, 14, 15), 0.55),
        'gloss_black': material('black_gloss', (10, 10, 11), 0.15),
        'dark': material('interior', (30, 30, 30), 0.8),
        'void': material('void_black', (5, 5, 6), 0.95, spec=0.1),       # punch / reader recesses
        'cream': material('reader_cream', (226, 220, 202), 0.5),
        'laminate': material('table_laminate', (240, 234, 220), 0.35),
        'edge': material('table_edge', (228, 224, 212), 0.5),
        'grey': material('grey_paint', (120, 124, 128), 0.5),
        'rubber': material('rubber', (26, 26, 26), 0.8),
        'red': material('red_plastic', (170, 40, 34), 0.4),
        'white': material('white_plastic', (236, 234, 226), 0.4),
        'reel_yellow': material('reel_yellow', (206, 186, 110), 0.45),
        'reel_peach': material('reel_peach', (232, 204, 182), 0.45),
        'head_grey': material('dectape_head', (200, 202, 204), 0.35),
        'lamp_off': material('lamp_off', (196, 190, 172), 0.25),
        'lamp_on': material('lamp_on', (255, 200, 130), 0.25, emit=(255, 150, 60), emit_strength=6.0),
        'atlas': atlas_material(img),
    }


# ==================================================================== legend atlas
AW, AH = 4096, 2560
PPM = 6.25                   # atlas px per mm
PAD = 8
RECT = {}                    # id: (x0, y0, x1, y1) in atlas px, y up
_y = AH - PAD
for _id, _w, _h in (('console', PW, CON_H), ('indicator', PW, IND_H), ('nameplate', PW, 1.75 * IN)):
    RECT[_id] = (PAD, _y - int(_h * PPM), PAD + int(_w * PPM), _y)
    _y -= int(_h * PPM) + PAD


def uv(id_, fu, fv):
    x0, y0, x1, y1 = RECT[id_]
    return ((x0 + fu * (x1 - x0)) / AW, (y0 + fv * (y1 - y0)) / AH)


class Draw:
    """2D drawing in atlas pixels (y up), rendered with an orthographic camera."""

    def __init__(s, sc):
        s.sc, s.coll, s.S = sc, sc.collection, 2.0 / AW
        s.polys, s.mats, s.capr = {}, {}, {}
        s.vl = sc.view_layers[0]

    def mat(s, c):
        c = tuple(int(round(v)) for v in c)
        if c not in s.mats:
            m = bpy.data.materials.new(PFX + 'atlas_ink_%d' % len(s.mats))
            if m.node_tree is None:
                m.use_nodes = True
            nt = m.node_tree
            nt.nodes.clear()
            o = nt.nodes.new('ShaderNodeOutputMaterial')
            e = nt.nodes.new('ShaderNodeEmission')
            e.inputs[0].default_value = tuple(lin(v) for v in c) + (1.0,)
            nt.links.new(e.outputs[0], o.inputs[0])
            s.mats[c] = m
        return s.mats[c]

    def poly(s, pts, c, layer=1):
        s.polys.setdefault((tuple(c), layer), []).append([(float(x), float(y)) for x, y in pts])

    def rect(s, x0, y0, x1, y1, c, layer=1):
        s.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], c, layer)

    def line(s, x0, y0, x1, y1, w, c, layer=2):
        d = Vector((x1 - x0, y1 - y0))
        n = Vector((-d.y, d.x)).normalized() * (w / 2)
        a, b = Vector((x0, y0)), Vector((x1, y1))
        s.poly([a - n, b - n, b + n, a + n], c, layer)

    def font(s, fn):
        return bpy.data.fonts.load(FONTS + fn, check_existing=True)

    def cap_ratio(s, fn):
        if fn not in s.capr:
            cu = bpy.data.curves.new('capm', 'FONT')
            cu.body = 'H'
            cu.font = s.font(fn)
            cu.size = 1.0
            ob = bpy.data.objects.new('capm', cu)
            s.coll.objects.link(ob)
            s.vl.update()
            ys = [v[1] for v in ob.evaluated_get(s.vl.depsgraph).bound_box]
            s.capr[fn] = max(ys) - min(ys)
            bpy.data.objects.remove(ob)
            bpy.data.curves.remove(cu)
        return s.capr[fn]

    def width(s, ob):
        s.vl.update()
        xs = [v[0] for v in ob.evaluated_get(s.vl.depsgraph).bound_box]
        return (max(xs) - min(xs)) / s.S

    def text(s, body, x, y, cap, c, fn='Arial.ttf', align='CENTER', spacing=1.08, layer=2, fit=None):
        """Text with its (first) baseline at y px and capital height cap px; fit = width to letter-space to."""
        cu = bpy.data.curves.new('t', 'FONT')
        cu.body = body
        cu.font = s.font(fn)
        cu.size = cap / s.cap_ratio(fn) * s.S
        cu.align_x = align
        cu.align_y = 'TOP_BASELINE'
        cu.space_character = spacing
        cu.space_line = 0.95
        cu.resolution_u = 5
        cu.materials.append(s.mat(c))
        ob = bpy.data.objects.new('t', cu)
        ob.location = (x * s.S, y * s.S, layer * 0.004)
        s.coll.objects.link(ob)
        if fit:
            w1 = s.width(ob)
            cu.space_character = spacing + 1.0
            w2 = s.width(ob)
            cu.space_character = spacing + (fit - w1) / max(1e-6, w2 - w1)
        return ob

    def finish(s):
        for (c, layer), polys in s.polys.items():
            me = bpy.data.meshes.new('atlas_polys')
            verts, faces = [], []
            for p in polys:
                i0 = len(verts)
                verts.extend((x * s.S, y * s.S, layer * 0.004) for x, y in p)
                faces.append(list(range(i0, i0 + len(p))))
            me.from_pydata(verts, [], faces)
            me.materials.append(s.mat(c))
            s.coll.objects.link(bpy.data.objects.new('atlas_polys', me))


def draw_console(D):
    x0, y0, x1, y1 = RECT['console']
    D.rect(x0 - PAD, y0 - PAD, x1 + PAD, y1 + PAD, FASCIA, 0)
    P = lambda px, py: (x0 + px * PPM, y1 - py * PPM)
    cap, small = 2.2 * PPM, 1.7 * PPM

    def lab(body, px, py, c=cap, **kw):
        X, Y = P(px, py)
        D.text(body, X, Y, c, INK, **kw)

    up = 7.6    # label baseline above the row centre
    for name, row in (('MEMORY BUFFER', R1), ('ACCUMULATOR', R2), ('MULTIPLIER QUOTIENT', R3), ('ACCUMULATOR', R4)):
        lab(name, XL + 9 * PITCH, row - up)
    for name, row in (('PROGRAM COUNTER', R2), ('MEMORY ADDRESS', R3), ('ADDRESS', R4)):
        lab(name, XR + 7.5 * PITCH, row - up)
    lab('LINK  PIE  RUN', X_LINK + 1.5 * PITCH, R1 - up, spacing=1.0)
    for name, x in STATES:
        lab(name, x, R1 - up)
    lab('INSTRUCTION', X_INSTR + 2 * PITCH, R1 - up)
    for name, x in PAIRS:
        lab(name, x, R5 - up)
    for name, x, sub in KEYS:
        lab(name, x, RK - 13.5)
        if sub:
            lab(sub, x, RK + 15.5, small)
    lab('SPEED', X_KNOB1 + 27.0, RK - 13.5)
    for ang in (-40, 0, 40):   # range ticks over the coarse speed knob
        a = math.radians(90 + ang)
        (xa, ya), (xb, yb) = P(X_KNOB1 + 14.5 * math.cos(a), RK - 14.5 * math.sin(a)), \
                             P(X_KNOB1 + 18.5 * math.cos(a), RK - 18.5 * math.sin(a))
        D.line(xa, ya, xb, yb, 0.5 * PPM, INK)


def draw_indicator(D):
    x0, y0, x1, y1 = RECT['indicator']
    D.rect(x0 - PAD, y0 - PAD, x1 + PAD, y1 + PAD, FASCIA, 0)
    P = lambda px, py: (x0 + px * PPM, y1 - py * PPM)
    cap, small = 2.2 * PPM, 1.6 * PPM

    def lab(body, px, py, c=cap, **kw):
        X, Y = P(px, py)
        D.text(body, X, Y, c, INK, **kw)

    up = 7.6
    lab('BREAK STARTED', IX + 8 * PITCH, I1 - up)
    lab('CHANNEL ON', IX + 8 * PITCH, I2 - up)
    lab('FLAG', 332.5, I1 - up)
    lab('T T BUFFER', 349.0 + 4 * PITCH, I1 - up)
    for name, x in (('ACT', 289.9), ('BINARY', 311.3), ('FLAG', 332.5)):
        lab(name, x, I2 - up)
    lab('P T P BUFFER', 349.0 + 4 * PITCH, I2 - up)
    for name, x in (('READ', IX + PITCH), ('INH', 88.3), ('WRITE', 104.8 + PITCH), ('RUN', 184.3),
                    ('BINARY', 205.4), ('FLAG', 226.2)):
        lab(name, x, I3 - up)
    lab('P T R BUFFER', 243.7 + 9 * PITCH, I3 - up)
    for i in range(16):
        lab('%o' % i, IX + (i + 0.5) * PITCH, I2 + 9.4, small)
    for i in range(18):
        lab('%d' % i, 243.7 + (i + 0.5) * PITCH, I3 + 9.4, small)
    for x in (IX, 104.8):
        for i in range(2):
            lab('%d' % (i + 1), x + (i + 0.5) * PITCH, I3 + 9.4, small)


def draw_nameplate(D):
    x0, y0, x1, y1 = RECT['nameplate']
    h = y1 - y0
    xs = x0 + 0.78 * (x1 - x0)
    D.rect(x0 - PAD, y0 - PAD, xs, y1 + PAD, (238, 238, 234), 0)
    D.rect(xs, y0 - PAD, x1 + PAD, y1 + PAD, ORANGE, 0)
    D.text('DIGITAL  EQUIPMENT  CORPORATION', x0 + 0.39 * (x1 - x0), y0 + h * 0.42, h * 0.17, INK,
           spacing=1.0, fit=0.66 * (x1 - x0))
    D.text('PDP-7', (xs + x1) / 2, y0 + h * 0.29, h * 0.42, (246, 240, 228), fn='Arial Bold.ttf', spacing=1.1)


def build_atlas():
    sc = bpy.data.scenes.new(PFX + 'atlas')
    D = Draw(sc)
    D.rect(0, 0, AW, AH, FASCIA, -1)
    draw_console(D)
    draw_indicator(D)
    draw_nameplate(D)
    D.finish()
    cam = bpy.data.cameras.new('atlas_cam')
    cam.type = 'ORTHO'
    cam.ortho_scale = 2.0
    co = bpy.data.objects.new('atlas_cam', cam)
    co.location = (1.0, AH / AW, 5.0)
    sc.collection.objects.link(co)
    sc.camera = co
    sc.render.resolution_x, sc.render.resolution_y = AW, AH
    sc.render.resolution_percentage = 100
    sc.render.dither_intensity = 0.0
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.look = 'None'
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.filepath = ATLAS_PATH
    try:
        sc.render.engine = 'BLENDER_EEVEE'
        if hasattr(sc, 'eevee'):
            sc.eevee.taa_render_samples = 16
        bpy.ops.render.render(write_still=True, scene=sc.name)
    except Exception as ex:
        print('atlas render with EEVEE failed:', ex)
        sc.render.engine = 'CYCLES'
        sc.cycles.samples = 24
        sc.cycles.use_denoising = False
        bpy.ops.render.render(write_still=True, scene=sc.name)
    for ob in list(sc.collection.objects):
        data = ob.data
        bpy.data.objects.remove(ob)
        for blk in (bpy.data.meshes, bpy.data.curves, bpy.data.cameras):
            if data is not None and data.name in blk and blk[data.name] == data:
                blk.remove(data)
                break
    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)
    bpy.data.scenes.remove(sc)
    img = bpy.data.images.load(ATLAS_PATH)
    img.name = os.path.basename(ATLAS_PATH)
    return img


# ==================================================================== cabinet
def build_door(M, coll, root, name, x0, x1, y0, y1, z0, z1, hinge):
    mb = MB()
    mb.box(x0, x1, y0, y1, z0, z1, M['blue'])
    ob = mb.build(name, coll, root, origin=(x0 if hinge == 'L' else x1, (y0 + y1) / 2, z0))
    return bevel(ob, 1.5)


def build_cabinet(M, coll, root):
    # dark carcass behind the doors
    mb = MB()
    mb.box(-HW + END_T, HW - END_T, YF + DOOR_T + 2, YR - DOOR_T - 2, Z_BODY, H - HEAD, M['dark'])
    mb.box(-BX + 3, BX - 3, YF2 + 150, YF + DOOR_T + 2, Z_KICK0, H - HEAD, M['dark'], skip=('+y',))
    mb.build('Carcass', coll, root)

    # end panels: blue faces, bright front and rear edges
    for side, sx in (('L', -1), ('R', 1)):
        mb = MB()
        xa, xb = sorted((sx * HW, sx * (HW - END_T)))
        mb.box(xa, xb, YF - 3, YR + 3, 30.0, H, M['blue'], fm={'-y': M['alu'], '+y': M['alu']})
        bevel(mb.build('EndPanel_' + side, coll, root), 1.2)

    # top cover with the frame rail along the front of bays 1 and 3, base rails
    # the roof is built as strips around the three louvre pockets (LV_X x LV_Y per bay)
    mb = MB()
    xs = [-HW + END_T]
    for cx in (-BAY_W, 0.0, BAY_W):
        xs += [cx - LV_X, cx + LV_X]
    xs.append(HW - END_T)
    for i, (xa, xb) in enumerate(zip(xs, xs[1:])):
        if i % 2:      # pocket column: strips in front of and behind the pocket; the pocket walls are theirs
            mb.box(xa, xb, YF, LV_Y0, H - HEAD, H, M['blue'], skip=('-x', '+x'))
            mb.box(xa, xb, LV_Y1, YR, H - HEAD, H, M['blue'], skip=('-x', '+x'))
        else:
            mb.box(xa, xb, YF, YR, H - HEAD, H, M['blue'])
    mb.box(-BX, BX, YP, YF, H - HEAD, H, M['blue'], fm={'-y': M['alu']}, skip=('+y',))
    for xa, xb in ((-HW + END_T, -BX), (BX, HW - END_T)):
        mb.box(xa, xb, YF - 3, YF, H - HEAD, H, M['alu'], skip=('+y',))
        mb.box(xa, xb, YF, YF + DOOR_T, Z_BODY, Z_RAIL, M['alu'])
    mb.box(-HW + END_T, HW - END_T, YR - DOOR_T, YR, Z_BODY, Z_RAIL, M['alu'])
    bevel(mb.build('Frame', coll, root), 0.8)

    # header panels of bays 1 and 3 (indicator panel left, blank right) with their side uprights
    mb = MB()
    zt, zb = H - HEAD, H - HEAD - PANEL_H
    for cx in (-BAY_W, BAY_W):
        for xa, xb in ((cx - BX, cx - PX), (cx + PX, cx + BX)):
            mb.box(xa, xb, YF - 3, YF + DOOR_T, zb, zt, M['alu'])
    mb.box(BAY_W - PX, BAY_W + PX, YF - 3, YF + DOOR_T, zb, zt, M['fascia'])
    for sx in (-1, 1):
        for sz in (0.25, 0.75):
            mb.dome((BAY_W + sx * (PX - 7), YF - 3, zb + sz * PANEL_H), (0, -1, 0), 3.2, 1.6, M['chrome'], 8, 2)
    mb.build('Bay3_BlankPanel', coll, root)

    # doors: two leaves per bay front and rear on bays 1 and 3, rear only on bay 2
    wleaf = (BAY_W - 3 * GAP) / 2
    for bay, cx in ((1, -BAY_W), (2, 0.0), (3, BAY_W)):
        for leaf, hinge, xa in (('L', 'L', cx - BX + GAP), ('R', 'R', cx + GAP / 2)):
            if bay != 2:
                build_door(M, coll, root, 'Door_Front_%d%s' % (bay, leaf), xa, xa + wleaf,
                           YF, YF + DOOR_T, Z_DOOR0, zb - GAP, hinge)
            # seen from behind, the leaf at -x is on the viewer's right
            build_door(M, coll, root, 'Door_Rear_%d%s' % (bay, leaf), xa, xa + wleaf,
                       YR - DOOR_T, YR, Z_DOOR0, H - HEAD - GAP, hinge)

    # top louvres (assumed: the manuals only say that air leaves through louvres at the top; no photo
    # shows the top clearly).  Each bay has a pocket sunk into the roof with a dark floor and slanted
    # fins of real thickness, all below the roofline so nothing coincides with the roof surface.
    mb = MB()
    for cx in (-BAY_W, 0.0, BAY_W):
        mb.box(cx - LV_X, cx + LV_X, LV_Y0, LV_Y1, H - LV_D - 1.0, H - LV_D, M['dark'], skip=('-z',))
        for k in range(8):
            y = LV_Y0 + 6 + k * 29
            fin = [(y, H - LV_D + 2), (y + 1.6, H - LV_D + 2), (y + 21.6, H - 2), (y + 20.0, H - 2)]
            mb.prism(fin, (cx - LV_X + 1.0, 0, 0), (0, 1, 0), (0, 0, 1), (1, 0, 0), 0.0, 2 * LV_X - 2.0, M['blue'])
    mb.build('TopLouvres', coll, root)

    # casters: four per bay, positions from the floor plan
    mb = MB()
    for cx in (-BAY_W, 0.0, BAY_W):
        for dx in (92.0, 92.0 + 317.5):
            for dy in (124.6, 124.6 + 438.2):
                x, y = cx - BX + dx, YF + dy
                mb.tube((x - 11, y, 25), (1, 0, 0), [(0, 21), (2, 25), (20, 25), (22, 21)], 20, M['rubber'])
                mb.box(x - 17, x + 17, y - 20, y + 20, 56, Z_BODY, M['steel'])
                for sx in (-15.5, 13.0):
                    mb.box(x + sx, x + sx + 2.5, y - 14, y + 14, 20, 56, M['steel'])
    mb.build('Casters', coll, root)


# ==================================================================== bay 2
def build_bay2_shell(M, coll, root):
    mb = MB()
    for sx in (-1, 1):
        xa, xb = sorted((sx * BX, sx * (BX - 3)))
        mb.box(xa, xb, YF2, YF + 1, Z_KICK0, H - HEAD, M['alu'])            # side cheeks
        # rack uprights: full width in front of the cheeks, inside them behind YF2 (no overlapping faces)
        xa, xb = sorted((sx * BX, sx * PX))
        mb.box(xa, xb, YP, YF2, Z_KICK0, H - HEAD, M['alu'], skip=('+y',))
        xa, xb = sorted((sx * (BX - 3), sx * PX))
        mb.box(xa, xb, YF2, YF2 + 20, Z_KICK0, H - HEAD, M['alu'], skip=('-y',))
    mb.box(-PX, PX, YP, YF2, Z_KICK1, Z_TABLE - TABLE_T, M['blue'])         # panel under the table
    mb.box(-PX, PX, YP, YF2, Z_KICK0, Z_KICK1, M['steel'])                  # kick plate
    mb.box(-BX + 3, BX - 3, YF2, YF, Z_KICK0, Z_KICK0 + 3, M['dark'])
    bevel(mb.build('Bay2_Shell', coll, root), 0.8)

    if DECTAPE:
        return
    # blank panel between the nameplate and the reader: black-painted, as in Hbk Fig 1 and photo 01
    # (photo 03's brushed plate with notices and the Oslo scope are later fits), chrome screws at the corners
    mb = MB()
    mb.box(-PX, PX, YP, YF2, Z_RDR1, Z_BLK1, M['black'])
    for sx in (-1, 1):
        for z in (Z_RDR1 + 12, Z_BLK1 - 12):
            mb.dome((sx * (PX - 9), YP, z), (0, -1, 0), 3.4, 1.6, M['chrome'], 8, 2)
    bevel(mb.build('BlankPanel', coll, root), 0.6)

    # nameplate strip (legend from the atlas): a ledge standing proud of the panels (Hbk Fig 1, photo 03);
    # it runs back under the punch recess to close the gap in front of the recess floor
    mb = MB()
    y = YP - 10.0
    mb.box(-PX, PX, y, YF2 + 20, Z_BLK1, Z_NAME1, M['alu'], skip=('-y',))
    mb.poly([(-PX, y, Z_BLK1), (PX, y, Z_BLK1), (PX, y, Z_NAME1), (-PX, y, Z_NAME1)], M['atlas'], (0, -1, 0),
            uv=[uv('nameplate', 0, 0), uv('nameplate', 1, 0), uv('nameplate', 1, 1), uv('nameplate', 0, 1)])
    mb.build('Nameplate', coll, root)


def build_punch(M, coll, root):
    """Near-black recess at the top of bay 2; only the punch's tape guide catches the light.
    The recess walls start behind the rack uprights (y > YF2 + 20) so they never coincide with them."""
    z0, z1 = Z_NAME1, H - HEAD
    mb = MB()
    mb.box(-PX, PX, YF2 + 20, YF2 + 140, z0, z1, M['void'], skip=('-y',), inward=True)
    mb.build('PunchRecess', coll, root)

    mb = MB()
    x, y = 125.0, YF2 + 22
    mb.box(x - 22, x + 22, y - 12, y + 12, z0, z0 + 9, M['red'])
    for sx in (-11.0, 11.0):
        mb.tube((x + sx, y, z0 + 9), (0, 0, 1), [(0, 2.6), (150, 2.6)], 10, M['chrome'])
    mb.box(x - 7, x + 7, y - 1, y + 1, z0 + 9, z0 + 150, M['gloss_black'])
    mb.box(x - 17, x + 17, y - 11, y + 11, z0 + 150, z0 + 164, M['white'])
    bevel(mb.build('TapeGuide', coll, root), 0.6)

def build_dectape(M, coll, root):
    """DEC Type 555 dual DECtape transport in the slot between the nameplate and the reader, as fitted
    to S#113 (photos 04, 10, 11).  A brushed control strip on top (FWD/REV and WRITE toggles, unit
    selector, red lamp, mirrored for the second drive) over a black panel carrying four reels with a
    head block above each pair.  Reels are separate objects with their origin on the hub (spin about
    local y)."""
    zt, zb = Z_BLK1, Z_RDR1
    sh = 44.0                                         # control strip height
    ys = YP - 4.0
    B = MB()
    # control strip
    B.box(-PX, PX, ys, YF2, zt - sh, zt, M['alu'])
    pn = Panel(-PX, zt, ys)
    for px in (10.0, PW - 10.0):
        B.dome(pn.P(px, sh / 2), (0, -1, 0), 3.0, 1.4, M['chrome'], 8, 2)
    for i, px in enumerate((63.0, 140.0, 333.0, 410.0)):
        toggle(pn, M, coll, root, B, 'DECtape_Sw_%d' % (i + 1), px, sh / 2, i % 2 == 0)
    o = pn.P(193.0, sh / 2)
    mb = MB()
    mb.tube(o, (0, -1, 0), [(0, 8.0), (2.0, 8.0), (3.0, 6.5), (11, 6.5), (12, 5.5)], 20, M['black'])
    mb.box(o.x - 1.2, o.x + 1.2, o.y - 12.3, o.y - 12, o.z + 1, o.z + 6, M['white'], skip=('+y',))
    mb.build('DECtape_Selector', coll, root, origin=o)
    a, b = pn.P(236.0 - 6, sh / 2 + 6), pn.P(236.0 + 6, sh / 2 - 6)
    B.box(a.x, b.x, ys - 3.0, ys, a.z, b.z, M['red'], skip=('+y',))
    a, b = pn.P(285.0 - 7, sh / 2 + 9), pn.P(285.0 + 7, sh / 2 - 9)
    B.box(a.x, b.x, ys - 4.0, ys, a.z, b.z, M['gloss_black'], skip=('+y',))

    # transport panel
    zp = zt - sh
    B.box(-PX, PX, YP, YF2, zb, zp, M['black'])
    for sx in (-1, 1):
        for z in (zb + 14, zp - 14):
            B.dome((sx * (PX - 12), YP, z), (0, -1, 0), 3.0, 1.4, M['chrome'], 8, 2)
        B.tube((sx * (PX - 30), YP, zb + 30), (0, -1, 0), [(0, 6.0), (4, 6.0), (6, 4.5), (7, 0)], 14, M['chrome'])
        # head block between each pair of reels: a cross-shaped cover standing off the panel
        hx, z1 = sx * 106.0, zp - 31.0
        cross = [(-11, 0), (11, 0), (11, -14), (24, -14), (24, -37), (11, -37), (11, -45), (-11, -45),
                 (-11, -37), (-24, -37), (-24, -14), (-11, -14)]
        B.prism(cross, (hx, YP, z1), (1, 0, 0), (0, 0, 1), (0, -1, 0), 0.0, 26.0, M['head_grey'])
    B.build('DECtape_Panel', coll, root)

    # reels: tape flange ring, dark well, six-spoke hub
    zc = zp - 124.0
    for i, (x, mat) in enumerate(((-159.0, 'white'), (-53.0, 'reel_yellow'), (53.0, 'white'), (159.0, 'reel_peach'))):
        o = Vector((x, YP, zc))
        mb = MB()
        mb.tube(o, (0, -1, 0), [(0, 50.0), (12, 50.0), (12, 33.0)], 40, M[mat], cap0=False, cap1=False)
        mb.tube(o, (0, -1, 0), [(12, 33.0), (4, 33.0), (4, 0.0)], 40, M['gloss_black'], cap0=False, cap1=False)
        for k in range(6):
            t = math.radians(90 + 60 * k)
            u, v = Vector((math.cos(t), 0, math.sin(t))), Vector((-math.sin(t), 0, math.cos(t)))
            pts = [(r * u.x + w * v.x, r * u.z + w * v.z) for r, w in ((6, -2.5), (29, -2.5), (29, 2.5), (6, 2.5))]
            mb.prism(pts, o, (1, 0, 0), (0, 0, 1), (0, -1, 0), 4.0, 9.0, M['alu_dark'])
        mb.tube(o, (0, -1, 0), [(4, 8.0), (11, 8.0), (12, 6.0), (12.5, 0)], 16, M['chrome'], cap0=False)
        ob = mb.build('DECtape_Reel_%d' % (i + 1), coll, root, origin=o)


def hexagon(cx, cz, w_flat, w_mid, h):
    return [(cx - w_flat, cz + h), (cx + w_flat, cz + h), (cx + w_mid, cz), (cx + w_flat, cz - h),
            (cx - w_flat, cz - h), (cx - w_mid, cz)]


def build_reader(M, coll, root):
    """Maint Fig 2-3: a full-width top and bottom plate, and two brushed bins standing proud of the panels.
    Each bin has a hexagonal pocket (straight lip, then sloping walls) and a tape slot running from the
    pocket's inner point to the bin's inner edge, toward the reader head."""
    z0, z1 = Z_CON1, Z_RDR1
    bw, pt = 111.0, 3.0                              # bin width, plate thickness
    yb = YP - 22.0                                   # bin faces stand proud of the rack panels
    lip, deep, back_s, slot = 15.0, 70.0, 0.55, 6.0
    zb0, zb1 = z0 + pt, z1 - pt
    cz = (z0 + z1) / 2
    mb = MB()
    mb.box(-PX, PX, yb - 3.0, YF2, z1 - pt, z1, M['alu'])          # top plate
    mb.box(-PX, PX, yb - 3.0, YF2, z0, z0 + pt, M['alu'])          # bottom plate
    for sx in (-1, 1):
        # built for the left bin (inner side toward +x), mirrored for the right one
        X = lambda p, y: (sx * -p[0], y, p[1])
        xa, xb = -PX, -(PX - bw)
        cx = (xa + xb) / 2
        tl, tr, mr, br, bl, ml = hexagon(cx, cz, 30.0, 47.0, 79.0)
        f = lambda a, b, z: (a[0] + (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1]), z)
        pa, pb = f(tr, mr, cz + slot), f(mr, br, cz - slot)
        hx = [tl, tr, pa, mr, pb, br, bl, ml]
        TL, TR, BR, BL = (xa, zb1), (xb, zb1), (xb, zb0), (xa, zb0)
        MRa, MRb, ML = (xb, cz + slot), (xb, cz - slot), (xa, cz)
        for q in ([TL, TR, tr, tl], [TR, MRa, pa, tr], [MRb, BR, br, pb], [BR, BL, bl, br],
                  [BL, ML, ml, bl], [ML, TL, tl, ml]):
            mb.poly([X(p, yb) for p in q], M['alu'], (0, -1, 0))
        # tape slot: ceiling, floor and back wall at the lip depth
        mb.poly([X(MRa, yb), X(pa, yb), X(pa, yb + lip), X(MRa, yb + lip)], M['alu_dark'], (0, 0, -1))
        mb.poly([X(MRb, yb), X(pb, yb), X(pb, yb + lip), X(MRb, yb + lip)], M['alu_dark'], (0, 0, 1))
        mb.poly([X(p, yb + lip) for p in (MRa, pa, mr, pb, MRb)], M['alu_dark'], (0, -1, 0))
        # pocket: straight lip (open where the slot meets it), then walls sloping to a smaller back
        bk = [(cx + (p[0] - cx) * back_s, cz + (p[1] - cz) * back_s) for p in hx]
        n = len(hx)
        for i in range(n):
            j = (i + 1) % n
            mid = ((hx[i][0] + hx[j][0]) / 2, (hx[i][1] + hx[j][1]) / 2)
            inward = (sx * -(cx - mid[0]), 0, cz - mid[1])
            if i not in (2, 3):
                mb.poly([X(hx[i], yb), X(hx[j], yb), X(hx[j], yb + lip), X(hx[i], yb + lip)], M['alu'], inward)
            mb.poly([X(hx[i], yb + lip), X(hx[j], yb + lip), X(bk[j], yb + deep), X(bk[i], yb + deep)],
                    M['alu'], inward)
        mb.poly([X(p, yb + deep) for p in bk], M['alu_dark'], (0, -1, 0))
        # bin sides, top and bottom
        xa2, xb2 = sorted((sx * PX, sx * (PX - bw)))
        mb.box(xa2, xb2, yb, YF2, zb0, zb1, M['alu'], skip=('-y', '+y', '-z', '+z'))
    mb.build('Reader_Bins', coll, root)

    # black recess behind the reader head; starts behind the bins so its walls never coincide with theirs
    mb = MB()
    mb.box(-(PX - bw), PX - bw, YF2, YF2 + 60, zb0, zb1, M['void'], skip=('-y',), inward=True)
    mb.build('Reader_Recess', coll, root)

    # reader head: switch plate on the left, main box with the photocell window, lower housing
    mb = MB()
    zt = z1
    mb.box(-115, -55, YP - 22, YF2 + 40, zt - 122, zt - 30, M['cream'])
    mb.box(-55, 126, YP - 48, YF2 + 40, zt - 122, zt - 30, M['cream'])
    mb.box(-128, 128, YP - 68, YF2 + 40, z0 + 3, zt - 126, M['cream'])
    bevel(mb.build('Reader_Head', coll, root), 2.0, 3)

    mb = MB()
    yw = YP - 48
    mb.tube((11, yw, zt - 76), (0, -1, 0), [(0, 20.5), (0.8, 20.5), (0.8, 18.5)], 28, M['chrome'], cap0=False, cap1=False)
    mb.tube((11, yw, zt - 76), (0, -1, 0), [(0.4, 18.5)], 28, M['gloss_black'], cap0=False)
    # tape hold-down lever in the slot between the head and the lower housing
    mb.prism([(0, 0), (30, 0), (30, 3), (4, 12)], (20, YP - 50, zt - 127), (0, -1, 0), (0, 0, 1), (1, 0, 0),
             0.0, 7.0, M['white'])
    # POWER toggle on the switch plate
    mb.tube((-85, YP - 22, zt - 62), (0, -1, 0), [(0, 4.0), (1.5, 4.0)], 6, M['chrome'])
    mb.tube((-85, YP - 23.5, zt - 62), (0, -1, -0.35), [(0, 1.3), (9, 1.7)], 8, M['chrome'])
    mb.ball(Vector((-85, YP - 23.5, zt - 62)) + Vector((0, -1, -0.35)).normalized() * 9.5, 2.1, M['chrome'], 8, 4)
    mb.build('Reader_Details', coll, root)


# ---------------------------------------------------------------------- panels with lamps and switches
class Panel:
    """A vertical rack panel facing -y: px mm from its left edge, py mm down from its top edge."""

    def __init__(s, x0, z1, y):
        s.x0, s.z1, s.y = x0, z1, y

    def P(s, px, py, h=0.0):
        return Vector((s.x0 + px, s.y - h, s.z1 - py))


BLOCK_H = 11.4     # black lamp / switch blocks
BLOCK_T = 1.6


def block(mb, pn, M, x0, x1, py, h=BLOCK_H):
    a, b = pn.P(x0 + 0.3, py + h / 2), pn.P(x1 - 0.3, py - h / 2)
    mb.box(a.x, b.x, pn.y - BLOCK_T, pn.y, a.z, b.z, M['black'], skip=('+y',))


def lamp_row(blocks, lamps, pn, M, x0, py, groups, lit):
    """Lamps at the pitch from x0, black blocks per group; returns the lamp x positions."""
    xs, x = [], x0
    for g in groups:
        block(blocks, pn, M, x, x + g * PITCH, py)
        for i in range(g):
            xs.append(x + (i + 0.5) * PITCH)
        x += g * PITCH
    for xc, on in zip(xs, lit):
        lamps.dome(pn.P(xc, py, BLOCK_T), (0, -1, 0), 3.1, 2.3, M['lamp_on' if on else 'lamp_off'], 10, 3)
    return xs


def lamp_object(pn, M, coll, root, blocks, name, x0, py, groups, lit):
    mb = MB()
    xs = lamp_row(blocks, mb, pn, M, x0, py, groups, lit)
    ob = mb.build('Lamps_' + name, coll, root)
    ob['bits'] = len(xs)
    return xs


def toggle(pn, M, coll, root, blocks, name, px, py, down):
    """Small chrome bat toggle; its own object, origin on the pivot, rotation about x sets the position."""
    c = pn.P(px, py, BLOCK_T)
    blocks.tube(c, (0, -1, 0), [(0, 3.4), (1.4, 3.4)], 6, M['chrome'])
    mb = MB()
    o = pn.P(px, py, BLOCK_T + 1.4)
    mb.tube(o, (0, -1, 0), [(0, 1.25), (8.5, 1.7)], 8, M['chrome'], cap1=False)
    mb.ball(o + Vector((0, -9.2, 0)), 2.1, M['chrome'], 8, 4, axis=(0, -1, 0))
    ob = mb.build(name, coll, root, origin=o)
    ob.rotation_euler = (math.radians(22 if down else -22), 0, 0)
    ob['off_deg'], ob['on_deg'] = 22.0, -22.0
    return ob


def build_console(M, coll, root):
    pn = Panel(-PX, Z_CON1, YP)
    mb = MB()
    mb.box(-PX, PX, YP, YF2, Z_TABLE, Z_CON1, M['fascia'], skip=('-y',))
    mb.poly([(-PX, YP, Z_TABLE), (PX, YP, Z_TABLE), (PX, YP, Z_CON1), (-PX, YP, Z_CON1)], M['atlas'], (0, -1, 0),
            uv=[uv('console', 0, 0), uv('console', 1, 0), uv('console', 1, 1), uv('console', 0, 1)])
    mb.build('Console_Panel', coll, root)

    B = MB()   # black blocks, switch bushings, key bezels
    g18, g15 = [3] * 6, [3] * 5
    lamp_object(pn, M, coll, root, B, 'MB', XL, R1, g18, LIT['MB'])
    lamp_object(pn, M, coll, root, B, 'AC', XL, R2, g18, LIT['AC'])
    lamp_object(pn, M, coll, root, B, 'MQ', XL, R3, g18, LIT['MQ'])
    lamp_object(pn, M, coll, root, B, 'PC', XR, R2, g15, LIT['PC'])
    lamp_object(pn, M, coll, root, B, 'MA', XR, R3, g15, LIT['MA'])
    lamp_object(pn, M, coll, root, B, 'LINK_PIE_RUN', X_LINK, R1, [3], LIT['STATUS'])
    lamp_object(pn, M, coll, root, B, 'INSTRUCTION', X_INSTR, R1, [4], LIT['INSTR'])
    for name, x in STATES:
        lamp_object(pn, M, coll, root, B, name, x - PITCH / 2, R1, [1], LIT[name])

    # ACCUMULATOR and ADDRESS switch rows
    for reg, x0, n in (('AC', XL, 18), ('ADDR', XR, 15)):
        for g in range(n // 3):
            block(B, pn, M, x0 + g * 3 * PITCH, x0 + (g + 1) * 3 * PITCH, R4)
        for i in range(n):
            toggle(pn, M, coll, root, B, 'Sw_%s_%02d' % (reg, i), x0 + (i + 0.5) * PITCH, R4, RNG.random() < 0.6)

    # switch + lamp pairs
    for name, x in PAIRS:
        block(B, pn, M, x - PITCH, x + PITCH, R5)
        key = name.replace(' ', '_')
        on = name == 'POWER'
        toggle(pn, M, coll, root, B, 'Sw_' + key, x - PITCH / 2, R5, not on)
        mb = MB()
        mb.dome(pn.P(x + PITCH / 2, R5, BLOCK_T), (0, -1, 0), 3.1, 2.3, M['lamp_on' if on else 'lamp_off'], 10, 3)
        mb.build('Lamps_' + key, coll, root)

    # operating keys: black square bezel, chrome paddle
    for name, x, _ in KEYS:
        a, b = pn.P(x - 10, RK + 10), pn.P(x + 10, RK - 10)
        B.box(a.x, b.x, pn.y - 2.6, pn.y, a.z, b.z, M['black'], skip=('+y',))
        B.tube(pn.P(x, RK, 2.6), (0, -1, 0), [(0, 6.0), (1.6, 6.0), (1.6, 4.4)], 16, M['chrome'])
        mb = MB()
        o = pn.P(x, RK, 4.2)
        mb.tube(o, (0, -1, 0), [(0, 2.6), (6, 2.6)], 12, M['chrome'], cap1=False)
        mb.tube(o, (0, -1, 0), [(6, 2.6), (10, 3.4), (22, 3.6), (24.5, 2.6), (25.2, 0)], 12, M['chrome'],
                cap0=False, su=1.0, sv=1.0)
        ob = mb.build('Key_' + name.replace(' - ', '_').replace(' ', '_'), coll, root, origin=o)
        for v in ob.data.vertices:           # flatten the paddle toward its tip
            t = max(0.0, min(1.0, (-v.co.y * 1000 - 6.0) / 6.0))
            v.co.x *= 1.0 + 0.55 * t
            v.co.z *= 1.0 - 0.35 * t
        ob['off_deg'], ob['on_deg'] = 0.0, 18.0

    # speed knobs and the key lock
    for i, x in enumerate((X_KNOB1, X_KNOB2)):
        mb = MB()
        o = pn.P(x, RK)
        mb.tube(o, (0, -1, 0), [(0, 12.5), (2.5, 12.5), (3.5, 10.2), (15, 10.2), (17, 9.0)], 28, M['black'])
        mb.box(o.x - 0.6, o.x + 0.6, o.y - 17.3, o.y - 17, o.z + 2, o.z + 8.6, M['white'], skip=('+y',))
        mb.build('Knob_Speed_%d' % (i + 1), coll, root, origin=o)
    a, b = pn.P(X_LOCK - 9, RK + 9), pn.P(X_LOCK + 9, RK - 9)
    B.box(a.x, b.x, pn.y - 2.2, pn.y, a.z, b.z, M['black'], skip=('+y',))
    mb = MB()
    o = pn.P(X_LOCK, RK, 2.2)
    mb.tube(o, (0, -1, 0), [(0, 6.2), (3.0, 6.2), (3.6, 5.4)], 20, M['chrome'])
    mb.box(o.x - 0.7, o.x + 0.7, o.y - 3.9, o.y - 3.6, o.z - 3.6, o.z + 3.6, M['gloss_black'], skip=('+y',))
    mb.build('KeyLock', coll, root, origin=o)
    B.build('Console_Blocks', coll, root)


def build_indicator(M, coll, root):
    cx = -BAY_W
    pn = Panel(cx - PX, H - HEAD, YF - 3)
    zb = H - HEAD - PANEL_H
    mb = MB()
    mb.box(cx - PX, cx + PX, pn.y, YF + DOOR_T, zb, H - HEAD, M['fascia'], skip=('-y',))
    mb.poly([(cx - PX, pn.y, zb), (cx + PX, pn.y, zb), (cx + PX, pn.y, H - HEAD), (cx - PX, pn.y, H - HEAD)],
            M['atlas'], (0, -1, 0),
            uv=[uv('indicator', 0, 0), uv('indicator', 1, 0), uv('indicator', 1, 1), uv('indicator', 0, 1)])
    for sx in (-1, 1):
        for sz in (0.25, 0.75):
            mb.dome((cx + sx * (PX - 7), pn.y, zb + sz * PANEL_H), (0, -1, 0), 3.2, 1.6, M['chrome'], 8, 2)
    mb.build('Indicator_Panel', coll, root)

    B = MB()
    g16, g8 = [3, 3, 3, 3, 3, 1], [2, 3, 3]
    L = lambda name, x0, py, groups, lit: lamp_object(pn, M, coll, root, B, name, x0, py, groups, lit)
    L('BREAK_STARTED', IX, I1, g16, LIT['BREAK_STARTED'])
    L('CHANNEL_ON', IX, I2, g16, LIT['CHANNEL_ON'])
    L('TT_FLAG', 332.5 - PITCH / 2, I1, [1], [False])
    L('TT_BUFFER', 349.0, I1, g8, LIT['TT_BUFFER'])
    L('PTP_ACT', 289.9 - PITCH / 2, I2, [1], [False])
    L('PTP_BINARY', 311.3 - PITCH / 2, I2, [1], [False])
    L('PTP_FLAG', 332.5 - PITCH / 2, I2, [1], [True])
    L('PTP_BUFFER', 349.0, I2, g8, LIT['PTP_BUFFER'])
    L('DT_READ', IX, I3, [2], [False, False])
    L('DT_INH', 88.3 - PITCH / 2, I3, [1], [False])
    L('DT_WRITE', 104.8, I3, [2], [False, False])
    L('PTR_RUN', 184.3 - PITCH / 2, I3, [1], [False])
    L('PTR_BINARY', 205.4 - PITCH / 2, I3, [1], [True])
    L('PTR_FLAG', 226.2 - PITCH / 2, I3, [1], [False])
    L('PTR_BUFFER', 243.7, I3, [3] * 6, LIT['PTR_BUFFER'])
    B.build('Indicator_Blocks', coll, root)


# ==================================================================== table
def build_table(M, coll, root):
    pts = [((x - 30.875) * IN, YF - y * IN) for x, y in TABLE_IN]
    outline = fillet_poly(pts, TABLE_R)
    mb = MB()
    mb.prism(outline, (0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1), Z_TABLE - TABLE_T, Z_TABLE, M['edge'],
             mat0=M['edge'], mat1=M['laminate'])
    bevel(mb.build('Table', coll, root), 1.5, 2, 40.0)

    # cantilever brackets off the bay-2 uprights
    mb = MB()
    for sx in (-1, 1):
        x = sx * (PX - 30)
        mb.prism([(0, 0), (-420, 0), (-420, -25), (0, -190)], (x, YP, Z_TABLE - TABLE_T), (0, 1, 0), (0, 0, 1),
                 (1, 0, 0), -2.5, 2.5, M['grey'])
        mb.box(x - 20, x + 20, YP - 420, YP, Z_TABLE - TABLE_T - 3, Z_TABLE - TABLE_T, M['grey'])
    mb.build('Table_Brackets', coll, root)


# ==================================================================== stage
def look_at(ob, target):
    ob.rotation_euler = (Vector(target) - ob.location).to_track_quat('-Z', 'Y').to_euler()


def build_stage(scene):
    st = bpy.data.collections.new(PFX + 'Stage')
    scene.collection.children.link(st)
    cam = bpy.data.objects.new(PFX + 'Camera', bpy.data.cameras.new(PFX + 'Camera'))
    st.objects.link(cam)
    cam.location = (-2.5, -4.0, 1.75)
    cam.data.lens = 40
    look_at(cam, (0.0, -0.3, 0.85))
    scene.camera = cam
    for name, loc, size, energy in (('Key', (-3.0, -4.0, 3.6), 3.0, 420.0),
                                    ('Fill', (3.6, -3.0, 1.8), 4.0, 140.0),
                                    ('Rim', (1.5, 3.5, 3.0), 3.0, 260.0)):
        li = bpy.data.lights.new(PFX + name, 'AREA')
        li.size = size
        li.energy = energy
        ob = bpy.data.objects.new(PFX + name, li)
        st.objects.link(ob)
        ob.location = loc
        look_at(ob, (0.0, 0.0, 0.9))
    world = scene.world or bpy.data.worlds.new(PFX + 'World')
    scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld')
    bg = nt.nodes.new('ShaderNodeBackground')
    bg.inputs['Strength'].default_value = 0.25
    nt.links.new(bg.outputs[0], out.inputs[0])
    try:
        hdr = bpy.utils.system_resource('DATAFILES', path='studiolights/world/studio.exr')
        env = nt.nodes.new('ShaderNodeTexEnvironment')
        env.image = bpy.data.images.load(hdr, check_existing=True)
        nt.links.new(env.outputs[0], bg.inputs['Color'])
    except Exception:
        bg.inputs['Color'].default_value = (0.5, 0.5, 0.5, 1.0)
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 128
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 1600, 1200
    return st


# ==================================================================== main
def reset(scene):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    for blk in (bpy.data.meshes, bpy.data.materials, bpy.data.curves, bpy.data.cameras, bpy.data.lights,
                bpy.data.fonts, bpy.data.images):
        for b in list(blk):
            try:
                blk.remove(b)
            except Exception:
                pass
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.length_unit = 'MILLIMETERS'


def main():
    scene = bpy.context.scene
    reset(scene)
    os.makedirs(TEX, exist_ok=True)
    img = build_atlas()
    M = make_materials(img)
    coll = bpy.data.collections.new(PFX + 'Model')
    scene.collection.children.link(coll)
    root = bpy.data.objects.new(PFX + 'Root', None)
    coll.objects.link(root)
    root.empty_display_size = 0.5

    build_cabinet(M, coll, root)
    build_bay2_shell(M, coll, root)
    build_punch(M, coll, root)
    build_reader(M, coll, root)
    if DECTAPE:
        build_dectape(M, coll, root)
    build_console(M, coll, root)
    build_indicator(M, coll, root)
    build_table(M, coll, root)
    build_stage(scene)
    for blk in (bpy.data.fonts, bpy.data.materials, bpy.data.meshes):
        for b in list(blk):
            if b.users == 0:
                blk.remove(b)
    bpy.context.view_layer.update()
    tris, out = 0, {}
    mn, mx = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for o in coll.objects:
        if o.type == 'MESH':
            n = sum(len(p.vertices) - 2 for p in o.data.polygons)
            tris += n
            out[o.name] = n
            for v in o.data.vertices:
                w = o.matrix_world @ v.co
                mn, mx = Vector(map(min, mn, w)), Vector(map(max, mx, w))
    img.filepath = '//textures/' + os.path.basename(ATLAS_PATH)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)
    return {'tris': tris, 'objects': len(out),
            'size_mm': tuple(round((mx[i] - mn[i]) * 1000, 1) for i in range(3)),
            'min_mm': tuple(round(mn[i] * 1000, 1) for i in range(3)),
            'heaviest': sorted(out.items(), key=lambda kv: -kv[1])[:8]}


RESULT = main()
print('RESULT', RESULT)
