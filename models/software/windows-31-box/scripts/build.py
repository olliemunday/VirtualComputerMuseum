"""
Microsoft Windows 3.1 (1992, US retail) box + contents, as separate animatable parts.
Procedural build for Blender 5.x.   Run from the model folder:   blender -b -P scripts/build.py

Outputs: windows-31-box.blend, windows-31-box.glb (Draco, WEBP), textures/*.png,
         renders/preview.png (packed, closed), renders/contents.png (opened, contents laid out).
All artwork is drawn in-script (flat polygons + text curves rendered with an ortho Workbench "art scene");
the reference scans are layout reference only and are never used as textures.

Axes (Blender): X = box width (left->right seen from the front), -Y = box FRONT, Z = up.
glTF export uses +Y up, so in three.js the box front faces +Z, up is +Y. Units: metres in the file
(the script works in mm internally and converts). Box bottom centre = world origin. All node scales are 1.

DIMENSIONS (mm)
  Box outer 235 W x 292 H x 70 D, board 1.5 mm.  W:H = 0.805 (US front scan 640x802 = 0.798,
  WfW front 1529x1881 = 0.813).  Depth: WfW top scan gives ~68, WfW spine ~56 (different boxes);
  70 chosen so the content stack below fits with an insert taking up the slack.
  Getting Started: PDF 531 x 610.6 pt = 187.3 x 215.4 mm, 127 pp -> 64 leaves x 0.1 + covers = 7.1 thick.
  User's Guide:    PDF 531 x 648 pt   = 187.3 x 228.6 mm, 678 pp -> 339 leaves x 0.085 + covers = 29.5 thick.
  HCL booklet 140 x 216 x 1.8 (saddle-stitched 5.5 x 8.5 in).  Reg card 178 x 127 x 0.35.  Coupon 152 x 102 x 0.3.
  Disk packet 190 x 106 x 11.6 (paper pouch holding the 6 disks as two stacks of three).
  3.5" HD floppy 90 x 94 x 3.3.
  Inside depth 67: tongue clearance 2 | UG 29.5 | GS 7.1 | HCL 1.8 | reg card | coupon | packet 11.6 |
  ~0.4 gaps | chipboard back spacer (insert) ~12.5.

ASSUMPTIONS
  * Construction: glued bottom; top-end reverse-tuck: a top lid panel (carries the barcode label) hinged on the
    top BACK edge, with a tuck tongue that drops inside the front wall, plus two dust flaps hinged on the side
    walls, folded under the lid.  Contents slide out upward.
  * Insert: one chipboard part = bottom riser (lifts the 228.6 mm manuals to just under the flaps), two side
    U-spacers (manuals are 45 mm narrower than the box) and a back spacer that fills the remaining depth.
  * Disk packet: sealed manila license envelope, disks stacked 2 x 3 inside, flap folded over the top onto the
    front with a round red/blue seal sticker (texture) across the flap edge.  Disks are children of the packet.
  * Back/spine text is original, plausible Windows 3.1 wording (WfW 3.11 scans used only for layout).
"""
import bpy, bmesh, math, os, random, json, struct
import numpy as np
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TEX = os.path.join(ROOT, "textures")
REN = os.path.join(ROOT, "renders")
os.makedirs(TEX, exist_ok=True)
os.makedirs(REN, exist_ok=True)
NAME = "windows-31-box"
MM = 0.001
FD = os.path.join(ROOT, "fonts") + "/"          # fonts shipped with the model (extracted from macOS)
F_GAR = FD + "AppleGaramond.ttf"                  # ITC Garamond Condensed derivative (Microsoft corporate serif)
F_GAR_I = FD + "AppleGaramond-Italic.ttf"
F_GAR_B = FD + "AppleGaramond-Bold.ttf"
F_GAR_L = FD + "AppleGaramond-Light.ttf"
F_HEL = FD + "Helvetica.ttf"
F_HEL_B = FD + "Helvetica-Bold.ttf"
F_HEL_O = FD + "Helvetica-Oblique.ttf"
F_HN = FD + "Helvetica-Neue.ttf"                  # set with sx~0.84 where a condensed regular is needed
F_HNC_B = FD + "Helvetica-Neue-Condensed-Bold.ttf"
random.seed(31)

# ---------------------------------------------------------------- dimensions (mm)
T = 1.5                       # board thickness
BW, BH, BD = 235.0, 292.0, 70.0
IX, IY = BW / 2 - T, BD / 2 - T          # inner half extents (116, 33.5)
RISER = 55.0                  # top of insert riser
UG = dict(W=187.3, H=228.6, T=339 * 0.085 + 0.7)   # 29.5
GS = dict(W=187.3, H=215.4, T=64 * 0.1 + 0.7)      # 7.1
HCL = dict(W=140.0, H=216.0, T=1.8)
REG = dict(W=178.0, H=127.0, T=0.35)
CPN = dict(W=152.0, H=102.0, T=0.3)
PK = dict(W=190.0, H=106.0, T=11.6, P=0.3)
DK = dict(W=90.0, H=94.0, T=3.3)
TONGUE = 22.0
GAP = 0.4

# depth stack (y, front -> back)
y = -IY + T + 0.5             # behind the lid tongue
STACK = {}
for key, th in (("UG", UG["T"]), ("GS", GS["T"]), ("HCL", HCL["T"]), ("REG", REG["T"]), ("CPN", CPN["T"]), ("PK", PK["T"])):
    STACK[key] = y + th / 2
    y += th + GAP
SPACER_Y = y                  # front face of the back spacer
assert SPACER_Y + T < IY - 3, "content stack does not fit the box depth"
assert RISER + UG["H"] < BH - 2 * T - 0.5, "manual too tall"
assert PK["W"] / 2 < 95.5 and UG["W"] / 2 < 95.5
print("STACK", {k: round(v, 2) for k, v in STACK.items()}, "spacer front", round(SPACER_Y, 2))

# ---------------------------------------------------------------- generic helpers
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

# ---------------------------------------------------------------- art scene helpers (mm, origin at centre)
def art_scene(name, width_mm, height_mm, res_x, bg=(1, 1, 1)):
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
    cam.data.ortho_scale = max(width_mm, height_mm)   # ortho scale spans the larger render axis
    cam.location = (0, 0, 50)
    cam.data.clip_end = 200
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc["W"], sc["H"] = width_mm, height_mm
    poly(sc, [(-width_mm, -height_mm), (width_mm, -height_mm), (width_mm, height_mm), (-width_mm, height_mm)], bg, z=-1)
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
    rect(sc, x0, y0, x1, y0 + w, color, z); rect(sc, x0, y1 - w, x1, y1, color, z)
    rect(sc, x0, y0, x0 + w, y1, color, z); rect(sc, x1 - w, y0, x1, y1, color, z)

def circle(sc, cx, cy, r, color, z=0.0, n=48):
    return poly(sc, circle_pts(cx, cy, r, n), color, z)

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

def render_art(sc, fname):
    path = os.path.join(TEX, fname)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True, scene=sc.name)
    return path

# ---------------------------------------------------------------- brand elements (real SVG logos)
LOGOS = os.path.join(ROOT, "reference", "logos")
SVG = {}

def load_svgs():
    """Import the logo SVGs once into the main scene, rename the curves in creation order and keep them as
    unlinked templates.  Wordmark = WfW logo curves 47..62 ('W','INDOWS' = 47..53, rotated 'Microsoft' = 54..62);
    0..46 are its flag and 63..75 'FOR WORKGROUPS' (not used)."""
    files = {"flag": "Windows_Logo_(1992-2001).svg",
             "wfw": "Microsoft_Windows_for_Workgroups_logo_with_wordmark.svg",
             "mslogo": "Microsoft_logo_(1987).svg",
             "flatflag": "Windows_logo_-_1992_(black).svg"}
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
            if c.name.endswith(".svg") or ".svg" in c.name:
                bpy.context.scene.collection.children.unlink(c)
        SVG[key] = new
    assert len(SVG["wfw"]) == 76 and len(SVG["flag"]) == 47, (len(SVG["wfw"]), len(SVG["flag"]))
    SVG["wordmark"] = SVG["wfw"][47:63]
    x0, y0, x1, y1 = svg_bounds(SVG["wordmark"])
    print("WORDMARK aspect %.3f" % ((x1 - x0) / (y1 - y0)))
    xa, ya, xb, yb = svg_bounds(SVG["wfw"][63:76])
    assert yb < y0 + 0.002, "FOR WORKGROUPS overlaps the wordmark group"

def svg_bounds(objs):
    xs, ys = [], []
    for o in objs:
        for c in o.bound_box:
            v = o.matrix_world @ Vector(c)
            xs.append(v.x); ys.append(v.y)
    return min(xs), min(ys), max(xs), max(ys)

def svg(sc, key, cx, cy, width=None, height=None, rot=0.0, color=None, z=0.05):
    """Place SVG template group centred at (cx,cy); size by width or height (before rotation)."""
    objs = SVG[key]
    x0, y0, x1, y1 = svg_bounds(objs)
    s = width / (x1 - x0) if width else height / (y1 - y0)
    M = Matrix.Translation((cx, cy, z)) @ Matrix.Rotation(rot, 4, 'Z') @ Matrix.Diagonal((s, s, 1, 1)) \
        @ Matrix.Translation((-(x0 + x1) / 2, -(y0 + y1) / 2, 0))
    for i, o in enumerate(objs):
        data = o.data
        if color is not None:
            data = o.data.copy()
            data.materials.clear()
            data.materials.append(flat_mat(color))
        n = bpy.data.objects.new("s", data)
        n.matrix_world = Matrix.Translation((0, 0, i * 1e-5)) @ M @ o.matrix_world
        sc.collection.objects.link(n)
    return (x1 - x0) * s, (y1 - y0) * s

def svg_aspect(key):
    x0, y0, x1, y1 = svg_bounds(SVG[key])
    return (x1 - x0) / (y1 - y0)

RED = (0.90, 0.22, 0.10)
ORANGE = (0.93, 0.37, 0.24)
LBLUE = (0.30, 0.50, 0.82)
LOCKBLUE = (0.22, 0.38, 0.74)
BLACK = (0.04, 0.04, 0.04)
GREY = (0.55, 0.55, 0.55)

def flag(sc, cx, cy, width, shadow=True, z=0.0):
    """The real 1992 packaging flag with a soft grey drop shadow down-right."""
    if shadow:
        svg(sc, "flag", cx + width * 0.040, cy - width * 0.052, width=width, color=(0.91, 0.91, 0.91), z=z + 0.001)
        svg(sc, "flag", cx + width * 0.026, cy - width * 0.034, width=width, color=(0.82, 0.82, 0.82), z=z + 0.002)
    return svg(sc, "flag", cx, cy, width=width, z=z + 0.01)

