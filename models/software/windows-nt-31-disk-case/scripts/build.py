"""
Generic 3.5" floppy disk storage case holding the 22 disks of a "Windows NT 3.1 Workstation" set.
Procedural build for Blender 5.x.   Run from the model folder:   blender -b -P scripts/build.py
Optional preview render:  NT31_PREVIEW=/path/to/preview.png blender -b -P scripts/build.py

Outputs: windows-nt-31-disk-case.blend, windows-nt-31-disk-case.glb (Draco, WEBP) + copy in 3d-web/public/,
         textures/*.png (disk faces + 22 labels, drawn in-script with an ortho Workbench "art scene").
The disk body, shutter, face art and label pipeline are copied from ../windows-31-box/scripts/build.py so the
disks match the Windows 3.1 box disks.  Fonts are read from ../windows-31-box/fonts/ (not copied).

Axes (Blender): X = width (left->right seen from the front), -Y = FRONT, Z = up.  glTF is +Y up, so in three.js
the case front faces +Z.  Units: metres in the file (the script works in mm).  Case bottom centre = origin.

LAYOUT: the literal "two rows of 11 side by side, labels to the front" needs ~1 m of width (90 mm disks), so the
case uses the layout real floppy files use: two compartments side by side (left / right), each with 11 file-card
slots front to back, disks standing shutter-up with the label facing the front.  "Rows" are the slot depths:
disk 1 = front-left, disk 2 = front-right, disk 3 = 2nd slot left, ... disk 22 = back-right.  The slot floor is a
staircase that rises toward the back (front disks sit lower).
"""
import bpy, bmesh, math, os, json, struct, shutil
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TEX = os.path.join(ROOT, "textures")
os.makedirs(TEX, exist_ok=True)
NAME = "windows-nt-31-disk-case"
MM = 0.001
FD = os.path.join(ROOT, "..", "windows-31-box", "fonts") + "/"
F_HEL = FD + "Helvetica.ttf"
F_HEL_B = FD + "Helvetica-Bold.ttf"
F_HEL_O = FD + "Helvetica-Oblique.ttf"
F_GAR = FD + "AppleGaramond.ttf"
F_GAR_I = FD + "AppleGaramond-Italic.ttf"

# ---------------------------------------------------------------- layout constants (mm)
DK = dict(W=90.0, H=94.0, T=3.3)          # 3.5" HD floppy
N_DISKS = 22
COLS = 2                                  # compartments side by side (left, right)
SLOTS = N_DISKS // COLS                   # 11 file-card slots per compartment, front -> back
W, D = 200.0, 140.0                       # case outer footprint
WALL = 2.5                                # wall / floor / lid thickness
H_BASE = 62.0                             # base height (disk tops stand ~35-40 mm proud of it)
H_TOTAL = 108.0                           # base + lid
LID_GAP = 0.3                             # gap between base rim and lid rim
PITCH = 10.5                              # slot pitch
SLOT_Y0 = -(SLOTS - 1) * PITCH / 2        # centre of the front slot
STEP = 0.6                                # floor rise per slot toward the back
STEP_Z0 = WALL + 1.0                      # top of the front step
RIB_T, RIB_CLR = 1.2, 0.8                 # slot rib thickness, clearance disk face -> rib
RIB_H = 8.0                               # floor rib height above its step
SIDE_RIB_H = 40.0                         # top of the wall / divider ribs (z)
DIV_T, DIV_H = 2.0, 50.0                  # centre divider
HINGE_Y, HINGE_Z, HINGE_R = D / 2 + 3.0, H_BASE, 2.5
DISK_Z_GAP = 0.3                          # disk bottom above its step
IX, IY = W / 2 - WALL, D / 2 - WALL       # inner half extents
COMP_X = [(-IX + (-DIV_T / 2)) / 2, (IX + DIV_T / 2) / 2]   # compartment centres (x)
assert IX - DIV_T / 2 > DK["W"] + 4, "compartment too narrow"
assert SLOT_Y0 - PITCH / 2 > -IY + 5 and -SLOT_Y0 + PITCH / 2 < IY - 2, "slots do not fit the depth"
assert STEP_Z0 + (SLOTS - 1) * STEP + DISK_Z_GAP + DK["H"] < H_TOTAL - WALL - 1.0, "disks hit the lid"

# ---------------------------------------------------------------- generic helpers (from windows-31-box)
def srgb(c):
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)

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

