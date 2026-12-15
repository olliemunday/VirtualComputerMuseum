"""Atari 1040STF (late STf, 1986-88; shell shared with STFM) main unit - procedural build (finish stage).

Run:  /Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup \
          --python <ROOT>/scripts/build.py
Builds every object from scratch in a fresh scene and saves atari-1040st.blend in ROOT (procedural
materials). It also renders the drawn decal sheets (key legends, moulded port icons/labels, rating label)
from vector text/shapes into textures/src/ and wires them into the materials as planar projections.
Pipeline: build.py -> scripts/bake.py (UVs + baked PBR atlases, re-saves the .blend) -> scripts/render.py.

Source of every number: model-brief.md (+ decisions.md). All sizes in mm in this file, written to
Blender in metres (MM). Brief coordinate tables use two Y conventions; never mix them inline:
  yf(Y) - brief "Y from front" (height profile table)
  yr(Y) - brief "Y from rear"  (plan layout, rear ports, end ports)
  xp(X) - brief plan X (left->right seen from the front)
  xr(X) - brief rear-view X (left->right seen from BEHIND): model x = 237.5 - X (mirrored)

Frame: x right (seen from the front), y toward the REAR (front face at y = -145, rear at +145),
z up, table at z = 0 (feet bottoms), footprint centred on the origin. This is the same frame as the
other models/*/scripts/build.py; the glTF exporter (+Y up) turns Blender -Y into glTF +Z, so the
front faces +Z in the GLB.

Overall 475 x 290 x 70 mm (70 includes 3 mm feet: underside of the case is at z = 3).
"""
import bpy, bmesh, math, os
from mathutils import Vector, Matrix

ROOT = '/Volumes/Extreme Pro/Projects/Virtual iMac/models/computers/atari-1040st'
BLEND = ROOT + '/atari-1040st.blend'
FUJI_SVG = ROOT + '/reference/AtariFuji.svg'
ST_SVG = ROOT + '/reference/Atari_ST_logo-01.svg'
FONTS = '/System/Library/Fonts/Supplemental/'
FONT_REG = FONTS + 'Arial.ttf'            # Helvetica stand-in (ST legends are Helvetica)
FONT_BOLD = FONTS + 'Arial Bold.ttf'
SRC = ROOT + '/textures/src'              # decal sheets (bake inputs only, not web textures)
PFX = 'ST1040_'
MM = 0.001

# ------------------------------------------------------------------ overall (mm)
W, D = 475.0, 290.0
HW, HD = W / 2, D / 2
FOOT = 3.0                 # rubber feet; case underside at z = FOOT


def yf(v):  # brief Y measured from the front
    return -HD + v


def yr(v):  # brief Y measured from the rear
    return HD - v


def xp(v):  # brief plan X (from the left, seen from the front)
    return -HW + v


def xr(v):  # brief rear-view X (from the left, seen from behind) -> mirrored
    return HW - v


# side profile (brief height table, Y from front, Z up); underside lifted by FOOT
Z_LIP = 33.5               # keyboard plate front edge
Y_KB_END, Z_KB_END = 118.0, 57.0   # keyboard plate top at its back edge
TILT = math.atan2(Z_KB_END - Z_LIP, Y_KB_END)   # 11.3 deg
CT, STI = math.cos(TILT), math.sin(TILT)
STRIP = (118.0, 64.0, 157.0, 68.0)   # F-key strip top: front (Y, Z) -> back (Y, Z)
PHI = math.atan2(STRIP[3] - STRIP[1], STRIP[2] - STRIP[0])
CP, SP = math.cos(PHI), math.sin(PHI)
GROOVE_Z = 62.0            # floor of the 2 mm groove between strip and hatch block (Y 157-159)
Z_TOP = 70.0
Z_SEAM = 17.0              # upper / lower shell parting line (front and ends; at the rear it is the z 60 lip)
# F-key strip: separate wedge part. End face is the pentagon of SM fig 1.3b / TCD fig4 (Y from front, z):
# top front, front face dropping ~17 mm, diagonal parting line down-back, short bottom, rear face at the groove.
STRIP_PENT = [(118.0, 64.0), (118.0, 47.0), (150.0, 22.0), (157.0, 22.0), (157.0, 68.0)]
STRIP_GAP = 0.3
X_SEAM_REAR = 225.5        # end blocks wrap round the rear corners to |x| = 225.5 (TCD fig7)

# keyboard: column pitch 19.5 (rectified P19; brief nominal 19.05 +-0.5), row pitch 19.05 along slope
U = 19.5
RP = 19.05
GAP_MC, GAP_CN = 0.34, 0.27          # block gaps in U (rectified P19)
FIELD_U = 15.25 + GAP_MC + 3 + GAP_CN + 4
X_MAIN = -FIELD_U * U / 2
X_CUR = X_MAIN + (15.25 + GAP_MC) * U
X_NUM = X_CUR + (3 + GAP_CN) * U
S_ROW4 = 30.0 / CT                   # space-bar row centre at plan Y 30 from the front (brief Y 260 from rear)
WELL_D = 6.0                         # key well depth below the deck surface
KEY_B, KEY_T = -WELL_D + 1.5, 8.0    # keycap skirt bottom / top (h above deck)
KEY_GAP, KEY_TAPER = 0.6, 2.2
WELL_M = 0.4
# row sculpt: (top tilt vs the deck in degrees, + = back edge higher; top height at the key centre, mm)
ROW_SCULPT = {0: (3.0, 8.6), 1: (1.0, 8.1), 2: (0.0, 8.0), 3: (-1.5, 8.1), 4: (-3.0, 8.3)}
DISH = 0.5                           # cylindrical dish depth across the keytop (mm)
KEY_BEVEL = 0.45


def s_c(row):
    return S_ROW4 + (4 - row) * RP


def s_f(row):
    return s_c(row) - RP / 2


def s_b(row):
    return s_c(row) + RP / 2


# ------------------------------------------------------------------ frames (all return mm Vectors)
def f_side(u, v, h):      # u = Y from front, v = z, h = x
    return Vector((h, yf(u), v))


def dk(x, s, h=0.0):      # keyboard deck: s up the slope from the front edge, h along its normal
    return Vector((x, yf(0) + s * CT - h * STI, Z_LIP + s * STI + h * CT))


def sf(x, t, h=0.0):      # F-key strip top: t from its front edge toward the rear
    return Vector((x, yf(STRIP[0]) + t * CP - h * SP, STRIP[1] + t * SP + h * CP))


def f_rear(u, v, h):      # rear face: u = model x, v = z, h = depth into the case
    return Vector((u, HD - h, v))


def f_left(u, v, h):      # left end: u = model y, v = z, h = depth
    return Vector((-HW + h, u, v))


def f_right(u, v, h):     # right end: u = model y, v = z, h = depth
    return Vector((HW - h, u, v))


def f_under(u, v, h):     # underside: u = x, v = y, h = height above the case bottom
    return Vector((u, v, FOOT + h))


def f_top(u, v, h):       # plain plan frame: u = x, v = y, h = z
    return Vector((u, v, h))


def t_strip(y_front):     # brief Y-from-front on the strip -> strip t
    return (y_front - STRIP[0]) / CP


# ------------------------------------------------------------------ 2D helpers
def arc(cx, cy, r, a0, a1, n=6):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def circle(r, cx=0.0, cy=0.0, n=32):
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def rect(u0, u1, v0, v1):
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def rrect(cu, cv, w, h, r, seg=4):
    r = min(r, w / 2 - 1e-3, h / 2 - 1e-3)
    u0, u1, v0, v1 = cu - w / 2 + r, cu + w / 2 - r, cv - h / 2 + r, cv + h / 2 - r
    return (arc(u1, v0, r, -90, 0, seg) + arc(u1, v1, r, 0, 90, seg) +
            arc(u0, v1, r, 90, 180, seg) + arc(u0, v0, r, 180, 270, seg))


def area(p):
    return sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p))) / 2


def offset(p, d):
    """Miter offset of a simple polygon; d > 0 grows it."""
    if area(p) < 0:
        p = p[::-1]
    n, out = len(p), []
    for i in range(n):
        a, b, c = Vector(p[i - 1]), Vector(p[i]), Vector(p[(i + 1) % n])
        e1, e2 = (b - a).normalized(), (c - b).normalized()
        n1, n2 = Vector((e1.y, -e1.x)), Vector((e2.y, -e2.x))
        q = b + (n1 + n2) * (d / (1 + n1.dot(n2)))
        out.append((q.x, q.y))
    return out


def clip_rect(poly, x0, x1, y0, y1):
    def clip(pts, inside, inter):
        out = []
        for i in range(len(pts)):
            cur, prev = pts[i], pts[i - 1]
            if inside(cur):
                if not inside(prev):
                    out.append(inter(prev, cur))
                out.append(cur)
            elif inside(prev):
                out.append(inter(prev, cur))
        return out

    def ix(xc):
        return lambda a, b: (xc, a[1] + (b[1] - a[1]) * (xc - a[0]) / (b[0] - a[0]))

    def iy(yc):
        return lambda a, b: (a[0] + (b[0] - a[0]) * (yc - a[1]) / (b[1] - a[1]), yc)

    p = poly
    for ins, it in ((lambda q: q[0] >= x0, ix(x0)), (lambda q: q[0] <= x1, ix(x1)),
                    (lambda q: q[1] >= y0, iy(y0)), (lambda q: q[1] <= y1, iy(y1))):
        if not p:
            return []
        p = clip(p, ins, it)
    return p if len(p) >= 3 and abs(area(p)) > 0.05 else []


# ------------------------------------------------------------------ mesh helpers
def bm_prism(bm, pts, frame, h0, h1, mi=0, mi0=None, mi1=None):
    a = [bm.verts.new(frame(u, v, h0) * MM) for u, v in pts]
    b = [bm.verts.new(frame(u, v, h1) * MM) for u, v in pts]
    n = len(pts)
    for i in range(n):
        f = bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
        f.material_index = mi
    f = bm.faces.new(a[::-1]); f.material_index = mi if mi0 is None else mi0
    f = bm.faces.new(b); f.material_index = mi if mi1 is None else mi1


def bm_loft(bm, pts0, pts1, frame, h0, h1, mi=0, mi1=None):
    """Tapered solid: outline pts0 at h0 to pts1 (same count) at h1."""
    a = [bm.verts.new(frame(u, v, h0) * MM) for u, v in pts0]
    b = [bm.verts.new(frame(u, v, h1) * MM) for u, v in pts1]
    n = len(pts0)
    for i in range(n):
        bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])).material_index = mi
    bm.faces.new(a[::-1]).material_index = mi
    bm.faces.new(b).material_index = mi if mi1 is None else mi1


def bm_ring(bm, outer, inner, frame, h0, h1, mi=0):
    """Prism of an annulus (outer and inner loops, same vertex count)."""
    n = len(outer)
    oa = [bm.verts.new(frame(u, v, h0) * MM) for u, v in outer]
    ob = [bm.verts.new(frame(u, v, h1) * MM) for u, v in outer]
    ia = [bm.verts.new(frame(u, v, h0) * MM) for u, v in inner]
    ib = [bm.verts.new(frame(u, v, h1) * MM) for u, v in inner]
    for i in range(n):
        j = (i + 1) % n
        for q in ((oa[i], oa[j], ob[j], ob[i]), (ia[j], ia[i], ib[i], ib[j]),
                  (ob[i], ob[j], ib[j], ib[i]), (oa[j], oa[i], ia[i], ia[j])):
            bm.faces.new(q).material_index = mi