def lockup(sc, x, y_top, fw, color=BLACK, z=0.0, mono=False):
    """Flag + 'MICROSOFT(R) / WINDOWS(TM)' Garamond caps. x,y_top = top-left, fw = flag width.
    mono=True: the flat 1992 window flag in one colour (as on the US box front)."""
    if mono:
        fh = fw / svg_aspect("flatflag")
        svg(sc, "flatflag", x + fw / 2, y_top - fh / 2, width=fw, color=color, z=z + 0.01)
    else:
        fh = fw / svg_aspect("flag")
        flag(sc, x + fw / 2, y_top - fh / 2, fw, shadow=False, z=z)
    cap = fw * 0.20
    y1 = y_top - fh - cap * 1.25
    t = text(sc, "MICROSOFT", F_GAR, cap, x, y1, color, z=z + 0.1, sx=0.92)
    d = tdims(sc, t)
    text(sc, "®", F_HEL, cap * 0.4, x + d.x + cap * 0.05, y1, color, z=z + 0.1)
    y2 = y1 - cap * 1.05
    t = text(sc, "WINDOWS", F_GAR, cap, x, y2, color, z=z + 0.1, sx=0.92)
    d = tdims(sc, t)
    text(sc, "TM", F_HEL, cap * 0.28, x + d.x + cap * 0.05, y2, color, z=z + 0.1)
    text(sc, "TM", F_HEL, cap * 0.28, x + d.x * 0.98, y1 + cap * 0.9, color, z=z + 0.1)

def wordmark(sc, x, y, width, color=None, z=0.0, tm=True):
    """Real condensed 'Microsoft WINDOWS' wordmark (WfW SVG glyphs). x,y = left/bottom. Returns (w, h)."""
    w = width
    h = w / svg_aspect("wordmark")
    svg(sc, "wordmark", x + w / 2, y + h / 2, width=w, color=color, z=z + 0.05)
    col = color or BLACK
    text(sc, "®", F_HEL, h * 0.075, x + w * 0.045, y + h * 0.905, col, align='CENTER', z=z + 0.1)
    if tm:
        text(sc, "TM", F_HEL, h * 0.045, x + w + h * 0.01, y + h * 0.03, col, z=z + 0.1)
    return w, h

def wordmark_vertical(sc, cx, cy, length, color=None, z=0.0):
    """Wordmark rotated to read top->bottom (letter tops to +x). Returns thickness."""
    svg(sc, "wordmark", cx, cy, width=length, rot=-math.pi / 2, color=color, z=z + 0.05)
    return length / svg_aspect("wordmark")

def ms_logo(sc, x, y, width, align='LEFT', color=None, rot=0.0, z=0.1):
    """1987 Microsoft logo (SVG). x = left/centre/right edge per align, y = bottom."""
    h = width / svg_aspect("mslogo")
    cx = x + width / 2 if align == 'LEFT' else (x - width / 2 if align == 'RIGHT' else x)
    svg(sc, "mslogo", cx, y + h / 2, width=width, color=color, rot=rot, z=z)
    return h

def barcode(sc, x0, y0, w, h, digits="0 98731 03113 7", z=0.0, label=True, fine=1.0):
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
        text(sc, digits, F_HEL, h * 0.16, x0 + w / 2, y0 - h * 0.15, BLACK, align='CENTER', z=z + 0.02, width=w)

def starburst(sc, cx, cy, ro, ri, n, color, z=0.0):
    rng = random.Random(5)
    pts = []
    for i in range(2 * n):
        r = (ro * rng.uniform(0.94, 1.04)) if i % 2 == 0 else ri
        a = math.pi / 2 + math.pi * i / n
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    poly(sc, pts, color, z)

def lines(sc, x0, y_top, w, n, pitch, th, color=(0.62, 0.62, 0.62), z=0.0, seed=1, ragged=True):
    rng = random.Random(seed)
    for i in range(n):
        ww = w * (rng.uniform(0.55, 0.95) if (ragged and (i % 7 == 6 or rng.random() < 0.15)) else 1.0)
        yy = y_top - i * pitch
        rect(sc, x0, yy - th, x0 + ww, yy, color, z)

# ---------------------------------------------------------------- Windows 3.1 screen captures (vector, 640x480-style pixels)
W31_GREY = (0.753, 0.753, 0.753)
W31_DARK = (0.502, 0.502, 0.502)
W31_NAVY = (0.0, 0.0, 0.502)
W31_TEAL = (0.0, 0.502, 0.502)
W31_WHITE = (1, 1, 1)
W31_BLACK = (0, 0, 0)
W31_YELLOW = (1.0, 1.0, 0.0)

class Shot:
    """Pixel-space drawing (origin top-left, y down) mapped onto a mm rectangle of the art scene."""
    def __init__(self, sc, x0, y_top, w_mm, w_px, h_px, z):
        self.sc, self.x0, self.yt, self.p, self.z = sc, x0, y_top, w_mm / w_px, z
        self.wpx, self.hpx = w_px, h_px
        self.n = 0
    def _z(self):
        self.n += 1
        return self.z + self.n * 2e-5
    def R(self, a, b, c, d, col):
        p = self.p
        rect(self.sc, self.x0 + a * p, self.yt - d * p, self.x0 + c * p, self.yt - b * p, col, self._z())
    def P(self, pts, col):
        p = self.p
        poly(self.sc, [(self.x0 + x * p, self.yt - y * p) for x, y in pts], col, self._z())
    def T(self, s, x, y, size, col=W31_BLACK, font=None, align='LEFT'):
        p = self.p
        text(self.sc, s, font or F_HEL, size * p, self.x0 + x * p, self.yt - y * p, col, align=align, z=self.z + 0.05)
    def bevel(self, a, b, c, d, face=W31_GREY, inset=False):
        hi, lo = (W31_DARK, W31_WHITE) if inset else (W31_WHITE, W31_DARK)
        self.R(a, b, c, d, lo)
        self.R(a, b, c - 1, d - 1, hi)
        self.R(a + 1, b + 1, c - 1, d - 1, face)

    def window(self, a, b, c, d, title, menus=None, active=True, child=False, minmax=True):
        """3.1 window frame; returns client rect."""
        self.R(a, b, c, d, W31_BLACK)
        bw = 3 if child else 4
        self.R(a + 1, b + 1, c - 1, d - 1, W31_GREY)
        self.R(a + bw, b + bw, c - bw, d - bw, W31_BLACK)
        tb = 18
        x0, y0, x1 = a + bw + 1, b + bw + 1, c - bw - 1
        self.R(x0, y0, x1, y0 + tb, W31_NAVY if active else W31_WHITE)
        self.T(title, (x0 + x1) / 2, y0 + 13.5, 12, W31_WHITE if active else W31_BLACK, F_HEL_B, 'CENTER')
        # control-menu box
        self.R(x0, y0, x0 + tb, y0 + tb, W31_GREY)
        self.R(x0 + tb, y0, x0 + tb + 1, y0 + tb, W31_BLACK)
        self.R(x0 + 4, y0 + 8, x0 + tb - 3, y0 + 11, W31_BLACK) if child else None
        self.R(x0 + 3, y0 + 7, x0 + tb - 4, y0 + 10, W31_WHITE)
        self.R(x0 + 4, y0 + 10, x0 + tb - 3, y0 + 11, W31_BLACK)
        if minmax:
            for i, up in ((1, True), (2, False)):
                bx = x1 - i * (tb + 1) + 1
                self.R(bx - 1, y0, bx, y0 + tb, W31_BLACK)
                self.bevel(bx, y0, bx + tb, y0 + tb)
                cx, cy = bx + tb / 2, y0 + tb / 2
                if up:
                    self.P([(cx - 4, cy + 2.5), (cx + 4, cy + 2.5), (cx, cy - 2.5)], W31_BLACK)
                else:
                    self.P([(cx - 4, cy - 2.5), (cx + 4, cy - 2.5), (cx, cy + 2.5)], W31_BLACK)
        y = y0 + tb
        self.R(x0, y, x1, y + 1, W31_BLACK)
        y += 1
        if menus:
            self.R(x0, y, x1, y + 18, W31_WHITE)
            mx = x0 + 6
            for m in menus:
                self.T(m, mx, y + 13, 12, W31_BLACK, F_HEL)
                w = len(m) * 6.6 + 14
                self.R(mx, y + 15, mx + 6.5, y + 16, W31_BLACK)     # mnemonic underline
                mx += w
            y += 18
            self.R(x0, y, x1, y + 1, W31_BLACK)
            y += 1
        return x0, y, x1, d - bw - 1

    # --- 32x32 icons (x,y = top-left)
    def icon(self, kind, x, y):
        R, P = self.R, self.P
        if kind == "filemgr":     # yellow filing cabinet
            R(x + 6, y + 2, x + 26, y + 30, W31_BLACK); R(x + 7, y + 3, x + 25, y + 29, (0.85, 0.75, 0.2))
            for k in range(3):
                R(x + 8, y + 4 + k * 8.5, x + 24, y + 11 + k * 8.5, (1.0, 0.92, 0.4)); R(x + 13, y + 7 + k * 8.5, x + 19, y + 9 + k * 8.5, W31_BLACK)
        elif kind == "control":   # monitor + mouse/clock
            R(x + 3, y + 3, x + 29, y + 22, W31_BLACK); R(x + 4, y + 4, x + 28, y + 21, W31_GREY); R(x + 6, y + 6, x + 26, y + 19, W31_TEAL)
            R(x + 8, y + 8, x + 13, y + 12, (1, 0, 0)); R(x + 15, y + 8, x + 20, y + 12, (0, 0.8, 0)); R(x + 8, y + 13, x + 13, y + 17, (0, 0, 1)); R(x + 15, y + 13, x + 20, y + 17, W31_YELLOW)
            R(x + 9, y + 22, x + 23, y + 28, W31_BLACK); R(x + 10, y + 23, x + 22, y + 27, W31_GREY)
        elif kind == "printmgr":  # printer
            R(x + 9, y + 2, x + 23, y + 14, W31_BLACK); R(x + 10, y + 3, x + 22, y + 14, W31_WHITE)
            R(x + 3, y + 13, x + 29, y + 27, W31_BLACK); R(x + 4, y + 14, x + 28, y + 26, W31_GREY); R(x + 6, y + 21, x + 26, y + 23, W31_DARK); R(x + 23, y + 16, x + 26, y + 18, (0, 0.8, 0))
        elif kind == "clipbrd":   # clipboard
            R(x + 6, y + 3, x + 26, y + 31, W31_BLACK); R(x + 7, y + 4, x + 25, y + 30, (0.6, 0.4, 0.15)); R(x + 9, y + 8, x + 23, y + 28, W31_WHITE)
            R(x + 12, y + 1, x + 20, y + 7, W31_BLACK); R(x + 13, y + 2, x + 19, y + 6, W31_GREY)
            for k in range(4): R(x + 11, y + 12 + k * 4, x + 21, y + 13 + k * 4, W31_DARK)
        elif kind == "dos":       # MS-DOS prompt
            R(x + 2, y + 4, x + 30, y + 28, W31_BLACK); R(x + 4, y + 6, x + 28, y + 26, (0.0, 0.0, 0.0))
            self.T("MS", x + 16, y + 15, 9, W31_WHITE, F_HEL_B, 'CENTER'); self.T("DOS", x + 16, y + 24, 9, W31_WHITE, F_HEL_B, 'CENTER')
        elif kind == "setup":     # computer with a box
            R(x + 2, y + 6, x + 22, y + 22, W31_BLACK); R(x + 3, y + 7, x + 21, y + 21, W31_GREY); R(x + 5, y + 9, x + 19, y + 19, W31_TEAL)
            R(x + 16, y + 16, x + 30, y + 30, W31_BLACK); R(x + 17, y + 17, x + 29, y + 29, (0.8, 0.7, 0.4)); R(x + 4, y + 22, x + 16, y + 26, W31_DARK)
        elif kind == "pif":       # PIF tag
            P([(x + 6, y + 6), (x + 24, y + 6), (x + 30, y + 16), (x + 24, y + 26), (x + 6, y + 26)], W31_BLACK)
            P([(x + 7, y + 7), (x + 23.5, y + 7), (x + 28.8, y + 16), (x + 23.5, y + 25), (x + 7, y + 25)], (1.0, 1.0, 0.75))
            self.T("PIF", x + 16, y + 20, 9, W31_BLACK, F_HEL_B, 'CENTER')
        elif kind == "readme":    # Write document
            R(x + 7, y + 2, x + 25, y + 30, W31_BLACK); R(x + 8, y + 3, x + 24, y + 29, W31_WHITE)
            for k in range(6): R(x + 10, y + 7 + k * 3.6, x + 22 - (k % 3) * 2, y + 8 + k * 3.6, W31_BLACK)
            R(x + 18, y + 20, x + 27, y + 31, W31_BLACK); R(x + 19, y + 21, x + 26, y + 30, (0.3, 0.3, 1.0))
        elif kind == "group":     # minimised program group
            R(x + 4, y + 6, x + 28, y + 28, W31_BLACK); R(x + 5, y + 7, x + 27, y + 27, W31_WHITE); R(x + 5, y + 7, x + 27, y + 11, W31_NAVY)
            for r in range(2):
                for c in range(3):
                    R(x + 8 + c * 6.5, y + 14 + r * 6, x + 12 + c * 6.5, y + 18 + r * 6, ((0.9, 0.2, 0.2), (0.2, 0.6, 0.2), (0.2, 0.3, 0.9))[c])

    def label(self, s, cx, y):
        self.T(s, cx, y, 10.5, W31_BLACK, F_HEL, 'CENTER')

    def folder(self, x, y, open_=False, sel=False):
        self.P([(x, y + 2), (x + 5, y + 2), (x + 6, y), (x + 15, y), (x + 15, y + 11), (x, y + 11)], W31_BLACK)
        self.P([(x + 1, y + 3), (x + 5.5, y + 3), (x + 6.5, y + 1), (x + 14, y + 1), (x + 14, y + 10), (x + 1, y + 10)], W31_YELLOW if not sel else (1, 1, 0.5))