def prism_x_bm(bm, pts, x0, x1, mi=0):
    """Extruded polygon (pts in YZ) between x0 and x1."""
    a = [bm.verts.new((x0, y, z)) for y, z in pts]
    b = [bm.verts.new((x1, y, z)) for y, z in pts]
    n = len(pts)
    fs = [bm.faces.new(a[::-1]), bm.faces.new(b)]
    for i in range(n):
        j = (i + 1) % n
        fs.append(bm.faces.new([a[i], a[j], b[j], b[i]]))
    for f in fs:
        f.material_index = mi
    return fs

def cyl_x_bm(bm, cy, cz, r, x0, x1, n=20, mi=0):
    return prism_x_bm(bm, [(cy + r * math.cos(2 * math.pi * i / n), cz + r * math.sin(2 * math.pi * i / n)) for i in range(n)], x0, x1, mi)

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
    cam.data.ortho_scale = max(width_mm, height_mm)
    cam.location = (0, 0, 50)
    cam.data.clip_end = 200
    sc.collection.objects.link(cam)
    sc.camera = cam
    poly(sc, [(-width_mm, -height_mm), (width_mm, -height_mm), (width_mm, height_mm), (-width_mm, height_mm)], bg, z=-1)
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

def circle(sc, cx, cy, r, color, z=0.0, n=48):
    return poly(sc, circle_pts(cx, cy, r, n), color, z)

def text(sc, body, font, size, x, y, color=(0, 0, 0), align='LEFT', z=0.1, rot=0.0, sx=1.0):
    cu = bpy.data.curves.new("t", 'FONT')
    cu.body = body
    cu.font = bpy.data.fonts.load(font, check_existing=True)
    cu.size = size
    cu.align_x = align
    cu.align_y = 'BOTTOM_BASELINE'
    ob = bpy.data.objects.new("t", cu)
    cu.materials.append(flat_mat(color))
    sc.collection.objects.link(ob)
    ob.scale = (sx, 1, 1)
    ob.location = (x, y, z)
    ob.rotation_euler = (0, 0, rot)
    return ob

def render_art(sc, fname):
    path = os.path.join(TEX, fname)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True, scene=sc.name)
    return path

# ---------------------------------------------------------------- disk face art (same as windows-31-box)
DISK_BG = (0.06, 0.06, 0.065)
def art_disk(back=False):
    Wd, Hd = DK["W"], DK["H"]
    sc = art_scene("Disk%s" % back, Wd, Hd, 488, bg=DISK_BG)
    m = -1 if back else 1
    rect(sc, -24, 13, 24, 47, (0.045, 0.045, 0.05))
    rect(sc, -6, 17, 6, 43, (0.30, 0.20, 0.12), z=0.01)
    if not back:
        rect(sc, -36.5, -47, 36.5, 12.5, (0.085, 0.085, 0.09))
        poly(sc, [(-41, 36), (-38, 41), (-35, 36)], (0.18, 0.18, 0.19), z=0.01)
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

# ---------------------------------------------------------------- generic NT 3.1 label (placeholder art)
LABEL = dict(W=70.0, H=58.0)
LABEL_PAPER = (0.95, 0.95, 0.93)
BAND = (0.12, 0.30, 0.56)                 # coloured band on the shutter side of the label
def art_label(n):
    LW_, LH_ = LABEL["W"], LABEL["H"]
    sc = art_scene("Label%d" % n, LW_, LH_, 640, bg=LABEL_PAPER)
    ink, grey, white = (0.05, 0.05, 0.06), (0.55, 0.55, 0.56), (1, 1, 1)
    top = LH_ / 2
    rect(sc, -LW_ / 2, top - 11.0, LW_ / 2, top, BAND)
    text(sc, "Microsoft® Windows NT™", F_HEL_B, 4.2, -LW_ / 2 + 3.5, top - 7.2, white, z=0.05)
    x = -LW_ / 2 + 3.5
    text(sc, "Disk %d" % n, F_HEL_B, 7.0, x, top - 20.5, ink)
    text(sc, "of %d" % N_DISKS, F_HEL, 3.6, x + (18.0 if n >= 10 else 14.0), top - 20.5, ink)
    text(sc, "Workstation", F_GAR_I, 5.0, LW_ / 2 - 3.5, top - 20.5, ink, align='RIGHT')
    rect(sc, x, top - 23.4, LW_ / 2 - 3.5, top - 22.9, ink, z=0.02)
    text(sc, "Operating System  Version 3.1", F_HEL, 3.1, x, top - 28.0, ink)
    text(sc, "3.5\" High-density (1.44 MB)", F_HEL, 3.1, x, top - 32.0, ink)
    yy = top - 36.5
    if n == 1:
        for ln in ("Setup Disk", "Insert this disk in drive A:", "and type a:\\setup"):
            text(sc, ln, F_HEL_O if ln != "Setup Disk" else F_HEL_B, 2.7, x, yy, ink)
            yy -= 3.2
    else:
        for i in range(3):     # dark text-line pattern
            rect(sc, x, yy, x + (52 - 9 * i), yy + 0.9, grey, z=0.02)
            yy -= 3.2
    for i, ln in enumerate(("\u00a9 1985-1993 Microsoft Corporation. All rights reserved.", "Part No. 000-000-000  (generic)")):
        text(sc, ln, F_HEL, 2.0, LW_ / 2 - 3.5, -LH_ / 2 + 5.4 - i * 2.6, ink, align='RIGHT')
    return render_art(sc, "disk_label_%d.png" % n)