def bm_flat(bm, pts, frame, h, mi=0):
    """Single-sided flat face (decal)."""
    bm.faces.new([bm.verts.new(frame(u, v, h) * MM) for u, v in pts]).material_index = mi


def bm_prism_fn(bm, pts, frame, h0fn, h1, mi=0):
    """Prism whose near face is not flat: h0fn(u, v) gives its depth per vertex."""
    a = [bm.verts.new(frame(u, v, h0fn(u, v)) * MM) for u, v in pts]
    b = [bm.verts.new(frame(u, v, h1) * MM) for u, v in pts]
    n = len(pts)
    for i in range(n):
        bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])).material_index = mi
    bm.faces.new(a[::-1]).material_index = mi
    bm.faces.new(b).material_index = mi


def hexagon(r, cx, cy, rot=0.0):
    return [(cx + r * math.cos(rot + math.pi / 3 * i), cy + r * math.sin(rot + math.pi / 3 * i)) for i in range(6)]


def ccw(p):
    return p if area(p) > 0 else p[::-1]


COLL = None


def world_matrix(ob):
    m = ob.matrix_basis.copy()
    p = ob.parent
    while p is not None:
        m = p.matrix_basis @ m
        p = p.parent
    return m


def set_parent(ob, parent):
    """Parent keeping the world transform, with an identity parent-inverse (clean glTF locals)."""
    ob.matrix_basis = world_matrix(parent).inverted() @ ob.matrix_basis
    ob.parent = parent


def make_obj(name, bm, mats, parent=None, origin=None, recalc=True, smooth_angle=35.0):
    if recalc:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    COLL.objects.link(ob)
    if origin is not None:
        o = Vector(origin) * MM
        me.transform(Matrix.Translation(-o))
        ob.location = o
    if parent is not None:
        set_parent(ob, parent)
    if smooth_angle:
        me.set_sharp_from_angle(angle=math.radians(smooth_angle))
    return ob


def prism_obj(name, polys, frame, h0, h1, mat, parent=None, origin=None, mat0=None, mat1=None):
    bm = bmesh.new()
    mats = [mat] + [m for m in (mat0, mat1) if m is not None]
    i0 = mats.index(mat0) if mat0 else None
    i1 = mats.index(mat1) if mat1 else None
    for p in polys:
        bm_prism(bm, p, frame, h0, h1, 0, i0, i1)
    return make_obj(name, bm, mats, parent, origin)


def cutter(polys, frame, h0, h1, mat):
    return prism_obj('_cut', polys, frame, h0, h1, mat)


def empty(name, parent=None, loc=(0, 0, 0)):
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_size = 0.02
    ob.location = Vector(loc) * MM
    COLL.objects.link(ob)
    if parent is not None:
        set_parent(ob, parent)
    return ob


def apply_mods(ob, smooth=35.0):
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


def boolean(ob, cut, op='DIFFERENCE', self_=False):
    mod = ob.modifiers.new('bool', 'BOOLEAN')
    mod.operation = op
    mod.solver = 'EXACT'
    mod.use_self = self_
    mod.object = cut
    mod.material_mode = 'TRANSFER'
    apply_mods(ob)
    me = cut.data
    bpy.data.objects.remove(cut)
    bpy.data.meshes.remove(me)
    return ob


# ------------------------------------------------------------------ connectors (frames: u, v on the face, h = depth in)
def dsub(name, cu, cv, frame, parent, M, fw, dw, dh, ntop, male, nut, wide_up=True):
    """D-sub: metal flange, optional hex standoffs, D shell. Male: hollow shell, recessed insert, pins.
    Female: solid shell, proud black insert with socket holes (real holes, boolean)."""
    sgn = 1 if wide_up else -1
    bot = dw - 2 * dh * math.tan(math.radians(10))
    dpts = ccw([(cu - bot / 2, cv - sgn * dh / 2), (cu + bot / 2, cv - sgn * dh / 2),
                (cu + dw / 2, cv + sgn * dh / 2), (cu - dw / 2, cv + sgn * dh / 2)])
    pitch, rowd = 2.77, 2.84
    pins = [(cu + (i - (ntop - 1) / 2) * pitch, cv + sgn * rowd / 2) for i in range(ntop)]
    pins += [(cu + (i - (ntop - 2) / 2) * pitch, cv - sgn * rowd / 2) for i in range(ntop - 1)]
    bm = bmesh.new()
    bm_prism(bm, rrect(cu, cv, fw, 12.5, 1.0), frame, 6.0, 7.0, 0)
    if nut:
        for s in (-1, 1):
            bm_ring(bm, hexagon(2.75, cu + s * nut / 2, cv, math.pi / 6), hexagon(1.3, cu + s * nut / 2, cv, math.pi / 6),
                    frame, 3.6, 6.05, 0)
    if male:
        bm_ring(bm, dpts, offset(dpts, -0.5), frame, 2.5, 6.05, 0)
        bm_prism(bm, offset(dpts, -0.3), frame, 5.0, 6.0, 1)
        for pu, pv in pins:
            bm_prism(bm, circle(0.5, pu, pv, 8), frame, 3.2, 5.1, 0)
        return make_obj(name, bm, [M['metal'], M['black']], parent, frame(cu, cv, 0))
    bm_prism(bm, dpts, frame, 2.6, 6.05, 0)
    bm_prism(bm, offset(dpts, -0.6), frame, 2.2, 2.8, 1)
    ob = make_obj(name, bm, [M['metal'], M['black']], parent, frame(cu, cv, 0))
    return boolean(ob, cutter([circle(0.55, pu, pv, 10) for pu, pv in pins], frame, 1.8, 3.6, M['interior']))


def din_pins(n_out, n_in, centre, r_out, r_in):
    """Pin layout of a round DIN socket: arcs open at the top where the key notch is."""
    pts = []
    for n, r, a0, a1 in ((n_out, r_out, 130.0, 410.0), (n_in, r_in, 150.0, 390.0)):
        for i in range(n):
            a = math.radians(a0 + (a1 - a0) * i / max(n - 1, 1))
            pts.append((r * math.cos(a), r * math.sin(a)))
    if centre:
        pts.append((0.0, 0.0))
    return pts


def din(name, cu, cv, frame, parent, M, r_body, r_ins, h_face, pins):
    """Round DIN socket: black body, annular groove round the insert, pin holes and a key notch."""
    bm = bmesh.new()
    bm_prism(bm, circle(r_body, cu, cv, 40), frame, h_face, h_face + 6.8, 0)
    ob = make_obj(name, bm, [M['black']], parent, frame(cu, cv, 0))
    bm = bmesh.new()
    bm_ring(bm, circle(r_body - 0.8, cu, cv, 40), circle(r_ins, cu, cv, 40), frame, h_face - 0.5, h_face + 3.0)
    boolean(ob, make_obj('_cut', bm, [M['interior']]))
    holes = [circle(0.6, cu + du, cv + dv, 10) for du, dv in pins]
    holes.append(rect(cu - 0.8, cu + 0.8, cv + r_ins - 1.3, cv + r_ins + 0.4))
    return boolean(ob, cutter(holes, frame, h_face - 0.5, h_face + 1.6, M['interior']))


def rocker(pos, parent, M):
    """Power rocker: black, face tilted ~5 deg about the vertical pivot (I side proud, TCD fig6), white dot."""
    cu, cv = pos
    w = 31.0

    def hf(u, v):          # rear view: larger X_rear (the I side) is smaller model x
        return 0.25 + 2.4 * (u - (cu - w / 2)) / w
    bm = bmesh.new()
    bm_prism_fn(bm, rrect(cu, cv, w, 8.6, 0.8), f_rear, hf, 9.8, 0)
    du = cu - 0.15 * 34.0
    bm_prism(bm, circle(0.6, du, cv, 12), f_rear, hf(du, cv) - 0.08, hf(du, cv) + 0.2, 1)
    return make_obj('power_button', bm, [M['rocker'], M['print_white']], parent, f_rear(cu, cv, 5.0))


def iec_inlet(pos, outline, parent, M):
    """IEC C14 inlet: black shroud round a recess, three metal blades standing in it."""
    cu, cv = pos
    bm = bmesh.new()
    bm_prism(bm, offset(outline, -0.3), f_rear, 3.0, 13.8, 0)
    ob = make_obj('port_power_iec', bm, [M['black']], parent, f_rear(cu, cv, 0))
    boolean(ob, cutter([offset(outline, -1.8)], f_rear, 2.0, 10.5, M['black']))
    bm = bmesh.new()
    for du, dv in ((-7.0, -2.0), (7.0, -2.0), (0.0, 3.0)):
        bm_prism(bm, rect(cu + du - 1.0, cu + du + 1.0, cv + dv - 2.0, cv + dv + 2.0), f_rear, 5.5, 11.0, 0)
    blades = make_obj('_blades', bm, [M['metal']])
    return boolean(ob, blades, op='UNION')


def cartridge_port(cart, parent, M):
    """ROM cartridge socket deep in its slot: black body with a slit and two rows of 20 contacts."""
    u0, u1, _z0, _z1 = cart
    uc = (u0 + u1) / 2
    bm = bmesh.new()
    bm_prism(bm, rect(u0 + 4.0, u1 - 4.0, 7.5, 20.5), f_left, 30.0, 44.8, 0)
    ob = make_obj('port_cartridge', bm, [M['black']], parent, f_left(uc, 14.0, 30.0))
    boolean(ob, cutter([rect(u0 + 5.0, u1 - 5.0, 12.5, 15.5)], f_left, 29.0, 40.0, M['black']))
    bm = bmesh.new()
    for i in range(20):
        u = uc + (i - 9.5) * 2.54
        bm_prism(bm, rect(u - 0.5, u + 0.5, 12.2, 12.8), f_left, 31.5, 39.5, 0)
        bm_prism(bm, rect(u - 0.5, u + 0.5, 15.2, 15.8), f_left, 31.5, 39.5, 0)
    return boolean(ob, make_obj('_pads', bm, [M['metal']]), op='UNION')


# ------------------------------------------------------------------ materials (separate datablocks, bake later)
def srgb_to_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def material(name, hexcol, rough=0.65, metal=0.0, emit=0.0):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    h = hexcol.lstrip('#')
    rgb = [srgb_to_lin(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)]
    m.diffuse_color = (*rgb, 1.0)
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (*rgb, 1.0)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if emit:
        b.inputs['Emission Color'].default_value = (*rgb, 1.0)
        b.inputs['Emission Strength'].default_value = emit
    return m


# ------------------------------------------------------------------ build
def reset_scene():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    for blk in (bpy.data.meshes, bpy.data.materials, bpy.data.curves, bpy.data.cameras, bpy.data.lights):
        for d in list(blk):
            blk.remove(d)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 1.0
    global COLL
    for c in list(bpy.data.collections):          # factory-startup leaves an empty 'Collection'
        if c.name != 'atari_1040stf' and not c.all_objects:
            bpy.data.collections.remove(c)
    COLL = bpy.data.collections.get('atari_1040stf') or bpy.data.collections.new('atari_1040stf')
    if COLL.name not in sc.collection.children:
        sc.collection.children.link(COLL)


