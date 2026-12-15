"""Draft build: BBC Micro Model B (Type 1, 1981) + Cumana flat dual drive.

Run headless (does not touch any interactive Blender session):
  blender -b --factory-startup --python scripts/build_draft.py -- [--no-render]

Builds the scene from scratch, saves bbc-micro-model-b.blend in the model
folder root and renders draft views to renders/draft/.

Axes (Blender, Z-up): floor z=0 (bottom of feet), front of machine faces -Y,
+X is the viewer's right when looking at the front. glTF export turns this into
Y-up, front +Z. All dimensions below are in mm and scaled by M=0.001.
Sources: model-brief.md (sections cited inline), decisions.md overrides.
"""
import bpy, bmesh, math, csv, os, sys, addon_utils
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REF = os.path.join(ROOT, "reference")
M = 0.001
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DO_RENDER = "--no-render" not in ARGS

# ---------------------------------------------------------------- scene reset
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights, bpy.data.curves):
    for d in list(coll):
        coll.remove(d)
for c in list(bpy.data.collections):
    bpy.data.collections.remove(c)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0
scene.unit_settings.length_unit = "MILLIMETERS"

def new_coll(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or scene.collection).children.link(c)
    return c

C_TOP = new_coll("bbc-micro-model-b")
C_BBC = new_coll("bbc_micro", C_TOP)
C_CUM = new_coll("cumana_drive", C_TOP)
C_CUT = new_coll("cutters", C_TOP)
C_CUT_CASE = new_coll("bbc_cut_case", C_CUT)
C_CUT_VENT = new_coll("bbc_cut_vents", C_CUT)
C_CUT_CUM = new_coll("cumana_cut", C_CUT)
C_RIG = new_coll("render_rig", scene.collection)

# ---------------------------------------------------------------- materials
def srgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

def mat(name, hexcol, rough=0.6, metal=0.0, emit=None, emit_str=0.0, coat=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = srgb(hexcol)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if coat:
        b.inputs["Coat Weight"].default_value = coat
    if emit:
        b.inputs["Emission Color"].default_value = srgb(emit)
        b.inputs["Emission Strength"].default_value = emit_str
    m.diffuse_color = srgb(hexcol)
    return m

MAT = {
    "case": mat("bbc_case_plastic", "#c7b094", 0.7),
    "fascia": mat("bbc_fascia_panel", "#2f2e33", 0.5),
    "well": mat("bbc_key_well", "#0c0c0d", 0.8),
    "key_black": mat("bbc_keycap_black", "#100e0f", 0.45),
    "key_red": mat("bbc_keycap_red", "#c02c24", 0.45),
    "strip": mat("bbc_fascia_strip", "#9a9ca2", 0.22, 0.4, coat=0.5),
    "vent": mat("bbc_vent_interior", "#0a0a0a", 0.9),
    "rib": mat("bbc_rib_block", "#2a2a2d", 0.55),
    "rear": mat("bbc_rear_plate", "#101012", 0.7),
    "port": mat("bbc_port_interior", "#050505", 0.9),
    "metal": mat("bbc_metal", "#b9b9b6", 0.35, 1.0),
    "din": mat("bbc_din_insert", "#1b1b1c", 0.6),
    "feet": mat("bbc_feet_rubber", "#1a1a1a", 0.85),
    "owl": mat("bbc_owl_print", "#231f20", 0.5),
    "switch": mat("bbc_switch_black", "#141414", 0.5),
    "cable": mat("bbc_mains_lead", "#d9d6cc", 0.6),
    "under": mat("bbc_underside_strip", "#121213", 0.7),
    "cum_body": mat("cumana_body", "#cfc3a3", 0.65),
    "cum_bezel": mat("cumana_bezel", "#121212", 0.55),
    "cum_slot": mat("cumana_slot_interior", "#040404", 0.9),
    "cum_door": mat("cumana_door", "#1c1c1c", 0.5),
    "cum_label": mat("cumana_label", "#e6dcc0", 0.5),
    "cum_numbox": mat("cumana_number_box", "#f2f0ea", 0.5),
    "cum_lever": mat("cumana_lever", "#151515", 0.4),
}

def led_mat(name):
    # one material per LED so the app can drive each one independently
    return mat(name, "#a01818", 0.15, emit="#ff2010", emit_str=0.0, coat=1.0)

# ---------------------------------------------------------------- mesh helpers
def mk_obj(name, me, coll, parent=None, loc=(0, 0, 0), material=None):
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if parent:
        ob.parent = parent
        ob.matrix_parent_inverse = Matrix.Identity(4)
    ob.location = Vector(loc) * M
    if material and me is not None:
        me.materials.append(material)
    return ob

def empty(name, coll, parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    ob = bpy.data.objects.new(name, None)
    coll.objects.link(ob)
    ob.empty_display_size = 0.03
    if parent:
        ob.parent = parent
        ob.matrix_parent_inverse = Matrix.Identity(4)
    ob.location = Vector(loc) * M
    ob.rotation_euler = rot
    return ob

def bm_to_mesh(bm, name):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    return me

def box_bm(bm, x0, x1, y0, y1, z0, z1):
    vs = [bm.verts.new((x * M, y * M, z * M)) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    f = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    for q in f:
        bm.faces.new([vs[i] for i in q])
    return vs

def box_mesh(name, x0, x1, y0, y1, z0, z1):
    bm = bmesh.new()
    box_bm(bm, x0, x1, y0, y1, z0, z1)
    return bm_to_mesh(bm, name)

def box(name, b, coll, parent=None, material=None):
    return mk_obj(name, box_mesh(name, *b), coll, parent, material=material)

def cyl_mesh(name, r, y0, y1, seg=24, axis="Y", r2=None):
    """Cylinder with axis along Y (from y0 to y1) or Z, centred on the origin."""
    bm = bmesh.new()
    d = abs(y1 - y0)
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r * M,
                          radius2=(r2 if r2 is not None else r) * M, depth=d * M)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, (y0 + y1) / 2 * M))
    if axis == "Y":
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(-math.pi / 2, 3, "X"))
    return bm_to_mesh(bm, name)

