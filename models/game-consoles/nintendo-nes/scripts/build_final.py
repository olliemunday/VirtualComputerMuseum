"""Finish stage for the NES-001 exterior: draft .blend -> NES-001_final.blend.

The saved draft (NES-001_draft.blend) holds hand corrections that
build_draft.py does not reproduce, so the reproducible chain is:

    Blender -b NES-001_draft.blend --python scripts/build_final.py [-- out.blend]

The draft file is opened, edited in memory and written to NES-001_final.blend
(or to the optional path after "--"). The draft on disk is never saved.
Materials stay procedural. No UVs, no baking, no export.

All dimensions below are millimetres in world space (X width, -Y front,
Z up, origin at the foot plane).
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

MM = 0.001
HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.path.dirname(HERE)
DRAFT = os.path.join(FOLDER, "NES-001_draft.blend")
FINAL = os.path.join(FOLDER, "NES-001_final.blend")
ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(ARGV[0]) if ARGV else FINAL

if os.path.abspath(bpy.data.filepath) != os.path.abspath(DRAFT):
    raise SystemExit("Open NES-001_draft.blend with -b first (got %r)" % bpy.data.filepath)
if os.path.abspath(OUT) == os.path.abspath(DRAFT):
    raise SystemExit("Refusing to overwrite the draft")
# The edits below match draft coordinates with tolerances; a changed draft
# must fail loudly rather than be mis-edited.
DRAFT_MD5 = "9a3f8479bda87535208c1f41a8db5014"
import hashlib
with open(DRAFT, "rb") as _fh:
    _md5 = hashlib.md5(_fh.read()).hexdigest()
if _md5 != DRAFT_MD5:
    raise SystemExit("NES-001_draft.blend changed (md5 %s); re-check build_final.py first" % _md5)

scene = bpy.context.scene
scene.name = "Computeum | NES-001 exterior final"
REPORT = []


def log(*a):
    s = " ".join(str(x) for x in a)
    REPORT.append(s)
    print("[final]", s)


# ---------------------------------------------------------------- helpers
def O(name):
    o = bpy.data.objects.get(name)
    if o is None:
        raise KeyError(name)
    return o


def V3(x, y, z):
    return Vector((x * MM, y * MM, z * MM))


def coll(name):
    return bpy.data.collections[name]


C_SHELL = "01 | Two-tone enclosure"
C_DOOR = "02 | Cartridge flap and bay"
C_FRONT = "03 | Front controls and controller sockets"
C_IO = "04 | Rear RF and right-side AV"
C_UNDER = "05 | Underside"


def delete(name):
    o = bpy.data.objects.get(name)
    if o is None:
        return
    me = o.data if o.type == "MESH" else None
    bpy.data.objects.remove(o, do_unlink=True)
    if me is not None and me.users == 0:
        bpy.data.meshes.remove(me)


def parent_keep(child, parent):
    mw = child.matrix_world.copy()
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()
    child.matrix_world = mw


def edit_world(o, fn):
    """Move base-mesh vertices with fn(world_mm Vector) -> world_mm Vector."""
    mw = o.matrix_world
    inv = mw.inverted()
    for v in o.data.vertices:
        w = (mw @ v.co) / MM
        v.co = inv @ (fn(w) * MM)
    o.data.update()


def add_finish_mods(o, width, segments=2):
    b = o.modifiers.new("Bevel", "BEVEL")
    b.width = width * MM
    b.segments = segments
    b.limit_method = "ANGLE"
    b.angle_limit = math.radians(30)
    b.harden_normals = True
    o.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")


def new_obj(name, verts_mm, faces, mat, col, parent, bevel=None, recalc=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([Vector(v) * MM for v in verts_mm], [], faces)
    me.validate()
    me.update()
    if recalc:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
    o = bpy.data.objects.new(name, me)
    coll(col).objects.link(o)
    if mat is not None:
        me.materials.append(mat)
    if parent is not None:
        o.parent = parent
        o.matrix_parent_inverse = parent.matrix_world.inverted()
    if bevel:
        add_finish_mods(o, *bevel)
    return o


def box_geo(x0, x1, y0, y1, z0, z1, base=0):
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return v, [tuple(i + base for i in q) for q in f]


def box(name, x0, x1, y0, y1, z0, z1, mat, col, parent, bevel=None):
    v, f = box_geo(x0, x1, y0, y1, z0, z1)
    return new_obj(name, v, f, mat, col, parent, bevel)


def cyl_geo(axis, c1, c2, r, a0, a1, n=32, base=0):
    """Closed cylinder along axis ('X','Y','Z'); (c1, c2) are the other two coords."""
    verts, faces = [], []
    for a in (a0, a1):
        for i in range(n):
            t = 2 * math.pi * i / n
            p, q = c1 + r * math.cos(t), c2 + r * math.sin(t)
            verts.append({"X": (a, p, q), "Y": (p, a, q), "Z": (p, q, a)}[axis])
    faces.append(tuple(base + i for i in range(n)))
    faces.append(tuple(base + n + i for i in reversed(range(n))))
    for i in range(n):
        j = (i + 1) % n
        faces.append((base + i, base + j, base + n + j, base + n + i))
    return verts, faces


def bevel_mod(o):
    return next(m for m in o.modifiers if m.type == "BEVEL")


def material(name):
    return bpy.data.materials[name]


def principled(m):
    for n in m.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            return n
    raise KeyError(m.name)


def apply_boolean(target, cutter, solver="EXACT", op="DIFFERENCE"):
    """Difference (or union) cutter into target's base mesh; cutter faces keep their material."""
    saved = [(m, m.show_viewport) for m in target.modifiers]
    for m, _ in saved:
        m.show_viewport = False
    mod = target.modifiers.new("_cut", "BOOLEAN")
    mod.operation = op
    mod.solver = solver
    mod.object = cutter
    try:
        mod.material_mode = "TRANSFER"
    except Exception:
        pass
    try:
        mod.use_hole_tolerant = True
    except Exception:
        pass
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    me = bpy.data.meshes.new_from_object(target.evaluated_get(dg))
    target.modifiers.remove(mod)
    for m, s in saved:
        m.show_viewport = s
    old = target.data
    target.data = me
    me.name = old.name
    if old.users == 0:
        bpy.data.meshes.remove(old)


