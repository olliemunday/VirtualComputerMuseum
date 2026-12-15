"""Early-2000s PC 'Internet' keyboard + optical wheel mouse (generic, c. 2002) - procedural build.

Run:  /Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup \
          --python <ROOT>/scripts/build.py
Rebuilds every KBM1_ datablock (and the key_* keycaps), renders the legend atlas into
textures/, and saves keyboard-mouse-1.blend.

An invented design in the silver-and-graphite style of 2002-03, branded like the ARVENT LX-15T LCD
(lcd-display-1).  Sizes follow the real products of the time (all mm):
  keyboard  476 x 212 x 31 (legs folded; c. 39 with the legs out), cf. Microsoft Wireless
            Keyboard 2000: 477 x 212 x 38.7 (legs extended).  104-key US ANSI layout on the
            standard 19.05 mm pitch (22.5 U key field), sculpted cylindrical keycaps, 4 deg deck,
            16 hot keys (web, launch, media, ACPI power/sleep/wake), volume roller, Num/Caps/Scroll
            LEDs, clip-on palm rest, fold-out legs, PS/2 (purple) cable.
  mouse     122 x 64 x 38, cf. Microsoft Wheel Mouse Optical 1.1a: 124 x 66.6 x 39.6.  Two
            buttons + rubber wheel, silver top shell, graphite grips, red optical sensor, PTFE feet,
            PS/2 (green) cable.

Frame: x right, y away from the user (the machine is at +y), z up, desk at z = 0, metres.  The
keyboard's front edge faces -y; the mouse's buttons and cable face +y.  Keys are child meshes named
key_<name> (desk-keyboard.ts); KBM1_Keyboard and KBM1_Mouse are the parents to move.  The cables
and PS/2 plugs live in their own collection (KBM1_Cables) so they can be left out of an export.
"""
import bpy, bmesh, math, os, random
from mathutils import Vector, Matrix

ROOT = '/Volumes/Extreme Pro/Projects/Virtual iMac/models/peripherals/keyboard-mouse-1'
TEX = ROOT + '/textures'
BLEND = ROOT + '/keyboard-mouse-1.blend'
ATLAS_PATH = TEX + '/kbm1_atlas.png'
PFX = 'KBM1_'
MM = 0.001
FONTS = '/System/Library/Fonts/Supplemental/'
BRAND = 'ARVENT'
KB_MODEL, MS_MODEL = 'KB-2210', 'MO-2210'
U = 19.05

# ------------------------------------------------------------------ keyboard dimensions (mm)
KW = 476.0
KY_FRONT, KY_JOINT, KY_BACK = -106.0, -55.0, 106.0   # palm-rest front, body front, body back
PR_BACK = KY_JOINT - 0.7                             # palm rest's back edge (small gap to the body)
Z_PART = 10.0            # parting line between the silver top case and the graphite bottom case
Z_BOT = 2.0              # underside of the cases (rubber feet below)
TH = math.radians(4.0)   # deck tilt
DZ0 = 20.0               # deck height at the body's front edge
R_BACK, R_FRONT = 14.0, 4.0
ROLL, ROLL_FRONT = 6.0, 2.0
K0X = -22.5 * U / 2      # left edge of the key field
S_R0 = 11.0              # deck distance from the body's front edge to the space-bar row
CAP_H0 = -2.2            # keycap skirt bottom, below the deck surface
WELL = 4.8               # depth of the key wells
CAP_GAP = 0.95
# rows: (top-centre height above the skirt bottom, top tilt in degrees, + = faces the typist)
PROFILE = {0: (9.0, -7.0), 1: (8.8, -3.0), 2: (8.6, 0.0), 3: (8.8, 3.0), 4: (9.4, 7.0), 5: (9.4, 7.0)}
HOT_W, HOT_D = 14.0, 7.2
LED_S_OFF = 7.0

# ------------------------------------------------------------------ mouse dimensions (mm)
MOUSE_AT = (325.0, -15.0)
M_L2, M_WMAX, M_N = 61.0, 32.0, 2.4
M_ZRIM = 12.0
M_P, M_Q = 2.3, 2.0
M_BASE = 0.7

CAB_R_KB, CAB_R_MS = 2.1, 1.75


def row_s(r):
    return S_R0 + (r + (0.5 if r >= 5 else 0.0)) * U


S_HOT = row_s(5) + U + 8.0


def dk(x, s, h=0.0):
    """Deck frame -> keyboard frame (mm): x across, s along the deck from the body front, h above it."""
    return Vector((x, KY_JOINT + s * math.cos(TH) - h * math.sin(TH), DZ0 + s * math.sin(TH) + h * math.cos(TH)))


DECK_N = Vector((0.0, -math.sin(TH), math.cos(TH)))


def deck_z(y):
    return DZ0 + (y - KY_JOINT) * math.tan(TH)


# ------------------------------------------------------------------ key table
KEYS = []


def K(name, leg, x, row, w=1.0, h=1):
    KEYS.append(dict(name=name, leg=leg, x=x, row=row, w=w, h=h))


K('esc', ('W', 'Esc'), 0, 5)
for _i in range(12):
    K('f%d' % (_i + 1), ('F', 'F%d' % (_i + 1)), 2 + _i + (0.5 if _i >= 4 else 0) + (0.5 if _i >= 8 else 0), 5)
K('print_screen', ('NAV', 'Print\nScreen', 'SysRq'), 15.25, 5)
K('scroll_lock', ('NAV', 'Scroll\nLock'), 16.25, 5)
K('pause', ('NAV', 'Pause', 'Break'), 17.25, 5)
for _i, (_n, _a, _b) in enumerate([('grave', '~', '`'), ('1', '!', '1'), ('2', '@', '2'), ('3', '#', '3'), ('4', '$', '4'),
                                   ('5', '%', '5'), ('6', '^', '6'), ('7', '&', '7'), ('8', '*', '8'), ('9', '(', '9'),
                                   ('0', ')', '0'), ('minus', '_', '-'), ('equals', '+', '=')]):
    K(_n, ('P', _a, _b), _i, 4)
K('delete', ('BKSP',), 13, 4, 2)
K('insert', ('NAV', 'Insert'), 15.25, 4)
K('home', ('NAV', 'Home'), 16.25, 4)
K('page_up', ('NAV', 'Page\nUp'), 17.25, 4)
K('num_clear', ('NAV', 'Num\nLock'), 18.5, 4)
K('num_divide', ('C', '/'), 19.5, 4)
K('num_multiply', ('C', '*'), 20.5, 4)
K('num_minus', ('C', '−'), 21.5, 4)
K('tab', ('TAB',), 0, 3, 1.5)
for _i, _c in enumerate('qwertyuiop'):
    K(_c, ('L', _c.upper()), 1.5 + _i, 3)
K('bracket_left', ('P', '{', '['), 11.5, 3)
K('bracket_right', ('P', '}', ']'), 12.5, 3)
K('backslash', ('P', '|', '\\'), 13.5, 3, 1.5)
K('forward_delete', ('NAV', 'Delete'), 15.25, 3)
K('end', ('NAV', 'End'), 16.25, 3)
K('page_down', ('NAV', 'Page\nDown'), 17.25, 3)
K('num_7', ('N', '7', 'Home'), 18.5, 3)
K('num_8', ('N', '8', 'UP'), 19.5, 3)
K('num_9', ('N', '9', 'PgUp'), 20.5, 3)
K('num_plus', ('C', '+'), 21.5, 2, 1, 2)
K('caps_lock', ('MOD', 'Caps Lock'), 0, 2, 1.75)
for _i, _c in enumerate('asdfghjkl'):
    K(_c, ('L', _c.upper()), 1.75 + _i, 2)
K('semicolon', ('P', ':', ';'), 10.75, 2)
K('quote', ('P', '"', "'"), 11.75, 2)
K('return', ('ENTER',), 12.75, 2, 2.25)
K('num_4', ('N', '4', 'LEFT'), 18.5, 2)
K('num_5', ('N', '5', ''), 19.5, 2)
K('num_6', ('N', '6', 'RIGHT'), 20.5, 2)
K('shift_left', ('SHIFT',), 0, 1, 2.25)
for _i, _c in enumerate('zxcvbnm'):
    K(_c, ('L', _c.upper()), 2.25 + _i, 1)
K('comma', ('P', '<', ','), 9.25, 1)
K('period', ('P', '>', '.'), 10.25, 1)
K('slash', ('P', '?', '/'), 11.25, 1)
K('shift_right', ('SHIFT',), 12.25, 1, 2.75)
K('arrow_up', ('ARROW', 'up'), 16.25, 1)
K('num_1', ('N', '1', 'End'), 18.5, 1)
K('num_2', ('N', '2', 'DOWN'), 19.5, 1)
K('num_3', ('N', '3', 'PgDn'), 20.5, 1)
K('num_enter', ('MOD', 'Enter'), 21.5, 0, 1, 2)
K('control_left', ('MOD', 'Ctrl'), 0, 0, 1.25)
K('command_left', ('WIN',), 1.25, 0, 1.25)
K('option_left', ('MOD', 'Alt'), 2.5, 0, 1.25)
K('space', None, 3.75, 0, 6.25)
K('option_right', ('MOD', 'Alt'), 10, 0, 1.25)
K('command_right', ('WIN',), 11.25, 0, 1.25)
K('menu', ('MENU',), 12.5, 0, 1.25)
K('control_right', ('MOD', 'Ctrl'), 13.75, 0, 1.25)
K('arrow_left', ('ARROW', 'left'), 15.25, 0)
K('arrow_down', ('ARROW', 'down'), 16.25, 0)
K('arrow_right', ('ARROW', 'right'), 17.25, 0)
K('num_0', ('N', '0', 'Ins'), 18.5, 0, 2)
K('num_decimal', ('N', '.', 'Del'), 20.5, 0)
HOMING = {'f', 'j', 'num_5'}

HOT = []


def hot_group(cx, items, pitch=18.4):
    for i, (name, icon, label) in enumerate(items):
        HOT.append(dict(name=name, icon=icon, label=label, x=cx + (i - (len(items) - 1) / 2) * pitch))


hot_group(K0X + 4 * U, [('browser_back', 'back', 'Back'), ('browser_forward', 'forward', 'Forward'),
                        ('browser_search', 'search', 'Search'), ('browser_home', 'home', 'Home')])
hot_group(K0X + 8.5 * U, [('launch_mail', 'mail', 'Mail'), ('browser_favorites', 'star', 'Favorites'),
                          ('launch_app1', 'computer', 'My Computer'), ('launch_app2', 'calc', 'Calculator')])
hot_group(K0X + 13 * U, [('media_previous', 'prev', 'Previous'), ('media_play_pause', 'play', 'Play/Pause'),
                         ('media_stop', 'stop', 'Stop'), ('media_next', 'next', 'Next')])
HOT.append(dict(name='mute', icon='mute', label='Mute', x=K0X + 16.75 * U - 12.0))
ROLLER_X = K0X + 16.75 * U + 9.5
hot_group(K0X + 20.5 * U, [('power', 'power', 'Power'), ('sleep', 'sleep', 'Sleep'), ('wake', 'wake', 'Wake')])
LED_X = K0X + 20.5 * U
LEDS = [('NumLock', 'Num Lock', -U, True), ('CapsLock', 'Caps Lock', 0.0, False), ('ScrollLock', 'Scroll Lock', U, False)]


def key_geom(k):
    """Footprint centre (x, s), bottom size, top size, profile for a key-table entry."""
    w, hh = k['w'], k['h']
    x0 = K0X + k['x'] * U
    s0 = row_s(k['row'])
    bw, bd = w * U - CAP_GAP, hh * U - CAP_GAP
    tw, td = bw - 2 * 2.85, bd - 2 * 2.6
    if hh == 2:
        a, b = PROFILE[k['row']], PROFILE[k['row'] + 1]
        prof = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    else:
        prof = PROFILE[k['row']]
    return x0 + w * U / 2, s0 + hh * U / 2, bw, bd, tw, td, prof


# ==================================================================== mesh helpers
class MB:
    """Mesh builder; vertices in mm in the parent's frame, converted to metres about an origin."""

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

    def face(s, idx, mat, smooth=True, uv=None):
        if uv is not None:
            s.uv[len(s.f)] = list(uv)
        s.f.append(list(idx))
        s.fm.append(s.mi(mat))
        s.fs.append(smooth)
        return len(s.f) - 1

    def bridge(s, a, b, mat, smooth=True, closed=True, uv=None):
        n = len(a)
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            s.face([a[i], a[j], b[j], b[i]], mat, smooth, None if uv is None else [uv] * 4)

    def fan(s, ring, center, mat, smooth=True, uv=None, flip=False):
        n = len(ring)
        for i in range(n):
            j = (i + 1) % n
            f = [ring[i], ring[j], center]
            s.face(f[::-1] if flip else f, mat, smooth, None if uv is None else [uv] * 3)

    def build(s, name, coll, parent=None, origin=(0.0, 0.0, 0.0), smooth=40.0, recalc=True):
        o = Vector(origin)
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple((v - o) * MM) for v in s.v], [], s.f)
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
        me.validate()
        if smooth:
            me.set_sharp_from_angle(angle=math.radians(smooth))
        me.update()
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        ob.parent = parent
        ob.location = o * MM
        return ob