def shot_frame(sc, x0, y_top, w_mm, h_mm, z):
    rect(sc, x0 + 1.4, y_top - h_mm - 1.4, x0 + w_mm + 1.4, y_top - 1.4, (0.62, 0.62, 0.62), z - 0.004)
    rect(sc, x0 - 0.35, y_top - h_mm - 0.35, x0 + w_mm + 0.35, y_top + 0.35, (0.12, 0.12, 0.12), z - 0.002)

def shot_progman(sc, x0, y_top, w_mm, z=0.0):
    WP, HP = 560, 372
    shot_frame(sc, x0, y_top, w_mm, w_mm * HP / WP, z)
    s = Shot(sc, x0, y_top, w_mm, WP, HP, z)
    s.R(0, 0, WP, HP, W31_TEAL)
    ca, cb, cc, cd = s.window(0, 0, WP, HP, "Program Manager", ["File", "Options", "Window", "Help"], active=False)
    s.R(ca, cb, cc, cd, W31_WHITE)
    # Main group window
    ga, gb, gc, gd = s.window(ca + 10, cb + 10, ca + 430, cb + 222, "Main", None, active=True, child=True)
    s.R(ga, gb, gc, gd, W31_WHITE)
    icons = [("filemgr", "File Manager"), ("control", "Control Panel"), ("printmgr", "Print Manager"), ("clipbrd", "Clipboard Viewer"),
             ("dos", "MS-DOS Prompt"), ("setup", "Windows Setup"), ("pif", "PIF Editor"), ("readme", "Read Me")]
    for i, (k, lab) in enumerate(icons):
        r, c = divmod(i, 4)
        cx = ga + 52 + c * 100
        iy = gb + 14 + r * 78
        s.icon(k, cx - 16, iy)
        if i == 0:
            s.R(cx - 40, iy + 36, cx + 40, iy + 51, W31_NAVY)
            s.T(lab, cx, iy + 47, 10.5, W31_WHITE, F_HEL, 'CENTER')
        else:
            s.label(lab, cx, iy + 47)
    # minimised groups along the bottom
    for i, lab in enumerate(("Accessories", "Games", "StartUp", "Applications")):
        cx = ca + 44 + i * 92
        s.icon("group", cx - 16, cd - 58)
        s.label(lab, cx, cd - 14)

def shot_filemgr(sc, x0, y_top, w_mm, z=0.0):
    WP, HP = 600, 400
    shot_frame(sc, x0, y_top, w_mm, w_mm * HP / WP, z)
    s = Shot(sc, x0, y_top, w_mm, WP, HP, z)
    ca, cb, cc, cd = s.window(0, 0, WP, HP, "File Manager",
                              ["File", "Disk", "Tree", "View", "Options", "Tools", "Window", "Help"], active=True)
    s.R(ca, cb, cc, cd, W31_GREY)
    # directory child window (maximised look)
    da, db, dc, dd = s.window(ca + 4, cb + 4, cc - 4, cd - 24, "C:\\WINDOWS\\*.* - [MS-DOS_5]", None, active=False, child=True)
    s.R(da, db, dc, dd, W31_WHITE)
    # drive bar
    for i, d in enumerate("abc"):
        x = da + 8 + i * 44
        if d == "c":
            s.R(x - 3, db + 3, x + 34, db + 21, W31_BLACK); s.R(x - 2, db + 4, x + 33, db + 20, W31_WHITE)
        s.R(x, db + 7, x + 18, db + 17, W31_BLACK); s.R(x + 1, db + 8, x + 17, db + 16, W31_GREY)
        s.R(x + 3, db + 13, x + 15, db + 14, W31_DARK if d != "c" else (0, 0.7, 0))
        s.T(d, x + 22, db + 16, 11, W31_BLACK, F_HEL_B)
    s.T("C: [MS-DOS_5]", da + 150, db + 16, 11, W31_BLACK, F_HEL_B)
    s.R(da, db + 24, dc, db + 25, W31_BLACK)
    split = da + 200
    s.R(split, db + 25, split + 3, dd, W31_GREY)
    s.R(split - 1, db + 25, split, dd, W31_BLACK); s.R(split + 3, db + 25, split + 4, dd, W31_BLACK)
    # tree
    tree = [(0, "c:\\", True), (1, "dos", False), (1, "temp", False), (1, "utils", False), (1, "windows", True),
            (2, "msapps", False), (2, "system", False), (1, "wordproc", False)]
    for i, (lvl, name, op) in enumerate(tree):
        y = db + 34 + i * 19
        x = da + 8 + lvl * 18
        if lvl:
            s.R(x - 10, y + 5, x - 2, y + 6, W31_BLACK)
            s.R(x - 10, y - 13, x - 9, y + 6, W31_BLACK)
        s.folder(x, y, open_=op)
        if name == "windows":
            s.R(x + 18, y - 2, x + 22 + len(name) * 6.4, y + 13, W31_NAVY)
            s.T(name, x + 20, y + 9, 11, W31_WHITE)
        else:
            s.T(name, x + 20, y + 9, 11, W31_BLACK)
    # file list (two columns)
    files = ["msapps", "system", "accessor.grp", "calc.exe", "calendar.exe", "cardfile.exe", "clipbrd.exe",
             "clock.exe", "control.exe", "main.grp", "notepad.exe", "pbrush.exe", "printman.exe", "progman.exe",
             "readme.wri", "sol.exe", "sysedit.exe", "win.ini", "winfile.exe", "write.exe"]
    for i, f in enumerate(files):
        col, row = divmod(i, 10)
        x = split + 14 + col * 150
        y = db + 32 + row * 19
        if i < 2:
            s.folder(x, y)
        elif f.endswith(".exe"):
            s.R(x, y, x + 15, y + 11, W31_BLACK); s.R(x + 1, y + 1, x + 14, y + 10, W31_WHITE); s.R(x + 1, y + 1, x + 14, y + 3, W31_NAVY)
        else:
            s.R(x + 2, y - 1, x + 13, y + 12, W31_BLACK); s.R(x + 3, y, x + 12, y + 11, W31_WHITE)
            for k in range(3):
                s.R(x + 5, y + 3 + k * 2.6, x + 10, y + 3.8 + k * 2.6, W31_BLACK)
        s.T(f, x + 20, y + 9, 11, W31_BLACK)
    # status bar
    s.R(ca, cd - 20, cc, cd, W31_GREY)
    s.bevel(ca + 3, cd - 18, ca + 220, cd - 3, inset=True)
    s.bevel(ca + 225, cd - 18, cc - 3, cd - 3, inset=True)
    s.T("Selected 0 file(s) (0 bytes)", ca + 8, cd - 6.5, 10.5, W31_BLACK)
    s.T("Total 46 file(s) (3,129,844 bytes)", ca + 230, cd - 6.5, 10.5, W31_BLACK)

def bullet_mark(sc, x, baseline, size, xh=0.42, z=0.1):
    """Small filled square centred on the x-height."""
    a = size * 0.30
    cy = baseline + size * xh * 0.5
    rect(sc, x, cy - a / 2, x + a, cy + a / 2, BLACK, z)

