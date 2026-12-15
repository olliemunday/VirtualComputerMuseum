"""Apple iPad 1st gen (Wi-Fi A1219) - finish stage (stage 2 of 2).

Run headless (re-runnable, starts from an empty file; runs build.py first, in-process):
    blender -b --factory-startup --python models/mobile/apple-ipad/scripts/finish.py
Options after `--`:
    --fast        512 px test bake (nothing written to textures/ or renders/final/)
    --no-render   skip the final renders

build.py stays the single source of truth for geometry; this file only adds:
1. UVs: one shared atlas for Body, Home Button, side buttons, grilles and Dock Connector.
   Back interior = planar island; roll-over + rim wall + rim top + glass-pocket wall = 4 perimeter
   strips (u = arc length, v = profile length, cut at the corner mid lines); port cavities,
   pocket floor and parts = small islands. Packed by a MaxRects packer at a fixed texel density.
2. A 2D mask (Workbench render of flat shapes): back small print, regulatory
   symbols (generic text only: decisions F6/F7), home button glyph and ring. Sampled by
   object XY in the bake materials, so it does not depend on the UV layout.
3. Cycles bake (4096, box-filtered to 2048): base colour, ORM (R AO, G roughness, B metallic),
   tangent-space OpenGL normal (bead-blast grain + etched print). textures/*.png.
4. Final glTF-plain material `ipad_aluminium` on all atlas objects; renders/final/*.png; save.
"""
import bpy, bmesh, math, os, sys, runpy, tempfile
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
FAST = "--fast" in sys.argv
DO_RENDER = "--no-render" not in sys.argv and not FAST

_argv = sys.argv[:]
sys.argv = sys.argv + (["--no-render"] if "--no-render" not in sys.argv else [])
G = runpy.run_path(os.path.join(HERE, "build.py"), run_name="__ipad_build__")
sys.argv = _argv

ROOT, MM = G["ROOT"], G["MM"]
HX, HY, H, D, CY = G["HX"], G["HY"], G["H"], G["D"], G["CY"]
R_BODY, CHAMFER, RIM_MID, WALL_Z = G["R_BODY"], G["CHAMFER"], G["RIM_MID"], G["WALL_Z"]
GLASS_HX, GLASS_GAP, POCKET_FLOOR = G["GLASS_HX"], G["GLASS_GAP"], G["POCKET_FLOOR"]
DOME_D, D_SPLIT, back_z, gauge = G["DOME_D"], G["D_SPLIT"], G["back_z"], G["gauge"]
UV_CAVITY, UV_BACK, UV_STRIP, UV_POCKET, UV_FLOOR, UV_HIDDEN = (
    G[k] for k in ("UV_CAVITY", "UV_BACK", "UV_STRIP", "UV_POCKET", "UV_FLOOR", "UV_HIDDEN"))
HOME_Y, HOME_R = G["HOME_Y"], G["HOME_R"]
MAT, scene = G["MAT"], G["scene"]

TEX_DIR = os.path.join(ROOT, "textures")
RENDER_DIR = os.path.join(ROOT, "renders", "final")
BAKE_RES = 512 if FAST else 4096
TEX_RES = 512 if FAST else 2048
AO_RES = 512 if FAST else 2048
TMP = tempfile.mkdtemp(prefix="ipad_finish_")

O = bpy.data.objects
body, home = O["Body"], O["Home Button"]
ATLAS = [body, home, O["Sleep Button"], O["Volume Rocker"], O["Rotation Lock"],
         O["Speaker Grille"], O["Mic Grille"], O["Dock Connector"]]
# texel-density multipliers per object (Body handled per face class below)
DENSITY = {"Home Button": 3.0, "Speaker Grille": 5.0, "Mic Grille": 5.0, "Dock Connector": 3.0,
           "Sleep Button": 1.5, "Volume Rocker": 1.5, "Rotation Lock": 1.5}
CLASS_DENSITY = {UV_FLOOR: 0.04, UV_HIDDEN: 0.08, UV_CAVITY: 1.5}

# =================================================================== 1. UVs
A_C, B_C = HX - R_BODY, HY - R_BODY            # corner centres (shared by every top ring and the glass)


def sdf_inset(x, y):
    """Distance inside the body outline (mm, >= 0 inside)."""
    qx, qy = abs(x) - A_C, abs(y - CY) - B_C
    return -(math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - R_BODY)


def piece_of(dx, dy):
    px, py = abs(dx) - A_C, abs(dy) - B_C
    if px > py:
        return 0 if dx > 0 else 2               # right / left
    return 1 if dy > 0 else 3                   # top / bottom


def strip_u(dx, dy, piece):
    """Arc length along the ring through (dx, dy), measured from the middle of `piece`'s side."""
    if piece in (0, 2):                          # vertical sides: run along dy
        s, t, c_s, c_t = dx, dy, A_C, B_C
    else:                                        # horizontal sides: run along dx
        s, t, c_s, c_t = dy, dx, B_C, A_C
    if abs(t) <= c_t:
        u = t
    else:
        rv = math.hypot(abs(s) - c_s, abs(t) - c_t)
        th = math.atan2(abs(t) - c_t, max(abs(s) - c_s, 1e-9))
        u = math.copysign(c_t + rv * th, t)
    return u if piece in (0, 3) else -u          # keep the winding consistent around the loop


# canonical cross-section (x-side), inset r vs z, for the profile coordinate v
R_G = HX - (GLASS_HX + GLASS_GAP)
PROFILE = [(R_G, POCKET_FLOOR), (R_G, D), (CHAMFER, D), (RIM_MID, D - RIM_MID), (0.0, D - CHAMFER), (0.0, WALL_Z)]
PROFILE += [(d, back_z(HX - d, CY)) for d in DOME_D if d <= D_SPLIT]
_cum = [0.0]
for p, q in zip(PROFILE, PROFILE[1:]):
    _cum.append(_cum[-1] + math.dist(p, q))