def cutter(name, verts, faces, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata([Vector(v) * MM for v in verts], [], faces)
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    o.hide_render = True
    return o


def drop(o):
    me = o.data
    bpy.data.objects.remove(o, do_unlink=True)
    if me.users == 0:
        bpy.data.meshes.remove(me)


def eval_world_mesh(o, dg):
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    mw = ev.matrix_world
    verts = [mw @ v.co for v in me.vertices]
    polys = [tuple(p.vertices) for p in me.polygons]
    ev.to_mesh_clear()
    return verts, polys


def bvh_of(o, dg):
    v, p = eval_world_mesh(o, dg)
    return BVHTree.FromPolygons(v, p) if p else None


def nonmanifold_count(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    n = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()
    return n


# ---------------------------------------------------------------- 1. names
RENAME = {
    "NES-001 | asset origin at foot plane": "NES-001",
    "Upper shell | light ABS main moulding": "Upper shell",
    "Lower shell | tapered base with external pockets": "Lower shell",
    "Shell split | dark joining land": "Shell seam | dark land",
    "Charcoal trim | crown, front and rear": "Charcoal band",
    "Controller stripe | lower panel": "Charcoal band | controller panel",
    "Controller stripe | top panel": "Charcoal band | number strip",
    "Top grille | 21 transverse ribs, draft pitch": "Grille",
    "Vent pocket | dark backing": "Grille | dark backing",
    "Flap pivot | rotate local X to inspect": "Cartridge flap pivot",
    "Cartridge flap | L-profile cover": "Cartridge flap",
    "Cartridge flap | finger lip": "Cartridge flap | pull lip",
    "SVG door print | Nintendo": "Cartridge flap | print Nintendo",
    "SVG door print | Entertainment System": "Cartridge flap | print Entertainment System",
    "Cartridge bay | blind opening shadow (extent not measured)": "Cartridge bay | back shadow (estimated)",
    "Cartridge bay | broad throat floor": "Cartridge bay | throat floor",
    "Cartridge bay | simple upper reveal": "Cartridge bay | upper reveal",
    "Control bay | inset backing": "Control panel",
    "POWER | button cap": "Power button",
    "POWER | draft legend": "Power button | legend",
    "RESET | button cap": "Reset button",
    "RESET | draft legend": "Reset button | legend",
    "Power indicator | dark red lens": "Status LED",
    "Controller 1 | numeral": "Controller port 1 | numeral",
    "Controller 2 | numeral": "Controller port 2 | numeral",
    "Rear I/O | inset fascia": "Rear I/O | panel",
    "Rear | AC adapter barrel socket": "Rear I/O | AC adapter barrel",
    "Rear | AC adapter centre contact": "Rear I/O | AC adapter pin",
    "Rear CH 3 / CH 4 | slider": "Rear I/O | channel switch",
    "Switch grip": "Rear I/O | channel switch rib 1",
    "Switch grip.001": "Rear I/O | channel switch rib 2",
    "Switch grip.002": "Rear I/O | channel switch rib 3",
    "Rear | RF output ring": "Rear I/O | RF jack",
    "Right A/V | recessed fascia": "Side A/V | panel",
    "AUDIO | RCA collar": "Side A/V | audio jack collar",
    "AUDIO | RCA insert": "Side A/V | audio jack insert",
    "VIDEO | RCA collar": "Side A/V | video jack collar",
    "VIDEO | RCA insert": "Side A/V | video jack insert",
    "Right legend | AUDIO": "Side A/V | legend AUDIO",
    "Right legend | VIDEO": "Side A/V | legend VIDEO",
    "Foot 1 | rubber": "Foot | front left",
    "Foot 2 | rubber": "Foot | front right",
    "Foot 3 | rubber": "Foot | rear left",
    "Foot 4 | rubber": "Foot | rear right",
    "Underside | accessory cover face": "Underside | accessory cover",
    "Underside | accessory cover silhouette": "Underside | accessory cover rim",
    "Underside | cover grip inset": "Underside | accessory cover grip",
    "Underside | low cover surround": "Underside | accessory cover surround",
    "Underside | data label region": "Underside | rating label",
    "Underside | model identifier": "Underside | rating label print",
    "Underside | secondary label region": "Underside | secondary label",
    "Underside | serial label placeholder": "Underside | blank label area",
}
for old, new in RENAME.items():
    O(old).name = new
    if O(new).type == "MESH":
        O(new).data.name = new
ROOT = O("NES-001")
PIVOT = O("Cartridge flap pivot")
ROOT["stage"] = "Finish / exterior only (procedural materials, no UVs, not exported)"
log("renamed", len(RENAME), "objects")

# ---------------------------------------------------------------- 2. materials
def srgb_to_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


MAT_RENAME = {
    "ABS | warm light grey": "ABS | light grey (upper)",
    "ABS | medium warm grey": "ABS | mid grey (lower)",
    "ABS | button grey": "ABS | button grey",
}
for old, new in MAT_RENAME.items():
    material(old).name = new

# Photo-sampled (Evan-Amos FR/BL, same-light pairs): flap front sRGB 0.743 vs
# lower front 0.53 -> linear ratio ~2.1. Upper kept near the draft value.
TONES = {
    "ABS | light grey (upper)": ((0.585, 0.572, 0.535), 0.62),
    "ABS | mid grey (lower)": ((0.272, 0.266, 0.265), 0.62),
    "ABS | button grey": ((0.300, 0.293, 0.288), 0.55),
    "ABS | charcoal stripe": ((0.019, 0.018, 0.020), 0.50),
}
for name, (rgb, rough) in TONES.items():
    b = principled(material(name))
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough


def micro_bump(m, strength=0.035):
    nt = m.node_tree
    if nt.nodes.get("Micro texture"):
        return
    b = principled(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-900, -300)
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.name = nz.label = "Micro texture"
    nz.location = (-650, -300)
    nz.inputs["Scale"].default_value = 2200.0
    nz.inputs["Detail"].default_value = 2.0
    bp = nt.nodes.new("ShaderNodeBump")
    bp.location = (-400, -300)
    bp.inputs["Strength"].default_value = strength
    bp.inputs["Distance"].default_value = 0.00004
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])


for name in ("ABS | light grey (upper)", "ABS | mid grey (lower)", "ABS | button grey",
             "ABS | charcoal stripe", "ABS | socket moulding"):
    micro_bump(material(name))


