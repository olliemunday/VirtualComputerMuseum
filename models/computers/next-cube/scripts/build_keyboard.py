"""NeXT Keyboard (non-ADB, US legends on the key layout of the reference photo) - additive build.

Run inside Blender AFTER build.py:  exec(open(__file__).read())
Only creates/replaces the 'NeXT_Keyboard' collection; the Cube and Monitor are untouched.
Note: build.py's reset() clears every NeXT_ object, so re-run this after build.py.

Layout from the desk photo: 5-row main block with no function keys (Esc on the number
row, Control where Caps Lock usually is, Alt/Command either side of a long space bar),
a 3-wide cluster with volume / power / brightness keys over an
inverted-T of arrows, and a 4-wide numpad.  Low wedge case with the keys sunk in a
well and the embossed cube badge on the rear border.

Keyboard local coords (mm), "flat frame": x from the left edge, d back from the front
edge, h up from the front-bottom edge with the case top level.  finish() tilts every
part back by TILT about that front-bottom edge so the case bottom sits on the desk.
Each key is its own object (Keyboard_Key_<id>); legends come from one texture atlas.
"""
import bpy, bmesh, math
from mathutils import Matrix, Vector

ROOT = '/Volumes/Extreme Pro/Projects/Virtual iMac/models/computers/next-cube'

# reuse the helpers (MB, materials, Decal, ...) from build.py without running it
_src = open(ROOT + '/scripts/build.py').read().replace('\nRESULT = main()', '\n')
B = {'__file__': ROOT + '/scripts/build.py', '__name__': 'nextcube_build_lib'}
exec(compile(_src, B['__file__'], 'exec'), B)
MB0, PFX, plain_mat, srgb, MM, S, TILE = B['MB'], B['PFX'], B['plain_mat'], B['srgb'], B['MM'], B['S'], B['TILE']
FONT_U = '/System/Library/Fonts/Supplemental/Arial Unicode.ttf'   # arrows, shift, tab, return

U = 19.05                       # key pitch
GAP = 0.45                      # half the gap between neighbouring caps
TAPER = 1.9                     # cap sides lean in by this much from base to top
SIDE, FRONT, BACK = 20.0, 14.0, 26.0    # case border around the key field
KW, KH = 23.0 * U, 5.0 * U      # key field: 15u main + 0.5 + 3u cluster + 0.5 + 4u numpad
W = KW + 2 * SIDE
D = FRONT + KH + BACK
KX0, KD0 = SIDE, FRONT          # key field origin (front-left)
HC = 15.0                       # case top (front height before the tilt)
TILT = math.atan2(12.0, D)      # back edge ~12 mm higher than the front
WELL, WELL_DEPTH = 2.0, 6.0     # key well margin / depth
CAP0, CAP1 = HC - WELL_DEPTH + 0.6, HC + 3.2   # keycap base / top
CORNER, EDGE = 8.0, 3.0         # plan corner radius / rounded top edge
# placement in the Cube's build frame: centred under the monitor, in front of its stand
KOX = 420.0 + 200.0 - W / 2
KOD = 30.0 - D

KEYCAP_RGB = (40, 40, 42)
INK = (224, 224, 220)
GREEN = (92, 184, 118)


def P(x, d, h):
    return Vector((KOX + x, KOD + d, h))


