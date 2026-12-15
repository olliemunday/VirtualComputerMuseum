"""Acorn A3010 (Archimedes family, Sept 1992) one-box keyboard computer - procedural build.

Run:  /Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup \
          --python <ROOT>/scripts/build.py
Rebuilds every A3010_ datablock and the key_* keycaps, renders the legend / print atlas into
textures/a3010_atlas.png (the Acorn logo comes straight from reference/acorn_logo.svg), and saves
acorn-a3010.blend.

Sizes (mm).  Acorn never published the case dimensions (the PCW Oct 1992 review, the Technical
Reference Manual and the service manual give none), so they are measured off the reference photos:
  * width 485: the key field is a standard 19.05 mm pitch layout, 22.76 U = 433.6 mm wide, and the
    case is 1.118 x that in reference/top.png (number row 800 px, case 886-920 px).
  * height 70 (incl. 2.5 mm feet) and hump depth ~116: reference/right-side.png, scaled by the 3.5in
    floppy slot (~100 mm opening for a 90 mm disc); rear.png gives W/H = 6.6, consistent.
  * depth 268: hump + the deck, which must hold 5 rows + the function row (127 mm along the
    12 deg slope) plus the margins seen in top.png.
  Parting line, panel grooves (45.04 mm pitch), vents, floppy, ports and labels are placed from
  top.png / rear.png / rear-angle.png / right-side.png / left-side.png.
  Keyboard: 103 keys, Archimedes layout: 15 U main block, nav cluster 0.38 U to the right, keypad a
  further 0.38 U on, green F1-F12, the A3010 badge (POWER / DISC LEDs) where a PC has its LEDs.

Frame: x right, y away from the user (rear ports at +y), z up, desk at z = 0, metres; the footprint
is centred on the origin.  Keys are child meshes named key_<name>; A3010_Root is the parent to move.
"""
import bpy, bmesh, math, os, addon_utils
from mathutils import Vector, Matrix

ROOT = '/Volumes/Extreme Pro/Projects/Virtual iMac/models/computers/acorn-achimedes'
TEX = ROOT + '/textures'
BLEND = ROOT + '/acorn-a3010.blend'
ATLAS_PATH = TEX + '/a3010_atlas.png'
LOGO_SVG = ROOT + '/reference/acorn_logo.svg'
PFX = 'A3010_'
MM = 0.001
FONTS = '/System/Library/Fonts/Supplemental/'
U = 19.05

# ------------------------------------------------------------------ case (mm)
W = 485.0
D = 268.0
YB, YF = D / 2, -D / 2
HW = W / 2
Z_FOOT = 2.5               # underside of the case (rubber feet below)
Z_TOP = 70.0               # top of the rear hump
R_ROLL = 13.0              # rear roll-over carrying the vents
Y_HUMP = 18.0              # hump's front top corner
Y_J, Z_J = 12.0, 57.0      # where the hump's front step meets the deck
TILT = math.radians(12.0)  # deck slope
CT, ST, TT = math.cos(TILT), math.sin(TILT), math.tan(TILT)
Z_FRONT = Z_J - (Y_J - YF) * TT   # deck line at the front face (25.97)
S_J = (Y_J - YF) / CT             # deck length from the front face to the step
Z_PART = 57.0              # parting line along the hump (through the floppy slot)
PART_DROP = 4.0            # parting line below the deck surface along the slope
PART_GAP = 0.6
BEVEL = 2.0                # small radius left on the end-face edges after the roll-over (x 0.6 at the bottom)
END_ROLL_HUMP = (20.0, 5.5)   # hump top rolls over the ends: plan width, drop (top.png / rear.png)
END_ROLL_DECK = (6.0, 2.5)    # along the deck the end edge stays tight
END_BAND = 10.0               # the roll blends down the vertical faces over this height
END_SLICES = [0.0, 0.08, 0.3, 0.7, 1.3, 2.1, 3.1, 4.4, 6.0, 8.0, 10.5, 13.3, 16.5, 20.0]
ROLL_C = (YB - R_ROLL, Z_TOP - R_ROLL)

# panel grooves across the hump (x positions, from top.png) and the vent groups on the rear roll
# 10 grooves at 45.04 mm pitch (top.png: one either side of the logo, at -200.8 and -155.8), a vent
# group centred in every full panel including the logo's; the two narrow end panels have no vents
GROOVES = [-200.8 + 45.04 * k for k in range(10)]
VENT_GROUPS = [-200.8 + 22.52 + 45.04 * k for k in range(9)]
VENT_N, VENT_PITCH, VENT_W = 7, 5.4, 2.4

# ------------------------------------------------------------------ keyboard (mm, deck frame)
K0X = -22.76 * U / 2       # left edge of the key field (field is centred)
NAV_X, NUM_X = 15.38, 18.76
S0 = 17.0                  # front edge of the space-bar row, along the deck from the front face
S_F = S0 + 5 * U + 12.7    # function row's front edge
CAP_H0 = 1.0               # keycap skirt bottom above the deck surface
WELL = 3.0                 # depth of the key wells
CAP_GAP = 0.95
PROFILE = {0: (9.0, -7.0), 1: (8.8, -3.0), 2: (8.6, 0.0), 3: (8.8, 3.0), 4: (9.4, 7.0), 5: (9.4, 7.0)}
WELL_X = 227.0
MAIN_WELL = (12.4, S0 + 5 * U + 1.6)
F_WELL = (S_F - 1.6, 146.6)
BADGE_X = (K0X + (NUM_X + 2.0) * U)  # badge centre (over the keypad)
BADGE_S = S_F + U / 2
BADGE_W, BADGE_D = 76.0, 18.0
PANEL_W, PANEL_D = 73.0, 14.3

LOGO_L = 82.0              # Acorn wordmark + acorn on the left hump panel (reads front to back)
LOGO_H = LOGO_L * 46976.0 / 145954.0
LOGO_C = (-182.0, 77.0)

# rear panel (x as seen from the front; from behind +x is on the viewer's left)
Z_PORT = 15.65
WINDOWS = [(37.0, 127.7), (0.0, 33.2), (-37.0, -3.8), (-108.5, -75.3)]
WIN_Z = (7.6, 23.7)
WIN_DEPTH = 6.0
LID = (-92.0, 66.0, 34.0, 56.5)
IEC = (-204.2, -182.5, 9.0, 23.7)    # power rocker switch window (was modelled as an IEC inlet)
ROCKER_TILT = 8.0          # rocker swings +/- this many degrees about a vertical axis; built in the 'off' position
ROCKER_PIVOT = 1.5         # pivot depth behind the rear face
GROM_X, GROM_R, CORD_R = -163.0, 5.5, 3.6   # mains-lead grommet on the rear parting seam (rear-angle.png:
                                            # just inside the -155.8 groove), its hole radius and the lead's
ROUND_PORTS = {'minidin': (-49.3, 15.0, 6.6, 4.0), 'jack': (-67.7, 14.0, 5.0, 3.0), 'rf': (-119.2, 17.3, 6.0, 3.0)}
DSUBS = [('db25', 100.1, 'B', 'db25f'), ('db9_serial', 54.1, 'E', 'db9m'), ('db9_joy1', 16.6, 'E', 'db9m'),
         ('db9_joy2', -20.4, 'E', 'db9m'), ('de15', -91.9, 'E', 'de15f')]
SHELL = {'B': dict(flange=53.04, screws=47.04, top=38.96), 'E': dict(flange=30.81, screws=24.99, top=16.92)}
ICONS = [('printer', 100.1), ('serial', 54.1), ('joystick', 16.6), ('joystick', -20.4), ('mouse', -49.3),
         ('phones', -67.7), ('monitor', -91.9), ('tv', -119.2)]
SCREWS = [(219.5, 45.0), (172.3, 45.0), (123.7, 45.0), (71.5, 40.0), (-95.8, 40.0), (-122.6, 45.0), (-219.4, 45.0)]
SERIAL_LABEL = (174.0, 17.85, 78.0, 17.7)
POWER_LABEL = (-181.0, 33.15, 36.0, 10.9)


def deck_z(y):
    return Z_FRONT + (y - YF) * TT


def part_z(y):
    return min(Z_PART, deck_z(y) - PART_DROP)


def dk(x, s, h=0.0):
    """Deck frame -> model (mm): x across, s up the deck from the front face, h above the deck."""
    return Vector((x, YF + s * CT - h * ST, Z_FRONT + s * ST + h * CT))


def frame_r(u, v, h):   # right end face: u = y, v = z, h = depth into the case
    return Vector((HW - h, u, v))


def frame_l(u, v, h):
    return Vector((-HW + h, u, v))


def frame_b(u, v, h):   # rear face: u = x, v = z, h = depth into the case
    return Vector((u, YB - h, v))


def row_s(r):
    return S_F if r >= 5 else S0 + r * U


# ------------------------------------------------------------------ key table
KEYS = []


def K(name, leg, x, row, w=1.0, h=1, col='L', led=False):
    KEYS.append(dict(name=name, leg=leg, x=x, row=row, w=w, h=h, col=col, led=led))


