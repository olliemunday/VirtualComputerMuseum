"""
Intel Pentium P54C (A80502133, sSpec SY022) in the 296-pin ceramic SPGA package
(no top heat spreader, die cavity on the pin side closed by a dark ceramic lid).

Run headless:   blender -b -P scripts/build.py
Outputs:        textures/top_marking.png, textures/lid_marking.png,
                intel-pentium.blend, intel-pentium.glb (+ copy to 3d-web/public/)

SOURCES (see reference/sources.txt)
 * Intel "Pentium Processor 75/90/100/120/133/150/166/200" datasheet, order 241997-010
   (June 1997), reference/24199710.pdf
     - sec 4.0: 296-pin SPGA, 37 x 37 matrix, 1.95" x 1.95"; the 1.25" CuW top heat
       spreader version "has been replaced with a package which has no attached spreader".
     - Table 21 (SPGA without heat spreader), mm:
         A  (ceramic body)        2.62-2.97      -> 2.80
         A1 (ceramic lid, pin side) 0.69-0.84    -> 0.76
         B  (pin dia)             0.43-0.51      -> 0.46
         D  (body)                49.28-49.78    -> 49.53
         D1 (pin field)           45.59-45.85    -> 36 x 1.27 = 45.72
         L  (pin length)          3.05-3.30      -> 3.18
         Fig.13: 45 deg index chamfer 1.52-2.29 at pin C3 corner, pad dia 1.65 REF.
     - Table 1 (pin cross reference) -> PIN_TABLE below, every one of the 296 pins.
     - Fig.2 (top side view): A1 position empty, rows A..AN (letters I and O skipped, see ROWS),
       columns 1..37, staggered (row index + column odd/even alternate).
 * IBM 6x86 datasheet ch.5 (Socket 5/7 pin compatible, same 296 SPGA), reference/6X_5-*.pdf
 * Photos (marking layout, colours, underside lid): Wikimedia Commons
   Intel_a80502-120_sx994_observe.jpg / _reverse_90.jpg (600 dpi scans, used as rulers),
   chipdb.org A80502133 SY022 / SY023 / A80502-133 SK106.
   All A80502133 photos: plain warm-grey ceramic top, white "intel(R) pentium(R)"
   logo, dark 4-line laser text, pin-1 dot; pin side: dark ceramic cavity lid with a
   silver seal ring and a small gold tab, NO SMD capacitors.
"""
import bpy, bmesh, math, os, shutil
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TEX = os.path.join(ROOT, "textures")
PUBLIC = os.path.abspath(os.path.join(ROOT, "..", "..", "..", "3d-web", "public"))
os.makedirs(TEX, exist_ok=True)

MM = 0.001
D = 49.53          # body square, mm
A = 2.80           # ceramic thickness
L = 3.18           # pin length below the body
PIN_D = 0.46
PITCH = 1.27       # half of 2.54 mm: staggered grid step (37 x 1.27 lattice)
CHAMFER_INDEX = 1.9
CHAMFER_OTHER = 0.6
LID = 23.2         # dark ceramic lid on the pin side (measured from scans)
RING = 24.2        # silver seal ring outer size
LID_H = 0.76       # A1
TEX_TOP = 2048
TEX_LID = 512

ROWS = ["A", "B", "C", "D", "E", "F", "G", "H", "J", "K", "L", "M", "N", "P", "Q", "R",
        "S", "T", "U", "V", "W", "X", "Y", "Z", "AA", "AB", "AC", "AD", "AE", "AF", "AG",
        "AH", "AJ", "AK", "AL", "AM", "AN"]
assert len(ROWS) == 37

