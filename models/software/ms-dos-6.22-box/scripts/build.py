"""
Microsoft MS-DOS 6.22 Upgrade retail box (US, 3.5" high-density disks, 1994) + contents, as separate animatable parts.
Procedural build for Blender 5.x, same pattern as ../../windows-95-box/scripts/build.py and ../../windows-31-box.
Run from the model folder:   blender -b --factory-startup -P scripts/build.py

Outputs: ms-dos-6.22-box.blend, ms-dos-6.22-box.glb (Draco, WEBP), textures/*.png, renders/*.png,
         and a copy of the GLB in 3d-web/public/.
All artwork is drawn in-script: flat polygons, text curves (fonts/) and the imported 1987 Microsoft logo SVG
(reference/logos/), rendered with ortho Workbench "art scenes".  The "MS DOS" cover illustration (sketched "MS" +
extruded "DOS") is built in numpy from rendered glyph masks (fixed seeds).  Reference scans/photos are layout reference
only and are never used as textures.

Layout source: reference/package/olddos_ru_box_flat_scan_300dpi.jpg (Russian 6.22 Upgrade, all four sides flat, 300 dpi)
for geometry and panel layout; US text/colours from the US photos (ksl_, ebay_, velasco_).  See README.

Axes (Blender): X = box width (left->right seen from the front), -Y = box FRONT, Z = up.  glTF export is +Y up, so in
three.js the box front faces +Z.  Metres in the file (script works in mm).  Box bottom centre = origin.  Scales 1.
"""
import bpy, bmesh, math, os, random, json, struct, re
import numpy as np
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TEX = os.path.join(ROOT, "textures")
REN = os.path.join(ROOT, "renders")
os.makedirs(TEX, exist_ok=True)
os.makedirs(REN, exist_ok=True)
NAME = "ms-dos-6.22-box"
P = "DOS622_"                                       # node name prefix
MM = 0.001
FD = os.path.join(ROOT, "fonts") + "/"
F_GAR = FD + "AppleGaramond.ttf"                    # ITC Garamond Condensed substitute (Microsoft corporate serif)
F_GAR_I = FD + "AppleGaramond-Italic.ttf"
F_GAR_B = FD + "AppleGaramond-Bold.ttf"
F_GAR_L = FD + "AppleGaramond-Light.ttf"
F_GAR_BI = FD + "AppleGaramond-BoldItalic.ttf"
F_HEL = FD + "Helvetica.ttf"
F_HEL_B = FD + "Helvetica-Bold.ttf"
F_HEL_O = FD + "Helvetica-Oblique.ttf"
F_HEL_BO = FD + "Helvetica-Bold-Oblique.ttf"
F_HN = FD + "Helvetica-Neue.ttf"                    # set with sx~0.84 where a condensed regular is needed
F_HN_I = FD + "Helvetica-Neue-Italic.ttf"
F_HNC_B = FD + "Helvetica-Neue-Condensed-Bold.ttf"
F_HNC_K = FD + "Helvetica-Neue-Condensed-Black.ttf"
F_MONO = FD + "Courier-New.ttf"                     # text-mode screen captures
F_MONO_B = FD + "Courier-New-Bold.ttf"
random.seed(622)

# ---------------------------------------------------------------- dimensions (mm)
# Box from the 300 dpi flat scan: front 2401 x 2858 px, spines 583 / 581 px  ->  203.3 x 242.0 x 49.4 mm.
T = 1.5                                   # board thickness
BW, BH, BD = 203.0, 242.0, 49.5
IX, IY = BW / 2 - T, BD / 2 - T           # inner half extents (100.0, 23.25)
RISER = 3.1                               # top of the insert tray plate (plate 1.6 .. 3.1, floor at 1.5)
UG = dict(W=185.0, H=234.0, T=145 * 0.085 + 0.7)   # User's Guide: IA scan 523x663 pt, 290 pages  -> 13.0 thick
LIC = dict(W=178.0, H=190.0, T=0.4)       # License Agreement leaflet (folded sheet with the Product ID)
REG = dict(W=190.0, H=137.0, T=0.35)      # Microsoft Support Network / registration fold card
CPN = dict(W=184.0, H=138.0, T=0.2)       # Conversion Disk Offer coupon
DK = dict(W=90.0, H=94.0, T=3.3)          # 3.5" HD floppy
SH = dict(W=46.0, H=31.0, T=0.1)          # shutter sheet (sits in a 0.2 mm recess)
DPITCH = DK["T"] + 0.55                   # disk spacing inside the pack
PK = dict(W=98.0, H=101.0, P=0.08)        # clear shrink pack holding the 3 disks
PK["T"] = 2 * DPITCH + DK["T"] + 2 * PK["P"] + 0.9
TONGUE = 20.0
GAP = 0.4

# depth stack (y, front -> back) behind the lid's tuck tongue
y = -IY + T + 0.5
STACK = {}
for key, th in (("UG", UG["T"]), ("LIC", LIC["T"]), ("REG", REG["T"]), ("CPN", CPN["T"]), ("PK", PK["T"])):
    STACK[key] = y + th / 2
    y += th + GAP
SPACER_Y = y
COL_TOP = 200.0                           # top of the chipboard back spacer
assert SPACER_Y + 3 * T < IY, "content stack does not fit the box depth"
assert RISER + UG["H"] < BH - 2 * T - 0.5, "guide too tall"
assert UG["W"] / 2 < IX - 0.5 and REG["W"] / 2 < IX - 0.5 and LIC["W"] / 2 < IX and CPN["W"] / 2 < IX
assert DK["W"] < PK["W"] - 2 * PK["P"] and DK["H"] + 1 < PK["H"]
print("STACK", {k: round(v, 2) for k, v in STACK.items()}, "spacer front", round(SPACER_Y, 2), "pack T", round(PK["T"], 2))

# ---------------------------------------------------------------- generic helpers (from the Win 95 build)
def srgb(c):
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def box_bm(bm, x0, x1, y0, y1, z0, z1, mi=0):
    vs = [bm.verts.new(v) for v in [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]]
    idx = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    fs = [bm.faces.new([vs[i] for i in f]) for f in idx]
    for f in fs:
        f.material_index = mi
    return fs

def open_box_bm(bm, x0, x1, y0, y1, z0, z1, t):
    """Closed single-skin carton body with an open top: outer walls + floor, rim, inner walls + inner floor.
    One manifold, no internal (coincident) faces."""
    o = [bm.verts.new(v) for v in [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                                   (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]]
    a0, a1, b0, b1 = x0 + t, x1 - t, y0 + t, y1 - t
    i = [bm.verts.new(v) for v in [(a0, b0, z0 + t), (a1, b0, z0 + t), (a1, b1, z0 + t), (a0, b1, z0 + t),
                                   (a0, b0, z1), (a1, b0, z1), (a1, b1, z1), (a0, b1, z1)]]
    F = bm.faces.new
    F([o[0], o[3], o[2], o[1]])                                   # bottom
    for k in range(4):
        j = (k + 1) % 4
        F([o[k], o[j], o[j + 4], o[k + 4]])                       # outer wall
        F([o[k + 4], o[j + 4], i[j + 4], i[k + 4]])               # rim
        F([i[k], i[k + 4], i[j + 4], i[j]])                       # inner wall (faces inward)
    F([i[0], i[1], i[2], i[3]])                                   # inner floor (faces up)

def prism_bm(bm, pts, y0, y1, mi=0):
    """Extruded polygon (pts in XZ) between y0 and y1."""
    a = [bm.verts.new((x, y0, z)) for x, z in pts]
    b = [bm.verts.new((x, y1, z)) for x, z in pts]
    n = len(pts)
    fs = [bm.faces.new(a[::-1]), bm.faces.new(b)]
    for i in range(n):
        j = (i + 1) % n
        fs.append(bm.faces.new([a[i], a[j], b[j], b[i]]))
    for f in fs:
        f.material_index = mi
    return fs

def prism_z_bm(bm, pts, z0, z1, mi=0):
    """Extruded polygon (pts in XY) between z0 and z1."""
    a = [bm.verts.new((x, yy, z0)) for x, yy in pts]
    b = [bm.verts.new((x, yy, z1)) for x, yy in pts]
    n = len(pts)
    fs = [bm.faces.new(a[::-1]), bm.faces.new(b)]
    for i in range(n):
        j = (i + 1) % n
        fs.append(bm.faces.new([a[i], a[j], b[j], b[i]]))
    for f in fs:
        f.material_index = mi
    return fs

def prism_x_bm(bm, pts, x0, x1, mi=0):
    """Extruded polygon (pts in YZ) between x0 and x1."""
    a = [bm.verts.new((x0, yy, z)) for yy, z in pts]
    b = [bm.verts.new((x1, yy, z)) for yy, z in pts]
    n = len(pts)
    fs = [bm.faces.new(a), bm.faces.new(b[::-1])]
    for i in range(n):
        j = (i + 1) % n
        fs.append(bm.faces.new([a[j], a[i], b[i], b[j]]))
    for f in fs:
        f.material_index = mi
    return fs

def annulus_bm(bm, r0, r1, y0, y1, n=64, cx=0.0, cz=0.0):
    """Ring (disc with a hole) with its axis along Y."""
    def ring(r, yy):
        return [bm.verts.new((cx + r * math.cos(2 * math.pi * i / n), yy, cz + r * math.sin(2 * math.pi * i / n))) for i in range(n)]
    i0, o0, i1, o1 = ring(r0, y0), ring(r1, y0), ring(r0, y1), ring(r1, y1)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([i0[i], o0[i], o0[j], i0[j]])
        bm.faces.new([i1[i], i1[j], o1[j], o1[i]])
        bm.faces.new([o0[i], o1[i], o1[j], o0[j]])
        bm.faces.new([i0[i], i0[j], i1[j], i1[i]])

def circle_pts(cx, cz, r, n=24):
    return [(cx + r * math.cos(2 * math.pi * i / n), cz + r * math.sin(2 * math.pi * i / n)) for i in range(n)]

def bool_cut(bm, boxes=(), cyls=()):
    """Boolean DIFFERENCE (exact solver) of axis-aligned boxes (x0,x1,y0,y1,z0,z1) and Y-axis cylinders
    (cx,cz,r,y0,y1) from the mm-space bmesh.  Returns a new bmesh (all faces material 0)."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new("_bool")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("_bool", me)
    bpy.context.scene.collection.objects.link(ob)
    cutters = []
    for b in boxes:
        cb = bmesh.new()
        box_bm(cb, *b)
        bmesh.ops.recalc_face_normals(cb, faces=cb.faces[:])
        cutters.append(cb)
    for cx, cz, r, y0, y1 in cyls:
        cb = bmesh.new()
        prism_bm(cb, circle_pts(cx, cz, r, 48), y0, y1)
        bmesh.ops.recalc_face_normals(cb, faces=cb.faces[:])
        cutters.append(cb)
    tmp = []
    for k, cb in enumerate(cutters):
        cm = bpy.data.meshes.new("_cut%d" % k)
        cb.to_mesh(cm)
        cb.free()
        co = bpy.data.objects.new("_cut%d" % k, cm)
        bpy.context.scene.collection.objects.link(co)
        co.hide_render = True
        tmp.append(co)
        md = ob.modifiers.new("b%d" % k, 'BOOLEAN')
        md.operation = 'DIFFERENCE'
        md.solver = 'EXACT'
        md.object = co
    dg = bpy.context.evaluated_depsgraph_get()
    me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    out = bmesh.new()
    out.from_mesh(me2)
    for f in out.faces:
        f.material_index = 0
    for o in tmp + [ob]:
        m = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.meshes.remove(m)
    bpy.data.meshes.remove(me2)
    return out

def rule(n, pred, mi, uvf):
    return (Vector(n), pred, mi, uvf)

def make_obj(name, bm, mats, rules=(), loc=(0, 0, 0), parent=None, mesh=None):
    """bm in mm, local to the object's pivot. rules: (normal, pred(centre), mat_index, uv(co)->(u,v))."""
    if mesh is None:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        uvl = bm.loops.layers.uv.new("UVMap")
        for f in bm.faces:
            c = f.calc_center_median()
            hit = None
            for n, pred, mi, uvf in rules:
                if f.normal.dot(n) > 0.99 and pred(c):
                    hit = (mi, uvf)
                    break
            if hit:
                f.material_index = hit[0]
                for l in f.loops:
                    l[uvl].uv = hit[1](l.vert.co)
            else:
                ax = max(range(3), key=lambda i: abs(f.normal[i]))
                a, b = [i for i in range(3) if i != ax]
                for l in f.loops:
                    l[uvl].uv = (l.vert.co[a] * 0.01, l.vert.co[b] * 0.01)
        for v in bm.verts:
            v.co *= MM
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        for m in mats:
            mesh.materials.append(m)
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    if parent:
        ob.parent = parent
        ob.matrix_parent_inverse = Matrix.Identity(4)
    ob.location = Vector(loc) * MM
    return ob

def principled(name, color=(0.5, 0.5, 0.5), metal=0.0, rough=0.5, image=None, spec=0.25):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec
    if image:
        if isinstance(image, str):
            image = bpy.data.images.load(image, check_existing=True)
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = image
        tn.location = (-400, 200)
        nt.links.new(tn.outputs["Color"], bsdf.inputs["Base Color"])
    m.diffuse_color = (*color, 1)
    return m

def multiply_tex(m, k):
    """Multiply a material's base-colour texture by k (white paper must not clip and thin the type)."""
    b = m.node_tree.nodes.get("Principled BSDF")
    t = [n for n in m.node_tree.nodes if n.type == "TEX_IMAGE"][0]
    mix = m.node_tree.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 1.0
    mix.inputs[7].default_value = (k, k, k, 1)
    m.node_tree.links.new(t.outputs["Color"], mix.inputs[6])
    m.node_tree.links.new(mix.outputs[2], b.inputs["Base Color"])

# ---------------------------------------------------------------- numpy image helpers (arrays are bottom-up, like bpy)
def _up(g, h, w):
    ys = np.linspace(0, g.shape[0] - 1.0001, h)
    xs = np.linspace(0, g.shape[1] - 1.0001, w)
    y0 = np.floor(ys).astype(int); x0 = np.floor(xs).astype(int)
    fy = ys - y0; fx = xs - x0
    fy = (fy * fy * (3 - 2 * fy))[:, None]; fx = (fx * fx * (3 - 2 * fx))[None, :]
    a = g[np.ix_(y0, x0)]; b = g[np.ix_(y0, x0 + 1)]; c = g[np.ix_(y0 + 1, x0)]; d = g[np.ix_(y0 + 1, x0 + 1)]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy

def fbm(h, w, seed, cells=6, octaves=4):
    rng = np.random.default_rng(seed)
    n = np.zeros((h, w)); amp, tot = 1.0, 0.0
    for o in range(octaves):
        g = cells * 2 ** o + 3
        n += amp * _up(rng.random((g, g)), h, w)
        tot += amp
        amp *= 0.5
    return n / tot

def _box1(a, r, axis):
    a = np.moveaxis(a, axis, 0)
    pad = [(r + 1, r)] + [(0, 0)] * (a.ndim - 1)
    c = np.cumsum(np.pad(a, pad, mode='edge'), axis=0)
    out = (c[2 * r + 1:] - c[:-2 * r - 1]) / (2 * r + 1)
    return np.moveaxis(out, 0, axis)

def blur(a, r):
    r = max(1, int(r))
    for _ in range(3):
        a = _box1(_box1(a, r, 0), r, 1)
    return a

def shift(a, dx, dy):
    """Shift a 2-D array by integer pixels (dx right, dy up; arrays are bottom-up)."""
    out = np.zeros_like(a)
    h, w = a.shape
    xs0, xs1 = max(0, -dx), min(w, w - dx)
    ys0, ys1 = max(0, -dy), min(h, h - dy)
    out[ys0 + dy:ys1 + dy, xs0 + dx:xs1 + dx] = a[ys0:ys1, xs0:xs1]
    return out

def over(dst, rgb, a):
    """Straight-alpha 'over' of colour rgb (array HxWx3 or tuple) with alpha a (HxW) onto RGBA dst, in place."""
    a = np.clip(a, 0, 1)[..., None]
    rgb = np.asarray(rgb, np.float32)
    da = dst[..., 3:4]
    oa = a + da * (1 - a)
    dst[..., :3] = np.where(oa > 1e-6, (rgb * a + dst[..., :3] * da * (1 - a)) / np.maximum(oa, 1e-6), 0)
    dst[..., 3:4] = oa

def resample(arr, w, h):
    """Bilinear resize of an HxWxC array."""
    H0, W0 = arr.shape[:2]
    ys = np.clip((np.arange(h) + 0.5) * H0 / h - 0.5, 0, H0 - 1.0001)
    xs = np.clip((np.arange(w) + 0.5) * W0 / w - 0.5, 0, W0 - 1.0001)
    y0 = np.floor(ys).astype(int); x0 = np.floor(xs).astype(int)
    fy = (ys - y0)[:, None, None]; fx = (xs - x0)[None, :, None]
    a = arr[np.ix_(y0, x0)]; b = arr[np.ix_(y0, x0 + 1)]; c = arr[np.ix_(y0 + 1, x0)]; d = arr[np.ix_(y0 + 1, x0 + 1)]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy

def _load_px(path):
    img = bpy.data.images.load(path)
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    os.remove(path)
    return a.reshape(h, w, 4)

def _save_px(arr, path):
    h, w = arr.shape[:2]
    if arr.shape[2] == 3:
        arr = np.concatenate([arr, np.ones((h, w, 1), np.float32)], axis=2)
    img = bpy.data.images.new("_save", w, h, alpha=True)
    img.pixels.foreach_set(np.clip(arr, 0, 1).astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)

# ---------------------------------------------------------------- art scene helpers (mm, origin at centre)
def art_scene(name, width_mm, height_mm, res_x, bg=(1, 1, 1), transparent=False, center=(0.0, 0.0)):
    res_y = int(round(res_x * height_mm / width_mm / 4) * 4)
    sc = bpy.data.scenes.new("Art" + name)
    sc.render.engine = 'BLENDER_WORKBENCH'
    sc.display.shading.light = 'FLAT'
    sc.display.shading.color_type = 'MATERIAL'
    sc.render.resolution_x = res_x
    sc.render.resolution_y = res_y
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = 'Standard'
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.display.render_aa = '16'
    w = bpy.data.worlds.new(name + "W")
    w.color = srgb(bg)
    sc.world = w
    cam = bpy.data.objects.new(name + "Cam", bpy.data.cameras.new(name + "Cam"))
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = max(width_mm, height_mm)
    cam.location = (center[0], center[1], 50)
    cam.data.clip_end = 200
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc["W"], sc["H"] = width_mm, height_mm
    sc["C"] = center
    if transparent:
        sc.render.film_transparent = True
        sc.render.image_settings.color_mode = 'RGBA'
    else:
        cx, cy = center
        poly(sc, [(cx - width_mm, cy - height_mm), (cx + width_mm, cy - height_mm), (cx + width_mm, cy + height_mm),
                  (cx - width_mm, cy + height_mm)], bg, z=-1)
    return sc

_matcache = {}
def flat_mat(color):
    """color given in sRGB display values."""
    key = tuple(round(c, 4) for c in color)
    if key not in _matcache:
        m = bpy.data.materials.new("art_%d" % len(_matcache))
        m.diffuse_color = (*srgb(color), 1)
        _matcache[key] = m
    return _matcache[key]

def poly(sc, pts, color, z=0.0):
    me = bpy.data.meshes.new("p")
    me.from_pydata([(x, y, z) for x, y in pts], [], [list(range(len(pts)))])
    me.materials.append(flat_mat(color))
    ob = bpy.data.objects.new("p", me)
    sc.collection.objects.link(ob)
    return ob

def rect(sc, x0, y0, x1, y1, color, z=0.0):
    return poly(sc, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], color, z)