# ================================================================ main
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0    # no .blend1 backups
main = bpy.context.scene
main.name = "Main"
main.unit_settings.system = 'METRIC'

ART = {"disk_f": art_disk(False), "disk_b": art_disk(True)}
for n in range(1, N_DISKS + 1):
    ART["label%d" % n] = art_label(n)
for s in list(bpy.data.scenes):
    if s.name.startswith("Art"):
        for o in list(s.collection.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.scenes.remove(s)
for c in list(bpy.data.curves):
    bpy.data.curves.remove(c)
for m in list(bpy.data.meshes):
    bpy.data.meshes.remove(m)
for m in list(bpy.data.materials):
    bpy.data.materials.remove(m)

# ---------------------------------------------------------------- materials
M_CASE = principled("Case_Plastic_Charcoal", srgb((0.13, 0.13, 0.14)), 0, 0.62, spec=0.35)
M_CASE_IN = principled("Case_Plastic_Inner", srgb((0.17, 0.17, 0.18)), 0, 0.7, spec=0.3)
M_HINGE = principled("Case_Hinge_Pin", (0.62, 0.62, 0.64), 1.0, 0.35, spec=0.5)
M_LID = principled("Case_Lid_Smoke", srgb((0.20, 0.18, 0.16)), 0, 0.12, spec=0.5)
_b = M_LID.node_tree.nodes.get("Principled BSDF")
_b.inputs["Alpha"].default_value = 0.55
for attr, val in (("surface_render_method", 'BLENDED'), ("blend_method", 'BLEND')):
    if hasattr(M_LID, attr):
        try:
            setattr(M_LID, attr, val)
        except Exception:
            pass
M_PLASTIC = principled("Disk_Plastic", srgb(DISK_BG), 0, 0.45)
M_DISKF = principled("Disk_Front", (1, 1, 1), 0, 0.65, ART["disk_f"])
M_DISKB = principled("Disk_Back", (1, 1, 1), 0, 0.65, ART["disk_b"])
M_METAL = principled("Disk_Metal", (0.78, 0.78, 0.80), 1.0, 0.28, spec=0.5)
M_LABELS = [principled("NT31_Disk_%d_Label" % n, (0.82, 0.82, 0.82), 0, 0.8, ART["label%d" % n], spec=0.15)
            for n in range(1, N_DISKS + 1)]
for _m in M_LABELS:   # multiply the texture by 0.82 so the white paper does not clip (as windows-31-box)
    _b = _m.node_tree.nodes.get("Principled BSDF"); _t = [n for n in _m.node_tree.nodes if n.type == "TEX_IMAGE"][0]
    _mix = _m.node_tree.nodes.new("ShaderNodeMix"); _mix.data_type = "RGBA"; _mix.blend_type = "MULTIPLY"; _mix.inputs[0].default_value = 1.0
    _mix.inputs[7].default_value = (0.82, 0.82, 0.82, 1)
    _m.node_tree.links.new(_t.outputs["Color"], _mix.inputs[6]); _m.node_tree.links.new(_mix.outputs[2], _b.inputs["Base Color"])

def evaluated_mesh(ob, name):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    me.name = name
    return me

def shell(name, x0, x1, y0, y1, z0, z1, inner, mats, bevel=1.2):
    """Box minus inner box (real cavity), rounded edges.  inner = (x0,x1,y0,y1,z0,z1)."""
    bm = bmesh.new(); box_bm(bm, x0, x1, y0, y1, z0, z1)
    ob = make_obj(name + "_tmp", bm, mats)
    bm = bmesh.new(); box_bm(bm, *inner)
    cut = make_obj(name + "_cut", bm, mats)
    bv = ob.modifiers.new("bevel", 'BEVEL'); bv.width = bevel * MM; bv.segments = 2; bv.limit_method = 'ANGLE'
    bo = ob.modifiers.new("cut", 'BOOLEAN'); bo.operation = 'DIFFERENCE'; bo.object = cut; bo.solver = 'EXACT'
    bv2 = ob.modifiers.new("bevel_rim", 'BEVEL'); bv2.width = 0.6 * MM; bv2.segments = 1; bv2.limit_method = 'ANGLE'
    cut.hide_render = True
    me = evaluated_mesh(ob, name)
    bpy.data.objects.remove(ob); bpy.data.objects.remove(cut)
    return me

# ---------------------------------------------------------------- base (NT31_Case): shell + fixed inner parts
base_shell = shell("NT31_Case_Shell", -W / 2, W / 2, -D / 2, D / 2, 0, H_BASE,
                   (-IX, IX, -IY, IY, WALL, H_BASE + 10), [M_CASE])
case = bpy.data.objects.new("NT31_Case", base_shell)
main.collection.objects.link(case)

E = 0.5   # embed depth of fixed parts into walls / floor (no coplanar faces)
bm = bmesh.new()
# staircase floor insert: one step per slot, rising toward the back, across the whole inner width
prof = [(-IY - E, WALL - E)]
for k in range(SLOTS):
    zt = STEP_Z0 + k * STEP
    y0 = -IY - E if k == 0 else SLOT_Y0 + (k - 0.5) * PITCH
    y1 = IY + E if k == SLOTS - 1 else SLOT_Y0 + (k + 0.5) * PITCH
    prof += [(y0, zt), (y1, zt)]
prof.append((IY + E, WALL - E))
prism_x_bm(bm, prof, -IX - E, IX + E, mi=1)
# centre divider
box_bm(bm, -DIV_T / 2, DIV_T / 2, -IY - E, IY + E, WALL, DIV_H, mi=1)
# slot ribs: a pair straddling each disk on the floor and on both side faces of each compartment
for k in range(SLOTS):
    yc = SLOT_Y0 + k * PITCH
    zt = STEP_Z0 + k * STEP
    for s in (-1, 1):
        yr0 = yc + s * (DK["T"] / 2 + RIB_CLR)
        yr1 = yr0 + s * RIB_T
        ya, yb = min(yr0, yr1), max(yr0, yr1)
        for cx in COMP_X:
            hw = (IX - DIV_T / 2) / 2
            box_bm(bm, cx - hw - E, cx + hw + E, ya, yb, zt - E, zt + RIB_H, mi=1)       # floor rib
            # wall ribs are 0.3 mm thinner than the floor ribs so their faces never share a plane
            box_bm(bm, cx - hw - E, cx - hw + 2.5, ya + 0.15, yb - 0.15, zt + RIB_H - E, SIDE_RIB_H, mi=1)
            box_bm(bm, cx + hw - 2.5, cx + hw + E, ya + 0.15, yb - 0.15, zt + RIB_H - E, SIDE_RIB_H, mi=1)
# hinge: two base knuckles with their mounting blocks, and a pin through all knuckles
for xa, xb in ((-88, -72), (72, 88)):
    box_bm(bm, xa, xb, D / 2 - E, HINGE_Y, HINGE_Z - 6.0, HINGE_Z - 1.0, mi=0)
    cyl_x_bm(bm, HINGE_Y, HINGE_Z, HINGE_R, xa, xb, mi=0)
cyl_x_bm(bm, HINGE_Y, HINGE_Z, 0.9, -88.6, 88.6, n=12, mi=2)
inner_tmp = make_obj("_inner_tmp", bm, [M_CASE, M_CASE_IN, M_HINGE])
# merge the inner parts into the case mesh
for m in (M_CASE_IN, M_HINGE):
    base_shell.materials.append(m)
me2 = inner_tmp.data
bm = bmesh.new(); bm.from_mesh(base_shell)
bm.from_mesh(me2)   # appends; material indices match (0 case, 1 inner, 2 hinge)
bm.to_mesh(base_shell); bm.free()
bpy.data.objects.remove(inner_tmp); bpy.data.meshes.remove(me2)

# ---------------------------------------------------------------- lid (NT31_Case_Lid): pivot on the hinge line
lid_me = shell("NT31_Case_Lid", -W / 2, W / 2, -D / 2, D / 2, H_BASE + LID_GAP, H_TOTAL,
               (-IX, IX, -IY, IY, H_BASE - 10, H_TOTAL - WALL), [M_LID])
lid_me.transform(Matrix.Translation(Vector((0, -HINGE_Y, -HINGE_Z)) * MM))
lid = bpy.data.objects.new("NT31_Case_Lid", lid_me)
main.collection.objects.link(lid)
lid.parent = case
lid.location = Vector((0, HINGE_Y, HINGE_Z)) * MM
# lid hardware (opaque charcoal): hinge knuckles + mounting blocks, front latch tab
bm = bmesh.new()
for xa, xb in ((-71.5, -56), (56, 71.5)):
    box_bm(bm, xa, xb, D / 2 - E - HINGE_Y, 0, 1.0 + LID_GAP, 6.0 + LID_GAP)
    cyl_x_bm(bm, 0, 0, HINGE_R, xa, xb)
# front latch tab: hangs down in front of the base front wall (0.3 mm clear)
ly0, ly1 = -D / 2 - 2.3 - HINGE_Y, -D / 2 - LID_GAP - HINGE_Y
box_bm(bm, -18, 18, ly0, ly1, H_BASE - 7.0 - HINGE_Z, H_BASE + 6.0 - HINGE_Z)
box_bm(bm, -17.5, 17.5, ly1 - 0.5, -D / 2 + E - HINGE_Y, H_BASE + LID_GAP + 1.0 - HINGE_Z, H_BASE + 5.5 - HINGE_Z)
make_obj("NT31_Case_Lid_Hardware", bm, [M_CASE], parent=lid)

# ---------------------------------------------------------------- floppy disks (shared body + shutter meshes, from windows-31-box)
DW, DH, DT = DK["W"], DK["H"], DK["T"]
EPS = 0.01
bm = bmesh.new()
pts = [(-DW / 2, -DH / 2), (DW / 2, -DH / 2), (DW / 2, DH / 2 - 3), (DW / 2 - 3, DH / 2), (-DW / 2, DH / 2)]
prism_bm(bm, pts, -DT / 2, DT / 2)
prism_bm(bm, circle_pts(0, -2, 12.5, 32), DT / 2 - 0.05, DT / 2 + 0.12, mi=3)       # metal hub on the back
prism_bm(bm, circle_pts(0, -2, 4.0, 16), DT / 2 + 0.12, DT / 2 + 0.14, mi=0)        # spindle hole (dark)
disk_rules = [rule((0, -1, 0), lambda c: c.y < -DT / 2 + EPS, 1, lambda co: ((co.x + DW / 2) / DW, (co.z + DH / 2) / DH)),
              rule((0, 1, 0), lambda c: abs(c.y - DT / 2) < EPS, 2, lambda co: ((DW / 2 - co.x) / DW, (co.z + DH / 2) / DH))]
disk_tmp = make_obj("_disk_tmp", bm, [M_PLASTIC, M_DISKF, M_DISKB, M_METAL], disk_rules)
DISK_MESH = disk_tmp.data
DISK_MESH.name = "NT31_Disk"
bpy.data.objects.remove(disk_tmp)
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
SHUTTER_MESH.name = "NT31_Disk_Shutter"
bpy.data.objects.remove(sh_tmp)

LW, LH = LABEL["W"], LABEL["H"]
LZ = -DH / 2 + 1.0 + LH / 2
disks = []
for n in range(1, N_DISKS + 1):
    k, col = divmod(n - 1, COLS)          # k = slot depth (0 = front), col = 0 left / 1 right
    dz = STEP_Z0 + k * STEP + DISK_Z_GAP + DH / 2
    d = make_obj("NT31_Disk_%d" % n, None, None, loc=(COMP_X[col], SLOT_Y0 + k * PITCH, dz), parent=case, mesh=DISK_MESH)
    make_obj("NT31_Disk_%d_Shutter" % n, None, None, loc=(0, 0, SH_Z), parent=d, mesh=SHUTTER_MESH)
    bm = bmesh.new()
    box_bm(bm, -LW / 2, LW / 2, -0.06, 0.06, -LH / 2, LH / 2)
    # single material so three.js gets one Mesh (not a Group); the paper edges sample a blank margin texel
    lab = make_obj("NT31_Disk_%d_Label" % n, bm, [M_LABELS[n - 1]],
             [rule((0, -1, 0), lambda c: True, 0, lambda co: ((co.x + LW / 2) / LW, (co.z + LH / 2) / LH))],
             loc=(0, -DT / 2 - 0.07, LZ), parent=d)
    for poly_ in lab.data.polygons:
        if poly_.normal.y > -0.99:
            for li in poly_.loop_indices:
                lab.data.uv_layers[0].data[li].uv = (0.02, 0.5)
    disks.append(d)

# ---------------------------------------------------------------- save + export (rest pose: lid closed, disks seated)
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, NAME + ".blend"))
bpy.ops.object.select_all(action='DESELECT')
for ob in main.objects:
    if ob.name.startswith("NT31_"):
        ob.select_set(True)