def rr_pts(w, d, r, seg=3, nx=0, ns=0, cx=0.0, cy=0.0):
    """Rounded rectangle, CCW from +z, extra points along the straight edges (same count for any size)."""
    r = max(0.02, min(r, w / 2 - 0.01, d / 2 - 0.01))
    hw, hd = w / 2, d / 2
    pts = []

    def arc(ccx, ccy, a0):
        for i in range(seg + 1):
            a = math.radians(a0 + 90.0 * i / seg)
            pts.append((cx + ccx + r * math.cos(a), cy + ccy + r * math.sin(a)))

    def edge(p, q, n):
        for i in range(1, n + 1):
            t = i / (n + 1)
            pts.append((cx + p[0] + (q[0] - p[0]) * t, cy + p[1] + (q[1] - p[1]) * t))

    arc(hw - r, hd - r, 0)
    edge((hw - r, hd), (-hw + r, hd), nx)
    arc(-hw + r, hd - r, 90)
    edge((-hw, hd - r), (-hw, -hd + r), ns)
    arc(-hw + r, -hd + r, 180)
    edge((-hw + r, -hd), (hw - r, -hd), nx)
    arc(hw - r, -hd + r, 270)
    edge((hw, -hd + r), (hw, hd - r), ns)
    return pts


def stadium_pts(w, d, n=10, cx=0.0, cy=0.0):
    return rr_pts(w, d, d / 2 - 0.01, seg=n, cx=cx, cy=cy)


def circle_pts(r, n=32, cx=0.0, cy=0.0, a0=0.0):
    return [(cx + r * math.cos(a0 + 2 * math.pi * i / n), cy + r * math.sin(a0 + 2 * math.pi * i / n)) for i in range(n)]


def offset2d(pts, d):
    """Offset a closed CCW polygon inward by d (mm), per-vertex normals."""
    n = len(pts)
    out = []
    for i in range(n):
        p0, p1, p2 = Vector(pts[i - 1][:2]), Vector(pts[i][:2]), Vector(pts[(i + 1) % n][:2])
        t = (p2 - p0)
        if t.length < 1e-9:
            t = Vector((1, 0))
        t.normalize()
        nin = Vector((-t.y, t.x))
        out.append((p1.x + nin.x * d, p1.y + nin.y * d))
    return out


def prism(mb, pts, frame, h0, h1, mat, cap0=True, cap1=True, smooth=False):
    """Extrude a 2D CCW outline between heights h0 < h1 of frame(u, v, h) -> Vector."""
    a = mb.loop([frame(u, v, h0) for u, v in pts])
    b = mb.loop([frame(u, v, h1) for u, v in pts])
    mb.bridge(a, b, mat, smooth)
    if cap0:
        mb.face(a[::-1], mat, False)
    if cap1:
        mb.face(b, mat, False)
    return a, b


def apply_mods(ob, smooth=40.0):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    nm = old.name
    bpy.data.meshes.remove(old)
    me.name = nm
    if smooth:
        me.set_sharp_from_angle(angle=math.radians(smooth))
    return ob


def boolean(ob, cutter, op='DIFFERENCE', smooth=40.0):
    mod = ob.modifiers.new('bool', 'BOOLEAN')
    mod.operation = op
    mod.solver = 'EXACT'
    mod.use_self = True          # cutters overlap (the arrow keys' T)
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


def shell_mods(ob, thick, bevel_w, smooth=58.0, segs=3):
    sm = ob.modifiers.new('Solidify', 'SOLIDIFY')
    sm.thickness = thick * MM
    sm.offset = -1.0
    sm.use_rim = True
    sm.use_even_offset = True
    sm.use_quality_normals = True
    if bevel_w:
        bv = ob.modifiers.new('Bevel', 'BEVEL')
        bv.width = bevel_w * MM
        bv.segments = segs
        bv.limit_method = 'ANGLE'
        bv.angle_limit = math.radians(60)
        bv.use_clamp_overlap = True
    return apply_mods(ob, smooth)


def tube(mb, pts, radius, mat, seg=14, caps=True, uv=None):
    """Sweep a circle along a polyline (mm) with parallel-transport frames."""
    pts = [Vector(p) for p in pts]
    n = len(pts)
    tans = []
    for i in range(n):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)])
        tans.append(t.normalized())
    ref = Vector((0, 0, 1)) if abs(tans[0].z) < 0.9 else Vector((1, 0, 0))
    nrm = tans[0].cross(ref).normalized()
    rings = []
    for i in range(n):
        if i > 0:
            axis = tans[i - 1].cross(tans[i])
            if axis.length > 1e-8:
                ang = tans[i - 1].angle(tans[i])
                nrm = Matrix.Rotation(ang, 3, axis.normalized()) @ nrm
        bn = tans[i].cross(nrm).normalized()
        nn = bn.cross(tans[i]).normalized()
        r = radius(i / (n - 1)) if callable(radius) else radius
        rings.append(mb.loop([pts[i] + (nn * math.cos(2 * math.pi * k / seg) + bn * math.sin(2 * math.pi * k / seg)) * r
                              for k in range(seg)]))
    for i in range(n - 1):
        mb.bridge(rings[i], rings[i + 1], mat, True, uv=uv)
    if caps:
        c0 = mb.loop([pts[0]])[0]
        c1 = mb.loop([pts[-1]])[0]
        mb.fan(rings[0], c0, mat, False, uv=uv, flip=True)
        mb.fan(rings[-1], c1, mat, False, uv=uv)
    return rings


def catmull(pts, n=10):
    pts = [Vector(p) for p in pts]
    ext = [pts[0] * 2 - pts[1]] + pts + [pts[-1] * 2 - pts[-2]]
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for k in range(n):
            t = k / n
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t * t * t))
    out.append(pts[-1])
    return out


def lathe(mb, prof, frame, mat, seg=32, cap0=True, cap1=True, smooth=True, rfun=None):
    """Revolve [(a, r), ...] about the frame's axis: frame(a, r, ang) -> Vector."""
    rings = []
    for a, r in prof:
        pts = []
        for k in range(seg):
            ang = 2 * math.pi * k / seg
            rr = rfun(a, r, ang) if rfun else r
            pts.append(frame(a, rr, ang))
        rings.append(mb.loop(pts))
    for i in range(len(rings) - 1):
        mb.bridge(rings[i], rings[i + 1], mat, smooth)
    if cap0:
        c = mb.loop([frame(prof[0][0], 0.0, 0.0)])[0]
        mb.fan(rings[0], c, mat, False, flip=True)
    if cap1:
        c = mb.loop([frame(prof[-1][0], 0.0, 0.0)])[0]
        mb.fan(rings[-1], c, mat, False)
    return rings


# ==================================================================== materials
def lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _bsdf_mat(key):
    name = PFX + key
    m = bpy.data.materials.get(name)
    if m:
        bpy.data.materials.remove(m)
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    out.location = (600, 0)
    b = nt.nodes.new('ShaderNodeBsdfPrincipled')
    b.name = 'BSDF'
    nt.links.new(b.outputs[0], out.inputs[0])
    return m, nt, b


def material(key, rgb, rough=0.5, metal=0.0, bump=0.0, grain=2500.0, bump_dist=0.0001, coat=0.0, spec=0.5,
             emit=None, emit_strength=0.0, rough_var=0.0, color_var=0.0, transmission=0.0):
    m, nt, b = _bsdf_mat(key)
    N, L = nt.nodes.new, nt.links.new
    col = tuple(lin(c) for c in rgb) + (1.0,)
    b.inputs['Base Color'].default_value = col
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    b.inputs['Specular IOR Level'].default_value = spec
    if transmission:
        b.inputs['Transmission Weight'].default_value = transmission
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
        mx.inputs['A'].default_value = tuple(c * (1 - color_var) for c in col[:3]) + (1.0,)
        mx.inputs['B'].default_value = col
        L(nz.outputs['Fac'], mx.inputs['Factor'])
        L(mx.outputs['Result'], b.inputs['Base Color'])
    m.diffuse_color = col
    m.roughness = rough
    m.metallic = metal
    return m


def atlas_material(key, img, rough, alpha=False, bump=0.0, grain=3000.0, spec=0.5):
    """Base colour (and alpha for decals) straight from the atlas image: exports to glTF as is."""
    m, nt, b = _bsdf_mat(key)
    N, L = nt.nodes.new, nt.links.new
    tx = N('ShaderNodeTexImage')
    tx.name = 'ATLAS'
    tx.location = (-400, 200)
    tx.image = img
    tx.interpolation = 'Linear'
    L(tx.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = rough
    b.inputs['Specular IOR Level'].default_value = spec
    if alpha:
        L(tx.outputs['Alpha'], b.inputs['Alpha'])
        for attr, val in (('surface_render_method', 'BLENDED'), ('blend_method', 'BLEND')):
            try:
                setattr(m, attr, val)
            except Exception:
                pass
    if bump:
        tc = N('ShaderNodeTexCoord')
        tc.location = (-900, -300)
        nz = N('ShaderNodeTexNoise')
        nz.location = (-600, -300)
        nz.inputs['Scale'].default_value = grain
        nz.inputs['Detail'].default_value = 3.0
        L(tc.outputs['Object'], nz.inputs['Vector'])
        bp = N('ShaderNodeBump')
        bp.location = (-300, -300)
        bp.inputs['Strength'].default_value = bump
        bp.inputs['Distance'].default_value = 0.00004
        L(nz.outputs['Fac'], bp.inputs['Height'])
        L(bp.outputs['Normal'], b.inputs['Normal'])
    m.diffuse_color = (0.02, 0.02, 0.022, 1.0) if not alpha else (0.05, 0.05, 0.05, 1.0)
    return m


def make_materials(img):
    return {
        # the LCD monitor's palette: silver front, graphite back
        'silver': material('Silver_Plastic', (182, 184, 189), rough=0.33, metal=0.8, bump=0.3, grain=9000,
                           bump_dist=0.00005, coat=0.45, rough_var=0.05, color_var=0.03),
        'graphite': material('Graphite_Plastic', (50, 52, 56), rough=0.52, bump=0.35, grain=2600,
                             bump_dist=0.00008, rough_var=0.06, color_var=0.05),
        'palm': material('Palm_Rest_Texture', (46, 48, 52), rough=0.62, bump=0.9, grain=900,
                         bump_dist=0.00012, rough_var=0.05, color_var=0.04),
        'grip': material('Grip_Rubber', (40, 41, 44), rough=0.7, bump=0.6, grain=1500, bump_dist=0.0001),
        'plate': material('Key_Plate', (16, 16, 17), rough=0.75),
        'inner': material('Inner_Black', (10, 10, 11), rough=0.8),
        'keycap': atlas_material('Keycap', img, 0.72, spec=0.35),
        'label': atlas_material('Label', img, 0.5),
        'decal': atlas_material('Print', img, 0.4, alpha=True),
        'lens': material('LED_Lens', (14, 16, 15), rough=0.06, spec=0.6, coat=0.6),
        'led_on': material('LED_Green_On', (60, 255, 110), rough=0.2, emit=(70, 255, 120), emit_strength=8.0),
        'led_off': material('LED_Green_Off', (22, 46, 28), rough=0.15, spec=0.6),
        'rubber': material('Rubber', (16, 16, 16), rough=0.85),
        'wheel': material('Wheel_Rubber', (22, 22, 23), rough=0.68, bump=0.4, grain=2000, bump_dist=0.00005),
        'ptfe': material('PTFE_Feet', (218, 218, 212), rough=0.35),
        'nickel': material('Nickel', (205, 205, 200), rough=0.24, metal=1.0, rough_var=0.06),
        'cable': material('Cable_Black', (24, 24, 25), rough=0.5, bump=0.1, grain=800),
        'boot': material('Strain_Relief', (28, 28, 30), rough=0.55),
        'ps2_kb': material('PS2_Purple', (98, 64, 152), rough=0.45),
        'ps2_ms': material('PS2_Green', (38, 138, 82), rough=0.45),
        'insert': material('Connector_Insert', (20, 20, 21), rough=0.5),
        'sensor_lens': material('Sensor_Lens', (30, 12, 12), rough=0.05, spec=0.7, coat=0.8),
        'sensor_glow': material('Sensor_Glow', (255, 40, 30), rough=0.3, emit=(255, 30, 20), emit_strength=12.0),
    }


# ==================================================================== legend / print atlas
AW = AH = 2048
PPM_KEY, PPM_HOT, PPM_DECAL, PPM_LABEL = 10.0, 14.0, 18.0, 12.0
KEY_BG = (36, 37, 40)
INK_KEY = (222, 223, 226)
INK_HOT = (200, 202, 206)
INK_DECK = (34, 35, 38)
LABEL_BG = (232, 232, 226)
INK_LABEL = (24, 24, 26)


class Atlas:
    def __init__(s):
        s.items, s.rect = [], {}

    def add(s, id_, w, h, draw):
        s.items.append((id_, int(math.ceil(w)), int(math.ceil(h)), draw))

    def pack(s, pad=8):
        x, top, shelf = pad, AH - pad, 0
        for id_, w, h, draw in sorted(s.items, key=lambda it: (-it[2], -it[1])):
            if x + w + pad > AW:
                x, top, shelf = pad, top - shelf - pad, 0
            s.rect[id_] = (x, top - h, x + w, top)
            x += w + pad
            shelf = max(shelf, h)
        if top - shelf < 0:
            raise RuntimeError('atlas overflow (%d px short)' % (shelf - top))
        return top - shelf

    def uv(s, id_, fu, fv):
        x0, y0, x1, y1 = s.rect[id_]
        return ((x0 + fu * (x1 - x0)) / AW, (y0 + fv * (y1 - y0)) / AH)

    def center(s, id_):
        return s.uv(id_, 0.5, 0.5)


class Draw:
    """2D drawing in atlas pixels (y up), rendered with an orthographic camera."""

    def __init__(s, sc):
        s.sc, s.coll, s.S = sc, sc.collection, 2.0 / AW
        s.polys, s.mats, s.capr = {}, {}, {}
        s.vl = sc.view_layers[0]

    def mat(s, c):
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
        s.polys.setdefault((c, layer), []).append([(float(x), float(y)) for x, y in pts])

    def rect(s, x0, y0, x1, y1, c, layer=1):
        s.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], c, layer)

    def disc(s, cx, cy, r, c, n=40, layer=1):
        s.poly(circle_pts(r, n, cx, cy), c, layer)

    def ring(s, cx, cy, r0, r1, c, a0=0.0, a1=2 * math.pi, n=48, layer=1):
        m = max(2, int(n * abs(a1 - a0) / (2 * math.pi)))
        for i in range(m):
            t0, t1 = a0 + (a1 - a0) * i / m, a0 + (a1 - a0) * (i + 1) / m
            s.poly([(cx + r1 * math.cos(t0), cy + r1 * math.sin(t0)), (cx + r1 * math.cos(t1), cy + r1 * math.sin(t1)),
                    (cx + r0 * math.cos(t1), cy + r0 * math.sin(t1)), (cx + r0 * math.cos(t0), cy + r0 * math.sin(t0))],
                   c, layer)

    def stroke(s, pts, w, c, closed=False, layer=1, joints=True):
        pts = [Vector(p) for p in pts]
        n = len(pts)
        for i in range(n if closed else n - 1):
            a, b = pts[i], pts[(i + 1) % n]
            d = b - a
            if d.length < 1e-6:
                continue
            nn = Vector((-d.y, d.x)).normalized() * (w / 2)
            s.poly([a + nn, a - nn, b - nn, b + nn][::-1], c, layer)
        if joints:
            for i, p in enumerate(pts):
                if closed or 0 < i < n - 1:
                    s.disc(p.x, p.y, w / 2, c, 12, layer)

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
            ev = ob.evaluated_get(s.vl.depsgraph)
            ys = [v[1] for v in ev.bound_box]
            s.capr[fn] = max(ys) - min(ys)
            bpy.data.objects.remove(ob)
            bpy.data.curves.remove(cu)
        return s.capr[fn]

    def text(s, body, x, y, cap, c, fn='Arial.ttf', align='LEFT', spacing=1.0, max_w=None, layer=2):
        """Text with its baseline at y (px) and capital height cap (px); shrunk to fit max_w."""
        cu = bpy.data.curves.new('t', 'FONT')
        cu.body = body
        cu.font = s.font(fn)
        cu.size = cap / s.cap_ratio(fn) * s.S
        cu.align_x = align
        cu.align_y = 'BOTTOM_BASELINE'
        cu.space_character = spacing
        cu.resolution_u = 4
        cu.materials.append(s.mat(c))
        ob = bpy.data.objects.new('t', cu)
        ob.location = (x * s.S, y * s.S, layer * 0.004)
        s.coll.objects.link(ob)
        w = s.width(ob)
        if max_w and w > max_w:
            cu.size *= max_w / w
            w = max_w
        return ob, w

    def width(s, ob):
        s.vl.update()
        ev = ob.evaluated_get(s.vl.depsgraph)
        xs = [v[0] for v in ev.bound_box]
        return (max(xs) - min(xs)) / s.S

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