def profile_v(r, z):
    best, bv = 1e9, 0.0
    for i, (p, q) in enumerate(zip(PROFILE, PROFILE[1:])):
        px, pz, qx, qz = *p, *q
        ex, ez = qx - px, qz - pz
        L2 = ex * ex + ez * ez
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((r - px) * ex + (z - pz) * ez) / L2))
        d2 = (px + t * ex - r) ** 2 + (pz + t * ez - z) ** 2
        if d2 < best:
            best, bv = d2, _cum[i] + t * math.sqrt(L2)
    return bv


def body_uvs():
    """Analytic UVs (mm) for back + strip faces; returns the set of face indices left for
    smart-project (cavities, floor, hidden pocket faces)."""
    me = body.data
    cls = [a.value for a in me.attributes["uvclass"].data]
    bm = bmesh.new()
    bm.from_mesh(me)
    uvl = bm.loops.layers.uv.verify()
    rest = []
    for f in bm.faces:
        c = cls[f.index]
        if c == UV_BACK:
            for l in f.loops:
                l[uvl].uv = (-l.vert.co.x / MM, l.vert.co.y / MM)      # seen from the back, unmirrored
        elif c in (UV_STRIP, UV_POCKET):
            cen = f.calc_center_median() / MM
            sg = min(gauge(cen.x, cen.y, R_BODY), 1.0) if cen.z < WALL_Z - 1e-4 else 1.0
            piece = piece_of(cen.x / sg, (cen.y - CY) / sg)
            for l in f.loops:
                x, y, z = l.vert.co / MM
                if z < WALL_Z - 1e-4:                                   # roll-over ring (homothetic)
                    s = min(gauge(x, y, R_BODY), 1.0)
                    r = (1 - s) * HX
                    u = strip_u(x / s, (y - CY) / s, piece) * s
                else:
                    r = max(sdf_inset(x, y), 0.0)
                    u = strip_u(x, y - CY, piece)
                l[uvl].uv = (u, profile_v(r, z))
        else:
            rest.append(f.index)
    bm.to_mesh(me)
    bm.free()
    return set(rest), cls


def smart_project(ob, faces=None, angle=60):
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    if faces is not None:
        bpy.context.tool_settings.mesh_select_mode = (False, False, True)
        for v in ob.data.vertices:
            v.select = False
        for e in ob.data.edges:
            e.select = False
        for p in ob.data.polygons:
            p.select = p.index in faces
    bpy.ops.object.mode_set(mode='EDIT')
    if faces is None:
        bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=0.0, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')