K('esc', ('F', 'Esc'), 0, 5, col='D')
for i in range(12):
    K('f%d' % (i + 1), ('F', 'F%d' % (i + 1)), (1.8, 6.4, 11.0)[i // 4] + i % 4, 5, col='G')
K('print', ('F', 'Print'), NAV_X, 5, col='D')
K('scrolllock', ('W2', 'Scroll\nLock'), NAV_X + 1, 5, col='D', led=True)
K('break', ('F', 'Break'), NAV_X + 2, 5, col='D')
for i, (n, a, b) in enumerate((('grave', '~', '`'), ('1', '!', '1'), ('2', '@', '2'), ('3', '#', '3'),
                                ('4', '$', '4'), ('5', '%', '5'), ('6', '^', '6'), ('7', '&', '7'),
                                ('8', '*', '8'), ('9', '(', '9'), ('0', ')', 'Ø'), ('minus', '_', '-'),
                                ('equal', '+', '='), ('pound', '¤', '£'))):
    K(n, ('2', a, b), i, 4)
K('backspace', ('BKSP',), 14, 4, col='D')
K('tab', ('TAB',), 0, 3, w=1.5, col='D')
for i, ch in enumerate('QWERTYUIOP'):
    K(ch.lower(), ('C', ch), 1.5 + i, 3)
K('bracketleft', ('2', '{', '['), 11.5, 3)
K('bracketright', ('2', '}', ']'), 12.5, 3)
K('backslash', ('2', '|', '\\'), 13.5, 3, w=1.5)
K('ctrl', ('W', 'Ctrl'), 0, 2, w=1.75, col='D')
for i, ch in enumerate('ASDFGHJKL'):
    K(ch.lower(), ('C', ch), 1.75 + i, 2)
K('semicolon', ('2', ':', ';'), 10.75, 2)
K('quote', ('2', '"', "'"), 11.75, 2)
K('return', ('RET',), 12.75, 2, w=2.25, col='D')
K('shift', ('SHIFT',), 0, 1, w=2.25, col='D')
for i, ch in enumerate('ZXCVBNM'):
    K(ch.lower(), ('C', ch), 2.25 + i, 1)
K('comma', ('2', '<', ','), 9.25, 1)
K('period', ('2', '>', '.'), 10.25, 1)
K('slash', ('2', '?', '/'), 11.25, 1)
K('rshift', ('SHIFT',), 12.25, 1, w=2.75, col='D')
K('capslock', ('WB', 'Caps Lock'), 0, 0, w=1.5, col='D', led=True)
K('alt', ('W', 'Alt'), 2.25, 0, w=1.5, col='D')
K('space', None, 3.75, 0, w=7.25)
K('ralt', ('W', 'Alt'), 11.0, 0, w=1.5, col='D')
K('rctrl', ('W', 'Ctrl'), 13.5, 0, w=1.5, col='D')
for i, (n, lg) in enumerate((('insert', 'Insert'), ('home', 'Home'), ('pageup', 'Page\nUp'))):
    K(n, ('W2', lg), NAV_X + i, 4, col='D')
for i, (n, lg) in enumerate((('delete', 'Delete'), ('copy', 'Copy'), ('pagedown', 'Page\nDown'))):
    K(n, ('W2', lg), NAV_X + i, 3, col='D')
K('up', ('ARROW', 'up'), NAV_X + 1, 1, col='D')
K('left', ('ARROW', 'left'), NAV_X, 0, col='D')
K('down', ('ARROW', 'down'), NAV_X + 1, 0, col='D')
K('right', ('ARROW', 'right'), NAV_X + 2, 0, col='D')
K('numlock', ('W2', 'Num\nLock'), NUM_X, 4, col='D', led=True)
K('kp_divide', ('C', '/'), NUM_X + 1, 4, col='D')
K('kp_multiply', ('C', '*'), NUM_X + 2, 4, col='D')
K('kp_hash', ('C', '#'), NUM_X + 3, 4, col='D')
for r, row in ((3, '789'), (2, '456'), (1, '123')):
    for i, ch in enumerate(row):
        K('kp_' + ch, ('C', ch), NUM_X + i, r)
K('kp_minus', ('C', '-'), NUM_X + 3, 3, col='D')
K('kp_plus', ('C', '+'), NUM_X + 3, 2, col='D')
K('kp_enter', ('WM', 'Enter'), NUM_X + 3, 0, h=2, col='D')
K('kp_0', ('C', 'Ø'), NUM_X, 0, w=2.0)
K('kp_period', ('C', '.'), NUM_X + 2, 0)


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
    """Rounded rectangle, CCW, extra points along the straight edges (same count for any size)."""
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


def rect_pts(u0, u1, v0, v1, r, seg=4):
    return rr_pts(u1 - u0, v1 - v0, r, seg, cx=(u0 + u1) / 2, cy=(v0 + v1) / 2)


def circle_pts(r, n=32, cx=0.0, cy=0.0, a0=0.0):
    return [(cx + r * math.cos(a0 + 2 * math.pi * i / n), cy + r * math.sin(a0 + 2 * math.pi * i / n)) for i in range(n)]


def prism(mb, pts, frame, h0, h1, mat, mat0=None, mat1=None, smooth=False, uv1=None):
    """Extrude a 2D outline between heights h0 and h1 of frame(u, v, h); caps get mat0 / mat1."""
    a = mb.loop([frame(u, v, h0) for u, v in pts])
    b = mb.loop([frame(u, v, h1) for u, v in pts])
    mb.bridge(a, b, mat, smooth)
    mb.face(a[::-1], mat0 or mat, False)
    mb.face(b, mat1 or mat, False, uv=uv1)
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


def boolean(ob, cutter, op='DIFFERENCE', smooth=40.0, keep=False, self_=False):
    mod = ob.modifiers.new('bool', 'BOOLEAN')
    mod.operation = op
    mod.solver = 'EXACT'
    mod.use_self = self_
    mod.object = cutter
    try:
        mod.material_mode = 'TRANSFER'
    except Exception:
        pass
    apply_mods(ob, smooth)
    if not keep:
        me = cutter.data
        bpy.data.objects.remove(cutter)
        bpy.data.meshes.remove(me)
    return ob


def lathe(mb, prof, frame, mat, seg=32, cap0=True, cap1=True, smooth=True):
    """Revolve [(a, r), ...] about the frame's axis: frame(a, r, ang) -> Vector."""
    rings = []
    for a, r in prof:
        rings.append(mb.loop([frame(a, r, 2 * math.pi * k / seg) for k in range(seg)]))
    for i in range(len(rings) - 1):
        mb.bridge(rings[i], rings[i + 1], mat, smooth)
    if cap0:
        c = mb.loop([frame(prof[0][0], 0.0, 0.0)])[0]
        mb.fan(rings[0], c, mat, False, flip=True)
    if cap1:
        c = mb.loop([frame(prof[-1][0], 0.0, 0.0)])[0]
        mb.fan(rings[-1], c, mat, False)
    return rings


def axis_frame(origin, axis):
    """Frame for lathe(): a along the axis from origin, r and ang around it."""
    o, ax = Vector(origin), Vector(axis).normalized()
    ref = Vector((0, 0, 1)) if abs(ax.z) < 0.9 else Vector((1, 0, 0))
    e1 = ax.cross(ref).normalized()
    e2 = ax.cross(e1).normalized()
    return lambda a, r, ang: o + ax * a + (e1 * math.cos(ang) + e2 * math.sin(ang)) * r


def fillet_poly(corners, radii, seg90=10):
    """Closed 2D polygon with each corner rounded by its radius (0 = sharp)."""
    out = []
    n = len(corners)
    for i in range(n):
        p0, p1, p2 = Vector(corners[i - 1]), Vector(corners[i]), Vector(corners[(i + 1) % n])
        r = radii[i]
        d1, d2 = (p0 - p1).normalized(), (p2 - p1).normalized()
        th = d1.angle(d2)
        if r <= 0 or th > math.pi - 1e-4:
            out.append(p1.copy())
            continue
        t = r / math.tan(th / 2)
        t1, t2 = p1 + d1 * t, p1 + d2 * t
        c = p1 + (d1 + d2).normalized() * (r / math.sin(th / 2))
        a1 = math.atan2(t1.y - c.y, t1.x - c.x)
        a2 = math.atan2(t2.y - c.y, t2.x - c.x)
        da = (a2 - a1 + math.pi) % (2 * math.pi) - math.pi
        m = max(2, int(math.ceil(seg90 * abs(da) / (math.pi / 2))))
        for k in range(m + 1):
            a = a1 + da * k / m
            out.append(Vector((c.x + r * math.cos(a), c.y + r * math.sin(a))))
    return out


def case_profile():
    corners = [(YF, Z_FOOT), (YB, Z_FOOT), (YB, Z_TOP), (Y_HUMP, Z_TOP), (Y_J, Z_J), (YF, Z_FRONT)]
    radii = [2.0, 2.0, R_ROLL, 11.0, 3.0, 6.0]   # hump front: a full bullnose (left-side.png)
    pts = fillet_poly(corners, radii, seg90=12)
    clean = [pts[0]]
    for p in pts[1:]:
        if (p - clean[-1]).length > 0.05:
            clean.append(p)
    if (clean[0] - clean[-1]).length < 0.05:
        clean.pop()
    return clean


# ==================================================================== materials
def lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def srgb(l):
    l = max(0.0, min(1.0, l))
    return 255.0 * (l * 12.92 if l <= 0.0031308 else 1.055 * l ** (1 / 2.4) - 0.055)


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
             emit=None, emit_strength=0.0, rough_var=0.0, color_var=0.0):
    m, nt, b = _bsdf_mat(key)
    N, L = nt.nodes.new, nt.links.new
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
        nz.inputs['Scale'].default_value = 7.0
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


def atlas_material(key, img, rough, alpha=False, spec=0.5, bump=0.0, grain=4000.0):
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
        bp.inputs['Distance'].default_value = 0.00003
        L(nz.outputs['Fac'], bp.inputs['Height'])
        L(bp.outputs['Normal'], b.inputs['Normal'])
    m.diffuse_color = (0.7, 0.7, 0.68, 1.0) if not alpha else (0.2, 0.2, 0.2, 1.0)
    return m


CASE_RGB = (198, 197, 187)


def make_materials(img):
    return {
        'case': material('Case_Plastic', CASE_RGB, rough=0.46, bump=0.18, grain=5200, bump_dist=0.00004,
                         rough_var=0.05, color_var=0.025),
        'inner': material('Inner_Black', (12, 12, 13), rough=0.9),
        'steel': material('Shield_Steel', (168, 171, 174), rough=0.38, metal=0.9, bump=0.15, grain=900,
                          bump_dist=0.00003, rough_var=0.08),
        'nickel': material('Nickel', (206, 206, 200), rough=0.22, metal=1.0, rough_var=0.05),
        'gold': material('Gold_Pins', (226, 186, 110), rough=0.25, metal=1.0),
        'insert': material('Connector_Insert', (30, 30, 32), rough=0.5),
        'drive': material('Floppy_Bezel', (34, 35, 37), rough=0.55),
        'eject': material('Eject_Green', (34, 168, 74), rough=0.35, spec=0.6),
        'rubber': material('Rubber_Feet', (22, 22, 22), rough=0.85),
        'screw': material('Screw_Steel', (92, 94, 98), rough=0.35, metal=0.9),
        'switch': material('Key_Switch', (52, 53, 55), rough=0.6),
        'pin': material('Grey_Pin', (150, 150, 146), rough=0.5),
        'white': material('Insulator_White', (232, 230, 222), rough=0.4),
        'lens': material('LED_Lens', (22, 20, 18), rough=0.08, spec=0.7, coat=0.7),
        'iec': material('IEC_Black', (18, 18, 19), rough=0.5),
        'rocker': material('Rocker_Black', (24, 24, 25), rough=0.35),
        'grommet': material('Grommet_Grey', (206, 205, 198), rough=0.7),
        'mouse': material('Mouse_Plastic', (214, 212, 200), rough=0.42, bump=0.15, grain=5200, bump_dist=0.00003,
                          rough_var=0.05, color_var=0.02),
        'cable': material('Mouse_Cable', (212, 212, 206), rough=0.55),
        'keycap': atlas_material('Keycap', img, 0.55, spec=0.4, bump=0.12),
        'label': atlas_material('Label', img, 0.45),
        'decal': atlas_material('Print', img, 0.4, alpha=True),
    }


# ==================================================================== legend / print atlas
AW, AH = 4096, 2560
PPM_KEY, PPM_LOGO, PPM_BADGE, PPM_LABEL, PPM_ICON, PPM_DSUB = 16.0, 24.0, 24.0, 18.0, 28.0, 24.0
KEY_RGB = {'L': (222, 220, 207), 'D': (118, 121, 124), 'G': (62, 184, 88)}
INK = (32, 32, 34)
LED_GREEN = (64, 196, 92)
SLATE = (100, 113, 128)        # the printed wordmark on the hump
ACORN_GREEN = (82, 192, 110)   # flat printed acorn: in top.png it reads (114, 195, 140) against the F keys'
                               # (90, 186, 116), so it sits just lighter and bluer than KEY_RGB['G']
BADGE_BG = (230, 220, 172)
BADGE_INK = (122, 120, 96)
LABEL_YELLOW = (238, 214, 96)
ICON_INK = (150, 150, 143)


class Atlas:
    def __init__(s):
        s.items, s.rect = [], {}

    def add(s, id_, w, h, draw):
        s.items.append((id_, int(math.ceil(w)), int(math.ceil(h)), draw))

    def pack(s, pad=10):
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
        cu.resolution_u = 5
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
    t = 0.11 * h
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
    w, t = 1.35 * h, 0.12 * h
    cy = b + 0.3 * h
    D.stroke([(x + w - t / 2, b + h), (x + w - t / 2, cy), (x + 0.3 * h, cy)], t, c)
    D.poly([(x, cy), (x + 0.42 * h, cy - 0.27 * h), (x + 0.42 * h, cy + 0.27 * h)], c)
    return w


def ic_tab(D, x, b, h, c):
    t = 0.11 * h
    L = 1.5 * h
    top, bot = b + 0.78 * h, b + 0.22 * h
    D.rect(x, top - 0.24 * h, x + t, top + 0.24 * h, c)
    ic_arrow_h(D, x + t + 0.06 * h, top, L - t, 0.8 * h, c)
    ic_arrow_h(D, x, bot, L - t - 0.06 * h, 0.8 * h, c, right=True)
    D.rect(x + L - t, bot - 0.24 * h, x + L, bot + 0.24 * h, c)
    return L


def ic_bksp(D, x, cy, L, h, c):
    """Archimedes backspace: arrow pointing left with a bar across its tail."""
    t = 0.12 * h
    ic_arrow_h(D, x, cy, L - t, 0.8 * h, c)
    D.rect(x + L - t, cy - 0.3 * h, x + L, cy + 0.3 * h, c)


def port_icon(D, kind, x0, y0, x1, y1, c):
    """Small embossed-style port pictograms printed above the rear connectors."""
    w, h = x1 - x0, y1 - y0
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    t = 0.07 * w
    if kind == 'printer':
        D.stroke([(x0 + .15 * w, y0 + .25 * h), (x1 - .15 * w, y0 + .25 * h), (x1 - .15 * w, y0 + .6 * h),
                  (x0 + .15 * w, y0 + .6 * h)], t, c, closed=True)
        D.stroke([(x0 + .3 * w, y0 + .6 * h), (x0 + .3 * w, y1 - .12 * h), (x1 - .3 * w, y1 - .12 * h),
                  (x1 - .3 * w, y0 + .6 * h)], t, c)
        D.rect(x0 + .3 * w, y0 + .1 * h, x1 - .3 * w, y0 + .25 * h, c)
    elif kind == 'serial':
        D.stroke([(x0 + .12 * w, y0 + .25 * h), (x1 - .12 * w, y0 + .25 * h), (x1 - .12 * w, y1 - .25 * h),
                  (x0 + .12 * w, y1 - .25 * h)], t, c, closed=True)
        D.text('RS423', cx, cy - .09 * h, .18 * h, c, fn='Arial Bold.ttf', align='CENTER', max_w=.66 * w)
    elif kind == 'joystick':
        D.rect(x0 + .2 * w, y0 + .12 * h, x1 - .2 * w, y0 + .32 * h, c)
        D.stroke([(cx, y0 + .32 * h), (cx + .08 * w, y1 - .3 * h)], t * 1.2, c)
        D.disc(cx + .1 * w, y1 - .22 * h, .12 * w, c)
        D.disc(x0 + .3 * w, y0 + .38 * h, .06 * w, c)
    elif kind == 'mouse':
        D.stroke(rr_pts(.44 * w, .62 * h, .2 * w, 6, cx=cx, cy=cy - .08 * h), t, c, closed=True)
        D.stroke([(x0 + .28 * w, cy + .08 * h), (x1 - .28 * w, cy + .08 * h)], t, c)
        D.stroke([(cx, cy + .23 * h), (cx, y1 - .05 * h)], t, c)
    elif kind == 'phones':
        D.ring(cx, cy - .05 * h, .26 * w, .26 * w + t, c, a0=math.radians(10), a1=math.radians(170))
        D.rect(x0 + .17 * w, cy - .32 * h, x0 + .3 * w, cy, c)
        D.rect(x1 - .3 * w, cy - .32 * h, x1 - .17 * w, cy, c)
    elif kind == 'monitor':
        D.stroke([(x0 + .14 * w, y0 + .3 * h), (x1 - .14 * w, y0 + .3 * h), (x1 - .14 * w, y1 - .14 * h),
                  (x0 + .14 * w, y1 - .14 * h)], t, c, closed=True)
        D.rect(cx - .06 * w, y0 + .16 * h, cx + .06 * w, y0 + .3 * h, c)
        D.rect(x0 + .3 * w, y0 + .1 * h, x1 - .3 * w, y0 + .16 * h, c)
    elif kind == 'tv':
        D.stroke([(x0 + .14 * w, y0 + .14 * h), (x1 - .14 * w, y0 + .14 * h), (x1 - .14 * w, y0 + .62 * h),
                  (x0 + .14 * w, y0 + .62 * h)], t, c, closed=True)
        D.stroke([(cx - .2 * w, y1 - .1 * h), (cx, y0 + .62 * h), (cx + .2 * w, y1 - .1 * h)], t, c)


def import_logo(D, x0, y0, x1, y1):
    """The supplied SVG, imported as filled curves and laid into the atlas cell (wordmark recoloured
    to the slate grey it is printed in on the A3010)."""
    try:
        addon_utils.enable('io_curve_svg', default_set=False)
    except Exception:
        pass
    before = set(bpy.data.objects)
    bpy.ops.import_curve.svg(filepath=LOGO_SVG)
    new = [o for o in bpy.data.objects if o not in before and o.type == 'CURVE']
    new.sort(key=lambda o: o.name)
    for o in new:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        D.coll.objects.link(o)
    D.vl.update()
    mn = Vector((1e9, 1e9))
    mx = Vector((-1e9, -1e9))
    for o in new:
        for c in o.bound_box:
            v = o.matrix_world @ Vector(c)
            mn.x, mn.y = min(mn.x, v.x), min(mn.y, v.y)
            mx.x, mx.y = max(mx.x, v.x), max(mx.y, v.y)
    sx = (x1 - x0) * D.S / (mx.x - mn.x)
    sy = (y1 - y0) * D.S / (mx.y - mn.y)
    for i, o in enumerate(new):
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = (Matrix.Translation((x0 * D.S, y0 * D.S, 0.02 + i * 2e-5)) @
                          Matrix.Diagonal((sx, sy, 1.0, 1.0)) @
                          Matrix.Translation((-mn.x, -mn.y, 0.0)) @ mw)
        cu = o.data
        cols = []
        for m in cu.materials:
            c = m.diffuse_color if m else (0, 0, 0, 1)
            rgb = tuple(srgb(v) for v in c[:3])
            # black wordmark -> slate print; every shaded green / highlight step -> one flat green
            cols.append(SLATE if sum(rgb) < 12 else ACORN_GREEN)
        cu.materials.clear()
        for rgb in (cols or [SLATE]):
            cu.materials.append(D.mat(rgb))
    return new


def build_atlas():
    A = Atlas()
    p = PPM_KEY

    def solid(col):
        return lambda D, x0, y0, x1, y1: D.rect(x0 - 4, y0 - 4, x1 + 4, y1 + 4, KEY_RGB[col], layer=0)

    for col in KEY_RGB:
        A.add('solid_' + col, 24, 24, solid(col))

    def key_draw(k, tw, td):
        leg, bg = k['leg'], KEY_RGB[k['col']]

        def draw(D, x0, y0, x1, y1):
            D.rect(x0 - 4, y0 - 4, x1 + 4, y1 + 4, bg, layer=0)
            c = INK
            padx, padt, padb = 1.15 * p, 1.05 * p, 1.25 * p
            avail = (x1 - x0) - 2 * padx
            top = y1 - padt
            if k['led']:
                D.disc(x0 + padx + 0.75 * p, top - 0.75 * p, 0.95 * p, (40, 44, 40))
                D.disc(x0 + padx + 0.75 * p, top - 0.75 * p, 0.72 * p, LED_GREEN)
                top -= 2.3 * p
            kind = leg[0]
            if kind == 'C':
                cap = 4.0 * p   # top.png: letters ~4 mm tall on a 19.05 mm pitch
                D.text(leg[1], x0 + padx, top - cap, cap, c)
            elif kind == '2':
                cap = 3.3 * p
                D.text(leg[1], x0 + padx, top - cap, cap, c)
                D.text(leg[2], x0 + padx, y0 + padb, cap, c)
            elif kind == 'F':
                cap = 2.4 * p
                D.text(leg[1], x0 + padx, top - cap, cap, c, max_w=avail)
            elif kind == 'W':
                cap = 2.3 * p
                D.text(leg[1], x0 + padx, (y0 + y1) / 2 - cap / 2, cap, c, max_w=avail)
            elif kind == 'WM':
                cap = 2.3 * p
                D.text(leg[1], x0 + padx, (y0 + y1) / 2 - cap / 2, cap, c, max_w=avail)
            elif kind == 'WB':
                cap = 2.1 * p
                D.text(leg[1], x0 + padx, y0 + padb, cap, c, max_w=avail)
            elif kind == 'W2':
                cap = 2.0 * p
                for i, line in enumerate(leg[1].split('\n')):
                    D.text(line, x0 + padx, top - cap - i * 1.6 * cap, cap, c, max_w=avail)
            elif kind == 'SHIFT':
                cap = 2.3 * p
                cy = (y0 + y1) / 2
                w = ic_shift(D, x0 + padx, cy - 1.1 * p, 2.3 * p, c)
                D.text('Shift', x0 + padx + w + 0.8 * p, cy - cap / 2, cap, c)
            elif kind == 'RET':
                cap = 2.3 * p
                cy = (y0 + y1) / 2
                w = ic_enter(D, x0 + padx, cy - 0.9 * p, 1.9 * p, c)
                D.text('Return', x0 + padx + w + 0.6 * p, cy - cap / 2, cap, c)
            elif kind == 'TAB':
                cap = 2.1 * p
                cy = (y0 + y1) / 2
                D.text('Tab', x0 + padx, cy - cap / 2, cap, c)
                ic_tab(D, x0 + padx + 5.6 * p, cy - 1.2 * p, 2.4 * p, c)
            elif kind == 'BKSP':
                cy = (y0 + y1) / 2 + 0.6 * p
                ic_bksp(D, x0 + padx + 0.6 * p, cy, 5.2 * p, 2.4 * p, c)
            elif kind == 'ARROW':
                cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 + 0.5 * p
                if leg[1] in ('up', 'down'):
                    ic_arrow_v(D, cx, cy - 1.6 * p, 3.2 * p, 2.2 * p, c, up=(leg[1] == 'up'))
                else:
                    ic_arrow_h(D, cx - 1.8 * p, cy, 3.6 * p, 2.2 * p, c, right=(leg[1] == 'right'))
        return draw

    for k in KEYS:
        if k['leg']:
            _, _, _, _, tw, td, _ = key_geom(k)
            A.add('key_' + k['name'], tw * p, td * p, key_draw(k, tw, td))

    # ---- Acorn logo (from the SVG)
    A.add('logo', LOGO_L * PPM_LOGO, LOGO_H * PPM_LOGO, lambda D, x0, y0, x1, y1: import_logo(D, x0, y0, x1, y1))

    # ---- A3010 badge panel
    def badge(D, x0, y0, x1, y1):
        q = PPM_BADGE
        D.rect(x0 - 4, y0 - 4, x1 + 4, y1 + 4, BADGE_BG, layer=0)
        D.text('A3010', x0 + 5.0 * q, y0 + 3.1 * q, 7.3 * q, BADGE_INK, fn='Times New Roman.ttf', spacing=0.98)
        for txt, yy in (('POWER', BADGE_LED_V[0]), ('DISC', BADGE_LED_V[1])):
            D.text(txt, x0 + 63.4 * q, y0 + (yy - 0.6) * q, 1.25 * q, (88, 88, 78), fn='Arial Bold Italic.ttf',
                   align='RIGHT')
            D.disc(x0 + 67.2 * q, y0 + yy * q, 1.9 * q, (150, 146, 118))
    A.add('badge', PANEL_W * PPM_BADGE, PANEL_D * PPM_BADGE, badge)

    # ---- rear stickers
    def serial(D, x0, y0, x1, y1):
        q = PPM_LABEL
        D.rect(x0 - 4, y0 - 4, x1 + 4, y1 + 4, LABEL_YELLOW, layer=0)
        D.rect(x0 + 0.6 * q, y0 + 0.6 * q, x1 - 0.6 * q, y1 - 0.6 * q, (230, 205, 84), layer=0)
        D.text('Serial No.', x0 + 2.2 * q, y1 - 5.2 * q, 2.6 * q, INK, fn='Times New Roman.ttf')
        D.text('Acorn Computers Ltd', x0 + 2.2 * q, y1 - 9.0 * q, 1.5 * q, INK)
        D.text('Made in the UK', x0 + 2.2 * q, y1 - 11.6 * q, 1.5 * q, INK)
        D.text('A3010 2MB', x0 + 2.2 * q, y0 + 1.8 * q, 2.0 * q, INK, fn='Arial Bold.ttf')
        bx, by = x0 + 30.0 * q, y0 + 5.0 * q
        widths = [1, 2, 1, 1, 3, 1, 2, 1, 1, 2, 3, 1, 1, 2, 1, 3, 1, 1, 2, 1, 2, 1, 1, 3, 1, 2, 1, 1, 2, 1,
                  3, 1, 2, 1, 1, 2, 1, 3, 1, 1, 2, 1, 1, 2, 3, 1, 1, 2, 1, 2, 1, 3, 1, 1, 2, 1]
        x = bx
        for i, wd in enumerate(widths):
            if i % 2 == 0:
                D.rect(x, by, x + wd * 0.32 * q, by + 9.5 * q, INK)
            x += wd * 0.32 * q
        D.text('1 0 0 3 3 5 1 4 0', bx, y0 + 1.6 * q, 2.0 * q, INK, max_w=x - bx)
    A.add('serial', SERIAL_LABEL[2] * PPM_LABEL, SERIAL_LABEL[3] * PPM_LABEL, serial)

    def power(D, x0, y0, x1, y1):
        q = PPM_LABEL
        D.rect(x0 - 4, y0 - 4, x1 + 4, y1 + 4, LABEL_YELLOW, layer=0)
        D.text('220-240V ~', x0 + 2.0 * q, y1 - 4.4 * q, 3.0 * q, INK, fn='Times New Roman Bold.ttf')
        D.text('50 Hz', x0 + 2.0 * q, y0 + 1.6 * q, 3.0 * q, INK, fn='Times New Roman Bold.ttf')
        D.text('0.5 A', x1 - 2.0 * q, y0 + 1.6 * q, 3.0 * q, INK, fn='Times New Roman Bold.ttf', align='RIGHT')
    A.add('power', POWER_LABEL[2] * PPM_LABEL, POWER_LABEL[3] * PPM_LABEL, power)

    for kind in sorted(set(k for k, _ in ICONS)):
        A.add('icon_' + kind, 6.0 * PPM_ICON, 6.0 * PPM_ICON,
              (lambda kk: lambda D, x0, y0, x1, y1: port_icon(D, kk, x0, y0, x1, y1, ICON_INK))(kind))

    # ---- connector inserts (pin faces), drawn to the D shapes' bounding boxes
    def dsub_face(kind):
        def draw(D, x0, y0, x1, y1):
            q = PPM_DSUB
            D.rect(x0 - 3, y0 - 3, x1 + 3, y1 + 3, (34, 34, 36), layer=0)
            if kind == 'db25f':
                rows, pitch = (13, 12), 2.77
            elif kind == 'db9m':
                rows, pitch = (5, 4), 2.77
            else:
                rows, pitch = (5, 5, 5), 2.29
            cx = (x0 + x1) / 2
            n = len(rows)
            for ri, cnt in enumerate(rows):
                yy = (y0 + y1) / 2 + ((n - 1) / 2 - ri) * (2.84 if n == 2 else 1.98) * q
                for i in range(cnt):
                    xx = cx + (i - (cnt - 1) / 2) * pitch * q
                    if kind == 'db9m':
                        D.disc(xx, yy, 0.55 * q, (214, 178, 100))
                    else:
                        D.disc(xx, yy, 0.62 * q, (6, 6, 6))
        return draw

    for kind, (w, h) in (('db25f', (37.6, 7.0)), ('db9m', (15.6, 7.0)), ('de15f', (15.6, 7.0))):
        A.add('ins_' + kind, w * PPM_DSUB, h * PPM_DSUB, dsub_face(kind))

    def minidin(D, x0, y0, x1, y1):
        q = PPM_DSUB
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        D.rect(x0 - 3, y0 - 3, x1 + 3, y1 + 3, (190, 190, 186), layer=0)
        D.disc(cx, cy, 4.05 * q, (30, 30, 32))
        for a in (30, 90, 150, 210, 270, 330, 0, 180):
            r = 2.6 * q if a not in (0, 180) else 1.3 * q
            D.disc(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)), 0.45 * q, (8, 8, 8))
        D.disc(cx, cy, 0.45 * q, (8, 8, 8))
        D.rect(cx - 0.9 * q, cy - 4.1 * q, cx + 0.9 * q, cy - 3.0 * q, (190, 190, 186))
    A.add('ins_minidin', 9.0 * PPM_DSUB, 9.0 * PPM_DSUB, minidin)

    free = A.pack()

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
    co.location = (1.0, AH / AW, 5.0)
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
    for c in list(bpy.data.collections):
        if not c.all_objects and not c.children and c.name.endswith('.svg'):
            bpy.data.collections.remove(c)
    old = bpy.data.images.get(os.path.basename(ATLAS_PATH))
    if old:
        bpy.data.images.remove(old)
    img = bpy.data.images.load(ATLAS_PATH)
    img.name = os.path.basename(ATLAS_PATH)
    return A, img, free