# ---------------------------------------------------------------- artwork pages
# Layouts measured from the reference scans (mm on the real face, origin = face centre).
def art_box_front():
    W, H = BW, BH          # ref: photos/ia_307647_front.jpg (0.364 mm/px)
    sc = art_scene("BoxFront", W, H, 1648)
    lockup(sc, -112.5, 141.5, 19, color=LOCKBLUE, mono=True)
    para(sc, 'Package contains 3.5" high-density disks and a coupon for 3.5" low-density disks.',
         F_HEL, 2.8, -80.5, 141.0, 35, (0.22, 0.22, 0.22), line=1.05)
    starburst(sc, 69.5, 98.5, 39.0, 30.5, 15, ORANGE)
    text(sc, "NEW!", F_GAR, 30, 69.0, 85.0, (1, 1, 1), align='CENTER', sx=0.80, width=58)
    flag(sc, -4.0, 12.0, 152)
    wordmark(sc, -112.0, -131.0, 218.0)
    text(sc, "Operating System", F_GAR_I, 7.4, -85.5, -141.0, BLACK)
    text(sc, "Version 3.1", F_GAR_I, 7.4, -31.0, -141.0, BLACK)
    return render_art(sc, "box_front.png")

INTRO = ("he Microsoft® Windows™ operating system version 3.1 makes your personal computer easier "
         "to use and more powerful than ever. It is faster and more reliable, with TrueType fonts, "
         "multimedia support, and drag-and-drop file management, so you spend less time learning and "
         "more time getting your work done!")
BUL1 = [("Easier to use than ever.", ["New File Manager is faster and lets you drag and drop files to copy, move, or print them.",
                                      "Improved Program Manager and Setup make it simple to get started.",
                                      "An online tutorial and Help get you up and running quickly."]),
        ("Better-looking documents.", ["TrueType scalable fonts look the same on screen as they do on paper.",
                                       "Improved printer drivers for virtually any printer."])]
BUL2 = [("More powerful.", ["Object linking and embedding (OLE) lets you combine information from different applications.",
                            "Multimedia extensions support sound boards and CD-ROM drives.",
                            "Faster performance and improved reliability for MS-DOS–based and Windows-based applications."]),
        ("Runs the applications you already use.", ["Thousands of Windows-based applications, plus your existing MS-DOS–based programs."])]
SYSREQ = ["MS-DOS operating system version 3.1 or later",
          "Personal computer with an 80286 processor or higher",
          "1 MB of memory; 2 MB or more recommended",
          'One 3.5" high-density disk drive (3.5" low-density disks available via coupon inside)',
          "Hard disk with 6 MB of available space (10 MB recommended)",
          "EGA, VGA, 8514/A, or compatible video graphics adapter and monitor"]
OPTS = ["Microsoft Mouse or compatible pointing device", "Sound board", "CD-ROM drive", "Hayes or compatible modem"]

def wrapped_lines(sc, body, font, size, width, sx=1.0):
    """Estimate wrapped line count from the single-line width of the text."""
    ob = text(sc, body, font, size, 0, 0, sx=sx)
    d = tdims(sc, ob)
    bpy.data.objects.remove(ob)
    return max(1, math.ceil(d.x * 0.97 / width))

def bullets(sc, x, y, w, groups, head_size=3.5, body_size=3.75):
    for head, items in groups:
        text(sc, head, F_HNC_B, head_size, x, y - head_size * 0.8, BLACK)
        y -= head_size * 1.55
        for it in items:
            bullet_mark(sc, x + 0.3, y - body_size * 0.80, body_size, xh=0.40)
            para(sc, it, F_GAR, body_size, x + 2.6, y, w - 2.6, BLACK, line=0.98)
            y -= wrapped_lines(sc, it, F_GAR, body_size, w - 2.6) * body_size * 1.17 + 0.6
        y -= 2.2
    return y

def art_box_back():
    W, H = BW, BH          # ref: wfw311_package/box_back.jpg (0.153 mm/px)
    sc = art_scene("BoxBack", W, H, 1648)
    colx = 76.0
    rect(sc, colx - 4.0, -H / 2, colx - 3.7, H / 2, (0.55, 0.55, 0.55))
    # intro, drop cap
    text(sc, "T", F_GAR, 17, -106.5, 101.5, BLACK)
    para(sc, INTRO, F_GAR_I, 5.6, -99.0, 116.0, 86, BLACK, line=0.98)
    # screenshots + captions
    shot_progman(sc, -103, 67, 96, z=0.0)
    shot_filemgr(sc, -50, 17, 106, z=0.3)
    para(sc, "Program Manager organizes your applications into groups, so everything you need is just a "
             "double-click away.", F_GAR_I, 3.6, -1, 66, 68, BLACK)
    para(sc, "File Manager makes it easy to organize your files\u2014just drag and drop.", F_GAR_I, 3.6,
         -103, -4, 48, BLACK)
    # feature bullets (two columns)
    bullets(sc, -106, -62, 86, BUL1)
    bullets(sc, -14, -62, 82, BUL2)
    text(sc, "0392 Part No. 31649", F_GAR, 2.7, -106, -H / 2 + 6, BLACK)
    # right column
    x, cw, fs = colx, 37.5, 2.9
    yy = 114.0
    text(sc, "System requirements:", F_HNC_B, 3.3, x, yy, BLACK)
    yy -= 2.5
    for it in SYSREQ:
        bullet_mark(sc, x, yy - fs * 0.80, fs, xh=0.52)
        para(sc, it, F_HN, fs, x + 2.2, yy, cw - 2.2, BLACK, line=0.98, sx=0.84)
        yy -= wrapped_lines(sc, it, F_HN, fs, cw - 2.2, sx=0.84) * fs * 1.17 + 0.5
    yy -= 3.5
    text(sc, "Options:", F_HNC_B, 3.3, x, yy, BLACK)
    yy -= 2.5
    for it in OPTS:
        bullet_mark(sc, x, yy - fs * 0.80, fs, xh=0.52)
        para(sc, it, F_HN, fs, x + 2.2, yy, cw - 2.2, BLACK, line=0.98, sx=0.84)
        yy -= wrapped_lines(sc, it, F_HN, fs, cw - 2.2, sx=0.84) * fs * 1.17 + 0.5
    yy -= 8
    para(sc, "© 1985-1992 Microsoft Corporation. All rights reserved. Made in the United States of America.\n\n"
             "Microsoft and MS-DOS are registered trademarks and Windows and the Windows logo are trademarks of "
             "Microsoft Corporation.\n\nVersion 3.1", F_GAR, 2.4, x, yy, cw, BLACK, line=0.95)
    barcode(sc, x + 2, -H / 2 + 33, 33, 20)
    ms_logo(sc, x + 0.5, -H / 2 + 11, 36)
    return render_art(sc, "box_back.png")

def art_box_spine():
    W, H = BD, BH          # ref: JPN 3/4 photo spine + wfw box_right.jpg
    sc = art_scene("BoxSpine", W, H, 490)
    lockup(sc, -W / 2 + 7, H / 2 - 8, 17)
    L = 128.0
    th = L / svg_aspect("wordmark")
    cx = W / 2 - th / 2 - 5
    wordmark_vertical(sc, cx, H / 2 - 44 - L / 2, L)
    text(sc, "Operating System    Version 3.1", F_GAR_I, 6.4, cx - th / 2 - 3.5, H / 2 - 46, BLACK, rot=-math.pi / 2)
    # middle block (fills the space the JPN box uses for its local-language panel)
    flag(sc, -2.0, -55, 50)
    frame(sc, -W / 2 + 6, -120, W / 2 - 6, -87, 0.35, BLACK)
    text(sc, "Operating System", F_GAR_I, 5.6, 0, -96.5, BLACK, align='CENTER')
    text(sc, "Version 3.1", F_GAR_I, 5.6, 0, -104, BLACK, align='CENTER')
    text(sc, '3.5" high-density disks', F_HEL, 2.8, 0, -111, BLACK, align='CENTER')
    text(sc, 'Coupon for 3.5" low-density disks inside', F_HEL, 2.3, 0, -116, BLACK, align='CENTER')
    ms_logo(sc, 0, -H / 2 + 9, 44, align='CENTER')
    return render_art(sc, "box_spine.png")

def art_box_spine_coa():
    """Left spine: wordmark + Certificate of Authenticity panel. ref: wfw311_package/box_right.jpg"""
    W, H = BD, BH
    sc = art_scene("BoxSpineCOA", W, H, 490)
    L = 100.0
    th = L / svg_aspect("wordmark")
    cx = W / 2 - th / 2 - 8
    top = H / 2 - 10
    wordmark_vertical(sc, cx, top - L / 2, L)
    text(sc, "TM", F_HEL, 1.8, cx - th / 2 + 2.2, top - L - 0.8, BLACK, rot=-math.pi / 2)
    text(sc, "Operating System", F_GAR_I, 6.4, -W / 2 + 9, top - L - 12, BLACK)
    text(sc, "Version 3.1", F_GAR_I, 6.4, -W / 2 + 9, top - L - 21, BLACK)
    # COA panel
    px0, px1, py0, py1 = -W / 2 + 4, W / 2 - 4, -92, 4
    frame(sc, px0, py0, px1, py1, 0.35, BLACK)
    text(sc, "Certification of", F_GAR_I, 7.0, 0, py1 - 10, BLACK, align='CENTER')
    text(sc, "Authenticity", F_GAR_I, 7.0, 0, py1 - 18, BLACK, align='CENTER')
    # hologram disc: dark rim -> silvery-blue rings -> lighter centre
    hx, hy, r = 0, py1 - 41, 17.0
    rings = 14
    for k in range(rings):
        t = k / (rings - 1)
        rr = r * (1 - 0.92 * t)
        c = (0.28 + 0.50 * t, 0.32 + 0.50 * t, 0.42 + 0.48 * t)
        circle(sc, hx, hy, rr, c, z=0.01 + k * 0.001, n=64)
    for k in range(28):     # ring of blue 'petals'
        a = 2 * math.pi * k / 28
        circle(sc, hx + r * 0.80 * math.cos(a), hy + r * 0.80 * math.sin(a), r * 0.075,
               (0.25, 0.55, 0.95) if k % 2 else (0.55, 0.80, 1.0), z=0.03, n=12)
    svg(sc, "flatflag", hx + r * 0.05, hy + r * 0.22, width=r * 0.85, color=(0.12, 0.25, 0.60), z=0.04)
    text(sc, "MICROSOFT®", F_GAR, r * 0.17, hx, hy - r * 0.38, (0.12, 0.20, 0.45), align='CENTER', z=0.05)
    text(sc, "WINDOWS", F_GAR, r * 0.17, hx, hy - r * 0.56, (0.12, 0.20, 0.45), align='CENTER', z=0.05)
    # patterned sticker
    sx0, sx1, sy0, sy1 = -15, 15, hy - r - 13, hy - r - 3
    rect(sc, sx0, sy0, sx1, sy1, (0.86, 0.87, 0.89), z=0.02)
    frame(sc, sx0, sy0, sx1, sy1, 0.2, (0.6, 0.6, 0.65), z=0.03)
    for k in range(4):
        text(sc, "WINDOWS. MICROSOFT. WIND" if k % 2 else "MICROSOFT. WINDOWS. MICR", F_GAR_B, 1.9, sx0 + 0.6,
             sy1 - 2.3 - k * 2.3, (0.45, 0.47, 0.55), z=0.04, width=sx1 - sx0 - 1.2)
    para(sc, "This hologram and sticker are your assurance of genuine Microsoft software and the quality you "
             "expect from Microsoft. If you believe this product may be counterfeit, please contact Microsoft "
             "or your local Microsoft subsidiary.", F_GAR, 2.75, px0 + 2.5, sy0 - 3, px1 - px0 - 5, BLACK,
         align='CENTER', line=0.95)
    ms_logo(sc, 0, -H / 2 + 10, 44, align='CENTER')
    return render_art(sc, "box_spine_coa.png")


