"""Early-2000s 15-inch TFT LCD monitor (generic, c. 2002-03) - procedural build.

Run inside Blender:  exec(open('<ROOT>/scripts/build.py').read())
Rebuilds every LCD1_ datablock in the open file; the caller saves.

Invented design, sized like the 15" XGA desktop monitors of 2002-03 (all mm):
  head 351 x 295, 66 deep at the electronics hump; 15.0" 4:3 panel with a
  304.1 x 228.1 active area; silver bezel, 22 mm sides/top and a 42 mm chin with
  the OSD buttons, power button and LED; graphite rear shell with vents, VESA 100
  plate, rear-facing VGA (DE-15) and IEC C14 inlet; single-neck stand with a tilt
  hinge on a weighted oval base.  About 363 mm tall at the default 4 deg tilt.

Head coords: x right (seen from the front), d = depth back from the bezel face,
z up from the bottom edge of the head.  Head parts hang off the LCD1_Head empty,
which sits on the hinge axis, so rotating it about X tilts the head (-X = back).
LCD1_Screen is a single quad with a 0-1 UV over the active area (display texture).
"""
import bpy, bmesh, math, random
from mathutils import Vector

ROOT = '/Volumes/Extreme Pro/Projects/Virtual iMac/models/peripherals/lcd-display-1'
PFX = 'LCD1_'
MM = 0.001
FONT_DIR = '/System/Library/Fonts/Supplemental/'
BRAND = 'ARVENT'
MODEL = 'LX-15T'

# ---- head
W, H, R_OUT = 351.0, 295.0, 12.0
HEAD_CZ = H / 2
OPEN_W, OPEN_H, R_IN = 307.0, 231.0, 1.0
OPEN_Z0 = 42.0
OPEN_CZ = OPEN_Z0 + OPEN_H / 2
ACT_W, ACT_H = 304.1, 228.1
SCREEN_D = 6.5
BACK_D = 44.0
HUMP_W, HUMP_H, HUMP_R, HUMP_CZ, HUMP_D = 240.0, 180.0, 28.0, 135.0, 66.0
PIV_D, PIV_Z = 88.0, 110.0
TILT = 4.0
CHIN_Z = 20.0
BTN_X = (62.0, 80.0, 98.0, 116.0)
PWR_X, LED_X = 152.0, 138.0
PORT_X, PORT_CZ = 88.0, 70.0
# ---- stand (world mm)
HINGE_Y, HINGE_Z = 53.0, 172.0
BASE_W, BASE_D, BASE_R, BASE_CY = 240.0, 196.0, 78.0, 8.0
SEG = 8


def hp(x, d, z):
    return Vector((x * MM, (d - PIV_D) * MM, (z - PIV_Z) * MM))


def wp(x, y, z):
    return Vector((x * MM, y * MM, z * MM))


def rrect(w, h, r, seg=SEG, cx=0.0, cy=0.0):
    """Rounded rectangle, CCW, 4*(seg+1) points starting at the right end of the top-right arc."""
    r = max(0.05, min(r, w / 2 - 0.2, h / 2 - 0.2))
    hw, hh = w / 2 - r, h / 2 - r
    pts = []
    for sx, sy, a0 in ((hw, hh, 0), (-hw, hh, 90), (-hw, -hh, 180), (hw, -hh, 270)):
        for i in range(seg + 1):
            a = math.radians(a0 + 90.0 * i / seg)
            pts.append((cx + sx + r * math.cos(a), cy + sy + r * math.sin(a)))
    return pts


def circle(r, n=32, cx=0.0, cy=0.0):
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


# --------------------------------------------------------------------------
# mesh builder
# --------------------------------------------------------------------------
class MB:
    def __init__(s):
        s.v, s.f, s.fm, s.fs, s.mats, s.uv = [], [], [], [], [], {}

    def mi(s, mat):
        if mat not in s.mats:
            s.mats.append(mat)
        return s.mats.index(mat)

    def loop(s, pts):
        i0 = len(s.v)
        s.v.extend(pts)
        return list(range(i0, i0 + len(pts)))

    def face(s, idx, mat, smooth=True, uv=None):
        if uv is not None:
            s.uv[len(s.f)] = uv
        s.f.append(list(idx))
        s.fm.append(s.mi(mat))
        s.fs.append(smooth)

    def bridge(s, a, b, mat, smooth=True):
        n = len(a)
        for i in range(n):
            j = (i + 1) % n
            s.face([a[i], a[j], b[j], b[i]], mat, smooth)

    def loft(s, loops, mat, closed=False, cap0=None, cap1=None, smooth=True):
        ids = [s.loop(l) for l in loops]
        for k in range(len(ids) - 1):
            s.bridge(ids[k], ids[k + 1], mat, smooth)
        if closed:
            s.bridge(ids[-1], ids[0], mat, smooth)
        if cap0:
            s.face(ids[0][::-1], cap0, False)
        if cap1:
            s.face(ids[-1], cap1, False)
        return ids

    def prism(s, pts2, a0, a1, mapf, mat, cap=None, smooth=False):
        s.loft([[mapf(u, v, a0) for u, v in pts2], [mapf(u, v, a1) for u, v in pts2]],
               mat, cap0=cap or mat, cap1=cap or mat, smooth=smooth)

    def geom(s, verts, faces, mat, mapf, smooth=False):
        """Flat 2D geometry (u, v, w) mapped onto a surface; faces wound CCW for +w."""
        i0 = len(s.v)
        s.v.extend(mapf(*v) for v in verts)
        for f in faces:
            s.face([i0 + i for i in f], mat, smooth)

    def quad2(s, u0, v0, u1, v1, mat, mapf):
        s.geom([(u0, v0, 0), (u1, v0, 0), (u1, v1, 0), (u0, v1, 0)], [(0, 1, 2, 3)], mat, mapf)

    def build(s, name, coll, parent=None, smooth=32.0, recalc=True):
        me = bpy.data.meshes.new(PFX + name)
        me.from_pydata([tuple(v) for v in s.v], [], s.f)
        for m in s.mats:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', s.fm)
        me.polygons.foreach_set('use_smooth', s.fs)
        if s.uv:
            uvl = me.uv_layers.new(name='UVMap')
            for fi, uvs in s.uv.items():
                p = me.polygons[fi]
                for k, li in enumerate(p.loop_indices):
                    uvl.data[li].uv = uvs[k]
        if recalc:
            bm = bmesh.new()
            bm.from_mesh(me)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bm.to_mesh(me)
            bm.free()
        if smooth:
            me.set_sharp_from_angle(angle=math.radians(smooth))
        me.update()
        ob = bpy.data.objects.new(PFX + name, me)
        coll.objects.link(ob)
        ob.parent = parent
        return ob