def frame(sc, x0, y0, x1, y1, w, color, z=0.0):
    return [rect(sc, x0, y0, x1, y0 + w, color, z), rect(sc, x0, y1 - w, x1, y1, color, z),
            rect(sc, x0, y0, x0 + w, y1, color, z), rect(sc, x1 - w, y0, x1, y1, color, z)]

def circle(sc, cx, cy, r, color, z=0.0, n=48):
    return poly(sc, circle_pts(cx, cy, r, n), color, z)

def seg(sc, x0, y0, x1, y1, w, color, z=0.0):
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L * w / 2, dx / L * w / 2
    return poly(sc, [(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], color, z)

def text(sc, body, font, size, x, y, color=(0, 0, 0), align='LEFT', z=0.1, rot=0.0, sx=1.0,
         width=None, height=None, spacing=1.0):
    cu = bpy.data.curves.new("t", 'FONT')
    cu.body = body
    cu.font = bpy.data.fonts.load(font, check_existing=True)
    cu.size = size
    cu.align_x = align
    cu.align_y = 'BOTTOM_BASELINE'
    cu.space_character = spacing
    ob = bpy.data.objects.new("t", cu)
    cu.materials.append(flat_mat(color))
    sc.collection.objects.link(ob)
    ob.scale = (sx, 1, 1)
    if width or height:
        dg = sc.view_layers[0].depsgraph
        dg.update()
        d = ob.evaluated_get(dg).dimensions
        s = (width / d.x) if width else (height / d.y)
        cu.size = size * s
    ob.location = (x, y, z)
    ob.rotation_euler = (0, 0, rot)
    return ob

def tdims(sc, ob):
    dg = sc.view_layers[0].depsgraph
    dg.update()
    return ob.evaluated_get(dg).dimensions.copy()

def fit_text(sc, body, font, x, base, cap, length=None, color=(0, 0, 0), rot=0.0, z=0.1, align='LEFT'):
    """Text whose glyph height is `cap` and (optionally) whose run is `length` (x scaled)."""
    ob = text(sc, body, font, 10, x, base, color, align=align, z=z, rot=rot, height=cap)
    if length:
        d = tdims(sc, ob)
        ob.scale = (length / d.x, 1, 1)
    return ob

def para(sc, body, font, size, x, y_top, width, color=(0, 0, 0), align='LEFT', line=1.0, z=0.1, sx=1.0):
    cu = bpy.data.curves.new("para", 'FONT')
    cu.body = body
    cu.font = bpy.data.fonts.load(font, check_existing=True)
    cu.size = size
    cu.align_x = align
    cu.align_y = 'TOP'
    cu.space_line = line
    cu.text_boxes[0].width = width / sx
    ob = bpy.data.objects.new("para", cu)
    cu.materials.append(flat_mat(color))
    sc.collection.objects.link(ob)
    ob.location = (x, y_top, z)
    ob.scale = (sx, 1, 1)
    return ob

def para_h(sc, ob):
    """Height of a wrapped paragraph."""
    return tdims(sc, ob).y

def fit_size(sc, body, font, width):
    ob = text(sc, body, font, 10, 0, 0)
    d = tdims(sc, ob)
    bpy.data.objects.remove(ob)
    return 10 * width / d.x

def _render(sc):
    tmp = os.path.join(TEX, "_tmp_%s.png" % sc.name)
    sc.render.filepath = tmp
    bpy.ops.render.render(write_still=True, scene=sc.name)
    return _load_px(tmp)

def render_art(sc, fname, pastes=(), top=()):
    """Render the art scene to textures/fname.
    pastes: (rgba_array, (x0,y0,x1,y1) mm of the array in face coords) composited over the base render;
    top: art objects rendered (transparent) and composited above the pastes (badges that overlap the illustration)."""
    path = os.path.join(TEX, fname)
    if not pastes and not top:
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True, scene=sc.name)
        return path
    top_names = set(o.name for o in top)
    for o in top:
        o.hide_render = True
    base = _render(sc)
    h, w = base.shape[:2]
    W, H = sc["W"], sc["H"]
    cx, cy = sc["C"]
    ppm = w / W
    for arr, (x0, y0, x1, y1) in pastes:
        c0 = int(round((x0 - (cx - W / 2)) * ppm)); c1 = int(round((x1 - (cx - W / 2)) * ppm))
        r0 = int(round((y0 - (cy - H / 2)) * ppm)); r1 = int(round((y1 - (cy - H / 2)) * ppm))
        img = resample(arr, c1 - c0, r1 - r0)
        a0, a1, b0, b1 = max(c0, 0), min(c1, w), max(r0, 0), min(r1, h)
        if a1 <= a0 or b1 <= b0:
            continue
        sub = img[b0 - r0:b1 - r0, a0 - c0:a1 - c0]
        region = base[b0:b1, a0:a1]
        over(region, sub[..., :3], sub[..., 3])
        base[b0:b1, a0:a1] = region
    if top:
        hidden = []
        for o in sc.collection.objects:
            if o.type == 'CAMERA':
                continue
            if o.name in top_names:
                o.hide_render = False
            elif not o.hide_render:
                o.hide_render = True
                hidden.append(o)
        sc.render.film_transparent = True
        sc.render.image_settings.color_mode = 'RGBA'
        t = _render(sc)
        over(base, t[..., :3], t[..., 3])
    base[..., 3] = 1.0
    _save_px(base, path)
    return path

# ---------------------------------------------------------------- brand elements (real SVG logo)
LOGOS = os.path.join(ROOT, "reference", "logos")
SVG = {}

def load_svgs():
    files = {"mslogo": "Microsoft_logo_(1987).svg"}
    def sfx(o):
        p = o.name.rsplit(".", 1)
        return int(p[1]) if len(p) == 2 and p[1].isdigit() else 0
    for key, fn in files.items():
        before = set(o.name for o in bpy.data.objects)
        bpy.ops.import_curve.svg(filepath=os.path.join(LOGOS, fn))
        new = sorted([o for o in bpy.data.objects if o.name not in before], key=sfx)
        for i, o in enumerate(new):
            o.name = "svg_%s_%03d" % (key, i)
        for c in list(bpy.context.scene.collection.children):
            if ".svg" in c.name:
                bpy.context.scene.collection.children.unlink(c)
        SVG[key] = new

def svg_bounds(objs):
    xs, ys = [], []
    for o in objs:
        for c in o.bound_box:
            v = o.matrix_world @ Vector(c)
            xs.append(v.x); ys.append(v.y)
    return min(xs), min(ys), max(xs), max(ys)

def svg(sc, key, cx, cy, width=None, height=None, rot=0.0, color=None, z=0.05):
    objs = SVG[key]
    x0, y0, x1, y1 = svg_bounds(objs)
    s = width / (x1 - x0) if width else height / (y1 - y0)
    M = Matrix.Translation((cx, cy, z)) @ Matrix.Rotation(rot, 4, 'Z') @ Matrix.Diagonal((s, s, 1, 1)) \
        @ Matrix.Translation((-(x0 + x1) / 2, -(y0 + y1) / 2, 0))
    out = []
    for i, o in enumerate(objs):
        data = o.data
        if color is not None:
            data = o.data.copy()
            data.materials.clear()
            data.materials.append(flat_mat(color))
        n = bpy.data.objects.new("s", data)
        n.matrix_world = Matrix.Translation((0, 0, i * 1e-5)) @ M @ o.matrix_world
        sc.collection.objects.link(n)
        out.append(n)
    return out

def svg_aspect(key):
    x0, y0, x1, y1 = svg_bounds(SVG[key])
    return (x1 - x0) / (y1 - y0)

def ms_logo(sc, x, y, width, align='LEFT', color=None, rot=0.0, z=0.1):
    """1987 Microsoft logo (SVG). x = left/centre/right edge per align, y = bottom."""
    h = width / svg_aspect("mslogo")
    cx = x + width / 2 if align == 'LEFT' else (x - width / 2 if align == 'RIGHT' else x)
    svg(sc, "mslogo", cx, y + h / 2, width=width, color=color, rot=rot, z=z)
    return h