glb = os.path.join(ROOT, NAME + ".glb")
bpy.ops.export_scene.gltf(
    filepath=glb, export_format='GLB', use_selection=True, export_yup=True, export_apply=True,
    export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
    export_draco_position_quantization=16, export_draco_normal_quantization=10,
    export_draco_texcoord_quantization=12, export_image_format='WEBP', export_image_quality=90,
    export_cameras=False, export_lights=False)
print("GLB bytes", os.path.getsize(glb))
shutil.copyfile(glb, os.path.join(ROOT, "..", "..", "..", "3d-web", "public", NAME + ".glb"))   # the web app's copy

with open(glb, "rb") as f:
    data = f.read()
jlen = struct.unpack_from("<I", data, 12)[0]
gj = json.loads(data[20:20 + jlen])
parent_of = {ch: i for i, nd in enumerate(gj["nodes"]) for ch in nd.get("children", [])}
print("GLB NODES (%d), meshes %d, materials %d, images %d" % (len(gj["nodes"]), len(gj["meshes"]), len(gj["materials"]), len(gj.get("images", []))))
for i, nd in enumerate(gj["nodes"]):
    p = gj["nodes"][parent_of[i]]["name"] if i in parent_of else "-"
    print("  NODE %-26s parent=%-14s t=%s r=%s" % (nd["name"], p, [round(v, 4) for v in nd.get("translation", [0, 0, 0])], nd.get("rotation")))