def front_map(x0, z0, d0=-0.08):
    return lambda u, v, w=0.0: hp(x0 + u, d0 - w, z0 + v)


def rear_map(x0, z0, d0):
    return lambda u, v, w=0.0: hp(x0 - u, d0 + w, z0 + v)


def apply_mods(ob, smooth=32.0):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    me.name = old.name
    bpy.data.meshes.remove(old)
    if smooth:
        me.set_sharp_from_angle(angle=math.radians(smooth))
    return ob


def boolean(ob, cutter, op='DIFFERENCE', smooth=32.0, use_self=False):
    mod = ob.modifiers.new('bool', 'BOOLEAN')
    mod.operation = op
    mod.solver = 'EXACT'
    mod.use_self = use_self
    mod.object = cutter
    try:
        mod.material_mode = 'TRANSFER'
    except Exception:
        pass
    apply_mods(ob, smooth)
    me = cutter.data
    bpy.data.objects.remove(cutter)
    bpy.data.meshes.remove(me)
    return ob


def bevel(ob, width, segments=3, angle=35.0):
    mod = ob.modifiers.new('Bevel', 'BEVEL')
    mod.width = width * MM
    mod.segments = segments
    mod.limit_method = 'ANGLE'
    mod.angle_limit = math.radians(angle)
    mod.use_clamp_overlap = True
    mod.harden_normals = False
    return mod


# --------------------------------------------------------------------------
# text / print helpers
# --------------------------------------------------------------------------
def font(fn):
    f = bpy.data.fonts.get(PFX + fn)
    if f is None:
        f = bpy.data.fonts.load(FONT_DIR + fn)
        f.name = PFX + fn
    return f


def text_geom(body, size, fn='Arial.ttf', align='LEFT', spacing=1.0, res=3):
    """Glyph triangles in mm, baseline at v = 0."""
    cu = bpy.data.curves.new(PFX + 'tmp_text', 'FONT')
    cu.body = body
    cu.font = font(fn)
    cu.size = size
    cu.align_x = align
    cu.align_y = 'BOTTOM_BASELINE'
    cu.space_character = spacing
    cu.resolution_u = res
    ob = bpy.data.objects.new(PFX + 'tmp_text', cu)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    verts = [(v.co.x, v.co.y, 0.0) for v in me.vertices]
    faces = []
    for p in me.polygons:
        f = list(p.vertices)
        if p.normal.z < 0:
            f.reverse()
        faces.append(f)
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    bpy.data.meshes.remove(me)
    return verts, faces


def power_symbol(r=2.0, t=0.55, n=20):
    verts, faces = [], []
    a0, a1 = math.radians(125), math.radians(415)
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        verts.append((r * math.cos(a), r * math.sin(a), 0))
        verts.append(((r - t) * math.cos(a), (r - t) * math.sin(a), 0))
    for i in range(n):
        o0, i0, o1, i1 = 2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 3
        faces.append((o0, o1, i1, i0))
    k = len(verts)
    verts += [(-t / 2, 0.15, 0), (t / 2, 0.15, 0), (t / 2, r + 0.35, 0), (-t / 2, r + 0.35, 0)]
    faces.append((k, k + 1, k + 2, k + 3))
    return verts, faces