# ---- icons (px; x, b = left and baseline, h = height)
def ic_shift(D, x, b, h, c):
    w = 0.92 * h
    t = 0.12 * h
    pts = [(x + w / 2, b + h), (x + w, b + 0.48 * h), (x + 0.71 * w, b + 0.48 * h), (x + 0.71 * w, b),
           (x + 0.29 * w, b), (x + 0.29 * w, b + 0.48 * h), (x, b + 0.48 * h)]
    D.stroke(pts, t, c, closed=True)
    return w


def ic_arrow_h(D, x, cy, L, h, c, right=False, t=None):
    t = t or 0.13 * h
    hd, hh = 0.42 * h, 0.27 * h
    if right:
        D.stroke([(x, cy), (x + L - hd * 0.6, cy)], t, c, joints=False)
        D.poly([(x + L, cy), (x + L - hd, cy + hh), (x + L - hd, cy - hh)], c)
    else:
        D.stroke([(x + hd * 0.6, cy), (x + L, cy)], t, c, joints=False)
        D.poly([(x, cy), (x + hd, cy - hh), (x + hd, cy + hh)], c)
    return L


def ic_arrow_v(D, cx, y, L, h, c, up=True, t=None):
    t = t or 0.13 * h
    hd, hh = 0.42 * h, 0.27 * h
    if up:
        D.stroke([(cx, y), (cx, y + L - hd * 0.6)], t, c, joints=False)
        D.poly([(cx, y + L), (cx - hh, y + L - hd), (cx + hh, y + L - hd)], c)
    else:
        D.stroke([(cx, y + hd * 0.6), (cx, y + L)], t, c, joints=False)
        D.poly([(cx, y), (cx + hh, y + hd), (cx - hh, y + hd)], c)


def ic_enter(D, x, b, h, c):
    w, t = 1.35 * h, 0.13 * h
    cy = b + 0.3 * h
    D.stroke([(x + w - t / 2, b + h), (x + w - t / 2, cy), (x + 0.3 * h, cy)], t, c)
    D.poly([(x, cy), (x + 0.42 * h, cy - 0.27 * h), (x + 0.42 * h, cy + 0.27 * h)], c)
    return w


def ic_tab(D, x, b, h, c):
    t = 0.12 * h
    L = 1.5 * h
    top, bot = b + 0.78 * h, b + 0.22 * h
    D.rect(x, top - 0.24 * h, x + t, top + 0.24 * h, c)
    ic_arrow_h(D, x + t + 0.06 * h, top, L - t, 0.8 * h, c)
    ic_arrow_h(D, x, bot, L - t - 0.06 * h, 0.8 * h, c, right=True)
    D.rect(x + L - t, bot - 0.24 * h, x + L, bot + 0.24 * h, c)
    return L


def ic_tri(D, cx, cy, sz, c, direction):
    a = {'up': 90, 'down': 270, 'left': 180, 'right': 0}[direction]
    pts = []
    for k, (r, da) in enumerate(((sz * 0.62, 0), (sz * 0.5, 130), (sz * 0.5, -130))):
        aa = math.radians(a + da)
        pts.append((cx + r * math.cos(aa), cy + r * math.sin(aa)))
    D.poly(pts, c)


def ic_win(D, cx, cy, h, c):
    W = 1.1 * h
    for ua, ub in ((0.0, 0.46), (0.54, 1.0)):
        for va, vb in ((0.0, 0.46), (0.54, 1.0)):
            def f(u, v):
                return (cx - W / 2 + u * W + 0.08 * h * v,
                        cy - h / 2 + v * h + 0.09 * h * math.sin(2 * math.pi * (0.75 * u - 0.15)))
            pts = [f(ua + (ub - ua) * i / 6, va) for i in range(7)]
            pts += [f(ub, vb)]
            pts += [f(ub - (ub - ua) * i / 6, vb) for i in range(1, 7)]
            D.poly(pts, c)


def ic_menu(D, cx, cy, h, c):
    t = 0.09 * h
    w, hh = 0.62 * h, 0.82 * h
    x0, y0 = cx - 0.55 * h, cy - hh / 2
    D.stroke([(x0, y0), (x0 + w, y0), (x0 + w, y0 + hh), (x0, y0 + hh)], t, c, closed=True)
    for k in range(3):
        yy = y0 + hh * (0.72 - 0.22 * k)
        D.rect(x0 + 0.16 * w, yy - t / 2, x0 + 0.84 * w, yy + t / 2, c)
    s = 0.55 * h
    px, py = x0 + 0.62 * w, y0 + 0.36 * hh
    pts = [(0, 0), (0, -1.0), (0.27, -0.74), (0.45, -1.1), (0.6, -1.03), (0.42, -0.67), (0.78, -0.67)]
    D.poly([(px + s * a, py + s * b) for a, b in pts], c, layer=3)


def ic_ring_icon(D, cx, cy, r, t, c, a0, a1):
    D.ring(cx, cy, r - t / 2, r + t / 2, c, a0, a1)


def hot_icon(D, name, cx, cy, h, c, bg):
    t = 0.13 * h
    if name == 'back':
        ic_arrow_h(D, cx - 0.6 * h, cy, 1.2 * h, 1.0 * h, c, t=0.18 * h)
    elif name == 'forward':
        ic_arrow_h(D, cx - 0.6 * h, cy, 1.2 * h, 1.0 * h, c, right=True, t=0.18 * h)
    elif name == 'search':
        D.ring(cx - 0.1 * h, cy + 0.1 * h, 0.22 * h, 0.36 * h, c)
        D.stroke([(cx + 0.14 * h, cy - 0.14 * h), (cx + 0.42 * h, cy - 0.42 * h)], 0.17 * h, c)
    elif name == 'home':
        D.poly([(cx, cy + 0.5 * h), (cx + 0.52 * h, cy + 0.05 * h), (cx + 0.36 * h, cy + 0.05 * h),
                (cx + 0.36 * h, cy - 0.45 * h), (cx - 0.36 * h, cy - 0.45 * h), (cx - 0.36 * h, cy + 0.05 * h),
                (cx - 0.52 * h, cy + 0.05 * h)], c)
        D.rect(cx - 0.1 * h, cy - 0.45 * h, cx + 0.1 * h, cy - 0.12 * h, bg, layer=3)
    elif name == 'mail':
        w2, h2 = 0.62 * h, 0.4 * h
        D.stroke([(cx - w2, cy - h2), (cx + w2, cy - h2), (cx + w2, cy + h2), (cx - w2, cy + h2)], t, c, closed=True)
        D.stroke([(cx - w2, cy + h2), (cx, cy - 0.05 * h), (cx + w2, cy + h2)], t, c)
    elif name == 'star':
        pts = []
        for k in range(10):
            r = 0.55 * h if k % 2 == 0 else 0.22 * h
            a = math.radians(90 + 36 * k)
            pts.append((cx + r * math.cos(a), cy - 0.04 * h + r * math.sin(a)))
        D.poly(pts, c)
    elif name == 'computer':
        w2, h2 = 0.55 * h, 0.34 * h
        D.stroke([(cx - w2, cy - h2 + 0.12 * h), (cx + w2, cy - h2 + 0.12 * h), (cx + w2, cy + h2 + 0.12 * h),
                  (cx - w2, cy + h2 + 0.12 * h)], t, c, closed=True)
        D.rect(cx - 0.07 * h, cy - 0.38 * h, cx + 0.07 * h, cy - 0.2 * h, c)
        D.rect(cx - 0.32 * h, cy - 0.5 * h, cx + 0.32 * h, cy - 0.38 * h, c)
    elif name == 'calc':
        w2, h2 = 0.36 * h, 0.5 * h
        D.stroke([(cx - w2, cy - h2), (cx + w2, cy - h2), (cx + w2, cy + h2), (cx - w2, cy + h2)], t, c, closed=True)
        D.rect(cx - 0.22 * h, cy + 0.18 * h, cx + 0.22 * h, cy + 0.34 * h, c)
        for i in range(3):
            for j in range(3):
                x = cx - 0.22 * h + i * 0.17 * h
                y = cy - 0.36 * h + j * 0.16 * h
                D.rect(x, y, x + 0.1 * h, y + 0.1 * h, c)
    elif name == 'prev':
        D.rect(cx - 0.6 * h, cy - 0.32 * h, cx - 0.48 * h, cy + 0.32 * h, c)
        ic_tri(D, cx - 0.22 * h, cy, 0.62 * h, c, 'left')
        ic_tri(D, cx + 0.24 * h, cy, 0.62 * h, c, 'left')
    elif name == 'next':
        ic_tri(D, cx - 0.24 * h, cy, 0.62 * h, c, 'right')
        ic_tri(D, cx + 0.22 * h, cy, 0.62 * h, c, 'right')
        D.rect(cx + 0.48 * h, cy - 0.32 * h, cx + 0.6 * h, cy + 0.32 * h, c)
    elif name == 'play':
        ic_tri(D, cx - 0.22 * h, cy, 0.7 * h, c, 'right')
        D.rect(cx + 0.18 * h, cy - 0.32 * h, cx + 0.3 * h, cy + 0.32 * h, c)
        D.rect(cx + 0.4 * h, cy - 0.32 * h, cx + 0.52 * h, cy + 0.32 * h, c)
    elif name == 'stop':
        D.rect(cx - 0.3 * h, cy - 0.3 * h, cx + 0.3 * h, cy + 0.3 * h, c)
    elif name == 'mute':
        D.poly([(cx - 0.56 * h, cy - 0.16 * h), (cx - 0.36 * h, cy - 0.16 * h), (cx - 0.08 * h, cy - 0.42 * h),
                (cx - 0.08 * h, cy + 0.42 * h), (cx - 0.36 * h, cy + 0.16 * h), (cx - 0.56 * h, cy + 0.16 * h)], c)
        D.stroke([(cx + 0.12 * h, cy - 0.22 * h), (cx + 0.52 * h, cy + 0.22 * h)], t, c)
        D.stroke([(cx + 0.12 * h, cy + 0.22 * h), (cx + 0.52 * h, cy - 0.22 * h)], t, c)
    elif name == 'power':
        ic_ring_icon(D, cx, cy - 0.04 * h, 0.36 * h, t, c, math.radians(125), math.radians(415))
        D.rect(cx - t / 2, cy + 0.02 * h, cx + t / 2, cy + 0.5 * h, c)
    elif name == 'sleep':
        # crescent: the outer disc minus an offset disc
        r, r2, ox, oy = 0.44 * h, 0.38 * h, 0.22 * h, 0.06 * h
        outer = [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))
                 for a in [75 + (315.5 - 75) * i / 28 for i in range(29)]]
        inner = [(cx + ox + r2 * math.cos(math.radians(a)), cy + oy + r2 * math.sin(math.radians(a)))
                 for a in [284.4 - (284.4 - 106) * i / 28 for i in range(1, 28)]]
        D.poly(outer + inner, c)
    elif name == 'wake':
        D.disc(cx, cy, 0.2 * h, c)
        for k in range(8):
            a = math.radians(45 * k)
            D.stroke([(cx + 0.3 * h * math.cos(a), cy + 0.3 * h * math.sin(a)),
                      (cx + 0.48 * h * math.cos(a), cy + 0.48 * h * math.sin(a))], 0.1 * h, c, joints=False)