BLACK = (0.04, 0.04, 0.05)
WHITE = (1.0, 1.0, 1.0)
PURPLE = (0.34, 0.15, 0.60)          # "The easy way..." diamond / feature-box header
BADGE_RED = (0.86, 0.24, 0.16)
BADGE_PUR = (0.36, 0.20, 0.62)
CREAM = (1.0, 0.93, 0.74)
ORANGE_BOX = (0.98, 0.70, 0.22)
SCREEN_BG = (0.26, 0.22, 0.62)       # DOS text-mode blue as printed on the box (violet cast)

def barcode(sc, x0, y0, w, h, digits="0 93007 25271 8", z=0.0, label=True, fine=1.0, dsize=None):
    rng = random.Random(len(digits or "") + int(w * 10))
    if label:
        rect(sc, x0 - w * 0.06, y0 - h * 0.28, x0 + w * 1.06, y0 + h * 1.06, (1, 1, 1), z)
    x = x0
    i = 0
    while x < x0 + w:
        bw = w * fine * rng.choice((0.008, 0.008, 0.016, 0.024, 0.032))
        if i % 2 == 0:
            gd = 0 if (x - x0 < w * 0.04 or abs(x - x0 - w / 2) < w * 0.03 or x0 + w - x < w * 0.04) else h * 0.12
            rect(sc, x, y0 + gd, min(x + bw, x0 + w), y0 + h, BLACK, z + 0.01)
        x += bw
        i += 1
    if digits:
        text(sc, digits, F_HEL, dsize or h * 0.16, x0 + w / 2, y0 - h * 0.15, BLACK, align='CENTER', z=z + 0.02,
             width=None if dsize else w)

def lines(sc, x0, y_top, w, n, pitch, th, color=(0.55, 0.55, 0.55), z=0.0, seed=1, ragged=True):
    """Greeked body text (fine print too small to read on a texture)."""
    rng = random.Random(seed)
    for i in range(n):
        ww = w * (rng.uniform(0.45, 0.92) if (ragged and (i % 7 == 6 or rng.random() < 0.12)) else 1.0)
        yy = y_top - i * pitch
        rect(sc, x0, yy - th, x0 + ww, yy, color, z)

def bullet_mark(sc, x, baseline, size, color=BLACK, z=0.1):
    a = size * 0.30
    cy = baseline + size * 0.26
    rect(sc, x, cy - a / 2, x + a, cy + a / 2, color, z)

def diamond(sc, cx, cy, r, z=0.0, k=1.0):
    """Purple 'The easy way to increase your disk space!' diamond (r = half diagonal)."""
    objs = [poly(sc, [(cx, cy + r), (cx + r, cy), (cx, cy - r), (cx - r, cy)], PURPLE, z)]
    sz = r * 0.245
    for i, ln in enumerate(("The", "easy way", "to increase", "your disk", "space!")):
        objs.append(text(sc, ln, F_HNC_B, sz, cx + r * 0.02, cy + r * 0.47 - i * sz * 0.98, WHITE, align='CENTER', z=z + 0.1))
    return objs

def badge(sc, cx, cy, w, h, z=0.5):
    """'FEATURES / DATA / PROTECTION / TECHNOLOGY' shield (elongated hexagon, purple rim, red field, bands)."""
    def hexa(ww, hh, dz, col):
        return poly(sc, [(cx, cy + hh / 2), (cx + ww / 2, cy + hh * 0.30), (cx + ww / 2, cy - hh * 0.30),
                         (cx, cy - hh / 2), (cx - ww / 2, cy - hh * 0.30), (cx - ww / 2, cy + hh * 0.30)], col, z + dz)
    o = [hexa(w * 1.05, h * 1.04, 0.0, (0.80, 0.78, 0.86)),      # light outer rim (the printed sticker edge)
         hexa(w, h, 0.01, BADGE_PUR), hexa(w * 0.88, h * 0.90, 0.02, BADGE_RED)]
    bw = w * 0.86
    o += [rect(sc, cx - bw / 2, cy + h * 0.035, cx + bw / 2, cy + h * 0.155, BADGE_PUR, z + 0.03),     # DATA band rims
          rect(sc, cx - bw / 2 + w * 0.06, cy + h * 0.050, cx + bw / 2 - w * 0.06, cy + h * 0.140, BADGE_RED, z + 0.04),
          rect(sc, cx - w * 0.47, cy - h * 0.105, cx + w * 0.47, cy + h * 0.025, BADGE_PUR, z + 0.03)]  # PROTECTION band
    for yy in (cy + h * 0.17, cy - h * 0.12):
        o.append(rect(sc, cx - bw / 2, yy, cx + bw / 2, yy + h * 0.008, CREAM, z + 0.05))
    o.append(text(sc, "FEATURES", F_GAR_B, 10, cx, cy + h * 0.215, CREAM, align='CENTER', z=z + 0.1, width=w * 0.70))
    o.append(text(sc, "DATA", F_GAR_B, 10, cx, cy + h * 0.065, CREAM, align='CENTER', z=z + 0.1, width=w * 0.42))
    o.append(text(sc, "PROTECTION", F_GAR_B, 10, cx, cy - h * 0.080, CREAM, align='CENTER', z=z + 0.1, width=w * 0.86))
    o.append(text(sc, "TECHNOLOGY", F_GAR_B, 10, cx, cy - h * 0.235, CREAM, align='CENTER', z=z + 0.1, width=w * 0.70))
    return o

def lockup(sc, x, base, cap, w_msdos, gap=1.6, ver="6.22", w_ver=None, upgrade=True, os_line=True, color=BLACK,
           z=0.0, ms_len=None):
    """'Microsoft' (vertical, reading up) + 'MS-DOS' + '6.22' (Garamond condensed caps) + 'UPGRADE' (vertical) +
    'Operating System'.  x = left edge of the vertical 'Microsoft', base = caps baseline.  Returns right edge."""
    ms_cap = cap * 0.155
    ms_len = ms_len or cap * 1.05
    fit_text(sc, "Microsoft", F_GAR, x + ms_cap * 1.18, base, ms_cap, ms_len, color, rot=math.pi / 2, z=z + 0.1)
    xx = x + ms_cap * 1.18 + gap * 0.8
    fit_text(sc, "MS-DOS", F_GAR_L, xx, base, cap, w_msdos, color, z=z + 0.1)
    xx += w_msdos
    text(sc, "®", F_HEL, cap * 0.07, xx + cap * 0.01, base, color, z=z + 0.1)
    if ver:
        xx += cap * 0.09
        fit_text(sc, ver, F_GAR_L, xx, base, cap, w_ver, color, z=z + 0.1)
        xx += w_ver
    if upgrade:
        up_cap = cap * 0.225
        fit_text(sc, "UPGRADE", F_GAR, xx + gap * 0.6 + up_cap, base + cap * 0.03, up_cap, cap * 0.93, color,
                 rot=math.pi / 2, z=z + 0.1)
        xx += gap * 0.6 + up_cap
    if os_line:
        text(sc, "Operating System", F_GAR_I, cap * 0.105, x + ms_cap * 1.18 + cap * 0.18, base - cap * 0.19, color, z=z + 0.1)
    return xx

# ---------------------------------------------------------------- the "MS DOS" illustration (numpy, from glyph masks)
HERO_BOX = (-68.0, -74.0, 80.0, 76.0)      # face mm of the illustration canvas (box front coordinates)
HERO_PPM = 14.0                            # px per mm

def glyph_mask(name, body, font, x, base, cap, length):
    x0, y0, x1, y1 = HERO_BOX
    W, H = x1 - x0, y1 - y0
    sc = art_scene("Mask" + name, W, H, int(W * HERO_PPM), transparent=True, center=((x0 + x1) / 2, (y0 + y1) / 2))
    fit_text(sc, body, font, x, base, cap, length, WHITE, align='CENTER' if length is None else 'LEFT')
    a = _render(sc)[..., 3]
    return a

def scribble_layer(h, w, seed):
    """Seeded pen strokes: long loose lines and loops across the 'MS', as on the box art."""
    rng = np.random.default_rng(seed)
    x0, y0, x1, y1 = HERO_BOX
    ppm = w / (x1 - x0)
    cv = np.zeros((h, w), np.float32)
    def mm2px(px, py):
        return ((px - x0) * ppm, (py - y0) * ppm)
    def stroke(pts, n=900):
        pts = np.array(pts, float)
        t = np.linspace(0, 1, n)
        # Catmull-Rom through the control points
        segs = len(pts) - 1
        for s in range(segs):
            p0 = pts[max(s - 1, 0)]; p1 = pts[s]; p2 = pts[s + 1]; p3 = pts[min(s + 2, segs)]
            tt = t[:, None]
            c = 0.5 * ((2 * p1) + (-p0 + p2) * tt + (2 * p0 - 5 * p1 + 4 * p2 - p3) * tt ** 2 + (-p0 + 3 * p1 - 3 * p2 + p3) * tt ** 3)
            X, Y = mm2px(c[:, 0], c[:, 1])
            ix = np.clip(X.astype(int), 0, w - 1); iy = np.clip(Y.astype(int), 0, h - 1)
            cv[iy, ix] = 1.0
    # long near-straight construction lines (cross the letters and run past them)
    for _ in range(9):
        ya = rng.uniform(12, 62); yb = ya + rng.uniform(-14, 14)
        xa = rng.uniform(-64, -50); xb = rng.uniform(30, 48)
        stroke([(xa, ya), ((xa + xb) / 2, (ya + yb) / 2 + rng.uniform(-2, 2)), (xb, yb)])
    for _ in range(6):
        xa = rng.uniform(-50, 30); xb = xa + rng.uniform(-10, 10)
        stroke([(xa, rng.uniform(56, 70)), (xa + rng.uniform(-3, 3), 38), (xb, rng.uniform(4, 14))])
    # loose loops and zig-zags (the "z" squiggle above the S, the loop through the M)
    stroke([(4, 64), (14, 69), (8, 61), (20, 66), (17, 58)])
    stroke([(-48, 48), (-38, 60), (-28, 46), (-36, 30), (-46, 40), (-30, 56)])
    stroke([(-6, 30), (6, 50), (18, 34), (26, 52), (30, 28)])
    for _ in range(10):
        cx, cy = rng.uniform(-48, 28), rng.uniform(16, 58)
        stroke([(cx + rng.uniform(-9, 9), cy + rng.uniform(-9, 9)) for _ in range(4)], n=400)
    cv = blur(cv, 1)
    return np.clip(cv * 3.2, 0, 1)

def make_hero():
    """RGBA illustration array (bottom-up) covering HERO_BOX."""
    x0, y0, x1, y1 = HERO_BOX
    ms = glyph_mask("MS", "MS", F_GAR_B, -50.0, 12.0, 50.0, 84.0)
    h, w = ms.shape
    ppm = w / (x1 - x0)
    X = (np.arange(w)[None, :] / ppm + x0) * np.ones((h, 1))
    Y = (np.arange(h)[:, None] / ppm + y0) * np.ones((1, w))
    out = np.zeros((h, w, 4), np.float32)
    # --- sketched "MS": lavender wash, violet hatching, doubled loose outline, pen scribbles
    n1 = fbm(h, w, 11, cells=5)
    wash_t = np.clip((X + 50) / 90 * 0.6 + (62 - Y) / 50 * 0.4, 0, 1)[..., None]
    wash = np.array((0.82, 0.78, 0.96)) * (1 - wash_t) + np.array((0.60, 0.52, 0.90)) * wash_t
    mag = np.clip((n1 - 0.55) * 4, 0, 1)[..., None]
    wash = wash * (1 - mag * 0.7) + np.array((0.70, 0.34, 0.78)) * mag * 0.7
    ms_soft = np.clip(blur(ms, 2), 0, 1)
    over(out, wash, ms_soft * (0.55 + 0.35 * n1))
    for ang, period, duty, alpha, sd in ((58, 1.15, 0.30, 0.85, 3), (-28, 1.7, 0.22, 0.55, 4), (80, 2.6, 0.16, 0.40, 5)):
        a = math.radians(ang)
        jit = fbm(h, w, sd, cells=7) * 1.4
        ph = (X * math.cos(a) + Y * math.sin(a)) / period + jit
        line = (np.mod(ph, 1.0) < duty).astype(np.float32)
        reach = np.clip(blur(ms, int(1.2 * ppm)) * 1.6, 0, 1) * (fbm(h, w, sd + 20, cells=4) > 0.38)
        over(out, (0.22, 0.15, 0.52), blur(line, 1) * reach * alpha)
    for dx, dy, al in ((0, 0, 0.95), (int(0.5 * ppm), int(0.35 * ppm), 0.6), (-int(0.4 * ppm), -int(0.45 * ppm), 0.45)):
        m = shift(ms, dx, dy)
        b = blur(m, max(1, int(0.18 * ppm)))
        edge = np.clip(1 - np.abs(b - 0.5) * 3.2, 0, 1)
        over(out, (0.13, 0.10, 0.36), edge * al)
    over(out, (0.12, 0.09, 0.32), scribble_layer(h, w, 7) * 0.9)
    # --- extruded "DOS": stacked offset copies (side walls) then a shaded face, with a soft drop shadow
    letters = [("D", -33.0, (0.97, 0.42, 0.34), (0.55, 0.09, 0.11), (0.34, 0.05, 0.06), (0.62, 0.16, 0.14)),
               ("O", -3.5, (0.84, 0.40, 0.86), (0.40, 0.06, 0.46), (0.25, 0.03, 0.30), (0.50, 0.14, 0.56)),
               ("S", 27.0, (1.00, 0.84, 0.36), (0.92, 0.46, 0.07), (0.62, 0.27, 0.03), (0.88, 0.52, 0.12))]
    BASE, CAP = -48.0, 60.0
    masks = []
    for ch, cx, *_ in letters:
        m = glyph_mask("DOS_" + ch, ch, F_GAR_B, cx, BASE, CAP, None)
        masks.append(m)
    ex, ey = 4.2 * ppm, -6.0 * ppm                       # extrusion vector (down-right)
    union = np.clip(sum(masks), 0, 1)
    sh = shift(union, int(ex * 1.7 + 3 * ppm), int(ey * 1.6 - 2 * ppm))
    over(out, (0.30, 0.28, 0.34), blur(sh, int(2.6 * ppm)) * 0.32)
    N = 36
    for (ch, cx, c_tl, c_br, s_far, s_near), m in zip(letters, masks):
        for k in range(N, 0, -1):
            t = k / N
            col = np.array(s_near) * (1 - t) + np.array(s_far) * t
            over(out, col, shift(m, int(round(ex * t)), int(round(ey * t))))
        g = np.clip((X - (cx - 22)) / 44 * 0.45 + (BASE + CAP - Y) / CAP * 0.55, 0, 1)[..., None]
        face = np.array(c_tl) * (1 - g) + np.array(c_br) * g
        hl = np.clip(m - shift(m, int(0.6 * ppm), -int(0.6 * ppm)), 0, 1)        # lit top-left bevel
        over(out, face, m)
        over(out, (1.0, 0.95, 0.90), hl * 0.55)
    return out

