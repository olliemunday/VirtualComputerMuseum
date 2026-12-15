"""ENIAC standard panel run, FINAL build (Moore School 1944-46 layout, PX-3-202).

Run in a BACKGROUND Blender on the dedicated file model/eniac.blend:
    blender -b model/eniac.blend --python model/scripts/eniac_build.py
or through the Blender MCP `execute_blender_code_for_cli` with
    exec(open('<this file>').read())
It wipes the file (factory empty), regenerates the textures in model/textures/,
rebuilds the library + layout, saves model/eniac.blend, exports model/eniac.glb
and prints stats. Renders: run eniac_render.render_all() on the saved file.
Env: ENIAC_EXPORT=0 skips the GLB; ENIAC_CHECK=1 runs the coplanar scan (ENIAC_CHECK=new: cabling groups only).

Refuses to run in an interactive session on any other file.
Units: authored in inches, stored in metres. Z up, floor z=0, origin = centre of
the U floor-plan bounding box.
"""
import bpy, math, os, sys, json
from collections import Counter
from mathutils import Matrix, Euler

MODEL = "/Volumes/Extreme Pro/Projects/Virtual iMac/models/computers/eniac/model"
SCRIPTS = os.path.join(MODEL, "scripts")
BLEND = os.path.join(MODEL, "eniac.blend")
GLB = os.path.join(MODEL, "eniac.glb")
TEX = os.path.join(MODEL, "textures")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)
for m in ("eniac_lib", "eniac_parts", "eniac_fronts", "eniac_cables", "eniac_textures", "eniac_check",
          "eniac_render"):
    sys.modules.pop(m, None)
import eniac_lib as L
import eniac_parts as P
import eniac_fronts as FR
import eniac_cables as CB
import eniac_textures as T
import eniac_check as CK
import eniac_render as R

IN = L.IN
if not bpy.app.background and os.path.abspath(bpy.data.filepath or "") != BLEND:
    raise RuntimeError("eniac_build.py: run in background Blender or with eniac.blend open; "
                       "refusing to wipe %r" % bpy.data.filepath)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0       # no .blend1 side copies
scene = bpy.context.scene
scene.name = "ENIAC"
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1.0

# ---------------------------------------------------------------- layout (PX-3-202)
def acc(n): return ("Acc", n)
BOTTOM = [acc(n) for n in range(9, 2, -1)] + [("Div", None), acc(2), acc(1),
          ("FT", (1, 2)), ("FT", (1, 1)), ("MP", 2), ("MP", 1), ("Cyc", None), ("Init", None)]
LEFT = [acc(14), acc(13), acc(12), acc(11), ("Mult", 3), ("Mult", 2), ("Mult", 1), acc(10)]  # top to bottom
TOP = [acc(15), acc(16), ("FT", (2, 1)), ("FT", (2, 2)), acc(17), acc(18), ("FT", (3, 1)), ("FT", (3, 2)),
       acc(19), acc(20), ("CT", 1), ("CT", 2), ("CT", 3), ("Prt", 1), ("Prt", 2), ("Prt", 3)]
cnt = Counter(t for t, _ in BOTTOM + LEFT + TOP)
assert len(BOTTOM) == 16 and len(LEFT) == 8 and len(TOP) == 16
assert cnt == Counter({"Acc": 20, "FT": 6, "Mult": 3, "CT": 3, "Prt": 3, "MP": 2, "Div": 1, "Cyc": 1, "Init": 1}), cnt
assert sorted(n for t, n in BOTTOM + LEFT + TOP if t == "Acc") == list(range(1, 21))


def type_key(t, n):
    if t == "Mult": return "Mult3" if n == 3 else "Mult"
    if t == "FT": return "FT%d" % n[1]
    if t in ("CT", "Prt"): return "%s%d" % (t, n)
    return t


def label(t, n):
    if t == "Acc":  return "ENIAC_Acc_%02d" % n, ["ACCUMULATOR NO. %d" % n]
    if t == "FT":   return "ENIAC_FT%d_P%d" % n, ["FUNCTION TABLE NO. %d" % n[0], "PANEL %d" % n[1]]
    if t == "Mult": return "ENIAC_Mult_P%d" % n, ["HIGH SPEED MULTIPLIER", "PANEL %d" % n]
    if t == "CT":   return "ENIAC_CT_P%d" % n, ["CONSTANT TRANSMITTER", "PANEL %d" % n]
    if t == "Prt":  return "ENIAC_Prt_P%d" % n, ["PRINTER", "PANEL %d" % n]
    if t == "MP":   return "ENIAC_MP_P%d" % n, ["MASTER PROGRAMMER", "PANEL %d" % n]
    if t == "Div":  return "ENIAC_DivSqrt", ["DIVIDER AND SQUARE ROOTER"]
    if t == "Cyc":  return "ENIAC_Cycling", ["CYCLING UNIT"]
    if t == "Init": return "ENIAC_Initiating", ["INITIATING UNIT"]