def new_material(name, rgb, rough, metal=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = principled(m)
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m


M_LED = new_material("LED | status red", (0.10, 0.008, 0.010), 0.22)
bl = principled(M_LED)
bl.inputs["Emission Color"].default_value = (1.0, 0.06, 0.03, 1)
bl.inputs["Emission Strength"].default_value = 0.0  # off; scene wiring raises it
M_LED["computeum_note"] = "Emission Strength 0 = off. Set ~4 for lit."
M_RFW = new_material("RCA | white insulator", (0.72, 0.71, 0.69), 0.45)
M_STRIP = new_material("ABS | legend strip grey", (0.150, 0.147, 0.147), 0.6)
micro_bump(M_STRIP)
M_UP = material("ABS | light grey (upper)")
M_LOW = material("ABS | mid grey (lower)")
M_REC = material("Recess | deep neutral")
M_SOCK = material("ABS | socket moulding")
M_INK = material("Ink | console red")
M_CHAR = material("ABS | charcoal stripe")

# ---------------------------------------------------------------- 3. shell edges
for n in ("Upper shell", "Upper shell | right shoulder"):
    b = bevel_mod(O(n))
    b.width = 1.3 * MM
    b.segments = 4
log("upper shell edge bevel 0.86 -> 1.30 mm, 4 segments")

# ---------------------------------------------------------------- 4. cartridge flap
# Seat the flap 0.9 mm behind the shell front and 1.2 mm below the shell top,
# as the photos show a step at the left edge and along the rear top groove.
# Inner faces are unchanged so bay clearances stay as drafted.
FLAP_FRONT, FLAP_TOP = -98.0, 87.8


def flap_fn(w):
    x, y, z = w
    if abs(y + 97.9) < 0.05 and abs(z - 88.8) < 0.05:
        return Vector((x, -97.2, FLAP_TOP))
    if abs(y + 98.9) < 0.05:
        y = FLAP_FRONT
    if abs(z - 88.8) < 0.05:
        z = FLAP_TOP
    if abs(z - 87.7) < 0.05:
        z = 86.9
    return Vector((x, y, z))


edit_world(O("Cartridge flap"), flap_fn)
bevel_mod(O("Cartridge flap")).width = 0.55 * MM
log("flap front y -98.9 -> %.1f, top z 88.8 -> %.1f (step 1.2 mm to shell)" % (FLAP_FRONT, FLAP_TOP))

PRINT_OFFSET = 0.12  # mm in front of the carrying surface (bake source decals)
PRINT_Y = FLAP_FRONT - PRINT_OFFSET

# Wordmark: the draft stacked SYSTEM under ENTERTAINMENT and stretched the row
# 2.4x wide. Production door: one line "ENTERTAINMENT SYSTEM(tm)" under
# "Nintendo(R)", about 1.87x the Nintendo width, letters ~3.4 mm high.
es = O("Cartridge flap | print Entertainment System")
bm = bmesh.new()
bm.from_mesh(es.data)
bm.verts.ensure_lookup_table()
mw, inv = es.matrix_world, es.matrix_world.inverted()
seen, islands = set(), []
for v in bm.verts:
    if v.index in seen:
        continue
    stack, comp = [v], []
    seen.add(v.index)
    while stack:
        a = stack.pop()
        comp.append(a)
        for e in a.link_edges:
            b2 = e.other_vert(a)
            if b2.index not in seen:
                seen.add(b2.index)
                stack.append(b2)
    islands.append(comp)
ROW_A_X0, ROW_A_Z0, ROW_B_X0, ROW_B_Z0 = -88.5, 64.82, -67.93, 62.40
ROW_A_W = 78.30          # ENTERTAINMENT, draft units
WORD_GAP = 4.5           # draft units, about one letter
FX = 74.5 / (ROW_A_W + WORD_GAP + 37.23)   # ENT..M target 74.5 mm
FZ = 3.40 / 1.73
TOP = 66.55
BASE = TOP - 3.40
nA = nB = 0
for comp in islands:
    zmax = max((mw @ c.co).z / MM for c in comp)
    rowA = zmax > 65.0
    nA += rowA
    nB += not rowA
    for c in comp:
        x, y, z = (mw @ c.co) / MM
        if rowA:
            nx = ROW_A_X0 + (x - ROW_A_X0) * FX
            nz = BASE + (z - ROW_A_Z0) * FZ
        else:
            nx = ROW_A_X0 + (ROW_A_W + WORD_GAP) * FX + (x - ROW_B_X0) * FX
            nz = BASE + (z - ROW_B_Z0) * FZ
        c.co = inv @ (Vector((nx, PRINT_Y, nz)) * MM)
bm.to_mesh(es.data)
bm.free()
es.data.update()
log("wordmark: %d row-A and %d row-B islands re-laid on one line, fx %.3f fz %.3f" % (nA, nB, FX, FZ))

ni = O("Cartridge flap | print Nintendo")
bm = bmesh.new()
bm.from_mesh(ni.data)
loose = [v for v in bm.verts if not v.link_faces]
bmesh.ops.delete(bm, geom=loose, context="VERTS")
bm.to_mesh(ni.data)
bm.free()
NIN_BASE = 69.43
edit_world(ni, lambda w: Vector((w.x, PRINT_Y, NIN_BASE + (w.z - NIN_BASE) * 0.90)))
log("Nintendo print: removed %d loose verts, height x0.90 (photo width/height ~8.0)" % len(loose))

# Pull lip: tapered finger ridge on the flap's lower edge, ~41-60 % of the
# flap width in both front photos. Ends blend into the flap face.
lip_old = O("Cartridge flap | pull lip")
lip_old.name = "_lip_old"
SEC = [(-97.7, 55.05), (-99.25, 55.05), (-99.42, 55.55), (-99.15, 56.95), (-97.7, 57.40)]
END_K = (-97.9 + 97.7) / (-99.42 + 97.7)
LX0, LX1, TAPER = -33.6, -5.6, 2.4


def lip_sec(k, zk):
    zc = 56.2
    return [(-97.7 + (y + 97.7) * k, zc + (z - zc) * zk) for y, z in SEC]


secs = [(LX0, lip_sec(END_K, 0.55)), (LX0 + TAPER, lip_sec(1, 1)),
        (LX1 - TAPER, lip_sec(1, 1)), (LX1, lip_sec(END_K, 0.55))]
lv, lf = [], []
n = len(SEC)
for x, s in secs:
    lv += [(x, y, z) for y, z in s]
for i in range(len(secs) - 1):
    for j in range(n):
        a, b2 = i * n + j, i * n + (j + 1) % n
        lf.append((a, b2, b2 + n, a + n))
lf.append(tuple(range(n)))
lf.append(tuple((len(secs) - 1) * n + j for j in reversed(range(n))))
lip = new_obj("Cartridge flap | pull lip", lv, lf, M_UP, C_DOOR, PIVOT, bevel=(0.25, 2))
drop(lip_old)
log("pull lip rebuilt: x %.1f..%.1f, 1.4 mm proud, 2.35 mm tall, tapered ends" % (LX0, LX1))

# ---------------------------------------------------------------- 4b. cartridge bay
# The draft had a shallow blind recess: a raised throat floor at the sill and a
# flat black plane ~33 mm behind the opening. Replace it with a real cavity cut
# into the upper shell: a tunnel running back under the roof to a back wall
# behind the cartridge connector, with its floor lowered below the sill.
# Estimate from patent D299,726 fig. 2 and a 120 x 133 x 17 mm cartridge; no
# measured internal dimensions exist in the pack. Exterior only: plain tray and
# a connector block with one long slot, no pins, springs, PCB or shield.
BAY_XL, BAY_XR = -89.40, 48.90   # liner inner faces (the draft return inner faces)
BAY_FRONT = -91.60               # cavity front wall, under the sill lip
BAY_BACK = 48.00                 # back wall front face
BAY_FLOOR = 45.40                # cut floor, through the seam land into the lower shell (top 46.7)
BAY_ROOF = 82.00                 # roof liner underside behind the opening (shell top 89)
TRAY_TOP = 47.00
BAY_C = (BAY_XL + BAY_XR) / 2    # -20.25, on the flap pivot x (-20)
WALL_TOP_FRONT = 84.00           # under the flap; the flap's rear edge dips to ~84.5 at -65 deg
SILL_BACK = -91.20               # sill lip overhangs the cut front wall by 0.4 mm
CONN_X0, CONN_X1 = BAY_C - 50.0, BAY_C + 50.0
CONN_Y0, CONN_Y1, CONN_Z1 = 38.0, 46.4, 60.0
SLOT_Z0, SLOT_Z1, SLOT_DEPTH = 55.0, 57.2, 6.0

# Cavity cutter: each liner face is 1.0 mm in front of the cut face it hides.
CUT_X0, CUT_X1 = BAY_XL - 1.0, BAY_XR + 1.0
CUT_Y0, CUT_Y1 = BAY_FRONT, BAY_BACK + 1.0
CUT_Z0, CUT_Z1 = BAY_FLOOR, BAY_ROOF + 1.0
# Skin left to the shell outer faces (X -128/53.70, Y -99.2/100.8, top Z 89) and
# to the POWER/RESET control pocket (top Z 44.6, back Y -96.65; button pockets
# reach Y -90.0 but only up to Z ~33).
SKIN = {"left": CUT_X0 + 128.0, "right (to +X face 53.70)": 53.70 - CUT_X1,
        "front": CUT_Y0 + 99.2, "rear": 100.8 - CUT_Y1,
        "floor (to lower shell bottom 3.3)": CUT_Z0 - 3.3, "roof (to top 89)": 89.0 - CUT_Z1,
        "control pocket (box distance)": math.sqrt(max(0.0, CUT_Y0 + 96.65) ** 2
                                                   + max(0.0, CUT_Z0 - 44.6) ** 2)}
for k, s in SKIN.items():
    if s < 1.0:
        raise SystemExit("bay cut leaves only %.2f mm %s skin" % (s, k))

for old in ("Cartridge bay | back shadow (estimated)", "Cartridge bay | throat floor",
            "Cartridge bay | upper reveal", "Cartridge bay | left return",
            "Cartridge bay | right return"):
    delete(old)

M_LINER = new_material("ABS | bay liner dark grey", (0.040, 0.039, 0.039), 0.62)
M_TRAY = new_material("ABS | bay tray grey", (0.062, 0.061, 0.060), 0.55)
micro_bump(M_LINER)
micro_bump(M_TRAY)

v, f = box_geo(CUT_X0, CUT_X1, CUT_Y0, CUT_Y1, CUT_Z0, CUT_Z1)
c = cutter("_bay cavity", v, f, M_LINER)


def bisect_world(o, planes):
    """Split o's base mesh along world planes [(co_mm, normal)]. Done before a
    boolean so the hole sits inside its own face cell: otherwise the exact solver
    bridges the hole to corners on bevelled edges and the bevel bulges out."""
    inv = o.matrix_world.inverted()
    bm = bmesh.new()
    bm.from_mesh(o.data)
    for co, no in planes:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
                               plane_co=inv @ (Vector(co) * MM), plane_no=(inv.to_3x3() @ Vector(no)).normalized())
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()


def bake_bevel(o):
    """Apply o's Bevel modifier into its base mesh (WeightedNormal stays live).
    Bevel 'clamp overlap' scales the whole object's bevel down to its tightest
    spot, so the small bay/hinge cuts would otherwise shrink the 1.3 mm shell
    bevel everywhere (measured: to ~0.5 mm). Cut edges made afterwards stay crisp."""
    b = bevel_mod(o)
    saved = [(m, m.show_viewport) for m in o.modifiers if m != b]
    for m, _ in saved:
        m.show_viewport = False
    dg_ = bpy.context.evaluated_depsgraph_get()
    dg_.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg_))
    for m, s in saved:
        m.show_viewport = s
    o.modifiers.remove(b)
    old = o.data
    o.data = me
    me.name = old.name
    if old.users == 0:
        bpy.data.meshes.remove(old)


# Lower shell and seam land keep a live bevel: later sections cut the control
# and port pockets into the lower shell with its bevel live, as before.
BAKED_BEVEL = {"Upper shell": 1.30}
for nm, w in BAKED_BEVEL.items():
    assert abs(bevel_mod(O(nm)).width / MM - w) < 0.01, nm
    bake_bevel(O(nm))
    log("  baked %s: nonmanifold %d" % (nm, nonmanifold_count(O(nm))))
