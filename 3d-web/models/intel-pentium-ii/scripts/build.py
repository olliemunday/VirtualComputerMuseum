"""
Intel Pentium II (Klamath, 233 MHz, SL2HD) in its S.E.C.C. Slot 1 cartridge.
Procedural build for Blender 5.x.  Run:  blender -b -P scripts/build.py

Dimensions (inches -> mm) from the Intel datasheet
  "Pentium II Processor at 233, 266, 300 and 333 MHz", order no. 243335-003,
  section 5 "S.E.C. Cartridge Mechanical Specifications"
  https://datasheets.chipdb.org/Intel/x86/Pentium%20II/24333503.PDF
  Fig.37  overall length (latch to latch) 5.505" = 139.8 mm
          cover length 5.344" = 135.7 mm, thermal plate length 5.255" = 133.5 mm
          key position 3.243" from the cartridge end (= 0.2525 + 2.992 on the substrate)
  Fig.31  overall height 2.473" = 62.8 mm, measured from the bottom of the edge fingers
  Fig.35  latch arm / overall depth 0.647" = 16.4 mm
  Fig.32  thermal plate: 6x dia 0.124" (3.15 mm) holes, 4 slots 0.365" x 0.125" (R0.0625" ends),
          2.110" between slot columns, 0.500"/0.250" hole spacing (hole layout partly interpreted)
  Fig.38-40 substrate 5.000" (127.0 mm) wide, 0.062" (1.57 mm) thick, key 2.992"/2.008" from the ends,
          121 pads per side at 0.039" (1.0 mm) pitch, 0.098" from the key to the first pad,
          viewed from the cover (logo) side: 48 pads | key | 73 pads  (A121..A74 | A73..A1 on processor side)
Front / top artwork layout measured from Wikimedia Commons photos (see reference/sources.txt).

Blender axes: X = long axis, -Y = logo (cover) side, Z = up.  glTF export with +Y up puts the logo at +Z.
Built in millimetres, scaled to metres at the end; origin = bottom centre (finger bottoms at z = 0).
"""
import bpy, bmesh, math, os, random
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TEX = os.path.join(ROOT, "textures")
REN = os.path.join(ROOT, "renders")
os.makedirs(TEX, exist_ok=True)
os.makedirs(REN, exist_ok=True)
FONTS = "/System/Library/Fonts/Supplemental/"
random.seed(7)
np.random.seed(7)

IN = 25.4
# ---------------------------------------------------------------- key dimensions (mm)
L_ALL = 5.505 * IN      # 139.83 latch to latch
L_COVER = 5.344 * IN    # 135.74
L_PLATE = 5.255 * IN    # 133.48
H_ALL = 2.473 * IN      # 62.81  (top of latch knobs)
D_ALL = 0.647 * IN      # 16.43
L_SUB = 5.000 * IN      # 127.0
T_SUB = 0.062 * IN      # 1.57
KEY_X = -L_ALL / 2 + 2.263 * IN   # -12.4 mm (2.263 + 3.243 = 5.506 overall; key 57.5 mm from left end) (left of centre seen from the logo side)
KEY_W = 0.074 * IN      # 1.88
PITCH = 0.039 * IN      # ~1.0
KEY_TO_PAD = 0.098 * IN # 2.49

XC = L_COVER / 2
YF = -D_ALL / 2          # front of raised panel  (-8.215)
YB = D_ALL / 2           # back of thermal plate (+8.215)
Y_BORDER = YF + 0.8      # recessed border level
Y_PLATE = YB - 2.5       # plate/back of plastic body
Z_TOP = H_ALL - 2.0      # top of the cover body (latch knobs stand 2 mm above)
Z_SKIRT = 0.8            # bottom of plastic skirt (just above finger bottoms)
Z_BODY = 10.5            # bottom of main body / top of connector channel
PANEL = (-XC + 6.0, XC - 6.0, 8.5, Z_TOP - 2.0)   # x0,x1,z0,z1 of raised front panel
PLATE_Z = (8.6, Z_TOP - 1.3)
CH_Y = (-2.6, 4.6)       # connector channel (front / back wall)
SUB_Y = (0.2, 0.2 + T_SUB)