def build():
    reset_scene()
    M = dict(
        case=material('case', '#B8B8AA', 0.65),
        keycap=material('keycap', '#D6D5C4', 0.55),
        fkey=material('fkey', '#B8B8AA', 0.6),
        interior=material('dark_interior', '#141414', 0.8),
        metal=material('connector_metal', '#A8A8A8', 0.35, 1.0),
        black=material('connector_black', '#1C1C1C', 0.6),
        rocker=material('rocker_black', '#151515', 0.45),
        badge=material('badge_silver', '#9EA3AA', 0.35, 0.8),
        badge_blue=material('badge_blue', '#2A4FA0', 0.5),
        badge_dark=material('badge_dark', '#3A3A3A', 0.5),
        led_g=material('led_green', '#3C8C3C', 0.3),
        led_r=material('led_red', '#8C2A20', 0.3),
        rubber=material('rubber_feet', '#2A2A2A', 0.9),
        label=material('label_plate', '#8C8C88', 0.5, 0.3),
        screw=material('screw_metal', '#8A8A8A', 0.4, 1.0),
        print_white=material('print_white', '#E8E8E2', 0.5),
    )
    root = empty(PFX + 'Root')

    # ---------------- case: side profile extruded across the width
    prof = ([(0.0, 14.0), (35.0, FOOT), (290.0, FOOT)] +
            arc(285.0, 65.0, 5.0, 0, 90) + arc(164.0, 65.0, 5.0, 90, 180) +
            [(159.0, GROOVE_Z), (157.0, GROOVE_Z), (STRIP[2], STRIP[3]), (STRIP[0], STRIP[1]),
             (Y_KB_END, Z_KB_END), (0.0, Z_LIP)])
    case = prism_obj('case', [prof], f_side, -HW, HW, M['case'], parent=root)
    bev = case.modifiers.new('bevel', 'BEVEL')
    bev.width = 1.5 * MM
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(30)
    bev.use_clamp_overlap = True
    apply_mods(case)

    # seam groove (upper / lower shell parting line) along the front and both ends; at the rear the lower
    # shell carries the port wall up to the z 60 lip, so the z 17 line stops where the end blocks wrap round
    # the rear corners (C-shaped band, one simple polygon).
    e, k = 0.8, X_SEAM_REAR
    cband = [(k, HD + 5), (HW + 5, HD + 5), (HW + 5, -HD - 5), (-HW - 5, -HD - 5), (-HW - 5, HD + 5),
             (-k, HD + 5), (-k, HD - e), (-HW + e, HD - e), (-HW + e, -HD + e), (HW - e, -HD + e),
             (HW - e, HD - e), (k, HD - e)]
    boolean(case, cutter([cband], f_top, Z_SEAM - 0.4, Z_SEAM + 0.4, M['interior']))

    # F-key strip pocket: the strip is its own wedge part (STRIP_GAP all round it)
    boolean(case, cutter([offset(STRIP_PENT, STRIP_GAP)], f_side, -HW - 5, HW + 5, M['case']))

    # thin seams: strip / end-block gap down both ends, rear corner wraps + panel seam, keyboard side plate
    bm = bmesh.new()
    gy0, gy1 = STRIP_PENT[3][0] + STRIP_GAP - 0.05, 159.4
    tk = math.tan(TILT)
    for (x0, x1), (s0, s1) in ((((-HW - 2, -HW + 3.0)), (-HW - 2, -HW + 0.8)),
                               (((HW - 3.0, HW + 2)), (HW - 0.8, HW + 2))):
        bm_prism(bm, [(gy0, Z_SEAM + 1.0), (gy1, Z_SEAM + 1.0), (gy1, 75.0), (gy0, 75.0)], f_side, x0, x1)
        bm_prism(bm, [(2.0, Z_LIP - 5.3 + 2.0 * tk), (116.0, Z_LIP - 5.3 + 116.0 * tk),
                      (116.0, Z_LIP - 4.7 + 116.0 * tk), (2.0, Z_LIP - 4.7 + 2.0 * tk)], f_side, s0, s1)
    for u, z0 in ((k, Z_SEAM + 0.2), (-k, Z_SEAM + 0.2), (xr(256.0), FOOT + 2.0)):
        bm_prism(bm, rect(u - 0.4, u + 0.4, z0, 59.8), f_rear, -2.0, 0.8)
    boolean(case, make_obj('_cut', bm, [M['interior']]))

    # ---------------- keyboard wells (case-coloured walls)
    F4, F3, F2, B0 = s_f(4) - WELL_M, s_f(3), s_f(2), s_b(0) + WELL_M

    def ux(x0, u):
        return x0 + u * U

    main_well = offset([(ux(X_MAIN, 1.0), s_f(4)), (ux(X_MAIN, 13.0), s_f(4)), (ux(X_MAIN, 13.0), s_f(3)),
                        (ux(X_MAIN, 13.75), s_f(3)), (ux(X_MAIN, 13.75), s_f(2)),
                        (ux(X_MAIN, 15.25), s_f(2)), (ux(X_MAIN, 15.25), s_b(0)),
                        (ux(X_MAIN, 0.0), s_b(0)), (ux(X_MAIN, 0.0), s_f(3)), (ux(X_MAIN, 1.0), s_f(3))], WELL_M)
    cur_well = offset(rect(X_CUR, ux(X_CUR, 3), s_f(2), s_b(0)), WELL_M)
    num_well = offset(rect(X_NUM, ux(X_NUM, 4), s_f(4), s_b(0)), WELL_M)
    boolean(case, cutter([main_well, cur_well, num_well], dk, -WELL_D, 15.0, M['case']))

    # ---------------- F-key slots, badge recess, LED slots on the strip
    t0, t1 = t_strip(122.0), t_strip(142.0)
    fk_polys = []
    for k in range(10):
        x0 = xp(18.0) + 29.4 * k
        fk_polys.append([(x0, t0), (x0 + 26.0, t0), (x0 + 41.0, t1), (x0 + 15.0, t1)])
    bt0, bt1 = t_strip(142.5), t_strip(153.0)
    badge_poly = [(xp(358.0), bt0), (xp(450.0), bt0), (xp(460.0), bt1), (xp(368.0), bt1)]
    # strip wedge part: the pentagon prism across the full width, slots cut into it
    strip = prism_obj('fkey_strip', [STRIP_PENT], f_side, -HW, HW, M['case'], parent=root,
                      origin=(0.0, yf(137.5), 45.0))
    bev = strip.modifiers.new('bevel', 'BEVEL')
    bev.width = 1.2 * MM
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(30)
    bev.use_clamp_overlap = True
    apply_mods(strip)
    boolean(strip, cutter([offset(p, 0.6) for p in fk_polys], sf, -3.0, 6.0, M['case']))
    boolean(strip, cutter([badge_poly], sf, -0.8, 6.0, M['case']))
    # disk LED: in front of the "1040" print (TCD fig2 / fig4, measured against the strip ends: X 429-442)
    LED_DISK = (xp(435.5), t_strip(130.0))
    led_disk_poly = rrect(LED_DISK[0], LED_DISK[1], 11.0, 2.4, 0.8)
    boolean(strip, cutter([led_disk_poly], sf, -2.0, 6.0, M['interior']))
    led_pow_poly = rrect(xp(16.0), 14.0 / CT, 12.0, 2.4, 0.8)
    boolean(case, cutter([led_pow_poly], dk, -2.0, 6.0, M['interior']))

    # ---------------- hatch rib grooves (diagonal, rising to the right, ~4.5 mm pitch); they run out
    # through the rear edge (TCD fig6/fig7 show the scalloped rib ends from behind)
    fx0, fx1, fy0, fy1 = -222.0, 222.0, yr(102.0), HD + 3.0
    ang = math.radians(62.0)
    d = Vector((math.cos(ang), math.sin(ang)))
    nrm = Vector((-d.y, d.x))
    hw = 2.2 * math.sin(ang) / 2
    span = (fy1 - fy0) / math.tan(ang)
    polys = []
    x = fx0 - span - 5
    ym = (fy0 + fy1) / 2
    while x < fx1 + span + 5:
        c = Vector((x, ym))
        L = 120.0
        q = [c - d * L - nrm * hw, c + d * L - nrm * hw, c + d * L + nrm * hw, c - d * L + nrm * hw]
        p = clip_rect([(v.x, v.y) for v in q], fx0, fx1, fy0, fy1)
        if p:
            polys.append(p)
        x += 4.5
    boolean(case, cutter(polys, f_top, Z_TOP - 3.0, Z_TOP + 5.0, M['case']))

    # rear hatch lip line (rear face, z 60)
    boolean(case, cutter([rect(-HW - 2, HW + 2, 59.6, 60.4)], f_rear, -2.0, 0.8, M['case']))

    # ---------------- rear ports (pockets first, then inner pockets)
    # Heights from TCD fig6/fig7 scaled on the 25 mm C14 recess and the z 3 -> z 60 rear wall (7.5 px/mm):
    # D-subs z 22, DINs z 26, rocker and C14 z 38, reset z 18 (brief had ~38 E; photos put the row lower).
    rear = empty('rear_ports', root, (0, HD, 0))
    Z_DSUB = 22.0
    dsubs = [  # name, X_rear, flange w, D top width, D height, pocket w, pins top row, male, nut spacing
        ('port_modem', 50.0, 53.0, 38.96, 10.9, 56.0, 13, True, 47.04),
        ('port_printer', 111.0, 53.0, 38.96, 10.9, 56.0, 13, False, 47.04),
        ('port_hard_disk', 165.0, 40.0, 30.0, 10.9, 43.0, 10, False, 33.3),
    ]
    pk = []
    for d in dsubs:
        pk.append(rrect(xr(d[1]), Z_DSUB, d[5], 15.0, 1.0))
    dins = [  # name, X_rear, hole r, z, outer pins, inner pins, centre pin
        ('port_floppy', 204.0, 9.5, 26.0, 8, 5, True),
        ('port_monitor', 289.0, 10.0, 26.0, 8, 4, True),
    ]
    for d in dins:
        pk.append(circle(d[2], xr(d[1]), d[3], 40))
    ROCK = (xr(330.0), 38.0)
    IEC = (xr(392.0), 38.0)
    RESET = (xr(429.0), 18.0)
    BLANK = (xr(237.5), 26.0)
    pk.append(rrect(ROCK[0], ROCK[1], 34.0, 11.0, 0.8))
    pk.append(rrect(RESET[0], RESET[1], 9.0, 9.0, 0.8))
    boolean(case, cutter(pk, f_rear, -2.0, 10.0, M['interior']))
    # blank TV-out / Lo-Hi panel seat (case coloured) and IEC outer recess
    boolean(case, cutter([rect(BLANK[0] - 16.0, BLANK[0] + 16.0, BLANK[1] - 6.5, BLANK[1] + 6.5)], f_rear,
                         -2.0, 2.0, M['case']))
    boolean(case, cutter([rrect(IEC[0], IEC[1], 32.0, 25.0, 3.0)], f_rear, -2.0, 3.0, M['interior']))
    iec_in = [(-12.0, -8.0), (12.0, -8.0), (12.0, 4.0), (8.0, 8.0), (-8.0, 8.0), (-12.0, 4.0)]  # C14 outline
    iec_in = [(IEC[0] + u, IEC[1] + v) for u, v in iec_in]
    boolean(case, cutter([iec_in], f_rear, 2.0, 14.0, M['interior']))

    for name, X, fw, dw, dh, pw, ntop, male, nut in dsubs:
        dsub(name, xr(X), Z_DSUB, f_rear, rear, M, fw, dw, dh, ntop, male, nut)
    for name, X, r, z, no, ni, cpin in dins:
        din(name, xr(X), z, f_rear, rear, M, r - 1.4, r - 4.0, 3.0, din_pins(no, ni, cpin, r - 5.6, r - 7.8))
    prism_obj('blank_tv_panel', [rect(BLANK[0] - 15.5, BLANK[0] + 15.5, BLANK[1] - 6.0, BLANK[1] + 6.0)],
              f_rear, 0.3, 1.8, M['case'], rear, f_rear(BLANK[0], BLANK[1], 0))
    rocker(ROCK, rear, M)
    iec_inlet(IEC, iec_in, rear, M)
    prism_obj('reset_button', [rrect(RESET[0], RESET[1], 6.5, 6.5, 0.6)], f_rear, 1.5, 9.8, M['case'],
              rear, f_rear(RESET[0], RESET[1], 1.5))

    # ---------------- left end: stepped recess open at the bottom (TCD fig5: the end panel overhangs the
    # MIDI face; the cartridge slot opens to the underside, seen as the notch in the underside photo)
    left = empty('left_ports', root, (-HW, 0, 0))
    R0, R1, RZ = yr(125.0), yr(4.0), 28.5
    rec = [(R0, -1.0), (R1, -1.0)] + arc(R1 - 5.0, RZ - 5.0, 5.0, 0, 90) + arc(R0 + 5.0, RZ - 5.0, 5.0, 90, 180)
    boolean(case, cutter([rec], f_left, -2.0, 6.0, M['case']))
    midi = [('port_midi_out', yr(24.0)), ('port_midi_in', yr(46.0))]
    MZ = 20.0
    CART = (yr(121.0), yr(60.0), -1.0, 24.0)
    boolean(case, cutter([circle(6.75, u, MZ, 32) for _n, u in midi], f_left, 5.0, 16.0, M['interior']))
    boolean(case, cutter([rect(CART[0], CART[1], CART[2], CART[3])], f_left, 5.0, 45.0, M['interior']))
    midi_pins = [(3.0 * math.cos(math.radians(a)), 3.0 * math.sin(math.radians(a))) for a in (180, 225, 270, 315, 360)]
    for name, u in midi:
        din(name, u, MZ, f_left, left, M, 6.2, 4.4, 7.5, midi_pins)
    cartridge_port(CART, left, M)

    # ---------------- right end: floppy slot (Z-shaped bezel recess + 3 mm slit)
    flop = empty('floppy', root, (HW, yr(75.5), 50.0))
    FU, FZ = yr(123.0), 50.0          # slot front (model y) and centre height

    def fs(u, v):
        return (FU + u, FZ + v)
    boolean(case, cutter([[fs(0, -1.5), fs(95, -1.5), fs(95, 1.5), fs(0, 1.5)]], f_right, -2.0, 30.0,
                         M['interior']))
    boolean(case, cutter([[fs(49, 0), fs(95, 0), fs(95, 8.5), fs(56, 8.5)],
                          [fs(18, -12), fs(60, -12), fs(62, 0), fs(26, 0)]], f_right, -2.0, 4.5, M['interior']))
    bm = bmesh.new()
    bm_prism(bm, [fs(1, -1.3), fs(94, -1.3), fs(94, 1.3), fs(1, 1.3)], f_right, 27.0, 29.8, 0)
    make_obj('floppy_slot', bm, [M['black']], flop, f_right(FU + 47.5, FZ, 0))
    prism_obj('floppy_eject', [[fs(47, -10), fs(58, -10), fs(58, -3), fs(47, -3)]], f_right, 2.5, 4.3,
              M['black'], flop, f_right(FU + 52.5, FZ - 6.5, 2.5))

    # ---------------- underside. Positions re-checked against tcd1040stfm_fig11_label.jpg (a view from
    # below, so mirrored left-right) with a 4-point homography of the flat underside: front feet, label,
    # vent groups and the joystick bay come out within ~5-10 mm; the rear row on the model -x side is
    # unreliable (image corner), so the rear feet are mirrored and that side is kept clear of the
    # cartridge notch.
    under = empty('underside', root, (0, 0, FOOT))
    FEET = [('foot_rl', -HW + 14, HD - 10), ('foot_rr', HW - 14, HD - 10),
            ('foot_fl', -222.0, -96.0), ('foot_fr', 222.0, -96.0)]
    boolean(case, cutter([circle(6.5, x, y, 32) for _n, x, y in FEET], f_under, -2.0, 1.0, M['case']))
    for name, x, y in FEET:
        prism_obj(name, [circle(6.0, x, y, 32)], f_top, 0.0, FOOT + 0.8, M['rubber'], under, (x, y, 0))

    # vents: groups of slanted slots (50 deg, rising to the right in plan); x0..x1 = front-edge extent
    vang = math.radians(50.0)
    vpolys = []

    def vgroup(x0, x1, y0, y1, pitch=5.0, w=2.4):
        sh = (y1 - y0) / math.tan(vang)
        x = x0
        while x + w <= x1:
            vpolys.append([(x, y0), (x + w, y0), (x + w + sh, y1), (x + sh, y1)])
            x += pitch

    vgroup(-185.0, 173.0, 66.0, 96.0)      # rear group
    vgroup(-208.0, 176.0, -22.0, 8.0)      # middle group
    vgroup(-27.0, 79.0, -114.0, -86.0)     # front groups (they run onto the front chamfer)
    vgroup(-202.0, -57.0, -114.0, -86.0)
    boolean(case, cutter(vpolys, f_under, -2.0, 5.0, M['interior']))
    LABEL = rect(-105.0, 105.0, 12.0, 62.0)
    boolean(case, cutter([LABEL], f_under, -2.0, 1.0, M['case']))
    prism_obj('underside_label', [offset(LABEL, -0.3)], f_under, 0.3, 0.75, M['label'], under,
              f_under(0.0, 37.0, 0.3))

    # joystick bay: front-RIGHT (photo mirrored; P01 mouse cable exits right). Stepped L-shaped pocket:
    # wide rear part with the two DE9s in its vertical rear wall, narrower front part, and the boss that
    # carries the front-right foot eating its outer front corner (TCD fig10/fig11). Side walls drafted.
    BAY_Y, BAY_D = -40.0, 22.0
    bay_p = ccw([(140.0, -62.0), (172.0, -62.0), (172.0, -104.0), (210.0, -104.0), (210.0, -96.0)] +
                arc(222.0, -96.0, 12.0, 180, 90, 6)[1:] + [(229.0, -84.0), (229.0, BAY_Y), (140.0, BAY_Y)])
    mouth = offset(bay_p, 4.0 * 2.0 / BAY_D)
    floor = offset(bay_p, -4.0)
    for pp in (mouth, floor):           # the port wall stays vertical
        for i in (-2, -1):
            pp[i] = (pp[i][0], BAY_Y)
    bm = bmesh.new()
    bm_loft(bm, mouth, floor, f_under, -2.0, BAY_D)
    boolean(case, make_obj('_cut', bm, [M['case']]))
    bay = empty('joystick_bay', root, ((140.0 + 229.0) / 2, BAY_Y, FOOT + 16.5))

    def f_bay(u, v, h):     # bay rear wall, ports face the front (-y): h = depth toward the rear
        return Vector((u, BAY_Y + h, v))
    JOY = [('port_joystick_1', 205.0), ("port_mouse_0", 161.0)]
    JZ = FOOT + 13.5
    boolean(case, cutter([rrect(x, JZ, 32.0, 13.0, 1.2) for _n, x in JOY], f_bay, -2.0, 8.0, M['interior']))
    for name, x in JOY:
        dsub(name, x, JZ, f_bay, bay, M, 30.8, 16.9, 8.4, 5, True, None, wide_up=False)

    # screws: 7 square + 3 round (SM p46); rear/middle rows from the homography, one in the bay floor and one
    # on the front chamfer. (surface height above the case bottom, square?)
    SCREWS = [(51, 123, 0, True), (-64, 105, 0, True), (-31, 109, 0, True), (136, 120, 0, True),
              (-200, 118, 0, True), (210, 28, 0, True), (135, 28, 0, True),
              (168, 132, 0, False), (182, -80, BAY_D, False), (46, -127, 5.3, False)]
    cuts = []
    for x, y, hs, sq in SCREWS:
        cuts.append((rect(x - 3.5, x + 3.5, y - 3.5, y + 3.5) if sq else circle(4.0, x, y, 24), hs))
    bm = bmesh.new()
    for p, hs in cuts:
        bm_prism(bm, p, f_under, hs - 2.0 if hs == 0 else -2.0, hs + 5.0)
    boolean(case, make_obj('_cut', bm, [M['interior']]))
    screws = empty('screws', under, (0, 0, FOOT))
    for i, (x, y, hs, sq) in enumerate(SCREWS):
        prism_obj('screw_%02d' % (i + 1), [circle(2.8, x, y, 20)], f_under, hs + 4.0, hs + 4.8, M['screw'],
                  screws, f_under(x, y, hs + 4.0))

    # ---------------- keyboard
    kb = empty('keyboard', root)
    keys = []   # (name, x0, u, row, w, rows)
    row0 = ['esc', '1', '2', '3', '4', '5', '6', '7', '8', '9', '0', 'minus', 'equal', 'grave']
    for i, n in enumerate(row0):
        keys.append((n, X_MAIN, i, 0, 1, 1))
    keys.append(('backspace', X_MAIN, 14, 0, 1.25, 1))
    keys.append(('tab', X_MAIN, 0, 1, 1.5, 1))
    for i, n in enumerate('qwertyuiop'):
        keys.append((n, X_MAIN, 1.5 + i, 1, 1, 1))
    keys += [('bracket_l', X_MAIN, 11.5, 1, 1, 1), ('bracket_r', X_MAIN, 12.5, 1, 1, 1),
             ('delete', X_MAIN, 14.25, 1, 1, 1), ('control', X_MAIN, 0, 2, 1.75, 1)]
    for i, n in enumerate('asdfghjkl'):
        keys.append((n, X_MAIN, 1.75 + i, 2, 1, 1))
    keys += [('semicolon', X_MAIN, 10.75, 2, 1, 1), ('quote', X_MAIN, 11.75, 2, 1, 1),
             ('hash', X_MAIN, 14.25, 2, 1, 1), ('shift_l', X_MAIN, 0, 3, 1.25, 1),
             ('backslash', X_MAIN, 1.25, 3, 1, 1)]
    for i, n in enumerate(['z', 'x', 'c', 'v', 'b', 'n', 'm', 'comma', 'period', 'slash']):
        keys.append((n, X_MAIN, 2.25 + i, 3, 1, 1))
    keys += [('shift_r', X_MAIN, 12.25, 3, 1.5, 1), ('alternate', X_MAIN, 1.0, 4, 1.5, 1),
             ('space', X_MAIN, 2.5, 4, 9, 1), ('caps_lock', X_MAIN, 11.5, 4, 1.5, 1),
             ('help', X_CUR, 0, 0, 1.5, 1), ('undo', X_CUR, 1.5, 0, 1.5, 1),
             ('insert', X_CUR, 0, 1, 1, 1), ('up', X_CUR, 1, 1, 1, 1), ('clr_home', X_CUR, 2, 1, 1, 1),
             ('left', X_CUR, 0, 2, 1, 1), ('down', X_CUR, 1, 2, 1, 1), ('right', X_CUR, 2, 2, 1, 1)]
    numpad = [['paren_l', 'paren_r', 'slash', 'asterisk'], ['7', '8', '9', 'minus'],
              ['4', '5', '6', 'plus'], ['1', '2', '3']]
    for r, names in enumerate(numpad):
        for i, n in enumerate(names):
            keys.append(('kp_' + n, X_NUM, i, r, 1, 1))
    keys += [('kp_enter', X_NUM, 3, 3, 1, 2), ('kp_0', X_NUM, 0, 4, 2, 1), ('kp_period', X_NUM, 2, 4, 1, 1)]

    def key_mesh_rect(w, d, tilt, hc, dish, nx):
        """Sculpted keycap: tapered skirt, top tilted per row, cylindrical dish across the top."""
        bx0, bx1, by0, by1 = -w / 2 + KEY_GAP, w / 2 - KEY_GAP, -d / 2 + KEY_GAP, d / 2 - KEY_GAP
        tx0, tx1, ty0, ty1 = bx0 + KEY_TAPER, bx1 - KEY_TAPER, by0 + KEY_TAPER, by1 - KEY_TAPER
        tt, wt = math.tan(math.radians(tilt)), tx1 - tx0

        def ht(u, v):
            return hc + v * tt - dish * (1.0 - (2.0 * u / wt) ** 2)
        rb = [(bx0 + (bx1 - bx0) * i / nx, by0) for i in range(nx + 1)] + \
             [(bx0 + (bx1 - bx0) * i / nx, by1) for i in range(nx, -1, -1)]
        rt = [(tx0 + (tx1 - tx0) * i / nx, ty0) for i in range(nx + 1)] + \
             [(tx0 + (tx1 - tx0) * i / nx, ty1) for i in range(nx, -1, -1)]
        bm = bmesh.new()
        vb = [bm.verts.new(Vector((u, v, KEY_B)) * MM) for u, v in rb]
        vt = [bm.verts.new(Vector((u, v, ht(u, v))) * MM) for u, v in rt]
        n = len(vb)
        for i in range(n):
            bm.faces.new((vb[i], vb[(i + 1) % n], vt[(i + 1) % n], vt[i]))
        bm.faces.new(vb[::-1])
        for i in range(nx):
            bm.faces.new((vt[i], vt[i + 1], vt[n - 2 - i], vt[n - 1 - i]))
        return bm

    def key_mesh_poly(local, tilt, hc):
        """Non-rectangular cap (Return): same skirt, flat top tilted with the row."""
        tt = math.tan(math.radians(tilt))
        p0, p1 = ccw(offset(local, -KEY_GAP)), ccw(offset(local, -KEY_GAP - KEY_TAPER))
        bm = bmesh.new()
        vb = [bm.verts.new(Vector((u, v, KEY_B)) * MM) for u, v in p0]
        vt = [bm.verts.new(Vector((u, v, hc + v * tt)) * MM) for u, v in p1]
        n = len(vb)
        for i in range(n):
            bm.faces.new((vb[i], vb[(i + 1) % n], vt[(i + 1) % n], vt[i]))
        bm.faces.new(vb[::-1])
        bm.faces.new(vt)
        return bm

    KEYINFO = []

    def finish_key(name, bm, cx, cs):
        ob = make_obj('key_' + name, bm, [M['keycap']], None, smooth_angle=None)
        bv = ob.modifiers.new('bevel', 'BEVEL')
        bv.width = KEY_BEVEL * MM
        bv.segments = 2
        bv.limit_method = 'ANGLE'
        bv.angle_limit = math.radians(30)
        bv.use_clamp_overlap = True
        apply_mods(ob)
        ob.location = dk(cx, cs, 0.0) * MM
        ob.rotation_euler = (TILT, 0, 0)
        set_parent(ob, kb)
        return ob

    for name, x0, u, row, w, rows in keys:
        cx, cs = x0 + (u + w / 2) * U, (s_f(row + rows - 1) + s_b(row)) / 2
        tilt, hc = ROW_SCULPT[row] if rows == 1 else tuple(
            sum(ROW_SCULPT[r][i] for r in range(row, row + rows)) / rows for i in (0, 1))
        dish = 0.0 if name == 'space' else DISH
        finish_key(name, key_mesh_rect(w * U, rows * RP, tilt, hc, dish, 1 if dish == 0 else 6), cx, cs)
        inset = KEY_GAP + KEY_TAPER
        KEYINFO.append(dict(name=name, cx=cx, cs=cs, a0=-w * U / 2 + inset, b1=rows * RP / 2 - inset,
                            wt=w * U - 2 * inset, dt=rows * RP - 2 * inset, tilt=tilt, hc=hc))
    ret = [(ux(X_MAIN, 12.75), s_f(2)), (ux(X_MAIN, 14.25), s_f(2)), (ux(X_MAIN, 14.25), s_b(1)),
           (ux(X_MAIN, 13.5), s_b(1)), (ux(X_MAIN, 13.5), s_b(2)), (ux(X_MAIN, 12.75), s_b(2))]
    rcx, rcs = ux(X_MAIN, 13.5), (s_f(2) + s_b(1)) / 2
    rtilt, rhc = (ROW_SCULPT[1][0] + ROW_SCULPT[2][0]) / 2, (ROW_SCULPT[1][1] + ROW_SCULPT[2][1]) / 2
    finish_key('return', key_mesh_poly([(x - rcx, s - rcs) for x, s in ret], rtilt, rhc), rcx, rcs)
    inset = KEY_GAP + KEY_TAPER
    KEYINFO.append(dict(name='return', cx=rcx, cs=rcs, a0=ux(X_MAIN, 12.75) - rcx + inset,
                        b1=s_b(2) - rcs - inset, wt=1.5 * U - 2 * inset, dt=RP - 2 * inset, tilt=rtilt, hc=rhc))

    # F1-F10: parallelogram keys flush in the strip slots (top 0.6 mm below the strip surface)
    for k, p in enumerate(fk_polys):
        cx = sum(q[0] for q in p) / 4
        ct = sum(q[1] for q in p) / 4
        loc = [(x - cx, t - ct) for x, t in p]
        bm = bmesh.new()
        bm_prism(bm, loc, lambda u, v, h: Vector((u, v, h)), -2.8, -0.6, 0)
        ob = make_obj('key_f%d' % (k + 1), bm, [M['fkey']], kb)
        ob.location = sf(cx, ct, 0.0) * MM
        ob.rotation_euler = (PHI, 0, 0)

    # ---------------- badge plate + logos, LEDs
    badge = empty('badge', root, sf(xp(409.0), (bt0 + bt1) / 2, 0))
    prism_obj('badge_plate', [offset(badge_poly, -0.15)], sf, -0.55, -0.3, M['badge'], badge,
              sf(xp(409.0), (bt0 + bt1) / 2, -0.25))
    make_badge_art(badge, M, bt0, bt1)
    prism_obj('led_disk', [offset(led_disk_poly, -0.3)], sf, -1.8, -0.4, M['led_r'], root,
              sf(LED_DISK[0], LED_DISK[1], -0.4))
    prism_obj('led_power', [offset(led_pow_poly, -0.3)], dk, -1.8, -0.4, M['led_g'], root,
              dk(xp(16.0), 14.0 / CT, -0.4))

    # ---------------- topology clean-up after all the boolean passes (slivers, loose bits)
    for ob in COLL.objects:
        if ob.type == 'MESH':
            bm = bmesh.new()
            bm.from_mesh(ob.data)
            bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=bm.edges[:])   # 0.01 mm
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_edges], context='VERTS')
            bm.to_mesh(ob.data)
            bm.free()

    # ---------------- drawn decal sheets -> material projections
    make_decals(M, KEYINFO, fk_polys, LED_DISK, dict(rock=ROCK, iec=IEC, reset=RESET, zd=Z_DSUB, dsubs=dsubs,
                                                     dins=dins, midi=midi, mz=MZ, joy=JOY, bay_y=BAY_Y))

    # ---------------- bake bookkeeping (scripts/bake.py): atlas per part; LED lenses keep flat materials
    for ob in COLL.objects:
        if ob.type != 'MESH':
            continue
        n = ob.name
        if n in ('case', 'fkey_strip', 'blank_tv_panel', 'reset_button'):
            ob['atlas'] = 'case'
        elif n.startswith('key_'):
            ob['atlas'] = 'keys'
        else:
            ob['atlas'] = 'details'
        if n.startswith('led_'):
            ob['bake'] = 0
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)
    return {'objects': len(COLL.objects)}