def hero_grey(arr):
    g = arr[..., :3] @ np.array((0.30, 0.59, 0.11), np.float32)
    g = np.clip((g - 0.5) * 1.25 + 0.5, 0, 1) * 0.92
    out = arr.copy()
    out[..., :3] = g[..., None]
    return out

def hero_rect(cx, cy, s):
    """Face rect for pasting the illustration scaled by s, its canvas centre at (cx, cy)."""
    x0, y0, x1, y1 = HERO_BOX
    w, h = (x1 - x0) * s, (y1 - y0) * s
    return (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)

HERO_C = ((HERO_BOX[0] + HERO_BOX[2]) / 2, (HERO_BOX[1] + HERO_BOX[3]) / 2)

# ---------------------------------------------------------------- screen captures
class Grid:
    """Text-mode screen (80x25 style) drawn on a mm rectangle; cells addressed (col,row) from the top-left."""
    def __init__(self, sc, x0, y_top, w_mm, cols, rows, z, bg=SCREEN_BG):
        self.sc, self.x0, self.yt, self.z = sc, x0, y_top, z
        self.cw = w_mm / cols
        self.ch = self.cw * 2.0
        self.cols, self.rows = cols, rows
        self.n = 0
        rect(sc, x0, y_top - rows * self.ch, x0 + w_mm, y_top, bg, z)
    def _z(self):
        self.n += 1
        return self.z + 0.01 + self.n * 1e-5
    def box(self, c0, r0, c1, r1, col):
        rect(self.sc, self.x0 + c0 * self.cw, self.yt - r1 * self.ch, self.x0 + c1 * self.cw, self.yt - r0 * self.ch, col, self._z())
    def put(self, c, r, s, col=(0.96, 0.96, 1.0), bold=True):
        size = self.cw / 0.6
        text(self.sc, s, F_MONO_B if bold else F_MONO, size, self.x0 + c * self.cw, self.yt - (r + 0.78) * self.ch, col,
             z=self.z + 0.05)

def shot_frame(sc, x0, y_top, w_mm, h_mm, z):
    rect(sc, x0 + 1.1, y_top - h_mm - 1.1, x0 + w_mm + 1.1, y_top - 1.1, (0.66, 0.66, 0.68), z - 0.004)

def shot_scandisk(sc, x0, y_top, w_mm, z=0.0):
    g = Grid(sc, x0, y_top, w_mm, 80, 19, z)
    shot_frame(sc, x0, y_top, w_mm, 19 * g.ch, z)
    g.box(0, 0, 80, 1, (0.78, 0.78, 0.80))
    g.put(2, 0, "Microsoft ScanDisk", (0.05, 0.05, 0.05))
    g.put(5, 3, "ScanDisk is now checking the following areas of drive C:", (0.95, 0.95, 0.98))
    items = (("√", "Media descriptor"), ("√", "File allocation tables"), ("√", "Directory structure"),
             ("»", "File system"), (" ", "Surface scan"))
    for i, (mk, s) in enumerate(items):
        g.put(10, 5 + i, mk, (1.0, 1.0, 0.4), bold=True)
        g.put(13, 5 + i, s, (0.95, 0.95, 0.98) if i < 4 else (0.75, 0.75, 0.82))
    for c0, lab in ((14, "< Pause >"), (32, "< More Info >"), (54, "< Exit >")):
        g.box(c0, 12, c0 + len(lab), 13, (0.78, 0.78, 0.80))
        g.box(c0 + 1, 13, c0 + len(lab) + 1, 13.25, (0.05, 0.05, 0.12))
        g.put(c0, 12, lab, (0.05, 0.05, 0.05))
    g.box(0, 17, 80, 18, (0.20, 0.62, 0.66))
    g.box(13, 17, 50, 18, (0.98, 0.70, 0.12))
    g.put(2, 17, "25% complete", (0.05, 0.05, 0.05))
    return 19 * g.ch

def shot_memmaker(sc, x0, y_top, w_mm, z=0.0):
    g = Grid(sc, x0, y_top, w_mm, 52, 20, z)
    shot_frame(sc, x0, y_top, w_mm, 20 * g.ch, z)
    g.box(0, 0, 52, 1, (0.78, 0.78, 0.80))
    g.put(1, 0, "Microsoft MemMaker", (0.05, 0.05, 0.05))
    W = (0.92, 0.92, 0.96)
    g.put(1, 2, "MemMaker has finished optimizing your", W)
    g.put(1, 3, "system's memory. The following table", W)
    g.put(1, 4, "summarizes memory use (in bytes):", W)
    g.put(1, 6, "Memory Type          Before   After  Change", (1, 1, 0.5))
    g.box(1, 7, 51, 7.12, W)
    rows = [("Free conventional:   545,328 612,432  67,104"), ("Upper memory:", ),
            ("  Used by programs    13,216  79,856  66,640"), ("  Reserved for Windows     0       0       0"),
            ("  Reserved for EMS          0       0       0"), ("  Free               138,544  71,904"),
            ("Expanded memory:     Disabled Disabled")]
    for i, r in enumerate(rows):
        g.put(1, 8 + i, r[0] if isinstance(r, tuple) else r, W)
    g.put(1, 16, "Your original CONFIG.SYS and AUTOEXEC.BAT", W)
    g.put(1, 17, "files have been saved as CONFIG.UMB and", W)
    g.box(0, 19, 52, 20, (0.20, 0.62, 0.66))
    g.put(1, 19, "ENTER=Exit  ESC=Undo changes", (0.05, 0.05, 0.05))
    return 20 * g.ch

W31_GREY = (0.753, 0.753, 0.753)
W31_DARK = (0.502, 0.502, 0.502)
W31_NAVY = (0.0, 0.0, 0.502)
W31_TEAL = (0.0, 0.502, 0.502)

class Shot:
    """Pixel-space drawing (origin top-left, y down) mapped onto a mm rectangle of the art scene (from the Win 3.1 build)."""
    def __init__(self, sc, x0, y_top, w_mm, w_px, h_px, z):
        self.sc, self.x0, self.yt, self.p, self.z = sc, x0, y_top, w_mm / w_px, z
        self.n = 0
    def _z(self):
        self.n += 1
        return self.z + self.n * 2e-5
    def R(self, a, b, c, d, col):
        p = self.p
        rect(self.sc, self.x0 + a * p, self.yt - d * p, self.x0 + c * p, self.yt - b * p, col, self._z())
    def T(self, s, x, y, size, col=(0, 0, 0), font=None, align='LEFT'):
        p = self.p
        text(self.sc, s, font or F_HEL, size * p, self.x0 + x * p, self.yt - y * p, col, align=align, z=self.z + 0.05)
    def bevel(self, a, b, c, d, face=W31_GREY, inset=False):
        hi, lo = (W31_DARK, WHITE) if inset else (WHITE, W31_DARK)
        self.R(a, b, c, d, lo)
        self.R(a, b, c - 1, d - 1, hi)
        self.R(a + 1, b + 1, c - 1, d - 1, face)
    def window(self, a, b, c, d, title, menus=None):
        self.R(a, b, c, d, (0, 0, 0))
        self.R(a + 1, b + 1, c - 1, d - 1, W31_GREY)
        bw = 4
        self.R(a + bw, b + bw, c - bw, d - bw, (0, 0, 0))
        tb = 18
        x0, y0, x1 = a + bw + 1, b + bw + 1, c - bw - 1
        self.R(x0, y0, x1, y0 + tb, W31_NAVY)
        self.T(title, (x0 + x1) / 2, y0 + 13.5, 12, WHITE, F_HEL_B, 'CENTER')
        self.R(x0, y0, x0 + tb, y0 + tb, W31_GREY)
        self.R(x0 + 3, y0 + 7, x0 + tb - 4, y0 + 10, WHITE)
        for i, up in ((1, True), (2, False)):
            bx = x1 - i * (tb + 1) + 1
            self.bevel(bx, y0, bx + tb, y0 + tb)
        y = y0 + tb + 1
        if menus:
            self.R(x0, y, x1, y + 18, WHITE)
            mx = x0 + 6
            for m in menus:
                self.T(m, mx, y + 13, 12, (0, 0, 0), F_HEL)
                mx += len(m) * 6.6 + 14
            y += 19
        return x0, y, x1, d - bw - 1

def shot_backup(sc, x0, y_top, w_mm, z=0.0):
    WP, HP = 420, 260
    shot_frame(sc, x0, y_top, w_mm, w_mm * HP / WP, z)
    s = Shot(sc, x0, y_top, w_mm, WP, HP, z)
    ca, cb, cc, cd = s.window(0, 0, WP, HP, "Microsoft Backup - [DEFAULT.SET]", ["File", "Catalog", "Help"])
    s.R(ca, cb, cc, cd, W31_GREY)
    for i, lab in enumerate(("Backup", "Compare", "Restore", "Configure", "Quit")):
        bx = ca + 6 + i * 64
        s.bevel(bx, cb + 4, bx + 58, cb + 38, inset=(i == 0))
        s.R(bx + 22, cb + 8, bx + 36, cb + 22, (0.20, 0.45, 0.80) if i != 4 else (0.75, 0.15, 0.10))
        s.T(lab, bx + 29, cb + 34, 10, (0, 0, 0), F_HEL, 'CENTER')
    y = cb + 50
    s.T("Setup File:", ca + 8, y + 10, 11, (0, 0, 0), F_HEL_B)
    s.bevel(ca + 90, y, ca + 260, y + 15, face=WHITE, inset=True)
    s.T("DEFAULT.SET (No Description)", ca + 94, y + 11, 10.5)
    s.bevel(cc - 96, y - 2, cc - 8, y + 20)
    s.T("Start Backup", cc - 52, y + 13, 10.5, (0, 0, 0), F_HEL_B, 'CENTER')
    y += 28
    s.T("Backup From:", ca + 8, y + 10, 11, (0, 0, 0), F_HEL_B)
    s.T("Backup To:", ca + 200, y + 10, 11, (0, 0, 0), F_HEL_B)
    s.bevel(ca + 8, y + 16, ca + 180, cd - 30, face=WHITE, inset=True)
    for i, d in enumerate(("[-A-]", "[-C-] All files", "[-D-]")):
        if i == 1:
            s.R(ca + 11, y + 20 + i * 15, ca + 177, y + 33 + i * 15, W31_NAVY)
        s.T(d, ca + 14, y + 31 + i * 15, 10.5, WHITE if i == 1 else (0, 0, 0))
    s.bevel(ca + 200, y + 16, cc - 8, y + 32, face=WHITE, inset=True)
    s.T("3 1/2\" 1.44 MB [A:]", ca + 204, y + 28, 10.5)
    s.T("Backup Type:  Full", ca + 200, y + 50, 11, (0, 0, 0), F_HEL_B)
    s.T("Selected files: 1,284    Disks: 14    Time: 0:11:40", ca + 8, cd - 12, 10.5)
    return w_mm * HP / WP

def pc_icon(sc, cx, base, s, z=0.0):
    """Beige 1994 desktop PC (monitor on a flat system unit, keyboard), s = width mm."""
    beige, dark = (0.86, 0.83, 0.74), (0.55, 0.53, 0.48)
    rect(sc, cx - s / 2, base + s * 0.08, cx + s / 2, base + s * 0.30, beige, z)                    # system unit
    rect(sc, cx - s / 2, base + s * 0.08, cx + s / 2, base + s * 0.095, dark, z + 0.01)
    rect(sc, cx + s * 0.14, base + s * 0.18, cx + s * 0.40, base + s * 0.21, dark, z + 0.01)        # drive slot
    rect(sc, cx - s * 0.36, base + s * 0.30, cx + s * 0.36, base + s * 0.84, beige, z)               # monitor
    rect(sc, cx - s * 0.29, base + s * 0.37, cx + s * 0.29, base + s * 0.77, (0.18, 0.22, 0.34), z + 0.01)
    rect(sc, cx - s * 0.26, base + s * 0.62, cx + s * 0.05, base + s * 0.74, (0.30, 0.45, 0.80), z + 0.02)
    poly(sc, [(cx - s * 0.55, base), (cx + s * 0.45, base), (cx + s * 0.40, base + s * 0.06), (cx - s * 0.50, base + s * 0.06)],
         (0.80, 0.77, 0.68), z)                                                                        # keyboard

# ---------------------------------------------------------------- artwork pages
# Layouts measured from the 300 dpi flat scan (0.0847 mm/px) and the US photos; mm on the real face, origin = centre.
def art_box_front(hero):
    W, H = BW, BH
    sc = art_scene("BoxFront", W, H, 2048)
    t = text(sc, "Contains", F_HEL, 2.5, -94.5, 112.0, BLACK)
    x = -94.5 + tdims(sc, t).x + 0.7
    t = text(sc, '3.5"', F_HEL_B, 2.5, x, 112.0, BLACK)
    x += tdims(sc, t).x + 0.7
    text(sc, "high-density disks.", F_HEL, 2.5, x, 112.0, BLACK)
    diamond(sc, 43.0, 89.0, 23.0)
    top = badge(sc, 72.5, 66.5, 32.0, 47.0)
    lockup(sc, -93.8, -106.4, 48.5, 103.0, ver="6.22", w_ver=50.0, ms_len=52.0)
    return render_art(sc, "box_front.png", pastes=[(hero, HERO_BOX)], top=top)