# --------------------------------------------------------------------------
# materials (procedural; a bake step can turn these into textures later)
# --------------------------------------------------------------------------
def lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def material(key, rgb, rough=0.5, metal=0.0, bump=0.0, grain=2500.0, bump_dist=0.0001,
             coat=0.0, spec=0.5, emit=None, emit_strength=0.0, rough_var=0.0, color_var=0.0):
    name = PFX + key
    m = bpy.data.materials.get(name)
    if m:
        bpy.data.materials.remove(m)
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    out = N('ShaderNodeOutputMaterial')
    out.location = (600, 0)
    b = N('ShaderNodeBsdfPrincipled')
    b.name = 'BSDF'
    L(b.outputs[0], out.inputs[0])
    col = tuple(lin(c) for c in rgb) + (1.0,)
    b.inputs['Base Color'].default_value = col
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    b.inputs['Specular IOR Level'].default_value = spec
    if coat:
        b.inputs['Coat Weight'].default_value = coat
        b.inputs['Coat Roughness'].default_value = 0.15
    if emit:
        b.inputs['Emission Color'].default_value = tuple(lin(c) for c in emit) + (1.0,)
        b.inputs['Emission Strength'].default_value = emit_strength
    tc = None
    if bump or rough_var or color_var:
        tc = N('ShaderNodeTexCoord')
        tc.location = (-900, 0)
    if bump:
        nz = N('ShaderNodeTexNoise')
        nz.location = (-600, -300)
        nz.inputs['Scale'].default_value = grain
        nz.inputs['Detail'].default_value = 3.0
        nz.inputs['Roughness'].default_value = 0.6
        L(tc.outputs['Object'], nz.inputs['Vector'])
        bp = N('ShaderNodeBump')
        bp.location = (-300, -300)
        bp.inputs['Strength'].default_value = bump
        bp.inputs['Distance'].default_value = bump_dist
        L(nz.outputs['Fac'], bp.inputs['Height'])
        L(bp.outputs['Normal'], b.inputs['Normal'])
    if rough_var:
        nz = N('ShaderNodeTexNoise')
        nz.location = (-600, 100)
        nz.inputs['Scale'].default_value = 18.0
        nz.inputs['Detail'].default_value = 4.0
        L(tc.outputs['Object'], nz.inputs['Vector'])
        mr = N('ShaderNodeMapRange')
        mr.location = (-300, 100)
        mr.inputs['From Min'].default_value = 0.3
        mr.inputs['From Max'].default_value = 0.7
        mr.inputs['To Min'].default_value = rough - rough_var
        mr.inputs['To Max'].default_value = rough + rough_var
        L(nz.outputs['Fac'], mr.inputs['Value'])
        L(mr.outputs['Result'], b.inputs['Roughness'])
    if color_var:
        nz = N('ShaderNodeTexNoise')
        nz.location = (-600, 400)
        nz.inputs['Scale'].default_value = 9.0
        nz.inputs['Detail'].default_value = 3.0
        L(tc.outputs['Object'], nz.inputs['Vector'])
        mx = N('ShaderNodeMix')
        mx.data_type = 'RGBA'
        mx.location = (-300, 400)
        dark = tuple(c * (1 - color_var) for c in col[:3]) + (1.0,)
        mx.inputs['Factor'].default_value = 0.5
        mx.inputs['A'].default_value = dark
        mx.inputs['B'].default_value = col
        L(nz.outputs['Fac'], mx.inputs['Factor'])
        L(mx.outputs['Result'], b.inputs['Base Color'])
    m.diffuse_color = col
    m.roughness = rough
    m.metallic = metal
    return m


def make_materials():
    return {
        'silver': material('Silver_Plastic', (182, 184, 189), rough=0.33, metal=0.8, bump=0.3, grain=9000,
                           bump_dist=0.00005, coat=0.45, rough_var=0.05, color_var=0.03),
        'graphite': material('Graphite_Plastic', (50, 52, 56), rough=0.52, bump=0.35, grain=2600,
                             bump_dist=0.00008, rough_var=0.06, color_var=0.05),
        'graphite_btn': material('Button_Plastic', (38, 39, 42), rough=0.4, bump=0.15, grain=3000,
                                 bump_dist=0.00005),
        'gap': material('Cavity', (7, 7, 8), rough=0.85),
        'screen': material('Screen', (13, 14, 15), rough=0.3, spec=0.5, emit=(0, 0, 0), emit_strength=0.0),
        'border': material('Panel_Border', (9, 9, 10), rough=0.45),
        'led': material('LED_Green', (40, 255, 90), rough=0.2, emit=(60, 255, 110), emit_strength=6.0),
        'ink_dark': material('Ink_Dark', (40, 42, 46), rough=0.5),
        'ink_light': material('Ink_Light', (150, 152, 156), rough=0.55),
        'ink_black': material('Ink_Black', (16, 16, 16), rough=0.45),
        'label': material('Label', (234, 233, 228), rough=0.42),
        'nickel': material('Nickel', (205, 205, 200), rough=0.26, metal=1.0, rough_var=0.06),
        'screw': material('Screw_Steel', (150, 150, 152), rough=0.32, metal=1.0),
        'vga_blue': material('VGA_Blue', (28, 58, 150), rough=0.42),
        'black': material('Black_Plastic', (20, 20, 21), rough=0.5, bump=0.2, grain=3000, bump_dist=0.00005),
        'rubber': material('Rubber', (14, 14, 14), rough=0.85),
    }


# --------------------------------------------------------------------------
# head
# --------------------------------------------------------------------------
def build_bezel(M, coll, head):
    def lp(kind, off, d):
        if kind == 'in':
            pts = rrect(OPEN_W + 2 * off, OPEN_H + 2 * off, R_IN + off, SEG, 0, OPEN_CZ)
        else:
            pts = rrect(W - 2 * off, H - 2 * off, R_OUT - off, SEG, 0, HEAD_CZ)
        return [hp(x, d, z) for x, z in pts]

    prof = [('in', 0.0, 9.0), ('in', 0.0, 2.6), ('in', 0.08, 2.25), ('in', 0.3, 2.0),
            ('in', 2.0, 0.3), ('in', 2.3, 0.08), ('in', 2.7, 0.0), ('out', 3.5, 0.0)]
    for k in range(1, 6):
        t = math.radians(18 * k)
        prof.append(('out', 3.5 - 3.5 * math.sin(t), 3.5 - 3.5 * math.cos(t)))
    prof += [('out', 0.4, 17.4), ('out', 0.6, 17.85), ('out', 1.0, 18.1), ('out', 1.6, 18.2),
             ('out', 4.5, 18.2)]
    mb = MB()
    mb.loft([lp(*p) for p in prof], M['silver'], closed=True)
    bez = mb.build('Bezel', coll, head)

    # holes for the buttons and the LED
    c = MB()
    fm = lambda u, v, a: hp(u, a, v)
    c.prism(circle(6.0, 40, PWR_X, CHIN_Z), -3, 6, fm, M['gap'])
    c.prism(circle(1.9, 20, LED_X, CHIN_Z), -3, 6, fm, M['gap'])
    for x in BTN_X:
        c.prism(rrect(11.8, 6.3, 2.95, 6, x, CHIN_Z), -3, 6, fm, M['gap'])
    boolean(bez, c.build('cut_bezel', coll, head, smooth=0))
    return bez