def mesh_from_curve_objs(objs):
    """Evaluated meshes of curve / text objects -> list of (verts2d, faces) in their local XY."""
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for o in objs:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
        mw = o.matrix_world
        out.append(([(mw @ v.co).to_2d() for v in me.vertices], [list(p.vertices) for p in me.polygons]))
        bpy.data.meshes.remove(me)
    return out


def place_decal(name, parts, box, mat, parent, keep_aspect=True, italic=0.0, h0=-0.4, h1=-0.1):
    """Fit 2D mesh parts into box = (x0, x1, t0, t1) on the strip frame and extrude them h0..h1 along the
    strip normal (raised print: bottom sunk 0.15 mm into the badge plate, top 0.2 mm proud of it)."""
    xs = [v.x for vs, _f in parts for v in vs]
    ys = [v.y for vs, _f in parts for v in vs]
    mnx, mxx, mny, mxy = min(xs), max(xs), min(ys), max(ys)
    x0, x1, t0, t1 = box
    sx = (x1 - x0 - italic * (t1 - t0)) / (mxx - mnx)
    sy = (t1 - t0) / (mxy - mny)
    if keep_aspect:
        sx = sy = min(sx, sy)
    bm = bmesh.new()
    dropped = 0
    for vs, faces in parts:
        bv = []
        for v in vs:
            tt = t0 + (v.y - mny) * sy
            tx = x0 + (v.x - mnx) * sx + italic * (tt - t0)
            bv.append(bm.verts.new(sf(tx, tt, h0) * MM))
        for f in faces:
            try:
                bm.faces.new([bv[i] for i in f])
            except ValueError:
                dropped += 1
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)       # 0.01 mm: merges SVG/arc near-duplicates
    bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=bm.edges[:])
    for f in [f for f in bm.faces if f.calc_area() < 1e-9]:            # leftover slivers from curve fill
        bm.faces.remove(f)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    nrm = (sf(0, 0, 1) - sf(0, 0, 0)) * ((h1 - h0) * MM)
    ext = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
    bmesh.ops.translate(bm, vec=nrm, verts=[e for e in ext['geom'] if isinstance(e, bmesh.types.BMVert)])
    if dropped:
        print('decal %s: %d faces dropped' % (name, dropped))
    cx, ct = (x0 + x1) / 2, (t0 + t1) / 2
    return make_obj(name, bm, [mat], parent, sf(cx, ct, h0), smooth_angle=None)