def art_box_top():
    W, H = BW, BD          # ref: wfw311_package/box_top.jpg (0.153 mm/px)
    sc = art_scene("BoxTop", W, H, 2048)
    lockup(sc, -110.5, 30.5, 20)
    # barcode / product label
    x0, x1, y0, y1 = -81.5, 28.5, -4.5, 29.5
    rect(sc, x0, y0, x1, y1, (0.965, 0.965, 0.955), z=0.0)
    frame(sc, x0, y0, x1, y1, 0.25, (0.78, 0.78, 0.78), z=0.01)
    barcode(sc, x0 + 3, 23.5, 62, 4.5, digits=None, label=False, fine=0.3)
    text(sc, "050-050-310", F_HEL, 2.6, x0 + 9, 20.2, BLACK)
    barcode(sc, x0 + 3, 13.5, 70, 4.5, digits=None, label=False, fine=0.3)
    text(sc, "008650008159500311", F_HEL, 2.6, x0 + 9, 10.2, BLACK)
    for i, ln in enumerate(("WINDOWS 3.1*(3.5)H RETAIL", "MADE IN USA               TEAM:POS12D", "FOR DISTRIBUTION IN USA/CANADA ONLY")):
        text(sc, ln, F_HEL, 2.3, x0 + 3, 6.2 - i * 3.1, BLACK)
    barcode(sc, x1 - 27, 3.0, 22, 12, digits=None, label=False)
    text(sc, "0  98731  03113  7", F_HEL, 2.3, x1 - 16, -2.0, BLACK, align='CENTER')
    w, h = wordmark(sc, 35.5, -4.8, 76.5)
    text(sc, "Operating System   Version 3.1", F_GAR_I, 5.4, 46.0, -15.0, BLACK)
    para(sc, "For distribution in the United States and Canada only.", F_GAR, 3.5, -110.5, -18.0, 50, BLACK)
    return render_art(sc, "box_top.png")

def art_box_bottom():
    W, H = BW, BD
    sc = art_scene("BoxBottom", W, H, 1024)
    ms_logo(sc, 0, 4, 60, align='CENTER')
    text(sc, "Microsoft Corporation  •  One Microsoft Way  •  Redmond, WA 98052-6399", F_HEL, 3.2, 0, -6, (0.2, 0.2, 0.2), align='CENTER')
    text(sc, "Made in USA   0392 Part No. 31649", F_HEL, 3.0, 0, -13, (0.2, 0.2, 0.2), align='CENTER')
    return render_art(sc, "box_bottom.png")

def art_manual_front(fname, title_lines, W, H, res=840):
    """ref: manuals/ug_cover.jpg, gs_cover.jpg"""
    sc = art_scene("Man" + fname, W, H, res)
    if len(title_lines) == 1:
        text(sc, title_lines[0], F_GAR, 16, -W / 2 + 15.5, H / 2 - 24.6, LBLUE, width=W * 0.305, sx=0.92)
    else:
        t = text(sc, title_lines[0], F_GAR, 16, -W / 2 + 7.3, H / 2 - 35.5, LBLUE, width=W * 0.51, sx=0.92)
        text(sc, title_lines[1], F_GAR, t.data.size, -W / 2 + 7.3, H / 2 - 47.3, LBLUE, sx=0.92)
    wordmark(sc, -W / 2 + W * 0.055, -H / 2 + H * 0.040, W * 0.915)
    return render_art(sc, fname)

def art_manual_spine(fname, label, W, H, res):
    sc = art_scene("Spine" + fname, W, H, res)
    s = min(W * 0.36, 6.0)
    if W > 12:
        L = W * 0.62 * svg_aspect("wordmark")
        svg(sc, "wordmark", 0, H / 2 - 10 - L / 2, width=L, rot=-math.pi / 2)
        text(sc, label, F_GAR, s, -s * 0.35, H / 2 - 20 - L, BLACK, rot=-math.pi / 2)
        ms_logo(sc, 0, -H / 2 + 14, W * 0.75, align='CENTER', rot=-math.pi / 2)
    else:
        text(sc, "Microsoft® Windows™   " + label, F_GAR, s, -s * 0.35, H / 2 - 10, BLACK, rot=-math.pi / 2)
    return render_art(sc, fname)

def art_manual_back():
    W, H = UG["W"], UG["H"]
    sc = art_scene("ManBack", W, H, 512)
    ms_logo(sc, W / 2 - 14, -H / 2 + 18, 40, align='RIGHT')
    text(sc, "Part No. 21669   0492", F_HEL, 2.6, W / 2 - 14, -H / 2 + 12, (0.3, 0.3, 0.3), align='RIGHT')
    return render_art(sc, "manual_back.png")

def art_hcl():
    W, H = HCL["W"], HCL["H"]
    sc = art_scene("HCL", W, H, 512)
    text(sc, "Microsoft® Windows™", F_GAR, 7.5, -W / 2 + 10, H / 2 - 22, LBLUE)
    text(sc, "Hardware Compatibility List", F_GAR, 9.0, -W / 2 + 10, H / 2 - 33, LBLUE, width=W - 22)
    text(sc, "and Driver Library", F_GAR, 7.0, -W / 2 + 10, H / 2 - 42, LBLUE)
    flag(sc, 2, -18, 84)
    ms_logo(sc, W / 2 - 10, -H / 2 + 10, 34, align='RIGHT')
    return render_art(sc, "hcl_front.png")

def art_regcard():
    W, H = REG["W"], REG["H"]
    sc = art_scene("Reg", W, H, 1024)
    lockup(sc, -W / 2 + 8, H / 2 - 6, 15)
    text(sc, "Microsoft Windows Registration Card", F_GAR_B, 7.5, -W / 2 + 34, H / 2 - 15, BLACK)
    text(sc, "Register today to receive product updates and support information.", F_GAR_I, 3.8, -W / 2 + 34, H / 2 - 22, (0.25, 0.25, 0.25))
    yy = H / 2 - 40
    for lab in ("Name", "Title", "Company", "Address", "City / State / ZIP", "Phone"):
        text(sc, lab, F_HEL, 3.0, -W / 2 + 10, yy + 1.0, (0.2, 0.2, 0.2))
        rect(sc, -W / 2 + 40, yy, W / 2 - 60, yy + 0.3, (0.3, 0.3, 0.3))
        yy -= 9
    x = W / 2 - 52
    text(sc, "Where did you buy it?", F_HEL_B, 2.8, x, H / 2 - 40, BLACK)
    yy = H / 2 - 47
    for lab in ("Computer store", "Software store", "Mail order", "Came with computer", "Other"):
        frame(sc, x, yy, x + 3, yy + 3, 0.3, BLACK)
        text(sc, lab, F_HEL, 2.7, x + 5, yy + 0.4, BLACK)
        yy -= 6
    text(sc, "Product: Microsoft Windows version 3.1     Serial No. ______________", F_HEL, 2.8, -W / 2 + 10, -H / 2 + 8, BLACK)
    ms_logo(sc, W / 2 - 8, -H / 2 + 7, 26, align='RIGHT')
    return render_art(sc, "regcard_front.png")

def art_regcard_back():
    W, H = REG["W"], REG["H"]
    sc = art_scene("RegB", W, H, 512)
    text(sc, "BUSINESS REPLY MAIL", F_HEL_B, 7, -W / 2 + 12, 22, BLACK)
    text(sc, "FIRST CLASS MAIL   PERMIT NO. 108   REDMOND, WA", F_HEL, 3.2, -W / 2 + 12, 14, BLACK)
    text(sc, "POSTAGE WILL BE PAID BY ADDRESSEE", F_HEL_B, 3.0, -W / 2 + 12, 6, BLACK)
    for i, ln in enumerate(("Microsoft Corporation", "Windows Registration", "One Microsoft Way", "Redmond, WA 98052-9953")):
        text(sc, ln, F_HEL, 3.8, -W / 2 + 40, -8 - i * 6, BLACK)
    for i in range(6):
        rect(sc, W / 2 - 46, 20 - i * 4, W / 2 - 8, 22 - i * 4, BLACK)
    frame(sc, W / 2 - 34, H / 2 - 34, W / 2 - 8, H / 2 - 8, 0.4, BLACK)
    para(sc, "NO POSTAGE\nNECESSARY\nIF MAILED\nIN THE\nUNITED STATES", F_HEL_B, 2.4, W / 2 - 32, H / 2 - 11, 22, BLACK, align='CENTER')
    rng = random.Random(9)
    x = -W / 2 + 40
    while x < W / 2 - 40:
        rect(sc, x, -H / 2 + 8, x + 0.6, -H / 2 + 8 + rng.choice((1.6, 3.6)), BLACK)
        x += 1.6
    return render_art(sc, "regcard_back.png")