# ---------------------------------------------------------------- helpers
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def link(obj, scene=None):
    (scene or bpy.context.scene).collection.objects.link(obj)
    return obj

def box_bm(bm, x0, x1, y0, y1, z0, z1):
    vs = [bm.verts.new(v) for v in [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]]
    idx = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return [bm.faces.new([vs[i] for i in f]) for f in idx]

def box(name, x0, x1, y0, y1, z0, z1, bevel=0.5, seg=2, mat=None):
    bm = bmesh.new()
    box_bm(bm, x0, x1, y0, y1, z0, z1)
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=seg,
                        affect='EDGES', profile=0.5, clamp_overlap=True)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new(name, me))
    if mat:
        me.materials.append(mat)
    return ob

def prism(bm, pts, y0, y1):
    """Extruded polygon (pts in XZ) between y0 and y1."""
    a = [bm.verts.new((x, y0, z)) for x, z in pts]
    b = [bm.verts.new((x, y1, z)) for x, z in pts]
    n = len(pts)
    bm.faces.new(a[::-1])
    bm.faces.new(b)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([a[i], a[j], b[j], b[i]])

def circle_pts(cx, cz, r, n=20):
    return [(cx + r * math.cos(2 * math.pi * i / n), cz + r * math.sin(2 * math.pi * i / n)) for i in range(n)]

def stadium_pts(cx, cz, length, width, n=8):
    r = width / 2
    h = length / 2 - r
    pts = []
    for i in range(n + 1):
        a = -math.pi / 2 + math.pi * i / n
        pts.append((cx + h + r * math.cos(a), cz + r * math.sin(a)))
    for i in range(n + 1):
        a = math.pi / 2 + math.pi * i / n
        pts.append((cx - h + r * math.cos(a), cz + r * math.sin(a)))
    return pts

def planar_uv(ob, axis_u, axis_v, u0, u1, v0, v1, face_filter=None, mat_index=None):
    me = ob.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uv = me.uv_layers.active.data
    for p in me.polygons:
        if face_filter and not face_filter(p):
            continue
        if mat_index is not None:
            p.material_index = mat_index
        for li in p.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uv[li].uv = ((co[axis_u] - u0) / (u1 - u0), (co[axis_v] - v0) / (v1 - v0))

def principled(name, color=(0.5, 0.5, 0.5), metal=0.0, rough=0.5, image=None, spec=0.5):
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
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = image
        tn.location = (-400, 200)
        nt.links.new(tn.outputs["Color"], bsdf.inputs["Base Color"])
    m.diffuse_color = (*color, 1)
    return m