class KB(MB0):
    """MB in keyboard-local flat coords; finish() applies the tilt.
    Subclass with another ORG / TILT_ for other parts (build_mouse.py)."""
    ORG = Vector((KOX, KOD, 0.0))
    TILT_ = TILT

    def p(self, x, d, h):
        return self.ORG + Vector((x, d, h))

    def v(self, x, d, h):
        return self.bm.verts.new(self.p(x, d, h))

    def box(self, x0, x1, d0, d1, h0, h1, bev=0.0, seg=2):
        p0, p1 = self.p(x0, d0, h0), self.p(x1, d1, h1)
        return MB0.box(self, p0.x, p1.x, p0.y, p1.y, p0.z, p1.z, bev, seg)

    def cyl(self, x, h, d0, d1, r, n=32, r2=None):
        """Cylinder along d."""
        o = self.ORG
        return MB0.cyl(self, o.x + x, o.z + h, o.y + d0, o.y + d1, r, n, r2)

    def cyl_z(self, x, d, h0, h1, r, n=32, r2=None):
        """Cylinder (or cone) along h."""
        before = set(self.bm.faces)
        mat = Matrix.Translation(self.p(x, d, (h0 + h1) / 2))
        bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=n, radius1=r,
                              radius2=r if r2 is None else r2, depth=h1 - h0, matrix=mat)
        self._tag(before)
        return self

    def prism(self, poly, h0, h1, taper=0.0, bev=0.0, seg=2):
        """Rectilinear CCW polygon (x, d) extruded h0..h1, top inset by `taper`."""
        before = set(self.bm.faces)
        bm = self.bm
        top = inset(poly, taper)
        vb = [self.v(x, d, h0) for x, d in poly]
        vt = [self.v(x, d, h1) for x, d in top]
        n = len(poly)
        fs = [bm.faces.new(vb[::-1]), bm.faces.new(vt)]
        for i in range(n):
            j = (i + 1) % n
            fs.append(bm.faces.new((vb[i], vb[j], vt[j], vt[i])))
        bmesh.ops.recalc_face_normals(bm, faces=fs)
        if bev:
            edges = [e for e in fs[1].edges] + [bm.edges.get((vb[i], vt[i])) for i in range(n)]
            bmesh.ops.bevel(bm, geom=edges, offset=bev, offset_type='OFFSET', segments=seg,
                            profile=0.5, affect='EDGES', clamp_overlap=True)
        self._tag(before)
        return self

    def loft_h(self, rings, cap_top=True, n=6, cap_bottom=False):
        """rings: (x0, x1, d0, d1, h, r) rounded rectangles in plan stacked up h."""
        bm = self.bm
        loops = []
        for (x0, x1, d0, d1, h, r) in rings:
            r = max(0.3, min(r, (x1 - x0) / 2 - 0.01, (d1 - d0) / 2 - 0.01))
            pts = []
            for cx_, cd_, a0 in ((x1 - r, d1 - r, 0), (x0 + r, d1 - r, 90),
                                 (x0 + r, d0 + r, 180), (x1 - r, d0 + r, 270)):
                for s in range(n + 1):
                    a = math.radians(a0 + 90 * s / n)
                    pts.append(self.v(cx_ + r * math.cos(a), cd_ + r * math.sin(a), h))
            loops.append(pts)
        new = []
        for i in range(len(loops) - 1):
            a, b = loops[i], loops[i + 1]
            L = len(a)
            for k in range(L):
                f = bm.faces.new((a[k], a[(k + 1) % L], b[(k + 1) % L], b[k]))
                f.material_index = self.cur
                new.append(f)
        for cap, lp in ((cap_top, loops[-1]), (cap_bottom, loops[0])):
            if cap:
                f = bm.faces.new(lp)
                f.material_index = self.cur
                new.append(f)
        bmesh.ops.recalc_face_normals(bm, faces=new)
        return self

    def recess_top(self, zt, x0, x1, d0, d1, depth, floor_mat=None):
        """Sink a rectangle on an upward face at height zt."""
        bm = self.bm
        p0, p1 = self.p(x0, d0, zt), self.p(x1, d1, zt)
        for co, no in (((p0.x, 0, 0), (1, 0, 0)), ((p1.x, 0, 0), (1, 0, 0)),
                       ((0, p0.y, 0), (0, 1, 0)), ((0, p1.y, 0), (0, 1, 0))):
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-4,
                                   plane_co=co, plane_no=no)
        bm.normal_update()
        e = 1e-3
        inside = lambda c: p0.x - e < c.x < p1.x + e and p0.y - e < c.y < p1.y + e
        faces = [f for f in bm.faces if f.normal.z > 0.99 and abs(f.calc_center_median().z - zt) < e
                 and inside(f.calc_center_median())]
        r = bmesh.ops.extrude_face_region(bm, geom=faces)
        nv = [g for g in r['geom'] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, verts=nv, vec=(0, 0, -depth))
        left = [f for f in faces if f.is_valid]
        if left:
            bmesh.ops.delete(bm, geom=left, context='FACES_ONLY')
        bm.normal_update()
        if floor_mat is not None:
            self.mat(floor_mat)
            for f in bm.faces:
                c = f.calc_center_median()
                if abs(c.z - (zt - depth)) < e and inside(c):
                    f.material_index = self.cur
        return self

    def finish(self, top_uv=None, sharp=35.0, uv_sign=1):
        """top_uv = (x0, x1, d0, d1) local: upward faces get 0-1 UVs over that rect
        (planar, seen from above, +d = up in the texture); other faces get (0.004, 0.004).
        uv_sign=-1 maps downward faces instead, as seen with the part flipped over
        side to side (x mirrored)."""
        bm = self.bm
        bm.normal_update()
        uv = bm.loops.layers.uv.new('UVMap')
        grain = bm.loops.layers.uv.new('Grain') if top_uv else uv
        if top_uv:
            a0, a1 = self.p(top_uv[0], top_uv[2], 0), self.p(top_uv[1], top_uv[3], 0)
        for f in bm.faces:
            n = f.normal
            ax = max(range(3), key=lambda i: abs(n[i]))
            a, b = ((1, 2), (0, 2), (0, 1))[ax]
            for l in f.loops:
                l[grain].uv = (l.vert.co[a] / TILE, l.vert.co[b] / TILE)
            if top_uv:
                on = n.z * uv_sign > 0.5
                for l in f.loops:
                    if on:
                        c = l.vert.co
                        u = (c.x - a0.x) / (a1.x - a0.x)
                        if uv_sign < 0:
                            u = 1.0 - u
                        l[uv].uv = (min(max(u, 0.0), 1.0),
                                    min(max((c.y - a0.y) / (a1.y - a0.y), 0.0), 1.0))
                    else:
                        l[uv].uv = (0.004, 0.004)
        if self.TILT_:
            bmesh.ops.rotate(bm, verts=bm.verts[:], cent=self.p(0, 0, 0),
                             matrix=Matrix.Rotation(self.TILT_, 3, 'X'))
        cos = [v.co.copy() for v in bm.verts]
        mn = Vector((min(c.x for c in cos), min(c.y for c in cos), min(c.z for c in cos)))
        mx = Vector((max(c.x for c in cos), max(c.y for c in cos), max(c.z for c in cos)))
        ctr = (mn + mx) / 2
        for v in bm.verts:
            v.co = (v.co - ctr) * MM
        me = bpy.data.meshes.new(PFX + self.name)
        bm.to_mesh(me)
        bm.free()
        for m in self.mats:
            me.materials.append(m)
        for p in me.polygons:
            p.use_smooth = True
        me.set_sharp_from_angle(angle=math.radians(sharp))
        ob = bpy.data.objects.new(PFX + self.name, me)
        ob.location = ((ctr.x - S / 2) * MM, (ctr.y - S / 2) * MM, ctr.z * MM)
        MB0.coll.objects.link(ob)
        ob.parent = MB0.root
        return ob