log("bevel applied into the mesh before the bay/hinge cuts: " + ", ".join(
    "%s %.2f mm" % kv for kv in BAKED_BEVEL.items()))

CELL = [((CUT_X0 - 0.5, 0, 0), (1, 0, 0)), ((CUT_X1 + 0.5, 0, 0), (1, 0, 0)),
        ((0, CUT_Y0 - 0.5, 0), (0, 1, 0)), ((0, CUT_Y1 + 0.5, 0), (0, 1, 0))]
for nm in ("Upper shell", "Shell seam | dark land", "Lower shell"):
    bisect_world(O(nm), CELL)
    apply_boolean(O(nm), c)
drop(c)
log("bay cavity cut into upper shell, seam land and lower shell top: X %.1f..%.1f Y %.1f..%.1f Z %.1f..%.1f; min skin %.2f mm" % (
    CUT_X0, CUT_X1, CUT_Y0, CUT_Y1, CUT_Z0, CUT_Z1, min(SKIN.values())))

# Sill: keep the stepped front lip, trim its top from Y -62.1 back to a 3.35 mm lip.
edit_world(O("Cartridge bay | sill"), lambda w: Vector((w.x, SILL_BACK if w.y > -93.0 else w.y, w.z)))


def extrude_x(name, prof, x0, x1, mat, bevel):
    n = len(prof)
    verts = [(x0, y, z) for y, z in prof] + [(x1, y, z) for y, z in prof]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return new_obj(name, verts, faces, mat, C_DOOR, ROOT, bevel=bevel)


WALL_Z0, WALL_TOP_TUNNEL, WALL_Y1 = BAY_FLOOR - 0.3, BAY_ROOF + 0.5, BAY_BACK + 0.75
# Left wall: tall under the flap (as the draft return), roof height behind Y -62.
# Its outer part is buried in the solid shell beside the cut.
prof = [(-95.54, WALL_Z0), (WALL_Y1, WALL_Z0), (WALL_Y1, WALL_TOP_TUNNEL),
        (-62.25, WALL_TOP_TUNNEL), (-62.25, WALL_TOP_FRONT), (-95.54, WALL_TOP_FRONT)]
extrude_x("Cartridge bay | left wall", prof, -93.70, BAY_XL, M_LINER, (0.45, 2))
# Right wall: under the flap it reaches the charcoal band (as the draft return);
# below Z 54.2 and behind Y -62 it stays 1.7 mm inside the shell's +X face.
rw = box("Cartridge bay | right wall", BAY_XR, 52.00, -95.54, WALL_Y1, WALL_Z0, WALL_TOP_TUNNEL,
         M_LINER, C_DOOR, ROOT, bevel=(0.45, 2))
v, f = box_geo(BAY_XR, 53.62, -95.54, -62.25, 54.57, WALL_TOP_FRONT)
c = cutter("_right wall upper", v, f, M_LINER)
apply_boolean(rw, c, op="UNION")
drop(c)
box("Cartridge bay | roof liner", CUT_X0 - 0.2, CUT_X1 + 0.2, -62.40, BAY_BACK + 0.6,
    BAY_ROOF, BAY_ROOF + 1.5, M_LINER, C_DOOR, ROOT, bevel=(0.4, 2))
box("Cartridge bay | back wall", CUT_X0 - 0.3, CUT_X1 + 0.3, BAY_BACK, BAY_BACK + 1.5,
    BAY_FLOOR - 0.5, BAY_ROOF + 0.7, M_LINER, C_DOOR, ROOT, bevel=(0.4, 2))
# Tray: plain plate, 1.2 mm gap to the liner all round; bottom buried 0.4 mm.
box("Cartridge bay | floor tray", BAY_XL + 1.2, BAY_XR - 1.2, BAY_FRONT + 1.2, BAY_BACK - 1.2,
    BAY_FLOOR - 0.4, TRAY_TOP, M_TRAY, C_DOOR, ROOT, bevel=(0.5, 2))
# Connector: block on the tray's back edge with one long front-facing slot
# (72-pin card edge, 36 x 2.54 mm = 91.4 mm). No pins.
conn = box("Cartridge bay | connector slot", CONN_X0, CONN_X1, CONN_Y0, CONN_Y1,
           TRAY_TOP - 0.2, CONN_Z1, M_SOCK, C_DOOR, ROOT, bevel=(0.3, 2))
v, f = box_geo(BAY_C - 46.0, BAY_C + 46.0, CONN_Y0 - 1.0, CONN_Y0 + SLOT_DEPTH, SLOT_Z0, SLOT_Z1)
c = cutter("_connector slot", v, f, M_REC)
apply_boolean(conn, c)
drop(c)
log("bay: clear W %.1f (X %.1f..%.1f), tray top Z %.1f (%.1f below sill top 56.9), roof Z %.1f "
    "(clear H %.1f), front wall Y %.1f, connector face Y %.1f, back wall Y %.1f" % (
        BAY_XR - BAY_XL, BAY_XL, BAY_XR, TRAY_TOP, 56.9 - TRAY_TOP, BAY_ROOF, BAY_ROOF - TRAY_TOP,
        BAY_FRONT, CONN_Y0, BAY_BACK))

# ---------------------------------------------------------------- 4c. flap hinge
# reference/round3/ifixit_nes_cartridge_cover_open_housing.jpg shows the
# detached flap: a short round pivot pin sticks out along the flap's length
# (X) from each end, at the rear edge of the top leg, so the flap turns about
# a transverse axis through its own rear top edge. The draft pivot floated
# 1 mm above the flap top. Move it into the top leg near its rear edge and add
# the two pins. Bevel zones of the shell/band edges limit the pin size: the
# pin centre must stay >2.4 mm below the top and in front of the notch back.
HINGE_Y, HINGE_Z = -64.60, 86.50   # top leg spans Z 85.92..87.80, rear edge Y -62.66
PIN_R = 0.85
kids = [(ch, ch.matrix_world.copy()) for ch in PIVOT.children]
PIVOT.location = PIVOT.parent.matrix_world.inverted() @ V3(-20.0, HINGE_Y, HINGE_Z) \
    if PIVOT.parent else V3(-20.0, HINGE_Y, HINGE_Z)
bpy.context.view_layer.update()
for ch, mw in kids:
    ch.matrix_world = mw
bpy.context.view_layer.update()
# Pins: 0.18 mm into the flap end, 1.6 mm into a 1.05 mm-radius bore in the
# upper-shell notch side (X -94.5) and in the charcoal band (X 53.92).
BORE_R = 1.05
for side, xa, xb, (ba, bb), tgt, bmat in (
        ("left", -96.10, -93.75, (-96.60, -94.25), "Upper shell", M_UP),
        ("right", 53.09, 55.52, (53.67, 56.02), "Charcoal band", M_CHAR)):
    v, f = cyl_geo("X", HINGE_Y, HINGE_Z, PIN_R, xa, xb, n=24)
    new_obj("Cartridge flap | hinge pin " + side, v, f, M_UP, C_DOOR, PIVOT)
    v, f = cyl_geo("X", HINGE_Y, HINGE_Z, BORE_R, ba, bb, n=24)
    c = cutter("_hinge bore " + side, v, f, bmat)
    apply_boolean(O(tgt), c)
    drop(c)
    log("  hinge bore in %s: nonmanifold %d" % (tgt, nonmanifold_count(O(tgt))))
log("flap hinge: pivot moved to (-20.0, %.2f, %.2f) inside the top leg's rear edge; "
    "pins r %.2f mm at both ends" % (HINGE_Y, HINGE_Z, PIN_R))

# ---------------------------------------------------------------- 5. grille
# Photo profiles across the vent (FR and BR) show 21 slats / 20 gaps plus a
# thin border gap at each black crown block. Pitch 5.9 mm, rib 3.6, gap 2.3.
g = O("Grille")
g_old_data = g.data
POCKET_Y0, POCKET_Y1 = -61.70, 62.20
N_RIB, RIB_W, GAP = 21, 3.60, 2.30
span = N_RIB * RIB_W + (N_RIB - 1) * GAP
y0 = POCKET_Y0 + ((POCKET_Y1 - POCKET_Y0) - span) / 2
gv, gf = [], []
for i in range(N_RIB):
    ya = y0 + i * (RIB_W + GAP)
    v, f = box_geo(55.08, 94.02, ya, ya + RIB_W, 83.70, 88.68, base=len(gv))
    gv += v
    gf += f