def barcode(D, x0, y0, w, h, c, seed):
    """Alternating bars and spaces of 1-3 modules, guard bars at both ends."""
    rnd = random.Random(seed)
    mod = w / 95.0
    x, bar, i = x0, True, 0
    while x < x0 + w - 3 * mod:
        n = 1 if i < 3 else rnd.choice((1, 1, 1, 2, 2, 3))
        if bar:
            D.rect(x, y0, x + n * mod, y0 + h, c)
        x += n * mod
        bar = not bar
        i += 1
    D.rect(x0 + w - 3 * mod, y0, x0 + w - 2 * mod, y0 + h, c)
    D.rect(x0 + w - mod, y0, x0 + w, y0 + h, c)


def build_atlas():
    A = Atlas()
    p = PPM_KEY

    # ---------------------------------------------------- keycaps
    def key_draw(k, tw, td):
        leg = k['leg']

        def draw(D, x0, y0, x1, y1):
            D.rect(x0 - 4, y0 - 4, x1 + 4, y1 + 4, KEY_BG, layer=0)
            if not leg:
                return
            c = INK_KEY
            padx, padt, padb = 1.3 * p, 1.2 * p, 1.4 * p
            avail = (x1 - x0) - 2 * padx
            kind = leg[0]
            if kind == 'L':
                cap = 3.1 * p
                D.text(leg[1], x0 + padx, y1 - padt - cap, cap, c)
            elif kind in ('P',):
                cap = 2.3 * p
                D.text(leg[1], x0 + padx, y1 - padt - cap, cap, c)
                D.text(leg[2], x0 + padx, y0 + padb, cap, c)
            elif kind in ('F', 'W'):
                cap = 2.0 * p
                D.text(leg[1], x0 + padx, y1 - padt - cap, cap, c, max_w=avail)
            elif kind == 'C':
                cap = 3.0 * p
                D.text(leg[1], x0 + padx, y1 - padt - cap, cap, c)
            elif kind == 'NAV':
                cap = 1.55 * p
                for i, line in enumerate(leg[1].split('\n')):
                    D.text(line, x0 + padx, y1 - padt - cap - i * 1.55 * cap, cap, c, max_w=avail)
                if len(leg) > 2:
                    D.text(leg[2], x0 + padx, y0 + padb, cap * 0.92, c, max_w=avail)
            elif kind == 'N':
                cap = 2.9 * p
                D.text(leg[1], x0 + padx, y1 - padt - cap, cap, c)
                sub = leg[2]
                sc = 1.5 * p
                if sub in ('UP', 'DOWN'):
                    ic_arrow_v(D, x0 + padx + 0.5 * p, y0 + padb, 2.4 * p, 1.6 * p, c, up=(sub == 'UP'))
                elif sub in ('LEFT', 'RIGHT'):
                    ic_arrow_h(D, x0 + padx, y0 + padb + 0.6 * p, 3.2 * p, 1.6 * p, c, right=(sub == 'RIGHT'))
                elif sub:
                    D.text(sub, x0 + padx, y0 + padb, sc, c, max_w=avail)
            elif kind == 'MOD':
                cap = 1.75 * p
                D.text(leg[1], x0 + padx, y0 + padb, cap, c, max_w=avail)
            elif kind == 'SHIFT':
                cap = 1.75 * p
                b = y0 + padb
                w = ic_shift(D, x0 + padx, b, 2.3 * p, c)
                D.text('Shift', x0 + padx + w + 1.0 * p, b, cap, c)
            elif kind == 'ENTER':
                cap = 1.75 * p
                b = y0 + padb
                _, w = D.text('Enter', x0 + padx, b, cap, c)
                ic_enter(D, x0 + padx + w + 1.2 * p, b, 2.2 * p, c)
            elif kind == 'BKSP':
                cap = 1.75 * p
                b = y0 + padb
                ic_arrow_h(D, x0 + padx, b + 0.85 * p, 6.0 * p, 2.0 * p, c)
                D.text('Backspace', x0 + padx + 7.2 * p, b, cap, c)
            elif kind == 'TAB':
                cap = 1.75 * p
                b = y0 + padb
                w = ic_tab(D, x0 + padx, b, 2.6 * p, c)
                D.text('Tab', x0 + padx + w + 1.0 * p, b, cap, c)
            elif kind == 'ARROW':
                ic_tri(D, (x0 + x1) / 2, (y0 + y1) / 2, 3.6 * p, c, leg[1])
            elif kind == 'WIN':
                ic_win(D, (x0 + x1) / 2, (y0 + y1) / 2, 4.2 * p, c)
            elif kind == 'MENU':
                ic_menu(D, (x0 + x1) / 2, (y0 + y1) / 2, 4.6 * p, c)
        return draw

    A.add('solid_key', 8, 8, lambda D, x0, y0, x1, y1: D.rect(x0 - 4, y0 - 4, x1 + 4, y1 + 4, KEY_BG, layer=0))
    for k in KEYS:
        if not k['leg']:
            continue
        _, _, _, _, tw, td, _ = key_geom(k)
        A.add('key_' + k['name'], tw * p, td * p, key_draw(k, tw, td))

    # ---------------------------------------------------- hot keys
    htw, htd = HOT_W - 2.2, HOT_D - 2.2
    for hk in HOT:
        def hdraw(D, x0, y0, x1, y1, icon=hk['icon']):
            D.rect(x0 - 4, y0 - 4, x1 + 4, y1 + 4, KEY_BG, layer=0)
            hot_icon(D, icon, (x0 + x1) / 2, (y0 + y1) / 2, 3.1 * PPM_HOT, INK_HOT, KEY_BG)
        A.add('hot_' + hk['name'], htw * PPM_HOT, htd * PPM_HOT, hdraw)

    # ---------------------------------------------------- deck print (transparent)
    q = PPM_DECAL
    LBL_W, LBL_H = 17.0, 2.8

    def label_draw(txt, cap=1.45):
        def draw(D, x0, y0, x1, y1):
            D.text(txt, (x0 + x1) / 2, (y0 + y1) / 2 - cap * q / 2, cap * q, INK_DECK, fn='Arial Bold.ttf',
                   align='CENTER', max_w=(x1 - x0) - 4)
        return draw

    for hk in HOT:
        A.add('lbl_' + hk['name'], LBL_W * q, LBL_H * q, label_draw(hk['label']))
    A.add('lbl_volume', LBL_W * q, LBL_H * q, label_draw('Volume'))
    for led, txt, _, _ in LEDS:
        A.add('lbl_' + led, LBL_W * q, LBL_H * q, label_draw(txt, 1.35))

    def brand_draw(D, x0, y0, x1, y1):
        D.text(BRAND, (x0 + x1) / 2, y0 + 1.2 * q, 3.4 * q, INK_DECK, fn='Futura.ttc', align='CENTER', spacing=1.35)
    A.add('brand', 34 * q, 6 * q, brand_draw)

    def logo_draw(D, x0, y0, x1, y1):
        D.text(BRAND, (x0 + x1) / 2, y0 + 1.0 * q, 2.6 * q, INK_DECK, fn='Futura.ttc', align='CENTER', spacing=1.35)
    A.add('mouse_logo', 18 * q, 4.4 * q, logo_draw)

    # ---------------------------------------------------- stickers (opaque)
    r = PPM_LABEL

    def kb_label(D, x0, y0, x1, y1):
        D.rect(x0 - 4, y0 - 4, x1 + 4, y1 + 4, LABEL_BG, layer=0)
        c = INK_LABEL
        X = x0 + 3 * r
        top = y1 - 3 * r
        D.text(BRAND, X, top - 4.2 * r, 4.2 * r, c, fn='Futura.ttc', spacing=1.3)
        D.text('Internet Keyboard', x1 - 3 * r, top - 3.2 * r, 2.2 * r, c, fn='Arial Bold.ttf', align='RIGHT')
        D.rect(X, top - 6.0 * r, x1 - 3 * r, top - 5.75 * r, c)
        lines = ['Model No.: %s    P/N: 3K210-0042-A' % KB_MODEL, 'Rating: 5V DC  100mA    Interface: PS/2',
                 'S/N: KB2210C3104578']
        for i, ln in enumerate(lines):
            D.text(ln, X, top - 8.8 * r - i * 2.5 * r, 1.55 * r, c, max_w=(x1 - x0) - 6 * r)
        barcode(D, X, y0 + 6.2 * r, 36 * r, 6.5 * r, c, 2210)
        D.text('2  841762  031045', X, y0 + 3.6 * r, 1.6 * r, c, fn='Arial.ttf')
        D.text('CE', x1 - 23 * r, y0 + 8.0 * r, 4.5 * r, c, fn='Arial Bold.ttf')
        D.text('FCC', x1 - 3 * r, y0 + 8.0 * r, 3.0 * r, c, fn='Arial Bold.ttf', align='RIGHT')
        D.text('This device complies with Part 15 of the FCC Rules.', x1 - 3 * r, y0 + 5.6 * r, 1.05 * r, c,
               align='RIGHT', max_w=24 * r)
        D.text('MADE IN CHINA', x1 - 3 * r, y0 + 3.6 * r, 1.5 * r, c, fn='Arial Bold.ttf', align='RIGHT')
    A.add('kb_label', 66 * r, 36 * r, kb_label)

    s16 = 16.0

    def ms_label(D, x0, y0, x1, y1):
        D.rect(x0 - 4, y0 - 4, x1 + 4, y1 + 4, LABEL_BG, layer=0)
        c = INK_LABEL
        X = x0 + 2 * s16
        top = y1 - 2 * s16
        D.text(BRAND, X, top - 2.6 * s16, 2.6 * s16, c, fn='Futura.ttc', spacing=1.3)
        D.text('Optical Wheel Mouse', X, top - 5.2 * s16, 1.5 * s16, c, fn='Arial Bold.ttf')
        D.text('M/N: %s   5V DC 100mA' % MS_MODEL, X, top - 7.4 * s16, 1.1 * s16, c, max_w=(x1 - x0) - 4 * s16)
        D.text('Class 1 LED Product   PS/2', X, top - 9.2 * s16, 1.1 * s16, c, max_w=(x1 - x0) - 4 * s16)
        barcode(D, X, y0 + 2.4 * s16, 12 * s16, 3.4 * s16, c, 2211)
        D.text('CE  FCC', x1 - 2 * s16, y0 + 4.2 * s16, 1.6 * s16, c, fn='Arial Bold.ttf', align='RIGHT')
        D.text('MADE IN CHINA', x1 - 2 * s16, y0 + 2.4 * s16, 1.05 * s16, c, fn='Arial Bold.ttf', align='RIGHT')
    A.add('ms_label', 30 * s16, 18 * s16, ms_label)

    free = A.pack()

    # ---------------------------------------------------- render
    sc = bpy.data.scenes.new(PFX + 'AtlasRender')
    D = Draw(sc)
    for id_, w, h, draw in A.items:
        x0, y0, x1, y1 = A.rect[id_]
        draw(D, x0, y0, x1, y1)
    D.finish()
    cam = bpy.data.cameras.new('atlas_cam')
    cam.type = 'ORTHO'
    cam.ortho_scale = 2.0
    co = bpy.data.objects.new('atlas_cam', cam)
    co.location = (1.0, 1.0, 5.0)
    sc.collection.objects.link(co)
    sc.camera = co
    sc.render.resolution_x, sc.render.resolution_y = AW, AH
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = True
    sc.render.dither_intensity = 0.0
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.look = 'None'
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    sc.render.filepath = ATLAS_PATH
    done = False
    for eng in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
        try:
            sc.render.engine = eng
            if hasattr(sc, 'eevee'):
                sc.eevee.taa_render_samples = 16
            bpy.ops.render.render(write_still=True, scene=sc.name)
            done = True
            break
        except Exception as ex:
            print('atlas render with', eng, 'failed:', ex)
    if not done:
        sc.render.engine = 'CYCLES'
        sc.cycles.samples = 24
        sc.cycles.use_denoising = False
        sc.cycles.device = 'CPU'
        bpy.ops.render.render(write_still=True, scene=sc.name)
    # tidy the render scene away
    for ob in list(sc.collection.objects):
        data = ob.data
        bpy.data.objects.remove(ob)
        if isinstance(data, bpy.types.Mesh):
            bpy.data.meshes.remove(data)
        elif isinstance(data, bpy.types.Curve):
            bpy.data.curves.remove(data)
        elif isinstance(data, bpy.types.Camera):
            bpy.data.cameras.remove(data)
    for m in D.mats.values():
        bpy.data.materials.remove(m)
    bpy.data.scenes.remove(sc)
    old = bpy.data.images.get(os.path.basename(ATLAS_PATH))
    if old:
        bpy.data.images.remove(old)
    img = bpy.data.images.load(ATLAS_PATH)
    img.name = os.path.basename(ATLAS_PATH)
    return A, img, free