def art_coupon():
    W, H = CPN["W"], CPN["H"]
    sc = art_scene("Cpn", W, H, 768)
    x = -W / 2 + 4
    while x < W / 2 - 6:
        rect(sc, x, H / 2 - 4.6, x + 3, H / 2 - 4, BLACK); rect(sc, x, -H / 2 + 4, x + 3, -H / 2 + 4.6, BLACK)
        x += 5
    yv = -H / 2 + 4
    while yv < H / 2 - 6:
        rect(sc, -W / 2 + 4, yv, -W / 2 + 4.6, yv + 3, BLACK); rect(sc, W / 2 - 4.6, yv, W / 2 - 4, yv + 3, BLACK)
        yv += 5
    rect(sc, -W / 2 + 8, H / 2 - 26, W / 2 - 8, H / 2 - 9, ORANGE)
    text(sc, '3.5" Low-Density Disk Coupon', F_GAR_B, 8, 0, H / 2 - 20, (1, 1, 1), align='CENTER', width=W - 26)
    para(sc, "If your computer has a 3.5\" low-density (720K) disk drive, return this coupon to receive "
             "Microsoft Windows version 3.1 on 3.5\" low-density disks.", F_GAR, 3.8, -W / 2 + 10, H / 2 - 30, W - 20, BLACK)
    yy = -H / 2 + 34
    for lab in ("Name", "Address", "City / State / ZIP"):
        text(sc, lab, F_HEL, 2.8, -W / 2 + 10, yy + 0.8, (0.2, 0.2, 0.2))
        rect(sc, -W / 2 + 38, yy, W / 2 - 10, yy + 0.3, (0.3, 0.3, 0.3))
        yy -= 8
    ms_logo(sc, W / 2 - 10, -H / 2 + 8, 28, align='RIGHT')
    return render_art(sc, "coupon.png")

MANILA = (0.93, 0.87, 0.70)
SEAL = (0.0, 12.0, 10.0)   # seal sticker centre x,z and radius in packet-local mm
FLAP_Z0, FLAP_Z1 = 8.0, PK["H"] / 2 + PK["P"]

def seal(sc, cx, cy, r):
    circle(sc, cx, cy, r, (0.15, 0.30, 0.70), z=0.3)
    circle(sc, cx, cy, r * 0.80, (1, 1, 1), z=0.31)
    circle(sc, cx, cy, r * 0.72, (0.82, 0.12, 0.10), z=0.32)
    text(sc, "SEALED", F_HEL_B, r * 0.32, cx, cy - r * 0.05, (1, 1, 1), align='CENTER', z=0.4)
    ms_logo(sc, cx, cy - r * 0.45, r * 1.0, align='CENTER', color=(1, 1, 1), z=0.4)

def art_env_front():
    W, H = PK["W"], PK["H"]
    sc = art_scene("EnvF", W, H, 1024, bg=MANILA)
    text(sc, "IMPORTANT — READ BEFORE OPENING", F_HEL_B, 4.2, 0, -12, (0.75, 0.1, 0.08), align='CENTER')
    text(sc, "Microsoft License Agreement", F_GAR_B, 7.5, 0, -21, BLACK, align='CENTER')
    para(sc, "By opening the sealed packet(s) you agree to be bound by the terms of this agreement. If you do not "
             "agree, promptly return the unopened disk package and the accompanying items for a full refund.",
         F_HEL, 2.4, -W / 2 + 12, -24.5, W - 24, (0.25, 0.25, 0.25))
    lines(sc, -W / 2 + 12, -35, W / 2 - 18, 6, 2.4, 0.9, seed=2)
    lines(sc, 6, -35, W / 2 - 18, 6, 2.4, 0.9, seed=3)
    seal(sc, SEAL[0], SEAL[1], SEAL[2])
    return render_art(sc, "envelope_front.png")

def art_env_back():
    W, H = PK["W"], PK["H"]
    sc = art_scene("EnvB", W, H, 1024, bg=MANILA)
    text(sc, "MICROSOFT LICENSE AGREEMENT", F_HEL_B, 4.0, 0, H / 2 - 14, BLACK, align='CENTER')
    text(sc, "(Single User Products)", F_HEL, 2.8, 0, H / 2 - 19, BLACK, align='CENTER')
    for col, x0 in enumerate((-W / 2 + 10, 4)):
        yy = H / 2 - 26
        for blk in range(4):
            rect(sc, x0, yy - 1.4, x0 + 26, yy, (0.35, 0.35, 0.35))
            lines(sc, x0, yy - 3.4, W / 2 - 16, 7, 2.2, 0.8, seed=10 * col + blk)
            yy -= 3.4 + 7 * 2.2 + 2.5
    return render_art(sc, "envelope_back.png")

def art_env_flap():
    W, H = PK["W"], FLAP_Z1 - FLAP_Z0
    zc = (FLAP_Z0 + FLAP_Z1) / 2
    sc = art_scene("EnvFlap", W, H, 1024, bg=(0.91, 0.85, 0.67))
    ms_logo(sc, 0, H / 2 - 16, 48, align='CENTER')
    text(sc, "Disks inside. Do not open until you have read the License Agreement below.", F_HEL, 2.6, 0, H / 2 - 22, (0.2, 0.2, 0.2), align='CENTER')
    seal(sc, SEAL[0], SEAL[1] - zc, SEAL[2])
    return render_art(sc, "envelope_flap.png")

DISK_BG = (0.06, 0.06, 0.065)
def art_disk(back=False):
    W, H = DK["W"], DK["H"]
    sc = art_scene("Disk%s" % back, W, H, 488, bg=DISK_BG)
    m = -1 if back else 1   # mirror x for the back face
    rect(sc, -24, 13, 24, 47, (0.045, 0.045, 0.05))      # shutter recess
    rect(sc, -6, 17, 6, 43, (0.30, 0.20, 0.12), z=0.01)   # media visible through the window
    if not back:
        rect(sc, -36.5, -47, 36.5, 12.5, (0.085, 0.085, 0.09))   # label recess
        poly(sc, [(-41, 36), (-38, 41), (-35, 36)], (0.18, 0.18, 0.19), z=0.01)   # insertion arrow
        rect(sc, -38.8, 28, -37.2, 36, (0.18, 0.18, 0.19), z=0.01)
        text(sc, "HD", F_HEL_B, 4.0, 38.5, 36, (0.13, 0.13, 0.14), align='CENTER', z=0.02)
    else:
        circle(sc, 0, -2, 14.5, (0.045, 0.045, 0.05), z=0.01)
    wx = -40 * m
    rect(sc, wx - 2.5, -45, wx + 2.5, -37, (0.0, 0.0, 0.0), z=0.02)
    rect(sc, wx - 2.2, -44.7, wx + 2.2, -41, (0.30, 0.30, 0.32), z=0.03)
    hx = 40 * m
    rect(sc, hx - 2.2, -45, hx + 2.2, -40.6, (0.0, 0.0, 0.0), z=0.02)
    return render_art(sc, "disk_back.png" if back else "disk_front.png")

LABEL = dict(W=70.0, H=58.0)
LABEL_PAPER = (0.93, 0.93, 0.91)
def art_label(n):
    """ref: photos/ia_Windows_3.1_Floppy_Disks.jpeg"""
    W, H = LABEL["W"], LABEL["H"]
    sc = art_scene("Label%d" % n, W, H, 1024, bg=LABEL_PAPER)
    ink = (0.0, 0.0, 0.0)
    # vertical side strip: 'Microsoft(R) Windows(TM)' Garamond + 'Operating System' small italic, reading upward
    t = text(sc, "Microsoft® Windows™", F_GAR, 5.0, -W / 2 + 7.2, -H / 2 + 6, ink, rot=math.pi / 2)
    text(sc, "Operating System", F_GAR_I, 3.3, -W / 2 + 11.2, -H / 2 + 6, ink, rot=math.pi / 2)
    ms_logo(sc, W / 2 - 3.5, H / 2 - 11.5, 33, align='RIGHT', color=ink)
    x = -W / 2 + 16.5
    text(sc, "Disk %d" % n, F_HEL_B, 4.6, x, H / 2 - 19.5, ink)
    text(sc, "Windows Series", F_HEL, 3.3, x, H / 2 - 25.5, ink)
    text(sc, "Disk format: High-density (1.44MB)", F_HEL, 3.3, x, H / 2 - 29.6, ink)
    text(sc, "Version 3.1", F_HEL, 3.3, x, H / 2 - 33.7, ink)
    if n == 1:
        yy = H / 2 - 38.8
        for ln in ("Setup instructions:", "1. Insert this disk in drive A.", "2. Type a: and press ENTER.", "3. Type setup and press ENTER."):
            text(sc, ln, F_HEL, 2.6, x, yy, ink)
            yy -= 3.0
    for i, ln in enumerate(("\u00a9 1985-1992 Microsoft Corporation.", "All rights reserved.", "U.S. Patent No. 4974159.")):
        text(sc, ln, F_HEL, 2.2, W / 2 - 3.5, -H / 2 + 7.3 - i * 2.75, ink, align='RIGHT')
    return render_art(sc, "disk_label_%d.png" % n)

# ================================================================ main
reset()
main = bpy.context.scene
main.name = "Main"
main.unit_settings.system = 'METRIC'