def inset(poly, t):
    """Inset a CCW rectilinear polygon by t (works for convex and reflex corners)."""
    out = []
    n = len(poly)
    for i in range(n):
        p0, p1, p2 = poly[i - 1], poly[i], poly[(i + 1) % n]
        ns = []
        for (ax, ay), (bx, by) in ((p0, p1), (p1, p2)):
            ex, ey = bx - ax, by - ay
            L = math.hypot(ex, ey)
            ns.append((-ey / L, ex / L))
        out.append((p1[0] + t * (ns[0][0] + ns[1][0]), p1[1] + t * (ns[0][1] + ns[1][1])))
    return out


# --------------------------------------------------------------------------
# layout (x in key units from the key field's left edge, row 0 = number row)
# legend items: (text, position, style); text starting with '@' = drawn icon
# --------------------------------------------------------------------------
def L(c, extra=None):
    out = [(c, 'tl', 'L')]
    if extra:
        out.append((extra, 'bl', 'G'))
    return out


def two(top, bottom, alt=None):
    out = [(top, 'tl', 'S'), (bottom, 'bl', 'S')]
    if alt:
        out.append((alt, 'br', 'S'))
    return out


def word(s):
    return [(s, 'tl', 'W')]


def layout():
    keys = []

    def row(r, x, items):
        for kid, w, leg in items:
            if kid:
                keys.append(dict(id=kid, x=x, r=r, w=w, h=1, leg=leg))
            x += w

    # US layout: same key geometry as the German board in the photo, with the US
    # legends; Esc takes the ` ~ position, so ` ~ moves to the numpad (as on the
    # German board, where ^ ° moved there)
    row(0, 0, [('Esc', 1, word('Esc')), ('1', 1, two('!', '1')), ('2', 1, two('@', '2')),
               ('3', 1, two('#', '3')), ('4', 1, two('$', '4')), ('5', 1, two('%', '5')),
               ('6', 1, two('^', '6')), ('7', 1, two('&', '7')), ('8', 1, two('*', '8')),
               ('9', 1, two('(', '9')), ('0', 1, two(')', '0')), ('Minus', 1, two('_', '-')),
               ('Equal', 1, two('+', '=')), ('Backspace', 2, [('←', 'tl', 'A')])])
    row(1, 0, [('Tab', 1.5, word('Tab'))] + [(c, 1, L(c)) for c in 'QWERTYUIOP'] +
        [('BracketLeft', 1, two('{', '[')), ('BracketRight', 1, two('}', ']')),
         ('Backslash', 1.5, two('|', '\\'))])
    row(2, 0, [('Control', 1.75, word('Control'))] + [(c, 1, L(c)) for c in 'ASDFGHJKL'] +
        [('Semicolon', 1, two(':', ';')), ('Quote', 1, two('"', "'")), ('Return', 2.25, word('Return'))])
    shift = [('Shift', 'tl', 'W'), ('AlphaLock', 'bl', 'G')]
    row(3, 0, [('Shift_L', 2.25, shift)] +
        [(c, 1, L(c, {'Z': 'Undo', 'X': 'Cut', 'C': 'Copy', 'V': 'Paste'}.get(c))) for c in 'ZXCVBNM'] +
        [('Comma', 1, two('<', ',')), ('Period', 1, two('>', '.')), ('Slash', 1, two('?', '/')),
         ('Shift_R', 2.75, shift)])
    row(4, 0, [('Alt_L', 1.25, word('Alt')), ('Command_L', 1.5, word('Command')), ('Space', 9.5, []),
               ('Command_R', 1.5, word('Command')), ('Alt_R', 1.25, word('Alt'))])

    cx = 15.5
    row(0, cx, [('Volume_Up', 1, [('@vol_up', 'c', '')]), ('Power', 1, [('Power', 'tc', 'W'), ('@power', 'c2', '')]),
                ('Bright_Up', 1, [('@sun_big', 'c', '')])])
    row(1, cx, [('Volume_Down', 1, [('@vol_down', 'c', ''), ('@mute', 'c2', '')]), (None, 1, None),
                ('Bright_Down', 1, [('@sun_small', 'c', '')])])
    row(3, cx, [(None, 1, None), ('Up', 1, [('↑', 'c', 'AB')])])
    row(4, cx, [('Left', 1, [('←', 'c', 'AB')]), ('Down', 1, [('↓', 'c', 'AB')]), ('Right', 1, [('→', 'c', 'AB')])])

    nx = 19.0
    row(0, nx, [('Grave', 1, two('~', '`')),('KP_Equal', 1, L('=')), ('KP_Divide', 1, L('/')),
                ('KP_Multiply', 1, L('*'))])
    row(1, nx, [('KP_7', 1, L('7')), ('KP_8', 1, L('8')), ('KP_9', 1, L('9')), ('KP_Minus', 1, L('−'))])
    row(2, nx, [('KP_4', 1, L('4')), ('KP_5', 1, L('5')), ('KP_6', 1, L('6')), ('KP_Plus', 1, L('+'))])
    row(3, nx, [('KP_1', 1, L('1')), ('KP_2', 1, L('2')), ('KP_3', 1, L('3'))])
    row(4, nx, [('KP_0', 2, L('0')), ('KP_Decimal', 1, L('.'))])
    keys.append(dict(id='KP_Enter', x=nx + 3, r=3, w=1, h=2, leg=word('Enter')))
    return keys