ALL = BOTTOM + LEFT + TOP
PLATES = [(label(t, n)[0], label(t, n)[1]) for t, n in ALL]

# ---------------------------------------------------------------- textures
crackle = T.crackle_set(TEX)
tiles, draw = T.atlas_layout(PLATES)
atlas = T.render_atlas(draw, os.path.join(TEX, "eniac_labels_atlas.png"))


# ---------------------------------------------------------------- materials
def principled(name, rgb, rough, metal=0.0, emit=None, emit_strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = emit_strength
    m.diffuse_color = (*rgb, 1)
    return m, b


def tex_node(m, img, x, y, noncolor=False):
    n = m.node_tree.nodes.new("ShaderNodeTexImage")
    n.image = img
    n.location = (x, y)
    if noncolor:
        img.colorspace_settings.name = 'Non-Color'
    return n


def crackle_mat():
    m, b = principled("ENIAC_WrinkledBlack", (0.03, 0.03, 0.03), 0.7)
    nt = m.node_tree
    a = tex_node(m, crackle["albedo"], -700, 300)
    r = tex_node(m, crackle["rough"], -700, 0, True)
    n = tex_node(m, crackle["normal"], -700, -300, True)
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.location = (-350, -300)
    nm.inputs["Strength"].default_value = 0.6
    nt.links.new(a.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(r.outputs["Color"], b.inputs["Roughness"])
    nt.links.new(n.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    m.diffuse_color = (0.07, 0.07, 0.07, 1)
    return m


def labels_mat():
    m, b = principled("ENIAC_Labels", (1, 1, 1), 0.62, 0.0)
    a = tex_node(m, atlas, -500, 200)
    m.node_tree.links.new(a.outputs["Color"], b.inputs["Base Color"])
    return m


MAT = {
    "crackle": crackle_mat(),
    "labels": labels_mat(),
    "knob": principled("ENIAC_Bakelite", (0.012, 0.011, 0.010), 0.22)[0],
    "nickel": principled("ENIAC_Nickel", (0.78, 0.76, 0.72), 0.28, 1.0)[0],
    "neon": principled("ENIAC_Neon", (0.9, 0.42, 0.18), 0.4, 0.0, (1.0, 0.33, 0.06), 2.5)[0],
    "chassis": principled("ENIAC_ChassisDark", (0.035, 0.035, 0.035), 0.65, 0.2)[0],
    "rubber": principled("ENIAC_CableRubber", (0.016, 0.015, 0.014), 0.5)[0],
    "pale": principled("ENIAC_CablePale", (0.30, 0.29, 0.265), 0.85)[0],
}

# ---------------------------------------------------------------- collections
root = bpy.data.collections.new("ENIAC")
scene.collection.children.link(root)
lib = bpy.data.collections.new("_ENIAC_Library")
scene.collection.children.link(lib)


def new_coll(name, parent):
    c = bpy.data.collections.new(name)
    parent.children.link(c)
    return c


common = new_coll("ENIAC_Lib_Common", lib)
mb = L.MB()
P.build_common(mb)
mb.emit("ENIAC_Lib_Common", common, MAT)

rack_lib = new_coll("ENIAC_Lib_RackUnit", lib)
mb = L.MB()
P.build_rack_unit(mb)
mb.emit("ENIAC_Lib_RackUnit", rack_lib, MAT)

tray_end = {}
for side in ("R", "L"):
    c = new_coll("ENIAC_Lib_TrayEnd_" + side, lib)
    mb = L.MB(mirror=(side == "L"))
    P.build_tray_end(mb)
    mb.emit("ENIAC_Lib_TrayEnd_" + side, c, MAT)
    tray_end[side] = c

type_coll = {}
for key in FR.TYPES:
    name = FR.TYPES[key][0]
    c = new_coll("ENIAC_Lib_" + name, lib)
    c.children.link(common)
    mb = L.MB(mirror=True)
    FR.build_type(key, mb, tiles)
    mb.emit("ENIAC_Lib_%s_Front" % name, c, MAT)
    type_coll[key] = c

# cabling libraries (eniac_cables; CABLES.md)
shelf_lib = new_coll("ENIAC_Lib_Trough_DigitShelf", lib)
mb = L.MB()
CB.build_shelf(mb)
mb.emit("ENIAC_Lib_Trough_DigitShelf", shelf_lib, MAT)
shelf_cable_lib = {}
for v in CB.SHELF_VARIANTS:
    c = new_coll("ENIAC_Lib_Cable_Shelf_%d" % v, lib)
    mb = L.MB()
    CB.build_shelf_cables(mb, v)
    mb.emit("ENIAC_Lib_Cable_Shelf_%d" % v, c, MAT)
    shelf_cable_lib[v] = c
hang_lib = {}
for hk, counts in CB.HANG_VARIANTS.items():
    for v in range(len(counts)):
        c = new_coll("ENIAC_Lib_Cable_Hang_%s_%d" % (hk, v), lib)
        mb = L.MB()
        CB.build_hang_set(mb, hk, v)
        mb.emit("ENIAC_Lib_Cable_Hang_%s_%d" % (hk, v), c, MAT)
        hang_lib[(hk, v)] = c

# ---------------------------------------------------------------- place cells
PITCH, DEPTH = P.PITCH, P.DEPTH
OVER_X = 34 * 12 + 3.3125          # PX-3-202 overall 34'-3 5/16"
OVER_Y = 22 * 12 + 1.375           # 22'-1 3/8"
LEG_FRONT_X = -(OVER_X - 4 * 4 * PITCH - DEPTH)
LEG_LEN = 8 * PITCH
OX = (LEG_FRONT_X - DEPTH + 16 * PITCH) / 2
OY = OVER_Y / 2


def mtx(x, y, rot):
    return Matrix.Translation(((x - OX) * IN, (y - OY) * IN, 0)) @ Matrix.Rotation(rot, 4, 'Z')


def plate_object(name, lines, pz, coll):
    two = len(lines) > 1
    h = P.PLATE_H2 if two else P.PLATE_H1
    pm = L.MB()
    pm.box("labels", -P.PLATE_W / 2, P.PLATE_W / 2, P.COVER_Y + 0.18, P.COVER_Y + 0.26,
           pz - h / 2, pz + h / 2, tile=tiles[name])
    return pm.emit(name + "_NamePlate", coll, MAT)[0]


def end_piece(side, rack, coll, run):
    e = bpy.data.objects.new("ENIAC_%s_TrayEnd_%s" % (run, side), None)
    e.instance_type = 'COLLECTION'
    e.instance_collection = tray_end[side]
    e.empty_display_size = 0.1
    coll.objects.link(e)
    e.parent = rack
    e.matrix_parent_inverse = Matrix.Identity(4)


RACKS, CELLS = {}, {}          # name -> rack / cell empty


def place_run(run_name, cells, pos_fn, rot, flip_ends=False, ends=("L", "R")):
    coll = new_coll("ENIAC_Run_" + run_name, root)
    racks = []
    for u in range(len(cells) // 4):
        ux, uy = pos_fn(u * 4 + 1.5)
        rack = bpy.data.objects.new("ENIAC_RackUnit_%s%d" % (run_name[0], u + 1), None)
        rack.empty_display_size = 0.3
        rack.instance_type = 'COLLECTION'
        rack.instance_collection = rack_lib
        rack.matrix_world = mtx(ux, uy, rot)
        coll.objects.link(rack)
        racks.append(rack)
        RACKS[rack.name] = rack
        rinv = rack.matrix_world.inverted()
        for i in range(4):
            t, n = cells[u * 4 + i]
            name, lines = label(t, n)
            key = type_key(t, n)
            x, y = pos_fn(u * 4 + i)
            cell = bpy.data.objects.new(name, None)
            cell.instance_type = 'COLLECTION'
            cell.instance_collection = type_coll[key]
            cell.empty_display_size = 0.2
            coll.objects.link(cell)
            cell.parent = rack
            cell.matrix_parent_inverse = Matrix.Identity(4)
            cell.matrix_basis = rinv @ mtx(x, y, rot)
            cell["eniac_type"] = FR.TYPES[key][0]
            cell["eniac_plate"] = " / ".join(lines)
            cell["eniac_key"] = key
            pl = plate_object(name, lines, FR.TYPES[key][3], coll)
            pl.parent = cell
            pl.matrix_parent_inverse = Matrix.Identity(4)
            CELLS[name] = cell
    # rack-unit local +X follows the run direction; open run ends get tray end panels
    # (PX-3-269); ends at the inside corners of the U get corner troughs instead
    a, b = (racks[-1], racks[0]) if flip_ends else (racks[0], racks[-1])
    if "L" in ends:
        end_piece("L", a, coll, run_name)
    if "R" in ends:
        end_piece("R", b, coll, run_name)
    return coll


run_coll = {}
run_coll["Bottom"] = place_run("Bottom", BOTTOM, lambda i: (PITCH / 2 + PITCH * i, DEPTH), 0.0, ends=("R",))
run_coll["Top"] = place_run("Top", TOP, lambda i: (PITCH / 2 + PITCH * i, OVER_Y - DEPTH), math.pi,
                            flip_ends=True, ends=("L",))
leg_top = OY + LEG_LEN / 2
run_coll["Left"] = place_run("Left", LEFT, lambda i: (LEG_FRONT_X, leg_top - PITCH / 2 - PITCH * i), -math.pi / 2,
                             ends=())


# ---------------------------------------------------------------- cabling and troughs (CABLES.md)
def child_instance(name, parent, coll, inst, illustrative):
    e = bpy.data.objects.new(name, None)
    e.instance_type = 'COLLECTION'
    e.instance_collection = inst
    e.empty_display_size = 0.1
    coll.objects.link(e)
    e.parent = parent
    e.matrix_parent_inverse = Matrix.Identity(4)
    e["eniac_illustrative"] = 1 if illustrative else 0
    return e


def run_of(obj):
    return [c for c in run_coll.values() if obj.name in c.objects][0]


# digit-tray shelf: Moore XI.2.1, function table 1 panel 1 round the U to constant transmitter
# panel 2 = racks B1-B3, L1-L2, T1-T3 exactly
SHELF_RACKS = ["ENIAC_RackUnit_B1", "ENIAC_RackUnit_B2", "ENIAC_RackUnit_B3", "ENIAC_RackUnit_L1",
               "ENIAC_RackUnit_L2", "ENIAC_RackUnit_T1", "ENIAC_RackUnit_T2", "ENIAC_RackUnit_T3"]
SHELF_CABLE_VARIANT = {"ENIAC_RackUnit_B1": 0, "ENIAC_RackUnit_B2": 1, "ENIAC_RackUnit_B3": 2,
                       "ENIAC_RackUnit_L1": 2, "ENIAC_RackUnit_L2": 0, "ENIAC_RackUnit_T1": 1,
                       "ENIAC_RackUnit_T3": 0}
NEW = {"shelf": {}, "shelf_cable": {}, "hang": {}}
for rn in SHELF_RACKS:
    rk = RACKS[rn]
    NEW["shelf"][rn] = child_instance("ENIAC_Trough_DigitShelf_" + rn[-2:], rk, run_of(rk), shelf_lib, False)
    if rn in SHELF_CABLE_VARIANT:
        NEW["shelf_cable"][rn] = child_instance("ENIAC_Cable_Shelf_" + rn[-2:], rk, run_of(rk),
                                                shelf_cable_lib[SHELF_CABLE_VARIANT[rn]], True)

# hanging program cables: a deterministic selection of cells (tour cells always get a set)
import random as _random
_rng = _random.Random(CB.SEED)
FORCE_HANG = {"ENIAC_Acc_05", "ENIAC_Mult_P2", "ENIAC_FT1_P1", "ENIAC_Initiating", "ENIAC_DivSqrt"}
for t, n in ALL:
    name = label(t, n)[0]
    hk = CB.UPPER_KEY.get(type_key(t, n))
    roll = _rng.random()
    vi = _rng.randrange(len(CB.HANG_VARIANTS[hk])) if hk else 0
    if hk and (name in FORCE_HANG or roll < 0.55):
        cell = CELLS[name]
        NEW["hang"][name] = child_instance("ENIAC_Cable_Hang_" + name[6:], cell, run_of(cell.parent),
                                           hang_lib[(hk, vi)], True)

# inside-corner troughs, pale floor cables and shelf jumpers: world pieces in U plan inches
cab_coll = new_coll("ENIAC_Cabling", root)
cab_root = bpy.data.objects.new("ENIAC_Cabling", None)
cab_coll.objects.link(cab_root)
cab_root.empty_display_size = 0.3
cab_root.matrix_world = Matrix.Identity(4)


def emit_world(name, build, illustrative):
    mb = L.MB()
    build(mb)
    obs = mb.emit(name, cab_coll, MAT, origin=(OX, OY, 0))
    for o in obs:
        o.parent = cab_root
        o.matrix_parent_inverse = Matrix.Identity(4)
        o["eniac_illustrative"] = 1 if illustrative else 0
    return obs


def mirror_y(x, y):
    return (x, OVER_Y - y)


LEG_Y0 = OY - LEG_LEN / 2
CORNER = dict(xe=-0.01, xi=LEG_FRONT_X, yo=DEPTH + P.TRAY_Y[0], yi=DEPTH + P.TRAY_Y[1], ye=LEG_Y0 - 0.04)
HOLE_Y = -2.95                    # cable centre inside the 3 1/2 in tray-bottom hole (local y -3.75)
SHELF_FRONT = CB.SHELF_Y[1]
ZT3 = sum(CB.shelf_tray_z(3)) / 2
# floor cable: Acc 8 (bottom run, x 36) tray hole -> along the inside corner -> Acc 10 (leg, y LEG_Y0+12)
yh, xh, yl = DEPTH + HOLE_Y, LEG_FRONT_X + HOLE_Y, LEG_Y0 + 12.0
FLOOR = [(36, yh, 11.6), (36, yh, 7.0), (36, yh + 0.6, 3.2), (36, DEPTH - 0.4, 1.3), (35, DEPTH + 3.0, 0.9),
         (28, DEPTH + 7.5, 0.9), (18, DEPTH + 5.0, 0.9), (9, DEPTH + 9.0, 0.9), (3.5, LEG_Y0 + 1.8, 0.9),
         (LEG_FRONT_X + 5.3, LEG_Y0 + 7.3, 0.9), (LEG_FRONT_X + 3.8, yl - 0.7, 0.9), (LEG_FRONT_X + 0.3, yl, 1.2),
         (LEG_FRONT_X - 2.2, yl, 3.2), (xh, yl, 7.0), (xh, yl, 11.6)]
# shelf jumper: Acc 9 terminal (bottom run, x 12) to Acc 10 terminal (leg) on the top tray
JUMP_A = ((12.0, DEPTH + SHELF_FRONT, ZT3), (0, 1, 0), (1, 0, 0))
JUMP_B = ((LEG_FRONT_X + SHELF_FRONT, yl, ZT3), (1, 0, 0), (0, 1, 0))
JUMP_MID = [(12.0, DEPTH + SHELF_FRONT + 2.2, ZT3 - 0.8), (10.5, DEPTH + 12.0, ZT3 - 3.6),
            (6.8, LEG_Y0 + 7.5, ZT3 - 3.0), (LEG_FRONT_X + SHELF_FRONT + 2.3, yl - 0.4, ZT3 - 1.0)]
for tag, mir in (("BL", None), ("TL", mirror_y)):
    emit_world("ENIAC_Trough_Corner_" + tag, lambda mb, m=mir: CB.corner_trough(mb, mirror=m, **CORNER), False)
    emit_world("ENIAC_Cable_Floor_" + tag, lambda mb, m=mir: CB.floor_cable(mb, FLOOR, m), True)
    emit_world("ENIAC_Cable_Jumper_" + tag, lambda mb, m=mir: CB.corner_jumper(mb, JUMP_A, JUMP_B, JUMP_MID, m),
               True)

vl = scene.view_layers[0]
vl.layer_collection.children["_ENIAC_Library"].exclude = True

# ---------------------------------------------------------------- stage, save, export
R.setup_stage(scene, MAT)
os.makedirs(TEX, exist_ok=True)
for img in bpy.data.images:          # keep texture paths relative to the blend
    if img.filepath:
        img.filepath = bpy.path.relpath(img.filepath, start=MODEL)
bpy.ops.wm.save_as_mainfile(filepath=BLEND, relative_remap=True)

result = {"blend": BLEND, "objects": len(bpy.data.objects), "overall_in": [OVER_X, OVER_Y],
          "atlas_tiles": len(tiles)}
CHECK = os.environ.get("ENIAC_CHECK", "0")       # "1" = everything, "new" = cabling groups only
if CHECK in ("1", "new"):
    # 1) each type: two adjacent cells + rack unit; 2) each placed cell + its name plate;
    # 3) each run-end tray piece + its rack unit + that unit's four cells (world placement)
    # 4) cabling: each hanging set with its cell + rack; each shelf (+ its cables) with its rack
    #    and four cells; each inside corner with its world pieces, both racks, shelves, cells, cables
    bpy.context.view_layer.update()
    groups = {}
    rk = rack_lib
    for key, c in type_coll.items():
        groups["type:" + key] = [(c, Matrix.Translation((-36 * IN, 0, 0))), (c, Matrix.Translation((-12 * IN, 0, 0))),
                                 (rk, Matrix.Identity(4))]
    for e in [o for o in bpy.data.objects if o.get("eniac_type") and o.instance_collection]:
        tmp = bpy.data.collections.new("_CHK_" + e.name)
        for ch in e.children:
            if ch.type == 'MESH':
                tmp.objects.link(ch)
        groups["plate:" + e.name] = [(e.instance_collection, e.matrix_world.copy()), (tmp, Matrix.Identity(4))]
    for te in [o for o in bpy.data.objects if "_TrayEnd_" in o.name and o.instance_type == 'COLLECTION']:
        rack = te.parent
        g = [(te.instance_collection, te.matrix_world.copy()), (rack.instance_collection, rack.matrix_world.copy())]
        g += [(ch.instance_collection, ch.matrix_world.copy()) for ch in rack.children
              if ch.instance_type == 'COLLECTION' and ch is not te and "_TrayEnd_" not in ch.name]
        groups["end:" + te.name] = g
    if CHECK == "new":
        groups = {}

    def rack_and_cells(rack):
        g = [(rack.instance_collection, rack.matrix_world.copy())]
        g += [(ch.instance_collection, ch.matrix_world.copy()) for ch in rack.children
              if ch.instance_type == 'COLLECTION' and ch.get("eniac_type")]
        return g
    for name, e in NEW["hang"].items():
        cell = e.parent
        groups["hang:" + name] = [(e.instance_collection, e.matrix_world.copy()),
                                  (cell.instance_collection, cell.matrix_world.copy()),
                                  (cell.parent.instance_collection, cell.parent.matrix_world.copy())]
    for rn, e in NEW["shelf"].items():
        g = [(e.instance_collection, e.matrix_world.copy())] + rack_and_cells(e.parent)
        if rn in NEW["shelf_cable"]:
            sc = NEW["shelf_cable"][rn]
            g.append((sc.instance_collection, sc.matrix_world.copy()))
        groups["shelf:" + rn] = g
    for tag, rnames in (("BL", ("ENIAC_RackUnit_B1", "ENIAC_RackUnit_L2")),
                        ("TL", ("ENIAC_RackUnit_T1", "ENIAC_RackUnit_L1"))):
        tmp = bpy.data.collections.new("_CHK_corner_" + tag)
        for o in cab_coll.objects:
            if o.type == 'MESH' and o.name.split("_")[3] == tag:
                tmp.objects.link(o)
        g = [(tmp, Matrix.Identity(4))]
        for rn in rnames:
            rack = RACKS[rn]
            g += rack_and_cells(rack)
            for ch in rack.children:
                if ch.instance_type == 'COLLECTION' and not ch.get("eniac_type"):
                    g.append((ch.instance_collection, ch.matrix_world.copy()))     # shelf, shelf cables
                for gc in ch.children:
                    if gc.instance_type == 'COLLECTION':
                        g.append((gc.instance_collection, gc.matrix_world.copy()))  # hanging sets
        groups["corner:" + tag] = g
    result["coplanar"] = CK.coplanar_scan(groups)
    result["coplanar_total"] = {"groups": len(groups),
                                "same": sum(v["same"] for v in result["coplanar"].values()),
                                "opp": sum(v["opp"] for v in result["coplanar"].values())}
    for c in [c for c in bpy.data.collections if c.name.startswith("_CHK_")]:
        bpy.data.collections.remove(c)
if os.environ.get("ENIAC_EXPORT", "1") != "0":
    CK.export_glb(GLB, "ENIAC")
    result["glb"] = CK.glb_stats(GLB)
print("ENIAC_BUILD", json.dumps(result))
if os.environ.get("ENIAC_RESULT"):          # optional JSON dump (e.g. a scratch path)
    with open(os.environ["ENIAC_RESULT"], "w") as fh:
        json.dump(result, fh, indent=1)