load_svgs()
ART = {}
ART["front"] = art_box_front()
ART["back"] = art_box_back()
ART["spine"] = art_box_spine()
ART["spine_coa"] = art_box_spine_coa()
ART["top"] = art_box_top()
ART["bottom"] = art_box_bottom()
ART["ug_front"] = art_manual_front("ug_front.png", ["User's Guide"], UG["W"], UG["H"])
ART["gs_front"] = art_manual_front("gs_front.png", ["Getting Started with", "Microsoft Windows"], GS["W"], GS["H"])
ART["ug_spine"] = art_manual_spine("ug_spine.png", "User's Guide", UG["T"], UG["H"], 128)
ART["gs_spine"] = art_manual_spine("gs_spine.png", "Getting Started", GS["T"], GS["H"], 64)
ART["man_back"] = art_manual_back()
ART["hcl"] = art_hcl()
ART["reg"] = art_regcard()
ART["reg_back"] = art_regcard_back()
ART["cpn"] = art_coupon()
ART["env_f"] = art_env_front()
ART["env_b"] = art_env_back()
ART["env_flap"] = art_env_flap()
ART["disk_f"] = art_disk(False)
ART["disk_b"] = art_disk(True)
for n in range(1, 7):
    ART["label%d" % n] = art_label(n)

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
CHIP = srgb((0.50, 0.44, 0.36))
M_CHIP = principled("Board_Chipboard_Inside", CHIP, 0, 0.92)
M_WHITE = principled("Board_White", srgb((0.93, 0.93, 0.91)), 0, 0.65)
M_FRONT = principled("Box_Front", (1, 1, 1), 0, 0.65, ART["front"])
M_BACK = principled("Box_Back", (1, 1, 1), 0, 0.65, ART["back"])
M_SPINE = principled("Box_Spine", (1, 1, 1), 0, 0.65, ART["spine"])
M_SPINE_COA = principled("Box_Spine_COA", (1, 1, 1), 0, 0.65, ART["spine_coa"])
M_TOP = principled("Box_Top", (1, 1, 1), 0, 0.65, ART["top"])
M_BOTTOM = principled("Box_Bottom", (1, 1, 1), 0, 0.65, ART["bottom"])
M_INSERT = principled("Insert_Chipboard", srgb((0.55, 0.49, 0.40)), 0, 0.95)
M_COVER = principled("Manual_CoverWhite", srgb((0.94, 0.94, 0.92)), 0, 0.6)
M_PAGES = principled("Manual_PageEdges", srgb((0.93, 0.91, 0.84)), 0, 0.85)
M_UGF = principled("UsersGuide_Front", (1, 1, 1), 0, 0.6, ART["ug_front"])
M_UGS = principled("UsersGuide_Spine", (1, 1, 1), 0, 0.6, ART["ug_spine"])
M_GSF = principled("GettingStarted_Front", (1, 1, 1), 0, 0.6, ART["gs_front"])
M_GSS = principled("GettingStarted_Spine", (1, 1, 1), 0, 0.6, ART["gs_spine"])
M_MANB = principled("Manual_Back", (1, 1, 1), 0, 0.6, ART["man_back"])
M_HCL = principled("HCL_Front", (1, 1, 1), 0, 0.65, ART["hcl"])
M_REG = principled("RegCard_Front", (1, 1, 1), 0, 0.6, ART["reg"])
M_REGB = principled("RegCard_Back", (1, 1, 1), 0, 0.6, ART["reg_back"])
M_CPN = principled("Coupon_Front", (1, 1, 1), 0, 0.6, ART["cpn"])
M_PAPER = principled("Paper_White", srgb((0.95, 0.95, 0.93)), 0, 0.7)
M_MANILA = principled("Envelope_Paper", srgb(MANILA), 0, 0.75)
M_ENVF = principled("Envelope_Front", (1, 1, 1), 0, 0.7, ART["env_f"])
M_ENVB = principled("Envelope_Back", (1, 1, 1), 0, 0.7, ART["env_b"])
M_FLAP = principled("Envelope_Flap", (1, 1, 1), 0, 0.7, ART["env_flap"])
M_PLASTIC = principled("Disk_Plastic", srgb(DISK_BG), 0, 0.45)
M_DISKF = principled("Disk_Front", (1, 1, 1), 0, 0.65, ART["disk_f"])
M_DISKB = principled("Disk_Back", (1, 1, 1), 0, 0.65, ART["disk_b"])
M_METAL = principled("Disk_Metal", (0.78, 0.78, 0.80), 1.0, 0.28, spec=0.5)
M_LABELS = [principled("Disk_%d_Label" % n, (0.82, 0.82, 0.82), 0, 0.8, ART["label%d" % n], spec=0.15) for n in range(1, 7)]
for _m in M_LABELS:   # multiply the texture by 0.82 so the white paper does not clip and thin the type
    _b = _m.node_tree.nodes.get("Principled BSDF"); _t = [n for n in _m.node_tree.nodes if n.type == "TEX_IMAGE"][0]
    _mix = _m.node_tree.nodes.new("ShaderNodeMix"); _mix.data_type = "RGBA"; _mix.blend_type = "MULTIPLY"; _mix.inputs[0].default_value = 1.0
    _mix.inputs[7].default_value = (0.82, 0.82, 0.82, 1)
    _m.node_tree.links.new(_t.outputs["Color"], _mix.inputs[6]); _m.node_tree.links.new(_mix.outputs[2], _b.inputs["Base Color"])

EPS = 0.01
parts = []

# ---------------------------------------------------------------- box body (open top), bottom centre at origin
bm = bmesh.new()
box_bm(bm, -BW / 2, BW / 2, -BD / 2, -BD / 2 + T, 0, BH - T)          # front wall
box_bm(bm, -BW / 2, BW / 2, BD / 2 - T, BD / 2, 0, BH - T)            # back wall
box_bm(bm, -BW / 2, -BW / 2 + T, -IY, IY, 0, BH - T)                  # left wall
box_bm(bm, BW / 2 - T, BW / 2, -IY, IY, 0, BH - T)                    # right wall
box_bm(bm, -IX, IX, -IY, IY, 0, T)                                    # bottom
box_rules = [
    rule((0, -1, 0), lambda c: c.y < -BD / 2 + EPS, 1, lambda co: ((co.x + BW / 2) / BW, co.z / BH)),
    rule((0, 1, 0), lambda c: c.y > BD / 2 - EPS, 2, lambda co: ((BW / 2 - co.x) / BW, co.z / BH)),
    rule((-1, 0, 0), lambda c: c.x < -BW / 2 + EPS, 5, lambda co: ((BD / 2 - co.y) / BD, co.z / BH)),
    rule((1, 0, 0), lambda c: c.x > BW / 2 - EPS, 3, lambda co: ((co.y + BD / 2) / BD, co.z / BH)),
    rule((0, 0, -1), lambda c: c.z < EPS, 4, lambda co: ((BW / 2 - co.x) / BW, (co.y + BD / 2) / BD)),
]
box_ob = make_obj("Win31_Box", bm, [M_CHIP, M_FRONT, M_BACK, M_SPINE, M_BOTTOM, M_SPINE_COA], box_rules)
parts.append(box_ob)

# lid: hinge on top back edge; panel reaches to the front; tuck tongue inside the front wall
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
lid = make_obj("Win31_Box_Lid", bm, [M_CHIP, M_TOP, M_WHITE], lid_rules, loc=(0, BD / 2 - T, BH - T), parent=box_ob)
parts.append(lid)

# dust flaps: hinged on the inner top edge of the side walls, folded inward under the lid
DF_W = 58.0
df_y0, df_y1 = -IY + 2 * T + 1.2, IY - 0.6
for side, s in (("L", -1), ("R", 1)):
    bm = bmesh.new()
    x0, x1 = sorted((0.0, -s * DF_W))
    box_bm(bm, x0, x1, df_y0, df_y1, -T, 0)
    df = make_obj("Win31_Box_DustFlap_" + side, bm, [M_CHIP, M_WHITE],
                  [rule((0, 0, 1), lambda c: True, 1, lambda co: (co.x * 0.01, co.y * 0.01))],
                  loc=(s * IX, 0, BH - T), parent=box_ob)
    parts.append(df)

# ---------------------------------------------------------------- insert (chipboard filler)
bm = bmesh.new()
c = 0.3
ix, iy = IX - c, IY - c
box_bm(bm, -ix, ix, -iy, iy, RISER - T, RISER)                     # riser top
box_bm(bm, -ix, ix, -iy, -iy + T, T, RISER - T)                    # riser front
box_bm(bm, -ix, ix, iy - T, iy, T, RISER - T)                      # riser back
box_bm(bm, -ix, -ix + T, -iy + T, iy - T, T, RISER - T)            # riser ends
box_bm(bm, ix - T, ix, -iy + T, iy - T, T, RISER - T)
COL_TOP = 250.0
for s in (-1, 1):
    a, b = sorted((s * 95.5, s * (95.5 + T)))
    box_bm(bm, a, b, -iy, SPACER_Y - 0.1, RISER, COL_TOP)                   # inner wall of side U-spacer
    a, b = sorted((s * (95.5 + T), s * ix))
    box_bm(bm, a, b, -iy, SPACER_Y - 0.1, COL_TOP - T, COL_TOP)             # its top
    box_bm(bm, a, b, -iy, -iy + T, RISER, COL_TOP - T)                      # its front
box_bm(bm, -ix, ix, SPACER_Y, SPACER_Y + T, RISER, COL_TOP)                 # back spacer face
box_bm(bm, -ix, ix, SPACER_Y + T, iy, COL_TOP - T, COL_TOP)                 # back spacer top
ins_c = Vector((0, 0, (T + COL_TOP) / 2))
bmesh.ops.translate(bm, verts=bm.verts, vec=-ins_c)
insert = make_obj("Win31_Insert", bm, [M_INSERT], (), loc=ins_c)
parts.append(insert)

# ---------------------------------------------------------------- manuals / booklets
def book(name, D, front_m, back_m, spine_m, loc, spine_w=0.5, cover=0.35):
    W, H, Tt = D["W"], D["H"], D["T"]
    bm = bmesh.new()
    box_bm(bm, -W / 2 + spine_w, W / 2, -Tt / 2, -Tt / 2 + cover, -H / 2, H / 2)      # front cover
    box_bm(bm, -W / 2 + spine_w, W / 2, Tt / 2 - cover, Tt / 2, -H / 2, H / 2)        # back cover
    box_bm(bm, -W / 2, -W / 2 + spine_w, -Tt / 2, Tt / 2, -H / 2, H / 2)              # spine
    box_bm(bm, -W / 2 + spine_w, W / 2 - 0.05, -Tt / 2 + cover, Tt / 2 - cover, -H / 2 + 0.05, H / 2 - 0.05, mi=4)
    rules = [
        rule((0, -1, 0), lambda c: c.y < -Tt / 2 + EPS, 1, lambda co: ((co.x + W / 2) / W, (co.z + H / 2) / H)),
        rule((0, 1, 0), lambda c: c.y > Tt / 2 - EPS, 2, lambda co: ((W / 2 - co.x) / W, (co.z + H / 2) / H)),
        rule((-1, 0, 0), lambda c: c.x < -W / 2 + EPS, 3, lambda co: ((Tt / 2 - co.y) / Tt, (co.z + H / 2) / H)),
    ]
    return make_obj(name, bm, [M_COVER, front_m, back_m, spine_m, M_PAGES], rules, loc=loc)

zc = lambda D: RISER + D["H"] / 2
parts.append(book("Win31_UsersGuide", UG, M_UGF, M_MANB, M_UGS, (0, STACK["UG"], zc(UG))))
parts.append(book("Win31_GettingStarted", GS, M_GSF, M_MANB, M_GSS, (0, STACK["GS"], zc(GS))))
parts.append(book("Win31_HCL", HCL, M_HCL, M_COVER, M_COVER, (0, STACK["HCL"], zc(HCL)), spine_w=0.2, cover=0.2))

def card(name, D, front_m, back_m, loc):
    W, H, Tt = D["W"], D["H"], D["T"]
    bm = bmesh.new()
    box_bm(bm, -W / 2, W / 2, -Tt / 2, Tt / 2, -H / 2, H / 2)
    rules = [rule((0, -1, 0), lambda c: True, 1, lambda co: ((co.x + W / 2) / W, (co.z + H / 2) / H)),
             rule((0, 1, 0), lambda c: True, 2, lambda co: ((W / 2 - co.x) / W, (co.z + H / 2) / H))]
    return make_obj(name, bm, [M_PAPER, front_m, back_m], rules, loc=loc)

parts.append(card("Win31_RegCard", REG, M_REG, M_REGB, (0, STACK["REG"], zc(REG))))
parts.append(card("Win31_Coupon", CPN, M_CPN, M_PAPER, (-10, STACK["CPN"], zc(CPN))))