def text_parts(body, font, size=10.0):
    cu = bpy.data.curves.new('_txt', 'FONT')
    cu.body = body
    cu.font = bpy.data.fonts.load(font, check_existing=True)
    cu.size = size
    o = bpy.data.objects.new('_txt', cu)
    COLL.objects.link(o)
    bpy.context.view_layer.update()
    parts = mesh_from_curve_objs([o])
    bpy.data.objects.remove(o)
    bpy.data.curves.remove(cu)
    return parts


def svg_parts(path, xmin=None, xmax=None):
    """Import an SVG as filled curves -> 2D mesh parts. xmin/xmax keep only the <path>s whose first
    point lies in that x range (used to pick letters out of reference/Atari_ST_logo-01.svg)."""
    import re, tempfile
    try:
        import addon_utils
        addon_utils.enable('io_curve_svg', default_set=False)
    except Exception:
        pass
    src = path
    if xmin is not None:
        txt = open(path).read()
        keep = []
        for m in re.finditer(r'<path[^>]*?d="M\s*([\d.]+)[^"]*"[^>]*/>', txt, re.S):
            if xmin <= float(m.group(1)) < xmax:
                keep.append(re.sub(r'class="[^"]*"', 'fill="#000000"', m.group(0)))
        vb = re.search(r'viewBox="([^"]+)"', txt).group(1)
        src = os.path.join(tempfile.gettempdir(), 'st1040_%d_%d.svg' % (xmin, xmax))
        with open(src, 'w') as f:
            f.write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="%s">%s</svg>' % (vb, ''.join(keep)))
    before = set(bpy.data.objects)
    bpy.ops.import_curve.svg(filepath=src)
    new = [o for o in bpy.data.objects if o not in before and o.type == 'CURVE']
    bpy.context.view_layer.update()
    parts = mesh_from_curve_objs(new)
    for o in new:
        cu = o.data
        bpy.data.objects.remove(o)
        bpy.data.curves.remove(cu)
    for c in list(bpy.data.collections):
        if c.name.lower().endswith('.svg'):
            bpy.data.collections.remove(c)
    if not parts or not any(p[1] for p in parts):
        raise RuntimeError('SVG gave no faces: ' + path)
    return parts




