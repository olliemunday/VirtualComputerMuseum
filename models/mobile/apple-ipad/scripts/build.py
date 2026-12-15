"""Apple iPad 1st gen (Wi-Fi A1219) - geometry build script (stage 1 of 2).

Single source of truth for all geometry. scripts/finish.py runs this file first
(in-process, with --no-render) and then does UVs, the PBR bake, final materials and
the final renders. For the finished model run finish.py:
    blender -b --factory-startup --python models/mobile/apple-ipad/scripts/finish.py
This file alone (re-runnable, starts from an empty file) builds the untextured model:
    blender -b --factory-startup --python models/mobile/apple-ipad/scripts/build.py
Optional: append `-- --no-render` to skip the draft renders.

Source of numbers: model-brief.md (decisions.md applied). All brief values are
mm; the scene is metres (MM = 0.001). Pose: upright portrait, front +z, top +y,
origin bottom-centre with z 0 at the back apex. Writes:
    apple-ipad.blend            (working dir root)
    renders/draft/*.png         (only when run standalone without --no-render)
"""
import bpy, bmesh, math, os, re, sys
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF = os.path.join(ROOT, "reference")
BLEND = os.path.join(ROOT, "apple-ipad.blend")
RENDER_DIR = os.path.join(ROOT, "renders", "draft")
DO_RENDER = "--no-render" not in sys.argv
STANDALONE = __name__ != "__ipad_build__"     # finish.py runs this file in-process and saves itself

MM = 0.001

# ---------------------------------------------------------------- dimensions (mm)
W, H, D = 189.7, 242.8, 13.4
HX, HY = W / 2, H / 2            # 94.85, 121.4
CY = H / 2                       # body centre y
R_BODY = 12.3                    # aluminium corner radius (derived, est)
CHAMFER = 0.3                    # front rim chamfer (est)
GLASS_HX, GLASS_HY = 185.7 / 2, 238.4 / 2
R_GLASS = 10.3
GLASS_T = 1.18
GLASS_GAP = 0.1                  # glass edge to rim pocket wall
POCKET_FLOOR = 12.0              # body floor under the glass (glass bottom = 12.22)
ACT_HX, ACT_HY = 147.8 / 2, 197.05 / 2   # active area, centred on CY
DISPLAY_Z = D - GLASS_T + 0.5    # 12.72: inside the glass, 0.5 above its bottom, 0.68 below its top
# Back shape (est; decisions.md checkpoint B: shorter rim wall, bigger roll-over, full dome)
WALL_Z = 8.6                     # back surface at the rim: 4.8 mm edge band incl. the 0.3 chamfer
EDGE_ZC = (D - CHAMFER + WALL_Z) / 2   # 10.85: centre line of the vertical band for ports/buttons
DOME_ALPHA = 0.45                # share of the drop taken by the parabolic dome (rest = roll-over)
DOME_R2 = 45.0                   # corner radius of the dome's level lines (rounder than the 12.3 outline)
DOME_P = 56                      # roll-over sharpness: edge radius ~6.6 mm (x sides), ~8.4 mm (y sides)
# radial ring insets (mm on the x sides; rings are homothetic copies of the outline, scaled about the centre)
DOME_D = (0.1, 0.3, 0.6, 1.0, 1.5, 2.1, 2.8, 3.6, 4.6, 5.8, 7.2, 9.0, 11.5, 14.5, 18.0, 23.0,
          29.0, 36.0, 44.0, 53.0, 63.0, 73.0, 83.0, 90.0)

D_SPLIT = 5.8                    # rings with inset <= this belong to the perimeter UV strip (slope > ~7 deg)
GLASS_BEVEL = 0.15               # glass top-edge chamfer
RIM_MID = 0.088                  # middle point of the 2-segment rim round (0.3 mm chamfer softened)
LIP = 0.2                        # 45 deg lip chamfer on every port mouth

# face attribute "uvclass" (survives the EXACT booleans): drives UV layout and bake slots in finish.py
UV_CAVITY, UV_BACK, UV_STRIP, UV_POCKET, UV_FLOOR, UV_HIDDEN = 0, 1, 2, 3, 4, 7

# ring resolution: K arc segments per corner, Mx/My interior points per straight edge
K, MX, MY = 12, 8, 12