def save_pixels(name, arr, path):
    """arr: HxWx3/4 float (linear->stored as sRGB bytes by Blender for 8-bit PNG)."""
    h, w = arr.shape[:2]
    if arr.shape[2] == 3:
        arr = np.concatenate([arr, np.ones((h, w, 1), np.float32)], axis=2)
    img = bpy.data.images.new(name, w, h, alpha=False)
    img.pixels.foreach_set(np.clip(arr, 0, 1).astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    return img

# ---------------------------------------------------------------- artwork (rendered in Blender)
PLASTIC = (0.011, 0.011, 0.012)       # linear
INK_LOGO = (0.62, 0.62, 0.62)         # white pad-printed logos
INK_LASER = (0.20, 0.20, 0.21)        # grey laser marking on the top

def art_scene(name, width_mm, height_mm, res_x, res_y, bg):
    sc = bpy.data.scenes.new(name)
    sc.render.engine = 'BLENDER_WORKBENCH'
    sc.display.shading.light = 'FLAT'
    sc.display.shading.color_type = 'MATERIAL'
    sc.render.resolution_x = res_x
    sc.render.resolution_y = res_y
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    sc.view_settings.view_transform = 'Standard'
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    w = bpy.data.worlds.new(name + "W")
    w.color = bg
    sc.world = w
    sc.display.render_aa = '16'
    cam = bpy.data.objects.new(name + "Cam", bpy.data.cameras.new(name + "Cam"))
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = max(width_mm, height_mm * res_x / res_y)
    cam.location = (0, 0, 50)
    cam.data.clip_end = 200
    sc.collection.objects.link(cam)
    sc.camera = cam
    # background card (exact plastic colour)
    sc.collection.objects.link(flat_poly(name + "BG", [(-width_mm, -height_mm), (width_mm, -height_mm),
                                                      (width_mm, height_mm), (-width_mm, height_mm)], bg, z=-1))
    return sc

_matcache = {}
def flat_mat(color):
    key = tuple(round(c, 4) for c in color)
    if key not in _matcache:
        m = bpy.data.materials.new("art_%d" % len(_matcache))
        m.diffuse_color = (*color, 1)
        _matcache[key] = m
    return _matcache[key]

def flat_poly(name, pts, color, z=0.0):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x, y, z) for x, y in pts], [], [list(range(len(pts)))])
    me.materials.append(flat_mat(color))
    return bpy.data.objects.new(name, me)

def text(sc, body, font, size, x, y, color, align='LEFT', spacing=1.0, z=0.1, width=None, height=None):
    cu = bpy.data.curves.new("t_" + body[:8], 'FONT')
    cu.body = body
    cu.font = bpy.data.fonts.load(FONTS + font, check_existing=True)
    cu.size = size
    cu.align_x = align
    cu.align_y = 'BOTTOM_BASELINE'
    cu.space_character = spacing
    ob = bpy.data.objects.new("t_" + body[:8], cu)
    ob.data.materials.append(flat_mat(color))
    sc.collection.objects.link(ob)
    dg = sc.view_layers[0].depsgraph
    dg.update()
    if width or height:
        d = ob.evaluated_get(dg).dimensions
        s = (width / d.x) if width else (height / d.y)
        cu.size = size * s
        dg.update()
    ob.location = (x, y, z)
    return ob

def tdims(ob):
    dg = ob.users_scene[0].view_layers[0].depsgraph
    dg.update()
    return ob.evaluated_get(dg).dimensions.copy()

def render_scene(sc, path):
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True, scene=sc.name)

def intel_logo(sc, x, y, cap_h, color):
    """Classic 'dropped-e' intel logo; x,y = left/baseline."""
    s = cap_h
    t1 = text(sc, "int", "Arial.ttf", s, x, y, color)
    w1 = tdims(t1).x
    te = text(sc, "e", "Arial.ttf", s, x + w1 + s * 0.04, y - s * 0.22, color)
    we = tdims(te).x
    tl = text(sc, "l", "Arial.ttf", s, x + w1 + we + s * 0.07, y, color)
    wl = tdims(tl).x
    text(sc, "®", "Arial.ttf", s * 0.32, x + w1 + we + wl + s * 0.12, y - s * 0.22, color)
    return w1 + we + wl + s * 0.3

def pentium_logo(sc, x, y, h, color, sub="PROCESSOR", sub2=None):
    """'pentium(R) II' with spaced PROCESSOR beneath.  x,y = left/baseline of 'pentium'."""
    tp = text(sc, "pentium", "Arial Rounded Bold.ttf", h, x, y, color)
    wp = tdims(tp).x
    text(sc, "®", "Arial.ttf", h * 0.32, x + wp + h * 0.05, y + h * 0.55, color)
    tii = text(sc, "II", "Times New Roman Bold.ttf", h * 1.25, x + wp + h * 0.38, y - h * 0.30, color)
    tii.scale = (0.85, 1.0, 1.0)
    wii = tdims(tii).x * 0.85
    total = wp + h * 0.38 + wii
    ts = text(sc, " ".join(sub), "Arial Bold.ttf", h * 0.26, x + h * 0.2, y - h * 0.36, color,
              width=wp + h * 0.1)
    if sub2:
        text(sc, sub2, "Arial Bold.ttf", h * 0.24, x + h * 0.15, y - h * 0.74, color, width=wp * 1.05)
    return total