me = bpy.data.meshes.new("Grille")
me.from_pydata([Vector(p) * MM for p in gv], [], gf)
me.update()
for m in g_old_data.materials:
    me.materials.append(m)
inv = g.matrix_world.inverted()
for vv in me.vertices:
    vv.co = inv @ vv.co
g.data = me
if g_old_data.users == 0:
    bpy.data.meshes.remove(g_old_data)
me.name = "Grille"
gb = O("Grille | dark backing")
edit_world(gb, lambda w: Vector((w.x, w.y, 83.30 if w.z < 83.68 else 83.90)))
log("grille: %d ribs, pitch %.2f, border gap %.2f mm; ribs seated 0.2 mm into backing" % (
    N_RIB, RIB_W + GAP, y0 - POCKET_Y0))

# ---------------------------------------------------------------- 6. front controls
# Real pockets for POWER/RESET and the LED, cut through the control panel and
# into the lower shell; cutter faces carry the dark recess material.
LS = O("Lower shell")
CP = O("Control panel")
log("lower shell non-manifold edges before booleans:", nonmanifold_count(LS))
CLR = 0.5
buttons = {}
for nm, (x0, x1) in (("Power button", (-86.7, -62.1)), ("Reset button", (-57.3, -32.7))):
    z0, z1 = 18.1, 32.45
    buttons[nm] = (x0, x1, z0, z1)
    v, f = box_geo(x0 - CLR, x1 + CLR, -98.2, -90.0, z0 - CLR, z1 + CLR)
    c = cutter("_cut_" + nm, v, f, M_REC)
    apply_boolean(CP, c)
    apply_boolean(LS, c)
    drop(c)
    cap = O(nm)
    edit_world(cap, lambda w: Vector((w.x, -102.28 if w.y < -100 else -94.5, w.z)))
    leg = O(nm + " | legend")
    edit_world(leg, lambda w: Vector((w.x, -102.28 - PRINT_OFFSET, w.z)))
    parent_keep(leg, cap)
delete("POWER | dark button well")
delete("RESET | dark button well")

LED_C = (-92.25, 23.35)
v, f = box_geo(LED_C[0] - 2.45, LED_C[0] + 2.45, -98.2, -94.6, LED_C[1] - 2.45, LED_C[1] + 2.45)
c = cutter("_cut_led", v, f, M_REC)
apply_boolean(CP, c)
apply_boolean(LS, c)
drop(c)
led = O("Status LED")
edit_world(led, lambda w: Vector((LED_C[0] + (2.2 if w.x > LED_C[0] else -2.2),
                                  -96.95 if w.y < -98.3 else -95.3,
                                  LED_C[1] + (2.2 if w.z > LED_C[1] else -2.2))))
led.data.materials.clear()
led.data.materials.append(M_LED)
delete("Power indicator | square well")
log("POWER/RESET pockets 8 mm deep with 0.5 mm clearance; caps extended into them; LED lens 0.4 mm recessed in a 4.9 mm square hole")

# ---------------------------------------------------------------- 7. controller ports
def poly_from_collar(o):
    """Outer and inner 8-point outlines (x, z) of the draft collar's front ring, CCW."""
    mw = o.matrix_world
    pts = [(mw @ v.co) / MM for v in o.data.vertices]
    front = min(p.y for p in pts)
    ring = sorted({(round(p.x, 4), round(p.z, 4)) for p in pts if abs(p.y - front) < 0.05})

    def cross(o_, a_, b_):
        return (a_[0] - o_[0]) * (b_[1] - o_[1]) - (a_[1] - o_[1]) * (b_[0] - o_[0])

    lower, upper = [], []
    for p in ring:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 1e-9:
            lower.pop()
        lower.append(p)
    for p in reversed(ring):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 1e-9:
            upper.pop()
        upper.append(p)
    outer = lower[:-1] + upper[:-1]          # CCW convex hull
    inner = [p for p in ring if p not in outer]
    if len(outer) != 8 or len(inner) != 8:
        raise RuntimeError("collar split failed %d/%d" % (len(outer), len(inner)))
    cx = sum(p[0] for p in outer) / 8
    cz = sum(p[1] for p in outer) / 8
    inner.sort(key=lambda p: math.atan2(p[1] - cz, p[0] - cx))
    outer.sort(key=lambda p: math.atan2(p[1] - cz, p[0] - cx))
    return outer, inner, front, (cx, cz)


def inset_poly(pts, d):
    n = len(pts)
    lines = []
    for i in range(n):
        p, q = Vector(pts[i]), Vector(pts[(i + 1) % n])
        e = (q - p).normalized()
        nrm = Vector((-e.y, e.x))       # left normal = inward for CCW
        lines.append((p + nrm * d, e))
    out = []
    for i in range(n):
        (p1, d1), (p2, d2) = lines[i - 1], lines[i]
        den = d1.x * d2.y - d1.y * d2.x
        t = ((p2.x - p1.x) * d2.y - (p2.y - p1.y) * d2.x) / den
        out.append(tuple(p1 + d1 * t))
    return out


PORT_FLOOR, PORT_BACK, BLOCK_FACE = -89.4, -89.0, -95.6
HOLE_R, HOLE_DEPTH = 1.25, 3.6
ports = {}
for k in (1, 2):
    collar = O("Controller %d | keyed collar" % k)
    contacts = O("Controller %d | seven recessed contacts" % k)
    outer, inner, yf, (cx, cz) = poly_from_collar(collar)
    # Hole centres from the draft contact insert (4 left, 3 right, lower rows)
    holes = [(61.78, 17.49), (61.78, 21.73), (61.78, 25.97), (61.78, 30.21),
             (66.32, 17.49), (66.32, 21.73), (66.32, 25.97)]
    shift = 0.0 if k == 1 else 20.80
    holes = [(hx + shift, hz) for hx, hz in holes]
    n = len(outer)
    # cup: outer wall front->back cap, front rim, inner wall -> floor
    cv = ([(x, yf, z) for x, z in outer] + [(x, PORT_BACK, z) for x, z in outer] +
          [(x, yf, z) for x, z in inner] + [(x, PORT_FLOOR, z) for x, z in inner])
    cf = []
    for i in range(n):
        j = (i + 1) % n
        cf.append((i, j, n + j, n + i))                 # outer wall
        cf.append((2 * n + j, 2 * n + i, 3 * n + i, 3 * n + j))  # inner wall
        cf.append((i, 2 * n + i, 2 * n + j, j))         # front rim
    cf.append(tuple(n + i for i in range(n)))           # back cap
    cf.append(tuple(3 * n + i for i in range(n)))       # floor
    cup = new_obj("Controller port %d | socket" % k, cv, cf, M_SOCK, C_FRONT, ROOT, bevel=(0.2, 2))
    blk_poly = inset_poly(inner, 1.4)
    bv = [(x, BLOCK_FACE, z) for x, z in blk_poly] + [(x, PORT_FLOOR + 0.2, z) for x, z in blk_poly]
    bf = [tuple(range(n)), tuple(n + i for i in range(n))]
    for i in range(n):
        j = (i + 1) % n
        bf.append((i, j, n + j, n + i))
    blk = new_obj("Controller port %d | pin block" % k, bv, bf, M_SOCK, C_FRONT, ROOT)
    hv, hf = [], []
    for hx, hz in holes:
        v, f = cyl_geo("Y", hx, hz, HOLE_R, BLOCK_FACE - 1.0, BLOCK_FACE + HOLE_DEPTH, n=20, base=len(hv))
        hv += v
        hf += f
    c = cutter("_cut_pins%d" % k, hv, hf, M_REC)
    apply_boolean(blk, c)
    drop(c)
    add_finish_mods(blk, 0.15, 2)
    # Open the lower shell behind the socket so nothing crosses the cup; the
    # cut stays 0.3 mm inside the cup wall, so its walls are hidden.
    hole = inset_poly(outer, 0.3)
    hv2 = [(x, yf + 0.35, z) for x, z in hole] + [(x, PORT_BACK - 0.2, z) for x, z in hole]
    hf2 = [tuple(range(n)), tuple(n + i for i in range(n))]
    for i in range(n):
        j = (i + 1) % n
        hf2.append((i, j, n + j, n + i))
    c = cutter("_cut_port%d" % k, hv2, hf2, M_REC)
    apply_boolean(LS, c)
    drop(c)
    anchor = bpy.data.objects.new("Controller port %d" % k, None)
    coll(C_FRONT).objects.link(anchor)
    anchor.empty_display_type = "SINGLE_ARROW"
    anchor.empty_display_size = 0.012
    anchor.parent = ROOT
    anchor.matrix_world = Matrix.Translation(V3(cx, yf, cz)) @ Matrix.Rotation(math.radians(90), 4, "X")
    for part in (cup, blk, O("Controller port %d | numeral" % k)):
        parent_keep(part, anchor)
    num = O("Controller port %d | numeral" % k)
    edit_world(num, lambda w: Vector((w.x, -99.19 - PRINT_OFFSET, w.z)))
    ports[k] = dict(outer=outer, inner=inner, block=blk_poly, front=yf, c=(cx, cz), holes=holes)
    delete(collar.name)
    delete(contacts.name)