# ---------------------------------------------------------------- reset
if bpy.app.background:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
else:  # interactive: never touch the user's scenes, build in our own
    scene = bpy.data.scenes.get("apple-ipad") or bpy.data.scenes.new("apple-ipad")
    for o in list(scene.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.window.scene = scene
scene.name = "apple-ipad"
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1.0


def coll(name, parent=None, render=True):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    (parent or scene.collection).children.link(c) if c.name not in (parent or scene.collection).children else None
    c.hide_render = not render
    return c


COL = coll("iPad")
COL_SRC = coll("iPad Sources", render=False)
COL_RIG = coll("Render Rig")


def link(ob, c=COL):
    c.objects.link(ob)
    return ob


# ---------------------------------------------------------------- materials
def hex_lin(h, a=1.0):
    h = h.lstrip('#')
    f = lambda x: x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    return (*[f(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)], a)


def material(name, col, metal=0.0, rough=0.5, alpha=1.0, ior=1.5, coat=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs["Base Color"].default_value = hex_lin(col)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    b.inputs["IOR"].default_value = ior
    b.inputs["Alpha"].default_value = alpha
    if coat:
        b.inputs["Coat Weight"].default_value = coat
    m.diffuse_color = hex_lin(col)
    m.metallic, m.roughness = metal, rough
    if alpha < 1.0:
        try:
            m.surface_render_method = 'BLENDED'
        except Exception:
            m.blend_method = 'BLEND'
    return m


MAT = {
    "glass": material("ipad_glass", "#181b1a", rough=0.05),                 # bezel (ink behind glass)
    "clear": material("ipad_glass_clear", "#0d0f0f", rough=0.02, alpha=0.12),  # window over the display
    "screen": material("ipad_screen_off", "#0b0c0c", rough=0.15),
    "alu": material("ipad_aluminium", "#9f9e9b", metal=1.0, rough=0.45),
    "logo": material("ipad_logo_inlay", "#21211f", rough=0.1),
    "engrave": material("ipad_engrave", "#3a3532", rough=0.6),
    "button": material("ipad_button", "#aeadaa", metal=1.0, rough=0.4),
    "home": material("ipad_home", "#121313", rough=0.25),
    # bake-only slots (finish.py merges them into the single baked ipad_aluminium material)
    "seam": material("ipad_seam", "#0c0d0d", rough=0.6),                  # glass pocket wall/floor: hairline seam
    "port": material("ipad_port", "#131414", rough=0.7),                  # dark plastic inside the ports
    "grille": material("ipad_grille", "#5c5c5a", metal=1.0, rough=0.5),   # speaker / mic mesh
    "contact": material("ipad_contact", "#151515", rough=0.5),            # 30-pin tongue (gold pads baked)
}


def set_mats(ob, *mats):
    ob.data.materials.clear()
    for m in mats:
        ob.data.materials.append(m)


# ---------------------------------------------------------------- geometry helpers
def ring(hx, hy, r, z, cy=CY):
    """Rounded-rect loop (mm in, metres out), fixed vertex layout so loops bridge 1:1."""
    pts = []
    ox, oy = hx - r, hy - r
    corners = [(ox, -oy, -90), (ox, oy, 0), (-ox, oy, 90), (-ox, -oy, 180)]
    for i, (cx_, cy_, a0) in enumerate(corners):
        for k in range(K + 1):
            a = math.radians(a0 + 90 * k / K)
            pts.append((cx_ + r * math.cos(a), cy + cy_ + r * math.sin(a)))
        nx, ny, na = corners[(i + 1) % 4]
        na = math.radians(na)
        s, e = pts[-1], (nx + r * math.cos(na), cy + ny + r * math.sin(na))
        M = MY if i % 2 == 0 else MX
        for m in range(1, M + 1):
            t = m / (M + 1)
            pts.append((s[0] + (e[0] - s[0]) * t, s[1] + (e[1] - s[1]) * t))
    return [(x * MM, y * MM, z * MM) for x, y in pts]


def mesh_obj(name, bm, mats=(), c=COL):
    me = bpy.data.meshes.new(name)
    for m in mats:              # slots first: materials.clear() later would reset face indices
        me.materials.append(m)
    bm.to_mesh(me)
    bm.free()
    return link(bpy.data.objects.new(name, me), c)


def bridge(bm, a, b, mat=0):
    n = len(a)
    for i in range(n):
        j = (i + 1) % n
        f = bm.faces.new((a[i], a[j], b[j], b[i]))
        f.material_index = mat


def dedupe(pts, eps=1e-6):
    out = []
    for p in pts:
        if not out or abs(p[0] - out[-1][0]) > eps or abs(p[1] - out[-1][1]) > eps:
            out.append(p)
    if len(out) > 1 and abs(out[0][0] - out[-1][0]) < eps and abs(out[0][1] - out[-1][1]) < eps:
        out.pop()
    return out


def rrect2d(w, h, r, k=4):
    pts, hx, hy = [], w / 2 - r, h / 2 - r
    for ox, oy, a0 in [(hx, -hy, -90), (hx, hy, 0), (-hx, hy, 90), (-hx, -hy, 180)]:
        for i in range(k + 1):
            a = math.radians(a0 + 90 * i / k)
            pts.append((ox + r * math.cos(a), oy + r * math.sin(a)))
    return dedupe(pts)


def circle2d(r, n=24):
    return [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def prism(name, outline, origin, U, V, N, d0, d1, mats=(), c=COL, bevel=0.0):
    """Extrude a 2D outline (mm, in the U/V plane at origin) along N from d0 to d1 (mm).
    bevel > 0 rounds the outer (d1) cap edge with a 2-segment bevel of that size (mm)."""
    o, U, V, N = Vector(origin), Vector(U), Vector(V), Vector(N)
    bm = bmesh.new()
    loops = []
    for d in (d0, d1):
        loops.append([bm.verts.new((o + u * U + v * V + d * N) * MM) for u, v in outline])
    bridge(bm, loops[0], loops[1])
    bm.faces.new(loops[0])
    bm.faces.new(loops[1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel:
        cap = set(loops[1])
        edges = [e for e in bm.edges if e.verts[0] in cap and e.verts[1] in cap]
        bmesh.ops.bevel(bm, geom=edges, offset=bevel * MM, segments=2, profile=0.5, affect='EDGES',
                        clamp_overlap=True)
    return mesh_obj(name, bm, mats, c)


def port_cutter(name, outline_fn, origin, U, V, N, depth, alu_depth, cls=UV_CAVITY):
    """Blind-pocket cutter with a 45 deg LIP chamfer at the mouth. outline_fn(offset) returns
    the 2D outline grown by offset (mm). Faces down to alu_depth keep the aluminium slot (0),
    deeper faces get the dark port slot (1). Tags all faces with uvclass cls."""
    o, U, V, N = Vector(origin), Vector(U), Vector(V), Vector(N)
    bm = bmesh.new()
    lay = bm.faces.layers.int.new("uvclass")
    loops = []
    for d, off in ((-0.5, LIP + 0.5), (LIP, 0.0), (alu_depth, 0.0), (depth, 0.0)):
        loops.append([bm.verts.new((o + u * U + v * V + d * N) * MM) for u, v in outline_fn(off)])
    for i, (a, b) in enumerate(zip(loops, loops[1:])):
        bridge(bm, a, b, 0 if i < 2 else 1)
    bm.faces.new(loops[0]).material_index = 0
    bm.faces.new(loops[-1]).material_index = 1
    for f in bm.faces:
        f[lay] = cls
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_obj(name, bm, [MAT["alu"], MAT["port"]])


def apply_boolean(target, cutter, op='DIFFERENCE'):
    """EXACT boolean, applied. TRANSFER keeps the target's per-face material indices
    (INDEX mode resets them) and adds the cutter's materials for the new faces."""
    m = target.modifiers.new("bool", 'BOOLEAN')
    m.object, m.operation, m.solver = cutter, op, 'EXACT'
    m.material_mode = 'TRANSFER'
    dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(target.evaluated_get(dg))
    target.modifiers.clear()
    old = target.data
    target.data = new
    new.name = old.name
    bpy.data.meshes.remove(old)


def kill(ob):
    me = ob.data
    bpy.data.objects.remove(ob, do_unlink=True)
    if me and me.users == 0:
        if isinstance(me, bpy.types.Mesh):
            bpy.data.meshes.remove(me)
        elif isinstance(me, bpy.types.Curve):
            bpy.data.curves.remove(me)


# ---------------------------------------------------------------- Body (aluminium shell)
def gauge(x, y, r):
    """Scale sigma such that (x, y) lies on a rounded rect (HX x HY half sizes, corner r) scaled
    by sigma about (0, CY). r = R_BODY gives the body outline."""
    px, py = abs(x), abs(y - CY)

    def inside(s):
        qx, qy = px / s - (HX - r), py / s - (HY - r)
        return math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) <= r
    lo, hi = 1e-6, 2.0
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if inside(mid) else (mid, hi)
    return hi


def back_z(x, y):
    """Back-surface height (mm) at (x, y) mm: z 0 at the centre apex, WALL_Z at the rim.
    - roll-over: sqrt-shaped in the outline gauge s (vertical tangent at the rim, radius ~6-8 mm)
    - dome: paraboloid in the gauge e of a much rounder rect (corner DOME_R2), so the level
      lines have no tight corners and the back shows no diagonal shading creases
    - w = s^p blends the dome gauge back to the outline gauge inside the roll-over band, so
      the surface meets the rim wall exactly at WALL_Z all the way round."""
    s_ = min(gauge(x, y, R_BODY), 1.0)
    e = gauge(x, y, DOME_R2)
    w = s_ ** DOME_P
    roll = 1 - math.sqrt(max(0.0, 1 - w))
    q = w * s_ * s_ + (1 - w) * e * e
    return WALL_Z * ((1 - DOME_ALPHA) * roll + DOME_ALPHA * q)


def dome_ring(sigma):
    """Body outline scaled by sigma about the centre (same vertex layout as the wall rings),
    each vertex lifted to the back surface."""
    pts = []
    for x, y, _ in ring(HX, HY, R_BODY, 0):
        x, y = x * sigma, CY * MM + (y - CY * MM) * sigma
        pts.append((x, y, back_z(x / MM, y / MM) * MM))
    return pts


def build_body():
    gx, gy, gr = GLASS_HX + GLASS_GAP, GLASS_HY + GLASS_GAP, R_GLASS + GLASS_GAP
    rings = [
        ring(gx, gy, gr, POCKET_FLOOR),                         # glass pocket floor (cap)
        ring(gx, gy, gr, D),                                    # pocket wall top
        ring(HX - CHAMFER, HY - CHAMFER, R_BODY - CHAMFER, D),  # rim top, inner edge of the rim round
        ring(HX - RIM_MID, HY - RIM_MID, R_BODY - RIM_MID, D - RIM_MID),  # 2-segment rim round
    ]
    for z in (D - CHAMFER, 12.0, EDGE_ZC, 9.7, WALL_Z):         # vertical rim wall (edge band)
        rings.append(ring(HX, HY, R_BODY, z))
    for d in DOME_D:                                            # roll-over + dome: same vertex layout,
        rings.append(dome_ring(1 - d / HX))                     # scaled copies, z from back_z()
    # uvclass of the band between ring i and i+1
    n_top = 4 + 5                                               # rings down to WALL_Z
    band_cls = [UV_POCKET] + [UV_STRIP] * (n_top - 2)
    band_cls += [UV_STRIP if d <= D_SPLIT else UV_BACK for d in DOME_D]
    bm = bmesh.new()
    lay = bm.faces.layers.int.new("uvclass")
    loops = [[bm.verts.new(p) for p in rp] for rp in rings]
    for i, (a, b) in enumerate(zip(loops, loops[1:])):
        bridge(bm, a, b, 1 if band_cls[i] == UV_POCKET else 0)
    bm.faces.ensure_lookup_table()
    n = len(loops[0])
    for i, cls in enumerate(band_cls):                          # bridge() adds n faces per band, in order
        for j in range(i * n, (i + 1) * n):
            bm.faces[j][lay] = cls
    cap = bm.faces.new(loops[0])
    cap.material_index, cap[lay] = 1, UV_FLOOR
    apex = bm.verts.new((0, CY * MM, 0))                        # dome apex, z 0
    last = loops[-1]
    for i in range(len(last)):
        f = bm.faces.new((last[i], last[(i + 1) % len(last)], apex))
        f[lay] = UV_BACK
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_obj("Body", bm, [MAT["alu"], MAT["seam"]])


body = build_body()

# ---------------------------------------------------------------- Glass (bezel ink + clear window)
def build_glass():
    bm = bmesh.new()
    b = GLASS_BEVEL
    top = [bm.verts.new(p) for p in ring(GLASS_HX - b, GLASS_HY - b, R_GLASS - b, D)]
    edge = [bm.verts.new(p) for p in ring(GLASS_HX, GLASS_HY, R_GLASS, D - b)]   # 45 deg edge chamfer
    win = [bm.verts.new(p) for p in ring(ACT_HX, ACT_HY, 0.5, D)]
    bot = [bm.verts.new(p) for p in ring(GLASS_HX, GLASS_HY, R_GLASS, D - GLASS_T)]
    bridge(bm, top, win, 0)                 # bezel ring, opaque
    bm.faces.new(win).material_index = 1    # window over the active area, clear
    bridge(bm, top, edge, 0)                # edge chamfer
    bridge(bm, edge, bot, 0)                # glass edge
    bm.faces.new(bot).material_index = 1    # underside, clear (bezel is opaque from the top)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_obj("Glass", bm, [MAT["glass"], MAT["clear"]])


glass = build_glass()

# ---------------------------------------------------------------- display (video target)
def build_display():
    me = bpy.data.meshes.new("display")
    x0, x1 = -ACT_HX * MM, ACT_HX * MM
    y0, y1 = (CY - ACT_HY) * MM, (CY + ACT_HY) * MM
    z = DISPLAY_Z * MM
    me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name="UVMap")
    for li, (u, v) in zip(range(4), [(0, 0), (1, 0), (1, 1), (0, 1)]):
        uv.data[li].uv = (u, v)          # portrait 768x1024 content maps upright
    ob = link(bpy.data.objects.new("display", me))
    set_mats(ob, MAT["screen"])
    return ob


display = build_display()

# ---------------------------------------------------------------- Home Button (+ hole in the glass)
HOME_Y, HOME_R = 12.5, 10.8 / 2
HOME_HOLE = HOME_R + 0.1


def build_home_cutter():
    """Real through-hole in the glass (0.1 mm hairline gap around the button) with a tiny 0.06 mm
    chamfer at the top edge, so the hole edge catches a thin highlight without reading as a recess."""
    bm = bmesh.new()
    prof = ((HOME_HOLE, D - 3), (HOME_HOLE, D - 0.06), (HOME_HOLE + 0.06, D), (HOME_HOLE + 0.56, D + 0.5))
    loops = [[bm.verts.new(((r * math.cos(a)) * MM, (HOME_Y + r * math.sin(a)) * MM, z * MM))
              for a in (2 * math.pi * i / 64 for i in range(64))] for r, z in prof]
    for a, b in zip(loops, loops[1:]):
        bridge(bm, a, b)
    bm.faces.new(loops[0])
    bm.faces.new(loops[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_obj("cut_home", bm)


cut = build_home_cutter()
apply_boolean(glass, cut)
kill(cut)


def build_home_button(seg=48):
    """Lathe, edge FLUSH with the glass (user feedback): the outer lip (r 4.85-5.15) sits exactly at
    the glass front z 13.4; inside it the face curves smoothly down into a concave dish 0.15 mm deep
    at the centre (est, the draft's dish curve); the edge rolls off over the last 0.25 mm into the
    0.1 mm hairline gap, then a straight wall down the glass hole.
    No z-fighting: the glass top faces start at r 5.56 (hole + chamfer), the button ends at r 5.4,
    so the coplanar lip and the glass top never overlap. Glyph and light ring are baked texture."""
    prof = [(1.5, D - 0.143), (3.0, D - 0.105), (4.2, D - 0.05), (4.85, D), (5.15, D),
            (5.3, D - 0.05), (HOME_R, D - 0.16), (HOME_R, D - GLASS_T + 0.1)]
    bm = bmesh.new()
    angs = [2 * math.pi * i / seg for i in range(seg)]
    loops = [[bm.verts.new((r * math.cos(a) * MM, (HOME_Y + r * math.sin(a)) * MM, z * MM)) for a in angs]
             for r, z in prof]
    centre = bm.verts.new((0, HOME_Y * MM, (D - 0.15) * MM))
    for i in range(seg):
        bm.faces.new((centre, loops[0][i], loops[0][(i + 1) % seg]))
    for a, b in zip(loops, loops[1:]):
        bridge(bm, a, b)
    bm.faces.new(loops[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_obj("Home Button", bm, [MAT["home"]])


home = build_home_button()

# ---------------------------------------------------------------- edge buttons (penetrate the wall 0.4)
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
sleep = prism("Sleep Button", rrect2d(9.0, 1.5, 0.7, 8), (HX - 23.0, H, EDGE_ZC), X, Z, Y, -0.4, 0.8,
              [MAT["button"]], bevel=0.25)
rocker = prism("Volume Rocker", rrect2d(22.0, 3.0, 1.4, 8), (HX, H - 47.0, EDGE_ZC), Y, Z, X, -0.4, 0.8,
               [MAT["button"]], bevel=0.3)
lock = prism("Rotation Lock", circle2d(2.0, 40), (HX, H - 30.0, EDGE_ZC), Y, Z, X, -0.4, 0.6,
             [MAT["button"]], bevel=0.2)

# ---------------------------------------------------------------- ports: blind pockets cut into Body
JACK_X, MIC_X = -HX + 28.0, -HX + 37.0
SPEAKER_X = (43.5, 54.7, 65.4)
SLOT_W, SLOT_H = 8.7, 1.6
GRILLE_DEPTH = 0.6               # speaker mesh card, behind the slot mouth
DOCK_W, DOCK_H, DOCK_DEPTH = 22.7, 2.6, 4.0
# The dock sits 0.35 mm below the band centre (est) so its roof (z 11.8) stays under the glass-pocket
# keep-out (11.85) all the way in: no clipped step inside the cavity. The jack (dia 4) cannot fit
# under the keep-out, so its blind hole stops at 1.9 mm, just short of the keep-out (2.0 mm in).
DOCK_ZC = EDGE_ZC - 0.35
JACK_DEPTH = 1.9
cutters = [
    port_cutter("cut_dock", lambda o: rrect2d(DOCK_W + 2 * o, DOCK_H + 2 * o, 1.0 + o, 4),
                (0, 0, DOCK_ZC), X, Z, Y, DOCK_DEPTH, 0.7),
    port_cutter("cut_jack", lambda o: circle2d(2.0 + o, 32), (JACK_X, H, EDGE_ZC), X, Z, (0, -1, 0), JACK_DEPTH, 0.6),
    port_cutter("cut_mic", lambda o: circle2d(0.5 + o, 16), (MIC_X, H, EDGE_ZC), X, Z, (0, -1, 0), 2, 0.3),
]
for i, sx in enumerate(SPEAKER_X):
    cutters.append(port_cutter(f"cut_speaker_{i}", lambda o: rrect2d(SLOT_W + 2 * o, SLOT_H + 2 * o, SLOT_H / 2 + o, 6),
                               (sx, 0, EDGE_ZC), X, Z, Y, 3, GRILLE_DEPTH + 0.3))
def build_keepout():
    """Glass-pocket footprint from just under the pocket floor upward: port cavities are clipped
    to it so they stay closed (0.15 mm skin) where they run under the glass."""
    gx, gy, gr = GLASS_HX + GLASS_GAP, GLASS_HY + GLASS_GAP, R_GLASS + GLASS_GAP
    bm = bmesh.new()
    a = [bm.verts.new(p) for p in ring(gx, gy, gr, POCKET_FLOOR - 0.15)]
    b = [bm.verts.new(p) for p in ring(gx, gy, gr, D + 2)]
    bridge(bm, a, b)
    bm.faces.new(a)
    bm.faces.new(b)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_obj("keepout", bm, [MAT["port"]])


keepout = build_keepout()
for c_ in cutters:
    apply_boolean(c_, keepout)
    apply_boolean(body, c_)
    kill(c_)
kill(keepout)


# ---------------------------------------------------------------- speaker / mic mesh cards, dock contact tongue
def quad_card(bm, centre, U, V, hu, hv):
    c, U, V = Vector(centre), Vector(U), Vector(V)
    vs = [bm.verts.new((c + su * hu * U + sv * hv * V) * MM) for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return bm.faces.new(vs)


def build_grilles():
    """Flat mesh cards inside the slot cavities, perpendicular to the cavity walls (they cross the walls
    by 0.15 mm, so no face is coplanar with the body). Facing outward."""
    bm = bmesh.new()
    for sx in SPEAKER_X:
        quad_card(bm, (sx, GRILLE_DEPTH, EDGE_ZC), (1, 0, 0), (0, 0, 1), SLOT_W / 2 + 0.15, SLOT_H / 2 + 0.15)
    sp = mesh_obj("Speaker Grille", bm, [MAT["grille"]])
    bm = bmesh.new()
    quad_card(bm, (MIC_X, H - 0.45, EDGE_ZC), (-1, 0, 0), (0, 0, 1), 0.65, 0.65)
    mic = mesh_obj("Mic Grille", bm, [MAT["grille"]])
    return sp, mic


grille, mic_grille = build_grilles()
# 30-pin contact tongue: plastic bar inside the dock cavity, clear of the cavity walls, sunk 0.2 mm
# into the cavity floor (no coplanar faces); the 30 gold pads on its front (+z) face are baked texture.
DOCK_TONGUE = (20.0, 0.9)        # width x thickness (est)
dock_conn = prism("Dock Connector", rrect2d(*DOCK_TONGUE, 0.25, 2), (0, 0, DOCK_ZC), X, Z, Y,
                  1.0, DOCK_DEPTH + 0.2, [MAT["contact"]])

# ---------------------------------------------------------------- back logo + wordmark from traced SVGs
def svg_loops(path):
    txt = open(path).read()
    loops = []
    for d in re.findall(r'\sd="([^"]+)"', txt):
        for sub in re.findall(r'M([^Z]*)Z', d):
            loops.append([tuple(map(float, p.split(','))) for p in re.findall(r'-?[\d.]+,-?[\d.]+', sub)])
    return loops


def rdp(pts, eps):
    if len(pts) < 3:
        return pts
    a, b = Vector(pts[0]), Vector(pts[-1])
    ab = b - a
    best, idx = 0.0, 0
    for i in range(1, len(pts) - 1):
        p = Vector(pts[i])
        dist = (p - a).length if ab.length == 0 else abs(ab.x * (a.y - p.y) - ab.y * (a.x - p.x)) / ab.length
        if dist > best:
            best, idx = dist, i
    if best > eps:
        return rdp(pts[:idx + 1], eps)[:-1] + rdp(pts[idx:], eps)
    return [pts[0], pts[-1]]


def resample(pts, step, closed):
    """Uniform arc-length resample of a polyline (2D tuples)."""
    P = [Vector(p) for p in pts] + ([Vector(pts[0])] if closed else [])
    seg = [(P[i + 1] - P[i]).length for i in range(len(P) - 1)]
    L = sum(seg)
    n = max(int(round(L / step)), 3)
    out, i, acc = [], 0, 0.0
    for k in range(n + (0 if closed else 1)):
        t = L * k / n
        while i < len(seg) - 1 and acc + seg[i] < t:
            acc += seg[i]
            i += 1
        f = 0.0 if seg[i] == 0 else (t - acc) / seg[i]
        out.append(P[i].lerp(P[i + 1], min(max(f, 0.0), 1.0)))
    return out


def gauss_kernel(sigma):
    r = int(math.ceil(3 * sigma))
    k = [math.exp(-0.5 * (i / sigma) ** 2) for i in range(-r, r + 1)]
    s = sum(k)
    return [x / s for x in k], r


def smooth_outline(lp, step, sigma, win, corner_deg=48.0, eps=0.0):
    """Corner-preserving smoothing of a jagged pixel trace (SVG px units):
    1. resample at `step` px; 2. corners = local maxima of the turning angle measured over
    +-`win` samples, above corner_deg; 3. Gaussian smooth (sigma samples) each run between
    corners with odd-reflection padding, so corners stay sharp and straight runs stay straight;
    4. RDP at eps px to drop redundant points on flat runs."""
    P = resample(lp, step, True)
    n = len(P)
    ang = []
    for i in range(n):
        a, b = P[i] - P[i - win], P[(i + win) % n] - P[i]
        ang.append(math.degrees(a.angle(b, 0.0)) if a.length and b.length else 0.0)
    corners = [i for i in range(n) if ang[i] > corner_deg and
               all(ang[i] >= ang[(i + j) % n] for j in range(-win, win + 1))]
    dd = []                                     # suppress plateaus: keep one index per cluster
    for i in corners:
        if not dd or i - dd[-1] > win:
            dd.append(i)
    if len(dd) > 1 and dd[0] + n - dd[-1] <= win:
        dd.pop()
    corners = dd
    k, r = gauss_kernel(sigma)
    out = []
    if not corners:
        for i in range(n):
            out.append(sum((P[(i + j - r) % n] * w for j, w in enumerate(k)), Vector((0, 0))))
    else:
        for ci, c0 in enumerate(corners):
            c1 = corners[(ci + 1) % len(corners)]
            m = (c1 - c0) % n or n
            run = [P[(c0 + j) % n] for j in range(m + 1)]
            pad = lambda j: run[j] if 0 <= j <= m else (2 * run[0] - run[-j] if j < 0 else 2 * run[m] - run[2 * m - j])
            for j in range(m):                  # end point is the next run's start
                if j == 0:
                    out.append(run[0])
                    continue
                out.append(sum((pad(min(max(j + t - r, -m), 2 * m)) * w for t, w in enumerate(k)), Vector((0, 0))))
    pts = [tuple(p) for p in out]
    if eps > 0:
        keep = set(corners)
        simplified, start = [], 0
        idx = sorted(keep) or [0]
        for a, b in zip(idx, idx[1:] + [idx[0] + len(pts)]):
            run = [pts[i % len(pts)] for i in range(a, b + 1)]
            simplified += rdp(run, eps)[:-1]
        pts = simplified
    return pts


# per-SVG smoothing (SVG px): logo trace is ~8.1 px/mm, wordmark trace ~39 px/mm
SMOOTH = {"logo": dict(step=0.5, sigma=10.0, win=8, eps=0.15),
          "word": dict(step=1.0, sigma=5.0, win=8, eps=0.6)}


def svg_curve(name, path, w_mm, h_mm, cx, cy, z0, z1, smooth):
    """Traced SVG -> filled 2D curve, extruded from z0 to z1 (mm). Viewed from the back (-z),
    so SVG x maps to world -x; SVG y is flipped. Scaled from the point bbox."""
    loops = [smooth_outline(l, **smooth) for l in svg_loops(path)]
    xs = [p[0] for l in loops for p in l]
    ys = [p[1] for l in loops for p in l]
    bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)
    sx, sy = w_mm / (bx1 - bx0), h_mm / (by1 - by0)
    mx, my = (bx0 + bx1) / 2, (by0 + by1) / 2
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions, cu.fill_mode = '2D', 'BOTH'
    cu.extrude = (z1 - z0) / 2 * MM
    for lp in loops:
        sp = cu.splines.new('POLY')
        sp.points.add(len(lp) - 1)
        for i, (u, v) in enumerate(lp):
            sp.points[i].co = ((cx - (u - mx) * sx) * MM, (cy - (v - my) * sy) * MM, 0, 1)
        sp.use_cyclic_u = True
    ob = link(bpy.data.objects.new(name, cu), COL_SRC)
    ob.location.z = (z0 + z1) / 2 * MM
    return ob


def project_to_back(ob, step_mm):
    """Bake the transform, slice the mesh on a step_mm grid in x and y (so the flat caps can
    bend), then lift every vertex by the back height at its (x, y)."""
    me = ob.data
    me.transform(ob.matrix_world)
    ob.matrix_world = ob.matrix_world.__class__.Identity(4)
    bm = bmesh.new()
    bm.from_mesh(me)
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    for axis, lo, hi in ((0, min(xs), max(xs)), (1, min(ys), max(ys))):
        n = int((hi - lo) / (step_mm * MM))
        for i in range(1, n + 1):
            co = Vector((0, 0, 0))
            co[axis] = lo + (hi - lo) * i / (n + 1)
            no = Vector((0, 0, 0))
            no[axis] = 1
            geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
            bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co, plane_no=no, dist=1e-7)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    for v in bm.verts:
        v.co.z += back_z(v.co.x / MM, v.co.y / MM) * MM
    bm.to_mesh(me)
    bm.free()
    me.update()


def curve_to_mesh(src, name, mats=(), c=COL):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(src.evaluated_get(dg))
    me.name = name
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new(name, me), c)
    ob.matrix_world = src.matrix_world.copy()
    set_mats(ob, *mats)
    return ob


def keep_outer_cap(ob):
    """Drop the inlay's side walls and inner cap: they sit inside the pocket and are never seen.
    The outer cap is the face set at the lowest z (the back faces -z)."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    zmin = min(v.co.z for v in bm.verts)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if any(abs(v.co.z - zmin) > 1e-7 for v in f.verts)],
                     context='FACES')
    bm.to_mesh(ob.data)
    bm.free()


LOGO_SVG = os.path.join(REF, "ipad1_back_apple_logo_traced.svg")
WORD_SVG = os.path.join(REF, "ipad1_back_ipad_wordmark_traced.svg")
LOGO = dict(w_mm=30.5, h_mm=36.0, cx=0.0, cy=132.0)
WORD = dict(w_mm=12.8, h_mm=5.6, cx=0.0, cy=48.7)

for label, svg, spec, depth, mat, step, sm in (
        ("Back Logo", LOGO_SVG, LOGO, 0.2, MAT["logo"], 6.0, SMOOTH["logo"]),
        ("Back Wordmark", WORD_SVG, WORD, 0.1, MAT["engrave"], 6.0, SMOOTH["word"])):
    src = svg_curve(label + " Curve", svg, z0=0.0, z1=depth, smooth=sm, **spec)   # kept as source curve
    cut_src = svg_curve("cut_" + label, svg, z0=-0.5, z1=depth + 0.05, smooth=sm, **spec)
    cutter = curve_to_mesh(cut_src, "cut_" + label + "_mesh")
    cutter.data.attributes.new("uvclass", 'INT', 'FACE').data.foreach_set(
        "value", [UV_HIDDEN] * len(cutter.data.polygons))         # pocket faces hide under the inlay
    project_to_back(cutter, step)
    apply_boolean(body, cutter)                       # pocket in the dome, inlay sits flush on the surface
    kill(cutter)
    kill(cut_src)
    inlay = curve_to_mesh(src, label, [mat])
    keep_outer_cap(inlay)                             # only the flush outer face is ever visible
    project_to_back(inlay, step)
    src.hide_viewport = True

# ---------------------------------------------------------------- shading, UVs, hierarchy
root = link(bpy.data.objects.new("iPad", None))
root.empty_display_type, root.empty_display_size = 'PLAIN_AXES', 0.05
parts = [o for o in COL.objects if o.type == 'MESH']
for o in parts:
    o.parent = root
    if o.name != "display":
        o.data.shade_smooth()
        o.data.set_sharp_from_angle(angle=math.radians(35))

bpy.context.view_layer.update()
for o in parts:
    if o.name == "display":
        continue
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.004)
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='DESELECT')

# ---------------------------------------------------------------- checks
dg = bpy.context.evaluated_depsgraph_get()
lo, hi, tris, stats = Vector((1e9,) * 3), Vector((-1e9,) * 3), 0, {}
for o in parts:
    me = o.evaluated_get(dg).data
    me.calc_loop_triangles()
    stats[o.name] = len(me.loop_triangles)
    tris += len(me.loop_triangles)
    if o.name in ("Body", "Glass", "Back Logo"):
        for v in me.vertices:
            w = o.matrix_world @ v.co
            lo = Vector(map(min, lo, w))
            hi = Vector(map(max, hi, w))
bb = [round(x / MM, 3) for x in (*lo, *hi)]
print("IPAD_BBOX_MM", bb)
print("IPAD_TRIS", tris, stats)
assert abs(bb[0] + HX) < 0.01 and abs(bb[3] - HX) < 0.01, bb
assert abs(bb[1]) < 0.01 and abs(bb[4] - H) < 0.01, bb
assert abs(bb[2]) < 0.01 and abs(bb[5] - D) < 0.01, bb

# ---------------------------------------------------------------- render rig (draft renders only)
world = bpy.data.worlds.new("ipad_studio")
scene.world = world
world.use_nodes = True
nt = world.node_tree
nt.nodes.clear()
out = nt.nodes.new('ShaderNodeOutputWorld')
mix = nt.nodes.new('ShaderNodeMixShader')
lp = nt.nodes.new('ShaderNodeLightPath')
bg_env = nt.nodes.new('ShaderNodeBackground')
bg_cam = nt.nodes.new('ShaderNodeBackground')
bg_cam.inputs["Color"].default_value = (0.32, 0.33, 0.34, 1)
hdri = os.path.join(bpy.utils.system_resource('DATAFILES'), "studiolights", "world", "studio.exr")
if os.path.exists(hdri):
    env = nt.nodes.new('ShaderNodeTexEnvironment')
    env.image = bpy.data.images.load(hdri, check_existing=True)
    nt.links.new(env.outputs["Color"], bg_env.inputs["Color"])
bg_env.inputs["Strength"].default_value = 0.35
nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
nt.links.new(bg_env.outputs[0], mix.inputs[1])
nt.links.new(bg_cam.outputs[0], mix.inputs[2])
nt.links.new(mix.outputs[0], out.inputs["Surface"])


def add_light(name, loc, energy, size):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy, ld.size = energy, size
    ob = link(bpy.data.objects.new(name, ld), COL_RIG)
    ob.location = loc
    ob.rotation_euler = (Vector((0, 0.12, 0.007)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return ob


add_light("Key", (0.35, 0.45, 0.6), 12, 0.4)
add_light("Fill", (-0.5, 0.2, 0.3), 5, 0.6)
add_light("Back", (0.2, 0.3, -0.6), 10, 0.5)

CENTER = Vector((0, CY * MM, D / 2 * MM))


def camera(name, loc, up=(0, 1, 0), ortho=None, lens=85, target=CENTER):
    cd = bpy.data.cameras.new(name)
    if ortho:
        cd.type, cd.ortho_scale = 'ORTHO', ortho
    else:
        cd.lens = lens
    cd.clip_start, cd.clip_end = 0.01, 10
    ob = link(bpy.data.objects.new(name, cd), COL_RIG)
    ob.location = loc
    fwd = (Vector(target) - Vector(loc)).normalized()
    upv = Vector(up)
    right = fwd.cross(upv).normalized()
    upv = right.cross(fwd)
    from mathutils import Matrix
    m = Matrix((right, upv, -fwd)).transposed()
    ob.rotation_euler = m.to_euler()
    return ob


C = CENTER
views = [
    ("front", camera("Cam Front", C + Vector((0, 0, 1))), 0.265, (1000, 1300)),
    ("back", camera("Cam Back", C + Vector((0, 0, -1))), 0.265, (1000, 1300)),
    ("side", camera("Cam Side", C + Vector((1, 0, 0))), 0.265, (500, 1300)),
    ("side_profile", camera("Cam Side Profile", Vector((1, 0.05, D / 2 * MM)), up=(0, 0, 1),
                            target=Vector((0, 0.05, D / 2 * MM))), 0.1, (1600, 520)),
    ("top", camera("Cam Top", C + Vector((0, 1, 0)), up=(0, 0, 1)), 0.205, (1400, 420)),
    ("three_quarter", camera("Cam 3/4", C + Vector((0.42, 0.22, 0.62)), lens=70), None, (1200, 1200)),
    ("three_quarter_back", camera("Cam 3/4 Back", C + Vector((-0.45, -0.12, -0.6)), lens=70), None, (1200, 1200)),
]
for _, cam, ortho, _ in views:
    if ortho:
        cam.data.type, cam.data.ortho_scale = 'ORTHO', ortho

r = scene.render
for eng in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
    try:
        r.engine = eng
        break
    except TypeError:
        pass
try:
    scene.eevee.taa_render_samples = 64
except Exception:
    pass
scene.view_settings.view_transform = 'AgX' if 'AgX' in [i.identifier for i in scene.view_settings.bl_rna.properties['view_transform'].enum_items] else 'Filmic'
r.image_settings.file_format = 'PNG'
r.resolution_percentage = 100
scene.camera = views[0][1]

if STANDALONE:
    bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
    print("IPAD_SAVED", BLEND)

if DO_RENDER and STANDALONE:
    os.makedirs(RENDER_DIR, exist_ok=True)
    for name, cam, _, (rx, ry) in views:
        scene.camera = cam
        r.resolution_x, r.resolution_y = rx, ry
        r.filepath = os.path.join(RENDER_DIR, name + ".png")
        bpy.ops.render.render(write_still=True)
        print("IPAD_RENDER", r.filepath)
    scene.camera = views[0][1]
    r.resolution_x, r.resolution_y = 1000, 1300
    bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