# ---------------------------------------------------------------- pin table
# Every pin number from Intel 241997-010 Table 1, grouped as in the datasheet.
PIN_TABLE = """
AL35 AM34 AK32 AN33 AL33 AM32 AK30 AN31 AL31 AL29 AK28 AL27 AK26 AL25 AK24 AL23 AK22 AL21
AF34 AH36 AE33 AG35 AJ35 AH34 AG33 AK36 AK34 AM36 AJ33
K34 G35 J35 G33 F36 F34 E35 E33 D34 C37 C35 B36 D32 B34 C33 A35 B32 C31 A33 D28 B30 C29
A31 D26 C27 C23 D24 C21 D22 C19 D20 C17 C15 D16 C13 D14 C11 D12 C09 D10 D08 A05 E09 B04
D06 C05 E07 C03 D04 E05 D02 F04 E03 G05 E01 G03 H04 J03 J05 K04 L05 L03 M04 N03
AK08 Y03 AN07 Z34 AJ05 AJ01 Y35 Q03 AM02 AL07 AK06 R04 V04 U03 AL05 AC05 AK02 Q35 AJ03
AL03 AE05 AK04 AB04 AC35 AL09 AE35 P04 AK20 AK10 D36 AA35 AL17 AL11 D30 AA33 AB34 AK12
C25 AD34 AG03 AL13 D18 U05 M34 AK14 C07 W05 N35 AL15 F06 AH04 N33 AK16 F02 T04 P34 Z04
N05 Y05 Q33 S03 AM04 AC33 AM06 S05 W03 AG05 AA05 X04 Q05 AF04
H34 J33 L35 AK18 Y33 X34 V34 AD04 AE03 AA03 AC03
A07 A09 A11 A13 A15 A17 A19 A21 A23 A25 A27 A29 E37 G01 G37 J01 J37 L01 L33 L37 N01 N37
Q01 Q37 S01 S37 T34 U01 U33 U37 W01 W37 Y01 Y37 AA01 AA37 AC01 AC37 AE01 AE37 AG01 AG37
AN09 AN11 AN13 AN15 AN17 AN19 AN21 AN23 AN25 AN27 AN29
B06 B08 B10 B12 B14 B16 B18 B20 B22 B24 B26 B28 H02 H36 K02 K36 M02 M36 P02 P36 R02 R36
T02 T36 U35 V02 V36 X02 X36 Z02 Z36 AB02 AB36 AD02 AD36 AF02 AF36 AH02 AJ37 AL37 AM08
AM10 AM12 AM14 AM16 AM18 AM20 AM22 AM24 AM26 AM28 AM30 AN37
A03 A37 B02 C01 R34 S33 S35 W33 W35 AL01 AL19 AN01 AN03 AN05 AN35
"""


def parse_pin(p):
    i = 0
    while p[i].isalpha():
        i += 1
    return ROWS.index(p[:i]) + 1, int(p[i:])


def pin_list():
    pins = [parse_pin(p) for p in PIN_TABLE.split()]
    assert len(pins) == 296, len(pins)
    assert len(set(pins)) == 296, "duplicate pin"
    for r, c in pins:
        assert (r + c) % 2 == 0, ("stagger parity", r, c)   # staggered lattice
    assert (1, 1) not in pins                                  # A1 = index position, empty
    return pins


def pin_xy(r, c):
    """Datasheet top-side view rotated 90 deg CW so that the index corner (A1/C3)
    lands at the front-left (-X,-Y) corner, under the pin-1 dot of the marking.
    Rows run along +X (A at the left edge), columns along +Y (1 at the front)."""
    return ((r - 19) * PITCH, (c - 19) * PITCH)


# ---------------------------------------------------------------- helpers
def lin(c):  # sRGB 0..255 -> linear
    return tuple(((v / 255.0) ** 2.2) for v in c)


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def new_mat(name, color, rough=0.5, metal=0.0, image=None, spec=0.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec
    if image:
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = image
        tn.location = (-400, 200)
        nt.links.new(tn.outputs["Color"], bsdf.inputs["Base Color"])
    m.diffuse_color = (*color, 1)
    return m


# ---------------------------------------------------------------- textures
CERAMIC = (112, 107, 106)
LOGO = (224, 228, 234)
INK = (28, 28, 34)
DOT = (196, 196, 198)
LID_COL = (50, 50, 54)
LID_INK = (122, 122, 128)


def flat_mat(name, srgb):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*lin(srgb), 1)
    return m


def add_text(body, font, size, x, y, mat, sx=1.0, sy=1.0, align="LEFT"):
    cu = bpy.data.curves.new(body[:20], "FONT")
    cu.body = body
    cu.font = font
    cu.size = size
    cu.align_x = align
    ob = bpy.data.objects.new(body[:20], cu)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = (x, y, 0.1)
    ob.scale = (sx, sy, 1)
    ob.data.materials.append(mat)
    return ob


def fit_width(ob, x0, x1):
    """scale object uniformly so its world width spans x0..x1 and its left edge sits at x0"""
    bpy.context.view_layer.update()
    w = ob.dimensions.x
    s = (x1 - x0) / w
    ob.scale = (ob.scale.x * s, ob.scale.y * s, 1)
    bpy.context.view_layer.update()
    bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    ob.location.x += x0 - min(v.x for v in bb)
    bpy.context.view_layer.update()


def ring(x, y, r, w, mat, z=0.1):
    bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=w / 2, location=(x, y, z),
                                     major_segments=48, minor_segments=6)
    ob = bpy.context.object
    ob.data.materials.append(mat)
    return ob