INTRO = ("he MS-DOS® 6.22 Upgrade is the simple way to get more room on your hard disk, and its data-protection "
         "technology, DoubleGuard and ScanDisk, keeps your files safe. It also frees more memory for your MS-DOS–based "
         "programs, and it works hand in hand with the Microsoft® Windows™ operating system, so every Windows user "
         "should have it!")
CAP_DS = ("DriveSpace disk compression gives you more room on your hard disk, and built-in DoubleGuard "
          "safety checking guards your data.")
CAP_SD = ("ScanDisk finds and repairs disk problems on uncompressed drives and on DriveSpace drives.")
CAP_MM = ("MemMaker frees conventional memory for your MS-DOS–based programs. Type memmaker at the command "
          "prompt and MS-DOS 6.22 does the rest. (MemMaker needs an 80386 or higher processor.)")
CAP_BK = ("Back up your files the easy way, with Backup for MS-DOS or Backup for Windows.*")
FEATURES = ["Anti-Virus for MS-DOS and Windows", "Undelete for MS-DOS and Windows", "DriveSpace Uncompress",
            "Defragmenter", "SMARTDrive caching for CD-ROM drives", "Copy-overwrite protection",
            "Multiple configurations", "Online Help and command reference", "Clean and interactive start-up"]
SYSREQ = ["MS-DOS operating system version 2.11 or later, OS/2, or a compatible MS-DOS 2.11 or later (including "
          "IBM PC-DOS 6.1)", "Personal computer with an 8088 or higher processor", "512K of memory",
          'A 3.5" or 5.25" disk drive', "Optional: Microsoft Mouse or compatible pointing device"]

def art_box_back():
    W, H = BW, BH
    sc = art_scene("BoxBack", W, H, 2048)
    # intro with drop cap (RU scan: x -90..-17, y 93..37)
    text(sc, "T", F_GAR, 15.0, -91.0, 80.5, BLACK)
    para(sc, INTRO, F_GAR_I, 4.15, -82.5, 93.5, 64.0, BLACK, line=0.98)
    # PC illustration: small machine -> bigger hard disk (upgrade)
    pc_icon(sc, -12.5, 53.0, 13.0)
    poly(sc, [(-3.5, 61.5), (2.0, 61.5), (2.0, 63.5), (5.5, 60.0), (2.0, 56.5), (2.0, 58.5), (-3.5, 58.5)], (0.55, 0.55, 0.58))
    pc_icon(sc, 14.0, 51.0, 18.0)
    para(sc, CAP_DS, F_GAR_I, 2.7, 26.0, 72.0, 30.0, BLACK, line=0.95)
    diamond(sc, 38.0, 100.0, 19.5)
    # right column
    rect(sc, 59.3, -H / 2 + 6, 59.55, H / 2 - 6, (0.55, 0.55, 0.55))
    x, cw, fs = 62.5, 35.5, 2.55
    yy = 100.0
    text(sc, "System requirements:", F_HNC_B, 3.0, x, yy, BLACK)
    yy -= 2.3
    for it in SYSREQ:
        bullet_mark(sc, x, yy - fs * 0.80, fs)
        p = para(sc, it, F_HN, fs, x + 2.0, yy, cw - 2.0, BLACK, line=0.98, sx=0.84)
        yy -= para_h(sc, p) + 1.3
    yy -= 2.0
    p = para(sc, "Note: This product is an upgrade. Setup installs it only on a computer that already has MS-DOS "
                 "version 2.11 or later, OS/2, or a compatible MS-DOS 2.11 or later (including IBM PC-DOS 6.1).",
             F_HN, fs * 0.95, x, yy, cw, BLACK, line=0.98, sx=0.84)
    yy -= para_h(sc, p) + 2.5
    p = para(sc, "*Backup for Windows requires Microsoft Windows version 3.0 or later.", F_HN, fs * 0.95, x, yy, cw,
             BLACK, line=0.98, sx=0.84)
    yy -= para_h(sc, p) + 2.5
    p = para(sc, "© 1994 Microsoft Corporation. All rights reserved. Made in the USA.", F_HN, fs * 0.9, x, yy, cw,
             BLACK, line=0.98, sx=0.84)
    yy -= para_h(sc, p) + 2.0
    p = para(sc, "Microsoft, MS-DOS and MS are registered trademarks and DoubleGuard, DriveSpace and Windows are "
                 "trademarks of Microsoft Corporation. IBM and OS/2 are registered trademarks of International Business "
                 "Machines Corporation.", F_HN, fs * 0.85, x, yy, cw, BLACK, line=0.98, sx=0.84)
    yy -= para_h(sc, p) + 2.0
    text(sc, "Version 6.22", F_HN, fs * 0.9, x, yy - 2, BLACK, sx=0.84)
    barcode(sc, x + 6, -95.0, 22.0, 10.0, dsize=2.0)
    ms_logo(sc, x + 0.5, -110.5, 25.0)
    # screen captures + captions
    shot_scandisk(sc, -73.4, 40.4, 100.0, z=0.0)
    para(sc, CAP_SD, F_GAR_I, 2.7, 29.0, 38.0, 28.0, BLACK, line=0.95)
    hm = shot_memmaker(sc, -89.6, -14.2, 58.0, z=0.3)
    para(sc, CAP_MM, F_GAR_I, 2.7, -89.6, -14.2 - hm - 3.0, 55.0, BLACK, line=0.95)
    shot_backup(sc, -27.5, -30.5, 54.0, z=0.6)
    para(sc, CAP_BK, F_GAR_I, 2.7, 29.0, -32.0, 28.0, BLACK, line=0.95)
    # "More features" box
    bx0, bx1, by1, pt = -3.0, 55.0, -73.0, 3.4
    rect(sc, bx0, by1 - 6.0, bx1, by1, PURPLE, z=0.0)
    text(sc, "More features in MS-DOS 6.22", F_HNC_B, 3.1, (bx0 + bx1) / 2, by1 - 4.4, WHITE, align='CENTER', z=0.1)
    yb = by1 - 6.0
    rect(sc, bx0, yb - len(FEATURES) * pt - 1.2, bx1, yb, ORANGE_BOX, z=0.0)
    for i, f in enumerate(FEATURES):
        yy = yb - 0.6 - i * pt
        text(sc, f, F_HN, 2.35, bx0 + 2.0, yy - 2.55, BLACK, sx=0.86, z=0.1)
        if i:
            rect(sc, bx0 + 1.0, yy + 0.05, bx1 - 1.0, yy + 0.25, (0.80, 0.48, 0.10), z=0.05)
    text(sc, "0494 Part No. 47362", F_HN, 2.2, -94.0, -H / 2 + 5.0, BLACK, sx=0.84)
    return render_art(sc, "box_back.png")

def spine_wordmark(sc, W, top, length, thick, os_y=None):
    """'Microsoft' (horizontal) / 'MS-DOS 6.22' (vertical, reading down) / 'UPGRADE' / 'Operating System'."""
    text(sc, "Microsoft", F_GAR, 10, 0, top + 2.0, BLACK, align='CENTER', width=W * 0.40)
    fit_text(sc, "MS-DOS 6.22", F_GAR_L, -thick / 2, top, thick, length, BLACK, rot=-math.pi / 2)
    yy = top - length - 6.5
    text(sc, "UPGRADE", F_GAR, 10, 0, yy, BLACK, align='CENTER', width=W * 0.54)
    text(sc, "Operating System", F_GAR_I, 10, 0, yy - 6.5, BLACK, align='CENTER', width=W * 0.52)
    return yy - 6.5

def art_box_left(hero):
    """-X side: diamond + shield, vertical wordmark, small illustration (velasco_001, RU scan right-hand spine)."""
    W, H = BD, BH
    sc = art_scene("BoxLeft", W, H, 640)
    diamond(sc, -7.0, 99.0, 14.0)
    top = badge(sc, 9.5, 79.0, 20.0, 29.5)
    spine_wordmark(sc, W, 36.0, 93.0, 21.0)
    s = 0.30
    return render_art(sc, "box_left.png", pastes=[(hero, hero_rect(-0.5 + 4 * s, -94.0, s))], top=top)

def coa_panel(sc, px0, py0, px1, py1):
    """Certificate of Authenticity panel with the hologram disc and patterned security sticker (RU scan layout)."""
    frame(sc, px0, py0, px1, py1, 0.3, BLACK)
    text(sc, "Certificate of", F_GAR, 6.0, 0, py1 - 8.5, BLACK, align='CENTER')
    text(sc, "Authenticity", F_GAR, 6.0, 0, py1 - 15.0, BLACK, align='CENTER')
    hx, hy, r = 0, py1 - 33.0, 12.5
    rings = 14
    for k in range(rings):
        t = k / (rings - 1)
        rr = r * (1 - 0.92 * t)
        c = (0.42 + 0.40 * t, 0.50 + 0.36 * t, 0.62 + 0.30 * t)
        circle(sc, hx, hy, rr, c, z=0.01 + k * 0.001, n=64)
    for k in range(24):
        a = 2 * math.pi * k / 24
        circle(sc, hx + r * 0.78 * math.cos(a), hy + r * 0.78 * math.sin(a), r * 0.08,
               (0.40, 0.62, 0.95) if k % 2 else (0.70, 0.88, 0.80), z=0.03, n=12)
    text(sc, "MICROSOFT", F_GAR_B, r * 0.22, hx, hy - r * 0.08, (0.15, 0.25, 0.50), align='CENTER', z=0.05)
    sx0, sx1, sy0, sy1 = -14, 14, hy - r - 11, hy - r - 2.5
    rect(sc, sx0, sy0, sx1, sy1, (0.80, 0.80, 0.82), z=0.02)
    frame(sc, sx0, sy0, sx1, sy1, 0.2, (0.45, 0.45, 0.50), z=0.03)
    for k in range(3):
        text(sc, "Microsoft Microsoft Microsoft", F_GAR_BI, 1.8, sx0 + 0.6, sy1 - 2.3 - k * 2.4, (0.35, 0.35, 0.42),
             z=0.04, width=sx1 - sx0 - 1.2)
    para(sc, "This hologram and security sticker show that this package contains genuine Microsoft software. "
             "If you think this product may be counterfeit, please call Microsoft or your local Microsoft subsidiary.",
         F_GAR, 2.35, px0 + 2.0, sy0 - 2.5, px1 - px0 - 4.0, BLACK, align='CENTER', line=0.95)

def art_box_right():
    """+X side: wordmark + COA panel (RU scan left-hand spine; the US COA spine is not photographed)."""
    W, H = BD, BH
    sc = art_scene("BoxRight", W, H, 640)
    spine_wordmark(sc, W, 102.0, 86.0, 20.0)
    coa_panel(sc, -20.5, -100.0, 20.5, -17.5)
    ms_logo(sc, 0, -112.0, 25.0, align='CENTER')
    return render_art(sc, "box_right.png")

def art_box_top():
    """Top tuck panel: retail barcode sticker + wordmark (ebay_us_box_front_top_sticker.jpg)."""
    W, H = BW, BD
    sc = art_scene("BoxTop", W, H, 2048)
    x0, x1, y0, y1 = -95.0, -4.0, -17.0, 19.0
    rect(sc, x0, y0, x1, y1, (0.97, 0.97, 0.96), z=0.0)
    frame(sc, x0, y0, x1, y1, 0.2, (0.80, 0.80, 0.80), z=0.01)
    barcode(sc, x0 + 3, 13.5, 60, 4.0, digits=None, label=False, fine=0.3)
    text(sc, "147-095-622", F_HEL, 2.4, x0 + 9, 10.4, BLACK)
    barcode(sc, x0 + 3, 4.5, 66, 4.0, digits=None, label=False, fine=0.3)
    text(sc, "1053001107960622", F_HEL, 2.4, x0 + 9, 1.4, BLACK)
    for i, ln in enumerate(('MSDOS 6.22 UPGRADE (3.5"H) RETAIL', "MADE IN USA            TEAM:DOS14A",
                            "FOR DISTRIBUTION IN USA/CANADA ONLY")):
        text(sc, ln, F_HEL, 2.1, x0 + 3, -2.6 - i * 3.0, BLACK)
    barcode(sc, x1 - 24, -11.0, 19, 10, digits=None, label=False)
    text(sc, "0  93007  25271  8", F_HEL, 2.0, x1 - 14.5, -15.0, BLACK, align='CENTER')
    lockup(sc, 24.0, -6.0, 14.0, 31.0, ver="6.22", w_ver=14.5, ms_len=15.0, os_line=False)
    text(sc, "Operating System", F_GAR_I, 3.0, 28.0, -12.0, BLACK)
    return render_art(sc, "box_top.png")

def art_guide_front(hero_g):
    """ref: velasco_us_upgrade_003/005 (greyscale illustration, no version number on the cover)."""
    W, H = UG["W"], UG["H"]
    sc = art_scene("UGFront", W, H, 1280)
    text(sc, "User's Guide", F_GAR, 7.0, -66.0, 104.0, (0.18, 0.18, 0.20))
    s = 0.95                                   # illustration content centre (-5, 2.5) -> (0, 19) on the cover
    pr = hero_rect(-(-5.0 - HERO_C[0]) * s, 19.0 - (2.5 - HERO_C[1]) * s, s)
    lockup(sc, -72.0, -89.0, 47.0, 104.0, ver=None, ms_len=50.0)
    return render_art(sc, "guide_front.png", pastes=[(hero_g, pr)])

def art_guide_back():
    W, H = UG["W"], UG["H"]
    sc = art_scene("UGBack", W, H, 512)
    ms_logo(sc, W / 2 - 14, -H / 2 + 18, 40, align='RIGHT')
    text(sc, "0494 Part No. 47366", F_HEL, 2.6, W / 2 - 14, -H / 2 + 12, (0.3, 0.3, 0.3), align='RIGHT')
    return render_art(sc, "guide_back.png")

def art_guide_spine():
    W, H = UG["T"], UG["H"]
    sc = art_scene("UGSpine", W, H, 128)
    text(sc, "Microsoft® MS-DOS® Upgrade      User's Guide", F_GAR, 10, -W * 0.22, H / 2 - 12, BLACK,
         rot=-math.pi / 2, width=150)
    ms_logo(sc, 0, -H / 2 + 12, W * 0.62, align='CENTER', rot=-math.pi / 2)
    return render_art(sc, "guide_spine.png")