# ---------------------------------------------------------------- disk packet (envelope) + flap
PW, PH, PT, P = PK["W"], PK["H"], PK["T"], PK["P"]
bm = bmesh.new()
box_bm(bm, -PW / 2, PW / 2, -PT / 2, -PT / 2 + P, -PH / 2, PH / 2)
box_bm(bm, -PW / 2, PW / 2, PT / 2 - P, PT / 2, -PH / 2, PH / 2)
box_bm(bm, -PW / 2, -PW / 2 + P, -PT / 2 + P, PT / 2 - P, -PH / 2, PH / 2)
box_bm(bm, PW / 2 - P, PW / 2, -PT / 2 + P, PT / 2 - P, -PH / 2, PH / 2)
box_bm(bm, -PW / 2 + P, PW / 2 - P, -PT / 2 + P, PT / 2 - P, -PH / 2, -PH / 2 + P)
pk_rules = [rule((0, -1, 0), lambda c: c.y < -PT / 2 + EPS, 1, lambda co: ((co.x + PW / 2) / PW, (co.z + PH / 2) / PH)),
            rule((0, 1, 0), lambda c: c.y > PT / 2 - EPS, 2, lambda co: ((PW / 2 - co.x) / PW, (co.z + PH / 2) / PH))]
packet = make_obj("Win31_DiskPacket", bm, [M_MANILA, M_ENVF, M_ENVB], pk_rules, loc=(0, STACK["PK"], RISER + PH / 2))
parts.append(packet)
# flap: origin on the fold (top edge of the back panel); folded over the opening and down the front
bm = bmesh.new()
fy_front = -PT - P          # local y of the flap's outer front face
box_bm(bm, -PW / 2, PW / 2, fy_front, 0, 0, P)                                       # across the top
box_bm(bm, -PW / 2, PW / 2, fy_front, fy_front + P, FLAP_Z0 - PH / 2, 0)              # down the front
fl_rules = [rule((0, -1, 0), lambda c: c.y < fy_front + EPS and c.z < -EPS, 1,
                 lambda co: ((co.x + PW / 2) / PW, (co.z + PH / 2 - FLAP_Z0) / (FLAP_Z1 - FLAP_Z0)))]
flap = make_obj("Win31_DiskPacket_Flap", bm, [M_MANILA, M_FLAP], fl_rules, loc=(0, PT / 2, PH / 2), parent=packet)
parts.append(flap)

# ---------------------------------------------------------------- floppy disks (shared body + shutter meshes)
DW, DH, DT = DK["W"], DK["H"], DK["T"]
bm = bmesh.new()
pts = [(-DW / 2, -DH / 2), (DW / 2, -DH / 2), (DW / 2, DH / 2 - 3), (DW / 2 - 3, DH / 2), (-DW / 2, DH / 2)]
prism_bm(bm, pts, -DT / 2, DT / 2)
prism_bm(bm, circle_pts(0, -2, 12.5, 32), DT / 2 - 0.05, DT / 2 + 0.12, mi=3)       # metal hub on the back
prism_bm(bm, circle_pts(0, -2, 4.0, 16), DT / 2 + 0.12, DT / 2 + 0.14, mi=0)        # spindle hole (dark)
disk_rules = [rule((0, -1, 0), lambda c: c.y < -DT / 2 + EPS, 1, lambda co: ((co.x + DW / 2) / DW, (co.z + DH / 2) / DH)),
              rule((0, 1, 0), lambda c: abs(c.y - DT / 2) < EPS, 2, lambda co: ((DW / 2 - co.x) / DW, (co.z + DH / 2) / DH))]
disk_tmp = make_obj("_disk_tmp", bm, [M_PLASTIC, M_DISKF, M_DISKB, M_METAL], disk_rules)
DISK_MESH = disk_tmp.data
DISK_MESH.name = "Win31_Disk"
bpy.data.objects.remove(disk_tmp)
# shutter: U-shaped sheet wrapping the top edge, with windows on both faces
SH_W, SH_H, SH_T = 46.0, 33.0, 0.15
SH_Z = DH / 2 - SH_H / 2
bm = bmesh.new()
wx, wz0, wz1 = 6.0, -SH_H / 2 + 4.0, SH_H / 2 - 4.0
for y0, y1 in ((-DT / 2 - SH_T, -DT / 2), (DT / 2 + 0.0, DT / 2 + SH_T)):
    box_bm(bm, -SH_W / 2, -wx, y0, y1, -SH_H / 2, SH_H / 2)
    box_bm(bm, wx, SH_W / 2, y0, y1, -SH_H / 2, SH_H / 2)
    box_bm(bm, -wx, wx, y0, y1, -SH_H / 2, wz0)
    box_bm(bm, -wx, wx, y0, y1, wz1, SH_H / 2)
box_bm(bm, -SH_W / 2, SH_W / 2, -DT / 2 - SH_T, DT / 2 + SH_T, SH_H / 2, SH_H / 2 + SH_T)
sh_tmp = make_obj("_sh_tmp", bm, [M_METAL])
SHUTTER_MESH = sh_tmp.data
SHUTTER_MESH.name = "Win31_Disk_Shutter"
bpy.data.objects.remove(sh_tmp)

LW, LH = LABEL["W"], LABEL["H"]
LZ = -DH / 2 + 1.0 + LH / 2
disk_slots = []
for k in range(6):
    col, row = divmod(k, 3)
    disk_slots.append((-46.5 + 93 * col, (row - 1) * (DT + 0.32), -PH / 2 + P + 0.3 + DH / 2))
disks = []
for n in range(1, 7):
    dx, dy, dz = disk_slots[n - 1]
    d = make_obj("Win31_Disk_%d" % n, None, None, loc=(dx, dy, dz), parent=packet, mesh=DISK_MESH)
    make_obj("Win31_Disk_%d_Shutter" % n, None, None, loc=(0, 0, SH_Z), parent=d, mesh=SHUTTER_MESH)
    bm = bmesh.new()
    box_bm(bm, -LW / 2, LW / 2, -0.06, 0.06, -LH / 2, LH / 2)
    make_obj("Win31_Disk_%d_Label" % n, bm, [M_PAPER, M_LABELS[n - 1]],
             [rule((0, -1, 0), lambda c: True, 1, lambda co: ((co.x + LW / 2) / LW, (co.z + LH / 2) / LH))],
             loc=(0, -DT / 2 - 0.07, LZ), parent=d)
    disks.append(d)
    parts.append(d)

# ---------------------------------------------------------------- save + export (rest pose)
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, NAME + ".blend"))
bpy.ops.object.select_all(action='DESELECT')
for ob in main.objects:
    if ob.name.startswith("Win31_"):
        ob.select_set(True)
glb = os.path.join(ROOT, NAME + ".glb")
bpy.ops.export_scene.gltf(
    filepath=glb, export_format='GLB', use_selection=True, export_yup=True, export_apply=True,
    export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
    export_draco_position_quantization=16, export_draco_normal_quantization=10,
    export_draco_texcoord_quantization=12, export_image_format='WEBP', export_image_quality=90,
    export_cameras=False, export_lights=False)
print("GLB bytes", os.path.getsize(glb))
__import__("shutil").copyfile(glb, os.path.join(ROOT, "..", "..", "..", "3d-web", "public", NAME + ".glb"))   # the web app's copy (3d-web/public/)

# verify node names / hierarchy from the GLB JSON chunk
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
    print("  NODE %-28s parent=%-22s t=%s mesh=%s scale=%s" % (nd["name"], p, tr, nd.get("mesh"), nd.get("scale", "1")))

# ---------------------------------------------------------------- check renders (temporary transforms, never saved)
engines = [i.identifier for i in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items]
main.render.engine = next(e for e in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT') if e in engines)
try:
    main.eevee.taa_render_samples = 32
except Exception:
    pass
main.render.resolution_x, main.render.resolution_y = 1600, 1100
vts = [i.identifier for i in main.view_settings.bl_rna.properties['view_transform'].enum_items]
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
light("Key", (-0.6, -0.8, 0.9), 40, 0.8)
light("Fill", (0.9, -0.5, 0.4), 14, 1.0)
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

shoot((0.42, -0.85, 0.42), (0, 0, 0.14), 50, os.path.join(REN, "preview.png"))
# back + COA spine (3/4 from back-left)
_rim = bpy.data.objects["Rim"].data
_rim.energy = 7
shoot((-0.55, 0.80, 0.40), (0, 0, 0.14), 50, os.path.join(REN, "back.png"))
_rim.energy = 20

# --- contents layout: open the lid, lay the parts out beside the box
lid.rotation_euler.x = math.radians(-115)
for ob in main.objects:
    if ob.name == "Win31_Box_DustFlap_L":
        ob.rotation_euler.y = math.radians(-100)
    if ob.name == "Win31_Box_DustFlap_R":
        ob.rotation_euler.y = math.radians(100)
flat = Euler((math.radians(-90), 0, 0)).to_matrix().to_4x4()

def lay(name, x, y, th, rz=0.0):
    ob = bpy.data.objects[name]
    ob.matrix_world = Matrix.Translation((x, y, th * MM / 2 + 0.0002)) @ Matrix.Rotation(rz, 4, 'Z') @ flat
lay("Win31_UsersGuide", 0.255, 0.06, UG["T"], 0.05)
lay("Win31_GettingStarted", 0.46, 0.05, GS["T"], -0.04)
lay("Win31_HCL", 0.64, 0.04, HCL["T"], 0.06)
lay("Win31_RegCard", 0.47, -0.17, REG["T"], 0.08)
lay("Win31_Coupon", 0.65, -0.17, CPN["T"], -0.1)
lay("Win31_DiskPacket", 0.24, -0.17, PK["T"], -0.05)
flap.rotation_euler.x = math.radians(-160)
bpy.context.view_layer.update()
for i, d in enumerate(disks):
    d.matrix_world = Matrix.Translation((0.05 + i * 0.105, -0.33, DT * MM / 2 + 0.0002)) @ Matrix.Rotation(0.03 * (i - 2), 4, 'Z') @ flat
bpy.data.objects["Win31_Disk_1_Shutter"].location.x = 0.018
bpy.context.view_layer.update()
shoot((0.36, -1.15, 0.95), (0.34, -0.08, 0.05), 38, os.path.join(REN, "contents.png"))
# Disk 1 close-up (lying flat in the contents layout), camera ~0.5 m away
d1 = bpy.data.objects["Win31_Disk_1"].matrix_world.translation.copy()
shoot(d1 + Vector((0.0, -0.22, 0.45)), d1, 85, os.path.join(REN, "disk_closeup.png"))
print("DONE")