def build_front_art():
    x0, x1, z0, z1 = PANEL
    W, H = x1 - x0, z1 - z0
    rx = 2048
    ry = int(round(rx * H / W / 8) * 8)
    sc = art_scene("ArtFront", W, H, rx, ry, PLASTIC)
    zc = (z0 + z1) / 2
    # positions measured from photos (panel-local mm, origin at panel centre)
    hx, hz, hw, hh = 22.5, 36.0 - zc, 22.6, 20.4
    # swoosh: lighter raised blade right of the hologram, highlight above, shadow below
    up_z, lo_z = hz + hh / 2 + 3.2, hz - hh / 2 - 3.0
    sc.collection.objects.link(flat_poly("sw_face", [(hx - 4, up_z - 1.0), (W / 2 - 15, up_z - 2.6),
                                                     (W / 2 - 15, lo_z + 2.6), (hx - 4, lo_z + 1.0)],
                                         (0.034, 0.034, 0.037), z=0.01))
    sc.collection.objects.link(flat_poly("sw_hi", [(-24, up_z), (W / 2 - 13, up_z - 0.4),
                                                   (W / 2 - 15, up_z - 2.6), (hx - 4, up_z - 1.0)],
                                         (0.075, 0.075, 0.08), z=0.02))
    sc.collection.objects.link(flat_poly("sw_lo", [(-26, lo_z), (hx - 4, lo_z + 1.0),
                                                   (W / 2 - 15, lo_z + 2.6), (W / 2 - 13, lo_z + 0.2)],
                                         (0.006, 0.006, 0.007), z=0.02))
    # dark frame around the hologram window
    m = 0.9
    sc.collection.objects.link(flat_poly("holo_frame", [(hx - hw / 2 - m, hz - hh / 2 - m), (hx + hw / 2 + m, hz - hh / 2 - m),
                                                        (hx + hw / 2 + m, hz + hh / 2 + m), (hx - hw / 2 - m, hz + hh / 2 + m)],
                                         (0.004, 0.004, 0.004), z=0.03))
    # logos
    pentium_logo(sc, -30.5, hz - 0.8, 6.4, INK_LOGO)
    intel_logo(sc, -W / 2 + 10.5, 20.7 - zc - 2.5, 6.6, INK_LOGO)
    path = os.path.join(TEX, "front_art.png")
    render_scene(sc, path)
    return path, (hx, hz + zc, hw, hh)