def art_license_front():
    """License leaflet front (layout from ebay_stepup_contents_license_bag.jpg; wording original, body greeked)."""
    W, H = LIC["W"], LIC["H"]
    sc = art_scene("LicF", W, H, 1024)
    x0 = -W / 2 + 10
    para(sc, "Please see inside for Setup instructions and product support information. Have the Product "
             "Identification Number below at hand when you call Microsoft Product Support Services.", F_GAR, 3.2, x0,
         H / 2 - 10, W - 20, BLACK, line=0.95)
    text(sc, "Product ID No:", F_GAR, 3.4, x0, H / 2 - 27, BLACK)
    text(sc, "18573-174-0372915", F_MONO, 6.2, x0 + 24, H / 2 - 27.5, BLACK)
    rect(sc, x0, H / 2 - 40, W / 2 - 10, H / 2 - 33, BLACK)
    text(sc, "MICROSOFT LICENSE AGREEMENT", F_HNC_B, 4.6, 0, H / 2 - 38.6, WHITE, align='CENTER', z=0.2)
    para(sc, "IMPORTANT — READ CAREFULLY BEFORE OPENING THE SOFTWARE PACKET(S). By opening the sealed packet(s) "
             "containing the software, you agree to be bound by the terms of this Agreement.", F_HNC_B, 3.3, x0,
         H / 2 - 43, W - 20, BLACK, line=0.95)
    text(sc, "MICROSOFT MS-DOS 6.22 UPGRADE", F_HNC_B, 2.6, x0, H / 2 - 58, BLACK)
    rect(sc, x0, H / 2 - 59.2, W / 2 - 10, H / 2 - 58.9, BLACK)
    lines(sc, x0, H / 2 - 61, W - 20, 6, 1.9, 0.75, seed=4)
    text(sc, "MICROSOFT SOFTWARE LICENSE", F_HNC_B, 2.6, x0, H / 2 - 76, BLACK)
    rect(sc, x0, H / 2 - 77.2, W / 2 - 10, H / 2 - 76.9, BLACK)
    yy = H / 2 - 79
    for k in range(6):
        lines(sc, x0, yy, W - 20, 7, 1.9, 0.75, seed=10 + k)
        yy -= 7 * 1.9 + 2.2
    text(sc, "(Continued)", F_GAR_I, 2.6, W / 2 - 10, -H / 2 + 7, BLACK, align='RIGHT')
    return render_art(sc, "license_front.png")

def art_license_back():
    W, H = LIC["W"], LIC["H"]
    sc = art_scene("LicB", W, H, 768)
    x0 = -W / 2 + 10
    yy = H / 2 - 12
    for k in range(8):
        lines(sc, x0, yy, W - 20, 6, 1.9, 0.75, seed=30 + k)
        yy -= 6 * 1.9 + 2.6
    text(sc, "LIMITED WARRANTY", F_HNC_B, 2.6, x0, yy - 3, BLACK)
    lines(sc, x0, yy - 5, W - 20, 6, 1.9, 0.75, seed=60)
    ms_logo(sc, W / 2 - 10, -H / 2 + 12, 30, align='RIGHT')
    text(sc, "0494 Part No. 47364", F_HEL, 2.2, x0, -H / 2 + 8, BLACK)
    return render_art(sc, "license_back.png")

def art_regcard_front():
    """Microsoft Support Network card (velasco_us_upgrade_004), US registration panel on the right."""
    W, H = REG["W"], REG["H"]
    sc = art_scene("RegF", W, H, 1280)
    xm = -1.0                                         # perforation
    for yy in np.arange(-H / 2 + 2, H / 2 - 2, 1.6):
        rect(sc, xm - 0.15, yy, xm + 0.15, yy + 0.8, (0.45, 0.45, 0.45))
    x0 = -W / 2 + 7
    rect(sc, x0, H / 2 - 13, xm - 6, H / 2 - 7, BLACK)
    text(sc, "Microsoft Support Network", F_HNC_B, 3.8, (x0 + xm - 6) / 2, H / 2 - 11.6, WHITE, align='CENTER', z=0.2)
    para(sc, "The Microsoft Support Network gives you a wide choice of support options, from fast, free answers to "
             "around-the-clock help. See your User's Guide and online Help for details.", F_GAR, 3.1, x0, H / 2 - 16,
         xm - 6 - x0, BLACK, line=0.95)
    bx0, by0, bx1, by1 = x0 + 4, -H / 2 + 38, xm - 10, H / 2 - 37
    rect(sc, bx0, by0, bx1, by1, (0.99, 0.94, 0.72))
    para(sc, "Save your Product Identification number for handy reference.", F_HEL_B, 3.2, bx0 + 4, by1 - 4,
         bx1 - bx0 - 8, BLACK, line=0.95)
    lines(sc, bx0 + 4, by1 - 15, bx1 - bx0 - 8, 9, 2.4, 0.8, color=(0.45, 0.42, 0.35), seed=8)
    text(sc, "Product Identification number", F_GAR_I, 3.2, x0, -H / 2 + 28, BLACK)
    rect(sc, x0 + 40, -H / 2 + 28, xm - 6, -H / 2 + 28.25, BLACK)
    lines(sc, x0, -H / 2 + 23, xm - 6 - x0, 4, 1.7, 0.6, seed=9)
    text(sc, "U.S. Technical Support telephone number: (206) 646-5104", F_GAR, 2.6, x0, -H / 2 + 6, BLACK)
    # registration panel
    rx0, rx1 = xm + 6, W / 2 - 7
    ms_logo(sc, rx0, H / 2 - 13, 26)
    rect(sc, rx1 - 34, H / 2 - 13.5, rx1, H / 2 - 8, (0.99, 0.80, 0.10))
    text(sc, "Register Today!", F_HEL_B, 3.0, rx1 - 17, H / 2 - 12.2, BLACK, align='CENTER', z=0.2)
    yy = H / 2 - 22
    for lab in ("My name is", "Company name", "Street address", "City", "State / ZIP", "Daytime phone"):
        text(sc, lab, F_HEL, 2.3, rx0, yy + 0.8, (0.25, 0.25, 0.25))
        rect(sc, rx0 + 22, yy, rx1, yy + 0.25, (0.25, 0.25, 0.25))
        yy -= 7.2
    for q in ("Do you consider yourself a computer professional?", "How much RAM do you have on your computer?",
              "Where do you primarily use your computer?", "Which of the following do you use?"):
        rect(sc, rx0, yy - 0.3, rx1, yy, BLACK)
        text(sc, q, F_HEL_B, 2.2, rx0, yy - 3.2, BLACK)
        for k in range(3):
            frame(sc, rx0 + k * 27, yy - 7.4, rx0 + k * 27 + 2.4, yy - 5.0, 0.2, BLACK)
            rect(sc, rx0 + k * 27 + 3.5, yy - 7.0, rx0 + k * 27 + 16, yy - 6.4, (0.45, 0.45, 0.45))
        yy -= 10.5
    return render_art(sc, "regcard_front.png")

def art_regcard_back():
    W, H = REG["W"], REG["H"]
    sc = art_scene("RegB", W, H, 640)
    x0 = 3.0
    text(sc, "BUSINESS REPLY MAIL", F_HEL_B, 5.5, x0, 22, BLACK)
    text(sc, "FIRST CLASS MAIL   PERMIT NO. 108   REDMOND, WA", F_HEL, 2.6, x0, 15.5, BLACK)
    text(sc, "POSTAGE WILL BE PAID BY ADDRESSEE", F_HEL_B, 2.5, x0, 9.5, BLACK)
    for i, ln in enumerate(("Microsoft Corporation", "MS-DOS Registration", "One Microsoft Way", "Redmond, WA 98052-9953")):
        text(sc, ln, F_HEL, 3.2, x0 + 18, -3 - i * 5, BLACK)
    for i in range(6):
        rect(sc, W / 2 - 40, 20 - i * 4, W / 2 - 7, 22 - i * 4, BLACK)
    frame(sc, W / 2 - 30, H / 2 - 30, W / 2 - 7, H / 2 - 7, 0.4, BLACK)
    para(sc, "NO POSTAGE\nNECESSARY\nIF MAILED\nIN THE\nUNITED STATES", F_HEL_B, 2.1, W / 2 - 28.5, H / 2 - 10, 20,
         BLACK, align='CENTER')
    rng = random.Random(9)
    x = x0 + 18
    while x < W / 2 - 12:
        rect(sc, x, -H / 2 + 8, x + 0.55, -H / 2 + 8 + rng.choice((1.5, 3.4)), BLACK)
        x += 1.5
    for yy in np.arange(-H / 2 + 2, H / 2 - 2, 1.6):                 # perforation shows through
        rect(sc, 1.0 - 0.15, yy, 1.0 + 0.15, yy + 0.8, (0.6, 0.6, 0.6))
    lines(sc, -W / 2 + 7, H / 2 - 10, 80, 30, 3.6, 0.7, seed=15)
    return render_art(sc, "regcard_back.png")

def art_coupon():
    """Conversion Disk Offer (velasco_us_upgrade_005); wording original."""
    W, H = CPN["W"], CPN["H"]
    sc = art_scene("Cpn", W, H, 1280)
    x0, x1 = -W / 2 + 9, W / 2 - 9
    text(sc, "Microsoft MS-DOS 6.22", F_GAR, 8.0, x0, H / 2 - 14, BLACK)
    text(sc, "Conversion Disk Offer", F_GAR, 8.0, x0, H / 2 - 22, BLACK)
    rect(sc, x0, H / 2 - 26.5, x1, H / 2 - 25.3, BLACK)
    para(sc, "If you are upgrading from MS-DOS 6.0 or 6.2 and your hard disk is compressed with DoubleSpace, you can "
             "use this coupon to order a utility that converts it to DriveSpace. Upgrades from earlier versions of "
             "MS-DOS do not need it. Send the completed coupon to Microsoft to receive the utility FREE on 3.5\" or "
             "5.25\" low-density disks. One disk set per coupon; copies of this coupon are not accepted.", F_GAR_I, 2.75,
         x0, H / 2 - 28.5, x1 - x0, BLACK, line=0.95)
    yy = H / 2 - 52
    text(sc, "Preferred disk size (check one):", F_GAR_I, 2.8, x0, yy, BLACK)
    for i, lab in enumerate(('3.5" low-density disks', '5.25" low-density disks')):
        frame(sc, x0, yy - 5.5 - i * 4.6, x0 + 2.6, yy - 2.9 - i * 4.6, 0.25, BLACK)
        text(sc, lab, F_GAR, 2.8, x0 + 4, yy - 5.3 - i * 4.6, BLACK)
    yy -= 16
    rect(sc, x0, yy, x1, yy + 1.0, BLACK)
    text(sc, "1.  Print your name, shipping address, and phone number.", F_GAR_B, 3.3, x0, yy - 4.5, BLACK)
    yy -= 8
    for lab in ("Name", "Company name", "Shipping address", "City                                   State/Province                 ZIP/Postal code",
                "Daytime phone"):
        text(sc, lab, F_GAR, 2.5, x0, yy - 4.8, BLACK)
        rect(sc, x0, yy - 5.4, x1, yy - 5.2, (0.35, 0.35, 0.35))
        yy -= 7.2
    rect(sc, x0, yy - 1.5, x1, yy - 0.5, BLACK)
    text(sc, "2.  Please send this completed coupon:", F_GAR_B, 3.3, x0, yy - 5.8, BLACK)
    text(sc, "In the United States:", F_GAR_I, 2.6, x0 + 6, yy - 10.5, BLACK)
    text(sc, "In Canada:", F_GAR_I, 2.6, 18, yy - 10.5, BLACK)
    return render_art(sc, "coupon_front.png")

DISK_PLASTIC = (0.71, 0.70, 0.68)        # warm light grey shell (Patterson / velasco / Spanish photos)
def art_disk(back=False):
    """Shell print only (holes and recesses are real geometry).  Shutter at the bottom (-Z), label at the top."""
    W, H = DK["W"], DK["H"]
    sc = art_scene("Disk%s" % back, W, H, 512, bg=DISK_PLASTIC)
    ink = (0.62, 0.60, 0.56)
    if not back:
        rect(sc, -35.8, -3.2, 35.8, 45.5, (0.71, 0.69, 0.65))                    # label recess
        poly(sc, [(40.5 - 2.4, -36), (40.5 + 2.4, -36), (40.5, -41)], ink, z=0.01)  # insertion arrow
        rect(sc, 39.8, -36, 41.2, -30, ink, z=0.01)
        text(sc, "HD", F_HEL_B, 3.2, -38.3, -41.6, ink, align='CENTER', z=0.02)
    else:
        rect(sc, -30.0, 18.0, 30.0, 30.0, (0.72, 0.70, 0.66))
    return render_art(sc, "disk_back.png" if back else "disk_front.png")