# ==================================================================== keyboard: cases
def outline_body(n_arc=12):
    """Body outline, CCW from above: [(x, y, roll radius)]."""
    hw = KW / 2
    pts = []

    def arc(cx, cy, r, a0, a1, w0, w1):
        for i in range(n_arc + 1):
            t = i / n_arc
            a = math.radians(a0 + (a1 - a0) * t)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a), w0 + (w1 - w0) * t))

    arc(hw - R_FRONT, KY_JOINT + R_FRONT, R_FRONT, -90, 0, ROLL_FRONT, ROLL)
    arc(hw - R_BACK, KY_BACK - R_BACK, R_BACK, 0, 90, ROLL, ROLL)
    arc(-hw + R_BACK, KY_BACK - R_BACK, R_BACK, 90, 180, ROLL, ROLL)
    arc(-hw + R_FRONT, KY_JOINT + R_FRONT, R_FRONT, 180, 270, ROLL, ROLL_FRONT)
    return pts


def lift(ax, half, r):
    """How far a rounded corner of radius r pulls an edge in at |x| = ax."""
    d = ax - (half - r)
    if d <= 0:
        return 0.0
    d = min(d, r)
    return r - math.sqrt(max(0.0, r * r - d * d))


def nearest_on_outline(px, py, outline):
    best, bw = 1e9, 0.0
    n = len(outline)
    for i in range(n):
        ax, ay, aw = outline[i]
        bx, by, bww = outline[(i + 1) % n]
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 < 1e-12 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
        qx, qy = ax + dx * t, ay + dy * t
        d = math.hypot(px - qx, py - qy)
        if d < best:
            best, bw = d, aw + (bww - aw) * t
    return best, bw


def edge_cols(half, rmax, interior=8.0, n_arc=12):
    xs = set()
    for i in range(n_arc + 1):
        a = math.radians(90.0 * i / n_arc)
        xs.add(round(half - rmax + rmax * math.sin(a), 4))
    inner = half - rmax
    n = max(1, int(round(2 * inner / interior)))
    for i in range(n + 1):
        xs.add(round(-inner + 2 * inner * i / n, 4))
    xs |= {-x for x in xs}
    return sorted(xs)


EDGE_ROWS = [0.0, 0.2, 0.55, 1.0, 1.6, 2.3, 3.1, 4.0, 5.0, 6.2, 7.6]


def heightfield_slab(name, coll, parent, outline, cols, ylo, yhi, ztop, z_wall_rings, mat, rows_front=EDGE_ROWS,
                     rows_back=EDGE_ROWS, interior=8.0, smooth=40.0):
    """Top: height field with a quarter-round roll of radius r(outline) at the edge; walls and a bottom.
    z_wall_rings: [(inset mm, z)] below the top edge, the last one closes the bottom."""
    mb = MB()
    grid = []
    for x in cols:
        y0, y1 = ylo(x), yhi(x)
        span = y1 - y0
        ys = [y0 + d for d in rows_front if d < span * 0.4]
        yb = [y1 - d for d in rows_back if d < span * 0.4]
        a, b = ys[-1], yb[-1]
        n = max(1, int(math.ceil((b - a) / interior)))
        ys += [a + (b - a) * i / n for i in range(1, n)]
        ys += yb[::-1]
        col = []
        for y in ys:
            d, rr = nearest_on_outline(x, y, outline)
            z = ztop(x, y)
            if d < rr:
                z -= rr - math.sqrt(max(0.0, rr * rr - (rr - d) ** 2))
            col.append(mb.loop([(x, y, z)])[0])
        grid.append(col)
    # columns have different row counts: stitch neighbouring columns by walking both
    for i in range(len(grid) - 1):
        A, B = grid[i], grid[i + 1]
        ia = ib = 0
        while ia < len(A) - 1 or ib < len(B) - 1:
            ya = mb.v[A[ia + 1]].y if ia < len(A) - 1 else 1e9
            yb_ = mb.v[B[ib + 1]].y if ib < len(B) - 1 else 1e9
            fa = (ya - mb.v[A[0]].y) / max(1e-6, mb.v[A[-1]].y - mb.v[A[0]].y) if ia < len(A) - 1 else 9
            fb = (yb_ - mb.v[B[0]].y) / max(1e-6, mb.v[B[-1]].y - mb.v[B[0]].y) if ib < len(B) - 1 else 9
            if len(A) == len(B) and ia == ib:
                mb.face([A[ia], B[ib], B[ib + 1], A[ia + 1]], mat)
                ia += 1
                ib += 1
            elif fa <= fb:
                mb.face([A[ia], B[ib], A[ia + 1]], mat)
                ia += 1
            else:
                mb.face([A[ia], B[ib], B[ib + 1]], mat)
                ib += 1
    # boundary loop, CCW from above
    loop = [c[0] for c in grid] + grid[-1][1:] + [c[-1] for c in grid[::-1]][1:] + grid[0][::-1][1:-1]
    top_pts = [mb.v[i].copy() for i in loop]
    prev = loop
    plan = [(p.x, p.y) for p in top_pts]
    for inset, z in z_wall_rings:
        off = offset2d(plan, inset) if inset else plan
        ring = mb.loop([(x, y, z) for x, y in off])
        mb.bridge(prev, ring, mat, True)
        prev = ring
    mb.face(prev[::-1], mat, False)
    ob = mb.build(name, coll, parent, smooth=smooth, recalc=True)
    return ob


def build_top_case(M, coll, parent):
    outline = outline_body()
    hw = KW / 2
    cols = edge_cols(hw, R_BACK)
    ylo = lambda x: KY_JOINT + lift(abs(x), hw, R_FRONT)
    yhi = lambda x: KY_BACK - lift(abs(x), hw, R_BACK)
    ztop = lambda x, y: deck_z(y)
    rings = [(0.0, Z_PART + 0.7), (0.7, Z_PART)]
    ob = heightfield_slab(PFX + 'Keyboard_Top_Case', coll, parent, outline, cols, ylo, yhi, ztop, rings, M['silver'])
    ob.data.materials.append(M['plate'])
    # key wells, hot-key pockets, roller slot
    cmb = MB()

    def well(x0, s0, x1, s1, depth, r=1.6, margin=0.75):
        w, d = (x1 - x0) + 2 * margin, (s1 - s0) + 2 * margin
        pts = rr_pts(w, d, r, seg=4, cx=(x0 + x1) / 2, cy=(s0 + s1) / 2)
        prism(cmb, pts, dk, -depth, 4.0, M['silver'])

    def grid_rect(xu0, row0, xu1, row1):
        return K0X + xu0 * U, row_s(row0), K0X + xu1 * U, row_s(row1 - 1) + U

    for (a, b, c_, d) in [(0, 5, 1, 6), (2, 5, 6, 6), (6.5, 5, 10.5, 6), (11, 5, 15, 6), (15.25, 5, 18.25, 6),
                          (0, 0, 15, 5), (15.25, 3, 18.25, 5), (16.25, 1, 17.25, 2), (15.25, 0, 18.25, 1),
                          (18.5, 0, 22.5, 5)]:
        well(*grid_rect(a, b, c_, d), WELL)
    for hk in HOT:
        pts = stadium_pts(HOT_W + 1.2, HOT_D + 1.2, 8, hk['x'], S_HOT)
        prism(cmb, pts, dk, -3.2, 4.0, M['silver'])
    pts = rr_pts(18.5, 9.2, 2.5, seg=4, cx=ROLLER_X, cy=S_HOT)
    prism(cmb, pts, dk, -7.5, 4.0, M['silver'])
    cutter = cmb.build(PFX + 'cutter', coll, parent, smooth=0, recalc=True)
    boolean(ob, cutter)
    # floors of the wells -> dark plate
    me = ob.data
    pi = me.materials.find(M['plate'].name)
    o = dk(0, 0, 0)
    for p in me.polygons:
        c = Vector(p.center) / MM
        h = (c - o).dot(DECK_N)
        if h < -2.5 and Vector(p.normal).dot(DECK_N) > 0.9:
            p.material_index = pi
    return ob


def build_bottom_case(M, coll, parent):
    outline = outline_body()
    hw = KW / 2
    mb = MB()
    plan = [(x, y) for x, y, _ in outline]
    rings = [(0.6, Z_PART), (0.0, Z_PART - 0.6), (0.0, Z_BOT + 2.4), (0.3, Z_BOT + 1.35), (0.9, Z_BOT + 0.6),
             (1.65, Z_BOT + 0.15), (2.4, Z_BOT)]
    prev = None
    first = None
    for inset, z in rings:
        ring = mb.loop([(x, y, z) for x, y in (offset2d(plan, inset) if inset else plan)])
        if prev is None:
            first = ring
        else:
            mb.bridge(ring, prev, M['graphite'], True)   # going down: lower ring first keeps normals outward
        prev = ring
    mb.face(first, M['graphite'], False)
    mb.face(prev[::-1], M['graphite'], False)
    ob = mb.build(PFX + 'Keyboard_Bottom_Case', coll, parent, recalc=True)
    # leg pockets and screw holes
    cmb = MB()
    flat = lambda u, v, h: Vector((u, v, h))
    for sx in (-1, 1):
        pts = rr_pts(45.0, 15.5, 2.0, seg=3, cx=sx * 182.0, cy=92.0)
        prism(cmb, pts, flat, Z_BOT - 2.0, Z_BOT + 2.7, M['graphite'])
    for x, y in ((-205, -38), (205, -38), (-205, 72), (205, 72), (-100, 66), (100, 66), (0, -38), (-100, -38),
                 (100, -38)):
        prism(cmb, circle_pts(2.4, 20, x, y), flat, Z_BOT - 2.0, Z_BOT + 3.2, M['graphite'])
    cutter = cmb.build(PFX + 'cutter', coll, parent, smooth=0, recalc=True)
    boolean(ob, cutter)
    # screw heads at the bottom of the holes
    smb = MB()
    for x, y in ((-205, -38), (205, -38), (-205, 72), (205, 72), (-100, 66), (100, 66), (0, -38), (-100, -38),
                 (100, -38)):
        prism(smb, circle_pts(1.9, 20, x, y), flat, Z_BOT + 2.2, Z_BOT + 3.25, M['nickel'], cap0=True, cap1=False)
        for a in (0, 90):
            ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
            pts = [(x + ca * 1.3 - sa * 0.25, y + sa * 1.3 + ca * 0.25), (x - ca * 1.3 - sa * 0.25, y - sa * 1.3 + ca * 0.25),
                   (x - ca * 1.3 + sa * 0.25, y - sa * 1.3 - ca * 0.25), (x + ca * 1.3 + sa * 0.25, y + sa * 1.3 - ca * 0.25)]
            prism(smb, pts, flat, Z_BOT + 2.1, Z_BOT + 2.25, M['inner'], cap0=True, cap1=False)
    smb.build(PFX + 'Keyboard_Screws', coll, parent, smooth=30)
    return ob