log("controller ports rebuilt as 9.9 mm deep keyed cups with 7-hole pin blocks set 3.75 mm back; anchors 'Controller port 1/2'")

# ---------------------------------------------------------------- 8. rear and side I/O
RP = O("Rear I/O | panel")
SP = O("Side A/V | panel")

# AC adapter: square dark opening with the barrel and pin inside
v, f = box_geo(95.2, 104.9, 86.0, 95.5, 22.4, 32.8)
c = cutter("_cut_ac", v, f, M_REC)
apply_boolean(RP, c)
apply_boolean(LS, c)
drop(c)
for nm in ("Rear I/O | AC adapter barrel", "Rear I/O | AC adapter pin"):
    edit_world(O(nm), lambda w: Vector((w.x, w.y - 8.9, w.z)))
delete("Rear power input | dark square surround")

# CH3/CH4 slide switch in a dark slot
v, f = box_geo(78.0, 86.4, 90.0, 95.5, 23.6, 30.0)
c = cutter("_cut_ch", v, f, M_REC)
apply_boolean(RP, c)
apply_boolean(LS, c)
drop(c)
for nm in ("Rear I/O | channel switch", "Rear I/O | channel switch rib 1",
           "Rear I/O | channel switch rib 2", "Rear I/O | channel switch rib 3"):
    edit_world(O(nm), lambda w: Vector((w.x, w.y - 2.4, w.z)))
delete("Rear CH 3 / CH 4 | recessed switch surround")

# RF out: white RCA insulator ring with a real bore
RF_C = (63.85, 27.35)
v, f = cyl_geo("Y", RF_C[0], RF_C[1], 1.5, 89.0, 97.0, n=24)
c = cutter("_cut_rf", v, f, M_REC)
apply_boolean(RP, c)
apply_boolean(LS, c)
drop(c)
rf = O("Rear I/O | RF jack")
rf.data.materials.clear()
rf.data.materials.append(M_RFW)
delete("Rear | RF socket shadow")

# Side A/V bores
for nm, yc in (("audio", 43.5), ("video", 62.7)):
    v, f = cyl_geo("X", yc, 26.3, 1.0, 112.0, 121.0, n=20)
    c = cutter("_cut_" + nm, v, f, M_REC)
    apply_boolean(SP, c)
    apply_boolean(LS, c)
    drop(c)
delete("AUDIO | socket shadow")
delete("VIDEO | socket shadow")
for nm in ("Side A/V | legend AUDIO", "Side A/V | legend VIDEO"):
    edit_world(O(nm), lambda w: Vector((119.40 + PRINT_OFFSET, w.y, w.z)))

# Rear legend strip and legends (photo: darker strip, "CH3-CH4" hyphenated)
STRIP_FACE = 94.70
box("Rear I/O | legend strip", 49.6, 108.4, 94.30, STRIP_FACE, 14.7, 19.4, M_STRIP, C_IO, ROOT, bevel=(0.15, 2))


def text_legend(name, body, cx, cz, height, plane_y):
    cu = bpy.data.curves.new("_t", "FONT")
    cu.body = body
    cu.size = 1.0
    cu.align_x = "CENTER"
    t = bpy.data.objects.new("_t", cu)
    scene.collection.objects.link(t)
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    me = bpy.data.meshes.new_from_object(t.evaluated_get(dg))
    bpy.data.objects.remove(t)
    bpy.data.curves.remove(cu)
    us = [v.co.x for v in me.vertices]
    vs = [v.co.y for v in me.vertices]
    u0, u1, v0, v1 = min(us), max(us), min(vs), max(vs)
    s = height / (v1 - v0)
    for v in me.vertices:
        u = (v.co.x - (u0 + u1) / 2) * s
        w = (v.co.y - (v0 + v1) / 2) * s
        # Rear face: viewer at +Y looking -Y, so reading direction is -X.
        v.co = Vector((cx - u, plane_y, cz + w)) * MM
    me.update()
    o = bpy.data.objects.new(name, me)
    me.name = name
    coll(C_IO).objects.link(o)
    me.materials.append(M_INK)
    o.parent = ROOT
    o.matrix_parent_inverse = ROOT.matrix_world.inverted()
    if me.polygons and me.polygons[0].normal.y < 0:
        me.flip_normals()
    return o, (u1 - u0) * s


for old in ("Rear legend | AC ADAPTER", "Rear legend | CH3  CH4", "Rear legend | RF SWITCH"):
    delete(old)
for nm, body, cx in (("AC ADAPTER", "AC ADAPTER", 100.05), ("CH3-CH4", "CH3-CH4", 81.95),
                     ("RF SWITCH", "RF SWITCH", 63.85)):
    o, wdt = text_legend("Rear I/O | legend " + nm, body, cx, 17.05, 1.7, STRIP_FACE + PRINT_OFFSET)
    log("rear legend %s width %.1f mm" % (nm, wdt))

# Other print offsets
lab = O("Underside | rating label")
labz = min((lab.matrix_world @ v.co).z for v in lab.data.vertices) / MM
edit_world(O("Underside | rating label print"), lambda w: Vector((w.x, w.y, labz - PRINT_OFFSET)))

# Small pre-existing near-coplanar pairs found by the scan (hidden or tiny).
# (The draft bay returns are replaced in section 4b.)
edit_world(O("Underside | accessory cover grip"), lambda w: Vector((w.x, w.y, 1.45 if w.z < 1.7 else w.z)))
# Degenerate triangles left by the SVG import in the door prints
for nm in ("Cartridge flap | print Nintendo", "Cartridge flap | print Entertainment System"):
    me_ = O(nm).data
    bm = bmesh.new()
    bm.from_mesh(me_)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-7, edges=bm.edges)
    slivers = [f for f in bm.faces if f.calc_area() < 1e-12]
    bmesh.ops.delete(bm, geom=slivers, context="FACES_ONLY")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(me_)
    bm.free()
    me_.update()

# Drop empty material slots left by the draft
for o in bpy.data.objects:
    if o.type != "MESH":
        continue
    for i in reversed(range(len(o.data.materials))):
        if o.data.materials[i] is None and not any(p.material_index == i for p in o.data.polygons):
            o.data.materials.pop(index=i)

# ---------------------------------------------------------------- 9. wiring metadata
TAGS = {
    "NES-001": "root",
    "Power button": "power_button",
    "Reset button": "reset_button",
    "Status LED": "status_led",
    "Cartridge flap": "cartridge_flap",
    "Cartridge flap pivot": "cartridge_flap_pivot",
    "Controller port 1": "controller_port_1",
    "Controller port 2": "controller_port_2",
    "Grille": "grille",
    "Cartridge bay | floor tray": "cartridge_tray",
    "Cartridge bay | connector slot": "cartridge_connector",
}
for nm, tag in TAGS.items():
    O(nm)["computeum_part"] = tag
for nm in ("Power button", "Reset button"):
    O(nm)["computeum_press_axis"] = "+Y (world)"
    O(nm)["computeum_press_travel_mm_estimate"] = 2.0
PIVOT["computeum_hinge_axis"] = "local X"
PIVOT["computeum_open_deg_inspection"] = -65.0
PIVOT["computeum_note"] = "Inspection range only; hinge stop not measured. Axis through the pins at the top leg's rear edge."
O("Cartridge bay | floor tray")["computeum_note"] = (
    "Tray top Z %.1f mm; a 120 x 133 x 17 mm cartridge lies on it, rear edge into the connector slot (face Y %.1f)."
    % (TRAY_TOP, CONN_Y0))