def build_panel(M, coll, head):
    # active area: single quad, UV 0-1 (viewed from the front, origin bottom-left)
    x0, x1 = -ACT_W / 2, ACT_W / 2
    z0, z1 = OPEN_CZ - ACT_H / 2, OPEN_CZ + ACT_H / 2
    mb = MB()
    vi = mb.loop([hp(x0, SCREEN_D, z0), hp(x1, SCREEN_D, z0), hp(x1, SCREEN_D, z1), hp(x0, SCREEN_D, z1)])
    mb.face(vi, M['screen'], False, uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
    scr = mb.build('Screen', coll, head, smooth=0, recalc=False)

    # black matrix border of the panel, tucked under the bezel lip
    bw, bh = OPEN_W + 3.0, OPEN_H + 3.0
    mb = MB()
    outer = mb.loop([hp(-bw / 2, SCREEN_D, OPEN_CZ - bh / 2), hp(bw / 2, SCREEN_D, OPEN_CZ - bh / 2),
                     hp(bw / 2, SCREEN_D, OPEN_CZ + bh / 2), hp(-bw / 2, SCREEN_D, OPEN_CZ + bh / 2)])
    inner = mb.loop([hp(x0, SCREEN_D, z0), hp(x1, SCREEN_D, z0), hp(x1, SCREEN_D, z1), hp(x0, SCREEN_D, z1)])
    for i in range(4):
        j = (i + 1) % 4
        mb.face([outer[i], outer[j], inner[j], inner[i]], M['border'], False)
    # panel module back (stops light leaking through the open bezel ring)
    back = mb.loop([hp(-bw / 2, 9.5, OPEN_CZ - bh / 2), hp(-bw / 2, 9.5, OPEN_CZ + bh / 2),
                    hp(bw / 2, 9.5, OPEN_CZ + bh / 2), hp(bw / 2, 9.5, OPEN_CZ - bh / 2)])
    mb.face(back, M['gap'], False)
    brd = mb.build('Panel_Border', coll, head, smooth=0, recalc=False)
    return scr, brd


def build_buttons(M, coll, head):
    mb = MB()
    prof = [(0.0, 4.0), (0.0, -0.55), (0.12, -0.9), (0.4, -1.12), (0.8, -1.2)]
    for x in BTN_X:
        loops = [[hp(u, d, v) for u, v in rrect(11.0 - 2 * o, 5.5 - 2 * o, 2.55 - o, 6, x, CHIN_Z)]
                 for o, d in prof]
        mb.loft(loops, M['graphite_btn'], cap0=M['graphite_btn'], cap1=M['graphite_btn'])
    btn = mb.build('Buttons', coll, head)

    mb = MB()
    prof = [(0.0, 4.0), (0.0, -0.9), (0.15, -1.3), (0.5, -1.58), (1.1, -1.7), (2.5, -1.62)]
    loops = [[hp(u, d, v) for u, v in circle(5.5 - o, 40, PWR_X, CHIN_Z)] for o, d in prof]
    mb.loft(loops, M['graphite_btn'], cap0=M['graphite_btn'], cap1=M['graphite_btn'])
    pwr = mb.build('Power_Button', coll, head)

    mb = MB()
    prof = [(0.0, 3.0), (0.0, -0.1), (0.25, -0.32), (0.7, -0.45), (1.1, -0.48)]
    loops = [[hp(u, d, v) for u, v in circle(1.5 - o, 20, LED_X, CHIN_Z)] for o, d in prof]
    mb.loft(loops, M['led'], cap0=M['led'], cap1=M['led'])
    led = mb.build('LED', coll, head)
    return btn, pwr, led


def build_front_print(M, coll, head):
    mb = MB()
    ink = M['ink_dark']
    try:
        bv, bf = text_geom(BRAND, 7.6, 'Futura.ttc', 'CENTER', 1.35, res=6)
    except Exception:
        bv, bf = text_geom(BRAND, 7.2, 'Arial Bold.ttf', 'CENTER', 1.3, res=6)
    mb.geom(bv, bf, ink, front_map(0.0, CHIN_Z - 0.36 * 7.6))
    v, f = text_geom(MODEL, 3.6, 'Arial Bold.ttf', 'LEFT', 1.05)
    mb.geom(v, f, ink, front_map(-155.0, 21.2))
    v, f = text_geom('15" TFT LCD', 2.5, 'Arial.ttf', 'LEFT', 1.1)
    mb.geom(v, f, ink, front_map(-155.0, 16.6))
    for x, txt, sz, fn in zip(BTN_X, ('MENU', '–', '+', 'AUTO'), (2.1, 3.2, 3.2, 2.1),
                              ('Arial Bold.ttf', 'Arial Bold.ttf', 'Arial Bold.ttf', 'Arial Bold.ttf')):
        v, f = text_geom(txt, sz, fn, 'CENTER', 1.08)
        base = 9.4 if sz < 3 else 8.9
        mb.geom(v, f, ink, front_map(x, base))
    v, f = power_symbol(1.9, 0.5)
    mb.geom(v, f, ink, front_map(PWR_X, 10.2))
    return mb.build('Front_Print', coll, head, smooth=0, recalc=False)


def build_rear(M, coll, head):
    # tapered back shell
    loops = []

    def add(inset, d, r):
        loops.append([hp(x, d, z) for x, z in rrect(W - 2 * inset, H - 2 * inset, r, SEG, 0, HEAD_CZ)])

    add(2.0, 17.6, 10.0)
    add(2.0, 18.8, 10.0)
    add(1.55, 19.25, 10.45)
    add(1.3, 19.9, 10.7)
    A, B, n = 27.0, BACK_D - 21.0, 10
    for k in range(n + 1):
        phi = k / n * math.pi / 2
        add(1.3 + A * (1 - math.cos(phi)), 21.0 + B * math.sin(phi), 10.7 + 21.3 * (1 - math.cos(phi)))
    mb = MB()
    mb.loft(loops, M['graphite'], cap0=M['graphite'], cap1=M['graphite'])
    rear = mb.build('Rear_Cover', coll, head)

    # electronics hump (PSU / scaler board), unioned onto the shell
    hprof = [(0.0, 40.0), (0.0, 42.0), (0.5, 48.0), (1.0, 54.0), (1.5, 60.0), (2.2, 62.6),
             (3.4, 64.5), (5.0, 65.6), (6.5, HUMP_D)]
    mb = MB()
    mb.loft([[hp(x, d, z) for x, z in rrect(HUMP_W - 2 * i, HUMP_H - 2 * i, HUMP_R - i, SEG, 0, HUMP_CZ)]
             for i, d in hprof], M['graphite'], cap0=M['graphite'], cap1=M['graphite'])
    boolean(rear, mb.build('hump', coll, head), 'UNION')

    # vents, port bays, lock slot
    c = MB()
    fm_back = lambda u, v, a: hp(u, a, v)       # outline in (x, z), extruded along d
    fm_top = lambda u, v, a: hp(u, v, a)        # outline in (x, d), extruded along z
    fm_side = lambda u, v, a: hp(a, u, v)       # outline in (d, z), extruded along x
    for z0 in (236.0, 249.5):
        for i in range(43):
            x = -126.0 + 6.0 * i
            c.prism(rrect(3.0, 10.0, 1.45, 4, x, z0 + 5.0), BACK_D - 3.5, BACK_D + 4.0, fm_back, M['gap'])
    for i in range(33):
        x = -96.0 + 6.0 * i
        c.prism(rrect(3.0, 11.0, 1.45, 4, x, 53.0), 220.6, 232.0, fm_top, M['gap'])
    for sx in (-1, 1):
        c.prism(rrect(40.0, 30.0, 3.0, 4, sx * PORT_X, PORT_CZ), 57.0, HUMP_D + 4.0, fm_back, M['graphite'])
    c.prism(rrect(3.2, 7.2, 0.6, 2, 52.0, 72.0), HUMP_W / 2 - 6.0, HUMP_W / 2 + 4.0, fm_side, M['gap'])
    boolean(rear, c.build('cut_rear', coll, head, smooth=0))

    # VESA 100 mounting plate
    mb = MB()
    vprof = [(0.0, 65.0), (0.0, 67.2), (0.35, 67.75), (0.9, 68.0)]
    mb.loft([[hp(x, d, z) for x, z in rrect(116 - 2 * o, 116 - 2 * o, 6 - o, 6, 0, PIV_Z)] for o, d in vprof],
            M['graphite'], cap0=M['graphite'], cap1=M['graphite'])
    vesa = mb.build('VESA_Plate', coll, head)

    # four pan-head screws with a cross recess
    mb = MB()
    sprof = [(3.75, 67.0), (3.75, 68.6), (3.5, 69.2), (2.9, 69.65), (1.8, 69.9)]
    pos = [(sx * 50.0, PIV_Z + sz * 50.0) for sx in (-1, 1) for sz in (-1, 1)]
    for x, z in pos:
        mb.loft([[hp(u, d, v) for u, v in circle(r, 24, x, z)] for r, d in sprof],
                M['screw'], cap0=M['screw'], cap1=M['screw'])
    screws = mb.build('Screws', coll, head)
    c = MB()
    for x, z in pos:
        c.prism(rrect(3.6, 0.75, 0.2, 1, x, z), 69.0, 71.0, fm_back, M['gap'])
        c.prism(rrect(0.75, 3.6, 0.2, 1, x, z), 69.0, 71.0, fm_back, M['gap'])
    boolean(screws, c.build('cut_screws', coll, head, smooth=0), use_self=True)
    return rear, vesa, screws


def build_hinge_head(M, coll, head):
    """Two lugs from the VESA plate to the hinge axis plus the hinge caps."""
    C, r = (PIV_D, PIV_Z), 15.0

    def tangent(P, upper):
        dx, dy = P[0] - C[0], P[1] - C[1]
        dist = math.hypot(dx, dy)
        a, b = math.atan2(dy, dx), math.acos(r / dist)
        return a - b if upper else a + b

    Pt, Pb = (66.5, PIV_Z + 26.0), (66.5, PIV_Z - 26.0)
    at, ab = tangent(Pt, True), tangent(Pb, False)
    outline = [Pt]
    n = 18
    for i in range(n + 1):
        a = at + (ab - at) * i / n
        outline.append((C[0] + r * math.cos(a), C[1] + r * math.sin(a)))
    outline.append(Pb)
    mb = MB()
    fm = lambda u, v, a: hp(a, u, v)
    for x0, x1 in ((37.0, 47.0), (-47.0, -37.0)):
        mb.prism(outline, x0, x1, fm, M['graphite'], smooth=True)
    lugs = mb.build('Hinge_Lugs', coll, head)
    bevel(lugs, 1.0, 3, 40)

    mb = MB()
    cprof = [(10.0, 47.0), (10.0, 48.4), (9.6, 48.9), (8.8, 49.25), (7.5, 49.45), (5.5, 49.55)]
    for sx in (1, -1):
        loops = [[hp(sx * x, PIV_D + rr * math.cos(t), PIV_Z + rr * math.sin(t))
                  for t in (2 * math.pi * i / 40 for i in range(40))] for rr, x in cprof]
        mb.loft(loops, M['silver'], cap0=M['silver'], cap1=M['silver'])
    caps = mb.build('Hinge_Caps', coll, head)
    return lugs, caps


def build_rear_print(M, coll, head):
    mb = MB()
    ink = M['ink_light']
    dS = HUMP_D + 0.08
    v, f = text_geom('VGA', 2.8, 'Arial Bold.ttf', 'CENTER', 1.1)
    mb.geom(v, f, ink, rear_map(PORT_X, PORT_CZ + 19.0, dS))
    v, f = text_geom('AC IN', 2.8, 'Arial Bold.ttf', 'CENTER', 1.1)
    mb.geom(v, f, ink, rear_map(-PORT_X, PORT_CZ + 23.0, dS))
    v, f = text_geom('100-240V~  50/60Hz  0.8A', 1.9, 'Arial.ttf', 'CENTER', 1.05)
    mb.geom(v, f, ink, rear_map(-PORT_X, PORT_CZ + 19.0, dS))
    prn = mb.build('Rear_Print', coll, head, smooth=0, recalc=False)

    # rating label
    mb = MB()
    lz, lw, lh = 192.0, 80.0, 40.0
    mb.loft([[hp(x, d, z) for x, z in rrect(lw, lh, 1.5, 3, 0, lz)] for d in (HUMP_D - 0.1, HUMP_D + 0.2)],
            M['label'], cap0=M['label'], cap1=M['label'], smooth=False)
    label = mb.build('Label', coll, head, smooth=0)

    mb = MB()
    ink = M['ink_black']
    dL = HUMP_D + 0.28
    lx = lw / 2 - 3.5     # left edge as seen from behind is +x
    lines = [('LCD COLOR MONITOR', 3.0, 'Arial Bold.ttf', 206.6),
             ('MODEL NO.: ' + MODEL, 2.2, 'Arial.ttf', 202.2),
             ('INPUT: 100-240V~ 50/60Hz 0.8A', 1.9, 'Arial.ttf', 198.9),
             ('S/N: LX15T0307A004812', 1.9, 'Arial.ttf', 195.6),
             ('MFD: JULY 2003', 1.7, 'Arial.ttf', 182.6),
             ('MADE IN TAIWAN', 1.7, 'Arial Bold.ttf', 179.4)]
    for txt, sz, fn, z in lines:
        v, f = text_geom(txt, sz, fn, 'LEFT', 1.04)
        mb.geom(v, f, ink, rear_map(lx, z, dL))
    rnd = random.Random(15)
    u = 0.0
    m = rear_map(lx, 186.0, dL)
    while u < 44.0:
        w = rnd.choice((0.28, 0.28, 0.56, 0.84))
        mb.quad2(u, 0.0, u + w, 6.0, ink, m)
        u += w + rnd.choice((0.28, 0.28, 0.56, 0.84))
    # boxed class mark on the right
    bx0, bx1, bz0, bz1, t = 50.0, 73.0, 184.0, 204.0, 0.35
    m = rear_map(lx, 0.0, dL)
    for a, b_, c_, d_ in ((bx0, bz0, bx1, bz0 + t), (bx0, bz1 - t, bx1, bz1),
                          (bx0, bz0, bx0 + t, bz1), (bx1 - t, bz0, bx1, bz1)):
        mb.quad2(a, b_, c_, d_, ink, m)
    for txt, sz, z in (('CLASS B', 2.4, 197.0), ('ITE', 3.4, 191.4), ('CHECKED', 1.6, 187.0)):
        v, f = text_geom(txt, sz, 'Arial Bold.ttf', 'CENTER', 1.05)
        mb.geom(v, f, ink, rear_map(lx - (bx0 + bx1) / 2, z, dL))
    ltxt = mb.build('Label_Print', coll, head, smooth=0, recalc=False)
    return prn, label, ltxt


def build_ports(M, coll, head):
    fm = lambda u, v, a: hp(u, a, v)
    # ---- VGA (DE-15 female) on the +x side
    cx, cz, d0 = PORT_X, PORT_CZ, 57.0
    mb = MB()
    mb.prism(rrect(30.8, 12.5, 1.0, 3, cx, cz), d0 - 1.0, d0 + 0.8, fm, M['nickel'])

    def dpoly(off, seg=4):
        # trapezoid with rounded corners
        tw, bw, h, r = 16.6 + 2 * off, 13.8 + 2 * off, 8.2 + 2 * off, 1.2 + off
        P = [(tw / 2, h / 2), (-tw / 2, h / 2), (-bw / 2, -h / 2), (bw / 2, -h / 2)]
        pts = []
        for k in range(4):
            p0, p1, p2 = Vector(P[k - 1]), Vector(P[k]), Vector(P[(k + 1) % 4])
            a, b = (p0 - p1).normalized(), (p2 - p1).normalized()
            half = a.angle(b) / 2
            dist = r / math.tan(half)
            ta, tb = p1 + a * dist, p1 + b * dist
            bis = (a + b).normalized()
            cc = p1 + bis * (r / math.sin(half))
            a0 = math.atan2(ta.y - cc.y, ta.x - cc.x)
            a1 = math.atan2(tb.y - cc.y, tb.x - cc.x)
            while a1 - a0 > math.pi:
                a1 -= 2 * math.pi
            while a0 - a1 > math.pi:
                a1 += 2 * math.pi
            for i in range(seg + 1):
                a_ = a0 + (a1 - a0) * i / seg
                pts.append((cx + cc.x + r * math.cos(a_), cz + cc.y + r * math.sin(a_)))
        return pts

    shell = MB()
    shell.loft([[fm(u, v, d) for u, v in dpoly(0.0)] for d in (d0 + 0.5, d0 + 6.0)], M['nickel'],
               cap0=M['nickel'], cap1=M['nickel'])
    for sx in (-1, 1):
        hexp = [(cx + sx * 12.5 + 2.6 * math.cos(math.radians(30 + 60 * i)),
                 cz + 2.6 * math.sin(math.radians(30 + 60 * i))) for i in range(6)]
        mb.prism(hexp, d0 + 0.5, d0 + 5.6, fm, M['nickel'])
    vga = mb.build('Port_VGA_Frame', coll, head, smooth=30)
    bevel(vga, 0.25, 1, 40)
    shell_ob = shell.build('Port_VGA_Shell', coll, head, smooth=30)
    # blue insert sits a hair inside the D shell
    ins = MB()
    ins.loft([[fm(u, v, d) for u, v in dpoly(-0.5)] for d in (d0 + 4.0, d0 + 6.25)], M['vga_blue'],
             cap0=M['vga_blue'], cap1=M['vga_blue'])
    insert = ins.build('Port_VGA_Insert', coll, head, smooth=30)
    c = MB()
    # DE-15: three rows of five on a 2.29 mm pitch, middle row staggered half a pitch
    for dz, shift in ((1.98, 0.0), (0.0, -1.145), (-1.98, 0.0)):
        for i in range(5):
            c.prism(circle(0.5, 10, cx + (i - 2) * 2.29 + shift, cz + dz), d0 + 3.0, d0 + 7.0, fm, M['gap'])
    boolean(insert, c.build('cut_vga', coll, head, smooth=0), smooth=30)
    # threaded holes in the jack screws
    c = MB()
    for sx in (-1, 1):
        c.prism(circle(1.4, 14, cx + sx * 12.5, cz), d0 + 2.0, d0 + 7.0, fm, M['gap'])
    boolean(vga, c.build('cut_jack', coll, head, smooth=0), smooth=30)

    # ---- IEC C14 inlet on the -x side
    cx = -PORT_X
    mb = MB()
    mb.prism(rrect(31.0, 23.0, 1.5, 3, cx, PORT_CZ), d0 - 1.0, d0 + 7.0, fm, M['black'])
    iec = mb.build('Port_Power', coll, head, smooth=30)
    bevel(iec, 0.4, 2, 40)
    # keyed recess: 24 x 16 with the top corners chamfered
    w2, h2, ch = 12.0, 8.0, 4.0
    rec = [(cx + w2, PORT_CZ - h2), (cx + w2, PORT_CZ + h2 - ch), (cx + w2 - ch, PORT_CZ + h2),
           (cx - w2 + ch, PORT_CZ + h2), (cx - w2, PORT_CZ + h2 - ch), (cx - w2, PORT_CZ - h2)]
    c = MB()
    c.prism(rec, d0 + 1.5, d0 + 9.0, fm, M['gap'])
    boolean(iec, c.build('cut_iec', coll, head, smooth=0), smooth=30)
    mb = MB()
    for px, pz in ((cx - 7.0, PORT_CZ - 3.0), (cx + 7.0, PORT_CZ - 3.0), (cx, PORT_CZ + 4.0)):
        mb.prism(rrect(1.6, 4.0, 0.3, 1, px, pz), d0 + 1.0, d0 + 6.2, fm, M['nickel'])
    pins = mb.build('Port_Power_Pins', coll, head, smooth=30)
    return vga, shell_ob, insert, iec, pins


# --------------------------------------------------------------------------
# stand
# --------------------------------------------------------------------------
def build_stand(M, coll, root):
    # weighted base: flat bottom, drafted side, filleted top edge, slightly domed top
    bprof = [(4.0, 1.5), (2.0, 1.6), (0.9, 2.1), (0.3, 2.9), (0.0, 4.0), (0.25, 12.0), (0.55, 14.2),
             (1.2, 15.8), (2.3, 16.9), (3.6, 17.5), (5.0, 17.8), (12.0, 18.4), (25.0, 18.9),
             (45.0, 19.3), (70.0, 19.55)]
    mb = MB()
    mb.loft([[wp(x, y, z) for x, y in rrect(BASE_W - 2 * i, BASE_D - 2 * i, BASE_R - i, 12, 0, BASE_CY)]
             for i, z in bprof], M['graphite'], cap0=M['graphite'], cap1=M['graphite'])
    base = mb.build('Base', coll, root)

    # neck, flaring into the base
    yb, yt, zb = 56.0, HINGE_Y, 17.0

    def yc(z):
        return yb + (yt - yb) * (z - zb) / (HINGE_Z - zb)

    nprof = [(17.0, 104, 50, 24), (19.3, 100, 47, 22), (20.5, 93, 41, 18), (23.0, 87, 36, 15),
             (28.0, 84, 33.5, 13.5), (40.0, 82, 32.4, 13)]
    for k in range(1, 7):
        t = k / 6
        nprof.append((40.0 + (HINGE_Z - 40.0) * t, 82 - 10 * t, 32.4 - 1.4 * t, 13 - 1 * t))
    mb = MB()
    mb.loft([[wp(x, y, z) for x, y in rrect(w, d, r, SEG, 0, yc(z))] for z, w, d, r in nprof],
            M['graphite'], cap0=M['graphite'], cap1=M['graphite'])
    neck = mb.build('Neck', coll, root)

    # hinge barrel on top of the neck
    mb = MB()
    bp = [(-36.0, 14.6), (-35.75, 15.5), (-35.3, 15.9), (-34.8, 16.0), (34.8, 16.0), (35.3, 15.9),
          (35.75, 15.5), (36.0, 14.6)]
    loops = [[wp(x, HINGE_Y + rr * math.cos(t), HINGE_Z + rr * math.sin(t))
              for t in (2 * math.pi * i / 48 for i in range(48))] for x, rr in bp]
    mb.loft(loops, M['graphite'], cap0=M['graphite'], cap1=M['graphite'])
    barrel = mb.build('Hinge_Barrel', coll, root)

    # cable management loop on the back of the neck
    mb = MB()
    cyc = yc(96.0) + 19.4
    o = rrect(30.0, 22.0, 7.0, 6, 0, cyc)
    i_ = rrect(23.0, 15.0, 4.0, 6, 0, cyc)
    mb.loft([[wp(x, y, 92.0) for x, y in o], [wp(x, y, 100.0) for x, y in o],
             [wp(x, y, 100.0) for x, y in i_], [wp(x, y, 92.0) for x, y in i_]],
            M['graphite'], closed=True, smooth=False)
    clip = mb.build('Cable_Clip', coll, root)
    bevel(clip, 0.7, 2, 40)

    # rubber feet
    mb = MB()
    for sx in (-1, 1):
        for sy in (-1, 1):
            fx, fy = sx * 82.0, BASE_CY + sy * 62.0
            mb.loft([[wp(x, y, z) for x, y in circle(r, 24, fx, fy)] for r, z in ((6.3, 0.0), (7.0, 0.6), (7.0, 2.2))],
                    M['rubber'], cap0=M['rubber'], cap1=M['rubber'])
    feet = mb.build('Feet', coll, root)
    return base, neck, barrel, clip, feet


# --------------------------------------------------------------------------
# stage (camera, lights, world) - kept in its own collection
# --------------------------------------------------------------------------
def look_at(ob, target):
    d = Vector(target) - ob.location
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def build_stage(scene):
    st = bpy.data.collections.new(PFX + 'Stage')
    scene.collection.children.link(st)
    cam = bpy.data.objects.new(PFX + 'Camera', bpy.data.cameras.new(PFX + 'Camera'))
    st.objects.link(cam)
    cam.location = (-0.62, -0.92, 0.46)
    cam.data.lens = 55
    look_at(cam, (0.0, 0.0, 0.2))
    scene.camera = cam
    for name, loc, size, energy in (('Key', (-0.8, -0.7, 1.0), 0.9, 45.0),
                                    ('Fill', (1.0, -0.6, 0.45), 1.2, 14.0),
                                    ('Rim', (0.4, 1.0, 0.8), 0.7, 40.0)):
        li = bpy.data.lights.new(PFX + name, 'AREA')
        li.size = size
        li.energy = energy
        ob = bpy.data.objects.new(PFX + name, li)
        st.objects.link(ob)
        ob.location = loc
        look_at(ob, (0.0, 0.0, 0.18))
    world = scene.world or bpy.data.worlds.new(PFX + 'World')
    scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld')
    bg = nt.nodes.new('ShaderNodeBackground')
    bg.inputs['Strength'].default_value = 0.3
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


# --------------------------------------------------------------------------
def reset(scene):
    for o in list(bpy.data.objects):
        if o.name.startswith(PFX):
            bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections):
        if c.name.startswith(PFX) or (c.name == 'Collection' and not c.all_objects):
            bpy.data.collections.remove(c)
    for blk in (bpy.data.meshes, bpy.data.materials, bpy.data.curves, bpy.data.cameras, bpy.data.lights,
                bpy.data.fonts):
        for b in list(blk):
            if b.name.startswith(PFX) or b.users == 0:
                blk.remove(b)
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.length_unit = 'MILLIMETERS'