# ------------------------------------------------------------------ badge lettering (drawn glyph outlines)
def glyph_parts(text, stroke=1.5):
    """'1040' and 'F' drawn as polygons (height 10 units, condensed, as on the badge in TCD fig2/fig4,
    P29 and the brochure cover). Pieces touch but never overlap, so the extruded decal has no coplanar faces."""
    parts, x = [], 0.0

    def poly(pts, dx):
        parts.append(([Vector((px + dx, py)) for px, py in pts], [list(range(len(pts)))]))

    def ring(outer, inner, dx):
        n = len(outer)
        vs = [Vector((px + dx, py)) for px, py in outer] + [Vector((px + dx, py)) for px, py in inner]
        parts.append((vs, [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]))
    s = stroke
    for ch in text:
        if ch == '1':
            poly(rect(1.7, 1.7 + s, 0.0, 8.4), x)          # stem split where the flag meets it
            poly(rect(1.7, 1.7 + s, 8.4, 10.0), x)
            poly([(0.2, 7.4), (1.7, 8.4), (1.7, 10.0), (0.2, 8.9)], x)
            w = 1.7 + s
        elif ch == '0':
            w = 5.4
            ring(rrect(w / 2, 5.0, w, 10.0, w / 2, 6), rrect(w / 2, 5.0, w - 2 * s, 10.0 - 2 * 1.3, w / 2 - s, 6), x)
        elif ch == '4':
            st = 3.6
            b0, b1 = 2.3, 2.3 + s                          # pieces split so every shared edge is whole
            for y0, y1 in ((0.0, b0), (b0, b1), (b1, 7.6), (7.6, 10.0)):
                poly(rect(st, st + s, y0, y1), x)
            poly(rect(0.0, 1.7, b0, b1), x)
            poly(rect(1.7, st, b0, b1), x)
            poly(rect(st + s, st + s + 0.8, b0, b1), x)
            poly([(0.0, b1), (1.7, b1), (st, 7.6), (st, 10.0)], x)
            w = st + s + 0.8
        elif ch == 'F':
            sb = 1.3
            for y0, y1 in ((0.0, 4.6), (4.6, 5.9), (5.9, 8.6), (8.6, 10.0)):
                poly(rect(0.0, sb, y0, y1), x)
            poly(rect(sb, 5.2, 8.6, 10.0), x)
            poly(rect(sb, 4.4, 4.6, 5.9), x)
            w = 5.2
        x += w + 0.9
    return parts


def make_badge_art(badge, M, bt0, bt1):
    """Badge print, all as thin raised decals on the badge plate (positions from rectified P19):
    Fuji = reference/AtariFuji.svg; ATARI wordmark and the heavy 'ST' = letter paths taken from
    reference/Atari_ST_logo-01.svg; '1040' and the superscript F are drawn glyph outlines (glyph_parts)."""
    pad = 1.6
    t0, t1 = bt0 + pad, bt1 - pad
    place_decal('badge_fuji', svg_parts(FUJI_SVG), (xp(363.5), xp(371.5), t0, t1), M['badge_blue'], badge)
    place_decal('badge_atari', svg_parts(ST_SVG, 1000, 2800), (xp(372.5), xp(398.0), t0, t1),
                M['badge_blue'], badge, keep_aspect=False)
    place_decal('badge_1040', glyph_parts('1040'), (xp(421.5), xp(438.3), t0, t1), M['badge_dark'], badge,
                keep_aspect=False, italic=0.12)
    place_decal('badge_st', svg_parts(ST_SVG, 2800, 4000), (xp(439.0), xp(450.5), t0, t1),
                M['badge_dark'], badge, keep_aspect=False, italic=0.3)
    place_decal('badge_f', glyph_parts('F', 1.3), (xp(451.3), xp(453.4), t1 - 2.9, t1),
                M['badge_dark'], badge, keep_aspect=False, italic=0.12)


# ------------------------------------------------------------------ decal sheets (drawn, rendered flat)
def lin(hexcol):
    h = hexcol.lstrip('#')
    return tuple(srgb_to_lin(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4))


class Sheet:
    """A flat 2D layout (mm, u right / v up from the sheet centre) rendered top-down with Workbench (flat
    object colours, transparent film) into a PNG. Everything on it is vector text or drawn polygons."""

    def __init__(self, name, w, h, ppm):
        self.name, self.w, self.h = name, w, h
        sc = bpy.data.scenes.new('_sheet_' + name)
        self.sc = sc
        sc.render.engine = 'BLENDER_WORKBENCH'
        sh = sc.display.shading
        sh.light = 'FLAT'
        sh.color_type = 'OBJECT'
        for a in ('show_specular_highlight', 'show_cavity', 'show_shadows', 'show_object_outline'):
            if hasattr(sh, a):
                setattr(sh, a, False)
        sc.display.render_aa = '16'
        sc.render.film_transparent = True
        sc.view_settings.view_transform = 'Standard'
        sc.view_settings.look = 'None'
        sc.render.resolution_x, sc.render.resolution_y = int(round(w * ppm)), int(round(h * ppm))
        sc.render.resolution_percentage = 100
        im = sc.render.image_settings
        im.file_format, im.color_mode, im.color_depth = 'PNG', 'RGBA', '8'
        cd = bpy.data.cameras.new('_sheet_cam')
        cd.type, cd.ortho_scale, cd.clip_start, cd.clip_end = 'ORTHO', max(w, h), 0.1, 1000.0
        cam = bpy.data.objects.new('_sheet_cam', cd)
        cam.location = (0.0, 0.0, 100.0)
        sc.collection.objects.link(cam)
        sc.camera = cam
        self.objs, self.data = [cam], [cd]

    def _add(self, ob, color, z):
        ob.color = (*lin(color), 1.0)
        ob.location.z = z
        self.sc.collection.objects.link(ob)
        self.objs.append(ob)

    def mesh(self, polys, color, z=0.0, rings=()):
        bm = bmesh.new()
        for p in polys:
            try:
                bm.faces.new([bm.verts.new((u, v, 0.0)) for u, v in p])
            except ValueError:
                pass
        for outer, inner in rings:
            n = len(outer)
            a = [bm.verts.new((u, v, 0.0)) for u, v in outer]
            b = [bm.verts.new((u, v, 0.0)) for u, v in inner]
            for i in range(n):
                bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
        me = bpy.data.meshes.new('_sheet_mesh')
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new('_sheet_mesh', me)
        self.data.append(me)
        self._add(ob, color, z)

    def stroke(self, pts, wd, color, closed=False, z=0.0):
        polys, n = [], len(pts)
        for i in range(n if closed else n - 1):
            a, b = Vector(pts[i]), Vector(pts[(i + 1) % n])
            d = (b - a).normalized()
            nn = Vector((-d.y, d.x)) * (wd / 2)
            a, b = a - d * (wd / 2), b + d * (wd / 2)
            polys.append([tuple(a - nn), tuple(b - nn), tuple(b + nn), tuple(a + nn)])
        self.mesh(polys, color, z)

    def ring(self, cx, cy, r_out, r_in, color, z=0.0, n=40):
        self.mesh([], color, z, rings=[(circle(r_out, cx, cy, n), circle(r_in, cx, cy, n))])

    def text(self, s, u, v, size, color, font=FONT_REG, ax='LEFT', sy=1.0, shear=0.0, z=0.0, rot=0.0):
        cu = bpy.data.curves.new('_sheet_txt', 'FONT')
        cu.body = s
        cu.font = bpy.data.fonts.load(font, check_existing=True)
        cu.size = size
        cu.align_x = ax
        cu.align_y = 'TOP_BASELINE'
        cu.shear = shear
        ob = bpy.data.objects.new('_sheet_txt', cu)
        ob.location = (u, v, z)
        ob.scale = (1.0, sy, 1.0)
        ob.rotation_euler = (0.0, 0.0, rot)
        self.data.append(cu)
        self._add(ob, color, z)

    def parts(self, parts, box, color, z=0.0):
        xs = [p.x for vs, _f in parts for p in vs]
        ys = [p.y for vs, _f in parts for p in vs]
        u0, u1, v0, v1 = box
        k = min((u1 - u0) / (max(xs) - min(xs)), (v1 - v0) / (max(ys) - min(ys)))
        bm = bmesh.new()
        for vs, faces in parts:
            bv = [bm.verts.new((u0 + (p.x - min(xs)) * k, v0 + (p.y - min(ys)) * k, 0.0)) for p in vs]
            for f in faces:
                try:
                    bm.faces.new([bv[i] for i in f])
                except ValueError:
                    pass
        me = bpy.data.meshes.new('_sheet_mesh')
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new('_sheet_mesh', me)
        self.data.append(me)
        self._add(ob, color, z)

    def render(self):
        os.makedirs(SRC, exist_ok=True)
        path = SRC + '/st1040_' + self.name + '.png'
        self.sc.render.filepath = path
        bpy.ops.render.render(write_still=True, scene=self.sc.name)
        for ob in self.objs:
            bpy.data.objects.remove(ob)
        for d in self.data:
            if isinstance(d, bpy.types.Mesh):
                bpy.data.meshes.remove(d)
            elif isinstance(d, bpy.types.Camera):
                bpy.data.cameras.remove(d)
            else:
                bpy.data.curves.remove(d)
        bpy.data.scenes.remove(self.sc)
        return path


# ---- drawn icons (u, v = centre; s = nominal size, mm)
def icon_floppy(sh, u, v, s, col, z=0.0, lw=0.45):
    c = s * 0.18
    sh.stroke([(u - s / 2, v - s / 2), (u + s / 2, v - s / 2), (u + s / 2, v + s / 2 - c),
               (u + s / 2 - c, v + s / 2), (u - s / 2, v + s / 2)], lw, col, closed=True, z=z)
    sh.stroke(rect(u - s * 0.22, u + s * 0.22, v + s * 0.12, v + s / 2), lw, col, closed=True, z=z)
    sh.mesh([rect(u + s * 0.04, u + s * 0.14, v + s * 0.2, v + s * 0.42)], col, z)
    sh.stroke(rect(u - s * 0.32, u + s * 0.32, v - s / 2, v - s * 0.08), lw, col, closed=True, z=z)


def icon_cube(sh, u, v, s, col, z=0.0, lw=0.45):
    hx = hexagon(s / 2, u, v, math.pi / 2)
    sh.stroke(hx, lw, col, closed=True, z=z)
    for i in (1, 3, 5):
        sh.stroke([(u, v), hx[i]], lw, col, z=z)


def icon_phone(sh, u, v, s, col, z=0.0, lw=0.7):
    pts = arc(u + s * 0.2, v + s * 0.2, s * 0.5, 160, 290, 10)
    sh.stroke(pts, lw, col, z=z)
    for px, py in (pts[0], pts[-1]):
        sh.mesh([circle(lw * 1.1, px, py, 12)], col, z)