O("Status LED")["computeum_note"] = "Material 'LED | status red': Emission Strength 0 off, ~4 on."
for k in (1, 2):
    O("Controller port %d" % k)["computeum_note"] = "Empty at socket mouth centre; local Z points out of the console (-Y)."

# ---------------------------------------------------------------- 10. checks
dg = bpy.context.evaluated_depsgraph_get()
dg.update()
FAIL = []


def probe(label, objs, origin, direction, expect):
    """expect(hit_world_mm or None) -> bool"""
    o = Vector(origin) * MM
    d = Vector(direction).normalized()
    best = None
    for nm in objs:
        t = bvh_of(O(nm), dg)
        if t is None:
            continue
        hit = t.ray_cast(o, d, 1.0)
        if hit[0] is not None and (best is None or hit[3] < best[3]):
            best = hit
    loc = (best[0] / MM) if best else None
    ok = expect(loc)
    log("probe %-28s hit %s %s" % (label, tuple(round(c, 2) for c in loc) if loc else None, "OK" if ok else "FAIL"))
    if not ok:
        FAIL.append(label)


FRONT_SET = ["Lower shell", "Control panel"]
for nm, (x0, x1, z0, z1) in buttons.items():
    probe(nm + " pocket", FRONT_SET, ((x0 + x1) / 2, -110, (z0 + z1) / 2), (0, 1, 0),
          lambda h: h is not None and h.y > -91.0)
    probe(nm + " clearance gap", FRONT_SET + [nm], (x0 - 0.25, -110, (z0 + z1) / 2), (0, 1, 0),
          lambda h: h is not None and h.y > -91.0)
probe("LED hole", FRONT_SET, (LED_C[0], -110, LED_C[1]), (0, 1, 0), lambda h: h is not None and h.y > -95.0)
probe("LED lens recessed", FRONT_SET + ["Status LED"], (LED_C[0], -110, LED_C[1]), (0, 1, 0),
      lambda h: h is not None and h.y > -97.30)
REAR_SET = ["Lower shell", "Rear I/O | panel", "Rear I/O | legend strip"]
probe("AC adapter opening", REAR_SET, (97.0, 110, 27.6), (0, -1, 0), lambda h: h is not None and h.y < 87.0)
probe("CH switch slot", REAR_SET, (85.8, 110, 26.8), (0, -1, 0), lambda h: h is not None and h.y < 91.0)
probe("RF bore", REAR_SET, (RF_C[0], 110, RF_C[1]), (0, -1, 0), lambda h: h is not None and h.y < 90.0)
SIDE_SET = ["Lower shell", "Side A/V | panel"]
probe("audio bore", SIDE_SET, (135, 43.5, 26.3), (-1, 0, 0), lambda h: h is not None and h.x < 113.5)
probe("video bore", SIDE_SET, (135, 62.7, 26.3), (-1, 0, 0), lambda h: h is not None and h.x < 113.5)
for k, p in ports.items():
    objs = ["Controller port %d | socket" % k, "Controller port %d | pin block" % k,
            "Charcoal band | controller panel", "Lower shell"]
    xs = [q[0] for q in p["inner"]]
    gx = min(xs) + 0.7
    probe("port %d gap round pin block" % k, objs, (gx, -110, p["c"][1]), (0, 1, 0),
          lambda h: h is not None and abs(h.y - PORT_FLOOR) < 0.3)
    hx, hz = p["holes"][1]
    probe("port %d pin hole" % k, objs, (hx, -110, hz), (0, 1, 0),
          lambda h: h is not None and h.y > BLOCK_FACE + HOLE_DEPTH - 0.4)

# Cartridge bay: open cavity, real depth, shell not broken through.
FIXED_NAMES = [o.name for o in bpy.data.objects if o.type == "MESH" and o.parent != PIVOT and o.visible_get()]
BACK_SET = ("Cartridge bay | back wall", "Cartridge bay | connector slot")
for x in (BAY_XL + 3.0, BAY_C, BAY_XR - 3.0):
    # Looking down through the open flap area (flap excluded): lands on the tray.
    probe("bay floor below sill x%.0f" % x, FIXED_NAMES, (x, -78.0, 150.0), (0, 0, -1),
          lambda h: h is not None and abs(h.z - TRAY_TOP) < 0.3)
    for z in (TRAY_TOP + 0.7, 66.0, BAY_ROOF - 1.0):
        # From just behind the front wall straight back: nothing until the connector / back wall.
        probe("bay depth x%.0f z%.0f" % (x, z), FIXED_NAMES, (x, BAY_FRONT + 0.6, z), (0, 1, 0),
              lambda h: h is not None and CONN_Y0 - 0.1 < h.y < BAY_BACK + 0.1)
    for y in (-40.0, 0.0, 30.0):
        probe("bay clear height x%.0f y%.0f" % (x, y), FIXED_NAMES, (x, y, TRAY_TOP + 0.3), (0, 0, 1),
              lambda h: h is not None and abs(h.z - BAY_ROOF) < 0.3)
probe("connector slot open", FIXED_NAMES, (BAY_C, 0.0, (SLOT_Z0 + SLOT_Z1) / 2), (0, 1, 0),
      lambda h: h is not None and abs(h.y - (CONN_Y0 + SLOT_DEPTH)) < 0.3)
# Outside-in on the upper shell alone over the cavity footprint.
for x in (BAY_XL, BAY_C, BAY_XR):
    for y in (-55.0, 0.0, BAY_BACK):
        probe("shell top intact x%.0f y%.0f" % (x, y), ["Upper shell"], (x, y, 150.0), (0, 0, -1),
              lambda h: h is not None and h.z > 88.9)
        probe("lower shell bottom intact x%.0f y%.0f" % (x, y), ["Lower shell"], (x, y, -50.0), (0, 0, 1),
              lambda h: h is not None and h.z < 6.0)
for y in (-55.0, 0.0, BAY_BACK):
    for z in (49.5, 66.0, BAY_ROOF + 0.5):
        probe("shell +X side intact y%.0f z%.0f" % (y, z), ["Upper shell"], (200.0, y, z), (-1, 0, 0),
              lambda h: h is not None and abs(h.x - 53.70) < 0.05)
probe("shell front intact under sill", ["Upper shell"], (BAY_C, -200.0, 51.0), (0, 1, 0),
      lambda h: h is not None and h.y < -98.9)
for x in (BAY_XL, BAY_C, BAY_XR):
    probe("lower shell front intact x%.0f" % x, ["Lower shell"], (x, -200.0, 46.0), (0, 1, 0),
          lambda h: h is not None and h.y < -98.9)
    probe("seam land front intact x%.0f" % x, ["Shell seam | dark land"], (x, -200.0, 46.9), (0, 1, 0),
          lambda h: h is not None and h.y < -98.4)
for nm in ("Upper shell", "Charcoal band", "Lower shell", "Shell seam | dark land"):
    if nonmanifold_count(O(nm)):
        FAIL.append(nm + " nonmanifold")
        log("%s nonmanifold edges: %d FAIL" % (nm, nonmanifold_count(O(nm))))

# Bevel bulge: an evaluated (bevelled) mesh must not grow past its base mesh.
for o in bpy.data.objects:
    if o.type != "MESH" or not any(m.type == "BEVEL" for m in o.modifiers):
        continue
    bv = [o.matrix_world @ v.co for v in o.data.vertices]
    ev_v, _ = eval_world_mesh(o, dg)
    grow = max(max(min(a[i] for a in bv) - min(a[i] for a in ev_v),
                   max(a[i] for a in ev_v) - max(a[i] for a in bv)) for i in range(3)) / MM
    if grow > 0.02:
        log("BEVEL BULGE %s: evaluated mesh %.3f mm outside its base bounds" % (o.name, grow))
        FAIL.append("bevel bulge " + o.name)

# Bevel width far from the cuts: top-face inset from the outer edge, evaluated.
def top_inset(nm, axis, edge, sign, ywin):
    v, _ = eval_world_mesh(O(nm), dg)
    zt = max(a.z for a in v)
    pts = [a / MM for a in v if a.z > zt - 1e-6 and ywin[0] < a.y / MM < ywin[1]]
    return (min(p[axis] for p in pts) - edge) if sign > 0 else (edge - max(p[axis] for p in pts))