def key_poly(k):
    """Base outline (local x, d), CCW, and the cap-top rect used for legends."""
    x0, x1 = KX0 + k['x'] * U + GAP, KX0 + (k['x'] + k['w']) * U - GAP
    rb = k['r'] + k['h'] - 1                    # front-most row
    d0 = KD0 + (4 - rb) * U + GAP
    d1 = KD0 + (5 - k['r']) * U - GAP
    if k.get('enter'):
        xt = KX0 + 13.5 * U + GAP               # left edge of the upper (Q-row) part
        dm = KD0 + (4 - k['r']) * U - GAP       # top of the lower part
        poly = [(x0, d0), (x1, d0), (x1, d1), (xt, d1), (xt, dm), (x0, dm)]
        return poly, (x0 + TAPER, x1 - TAPER, d0 + TAPER, dm - TAPER)
    return [(x0, d0), (x1, d0), (x1, d1), (x0, d1)], (x0 + TAPER, x1 - TAPER, d0 + TAPER, d1 - TAPER)


# --------------------------------------------------------------------------
# legend atlas (covers the key field, seen from above)
# --------------------------------------------------------------------------
STYLE = {'L': (5.4, False, False), 'S': (4.3, False, False), 'W': (3.3, False, False),
         'G': (3.0, False, False), 'A': (5.0, False, True), 'AB': (6.0, False, True)}