def build_top_art():
    W = L_COVER
    D = Z_TOPDEPTH = Y_PLATE - Y_BORDER   # 13.1 mm
    rx = 2048
    ry = int(round(rx * D / W / 8) * 8)
    sc = art_scene("ArtTop", W, D, rx, ry, PLASTIC)
    # latch slots at each end of the top
    for s in (-1, 1):
        xa, xb = s * (W / 2 - 1.2), s * (W / 2 - 4.2)
        sc.collection.objects.link(flat_poly("slot", [(min(xa, xb), -2.6), (max(xa, xb), -2.6),
                                                      (max(xa, xb), 3.2), (min(xa, xb), 3.2)], (0.002, 0.002, 0.002), z=0.02))
    c = INK_LOGO
    intel_logo(sc, -55.5, -1.6, 3.6, c)
    pentium_logo(sc, -17.0, 0.6, 3.6, c, sub="PROCESSOR", sub2="with MMX™ technology")
    text(sc, "80522PX233512   SL2HD", "Arial.ttf", 2.0, 4.0, 0.9, INK_LASER, width=36)
    text(sc, "18090380-0244   Philippines", "Arial.ttf", 2.0, 4.0, -2.6, INK_LASER, width=36)
    # 2-D matrix mark (12x12 data-matrix look-alike)
    n, cell, mx, mz = 12, 0.42, 52.5, -2.5
    rng = random.Random(3)
    for i in range(n):
        for j in range(n):
            on = (i == 0) or (j == 0) or (i == n - 1 and j % 2 == 0) or (j == n - 1 and i % 2 == 0) \
                 or (0 < i < n - 1 and 0 < j < n - 1 and rng.random() < 0.5)
            if on:
                x, z = mx + j * cell, mz + i * cell
                sc.collection.objects.link(flat_poly("dm", [(x, z), (x + cell, z), (x + cell, z + cell), (x, z + cell)],
                                                     INK_LASER, z=0.02))
    path = os.path.join(TEX, "top_art.png")
    render_scene(sc, path)
    return path

def build_hologram_png():
    N = 512
    u, v = np.meshgrid(np.linspace(0, 1, N), np.linspace(0, 1, N))
    hue = (u * 0.9 + v * 0.6 + 0.08 * np.sin(u * 23) * np.cos(v * 17)) % 1.0
    def hsv(hh, s, val):
        k = lambda n: (n + hh * 6) % 6
        f = lambda n: val - val * s * np.maximum(0, np.minimum(np.minimum(k(n), 4 - k(n)), 1))
        return np.stack([f(5), f(3), f(1)], axis=-1)
    base = hsv(hue, 0.18, 0.85)
    img = base * 0.7 + 0.22
    # blocky "die photo" circuit pattern
    mask = np.zeros((N, N))
    rng = np.random.default_rng(11)
    for _ in range(260):
        w, h = rng.integers(8, 90), rng.integers(4, 60)
        x, y = rng.integers(0, N - w), rng.integers(0, N - h)
        val = rng.choice([0.25, 0.5, 0.8, 1.0])
        mask[y:y + h, x:x + w] = val if rng.random() < 0.7 else mask[y:y + h, x:x + w] * 0.4
        mask[y:y + h, x:x + 2] = 0.0
        mask[y:y + 2, x:x + w] = 0.0
    for _ in range(140):   # thin traces
        if rng.random() < 0.5:
            y = rng.integers(0, N); x = rng.integers(0, N - 60); mask[y:y + 2, x:x + rng.integers(20, 160)] = 1.0
        else:
            x = rng.integers(0, N); y = rng.integers(0, N - 60); mask[y:y + rng.integers(20, 160), x:x + 2] = 1.0
    col2 = hsv((hue + 0.35) % 1, 0.40, 1.0)
    img = img * (1 - 0.55 * mask[..., None]) + col2 * (0.55 * mask[..., None])
    img[:6, :] = img[-6:, :] = img[:, :6] = img[:, -6:] = 0.55
    return save_pixels("hologram", img.astype(np.float32), os.path.join(TEX, "hologram.png"))

def build_alu_png():
    W, H = 1024, 512
    rng = np.random.default_rng(5)
    rows = rng.normal(0, 1, (H, 1)) * 0.025
    fine = rng.normal(0, 1, (H, W))
    k = 40   # streak along X: box blur per row
    c = np.cumsum(np.pad(fine, ((0, 0), (k, 0)), mode='wrap'), axis=1)
    streak = (c[:, k:] - c[:, :-k]) / math.sqrt(k)
    g = 0.68 + rows * 0.6 + streak * 0.010 + rng.normal(0, 1, (H, W)) * 0.006
    img = np.stack([g * 0.98, g * 0.99, g * 1.02], axis=-1)
    return save_pixels("aluminium", img.astype(np.float32), os.path.join(TEX, "aluminium.png"))

