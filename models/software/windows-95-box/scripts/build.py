"""
Microsoft Windows 95 retail box (composite "full version, CD-ROM + boot floppy" edition, US, 1995) + contents,
as separate animatable parts.  Procedural build for Blender 5.x, same pattern as ../../software/windows-31-box/scripts/build.py.
Run from the model folder:   blender -b --factory-startup -P scripts/build.py

Outputs: windows-95-box.blend, windows-95-box.glb (Draco, WEBP), textures/*.png, renders/*.png,
         and a copy of the GLB in 3d-web/public/.
All artwork is drawn in-script: flat polygons, text curves (fonts/) and imported SVG logos (reference/logos/) rendered
with an ortho Workbench "art scene"; the cloud sky is generated with numpy (fixed seeds) and the art is alpha-composited
over it.  The reference scans are layout reference only and are never used as textures.

COMPOSITE (see README): the real US CD retail box was Upgrade-only.  We use the 1996 US CD Upgrade box geometry and
layout (198 x 241 x 46 mm), drop "Upgrade" / "Special upgrade offer" / the Internet Explorer banner, starburst and
tagline, and use full-version wording ("for PCs without Windows", as on the German full box).  The back is rewritten
for a 1995 full version (no IE, no MS-DOS/Windows prerequisite, (c) 1995).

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
NAME = "windows-95-box"
MM = 0.001
FD = os.path.join(ROOT, "fonts") + "/"
F_BOOK = FD + "Franklin-Gothic-Book.ttf"            # ITC Franklin Gothic Book: "Microsoft", "95", body sans
F_BOOK_I = FD + "Franklin-Gothic-Book-Italic.ttf"
F_MED = FD + "Franklin-Gothic-Medium.ttf"
F_MED_I = FD + "Franklin-Gothic-Medium-Italic.ttf"
F_MED_C = FD + "Franklin-Gothic-Medium-Cond.ttf"
F_DEMI = FD + "Franklin-Gothic-Demi.ttf"
F_DEMI_I = FD + "Franklin-Gothic-Demi-Italic.ttf"
F_DEMI_C = FD + "Franklin-Gothic-Demi-Cond.ttf"     # back-of-box heads
F_HEAVY = FD + "Franklin-Gothic-Heavy.ttf"          # "Windows"
F_GAR = FD + "AppleGaramond.ttf"                    # ITC Garamond Condensed substitute (serif copy)
F_GAR_I = FD + "AppleGaramond-Italic.ttf"
F_GAR_L = FD + "AppleGaramond-Light.ttf"
F_GAR_LI = FD + "AppleGaramond-LightItalic.ttf"
random.seed(95)

# ---------------------------------------------------------------- dimensions (mm)
T = 1.5                                   # board thickness
BW, BH, BD = 198.0, 241.0, 46.0           # 1996 US CD Upgrade box scans (README: high, +-2 mm)
IX, IY = BW / 2 - T, BD / 2 - T           # inner half extents (97.5, 21.5)
RISER = 6.0                               # top of the insert riser
BOOK = dict(W=186.0, H=228.0, T=7.0)      # Introducing Microsoft Windows 95
REG = dict(W=184.0, H=122.0, T=0.6)       # 1995 yellow reg card, folded (panel size from the booklet fold-out scan)
SLV = dict(W=125.0, H=127.0, T=2.4, P=0.45)   # CD sleeve (card, open on the top edge)
CD = dict(R=60.0, RI=7.5, T=1.2)
DK = dict(W=90.0, H=94.0, T=3.3)          # 3.5" HD floppy
SH = dict(W=46.0, H=31.0, T=0.15)         # floppy shutter
TONGUE = 20.0
GAP = 0.4

# depth stack (y, front -> back) behind the lid's tuck tongue
y = -IY + T + 0.5
STACK = {}
for key, th in (("BOOK", BOOK["T"]), ("REG", REG["T"]), ("SLV", SLV["T"]), ("DK", DK["T"] + 2 * SH["T"])):
    STACK[key] = y + th / 2
    y += th + GAP
SPACER_Y = y
COL_TOP = 200.0                           # top of the chipboard back spacer
assert SPACER_Y + 3 * T < IY, "content stack does not fit the box depth"
assert RISER + BOOK["H"] < BH - 2 * T - 0.5, "book too tall"
assert BOOK["W"] / 2 < IX - 0.5 and REG["W"] / 2 < IX - 0.5 and SLV["W"] / 2 < IX
assert 2 * CD["R"] < SLV["W"] - 2 * SLV["P"] and 2 * CD["R"] < SLV["H"] - SLV["P"]
assert CD["T"] < SLV["T"] - 2 * SLV["P"]
print("STACK", {k: round(v, 2) for k, v in STACK.items()}, "spacer front", round(SPACER_Y, 2))

# ---------------------------------------------------------------- generic helpers (from the Win 3.1 build)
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

def annulus_bm(bm, r0, r1, y0, y1, n=96, cx=0.0, cz=0.0):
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

# ---------------------------------------------------------------- procedural sky (numpy, fixed seeds)
def _up(g, h, w):
    ys = np.linspace(0, g.shape[0] - 1.0001, h)
    xs = np.linspace(0, g.shape[1] - 1.0001, w)
    y0 = np.floor(ys).astype(int); x0 = np.floor(xs).astype(int)
    fy = ys - y0; fx = xs - x0
    fy = (fy * fy * (3 - 2 * fy))[:, None]; fx = (fx * fx * (3 - 2 * fx))[None, :]
    a = g[np.ix_(y0, x0)]; b = g[np.ix_(y0, x0 + 1)]; c = g[np.ix_(y0 + 1, x0)]; d = g[np.ix_(y0 + 1, x0 + 1)]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy

def _sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)

def sky_array(w, h, seed, wmm, hmm, clear=()):
    """Pale sky with big soft cumulus, display (sRGB) values, rows top->bottom.  Tuned to the front scan: sky p10
    ~(0.39,0.64,0.78), mean ~(0.58,0.76,0.85), clouds soft (p90 ~0.85-0.94, few pure whites).
    clear = face-mm boxes (x0,y0,x1,y1) where clouds thin out so white type stays readable (as on the scan)."""
    rng = np.random.default_rng(seed)
    n = np.zeros((h, w)); amp, tot = 1.0, 0.0
    for o in range(6):
        gw = int(wmm / 95.0 * 2 ** o) + 3
        gh = int(hmm / 60.0 * 2 ** o) + 3
        n += amp * _up(rng.random((gh, gw)), h, w)
        tot += amp
        amp *= 0.5
    n /= tot
    t = np.linspace(0, 1, h)[:, None, None]
    top = np.array((0.36, 0.60, 0.77)); bot = np.array((0.42, 0.67, 0.82))
    sky = top * (1 - t) + bot * t
    cov = _sstep(0.40, 0.70, n)
    if clear:
        m = np.zeros((h, w))
        for x0, y0, x1, y1 in clear:
            c0, c1 = int((x0 + wmm / 2) / wmm * w), int((x1 + wmm / 2) / wmm * w)
            r0, r1 = int((hmm / 2 - y1) / hmm * h), int((hmm / 2 - y0) / hmm * h)
            m[max(r0, 0):max(r1, 0), max(c0, 0):max(c1, 0)] = 1.0
        m = blur(m, max(2, int(w * 0.02)))
        cov = cov * (1 - 0.88 * np.clip(m, 0, 1))
    cov = cov[..., None]
    bright = (0.82 + 0.15 * _sstep(0.50, 0.80, n))[..., None]
    cloud = np.array((0.94, 0.965, 0.98)) * bright
    return sky * (1 - cov) + cloud * cov

def _box1(a, r, axis):
    a = np.moveaxis(a, axis, 0)
    pad = [(r + 1, r)] + [(0, 0)] * (a.ndim - 1)
    c = np.cumsum(np.pad(a, pad, mode='edge'), axis=0)
    out = (c[2 * r + 1:] - c[:-2 * r - 1]) / (2 * r + 1)
    return np.moveaxis(out, 0, axis)

def blur(a, r):
    for _ in range(3):
        a = _box1(_box1(a, r, 0), r, 1)
    return a

# ---------------------------------------------------------------- art scene helpers (mm, origin at centre)
def art_scene(name, width_mm, height_mm, res_x, bg=(1, 1, 1), sky=None):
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
    cam.location = (0, 0, 50)
    cam.data.clip_end = 200
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc["W"], sc["H"] = width_mm, height_mm
    if sky is None:
        poly(sc, [(-width_mm, -height_mm), (width_mm, -height_mm), (width_mm, height_mm), (-width_mm, height_mm)], bg, z=-1)
    else:
        sc["sky"] = sky
    return sc

_matcache = {}
def flat_mat(color):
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

def rrect(sc, x0, y0, x1, y1, r, color, z=0.0, n=6):
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return poly(sc, pts, color, z)

def frame(sc, x0, y0, x1, y1, w, color, z=0.0):
    rect(sc, x0, y0, x1, y0 + w, color, z); rect(sc, x0, y1 - w, x1, y1, color, z)
    rect(sc, x0, y0, x0 + w, y1, color, z); rect(sc, x1 - w, y0, x1, y1, color, z)

def circle(sc, cx, cy, r, color, z=0.0, n=48):
    return poly(sc, circle_pts(cx, cy, r, n), color, z)

def ellipse(sc, cx, cy, rx, ry, color, z=0.0, n=64):
    return poly(sc, [(cx + rx * math.cos(2 * math.pi * i / n), cy + ry * math.sin(2 * math.pi * i / n)) for i in range(n)], color, z)

def seg(sc, x0, y0, x1, y1, w, color, z=0.0):
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1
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

def tdims(sc, ob):
    dg = sc.view_layers[0].depsgraph
    dg.update()
    return ob.evaluated_get(dg).dimensions.copy()

def fit_size(sc, body, font, width):
    """Font size at which `body` sets `width` mm wide."""
    ob = text(sc, body, font, 10, 0, 0)
    d = tdims(sc, ob)
    bpy.data.objects.remove(ob)
    return 10 * width / d.x

def wrapped_lines(sc, body, font, size, width, sx=1.0):
    ob = text(sc, body, font, size, 0, 0, sx=sx)
    d = tdims(sc, ob)
    bpy.data.objects.remove(ob)
    return max(1, math.ceil(d.x * 0.97 / width))

def _load_px(path):
    img = bpy.data.images.load(path)
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    os.remove(path)
    return a.reshape(h, w, 4)

def render_art(sc, fname, shadow=None):
    """Render the art scene to textures/fname.  Sky scenes: transparent render alpha-composited over the numpy sky;
    `shadow` = list of art objects that cast a soft drop shadow onto the sky (the big flag)."""
    path = os.path.join(TEX, fname)
    if "sky" not in sc:
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True, scene=sc.name)
        return path
    sc.render.film_transparent = True
    sc.render.image_settings.color_mode = 'RGBA'
    tmp = os.path.join(TEX, "_tmp_art.png")
    sc.render.filepath = tmp
    bpy.ops.render.render(write_still=True, scene=sc.name)
    art = _load_px(tmp)
    h, w = art.shape[:2]
    sky = np.flipud(sky_array(w, h, int(sc["sky"]), sc["W"], sc["H"], [tuple(c) for c in sc["clear"]] if "clear" in sc else ()))
    if shadow:
        keep = set(o.name for o in shadow)
        hidden = [o for o in sc.collection.objects if o.type != 'CAMERA' and o.name not in keep]
        for o in hidden:
            o.hide_render = True
        tmp2 = os.path.join(TEX, "_tmp_sh.png")
        sc.render.filepath = tmp2
        bpy.ops.render.render(write_still=True, scene=sc.name)
        for o in hidden:
            o.hide_render = False
        m = _load_px(tmp2)[..., 3]
        dx, dy = int(w * 0.022), int(w * 0.030)
        ms = np.zeros_like(m)
        ms[:-dy, dx:] = m[dy:, :-dx]
        ms = blur(ms, max(2, int(w * 0.010)))
        sky = sky * (1 - 0.42 * ms)[..., None]
    a = art[..., 3:4]
    out = np.concatenate([art[..., :3] * a + sky * (1 - a), np.ones((h, w, 1), np.float32)], axis=2)
    img = bpy.data.images.new("_comp", w, h, alpha=False)
    img.pixels.foreach_set(out.astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)
    return path

# ---------------------------------------------------------------- brand elements (real SVG logos)
LOGOS = os.path.join(ROOT, "reference", "logos")
SVG = {}

def load_svgs():
    """Import the logo SVGs once into the main scene, rename curves in creation order, keep as unlinked templates.
    flag  = Windows_Logo_(1992-2001).svg: 0-3 panes, 4-23 coloured trail squares, 24-45 black trail squares, 46 frame.
    wm95  = Windows_95_logo.svg wordmark: 0-7 'Microsoft', 8-9 '95', 10-17 'Windows' (no (R) marks: added as text).
    stack = Windows_95_stacked_logo.svg (flag above 'Microsoft / Windows 95'), for the small corner tiles."""
    files = {"flag": "Windows_Logo_(1992-2001).svg", "wm95": "Windows_95_logo.svg",
             "stack": "Windows_95_stacked_logo.svg", "mslogo": "Microsoft_logo_(1987).svg",
             "wm95full": "windows95_wordmark.svg"}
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
    assert len(SVG["flag"]) == 47 and len(SVG["wm95"]) == 18, (len(SVG["flag"]), len(SVG["wm95"]))
    SVG["flagonly"] = SVG["flag"][0:4] + [SVG["flag"][46]]
    # Real Windows 95 wordmark (reference/logos/windows95_wordmark.svg = user's windows95.svg with the flag group
    # cut out, then scripts/svg_clean.py: absolute commands, outlines snapped shut so Blender's fill doesn't break). Curves 0-7 'Microsoft', 8-9 '95', 10-17 'Windows' (glyphs overlap as in the printed logo).
    w = SVG["wm95full"]
    assert len(w) == 18, len(w)
    SVG["wm_ms"], SVG["wm_95"], SVG["wm_win"] = w[0:8], w[8:10], w[10:18]
    print("SVG stack curves", len(SVG["stack"]))

def svg_bounds(objs):
    xs, ys = [], []
    for o in objs:
        for c in o.bound_box:
            v = o.matrix_world @ Vector(c)
            xs.append(v.x); ys.append(v.y)
    return min(xs), min(ys), max(xs), max(ys)

def svg(sc, key, cx, cy, width=None, height=None, rot=0.0, color=None, z=0.05, ref=None):
    """Place an SVG template group (key or list) centred at (cx,cy); size by width or height. Returns objects."""
    objs = SVG[key] if isinstance(key, str) else key
    x0, y0, x1, y1 = svg_bounds(SVG[ref] if ref else objs)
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

BLACK = (0.03, 0.03, 0.03)
WHITE = (1, 1, 1)
GREY = (0.55, 0.55, 0.55)

def flag(sc, cx, cy, width, z=0.0, color=None, only=False):
    return svg(sc, "flagonly" if only else "flag", cx, cy, width=width, color=color, z=z + 0.01)

def ms_logo(sc, x, y, width, align='LEFT', color=None, rot=0.0, z=0.1):
    """1987 Microsoft logo (SVG). x = left/centre/right edge per align, y = bottom."""
    h = width / svg_aspect("mslogo")
    cx = x + width / 2 if align == 'LEFT' else (x - width / 2 if align == 'RIGHT' else x)
    svg(sc, "mslogo", cx, y + h / 2, width=width, color=color, rot=rot, z=z)
    return h

def tile(sc, x0, y0, x1, y1, z=0.0):
    """White corner tile with the stacked flag + 'Microsoft Windows 95' logo."""
    rect(sc, x0, y0, x1, y1, WHITE, z)
    w = (x1 - x0) * 0.80
    h = w / svg_aspect("stack")
    if h > (y1 - y0) * 0.86:
        h = (y1 - y0) * 0.86
        w = h * svg_aspect("stack")
    svg(sc, "stack", (x0 + x1) / 2, (y0 + y1) / 2, width=w, z=z + 0.02)

def cd_tile(sc, x0, y0, x1, y1, z=0.0):
    rect(sc, x0, y0, x1, y1, BLACK, z)
    cx, cy = (x0 + x1) / 2, y0 + (y1 - y0) * 0.62
    r = (x1 - x0) * 0.27
    circle(sc, cx, cy, r, (0.80, 0.82, 0.86), z + 0.01)
    circle(sc, cx, cy, r * 0.62, (0.95, 0.62, 0.18), z + 0.02)
    circle(sc, cx, cy, r * 0.40, (0.85, 0.86, 0.88), z + 0.03)
    circle(sc, cx, cy, r * 0.20, BLACK, z + 0.04)
    text(sc, "CD-ROM", F_BOOK, (x1 - x0) * 0.155, cx, y0 + (y1 - y0) * 0.12, WHITE, align='CENTER', z=z + 0.05)

def svg_place(sc, objs, ax, ay, scale, x, y, color, rot=0.0, z=0.1):
    """Copy SVG template curves so template point (ax, ay) lands on (x, y), scaled, rotated about that point."""
    M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(rot, 4, 'Z') @ Matrix.Diagonal((scale, scale, 1, 1)) \
        @ Matrix.Translation((-ax, -ay, 0))
    for i, o in enumerate(objs):
        data = o.data.copy()
        data.materials.clear()
        data.materials.append(flat_mat(color))
        n = bpy.data.objects.new("wm", data)
        n.matrix_world = Matrix.Translation((0, 0, i * 1e-5)) @ M @ o.matrix_world
        sc.collection.objects.link(n)

def _wm_ref():
    """Template frame of the real wordmark: 'Windows' ink left/right and baseline (bottom of the 'W')."""
    x0, _, x1, _ = svg_bounds(SVG["wm_win"])
    _, wy0, _, wy1 = svg_bounds(SVG["wm_win"][2:3])       # curve 12 = 'W'
    return x0, x1, wy0, wy1

def tight_windows(sc, x, base, color, width=None, cap=None, rot=0.0, z=0.1):
    """'Windows' from the real wordmark SVG. x/base = left ink edge / baseline (rotation is about that point).
    Sized by ink width or 'W' cap height. Returns (width, cap)."""
    x0, x1, wy0, wy1 = _wm_ref()
    s = (width / (x1 - x0)) if width else (cap / (wy1 - wy0))
    svg_place(sc, SVG["wm_win"], x0, wy0, s, x, base, color, rot, z)
    return (x1 - x0) * s, (wy1 - wy0) * s

def lockup(sc, x, base_ms, base_win, w_ms, w_win, w_95, x_win, x_95, c_ms=WHITE, c_win=BLACK, c_95=WHITE, z=0.0):
    """Box-front style 'Microsoft / Windows 95' set in ITC Franklin Gothic (Book / Heavy / Book), fitted to the
    widths measured on the scans."""
    t = text(sc, "Microsoft", F_BOOK, 10, x, base_ms, c_ms, z=z + 0.1, width=w_ms)
    s_ms = t.data.size
    text(sc, "®", F_BOOK, s_ms * 0.22, x + w_ms + s_ms * 0.02, base_ms + s_ms * 0.52, c_ms, z=z + 0.1)
    t = text(sc, "Windows", F_HEAVY, 10, x_win, base_win, c_win, z=z + 0.1, width=w_win)
    s_w = t.data.size
    text(sc, "®", F_BOOK, s_w * 0.13, x_win + w_win + s_w * 0.005, base_win + s_w * 0.60, c_win, z=z + 0.1)
    text(sc, "95", F_BOOK, 10, x_95, base_win, c_95, z=z + 0.1, height=s_w * 0.72)   # box '95' cap = 'W' cap

# Box-front wordmark measured off package/boxcover-front.jpg (numpy bbox of black / white pixels), mm on the 198 mm
# face, relative to the left of "Microsoft" and the "Windows" baseline: Microsoft x 0..75.8, baseline +22.9;
# Windows x 11.5..142.5; "95" x 148..182.4, 20.1 tall; "for users of Windows" x 89..157, baseline -18.7.
def lockup_box(sc, x, base, k=1.0, c_ms=WHITE, c_win=BLACK, c_95=WHITE, sub=None, c_sub=WHITE, z=0.0):
    """Whole 'Microsoft / Windows 95' from the real wordmark SVG (its layout matches the box scan to ~0.3 mm).
    x = left of 'Microsoft', base = 'Windows' baseline; k = 1 is the 198 mm box face ('Windows' ink 135.6 mm)."""
    x0, x1, wy0, _ = _wm_ref()
    s = 135.6 * k / (x1 - x0)
    mx0 = svg_bounds(SVG["wm_ms"])[0]
    for grp, col in (("wm_ms", c_ms), ("wm_win", c_win), ("wm_95", c_95)):
        svg_place(sc, SVG[grp], mx0, wy0, s, x, base, col, z=z + 0.1)
    mxr = svg_bounds(SVG["wm_ms"])[2]
    wxr = svg_bounds(SVG["wm_win"])[2]
    text(sc, "\u00ae", F_BOOK, 2.3 * k, x + (mxr - mx0) * s + 0.6 * k, base + 31.6 * k, c_ms, z=z + 0.1)
    text(sc, "\u00ae", F_BOOK, 2.3 * k, x + (wxr - mx0) * s + 0.5 * k, base + 19.6 * k, c_win, z=z + 0.1)
    if sub:
        sz = fit_size(sc, "for users of Windows", F_BOOK, 68.0 * k)
        text(sc, sub, F_BOOK, sz, x + 89.0 * k, base - 18.7 * k, c_sub, z=z + 0.1)
    return 182.4 * k

def barcode(sc, x0, y0, w, h, digits="0 93007 00095 4", z=0.0, label=True, fine=1.0, dsize=None):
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
        text(sc, digits, F_BOOK, dsize or h * 0.16, x0 + w / 2, y0 - h * 0.15, BLACK, align='CENTER', z=z + 0.02,
             width=None if dsize else w)

def starburst(sc, cx, cy, ro, ri, n, color, z=0.0, seed=5):
    rng = random.Random(seed)
    pts = []
    for i in range(2 * n):
        r = (ro * rng.uniform(0.95, 1.04)) if i % 2 == 0 else ri
        a = math.pi / 2 + math.pi * i / n
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    poly(sc, pts, color, z)

def bullet_mark(sc, x, baseline, size, color=BLACK, z=0.1):
    circle(sc, x + size * 0.14, baseline + size * 0.30, size * 0.14, color, z, n=12)

def bullets(sc, x, y, w, items, font=F_BOOK, size=3.0, line=1.15, color=BLACK, gap=0.5):
    for it in items:
        bullet_mark(sc, x, y - size * 0.80, size, color)
        para(sc, it, font, size, x + size * 0.6, y, w - size * 0.6, color, line=line)
        y -= wrapped_lines(sc, it, font, size, w - size * 0.6) * size * line * 1.02 + gap
    return y

# ---------------------------------------------------------------- Windows 95 screen capture (vector, 640x480 px)
GRY = (0.753, 0.753, 0.753)
DRK = (0.502, 0.502, 0.502)
NAVY = (0.0, 0.0, 0.502)
TEAL = (0.0, 0.502, 0.502)
YEL = (1.0, 1.0, 0.0)
FOLDER = (0.98, 0.85, 0.35)

class Shot:
    """Pixel-space drawing (origin top-left, y down) mapped onto a mm rectangle of the art scene."""
    def __init__(self, sc, x0, y_top, w_mm, w_px, h_px, z):
        self.sc, self.x0, self.yt, self.p, self.z = sc, x0, y_top, w_mm / w_px, z
        self.n = 0
    def _z(self):
        self.n += 1
        return self.z + self.n * 2e-5
    def X(self, x): return self.x0 + x * self.p
    def Y(self, y): return self.yt - y * self.p
    def R(self, a, b, c, d, col):
        rect(self.sc, self.X(a), self.Y(d), self.X(c), self.Y(b), col, self._z())
    def P(self, pts, col):
        poly(self.sc, [(self.X(x), self.Y(y)) for x, y in pts], col, self._z())
    def C(self, x, y, r, col):
        circle(self.sc, self.X(x), self.Y(y), r * self.p, col, self._z(), n=20)
    def T(self, s, x, y, size, col=(0, 0, 0), font=None, align='LEFT', rot=0.0):
        text(self.sc, s, font or F_BOOK, size * self.p, self.X(x), self.Y(y), col, align=align,
             z=self._z() + 1e-5, rot=rot)
    def raised(self, a, b, c, d, face=GRY):
        self.R(a, b, c, d, BLACK); self.R(a, b, c - 1, d - 1, WHITE)
        self.R(a + 1, b + 1, c - 1, d - 1, DRK); self.R(a + 1, b + 1, c - 2, d - 2, face)
    def sunken(self, a, b, c, d, face=WHITE):
        self.R(a, b, c, d, WHITE); self.R(a, b, c - 1, d - 1, DRK)
        self.R(a + 1, b + 1, c - 1, d - 1, GRY); self.R(a + 1, b + 1, c - 2, d - 2, BLACK)
        self.R(a + 2, b + 2, c - 2, d - 2, face)
    def window(self, a, b, c, d, title, menus=None, icon=None):
        self.R(a, b, c, d, BLACK); self.R(a, b, c - 1, d - 1, GRY)
        self.R(a + 1, b + 1, c - 1, d - 1, DRK); self.R(a + 1, b + 1, c - 2, d - 2, WHITE)
        self.R(a + 2, b + 2, c - 2, d - 2, GRY)
        tb0, tb1 = b + 3, b + 21
        self.R(a + 3, tb0, c - 3, tb1, NAVY)
        if icon:
            self.icon(icon, a + 5, tb0 + 1, 16)
        self.T(title, a + 24, tb1 - 5, 12, WHITE, F_DEMI)
        for i, g in enumerate(("x", "max", "min")):
            bx = c - 5 - 16 - i * 18 - (2 if i else 0)
            self.raised(bx, tb0 + 2, bx + 16, tb0 + 16)
            cx, cy = bx + 7.5, tb0 + 9
            if g == "x":
                self.P([(cx - 4, cy - 4), (cx - 2.5, cy - 4), (cx + 4, cy + 3), (cx + 2.5, cy + 3)], BLACK)
                self.P([(cx + 4, cy - 4), (cx + 2.5, cy - 4), (cx - 4, cy + 3), (cx - 2.5, cy + 3)], BLACK)
            elif g == "max":
                self.R(cx - 4.5, cy - 4.5, cx + 4.5, cy + 3.5, BLACK); self.R(cx - 3.5, cy - 2.5, cx + 3.5, cy + 2.5, GRY)
            else:
                self.R(cx - 4, cy + 1.5, cx + 2, cy + 3.5, BLACK)
        y = tb1 + 1
        if menus:
            mx = a + 10
            for m in menus:
                self.T(m, mx, y + 14, 12, BLACK)
                mx += len(m) * 6.5 + 14
            y += 20
        return a + 3, y, c - 3, d - 3

    def icon(self, kind, x, y, s=32):
        k = s / 32.0
        R = lambda a, b, c, d, col: self.R(x + a * k, y + b * k, x + c * k, y + d * k, col)
        if kind == "computer":
            R(4, 2, 28, 20, BLACK); R(5, 3, 27, 19, (0.85, 0.83, 0.75)); R(7, 5, 25, 17, TEAL)
            R(2, 21, 30, 29, BLACK); R(3, 22, 29, 28, (0.85, 0.83, 0.75)); R(19, 24, 26, 25, DRK)
        elif kind == "network":
            for ox, oy in ((0, 0), (12, 8)):
                R(2 + ox, 2 + oy, 18 + ox, 14 + oy, BLACK); R(3 + ox, 3 + oy, 17 + ox, 13 + oy, (0.85, 0.83, 0.75)); R(5 + ox, 5 + oy, 15 + ox, 11 + oy, TEAL)
            R(8, 26, 30, 28, BLACK); R(9, 14, 11, 27, BLACK)
        elif kind == "inbox":
            R(3, 12, 29, 28, BLACK); R(4, 13, 28, 27, (0.80, 0.80, 0.85)); R(7, 6, 24, 18, WHITE); R(7, 6, 24, 7, DRK)
            R(4, 19, 28, 20, DRK); R(10, 9, 21, 10, (0.2, 0.2, 0.9))
        elif kind == "recycle":
            R(8, 4, 24, 7, BLACK); R(9, 7, 23, 29, BLACK); R(10, 8, 22, 28, (0.75, 0.80, 0.78))
            for xx in (12, 15.5, 19): R(xx, 10, xx + 1.5, 26, (0.4, 0.5, 0.45))
        elif kind == "msn":
            self.C(x + 16 * k, y + 15 * k, 12 * k, (0.15, 0.35, 0.85)); self.C(x + 13 * k, y + 12 * k, 5 * k, (0.35, 0.75, 0.95))
            R(4, 25, 28, 28, (0.9, 0.75, 0.1))
        elif kind == "floppy":
            R(6, 6, 26, 26, BLACK); R(7, 7, 25, 25, (0.25, 0.25, 0.30)); R(11, 7, 21, 13, (0.8, 0.8, 0.82)); R(10, 17, 22, 25, WHITE)
        elif kind == "drive":
            R(3, 12, 29, 24, BLACK); R(4, 13, 28, 23, GRY); R(6, 19, 12, 21, (0, 0.8, 0)); R(4, 22, 28, 23, DRK)
        elif kind == "cdrom":
            R(3, 14, 29, 26, BLACK); R(4, 15, 28, 25, GRY)
            self.C(x + 16 * k, y + 10 * k, 8 * k, (0.75, 0.8, 0.85)); self.C(x + 16 * k, y + 10 * k, 2 * k, BLACK)
        elif kind == "folder":
            self.P([(x + 2 * k, y + 8 * k), (x + 12 * k, y + 8 * k), (x + 14 * k, y + 6 * k), (x + 26 * k, y + 6 * k), (x + 26 * k, y + 26 * k), (x + 2 * k, y + 26 * k)], BLACK)
            R(3, 10, 25, 25, FOLDER)
        elif kind == "control":
            R(4, 4, 28, 28, BLACK); R(5, 5, 27, 27, GRY); R(8, 8, 15, 15, (0.9, 0.2, 0.2)); R(17, 8, 24, 15, (0.2, 0.7, 0.2))
            R(8, 17, 15, 24, (0.2, 0.3, 0.9)); R(17, 17, 24, 24, YEL)
        elif kind == "printer":
            R(9, 3, 23, 14, BLACK); R(10, 4, 22, 14, WHITE); R(3, 13, 29, 27, BLACK); R(4, 14, 28, 26, GRY); R(23, 17, 26, 19, (0, 0.8, 0))
        elif kind == "dialup":
            R(4, 16, 28, 28, BLACK); R(5, 17, 27, 27, (0.85, 0.83, 0.75)); R(9, 6, 23, 16, BLACK); R(10, 7, 22, 15, TEAL)
        elif kind == "docs":
            R(8, 3, 26, 28, BLACK); R(9, 4, 25, 27, WHITE)
            for i in range(5): R(11, 8 + i * 3.5, 23, 9 + i * 3.5, (0.3, 0.3, 0.8))
        elif kind == "settings":
            R(4, 4, 28, 28, BLACK); R(5, 5, 27, 27, GRY); R(9, 12, 23, 20, DRK); R(12, 9, 20, 23, DRK)
        elif kind == "find":
            self.C(x + 13 * k, y + 13 * k, 8 * k, BLACK); self.C(x + 13 * k, y + 13 * k, 6 * k, (0.75, 0.9, 1.0))
            self.P([(x + 18 * k, y + 20 * k), (x + 21 * k, y + 17 * k), (x + 29 * k, y + 26 * k), (x + 26 * k, y + 29 * k)], BLACK)
        elif kind == "help":
            R(6, 4, 26, 28, BLACK); R(7, 5, 25, 27, (0.2, 0.3, 0.8)); self.T("?", x + 16 * k, y + 23 * k, 16 * k, WHITE, F_DEMI, 'CENTER')
        elif kind == "run":
            R(4, 8, 28, 26, BLACK); R(5, 9, 27, 25, GRY); R(6, 10, 26, 13, NAVY); R(9, 17, 22, 20, WHITE)
        elif kind == "shutdown":
            R(4, 4, 28, 26, BLACK); R(5, 5, 27, 25, (0.85, 0.83, 0.75)); R(7, 7, 25, 21, (0.05, 0.05, 0.25)); R(10, 26, 22, 29, BLACK)
        elif kind == "dos":
            R(4, 6, 28, 26, BLACK); R(5, 7, 27, 25, (0, 0, 0)); R(5, 7, 27, 10, NAVY); self.T("C:\\", x + 7 * k, y + 21 * k, 9 * k, (0.8, 0.8, 0.8))
        elif kind == "explorer":
            self.icon("folder", x, y, s); R(16, 14, 30, 22, BLACK); R(17, 15, 29, 21, (0.85, 0.83, 0.75))
        elif kind == "exchange":
            self.icon("inbox", x, y, s)

    def flagicon(self, x, y, s):
        svg(self.sc, "flagonly", self.X(x + s / 2), self.Y(y + s / 2), width=s * self.p, z=self._z())
        self.n += 10

def shot_desktop(sc, x0, y_top, w_mm, z=0.0):
    """Windows 95 desktop: icons, My Computer window, Start menu open with Programs submenu, taskbar."""
    WP, HP = 640, 480
    s = Shot(sc, x0, y_top, w_mm, WP, HP, z)
    s.R(0, 0, WP, HP, TEAL)
    for i, (k, lab) in enumerate((("computer", ["My Computer"]), ("network", ["Network", "Neighborhood"]),
                                  ("inbox", ["Inbox"]), ("recycle", ["Recycle Bin"]),
                                  ("msn", ["The Microsoft", "Network"]))):
        iy = 8 + i * 72
        s.icon(k, 22, iy)
        for j, l in enumerate(lab):
            s.T(l, 38, iy + 46 + j * 13, 11, WHITE, align='CENTER')
    # My Computer window
    ca, cb, cc, cd = s.window(150, 30, 520, 290, "My Computer", ["File", "Edit", "View", "Help"], icon="computer")
    s.sunken(ca, cb, cc, cd - 22)
    items = (("floppy", "3½ Floppy (A:)"), ("drive", "(C:)"), ("cdrom", "Win95 (D:)"),
             ("control", "Control Panel"), ("printer", "Printers"), ("dialup", "Dial-Up Networking"))
    for i, (k, lab) in enumerate(items):
        r, c = divmod(i, 4)
        cx = ca + 50 + c * 88
        iy = cb + 12 + r * 76
        s.icon(k, cx - 16, iy)
        if i == 0:
            s.R(cx - 40, iy + 36, cx + 40, iy + 51, NAVY)
        s.T(lab, cx, iy + 47, 11, WHITE if i == 0 else BLACK, align='CENTER')
    s.sunken(ca, cd - 20, cc, cd, face=GRY)
    s.T("6 object(s)", ca + 6, cd - 6, 11, BLACK)
    # taskbar
    s.R(0, 452, WP, HP, GRY); s.R(0, 453, WP, 454, WHITE)
    s.raised(2, 456, 56, 477)
    s.R(3, 457, 55, 476, GRY)
    s.R(2, 456, 56, 457, BLACK); s.R(2, 456, 3, 477, BLACK); s.R(3, 457, 55, 458, DRK)   # pressed look (menu open)
    s.flagicon(6, 459, 16)
    s.T("Start", 25, 472, 12, BLACK, F_DEMI)
    s.R(60, 456, 200, 477, WHITE); s.R(61, 457, 199, 476, GRY)
    s.icon("computer", 64, 459, 16)
    s.T("My Computer", 84, 472, 11, BLACK)
    s.sunken(566, 456, 638, 477, face=GRY)
    s.T("8:15 AM", 602, 471, 11, BLACK, align='CENTER')
    # Start menu
    a, b, c, d = 2, 190, 168, 454
    s.raised(a, b, c, d)
    s.R(a + 3, b + 3, a + 24, d - 3, DRK)
    s.T("Windows", a + 20, d - 8, 18, (0.86, 0.86, 0.86), F_HEAVY, rot=math.pi / 2)
    s.T("95", a + 20, d - 8 - 82, 18, WHITE, F_BOOK, rot=math.pi / 2)
    rows = (("folder", "Programs", True), ("docs", "Documents", True), ("settings", "Settings", True),
            ("find", "Find", True), ("help", "Help", False), ("run", "Run...", False), (None, None, False),
            ("shutdown", "Shut Down...", False))
    yy = b + 4
    for i, (k, lab, sub) in enumerate(rows):
        if k is None:
            s.R(a + 28, yy + 3, c - 4, yy + 4, DRK); s.R(a + 28, yy + 4, c - 4, yy + 5, WHITE)
            yy += 8
            continue
        hi = i == 0
        if hi:
            s.R(a + 26, yy, c - 3, yy + 32, NAVY)
        s.icon(k, a + 30, yy, 32)
        s.T(lab, a + 68, yy + 21, 12, WHITE if hi else BLACK)
        if sub:
            s.P([(c - 12, yy + 12), (c - 12, yy + 20), (c - 8, yy + 16)], WHITE if hi else BLACK)
        yy += 32
    # Programs submenu
    pa, pb = c - 2, b + 4
    subs = (("folder", "Accessories", True), ("folder", "StartUp", True), ("exchange", "Microsoft Exchange", False),
            ("dos", "MS-DOS Prompt", False), ("msn", "The Microsoft Network", False), ("explorer", "Windows Explorer", False))
    pc, pd = pa + 186, pb + 6 + 22 * len(subs)
    s.raised(pa, pb, pc, pd)
    for i, (k, lab, sub) in enumerate(subs):
        ry = pb + 3 + i * 22
        if i == 5:
            s.R(pa + 3, ry, pc - 3, ry + 22, NAVY)
        s.icon(k, pa + 6, ry + 3, 16)
        s.T(lab, pa + 28, ry + 15, 11, WHITE if i == 5 else BLACK)
        if sub:
            s.P([(pc - 12, ry + 7), (pc - 12, ry + 15), (pc - 8, ry + 11)], BLACK)

def start_button(sc, x0, y0, x1, y1, z=0.0):
    """The big Start button on the back headline (raised 3D bevel)."""
    rect(sc, x0, y0, x1, y1, BLACK, z)
    rect(sc, x0, y0 + 0.5, x1 - 0.5, y1, WHITE, z + 0.001)
    rect(sc, x0 + 0.5, y0 + 0.5, x1 - 0.5, y1 - 0.5, DRK, z + 0.002)
    rect(sc, x0 + 0.5, y0 + 1.0, x1 - 1.0, y1 - 0.5, (0.93, 0.93, 0.93), z + 0.003)
    rect(sc, x0 + 1.0, y0 + 1.0, x1 - 1.0, y1 - 1.0, GRY, z + 0.004)
    h = y1 - y0
    flag(sc, x0 + h * 0.62, (y0 + y1) / 2, h * 0.62, z=z + 0.01, only=True)
    text(sc, "Start", F_DEMI, h * 0.62, x0 + h * 1.08, y0 + h * 0.27, BLACK, z=z + 0.05, width=(x1 - x0) - h * 1.35)

# ---------------------------------------------------------------- artwork pages
# Layouts measured from the reference scans (mm on the real face, origin = face centre).
def art_box_front():
    """ref: package/boxcover-front.jpg (1996 US CD Upgrade) + de_full_floppy_1997/Vorne.jpg (full-version line)."""
    W, H = BW, BH
    sc = art_scene("BoxFront", W, H, 1536, sky=11)
    tile(sc, -W / 2 - 1, 95.9, -82.4, H / 2 + 1)
    cd_tile(sc, -W / 2 - 1, 77.7, -82.4, 95.9)
    rect(sc, -82.4, 106.5, 43.2, H / 2 + 1, BLACK)             # black band (IE line removed -> shorter band)
    text(sc, "COMPATIBLE WITH PROGRAMS FOR WINDOWS® AND MS-DOS®", F_DEMI_C, 3.6, -78.0, 111.2, WHITE, width=76)
    ms_logo(sc, 94.2, 109.3, 43, align='RIGHT')
    fl = flag(sc, -1.0, 1.0, 168)
    lockup_box(sc, -91.7, -94.6, 1.0, sub="for PCs without Windows")
    sc["clear"] = [(-96, -75, -12, -55), (50, -98, 96, -70), (-8, -117, 84, -103)]
    return render_art(sc, "box_front.png", shadow=fl)

BACK_INTRO = ["Unlock the potential of your computer with the",
              "Microsoft Windows 95 operating system. It’s faster,",
              "easier, and more fun than ever, with everything you need",
              "built right in, from Plug and Play to The Microsoft Network."]
BACK_HEADS = [("Easier to use than ever.", ["The Start button and taskbar make it simple to find, start, and switch between programs.",
                                           "Long filenames, up to 255 characters, let you name files the way you think."]),
              ("Utilize today's hottest applications.", ["\u201cDesigned for Windows 95\u201d applications give you an easy, exciting, and productive desktop."]),
              ("Experience the ultimate game platform.", ["With AutoPlay, gaming is as easy as placing a CD in the drive and starting to play."]),
              ("Built-in networking and communications.", ["Dial-Up Networking and built-in TCP/IP connect you to the office and the Internet."])]
SYSREQ = ["Personal computer with a 386DX or higher processor",
          "4 MB of memory (8 MB or more recommended)",
          "Approximately 55 MB of available hard-disk space (actual requirements will vary based on features you choose to install)",
          "CD-ROM drive",
          "3.5\" high-density disk drive (for the Setup Boot Disk)",
          "VGA or higher-resolution graphics card",
          "Microsoft Mouse or compatible pointing device"]
OPTS = ["Modem/fax modem", "Audio board with speakers or headphones required for sound"]
NOTES = ["System requirements for Windows 95-based programs may exceed system requirements described above for Windows 95.",
         "To get the full benefits of preemptive multitasking, you must exclusively use 32-bit, Windows-based programs such as those products bearing the Designed for Windows 95 logo."]

def art_box_back():
    """ref: package/boxcover-back.jpg (1996, Part No. 94260) for layout; copy rewritten for a 1995 full version."""
    W, H = BW, BH
    sc = art_scene("BoxBack", W, H, 1536)
    rect(sc, 60.3, -H / 2, 60.6, H / 2, (0.6, 0.6, 0.6))
    # headline + Start button + serif intro
    text(sc, "To get the computer you’ve always wanted, click here.", F_DEMI_C, 5.0, -92.3, 107.1, BLACK, width=104.6)
    start_button(sc, -91.5, 93.7, -56.1, 105.0)
    text(sc, "TM", F_BOOK, 1.4, -55.4, 103.6, BLACK)
    for i, ln in enumerate(BACK_INTRO):
        x = -52.0 if i < 3 else -92.3
        text(sc, ln, F_GAR, 5.6, x, 101.5 - i * 5.9, BLACK, sx=0.96)
    # left column: feature call-outs
    lx, lw = -92.0, 33.5
    text(sc, "Plug and Play", F_BOOK, 3.2, lx + 2, 68.0, BLACK)
    plug_icon(sc, lx + 13, 58.5)
    para(sc, "Plug and Play technology automatically installs compatible CD-ROM drives, sound cards, and more.",
         F_BOOK, 2.75, lx, 49.5, lw, BLACK, line=1.08)
    inbox_icon(sc, lx + 12, 30.0)
    rect(sc, lx + 4, 19.0, lx + 21, 23.2, BLACK)
    text(sc, "Inbox", F_BOOK, 3.0, lx + 12.5, 20.0, WHITE, align='CENTER')
    para(sc, "Microsoft Exchange is a universal inbox for e-mail, faxes, and The Microsoft Network.",
         F_BOOK, 2.75, lx, 17.0, lw, BLACK, line=1.08)
    t = text(sc, "ms", F_BOOK, 11.5, lx, -6.5, BLACK)
    d = tdims(sc, t)
    text(sc, "n", F_HEAVY, 11.5, lx + d.x + 0.4, -6.5, (0.85, 0.15, 0.10))
    para(sc, "The Microsoft Network. Built-in access to the online world, including the Internet.",
         F_BOOK, 2.75, lx, -9.0, lw, BLACK, line=1.08)
    # performance features box
    py0, py1 = -54.0, -23.5
    frame(sc, lx, py0, lx + lw, py1, 0.3, BLACK)
    rect(sc, lx, py1 - 4.2, lx + lw, py1, BLACK)
    text(sc, "Performance Features", F_DEMI_C, 2.7, lx + lw / 2, py1 - 3.2, WHITE, align='CENTER')
    feats = ["32-bit, preemptive multitasking", "Faster printing and disk/file access", "Dial-Up Networking",
             "Windows Explorer file management"]
    for i, f in enumerate(feats):
        yy = py1 - 4.2 - (i + 1) * 6.55
        text(sc, f, F_BOOK, 2.4, lx + 1.5, yy + 2.1, BLACK)
        if i < 3:
            rect(sc, lx, yy - 0.15, lx + lw, yy + 0.15, BLACK)
    # screenshot in a monitor bezel
    rrect(sc, -55.5, -11.5, 56.0, 77.0, 4.0, (0.08, 0.08, 0.09), z=-0.01)
    rrect(sc, -54.5, -10.5, 55.0, 76.0, 3.4, (0.20, 0.20, 0.22), z=-0.005)
    shot_desktop(sc, -50.7, 72.8, 102.0, z=0.0)
    para(sc, "The new Start button and taskbar put everything at your fingertips. Just click Start to open programs, "
             "find documents, and get Help.", F_BOOK, 2.85, -54.5, -14.5, 109, BLACK, line=1.1)
    # benefit heads + bullets
    yy = -25.5
    for head, items in BACK_HEADS:
        text(sc, head, F_DEMI, 3.0, -54.5, yy - 2.4, BLACK)
        yy -= 3.6
        yy = bullets(sc, -54.5, yy, 110, items, F_BOOK, 2.85, gap=0.3) - 1.2
    # package contents (replaces the 1996 IE Starter Kit block)
    bx0, by1 = -10.0, -70.0
    text(sc, "This package contains:", F_DEMI, 3.0, bx0, by1 - 2.4, BLACK)
    bullets(sc, bx0, by1 - 4.0, 66, ["Microsoft Windows 95 on CD-ROM", "CD-ROM Setup Boot Disk (3.5\")",
                                     "Introducing Microsoft Windows 95", "Registration card"], F_BOOK, 2.85, gap=0.2)
    cdx, cdy = -34.0, -83.0
    circle(sc, cdx, cdy, 11.5, (0.78, 0.79, 0.82), 0.0, n=64)
    circle(sc, cdx, cdy, 10.8, (0.70, 0.58, 0.30), 0.01, n=64)
    circle(sc, cdx, cdy, 3.6, (0.86, 0.87, 0.89), 0.02, n=32)
    circle(sc, cdx, cdy, 1.2, WHITE, 0.03, n=24)
    text(sc, "Windows 95", F_HEAVY, 2.0, cdx, cdy - 7.0, BLACK, align='CENTER', z=0.05)
    text(sc, "0895 Part No. 66090", F_BOOK, 2.6, -92.3, -H / 2 + 11.0, BLACK)
    # right column
    x, cw, fs = 62.6, 34.5, 2.5
    para(sc, "You must accept the enclosed License Agreement before you can use this product. If you do not accept "
             "the terms of the License Agreement, you should promptly return the product for a refund.",
         F_DEMI, 2.55, x, 117.5, cw, BLACK, line=1.02)
    yy = 117.5 - wrapped_lines(sc, "You must accept the enclosed License Agreement before you can use this product. If you do not accept the terms of the License Agreement, you should promptly return the product for a refund.", F_DEMI, 2.55, cw) * 2.55 * 1.04 - 3.0
    def head(s, yy):
        para(sc, s, F_DEMI, 2.35, x, yy, cw, BLACK, line=1.02)
        return yy - wrapped_lines(sc, s, F_DEMI, 2.35, cw) * 2.35 * 1.05 - 0.6
    yy = head("To use Microsoft Windows 95, you need:", yy)
    yy = bullets(sc, x, yy, cw, SYSREQ, F_BOOK, fs, line=1.1, gap=0.45) - 2.4
    yy = head("Optional:", yy)
    yy = bullets(sc, x, yy, cw, OPTS, F_BOOK, fs, line=1.1, gap=0.45) - 2.4
    yy = head("Note:", yy)
    yy = bullets(sc, x, yy, cw, NOTES, F_BOOK, fs, line=1.1, gap=0.45) - 3.0
    para(sc, "© 1995 Microsoft Corporation. All rights reserved.\nMicrosoft, MS-DOS, Windows, and the Windows logo are "
             "registered trademarks and MSN is a trademark of Microsoft Corporation.\n\nVisit Microsoft on the World Wide "
             "Web at http://www.microsoft.com/", F_BOOK, 2.1, x, yy, cw, BLACK, line=1.1)
    starburst(sc, 79.5, -82.0, 13.5, 11.6, 22, (0.96, 0.52, 0.12), seed=3)
    circle(sc, 79.5, -82.0, 9.8, (0.99, 0.62, 0.22), 0.01)
    for i, (s_, f_, sz) in enumerate((("MONEY-BACK", F_DEMI_C, 2.2), ("Microsoft", F_DEMI_I, 2.5), ("30-DAY", F_DEMI_C, 2.6), ("GUARANTEE", F_DEMI_C, 2.2))):
        text(sc, s_, f_, sz, 79.5, -76.8 - i * 3.4, WHITE, align='CENTER', z=0.05)
    text(sc, "Good in the U.S. and Canada only.", F_BOOK, 1.9, 79.5, -99.0, BLACK, align='CENTER')
    ms_logo(sc, 79.5, -H / 2 + 8.0, 30, align='CENTER')
    return render_art(sc, "box_back.png")

def plug_icon(sc, cx, cy):
    """Plug and Play logo-ish: blue plug and socket halves."""
    B = (0.12, 0.35, 0.80)
    rrect(sc, cx - 7.5, cy - 3.0, cx - 1.0, cy + 3.0, 1.2, B)
    rect(sc, cx - 1.0, cy + 1.0, cx + 2.0, cy + 1.9, B); rect(sc, cx - 1.0, cy - 1.9, cx + 2.0, cy - 1.0, B)
    rrect(sc, cx + 3.0, cy - 3.0, cx + 9.5, cy + 3.0, 1.2, B)
    rect(sc, cx - 11.5, cy - 0.6, cx - 7.5, cy + 0.6, B); rect(sc, cx + 9.5, cy - 0.6, cx + 13.5, cy + 0.6, B)
    seg(sc, cx - 11.5, cy, cx - 13.5, cy - 4.0, 1.2, B)
    seg(sc, cx + 13.5, cy, cx + 15.0, cy + 4.0, 1.2, B)

def inbox_icon(sc, cx, cy):
    rect(sc, cx - 7, cy - 5, cx + 7, cy + 2, (0.35, 0.40, 0.55))
    rect(sc, cx - 6, cy - 4, cx + 6, cy + 1, (0.75, 0.78, 0.86), 0.01)
    rect(sc, cx - 4.5, cy - 1, cx + 4.5, cy + 6.5, WHITE, 0.02)
    frame(sc, cx - 4.5, cy - 1, cx + 4.5, cy + 6.5, 0.25, (0.3, 0.3, 0.3), 0.03)
    for k in range(3):
        rect(sc, cx - 3.2, cy + 1 + k * 1.6, cx + 3.2, cy + 1.5 + k * 1.6, (0.2, 0.3, 0.8), 0.04)
    rect(sc, cx - 7, cy - 6, cx + 7, cy - 5, (0.10, 0.12, 0.2), 0.05)

def spine_common(sc, W, H, ms_base, rule_y, win_top, win_len, x_base, len95):
    """'Microsoft(R)' + rule + vertical 'Windows 95' (letter tops toward +x, reading top->bottom)."""
    text(sc, "Microsoft", F_BOOK, 10, -16.4, ms_base, BLACK, width=31.5)
    text(sc, "®", F_BOOK, 1.6, 15.6, ms_base + 3.4, BLACK)
    rect(sc, -19.0, rule_y - 0.17, 19.6, rule_y + 0.17, BLACK)
    _, cap = tight_windows(sc, x_base, win_top, BLACK, width=win_len, rot=-math.pi / 2)
    s = cap / 0.72
    text(sc, "95", F_BOOK, 10, x_base, win_top - win_len - s * 0.06, WHITE, rot=-math.pi / 2, width=len95)

def art_box_left():
    """Left side panel (-X). ref: package/boxcover-left.jpg ('Upgrade' removed)."""
    W, H = BD, BH
    sc = art_scene("BoxLeft", W, H, 384, sky=12)
    tile(sc, -W / 2 - 1, 96.9, -6.5, H / 2 + 1)
    cd_tile(sc, -W / 2 - 1, 76.3, -6.5, 96.9)
    spine_common(sc, W, H, 58.4, 56.6, 53.5, 76.0, -5.0, 19.0)
    text(sc, "Operating System", F_GAR_I, 3.6, 0.3, -56.0, BLACK, align='CENTER')
    rect(sc, -19.0, -59.7, 19.6, -59.4, BLACK)
    fl = flag(sc, 0.0, -86.0, 32.0)
    return render_art(sc, "box_left.png", shadow=fl)

def coa_sticker(sc, x0, y0, x1, y1):
    """Green guilloche Certificate of Authenticity sticker (drawn). ref: package/boxcover-right.jpg."""
    G1, G2, G3 = (0.83, 0.92, 0.84), (0.22, 0.55, 0.36), (0.10, 0.42, 0.25)
    rect(sc, x0, y0, x1, y1, G1, 0.0)
    rng = random.Random(7)
    n = 60
    for k in range(34):
        yy = y0 + (y1 - y0) * (k + 0.5) / 34
        ph, am = rng.uniform(0, 6.28), 0.55
        top = [(x0 + (x1 - x0) * i / n, yy + am * math.sin(i / n * 18.0 + ph) + 0.09) for i in range(n + 1)]
        bot = [(x, yy2 - 0.18) for x, yy2 in top[::-1]]
        poly(sc, top + bot, (0.62, 0.80, 0.66), 0.01)
    frame(sc, x0, y0, x1, y1, 0.7, G2, 0.02)
    frame(sc, x0 + 1.2, y0 + 1.2, x1 - 1.2, y1 - 1.2, 0.2, G2, 0.02)
    cx = (x0 + x1) / 2
    rect(sc, x0 + 2.2, y1 - 13.5, x1 - 2.2, y1 - 2.2, G1, 0.03)
    text(sc, "Certificate of", F_GAR_I, 3.5, cx, y1 - 7.0, G3, align='CENTER', z=0.05)
    text(sc, "Authenticity", F_GAR_I, 3.5, cx, y1 - 11.5, G3, align='CENTER', z=0.05)
    rect(sc, x0 + 2.2, y1 - 20.0, x1 - 2.2, y1 - 14.5, G2, 0.03)
    ms_logo(sc, cx, y1 - 18.9, 19, align='CENTER', color=WHITE, z=0.06)
    for i in range(7):
        bx = x0 + 3.5 + i * (x1 - x0 - 7) / 7
        rect(sc, bx, y1 - 23.6, bx + 2.2, y1 - 21.4, (0.95, 0.85, 0.75), 0.03)
    hx, hy = cx, (y0 + y1) / 2 - 3.0
    for k in range(16):
        t = k / 15
        ellipse(sc, hx, hy, 11.0 * (1 - 0.9 * t), 7.5 * (1 - 0.9 * t),
                (0.80, 0.25, 0.28) if k % 2 == 0 else (0.42, 0.72, 0.50), 0.03 + k * 0.001)
    rect(sc, x0 + 2.2, y0 + 2.2, x1 - 2.2, y0 + 12.0, G2, 0.03)
    rrect(sc, x0 + 4.5, y0 + 3.8, x1 - 4.5, y0 + 10.4, 1.5, (0.65, 0.85, 0.70), 0.04)
    ms_logo(sc, cx, y0 + 5.6, 15, align='CENTER', color=G3, z=0.06)

def art_box_right():
    """Right side panel (+X): wordmark + COA panel. ref: package/boxcover-right.jpg."""
    W, H = BD, BH
    sc = art_scene("BoxRight", W, H, 384, sky=13)
    spine_common(sc, W, H, 54.9, 53.2, 50.3, 47.7, -0.4, 12.5)
    rect(sc, -19.0, -119.2, 19.6, -28.1, WHITE)
    coa_sticker(sc, -13.7, -91.0, 14.2, -30.8)
    para(sc, "This label indicates that the package contains genuine Microsoft product. If the label is missing, or "
             "appears to have been tampered with, please call the Microsoft Piracy Hotline at (800) RU-LEGIT or your "
             "local Microsoft sales office.", F_BOOK, 1.75, -16.6, -93.6, 33.5, BLACK, line=1.05)
    return render_art(sc, "box_right.png")

def art_box_top():
    """Top face (on the lid). ref: package/boxcover-top.jpg; 'Special upgrade offer.' and the upgrade SKU dropped."""
    W, H = BW, BD
    sc = art_scene("BoxTop", W, H, 1536, sky=14)
    x0, x1, y0, y1 = -93.5, -1.1, -21.9, 9.2
    rrect(sc, x0, y0, x1, y1, 2.2, (0.985, 0.985, 0.975), z=0.0)
    barcode(sc, x0 + 3, y1 - 6.0, 70, 4.2, digits=None, label=False, fine=0.3)
    lines = ["654-00095", "PO M1017F1        Line 61", "WO 117667         -1015", "W95 EN NA FULL CD RETAIL",
             "MADE IN THE USA             TEAM:KPLY", "FOR DISTRIBUTION IN USA/CANADA ONLY"]
    for i, ln in enumerate(lines):
        text(sc, ln, F_MED_C, 2.5, x0 + 3, y1 - 9.6 - i * 3.0, BLACK, z=0.05)
    barcode(sc, x1 - 33, y0 + 6.0, 27, 11, digits=None, label=False)
    text(sc, "0  93007  00095  4", F_BOOK, 2.0, x1 - 19.5, y0 + 2.4, BLACK, align='CENTER', z=0.05)
    text(sc, "Microsoft", F_BOOK, 10, 40.7, 12.2, (0.15, 0.15, 0.15), width=33.0)
    text(sc, "®", F_BOOK, 1.4, 74.2, 15.4, (0.15, 0.15, 0.15))
    tight_windows(sc, 44.0, 2.4, BLACK, width=37.4)
    text(sc, "95", F_BOOK, 10, 82.0, 2.4, (0.30, 0.30, 0.32), width=12.8)
    text(sc, "for PCs without Windows", F_BOOK, 2.6, 94.6, -3.8, BLACK, align='RIGHT')
    return render_art(sc, "box_top.png")

def art_book_front():
    """ref: manuals/booklet_cover_front.jpg"""
    W, H = BOOK["W"], BOOK["H"]
    sc = art_scene("BookFront", W, H, 1024, sky=21)
    tile(sc, -W / 2 - 1, 95.0, -78.7, H / 2 + 1)
    ms_logo(sc, 87.3, 101.8, 45.4, align='RIGHT')
    text(sc, "Introducing", F_BOOK, 10, -78.0, 72.2, BLACK, width=52.9)
    fl = flag(sc, -2.2, 2.0, 163.4)
    lockup_box(sc, -83.0, -102.0, 0.91)       # inside 10 mm margins (scan is trimmed at the left)
    sc["clear"] = [(-88, -84, -10, -64), (48, -105, 90, -80)]
    return render_art(sc, "book_front.png", shadow=fl)

def art_book_back():
    W, H = BOOK["W"], BOOK["H"]
    sc = art_scene("BookBack", W, H, 1024, sky=22)
    rect(sc, -86.5, -112.7, -42.4, -88.6, WHITE)
    barcode(sc, -82.5, -104.5, 36, 11, digits=None, label=False)
    text(sc, "*   5   8   4   3   0   *", F_BOOK, 2.2, -64.5, -109.0, BLACK, align='CENTER')
    rx, ry = -29.4, -100.0
    for k in range(3):
        a0 = math.radians(90 + k * 120); a1 = math.radians(90 + (k + 1) * 120)
        seg(sc, rx + 2.6 * math.cos(a0), ry + 2.6 * math.sin(a0), rx + 2.6 * math.cos(a1), ry + 2.6 * math.sin(a1), 0.55, (0.15, 0.15, 0.15))
    text(sc, "Recyclable Paper", F_GAR, 1.8, rx, ry - 5.2, (0.15, 0.15, 0.15), align='CENTER')
    ms_logo(sc, 84.7, -105.9, 36.3, align='RIGHT')
    return render_art(sc, "book_back.png")

def art_book_spine():
    W, H = BOOK["T"], BOOK["H"]
    sc = art_scene("BookSpine", W, H, 96, sky=23)
    text(sc, "Introducing Microsoft® Windows® 95", F_BOOK, 3.4, -1.7, 100.0, BLACK, rot=-math.pi / 2)
    ms_logo(sc, 0.0, -105.0, 22, align='CENTER', rot=-math.pi / 2)
    return render_art(sc, "book_spine.png")

def art_sleeve_front():
    """ref: package/cdcover1-front.jpg, cd_upgrade_1995_sleeve/ ('Upgrade' removed)."""
    W, H = SLV["W"], SLV["H"]
    sc = art_scene("SleeveFront", W, H, 1024, sky=31)
    tile(sc, -W / 2 - 1, 46.6, -48.7, H / 2 + 1)
    ms_logo(sc, 58.6, 53.3, 34.8, align='RIGHT')
    fl = flag(sc, 1.7, 8.5, 109.4)
    lockup_box(sc, -53.5, -52.5, 0.61)
    sc["clear"] = [(-57, -40, -5, -27), (32, -56, 60, -38)]
    return render_art(sc, "sleeve_front.png", shadow=fl)

def art_sleeve_back():
    """ref: package/cdcover1-back.jpg (1995 sleeve back, Part No. 66095, 050-052-908)."""
    W, H = SLV["W"], SLV["H"]
    sc = art_scene("SleeveBack", W, H, 1024)
    text(sc, "IMPORTANT:", F_DEMI_C, 3.4, -57.9, 56.2, BLACK)
    para(sc, "You must accept the enclosed License Agreement before you can use this product. If you do not accept "
             "the terms of the License Agreement, you should promptly return the product for a refund.",
         F_BOOK, 2.45, -57.9, 54.6, 114, BLACK, line=1.1)
    rect(sc, -54.2, 23.0, -7.0, 37.8, (0.90, 0.90, 0.90), z=0.0)
    rect(sc, -53.8, 23.3, -7.4, 37.4, (0.995, 0.995, 0.99), z=0.01)
    text(sc, "050-052-908", F_DEMI, 6.0, -50.6, 27.6, BLACK, width=40.0)
    rrect(sc, -20.4, 4.2, 25.2, 18.3, 2.0, (0.98, 0.66, 0.12), z=0.0)
    kc = (0.30, 0.18, 0.05)
    for r_, c_ in ((2.6, kc), (1.9, (0.98, 0.66, 0.12)), (0.8, kc)):
        circle(sc, -15.0, 8.5, r_, c_, 0.01 + r_ * 0.001, n=24)
    seg(sc, -13.4, 10.2, -5.2, 16.2, 0.9, kc, 0.02)
    seg(sc, -6.4, 15.3, -5.0, 13.4, 0.7, kc, 0.02)
    seg(sc, -8.4, 13.8, -7.0, 11.9, 0.7, kc, 0.02)
    text(sc, "CD KEY:", F_DEMI_C, 3.4, -4.6, 11.0, BLACK)
    text(sc, "Don't Lose This Number!", F_DEMI_C, 5.4, 0.0, -7.8, BLACK, align='CENTER')
    text(sc, "You must use it every time you install this software.", F_BOOK, 2.95, 0.0, -12.2, BLACK, align='CENTER')
    text(sc, "So be sure to store this sleeve in a safe place.", F_BOOK, 2.95, 0.0, -16.4, BLACK, align='CENTER')
    text(sc, "© 1981–1995 Microsoft Corporation. All rights reserved.", F_BOOK, 1.6, -59.0, -33.9, BLACK)
    para(sc, "Microsoft, Windows, and the Windows logo are either registered trademarks or trademarks of Microsoft "
             "Corporation in the United States and/or other countries.", F_BOOK, 1.5, -59.0, -35.3, 68, BLACK, line=1.05)
    barcode(sc, 12.9, -37.4, 31.2, 9.2, digits=None, label=False, fine=0.8)
    text(sc, "*   6   6   0   9   5   *", F_BOOK, 2.4, 28.5, -40.8, BLACK, align='CENTER')
    text(sc, "0895 Part No. 66095", F_BOOK, 1.9, -62.0, -57.1, BLACK)
    ms_logo(sc, 55.7, -58.1, 24, align='RIGHT')
    return render_art(sc, "sleeve_back.png")

def art_cd_label(mask=False):
    """Disc print after package/media-disc1.jpg: mirror-silver base with a faint gold/rainbow tint, the flag (trail
    squares + frame) in flat light-grey opaque ink, panes left silver, black type.  mask=True renders the glTF
    metallic-roughness map (G = roughness, B = metallic): silver metal, ink/hub non-metal."""
    D = 2 * CD["R"]
    if mask:
        SIL, INK, BLK, HUB, DRK_ = (0, 0.42, 1.0), (0, 0.55, 0), (0, 0.5, 0), (0, 0.25, 0), (0, 0.3, 0.6)
    else:
        SIL, INK, BLK, HUB, DRK_ = (0.76, 0.76, 0.75), (0.64, 0.64, 0.64), (0.03, 0.03, 0.03), (0.88, 0.89, 0.90), (0.32, 0.32, 0.34)
    sc = art_scene("CDLabel%d" % mask, D, D, 1024, bg=SIL)
    if not mask:                       # faint gold / rainbow tint sectors on the mirror
        tints = [(0.80, 0.76, 0.66), (0.76, 0.76, 0.75), (0.75, 0.74, 0.78), (0.74, 0.77, 0.75), (0.79, 0.76, 0.70), (0.76, 0.76, 0.75)]
        for k in range(18):
            a0, a1 = 2 * math.pi * k / 18, 2 * math.pi * (k + 1) / 18
            pts = [(0, 0)] + [(70 * math.cos(a0 + (a1 - a0) * i / 6), 70 * math.sin(a0 + (a1 - a0) * i / 6)) for i in range(7)]
            poly(sc, pts, tints[k % len(tints)], -0.5)
    FW, FX, FY = 200.0, 8.0, 4.0
    svg(sc, SVG["flag"][4:47], FX, FY, width=FW, color=INK, z=0.01, ref="flag")   # trail squares + frame, ink
    circle(sc, 0, 0, 17.6, DRK_, 0.05, n=96)        # dark inner edge of the data area
    circle(sc, 0, 0, 16.5, HUB, 0.06, n=96)         # clear hub ring
    circle(sc, 0, 0, 10.5, (0, 0.2, 0) if mask else (0.82, 0.83, 0.85), 0.07, n=96)   # stacking ring
    ms_logo(sc, 7.9, 36.3, 27, color=BLK, z=0.1)
    for ln, yy in (("© 1981–1995 Microsoft", 19.8), ("Corporation. All rights reserved.", 17.4),
                   ("Disc Assy. 050-052-901", 13.9), ("0895 Part No. 66671", 11.4)):
        text(sc, ln, F_BOOK, 1.75, 24.2, yy, BLK)
    svg(sc, "stack", -45.0, 15.5, width=12.5, color=BLK, z=0.1)
    lockup_box(sc, -44.9, -36.6, 0.446, c_ms=BLK, c_win=BLK, c_95=BLK)
    return render_art(sc, "cd_label_mr.png" if mask else "cd_label.png")

DISK_BG = (0.06, 0.06, 0.065)
LABEL = dict(W=68.0, H=50.0, Z=18.5, X=-0.5)
SHUT_X, SHUT_WIN_X = -1.6, -9.8          # shutter centre and its window offset (closed), disk-local mm
def art_disk(back=False):
    """Body print: recesses, holes, arrow. Shutter at the bottom (-Z), label at the top (DSP photo orientation)."""
    W, H = DK["W"], DK["H"]
    sc = art_scene("Disk%s" % back, W, H, 512, bg=DISK_BG)
    m = -1 if back else 1
    rect(sc, -25, -47.5, 25, -15.0, (0.035, 0.035, 0.04))            # shutter recess
    rect(sc, -6.0, -44.0, 6.0, -19.0, (0.30, 0.20, 0.12), z=0.01)     # media under the head window
    if not back:
        rect(sc, -35.5, -7.0, 35.5, 45.0, (0.085, 0.085, 0.09))       # label recess
        poly(sc, [(40.5 - 2.5, -36), (40.5 + 2.5, -36), (40.5, -41)], (0.16, 0.16, 0.17), z=0.01)
        rect(sc, 39.8, -36, 41.2, -30, (0.16, 0.16, 0.17), z=0.01)
        text(sc, "HD", F_DEMI, 4.0, -38.5, -40, (0.13, 0.13, 0.14), align='CENTER', z=0.02)
    rect(sc, -40 * m - 2.3, 37.0, -40 * m + 2.3, 43.0, (0.0, 0.0, 0.0), z=0.02)   # write-protect window
    rect(sc, -40 * m - 2.0, 37.3, -40 * m + 2.0, 40.0, (0.30, 0.30, 0.32), z=0.03)
    rect(sc, 40 * m - 2.3, 37.0, 40 * m + 2.3, 43.0, (0.0, 0.0, 0.0), z=0.02)     # HD hole
    return render_art(sc, "disk_back.png" if back else "disk_front.png")

LABEL_PAPER = (0.95, 0.95, 0.93)
def art_label():
    """Retail 'CD-ROM Setup Boot Disk' label, laid out like the 1995 DSP label (photos/ia_DSP_*)."""
    W, H = LABEL["W"], LABEL["H"]
    sc = art_scene("BootLabel", W, H, 1024, bg=LABEL_PAPER)
    ink = (0.0, 0.0, 0.0)
    for word, xb, tail in (("Microsoft", -26.9, ""), ("Windows", -21.4, "95")):
        t = text(sc, word, F_GAR, 5.4, xb, -21.5, ink, rot=math.pi / 2)
        L = tdims(sc, t).x
        text(sc, "®", F_BOOK, 1.5, xb - 3.4, -21.5 + L + 0.2, ink, rot=math.pi / 2)
        if tail:
            text(sc, tail, F_GAR, 5.4, xb, -21.5 + L + 2.6, ink, rot=math.pi / 2)
    text(sc, "Operating System", F_BOOK_I, 2.4, -17.9, -21.0, ink, rot=math.pi / 2)
    ms_logo(sc, 30.5, 14.7, 26.4, align='RIGHT', color=ink)
    x = -12.6
    sz = fit_size(sc, "Disk format: High-density (1.44 MB)", F_BOOK_I, 41.0 / 1.12)
    def ln(t, y, f=F_BOOK_I, k=1.0):
        text(sc, t, f, sz * k, x, y, ink, sx=1.12)
    ln("CD-ROM Setup Boot Disk", 8.6, F_DEMI_I, 1.08)
    ln("Windows Series", 5.4)
    ln("Disk format: High-density (1.44 MB)", 2.2)
    ln("Setup Instructions:", -4.4)
    ln("1. Turn off your computer.", -7.6)
    ln("2. Insert the Boot Disk in drive A.", -10.8)
    ln("3. Turn on your computer.", -14.0)
    text(sc, "000-13159", F_BOOK, sz * 0.85, 31.0, -17.6, ink, align='RIGHT', sx=1.1)
    text(sc, "© 1981-1995 Microsoft Corporation. All rights reserved.", F_BOOK, 10, 31.6, -20.3, ink, align='RIGHT', width=44.0)
    text(sc, "Microsoft and Windows are registered trademarks of Microsoft Corporation.", F_BOOK, 10, 31.6, -22.6, ink,
         align='RIGHT', width=44.0)
    return render_art(sc, "disk_label.png")

REG_YEL = (0.99, 0.78, 0.05)
def art_regcard_front():
    """1995 yellow registration card. ref: manuals/booklet_registration_card_2.jpg (front panel)."""
    W, H = REG["W"], REG["H"]
    sc = art_scene("RegFront", W, H, 1024, bg=REG_YEL)
    for i, ln in enumerate(("Want the address", "of the most", "important person", "at Microsoft?")):
        text(sc, ln, F_DEMI_C, 13.0, -8.0, 38.0 - i * 15.5, BLACK, align='CENTER')
    starburst(sc, 66.0, -38.0, 25.0, 19.0, 16, BLACK, seed=9)
    for i, (ln, f) in enumerate((("Introducing", F_DEMI_C), ("The Microsoft", F_DEMI_C), ("Network", F_DEMI_C), ("details inside", F_BOOK))):
        text(sc, ln, f, 3.9 if i < 3 else 3.0, 66.0, -30.0 - i * 4.6, WHITE, align='CENTER', z=0.05)
    return render_art(sc, "regcard_front.png")

def art_regcard_back():
    """Business-reply panel (layout after booklet_registration_card_2.jpg, top panel)."""
    W, H = REG["W"], REG["H"]
    sc = art_scene("RegBack", W, H, 1024, bg=REG_YEL)
    x0 = -W / 2 + 10
    text(sc, "BUSINESS REPLY MAIL", F_HEAVY, 7.0, x0, 32.0, BLACK)
    rect(sc, x0, 29.5, x0 + 95, 30.3, BLACK)
    text(sc, "FIRST-CLASS MAIL      PERMIT NO. 332      SCHAUMBURG, IL", F_DEMI_C, 3.0, x0, 25.2, BLACK)
    text(sc, "POSTAGE WILL BE PAID BY ADDRESSEE", F_DEMI_C, 3.0, x0, 17.0, BLACK)
    for i, ln in enumerate(("MICROSOFT CORPORATION", "WINDOWS 95 REGISTRATION", "SCHAUMBURG IL")):
        text(sc, ln, F_MED_C, 3.6, x0 + 6, 6.0 - i * 4.8, BLACK)
    # 'no postage' box + FIM bars
    bx0, by0, bx1, by1 = 50.0, 22.0, 82.0, 51.0
    frame(sc, bx0, by0, bx1, by1, 0.6, BLACK)
    for i, ln in enumerate(("NO POSTAGE", "NECESSARY", "IF MAILED", "IN THE", "UNITED STATES")):
        text(sc, ln, F_DEMI_C, 2.6, (bx0 + bx1) / 2, by1 - 6.0 - i * 3.4, BLACK, align='CENTER')
    for i in range(6):
        rect(sc, bx0 - 2, 14.0 - i * 4.4, bx1 + 6, 16.2 - i * 4.4, BLACK)
    for i in range(5):
        rect(sc, x0 + 18 + i * 3.0, H / 2 - 13.0, x0 + 19.4 + i * 3.0, H / 2 - 2.0, BLACK)
    rng = random.Random(4)
    for i in range(52):
        tall = rng.random() < 0.45 or i in (0, 51)
        rect(sc, x0 + 6 + i * 1.55, -H / 2 + 8.0, x0 + 6.6 + i * 1.55, -H / 2 + (12.2 if tall else 9.8), BLACK)
    return render_art(sc, "regcard_back.png")

# ================================================================ main
reset()
main = bpy.context.scene
main.name = "Main"
main.unit_settings.system = 'METRIC'

load_svgs()
ART = {}
ART["front"] = art_box_front()
ART["back"] = art_box_back()
ART["left"] = art_box_left()
ART["right"] = art_box_right()
ART["top"] = art_box_top()
ART["book_f"] = art_book_front()
ART["book_b"] = art_book_back()
ART["book_s"] = art_book_spine()
ART["slv_f"] = art_sleeve_front()
ART["slv_b"] = art_sleeve_back()
ART["cd"] = art_cd_label()
ART["cd_mr"] = art_cd_label(True)
ART["disk_f"] = art_disk(False)
ART["disk_b"] = art_disk(True)
ART["label"] = art_label()
ART["reg_f"] = art_regcard_front()
ART["reg_b"] = art_regcard_back()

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
M_BOTTOM = principled("Box_Bottom", srgb((0.95, 0.95, 0.94)), 0, 0.4, spec=0.4)      # plain white (DMF scan)
M_INSERT = principled("Insert_Chipboard", srgb((0.55, 0.50, 0.42)), 0, 0.95)
M_COVER = principled("Book_CoverEdge", srgb((0.58, 0.74, 0.90)), 0, 0.5)
M_PAGES = principled("Book_PageEdges", srgb((0.94, 0.93, 0.88)), 0, 0.85)
M_BOOKF = principled("Book_Front", (1, 1, 1), 0, 0.45, ART["book_f"])
M_BOOKB = principled("Book_Back", (1, 1, 1), 0, 0.45, ART["book_b"])
M_BOOKS = principled("Book_Spine", (1, 1, 1), 0, 0.45, ART["book_s"])
M_REGE = principled("RegCard_Edge", srgb(REG_YEL), 0, 0.7)
M_REGF = principled("RegCard_Front", (1, 1, 1), 0, 0.65, ART["reg_f"])
M_REGB = principled("RegCard_Back", (1, 1, 1), 0, 0.65, ART["reg_b"])
M_PAPER = principled("Paper_White", srgb((0.95, 0.95, 0.93)), 0, 0.7)
M_SLVF = principled("Sleeve_Front", (1, 1, 1), 0, 0.45, ART["slv_f"])
M_SLVB = principled("Sleeve_Back", (1, 1, 1), 0, 0.55, ART["slv_b"])
M_CDL = principled("CD_Label", (1, 1, 1), 1.0, 0.2, ART["cd"], spec=0.5)
_nt = M_CDL.node_tree
_mr = _nt.nodes.new("ShaderNodeTexImage"); _mr.image = bpy.data.images.load(ART["cd_mr"], check_existing=True)
_mr.image.colorspace_settings.name = "Non-Color"
_sep = _nt.nodes.new("ShaderNodeSeparateColor")
_nt.links.new(_mr.outputs["Color"], _sep.inputs["Color"])
_nt.links.new(_sep.outputs["Green"], _nt.nodes["Principled BSDF"].inputs["Roughness"])
_nt.links.new(_sep.outputs["Blue"], _nt.nodes["Principled BSDF"].inputs["Metallic"])
M_CDD = principled("CD_DataSide", (0.86, 0.87, 0.90), 1.0, 0.08, spec=0.5)
M_CDE = principled("CD_Edge", (0.80, 0.82, 0.85), 0.2, 0.15, spec=0.5)
M_PLASTIC = principled("Disk_Plastic", srgb(DISK_BG), 0, 0.45)
M_DISKF = principled("Disk_Front", (1, 1, 1), 0, 0.45, ART["disk_f"])
M_DISKB = principled("Disk_Back", (1, 1, 1), 0, 0.45, ART["disk_b"])
M_METAL = principled("Disk_Metal", (0.78, 0.78, 0.80), 1.0, 0.28, spec=0.5)
M_LABEL = principled("BootDisk_Label", (0.85, 0.85, 0.85), 0, 0.8, ART["label"], spec=0.15)
_b = M_LABEL.node_tree.nodes.get("Principled BSDF"); _t = [n for n in M_LABEL.node_tree.nodes if n.type == "TEX_IMAGE"][0]
_mix = M_LABEL.node_tree.nodes.new("ShaderNodeMix"); _mix.data_type = "RGBA"; _mix.blend_type = "MULTIPLY"; _mix.inputs[0].default_value = 1.0
_mix.inputs[7].default_value = (0.85, 0.85, 0.85, 1)
M_LABEL.node_tree.links.new(_t.outputs["Color"], _mix.inputs[6]); M_LABEL.node_tree.links.new(_mix.outputs[2], _b.inputs["Base Color"])

EPS = 0.01

# ---------------------------------------------------------------- box body (open top), bottom centre at origin
bm = bmesh.new()
box_bm(bm, -BW / 2, BW / 2, -BD / 2, -BD / 2 + T, 0, BH - T)          # front wall
box_bm(bm, -BW / 2, BW / 2, BD / 2 - T, BD / 2, 0, BH - T)            # back wall
box_bm(bm, -BW / 2, -BW / 2 + T, -IY, IY, 0, BH - T)                  # left wall
box_bm(bm, BW / 2 - T, BW / 2, -IY, IY, 0, BH - T)                    # right wall
box_bm(bm, -IX, IX, -IY, IY, 0, T)                                    # bottom (glued)
box_rules = [
    rule((0, -1, 0), lambda c: c.y < -BD / 2 + EPS, 1, lambda co: ((co.x + BW / 2) / BW, co.z / BH)),
    rule((0, 1, 0), lambda c: c.y > BD / 2 - EPS, 2, lambda co: ((BW / 2 - co.x) / BW, co.z / BH)),
    rule((-1, 0, 0), lambda c: c.x < -BW / 2 + EPS, 5, lambda co: ((BD / 2 - co.y) / BD, co.z / BH)),
    rule((1, 0, 0), lambda c: c.x > BW / 2 - EPS, 3, lambda co: ((co.y + BD / 2) / BD, co.z / BH)),
    rule((0, 0, -1), lambda c: c.z < EPS, 4, lambda co: ((BW / 2 - co.x) / BW, (co.y + BD / 2) / BD)),
]
box_ob = make_obj("Win95_Box", bm, [M_CHIP, M_FRONT, M_BACK, M_RIGHT, M_BOTTOM, M_LEFT], box_rules)

# lid: reverse-tuck top; hinge on the top BACK edge, panel reaches the front, tuck tongue inside the front wall
bm = bmesh.new()
# Pivot on the fold's INNER corner (top of the back wall's inside face): the panel then stands flush on the back
# wall when open (hinged on the outer corner it left a board-thickness gap above the wall) and closes flat.
box_bm(bm, -BW / 2, BW / 2, -(BD - T), T, 0, T)
tg_y0 = -BD + 2 * T + 0.3
box_bm(bm, -BW / 2 + T + 2, BW / 2 - T - 2, tg_y0, tg_y0 + T, -TONGUE, 0)
lid_rules = [
    rule((0, 0, 1), lambda c: c.z > T - EPS, 1, lambda co: ((co.x + BW / 2) / BW, (co.y + BD - T) / BD)),
    rule((0, -1, 0), lambda c: True, 2, lambda co: ((co.x + BW / 2) / BW, co.z / BH)),
]
lid = make_obj("Win95_Box_Lid", bm, [M_CHIP, M_TOP, M_WHITE], lid_rules, loc=(0, BD / 2 - T, BH - T), parent=box_ob)

# dust flaps: hinged on the inner top edge of the side walls, folded inward under the lid
DF_W = 40.0
df_y0, df_y1 = -IY + 2 * T + 1.0, IY - 0.6
flaps = {}
for side, s in (("L", -1), ("R", 1)):
    bm = bmesh.new()
    x0, x1 = sorted((0.0, -s * DF_W))
    box_bm(bm, x0, x1, df_y0, df_y1, -T, 0)
    flaps[side] = make_obj("Win95_Box_DustFlap_" + side, bm, [M_CHIP, M_WHITE],
                           [rule((0, 0, 1), lambda c: True, 1, lambda co: (co.x * 0.01, co.y * 0.01))],
                           loc=(s * IX, 0, BH - T), parent=box_ob)

# ---------------------------------------------------------------- insert (chipboard tray: riser + back spacer)
bm = bmesh.new()
c = 0.3
ix, iy = IX - c, IY - c
box_bm(bm, -ix, ix, -iy, iy, RISER - T, RISER)                     # riser top
box_bm(bm, -ix, ix, -iy, -iy + T, T, RISER - T)                    # riser front
box_bm(bm, -ix, ix, iy - T, iy, T, RISER - T)                      # riser back
box_bm(bm, -ix, -ix + T, -iy + T, iy - T, T, RISER - T)            # riser ends
box_bm(bm, ix - T, ix, -iy + T, iy - T, T, RISER - T)
box_bm(bm, -ix, ix, SPACER_Y, SPACER_Y + T, RISER, COL_TOP)        # back spacer face
box_bm(bm, -ix, ix, SPACER_Y + T, iy, COL_TOP - T, COL_TOP)        # back spacer top
box_bm(bm, -ix, -ix + T, SPACER_Y + T, iy, RISER, COL_TOP - T)     # back spacer ends
box_bm(bm, ix - T, ix, SPACER_Y + T, iy, RISER, COL_TOP - T)
ins_c = Vector((0, 0, (T + COL_TOP) / 2))
bmesh.ops.translate(bm, verts=bm.verts, vec=-ins_c)
make_obj("Win95_Insert", bm, [M_INSERT], (), loc=ins_c)

# ---------------------------------------------------------------- book (perfect bound, spine -X)
def book(name, D, front_m, back_m, spine_m, loc, spine_w=0.6, cover=0.3):
    W, H, Tt = D["W"], D["H"], D["T"]
    bm = bmesh.new()
    box_bm(bm, -W / 2 + spine_w, W / 2, -Tt / 2, -Tt / 2 + cover, -H / 2, H / 2)
    box_bm(bm, -W / 2 + spine_w, W / 2, Tt / 2 - cover, Tt / 2, -H / 2, H / 2)
    box_bm(bm, -W / 2, -W / 2 + spine_w, -Tt / 2, Tt / 2, -H / 2, H / 2)
    box_bm(bm, -W / 2 + spine_w, W / 2 - 0.4, -Tt / 2 + cover, Tt / 2 - cover, -H / 2 + 0.4, H / 2 - 0.4, mi=4)
    rules = [
        rule((0, -1, 0), lambda c: c.y < -Tt / 2 + EPS, 1, lambda co: ((co.x + W / 2) / W, (co.z + H / 2) / H)),
        rule((0, 1, 0), lambda c: c.y > Tt / 2 - EPS, 2, lambda co: ((W / 2 - co.x) / W, (co.z + H / 2) / H)),
        rule((-1, 0, 0), lambda c: c.x < -W / 2 + EPS, 3, lambda co: ((Tt / 2 - co.y) / Tt, (co.z + H / 2) / H)),
    ]
    return make_obj(name, bm, [M_COVER, front_m, back_m, spine_m, M_PAGES], rules, loc=loc)

zc = lambda h: RISER + h / 2
book("Win95_Book", BOOK, M_BOOKF, M_BOOKB, M_BOOKS, (0, STACK["BOOK"], zc(BOOK["H"])))

def card(name, D, edge_m, front_m, back_m, loc):
    W, H, Tt = D["W"], D["H"], D["T"]
    bm = bmesh.new()
    box_bm(bm, -W / 2, W / 2, -Tt / 2, Tt / 2, -H / 2, H / 2)
    rules = [rule((0, -1, 0), lambda c: True, 1, lambda co: ((co.x + W / 2) / W, (co.z + H / 2) / H)),
             rule((0, 1, 0), lambda c: True, 2, lambda co: ((W / 2 - co.x) / W, (co.z + H / 2) / H))]
    return make_obj(name, bm, [edge_m, front_m, back_m], rules, loc=loc)

card("Win95_RegCard", REG, M_REGE, M_REGF, M_REGB, (0, STACK["REG"], zc(REG["H"])))

# ---------------------------------------------------------------- CD sleeve (open on the top edge) + disc child
SW, SHh, ST, SP = SLV["W"], SLV["H"], SLV["T"], SLV["P"]
bm = bmesh.new()
box_bm(bm, -SW / 2, SW / 2, -ST / 2, -ST / 2 + SP, -SHh / 2, SHh / 2)            # front panel
box_bm(bm, -SW / 2, SW / 2, ST / 2 - SP, ST / 2, -SHh / 2, SHh / 2)              # back panel
box_bm(bm, -SW / 2, -SW / 2 + SP, -ST / 2 + SP, ST / 2 - SP, -SHh / 2, SHh / 2)  # glued side edges
box_bm(bm, SW / 2 - SP, SW / 2, -ST / 2 + SP, ST / 2 - SP, -SHh / 2, SHh / 2)
box_bm(bm, -SW / 2 + SP, SW / 2 - SP, -ST / 2 + SP, ST / 2 - SP, -SHh / 2, -SHh / 2 + SP)   # bottom fold
slv_rules = [rule((0, -1, 0), lambda c: c.y < -ST / 2 + EPS, 1, lambda co: ((co.x + SW / 2) / SW, (co.z + SHh / 2) / SHh)),
             rule((0, 1, 0), lambda c: c.y > ST / 2 - EPS, 2, lambda co: ((SW / 2 - co.x) / SW, (co.z + SHh / 2) / SHh))]
sleeve = make_obj("Win95_CDSleeve", bm, [M_PAPER, M_SLVF, M_SLVB], slv_rules, loc=(0, STACK["SLV"], zc(SHh)))
bm = bmesh.new()
annulus_bm(bm, CD["RI"], CD["R"], -CD["T"] / 2, CD["T"] / 2, n=96)
R2 = 2 * CD["R"]
cd_rules = [rule((0, -1, 0), lambda c: True, 1, lambda co: ((co.x + CD["R"]) / R2, (co.z + CD["R"]) / R2)),
            rule((0, 1, 0), lambda c: True, 2, lambda co: ((CD["R"] - co.x) / R2, (co.z + CD["R"]) / R2))]
CD_Z = -SHh / 2 + SP + 0.3 + CD["R"]
cd_ob = make_obj("Win95_CD", bm, [M_CDE, M_CDL, M_CDD], cd_rules, loc=(0, 0, CD_Z), parent=sleeve)

# ---------------------------------------------------------------- boot floppy (shutter at the bottom, label at the top)
DW, DH, DT = DK["W"], DK["H"], DK["T"]
bm = bmesh.new()
pts = [(-DW / 2, -DH / 2 + 3), (-DW / 2 + 3, -DH / 2), (DW / 2, -DH / 2), (DW / 2, DH / 2), (-DW / 2, DH / 2)]   # chamfer bottom-left (front), per DSP photos
prism_bm(bm, pts, -DT / 2, DT / 2)
prism_bm(bm, circle_pts(0, 2, 12.5, 32), DT / 2 - 0.05, DT / 2 + 0.12, mi=3)      # metal hub on the back
prism_bm(bm, circle_pts(0, 2, 4.0, 16), DT / 2 + 0.12, DT / 2 + 0.14, mi=0)       # spindle hole (dark)
disk_rules = [rule((0, -1, 0), lambda c: c.y < -DT / 2 + EPS, 1, lambda co: ((co.x + DW / 2) / DW, (co.z + DH / 2) / DH)),
              rule((0, 1, 0), lambda c: abs(c.y - DT / 2) < EPS, 2, lambda co: ((DW / 2 - co.x) / DW, (co.z + DH / 2) / DH))]
disk = make_obj("Win95_BootDisk", bm, [M_PLASTIC, M_DISKF, M_DISKB, M_METAL], disk_rules,
                loc=(0, STACK["DK"], RISER + SH["T"] + 0.1 + DH / 2))
# shutter: U-sheet wrapping the bottom edge, window offset to the left (closed), on both faces
SW_, SHH, SHT = SH["W"], SH["H"], SH["T"]
wx0, wx1 = SHUT_WIN_X - 5.7, SHUT_WIN_X + 5.7
wz0, wz1 = -SHH / 2 + 4.5, SHH / 2 - 2.0
bm = bmesh.new()
for y0, y1 in ((-DT / 2 - SHT, -DT / 2), (DT / 2, DT / 2 + SHT)):
    box_bm(bm, -SW_ / 2, wx0, y0, y1, -SHH / 2, SHH / 2)
    box_bm(bm, wx1, SW_ / 2, y0, y1, -SHH / 2, SHH / 2)
    box_bm(bm, wx0, wx1, y0, y1, -SHH / 2, wz0)
    box_bm(bm, wx0, wx1, y0, y1, wz1, SHH / 2)
box_bm(bm, -SW_ / 2, SW_ / 2, -DT / 2 - SHT, DT / 2 + SHT, -SHH / 2 - SHT, -SHH / 2)
make_obj("Win95_BootDisk_Shutter", bm, [M_METAL], loc=(SHUT_X, 0, -DH / 2 + SHH / 2), parent=disk)
LW, LH = LABEL["W"], LABEL["H"]
bm = bmesh.new()
box_bm(bm, -LW / 2, LW / 2, -0.05, 0.05, -LH / 2, LH / 2)
make_obj("Win95_BootDisk_Label", bm, [M_PAPER, M_LABEL],
         [rule((0, -1, 0), lambda c: True, 1, lambda co: ((co.x + LW / 2) / LW, (co.z + LH / 2) / LH))],
         loc=(LABEL["X"], -DT / 2 - 0.06, LABEL["Z"]), parent=disk)

# ---------------------------------------------------------------- save + export (rest pose)
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, NAME + ".blend"))
bpy.ops.object.select_all(action='DESELECT')
for ob in main.objects:
    if ob.name.startswith("Win95_"):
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
    print("  NODE %-26s parent=%-16s t=%s r=%s prims=%d scale=%s" % (nd["name"], p, tr, ro, npr, nd.get("scale", "1")))
# three.js GLTFLoader names the child meshes of a multi-primitive mesh '<name>_<k>': make sure no node collides
names = set(nd["name"] for nd in gj["nodes"])
multi = set(m["name"] for m in gj["meshes"] if len(m["primitives"]) > 1) | \
        set(nd["name"] for nd in gj["nodes"] if "mesh" in nd and len(gj["meshes"][nd["mesh"]]["primitives"]) > 1)
coll = [n for n in names if re.match(r"^(.*)_(\d+)$", n) and re.match(r"^(.*)_(\d+)$", n).group(1) in multi]
assert not coll, ("GLTFLoader name collision", coll)
assert all("scale" not in nd for nd in gj["nodes"]), "non-unit node scale"
print("NAME CHECK OK (multi-primitive: %s)" % sorted(multi))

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
lay("Win95_Book", 0.225, 0.04, BOOK["T"], 0.05)
lay("Win95_RegCard", 0.43, 0.05, REG["T"], -0.06)
lay("Win95_CDSleeve", 0.10, -0.26, SLV["T"], 0.0)    # upright; the CD slides out of the top edge (+Y world)
lay("Win95_BootDisk", 0.40, -0.21, DK["T"], 0.08)
cd_ob.location.z = (CD_Z + 118.0) * MM              # slid most of the way out of the sleeve (+Z local = three.js +Y)
bpy.data.objects["Win95_BootDisk_Shutter"].location.x = (SHUT_X + 11.4) * MM
bpy.context.view_layer.update()
shoot((0.24, -0.88, 0.80), (0.24, -0.06, 0.05), 38, os.path.join(REN, "contents.png"))
# disk + CD close-up (lying flat in the contents layout)
d1 = (bpy.data.objects["Win95_BootDisk"].matrix_world.translation + cd_ob.matrix_world.translation) / 2
d1 = bpy.data.objects["Win95_BootDisk"].matrix_world.translation.copy()
shoot(d1 + Vector((0.0, -0.13, 0.26)), d1, 50, os.path.join(REN, "disk_closeup.png"))
c1 = (sleeve.matrix_world.translation + cd_ob.matrix_world.translation) / 2
shoot(c1 + Vector((0.0, -0.17, 0.36)), c1, 50, os.path.join(REN, "cd_closeup.png"))
print("DONE")