BADGE_LED_V = (10.4, 4.0)   # LED centres up from the panel's bottom edge (POWER, DISC)


# ==================================================================== case
def smooth01(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def profile_top(prof, y):
    """Height of the profile's upper surface at y (max over the outline's crossings)."""
    best = -1e9
    n = len(prof)
    for i in range(n):
        p, q = prof[i], prof[(i + 1) % n]
        if abs(p.x - q.x) < 1e-9:
            if abs(p.x - y) < 1e-6:
                best = max(best, p.y, q.y)
        elif min(p.x, q.x) - 1e-9 <= y <= max(p.x, q.x) + 1e-9:
            best = max(best, p.y + (q.y - p.y) * (y - p.x) / (q.x - p.x))
    return best


def roll_params(y):
    """(plan width, drop) of the roll-over at the case ends: broad on the hump, tight on the deck."""
    f = smooth01((y - Y_J) / (Y_HUMP + 8.0 - Y_J))
    return (END_ROLL_DECK[0] + f * (END_ROLL_HUMP[0] - END_ROLL_DECK[0]),
            END_ROLL_DECK[1] + f * (END_ROLL_HUMP[1] - END_ROLL_DECK[1]))


def end_drop(d, y):
    """How far the top surface is lowered at distance d (mm) in from an end face: an elliptic quarter
    that turns vertical exactly at the end face."""
    a, A = roll_params(y)
    if d >= a:
        return 0.0
    u = (a - d) / a
    return A * (1.0 - math.sqrt(max(0.0, 1.0 - u * u)))


def build_case_solid(M, coll, parent):
    """The profile lofted across the width.  Near each end the upper surface rolls over (photos: a
    ~20 mm wide, ~5.5 mm drop roll on the hump, much tighter along the deck), blended down the
    vertical faces over END_BAND; a small bevel then softens the remaining end-face edges."""
    prof = case_profile()
    tops = [profile_top(prof, p.x) for p in prof]
    wts = [smooth01((p.y - (t - END_BAND)) / END_BAND) for p, t in zip(prof, tops)]
    ds = sorted(END_SLICES)
    xs = [-HW + d for d in ds] + [HW - d for d in reversed(ds)]
    mb = MB()
    rings = []
    for x in xs:
        d = HW - abs(x)
        rings.append(mb.loop([(x, p.x, p.y - end_drop(d, p.x) * w) for p, w in zip(prof, wts)]))
    n = len(prof)
    for a, b in zip(rings[:-1], rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            mb.face([a[i], a[j], b[j], b[i]], M['case'], True)
    mb.face(rings[0][::-1], M['case'], False)
    mb.face(rings[-1], M['case'], False)
    ob = mb.build(PFX + 'Case', coll, parent, smooth=0)
    me = ob.data
    att = me.attributes.get('bevel_weight_edge') or me.attributes.new('bevel_weight_edge', 'FLOAT', 'EDGE')
    vs = me.vertices
    for e in me.edges:
        v0, v1 = vs[e.vertices[0]].co, vs[e.vertices[1]].co
        if abs(abs(v0.x) - HW * MM) < 1e-6 and abs(abs(v1.x) - HW * MM) < 1e-6:
            z = 0.5 * (v0.z + v1.z) / MM
            att.data[e.index].value = 0.6 + 0.4 * min(1.0, max(0.0, (z - 6.0) / 10.0))
    bv = ob.modifiers.new('Bevel', 'BEVEL')
    bv.width = BEVEL * MM
    bv.segments = 3
    bv.limit_method = 'WEIGHT'
    bv.use_clamp_overlap = True
    bv.profile = 0.5
    apply_mods(ob, smooth=35)
    return ob


def roll_pt(phi, r):
    return Vector((0.0, ROLL_C[0] + r * math.cos(phi), ROLL_C[1] + r * math.sin(phi)))


def cutter_features(M):
    """Everything cut into the case that doesn't overlap: key wells, hump grooves, rear-roll vents,
    side vents, floppy recess, eject recess, the left-side boss, rear port windows, the lid pocket."""
    mb = MB()
    case, inner, steel = M['case'], M['inner'], M['steel']
    # key wells (floor = case plastic)
    for s0, s1 in (MAIN_WELL, F_WELL):
        pts = rect_pts(-WELL_X, WELL_X, s0, s1, 2.0)
        prism(mb, pts, lambda u, v, h: dk(u, v, h), -WELL, 6.0, case)
    # narrow round-bottomed channels between the hump panels: from the foot of the front bullnose,
    # over the top and down the rear roll to just above the parting line
    prof = case_profile()
    i0 = next(i for i, p in enumerate(prof) if p.x > YB - R_ROLL and p.y >= Z_PART + 0.6)
    path = []
    for p in prof[i0:]:
        if p.x < Y_HUMP + 8 and p.y < Z_J + 2.0:
            break
        path.append(p)
    # densify the long straight run along the top so the channel follows the surface closely
    dense = [path[0]]
    for p in path[1:]:
        a = dense[-1].copy()
        seg = p - a
        k = max(1, int(seg.length / 6.0))
        for i in range(1, k + 1):
            dense.append(a + seg * (i / k))
    path = dense
    nrm = []
    for i in range(len(path)):
        t = path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]
        t.normalize()
        nrm.append(Vector((t.y, -t.x)))      # outward for a CCW outline
    sec = [(-1.3, 2.5), (-1.3, 0.0), (-1.15, -0.42), (-0.75, -0.75), (0.0, -0.9), (0.75, -0.75),
           (1.15, -0.42), (1.3, 0.0), (1.3, 2.5)]
    for gx in GROOVES:
        rings = []
        for p, nn in zip(path, nrm):
            rings.append(mb.loop([(gx + dx, p.x + nn.x * o, p.y + nn.y * o) for dx, o in sec]))
        for i in range(len(rings) - 1):
            mb.bridge(rings[i], rings[i + 1], case, True)
        mb.face(rings[0][::-1], case, False)
        mb.face(rings[-1], case, False)
    # vent slots on the rear roll: swept with rounded ends, black floor
    r_out, r_in = R_ROLL + 2.5, R_ROLL - 3.5
    ph0, ph1 = math.radians(12), math.radians(80)
    a0, a1 = R_ROLL * ph0, R_ROLL * ph1
    rr = VENT_W / 2
    nseg = 16
    for gc in VENT_GROUPS:
        for k in range(VENT_N):
            xc = gc + (k - (VENT_N - 1) / 2) * VENT_PITCH
            s0 = a0
            if abs(xc - GROM_X) < GROM_R + rr + 0.8:     # clear the power-lead grommet below
                s0 = R_ROLL * math.asin(min(1.0, (GROM_R + 0.8) / R_ROLL))
            rings = []
            for i in range(nseg + 1):
                a = s0 + (a1 - s0) * i / nseg
                d = min(a - s0, a1 - a)
                w = rr if d >= rr else math.sqrt(max(0.0, rr * rr - (rr - d) ** 2))
                w = max(w, 0.12)
                phi = a / R_ROLL
                rings.append(mb.loop([roll_pt(phi, r_out) + Vector((xc - w, 0, 0)),
                                      roll_pt(phi, r_out) + Vector((xc + w, 0, 0)),
                                      roll_pt(phi, r_in) + Vector((xc + w, 0, 0)),
                                      roll_pt(phi, r_in) + Vector((xc - w, 0, 0))]))
            for i in range(nseg):
                ra, rb = rings[i], rings[i + 1]
                for e, mat in ((0, case), (1, case), (2, inner), (3, case)):
                    f = (e + 1) % 4
                    mb.face([ra[e], ra[f], rb[f], rb[e]], mat, False)
            mb.face(rings[0][::-1], case, False)
            mb.face(rings[-1], case, False)
    # side vents: 14 on the right, 13 on the left (lower rear, below the hump)
    for frame, n, y0, y1 in ((frame_r, 14, 27.0, 112.5), (frame_l, 13, 32.0, 112.5)):
        for i in range(n):
            u = y0 + (y1 - y0) * i / (n - 1)
            pts = rr_pts(3.2, 26.0, 1.58, seg=6, cx=u, cy=5.2 + 13.0)
            prism(mb, pts, frame, -2.0, 7.0, case, mat1=inner)
    # floppy: shallow stadium recess around the slot, eject-button recess
    prism(mb, rr_pts(100.0, 12.5, 6.2, seg=8, cx=72.0, cy=57.0), frame_r, -2.0, 1.2, case)
    prism(mb, rect_pts(88.9, 112.5, 37.0, 48.0, 3.2), frame_r, -2.0, 3.0, inner)
    # left side: round boss recess
    prism(mb, circle_pts(10.0, 48, -15.0, 16.0), frame_l, -2.0, 0.8, case)
    # rear: connector windows (steel shield floor), round recesses, IEC window, lid pocket
    for x0, x1 in WINDOWS:
        prism(mb, rect_pts(x0, x1, WIN_Z[0], WIN_Z[1], 1.2), frame_b, -2.0, WIN_DEPTH, case, mat1=steel)
    for name, (x, z, r, dep) in ROUND_PORTS.items():
        prism(mb, circle_pts(r, 40, x, z), frame_b, -2.0, dep, case, mat1=steel if name == 'minidin' else case)
    prism(mb, rect_pts(IEC[0], IEC[1], IEC[2], IEC[3], 1.0), frame_b, -2.0, 1.5, case, mat1=inner)
    prism(mb, rect_pts(LID[0], LID[1], LID[2], LID[3], 1.5), frame_b, -2.0, 1.2, case, mat1=inner)
    return mb


def build_case(M, coll, parent):
    case = build_case_solid(M, coll, parent)
    cut = cutter_features(M).build(PFX + 'cut_a', coll, None, smooth=0)
    boolean(case, cut, smooth=35)
    # floppy drive bezel window (dark grey), then the disc slot through it, the left boss hole
    mb = MB()
    prism(mb, rect_pts(56.3, 83.4, 50.5, 63.5, 1.0), frame_r, -2.0, 2.5, M['drive'])
    boolean(case, mb.build(PFX + 'cut_b', coll, None, smooth=0), smooth=35)
    mb = MB()
    prism(mb, rr_pts(97.0, 5.6, 2.79, seg=8, cx=71.5, cy=57.0), frame_r, -2.0, 14.0, M['drive'], mat1=M['inner'])
    prism(mb, circle_pts(3.25, 32, -15.0, 16.0), frame_l, -2.0, 6.0, M['inner'])
    # power-lead hole straddling the rear parting seam (its own pass: it meets the end of a groove)
    prism(mb, circle_pts(GROM_R, 40, GROM_X, Z_PART), frame_b, -2.0, 7.0, M['inner'])
    boolean(case, mb.build(PFX + 'cut_c', coll, None, smooth=0), smooth=35)
    # split along the parting line into the top and bottom shells (dark faces in the gap)
    top = case.copy()
    top.data = case.data.copy()
    coll.objects.link(top)
    top.name = PFX + 'Top_Shell'
    top.data.name = PFX + 'Top_Shell'
    case.name = PFX + 'Bottom_Shell'
    case.data.name = PFX + 'Bottom_Shell'
    for ob, off, op in ((top, PART_GAP / 2, 'INTERSECT'), (case, -PART_GAP / 2, 'DIFFERENCE')):
        mb = MB()
        y_k = YF + (Z_PART + PART_DROP - Z_FRONT) / TT     # where the sloping line meets the level one
        poly = [(-200.0, part_z(-200.0) + off), (y_k, Z_PART + off), (200.0, Z_PART + off),
                (200.0, 200.0), (-200.0, 200.0)]
        prism(mb, poly, lambda u, v, h: Vector((h, u, v)), -300.0, 300.0, M['inner'])
        boolean(ob, mb.build(PFX + 'cut_part', coll, None, smooth=0), op=op, smooth=35)
    return top, case


def build_lid(M, coll, parent):
    mb = MB()
    pts = rect_pts(LID[0] + 0.45, LID[1] - 0.45, LID[2] + 0.45, LID[3] - 0.45, 1.1)
    prism(mb, pts, frame_b, 1.2, -0.05, M['case'])
    ob = mb.build(PFX + 'Expansion_Lid', coll, parent, smooth=0)
    bv = ob.modifiers.new('Bevel', 'BEVEL')
    bv.width = 0.4 * MM
    bv.segments = 2
    bv.limit_method = 'ANGLE'
    apply_mods(ob, 35)
    return ob


def build_eject(M, coll, parent):
    mb = MB()
    pts = rect_pts(89.4, 112.0, 37.5, 47.5, 3.0, seg=5)
    a = mb.loop([frame_r(u, v, 2.5) for u, v in pts])
    b = mb.loop([frame_r(u, v, -0.4) for u, v in pts])
    inner = [((u - 100.7) * 0.93 + 100.7, (v - 42.5) * 0.86 + 42.5) for u, v in pts]
    c = mb.loop([frame_r(u, v, -1.0) for u, v in inner])
    mb.bridge(a, b, M['eject'], False)
    mb.bridge(b, c, M['eject'], True)
    mb.face(a[::-1], M['eject'], False)
    mb.face(c, M['eject'], False)
    return mb.build(PFX + 'Floppy_Eject', coll, parent, smooth=40)


def build_left_pin(M, coll, parent):
    mb = MB()
    lathe(mb, [(4.0, 1.6), (1.6, 1.6), (1.4, 1.2)], axis_frame((-HW, -15.0, 16.0), (1, 0, 0)),
          M['pin'], seg=24, cap0=True, cap1=True)
    return mb.build(PFX + 'Side_Pin', coll, parent, smooth=40)


def build_feet(M, coll, parent):
    mb = MB()
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = (sx * (HW - 28.0), sy * (YB - 24.0))
            lathe(mb, [(0.0, 6.0), (1.8, 6.0), (2.5, 5.2)],
                  axis_frame((c[0], c[1], Z_FOOT), (0, 0, -1)), M['rubber'], seg=28, cap0=True, cap1=True)
    return mb.build(PFX + 'Feet', coll, parent, smooth=40)


# ==================================================================== rear connectors
def dsub_trap(top, h, inset=0.0):
    """D outline (wide side up), CCW in (u, v), centred, 10 deg sides, rounded corners."""
    t = top - 2 * inset
    hh = h - 2 * inset
    bot = t - 2 * hh * math.tan(math.radians(10))
    corners = [(-bot / 2, -hh / 2), (bot / 2, -hh / 2), (t / 2, hh / 2), (-t / 2, hh / 2)]
    rad = [1.0, 1.0, 1.6, 1.6]
    return [(p.x, p.y) for p in fillet_poly(corners, [max(0.2, r - inset) for r in rad], seg90=5)]


def build_connectors(M, A, coll, parent):
    mb = MB()
    floor = WIN_DEPTH
    for name, xc, shell, ins in DSUBS:
        S = SHELL[shell]
        fl = rect_pts(xc - S['flange'] / 2, xc + S['flange'] / 2, Z_PORT - 6.27, Z_PORT + 6.27, 0.6)
        prism(mb, fl, frame_b, floor + 0.01, floor - 0.8, M['nickel'])
        # D shell: outer wall, lip, inner wall down to the insert
        outer = dsub_trap(S['top'], 7.9)
        inner = dsub_trap(S['top'], 7.9, inset=0.5)
        z0, z1, zi = floor - 0.8, floor - 6.0, floor - 2.6
        oa = mb.loop([frame_b(xc + u, Z_PORT + v, z0) for u, v in outer])
        ob_ = mb.loop([frame_b(xc + u, Z_PORT + v, z1) for u, v in outer])
        ia = mb.loop([frame_b(xc + u, Z_PORT + v, z1) for u, v in inner])
        ib = mb.loop([frame_b(xc + u, Z_PORT + v, zi) for u, v in inner])
        mb.bridge(oa, ob_, M['nickel'], True)
        mb.bridge(ob_, ia, M['nickel'], True)
        mb.bridge(ia, ib, M['nickel'], True)
        us = [u for u, v in inner]
        vs = [v for u, v in inner]
        u0, u1, v0, v1 = min(us), max(us), min(vs), max(vs)
        cell = 'ins_' + ins
        uvs = [A.uv(cell, 1.0 - (u - u0) / (u1 - u0), (v - v0) / (v1 - v0)) for u, v in inner]
        mb.face(ib[::-1], M['label'], False, uv=uvs[::-1])
        # hex standoffs either side
        for sx in (-1, 1):
            hx = xc + sx * S['screws'] / 2
            hexp = circle_pts(2.75, 6, hx, Z_PORT, a0=math.radians(30))
            prism(mb, hexp, frame_b, z0, floor - 5.4, M['nickel'], mat1=M['nickel'])
            prism(mb, circle_pts(1.3, 12, hx, Z_PORT), frame_b, floor - 5.35, floor - 5.43, M['inner'])
    # mini-DIN (mouse): steel shell and the pin face
    x, z, r, dep = ROUND_PORTS['minidin']
    lathe(mb, [(0.0, 4.8), (3.6, 4.8), (3.6, 4.3), (1.2, 4.3)], axis_frame((x, YB - dep, z), (0, 1, 0)),
          M['nickel'], seg=36, cap0=False, cap1=False)
    ring = circle_pts(4.3, 36, x, z)
    uvs = [A.uv('ins_minidin', 0.5 - (u - x) / 9.0, 0.5 + (v - z) / 9.0) for u, v in ring]
    pts = mb.loop([frame_b(u, v, dep - 1.2) for u, v in ring])
    mb.face(pts[::-1], M['label'], False, uv=uvs[::-1])
    # headphone jack: nickel nut + black bush
    x, z, r, dep = ROUND_PORTS['jack']
    lathe(mb, [(0.0, 3.9), (1.8, 3.9), (2.2, 3.4), (2.2, 2.6), (1.6, 1.8), (-2.0, 1.8)],
          axis_frame((x, YB - dep, z), (0, 1, 0)), M['nickel'], seg=32, cap0=False, cap1=True)
    # RF modulator phono socket: nickel barrel, white insulator, centre pin
    x, z, r, dep = ROUND_PORTS['rf']
    lathe(mb, [(0.0, 4.6), (1.0, 4.6), (1.0, 4.15), (5.0, 4.15), (5.0, 3.5), (1.4, 3.5)],
          axis_frame((x, YB - dep, z), (0, 1, 0)), M['nickel'], seg=36, cap0=False, cap1=False)
    lathe(mb, [(1.4, 3.5), (2.6, 3.5), (2.6, 0.6)], axis_frame((x, YB - dep, z), (0, 1, 0)), M['white'],
          seg=32, cap0=False, cap1=False)
    lathe(mb, [(2.6, 0.6), (4.2, 0.6), (4.4, 0.0)], axis_frame((x, YB - dep, z), (0, 1, 0)), M['nickel'],
          seg=16, cap0=False, cap1=False)
    ob = mb.build(PFX + 'Rear_Connectors', coll, parent, smooth=40)
    # power switch: black bezel in the rear window, with a separate rocker the app swings side to side
    mb = MB()
    x0, x1, z0, z1 = IEC
    xc, zc = (x0 + x1) / 2, (z0 + z1) / 2
    prism(mb, rect_pts(x0 + 0.3, x1 - 0.3, z0 + 0.3, z1 - 0.3, 0.8), frame_b, 4.5, -0.6, M['iec'])
    bezel = mb.build(PFX + 'Power_Switch_Bezel', coll, parent, smooth=0)
    mb = MB()
    prism(mb, rect_pts(x0 + 2.0, x1 - 2.0, z0 + 2.0, z1 - 2.0, 0.6), frame_b, 4.0, -2.0, M['iec'], mat0=M['inner'])
    boolean(bezel, mb.build(PFX + 'cut_switch', coll, None, smooth=0), smooth=35)
    # rocker: (across, depth) outline extruded vertically; the face is a shallow V so the pressed end
    # sits in the bezel and the other stands proud. Origin on the pivot, vertical axis (local Z).
    mb = MB()
    hz = (z1 - z0) / 2 - 2.0 - 0.45
    out = [(-6.5, 2.5), (6.5, 2.5), (8.4, 0.0), (8.2, -1.4), (0.0, -0.5), (-8.2, -1.4), (-8.4, 0.0)]
    prism(mb, out, lambda u, h, v: Vector((xc + u, YB - h, zc + v)), -hz, hz, M['rocker'])
    pivot = (xc, YB - ROCKER_PIVOT, zc)
    rocker = mb.build(PFX + 'Power_Switch_Rocker', coll, parent, origin=pivot, smooth=0)
    bv = rocker.modifiers.new('Bevel', 'BEVEL')
    bv.width = 0.35 * MM
    bv.segments = 2
    bv.limit_method = 'ANGLE'
    apply_mods(rocker, 35)
    # I / O marks printed on the two halves of the face, joined into the rocker so they swing with it.
    # Rotating to on_deg (+) presses the -x half in, so 'I' is on that half and 'O' on the other.
    mb = MB()
    face_h = lambda u: -0.5 - 0.9 * min(abs(u), 8.2) / 8.2       # the V face's depth at u
    mk = lambda u, v, t: Vector((xc + u, YB - face_h(u) + t, zc + v))
    prism(mb, rect_pts(-4.3 - 0.4, -4.3 + 0.4, -2.2, 2.2, 0.15, seg=2), mk, -0.05, 0.06, M['white'])
    n = 40
    ring_o = [(4.3 + 2.0 * math.cos(2 * math.pi * k / n), 2.0 * math.sin(2 * math.pi * k / n)) for k in range(n)]
    ring_i = [(4.3 + 1.35 * math.cos(2 * math.pi * k / n), 1.35 * math.sin(2 * math.pi * k / n)) for k in range(n)]
    ob_, ot = mb.loop([mk(u, v, -0.05) for u, v in ring_o]), mb.loop([mk(u, v, 0.06) for u, v in ring_o])
    ib, it = mb.loop([mk(u, v, -0.05) for u, v in ring_i]), mb.loop([mk(u, v, 0.06) for u, v in ring_i])
    mb.bridge(ob_, ot, M['white'], False)
    mb.bridge(ot, it, M['white'], False)
    mb.bridge(it, ib, M['white'], False)
    mb.bridge(ib, ob_, M['white'], False)
    marks = mb.build(PFX + 'rocker_marks', coll, parent, origin=pivot, smooth=0)
    with bpy.context.temp_override(active_object=rocker, selected_editable_objects=[rocker, marks],
                                   object=rocker):
        bpy.ops.object.join()
    rocker.rotation_euler = (0.0, 0.0, math.radians(-ROCKER_TILT))
    rocker['off_deg'] = -ROCKER_TILT
    rocker['on_deg'] = ROCKER_TILT
    rocker['axis'] = 'local Z (glTF: node Y)'
    # mains-lead grommet in the seam hole (one piece, not split with the shells)
    mb = MB()
    prof = [(-6.0, CORD_R), (0.5, CORD_R), (1.0, CORD_R + 0.5), (1.15, CORD_R + 1.2), (0.9, GROM_R),
            (0.25, GROM_R + 0.3), (0.0, GROM_R + 0.3), (-0.05, GROM_R - 0.15), (-6.0, GROM_R - 0.15)]
    lathe(mb, prof, axis_frame((GROM_X, YB, Z_PART), (0, 1, 0)), M['grommet'], seg=40, cap0=True, cap1=False)
    grommet = mb.build(PFX + 'Power_Grommet', coll, parent, smooth=40)
    return ob, bezel, rocker, grommet


# ------------------------------------------------------------------ mouse (mm)
# Acorn's third mouse (Logitech M-PG15, Acorn part 0914,000), shipped with the A30x0 / A4000: about
# 98 x 57 x 31 mm (Computer History Museum 102743328: 3 7/8 x 2 1/4 x 1 1/4 in). Three equal buttons
# across the front (Select, Menu, Adjust, left to right), the cord out of the front centre. It sits on
# the desk to the right of the case, buttons towards the machine (+y); the app slides A3010_Mouse about.
MOUSE_POS = (300.0, -40.0)
ML, MW, MH = 98.0, 57.0, 31.0
M_RC, M_SR, M_CROWN = 10.0, 6.0, 3.0      # plan corner radius, shoulder radius, crown across the top
M_PEAK = 8.0                              # y of the highest point (just behind the buttons)
M_END = (17.0, 20.0)                      # top line height at the rear and front ends
M_SEAM = ML / 2 - 26.0                    # buttons' rear edge
M_BTN_Z = 14.0                            # buttons sit on a ledge at this height
M_GAP = 0.4                               # half the seam width
M_CORD_R = 2.0


def mouse_top(x, y):
    end = M_END[1] if y > M_PEAK else M_END[0]
    span = ML / 2 - M_PEAK if y > M_PEAK else ML / 2 + M_PEAK
    t = min(1.0, abs(y - M_PEAK) / span)
    return MH - (MH - end) * t * t - M_CROWN * (x / (MW / 2)) ** 2


def build_mouse(M, coll, parent):
    mouse = bpy.data.objects.new(PFX + 'Mouse', None)
    coll.objects.link(mouse)
    mouse.parent = parent
    mouse.location = (MOUSE_POS[0] * MM, MOUSE_POS[1] * MM, 0.0)
    mouse.empty_display_size = 0.03
    mat = M['mouse']
    ring = lambda d: rr_pts(MW - 2 * d, ML - 2 * d, max(0.5, M_RC - d), seg=8, nx=12, ns=24)
    mb = MB()
    rings = [mb.loop([(x, y, 0.0) for x, y in ring(0.8)]),
             mb.loop([(x, y, 0.8) for x, y in ring(0.0)])]
    rings.append(mb.loop([(x, y, mouse_top(x, y) - M_SR) for x, y in ring(0.0)]))
    for k in range(1, 7):                  # rounded shoulder
        t = math.radians(90.0 * k / 6)
        d = M_SR * (1 - math.cos(t))
        rings.append(mb.loop([(x, y, mouse_top(x, y) - M_SR + M_SR * math.sin(t)) for x, y in ring(d)]))
    base = ring(M_SR)
    for s in (0.85, 0.7, 0.55, 0.4, 0.27, 0.15, 0.06):   # the top, in rings shrinking to the centre
        rings.append(mb.loop([(x * s, y * s, mouse_top(x * s, y * s)) for x, y in base]))
    for a, b in zip(rings, rings[1:]):
        mb.bridge(a, b, mat, True)
    mb.face(rings[0][::-1], M['inner'], False)
    mb.fan(rings[-1], mb.loop([(0.0, 0.0, mouse_top(0.0, 0.0))])[0], mat, True)
    body = mb.build(PFX + 'Mouse_Body', coll, mouse, smooth=60)
    box = lambda x0, x1, y0, y1, z0, z1: (rect_pts(x0, x1, y0, y1, 0.02, seg=1), z0, z1)

    def cutter(name, spec):
        pts, z0, z1 = spec
        cb = MB()
        prism(cb, pts, lambda u, v, h: Vector((u, v, h)), z0, z1, M['inner'])
        return cb.build(PFX + name, coll, mouse, smooth=0)
    # three buttons cut from a copy of the shell, then their space (and the seams) cut from the body
    xs = [-MW, -MW / 6, MW / 6, MW]
    buttons = []
    for i, nm in enumerate(('Select', 'Menu', 'Adjust')):
        b = body.copy()
        b.data = body.data.copy()
        b.name = b.data.name = PFX + 'Mouse_Button_' + nm
        coll.objects.link(b)
        boolean(b, cutter('cut_btn', box(xs[i] + (M_GAP if i else 0), xs[i + 1] - (M_GAP if i < 2 else 0),
                                         M_SEAM + M_GAP, ML, M_BTN_Z, MH + 5)), op='INTERSECT', smooth=60)
        b['vm_button'] = nm
        buttons.append(b)
    boolean(body, cutter('cut_btns', box(-MW, MW, M_SEAM - M_GAP, ML, M_BTN_Z, MH + 5)), smooth=60)
    # the seam above the base plate, all round
    cb = MB()
    lo = [cb.loop([(x, y, z) for x, y in rr_pts(MW + 2, ML + 2, M_RC + 1, seg=8, nx=12, ns=24)]) for z in (3.6, 4.2)]
    li = [cb.loop([(x, y, z) for x, y in ring(0.6)]) for z in (3.6, 4.2)]
    cb.bridge(lo[0], lo[1], M['inner'], False)
    cb.bridge(lo[1], li[1], M['inner'], False)
    cb.bridge(li[1], li[0], M['inner'], False)
    cb.bridge(li[0], lo[0], M['inner'], False)
    boolean(body, cb.build(PFX + 'cut_seam', coll, mouse, smooth=0), smooth=60)
    # strain-relief boot at the front centre: the app's dynamic cord takes its colour and leaves its tip
    mb = MB()
    lathe(mb, [(-2.0, 3.6), (3.0, 3.6), (4.0, 3.2), (6.5, 2.9), (9.0, M_CORD_R + 0.3)],
          axis_frame((0.0, ML / 2, 8.0), (0, 1, 0)), M['cable'], seg=24, cap0=False, cap1=True)
    boot = mb.build(PFX + 'Mouse_Cable_Boot', coll, mouse, smooth=40)
    return mouse, body, buttons, boot


def build_mouse_plug(M, coll, parent):
    """The mouse's mini-DIN plug, pushed into the socket on the back (a static object of its own: the
    app's dynamic cord ends at the tip of its strain relief)."""
    x, z, r, dep = ROUND_PORTS['minidin']
    fr = axis_frame((x, YB, z), (0, 1, 0))
    mb = MB()
    lathe(mb, [(-3.4, 3.9), (0.4, 3.9), (0.4, 4.6), (1.2, 4.6)], fr, M['nickel'], seg=32, cap0=True, cap1=False)
    lathe(mb, [(1.2, 4.6), (1.2, 5.6), (1.8, 6.0), (11.0, 6.0), (12.0, 5.4), (13.0, 3.4), (18.0, 2.7)],
          fr, M['grommet'], seg=32, cap0=False, cap1=True)
    return mb.build(PFX + 'Mouse_Plug', coll, parent, smooth=40)


def build_screws(M, coll, parent):
    mb = MB()
    for x, z in SCREWS:
        lathe(mb, [(0.0, 2.7), (0.6, 2.7), (1.0, 2.2), (1.25, 1.2), (1.3, 0.4)],
              axis_frame((x, YB, z), (0, 1, 0)), M['screw'], seg=24, cap0=False, cap1=True)
        for ang in (0.0, 90.0):
            ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
            pts = [(x + ca * u - sa * v, z + sa * u + ca * v) for u, v in rr_pts(2.6, 0.55, 0.1, seg=1)]
            prism(mb, pts, frame_b, -1.0, -1.32, M['inner'])
    return mb.build(PFX + 'Rear_Screws', coll, parent, smooth=40)


def decal_quad(mb, A, cell, corners, mat):
    """corners: model-space points for cell (0,0), (1,0), (1,1), (0,1)."""
    idx = mb.loop(corners)
    mb.face(idx, mat, False, uv=[A.uv(cell, 0, 0), A.uv(cell, 1, 0), A.uv(cell, 1, 1), A.uv(cell, 0, 1)])


def build_prints(M, A, coll, parent):
    mb = MB()
    # Acorn logo on the left hump panel, reading front to back, letter tops towards -x
    xc, yc = LOGO_C
    z = Z_TOP + 0.04
    hl, hh = LOGO_L / 2, LOGO_H / 2
    decal_quad(mb, A, 'logo', [(xc + hh, yc - hl, z), (xc + hh, yc + hl, z), (xc - hh, yc + hl, z),
                               (xc - hh, yc - hl, z)], M['decal'])
    # rear port pictograms (seen from behind: +x on the viewer's left)
    y = YB + 0.04
    for kind, x in ICONS:
        decal_quad(mb, A, 'icon_' + kind, [(x + 3.0, y, 26.6), (x - 3.0, y, 26.6), (x - 3.0, y, 32.6),
                                           (x + 3.0, y, 32.6)], M['decal'])
    ob = mb.build(PFX + 'Prints', coll, parent, smooth=0, recalc=False)
    # stickers: thin slabs
    mb = MB()
    for cell, (xc, zc, w, h) in (('serial', SERIAL_LABEL), ('power', POWER_LABEL)):
        pts = rect_pts(xc - w / 2, xc + w / 2, zc - h / 2, zc + h / 2, 0.8, seg=3)
        a = mb.loop([frame_b(u, v, 0.02) for u, v in pts])
        b = mb.loop([frame_b(u, v, -0.12) for u, v in pts])
        mb.bridge(a, b, M['label'], False, uv=A.uv(cell, 0.02, 0.5))
        uvs = [A.uv(cell, 1.0 - (u - (xc - w / 2)) / w, (v - (zc - h / 2)) / h) for u, v in pts]
        mb.face(b, M['label'], False, uv=uvs)
        mb.face(a[::-1], M['label'], False, uv=[A.uv(cell, 0.02, 0.5)] * len(a))
    lab = mb.build(PFX + 'Rear_Labels', coll, parent, smooth=0)
    return ob, lab


# ==================================================================== keyboard
def build_keycap(M, A, coll, parent, k):
    xc, sc, bw, bd, tw, td, (hc, alpha) = key_geom(k)
    ta = math.tan(math.radians(alpha))
    dish = 0.5 if k['w'] < 3 else 0.25
    nx = max(0, int(bw / 6.0) - 1)
    ns = max(0, int(bd / 6.0) - 1)
    solid = 'solid_' + k['col']
    cell = ('key_' + k['name']) if k['leg'] else solid
    uv_solid = A.center(solid)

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
    origin = frame(0, 0, 0)
    return mb.build('key_' + k['name'], coll, parent, origin=origin, smooth=50)


def build_switches(M, coll, parent):
    mb = MB()
    for k in KEYS:
        xc, sc, *_ = key_geom(k)
        pts = rr_pts(14.0, 14.0, 0.8, seg=2, cx=xc, cy=sc)
        prism(mb, pts, lambda u, v, h: dk(u, v, h), -WELL + 0.02, CAP_H0 + 2.0, M['switch'])
        if k['w'] >= 2.0 or k['h'] == 2:
            # stabiliser housings under the long keys
            span = (k['w'] * U / 2 - 6.0) if k['w'] >= 2.0 else 0.0
            for sx in (-1, 1):
                if span:
                    p2 = rr_pts(5.0, 9.0, 0.6, seg=2, cx=xc + sx * span, cy=sc)
                else:
                    p2 = rr_pts(9.0, 5.0, 0.6, seg=2, cx=xc, cy=sc + sx * (U / 2 - 3.5))
                prism(mb, p2, lambda u, v, h: dk(u, v, h), -WELL + 0.02, CAP_H0 + 1.0, M['switch'])
    return mb.build(PFX + 'Key_Switches', coll, parent, smooth=0)


def build_badge(M, A, coll, parent):
    mb = MB()
    f = lambda u, v, h: dk(BADGE_X + u, BADGE_S + v, h)
    outer = rr_pts(BADGE_W, BADGE_D, 1.6, seg=4, nx=6, ns=2)
    inner = rr_pts(PANEL_W, PANEL_D, 0.9, seg=4, nx=6, ns=2)
    a = mb.loop([f(u, v, -WELL + 0.02) for u, v in outer])
    b = mb.loop([f(u, v, -0.25) for u, v in outer])
    c = mb.loop([f(u, v, -0.25) for u, v in inner])
    d = mb.loop([f(u, v, -0.75) for u, v in inner])
    mb.bridge(a, b, M['case'], False)
    mb.bridge(b, c, M['case'], False)
    mb.bridge(c, d, M['case'], False)
    mb.face(a[::-1], M['case'], False)
    uvs = [A.uv('badge', (u + PANEL_W / 2) / PANEL_W, (v + PANEL_D / 2) / PANEL_D) for u, v in inner]
    mb.face(d, M['label'], False, uv=uvs)
    ob = mb.build(PFX + 'Badge', coll, parent, smooth=0)
    leds = []
    for nm, vv in (('LED_Power', BADGE_LED_V[0]), ('LED_Disc', BADGE_LED_V[1])):
        mb = MB()
        cu, cv = -PANEL_W / 2 + 67.2, -PANEL_D / 2 + vv
        n_ = Vector((0.0, -ST, CT))
        ctr = f(cu, cv, -0.75)
        fr = axis_frame(ctr, n_)
        lathe(mb, [(0.0, 1.6), (0.35, 1.6), (0.65, 1.35), (0.85, 0.9), (0.95, 0.35)], fr, M['lens'], seg=24,
              cap0=False, cap1=True)
        leds.append(mb.build(PFX + nm, coll, parent, origin=ctr, smooth=60))
    return ob, leds


# ==================================================================== stage
def look_at(ob, target):
    ob.rotation_euler = (Vector(target) - ob.location).to_track_quat('-Z', 'Y').to_euler()


def build_stage(scene):
    st = bpy.data.collections.new(PFX + 'Stage')
    scene.collection.children.link(st)
    cam = bpy.data.objects.new(PFX + 'Camera', bpy.data.cameras.new(PFX + 'Camera'))
    st.objects.link(cam)
    cam.location = (-0.34, -0.72, 0.48)
    cam.data.lens = 40
    look_at(cam, (0.0, 0.0, 0.03))
    scene.camera = cam
    for name, loc, size, energy in (('Key', (-0.7, -0.7, 0.9), 0.9, 24.0),
                                    ('Fill', (0.9, -0.6, 0.4), 1.2, 7.0),
                                    ('Rim', (0.3, 0.9, 0.7), 0.7, 18.0)):
        li = bpy.data.lights.new(PFX + name, 'AREA')
        li.size = size
        li.energy = energy
        ob = bpy.data.objects.new(PFX + name, li)
        st.objects.link(ob)
        ob.location = loc
        look_at(ob, (0.0, 0.0, 0.03))
    world = scene.world or bpy.data.worlds.new(PFX + 'World')
    scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld')
    bg = nt.nodes.new('ShaderNodeBackground')
    bg.inputs['Strength'].default_value = 0.2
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
    A, img, free = build_atlas()
    M = make_materials(img)
    coll = bpy.data.collections.new(PFX + 'Model')
    scene.collection.children.link(coll)
    root = bpy.data.objects.new(PFX + 'Root', None)
    coll.objects.link(root)
    root.empty_display_size = 0.2

    build_case(M, coll, root)
    build_lid(M, coll, root)
    build_eject(M, coll, root)
    build_left_pin(M, coll, root)
    build_feet(M, coll, root)
    build_connectors(M, A, coll, root)
    build_mouse(M, coll, root)
    build_mouse_plug(M, coll, root)
    build_screws(M, coll, root)
    build_prints(M, A, coll, root)
    build_switches(M, coll, root)
    build_badge(M, A, coll, root)
    for k in KEYS:
        build_keycap(M, A, coll, root, k)
    build_stage(scene)
    for f in list(bpy.data.fonts):
        if f.users == 0:
            bpy.data.fonts.remove(f)
    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)
    bpy.context.view_layer.update()
    tris, out = 0, {}
    for o in coll.objects:
        if o.type == 'MESH':
            n = sum(len(p.vertices) - 2 for p in o.data.polygons)
            tris += n
            out[o.name] = n
    img.filepath = '//textures/' + os.path.basename(ATLAS_PATH)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)
    # world-space extents of the case
    mn = Vector((1e9,) * 3)
    mx = Vector((-1e9,) * 3)
    for o in coll.objects:
        if o.type == 'MESH':
            for v in o.data.vertices:
                w = o.matrix_world @ v.co
                mn = Vector(map(min, mn, w))
                mx = Vector(map(max, mx, w))
    return {'tris': tris, 'objects': len(out), 'keys': len(KEYS), 'atlas_free_px': free,
            'size_mm': tuple(round((mx[i] - mn[i]) * 1000, 1) for i in range(3)),
            'heaviest': sorted(out.items(), key=lambda kv: -kv[1])[:8]}


RESULT = main()
print('RESULT', RESULT)