def disc(x, y, r, mat, z=0.05):
    bpy.ops.mesh.primitive_circle_add(vertices=48, radius=r, fill_type="NGON", location=(x, y, z))
    ob = bpy.context.object
    ob.data.materials.append(mat)
    return ob


def render_setup(size, ortho, bg_srgb, path):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "FLAT"
    sc.display.shading.color_type = "MATERIAL"
    sc.display.render_aa = "32"
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.resolution_x = sc.render.resolution_y = size
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.filepath = path
    w = bpy.data.worlds.new("bg")
    sc.world = w
    w.color = lin(bg_srgb)
    cam_d = bpy.data.cameras.new("cam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = ortho
    cam = bpy.data.objects.new("cam", cam_d)
    sc.collection.objects.link(cam)
    cam.location = (0, 0, 50)
    sc.camera = cam
    # background plane (workbench world colour is not always used for the film)
    bpy.ops.mesh.primitive_plane_add(size=ortho * 1.2, location=(0, 0, -0.1))
    bpy.context.object.data.materials.append(flat_mat("bg", bg_srgb))


def make_top_texture(path):
    """Top marking, 1 unit = 1 mm, world XY == model XY (front = -Y).
    Layout measured on the 600-dpi SX994 scan (23.7 px/mm) and chipdb SY022 photo."""
    clear()
    render_setup(TEX_TOP, D, CERAMIC, path)
    arialb = bpy.data.fonts.load("/System/Library/Fonts/Supplemental/Arial Bold.ttf")
    mono = bpy.data.fonts.load("/System/Library/Fonts/Monaco.ttf")   # slashed zero
    white, ink, dotm = flat_mat("logo", LOGO), flat_mat("ink", INK), flat_mat("dot", DOT)

    # "intel" with the dropped e: x -7.2..6.5 mm, baseline Y=13.4, e dropped ~2.0 mm
    sz = 7.6
    a = add_text("int", arialb, sz, 0, 13.4, white)
    bpy.context.view_layer.update()
    xa = a.dimensions.x
    e = add_text("e", arialb, sz, xa + 0.05, 13.4 - 1.5, white)
    bpy.context.view_layer.update()
    xl = xa + 0.05 + e.dimensions.x - 0.1
    l_ = add_text("l", arialb, sz, xl, 13.4, white)
    bpy.context.view_layer.update()
    total = xl + l_.dimensions.x
    s = (6.5 - (-7.2)) / total
    for ob in (a, e, l_):
        ob.location.x = -7.2 + ob.location.x * s
        ob.scale = (s, s, 1)
        ob.location.y = 13.4 - (13.4 - ob.location.y) * s
    ring(8.6, 13.9, 0.85, 0.22, white)                     # (R) after intel
    add_text("R", arialb, 1.25, 8.6, 13.9 - 0.45, white, align="CENTER")

    # "pentium": x -11.7..10.6 mm, baseline Y = 5.8
    p = add_text("pentium", arialb, 5.0, -11.7, 5.8, white)
    fit_width(p, -11.7, 10.6)
    ring(12.2, 7.4, 0.85, 0.22, white)
    add_text("R", arialb, 1.25, 12.2, 7.4 - 0.45, white, align="CENTER")

    # four laser-marked lines, left X = -11.5, baselines measured from the scans
    # (scan: 16 chars span 27.4 mm -> 1.75 mm pitch, cap height ~1.7 mm)
    lines = ["A80502133 SY022", "ICOMP INDEX=1110", "L6270288-0165", "INTEL"]
    base = [-7.7, -10.2, -12.65, -15.1]
    pitch = 1.75
    sz = 3.1            # Monaco cap height ~0.73 em -> ~1.7 mm
    probe = add_text("0000000000", mono, sz, 0, 40, ink)
    bpy.context.view_layer.update()
    adv = probe.dimensions.x / 9.75          # approx. advance per char
    bpy.data.objects.remove(probe)
    sx = pitch / adv
    for t, y in zip(lines, base):
        add_text(t, mono, sz, -11.5, y, ink, sx=sx)
    # circled M and (c) on line 4, then '92'93
    yc = base[3] + 0.85
    for k, ch in ((5, "M"), (6, "C")):
        cx = -11.5 + pitch * k + pitch * 0.5
        ring(cx, yc, 0.80, 0.16, ink)
        add_text(ch, mono, 1.3, cx, base[3] + 0.42, ink, align="CENTER", sx=1.1)
    add_text("'92'93", mono, sz, -11.5 + pitch * 7, base[3], ink, sx=sx)

    # pin-1 ejector dot (light, slightly shiny) at the index corner
    disc(-24.765 + 2.0, -24.765 + 1.45, 0.62, dotm)
    bpy.ops.render.render(write_still=True)


def make_lid_texture(path):
    """Pin-side cavity lid marking (laser text, light grey on dark ceramic)."""
    clear()
    render_setup(TEX_LID, LID, LID_COL, path)
    arial = bpy.data.fonts.load("/System/Library/Fonts/Supplemental/Arial.ttf")
    ink = flat_mat("lidink", LID_INK)
    rows = [("L6270288AI", 6.3), ("MALAY   CY", 4.0), ("A80502133", -0.4), ("SY022/SSS", -2.8)]
    for t, y in rows:
        add_text(t, arial, 1.9, -6.5, y, ink, sx=1.05)
    ipp = add_text("iPP", arial, 3.4, -3.0, -7.3, flat_mat("ipp", (70, 70, 75)))
    bpy.ops.render.render(write_still=True)


# ---------------------------------------------------------------- geometry
def chamfered_square(bm, size, z, ch_index, ch_other):
    h = size / 2
    pts = []
    # counter-clockwise, start at front-left (index) corner
    corners = [(-h, -h, ch_index), (h, -h, ch_other), (h, h, ch_other), (-h, h, ch_other)]
    for i, (cx, cy, ch) in enumerate(corners):
        nx, ny = corners[(i + 1) % 4][:2]
        px, py = corners[(i - 1) % 4][:2]
        # point toward previous corner, then toward next corner
        dpx, dpy = (px - cx) / size, (py - cy) / size
        dnx, dny = (nx - cx) / size, (ny - cy) / size
        pts.append((cx + dpx * ch, cy + dpy * ch))
        pts.append((cx + dnx * ch, cy + dny * ch))
    verts = [bm.verts.new((x, y, z)) for x, y in pts]
    return bm.faces.new(verts)


def rounded_square(bm, size, r, z, seg=6):
    h = size / 2 - r
    pts = []
    for cx, cy, a0 in ((h, h, 0), (-h, h, 90), (-h, -h, 180), (h, -h, 270)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    verts = [bm.verts.new((x, y, z)) for x, y in pts]
    return bm.faces.new(verts)


def slab(name, face_fn, z0, z1):
    bm = bmesh.new()
    f = face_fn(bm, z0)
    if f.normal.z > 0:
        f.normal_flip()
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    nv = [g for g in ext["geom"] if isinstance(g, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=nv, vec=(0, 0, z1 - z0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def bevel(ob, width, segments=2):
    mod = ob.modifiers.new("bev", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(40)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    ob.select_set(False)


def planar_uv(ob, size, top_only_z=None, mirror_x=False, fallback=(0.004, 0.5), up=True, flip_y=False):
    me = ob.data
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        n = poly.normal
        use = (n.z > 0.9) if up else (n.z < -0.9)
        for li in poly.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co
            if use:
                x = -v.x if mirror_x else v.x
                y = -v.y if flip_y else v.y
                uv.data[li].uv = (x / size + 0.5, y / size + 0.5)
            else:
                uv.data[li].uv = fallback


def build_pin_mesh(pins):
    """One low-poly pin (8-sided shaft, tapered tip, braze fillet + pad), copied 296x."""
    s = MM
    r = PIN_D / 2
    # profile (radius, z) from tip to body; z in mm, body underside at z = L
    prof = [(0.0, 0.0), (r * 0.62, 0.0), (r, 0.14), (r, L - 0.32), (0.34, L - 0.12),
            (0.62, L - 0.04), (0.70, L - 0.005)]
    sides = [8, 8, 8, 8, 12, 12, 12]
    bm = bmesh.new()
    rings = []
    for (rad, z), n in zip(prof, sides):
        if rad == 0:
            rings.append([bm.verts.new((0, 0, z * s))])
            continue
        rings.append([bm.verts.new((rad * math.cos(2 * math.pi * k / n + math.pi / n) * s,
                                    rad * math.sin(2 * math.pi * k / n + math.pi / n) * s,
                                    z * s)) for k in range(n)])
    for a, b in zip(rings[:-1], rings[1:]):
        if len(a) == 1:
            for k in range(len(b)):
                bm.faces.new((a[0], b[(k + 1) % len(b)], b[k]))
        elif len(a) == len(b):
            n = len(a)
            for k in range(n):
                bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
        else:  # 8 -> 12 bridge with triangles
            na, nb = len(a), len(b)
            ia = ib = 0
            while ia < na or ib < nb:
                if ib < nb and (ia >= na or (ib + 1) / nb <= (ia + 1) / na):
                    bm.faces.new((a[ia % na], b[(ib + 1) % nb], b[ib % nb]))
                    ib += 1
                else:
                    bm.faces.new((a[ia % na], a[(ia + 1) % na], b[ib % nb]))
                    ia += 1
    # (top face is hidden inside the ceramic -> left open)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    src_v = [v.co.copy() for v in bm.verts]
    src_f = [[v.index for v in f.verts] for f in (bm.verts.index_update() or bm.faces)]
    bm.free()

    out = bmesh.new()
    for (r_, c_) in pins:
        x, y = pin_xy(r_, c_)
        off = Vector((x * s, y * s, 0))
        vs = [out.verts.new(co + off) for co in src_v]
        for f in src_f:
            out.faces.new([vs[i] for i in f])
    me = bpy.data.meshes.new("pins")
    out.to_mesh(me)
    out.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new("pins", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def build_model(top_img_path, lid_img_path):
    clear()
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    s = MM
    pins = pin_list()

    top_img = bpy.data.images.load(top_img_path)
    lid_img = bpy.data.images.load(lid_img_path)
    m_cer = new_mat("ceramic", lin(CERAMIC), rough=0.62, image=top_img)
    m_lid = new_mat("cavity_lid", lin(LID_COL), rough=0.38, image=lid_img)
    m_gold = new_mat("gold", (1.0, 0.77, 0.36), rough=0.24, metal=1.0)
    m_ring = new_mat("seal_ring", (0.80, 0.80, 0.78), rough=0.30, metal=1.0)

    # ceramic body: z = L .. L + A (mm)
    body = slab("ceramic", lambda bm, z: chamfered_square(bm, D * s, z, CHAMFER_INDEX * s,
                                                          CHAMFER_OTHER * s), L * s, (L + A) * s)
    bevel(body, 0.18 * s, 2)
    planar_uv(body, D * s)
    body.data.materials.append(m_cer)

    # seal ring + dark lid on the pin side
    ringo = slab("seal_ring", lambda bm, z: rounded_square(bm, RING * s, 2.4 * s, z),
                 (L - 0.30) * s, (L + 0.01) * s)
    bevel(ringo, 0.08 * s, 1)
    ringo.data.materials.append(m_ring)
    lid = slab("cavity_lid", lambda bm, z: rounded_square(bm, LID * s, 1.9 * s, z),
               (L - LID_H) * s, (L - 0.2) * s)
    bevel(lid, 0.12 * s, 2)
    # seen from below (chip flipped over its X axis) the lid text reads upright, not mirrored
    planar_uv(lid, LID * s, mirror_x=False, flip_y=True, fallback=(0.01, 0.01), up=False)
    lid.data.materials.append(m_lid)

    # small gold tab at the lid corner nearest the index corner (seen on all photos)
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.22 * s, depth=1.6 * s,
                                        location=(-(RING / 2 - 0.1) * s, -(RING / 2 - 0.1) * s,
                                                  (L - 0.18) * s),
                                        rotation=(math.radians(90), 0, math.radians(45)))
    tab = bpy.context.object
    tab.name = "gold_tab"
    tab.data.materials.append(m_gold)

    pins_ob = build_pin_mesh(pins)
    pins_ob.data.materials.append(m_gold)

    # join everything into one object, origin at bottom centre (pin tips z = 0)
    for o in bpy.context.scene.objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    body.name = "intel_pentium_A80502133"
    body.data.name = "intel_pentium_A80502133"
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return body, len(pins)


def main():
    top_png = os.path.join(TEX, "top_marking.png")
    lid_png = os.path.join(TEX, "lid_marking.png")
    make_top_texture(top_png)
    make_lid_texture(lid_png)
    ob, n = build_model(top_png, lid_png)

    blend = os.path.join(ROOT, "intel-pentium.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend)

    glb = os.path.join(ROOT, "intel-pentium.glb")
    bpy.ops.export_scene.gltf(
        filepath=glb, export_format="GLB", export_yup=True, use_selection=False,
        export_apply=True, export_image_format="WEBP", export_materials="EXPORT",
        export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
        export_draco_position_quantization=14, export_draco_normal_quantization=10,
        export_draco_texcoord_quantization=12, export_cameras=False, export_lights=False)
    shutil.copy2(glb, os.path.join(PUBLIC, "intel-pentium.glb"))
    tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    print("BUILD_OK pins=%d tris=%d glb=%d bytes dims_mm=%s" % (
        n, tris, os.path.getsize(glb), tuple(round(d * 1000, 3) for d in ob.dimensions)))


main()