for m in gj["materials"]:
    if m.get("alphaMode"):
        print("  MAT %s alphaMode=%s" % (m["name"], m["alphaMode"]))

# ---------------------------------------------------------------- optional preview (temporary pose, never saved)
PREVIEW = os.environ.get("NT31_PREVIEW")
if PREVIEW:
    engines = [i.identifier for i in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items]
    main.render.engine = next(e for e in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT') if e in engines)
    try:
        main.eevee.taa_render_samples = 32
    except Exception:
        pass
    main.render.resolution_x, main.render.resolution_y = 1400, 1000
    main.view_settings.view_transform = 'Standard'
    w = bpy.data.worlds.new("W"); w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.6, 0.62, 0.66, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.45
    main.world = w
    bm = bmesh.new(); box_bm(bm, -3000, 3000, -3000, 3000, -2, 0)
    make_obj("Floor", bm, [principled("Floor", (0.30, 0.28, 0.26), 0, 0.85)])
    def light(name, loc, energy, size, target=(0, 0, 0.06)):
        L = bpy.data.objects.new(name, bpy.data.lights.new(name, 'AREA'))
        L.data.energy, L.data.size = energy, size
        L.location = loc
        L.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        main.collection.objects.link(L)
    light("Key", (-0.5, -0.7, 0.8), 30, 0.8); light("Fill", (0.8, -0.4, 0.4), 10, 1.0); light("Rim", (0.3, 0.8, 0.7), 15, 0.8)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); main.collection.objects.link(cam)
    cam.data.clip_start = 0.01; main.camera = cam
    lid.rotation_euler.x = math.radians(-100)
    bpy.data.objects["NT31_Disk_1"].location.z += 0.07
    bpy.data.objects["NT31_Disk_22"].location.z += 0.07
    bpy.context.view_layer.update()
    cam.data.lens = 50
    cam.location = (0.32, -0.62, 0.42)
    cam.rotation_euler = (Vector((0, 0, 0.08)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    main.render.filepath = PREVIEW
    bpy.ops.render.render(write_still=True)