for nm, axis, edge, sign, ywin, want in (
        ("Upper shell", 0, -127.15, 1, (-1e9, 1e9), 1.30),
        # 0.5 mm nominal, but the 0.46 mm trim grooves clamp it to ~0.22 (draft-era, unchanged)
        ("Charcoal band", 0, 53.92, 1, (-1e9, 1e9), 0.22),
        ("Lower shell", 1, 100.80, -1, (-1e9, 1e9), 0.52),
        ("Shell seam | dark land", 1, 100.25, -1, (-1e9, 1e9), 0.25)):
    got = top_inset(nm, axis, edge, sign, ywin)
    ok = abs(got - want) < 0.08 * want + 0.02
    log("edge bevel %-24s %.2f mm (nominal %.2f) %s" % (nm, got, want, "OK" if ok else "FAIL"))
    if not ok:
        FAIL.append("edge bevel " + nm)

# Flap sweep 0 .. -65 deg against every fixed part (evaluated geometry)
flap_parts = [o for o in bpy.data.objects if o.type == "MESH" and o.parent == PIVOT]
fixed = [o for o in bpy.data.objects if o.type == "MESH" and o.parent != PIVOT and o.visible_get()]
fixed_bvh = []
for o in fixed:
    v, p = eval_world_mesh(o, dg)
    if p:
        mn = Vector((min(a.x for a in v), min(a.y for a in v), min(a.z for a in v)))
        mx = Vector((max(a.x for a in v), max(a.y for a in v), max(a.z for a in v)))
        fixed_bvh.append((o.name, BVHTree.FromPolygons(v, p), mn, mx))


def box_bvh(x0, x1, y0, y1, z0, z1):
    v, f = box_geo(x0, x1, y0, y1, z0, z1)
    return BVHTree.FromPolygons([Vector(p) * MM for p in v], f)


# Fit: a 120 x 133 x 17 mm cartridge lying on the tray, rear edge 4.4 mm into
# the slot height band is skipped (the slot is 2.2 mm), so test the part of the
# cartridge in front of the connector face, plus the brief's 122 x 20 mm minimum.
flap_bvh0 = [BVHTree.FromPolygons(*eval_world_mesh(o, dg)) for o in
             (o for o in bpy.data.objects if o.type == "MESH" and o.parent == PIVOT)]
for label, (hw, h) in (("cartridge 120 x 17", (60.0, 17.0)), ("min clear 122 x 20", (61.0, 20.0))):
    tb = box_bvh(BAY_C - hw, BAY_C + hw, BAY_FRONT + 1.0, CONN_Y0 - 0.2, TRAY_TOP + 0.15, TRAY_TOP + 0.15 + h)
    clash = [n for n, b, _, _ in fixed_bvh if tb.overlap(b)] + ["flap"] * any(tb.overlap(b) for b in flap_bvh0)
    log("bay fit %s x %.1f long on tray: %s" % (label, CONN_Y0 - 0.2 - BAY_FRONT - 1.0,
                                                 "clear OK" if not clash else "CLASH " + ", ".join(clash)))
    if clash:
        FAIL.append("bay fit " + label)

hits = {}
for deg in range(0, -66, -1):
    PIVOT.rotation_euler.x = math.radians(deg)
    dg.update()
    for fo in flap_parts:
        v, p = eval_world_mesh(fo, dg)
        if not p:
            continue
        mn = Vector((min(a.x for a in v), min(a.y for a in v), min(a.z for a in v)))
        mx = Vector((max(a.x for a in v), max(a.y for a in v), max(a.z for a in v)))
        t = BVHTree.FromPolygons(v, p)
        for name, tb, bmn, bmx in fixed_bvh:
            if any(mx[i] < bmn[i] or mn[i] > bmx[i] for i in range(3)):
                continue
            if t.overlap(tb):
                hits.setdefault((fo.name, name), []).append(deg)
PIVOT.rotation_euler.x = 0.0
dg.update()
if hits:
    for (a, b2), degs in hits.items():
        log("FLAP CLASH %s x %s at %d..%d deg (%d poses)" % (a, b2, max(degs), min(degs), len(degs)))
        FAIL.append("flap clash " + a + " / " + b2)
else:
    log("flap sweep: no evaluated intersections at 66 poses, 0 to -65 deg")

# Near-coplanar same-facing overlaps (z-fighting candidates) between objects
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
data = {}
for o in meshes:
    v, p = eval_world_mesh(o, dg)
    if not p:
        continue
    t = BVHTree.FromPolygons(v, p)
    mn = Vector((min(a.x for a in v), min(a.y for a in v), min(a.z for a in v)))
    mx = Vector((max(a.x for a in v), max(a.y for a in v), max(a.z for a in v)))
    faces = []
    for poly in p:
        pts = [v[i] for i in poly]
        if len(pts) < 3:
            continue
        nrm = (pts[1] - pts[0]).cross(pts[2] - pts[0])
        if nrm.length < 1e-12:
            continue
        cen = sum(pts, Vector()) / len(pts)
        faces.append((cen, nrm.normalized()))
    data[o.name] = (t, mn, mx, faces)
TOL = 0.1 * MM
copl = {}
names = list(data)
for a in names:
    ta, amn, amx, fa = data[a]
    for b2 in names:
        if a == b2:
            continue
        tb, bmn, bmx, _ = data[b2]
        if any(amx[i] + TOL < bmn[i] or amn[i] - TOL > bmx[i] for i in range(3)):
            continue
        cnt = 0
        for cen, nrm in fa:
            r = tb.find_nearest(cen, TOL)
            if r[0] is None:
                continue
            if r[1].dot(nrm) > 0.999 and abs((cen - r[0]).dot(nrm)) < TOL:
                cnt += 1
        if cnt:
            key = tuple(sorted((a, b2)))
            copl[key] = copl.get(key, 0) + cnt
if copl:
    for (a, b2), cnt in sorted(copl.items()):
        log("COPLANAR <0.1 mm: %s | %s (%d face hits)" % (a, b2, cnt))
else:
    log("coplanar scan: no same-facing face pairs closer than 0.1 mm")

# Envelope
allv = []
for o in meshes:
    v, _ = eval_world_mesh(o, dg)
    allv += v
mn = [min(a[i] for a in allv) / MM for i in range(3)]
mx = [max(a[i] for a in allv) / MM for i in range(3)]
log("envelope mm: X %.2f..%.2f  Y %.2f..%.2f  Z %.2f..%.2f  -> %.1f x %.1f x %.1f" % (
    mn[0], mx[0], mn[1], mx[1], mn[2], mx[2], mx[0] - mn[0], mx[1] - mn[1], mx[2] - mn[2]))
if not (abs(mn[0] + 128) < 0.1 and abs(mx[0] - 128) < 0.1 and mn[1] > -102.45 and mx[1] < 100.85
        and abs(mn[2]) < 0.01 and mx[2] < 89.05):
    FAIL.append("envelope")

# Topology report (base meshes)
for o in sorted(meshes, key=lambda o: o.name):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    nm_e = sum(1 for e in bm.edges if not e.is_manifold)
    bnd = sum(1 for e in bm.edges if e.is_boundary)
    zero = sum(1 for f in bm.faces if f.calc_area() < 1e-12)
    loose = sum(1 for v in bm.verts if not v.link_edges)
    ext = [max(v.co[i] for v in o.data.vertices) - min(v.co[i] for v in o.data.vertices) for i in range(3)]
    bm.free()
    if nm_e or zero or loose:
        flat = min(ext) < 0.01 * MM   # print decals are open by design
        log("topology %-48s nonmanifold %4d (boundary %4d) zero-area %d loose %d%s" % (
            o.name, nm_e, bnd, zero, loose, " (flat decal)" if flat else " FAIL"))
        if not flat or zero or loose:
            FAIL.append("topology " + o.name)

log("checks failed:", FAIL if FAIL else "none")
ROOT["finish_checks_failed"] = ", ".join(FAIL) if FAIL else "none"

# ---------------------------------------------------------------- save
bpy.context.preferences.filepaths.save_version = 0   # no .blend1 next to the asset
bpy.ops.wm.save_as_mainfile(filepath=OUT, check_existing=False, compress=True)
log("saved", OUT)