LABEL = dict(W=68.0, H=47.0, Z=21.0, X=-1.0)
LABEL_PAPER = (0.96, 0.96, 0.95)
def art_label(n):
    """US 6.22 Upgrade disk label (velasco_us_upgrade_004, Step-Up disk in ebay_stepup_contents_license_bag.jpg)."""
    W, H = LABEL["W"], LABEL["H"]
    sc = art_scene("Label%d" % n, W, H, 1024, bg=LABEL_PAPER)
    ink = (0.0, 0.0, 0.0)
    t = text(sc, "Microsoft", F_GAR, 4.6, -26.8, -19.5, ink, rot=math.pi / 2)
    L = tdims(sc, t).x
    text(sc, "®", F_HEL, 1.3, -29.9, -19.5 + L + 0.2, ink, rot=math.pi / 2)
    t = text(sc, "MS-DOS", F_GAR, 4.6, -26.8, -19.5 + L + 1.7, ink, rot=math.pi / 2)
    L2 = tdims(sc, t).x
    text(sc, "®", F_HEL, 1.3, -29.9, -19.5 + L + 1.9 + L2, ink, rot=math.pi / 2)
    text(sc, "6.22", F_GAR, 4.6, -26.8, -19.5 + L + 3.4 + L2, ink, rot=math.pi / 2)
    text(sc, "Upgrade", F_GAR, 4.6, -21.9, -19.5, ink, rot=math.pi / 2)
    text(sc, "Operating System Upgrade", F_HEL_O, 1.75, -18.4, -19.5, ink, rot=math.pi / 2)
    ms_logo(sc, 30.8, 14.0, 27.0, align='RIGHT', color=(0.55, 0.55, 0.57))
    x = -11.8
    text(sc, "Disk 1 - Setup" if n == 1 else "Disk %d" % n, F_HEL_BO, 2.55, x, 7.2, ink)
    for i, ln in enumerate(("MS-DOS Series", "Disk format: High-density (1.44 MB)", "Version 6.22")):
        text(sc, ln, F_HEL_O, 2.25, x, 3.0 - i * 2.75, ink)
    para(sc, 'Please read the chapter "Getting Started" in the accompanying book before running Setup.',
         F_HEL_O, 2.25, x, -6.0, 40.0, ink, line=0.95)
    text(sc, "Disk Assy 147-095-%d" % (500 + n), F_HEL, 1.55, 31.0, -15.6, ink, align='RIGHT')
    text(sc, "© 1981-1994 Microsoft Corporation. All rights reserved.", F_HEL, 10, 31.0, -18.0, ink, align='RIGHT', width=42.0)
    return render_art(sc, "disk_label_%d.png" % n)

STK = dict(W=64.0, H=30.0)
def art_pack_sticker():
    """'ATTENTION!' seal sticker on the disk shrink pack (Step-Up photo layout; wording original)."""
    W, H = STK["W"], STK["H"]
    sc = art_scene("Stk", W, H, 768, bg=(0.98, 0.98, 0.97))
    para(sc, "ATTENTION!", F_GAR_B, 3.4, -W / 2 + 3, H / 2 - 2.5, W - 6, BLACK)
    para(sc, "                         Use of the software on the enclosed disks is governed by the License Agreement "
             "in this package. Do not open this packet until you have read the License Agreement. Opening the packet "
             "means that you have read the Agreement and accept its terms.", F_GAR, 2.7, -W / 2 + 3, H / 2 - 2.6,
         W - 6, BLACK, line=0.98)
    return render_art(sc, "pack_sticker.png")

# ================================================================ main
reset()
main = bpy.context.scene
main.name = "Main"
main.unit_settings.system = 'METRIC'

load_svgs()
HERO = make_hero()
HERO_G = hero_grey(HERO)
ART = {}
ART["front"] = art_box_front(HERO)
ART["back"] = art_box_back()
ART["left"] = art_box_left(HERO)
ART["right"] = art_box_right()
ART["top"] = art_box_top()
ART["ug_f"] = art_guide_front(HERO_G)
ART["ug_b"] = art_guide_back()
ART["ug_s"] = art_guide_spine()
ART["lic_f"] = art_license_front()
ART["lic_b"] = art_license_back()
ART["reg_f"] = art_regcard_front()
ART["reg_b"] = art_regcard_back()
ART["cpn"] = art_coupon()
ART["disk_f"] = art_disk(False)
ART["disk_b"] = art_disk(True)
for n in (1, 2, 3):
    ART["label%d" % n] = art_label(n)
ART["stk"] = art_pack_sticker()

for s in list(bpy.data.scenes):
    if s.name.startswith("Art"):
        for o in list(s.collection.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.scenes.remove(s)
for o in [o for o in bpy.data.objects if o.name.startswith('svg_')]:
    bpy.data.objects.remove(o, do_unlink=True)
for col in list(bpy.data.collections):
    bpy.data.collections.remove(col)
for c in list(bpy.data.curves):
    bpy.data.curves.remove(c)
for m in list(bpy.data.meshes):
    bpy.data.meshes.remove(m)
for m in list(bpy.data.materials):
    bpy.data.materials.remove(m)

# ---------------------------------------------------------------- materials
M_CHIP = principled("Board_Chipboard_Inside", srgb((0.62, 0.60, 0.56)), 0, 0.92)   # grey board inside
M_WHITE = principled("Board_White", srgb((0.94, 0.94, 0.93)), 0, 0.6)
M_FRONT = principled("Box_Front", (1, 1, 1), 0, 0.35, ART["front"], spec=0.4)        # glossy carton
M_BACK = principled("Box_Back", (1, 1, 1), 0, 0.35, ART["back"], spec=0.4)
M_LEFT = principled("Box_Left", (1, 1, 1), 0, 0.35, ART["left"], spec=0.4)
M_RIGHT = principled("Box_Right_COA", (1, 1, 1), 0, 0.35, ART["right"], spec=0.4)
M_TOP = principled("Box_Top", (1, 1, 1), 0, 0.35, ART["top"], spec=0.4)
M_BOTTOM = principled("Box_Bottom", srgb((0.95, 0.95, 0.94)), 0, 0.4, spec=0.4)      # plain white (assumed)
M_INSERT = principled("Insert_Chipboard", srgb((0.55, 0.50, 0.42)), 0, 0.95)
M_COVER = principled("Guide_CoverEdge", srgb((0.95, 0.95, 0.94)), 0, 0.5)
M_PAGES = principled("Guide_PageEdges", srgb((0.94, 0.93, 0.88)), 0, 0.85)
M_UGF = principled("Guide_Front", (1, 1, 1), 0, 0.45, ART["ug_f"])
M_UGB = principled("Guide_Back", (1, 1, 1), 0, 0.45, ART["ug_b"])
M_UGS = principled("Guide_Spine", (1, 1, 1), 0, 0.45, ART["ug_s"])
for _m in (M_UGF, M_UGB, M_UGS):
    multiply_tex(_m, 0.93)
M_PAPER = principled("Paper_White", srgb((0.93, 0.93, 0.91)), 0, 0.7)
M_LICF = principled("License_Front", (1, 1, 1), 0, 0.7, ART["lic_f"])
M_LICB = principled("License_Back", (1, 1, 1), 0, 0.7, ART["lic_b"])
M_REGF = principled("RegCard_Front", (1, 1, 1), 0, 0.65, ART["reg_f"])
M_REGB = principled("RegCard_Back", (1, 1, 1), 0, 0.65, ART["reg_b"])
M_CPN = principled("Coupon_Front", (1, 1, 1), 0, 0.7, ART["cpn"])
for _m in (M_LICF, M_LICB, M_REGF, M_REGB, M_CPN):
    multiply_tex(_m, 0.92)
M_PACK = principled("DiskPack_Film", (0.95, 0.96, 0.97), 0, 0.08, spec=0.5)
_b = M_PACK.node_tree.nodes.get("Principled BSDF")
_b.inputs["Alpha"].default_value = 0.16
M_PACK.surface_render_method = 'BLENDED'
M_PACK.use_backface_culling = False
M_STK = principled("DiskPack_Sticker", (1, 1, 1), 0, 0.7, ART["stk"])
multiply_tex(M_STK, 0.92)
M_PLASTIC = principled("Disk_Plastic", srgb(DISK_PLASTIC), 0, 0.5)
M_DISKF = principled("Disk_Front", (1, 1, 1), 0, 0.5, ART["disk_f"])
M_DISKB = principled("Disk_Back", (1, 1, 1), 0, 0.5, ART["disk_b"])
M_MEDIA = principled("Disk_Media", srgb((0.24, 0.17, 0.11)), 0.3, 0.35)
M_METAL = principled("Disk_Metal", (0.78, 0.78, 0.80), 1.0, 0.28, spec=0.5)
M_LABELS = []
for n in (1, 2, 3):
    _m = principled("Disk_%d_Label" % n, (1, 1, 1), 0, 0.8, ART["label%d" % n], spec=0.15)
    multiply_tex(_m, 0.86)
    M_LABELS.append(_m)

EPS = 0.01

# ---------------------------------------------------------------- box body (open top), bottom centre at origin
bm = bmesh.new()
open_box_bm(bm, -BW / 2, BW / 2, -BD / 2, BD / 2, 0, BH - T, T)
box_rules = [
    rule((0, -1, 0), lambda c: c.y < -BD / 2 + EPS, 1, lambda co: ((co.x + BW / 2) / BW, co.z / BH)),
    rule((0, 1, 0), lambda c: c.y > BD / 2 - EPS, 2, lambda co: ((BW / 2 - co.x) / BW, co.z / BH)),
    rule((-1, 0, 0), lambda c: c.x < -BW / 2 + EPS, 5, lambda co: ((BD / 2 - co.y) / BD, co.z / BH)),
    rule((1, 0, 0), lambda c: c.x > BW / 2 - EPS, 3, lambda co: ((co.y + BD / 2) / BD, co.z / BH)),
    rule((0, 0, -1), lambda c: c.z < EPS, 4, lambda co: ((BW / 2 - co.x) / BW, (co.y + BD / 2) / BD)),
]
box_ob = make_obj(P + "Box", bm, [M_CHIP, M_FRONT, M_BACK, M_RIGHT, M_BOTTOM, M_LEFT], box_rules)

# lid: reverse-tuck top; hinge on the fold's inner corner at the top BACK edge, tuck tongue inside the front wall.
# The tongue's top runs 0.75 mm up into the panel, so there is no coincident face where they meet.
bm = bmesh.new()
box_bm(bm, -BW / 2, BW / 2, -(BD - T), T, 0, T)
tg_y0 = -BD + 2 * T + 0.3
box_bm(bm, -BW / 2 + T + 2, BW / 2 - T - 2, tg_y0, tg_y0 + T, -TONGUE, T / 2)
lid_rules = [
    rule((0, 0, 1), lambda c: c.z > T - EPS, 1, lambda co: ((co.x + BW / 2) / BW, (co.y + BD - T) / BD)),
    rule((0, -1, 0), lambda c: True, 2, lambda co: ((co.x + BW / 2) / BW, co.z / BH)),
]
lid = make_obj(P + "Box_Lid", bm, [M_CHIP, M_TOP, M_WHITE], lid_rules, loc=(0, BD / 2 - T, BH - T), parent=box_ob)

# dust flaps: hinged on the inner top edge of the side walls, folded inward under the lid
DF_W = 42.0
df_y0, df_y1 = -IY + 2 * T + 1.0, IY - 0.6
flaps = {}
for side, s in (("L", -1), ("R", 1)):
    bm = bmesh.new()
    x0, x1 = sorted((0.0, -s * DF_W))
    box_bm(bm, x0, x1, df_y0, df_y1, -T, 0)
    flaps[side] = make_obj(P + "Box_DustFlap_" + side, bm, [M_CHIP, M_WHITE],
                           [rule((0, 0, 1), lambda c: True, 1, lambda co: (co.x * 0.01, co.y * 0.01))],
                           loc=(s * IX, 0, BH - T), parent=box_ob)

# ---------------------------------------------------------------- insert (chipboard tray plate + folded back spacer)
bm = bmesh.new()
c = 0.3
ix, iy = IX - c, IY - c
box_bm(bm, -ix, ix, -iy, iy, RISER - T, RISER)                     # tray plate (0.1 mm above the box floor)
# folded back spacer: front panel, top, rear leg, as one profile; its feet run 0.4 mm into the plate
R0 = RISER - 0.4
prof = [(SPACER_Y, R0), (SPACER_Y + T, R0), (SPACER_Y + T, COL_TOP - T), (iy - T, COL_TOP - T), (iy - T, R0),
        (iy, R0), (iy, COL_TOP), (SPACER_Y, COL_TOP)]
prism_x_bm(bm, prof, -ix + 0.3, ix - 0.3)
ins_c = Vector((0, 0, (RISER - T + COL_TOP) / 2))
bmesh.ops.translate(bm, verts=bm.verts, vec=-ins_c)
make_obj(P + "Insert", bm, [M_INSERT], (), loc=ins_c)

# ---------------------------------------------------------------- User's Guide (perfect bound, spine -X)
def book(name, D, front_m, back_m, spine_m, loc, spine_w=0.6, cover=0.3, inset=0.4):
    """Cover = one C-profile prism (front, spine, back); the page block runs 0.1 mm into it (no coincident faces)."""
    W, H, Tt = D["W"], D["H"], D["T"]
    bm = bmesh.new()
    prof = [(-W / 2, -Tt / 2), (W / 2, -Tt / 2), (W / 2, -Tt / 2 + cover), (-W / 2 + spine_w, -Tt / 2 + cover),
            (-W / 2 + spine_w, Tt / 2 - cover), (W / 2, Tt / 2 - cover), (W / 2, Tt / 2), (-W / 2, Tt / 2)]
    prism_z_bm(bm, prof, -H / 2, H / 2)
    box_bm(bm, -W / 2 + spine_w - 0.1, W / 2 - inset, -Tt / 2 + cover - 0.1, Tt / 2 - cover + 0.1,
           -H / 2 + inset, H / 2 - inset, mi=4)
    rules = [
        rule((0, -1, 0), lambda c: c.y < -Tt / 2 + EPS, 1, lambda co: ((co.x + W / 2) / W, (co.z + H / 2) / H)),
        rule((0, 1, 0), lambda c: c.y > Tt / 2 - EPS, 2, lambda co: ((W / 2 - co.x) / W, (co.z + H / 2) / H)),
        rule((-1, 0, 0), lambda c: c.x < -W / 2 + EPS, 3, lambda co: ((Tt / 2 - co.y) / Tt, (co.z + H / 2) / H)),
    ]
    return make_obj(name, bm, [M_COVER, front_m, back_m, spine_m, M_PAGES], rules, loc=loc)

zc = lambda h: RISER + h / 2
book(P + "UsersGuide", UG, M_UGF, M_UGB, M_UGS, (0, STACK["UG"], zc(UG["H"])))

def card(name, D, edge_m, front_m, back_m, loc):
    W, H, Tt = D["W"], D["H"], D["T"]
    bm = bmesh.new()
    box_bm(bm, -W / 2, W / 2, -Tt / 2, Tt / 2, -H / 2, H / 2)
    rules = [rule((0, -1, 0), lambda c: True, 1, lambda co: ((co.x + W / 2) / W, (co.z + H / 2) / H)),
             rule((0, 1, 0), lambda c: True, 2, lambda co: ((W / 2 - co.x) / W, (co.z + H / 2) / H))]
    return make_obj(name, bm, [edge_m, front_m, back_m], rules, loc=loc)

card(P + "License", LIC, M_PAPER, M_LICF, M_LICB, (0, STACK["LIC"], zc(LIC["H"])))
card(P + "RegCard", REG, M_PAPER, M_REGF, M_REGB, (0, STACK["REG"], zc(REG["H"])))
card(P + "Coupon", CPN, M_PAPER, M_CPN, M_PAPER, (2.0, STACK["CPN"], zc(CPN["H"])))

# ---------------------------------------------------------------- disk shrink pack (clear film shell) + sticker
PW, PH, PT, PP = PK["W"], PK["H"], PK["T"], PK["P"]
bm = bmesh.new()
box_bm(bm, -PW / 2, PW / 2, -PT / 2, PT / 2, -PH / 2, PH / 2)            # single double-sided film skin
# pack = empty pivot; the film is its own child so an app can hide it ("open" the pack) without hiding the disks
pack = bpy.data.objects.new(P + "DiskPack", None)
main.collection.objects.link(pack)
pack.location = Vector((-30.0, STACK["PK"], RISER + 0.1 + PH / 2)) * MM
film = make_obj(P + "DiskPack_Film", bm, [M_PACK], (), parent=pack)
SW_, SH_ = STK["W"], STK["H"]
bm = bmesh.new()
box_bm(bm, -SW_ / 2, SW_ / 2, -0.05, 0.05, -SH_ / 2, SH_ / 2)
make_obj(P + "DiskPack_Sticker", bm, [M_PAPER, M_STK],
         [rule((0, -1, 0), lambda c: True, 1, lambda co: ((co.x + SW_ / 2) / SW_, (co.z + SH_ / 2) / SH_))],
         loc=(0, -PT / 2 - 0.15, PH / 2 - SH_ / 2 - 8.0), parent=film)

# ---------------------------------------------------------------- 3.5" disks (shared body + shutter meshes)
DW, DH, DT = DK["W"], DK["H"], DK["T"]
ZB = -DH / 2                       # bottom edge (shutter edge)
SHH, SHT = SH["H"], SH["T"]
REC = 0.2                          # shutter recess depth
RX0, RX1, RZ1 = -25.5, 34.0, ZB + SHH + 0.5     # shutter recess (room for the shutter to slide open to +X)
SHUT_X, SHUT_WIN_X = -1.6, -9.8   # shutter centre and its window offset when closed (disk-local mm)
MWX, MWZ0, MWZ1, MWD = 6.0, ZB + 3.0, ZB + 28.0, 1.0           # media window: half width, z range, depth from face
HUB_Z = 2.0
bm = bmesh.new()
pts = [(-DW / 2, ZB + 3), (-DW / 2 + 3, ZB), (DW / 2, ZB), (DW / 2, DH / 2), (-DW / 2, DH / 2)]   # chamfer bottom-left
prism_bm(bm, pts, -DT / 2, DT / 2)
BIG = 5.0
bm = bool_cut(bm, boxes=[
    (-42.3, -37.7, -BIG, BIG, 37.0, 43.0),                          # write-protect window (open: distribution disk)
    (37.7, 42.3, -BIG, BIG, 37.0, 43.0),                            # high-density hole
    (RX0, RX1, -BIG, -DT / 2 + REC, ZB - 1, RZ1),                   # shutter recess, front
    (RX0, RX1, DT / 2 - REC, BIG, ZB - 1, RZ1),                     # shutter recess, back
    (RX0, RX1, -BIG, BIG, ZB - 1, ZB + REC),                        # shutter recess over the bottom edge
    (-MWX, MWX, -BIG, -DT / 2 + MWD, MWZ0, MWZ1),                   # head window, front
    (-MWX, MWX, DT / 2 - MWD, BIG, MWZ0, MWZ1),                     # head window, back
], cyls=[(0.0, HUB_Z, 13.5, DT / 2 - 0.8, BIG)])                   # hub well on the back
def _in_win(c):
    return abs(c.x) < MWX and MWZ0 < c.z < MWZ1 and abs(c.y) < DT / 2 - 0.3
disk_rules = [
    rule((0, -1, 0), _in_win, 3, lambda co: (co.x * 0.01, co.z * 0.01)),
    rule((0, 1, 0), _in_win, 3, lambda co: (co.x * 0.01, co.z * 0.01)),
    rule((0, -1, 0), lambda c: c.y < -DT / 2 + REC + EPS, 1, lambda co: ((co.x + DW / 2) / DW, (co.z + DH / 2) / DH)),
    rule((0, 1, 0), lambda c: c.y > DT / 2 - REC - EPS, 2, lambda co: ((DW / 2 - co.x) / DW, (co.z + DH / 2) / DH)),
]
annulus_bm(bm, 4.0, 12.6, DT / 2 - 0.7, DT / 2 - 0.3, n=48, cz=HUB_Z)        # metal hub, recessed 0.3 mm
HUB_FACES = len(bm.faces)
disk_tmp = make_obj("_disk_tmp", bm, [M_PLASTIC, M_DISKF, M_DISKB, M_MEDIA, M_METAL], disk_rules)
DISK_MESH = disk_tmp.data
DISK_MESH.name = P + "DiskBody"
for f in DISK_MESH.polygons[-48 * 4:]:                      # the hub ring (built last) is metal
    f.material_index = 4
bpy.data.objects.remove(disk_tmp)

# shutter: U-sheet in the recess (outer faces flush with the shell, 0.1 mm clear of the recess floor), window offset
SW2 = SH["W"] / 2
bm = bmesh.new()
box_bm(bm, -SW2, SW2, -DT / 2, DT / 2, -SHH / 2, SHH / 2)
wx0, wx1 = SHUT_WIN_X - 5.7, SHUT_WIN_X + 5.7
wz0, wz1 = -SHH / 2 + 4.5, SHH / 2 - 2.0
bm = bool_cut(bm, boxes=[(-SW2 - 1, SW2 + 1, -DT / 2 + SHT, DT / 2 - SHT, -SHH / 2 + SHT, SHH / 2 + 1),
                         (wx0, wx1, -BIG, BIG, wz0, wz1)])
sh_tmp = make_obj("_sh_tmp", bm, [M_METAL])
SHUTTER_MESH = sh_tmp.data
SHUTTER_MESH.name = P + "DiskShutter"
bpy.data.objects.remove(sh_tmp)

LW, LH = LABEL["W"], LABEL["H"]
disks = []
for n in (1, 2, 3):
    d = make_obj(P + "Disk_%d" % n, None, None,
                 loc=(0, (n - 2) * DPITCH, -PH / 2 + PP + 0.4 + DH / 2), parent=pack, mesh=DISK_MESH)
    make_obj(P + "Disk_%d_Shutter" % n, None, None, loc=(SHUT_X, 0, ZB + SHH / 2), parent=d, mesh=SHUTTER_MESH)
    bm = bmesh.new()
    box_bm(bm, -LW / 2, LW / 2, -0.05, 0.05, -LH / 2, LH / 2)
    make_obj(P + "Disk_%d_Label" % n, bm, [M_PAPER, M_LABELS[n - 1]],
             [rule((0, -1, 0), lambda c: True, 1, lambda co: ((co.x + LW / 2) / LW, (co.z + LH / 2) / LH))],
             loc=(LABEL["X"], -DT / 2 - 0.17, LABEL["Z"]), parent=d)
    disks.append(d)

# ---------------------------------------------------------------- save + export (rest pose)
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, NAME + ".blend"))
bpy.ops.object.select_all(action='DESELECT')
for ob in main.objects:
    if ob.name.startswith(P):
        ob.select_set(True)