def dome_mesh(name, r, h, seg=16, flip=False):
    """Spherical cap: flat face at z=0, dome up to z=h (down to -h if flip)."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(6, seg // 2), radius=r * M)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0),
                           plane_no=(0, 0, 1), clear_inner=True)
    bmesh.ops.holes_fill(bm, edges=bm.edges[:], sides=0)
    s = h / r
    for v in bm.verts:
        v.co.z *= s * (-1 if flip else 1)
    if flip:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    return bm_to_mesh(bm, name)

def tapered_cap_mesh(name, bw, bd, tw, td, h, bevel=0.7):
    bm = bmesh.new()
    lo = [bm.verts.new((x * bw / 2 * M, y * bd / 2 * M, 0)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    hi = [bm.verts.new((x * tw / 2 * M, y * td / 2 * M, h * M)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    bm.faces.new(lo[::-1])
    top = bm.faces.new(hi)
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    if bevel:
        bmesh.ops.bevel(bm, geom=list(top.edges), offset=bevel * M, segments=2, affect="EDGES", profile=0.5)
    return bm_to_mesh(bm, name)

def add_bool(ob, coll, name="cut"):
    md = ob.modifiers.new(name, "BOOLEAN")
    md.operation = "DIFFERENCE"
    md.operand_type = "COLLECTION"
    md.collection = coll
    md.solver = "EXACT"
    md.material_mode = "TRANSFER"
    return md

def cutter(name, me, colls, parent, material, loc=(0, 0, 0)):
    ob = mk_obj(name, me, colls[0], parent, loc, material)
    for c in colls[1:]:
        c.objects.link(ob)
    ob.display_type = "WIRE"
    ob.hide_render = True
    ob.hide_viewport = True
    return ob

# ================================================================ BBC MICRO
W, D = 415.0, 345.0           # brief s2 (S27)
H_REAR, H_FRONT, FOOT_H = 73.0, 45.0, 5.0   # incl feet; front est +/-8
X0, X1, Y0, Y1 = -W / 2, W / 2, -D / 2, D / 2
SLOPE = math.atan((H_REAR - H_FRONT) / D)   # ~4.64 deg, derived

bbc = empty("bbc_micro", C_BBC)

# -- case wedge (one mesh: lid + lower; seam groove cut by boolean)
bm = bmesh.new()
vs = box_bm(bm, X0, X1, Y0, Y1, FOOT_H, H_FRONT)
for v in vs:   # raise rear top verts to the rear height
    if v.co.z > FOOT_H * M + 1e-6 and v.co.y > 0:
        v.co.z = H_REAR * M
case = mk_obj("bbc_case", bm_to_mesh(bm, "bbc_case"), C_BBC, bbc, material=MAT["case"])
bv = case.modifiers.new("bevel", "BEVEL")
bv.width = 2.5 * M
bv.segments = 3
bv.limit_method = "ANGLE"
bv.angle_limit = math.radians(30)
add_bool(case, C_CUT_CASE, "cuts")

# -- sloped top frame: origin at the front top edge, local +Y up the slope,
#    local +Z normal to the lid. u,v,w = local x,y,z in mm.
top = empty("bbc_top_frame", C_BBC, bbc, loc=(0, Y0, H_FRONT), rot=(SLOPE, 0, 0))

# recess (dark keyboard panel) - brief s2 lips: front 15, left 25, right 21.
# Back edge: I25 raw measure v~166 (key rows check exactly against CSV there),
# brief's depth-corrected 167 -> back at v 182; compromise v=170 (est).
REC_U0, REC_U1, REC_V0, REC_V1, REC_W = X0 + 25, X1 - 21, 15.0, 170.0, -3.0
cutter("cut_recess", box_mesh("cut_recess", REC_U0, REC_U1, REC_V0, REC_V1, REC_W, 8),
       [C_CUT_CASE], top, MAT["fascia"])

# -- keyboard (brief s4)
U = 19.05
KB_VC = 80.3                      # local v of the CSV block centre (I25: 80 mm behind front edge)
KB_X_OFF = 13.0                   # brief +10 (est +/-3); I25 margins (key block 37 mm from recess left, 15 from right) -> +13
rows_labels = [
    ["f0", "f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9", "break"],
    ["escape", "1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "minus", "caret", "backslash", "left", "right"],
    ["tab", "q", "w", "e", "r", "t", "y", "u", "i", "o", "p", "at", "bracket_left", "pound", "up", "down"],
    ["caps_lock", "ctrl", "a", "s", "d", "f", "g", "h", "j", "k", "l", "semicolon", "colon", "bracket_right", "return"],
    ["shift_lock", "shift_left", "z", "x", "c", "v", "b", "n", "m", "comma", "period", "slash", "shift_right", "delete", "copy"],
    ["space"],
]
widths = {"tab": 1.5, "shift_left": 1.5, "shift_right": 1.5, "return": 2.0, "space": 152.0 / U}
with open(os.path.join(REF, "extracted", "dbhq_bbc-keyboard_key_centres_mm.csv")) as f:
    rows = {}
    for r in csv.DictReader(f):
        rows.setdefault(float(r["y_mm"]), []).append(float(r["x_mm"]))
row_ys = sorted(rows)
assert [len(rows[y]) for y in row_ys] == [11, 16, 16, 15, 15, 1], [len(rows[y]) for y in row_ys]

CAP_BASE_W, CAP_H, CAP_W0 = 17.5, 12.0, -6.0   # est: cap footprint, height, base below lid plane
cap_meshes = {}
def cap_mesh(width_u, red=False):
    key = (round(width_u, 3), red)
    if key not in cap_meshes:
        if width_u > 4:
            bw = width_u * U - 1.5
            me = tapered_cap_mesh("keycap_space", bw, CAP_BASE_W, bw - 3, 14.5, 9.0, 0.8)
        else:
            bw = width_u * U - 1.55
            nm = "keycap_%gu_%s" % (width_u, "red" if red else "black")
            me = tapered_cap_mesh(nm.replace(".", "_"), bw, CAP_BASE_W, bw - 4.0, 13.5, CAP_H)
        me.materials.append(MAT["key_red"] if red else MAT["key_black"])
        cap_meshes[key] = me
    return cap_meshes[key]

kb = empty("bbc_keyboard", C_BBC, top)
n_keys = 0
for ri, y in enumerate(row_ys):
    xs = sorted(rows[y])
    labels = rows_labels[ri]
    v = KB_VC - (y - 168.275)
    spans = []
    for x, lab in zip(xs, labels):
        u = x - 221.46 + KB_X_OFF
        wu = widths.get(lab, 1.0)
        red = lab.startswith("f") and lab[1:].isdigit()
        mk_obj("bbc_key_" + lab, cap_mesh(wu, red), C_BBC, kb, loc=(u, v, CAP_W0))
        spans.append((u - wu * U / 2, u + wu * U / 2))
        n_keys += 1
    # key well cut-out for this row (union of row boxes = stepped key outline)
    m = 0.8
    cutter("cut_keywell_row%d" % (ri + 1),
           box_mesh("cut_keywell_row%d" % (ri + 1), min(s[0] for s in spans) - m, max(s[1] for s in spans) + m,
                    v - U / 2 - m, v + U / 2 + m, -12.0, -2.0), [C_CUT_CASE], top, MAT["well"])
assert n_keys == 74, n_keys

# -- fascia strip (light reflective strip with text/owl), vents at its left end
STRIP_V0, STRIP_V1 = 139.0, REC_V1 - 0.5
strip = box("bbc_fascia_strip", (REC_U0 + 0.5, REC_U1 - 0.5, STRIP_V0, STRIP_V1, -3.6, -1.8), C_BBC, top, MAT["strip"])
add_bool(strip, C_CUT_VENT, "vents")
# 7 vent slots ~3 x 20 mm, pitch 7, block ~53 W at the far left (brief s5)
vent_uc = REC_U0 + 3 + 26.5
vent_vc = (STRIP_V0 + STRIP_V1) / 2
for i in range(7):
    uc = vent_uc + (i - 3) * 7.0
    cutter("cut_vent_%d" % (i + 1), box_mesh("cut_vent_%d" % (i + 1), uc - 1.5, uc + 1.5, vent_vc - 10, vent_vc + 10, -16, 2),
           [C_CUT_CASE, C_CUT_VENT], top, MAT["vent"])

# -- ribbed block beside ESCAPE (brief s5): 22 W x 52 D x 4 H, raised + ribbed
bm = bmesh.new()
RB_U, RB_V = -163.5, 93.3     # I25: 7.5-30.4 mm in from the recess left wall
box_bm(bm, RB_U - 11, RB_U + 11, RB_V - 26, RB_V + 26, -3.5, 1.0)
for k in range(6):
    uc = RB_U - 8.75 + k * 3.5
    box_bm(bm, uc - 0.8, uc + 0.8, RB_V - 24, RB_V + 24, 0.7, 2.0)
rib = mk_obj("bbc_rib_block", bm_to_mesh(bm, "bbc_rib_block"), C_BBC, top, material=MAT["rib"])

# -- LEDs (brief s2): X -131.7/-111.4/-91.0, 27 mm behind front edge, 3 mm red domes
for nm, u in (("cassette_motor", -131.7), ("caps_lock", -111.4), ("shift_lock", -91.0)):
    me = dome_mesh("bbc_led_" + nm, 1.6, 1.8, 16)
    me.materials.append(led_mat("bbc_led_%s_mat" % nm))
    mk_obj("bbc_led_" + nm, me, C_BBC, top, loc=(u, 27.0, REC_W - 0.4))

# -- owl: imported from reference/logos SVG as curves (98 dots), merged + extruded
def build_owl():
    addon_utils.enable("io_curve_svg", default_set=False)
    before = set(bpy.data.objects)
    bpy.ops.import_curve.svg(filepath=os.path.join(REF, "logos", "domesday86_Acorn-BBC-Owl-Logo.svg"))
    curves = [o for o in bpy.data.objects if o not in before and o.type == "CURVE"]
    # each circle is imported twice (fill + stroke path): keep one per centre
    seen, keep = set(), []
    for o in curves:
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        cx = round(sum(p.x for p in bb) / 8, 5); cy = round(sum(p.y for p in bb) / 8, 5)
        if (cx, cy) in seen:
            continue
        seen.add((cx, cy)); keep.append(o)
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    for o in keep:
        o.data.resolution_u = 3
        o.data.fill_mode = "BOTH"
        o.data.extrude = 0.0
    dg.update()
    for o in keep:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        me.transform(o.matrix_world)
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    xs = [v.co.x for v in bm.verts]; ys = [v.co.y for v in bm.verts]
    w0, h0 = max(xs) - min(xs), max(ys) - min(ys)
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    s = 15.0 * M / h0                       # owl ~15 mm tall on the strip (I25 ~16-17, brief ~14)
    for v in bm.verts:
        v.co.x = (v.co.x - cx) * s
        v.co.y = (v.co.y - cy) * s
        v.co.z = 0.0
    # flat discs -> closed 0.5 mm slabs (solidify keeps both caps)
    for f in bm.faces:
        if f.normal.z < 0:
            f.normal_flip()
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=-0.5 * M)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    zs = [v.co.z for v in bm.verts]
    zmin = min(zs)
    for v in bm.verts:
        v.co.z -= zmin
    me = bm_to_mesh(bm, "bbc_owl")
    for o in curves:
        cd = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if cd.users == 0:
            bpy.data.curves.remove(cd)
    for c in list(bpy.data.collections):
        if c.name.startswith("domesday86") and not c.objects:
            bpy.data.collections.remove(c)
    return me, len(keep), (w0 * s / M, h0 * s / M)

owl_me, owl_dots, owl_size = build_owl()
owl_me.materials.append(MAT["owl"])
owl = mk_obj("bbc_owl", owl_me, C_BBC, top, loc=(162.0, 155.0, -2.0))   # 0.3 mm proud of the strip
# dots overlap (dia 27 on an 18 pt grid): self-union so no overlapping coplanar tops
ou = owl.modifiers.new("dot_union", "BOOLEAN")
ou.operation = "UNION"; ou.operand_type = "COLLECTION"; ou.solver = "EXACT"; ou.use_self = True
ou.collection = new_coll("bbc_owl_union", C_CUT)
# tiny operand buried inside the first dot so the EXACT self-union runs
_v0 = sum((owl_me.vertices[i].co for i in range(12)), Vector()) / 12 / 0.98   # centre of the first dot
_bur = cutter("owl_union_seed", box_mesh("owl_union_seed", -0.05, 0.05, -0.05, 0.05, 0.15, 0.35), [ou.collection], owl, MAT["owl"])
_bur.location = (_v0.x * 0.98, _v0.y * 0.98, 0)

# -- rear plate (brief s5): X = 207.5 - d, recessed black plate + mains panel
def X(d):
    return W / 2 - d
REAR_POCKET = 3.0
cutter("cut_rear_plate", box_mesh("cut_rear_plate", X(308), X(15), Y1 - REAR_POCKET, Y1 + 5, 10, 53),
       [C_CUT_CASE], bbc, MAT["rear"])
cutter("cut_mains_panel", box_mesh("cut_mains_panel", X(400), X(337), Y1 - REAR_POCKET, Y1 + 5, 10, 47),
       [C_CUT_CASE], bbc, MAT["rear"])
PORT_Z = 21.0
PLATE_Y = Y1 - REAR_POCKET          # plate surface
ports = [("uhf_out", 45, 4.0), ("video_out", 74, 6.0), ("rgb", 104, 8.0), ("rs423", 123, 8.0),
         ("cassette", 142, 8.0), ("econet", 282, 8.0)]
for nm, d, r in ports:
    cutter("cut_port_" + nm, cyl_mesh("cut_port_" + nm, r, PLATE_Y - 14, PLATE_Y + 2), [C_CUT_CASE], bbc,
           MAT["port"], loc=(X(d), 0, PORT_Z))
cutter("cut_port_analogue_in", box_mesh("cut_port_analogue_in", X(212) - 19, X(212) + 19, PLATE_Y - 12, PLATE_Y + 2,
       PORT_Z - 6, PORT_Z + 6), [C_CUT_CASE], bbc, MAT["port"])
for i, (d0, d1) in enumerate(((50, 148), (172, 273))):
    cutter("cut_rear_vent_%d" % (i + 1), box_mesh("cut_rear_vent_%d" % (i + 1), X(d1), X(d0), PLATE_Y - 20, PLATE_Y + 2, 47, 51),
           [C_CUT_CASE], bbc, MAT["vent"])
# sockets
mk_obj("bbc_port_uhf_out", cyl_mesh("bbc_port_uhf_out", 3.4, PLATE_Y - 6, PLATE_Y + 2.5), C_BBC, bbc,
       loc=(X(45), 0, PORT_Z), material=MAT["metal"])
mk_obj("bbc_port_video_out", cyl_mesh("bbc_port_video_out", 4.8, PLATE_Y - 6, PLATE_Y + 9), C_BBC, bbc,
       loc=(X(74), 0, PORT_Z), material=MAT["metal"])
for nm, d in (("rgb", 104), ("rs423", 123), ("cassette", 142)):
    mk_obj("bbc_port_" + nm, cyl_mesh("bbc_port_" + nm, 7.0, PLATE_Y - 10, PLATE_Y - 4), C_BBC, bbc,
           loc=(X(d), 0, PORT_Z), material=MAT["din"])
bm = bmesh.new()
box_bm(bm, -20.5, 20.5, -0.6, 0.6, -6.5, 6.5)                 # flange on the plate
vs = box_bm(bm, -15.5, 15.5, 0.0, 3.5, -4.8, 4.8)             # D shell
for v in vs:      # taper the D (wider at the top)
    if v.co.z < 0:
        v.co.x *= 0.82
an = mk_obj("bbc_port_analogue_in", bm_to_mesh(bm, "bbc_port_analogue_in"), C_BBC, bbc,
            loc=(X(212), PLATE_Y + 0.3, PORT_Z), material=MAT["metal"])
# power switch (rocker, On top / Off bottom) in the mains panel; origin = pivot
sw_x, sw_z = X(349), 23.0
box("bbc_power_switch_housing", (sw_x - 9, sw_x + 9, PLATE_Y - 2, PLATE_Y + 0.8, sw_z - 12, sw_z + 12), C_BBC, bbc, MAT["switch"])
bm = bmesh.new()
vs = box_bm(bm, -7.5, 7.5, -1.0, 3.0, -10, 10)
for v in vs:      # rocker: proud at the top half (On side)
    if v.co.y > 0:
        v.co.y = (0.6 + 2.4 * (v.co.z / M + 10) / 20) * M
psw = mk_obj("bbc_power_switch", bm_to_mesh(bm, "bbc_power_switch"), C_BBC, bbc,
             loc=(sw_x, PLATE_Y + 0.8, sw_z), material=MAT["switch"])
# fixed mains lead exiting at d~385, bottom of the mains panel (est)
lead_x, lead_z = X(385), 17.0
mk_obj("bbc_mains_grommet", cyl_mesh("bbc_mains_grommet", 4.5, PLATE_Y - 1, PLATE_Y + 4), C_BBC, bbc,
       loc=(lead_x, 0, lead_z), material=MAT["switch"])
cu = bpy.data.curves.new("bbc_mains_lead", "CURVE")
cu.dimensions = "3D"; cu.bevel_depth = 3.0 * M; cu.bevel_resolution = 2; cu.resolution_u = 8
sp = cu.splines.new("BEZIER")
pts = [(lead_x, PLATE_Y + 2, lead_z), (lead_x - 5, Y1 + 60, lead_z - 4), (lead_x - 30, Y1 + 120, 3.0)]
sp.bezier_points.add(len(pts) - 1)
for bp, p in zip(sp.bezier_points, pts):
    bp.co = Vector(p) * M
    bp.handle_left_type = bp.handle_right_type = "AUTO"
lead = bpy.data.objects.new("bbc_mains_lead", cu)
C_BBC.objects.link(lead); lead.parent = bbc
cu.materials.append(MAT["cable"])

# -- underside connector strip (brief s5): recessed dark strip ~300 x 15, 12 mm from front
cutter("cut_underside_strip", box_mesh("cut_underside_strip", -150, 150, Y0 + 12, Y0 + 27, FOOT_H - 3, FOOT_H + 4),
       [C_CUT_CASE], bbc, MAT["under"])
bm = bmesh.new()
for i in range(6):
    sx = -125 + i * 50
    me = None
    bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=2.5 * M, radius2=2.5 * M, depth=1.2 * M,
                          matrix=Matrix.Translation((sx * M, (Y0 + 19.5) * M, (FOOT_H + 4 - 0.3) * M)))
mk_obj("bbc_underside_screws", bm_to_mesh(bm, "bbc_underside_screws"), C_BBC, bbc, material=MAT["metal"])

# -- seam groove (lid / lower split, low near the base; front + sides only, est)
for nm, b in (("front", (X0 - 3, X1 + 3, Y0 - 3, Y0 + 0.6, 16.5, 17.5)),
              ("left", (X0 - 3, X0 + 0.6, Y0 - 3, Y1 - 0.5, 16.5, 17.5)),
              ("right", (X1 - 0.6, X1 + 3, Y0 - 3, Y1 - 0.5, 16.5, 17.5))):
    cutter("cut_seam_" + nm, box_mesh("cut_seam_" + nm, *b), [C_CUT_CASE], bbc, MAT["case"])

# -- feet (brief s2): 4 domes dia 14 x 5, 25 mm in from sides, 22 mm from front/rear
for nm, fx, fy in (("fl", X0 + 25, Y0 + 22), ("fr", X1 - 25, Y0 + 22), ("rl", X0 + 25, Y1 - 22), ("rr", X1 - 25, Y1 - 22)):
    mk_obj("bbc_foot_" + nm, dome_mesh("bbc_foot", 7.0, 5.4, 16, flip=True) if nm == "fl" else bpy.data.meshes["bbc_foot"],
           C_BBC, bbc, loc=(fx, fy, FOOT_H + 0.4), material=MAT["feet"] if nm == "fl" else None)

# ================================================================ CUMANA DRIVE
CW, CH, CL = 320.0, 51.0, 312.0     # S09
CF = 2.5                            # feet height (est)
cum = empty("cumana_drive", C_CUM, loc=(W / 2 + 50 + CW / 2, Y0 + CL / 2, 0))
cy0, cy1 = -CL / 2, CL / 2
body = box("cumana_body", (-CW / 2, CW / 2, cy0 + 6, cy1, CF, CH), C_CUM, cum, MAT["cum_body"])
bvc = body.modifiers.new("bevel", "BEVEL"); bvc.width = 1.5 * M; bvc.segments = 2
bvc.limit_method = "ANGLE"; bvc.angle_limit = math.radians(30)
add_bool(body, C_CUT_CUM, "cuts")
bezel = box("cumana_bezel", (-CW / 2 + 1.5, CW / 2 - 1.5, cy0, cy0 + 7, CF + 1.5, CH - 2.5), C_CUM, cum, MAT["cum_bezel"])
add_bool(bezel, C_CUT_CUM, "cuts")
SLOT_Z = 36.0
for drive, cx in (("1", -80.0), ("0", 80.0)):     # drive 1 = left, drive 0 = right (I09)
    cutter("cut_cumana_slot_" + drive, box_mesh("cut_cumana_slot_" + drive, cx - 67.5, cx + 67.5, cy0 - 3, cy0 + 25,
           SLOT_Z - 3.5, SLOT_Z + 3.5), [C_CUT_CUM], cum, MAT["cum_slot"])
    cutter("cut_cumana_door_" + drive, box_mesh("cut_cumana_door_" + drive, cx - 15, cx + 70, cy0 - 3, cy0 + 1.5,
           9, 30), [C_CUT_CUM], cum, MAT["cum_door"])
    box("cumana_label_" + drive, (cx - 76, cx - 19, cy0 - 1.2, cy0 + 0.6, 9, 25), C_CUM, cum, MAT["cum_label"])
    box("cumana_numbox_" + drive, (cx - 31, cx - 21, cy0 - 1.6, cy0 - 0.8, 11, 23), C_CUM, cum, MAT["cum_numbox"])
    # lever latch: round-ended bar above the slot's right half; origin = pivot hub
    bm = bmesh.new()
    box_bm(bm, -16, 0, -6, 0.5, -2.5, 2.5)
    bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=3.5 * M, radius2=3.5 * M, depth=7 * M,
                          matrix=Matrix.Translation((0, -2.75 * M, 0)) @ Matrix.Rotation(-math.pi / 2, 4, "X"))
    bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=2.5 * M, radius2=2.5 * M, depth=7 * M,
                          matrix=Matrix.Translation((-16 * M, -2.75 * M, 0)) @ Matrix.Rotation(-math.pi / 2, 4, "X"))
    mk_obj("cumana_lever_" + drive, bm_to_mesh(bm, "cumana_lever_" + drive), C_CUM, cum,
           loc=(cx + 50, cy0, SLOT_Z + 7.5), material=MAT["cum_lever"])
    me = dome_mesh("cumana_led_drive" + drive, 1.6, 1.8, 16)
    me.materials.append(led_mat("cumana_led_drive%s_mat" % drive))
    led = mk_obj("cumana_led_drive" + drive, me, C_CUM, cum, loc=(cx - 60, cy0 + 0.4, SLOT_Z + 8))
    led.rotation_euler = (math.pi / 2, 0, 0)   # dome faces -Y (front)
for nm, fx, fy in (("fl", -140, cy0 + 25), ("fr", 140, cy0 + 25), ("rl", -140, cy1 - 25), ("rr", 140, cy1 - 25)):
    mk_obj("cumana_foot_" + nm, cyl_mesh("cumana_foot", 6, 0, CF + 0.4, 16, axis="Z") if nm == "fl" else bpy.data.meshes["cumana_foot"],
           C_CUM, cum, loc=(fx, fy, 0), material=MAT["feet"] if nm == "fl" else None)

# ================================================================ checks
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
checks = {
    "keys": n_keys, "owl_dots": owl_dots, "owl_mm": [round(v, 1) for v in owl_size],
    "uhf_world_x_mm": round(bpy.data.objects["bbc_port_uhf_out"].matrix_world.translation.x / M, 1),
    "switch_world_x_mm": round(psw.matrix_world.translation.x / M, 1),
    "key_space_world": [round(c / M, 1) for c in bpy.data.objects["bbc_key_space"].matrix_world.translation],
    "key_escape_world": [round(c / M, 1) for c in bpy.data.objects["bbc_key_escape"].matrix_world.translation],
}
tris = 0
for ob in bpy.data.objects:
    if ob.type in ("MESH", "CURVE") and not ob.hide_render:
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        tris += len(me.loop_triangles)
        if ob.name in ("bbc_case", "cumana_body", "cumana_bezel", "bbc_fascia_strip", "bbc_owl"):
            checks[ob.name + "_dims_mm"] = [round(d / M, 1) for d in ev.dimensions]
            checks[ob.name + "_tris"] = len(me.loop_triangles)
        ev.to_mesh_clear()
checks["total_tris"] = tris
_ob = bpy.data.objects["bbc_owl"]
for _on in (True, False):
    _ob.modifiers["dot_union"].show_viewport = _on
    _ob.modifiers["dot_union"].show_render = _on
    bpy.context.view_layer.update()
    _me = _ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    _b = bmesh.new(); _b.from_mesh(_me)
    checks["owl_union_%s" % _on] = {"tris": sum(len(f.verts) - 2 for f in _b.faces),
                                   "nonmanifold_edges": sum(1 for e in _b.edges if len(e.link_faces) != 2)}
    _b.free(); _ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh_clear()
_ob.modifiers["dot_union"].show_viewport = _ob.modifiers["dot_union"].show_render = True
print("CHECKS", checks)

# ================================================================ render rig
world = bpy.data.worlds.get("World") or bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.42, 0.43, 0.45, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.35

floor = mk_obj("studio_floor", box_mesh("studio_floor", -1500, 1500, -1500, 1500, -10, 0), C_RIG,
               material=mat("studio_floor", "#8a8c90", 0.85))

def light(name, kind, loc, rot, energy, size=0.5):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy
    if kind == "AREA":
        ld.size = size
    if kind == "SUN":
        ld.angle = math.radians(8)
    ob = bpy.data.objects.new(name, ld)
    C_RIG.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = [math.radians(a) for a in rot]
    return ob

light("key_sun", "SUN", (0, 0, 2), (40, 0, -35), 2.2)
light("fill_area", "AREA", (1.2, -1.2, 0.9), (60, 0, 45), 150, 1.2)
light("rim_area", "AREA", (-0.6, 1.4, 1.0), (-55, 0, 200), 80, 1.0)

XC = (X0 + W / 2 + 50 + CW) / 2 * M         # centre of both objects in x
cam_target = empty("cam_target", C_RIG, loc=(XC / M - 60, 0, 25))

def camera(name, loc, rot=None, ortho=None, lens=50, track=False):
    cd = bpy.data.cameras.new(name)
    if ortho:
        cd.type = "ORTHO"; cd.ortho_scale = ortho
    else:
        cd.lens = lens
    cd.clip_start = 0.01; cd.clip_end = 20
    ob = bpy.data.objects.new(name, cd)
    C_RIG.objects.link(ob)
    ob.location = loc
    if rot:
        ob.rotation_euler = [math.radians(a) for a in rot]
    if track:
        c = ob.constraints.new("TRACK_TO"); c.target = cam_target
        c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"
    return ob

R = math.radians
cams = {
    "front": (camera("cam_front", (XC, -3.0, 0.04), (90, 0, 0), ortho=0.86), (1800, 520)),
    "side_left": (camera("cam_side_left", (-3.0, 0.0, 0.04), (90, 0, -90), ortho=0.42), (1400, 520)),
    "top": (camera("cam_top", (XC, 0.0, 3.0), (0, 0, 0), ortho=0.86), (1800, 900)),
    "three_quarter": (camera("cam_three_quarter", (-0.55, -0.95, 0.62), lens=42, track=True), (1800, 1100)),
    "rear": (camera("cam_rear", (XC, 3.0, 0.04), (90, 0, 180), ortho=0.86), (1800, 520)),
}

scene.render.engine = "BLENDER_EEVEE"
try:
    scene.eevee.taa_render_samples = 48
except Exception:
    pass
scene.render.image_settings.file_format = "PNG"
scene.view_settings.exposure = -0.3
scene.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in type(scene.view_settings).bl_rna.properties["view_transform"].enum_items] else "Filmic"

out_blend = os.path.join(ROOT, "bbc-micro-model-b.blend")
bpy.ops.wm.save_as_mainfile(filepath=out_blend, compress=True)
print("SAVED", out_blend)

if DO_RENDER:
    out_dir = os.path.join(ROOT, "renders", "draft")
    os.makedirs(out_dir, exist_ok=True)
    for nm, (cam, (rx, ry)) in cams.items():
        scene.camera = cam
        scene.render.resolution_x, scene.render.resolution_y = rx, ry
        scene.render.resolution_percentage = 100
        scene.render.filepath = os.path.join(out_dir, nm + ".png")
        bpy.ops.render.render(write_still=True)
        print("RENDERED", scene.render.filepath)
    scene.camera = cams["three_quarter"][0]
    bpy.ops.wm.save_as_mainfile(filepath=out_blend, compress=True)