def icon_printer(sh, u, v, s, col, z=0.0, lw=0.45):
    sh.stroke(rect(u - s / 2, u + s / 2, v - s * 0.4, v + s * 0.05), lw, col, closed=True, z=z)
    sh.stroke([(u - s * 0.3, v + s * 0.05), (u - s * 0.3, v + s * 0.45), (u + s * 0.3, v + s * 0.45),
               (u + s * 0.3, v + s * 0.05)], lw, col, z=z)
    sh.stroke([(u - s * 0.3, v - s * 0.2), (u + s * 0.3, v - s * 0.2)], lw, col, z=z)
    sh.mesh([circle(s * 0.06, u + s * 0.38, v - s * 0.3, 10)], col, z)


def icon_hdd(sh, u, v, s, col, z=0.0, lw=0.45):
    sh.stroke(rect(u - s / 2, u + s / 2, v - s * 0.35, v + s * 0.35), lw, col, closed=True, z=z)
    sh.ring(u - s * 0.05, v + s * 0.02, s * 0.22, s * 0.22 - lw, col, z)
    sh.mesh([circle(s * 0.05, u + s * 0.34, v - s * 0.22, 10)], col, z)


def icon_joystick(sh, u, v, s, col, z=0.0, lw=0.4):
    sh.mesh([[(u - s * 0.4, v - s * 0.3), (u + s * 0.4, v - s * 0.3), (u + s * 0.25, v - s * 0.12),
              (u - s * 0.25, v - s * 0.12)]], col, z)
    sh.stroke([(u - s * 0.45, v - s * 0.42), (u + s * 0.45, v - s * 0.42)], lw, col, z=z)
    sh.stroke([(u, v - s * 0.12), (u, v + s * 0.3)], lw, col, z=z)
    sh.mesh([circle(s * 0.13, u, v + s * 0.36, 16)], col, z)


def icon_mouse(sh, u, v, s, col, z=0.0, lw=0.45):
    sh.stroke(rrect(u, v, s * 0.45, s * 0.7, s * 0.2, 3), lw, col, closed=True, z=z)
    sh.stroke([(u - s * 0.22, v + s * 0.12), (u + s * 0.22, v + s * 0.12)], lw, col, z=z)
    sh.stroke([(u, v + s * 0.12), (u, v + s * 0.35)], lw, col, z=z)


def icon_midi(sh, u, v, s, col, out, z=0.0, lw=0.4):
    nu = u - s * 0.42
    sh.mesh([[(nu - s * 0.14 + s * 0.12 * math.cos(a), v - s * 0.32 + s * 0.08 * math.sin(a))
              for a in [2 * math.pi * i / 12 for i in range(12)]]], col, z)
    sh.stroke([(nu - s * 0.03, v - s * 0.3), (nu - s * 0.03, v + s * 0.35), (nu + s * 0.12, v + s * 0.2)], lw, col, z=z)
    bu = u + s * 0.22
    sh.stroke(rect(bu - s * 0.28, bu + s * 0.28, v - s * 0.28, v + s * 0.28), lw, col, closed=True, z=z)
    a0, a1 = (bu - s * 0.15, bu + s * 0.2) if not out else (bu + s * 0.15, bu - s * 0.2)
    sh.stroke([(a0 - (s * 0.25 if not out else -s * 0.25), v), (a1, v)], lw, col, z=z)
    d = 1 if a1 > a0 else -1
    sh.mesh([[(a1 + d * s * 0.12, v), (a1 - d * 0.02, v + s * 0.12), (a1 - d * 0.02, v - s * 0.12)]], col, z)