def islands(ob):
    """UV islands as lists of face indices (faces joined across edges whose UVs match)."""
    me = ob.data
    uv = me.uv_layers.active.data
    parent = list(range(len(me.polygons)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    edge_faces = {}
    for p in me.polygons:
        n = p.loop_total
        for k in range(n):
            l0, l1 = p.loop_start + k, p.loop_start + (k + 1) % n
            v0, v1 = me.loops[l0].vertex_index, me.loops[l1].vertex_index
            key = (min(v0, v1), max(v0, v1))
            a, b = (uv[l0].uv, uv[l1].uv) if v0 < v1 else (uv[l1].uv, uv[l0].uv)
            edge_faces.setdefault(key, []).append((p.index, a.copy(), b.copy()))
    for lst in edge_faces.values():
        for i in range(1, len(lst)):
            f0, a0, b0 = lst[0]
            f1, a1, b1 = lst[i]
            if (a0 - a1).length < 1e-6 and (b0 - b1).length < 1e-6:
                parent[find(f0)] = find(f1)
    groups = {}
    for p in me.polygons:
        groups.setdefault(find(p.index), []).append(p.index)
    return list(groups.values())


def island_scale(ob, faces):
    """sqrt(3D area mm^2 / UV area) for an island."""
    me = ob.data
    uv = me.uv_layers.active.data
    a3 = sum(me.polygons[i].area for i in faces) / (MM * MM)
    auv = 0.0
    for i in faces:
        p = me.polygons[i]
        pts = [uv[p.loop_start + k].uv for k in range(p.loop_total)]
        auv += abs(sum(pts[k].x * pts[k - 1].y - pts[k - 1].x * pts[k].y for k in range(len(pts)))) / 2
    return math.sqrt(a3 / auv) if auv > 1e-12 else 1.0


class MaxRects:
    def __init__(self, w, h):
        self.free = [(0.0, 0.0, w, h)]

    def insert(self, w, h):
        best = None
        for fx, fy, fw, fh in self.free:
            for rw, rh, rot in ((w, h, False), (h, w, True)):
                if rw <= fw + 1e-9 and rh <= fh + 1e-9:
                    score = (min(fw - rw, fh - rh), max(fw - rw, fh - rh))
                    if best is None or score < best[0]:
                        best = (score, fx, fy, rw, rh, rot)
        if best is None:
            return None
        _, x, y, w, h, rot = best
        new = []
        for fx, fy, fw, fh in self.free:
            if x >= fx + fw or x + w <= fx or y >= fy + fh or y + h <= fy:
                new.append((fx, fy, fw, fh))
                continue
            if x > fx:
                new.append((fx, fy, x - fx, fh))
            if x + w < fx + fw:
                new.append((x + w, fy, fx + fw - x - w, fh))
            if y > fy:
                new.append((fx, fy, fw, y - fy))
            if y + h < fy + fh:
                new.append((fx, y + h, fw, fy + fh - y - h))
        self.free = [r for r in new if not any(r != o and r[0] >= o[0] - 1e-9 and r[1] >= o[1] - 1e-9 and
                                                r[0] + r[2] <= o[0] + o[2] + 1e-9 and r[1] + r[3] <= o[1] + o[3] + 1e-9
                                                for o in new)]
        return x, y, rot


def build_uvs():
    rest, cls = body_uvs()
    smart_project(body, rest)
    for ob in ATLAS[1:]:
        smart_project(ob)
    # collect islands, bring each to mm scale x density
    items = []
    for ob in ATLAS:
        uv = ob.data.uv_layers.active.data
        for faces in islands(ob):
            if ob is body:
                c = cls[faces[0]]
                analytic = c in (UV_BACK, UV_STRIP, UV_POCKET)
                k = 1.0 if analytic else island_scale(ob, faces) * CLASS_DENSITY.get(c, 1.0)
            else:
                k = island_scale(ob, faces) * DENSITY.get(ob.name, 1.0)
                nz = sum(ob.data.polygons[i].normal.z * ob.data.polygons[i].area for i in faces)
                if ob is home and nz < 0:                  # hidden underside of the home button
                    k *= 0.1
            loops = [li for i in faces for li in range(ob.data.polygons[i].loop_start,
                                                       ob.data.polygons[i].loop_start + ob.data.polygons[i].loop_total)]
            pts = np.array([uv[li].uv * k for li in loops])
            lo = pts.min(0)
            items.append(dict(ob=ob, loops=loops, pts=pts - lo, size=pts.max(0) - lo))
    items.sort(key=lambda it: -max(it["size"]) * min(it["size"]))
    total = sum(float(it["size"][0] * it["size"][1]) for it in items)
    S = math.sqrt(total) * 1.05
    while True:
        pad = S / TEX_RES * 6                     # 6 px gutter at the web resolution
        pk, placed = MaxRects(S, S), []
        for it in items:
            w, h = it["size"] + pad
            r = pk.insert(w, h)
            if r is None:
                break
            placed.append(r)
        if len(placed) == len(items):
            break
        S *= 1.02
    for it, (x, y, rot) in zip(items, placed):
        uv = it["ob"].data.uv_layers.active.data
        p = it["pts"]
        if rot:
            p = np.stack([it["size"][1] - p[:, 1], p[:, 0]], 1)
        p = (p + np.array([x, y]) + pad / 2) / S
        for li, q in zip(it["loops"], p):
            uv[li].uv = q
    print("IPAD_ATLAS mm per side %.1f -> %.2f px/mm at %d" % (S, TEX_RES / S, TEX_RES), "islands", len(items))
    return S


def planar_uv(ob, axes=(0, 1), flip_u=False):
    me = ob.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uv = me.uv_layers.active.data
    co = np.array([v.co[:] for v in me.vertices])[:, axes]
    lo, hi = co.min(0), co.max(0)
    span = (hi - lo).max()
    for l in me.loops:
        u, v = (co[l.vertex_index] - lo) / span
        uv[l.index].uv = ((1 - u) if flip_u else u, v)


S_ATLAS = build_uvs()
planar_uv(O["Glass"])
planar_uv(O["Back Logo"], flip_u=True)
planar_uv(O["Back Wordmark"], flip_u=True)

# =================================================================== 2. graphics mask (Workbench render)
MASK_X0, MASK_Y0, MASK_W, MASK_H = -24.0, 8.0, 48.0, 38.0       # mm, world XY
MASK_PPMM = 20 if FAST else 60
RED, GREEN, BLUE = (1, 0, 0, 1), (0, 1, 0, 1), (0, 0, 1, 1)
CAPACITY_BADGE = None                          # e.g. "16GB"; None = no capacity badge (unit-specific)
mscene = bpy.data.scenes.new("ipad_mask")
mcol = mscene.collection
CAP = 0.727                                    # Inter cap height / em


def mobj(name, me, color):
    ob = bpy.data.objects.new(name, me)
    ob.color = color
    mcol.objects.link(ob)
    return ob


def poly_mesh(name, polys, color, z=0.0):
    """Filled polygons (lists of (x, y) mm, reading frame seen from the back) -> mesh, mirrored to world."""
    bm = bmesh.new()
    for pts in polys:
        vs = [bm.verts.new((-x * MM, y * MM, z)) for x, y in pts]
        bm.faces.new(vs)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return mobj(name, me, color)


def stroke_polys(pts, w, closed=False):
    """Thick polyline as quads (mm)."""
    out = []
    P = pts + ([pts[0]] if closed else [])
    for a, b in zip(P, P[1:]):
        d = Vector((b[0] - a[0], b[1] - a[1]))
        if d.length == 0:
            continue
        n = Vector((-d.y, d.x)).normalized() * w / 2
        e = d.normalized() * w / 2                  # extend so joints overlap
        a2, b2 = Vector(a) - e, Vector(b) + e
        out.append([tuple(a2 - n), tuple(b2 - n), tuple(b2 + n), tuple(a2 + n)])
    return out


def rrect_pts(cx, cy, w, h, r, k=8):
    pts = []
    for ox, oy, a0 in ((w / 2 - r, -h / 2 + r, -90), (w / 2 - r, h / 2 - r, 0),
                       (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180)):
        for i in range(k + 1):
            a = math.radians(a0 + 90 * i / k)
            pts.append((cx + ox + r * math.cos(a), cy + oy + r * math.sin(a)))
    return pts


def circle_pts(cx, cy, r, n=48):
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def text_obj(name, body_txt, cap_mm, color):
    """Text (bundled Inter font, OFL) -> mesh in the reading frame; returns (obj, (x0, x1)) in mm."""
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = body_txt
    cu.size = cap_mm / CAP * MM
    cu.align_x = 'LEFT'
    tmp = bpy.data.objects.new(name + "_tmp", cu)
    scene.collection.objects.link(tmp)                 # evaluate in the main scene's depsgraph
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    scene.collection.objects.unlink(tmp)
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)
    xs = [v.co.x for v in me.vertices]
    return me, (min(xs) / MM, max(xs) / MM)


def place_text(name, me, x_origin, baseline, scale, color):
    """Put the text's local origin at reading-frame (x_origin, baseline) mm, mirrored to world
    (reading frame = as seen from the back, so world x = -reading x)."""
    me.transform(Matrix.Diagonal((-scale, scale, 1, 1)))
    me.transform(Matrix.Translation((-x_origin * MM, baseline * MM, 0)))
    return mobj(name, me, color)


def build_mask_shapes():
    # --- home button: ring (red) and rounded-square glyph (blue), world front coords (no mirror needed:
    # both are symmetric about x = 0)
    ring_o, ring_i = circle_pts(0, HOME_Y, HOME_R + 0.05, 96), circle_pts(0, HOME_Y, 4.85, 96)
    ring_q = [[ring_o[i], ring_o[(i + 1) % 96], ring_i[(i + 1) % 96], ring_i[i]] for i in range(96)]
    poly_mesh("m_home_ring", ring_q, RED)
    g_o, g_i = rrect_pts(0, HOME_Y, 3.6, 3.6, 0.95), rrect_pts(0, HOME_Y, 2.9, 2.9, 0.62)
    n = len(g_o)
    poly_mesh("m_home_glyph", [[g_o[i], g_o[(i + 1) % n], g_i[(i + 1) % n], g_i[i]] for i in range(n)], BLUE)

    # --- back engraving (green), reading frame seen from the back. Positions: model-brief 3 (I6).
    # capacity badge (6.8 x 3.6 outline at y 40.8): off by default. The Wi-Fi model came in 16/32/64 GB,
    # so the badge is unit-specific (D F7); set CAPACITY_BADGE = "16GB" (etc.) to bake it.
    if CAPACITY_BADGE:
        bo, bi = rrect_pts(0, 40.8, 6.8, 3.6, 0.65), rrect_pts(0, 40.8, 6.8 - 0.36, 3.6 - 0.36, 0.47)
        n = len(bo)
        poly_mesh("m_badge", [[bo[i], bo[(i + 1) % n], bi[(i + 1) % n], bi[i]] for i in range(n)], GREEN)
        me, (x0, x1) = text_obj("m_badge_txt", CAPACITY_BADGE, 1.55, GREEN)
        place_text("m_badge_txt", me, -(x1 + x0) / 2, 40.8 - 1.55 / 2, 1.0, GREEN)

    # small print: generic (D F6/F7), Wi-Fi has no IMEI line; line 1 is 39.2 mm wide, pitch 2.0 mm,
    # top of the block at y 33.9
    cap = 0.9
    lines = [["Designed by Apple in California  Assembled in China  Model A1219"],
             ["Rated 5V ", None, " 2A max.  Complies with the Canadian ICES-003"],
             ["Class B specifications."]]
    me1, (a, b) = text_obj("m_l1_probe", lines[0][0], cap, GREEN)
    k = 39.2 / (b - a)                                          # scale so line 1 is 39.2 mm wide
    bpy.data.meshes.remove(me1)
    for li, parts in enumerate(lines):
        base = 33.9 - cap * k - li * 2.0
        segs, widths = [], []
        for p in parts:
            if p is None:                                       # DC symbol: bar over three dashes
                segs.append(None)
                widths.append(cap * k * 1.15)
            else:
                me, (a, b) = text_obj(f"m_l{li}", p, cap * k, GREEN)
                segs.append((me, a))
                widths.append(_adv(p, cap * k))
        x = -sum(widths) / 2
        for s, w in zip(segs, widths):
            if s is None:
                h = cap * k
                bar = [(x + 0.05 * w, base + 0.62 * h), (x + 0.95 * w, base + 0.62 * h),
                       (x + 0.95 * w, base + 0.74 * h), (x + 0.05 * w, base + 0.74 * h)]
                dashes = [[(x + w * (0.05 + j * 0.33), base + 0.3 * h), (x + w * (0.05 + j * 0.33 + 0.23), base + 0.3 * h),
                           (x + w * (0.05 + j * 0.33 + 0.23), base + 0.42 * h), (x + w * (0.05 + j * 0.33), base + 0.42 * h)]
                          for j in range(3)]
                poly_mesh("m_dc", [bar] + dashes, GREEN)
            else:
                me, a = s
                place_text("m_print", me, x, base, 1.0, GREEN)
            x += w

    # regulatory symbol row: 30.6 mm wide, y 20.0 .. 24.2 (generic: FC, WEEE bin, CE, alert)
    y0, y1 = 20.0, 24.2
    hgt = y1 - y0
    sw = 0.28
    items = []
    me, (a, b) = text_obj("m_fc", "FC", hgt * 0.95, GREEN)
    items.append(("text", me, a, b - a))
    items.append(("bin", None, 0, hgt * 0.78))
    me, (a, b) = text_obj("m_ce", "CE", hgt * 0.95, GREEN)
    items.append(("text", me, a, b - a))
    items.append(("alert", None, 0, hgt))
    gap = (30.6 - sum(w for *_, w in items)) / (len(items) - 1)
    x = -15.3
    for kind, me, a, w in items:
        if kind == "text":
            place_text("m_sym", me, x - a, y0 + hgt * 0.025, 1.0, GREEN)
        elif kind == "bin":
            cx = x + w / 2
            body_ = [(cx - w * 0.32, y0 + hgt * 0.12), (cx + w * 0.32, y0 + hgt * 0.12),
                     (cx + w * 0.38, y0 + hgt * 0.78), (cx - w * 0.38, y0 + hgt * 0.78)]
            polys = stroke_polys(body_, sw, closed=True)
            polys += stroke_polys([(cx - w * 0.46, y0 + hgt * 0.86), (cx + w * 0.46, y0 + hgt * 0.86)], sw)
            polys += stroke_polys([(x, y0), (x + w, y1)], sw) + stroke_polys([(x, y1), (x + w, y0)], sw)
            polys += stroke_polys(circle_pts(cx + w * 0.22, y0 + hgt * 0.1, hgt * 0.07, 12), sw * 0.8, closed=True)
            poly_mesh("m_bin", polys, GREEN)
        else:
            cx, cy = x + w / 2, (y0 + y1) / 2
            polys = stroke_polys(circle_pts(cx, cy, hgt / 2 - sw / 2, 48), sw, closed=True)
            polys.append([(cx - 0.22, cy - 0.35), (cx + 0.22, cy - 0.35), (cx + 0.16, cy + 1.3), (cx - 0.16, cy + 1.3)])
            polys.append(rrect_pts(cx, cy - 0.95, 0.42, 0.42, 0.2, 3))
            poly_mesh("m_alert", polys, GREEN)
        x += w + gap


def _adv(txt, cap_mm):
    """Advance width of a text run (mm) incl. trailing spaces: measured with a guard glyph."""
    me, (a, b) = text_obj("m_adv", txt + "|", cap_mm, GREEN)
    me2, (c, d) = text_obj("m_adv2", "|", cap_mm, GREEN)
    adv = b - (d - c)
    bpy.data.meshes.remove(me)
    bpy.data.meshes.remove(me2)
    return adv


def render_mask():
    build_mask_shapes()
    cam_d = bpy.data.cameras.new("mask_cam")
    cam_d.type, cam_d.ortho_scale = 'ORTHO', max(MASK_W, MASK_H) * MM
    cam = bpy.data.objects.new("mask_cam", cam_d)
    mcol.objects.link(cam)
    cam.location = ((MASK_X0 + MASK_W / 2) * MM, (MASK_Y0 + MASK_H / 2) * MM, 0.5)
    mscene.camera = cam
    w = bpy.data.worlds.new("mask_world")
    w.color = (0, 0, 0)
    mscene.world = w
    r = mscene.render
    r.engine = 'BLENDER_WORKBENCH'
    r.resolution_x, r.resolution_y = int(MASK_W * MASK_PPMM), int(MASK_H * MASK_PPMM)
    r.resolution_percentage = 100
    r.image_settings.file_format = 'PNG'
    r.film_transparent = False
    sh = mscene.display.shading
    sh.light, sh.color_type = 'FLAT', 'OBJECT'
    sh.show_object_outline = False
    sh.background_type = 'WORLD'
    mscene.display.render_aa = '16'
    mscene.view_settings.view_transform = 'Standard'
    path = os.path.join(TMP, "mask.png")
    r.filepath = path
    win_scene = bpy.context.window.scene if bpy.context.window else None
    bpy.ops.render.render(write_still=True, scene=mscene.name)
    img = bpy.data.images.load(path)
    img.colorspace_settings.name = 'Non-Color'
    for o in list(mcol.objects):
        me = o.data
        bpy.data.objects.remove(o)
        if isinstance(me, bpy.types.Mesh):
            bpy.data.meshes.remove(me)
    bpy.data.scenes.remove(mscene)
    return img


MASK_IMG = render_mask()

# =================================================================== 3. bake materials + bake
def hexlin(h):
    return G["hex_lin"](h)


class NB:
    """Tiny node-building helper."""

    def __init__(self, nt):
        self.nt, self.n = nt, nt.nodes

    def node(self, t, **kw):
        nd = self.n.new(t)
        for k, v in kw.items():
            setattr(nd, k, v)
        return nd

    def link(self, a, b):
        self.nt.links.new(a, b)

    def put(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.link(v, sock)
        else:
            sock.default_value = v

    def math(self, op, a, b=0.0, clamp=False):
        nd = self.node('ShaderNodeMath', operation=op, use_clamp=clamp)
        self.put(nd.inputs[0], a)
        self.put(nd.inputs[1], b)
        return nd.outputs[0]

    def mixf(self, f, a, b):
        nd = self.node('ShaderNodeMix', data_type='FLOAT')
        self.put(nd.inputs[0], f)
        self.put(nd.inputs[2], a)
        self.put(nd.inputs[3], b)
        return nd.outputs[0]

    def mixc(self, f, a, b):
        nd = self.node('ShaderNodeMix', data_type='RGBA')
        self.put(nd.inputs[0], f)
        self.put(nd.inputs[6], a)
        self.put(nd.inputs[7], b)
        return nd.outputs[2]

    def sep(self, vec):
        nd = self.node('ShaderNodeSeparateXYZ')
        self.put(nd.inputs[0], vec)
        return nd.outputs

    def texco(self):
        if not hasattr(self, "_tc"):
            self._tc = self.node('ShaderNodeTexCoord')
        return self._tc

    def mask(self):
        """Mask channels (R ring, G engrave, B glyph) sampled by object XY."""
        if hasattr(self, "_mask"):
            return self._mask
        vm = self.node('ShaderNodeVectorMath', operation='MULTIPLY_ADD')
        self.link(self.texco().outputs["Object"], vm.inputs[0])
        vm.inputs[1].default_value = (1 / (MASK_W * MM), 1 / (MASK_H * MM), 0)
        vm.inputs[2].default_value = (-MASK_X0 / MASK_W, -MASK_Y0 / MASK_H, 0)
        im = self.node('ShaderNodeTexImage', image=MASK_IMG, extension='CLIP', interpolation='Linear')
        self.link(vm.outputs[0], im.inputs[0])
        sc = self.node('ShaderNodeSeparateColor')
        self.link(im.outputs["Color"], sc.inputs[0])
        self._mask = sc.outputs
        return self._mask

    def grain(self, scale_mm, detail=3.0):
        nz = self.node('ShaderNodeTexNoise')
        nz.noise_dimensions = '3D'
        self.link(self.texco().outputs["Object"], nz.inputs["Vector"])
        nz.inputs["Scale"].default_value = 1.0 / (scale_mm * MM)
        nz.inputs["Detail"].default_value = detail
        nz.inputs["Roughness"].default_value = 0.55
        return nz.outputs["Fac"]


GRAIN_MM = 0.35          # bead-blast feature size used in the bake (finer would alias at ~8 px/mm)
GRAIN_DEPTH = 0.015      # mm bump scale for the grain: ~0.5 deg, 1-2 levels in 8-bit (stronger reads as orange peel)
ETCH_DEPTH = 0.004       # mm: laser etch reads as a faint relief edge


def surface(nb, cls):
    """Returns (base color, roughness, metallic, height mm) sockets/values per surface class."""
    if cls in ("alu", "button"):
        base = hexlin("#9f9e9b" if cls == "alu" else "#aeadaa")
        r0 = 0.45 if cls == "alu" else 0.4
        g = nb.grain(GRAIN_MM)
        g2 = nb.grain(GRAIN_MM * 6, detail=1.0)          # faint low-frequency mottling
        rough = nb.math('ADD', r0, nb.math('MULTIPLY', nb.math("SUBTRACT", g, 0.5), 0.12))
        rough = nb.math('ADD', rough, nb.math('MULTIPLY', nb.math('SUBTRACT', g2, 0.5), 0.015))
        col = nb.mixc(nb.math('MULTIPLY', nb.math('SUBTRACT', g2, 0.5), 0.04), base, hexlin("#8d8c89"))
        height = nb.math('MULTIPLY', g, GRAIN_DEPTH)
        metal = 1.0
        if cls == "alu":
            m = nb.mask()
            ny = nb.sep(nb.texco().outputs["Normal"])[2]
            back = nb.math('LESS_THAN', ny, -0.3)
            e = nb.math('MULTIPLY', m[1], back)
            col = nb.mixc(e, col, hexlin("#3a3532"))
            rough = nb.mixf(e, rough, 0.6)
            metal = nb.mixf(e, 1.0, 0.0)
            height = nb.math('SUBTRACT', height, nb.math('MULTIPLY', e, ETCH_DEPTH))
        return col, rough, metal, height
    if cls == "seam":
        return hexlin("#0c0d0d"), 0.6, 0.0, None
    if cls == "port":
        return hexlin("#131414"), 0.7, 0.0, None
    if cls == "home":
        m = nb.mask()
        col = nb.mixc(m[0], hexlin("#121313"), hexlin("#4b4e4e"))
        col = nb.mixc(m[2], col, hexlin("#c4c6c5"))
        rough = nb.mixf(m[0], 0.22, 0.18)
        metal = nb.mixf(m[0], 0.0, 0.6)
        return col, nb.mixf(m[2], rough, 0.4), nb.mixf(m[2], metal, 0.0), None
    if cls in ("grille", "grille_fine"):
        p = 0.32 if cls == "grille" else 0.16              # mesh pitch mm (est from I12; mic finer)
        xyz = nb.sep(nb.texco().outputs["Object"])
        wx = nb.math('LESS_THAN', nb.math('FRACT', nb.math('MULTIPLY', xyz[0], 1 / (p * MM))), 0.38)
        wz = nb.math('LESS_THAN', nb.math('FRACT', nb.math('MULTIPLY', xyz[2], 1 / (p * MM))), 0.38)
        wire = nb.math('MAXIMUM', wx, wz)
        return (nb.mixc(wire, hexlin("#060606"), hexlin("#8a8a87")), nb.mixf(wire, 0.9, 0.45),
                nb.mixf(wire, 0.0, 1.0), None)
    if cls == "contact":
        xyz = nb.sep(nb.texco().outputs["Object"])
        nz = nb.sep(nb.texco().outputs["Normal"])[2]
        pitch, n = 0.6, 30
        u = nb.math('MULTIPLY', nb.math('ADD', xyz[0], pitch * n / 2 * MM), 1 / (pitch * MM))
        pad = nb.math('LESS_THAN', nb.math('FRACT', u), 0.55)
        pad = nb.math('MULTIPLY', pad, nb.math('LESS_THAN', nb.math('ABSOLUTE', xyz[0]), pitch * n / 2 * MM))
        pad = nb.math('MULTIPLY', pad, nb.math('GREATER_THAN', nz, 0.5))
        pad = nb.math('MULTIPLY', pad, nb.math('GREATER_THAN', xyz[1], 1.5 * MM))
        return (nb.mixc(pad, hexlin("#151515"), hexlin("#d9b25a")), nb.mixf(pad, 0.5, 0.28),
                nb.mixf(pad, 0.0, 1.0), None)
    raise KeyError(cls)


CLASS_OF_MAT = {"ipad_aluminium": "alu", "ipad_seam": "seam", "ipad_port": "port", "ipad_button": "button",
                "ipad_home": "home", "ipad_grille": "grille", "ipad_contact": "contact"}
bake_mats = {}


def bake_material(cls):
    if cls in bake_mats:
        return bake_mats[cls]
    m = bpy.data.materials.new("bake_" + cls)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    nb = NB(nt)
    col, rough, metal, height = surface(nb, cls)
    out = nb.node('ShaderNodeOutputMaterial')
    emit = nb.node('ShaderNodeEmission')
    comb = nb.node('ShaderNodeCombineColor')
    bsdf = nb.node('ShaderNodeBsdfPrincipled')
    comb.inputs[0].default_value = 1.0
    nb.put(comb.inputs[1], rough)
    nb.put(comb.inputs[2], metal)
    if height is not None:
        bump = nb.node('ShaderNodeBump')
        bump.inputs["Strength"].default_value = 1.0
        bump.inputs["Distance"].default_value = MM          # height is in mm
        nb.put(bump.inputs["Height"], height)
        nb.link(bump.outputs["Normal"], bsdf.inputs["Normal"])
    img = nb.node('ShaderNodeTexImage')
    nt.nodes.active = img
    bake_mats[cls] = dict(mat=m, nb=nb, col=col, comb=comb, emit=emit, bsdf=bsdf, out=out, img=img)
    return bake_mats[cls]


def set_pass(kind, image):
    for b in bake_mats.values():
        nb, nt = b["nb"], b["mat"].node_tree
        for l in list(b["out"].inputs["Surface"].links) + list(b["emit"].inputs["Color"].links):
            nt.links.remove(l)
        if kind == "base":
            nb.put(b["emit"].inputs["Color"], b["col"])
            nb.link(b["emit"].outputs[0], b["out"].inputs["Surface"])
        elif kind == "orm":
            nb.link(b["comb"].outputs[0], b["emit"].inputs["Color"])
            nb.link(b["emit"].outputs[0], b["out"].inputs["Surface"])
        else:                                                   # normal / ao
            nb.link(b["bsdf"].outputs[0], b["out"].inputs["Surface"])
        b["img"].image = image
        nt.nodes.active = b["img"]


orig_slots = {}
for ob in ATLAS:
    orig_slots[ob.name] = [s.material for s in ob.material_slots]
    for s in ob.material_slots:
        c = CLASS_OF_MAT[s.material.name] if s.material else "alu"
        s.material = bake_material("grille_fine" if ob.name == "Mic Grille" else c)["mat"]

scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.use_denoising = False
scene.render.bake.margin = 16 if not FAST else 4
scene.render.bake.use_clear = True
scene.render.bake.target = 'IMAGE_TEXTURES'


def new_img(name, res, noncolor):
    im = bpy.data.images.new(name, res, res, alpha=False, float_buffer=False)
    im.colorspace_settings.name = 'Non-Color' if noncolor else 'sRGB'
    return im


def do_bake(kind, res, noncolor, samples=1):
    im = new_img("bake_" + kind, res, noncolor)
    set_pass(kind, im)
    scene.cycles.samples = samples
    bpy.ops.object.select_all(action='DESELECT')
    for ob in ATLAS:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = body
    t = {"base": 'EMIT', "orm": 'EMIT', "normal": 'NORMAL', "ao": 'AO'}[kind]
    kw = dict(type=t)
    if t == 'NORMAL':
        kw.update(normal_space='TANGENT', normal_r='POS_X', normal_g='POS_Y', normal_b='POS_Z')
    bpy.ops.object.bake(**kw)
    print("IPAD_BAKED", kind, res)
    return im


def pixels(im):
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(a)
    return a.reshape(im.size[1], im.size[0], 4)


def down(a, f):
    if f == 1:
        return a
    h, w, c = a.shape
    return a.reshape(h // f, f, w // f, f, c).mean((1, 3))


scene.world.light_settings.distance = 0.004          # AO reach 4 mm: ports, seams, button roots
im_base = do_bake("base", BAKE_RES, False)
im_orm = do_bake("orm", BAKE_RES, True)
im_nrm = do_bake("normal", BAKE_RES, True)
im_ao = do_bake("ao", AO_RES, True, samples=16 if FAST else 96)

f = BAKE_RES // TEX_RES
base = down(pixels(im_base), f)
orm = down(pixels(im_orm), f)
nrm = down(pixels(im_nrm), f)
v = nrm[..., :3] * 2 - 1
v /= np.linalg.norm(v, axis=2, keepdims=True) + 1e-8
nrm[..., :3] = v * 0.5 + 0.5
ao = pixels(im_ao)
ao = down(ao, AO_RES // TEX_RES) if AO_RES > TEX_RES else ao
orm[..., 0] = np.clip(ao[..., 0] * 0.85 + 0.15, 0, 1)   # keep AO gentle (glTF occlusion, R channel)


def save_png(name, arr, noncolor):
    path = os.path.join(TEX_DIR if not FAST else TMP, name)
    im = bpy.data.images.new(name, arr.shape[1], arr.shape[0], alpha=False)
    im.colorspace_settings.name = 'Non-Color' if noncolor else 'sRGB'
    arr = arr.copy()
    arr[..., 3] = 1.0
    im.pixels.foreach_set(arr.ravel())
    im.filepath_raw = path
    im.file_format = 'PNG'
    im.save()
    bpy.data.images.remove(im)
    print("IPAD_TEX", path, arr.shape[1], "x", arr.shape[0])
    return path


os.makedirs(TEX_DIR, exist_ok=True)
P_BASE = save_png("ipad_body_basecolor.png", base, False)
P_ORM = save_png("ipad_body_orm.png", orm, True)
P_NRM = save_png("ipad_body_normal.png", nrm, True)
for im in (im_base, im_orm, im_nrm, im_ao, MASK_IMG):
    bpy.data.images.remove(im)

# =================================================================== 4. final material, cleanup
def gltf_output_group():
    """The node group the glTF exporter reads for occlusion ('glTF Material Output')."""
    g = bpy.data.node_groups.get("glTF Material Output")
    if g is None:
        g = bpy.data.node_groups.new("glTF Material Output", 'ShaderNodeTree')
        g.interface.new_socket("Occlusion", in_out='INPUT', socket_type='NodeSocketFloat')
        g.interface.new_socket("Thickness", in_out='INPUT', socket_type='NodeSocketFloat')
    return g


def load_img(path, noncolor):
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = 'Non-Color' if noncolor else 'sRGB'
    if not FAST:
        im.filepath = bpy.path.relpath(path, start=ROOT) if bpy.data.filepath else "//textures/" + os.path.basename(path)
    return im


fin = MAT["alu"]
fin.node_tree.nodes.clear()
nb = NB(fin.node_tree)
out = nb.node('ShaderNodeOutputMaterial', location=(600, 0))
bsdf = nb.node('ShaderNodeBsdfPrincipled', location=(300, 0))
nb.link(bsdf.outputs[0], out.inputs["Surface"])
t_base = nb.node('ShaderNodeTexImage', location=(-300, 300), image=load_img(P_BASE, False))
t_orm = nb.node('ShaderNodeTexImage', location=(-300, 0), image=load_img(P_ORM, True))
t_nrm = nb.node('ShaderNodeTexImage', location=(-300, -300), image=load_img(P_NRM, True))
sep = nb.node('ShaderNodeSeparateColor', location=(0, 0))
nmap = nb.node('ShaderNodeNormalMap', location=(0, -300))
nb.link(t_base.outputs["Color"], bsdf.inputs["Base Color"])
nb.link(t_orm.outputs["Color"], sep.inputs[0])
nb.link(sep.outputs[1], bsdf.inputs["Roughness"])
nb.link(sep.outputs[2], bsdf.inputs["Metallic"])
nb.link(t_nrm.outputs["Color"], nmap.inputs["Color"])
nb.link(nmap.outputs[0], bsdf.inputs["Normal"])
grp = nb.node('ShaderNodeGroup', location=(300, -400))
grp.node_tree = gltf_output_group()
nb.link(sep.outputs[0], grp.inputs["Occlusion"])
fin.diffuse_color = G["hex_lin"]("#9f9e9b")

for ob in ATLAS:                                   # single slot, single material on every atlas object
    me = ob.data
    me.polygons.foreach_set("material_index", [0] * len(me.polygons))
    me.materials.clear()
    me.materials.append(fin)
for cls, b in bake_mats.items():
    bpy.data.materials.remove(b["mat"])
for name in ("ipad_seam", "ipad_port", "ipad_button", "ipad_home", "ipad_grille", "ipad_contact"):
    m = bpy.data.materials.get(name)
    if m and m.users == 0:
        bpy.data.materials.remove(m)
for ob in ATLAS:
    if "uvclass" in ob.data.attributes:
        ob.data.attributes.remove(ob.data.attributes["uvclass"])


# =================================================================== checks
parts = [o for o in G["COL"].objects if o.type == 'MESH']
dg = bpy.context.evaluated_depsgraph_get()
lo, hi, tris, stats = Vector((1e9,) * 3), Vector((-1e9,) * 3), 0, {}
for o in parts:
    me = o.evaluated_get(dg).data
    me.calc_loop_triangles()
    stats[o.name] = len(me.loop_triangles)
    tris += len(me.loop_triangles)
    if o.name in ("Body", "Glass", "Back Logo"):
        for vv in me.vertices:
            w = o.matrix_world @ vv.co
            lo = Vector(map(min, lo, w))
            hi = Vector(map(max, hi, w))
bb = [round(x / MM, 3) for x in (*lo, *hi)]
print("IPAD_FINAL_BBOX_MM", bb)
print("IPAD_FINAL_TRIS", tris, stats)
assert abs(bb[0] + HX) < 0.01 and abs(bb[3] - HX) < 0.01, bb
assert abs(bb[1]) < 0.01 and abs(bb[4] - H) < 0.01, bb
assert abs(bb[2]) < 0.01 and abs(bb[5] - D) < 0.01, bb
uvd = O["display"].data.uv_layers.active.data
assert sorted(tuple(round(c, 6) for c in l.uv) for l in uvd) == [(0, 0), (0, 1), (1, 0), (1, 1)]

# =================================================================== 5. final renders + save
camera, C, views = G["camera"], G["CENTER"], G["views"]
r = scene.render
r.engine = 'BLENDER_EEVEE'
try:
    scene.eevee.taa_render_samples = 64
except Exception:
    pass


def mmv(x, y, z):
    return Vector((x * MM, y * MM, z * MM))


EZ = G["EDGE_ZC"]
closeups = [
    ("closeup_home_button", camera("Cam Home", mmv(0, HOME_Y - 34, D + 60), lens=100,
                                   target=mmv(0, HOME_Y, D)), None, (1200, 900)),
    ("closeup_home_side", camera("Cam Home Side", mmv(14, HOME_Y - 62, D + 5), up=(0, 0, 1), lens=100,
                                 target=mmv(0, HOME_Y, D - 0.2)), None, (1400, 700)),
    ("closeup_bottom_edge", camera("Cam Bottom Edge", mmv(28, -150, EZ + 70), lens=85,
                                   target=mmv(28, 0, EZ)), None, (1800, 800)),
    ("closeup_dock", camera("Cam Dock", mmv(6, -48, EZ + 16), lens=100, target=mmv(0, 0, G["DOCK_ZC"])), None, (1400, 800)),
    ("closeup_top_edge", camera("Cam Top Edge", mmv(3, H + 420, EZ + 110), lens=85,
                                target=mmv(0, H, EZ)), None, (1800, 700)),
    ("closeup_top_jack_mic", camera("Cam Top Jack", mmv(-62, H + 45, EZ + 22), lens=100,
                                    target=mmv(-62, H, EZ)), None, (1400, 800)),
    ("closeup_right_edge", camera("Cam Right Edge", mmv(HX + 110, H - 44, EZ + 50), lens=100,
                                  target=mmv(HX, H - 44, EZ)), None, (900, 1300)),
    ("closeup_back_logo", camera("Cam Back Logo", mmv(0, 88, -500), target=mmv(0, 88, 0)), 0.150, (900, 1500)),
    ("closeup_back_print", camera("Cam Back Print", mmv(0, 34, -500), target=mmv(0, 34, 0)), 0.046, (1600, 1200)),
]
for _, cam, ortho, _ in closeups:
    if ortho:
        cam.data.type, cam.data.ortho_scale = 'ORTHO', ortho
    cam.data.clip_start = 0.002
views = list(views) + closeups

if not FAST:
    bpy.ops.wm.save_as_mainfile(filepath=G["BLEND"], compress=True, relative_remap=True)
if DO_RENDER:
    os.makedirs(RENDER_DIR, exist_ok=True)
    for name, cam, _, (rx, ry) in views:
        scene.camera = cam
        r.resolution_x, r.resolution_y = rx, ry
        r.filepath = os.path.join(RENDER_DIR, name + ".png")
        bpy.ops.render.render(write_still=True)
        print("IPAD_RENDER", r.filepath)
scene.camera = views[0][1]
r.resolution_x, r.resolution_y = 1000, 1300
bpy.data.orphans_purge(do_recursive=True)
if not FAST:
    bpy.ops.wm.save_as_mainfile(filepath=G["BLEND"], compress=True, relative_remap=True)
    print("IPAD_FINISH_SAVED", G["BLEND"])
else:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(TMP, "ipad_fast.blend"), copy=True)
    print("IPAD_FAST_TMP", TMP)