def build_palm_rest(M, coll, parent):
    hw = KW / 2
    RC, RB = 18.0, 4.0

    def yfront(x):
        return KY_FRONT + 6.0 * (2 * x / KW) ** 2 + lift(abs(x), hw, RC)

    def yback(x):
        return PR_BACK - lift(abs(x), hw, RB)

    outline = []
    n = 160
    xs = edge_cols(hw, RC, interior=6.0, n_arc=14)
    for x in xs:
        outline.append((x, yfront(x), 8.0))
    for i in range(1, 12):
        y = yfront(hw) + (yback(hw) - yfront(hw)) * i / 12
        outline.append((hw, y, 5.0 + 3.0 * (1 - i / 12)))
    for x in xs[::-1]:
        outline.append((x, yback(x), 2.0))
    for i in range(1, 12):
        y = yback(-hw) + (yfront(-hw) - yback(-hw)) * i / 12
        outline.append((-hw, y, 5.0 + 3.0 * (i / 12)))

    def ztop(x, y):
        t = (y - yfront(x)) / max(1e-6, yback(x) - yfront(x))
        t = max(0.0, min(1.0, t))
        if t < 0.6:
            z = 16.6 + 3.6 * (1 - (1 - t / 0.6) ** 2)
        else:
            z = 20.2 - 0.6 * ((t - 0.6) / 0.4) ** 2
        return z - 0.7 * (2 * abs(x) / KW) ** 6

    rings = [(0.0, Z_BOT + 2.4), (0.3, Z_BOT + 1.35), (0.9, Z_BOT + 0.6), (1.65, Z_BOT + 0.15), (2.4, Z_BOT)]
    rows_f = [0.0, 0.3, 0.8, 1.5, 2.4, 3.5, 4.8, 6.3, 8.0, 10.0]
    rows_b = [0.0, 0.2, 0.55, 1.0, 1.6, 2.4]
    ob = heightfield_slab(PFX + 'Palm_Rest', coll, parent, outline, xs, yfront, yback, ztop, rings, M['palm'],
                          rows_front=rows_f, rows_back=rows_b, interior=5.0)
    return ob


def build_feet_and_legs(M, coll, parent):
    mb = MB()
    flat = lambda u, v, h: Vector((u, v, h))

    def pad(cx, cy, w, d, r):
        pts = rr_pts(w, d, r, seg=4, cx=cx, cy=cy)
        a = mb.loop([(x, y, Z_BOT + 0.2) for x, y in pts])
        b = mb.loop([(x, y, 0.35) for x, y in pts])
        inner = offset2d(pts, 0.5)
        c = mb.loop([(x, y, 0.0) for x, y in inner])
        mb.bridge(b, a, M['rubber'])
        mb.bridge(c, b, M['rubber'])
        mb.face(c[::-1], M['rubber'], False)

    for sx in (-1, 1):
        pad(sx * 205.0, -47.0, 26.0, 9.0, 4.0)      # body front
        pad(sx * 222.0, 96.5, 10.0, 11.0, 3.5)      # body rear corners
        pad(sx * 200.0, -84.0, 30.0, 8.0, 4.0)      # palm rest
    mb.build(PFX + 'Keyboard_Feet', coll, parent, smooth=50)
    legs = []
    for sx, nm in ((-1, 'L'), (1, 'R')):
        cx = sx * 182.0
        hinge = Vector((cx, 98.6, Z_BOT + 1.25))
        lm = MB()
        pts = rr_pts(42.0, 13.0, 1.8, seg=3, cx=cx, cy=92.0)
        prism(lm, pts, flat, Z_BOT + 0.25, Z_BOT + 2.45, M['graphite'], smooth=False)
        # finger notch and rubber tip
        prism(lm, rr_pts(30.0, 2.2, 1.0, seg=3, cx=cx, cy=86.6), flat, Z_BOT + 0.15, Z_BOT + 0.3, M['rubber'])
        for ex in (-1, 1):
            prism(lm, circle_pts(1.4, 12, cx + ex * 21.6, 98.0), flat, Z_BOT + 0.6, Z_BOT + 2.0, M['graphite'])
        ob = lm.build(PFX + 'Keyboard_Leg_' + nm, coll, parent, origin=hinge, smooth=30, recalc=True)
        legs.append(ob)
    return legs


# ==================================================================== keyboard: keys
def build_keycap(M, A, coll, parent, k):
    xc, sc, bw, bd, tw, td, (hc, alpha) = key_geom(k)
    ta = math.tan(math.radians(alpha))
    dish = 0.5 if k['w'] < 3 else 0.25
    nx = max(0, int(bw / 6.0) - 1)
    ns = max(0, int(bd / 6.0) - 1)
    cell = ('key_' + k['name']) if k['leg'] else 'solid_key'
    uv_solid = A.center('solid_key')

    def ztop(lx, ls):
        z = hc + ta * ls
        if dish:
            z -= dish * max(0.0, 1.0 - (lx / (tw / 2)) ** 2)
        return z

    insx, inss = (bw - tw) / 2, (bd - td) / 2
    mb = MB()
    frame = lambda lx, ls, lh: dk(xc + lx, sc + ls, CAP_H0 + lh)
    rings = []
    for fi, fz in ((0.0, 0.0), (0.42, 0.47), (0.8, 0.875), (0.935, 0.968), (1.0, 1.0)):
        w = bw - 2 * insx * fi
        d = bd - 2 * inss * fi
        r = 0.7 + (1.7 - 0.7) * fi
        pts = rr_pts(w, d, r, seg=3, nx=nx, ns=ns)
        rings.append(mb.loop([frame(x, y, fz * ztop(x, y)) for x, y in pts]))
        last_pts = pts
    for i in range(len(rings) - 1):
        mb.bridge(rings[i], rings[i + 1], M['keycap'], uv=uv_solid)

    def uvt(x, y):
        return A.uv(cell, (x + tw / 2) / tw, (y + td / 2) / td) if k['leg'] else uv_solid

    prev, prev_pts = rings[-1], last_pts
    for f in (0.72, 0.45, 0.2):
        pts = [(x * f, y * f) for x, y in last_pts]
        ring = mb.loop([frame(x, y, ztop(x, y)) for x, y in pts])
        n = len(ring)
        for i in range(n):
            j = (i + 1) % n
            mb.face([prev[i], prev[j], ring[j], ring[i]], M['keycap'],
                    uv=[uvt(*prev_pts[i]), uvt(*prev_pts[j]), uvt(*pts[j]), uvt(*pts[i])])
        prev, prev_pts = ring, pts
    c = mb.loop([frame(0, 0, ztop(0, 0))])[0]
    n = len(prev)
    for i in range(n):
        j = (i + 1) % n
        mb.face([prev[i], prev[j], c], M['keycap'], uv=[uvt(*prev_pts[i]), uvt(*prev_pts[j]), uvt(0, 0)])
    if k['name'] in HOMING:
        ls0 = -td / 2 + 2.4
        bpts = rr_pts(4.4, 0.7, 0.34, seg=3)
        a = mb.loop([frame(x, ls0 + y, ztop(x, ls0 + y) - 0.1) for x, y in bpts])
        b = mb.loop([frame(x * 0.9, ls0 + y * 0.45, ztop(x, ls0 + y) + 0.28) for x, y in bpts])
        mb.bridge(a, b, M['keycap'], uv=uv_solid)
        mb.face(b, M['keycap'], uv=[uv_solid] * len(b))
    origin = frame(0, 0, 0)
    return mb.build('key_' + k['name'], coll, parent, origin=origin, smooth=50)


def build_hotkey(M, A, coll, parent, hk):
    xc, sc = hk['x'], S_HOT
    htw, htd = HOT_W - 2.2, HOT_D - 2.2
    cell = 'hot_' + hk['name']
    uv_solid = A.center('solid_key')
    frame = lambda lx, ls, lh: dk(xc + lx, sc + ls, lh)
    mb = MB()
    rings = []
    for w, d, h in ((HOT_W, HOT_D, -2.0), (HOT_W, HOT_D, 1.35), (HOT_W - 0.7, HOT_D - 0.7, 2.0),
                    (htw, htd, 2.3)):
        rings.append(mb.loop([frame(x, y, h) for x, y in stadium_pts(w, d, 8)]))
    for i in range(3):
        mb.bridge(rings[i], rings[i + 1], M['keycap'], uv=uv_solid)
    top = stadium_pts(htw, htd, 8)
    prev, pp = rings[-1], top

    def uvt(x, y):
        return A.uv(cell, (x + htw / 2) / htw, (y + htd / 2) / htd)

    for f in (0.66, 0.33):
        pts = [(x * f, y * f) for x, y in top]
        ring = mb.loop([frame(x, y, 2.3 + 0.12 * (1 - f)) for x, y in pts])
        n = len(ring)
        for i in range(n):
            j = (i + 1) % n
            mb.face([prev[i], prev[j], ring[j], ring[i]], M['keycap'],
                    uv=[uvt(*pp[i]), uvt(*pp[j]), uvt(*pts[j]), uvt(*pts[i])])
        prev, pp = ring, pts
    c = mb.loop([frame(0, 0, 2.42)])[0]
    n = len(prev)
    for i in range(n):
        j = (i + 1) % n
        mb.face([prev[i], prev[j], c], M['keycap'], uv=[uvt(*pp[i]), uvt(*pp[j]), uvt(0, 0)])
    return mb.build('key_' + hk['name'], coll, parent, origin=frame(0, 0, -2.0), smooth=50)


def build_roller(M, coll, parent):
    hc = 2.7 - 6.5
    R = 6.5
    origin = dk(ROLLER_X, S_HOT, hc)
    ax = lambda a, r, ang: dk(ROLLER_X + a, S_HOT + r * math.cos(ang), hc + r * math.sin(ang))
    prof = [(-8.0, R * 0.84), (-7.75, R * 0.95), (-7.2, R), (7.2, R), (7.75, R * 0.95), (8.0, R * 0.84)]

    def rib(a, r, ang):
        if abs(a) < 7.3:
            return r + 0.32 * (0.5 + 0.5 * math.cos(30 * ang)) ** 2
        return r

    mb = MB()
    lathe(mb, prof, ax, M['wheel'], seg=120, rfun=rib)
    return mb.build(PFX + 'Volume_Roller', coll, parent, origin=origin, smooth=70)


def build_leds(M, coll, parent):
    sc = row_s(5) + LED_S_OFF
    mb = MB()
    pts = rr_pts(60.0, 5.0, 2.5, seg=6)
    prism(mb, pts, lambda u, v, h: dk(LED_X + u, sc + v, h), -0.6, 0.22, M['lens'], smooth=False)
    lens = mb.build(PFX + 'LED_Lens', coll, parent, smooth=40)
    out = [lens]
    for nm, _, dx, on in LEDS:
        lm = MB()
        f = lambda u, v, h, dx=dx: dk(LED_X + dx + u, sc + v, h)
        ring = lm.loop([f(x, y, 0.23) for x, y in circle_pts(1.15, 20)])
        c = lm.loop([f(0, 0, 0.32)])[0]
        lm.fan(ring, c, M['led_on'] if on else M['led_off'], True)
        out.append(lm.build(PFX + 'LED_' + nm, coll, parent, origin=f(0, 0, 0.23), smooth=80, recalc=False))
    return out


def decal_quad(mb, A, cell, frame, cx, cy, w, h, mat):
    pts = [(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)]
    idx = mb.loop([frame(x, y) for x, y in pts])
    mb.face(idx, mat, False, uv=[A.uv(cell, 0, 0), A.uv(cell, 1, 0), A.uv(cell, 1, 1), A.uv(cell, 0, 1)])


def build_deck_print(M, A, coll, parent):
    mb = MB()
    f = lambda x, s: dk(x, s, 0.035)
    sl = S_HOT + HOT_D / 2 + 2.7
    for hk in HOT:
        decal_quad(mb, A, 'lbl_' + hk['name'], f, hk['x'], sl, 17.0, 2.8, M['decal'])
    decal_quad(mb, A, 'lbl_volume', f, ROLLER_X, sl, 17.0, 2.8, M['decal'])
    sled = row_s(5) + LED_S_OFF + 6.4
    for nm, _, dx, _ in LEDS:
        decal_quad(mb, A, 'lbl_' + nm, f, LED_X + dx, sled, 17.0, 2.8, M['decal'])
    decal_quad(mb, A, 'brand', f, K0X + 16.0, S_HOT - 0.4, 34.0, 6.0, M['decal'])
    return mb.build(PFX + 'Keyboard_Print', coll, parent, smooth=0, recalc=False)


def build_kb_label(M, A, coll, parent):
    mb = MB()
    x0, x1, y0, y1 = -33.0, 33.0, 5.0, 41.0
    z = Z_BOT - 0.04
    idx = mb.loop([(x0, y1, z), (x1, y1, z), (x1, y0, z), (x0, y0, z)])
    mb.face(idx, M['label'], False, uv=[A.uv('kb_label', 0, 0), A.uv('kb_label', 1, 0), A.uv('kb_label', 1, 1),
                                        A.uv('kb_label', 0, 1)])
    return mb.build(PFX + 'Keyboard_Label', coll, parent, smooth=0, recalc=False)