# ================================================================ main
reset()
main = bpy.context.scene
main.name = "Main"
main.unit_settings.system = 'METRIC'

front_png, holo = build_front_art()
top_png = build_top_art()
for s in list(bpy.data.scenes):
    if s.name.startswith("Art"):
        for o in list(s.collection.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.scenes.remove(s)
holo_img = build_hologram_png()
alu_img = build_alu_png()
front_img = bpy.data.images.load(front_png)
top_img = bpy.data.images.load(top_png)

M_PLASTIC = principled("Cover_Plastic", PLASTIC, 0.0, 0.62)
M_FRONT = principled("Cover_Artwork", PLASTIC, 0.0, 0.58, image=front_img)
M_TOP = principled("Cover_TopMarking", PLASTIC, 0.0, 0.6, image=top_img)
M_HOLO = principled("Hologram", (0.8, 0.8, 0.8), 1.0, 0.16, image=holo_img)
M_ALU = principled("ThermalPlate_Aluminium", (0.6, 0.6, 0.62), 1.0, 0.33, image=alu_img)
M_PCB = principled("PCB_Green", (0.015, 0.10, 0.035), 0.0, 0.45)
M_GOLD = principled("Contacts_Gold", (1.0, 0.72, 0.32), 1.0, 0.28)

parts = []
# --- plastic cover body (logo side shell + back frame), border level at Y_BORDER
body = box("Body", -XC, XC, Y_BORDER, Y_PLATE, Z_BODY, Z_TOP, bevel=0.7, mat=M_PLASTIC)
body.data.materials.append(M_TOP)
planar_uv(body, 0, 1, -XC, XC, Y_BORDER, Y_PLATE,
          face_filter=lambda p: p.normal.z > 0.99 and p.center.z > Z_TOP - 0.01, mat_index=1)
parts.append(body)
# lower skirt around the connector channel
parts.append(box("SkirtFront", -XC, XC, Y_BORDER, CH_Y[0], Z_SKIRT, Z_BODY + 1, bevel=0.6, mat=M_PLASTIC))
parts.append(box("SkirtBack", -XC, XC, CH_Y[1], YB - 0.3, Z_SKIRT, PLATE_Z[0] + 0.3, bevel=0.6, mat=M_PLASTIC))
parts.append(box("SkirtBack2", -XC, XC, CH_Y[1], Y_PLATE + 0.5, Z_SKIRT, Z_BODY + 1, bevel=0.6, mat=M_PLASTIC))
for s in (-1, 1):
    xa, xb = sorted((s * (L_SUB / 2 + 0.6), s * XC))
    parts.append(box("ChannelEnd", xa, xb, Y_BORDER + 0.5, Y_PLATE, Z_SKIRT, Z_BODY + 1, bevel=0.5, mat=M_PLASTIC))
# raised front panel with artwork
x0, x1, z0, z1 = PANEL
panel = box("Panel", x0, x1, YF, Y_BORDER + 0.3, z0, z1, bevel=0.6, seg=2, mat=M_FRONT)
planar_uv(panel, 0, 2, x0, x1, z0, z1)
parts.append(panel)
# hologram sticker (0.1 mm proud)
hx, hz, hw, hh = holo
hol = box("Hologram", hx - hw / 2, hx + hw / 2, YF - 0.1, YF + 0.05, hz - hh / 2, hz + hh / 2, bevel=0.05, seg=1, mat=M_HOLO)
planar_uv(hol, 0, 2, hx - hw / 2, hx + hw / 2, hz - hh / 2, hz + hh / 2)
parts.append(hol)
# latch arms at both ends (they reach L_ALL) with knobs standing above the top
for s in (-1, 1):
    xa, xb = sorted((s * (XC - 0.3), s * L_ALL / 2))
    parts.append(box("LatchArm", xa, xb, -4.0, 4.0, 26.0, Z_TOP + 0.4, bevel=0.5, mat=M_PLASTIC))
    xa, xb = sorted((s * (XC - 3.4), s * L_ALL / 2))
    parts.append(box("LatchKnob", xa, xb, -3.2, 3.2, Z_TOP - 1.0, H_ALL, bevel=1.1, seg=3, mat=M_PLASTIC))
    xa, xb = sorted((s * (XC - 0.3), s * (L_ALL / 2 - 0.2)))
    parts.append(box("LatchFoot", xa, xb, -5.0, 5.0, 24.0, 27.5, bevel=0.6, mat=M_PLASTIC))

# --- thermal plate with heatsink-attach holes and clip slots (Fig.32)
xp = L_PLATE / 2
plate = box("ThermalPlate", -xp, xp, Y_PLATE, YB, PLATE_Z[0], PLATE_Z[1], bevel=0.45, seg=2, mat=M_ALU)
pzc = (PLATE_Z[0] + PLATE_Z[1]) / 2
cbm = bmesh.new()
for hxp in (-0.5 * IN, 0.0, 0.5 * IN):
    for dz in (-0.25 * IN, 0.25 * IN):
        prism(cbm, circle_pts(hxp, pzc + dz, 0.124 * IN / 2), Y_PLATE - 1, YB + 1)
for sx in (-1.055 * IN, 1.055 * IN):
    for sz in (PLATE_Z[0] + 4.0, PLATE_Z[1] - 4.0):
        prism(cbm, stadium_pts(sx, sz, 0.365 * IN, 0.125 * IN), Y_PLATE - 1, YB + 1)
bmesh.ops.recalc_face_normals(cbm, faces=cbm.faces[:])
cme = bpy.data.meshes.new("cutters")
cbm.to_mesh(cme)
cbm.free()
cut = link(bpy.data.objects.new("cutters", cme))
mod = plate.modifiers.new("holes", 'BOOLEAN')
mod.operation = 'DIFFERENCE'
mod.solver = 'EXACT'
mod.object = cut
bpy.context.view_layer.objects.active = plate
bpy.ops.object.select_all(action='DESELECT')
plate.select_set(True)
r = bpy.ops.object.modifier_apply(modifier="holes")
print("BOOLEAN", r, len(plate.data.polygons))
bpy.data.objects.remove(cut, do_unlink=True)
planar_uv(plate, 0, 2, -xp, xp, PLATE_Z[0], PLATE_Z[0] + 2 * xp * 0.5)
parts.append(plate)
# dark plastic visible through the holes: thin backing inside the plate opening region already = body

# --- substrate (PCB) with key notch, and gold fingers
kx0, kx1 = KEY_X - KEY_W / 2, KEY_X + KEY_W / 2
KEY_D = 6.6
sub_parts = [
    box("Sub", -L_SUB / 2, kx0, SUB_Y[0], SUB_Y[1], 0.0, KEY_D + 0.5, bevel=0.15, seg=1, mat=M_PCB),
    box("Sub", kx1, L_SUB / 2, SUB_Y[0], SUB_Y[1], 0.0, KEY_D + 0.5, bevel=0.15, seg=1, mat=M_PCB),
    box("Sub", -L_SUB / 2, L_SUB / 2, SUB_Y[0], SUB_Y[1], KEY_D, Z_BODY + 3, bevel=0.15, seg=1, mat=M_PCB),
]
parts += sub_parts
xs = [KEY_X - KEY_TO_PAD - k * PITCH for k in range(48)] + [KEY_X + KEY_TO_PAD + k * PITCH for k in range(73)]
cbm = bmesh.new()
PAD_W, PAD_Z0, PAD_Z1 = 0.62, 0.35, 0.35 + 0.33 * IN
for x in xs:
    box_bm(cbm, x - PAD_W / 2, x + PAD_W / 2, SUB_Y[0] - 0.035, SUB_Y[0], PAD_Z0, PAD_Z1)
    box_bm(cbm, x - PAD_W / 2, x + PAD_W / 2, SUB_Y[1], SUB_Y[1] + 0.035, PAD_Z0, PAD_Z1)
gme = bpy.data.meshes.new("Contacts")
cbm.to_mesh(gme)
cbm.free()
gme.materials.append(M_GOLD)
parts.append(link(bpy.data.objects.new("Contacts", gme)))

# --- join, smooth-by-angle, scale to metres, centre
bpy.ops.object.select_all(action='DESELECT')
for p in parts:
    if not p.data.uv_layers:
        p.data.uv_layers.new(name="UVMap")
    p.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.object.join()
cart = bpy.context.active_object
cart.name = "IntelPentiumII_SECC"
cart.data.name = "IntelPentiumII_SECC"
for p in cart.data.polygons:
    p.use_smooth = True
try:
    cart.data.set_sharp_from_angle(angle=math.radians(35))
except Exception as e:
    print("set_sharp_from_angle failed:", e)
# centre X/Y on bounding box, keep finger bottoms at z=0
vs = np.array([v.co[:] for v in cart.data.vertices])
off = Vector(((vs[:, 0].max() + vs[:, 0].min()) / -2, (vs[:, 1].max() + vs[:, 1].min()) / -2, -vs[:, 2].min()))
for v in cart.data.vertices:
    v.co = (v.co + off) * 0.001
cart.data.update()
cart.location = (0, 0, 0)

# ---------------------------------------------------------------- save, export
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "intel-pentium-ii.blend"))
bpy.ops.object.select_all(action='DESELECT')
cart.select_set(True)
glb = os.path.join(ROOT, "intel-pentium-ii.glb")
bpy.ops.export_scene.gltf(
    filepath=glb, export_format='GLB', use_selection=True, export_yup=True, export_apply=True,
    export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
    export_draco_position_quantization=14, export_draco_normal_quantization=10,
    export_draco_texcoord_quantization=12, export_image_format='WEBP', export_image_quality=92,
    export_cameras=False, export_lights=False)