# ---- projections into the materials
def proj_nodes(nt, geom, spec):
    """Planar projection of a decal sheet: world position -> sheet UV; alpha masked to faces facing the sheet."""
    N = nt.nodes.new
    sub = N('ShaderNodeVectorMath')
    sub.operation = 'SUBTRACT'
    nt.links.new(geom.outputs['Position'], sub.inputs[0])
    sub.inputs[1].default_value = Vector(spec['c']) * MM
    uv = []
    for axis, size in ((spec['r'], spec['w']), (spec['up'], spec['h'])):
        dot = N('ShaderNodeVectorMath')
        dot.operation = 'DOT_PRODUCT'
        nt.links.new(sub.outputs[0], dot.inputs[0])
        dot.inputs[1].default_value = axis
        ma = N('ShaderNodeMath')
        ma.operation = 'MULTIPLY_ADD'
        nt.links.new(dot.outputs['Value'], ma.inputs[0])
        ma.inputs[1].default_value = 1.0 / (size * MM)
        ma.inputs[2].default_value = 0.5
        uv.append(ma)
    comb = N('ShaderNodeCombineXYZ')
    nt.links.new(uv[0].outputs[0], comb.inputs[0])
    nt.links.new(uv[1].outputs[0], comb.inputs[1])
    tex = N('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(spec['img'], check_existing=True)
    tex.image.colorspace_settings.name = 'sRGB'
    tex.extension = 'CLIP'
    tex.interpolation = 'Linear'
    nt.links.new(comb.outputs[0], tex.inputs['Vector'])
    face = N('ShaderNodeVectorMath')
    face.operation = 'DOT_PRODUCT'
    nt.links.new(geom.outputs['Normal'], face.inputs[0])
    face.inputs[1].default_value = spec['axis']
    gt = N('ShaderNodeMath')
    gt.operation = 'GREATER_THAN'
    nt.links.new(face.outputs['Value'], gt.inputs[0])
    gt.inputs[1].default_value = spec.get('thr', 0.6)
    a = N('ShaderNodeMath')
    a.operation = 'MULTIPLY'
    nt.links.new(tex.outputs['Alpha'], a.inputs[0])
    nt.links.new(gt.outputs[0], a.inputs[1])
    return tex.outputs['Color'], a.outputs[0]


def wire_material(mat, prints=(), embosses=(), grain=0.15, grain_scale=1500.0, ink_rough=0.45):
    """Base colour/roughness with printed sheets mixed in; Bump (grain + moulded emboss sheets) straight into
    the BSDF Normal, so scripts/bake.py can bake the relief as height (0.2 mm per unit)."""
    nt = mat.node_tree
    N = nt.nodes.new
    p = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    geom = N('ShaderNodeNewGeometry')
    col_sock, rough_sock = None, None
    base = tuple(p.inputs['Base Color'].default_value)
    r0 = p.inputs['Roughness'].default_value
    for spec in prints:
        c, a = proj_nodes(nt, geom, spec)
        mix = N('ShaderNodeMix')
        mix.data_type = 'RGBA'
        nt.links.new(a, mix.inputs[0])
        if col_sock is None:
            mix.inputs[6].default_value = base
        else:
            nt.links.new(col_sock, mix.inputs[6])
        nt.links.new(c, mix.inputs[7])
        col_sock = mix.outputs[2]
        rm = N('ShaderNodeMath')
        rm.operation = 'MULTIPLY_ADD'
        nt.links.new(a, rm.inputs[0])
        rm.inputs[1].default_value = ink_rough - r0
        if rough_sock is None:
            rm.inputs[2].default_value = r0
        else:
            nt.links.new(rough_sock, rm.inputs[2])
        rough_sock = rm.outputs[0]
    if col_sock is not None:
        nt.links.new(col_sock, p.inputs['Base Color'])
        nt.links.new(rough_sock, p.inputs['Roughness'])
    noise = N('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = grain_scale
    noise.inputs['Detail'].default_value = 2.0
    nt.links.new(geom.outputs['Position'], noise.inputs['Vector'])
    hgt = N('ShaderNodeMath')
    hgt.operation = 'MULTIPLY_ADD'
    nt.links.new(noise.outputs['Fac'], hgt.inputs[0])
    hgt.inputs[1].default_value = grain
    hgt.inputs[2].default_value = -0.5 * grain
    h_sock = hgt.outputs[0]
    for spec in embosses:
        _c, a = proj_nodes(nt, geom, spec)
        add = N('ShaderNodeMath')            # moulding relief: 1.5 units = 0.3 mm
        add.operation = 'MULTIPLY_ADD'
        nt.links.new(a, add.inputs[0])
        add.inputs[1].default_value = 1.5
        nt.links.new(h_sock, add.inputs[2])
        h_sock = add.outputs[0]
    bump = N('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 1.0
    bump.inputs['Distance'].default_value = 0.0002
    nt.links.new(h_sock, bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], p.inputs['Normal'])


def make_decals(M, KEYINFO, fk_polys, led_disk, P):
    INK, FINK, EMB = '#2A2824', '#6A6862', '#FFFFFF'
    specs = {}

    # ---- top: key legends (printed) + F1-F10 (printed). Sheet u = x, v = y (plan).
    sh = Sheet('top_print', 480.0, 296.0, 16)
    LEG = {'esc': ('W', 'Esc'), 'backspace': ('W', 'Backspace'), 'tab': ('W', 'Tab'), 'delete': ('W', 'Delete'),
           'control': ('W', 'Control'), 'return': ('W', 'Return'), 'shift_l': ('W', 'Shift'),
           'shift_r': ('W', 'Shift'), 'alternate': ('W', 'Alternate'), 'caps_lock': ('W', 'CapsLock'),
           'help': ('W', 'Help'), 'undo': ('W', 'Undo'), 'insert': ('W', 'Insert'), 'clr_home': ('W', 'Clr\nHome'),
           'kp_enter': ('W', 'Enter'), 'up': ('A', 90), 'down': ('A', 270), 'left': ('A', 180), 'right': ('A', 0),
           'minus': ('D', '_', '-'), 'equal': ('D', '+', '='), 'grave': ('D', '¬', '`'),
           'bracket_l': ('D', '{', '['), 'bracket_r': ('D', '}', ']'), 'semicolon': ('D', ':', ';'),
           'quote': ('D', '@', "'"), 'hash': ('D', '~', '#'), 'backslash': ('D', '|', '\\'),
           'comma': ('D', '<', ','), 'period': ('D', '>', '.'), 'slash': ('D', '?', '/')}
    for d, t in zip('1234567890', '!"£$%^&*()'):
        LEG[d] = ('D', t, d)
    for c in 'qwertyuiopasdfghjklzxcvbnm':
        LEG[c] = ('L', c.upper())
    for n, t in (('paren_l', '('), ('paren_r', ')'), ('slash', '/'), ('asterisk', '*'), ('minus', '–'),
                 ('plus', '+'), ('period', '.')) + tuple((d, d) for d in '0123456789'):
        LEG['kp_' + n] = ('N', t)
    cap = 0.557   # measured Arial cap height / font size in Blender
    # legend sizes (font size in mm; cap height = 0.557 x size). Enlarged after review so they read at
    # overview distance; word legends shrink to fit the keytop if needed.
    SZ_L, SZ_N, SZ_NSYM, SZ_D, SZ_W, SZ_F = 11.0, 7.6, 8.6, 6.4, 4.8, 4.4

    def fit_w(txt, sz, room):
        xs = [p.x for vs, _f in text_parts(txt, FONT_REG, sz) for p in vs]
        w = max(xs) - min(xs) if xs else 0.0
        return sz if w <= room else sz * room / w

    for k in KEYINFO:
        spec = LEG.get(k['name'])
        if spec is None:
            continue
        tt = math.tan(math.radians(k['tilt']))

        def kp(a, b):
            q = dk(k['cx'] + a, k['cs'] + b, k['hc'] + b * tt)
            return q.x, q.y
        a0, b1, dt, wt = k['a0'], k['b1'], k['dt'], k['wt']
        sy = math.cos(TILT + math.radians(k['tilt']))
        kind = spec[0]
        if kind == 'L':
            sz = SZ_L
            sh.text(spec[1], *kp(a0 + 1.6, b1 - 1.4 - cap * sz), sz, INK, sy=sy)
        elif kind == 'N':
            sz = SZ_N if spec[1] not in '*–+' else SZ_NSYM
            sh.text(spec[1], *kp(a0 + 1.7, b1 - 1.5 - cap * SZ_N), sz, INK, sy=sy)
        elif kind == 'D':
            sz = SZ_D
            sh.text(spec[1], *kp(a0 + 1.8, b1 - 1.4 - cap * sz), sz, INK, sy=sy)
            sh.text(spec[2], *kp(a0 + 1.8, b1 - dt + 1.7), sz, INK, sy=sy)
        elif kind == 'W':
            sz = fit_w(spec[1], SZ_W, wt - 2.4)
            sh.text(spec[1], *kp(a0 + 1.2, b1 - 1.2 - cap * sz), sz, INK, sy=sy)
        elif kind == 'A':
            ang = math.radians(spec[1])
            ca, sa = math.cos(ang), math.sin(ang)
            cxa, cyb = a0 + wt * 0.42, b1 - 4.2

            def rot(px, py):
                return kp(cxa + px * ca - py * sa, cyb + px * sa + py * ca)
            L, hl, hw, sw = 7.0, 2.5, 1.5, 0.42
            sh.mesh([[rot(-L / 2, -sw), rot(L / 2 - hl, -sw), rot(L / 2 - hl, sw), rot(-L / 2, sw)],
                     [rot(L / 2 - hl - 0.05, -hw), rot(L / 2, 0.0), rot(L / 2 - hl - 0.05, hw)]], INK)
    for i, p in enumerate(fk_polys):
        x0, t1 = p[0][0], p[2][1]
        q = sf(x0 + 15.0 + 5.0, t1 - 1.6 - cap * SZ_F, -0.6)
        sh.text('F%d' % (i + 1), q.x, q.y, SZ_F, FINK, sy=CP)
    specs['top_print'] = dict(img=sh.render(), c=(0.0, 0.0, 0.0), r=(1, 0, 0), up=(0, 1, 0), w=480.0, h=296.0,
                              axis=(0, 0, 1), thr=0.7)

    # ---- small moulded floppy icon on the strip, right of the disk LED (TCD fig2/fig4)
    q = sf(xp(458.0), t_strip(130.5), 0.0)
    sh = Sheet('strip_emboss', 16.0, 16.0, 24)
    icon_floppy(sh, 0.0, 0.0, 4.6, EMB, lw=0.45)
    specs['strip_emboss'] = dict(img=sh.render(), c=(q.x, q.y, q.z), r=(1, 0, 0), up=(0, 1, 0), w=16.0, h=16.0,
                                 axis=(0, 0, 1), thr=0.7)

    # ---- rear: moulded icons and labels (TCD fig6/fig7). u = X_rear - 237.5, v = z - 36.
    sh = Sheet('rear_emboss', 480.0, 72.0, 12)

    def ru(X):
        return X - HW
    for txt, X in (('Modem', 50.0), ('Printer', 111.0), ('Hard Disk', 165.0), ('Floppy Disk', 204.0),
                   ('Monitor', 289.0), ('Power', 330.0), ('Power', 392.0), ('Reset', 429.0)):
        sh.text(txt, ru(X), 7.4 - 36.0, 3.3, EMB, font=FONT_BOLD, ax='CENTER')
    vi = 46.0 - 36.0
    icon_phone(sh, ru(50.0), vi, 6.0, EMB)
    icon_printer(sh, ru(111.0), vi, 6.0, EMB)
    icon_hdd(sh, ru(165.0), vi, 6.0, EMB)
    icon_floppy(sh, ru(204.0), vi, 5.5, EMB)
    icon_cube(sh, ru(289.0), vi, 6.0, EMB)
    sh.ring(ru(315.0), 27.3 - 36.0, 1.2, 0.8, EMB)
    sh.mesh([rect(ru(345.0) - 0.2, ru(345.0) + 0.2, 27.3 - 36.0 - 1.2, 27.3 - 36.0 + 1.2)], EMB)
    sh.stroke([(ru(392.0) - 3.0 + 6.0 * i / 16, 19.5 - 36.0 + 0.8 * math.sin(2 * math.pi * i / 16))
               for i in range(17)], 0.4, EMB)
    for du in (-1.0, 1.0):
        sh.mesh([[(ru(429.0) + du - 1.2, 41.5 - 36.0), (ru(429.0) + du - 0.6, 41.5 - 36.0),
                  (ru(429.0) + du + 1.2, 44.5 - 36.0), (ru(429.0) + du + 0.6, 44.5 - 36.0)]], EMB)
    specs['rear_emboss'] = dict(img=sh.render(), c=(0.0, HD, 36.0), r=(-1, 0, 0), up=(0, 0, 1), w=480.0, h=72.0,
                                axis=(0, 1, 0))

    # ---- left end: Out / MIDI / In mouldings under the MIDI sockets (TCD fig5). u = -y, v = z - 36.
    sh = Sheet('left_emboss', 296.0, 72.0, 12)
    (_n0, y_out), (_n1, y_in) = P['midi']
    vb = 7.6 - 36.0
    sh.text('Out', -y_out - 10.5, vb, 2.8, EMB, font=FONT_BOLD, ax='CENTER')
    sh.text('Midi', (-y_out - y_in) / 2, vb, 2.8, EMB, font=FONT_BOLD, ax='CENTER')
    sh.text('In', -y_in + 9.0, vb, 2.8, EMB, font=FONT_BOLD, ax='CENTER')
    icon_midi(sh, -y_out, vb + 1.0, 4.0, EMB, out=True)
    icon_midi(sh, -y_in, vb + 1.0, 4.0, EMB, out=False)
    specs['left_emboss'] = dict(img=sh.render(), c=(-HW, 0.0, 36.0), r=(0, -1, 0), up=(0, 0, 1), w=296.0, h=72.0,
                                axis=(-1, 0, 0))

    # ---- right end: floppy icon behind the slot (TCD fig4, SM fig 1.3b "Disk Drive")
    sh = Sheet('right_emboss', 16.0, 16.0, 24)
    icon_floppy(sh, 0.0, 0.0, 5.0, EMB, lw=0.45)
    specs['right_emboss'] = dict(img=sh.render(), c=(HW, 129.0, 57.0), r=(0, 1, 0), up=(0, 0, 1), w=16.0,
                                 h=16.0, axis=(1, 0, 0))

    # ---- underside: joystick / mouse icons + port numbers by the bay. u = -(x - 184), v = y + 30.
    sh = Sheet('bottom_emboss', 100.0, 30.0, 16)
    (_j, xj), (_m, xm) = P['joy']
    icon_joystick(sh, -(xj - 184.0), 3.0, 5.0, EMB)
    icon_joystick(sh, -(xm - 184.0) - 3.2, 3.0, 5.0, EMB)
    icon_mouse(sh, -(xm - 184.0) + 3.2, 3.0, 5.0, EMB)
    sh.text('1', -(xj - 184.0), -6.0, 2.8, EMB, font=FONT_BOLD, ax='CENTER')
    sh.text('0', -(xm - 184.0), -6.0, 2.8, EMB, font=FONT_BOLD, ax='CENTER')
    specs['bottom_emboss'] = dict(img=sh.render(), c=(184.0, -30.0, 0.0), r=(-1, 0, 0), up=(0, 1, 0), w=100.0,
                                  h=30.0, axis=(0, 0, -1))

    # ---- rating label artwork (printed; layout after fig9/fig11, text redrawn, STF not STFM)
    sh = Sheet('label_print', 212.0, 52.0, 24)
    PL, WH, DK = '#8F908C', '#F2F2EE', '#202020'
    sh.mesh([rect(-106.0, 106.0, -26.0, 26.0)], PL, z=0.0)
    sh.parts(svg_parts(FUJI_SVG), (-100.0, -93.0, 14.0, 22.0), WH, z=0.1)
    sh.parts(svg_parts(ST_SVG, 1000, 2800), (-91.5, -64.0, 15.0, 21.0), WH, z=0.1)
    sh.text('220/240V ~ 50Hz', 8.0, 17.0, 2.6, WH, z=0.1)
    sh.text('0.5A', 62.0, 17.0, 2.6, WH, z=0.1)
    sh.text('ATARI 1040STF', -100.0, 7.5, 3.8, WH, font=FONT_BOLD, z=0.1)
    sh.stroke(rect(-100.0, -64.0, -9.0, 3.5), 0.4, WH, closed=True, z=0.1)
    sh.text('ATARI CORP.\nMADE IN TAIWAN', -98.5, 0.0, 2.3, WH, font=FONT_BOLD, z=0.1)
    sh.mesh([rect(-12.0, 100.0, 4.5, 10.0)], WH, z=0.1)
    sh.text('CAUTION', -10.0, 6.3, 2.6, DK, z=0.2)
    sh.text('WARNING', 40.0, 6.3, 2.6, DK, z=0.2)
    sh.text('To prevent electrical shock, do not\nremove cover. Refer servicing to\nqualified service personnel.',
            -12.0, 0.6, 2.1, DK, z=0.1)
    sh.text('ATARI CORP. SUNNYVALE, CA. 94086', 38.0, -11.5, 2.5, DK, z=0.1)
    sh.text('SERIAL NUMBER:', 2.0, -19.0, 2.5, DK, font=FONT_BOLD, z=0.1)
    specs['label_print'] = dict(img=sh.render(), c=(0.0, 37.0, 0.0), r=(-1, 0, 0), up=(0, 1, 0), w=212.0, h=52.0,
                                axis=(0, 0, -1), thr=0.5)

    # ---- wire the projections into the materials
    for n in ('strip_emboss', 'rear_emboss', 'left_emboss', 'right_emboss', 'bottom_emboss'):
        specs[n]['img_alpha_only'] = True
    wire_material(M['case'], embosses=[specs[n] for n in ('strip_emboss', 'rear_emboss', 'left_emboss',
                                                           'right_emboss', 'bottom_emboss')])
    wire_material(M['keycap'], prints=[specs['top_print']], grain=0.08)
    wire_material(M['fkey'], prints=[specs['top_print']], grain=0.12)
    wire_material(M['label'], prints=[specs['label_print']], grain=0.04, ink_rough=0.5)
    wire_material(M['rubber'], grain=0.4, grain_scale=800.0)
    wire_material(M['rocker'], grain=0.08)
    # badge plate: light blue-grey behind the Fuji/ATARI, brushed silver behind 1040ST (TCD fig2/fig4)
    nt = M['badge'].node_tree
    p = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    geom = nt.nodes.new('ShaderNodeNewGeometry')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(geom.outputs['Position'], sep.inputs[0])
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = xp(396.0) * MM
    mr.inputs['From Max'].default_value = xp(412.0) * MM
    nt.links.new(sep.outputs['X'], mr.inputs['Value'])
    mix = nt.nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    nt.links.new(mr.outputs['Result'], mix.inputs[0])
    mix.inputs[6].default_value = (*lin('#C3CAD3'), 1.0)
    mix.inputs[7].default_value = (*lin('#A7AAAE'), 1.0)
    nt.links.new(mix.outputs[2], p.inputs['Base Color'])
    for f in list(bpy.data.fonts):
        if f.users == 0:
            bpy.data.fonts.remove(f)


if __name__ == '__main__':
    print('BUILD RESULT', build())
