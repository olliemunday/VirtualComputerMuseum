"""Apple iPod 1st gen (M8541): finish-stage build (procedural / vector materials only).

Run headless (does not touch any open Blender session):
  blender -b --factory-startup -P scripts/build.py            # build + save .blend
  blender -b --factory-startup -P scripts/build.py -- --render # ... + final renders to renders/final/

No baking, UV layout for export or GLB export here: that is stage 3, after the user signs the
model off. Legends, top-band print and rear label are vector shapes / Bfont text rasterised by
numpy into grey mask images that are packed into the .blend (not saved as files) and projected
in world space by the procedural materials. The LCD pixel grid is a UV-math shader.

Units: metres; dims written in mm and scaled by M.
Orientation: standing upright. Front face normal = -Y, height = +Z, width = X. Origin = centre
of the bottom face (z = 0). Default glTF export (+Y up): front faces +Z, floor at y = 0.
"""
import bpy, bmesh, math, os, sys, time
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BLEND = os.path.join(ROOT, "apple-ipod-1g.blend")
RENDER_DIR = os.path.join(ROOT, "renders", "final")
LOGO_SVG = os.path.join(ROOT, "reference", "logo-apple-black.svg")
FIREWIRE_SVG = os.path.join(ROOT, "reference", "FireWire_symbol.svg")
WORDMARK_PNG = os.path.join(ROOT, "reference", "ipodtext.png")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DO_RENDER = "--render" in ARGS
T0 = time.time()

M = 0.001  # mm -> m


def log(*a):
    print("[ipod %6.1fs]" % (time.time() - T0), *a, flush=True)


# ---------------------------------------------------------------- dims (mm)
W, H, T = 61.8, 102.0, 20.3
R_CORNER = 4.5                 # brief G5 / m3
Y_MIN = -T / 2                 # front-most point (button tops)
Y_SURF = Y_MIN + 0.6          # front surface (outer face of the clear layer), as drafted
T_SIDE = 1.5                   # clear skin thickness, uniform all round (front, sides, top, bottom)
CLR_T = T_SIDE                 # front clear thickness (same as the sides; front surface fixed)
Y_FRONT = Y_SURF + CLR_T       # white core front face = inner boundary of the clear skin
Y_SEAM = -4.85                 # white shell / steel seam (top.jpg: ~5 mm front stack, 15 mm steel)
Y_BACK = T / 2                 # steel back face
Z_TOP = H

LCD_W, LCD_H, LCD_TOP = 43.0, 35.6, 4.6
LCD_CZ = Z_TOP - LCD_TOP - LCD_H / 2
SCR_W, SCR_H = 40.7, 32.6      # G2: 5:4
WIN_D = 0.8                    # LCD window depth (white walls) to the LCD glass
WHEEL_CZ = Z_TOP - 70.2        # G3
R_RING_OUT = 52.1 / 2
R_DISC = 41.1 / 2
R_SELECT = 14.5 / 2
R_WELL = R_RING_OUT + 0.2
WELL_D = 1.6

# back edge of the steel tub: elliptical quarter, 3.0 mm in the plane x 4.5 mm deep
RB_IN, RB_D = 3.0, 4.5

# top face (seen from the front: hold switch at +X/right, FireWire at -X/left; NOTES.md)
PORT_Y = 0.15
HOLD_CX = 17.5
FW_CX = -16.5

N_CIRC = 96                    # wheel / well / clear hole segments
N_SMALL = 32                   # jack


# ---------------------------------------------------------------- colours
def srgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c) + (1.0,)


C_SHELL = srgb("D0CFC8")     # white front shell (seen through the clear layer)
C_BUTTON = srgb("D6D5CF")    # wheel / buttons
C_INSERT = srgb("CBCAC4")    # top-face port insert
C_LEGEND = srgb("7A7A7A")
C_PRINT = srgb("6E6E6E")
C_LCD = srgb("8C9380")       # unlit LCD glass (grey-green)
C_WELL = srgb("3C3C3C")
C_STEEL = (0.80, 0.80, 0.82, 1)
C_FROST = (0.50, 0.50, 0.52, 1)


# ---------------------------------------------------------------- helpers
def clear_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras,
                 bpy.data.lights, bpy.data.curves, bpy.data.images):
        for d in list(coll):
            coll.remove(d)