print("GLB bytes", os.path.getsize(glb))

# ---------------------------------------------------------------- check renders (Eevee, soft light)
engines = [i.identifier for i in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items]
main.render.engine = next(e for e in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT') if e in engines)
main.render.resolution_x, main.render.resolution_y = 1600, 1000
main.view_settings.view_transform = 'AgX' if 'AgX' in [i.identifier for i in main.view_settings.bl_rna.properties['view_transform'].enum_items] else 'Filmic'
w = bpy.data.worlds.new("W")
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.56, 0.6, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.35
main.world = w
floor = box("Floor", -0.3, 0.3, -0.3, 0.3, -0.002, 0.0, bevel=0, mat=principled("Floor", (0.18, 0.16, 0.14), 0, 0.8))

def light(name, loc, energy, size):
    L = bpy.data.objects.new(name, bpy.data.lights.new(name, 'AREA'))
    L.data.energy = energy
    L.data.size = size
    L.location = loc
    d = Vector((0, 0, 0.03)) - Vector(loc)
    L.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    link(L)
light("Key", (-0.25, -0.35, 0.4), 7, 0.4)
light("Fill", (0.35, -0.2, 0.2), 2.5, 0.5)
light("Rim", (0.1, 0.4, 0.35), 4, 0.4)
cam = link(bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")))
cam.data.lens = 85
cam.data.clip_start = 0.005
main.camera = cam

def shoot(loc, path):
    cam.location = loc
    d = Vector((0, 0, 0.031)) - Vector(loc)
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    main.render.filepath = path
    bpy.ops.render.render(write_still=True)

shoot((0.12, -0.42, 0.13), os.path.join(REN, "preview.png"))
shoot((-0.16, 0.40, 0.14), os.path.join(REN, "back.png"))
print("DONE")