def make_atlas(keys):
    Decal = B['Decal']
    d = Decal('next_keyboard_legends', KW, KH, 10, bg=KEYCAP_RGB)

    def poly(pts, rgb):
        me = bpy.data.meshes.new(PFX + 'decal_tmp')
        me.from_pydata([(x, y, 0) for x, y in pts], [], [list(range(len(pts)))])
        return d.link(bpy.data.objects.new(PFX + 'decal_tmp', me), rgb)

    def arc(cx, cy, r0, r1, a0, a1, rgb, n=24):
        outer = [(cx + r1 * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
                  cy + r1 * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
        inner = [(cx + r0 * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
                  cy + r0 * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n, -1, -1)]
        poly(outer + inner, rgb)

    def bar(cx, cy, length, width, ang, rgb):
        a = math.radians(ang)
        ux, uy, vx, vy = math.cos(a) * length / 2, math.sin(a) * length / 2, -math.sin(a) * width / 2, math.cos(a) * width / 2
        poly([(cx - ux - vx, cy - uy - vy), (cx + ux - vx, cy + uy - vy),
              (cx + ux + vx, cy + uy + vy), (cx - ux + vx, cy - uy + vy)], rgb)

    def speaker(cx, cy, s, rgb, waves):
        poly([(cx - 0.5 * s, cy - 0.2 * s), (cx - 0.2 * s, cy - 0.2 * s), (cx + 0.15 * s, cy - 0.5 * s),
              (cx + 0.15 * s, cy + 0.5 * s), (cx - 0.2 * s, cy + 0.2 * s), (cx - 0.5 * s, cy + 0.2 * s)], rgb)
        for i in range(waves):
            r = (0.42 + 0.25 * i) * s
            arc(cx + 0.1 * s, cy, r - 0.07 * s, r + 0.07 * s, -48, 48, rgb)

    def sun(cx, cy, r, rgb):
        poly([(cx + r * 0.42 * math.cos(a * math.tau / 32), cy + r * 0.42 * math.sin(a * math.tau / 32))
              for a in range(32)], rgb)
        for i in range(8):
            a = i * 45
            rr = r * 0.78
            bar(cx + rr * math.cos(math.radians(a)), cy + rr * math.sin(math.radians(a)), r * 0.34, r * 0.13, a, rgb)

    def icon(name, cx, cy):
        if name == '@vol_up':
            speaker(cx, cy, 5.6, INK, 2)
        elif name == '@vol_down':
            speaker(cx, cy + 1.6, 4.0, INK, 1)
        elif name == '@mute':
            speaker(cx - 1.2, cy, 3.0, GREEN, 0)
            bar(cx + 1.6, cy, 2.6, 0.45, 45, GREEN)
            bar(cx + 1.6, cy, 2.6, 0.45, -45, GREEN)
        elif name == '@power':
            arc(cx, cy, 1.55, 2.15, 125, 415, INK)
            bar(cx, cy + 1.1, 2.6, 0.6, 90, INK)
        elif name == '@sun_big':
            sun(cx, cy, 4.2, INK)
        elif name == '@sun_small':
            sun(cx, cy, 2.8, INK)

    pad = 1.3
    for k in keys:
        _, (tx0, tx1, td0, td1) = key_poly(k)
        tx0, tx1, td0, td1 = tx0 - KX0, tx1 - KX0, td0 - KD0, td1 - KD0
        mx, my = (tx0 + tx1) / 2, (td0 + td1) / 2
        for text, pos, sty in k['leg']:
            if text.startswith('@') and len(text) > 1:         # drawn icon (a plain '@' is text)
                cy = {'c': my, 'c2': my - 2.0}[pos]
                if k['id'] == 'Volume_Down' and pos == 'c2':
                    cy = td0 + 2.6
                icon(text, mx, cy)
                continue
            size, bold, uni = STYLE[sty]
            rgb = GREEN if sty == 'G' else INK
            h = size * 0.36
            x, y, al = {'tl': (tx0 + pad, td1 - pad - h, 'LEFT'),
                        'bl': (tx0 + pad, td0 + pad + h, 'LEFT'),
                        'br': (tx1 - pad, td0 + pad + h, 'RIGHT'),
                        'ml': (tx0 + pad, my, 'LEFT'),
                        'c': (mx, my, 'CENTER'),
                        'tc': (mx, td1 - pad - h, 'CENTER')}[pos]
            ob = d.text(text, x, y, size, rgb=rgb, bold=bold, align=al)
            if uni:
                ob.data.font = bpy.data.fonts.load(FONT_U, check_existing=True)
    return d.render()


# --------------------------------------------------------------------------
# embossed cube badge on an upward face (the keyboard's rear border)
# --------------------------------------------------------------------------
def top_badge(name, shell, x0, d0, w, badge_mat, pocket_mat, pocket=0.6, grow=0.9, cls=None, HC=HC):
    """Same embossed badge as build.py emboss_badge(), lying on the case top (h = HC):
    the logo's three facets sit about flush in a shallow pocket that follows the outline.
    (x0, d0) / w = front-left corner and width of the 30 x 36.6 logo canvas."""
    sc, k = 29.4 / 179.06, w / 30.0
    h = w * 36.6 / 30.0

    def xd(px, py):
        X, Y = 1.3333 * px - 13.135, -1.3333 * py + 231.2
        return x0 + (0.3 + X * sc) * k, d0 + (0.3 + (218.4 - Y) * sc) * k

    cls = cls or KB
    tilt = [(0.15, 0.0, 0.15, 0.3), (0.15, 0.3, 0.15, 0.0), (0.0, 0.15, 0.3, 0.15)]
    m = cls(name).mat(badge_mat)
    bm = m.bm
    for quad, hs in zip(B['LOGO_FACES'], tilt):
        top, bot = [], []
        for (px, py), hh in zip(quad, hs):
            x, dd = xd(px, py)
            top.append(m.v(x, dd, HC + 0.05 + hh * 0.6))
            bot.append(m.v(x, dd, HC - pocket - 0.3))
        fs = [bm.faces.new(top), bm.faces.new(bot[::-1])]
        for i in range(4):
            fs.append(bm.faces.new((top[i], bot[i], bot[(i + 1) % 4], top[(i + 1) % 4])))
        bmesh.ops.recalc_face_normals(bm, faces=fs)
    badge = m.finish(top_uv=(x0, x0 + w, d0, d0 + h), sharp=20)

    pts = [xd(*q) for q in B['LOGO_HEX']]
    cx = sum(q[0] for q in pts) / 6
    cd = sum(q[1] for q in pts) / 6
    ring = []
    for x, dd in pts:
        r = math.hypot(x - cx, dd - cd)
        ring.append((cx + (x - cx) * (r + grow) / r, cd + (dd - cd) * (r + grow) / r))
    c = cls(name + '_PocketCutter').mat(pocket_mat)
    top = [c.v(x, dd, HC + 3.0) for x, dd in ring]
    bot = [c.v(x, dd, HC - pocket) for x, dd in ring]
    fs = [c.bm.faces.new(top), c.bm.faces.new(bot[::-1])]
    for i in range(6):
        fs.append(c.bm.faces.new((top[i], bot[i], bot[(i + 1) % 6], top[(i + 1) % 6])))
    bmesh.ops.recalc_face_normals(c.bm, faces=fs)
    cutter = c.finish()
    mod = shell.modifiers.new('logo_pocket', 'BOOLEAN')
    mod.operation, mod.solver, mod.object = 'DIFFERENCE', 'EXACT', cutter
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(shell.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    old = shell.data
    shell.modifiers.remove(mod)
    shell.data = me
    nm = old.name
    bpy.data.meshes.remove(old)
    me.name = nm
    me.set_sharp_from_angle(angle=math.radians(35))
    cm = cutter.data
    bpy.data.objects.remove(cutter, do_unlink=True)
    bpy.data.meshes.remove(cm)
    return badge


# --------------------------------------------------------------------------
# build
# --------------------------------------------------------------------------
def build(M, keys):
    # ---- case: rounded wedge, keys sunk in a well ----
    case = KB('Keyboard_Case').mat(M['body'])
    rings = [(0, W, 0, D, -30.0, CORNER), (0, W, 0, D, HC - EDGE, CORNER)]
    for s in range(1, 4):
        t = math.radians(90 * s / 3)
        i = EDGE * (1 - math.cos(t))
        rings.append((i, W - i, i, D - i, HC - EDGE + EDGE * math.sin(t), CORNER - i))
    case.loft_h(rings)
    case.recess_top(HC, KX0 - WELL, KX0 + KW + WELL, KD0 - WELL, KD0 + KH + WELL, WELL_DEPTH)
    # flat underside: cut along the desk plane (h = -d tan(TILT)) and cap it
    bm = case.bm
    pc, pn = P(0, 0, 0), Vector((0, math.sin(TILT), math.cos(TILT)))
    r = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-4,
                               plane_co=pc, plane_no=pn, clear_inner=True)
    edges = [e for e in r['geom_cut'] if isinstance(e, bmesh.types.BMEdge)]
    case.mat(M['body'])
    rr_ = bmesh.ops.contextual_create(bm, geom=edges)
    for f in rr_['faces']:
        f.material_index = case.cur
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    shell = case.finish()

    # ---- embossed badge centred on the rear border ----
    bw = 12.5
    bh = bw * 36.6 / 30.0
    dc = (KD0 + KH + WELL + D - EDGE) / 2
    top_badge('Keyboard_Logo', shell, W / 2 - bw / 2, dc - bh / 2, bw, M['badge'], M['body'])

    # ---- keycaps ----
    for k in keys:
        poly, _ = key_poly(k)
        KB('Keyboard_Key_' + k['id']).mat(M['keycap']).prism(poly, CAP0, CAP1, TAPER, bev=0.8) \
            .finish(top_uv=(KX0, KX0 + KW, KD0, KD0 + KH), sharp=40)


def main():
    old = bpy.data.collections.get(PFX + 'Keyboard')
    if old:
        for o in list(old.objects):
            me = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if me is not None and me.users == 0:
                bpy.data.meshes.remove(me)
        bpy.data.collections.remove(old)

    need = ('Body', 'Cavity', 'Badge')
    missing = [n for n in need if PFX + n not in bpy.data.materials]
    if missing:
        raise RuntimeError('run build.py first (missing materials: %s)' % missing)
    M = {'body': bpy.data.materials[PFX + 'Body'], 'dark': bpy.data.materials[PFX + 'Cavity'],
         'badge': bpy.data.materials[PFX + 'Badge']}
    for n in ('Keycap',):
        m = bpy.data.materials.get(PFX + n)
        if m:
            bpy.data.materials.remove(m)
    img = bpy.data.images.get(PFX + 'next_keyboard_legends')
    if img:
        bpy.data.images.remove(img)

    keys = layout()
    M['keycap'] = B['decal_mat']('Keycap', make_atlas(keys), None, rough=0.55)

    coll = bpy.data.collections.new(PFX + 'Keyboard')
    bpy.context.scene.collection.children.link(coll)
    root = bpy.data.objects.new(PFX + 'Keyboard', None)
    root.empty_display_size = 0.05
    coll.objects.link(root)
    MB0.coll, MB0.root = coll, root
    build(M, keys)
    meshes = [o for o in coll.objects if o.type == 'MESH']
    for o in meshes:
        o.data.calc_loop_triangles()
    return {'objects': len(meshes), 'keys': len(keys), 'tris': sum(len(o.data.loop_triangles) for o in meshes)}


RESULT = main()