def mat(name, color, metal=0.0, rough=0.5, emit=None, emit_str=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = color
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    if emit:
        p.inputs["Emission Color"].default_value = emit
        p.inputs["Emission Strength"].default_value = emit_str
    m.diffuse_color = color
    return m


def link(obj, coll):
    coll.objects.link(obj)
    return obj


def mesh_obj(name, bm, coll, material=None, recalc=True):
    me = bpy.data.meshes.new(name)
    if recalc:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    link(o, coll)
    if material:
        if isinstance(material, (list, tuple)):
            for m in material:
                me.materials.append(m)
        else:
            me.materials.append(material)
    return o


def rrect(cx, cy, w, h, r, inset=0.0, cs=10):
    """Rounded rectangle polygon (CCW) in a 2D plane, mm."""
    hw, hh = w / 2 - inset, h / 2 - inset
    rr = max(r - inset, 0.05)
    pts = []
    for qx, qy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        ccx, ccy = cx + qx * (hw - rr), cy + qy * (hh - rr)
        for i in range(cs + 1):
            a = math.radians(a0 + 90 * i / cs)
            pts.append((ccx + rr * math.cos(a), ccy + rr * math.sin(a)))
    return pts


def rect(cx, cy, w, h):
    return [(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)]


def circle(cx, cy, r, n=64):
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def to3(axis, a, b, c):
    """2D point (a,b) + depth c -> 3D (mm -> m). axis 'Y': (x,z) in plane, c=y. axis 'Z': (x,y), c=z."""
    if axis == "Y":
        return Vector((a * M, c * M, b * M))
    return Vector((a * M, b * M, c * M))


def prism(name, pts, axis, lo, hi, coll, material=None):
    bm = bmesh.new()
    vl = [bm.verts.new(to3(axis, a, b, lo)) for a, b in pts]
    vh = [bm.verts.new(to3(axis, a, b, hi)) for a, b in pts]
    n = len(pts)
    bm.faces.new(vl)
    bm.faces.new(list(reversed(vh)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((vl[i], vl[j], vh[j], vh[i]))
    return mesh_obj(name, bm, coll, material)


def annulus(name, cx, cy, r_in, r_out, axis, lo, hi, coll, material=None, n=96):
    bm = bmesh.new()
    rings = {}
    for key, r in (("o", r_out), ("i", r_in)):
        for d, c in (("l", lo), ("h", hi)):
            rings[key + d] = [bm.verts.new(to3(axis, *p, c)) for p in circle(cx, cy, r, n)]
    for k in range(n):
        j = (k + 1) % n
        ol, oh, il, ih = rings["ol"], rings["oh"], rings["il"], rings["ih"]
        bm.faces.new((ol[k], ol[j], oh[j], oh[k]))
        bm.faces.new((il[k], ih[k], ih[j], il[j]))
        bm.faces.new((ol[k], il[k], il[j], ol[j]))
        bm.faces.new((oh[k], oh[j], ih[j], ih[k]))
    return mesh_obj(name, bm, coll, material)


def lathe(name, cx, cy, prof, seg_mat, coll, mats, n=32):
    """Surface of revolution about the Z axis through (cx, cy). prof = [(r, z)] from the outer
    top edge inwards/down; r = 0 closes with a fan. Faces are wound so that normals point
    towards the open (visible) side; no recalc."""
    bm = bmesh.new()
    rings = []
    for r, z in prof:
        if r < 1e-6:
            rings.append([bm.verts.new(Vector((cx * M, cy * M, z * M)))])
        else:
            rings.append([bm.verts.new(Vector(((cx + r * math.cos(2 * math.pi * k / n)) * M,
                                               (cy + r * math.sin(2 * math.pi * k / n)) * M, z * M)))
                          for k in range(n)])
    for i in range(len(rings) - 1):
        A, B = rings[i], rings[i + 1]
        for k in range(n):
            j = (k + 1) % n
            if len(B) == 1:
                f = bm.faces.new((A[k], A[j], B[0]))
            else:
                f = bm.faces.new((A[k], A[j], B[j], B[k]))
            f.material_index = seg_mat[i]
    return mesh_obj(name, bm, coll, mats, recalc=False)


def rounded_slab(name, y0, y1, rf, rb_in, rb_d, coll, material, nf=8, nb=8, cs=12, inset=0.0):
    """Body outline (W x H, corner R) extruded from y0 (front) to y1 (back), with a
    quarter-round of radius rf on the front edge and an elliptical quarter (rb_in in the
    plane, rb_d deep) on the back edge."""
    loops = []
    for i in range(nf + 1):
        t = math.radians(90 * i / max(nf, 1))  # 0 = front face edge, 90 = side wall
        loops.append((y0 + rf * (1 - math.cos(t)), rf * (1 - math.sin(t))))
    for i in range(nb + 1):
        t = math.radians(90 * i / max(nb, 1))  # 0 = side wall, 90 = back face edge
        loops.append((y1 - rb_d * (1 - math.sin(t)), rb_in * (1 - math.cos(t))))
    bm = bmesh.new()
    vloops = []
    for y, d in loops:
        pts = rrect(0, H / 2, W, H, R_CORNER, inset=d + inset, cs=cs)
        vloops.append([bm.verts.new(to3("Y", a, b, y)) for a, b in pts])
    n = len(vloops[0])
    bm.faces.new(vloops[0])
    bm.faces.new(list(reversed(vloops[-1])))
    for la, lb in zip(vloops, vloops[1:]):
        for k in range(n):
            j = (k + 1) % n
            bm.faces.new((la[k], la[j], lb[j], lb[k]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    return mesh_obj(name, bm, coll, material)


def boolean(target, cutters, op="DIFFERENCE"):
    for c in cutters:
        md = target.modifiers.new("bool_" + c.name, "BOOLEAN")
        md.operation = op
        md.solver = "EXACT"
        md.object = c
        try:
            md.material_mode = "TRANSFER"
        except Exception:
            pass
        c.hide_render = True
        c.hide_viewport = True
    apply_mods(target)
    for c in cutters:
        me = c.data
        bpy.data.objects.remove(c, do_unlink=True)
        if me.users == 0:
            bpy.data.meshes.remove(me)


def apply_mods(o):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
    old = o.data
    o.modifiers.clear()
    o.data = me
    me.name = o.name
    if old.users == 0:
        bpy.data.meshes.remove(old)


def bevel(o, width_mm, segs=2, angle=40):
    md = o.modifiers.new("bevel", "BEVEL")
    md.width = width_mm * M
    md.segments = segs
    md.limit_method = "ANGLE"
    md.angle_limit = math.radians(angle)
    md.use_clamp_overlap = True
    apply_mods(o)


def smooth(o, angle=35):
    me = o.data
    try:
        me.shade_smooth()
        me.set_sharp_from_angle(angle=math.radians(angle))
    except Exception:
        for p in me.polygons:
            p.use_smooth = False


def delete_faces(o, pred):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    kill = [f for f in bm.faces if pred(f)]
    bmesh.ops.delete(bm, geom=kill, context="FACES_ONLY")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(o.data)
    bm.free()
    return len(kill)


def join(dst, srcs):
    """Merge meshes into dst, keeping materials by name."""
    for s_ in srcs:
        for m in s_.data.materials:
            if m.name not in [x.name for x in dst.data.materials]:
                dst.data.materials.append(m)
    names = [m.name for m in dst.data.materials]
    bm_ = bmesh.new()
    bm_.from_mesh(dst.data)
    for s_ in srcs:
        n0 = len(bm_.faces)
        bm_.from_mesh(s_.data)
        mp = [names.index(m.name) for m in s_.data.materials]
        bm_.faces.ensure_lookup_table()
        for f_ in list(bm_.faces)[n0:]:
            f_.material_index = mp[f_.material_index] if mp else 0
        sme = s_.data
        bpy.data.objects.remove(s_, do_unlink=True)
        bpy.data.meshes.remove(sme)
    bm_.to_mesh(dst.data)
    bm_.free()


def sector(cx, cz, r_in, r_out, a_mid, span, gap, n=20):
    a0 = math.radians(a_mid - span / 2)
    a1 = math.radians(a_mid + span / 2)
    go, gi = (gap / 2) / r_out, (gap / 2) / r_in
    pts = []
    for i in range(n + 1):
        a = (a0 + go) + (a1 - a0 - 2 * go) * i / n
        pts.append((cx + r_out * math.cos(a), cz + r_out * math.sin(a)))
    for i in range(n + 1):
        a = (a1 - gi) - (a1 - a0 - 2 * gi) * i / n
        pts.append((cx + r_in * math.cos(a), cz + r_in * math.sin(a)))
    return pts


def fw_outline(cx, cy, d=0.0):
    """FireWire 6-pin opening, 8.4 x 4.5, two chamfered corners on the end
    toward the jack (+X end here). d = outward offset."""
    hw, hh = 4.2 + d, 2.25 + d
    c = 1.4 + 0.41 * d
    pts = [(cx - hw, cy - hh), (cx + hw - c, cy - hh), (cx + hw, cy - hh + c),
           (cx + hw, cy + hh - c), (cx + hw - c, cy + hh), (cx - hw, cy + hh)]
    rl, rc = 0.7 + d, 0.25 + 0.5 * d          # rounded square end, softened chamfer corners
    return round_poly(pts, [rl, rc, rc, rc, rc, rl])


def round_poly(pts, radii, n=5):
    """Round each corner of a convex polygon with a quadratic arc of the given radius."""
    out = []
    N = len(pts)
    for i in range(N):
        P0, V, P1 = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % N])
        a, b = (P0 - V), (P1 - V)
        r = min(radii[i], 0.45 * a.length, 0.45 * b.length)
        A, B = V + a.normalized() * r, V + b.normalized() * r
        for k in range(n + 1):
            t = k / n
            q = A * (1 - t) ** 2 + V * 2 * (1 - t) * t + B * t * t
            out.append((q.x, q.y))
    return out


# ================================================================ decal sheets
# Vector shapes (mm, sheet plane) -> triangles -> numpy rasteriser -> grey mask PNG.
def poly_tris(pts):
    return [(pts[0], pts[i], pts[i + 1]) for i in range(1, len(pts) - 1)]


def seg_tris(p, q, w):
    dx, dy = q[0] - p[0], q[1] - p[1]
    L = math.hypot(dx, dy) or 1
    nx, ny = -dy / L * w / 2, dx / L * w / 2
    return poly_tris([(p[0] + nx, p[1] + ny), (q[0] + nx, q[1] + ny), (q[0] - nx, q[1] - ny), (p[0] - nx, p[1] - ny)])


def disc_tris(cx, cy, r, n=32):
    return poly_tris(circle(cx, cy, r, n))


def arc_tris(cx, cy, r_in, r_out, a0, a1, n=32):
    out = []
    for i in range(n):
        t0 = math.radians(a0 + (a1 - a0) * i / n)
        t1 = math.radians(a0 + (a1 - a0) * (i + 1) / n)
        p = [(cx + r_out * math.cos(t0), cy + r_out * math.sin(t0)), (cx + r_out * math.cos(t1), cy + r_out * math.sin(t1)),
             (cx + r_in * math.cos(t1), cy + r_in * math.sin(t1)), (cx + r_in * math.cos(t0), cy + r_in * math.sin(t0))]
        out += poly_tris(p)
    return out


def text_tris(body, size, x, y, align="CENTER", center_box=False, bold=False):
    """Bfont text -> 2D triangles (mm). Baseline at y unless center_box (bbox centred on x,y)."""
    cu = bpy.data.curves.new("tmp_text", "FONT")
    cu.body = body
    cu.size = size
    cu.align_x = align
    cu.align_y = "BOTTOM_BASELINE"
    cu.resolution_u = 6
    cu.fill_mode = "FRONT"
    if bold:
        cu.offset = 0.035 * size
    ob = bpy.data.objects.new("tmp_text", cu)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    tris = [tuple((v.co.x, v.co.y) for v in f.verts) for f in bm.faces]
    bm.free()
    bpy.data.meshes.remove(me)
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.curves.remove(cu)
    if not tris:
        return []
    if center_box:
        xs = [p[0] for t in tris for p in t]
        ys = [p[1] for t in tris for p in t]
        ox, oy = x - (min(xs) + max(xs)) / 2, y - (min(ys) + max(ys)) / 2
    else:
        ox, oy = x, y
    return [tuple((p[0] + ox, p[1] + oy) for p in t) for t in tris]


def svg_tris(path, height, cx, cy):
    """SVG (filled paths, holes kept) -> 2D triangles (mm), scaled to height, bbox centred."""
    before = set(bpy.data.objects)
    bpy.ops.import_curve.svg(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    curves = [o for o in new if o.type == "CURVE"]
    for o in curves:
        o.data.dimensions = "2D"
        o.data.fill_mode = "BOTH"
        o.data.resolution_u = 8
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    tris = []
    for o in curves:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
        me.transform(o.matrix_world)
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        tris += [tuple((v.co.x, v.co.y) for v in f.verts) for f in bm.faces]
        bm.free()
        bpy.data.meshes.remove(me)
    for o in new:
        data = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if data is not None and data.users == 0 and isinstance(data, bpy.types.Curve):
            bpy.data.curves.remove(data)
    for c in list(bpy.data.collections):
        if c.name.lower().startswith(os.path.splitext(os.path.basename(path))[0].lower()[:10]) and not c.objects:
            bpy.data.collections.remove(c)
    if not tris:
        log("SVG gave no faces:", path)
        return []
    xs = [p[0] for t in tris for p in t]
    ys = [p[1] for t in tris for p in t]
    k = height / (max(ys) - min(ys))
    mx, my = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    return [tuple(((p[0] - mx) * k + cx, (p[1] - my) * k + cy) for p in t) for t in tris]


def raster(pos, neg, x0, y0, w, h, ppm, ss=3, post=None):
    """Coverage mask (rows bottom-up, like Blender pixels) of (pos minus neg) plus post triangles."""
    Wp, Hp = int(round(w * ppm)), int(round(h * ppm))
    S = ppm * ss

    def fill(tris):
        buf = np.zeros((Hp * ss, Wp * ss), dtype=bool)
        for t in tris:
            p = (np.array(t, dtype=np.float64) - (x0, y0)) * S
            mnx = max(int(math.floor(p[:, 0].min())), 0)
            mxx = min(int(math.ceil(p[:, 0].max())), Wp * ss)
            mny = max(int(math.floor(p[:, 1].min())), 0)
            mxy = min(int(math.ceil(p[:, 1].max())), Hp * ss)
            if mnx >= mxx or mny >= mxy:
                continue
            X, Y = np.meshgrid(np.arange(mnx, mxx) + 0.5, np.arange(mny, mxy) + 0.5)
            a, b, c = p

            def e(p0, p1):
                return (p1[0] - p0[0]) * (Y - p0[1]) - (p1[1] - p0[1]) * (X - p0[0])
            e0, e1, e2 = e(a, b), e(b, c), e(c, a)
            ins = ((e0 >= 0) & (e1 >= 0) & (e2 >= 0)) | ((e0 <= 0) & (e1 <= 0) & (e2 <= 0))
            buf[mny:mxy, mnx:mxx] |= ins
        return buf
    m = fill(pos)
    if neg:
        m &= ~fill(neg)
    if post:
        m |= fill(post)
    return m.reshape(Hp, ss, Wp, ss).mean(axis=(1, 3)).astype(np.float32)


def save_mask(name, m):
    """Mask -> generated image packed into the .blend (no texture file on disk)."""
    Hp, Wp = m.shape
    img = bpy.data.images.new(name, Wp, Hp, alpha=False)
    px = np.ones((Hp, Wp, 4), dtype=np.float32)
    px[..., 0] = px[..., 1] = px[..., 2] = m
    img.pixels.foreach_set(px.ravel())
    img.pack()
    img.colorspace_settings.name = "Non-Color"
    return img


# sheet regions (mm): (x0, y0, w, h, px/mm). Front: (x, z). Top: (x, y). Back: (-x, z).
SHEET_FRONT = (-28.0, WHEEL_CZ - 28.0, 56.0, 56.0, 30)
Y_BAND = (Y_FRONT + Y_SEAM) / 2   # middle of the top band of the white core
SHEET_TOP = (-26.0, Y_FRONT, 52.0, Y_SEAM - Y_FRONT, 40)
SHEET_BACK = (-18.0, 9.5, 36.0, 14.5, 50)
LOGO_H, LOGO_CZ = 12.0, 58.3      # Apple logo: 12 mm tall, centred, ~2 mm above the wordmark (rear.jpg)
SHEET_LOGO = (-8.0, LOGO_CZ - 7.0, 16.0, 14.0, 50)


def make_decals():
    sheets = {}
    # ---- front legends (front.jpg proportions; menu top, |<< left, >>| right, play/pause bottom)
    rm = (R_DISC + 0.25 + R_RING_OUT) / 2
    pos = text_tris("menu", 2.5, 0, WHEEL_CZ + rm, center_box=True)
    for sgn in (-1, 1):                       # |<< (sgn -1) and >>| (sgn +1)
        cx, cz, hh = sgn * rm, WHEEL_CZ, 0.58
        f = lambda dx: cx + sgn * dx
        pos += poly_tris([(f(1.2), cz), (f(-0.15), cz + hh), (f(-0.15), cz - hh)])
        pos += poly_tris([(f(-0.15), cz), (f(-1.5), cz + hh), (f(-1.5), cz - hh)])
        pos += poly_tris(rect(f(1.35), cz, 0.3, 2 * hh))
    cz, hh = WHEEL_CZ - rm, 0.72
    pos += poly_tris([(-0.5, cz), (-2.2, cz + hh), (-2.2, cz - hh)])
    pos += poly_tris(rect(0.45, cz, 0.5, 2 * hh)) + poly_tris(rect(1.45, cz, 0.5, 2 * hh))
    sheets["front"] = save_mask("ipod1g_decal_front", raster(pos, [], *SHEET_FRONT))

    # ---- top band print (top.jpg): FireWire icon, headphone icon, | HOLD (text up = +Y = back)
    yc = Y_BAND
    pos = text_tris("HOLD", 1.35, 14.5, yc, center_box=True, bold=True)
    pos += poly_tris(rect(11.4, yc, 0.16, 1.5))
    pos += arc_tris(0, yc - 0.1, 0.52, 0.68, 0, 180, 20)
    pos += poly_tris(rect(-0.6, yc - 0.38, 0.32, 0.6)) + poly_tris(rect(0.6, yc - 0.38, 0.32, 0.6))
    # FireWire symbol from reference/FireWire_symbol.svg, upright like the text (two bars toward
    # the front, ring centre, diagonal pair and diamond toward the back), as in top.jpg
    pos += svg_tris(FIREWIRE_SVG, 1.55, -14.6, yc)
    sheets["top"] = save_mask("ipod1g_decal_top", raster(pos, [], *SHEET_TOP))

    # ---- rear label (rear-bottom-zoomed.jpeg layout; text from model-brief.md), back-view coords
    pos, neg = [], []
    lines = ["Serial No.",
             "Designed by Apple in California. Assembled in Taiwan.",
             "Model No.: M8541. EMC No.: 1910. Rated 8-30VDC 0.54A Max.",
             "© 2001 Apple Computer, Inc. All rights reserved."]
    for i, s in enumerate(lines):
        pos += text_tris(s, 1.0, 0, 21.2 - 1.32 * i)
    mz = 13.9
    # FCC: F + C with a smaller C inside
    pos += poly_tris(rect(-10.3, mz, 0.55, 3.0))
    pos += poly_tris(rect(-9.45, mz + 1.22, 1.2, 0.55))
    pos += poly_tris(rect(-9.6, mz + 0.05, 0.9, 0.5))
    pos += arc_tris(-7.1, mz, 1.0, 1.5, 40, 320, 28)
    pos += arc_tris(-7.1, mz, 0.3, 0.6, 40, 320, 16)
    pos += text_tris("Tested to comply", 0.42, -5.2, mz + 0.35, align="LEFT")
    pos += text_tris("with FCC standards", 0.42, -5.2, mz - 0.3, align="LEFT")
    pos += text_tris("FOR HOME OR OFFICE USE", 0.55, -10.6, mz - 2.55, align="LEFT")
    # CE
    pos += arc_tris(0.9, mz, 0.95, 1.38, 55, 305, 28)
    pos += arc_tris(3.35, mz, 0.95, 1.38, 90, 270, 20)
    pos += poly_tris(rect(2.6, mz, 1.3, 0.38))
    # VCCI: rounded box outline with VCI
    pos += poly_tris(rrect(7.4, mz, 4.0, 2.6, 0.5, cs=6))
    neg += poly_tris(rrect(7.4, mz, 3.5, 2.1, 0.3, cs=6))
    post = text_tris("VCI", 1.35, 7.4, mz, center_box=True, bold=True)
    # C-tick: disc with the tick cut out
    pos += disc_tris(11.6, mz, 1.3, 32)
    neg += seg_tris((11.0, mz + 0.05), (11.45, mz - 0.45), 0.32)
    neg += seg_tris((11.45, mz - 0.45), (12.25, mz + 0.6), 0.32)
    sheets["back"] = save_mask("ipod1g_decal_back", raster(pos, neg, *SHEET_BACK, post=post))

    # ---- Apple logo from reference/logo-apple-black.svg, painted (frosted etch) like the
    # wordmark: a flat mask, no geometry. Back-view coords (-x, z): SVG right = world -X.
    sheets["logo"] = save_mask("ipod1g_decal_logo",
                               raster(svg_tris(LOGO_SVG, LOGO_H, 0.0, LOGO_CZ), [], *SHEET_LOGO))
    return sheets


# ================================================================ procedural source materials
class NT:
    """Tiny node-building helper."""

    def __init__(self, m):
        self.nt = m.node_tree
        self.geo = None

    def n(self, kind, **kw):
        nd = self.nt.nodes.new(kind)
        for k, v in kw.items():
            setattr(nd, k, v)
        return nd

    def L(self, a, b):
        self.nt.links.new(a, b)

    def math(self, op, a, b=None, c=None):
        nd = self.n("ShaderNodeMath", operation=op)
        for i, v in enumerate((a, b, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                nd.inputs[i].default_value = v
            else:
                self.L(v, nd.inputs[i])
        return nd.outputs[0]

    def geom(self):
        if self.geo is None:
            g = self.n("ShaderNodeNewGeometry")
            sp = self.n("ShaderNodeSeparateXYZ")
            sn = self.n("ShaderNodeSeparateXYZ")
            self.L(g.outputs["Position"], sp.inputs[0])
            self.L(g.outputs["Normal"], sn.inputs[0])
            self.geo = (sp, sn)
        return self.geo

    def maprange(self, v, a, b):
        nd = self.n("ShaderNodeMapRange", clamp=False)
        self.L(v, nd.inputs["Value"])
        nd.inputs["From Min"].default_value = a
        nd.inputs["From Max"].default_value = b
        nd.inputs["To Min"].default_value = 0
        nd.inputs["To Max"].default_value = 1
        return nd.outputs["Result"]

    def proj(self, img, cu, u0, u1, cv, v0, v1):
        """Image mask projected in world space: u from axis cu over [u0,u1] (m), v likewise."""
        sp, _ = self.geom()
        comb = self.n("ShaderNodeCombineXYZ")
        self.L(self.maprange(sp.outputs[cu], u0, u1), comb.inputs[0])
        self.L(self.maprange(sp.outputs[cv], v0, v1), comb.inputs[1])
        tex = self.n("ShaderNodeTexImage", extension="CLIP", interpolation="Linear")
        tex.image = img
        self.L(comb.outputs[0], tex.inputs["Vector"])
        return tex

    def mix_rgb(self, fac, a, b):
        nd = self.n("ShaderNodeMix", data_type="RGBA", clamp_factor=True)
        cols = [s for s in nd.inputs if s.type == "RGBA"]
        self.L(fac, nd.inputs[0])
        for s, v in zip(cols, (a, b)):
            if isinstance(v, tuple):
                s.default_value = v
            else:
                self.L(v, s)
        return [s for s in nd.outputs if s.type == "RGBA"][0]

    def bsdf(self):
        return self.nt.nodes["Principled BSDF"]


def sheet_proj(nt, img, sheet, kind):
    x0, y0, w, h, _ = sheet
    if kind == "front":    # u = x, v = z
        return nt.proj(img, "X", x0 * M, (x0 + w) * M, "Z", y0 * M, (y0 + h) * M)
    if kind == "top":      # u = x, v = y
        return nt.proj(img, "X", x0 * M, (x0 + w) * M, "Y", y0 * M, (y0 + h) * M)
    # back view: u = -x
    return nt.proj(img, "X", -x0 * M, -(x0 + w) * M, "Z", y0 * M, (y0 + h) * M)


def facing(nt, axis, sign):
    _, sn = nt.geom()
    comp = sn.outputs[axis]
    return nt.math("GREATER_THAN", comp, 0.5) if sign > 0 else nt.math("LESS_THAN", comp, -0.5)


def make_materials(decals):
    mt = {}
    # white shell: top-band print projected from above on up-facing faces
    m = mat("iPod_White_Shell", C_SHELL, rough=0.3)
    nt = NT(m)
    tex = sheet_proj(nt, decals["top"], SHEET_TOP, "top")
    sp, _ = nt.geom()
    on_top = nt.math("GREATER_THAN", sp.outputs["Z"], (Z_TOP - T_SIDE - 0.3) * M)   # top face only, not the LCD window wall
    fac = nt.math("MULTIPLY", nt.math("MULTIPLY", tex.outputs["Color"], facing(nt, "Z", 1)), on_top)
    nt.L(nt.mix_rgb(fac, C_SHELL, C_PRINT), nt.bsdf().inputs["Base Color"])
    mt["shell"] = m

    # wheel well: white at the lip, dark further down
    m = mat("iPod_Wheel_Well", C_WELL, rough=0.6)
    nt = NT(m)
    sp, _ = nt.geom()
    fac = nt.math("MINIMUM", nt.math("MAXIMUM", nt.maprange(sp.outputs["Y"], (Y_FRONT + 0.25) * M,
                                                               (Y_FRONT + 0.9) * M), 0.0), 1.0)
    nt.L(nt.mix_rgb(fac, C_SHELL, C_WELL), nt.bsdf().inputs["Base Color"])
    mt["well"] = m

    # buttons / wheel / select: grey legends on front-facing faces
    m = mat("iPod_White_Button", C_BUTTON, rough=0.22)
    nt = NT(m)
    tex = sheet_proj(nt, decals["front"], SHEET_FRONT, "front")
    fac = nt.math("MULTIPLY", tex.outputs["Color"], facing(nt, "Y", -1))
    nt.L(nt.mix_rgb(fac, C_BUTTON, C_LEGEND), nt.bsdf().inputs["Base Color"])
    mt["button"] = m

    mt["insert"] = mat("iPod_White_Insert", C_INSERT, rough=0.4)
    mt["lcd"] = mat("iPod_LCD_Glass", C_LCD, rough=0.55)
    mt["chrome"] = mat("iPod_Chrome_Rim", (0.93, 0.93, 0.95, 1), metal=1.0, rough=0.03)
    mt["port_metal"] = mat("iPod_Port_Metal", (0.62, 0.62, 0.64, 1), metal=1.0, rough=0.3)
    mt["pin"] = mat("iPod_Port_Pin", (0.85, 0.80, 0.62, 1), metal=1.0, rough=0.25)
    mt["port_plastic"] = mat("iPod_Port_Plastic_Grey", srgb("8C8C88"), rough=0.45)
    mt["sleeve"] = mat("iPod_Port_Sleeve", srgb("DCDCD6"), rough=0.4)
    mt["tongue"] = mat("iPod_Port_Tongue", srgb("D2D2CC"), rough=0.4)
    mt["dark_plastic"] = mat("iPod_Port_Plastic_Dark", srgb("2C2C2C"), rough=0.5)
    mt["orange"] = mat("iPod_Hold_Orange", srgb("FF6A13"), rough=0.35)
    mt["hold"] = mat("iPod_Hold_Slider", C_BUTTON, rough=0.35)

    # steel: polished, with Apple logo (SVG mask), wordmark (vector-art PNG) and rear label
    # etched (frosted) on the back face: all flat paint, no geometry
    m = mat("iPod_Steel", C_STEEL, metal=1.0, rough=0.06)
    nt = NT(m)
    wm_img = bpy.data.images.load(WORDMARK_PNG)
    WM_W, WM_CZ = 16.0, 46.0
    WM_H = WM_W * 537 / 1000
    wt = nt.proj(wm_img, "X", (WM_W / 2) * M, (-WM_W / 2) * M, "Z", (WM_CZ - WM_H / 2) * M, (WM_CZ + WM_H / 2) * M)
    bw = nt.n("ShaderNodeRGBToBW")
    nt.L(wt.outputs["Color"], bw.inputs[0])
    wmask = nt.math("MULTIPLY", nt.math("SUBTRACT", 1.0, bw.outputs[0]), wt.outputs["Alpha"])
    lt = sheet_proj(nt, decals["back"], SHEET_BACK, "back")
    lg = sheet_proj(nt, decals["logo"], SHEET_LOGO, "back")
    paint = nt.math("MAXIMUM", nt.math("MAXIMUM", wmask, lt.outputs["Color"]), lg.outputs["Color"])
    mask = nt.math("MULTIPLY", paint, facing(nt, "Y", 1))
    nt.L(nt.mix_rgb(mask, C_STEEL, C_FROST), nt.bsdf().inputs["Base Color"])
    nt.L(nt.math("MULTIPLY_ADD", mask, 0.32, 0.06), nt.bsdf().inputs["Roughness"])
    mt["steel"] = m
    mt["screen"] = screen_material()
    mt["clear"], mt["clear_edge"] = clear_materials()
    return mt


def screen_material():
    """160 x 128 STN LCD from UV math: cells a touch darker than the pixel gaps, soft
    backlight falloff, faint green-white emission. UV 0..1 = active area, upright."""
    m = mat("iPod_Screen_LCD", C_LCD, rough=0.6)
    nt = NT(m)
    uvn = nt.n("ShaderNodeTexCoord")
    sep = nt.n("ShaderNodeSeparateXYZ")
    nt.L(uvn.outputs["UV"], sep.inputs[0])
    u, v = sep.outputs[0], sep.outputs[1]
    gx = nt.math("GREATER_THAN", nt.math("FRACT", nt.math("MULTIPLY", u, 160.0)), 0.8)
    gy = nt.math("GREATER_THAN", nt.math("FRACT", nt.math("MULTIPLY", v, 128.0)), 0.8)
    gap = nt.math("MAXIMUM", gx, gy)
    col = nt.mix_rgb(gap, srgb("858C78"), srgb("929885"))
    eu = nt.math("POWER", nt.math("ABSOLUTE", nt.math("MULTIPLY_ADD", u, 2.0, -1.0)), 3.0)
    ev = nt.math("POWER", nt.math("ABSOLUTE", nt.math("MULTIPLY_ADD", v, 2.0, -1.0)), 3.0)
    vig = nt.math("MULTIPLY_ADD", nt.math("ADD", eu, ev), -0.08, 1.0)
    vm = nt.n("ShaderNodeVectorMath", operation="SCALE")
    nt.L(col, vm.inputs[0])
    nt.L(vig, vm.inputs["Scale"])
    b = nt.bsdf()
    nt.L(vm.outputs[0], b.inputs["Base Color"])
    em = nt.n("ShaderNodeVectorMath", operation="MULTIPLY")
    nt.L(vm.outputs[0], em.inputs[0])
    em.inputs[1].default_value = (0.80, 0.88, 0.74)        # EL backlight tint
    nt.L(em.outputs[0], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 0.10
    b.inputs["Specular IOR Level"].default_value = 0.2
    return m


def clear_materials():
    """Front_Clear: glossy clear acrylic, alpha-blended (exports as glTF alphaMode BLEND later).
    Edge faces (front round, side band, wheel-hole wall) are less transparent so the edge reads."""
    out = []
    for name, alpha in (("iPod_Clear_Acrylic", 0.10), ("iPod_Clear_Acrylic_Edge", 0.30)):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (0.50, 0.52, 0.53, 1)   # low haze over the white
        b.inputs["Roughness"].default_value = 0.03
        b.inputs["IOR"].default_value = 1.49
        b.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
        m.use_backface_culling = False
        m.diffuse_color = (0.92, 0.95, 0.96, alpha)
        out.append(m)
    return out


def loft_y(name, cx, cz, rings, coll, n=96):
    """Closed solid of revolution about a Y-parallel axis: rings = [(r, y)] front to back."""
    bm = bmesh.new()
    vr = [[bm.verts.new(to3("Y", *p, y)) for p in circle(cx, cz, r, n)] for r, y in rings]
    bm.faces.new(vr[0])
    bm.faces.new(list(reversed(vr[-1])))
    for A, B in zip(vr, vr[1:]):
        for k in range(n):
            j = (k + 1) % n
            bm.faces.new((A[k], A[j], B[j], B[k]))
    return mesh_obj(name, bm, coll)


# ================================================================ build
def build(decals):
    clear_scene_keep_images()
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.unit_settings.length_unit = "MILLIMETERS"

    coll = bpy.data.collections.new("iPod_1G")
    sc.collection.children.link(coll)
    work = bpy.data.collections.new("_cutters")
    sc.collection.children.link(work)
    mt = make_materials(decals)

    # --- Body_Front: white core inside the clear skin: front face at Y_FRONT, sides / top /
    # bottom inset by T_SIDE (sharp edges: all rounds belong to the clear skin) --------
    front = rounded_slab("Body_Front", Y_FRONT, Y_SEAM, 0.0, 0.0, 0.0, coll, mt["shell"], nf=0, nb=0, inset=T_SIDE)
    # LCD window: white walls (no black bezel), LCD glass floor; screen pocket inside it
    cut_lcd = prism("cut_lcd", rrect(0, LCD_CZ, LCD_W, LCD_H, 1.0, cs=6), "Y", Y_MIN - 1, Y_FRONT + WIN_D, work, mt["shell"])
    cut_scr = prism("cut_scr", rrect(0, LCD_CZ, SCR_W, SCR_H, 0.05, cs=1), "Y", Y_MIN - 1, Y_FRONT + WIN_D + 0.45, work, mt["lcd"])
    cut_well = prism("cut_well", circle(0, WHEEL_CZ, R_WELL, N_CIRC), "Y", Y_MIN - 1, Y_FRONT + WELL_D, work, mt["well"])
    boolean(front, [cut_lcd, cut_scr, cut_well])
    me = front.data
    if mt["lcd"].name not in [m.name for m in me.materials]:
        me.materials.append(mt["lcd"])
    li = [m.name for m in me.materials].index(mt["lcd"].name)
    for p in me.polygons:      # the window floor annulus is LCD glass too
        c = p.center / M
        if p.normal.y < -0.9 and abs(c.y - (Y_FRONT + WIN_D)) < 0.02:
            p.material_index = li

    # --- Front_Clear: clear acrylic outer skin of the whole white body (name kept for
    # compatibility). Outer surface = the original silhouette: front face (y = Y_SURF), 1 mm
    # front round, side / top / bottom bands down to the steel seam (0.3 mm seam round, same
    # loop as the steel's front round). Its back ring at the seam is deleted: the steel's
    # front plate (Body_Back) closes the skin there, so nothing inside shows through.
    # Inner surface = the white core (front CLR_T deep, sides T_SIDE): those faces are deleted
    # after the boolean, so the core's own faces are the boundary (no doubled sheet).
    # Open at the wheel: the hole wall continues the wheel-well wall exactly (0.3 mm chamfer).
    clear = rounded_slab("Front_Clear", Y_SURF, Y_SEAM, 1.0, 0.3, 0.3, coll, mt["clear"], nf=6, nb=2)
    me = clear.data
    me.materials.append(mt["clear_edge"])
    cut_core = rounded_slab("cut_core", Y_FRONT, Y_SEAM + 1.0, 0.0, 0.0, 0.0, work, mt["clear"], nf=0, nb=0, inset=T_SIDE)
    cut_hole = loft_y("cut_hole", 0, WHEEL_CZ, [(R_WELL + 0.3, Y_MIN - 1), (R_WELL + 0.3, Y_SURF),
                                                 (R_WELL, Y_SURF + 0.3), (R_WELL, Y_FRONT + 1)], work, n=N_CIRC)
    boolean(clear, [cut_core, cut_hole])

    def inner_face(f):
        c = f.calc_center_median() / M
        if f.normal.y > 0.99 and abs(c.y - Y_FRONT) < 0.01:
            return True                     # pocket floor = white core front face
        if abs(f.normal.y) < 0.5 and c.y > Y_FRONT + 0.01 and c.y < Y_SEAM - 0.01:
            # pocket walls point inward (towards the body axis) = white core sides
            return f.normal.x * c.x + f.normal.z * (c.z - H / 2) < 0
        if f.normal.y > 0.99 and abs(c.y - Y_SEAM) < 0.01:
            return True                     # back ring at the seam: closed by the steel front plate
        return False
    n_inner = delete_faces(clear, inner_face)
    for p in clear.data.polygons:
        c = p.center / M
        on_hole = c.y < Y_FRONT and abs(math.hypot(c.x, c.z - WHEEL_CZ) - R_WELL) < 0.5
        p.material_index = 1 if (-0.97 < p.normal.y < -0.05 or on_hole) else 0

    # white core back cap: hidden, the steel front plate is the single face at the seam
    n_core_cap = delete_faces(front, lambda f: f.normal.y > 0.99 and abs(f.calc_center_median().y / M - Y_SEAM) < 0.01)

    # --- Body_Back: polished steel tub, soft elliptical back edge ---------------------
    back = rounded_slab("Body_Back", Y_SEAM, Y_BACK, 0.3, RB_IN, RB_D, coll, mt["steel"], nf=2, nb=10)

    # top-face port insert: opening in the steel, white insert inside it
    ins_y0, ins_y1 = Y_SEAM + 0.05, 5.8
    cut_open = prism("cut_open", rrect(0, (Y_SEAM - 0.2 + 5.9) / 2, 52.0, 5.9 - Y_SEAM + 0.2, 0.6),
                     "Z", 98.5, Z_TOP + 0.5, work, mt["steel"])
    insert = prism("PortInsert", rrect(0, (ins_y0 + ins_y1) / 2, 51.8, ins_y1 - ins_y0, 0.5),
                   "Z", 98.6, Z_TOP - 0.3, work, mt["insert"])

    def port_cutters():
        cs = []
        cs.append(prism("cut_jack_cb", circle(0, PORT_Y, 3.55, N_SMALL), "Z", 101.0, Z_TOP + 0.5, work, mt["port_plastic"]))
        cs.append(prism("cut_jack_bore", circle(0, PORT_Y, 2.25, N_SMALL), "Z", 87.5, 101.2, work, mt["dark_plastic"]))
        cs.append(prism("cut_fw", fw_outline(FW_CX, PORT_Y, 0.35), "Z", 93.3, Z_TOP + 0.5, work, mt["port_metal"]))
        return cs

    boolean(back, [cut_open] + port_cutters())
    cut_hold = prism("cut_hold", rrect(HOLD_CX, PORT_Y, 14.0, 8.2, 1.8), "Z", 99.2, Z_TOP + 0.5, work, mt["insert"])
    # shallow rounded recess in the insert around the FireWire port (top-hold-off.png)
    cut_fw_rec = prism("cut_fw_rec", rrect(FW_CX, PORT_Y, 8.4 + 2.4, 4.5 + 2.4, 1.6), "Z", Z_TOP - 0.7, Z_TOP + 0.5, work, mt["insert"])
    # orange hold marker: a flat, zero-height patch on the slot floor (shown when slid to hold).
    # The patch outline is cut out of the floor and filled by HoldSwitch_Indicator's single face
    # at exactly the floor height: edges coincide, nothing overlaps, so no z-fighting.
    # Modelled state is hold ON: the slider sits at the jack end of the slot, leaving a
    # ~2.15 mm strip at the outer end exposed, and the patch fills that strip.
    IND_OUTLINE = rrect(HOLD_CX + 5.7, PORT_Y, 2.0, 7.2, 0.9, cs=6)   # x 22.2..24.2 (0.15 under the slider edge), y +-3.6
    cut_ind = prism("cut_ind", IND_OUTLINE, "Z", 98.4, 99.5, work, mt["insert"])
    boolean(insert, port_cutters() + [cut_hold, cut_fw_rec, cut_ind])
    # hidden: insert bottom (sits on the pocket floor inside the steel)
    delete_faces(insert, lambda f: f.normal.z < -0.99 and abs(f.calc_center_median().z / M - 98.6) < 0.01)
    join(front, [insert])

    # steel front plate at the seam: kept as the flange that closes the white core and the clear
    # skin's back edge (shared outline loop with the clear's seam round), so no void inside the
    # body shows through the clear. White so it reads as the plastic shell through the clear.
    me = back.data
    if mt["shell"].name not in [x.name for x in me.materials]:
        me.materials.append(mt["shell"])
    si = [x.name for x in me.materials].index(mt["shell"].name)
    n_cap = 0
    for p in me.polygons:
        if p.normal.y < -0.99 and abs(p.center.y / M - Y_SEAM) < 0.01:
            p.material_index = si
            n_cap += 1

    # chrome rim band next to the seam
    me = back.data
    if mt["chrome"].name not in [x.name for x in me.materials]:
        me.materials.append(mt["chrome"])
    idx = {m.name: i for i, m in enumerate(me.materials)}
    for p in me.polygons:
        c = p.center / M
        if p.material_index == idx[mt["steel"].name] and abs(p.normal.y) < 0.5 and c.y < Y_SEAM + 1.3:
            p.material_index = idx[mt["chrome"].name]

    # --- Screen plane (normal -Y, UV 0..1 upright from the front), 0.1 mm behind the window floor
    ys = Y_FRONT + WIN_D + 0.1
    bm = bmesh.new()
    hw, hh = SCR_W / 2, SCR_H / 2
    vs = [bm.verts.new(to3("Y", x, z, ys)) for x, z in
          ((-hw, LCD_CZ - hh), (hw, LCD_CZ - hh), (hw, LCD_CZ + hh), (-hw, LCD_CZ + hh))]
    f = bm.faces.new(vs)
    uvl = bm.loops.layers.uv.new("UVMap")
    for loop, uvc in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop[uvl].uv = uvc
    me = bpy.data.meshes.new("Screen")
    bm.to_mesh(me)
    bm.free()
    if me.polygons[0].normal.y > 0:
        me.flip_normals()
    screen = link(bpy.data.objects.new("Screen", me), coll)
    me.materials.append(mt["screen"])

    # --- click wheel: 4 buttons in the 52.1/41.1 ring, disc, select --------------------
    btn_lo = Y_FRONT + WELL_D - 0.1   # 0.1 mm above the well floor
    ring_in = R_DISC + 0.25
    parts = []
    for nm, a in (("Button_Menu", 90), ("Button_Back", 180), ("Button_PlayPause", 270), ("Button_Forward", 0)):
        o = prism(nm, sector(0, WHEEL_CZ, ring_in, R_RING_OUT, a, 90, 0.2, n=20), "Y", Y_MIN, btn_lo, coll, mt["button"])
        parts.append(o)
    wheel = annulus("Wheel", 0, WHEEL_CZ, R_SELECT + 0.25, R_DISC, "Y", Y_MIN + 0.1, btn_lo, coll, mt["button"], n=N_CIRC)
    sel = prism("Button_Select", circle(0, WHEEL_CZ, R_SELECT, 48), "Y", Y_MIN + 0.05, btn_lo, coll, mt["button"])
    for o in parts:              # smaller round on the buttons keeps the 0.2 mm gaps tight
        bevel(o, 0.2, segs=2)
    for o in (wheel, sel):
        bevel(o, 0.35, segs=2)
    # hidden: the button / wheel bottoms face the well floor 0.1 mm away
    for o in parts + [wheel, sel]:
        delete_faces(o, lambda f: f.normal.y > 0.99 and abs(f.calc_center_median().y / M - btn_lo) < 0.01)

    # --- top face parts -------------------------------------------------------------
    # slider in the hold-ON position: fills the slot with 0.15 mm clearance on the long sides
    # and the jack end, but is shorter along its travel (slot long axis, X), so a 2.15 mm strip
    # at the outer end of the slot is open and shows the flat orange patch. One raised ridge
    # standing proud of the cap near its jack-side edge; no other ridges.
    SL_CLR, SL_EXPOSE = 0.15, 2.15
    SL_X0, SL_X1 = HOLD_CX - 7.0 + SL_CLR, HOLD_CX + 7.0 - SL_EXPOSE
    SL_CX, SL_W, SL_H = (SL_X0 + SL_X1) / 2, SL_X1 - SL_X0, 8.2 - 2 * SL_CLR
    hold = prism("HoldSwitch", rrect(SL_CX, PORT_Y, SL_W, SL_H, 1.8 - SL_CLR), "Z", 99.4, Z_TOP - 0.45, coll, mt["hold"])
    bevel(hold, 0.25, segs=2)
    RIDGE_X = SL_CX - SL_W / 2 + 0.9
    ridge = prism("ridge", rrect(RIDGE_X, PORT_Y, 0.45, 5.6, 0.2, cs=3), "Z",
                  Z_TOP - 0.55, Z_TOP - 0.20, work, mt["hold"])
    boolean(hold, [ridge], op="UNION")
    delete_faces(hold, lambda f: f.normal.z < -0.99 and f.calc_center_median().z / M < 99.45)
    bm = bmesh.new()
    bm.faces.new([bm.verts.new(to3("Z", a, b, 99.2)) for a, b in IND_OUTLINE])   # slot floor height
    ind = mesh_obj("HoldSwitch_Indicator", bm, coll, mt["orange"], recalc=False)
    if ind.data.polygons[0].normal.z < 0:
        ind.data.flip_normals()

    # headphone jack: grey bezel ring, thick white sleeve ring, dark bore (top-hold-off.png)
    prof = [(3.5, 101.05), (3.5, 101.30), (3.3, 101.45), (2.75, 101.45), (2.6, 101.3),
            (2.6, 100.9), (2.45, 100.75), (1.95, 100.75), (1.8, 100.6), (1.8, 99.6),
            (1.8, 88.0), (0.0, 88.0)]
    hp_mats = [mt["port_plastic"], mt["sleeve"], mt["dark_plastic"]]
    seg_mat = [0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2]
    lathe("Port_Headphone", 0, PORT_Y, prof, seg_mat, coll, hp_mats, n=N_SMALL)

    # FireWire: metal shell with floor + centre tongue + 6 contacts (real hole)
    fw = prism("Port_FireWire", fw_outline(FW_CX, PORT_Y, 0.3), "Z", 93.5, Z_TOP - 0.6, coll, mt["port_metal"])
    fw_in = prism("cut_fw_in", fw_outline(FW_CX, PORT_Y, 0.0), "Z", 94.0, Z_TOP + 0.5, work, mt["port_metal"])
    boolean(fw, [fw_in])
    delete_faces(fw, lambda f: f.normal.z < -0.99 and f.calc_center_median().z / M < 93.6)
    tongue = prism("fw_tongue", rrect(FW_CX - 0.2, PORT_Y, 5.0, 1.4, 0.3, cs=3), "Z", 93.9, Z_TOP - 1.7, work, mt["tongue"])
    # contact slots in the tongue's long edges: from above it reads as a light comb with dark
    # gaps, the gold contacts sitting at the bottom of each slot (top-hold-off.png)
    slots = [prism("fw_slot", rect(FW_CX - 0.2 + dx, PORT_Y + sy * 0.6, 0.6, 0.5), "Z",
                   Z_TOP - 2.15, Z_TOP - 1.5, work, mt["dark_plastic"])
             for dx in (-1.6, 0.0, 1.6) for sy in (-1, 1)]
    boolean(tongue, slots)
    pins = []
    for dx in (-1.6, 0.0, 1.6):
        for sy in (-1, 1):
            pins.append(prism("fw_pin", rect(FW_CX - 0.2 + dx, PORT_Y + sy * 0.68, 0.55, 0.28), "Z",
                              96.8, Z_TOP - 1.85, work, mt["pin"]))
    join(fw, [tongue] + pins)

    # --- hierarchy, origins, shading ------------------------------------------------
    root = bpy.data.objects.new("iPod_1G", None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.02
    link(root, coll)
    for o in coll.objects:
        if o is root:
            continue
        o.parent = root
        if o.type == "MESH":
            smooth(o)
            o.data.name = o.name

    bpy.data.collections.remove(work)
    return {"logo": "decal", "steel_front_plate_faces": n_cap, "core_back_cap_removed": n_core_cap, "clear_inner_faces_removed": n_inner}


def clear_scene_keep_images():
    """Like clear_scene, but keeps the freshly built decal images."""
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights, bpy.data.curves):
        for d in list(coll):
            coll.remove(d)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)


# ================================================================ render
def setup_render():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    cy.samples = 160
    cy.use_denoising = True
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "METAL"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = True
        cy.device = "GPU"
    except Exception as ex:
        log("GPU setup failed, CPU:", ex)
    sc.view_settings.view_transform = "AgX"
    looks = [i.identifier for i in sc.view_settings.bl_rna.properties["look"].enum_items]
    sc.view_settings.look = "AgX - Base Contrast" if "AgX - Base Contrast" in looks else "None"
    sc.render.film_transparent = False
    sc.view_settings.exposure = -0.9

    rc = bpy.data.collections.new("Render_Setup")
    sc.collection.children.link(rc)

    # world: bundled studio HDRI for reflections, flat light grey for camera rays
    w = bpy.data.worlds.new("Studio")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    p = os.path.join(bpy.utils.system_resource("DATAFILES", path="studiolights/world"), "studio.exr")
    env.image = bpy.data.images.load(p)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.8
    flat = nt.nodes.new("ShaderNodeBackground")
    flat.inputs["Color"].default_value = (0.62, 0.63, 0.65, 1)
    flat.inputs["Strength"].default_value = 1.0
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(bg.outputs["Background"], mix.inputs[1])
    nt.links.new(flat.outputs["Background"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    def target(name, loc):
        t = bpy.data.objects.new(name, None)
        t.location = loc
        rc.objects.link(t)
        return t

    tgt = target("Cam_Target", (0, 0, 0.051))

    def area(name, loc, size, energy):
        ld = bpy.data.lights.new(name, "AREA")
        ld.size = size
        ld.energy = energy
        o = bpy.data.objects.new(name, ld)
        o.location = loc
        rc.objects.link(o)
        c = o.constraints.new("TRACK_TO")
        c.target = tgt
        return o

    area("Key", (-0.25, -0.30, 0.35), 0.35, 35)
    fill = area("Fill", (0.30, -0.30, 0.05), 0.40, 12)
    fill.visible_glossy = False
    area("Rim", (0.10, 0.35, 0.30), 0.35, 25)

    # grey floor under the model (render prop only), 0.05 mm below z=0
    fm = bpy.data.meshes.new("Floor")
    s_ = 0.6
    fm.from_pydata([(-s_, -s_, -5e-5), (s_, -s_, -5e-5), (s_, s_, -5e-5), (-s_, s_, -5e-5)], [], [(0, 1, 2, 3)])
    fm.materials.append(mat("Floor_Grey", (0.16, 0.165, 0.175, 1), rough=0.6))
    rc.objects.link(bpy.data.objects.new("Floor", fm))

    cams = {}

    def cam(name, loc, rot=None, ortho=None, lens=70, look=None):
        cd = bpy.data.cameras.new(name)
        if ortho:
            cd.type = "ORTHO"
            cd.ortho_scale = ortho
        else:
            cd.lens = lens
        cd.clip_start = 0.005
        o = bpy.data.objects.new(name, cd)
        o.location = loc
        if rot is None:
            c = o.constraints.new("TRACK_TO")
            c.target = look or tgt
        else:
            o.rotation_euler = [math.radians(a) for a in rot]
        rc.objects.link(o)
        cams[name] = o
        return o

    zc = 0.051
    cam("Cam_Front", (0, -0.4, zc), (90, 0, 0), ortho=0.118)
    cam("Cam_Back", (0, 0.4, zc), (90, 0, 180), ortho=0.118)
    cam("Cam_Side", (0.4, 0, zc), (90, 0, 90), ortho=0.118)
    cam("Cam_Top", (0, 0, 0.5), (0, 0, 180), ortho=0.072)      # front edge at the top, like top.jpg
    cam("Cam_34", (0.20, -0.30, 0.22), lens=85)
    cam("Cam_Wheel", (0.035, -0.17, WHEEL_CZ * M + 0.06), lens=100,
        look=target("Tgt_Wheel", (0, Y_MIN * M, WHEEL_CZ * M)))
    cam("Cam_LCD", (-0.03, -0.15, LCD_CZ * M + 0.05), lens=110,
        look=target("Tgt_LCD", (0, Y_FRONT * M, LCD_CZ * M)))
    cam("Cam_Ports", (0.015, 0.115, 0.205), lens=85,
        look=target("Tgt_Ports", (0, -0.002, Z_TOP * M)))
    cam("Cam_Label", (-0.02, 0.15, 0.045), lens=100,
        look=target("Tgt_Label", (0, Y_BACK * M, 0.017)))
    sc.camera = cams["Cam_Front"]
    return cams


RENDER_JOBS = [("front", "Cam_Front", 900, 1200), ("back", "Cam_Back", 900, 1200),
               ("side", "Cam_Side", 900, 1200), ("top", "Cam_Top", 1400, 700),
               ("three-quarter", "Cam_34", 1200, 1200), ("closeup-wheel", "Cam_Wheel", 1200, 1200),
               ("closeup-lcd", "Cam_LCD", 1200, 1000), ("closeup-top-ports", "Cam_Ports", 1400, 900),
               ("closeup-rear-label", "Cam_Label", 1400, 900)]


def render_all(cams):
    sc = bpy.context.scene
    os.makedirs(RENDER_DIR, exist_ok=True)
    for name, cn, rx, ry in RENDER_JOBS:
        sc.camera = cams[cn]
        sc.render.resolution_x, sc.render.resolution_y = rx, ry
        sc.render.resolution_percentage = 100
        sc.render.filepath = os.path.join(RENDER_DIR, name + ".png")
        bpy.ops.render.render(write_still=True)
        log("rendered", name)
    sc.camera = cams["Cam_Front"]


def report():
    lo = Vector((1e9,) * 3)
    hi = Vector((-1e9,) * 3)
    tot = 0
    for o in bpy.data.collections["iPod_1G"].objects:
        if o.type != "MESH":
            continue
        for v in o.data.vertices:
            p = o.matrix_world @ v.co
            lo = Vector(map(min, lo, p))
            hi = Vector(map(max, hi, p))
    print("BBOX_MM", [round(x / M, 3) for x in lo], [round(x / M, 3) for x in hi])
    for o in bpy.data.collections["iPod_1G"].objects:
        if o.type == "MESH":
            o.data.calc_loop_triangles()
            tris = len(o.data.loop_triangles)
            tot += tris
            bm = bmesh.new()
            bm.from_mesh(o.data)
            nm = sum(1 for e in bm.edges if not e.is_manifold)
            print("OBJ", o.name, "tris", tris, "non_manifold_edges", nm,
                  "mats", [m.name if m else None for m in o.data.materials], "uv", [l.name for l in o.data.uv_layers])
            bm.free()
    print("TOTAL_TRIS", tot)


if __name__ == "__main__":
    clear_scene()
    decals = make_decals()
    log("decals", {k: tuple(v.size) for k, v in decals.items()})
    info = build(decals)
    log("built", info)
    cams = setup_render()
    report()
    print("INFO", info)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True, relative_remap=True)
    log("saved", BLEND)
    if DO_RENDER:
        render_all(cams)