def build_kb_boot(M, coll, parent):
    mb = MB()
    y0, z0 = KY_BACK - 3.0, 15.0
    frame = lambda a, r, ang: Vector((r * math.cos(ang), y0 + a, z0 + r * math.sin(ang)))
    prof = [(0.0, 5.4), (3.6, 5.4), (4.2, 4.7)]
    a = 4.2
    r = 4.7
    for i in range(5):
        prof += [(a + 1.0, r), (a + 1.5, r - 0.45), (a + 2.4, r - 0.45), (a + 2.9, r - 0.12)]
        a += 2.9
        r -= 0.35
    prof += [(a + 1.2, CAB_R_KB + 0.25), (a + 1.6, CAB_R_KB)]
    lathe(mb, prof, frame, M['boot'], seg=24, cap0=True, cap1=False)
    ob = mb.build(PFX + 'Keyboard_Cable_Boot', coll, parent, smooth=50)
    return ob, Vector((0.0, y0 + a + 1.6, z0))


# ==================================================================== mouse
def m_wh(ys):
    return M_WMAX - 4.6 * max(0.0, min(1.0, (ys + 0.25) / 1.25)) ** 1.6


def m_A(ys):
    return 25.3 - 5.6 * ys


def r_se(phi):
    c, s = abs(math.cos(phi)), abs(math.sin(phi))
    return (c ** M_N + s ** M_N) ** (-1.0 / M_N)


def m_uv(u, v):
    xd = u * math.sqrt(max(0.0, 1 - v * v / 2))
    yd = v * math.sqrt(max(0.0, 1 - u * u / 2))
    rho = min(1.0, math.hypot(xd, yd))
    phi = math.atan2(yd, xd) if rho > 1e-9 else 0.0
    k = 1 + (r_se(phi) - 1) * rho * rho
    xs, ys = k * xd, k * yd
    z = M_ZRIM + m_A(ys) * max(0.0, 1 - rho ** M_P) ** (1 / M_Q)
    return Vector((m_wh(ys) * xs, M_L2 * ys, z))


def m_height(x, y):
    ys = y / M_L2
    xs = x / m_wh(ys)
    rs = math.hypot(xs, ys)
    phi = math.atan2(ys, xs)
    r = r_se(phi)
    if rs >= r:
        return M_ZRIM
    lo, hi = 0.0, 1.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if mid * (1 + (r - 1) * mid * mid) < rs:
            lo = mid
        else:
            hi = mid
    rho = (lo + hi) / 2
    return M_ZRIM + m_A(ys) * max(0.0, 1 - rho ** M_P) ** (1 / M_Q)


# param-space seams
M_GC, M_GW, M_US, M_GSD = 0.022, 0.175, 0.80, 0.035
M_VS, M_GS = 0.08, 0.009
M_VW0, M_VW1, M_GSW = 0.33, 0.66, 0.012


def m_vals(n, extra):
    vals = [math.sin(math.pi / 2 * (-1 + 2 * i / n)) for i in range(n + 1)]
    vals = [v for v in vals if all(abs(v - e) > 0.008 for e in extra)] + list(extra)
    return sorted(set(round(v, 6) for v in vals))


M_UX = [M_GC, M_GW, M_GW * 0.8, M_US, M_US + M_GSD]
M_UVALS = m_vals(56, [s * v for v in M_UX for s in (-1, 1)])
M_VVALS = m_vals(84, [M_VS - M_GS, M_VS + M_GS, M_VW0 - M_GSW, M_VW1 + M_GSW, M_VW0 + 0.025, M_VW1 - 0.025,
                      M_VW0, M_VW1])


def m_patch(mb, rects, mat, inward=0.0, depress=None):
    """Grid patch over the union of param rectangles [(u0, u1, v0, v1)]; shared edges weld on build."""
    cache = {}
    for u0, u1, v0, v1 in rects:
        us = [u for u in M_UVALS if u0 - 1e-6 <= u <= u1 + 1e-6]
        vs = [v for v in M_VVALS if v0 - 1e-6 <= v <= v1 + 1e-6]
        ids = []
        for u in us:
            col = []
            for v in vs:
                key = (round(u, 6), round(v, 6))
                if key not in cache:
                    cache[key] = mb.loop([m_uv(u, v)])[0]
                col.append(cache[key])
            ids.append(col)
        for i in range(len(us) - 1):
            for j in range(len(vs) - 1):
                mb.face([ids[i][j], ids[i + 1][j], ids[i + 1][j + 1], ids[i][j + 1]], mat)
    return cache


def offset_along_normals(ob, dist_fn):
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.normal_update()
    for v in bm.verts:
        d = dist_fn(v.co / MM)
        v.co -= v.normal * d * MM
    bm.to_mesh(me)
    bm.free()
    me.update()


def build_mouse(M, A, coll, parent):
    objs = []
    us, gc, gw = M_US, M_GC, M_GW
    vb0 = M_VS + M_GS
    pieces = {
        'Mouse_Button_R': ([(gw, us, vb0, 1.0), (gc, gw, vb0, M_VW0 - M_GSW), (gc, gw, M_VW1 + M_GSW, 1.0)], 'silver'),
        'Mouse_Button_L': ([(-us, -gw, vb0, 1.0), (-gw, -gc, vb0, M_VW0 - M_GSW), (-gw, -gc, M_VW1 + M_GSW, 1.0)],
                           'silver'),
        'Mouse_Shell': ([(-us, us, -1.0, M_VS - M_GS)], 'silver'),
        'Mouse_Grip_R': ([(us + M_GSD, 1.0, -1.0, 1.0)], 'grip'),
        'Mouse_Grip_L': ([(-1.0, -us - M_GSD, -1.0, 1.0)], 'grip'),
    }
    for nm, (rects, mk) in pieces.items():
        mb = MB()
        m_patch(mb, rects, M[mk])
        ob = mb.build(PFX + nm, coll, parent, smooth=0, recalc=False)
        mesh_weld(ob)
        shell_mods(ob, 1.4, 0.38)
        objs.append(ob)
    # dark inner body (seen through the seams) with the wheel well
    mb = MB()
    m_patch(mb, [(-1.0, 1.0, -1.0, 1.0)], M['inner'])
    inner = mb.build(PFX + 'Mouse_Inner', coll, parent, smooth=0, recalc=False)
    mesh_weld(inner)

    def idist(p):
        return 1.15

    offset_along_normals(inner, idist)
    me = inner.data
    yw0, yw1 = m_uv(0, M_VW0 + 0.025).y, m_uv(0, M_VW1 - 0.025).y
    xw = abs(m_uv(M_GW * 0.8, (M_VW0 + M_VW1) / 2).x)
    for v in me.vertices:
        x, y = v.co.x / MM, v.co.y / MM
        if abs(x) < xw + 0.05 and yw0 - 0.05 < y < yw1 + 0.05:
            v.co.z -= 5.0 * MM
    me.update()
    me.set_sharp_from_angle(angle=math.radians(60))
    objs.append(inner)
    # lower shell: skirt and base, a closed solid
    loop_uv = ([(1.0, v) for v in M_VVALS[:-1]] + [(u, 1.0) for u in M_UVALS[::-1][:-1]] +
               [(-1.0, v) for v in M_VVALS[::-1][:-1]] + [(u, -1.0) for u in M_UVALS[:-1]])
    plan = []
    for u, v in loop_uv:
        p = m_uv(u, v)
        if not plan or (Vector(plan[-1]) - Vector((p.x, p.y))).length > 0.05:
            plan.append((p.x, p.y))
    if (Vector(plan[0]) - Vector(plan[-1])).length < 0.05:
        plan.pop()
    mb = MB()
    rings_def = [(0.0, M_ZRIM), (0.12, 9.5), (0.6, 6.0), (1.5, 3.4), (2.3, 2.0), (2.9, 1.25), (3.3, M_BASE)]
    first = prev = None
    for inset, z in rings_def:
        ring = mb.loop([(x, y, z) for x, y in (offset2d(plan, inset) if inset else plan)])
        if prev is None:
            first = ring
        else:
            mb.bridge(ring, prev, M['graphite'], True)
        prev = ring
    mb.face(first, M['graphite'], False)
    mb.face(prev[::-1], M['graphite'], False)
    lower = mb.build(PFX + 'Mouse_Lower_Shell', coll, parent, smooth=50, recalc=True)
    lower.data.materials.append(M['inner'])
    cmb = MB()
    flat = lambda u, v, h: Vector((u, v, h))
    prism(cmb, circle_pts(5.6, 32, 0, 6.0), flat, -1.0, 3.0, M['inner'])
    prism(cmb, circle_pts(2.0, 16, 0, 44.0), flat, -1.0, 3.2, M['inner'])
    cut = cmb.build(PFX + 'cutter', coll, parent, smooth=0, recalc=True)
    boolean(lower, cut, smooth=50)
    objs.append(lower)
    # sensor lens and glow, screw
    smb = MB()
    a = smb.loop([(x, y, 2.6) for x, y in circle_pts(3.4, 32, 0, 6.0)])
    c = smb.loop([(0, 6.0, 2.62)])[0]
    smb.fan(a, c, M['sensor_lens'], False, flip=True)
    g = smb.loop([(x, y, 2.55) for x, y in circle_pts(1.5, 20, 0, 6.0)])
    gc_ = smb.loop([(0, 6.0, 2.55)])[0]
    smb.fan(g, gc_, M['sensor_glow'], False, flip=True)
    prism(smb, circle_pts(1.6, 16, 0, 44.0), flat, 2.2, 3.0, M['nickel'], cap0=True, cap1=False)
    objs.append(smb.build(PFX + 'Mouse_Sensor', coll, parent, smooth=0, recalc=False))
    # PTFE feet
    fmb = MB()

    def foot(cx, cy, w, d, r):
        pts = rr_pts(w, d, r, seg=5, cx=cx, cy=cy)
        top = fmb.loop([(x, y, M_BASE + 0.05) for x, y in pts])
        mid = fmb.loop([(x, y, 0.2) for x, y in pts])
        bot = fmb.loop([(x, y, 0.0) for x, y in offset2d(pts, 0.25)])
        fmb.bridge(mid, top, M['ptfe'])
        fmb.bridge(bot, mid, M['ptfe'])
        fmb.face(bot[::-1], M['ptfe'], False)

    foot(-11.0, 41.0, 9.0, 5.0, 2.4)
    foot(11.0, 41.0, 9.0, 5.0, 2.4)
    foot(0.0, -44.0, 26.0, 5.5, 2.7)
    objs.append(fmb.build(PFX + 'Mouse_Feet', coll, parent, smooth=50))
    # wheel
    vc = (M_VW0 + M_VW1) / 2
    pc = m_uv(0, vc)
    RW, WW = 9.6, 6.6
    wc = Vector((0.0, pc.y, pc.z + 3.6 - RW))
    frame = lambda a, r, ang: Vector((wc.x + a, wc.y + r * math.cos(ang), wc.z + r * math.sin(ang)))
    prof = [(-WW / 2, RW * 0.5), (-WW / 2, RW * 0.86), (-WW / 2 + 0.25, RW * 0.95), (-WW / 2 + 0.8, RW),
            (WW / 2 - 0.8, RW), (WW / 2 - 0.25, RW * 0.95), (WW / 2, RW * 0.86), (WW / 2, RW * 0.5)]

    def wrib(a, r, ang):
        if abs(a) < WW / 2 - 0.7:
            return r + 0.35 * (0.5 + 0.5 * math.cos(24 * ang)) ** 3
        return r

    wmb = MB()
    lathe(wmb, prof, frame, M['wheel'], seg=144, rfun=wrib)
    objs.append(wmb.build(PFX + 'Mouse_Wheel', coll, parent, origin=wc, smooth=70))
    # cable boot at the front
    bmb = MB()
    by0, bz = M_L2 - 2.0, 6.2
    bframe = lambda a, r, ang: Vector((r * math.cos(ang), by0 + a, bz + r * math.sin(ang)))
    bprof = [(0.0, 3.6), (2.5, 3.6), (3.0, 3.2)]
    a, r = 3.0, 3.2
    for i in range(3):
        bprof += [(a + 0.8, r), (a + 1.2, r - 0.35), (a + 2.0, r - 0.35), (a + 2.4, r - 0.1)]
        a += 2.4
        r -= 0.3
    bprof += [(a + 0.8, CAB_R_MS + 0.2), (a + 1.2, CAB_R_MS)]
    lathe(bmb, bprof, bframe, M['boot'], seg=20, cap0=True, cap1=False)
    objs.append(bmb.build(PFX + 'Mouse_Cable_Boot', coll, parent, smooth=50))
    boot_tip = Vector((0.0, by0 + a + 1.2, bz))
    # print: logo on the palm, sticker underneath
    dmb = MB()
    lw, lh, ly = 18.0, 4.4, -27.0
    nu, nv = 12, 4
    grid = []
    for i in range(nu + 1):
        col = []
        for j in range(nv + 1):
            x = -lw / 2 + lw * i / nu
            y = ly - lh / 2 + lh * j / nv
            col.append(dmb.loop([(x, y, m_height(x, y) + 0.06)])[0])
        grid.append(col)
    for i in range(nu):
        for j in range(nv):
            dmb.face([grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]], M['decal'], True,
                     uv=[A.uv('mouse_logo', i / nu, j / nv), A.uv('mouse_logo', (i + 1) / nu, j / nv),
                         A.uv('mouse_logo', (i + 1) / nu, (j + 1) / nv), A.uv('mouse_logo', i / nu, (j + 1) / nv)])
    objs.append(dmb.build(PFX + 'Mouse_Print', coll, parent, smooth=80, recalc=False))
    lmb = MB()
    x0, x1, y0, y1, z = -15.0, 15.0, -24.0, -6.0, M_BASE - 0.04
    idx = lmb.loop([(x0, y1, z), (x1, y1, z), (x1, y0, z), (x0, y0, z)])
    lmb.face(idx, M['label'], False, uv=[A.uv('ms_label', 1, 1), A.uv('ms_label', 0, 1), A.uv('ms_label', 0, 0),
                                         A.uv('ms_label', 1, 0)])
    objs.append(lmb.build(PFX + 'Mouse_Label', coll, parent, smooth=0, recalc=False))
    return objs, boot_tip