glb = os.path.join(ROOT, NAME + ".glb")
bpy.ops.export_scene.gltf(
    filepath=glb, export_format='GLB', use_selection=True, export_yup=True, export_apply=True,
    export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
    export_draco_position_quantization=16, export_draco_normal_quantization=10,
    export_draco_texcoord_quantization=12, export_image_format='WEBP', export_image_quality=90,
    export_cameras=False, export_lights=False)
print("GLB bytes", os.path.getsize(glb))
__import__("shutil").copyfile(glb, os.path.join(ROOT, "..", "..", "..", "3d-web", "public", NAME + ".glb"))

# verify node names / hierarchy / pivots from the GLB JSON chunk
with open(glb, "rb") as f:
    data = f.read()
jlen = struct.unpack_from("<I", data, 12)[0]
gj = json.loads(data[20:20 + jlen])
parent_of = {}
for i, nd in enumerate(gj["nodes"]):
    for ch in nd.get("children", []):
        parent_of[ch] = i
print("GLB NODES (%d), meshes %d, materials %d, images %d" % (len(gj["nodes"]), len(gj["meshes"]), len(gj["materials"]), len(gj.get("images", []))))
for i, nd in enumerate(gj["nodes"]):
    p = gj["nodes"][parent_of[i]]["name"] if i in parent_of else "-"
    tr = [round(v, 4) for v in nd.get("translation", [0, 0, 0])]
    ro = [round(v, 4) for v in nd.get("rotation", [0, 0, 0, 1])]
    npr = len(gj["meshes"][nd["mesh"]]["primitives"]) if "mesh" in nd else 0
    print("  NODE %-26s parent=%-18s t=%s r=%s prims=%d scale=%s" % (nd["name"], p, tr, ro, npr, nd.get("scale", "1")))
names = set(nd["name"] for nd in gj["nodes"])
multi = set(m["name"] for m in gj["meshes"] if len(m["primitives"]) > 1) | \
        set(nd["name"] for nd in gj["nodes"] if "mesh" in nd and len(gj["meshes"][nd["mesh"]]["primitives"]) > 1)
coll = [n for n in names if re.match(r"^(.*)_(\d+)$", n) and re.match(r"^(.*)_(\d+)$", n).group(1) in multi]
assert not coll, ("GLTFLoader name collision", coll)
assert all("scale" not in nd for nd in gj["nodes"]), "non-unit node scale"
print("NAME CHECK OK (multi-primitive: %s)" % sorted(multi))
print("ALPHA MODES", {m["name"]: m.get("alphaMode", "OPAQUE") for m in gj["materials"] if m.get("alphaMode")})

# ---------------------------------------------------------------- check renders (temporary transforms, never saved)
engines = [i.identifier for i in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items]
main.render.engine = next(e for e in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT') if e in engines)
try:
    main.eevee.taa_render_samples = 32
except Exception:
    pass
main.render.resolution_x, main.render.resolution_y = 1600, 1100
main.view_settings.view_transform = 'Standard'
w = bpy.data.worlds.new("W")
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.6, 0.62, 0.66, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.45
main.world = w
bm = bmesh.new()
box_bm(bm, -3000, 3000, -3000, 3000, -2, 0)
make_obj("Floor", bm, [principled("Floor", (0.16, 0.15, 0.14), 0, 0.85)])

def light(name, loc, energy, size, target=(0, 0, 0.12)):
    L = bpy.data.objects.new(name, bpy.data.lights.new(name, 'AREA'))
    L.data.energy = energy
    L.data.size = size
    L.location = loc
    L.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    main.collection.objects.link(L)
light("Key", (-0.6, -0.8, 0.9), 26, 0.8)
light("Fill", (0.9, -0.5, 0.4), 9, 1.0)
light("Rim", (0.3, 0.9, 0.8), 20, 0.8)
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
main.collection.objects.link(cam)
cam.data.clip_start = 0.01
main.camera = cam

def shoot(loc, target, lens, path):
    cam.location = loc
    cam.data.lens = lens
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    main.render.filepath = path
    bpy.ops.render.render(write_still=True)

shoot((0.36, -0.75, 0.38), (0, 0, 0.115), 50, os.path.join(REN, "preview.png"))
shoot((0.0, -0.80, 0.125), (0, 0, 0.12), 50, os.path.join(REN, "front.png"))
_rim = bpy.data.objects["Rim"].data
_rim.energy = 7
shoot((0.55, 0.62, 0.36), (0, 0, 0.115), 50, os.path.join(REN, "back.png"))       # back + COA side (+X)
_rim.energy = 20

# --- contents layout: open the lid and flaps, lay the parts out beside the box
lid.rotation_euler.x = math.radians(-115)
flaps["L"].rotation_euler.y = math.radians(-100)
flaps["R"].rotation_euler.y = math.radians(100)
flat = Euler((math.radians(-90), 0, 0)).to_matrix().to_4x4()

def lay(name, x, y, th, rz=0.0):
    ob = bpy.data.objects[name]
    ob.matrix_world = Matrix.Translation((x, y, th * MM / 2 + 0.0002)) @ Matrix.Rotation(rz, 4, 'Z') @ flat
lay(P + "UsersGuide", 0.225, 0.05, UG["T"], 0.05)
lay(P + "License", 0.43, 0.06, LIC["T"], -0.06)
lay(P + "RegCard", 0.44, -0.13, REG["T"], 0.05)
lay(P + "Coupon", 0.64, 0.0, CPN["T"], -0.08)
lay(P + "DiskPack", 0.10, -0.25, PK["T"], 0.0)
bpy.context.view_layer.update()
for i, d in enumerate(disks):
    d.matrix_world = Matrix.Translation((0.24 + i * 0.105, -0.27, DT * MM / 2 + 0.0002)) @ Matrix.Rotation(0.03 * (i - 1), 4, 'Z') @ flat
bpy.data.objects[P + "Disk_1_Shutter"].location.x = (SHUT_X + 11.4) * MM
bpy.context.view_layer.update()
shoot((0.30, -0.95, 0.85), (0.30, -0.07, 0.05), 36, os.path.join(REN, "contents.png"))
d1 = disks[0].matrix_world.translation.copy()
shoot(d1 + Vector((0.0, -0.13, 0.26)), d1, 50, os.path.join(REN, "disk_closeup.png"))
print("DONE")