def main():
    scene = bpy.context.scene
    reset(scene)
    M = make_materials()
    coll = bpy.data.collections.new(PFX + 'Model')
    scene.collection.children.link(coll)
    root = bpy.data.objects.new(PFX + 'Root', None)
    coll.objects.link(root)
    root.empty_display_size = 0.12
    head = bpy.data.objects.new(PFX + 'Head', None)
    coll.objects.link(head)
    head.parent = root
    head.empty_display_size = 0.05
    head.location = (0.0, HINGE_Y * MM, HINGE_Z * MM)
    head.rotation_euler = (math.radians(-TILT), 0.0, 0.0)
    bpy.context.view_layer.update()

    build_bezel(M, coll, head)
    build_panel(M, coll, head)
    build_buttons(M, coll, head)
    build_front_print(M, coll, head)
    build_rear(M, coll, head)
    build_hinge_head(M, coll, head)
    build_rear_print(M, coll, head)
    build_ports(M, coll, head)
    build_stand(M, coll, root)
    build_stage(scene)
    for f in list(bpy.data.fonts):      # all text is mesh by now
        if f.name.startswith(PFX):
            bpy.data.fonts.remove(f)
    bpy.context.view_layer.update()
    tris = 0
    out = {}
    for o in coll.objects:
        if o.type == 'MESH':
            n = sum(len(p.vertices) - 2 for p in o.data.polygons)
            tris += n
            out[o.name] = n
    return {'objects': out, 'tris': tris}


RESULT = main()