def mesh_weld(ob, dist=0.0005):
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist * MM)
    bm.to_mesh(me)
    bm.free()
    me.update()


# ==================================================================== cables and PS/2 plugs
def ps2_plug(M, coll, parent, name, tip, direction, body_mat):
    """PS/2 (6-pin mini-DIN) plug lying on the desk; tip = where the cable enters (mm), direction = +connector."""
    d = Vector((direction[0], direction[1], 0.0)).normalized()
    rot = Matrix.Rotation(math.atan2(-d.x, d.y), 4, 'Z')
    T = Matrix.Translation(Vector(tip)) @ rot
    mb = MB()
    P = lambda x, y, z: (T @ Vector((x, y, z)).to_4d()).to_3d()
    # strain relief
    prof = [(0.0, CAB_R_KB + 0.2)]
    a, r = 0.0, CAB_R_KB + 0.2
    for i in range(4):
        prof += [(a + 1.3, r + 0.25), (a + 2.2, r + 0.25), (a + 2.6, r + 0.05)]
        a += 2.6
        r += 0.42
    prof += [(a + 0.8, 4.3)]
    lathe(mb, prof, lambda aa, rr, ang: P(rr * math.cos(ang), aa, rr * math.sin(ang)), body_mat, seg=20, cap0=True,
          cap1=False)
    y0 = a + 0.6
    # overmoulded body: rounded box, tapering at the back, grip ridges on the sides
    secs = [(y0, 10.6, 9.8, 3.4), (y0 + 3.5, 13.0, 11.8, 3.6), (y0 + 8.0, 13.2, 12.0, 3.6), (y0 + 8.6, 13.7, 12.0, 3.6),
            (y0 + 9.6, 13.7, 12.0, 3.6), (y0 + 10.2, 13.2, 12.0, 3.6), (y0 + 11.6, 13.2, 12.0, 3.6),
            (y0 + 12.2, 13.7, 12.0, 3.6), (y0 + 13.2, 13.7, 12.0, 3.6), (y0 + 13.8, 13.2, 12.0, 3.6),
            (y0 + 21.0, 13.4, 12.2, 3.6), (y0 + 22.2, 12.8, 11.6, 3.2)]
    rings = []
    for y, w, h, rr in secs:
        rings.append(mb.loop([P(x, y, z) for x, z in rr_pts(w, h, rr, seg=4, nx=1, ns=1)]))
    for i in range(len(rings) - 1):
        mb.bridge(rings[i], rings[i + 1], body_mat, True)
    mb.face(rings[0][::-1], body_mat, False)
    mb.face(rings[-1], body_mat, False)
    yf = y0 + 22.2
    # flat 'this side up' arrow moulded on top
    ap = [(0, 3.2), (2.0, 0.8), (0.8, 0.8), (0.8, -2.6), (-0.8, -2.6), (-0.8, 0.8), (-2.0, 0.8)]
    idx = mb.loop([P(x, yf - 9 + y, 6.12) for x, y in ap])
    mb.face(idx, M['insert'], False)
    # metal shell, insert, pins
    R0, R1, L = 4.75, 4.4, 9.5
    so = [P(R0 * math.cos(2 * math.pi * k / 32), yf - 0.4, R0 * math.sin(2 * math.pi * k / 32)) for k in range(32)]
    s1 = [P(R0 * math.cos(2 * math.pi * k / 32), yf + L, R0 * math.sin(2 * math.pi * k / 32)) for k in range(32)]
    s2 = [P(R1 * math.cos(2 * math.pi * k / 32), yf + L, R1 * math.sin(2 * math.pi * k / 32)) for k in range(32)]
    s3 = [P(R1 * math.cos(2 * math.pi * k / 32), yf + 3.0, R1 * math.sin(2 * math.pi * k / 32)) for k in range(32)]
    a0, a1, a2, a3 = mb.loop(so), mb.loop(s1), mb.loop(s2), mb.loop(s3)
    mb.bridge(a0, a1, M['nickel'], True)
    mb.bridge(a1, a2, M['nickel'], True)
    mb.bridge(a2, a3, M['nickel'], True)
    c = mb.loop([P(0, yf + 3.0, 0)])[0]
    mb.fan(a3[::-1], c, M['insert'], False)
    for px, pz in ((-3.2, 0.4), (3.2, 0.4), (-1.4, 2.6), (1.4, 2.6), (-1.4, -2.4), (1.4, -2.4)):
        lathe(mb, [(3.0, 0.45), (5.6, 0.45), (5.9, 0.3)],
              lambda aa, rr, ang, px=px, pz=pz: P(px + rr * math.cos(ang), yf + aa, pz + rr * math.sin(ang)),
              M['nickel'], seg=10, cap0=False, cap1=True)
    prism(mb, rr_pts(2.4, 1.6, 0.3, seg=2), lambda u, v, h: P(u, yf + h, v - 0.6), 2.9, 7.6, M['insert'])
    return mb.build(PFX + name, coll, parent, origin=Vector(tip), smooth=45)


def build_cables(M, coll, kb_tip, ms_tip):
    def lay(name, pts, r, mat):
        path = catmull(pts, 12)
        mb = MB()
        tube(mb, path, r, mat, seg=14)
        return mb.build(PFX + name, coll, None, smooth=60)

    kb_dir = Vector((0.34, 1.0, 0.0)).normalized()
    kb_plug = Vector((70.0, 262.0, 6.0))
    k = kb_tip
    kpts = [k, k + Vector((0, 6, -0.4)), k + Vector((0, 15, -6.5)), Vector((1.5, k.y + 27, CAB_R_KB)),
            Vector((10, 160, CAB_R_KB)), Vector((26, 196, CAB_R_KB)), Vector((44, 222, CAB_R_KB)),
            kb_plug - kb_dir * 22 + Vector((0, 0, CAB_R_KB - 6.0)), kb_plug - kb_dir * 8 + Vector((0, 0, -1.2)),
            kb_plug]
    ms_dir = Vector((0.58, 1.0, 0.0)).normalized()
    ms_plug = Vector((104.0, 255.0, 6.0))
    m = ms_tip
    mpts = [m, m + Vector((0, 5, -0.6)), m + Vector((0, 14, -4.2)), Vector((m.x - 2, m.y + 32, CAB_R_MS)),
            Vector((314, 110, CAB_R_MS)), Vector((296, 146, CAB_R_MS)), Vector((262, 180, CAB_R_MS)),
            Vector((210, 208, CAB_R_MS)), Vector((168, 204, CAB_R_MS)),
            # 25 mm radius swing into the plug (was a tight hairpin)
            Vector((114.6, 198.6, CAB_R_MS)), Vector((98.6, 204.3, CAB_R_MS)), Vector((90.0, 219.2, CAB_R_MS)),
            ms_plug - ms_dir * 22 + Vector((0, 0, CAB_R_MS - 5.4)), ms_plug - ms_dir * 8 + Vector((0, 0, -1.6)),
            ms_plug]
    out = [lay('Keyboard_Cable', kpts, CAB_R_KB, M['cable']), lay('Mouse_Cable', mpts, CAB_R_MS, M['cable'])]
    out.append(ps2_plug(M, coll, None, 'Keyboard_Plug_PS2', kb_plug, kb_dir, M['ps2_kb']))
    out.append(ps2_plug(M, coll, None, 'Mouse_Plug_PS2', ms_plug, ms_dir, M['ps2_ms']))
    return out


# ==================================================================== stage
def look_at(ob, target):
    ob.rotation_euler = (Vector(target) - ob.location).to_track_quat('-Z', 'Y').to_euler()


def build_stage(scene):
    st = bpy.data.collections.new(PFX + 'Stage')
    scene.collection.children.link(st)
    cam = bpy.data.objects.new(PFX + 'Camera', bpy.data.cameras.new(PFX + 'Camera'))
    st.objects.link(cam)
    cam.location = (-0.30, -0.62, 0.42)
    cam.data.lens = 38
    look_at(cam, (0.05, 0.01, 0.0))
    scene.camera = cam
    for name, loc, size, energy in (('Key', (-0.7, -0.7, 0.9), 0.9, 40.0),
                                    ('Fill', (0.9, -0.6, 0.4), 1.2, 12.0),
                                    ('Rim', (0.3, 0.9, 0.7), 0.7, 32.0)):
        li = bpy.data.lights.new(PFX + name, 'AREA')
        li.size = size
        li.energy = energy
        ob = bpy.data.objects.new(PFX + name, li)
        st.objects.link(ob)
        ob.location = loc
        look_at(ob, (0.05, 0.0, 0.02))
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
    scene.render.resolution_x, scene.render.resolution_y = 1600, 1000
    return st


# ==================================================================== main
def reset(scene):
    for o in list(bpy.data.objects):
        if o.name.startswith(PFX) or o.name.startswith('key_') or o.name in ('Cube', 'Light', 'Camera'):
            bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections):
        if c.name.startswith(PFX) or (c.name == 'Collection' and not c.all_objects):
            bpy.data.collections.remove(c)
    for blk in (bpy.data.meshes, bpy.data.materials, bpy.data.curves, bpy.data.cameras, bpy.data.lights,
                bpy.data.fonts, bpy.data.images):
        for b in list(blk):
            if b.name.startswith(PFX) or b.name.startswith('key_') or b.users == 0:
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
    A, img, free = build_atlas()
    M = make_materials(img)
    coll = bpy.data.collections.new(PFX + 'Model')
    scene.collection.children.link(coll)
    root = bpy.data.objects.new(PFX + 'Root', None)
    coll.objects.link(root)
    root.empty_display_size = 0.15
    kb = bpy.data.objects.new(PFX + 'Keyboard', None)
    coll.objects.link(kb)
    kb.parent = root
    kb.empty_display_size = 0.1
    ms = bpy.data.objects.new(PFX + 'Mouse', None)
    coll.objects.link(ms)
    ms.parent = root
    ms.empty_display_size = 0.04
    ms.location = (MOUSE_AT[0] * MM, MOUSE_AT[1] * MM, 0.0)

    build_top_case(M, coll, kb)
    build_bottom_case(M, coll, kb)
    build_palm_rest(M, coll, kb)
    build_feet_and_legs(M, coll, kb)
    for k in KEYS:
        build_keycap(M, A, coll, kb, k)
    for hk in HOT:
        build_hotkey(M, A, coll, kb, hk)
    build_roller(M, coll, kb)
    build_leds(M, coll, kb)
    build_deck_print(M, A, coll, kb)
    build_kb_label(M, A, coll, kb)
    _, kb_tip = build_kb_boot(M, coll, kb)
    _, ms_tip_local = build_mouse(M, A, coll, ms)
    ms_tip = ms_tip_local + Vector((MOUSE_AT[0], MOUSE_AT[1], 0.0))
    cab = bpy.data.collections.new(PFX + 'Cables')
    scene.collection.children.link(cab)
    build_cables(M, cab, kb_tip, ms_tip)
    build_stage(scene)
    for f in list(bpy.data.fonts):
        if f.users == 0:
            bpy.data.fonts.remove(f)
    bpy.context.view_layer.update()
    tris, out = 0, {}
    for c in (coll, cab):
        for o in c.objects:
            if o.type == 'MESH':
                n = sum(len(p.vertices) - 2 for p in o.data.polygons)
                tris += n
                out[o.name] = n
    img.filepath = '//textures/' + os.path.basename(ATLAS_PATH)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)
    return {'tris': tris, 'objects': len(out), 'atlas_free_px': free,
            'heaviest': sorted(out.items(), key=lambda kv: -kv[1])[:8]}


RESULT = main()
print('RESULT', RESULT)
