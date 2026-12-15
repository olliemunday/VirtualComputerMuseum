"""Finish build: BBC Micro Model B (Type 1, 1981) + Cumana flat dual drive.

Forked from build_draft.py (left unchanged). Run headless; it does not touch any
interactive Blender session:
  blender -b --factory-startup --python scripts/build_final.py -- [--no-render] [--live]

  --no-render  skip the final renders
  --live       keep the boolean modifiers live (parametric editing); skips the
               apply + UV step, so the result is NOT UV/bake ready.

Default run: builds the scene, renders the print/legend atlases to textures/,
applies all booleans and bevels, deletes the cutters, UV-unwraps every mesh
(UVMap = bake layout, print = decal lookup), saves bbc-micro-model-b.blend and
renders renders/final/*.png.

Axes (Blender, Z-up): floor z=0 (bottom of feet), front of machine faces -Y,
+X is the viewer's right when looking at the front. glTF export turns this into
Y-up, front +Z. Dimensions in mm, scaled by M=0.001.
Sources: model-brief.md (sections cited inline), decisions.md overrides.
Fonts (fonts/, SIL OFL 1.1): Inter (sans) and Source Serif 4 (serif, italic).
"""
import bpy, bmesh, math, csv, os, sys
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REF = os.path.join(ROOT, "reference")
TEX = os.path.join(ROOT, "textures")
FONTS = os.path.join(ROOT, "fonts")
M = 0.001
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DO_RENDER = "--no-render" not in ARGS
LIVE = "--live" in ARGS
os.makedirs(TEX, exist_ok=True)

# ---------------------------------------------------------------- scene reset
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights, bpy.data.curves,
             bpy.data.images, bpy.data.fonts):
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

FONT_SANS = bpy.data.fonts.load(os.path.join(FONTS, "Inter.woff2"))
FONT_SERIF = bpy.data.fonts.load(os.path.join(FONTS, "SourceSerif4-Regular.woff2"))
FONT_ITAL = bpy.data.fonts.load(os.path.join(FONTS, "SourceSerif4-It.woff2"))
# measured cap height per Blender text-size unit (an "H" at size 1), so every `cap`
# passed to a_text() is the true printed cap height in mm. (Before round 2 a nominal
# 0.727/0.670 table was used, which drew all text ~0.7x too small.)
CAP_TRUE = {FONT_SANS.name: 0.509, FONT_SERIF.name: 0.506, FONT_ITAL.name: 0.506}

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
        b.inputs["Coat Roughness"].default_value = 0.05
    if emit:
        b.inputs["Emission Color"].default_value = srgb(emit)
        b.inputs["Emission Strength"].default_value = emit_str
    m.diffuse_color = srgb(hexcol)
    return m

def add_print(m, img_name, uv="print", ext="CLIP"):
    """Base Color = mix(base, print.rgb, print.alpha). Print is an RGBA atlas in
    textures/, read through UV layer `uv`, CLIP extension (outside 0..1 = base)."""
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    base = tuple(b.inputs["Base Color"].default_value)
    rgb = nt.nodes.new("ShaderNodeRGB"); rgb.outputs[0].default_value = base; rgb.label = "base colour"
    rgb.location = (-700, 300)
    uvn = nt.nodes.new("ShaderNodeUVMap"); uvn.uv_map = uv; uvn.location = (-900, 0)
    tex = nt.nodes.new("ShaderNodeTexImage"); tex.location = (-700, 0)
    tex.image = bpy.data.images.load(os.path.join(TEX, img_name + ".png"), check_existing=True)
    tex.image.alpha_mode = "STRAIGHT"
    tex.extension = ext
    tex.interpolation = "Linear"
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.location = (-400, 200)
    nt.links.new(uvn.outputs["UV"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Alpha"], mix.inputs["Factor"])
    nt.links.new(rgb.outputs[0], mix.inputs[6])
    nt.links.new(tex.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    return m

MAT = {
    "case": mat("bbc_case_plastic", "#c7b094", 0.7),
    "fascia": mat("bbc_fascia_panel", "#2f2e33", 0.5),
    "well": mat("bbc_key_well", "#0c0c0d", 0.8),
    "key_black": mat("bbc_keycap_black", "#100e0f", 0.45),
    "key_red": mat("bbc_keycap_red", "#c02c24", 0.45),
    # clear perspex strip over dark grey; light print behind it (I25/I26 crops)
    "strip": mat("bbc_fascia_strip", "#3a3a40", 0.3, 0.0, coat=1.0),
    "vent": mat("bbc_vent_interior", "#0a0a0a", 0.9),
    "vent_insert": mat("bbc_vent_insert", "#a9a9a4", 0.5),
    "rib": mat("bbc_rib_block", "#2a2a2d", 0.55),
    "rear": mat("bbc_rear_plate", "#101012", 0.7),
    "mains": mat("bbc_mains_panel", "#101012", 0.7),
    "port": mat("bbc_port_interior", "#050505", 0.9),
    "metal": mat("bbc_metal", "#b9b9b6", 0.35, 1.0),
    "din": mat("bbc_din_insert", "#1b1b1c", 0.6),
    "bnc_ins": mat("bbc_bnc_insulator", "#d8d4c8", 0.5),
    "feet": mat("bbc_feet_rubber", "#1a1a1a", 0.85),
    "switch": mat("bbc_switch_black", "#141414", 0.5),
    "ribbon": mat("bbc_ribbon_cable", "#aeb0aa", 0.6),
    "connector": mat("bbc_cable_connector", "#2a2a2a", 0.5),
    "idc": mat("bbc_cable_idc", "#c9c9c3", 0.5),            # light grey IDC body (user rear photo)
    "clear": mat("bbc_fascia_clear", "#262c2c", 0.03),   # near-black base: alpha-blend adds no milky diffuse
    "under": mat("bbc_underside_strip", "#121213", 0.7),
    "label_warn": mat("bbc_label_warning", "#111111", 0.55),
    "label_aux": mat("bbc_label_aux", "#111111", 0.55),
    "cum_body": mat("cumana_body", "#cfc3a3", 0.65),
    "cum_bezel": mat("cumana_bezel", "#121212", 0.55),
    "cum_slot": mat("cumana_slot_interior", "#040404", 0.9),
    "cum_door": mat("cumana_door", "#1c1c1c", 0.5),
    "cum_label": mat("cumana_label", "#e6dcc0", 0.5),
    "cum_numbox": mat("cumana_number_box", "#f2f0ea", 0.5),
    "cum_lever": mat("cumana_lever", "#151515", 0.4),
}

def clear_mat(m, alpha=0.2, ior=1.49):
    """glTF-friendly clear plastic: Principled alpha + alpha-blend render method
    (exports as alphaMode BLEND); no transmission, so it works in any viewer."""
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Alpha"].default_value = alpha
    b.inputs["IOR"].default_value = ior
    for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND"),
                      ("use_transparent_shadow", True), ("shadow_method", "HASHED"), ("show_transparent_back", False)):
        try:
            setattr(m, attr, val)
        except Exception:
            pass
    m.diffuse_color = (0.6, 0.62, 0.62, alpha)
    return m
clear_mat(MAT["clear"])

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

def cyl_bm(bm, r, a0, a1, seg=24, axis="Y", c=(0, 0), r2=None):
    """Closed cylinder along Y (a0..a1 in y; c = (x, z) centre) or Z (c = (x, y))."""
    m = Matrix.Translation(((c[0]) * M, (a0 + a1) / 2 * M, c[1] * M)) @ Matrix.Rotation(-math.pi / 2, 4, "X") \
        if axis == "Y" else Matrix.Translation((c[0] * M, c[1] * M, (a0 + a1) / 2 * M))
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r * M,
                          radius2=(r2 if r2 is not None else r) * M, depth=abs(a1 - a0) * M, matrix=m)

def cyl_mesh(name, r, y0, y1, seg=24, axis="Y", r2=None):
    bm = bmesh.new()
    cyl_bm(bm, r, y0, y1, seg, axis, r2=r2)
    return bm_to_mesh(bm, name)

def tube_bm(bm, r_out, r_in, y0, y1, seg=24, c=(0, 0)):
    """Closed annular tube along Y (hollow cylinder), centre (x, z) = c."""
    rings = []
    for y, r in ((y0, r_out), (y1, r_out), (y1, r_in), (y0, r_in)):
        rings.append([bm.verts.new(((c[0] + r * math.cos(2 * math.pi * i / seg)) * M, y * M,
                                    (c[1] + r * math.sin(2 * math.pi * i / seg)) * M)) for i in range(seg)])
    for k in range(4):
        a, b = rings[k], rings[(k + 1) % 4]
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((a[i], a[j], b[j], b[i]))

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

def tapered_cap_bm(bw, bd, tw, td, h, bevel=0.7):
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
    return bm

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

# ================================================================ PRINT ATLASES
# Every print (key legends, fascia text + owl, LED labels, rear plate, labels,
# Cumana logo) is drawn from fonts and simple vector shapes in a throwaway
# Workbench scene and rendered to an RGBA PNG in textures/. No photo pixels.
ATL = bpy.data.scenes.new("_atlas")
ATL.render.engine = "BLENDER_WORKBENCH"
ATL.display.shading.light = "FLAT"
ATL.display.shading.color_type = "OBJECT"
ATL.display.render_aa = "32"
ATL.render.film_transparent = True
ATL.view_settings.view_transform = "Standard"
ATL.view_settings.look = "None"
ATL.view_settings.exposure = 0.0
ATL.view_settings.gamma = 1.0
ATL.render.image_settings.file_format = "PNG"
ATL.render.image_settings.color_mode = "RGBA"
ATL.render.resolution_percentage = 100
_acam = bpy.data.objects.new("_atlas_cam", bpy.data.cameras.new("_atlas_cam"))
_acam.data.type = "ORTHO"
ATL.collection.objects.link(_acam)
ATL.camera = _acam

def _atl_ob(name, data, coll, col):
    ob = bpy.data.objects.new(name, data)
    coll.objects.link(ob)
    ob.color = srgb(col)
    return ob

def a_poly(coll, pts, col):
    bm = bmesh.new()
    bm.faces.new([bm.verts.new((x * M, y * M, 0)) for x, y in pts])
    return _atl_ob("poly", bm_to_mesh(bm, "a_poly"), coll, col)

def a_rect(coll, x0, y0, x1, y1, col, z=0.0):
    ob = a_poly(coll, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], col)
    ob.location.z = z * M
    return ob

def a_disc(coll, x, y, r, col, seg=20, z=0.0):
    ob = a_poly(coll, [(x + r * math.cos(2 * math.pi * i / seg), y + r * math.sin(2 * math.pi * i / seg))
                       for i in range(seg)], col)
    ob.location.z = z * M
    return ob

def a_arc(coll, x, y, r0, r1, a0, a1, col, seg=32):
    bm = bmesh.new()
    n = max(4, int(seg * abs(a1 - a0) / 360))
    o = [bm.verts.new(((x + r1 * math.cos(math.radians(a0 + (a1 - a0) * i / n))) * M,
                       (y + r1 * math.sin(math.radians(a0 + (a1 - a0) * i / n))) * M, 0)) for i in range(n + 1)]
    inn = [bm.verts.new(((x + r0 * math.cos(math.radians(a0 + (a1 - a0) * i / n))) * M,
                         (y + r0 * math.sin(math.radians(a0 + (a1 - a0) * i / n))) * M, 0)) for i in range(n + 1)]
    for i in range(n):
        bm.faces.new((inn[i], inn[i + 1], o[i + 1], o[i]))
    return _atl_ob("arc", bm_to_mesh(bm, "a_arc"), coll, col)

def a_text(coll, s, x, y, cap, col, font=None, align="CENTER", small_caps=False, shear=0.0,
           bold=0.0, fit_w=None, valign="caps", spacing=1.0, line_gap=1.0, z=0.0, exact=False):
    """Text with its cap-height = `cap` mm (true, CAP_TRUE). y is the vertical centre of
    the caps (valign 'caps') or the baseline ('base'). fit_w squeezes/stretches to width.
    `exact` is kept for old call sites and has no effect."""
    font = font or FONT_SANS
    cu = bpy.data.curves.new("a_text", "FONT")
    cu.font = font
    cu.body = s
    cu.size = cap / CAP_TRUE[font.name] * M
    cu.align_x = align
    cu.align_y = "BOTTOM_BASELINE"
    cu.shear = shear
    cu.offset = bold * M
    cu.space_character = spacing
    cu.space_line = line_gap
    cu.resolution_u = 4
    if small_caps:
        cu.small_caps_scale = 0.78
        for i, ch in enumerate(s):
            if ch.islower():
                cu.body_format[i].use_small_caps = True
    ob = _atl_ob("text", cu, coll, col)
    ob.location = (x * M, (y - (cap / 2 if valign == "caps" else 0)) * M, z * M)
    if fit_w:
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        me = ob.evaluated_get(dg).to_mesh()
        xs = [v.co.x for v in me.vertices]
        w = (max(xs) - min(xs)) / M if xs else 1
        ob.evaluated_get(dg).to_mesh_clear()
        ob.scale.x = fit_w / w
        print("FITW", repr(s[:24]), "cap", cap, "natural", round(w, 1), "->", fit_w, "scale", round(ob.scale.x, 3))
    return ob

def text_bbox(ob):
    """(x0, y0, x1, y1) in atlas mm of an atlas text object, after its scale."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    L, S = ob.location, ob.scale     # atlas objects live in the _atlas scene: matrix_world is stale
    pts = [Vector((L.x + S.x * v.co.x, L.y + S.y * v.co.y, 0)) for v in me.vertices]
    ev.to_mesh_clear()
    if not pts:
        return None
    return (min(p.x for p in pts) / M, min(p.y for p in pts) / M, max(p.x for p in pts) / M, max(p.y for p in pts) / M)

def render_atlas(name, w_mm, h_mm, ppm, build):
    coll = bpy.data.collections.new("_atl_" + name)
    ATL.collection.children.link(coll)
    build(coll)
    boxes = [(o.data.body, text_bbox(o)) for o in coll.objects if o.type == "FONT"]
    boxes = [(t, b) for t, b in boxes if b]
    for t, b in boxes:
        if b[0] < -0.01 or b[1] < -0.01 or b[2] > w_mm + 0.01 or b[3] > h_mm + 0.01:
            print("ATLAS_TEXT_OOB", name, repr(t), [round(v, 2) for v in b])
    if name != "bbc_key_legends":
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                a, b = boxes[i][1], boxes[j][1]
                if min(a[2], b[2]) - max(a[0], b[0]) > 0.05 and min(a[3], b[3]) - max(a[1], b[1]) > 0.05:
                    print("ATLAS_TEXT_OVERLAP", name, repr(boxes[i][0]), repr(boxes[j][0]))
    _acam.data.ortho_scale = max(w_mm, h_mm) * M
    _acam.location = (w_mm / 2 * M, h_mm / 2 * M, 1.0)
    ATL.render.resolution_x = int(round(w_mm * ppm))
    ATL.render.resolution_y = int(round(h_mm * ppm))
    ATL.render.filepath = os.path.join(TEX, name + ".png")
    bpy.ops.render.render(write_still=True, scene=ATL.name)
    for o in list(coll.objects):
        d = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if d and d.users == 0:
            (bpy.data.curves if isinstance(d, bpy.types.Curve) else bpy.data.meshes).remove(d)
    bpy.data.collections.remove(coll)
    print("ATLAS", name, ATL.render.resolution_x, ATL.render.resolution_y)

CREAM = "#e6e0cf"      # key legends (brief s4)
PRINT_W = "#e8e8e8"    # rear plate / labels white (brief s6)
FASCIA_INK = "#ddd8c8" # fascia print (light on dark, I25/I26 crops)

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
# Back edge v=170 (draft compromise, see NOTES). Plain rectangle (I25).
REC_U0, REC_U1, REC_V0, REC_V1, REC_W = X0 + 25, X1 - 21, 15.0, 170.0, -3.0
cutter("cut_recess", box_mesh("cut_recess", REC_U0, REC_U1, REC_V0, REC_V1, REC_W, 8),
       [C_CUT_CASE], top, MAT["fascia"])

# -- keyboard (brief s4)
U = 19.05
KB_VC = 80.3                      # local v of the CSV block centre (I25: 80 mm behind front edge)
KB_X_OFF = 13.0                   # brief +10 (est +/-3); I25 margins -> +13
rows_labels = [
    ["f0", "f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9", "break"],
    ["escape", "1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "minus", "caret", "backslash", "left", "right"],
    ["tab", "q", "w", "e", "r", "t", "y", "u", "i", "o", "p", "at", "bracket_left", "pound", "up", "down"],
    ["caps_lock", "ctrl", "a", "s", "d", "f", "g", "h", "j", "k", "l", "semicolon", "colon", "bracket_right", "return"],
    ["shift_lock", "shift_left", "z", "x", "c", "v", "b", "n", "m", "comma", "period", "slash", "shift_right", "delete", "copy"],
    ["space"],
]
widths = {"tab": 1.5, "shift_left": 1.5, "shift_right": 1.5, "return": 2.0, "space": 152.0 / U}
# legends read from I25/I26: ("big", ch) | ("stack", top, bottom) | ("word", s) | ("two", a, b) | ("fkey", n)
LEGEND = {"break": ("word", "BREAK"), "escape": ("word", "ESCAPE"), "tab": ("word", "TAB"),
          "ctrl": ("word", "CTRL"), "return": ("word", "RETURN"), "shift_left": ("word", "SHIFT"),
          "shift_right": ("word", "SHIFT"), "delete": ("word", "DELETE"), "copy": ("word", "COPY"),
          "caps_lock": ("two", "CAPS", "LOCK"), "shift_lock": ("two", "SHIFT", "LOCK"),
          "1": ("stack", "!", "1"), "2": ("stack", '"', "2"), "3": ("stack", "#", "3"), "4": ("stack", "$", "4"),
          "5": ("stack", "%", "5"), "6": ("stack", "&", "6"), "7": ("stack", "'", "7"), "8": ("stack", "(", "8"),
          "9": ("stack", ")", "9"), "0": ("big", "Ø"), "minus": ("stack", "=", "-"), "caret": ("stack", "~", "^"),
          "backslash": ("stack", "|", "\\"), "left": ("big", "←"), "right": ("big", "→"),
          "at": ("big", "@"), "bracket_left": ("stack", "{", "["), "pound": ("stack", "£", "_"),
          "up": ("big", "↑"), "down": ("big", "↓"), "semicolon": ("stack", "+", ";"),
          "colon": ("stack", "*", ":"), "bracket_right": ("stack", "}", "]"), "comma": ("stack", "<", ","),
          "period": ("stack", ">", "."), "slash": ("stack", "?", "/"), "space": None}
for ch in "qwertyuiopasdfghjklzxcvbnm":
    LEGEND[ch] = ("big", ch.upper())
for n in range(10):
    LEGEND["f%d" % n] = ("fkey", n)

with open(os.path.join(REF, "extracted", "dbhq_bbc-keyboard_key_centres_mm.csv")) as f:
    rows = {}
    for r in csv.DictReader(f):
        rows.setdefault(float(r["y_mm"]), []).append(float(r["x_mm"]))
row_ys = sorted(rows)
assert [len(rows[y]) for y in row_ys] == [11, 16, 16, 15, 15, 1], [len(rows[y]) for y in row_ys]

CAP_BASE_W, CAP_H, CAP_W0 = 17.5, 12.0, -6.0   # est: cap footprint, height, base below lid plane
CAP_TOP_D = 13.5
# key legend atlas: 256 x 256 mm "world", cells 16 mm, 12 px/mm -> 3072 px
KA_S, KA_CELL, KA_PPM = 256.0, 16.0, 12.0
# plain regions for cap sides (bottom row, never used by legends): black caps / red caps, so a
# base-colour bake into this layout keeps each colour separate
KA_SIDE = (1.0, 1.0, 15.0, 15.0)
KA_SIDE_RED = (17.0, 1.0, 31.0, 15.0)

key_specs = []   # (label, u, v, width_u, red, cell_centre)
_cx, _cy = 0.0, KA_S - KA_CELL      # fill atlas rows from the top
for ri, y in enumerate(row_ys):
    xs = sorted(rows[y])
    for x, lab in zip(xs, rows_labels[ri]):
        wu = widths.get(lab, 1.0)
        ncell = max(1, math.ceil((wu * U - 1.55 - 4.0 + 1.0) / KA_CELL))
        if _cx + ncell * KA_CELL > KA_S:
            _cx, _cy = 0.0, _cy - KA_CELL
        cc = (_cx + ncell * KA_CELL / 2, _cy + KA_CELL / 2)
        _cx += ncell * KA_CELL
        red = lab.startswith("f") and lab[1:].isdigit()
        key_specs.append((lab, x - 221.46 + KB_X_OFF, KB_VC - (y - 168.275), wu, red, cc))
assert _cy >= KA_SIDE[3], "key atlas overflows into side region"

# legend sizes (true cap heights, mm). I25 (near-ortho, 4.6 px/mm): letters E/Q/A cap
# 5.1 mm on a ~11.4 mm top face (45%); stacked glyphs ~4.3 mm with centres 6.1 mm apart
# (the pair spans ~90% of the top); words in small caps across most of the cap width.
KL_BIG, KL_STACK, KL_STACK_DY, KL_WORD, KL_FKEY, KL_FSUB = 5.6, 3.9, 2.75, 2.5, 5.4, 2.8
KL_TALL = {"|": 0.62, ";": 0.9, ",": 0.9, "[": 0.9, "]": 0.9, "_": 0.9, "$": 0.92, "\\": 0.92, "/": 0.92}   # glyphs that reach past the cap line
KL_X = 1.08            # the original face is wider than Inter: letters/digits stretched 8%

def key_top_flat(lab):
    """Flat top face (w, d) in mm of a keycap, inside its 0.7 mm top bevel."""
    wu = widths.get(lab, 1.0)
    if wu > 4:
        return wu * U - 1.5 - 3 - 1.6, 14.5 - 1.6
    return wu * U - 1.55 - 4.0 - 1.4, CAP_TOP_D - 1.4

def _fit_max(ob, max_w):
    b = text_bbox(ob)
    if b and b[2] - b[0] > max_w:
        ob.scale.x *= max_w / (b[2] - b[0])
    return ob

def build_key_atlas(coll):
    bad = []
    for lab, u, v, wu, red, (cx, cy) in key_specs:
        lg = LEGEND[lab]
        if not lg:
            continue
        kind = lg[0]
        fw, fd = key_top_flat(lab)
        obs = []
        if kind == "big":
            ob = a_text(coll, lg[1], cx, cy, KL_BIG, CREAM, bold=0.06)
            ob.scale.x = KL_X
            obs.append(ob)
        elif kind == "stack":
            for t, dy in ((lg[1], KL_STACK_DY), (lg[2], -KL_STACK_DY)):
                ob = a_text(coll, t, cx, cy + dy, KL_STACK * KL_TALL.get(t, 1.0), CREAM, bold=0.05)
                ob.scale.x = KL_X
                obs.append(ob)
        elif kind == "word":
            obs.append(_fit_max(a_text(coll, lg[1], cx, cy, KL_WORD, CREAM, bold=0.05), 0.8 * fw))
        elif kind == "two":
            for t, dy in ((lg[1], 1.85), (lg[2], -1.85)):
                obs.append(_fit_max(a_text(coll, t, cx, cy + dy, KL_WORD, CREAM, bold=0.05), 0.8 * fw))
        elif kind == "fkey":   # italic f with subscript digit (I25)
            obs.append(a_text(coll, "f", cx - 1.1, cy - 2.6, KL_FKEY, CREAM, font=FONT_ITAL, valign="base", bold=0.03))
            obs.append(a_text(coll, "Ø" if lg[1] == 0 else str(lg[1]), cx + 1.0, cy - 3.6, KL_FSUB, CREAM,
                              align="LEFT", valign="base", shear=0.2, bold=0.03))
        # every legend must sit on the flat top (0.5 mm margin), never on the bevel/sides
        for ob in obs:
            b = text_bbox(ob)
            if b and (b[0] < cx - fw / 2 + 0.5 or b[2] > cx + fw / 2 - 0.5 or b[1] < cy - fd / 2 + 0.5 or b[3] > cy + fd / 2 - 0.5):
                bad.append((lab, ob.data.body, [round(b[0] - cx, 2), round(b[1] - cy, 2), round(b[2] - cx, 2), round(b[3] - cy, 2)]))
    print("KEY_LEGEND_OVERFLOW", len(bad), bad[:12])
render_atlas("bbc_key_legends", KA_S, KA_S, KA_PPM, build_key_atlas)

def key_mesh(lab, wu, red, cc):
    if wu > 4:
        bw = wu * U - 1.5
        bm = tapered_cap_bm(bw, CAP_BASE_W, bw - 3, 14.5, 9.0, 0.8)
        h = 9.0
    else:
        bw = wu * U - 1.55
        bm = tapered_cap_bm(bw, CAP_BASE_W, bw - 4.0, CAP_TOP_D, CAP_H)
        h = CAP_H
    uvl = bm.loops.layers.uv.new("UVMap")
    for fc in bm.faces:
        is_top = all(v.co.z > (h - 1.0) * M for v in fc.verts)
        for lp in fc.loops:
            if is_top:
                lp[uvl].uv = ((cc[0] + lp.vert.co.x / M) / KA_S, (cc[1] + lp.vert.co.y / M) / KA_S)
            else:   # cap sides share one plain region per cap colour
                SR = KA_SIDE_RED if red else KA_SIDE
                t = (lp.vert.co.z / M) / h
                s = 0.5 + (lp.vert.co.x + lp.vert.co.y) / M / (2 * 40.0)
                lp[uvl].uv = ((SR[0] + (SR[2] - SR[0]) * min(max(s, 0), 1)) / KA_S,
                              (SR[1] + (SR[3] - SR[1]) * t) / KA_S)
    me = bm_to_mesh(bm, "bbc_key_" + lab)
    me.materials.append(MAT["key_red"] if red else MAT["key_black"])
    return me

add_print(MAT["key_black"], "bbc_key_legends", uv="UVMap")
add_print(MAT["key_red"], "bbc_key_legends", uv="UVMap")

kb = empty("bbc_keyboard", C_BBC, top)
n_keys = 0
row_spans = {}
for lab, u, v, wu, red, cc in key_specs:
    mk_obj("bbc_key_" + lab, key_mesh(lab, wu, red, cc), C_BBC, kb, loc=(u, v, CAP_W0))
    row_spans.setdefault(round(v, 3), []).append((u - wu * U / 2, u + wu * U / 2))
    n_keys += 1
assert n_keys == 74, n_keys

# key opening: stepped outline as in the S35 exploded view (9-2): f-row notch at
# the back, BREAK/arrow step at back right, row 3 -> row 4 step at the right,
# spacebar notch at the front. Rows 2-3 and 4-5 are each one box (no jaggies).
_vs = sorted(row_spans, reverse=True)          # back (f row) -> front (space)
def _span(vlist):
    s = [p for vv in vlist for p in row_spans[vv]]
    return min(p[0] for p in s), max(p[1] for p in s)
_m = 0.8
for nm, vl in (("frow", [_vs[0]]), ("rows23", _vs[1:3]), ("rows45", _vs[3:5]), ("space", [_vs[5]])):
    u0, u1 = _span(vl)
    cutter("cut_keywell_" + nm, box_mesh("cut_keywell_" + nm, u0 - _m, u1 + _m, min(vl) - U / 2 - _m,
           max(vl) + U / 2 + _m, -12.0, -2.0), [C_CUT_CASE], top, MAT["well"])

# -- fascia strip (clear strip over dark grey, print behind), vents at its left end
STRIP_U0, STRIP_U1 = REC_U0 + 0.5, REC_U1 - 0.5
STRIP_V0, STRIP_V1 = 139.0, REC_V1 - 0.5
CLR_W0, CLR_W1 = -1.6, 3.5          # 0.2 mm above the print layer's top (no coplanar faces)
vent_uc = REC_U0 + 3 + 26.5
vent_vc = (STRIP_V0 + STRIP_V1) / 2
VENT_U1 = vent_uc + 27.0
C_CUT_VENT_CLR = new_coll("bbc_cut_vents_clear", C_CUT)
# light-grey vent insert at the left end (I25 / Front_Restored: ribbed light insert
# carrying the 7 slots), then the dark clear strip to its right (0.4 mm gap)
vins = box("bbc_vent_insert", (STRIP_U0, VENT_U1, STRIP_V0, STRIP_V1, -3.6, -1.8), C_BBC, top, MAT["vent_insert"])
add_bool(vins, C_CUT_VENT, "vents")
strip = box("bbc_fascia_strip", (VENT_U1 + 0.4, STRIP_U1, STRIP_V0, STRIP_V1, -3.6, -1.8), C_BBC, top, MAT["strip"])
for i in range(7):
    uc = vent_uc + (i - 3) * 7.0
    cutter("cut_vent_%d" % (i + 1), box_mesh("cut_vent_%d" % (i + 1), uc - 1.5, uc + 1.5, vent_vc - 10, vent_vc + 10, -16, 2),
           [C_CUT_CASE], top, MAT["vent"])
    # insert + clear cover get the slot 0.2 mm wider each side, so their slot walls never
    # share a plane with the case's (the insert sits 0.6 mm into the case)
    cutter("cut_vent_ins_%d" % (i + 1), box_mesh("cut_vent_ins_%d" % (i + 1), uc - 1.7, uc + 1.7, vent_vc - 10.2, vent_vc + 10.2,
           -16, CLR_W1 + 2), [C_CUT_VENT], top, MAT["vent"])
    # same slots through the clear cover, but its slot walls stay clear plastic
    cutter("cut_vent_clr_%d" % (i + 1), box_mesh("cut_vent_clr_%d" % (i + 1), uc - 1.7, uc + 1.7, vent_vc - 10.2, vent_vc + 10.2,
           -16, CLR_W1 + 2), [C_CUT_VENT_CLR], top, MAT["clear"])

# clear perspex cover over the whole strip (print layer + vent insert stay opaque below
# it). Stands proud of the lid surface by CLR_W1 (estimate: I25 / left views show a
# raised clear bar with a bright top edge; height not measurable from the photos).
clr = box("bbc_fascia_clear", (STRIP_U0, STRIP_U1, STRIP_V0, STRIP_V1, CLR_W0, CLR_W1), C_BBC, top, MAT["clear"])
bvf = clr.modifiers.new("bevel", "BEVEL"); bvf.width = 1.0 * M; bvf.segments = 3
bvf.limit_method = "ANGLE"; bvf.angle_limit = math.radians(30)
add_bool(clr, C_CUT_VENT_CLR, "vents")

# owl: our own rebuild from the dot grid (checkerboard, 17 x 21 cells), centres
# extracted once from the reference SVG and snapped to the grid; the SVG itself
# is not read or shipped (M4). (col, row), row 0 = bottom.
OWL_DOTS = [(0, 10), (0, 12), (0, 14), (0, 16), (0, 18), (0, 20), (1, 1), (1, 9), (1, 11), (1, 13), (1, 15), (1, 19),
            (2, 8), (2, 10), (2, 12), (2, 14), (2, 20), (3, 1), (3, 7), (3, 9), (3, 11), (3, 13), (3, 17), (4, 6),
            (4, 8), (4, 10), (4, 12), (4, 16), (4, 18), (4, 20), (5, 1), (5, 5), (5, 7), (5, 9), (5, 11), (5, 17),
            (6, 2), (6, 4), (6, 6), (6, 8), (6, 10), (6, 12), (6, 20), (7, 1), (7, 3), (7, 5), (7, 7), (7, 9),
            (7, 11), (7, 15), (7, 19), (8, 4), (8, 6), (8, 8), (8, 10), (8, 12), (8, 14), (8, 18), (8, 20), (9, 1),
            (9, 5), (9, 7), (9, 15), (9, 19), (10, 2), (10, 4), (10, 6), (10, 12), (10, 20), (11, 1), (11, 3),
            (11, 5), (11, 17), (12, 4), (12, 12), (12, 16), (12, 18), (12, 20), (13, 3), (13, 13), (13, 17),
            (14, 2), (14, 14), (14, 20), (15, 1), (15, 15), (15, 19), (16, 0), (16, 2), (16, 4), (16, 6), (16, 8),
            (16, 10), (16, 12), (16, 14), (16, 16), (16, 18), (16, 20)]
assert len(OWL_DOTS) == 98
# I25 native crop: owl u 153.7..168.7, 4.3..21.9 mm from the strip's back edge.
OWL_P = 0.834                  # grid pitch, mm (owl ~14.3 x 17.6)
OWL_DOT_D = 1.1 * OWL_P        # separate dots with small gaps (photos)
OWL_UC, OWL_VC = 161.2, STRIP_V1 - 13.1
FASCIA_PPM = 10.0

def build_fascia(coll):
    ox, oy = -STRIP_U0, -STRIP_V0    # strip local -> atlas mm
    # I25 native crop: both lines u 91..152, centres 6.5 and 20.9 mm from the back edge
    a_text(coll, "British Broadcasting Corporation", 152.0 + ox, STRIP_V1 - 6.5 + oy, 2.2, FASCIA_INK,
           font=FONT_SERIF, align="RIGHT", small_caps=True, fit_w=60.0)
    a_text(coll, "Microcomputer System", 152.0 + ox, STRIP_V1 - 20.9 + oy, 3.2, FASCIA_INK,
           font=FONT_SERIF, align="RIGHT", small_caps=True, fit_w=61.0)
    for c, r in OWL_DOTS:
        a_disc(coll, OWL_UC + (c - 8) * OWL_P + ox, OWL_VC + (r - 10) * OWL_P + oy, OWL_DOT_D / 2, FASCIA_INK, 12)
render_atlas("bbc_fascia_print", STRIP_U1 - STRIP_U0, STRIP_V1 - STRIP_V0, FASCIA_PPM, build_fascia)
add_print(MAT["strip"], "bbc_fascia_print")

# -- ribbed block beside ESCAPE (brief s5): 22 W x 52 D x 4 H, raised + ribbed
bm = bmesh.new()
RB_U, RB_V = -163.5, 93.3
box_bm(bm, RB_U - 11, RB_U + 11, RB_V - 26, RB_V + 26, -3.5, 1.0)
for k in range(6):
    uc = RB_U - 8.75 + k * 3.5
    box_bm(bm, uc - 0.8, uc + 0.8, RB_V - 24, RB_V + 24, 0.7, 2.0)
rib = mk_obj("bbc_rib_block", bm_to_mesh(bm, "bbc_rib_block"), C_BBC, top, material=MAT["rib"])

# -- LEDs (brief s2): X -131.7/-111.4/-91.0, 27 mm behind front edge, 3 mm red domes
LEDS = (("cassette_motor", -131.7, ("cassette", "motor")), ("caps_lock", -111.4, ("caps", "lock")),
        ("shift_lock", -91.0, ("shift", "lock")))
LED_V = 27.0
for nm, u, _ in LEDS:
    me = dome_mesh("bbc_led_" + nm, 1.6, 1.8, 16)
    me.materials.append(led_mat("bbc_led_%s_mat" % nm))
    mk_obj("bbc_led_" + nm, me, C_BBC, top, loc=(u, LED_V, REC_W - 0.4))

# LED legends on the recess floor (I25 crop: lines 10.8 / 7.1 mm behind the LED,
# lowercase sans, "cassette" ~16 mm wide)
LEDP = (-150.0, LED_V + 3.0, -72.0, LED_V + 15.0)   # print rect on the recess floor (u0, v0, u1, v1)
def build_led_labels(coll):
    # x-height ~2.0 mm -> cap 2.66 (Inter); "cassette" fitted to 16 mm, same x-scale for all
    obs, k = [], 1.0
    for nm, u, (l1, l2) in LEDS:
        for txt, dv in ((l1, 10.8), (l2, 7.1)):
            ob = a_text(coll, txt, u - LEDP[0], LED_V + dv - LEDP[1] - 0.35, 2.66, PRINT_W,
                        fit_w=16.0 if txt == "cassette" else None)
            if txt == "cassette":
                k = ob.scale.x
            obs.append(ob)
    for ob in obs:
        ob.scale.x = k
render_atlas("bbc_led_labels", LEDP[2] - LEDP[0], LEDP[3] - LEDP[1], 20.0, build_led_labels)
add_print(MAT["fascia"], "bbc_led_labels")

# -- rear plate (brief s5): X = 207.5 - d, recessed black plate + mains panel
def X(d):
    return W / 2 - d
REAR_POCKET = 3.0
PLATE = (15.0, 308.0, 10.0, 53.0)      # d0, d1, z0, z1
MAINS = (337.0, 400.0, 10.0, 47.0)
cutter("cut_rear_plate", box_mesh("cut_rear_plate", X(PLATE[1]), X(PLATE[0]), Y1 - REAR_POCKET, Y1 + 5, PLATE[2], PLATE[3]),
       [C_CUT_CASE], bbc, MAT["rear"])
cutter("cut_mains_panel", box_mesh("cut_mains_panel", X(MAINS[1]), X(MAINS[0]), Y1 - REAR_POCKET, Y1 + 5, MAINS[2], MAINS[3]),
       [C_CUT_CASE], bbc, MAT["mains"])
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

# rear plate print. Positions, cap heights and line widths measured on the frontal
# wc_BBC_Micro_rear.jpeg (1920 px, case 88..1772 px = 415 mm -> 4.06 px/mm across,
# plate top y530 = z 53, 4.3 px/mm down); wording from the oblique rear_ports photo.
#   port labels: lowercase/regular sans, cap ~2.2 mm, centres z 34.4
#   "Designed by" (regular) d 68.2..91, "Acorn Computers Limited, Cambridge, England"
#   (bold, wide) d 91.6..198.8, "(c)1981 Registered design." d 203..252, caps centre z 40.9
#   (cap heights below are true mm, exact=True; the original bold face is wider than Inter,
#    so that line is stretched up to 1.3x to keep the measured 107 mm span)
REAR_PPM = 20.0
def fit_clamped(ob, target_w, lo=0.88, hi=1.15):
    """Scale x towards a measured width, but never distort the font beyond lo..hi."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()                      # unscaled glyph outline, like a_text(fit_w=...)
    xs = [v.co.x for v in me.vertices]
    w = (max(xs) - min(xs)) / M if xs else 0.0
    ev.to_mesh_clear()
    ob.scale.x = min(max(target_w / w, lo), hi) if w else 1.0
    print("FIT", repr(ob.data.body[:24]), round(w, 1), "->", target_w, "scale", round(ob.scale.x, 3))
    return ob

def build_rear_plate(coll):
    def P(d, z):
        return d - PLATE[0], z - PLATE[2]
    for txt, d, w in (("UHF out", 41.1, 8.6), ("video out", 72.7, 11.8), ("RGB", 102.7, 7.6),
                      ("RS423", 121.2, 10.3), ("cassette", 142.1, 15.5), ("analogue in", 211.1, 22.0),
                      ("econet", 282.5, 12.3)):
        fit_clamped(a_text(coll, txt, *P(d, 34.4), 2.2, PRINT_W, bold=0.02, exact=True), w, lo=0.85, hi=1.15)
    x, y = P(68.2, 40.9)
    fit_clamped(a_text(coll, "Designed by", x, y, 2.6, PRINT_W, align="LEFT", bold=0.025, exact=True), 91.0 - 68.2 - 1.2)
    x2, _ = P(91.6, 40.9)
    t2 = a_text(coll, "Acorn Computers Limited, Cambridge, England", x2, y, 2.7, PRINT_W, align="LEFT", bold=0.1, exact=True)
    fit_clamped(t2, 198.8 - 91.6, lo=0.9, hi=1.3)       # the original bold face is a wide grotesque
    x3, _ = P(203.0, 40.9)
    fit_clamped(a_text(coll, "\u00a91981 Registered design.", x3, y, 2.6, PRINT_W, align="LEFT", bold=0.025, exact=True), 252.2 - 203.0)
render_atlas("bbc_rear_plate_print", PLATE[1] - PLATE[0], PLATE[3] - PLATE[2], REAR_PPM, build_rear_plate)
add_print(MAT["rear"], "bbc_rear_plate_print")

SW_D, SW_Z = 349.0, 23.0          # rocker centre (d) and pivot height; the switch itself is built below
MAINS_LBL_D = 364.5               # label axis: 6.5 mm beside the housing edge
def build_mains(coll):
    def P(d, z):
        return d - MAINS[0], z - MAINS[2]
    x0, y0 = P(339, 41); x1, y1 = P(398, 46)
    a_rect(coll, x0, y0, x1, y1, "#3c3c3e")        # rating label: blank area (not legible, brief s5)
    # centred on the rocker's two halves (rocker z 13..33, pivot z 23 -> halves centred
    # z 28 / 18), both on one vertical axis just beside the switch housing (d 340..358)
    a_text(coll, "On", *P(MAINS_LBL_D, SW_Z + 5.0), 2.7, PRINT_W, bold=0.03)
    a_text(coll, "Off", *P(MAINS_LBL_D, SW_Z - 5.0), 2.7, PRINT_W, bold=0.03)
render_atlas("bbc_mains_panel_print", MAINS[1] - MAINS[0], MAINS[3] - MAINS[2], REAR_PPM, build_mains)
add_print(MAT["mains"], "bbc_mains_panel_print")

# sockets ---------------------------------------------------------------
C_CUT_PINS = new_coll("bbc_cut_pins", C_CUT)
mk_obj("bbc_port_uhf_out", cyl_mesh("bbc_port_uhf_out", 3.4, PLATE_Y - 6, PLATE_Y + 2.5), C_BBC, bbc,
       loc=(X(45), 0, PORT_Z), material=MAT["metal"])

# BNC video out: hex nut on the plate, hollow bayonet sleeve, two studs, PTFE insulator
bm = bmesh.new()
cyl_bm(bm, 6.4, PLATE_Y - 0.3, PLATE_Y + 2.5, seg=6)                    # nut (6.4 mm corner radius)
tube_bm(bm, 4.8, 4.05, PLATE_Y - 6, PLATE_Y + 11, seg=24)             # sleeve
for sx in (-1, 1):                                                      # bayonet studs
    bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.8 * M, radius2=0.8 * M, depth=2.0 * M,
                          matrix=Matrix.Translation((sx * 5.4 * M, (PLATE_Y + 8.8) * M, 0)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
bnc = mk_obj("bbc_port_video_out", bm_to_mesh(bm, "bbc_port_video_out"), C_BBC, bbc, loc=(X(74), 0, PORT_Z),
             material=MAT["metal"])
bm = bmesh.new()
cyl_bm(bm, 4.4, PLATE_Y - 4, PLATE_Y + 8.0, seg=24)   # outer face buried in the sleeve wall (4.05..4.8)
ins = mk_obj("bbc_port_video_out_insulator", bm_to_mesh(bm, "bbc_port_video_out_insulator"), C_BBC, bnc,
             material=MAT["bnc_ins"])
C_CUT_BNC = new_coll("bbc_cut_bnc", C_CUT_PINS)
cutter("cut_bnc_centre", cyl_mesh("cut_bnc_centre", 0.75, PLATE_Y + 5.0, PLATE_Y + 9.0, 12), [C_CUT_BNC], bnc, MAT["port"])
add_bool(ins, C_CUT_BNC, "centre")

# DIN sockets: metal shield ring + insert with real pin holes and a key notch
DIN_R = 3.5
PIN_PATTERNS = {   # (x, z) offsets, mm; key notch at the top
    "rgb": [(DIN_R * math.sin(math.radians(a)), DIN_R * math.cos(math.radians(a))) for a in (60, 120, 180, 240, 300)] + [(0, 0)],
    "rs423": [(0, 0), (-2.6, 1.4), (2.6, 1.4), (-2.6, -1.9), (2.6, -1.9)],          # 5-pin 'domino'
    "cassette": [(DIN_R * math.sin(math.radians(a)), DIN_R * math.cos(math.radians(a)))
                 for a in (67.5, 112.5, 157.5, 202.5, 247.5, 292.5)] + [(0, 0)],    # 7-pin
}
for nm, d in (("rgb", 104), ("rs423", 123), ("cassette", 142)):
    bm = bmesh.new()
    cyl_bm(bm, 6.9, PLATE_Y - 10, PLATE_Y - 4, seg=24)                      # insert, face at PLATE_Y-4
    tube_bm(bm, 7.8, 7.0, PLATE_Y - 9, PLATE_Y - 0.6, seg=24)              # shield ring inside the 16 mm hole
    me = bm_to_mesh(bm, "bbc_port_" + nm)
    me.materials.append(MAT["din"]); me.materials.append(MAT["metal"])
    for p in me.polygons:   # ring faces -> metal
        c = p.center
        if math.hypot(c.x, c.z) > 6.95 * M:
            p.material_index = 1
    din = mk_obj("bbc_port_" + nm, me, C_BBC, bbc, loc=(X(d), 0, PORT_Z))
    cc = new_coll("bbc_cut_pins_" + nm, C_CUT_PINS)
    for k, (px, pz) in enumerate(PIN_PATTERNS[nm]):
        bm = bmesh.new()
        cyl_bm(bm, 0.6, PLATE_Y - 7, PLATE_Y - 3, seg=8, c=(px, pz))
        cutter("cut_pin_%s_%d" % (nm, k), bm_to_mesh(bm, "cut_pin_%s_%d" % (nm, k)), [cc], din, MAT["port"])
    cutter("cut_key_%s" % nm, box_mesh("cut_key_%s" % nm, -1.0, 1.0, PLATE_Y - 6, PLATE_Y - 3, 5.4, 7.5), [cc], din, MAT["port"])
    add_bool(din, cc, "pins")

bm = bmesh.new()
box_bm(bm, -20.5, 20.5, -0.6, 0.6, -6.5, 6.5)                 # flange on the plate
vs = box_bm(bm, -15.5, 15.5, 0.0, 3.5, -4.8, 4.8)             # D shell
for v in vs:      # taper the D (wider at the top)
    if v.co.z < 0:
        v.co.x *= 0.82
an = mk_obj("bbc_port_analogue_in", bm_to_mesh(bm, "bbc_port_analogue_in"), C_BBC, bbc,
            loc=(X(212), PLATE_Y + 0.3, PORT_Z), material=MAT["metal"])
# power switch (rocker, On top / Off bottom) in the mains panel; origin = pivot
sw_x, sw_z = X(SW_D), SW_Z
box("bbc_power_switch_housing", (sw_x - 9, sw_x + 9, PLATE_Y - 2, PLATE_Y + 0.8, sw_z - 12, sw_z + 12), C_BBC, bbc, MAT["switch"])
bm = bmesh.new()
vs = box_bm(bm, -7.5, 7.5, -1.0, 3.0, -10, 10)
for v in vs:      # rocker: proud at the top half (On side)
    if v.co.y > 0:
        v.co.y = (0.6 + 2.4 * (v.co.z / M + 10) / 20) * M
psw = mk_obj("bbc_power_switch", bm_to_mesh(bm, "bbc_power_switch"), C_BBC, bbc,
             loc=(sw_x, PLATE_Y + 0.8, sw_z), material=MAT["switch"])
# mains lead exit (lead itself removed on request): hollow rubber grommet and a
# real 6.8 mm hole with a dark interior, d~385 at the bottom of the mains panel (est)
lead_x, lead_z = X(385), 17.0
bm = bmesh.new()
tube_bm(bm, 4.5, 3.0, PLATE_Y - 1, PLATE_Y + 2.5, seg=20)
mk_obj("bbc_mains_grommet", bm_to_mesh(bm, "bbc_mains_grommet"), C_BBC, bbc, loc=(lead_x, 0, lead_z), material=MAT["switch"])
cutter("cut_mains_lead_exit", cyl_mesh("cut_mains_lead_exit", 3.4, PLATE_Y - 12, PLATE_Y + 2, 20), [C_CUT_CASE], bbc,
       MAT["port"], loc=(lead_x, 0, lead_z))

# -- underside (ca_bbc_iss1_underneath.jpg). The photo is mirrored relative to a
#    front view (aux power bay = PSU side = machine left appears on the right).
#    Strip sits behind the front feet in the photo: moved back to Y0+31..46 and
#    widened to 350 mm (brief: 300 x 15 at 12 mm, est).
US = (-175.0, 175.0, Y0 + 31.0, Y0 + 46.0)
US_Z = FOOT_H + 4                                  # pocket floor
cutter("cut_underside_strip", box_mesh("cut_underside_strip", US[0], US[1], US[2], US[3], FOOT_H - 3, US_Z),
       [C_CUT_CASE], bbc, MAT["under"])
bm = bmesh.new()
for up in (5, 53, 112, 162, 219, 272, 337):        # 7 bracket screws (photo), u = from machine right
    bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=2.5 * M, radius2=2.5 * M, depth=1.2 * M,
                          matrix=Matrix.Translation(((US[1] - up) * M, (US[2] + 11.5) * M, (US_Z - 0.3) * M)))
mk_obj("bbc_underside_screws", bm_to_mesh(bm, "bbc_underside_screws"), C_BBC, bbc, material=MAT["metal"])

def build_under_strip(coll):     # atlas u = from machine right (+X) towards left, v = from strip front
    def tri(x, y, s=1.0):
        a_poly(coll, [(x - s, y - 0.8 * s), (x + s, y - 0.8 * s), (x, y + 0.9 * s)], PRINT_W)
    vy = 4.5
    a_text(coll, "tube", 24, vy, 1.9, PRINT_W, align="RIGHT")
    a_arc(coll, 27.3, vy, 1.0, 1.35, 0, 360, PRINT_W, 24)
    a_disc(coll, 27.3, vy, 0.45, PRINT_W, 10)
    for x, txt in ((70, "1MHz BUS"), (140, "user port"), (205, "printer"), (262, "disc drive")):
        tri(x, vy)
        a_text(coll, txt, x + 3.0, vy, 1.9, PRINT_W, align="LEFT")
render_atlas("bbc_underside_strip_print", US[1] - US[0], US[3] - US[2], 10.0, build_under_strip)
add_print(MAT["under"], "bbc_underside_strip_print")

# underside stickers: 0.7 mm slabs, 0.2 mm buried in the base (no coplanar faces)
WARN = (-108.0, 192.0, Y0 + 62.0, Y0 + 112.0)      # x0, x1, y0, y1 (est from the photo)
AUX = (-179.0, -118.0, Y0 + 58.0, Y0 + 82.0)
box("bbc_label_warning", (WARN[0], WARN[1], WARN[2], WARN[3], FOOT_H - 0.5, FOOT_H + 0.2), C_BBC, bbc, MAT["label_warn"])
box("bbc_label_aux", (AUX[0], AUX[1], AUX[2], AUX[3], FOOT_H - 0.5, FOOT_H + 0.2), C_BBC, bbc, MAT["label_aux"])

def build_warning(coll):          # u from machine right, v from front edge of the label
    w, h = WARN[1] - WARN[0], WARN[3] - WARN[2]
    a_text(coll, "serial number", 22, 37.0, 1.6, PRINT_W)
    a_rect(coll, 6, 26, 40, 33, "#efefe8")
    a_text(coll, "warning", 50, 44.0, 2.6, PRINT_W, align="LEFT", bold=0.08)
    for i, s in enumerate(("This product must have sufficient ventilation",
                           "around the base grille and at the rear.")):
        a_text(coll, s, 50, 39.6 - i * 3.0, 1.6, PRINT_W, align="LEFT")
    a_text(coll, "caution", 50, 31.0, 2.6, PRINT_W, align="LEFT", bold=0.08)
    for i, s in enumerate(("To prevent electric shock, do not open cabinet",
                           "cover. No user-serviceable parts inside. Refer",
                           "servicing to qualified service personnel. Modifying,",
                           "adjusting or tampering with any components",
                           "inside the computer may void the warranty.")):
        a_text(coll, s, 50, 26.6 - i * 3.0, 1.6, PRINT_W, align="LEFT")
    for i in range(9):            # small print block (not legible in the photo): thin bars
        a_rect(coll, 185, 43.5 - i * 3.0, 185 + (95 if i % 4 != 3 else 60), 44.6 - i * 3.0, "#9a9a9a")
    a_text(coll, "Industrial design by Allen Boothroyd", 185, 8.0, 1.9, PRINT_W, align="LEFT")
render_atlas("bbc_label_warning_print", WARN[1] - WARN[0], WARN[3] - WARN[2], 10.0, build_warning)
add_print(MAT["label_warn"], "bbc_label_warning_print")

def build_aux(coll):
    a_text(coll, "auxiliary power output", 4, 19.5, 1.9, PRINT_W, align="LEFT")
    for i in range(3):
        a_rect(coll, 6, 14.6 - i * 3.6, 46, 15.6 - i * 3.6, "#9a9a9a")
    a_text(coll, "Max Load Current", 4, 2.8, 1.6, PRINT_W, align="LEFT")
render_atlas("bbc_label_aux_print", AUX[1] - AUX[0], AUX[3] - AUX[2], 10.0, build_aux)
add_print(MAT["label_aux"], "bbc_label_aux_print")

# -- seam groove (lid / lower split). Front: low (z 17, front photos). Rear: just
#    above the rear plate (wc_BBC_Micro_rear.jpeg line ~2 mm over the plate top,
#    z ~55.5). Sides slope between the two (S35 9-3: lower case is a wedge).
SEAM_F, SEAM_R, SEAM_T = 16.5, 55.5, 1.0
cutter("cut_seam_front", box_mesh("cut_seam_front", X0 - 3, X1 + 3, Y0 - 3, Y0 + 0.6, SEAM_F, SEAM_F + SEAM_T),
       [C_CUT_CASE], bbc, MAT["case"])
cutter("cut_seam_rear", box_mesh("cut_seam_rear", X0 - 3, X1 + 3, Y1 - 0.6, Y1 + 3, SEAM_R, SEAM_R + SEAM_T),
       [C_CUT_CASE], bbc, MAT["case"])
def seam_side(name, xa, xb):
    bm = bmesh.new()
    ya, yb = Y0 - 3, Y1 + 3
    za = SEAM_F + (SEAM_R - SEAM_F) * (ya - Y0) / D
    zb = SEAM_F + (SEAM_R - SEAM_F) * (yb - Y0) / D
    vs = [bm.verts.new((x * M, y * M, (z + dz) * M)) for dz in (0, SEAM_T) for (y, z) in ((ya, za), (yb, zb)) for x in (xa, xb)]
    for q in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
        bm.faces.new([vs[i] for i in q])
    cutter(name, bm_to_mesh(bm, name), [C_CUT_CASE], bbc, MAT["case"])
seam_side("cut_seam_left", X0 - 3, X0 + 0.6)
seam_side("cut_seam_right", X1 - 0.6, X1 + 3)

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
C_CUT_CUM_BEZ = new_coll("cumana_cut_bezel_front", C_CUT)   # bezel: slots 0.2 mm larger than the body's
add_bool(bezel, C_CUT_CUM_BEZ, "cuts")
SLOT_Z = 36.0
LAB = (-76.0, -19.0, 9.0, 25.0)       # label rect rel. to drive centre: x0, x1, z0, z1
NB = (-31.0, -21.0, 11.0, 23.0)       # number box
for drive, cx in (("1", -80.0), ("0", 80.0)):     # drive 1 = left, drive 0 = right (I09)
    cutter("cut_cumana_slot_" + drive, box_mesh("cut_cumana_slot_" + drive, cx - 67.5, cx + 67.5, cy0 - 3, cy0 + 25,
           SLOT_Z - 3.5, SLOT_Z + 3.5), [C_CUT_CUM], cum, MAT["cum_slot"])
    cutter("cut_cumana_slot_bezel_" + drive, box_mesh("cut_cumana_slot_bezel_" + drive, cx - 67.7, cx + 67.7, cy0 - 3, cy0 + 25,
           SLOT_Z - 3.7, SLOT_Z + 3.7), [C_CUT_CUM_BEZ], cum, MAT["cum_slot"])
    # door detail (I09): central door panel and the lower-right block, both 1 mm recesses
    cutter("cut_cumana_door_" + drive, box_mesh("cut_cumana_door_" + drive, cx - 16, cx + 27, cy0 - 3, cy0 + 1.0,
           5.5, 45.5), [C_CUT_CUM_BEZ], cum, MAT["cum_door"])
    cutter("cut_cumana_block_" + drive, box_mesh("cut_cumana_block_" + drive, cx + 40, cx + 72, cy0 - 3, cy0 + 1.0,
           6.5, 27.0), [C_CUT_CUM_BEZ], cum, MAT["cum_door"])
    # slot shutter: flap 5 mm inside the slot opening
    box("cumana_shutter_" + drive, (cx - 66, cx + 66, cy0 + 5, cy0 + 6, SLOT_Z - 3.0, SLOT_Z + 3.0), C_CUM, cum, MAT["cum_door"])
    box("cumana_label_" + drive, (cx + LAB[0], cx + LAB[1], cy0 - 1.2, cy0 + 0.6, LAB[2], LAB[3]), C_CUM, cum, MAT["cum_label"])
    box("cumana_numbox_" + drive, (cx + NB[0], cx + NB[1], cy0 - 1.6, cy0 - 0.8, NB[2], NB[3]), C_CUM, cum, MAT["cum_numbox"])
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

CUM_RED, CUM_BLACK = "#c8202a", "#111111"
def build_cumana_label(coll):        # our own redraw: nested C rings + bold wordmark
    lw, lh = LAB[1] - LAB[0], LAB[3] - LAB[2]
    for k, r in enumerate((6.4, 4.7, 3.0)):
        a_arc(coll, 8.2, lh / 2, r - 1.1, r, 40, 320, ("#111111", "#3a3a3a", "#666666")[k], 40)
    a_text(coll, "CUMANA", 14.6, lh / 2, 4.8, CUM_RED, align="LEFT", bold=0.15, fit_w=27.0, spacing=0.95)
render_atlas("cumana_label_print", LAB[1] - LAB[0], LAB[3] - LAB[2], 20.0, build_cumana_label)
add_print(MAT["cum_label"], "cumana_label_print")

def build_numbox(coll):              # two cells: "1" (left drive), "0" (right drive)
    for k, dg in enumerate(("1", "0")):
        x = 5.0 + k * 10.0
        a_text(coll, "DRIVE", x, 10.2, 1.1, CUM_RED, bold=0.06)
        a_text(coll, dg, x, 4.6, 6.8, CUM_RED, bold=0.35)
render_atlas("cumana_numbox_print", 20.0, 12.0, 40.0, build_numbox)
add_print(MAT["cum_numbox"], "cumana_numbox_print")

# ---------------------------------------------------------------- Cumana rear panel
# Source: reference/images/user_cumana_rear_ref.webp (user photo, one oblique rear view;
# ~5 px/mm across, ~4.5 px/mm down). Positions below are read off that photo: local
# x = 160 - d, d = mm from the photo's left end (= machine +X end, the end away from the
# BBC). Depths/protrusions and anything hidden are estimates (single angle).
# The cream U-shaped cover (lid + sides) overhangs a black rear panel set 4 mm in.
def prism_bm(bm, pts, a0, a1, plane="XY"):
    """Closed prism from a simple 2D polygon: XY extruded along z, YZ extruded along x."""
    P = (lambda p, a: Vector((p[0], p[1], a))) if plane == "XY" else (lambda p, a: Vector((a, p[0], p[1])))
    lo = [bm.verts.new(P(p, a0) * M) for p in pts]
    hi = [bm.verts.new(P(p, a1) * M) for p in pts]
    fs = [bm.faces.new(lo[::-1]), bm.faces.new(hi)]
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        fs.append(bm.faces.new((lo[i], lo[j], hi[j], hi[i])))
    return fs

def comb_pts(x0, x1, y0, yb, y1, nf, tf):
    """Heatsink section: base plate y0..yb across x0..x1, nf fins of thickness tf to y1."""
    fx = [x0 + tf / 2 + k * (x1 - x0 - tf) / (nf - 1) for k in range(nf)]
    pts = [(x0, y0), (x1, y0)]
    for k in reversed(range(nf)):
        c = fx[k]
        if k == nf - 1:
            pts += [(x1, y1), (c - tf / 2, y1), (c - tf / 2, yb)]
        elif k == 0:
            pts += [(c + tf / 2, yb), (c + tf / 2, y1), (x0, y1)]
        else:
            pts += [(c + tf / 2, yb), (c + tf / 2, y1), (c - tf / 2, y1), (c - tf / 2, yb)]
    return pts

MAT["cum_panel"] = mat("cumana_rear_panel", "#171718", 0.6)
MAT["cum_plate"] = mat("cumana_mount_plate", "#171718", 0.6)     # same look, no print node
MAT["cum_rear_label"] = mat("cumana_rear_label", "#ecebe3", 0.5)
MAT["cum_heatsink"] = mat("cumana_heatsink", "#0f0f10", 0.45, 0.3)
MAT["cum_screw"] = mat("cumana_screw", "#8d8c88", 0.4, 1.0)
MAT["cum_grommet"] = mat("cumana_grommet", "#121212", 0.7)
MAT["cum_rocker"] = mat("cumana_power_switch_mat", "#a8140e", 0.3, emit="#ff2a10", emit_str=0.8, coat=0.6)

RP_IN, RP_LID = 4.0, 2.0                 # panel set in 4 mm under the lid/sides (est); lid ~2 mm thick (est)
PF = cy1 - RP_IN                          # panel rear face, local y
RP_Z0, RP_Z1 = CF + 0.3, CH - RP_LID + 0.3
cutter("cut_cumana_rear_recess", box_mesh("cut_cumana_rear_recess", -CW / 2 + 2, CW / 2 - 2, cy1 - 10, cy1 + 3,
       CF - 1, CH - RP_LID), [C_CUT_CUM], cum, MAT["cum_body"])     # overhang underside / inner walls stay cream
C_CUT_PANEL = new_coll("cumana_cut_panel", C_CUT)
panel = box("cumana_rear_panel", (-CW / 2 + 1.7, CW / 2 - 1.7, cy1 - 9.5, PF, RP_Z0, RP_Z1), C_CUM, cum, MAT["cum_panel"])
add_bool(panel, C_CUT_PANEL, "cuts")

# fuse holder (top, at the +X end): flange ring + screw cap with a blade slot
FU_X, FU_Z = 148.0, 39.5
bm = bmesh.new()
cyl_bm(bm, 7.4, PF - 0.3, PF + 1.4, seg=24, c=(FU_X, FU_Z))
cyl_bm(bm, 5.6, PF + 1.1, PF + 6.0, seg=24, c=(FU_X, FU_Z))
fuse = mk_obj("cumana_fuse_holder", bm_to_mesh(bm, "cumana_fuse_holder"), C_CUM, cum, material=MAT["cum_grommet"])
C_CUT_FUSE = new_coll("cumana_cut_fuse", C_CUT)
_sl = box_mesh("cut_cumana_fuse_slot", -0.6, 0.6, PF + 4.9, PF + 7, -4.2, 4.2)
_sl.transform(Matrix.Translation((FU_X * M, 0, FU_Z * M)) @ Matrix.Rotation(math.radians(-35), 4, "Y"))
cutter("cut_cumana_fuse_slot", _sl, [C_CUT_FUSE], cum, MAT["cum_grommet"])
add_bool(fuse, C_CUT_FUSE, "slot")

# illuminated rocker (red, lit in the photo): black bezel with a pocket, rocker origin
# at its pivot (turns about X). Two-plane face: lower half proud, upper half pressed.
RK_X0, RK_X1, RK_Z0, RK_Z1 = 104.5, 133.5, 12.0, 39.5
bez = box("cumana_power_switch_bezel", (RK_X0, RK_X1, PF - 0.3, PF + 2.6, RK_Z0, RK_Z1), C_CUM, cum, MAT["cum_grommet"])
C_CUT_BEZ = new_coll("cumana_cut_bezel", C_CUT)
cutter("cut_cumana_rocker_pocket", box_mesh("cut_cumana_rocker_pocket", RK_X0 + 2, RK_X1 - 2, PF + 0.6, PF + 4, RK_Z0 + 2, RK_Z1 - 2),
       [C_CUT_BEZ], cum, MAT["cum_grommet"])
add_bool(bez, C_CUT_BEZ, "pocket")
RK_PZ = (RK_Z0 + RK_Z1) / 2
bm = bmesh.new()
_hw, _hh = (RK_X1 - RK_X0) / 2 - 2.5, (RK_Z1 - RK_Z0) / 2 - 2.5
prism_bm(bm, [(-0.5, -_hh), (4.6, -_hh), (2.5, 0.0), (3.1, _hh), (-0.5, _hh)], -_hw, _hw, plane="YZ")
mk_obj("cumana_power_switch", bm_to_mesh(bm, "cumana_power_switch"), C_CUM, cum,
       loc=((RK_X0 + RK_X1) / 2, PF + 0.8, RK_PZ), material=MAT["cum_rocker"])

# white rating label (re-drawn atlas below), 0.5 mm slab sunk 0.2 mm into the panel
RL = (59.6, 104.0, 9.3, 40.8)            # x0, x1, z0, z1
box("cumana_rear_label", (RL[0], RL[1], PF - 0.2, PF + 0.3, RL[2], RL[3]), C_CUM, cum, MAT["cum_rear_label"])

# mounting plates (raised black plates the heatsinks sit beside) and the heatsinks
box("cumana_mount_plate_1", (4.5, 40.5, PF - 0.3, PF + 1.5, 3.5, 37.0), C_CUM, cum, MAT["cum_plate"])
box("cumana_mount_plate_2", (-157.7, -130.5, PF - 0.3, PF + 1.5, 3.5, 37.0), C_CUM, cum, MAT["cum_plate"])
for k, (x0, x1, nf, zt) in enumerate(((41.0, 59.0, 4, 41.0), (-12.0, 4.0, 4, 41.0), (-130.0, -105.0, 5, 40.0))):
    bm = bmesh.new()
    prism_bm(bm, comb_pts(x0, x1, PF - 0.3, PF + 2.3, PF + 15.0, nf, 1.3), 5.0, zt)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mk_obj("cumana_heatsink_%d" % (k + 1), bm_to_mesh(bm, "cumana_heatsink_%d" % (k + 1)), C_CUM, cum, material=MAT["cum_heatsink"])

# drive switches: recessed legend panel between two slide switches (one per drive,
# 80 / 40 tracks), screw above and below each switch
SWP = (-53.5, -29.5, 10.0, 38.5)          # legend recess x0, x1, z0, z1 (1 mm deep)
cutter("cut_cumana_switch_recess", box_mesh("cut_cumana_switch_recess", SWP[0], SWP[1], PF - 1.0, PF + 2, SWP[2], SWP[3]),
       [C_CUT_PANEL], cum, MAT["cum_panel"])
SW_ZC, SW_SLOT = 23.5, 6.3
for drive, sx in (("0", -25.0), ("1", -56.0)):  # drive 0 at the +X side (photo left), drive 1 towards the BBC
    cutter("cut_cumana_switch_slot_" + drive, box_mesh("cut_cumana_switch_slot_" + drive, sx - 1.5, sx + 1.5, PF - 3.5, PF + 2,
           SW_ZC - SW_SLOT, SW_ZC + SW_SLOT), [C_CUT_PANEL], cum, MAT["cum_slot"])
    bm = bmesh.new()
    box_bm(bm, -1.2, 1.2, -3.0, 2.6, 0.8, 4.8)                     # slider lever, set to '80' (+2.8 up); '40' = -2.8
    mk_obj("cumana_switch_" + drive, bm_to_mesh(bm, "cumana_switch_" + drive), C_CUM, cum,
           loc=(sx, PF, SW_ZC), material=MAT["cum_lever"])           # origin at the slot centre

# screws: pan heads with a cross recess (plates: 2 + 2, switches: 4)
C_CUT_SCREW = new_coll("cumana_cut_screws", C_CUT)
SCREWS = [(30.0, 21.7, PF + 1.5), (16.0, 21.7, PF + 1.5), (-136.0, 23.0, PF + 1.5), (-148.0, 23.0, PF + 1.5),
          (-25.0, 32.8, PF), (-25.0, 12.4, PF), (-56.0, 32.8, PF), (-56.0, 12.4, PF)]
bm = bmesh.new()
for i, (sx, sz, fy) in enumerate(SCREWS):
    cyl_bm(bm, 2.5, fy - 0.2, fy + 1.3, seg=12, c=(sx, sz))
    for rot in (0, 90):
        _c = box_mesh("cut_cumana_screw_%d_%d" % (i, rot), -0.35, 0.35, fy + 0.6, fy + 2.0, -1.6, 1.6)
        _c.transform(Matrix.Translation((sx * M, 0, sz * M)) @ Matrix.Rotation(math.radians(rot + 20), 4, "Y"))
        cutter("cut_cumana_screw_%d_%d" % (i, rot), _c, [C_CUT_SCREW], cum, MAT["cum_screw"])
scr = mk_obj("cumana_screws", bm_to_mesh(bm, "cumana_screws"), C_CUM, cum, material=MAT["cum_screw"])
add_bool(scr, C_CUT_SCREW, "recess")

# mains lead exit at the bottom of the +X end (photo). The lead itself was removed on
# request; the grommet stays as a hollow ring and the bore continues as a real dark hole
# through the panel into the body, so the exit reads as an open hole.
LD_X, LD_Z, LD_R = 145.0, 19.5, 3.0
bm = bmesh.new()
tube_bm(bm, 6.0, LD_R - 0.2, PF - 0.3, PF + 3.5, seg=24, c=(LD_X, LD_Z))
mk_obj("cumana_mains_grommet", bm_to_mesh(bm, "cumana_mains_grommet"), C_CUM, cum, material=MAT["cum_grommet"])
cutter("cut_cumana_lead_hole_panel", cyl_mesh("cut_cumana_lead_hole_panel", LD_R, PF - 7.0, PF + 1.0, 20), [C_CUT_PANEL], cum,
       MAT["cum_slot"], loc=(LD_X, 0, LD_Z))
cutter("cut_cumana_lead_hole_body", cyl_mesh("cut_cumana_lead_hole_body", LD_R, PF - 26.0, PF - 4.0, 20), [C_CUT_CUM], cum,
       MAT["cum_slot"], loc=(LD_X, 0, LD_Z))

def build_cumana_rear_label(coll):       # our own redraw of the photo's label (no photo pixels)
    lw, lh = RL[1] - RL[0], RL[3] - RL[2]
    a_arc(coll, 7.4, 23.4, 3.0, 4.7, 42, 318, CUM_BLACK, 48)              # big C
    for k in range(3):                                                    # three hatched Cs behind it
        a_arc(coll, 9.6 + 1.5 * k, 23.4, 2.9, 3.6, 50, 310, "#2a2a2a", 40)
    ob = a_text(coll, "CUMANA", 15.6, 22.7, 4.2, "#8c1c24", align="LEFT", bold=0.12, fit_w=25.5)
    a_text(coll, "®", 41.9, 25.0, 1.3, "#8c1c24", align="LEFT")
    for t, y, cap, b, sh in (("Made in Great Britain", 14.2, 1.45, 0.0, 0.0),
                             ("Telephone: Guildford (0483) 503121", 11.0, 1.45, 0.0, 0.0),
                             ("Telex 859380", 8.8, 1.45, 0.0, 0.0),
                             ("240v ~ 50 Hz", 5.1, 1.55, 0.06, 0.18),
                             ("Fuse rating T500 mA", 3.0, 1.55, 0.06, 0.18)):
        o = a_text(coll, t, 6.0, y, cap, CUM_BLACK, align="LEFT", bold=b, shear=sh)
        if t.startswith("Telephone"):
            fit_clamped(o, 36.3, lo=0.85, hi=1.15)
render_atlas("cumana_rear_label_print", RL[1] - RL[0], RL[3] - RL[2], 30.0, build_cumana_rear_label)
add_print(MAT["cum_rear_label"], "cumana_rear_label_print")

def build_cumana_switch_legend(coll):    # recess floor: darker field + "0 DRIVE 1" / "80" / "40"
    w, h = SWP[1] - SWP[0], SWP[3] - SWP[2]
    a_rect(coll, 0, 0, w, h, "#0c0c0d", z=-0.2)          # below the text (no z-fight in the atlas render)
    xc = w / 2
    a_text(coll, "0 DRIVE 1", xc, 35.7 - SWP[2], 2.5, PRINT_W, bold=0.03, fit_w=19.0)
    a_text(coll, "80", xc, 27.0 - SWP[2], 2.4, PRINT_W, bold=0.03)
    a_text(coll, "40", xc, 15.5 - SWP[2], 2.4, PRINT_W, bold=0.03)
render_atlas("cumana_rear_panel_print", SWP[1] - SWP[0], SWP[3] - SWP[2], 30.0, build_cumana_switch_legend)
add_print(MAT["cum_panel"], "cumana_rear_panel_print")

# ================================================================ DISC RIBBON CABLE
# 34-way flat ribbon (S09: "34 way ribbon cable ... inserted into the cabinet and
# secured by a cable clamp"; S27 lists the BBC's disc interface), 1.27 mm pitch ->
# 43.18 mm wide, 0.9 mm thick, grey with a red pin-1 stripe (generic IDC ribbon; no
# reference photo shows this setup's cable, so colour and routing are estimates).
# Route: IDC socket on the 'disc drive' header in the underside strip -> flat on the
# desk under the BBC, heading to the rear -> 45 deg flat fold -> along the desk behind
# both units -> 45 deg flat fold -> S-bend up into a plain cable entry slot in the
# Cumana's rear panel (no port, no label), seated in a plain clamp block.
RIB_N, RIB_P, RIB_T = 34, 1.27, 0.9
RA = RIB_N * RIB_P / 2                 # half width, 21.59
RIB_G = 0.4                            # air gap between the two layers of a fold
RIB_LIFT = 0.15                        # bottom face 0.15 mm above the desk (no coplanar face with a table at z=0)
Z1 = RIB_LIFT + RIB_T / 2              # centre height, lying on the desk
Z2 = Z1 + RIB_T + RIB_G                # centre height of the folded-over layer
CA_X, CA_Y = -133.0, Y0 + 38.5         # 'disc drive' socket, between the bracket screws, next to its label (est)
CA_L, CA_W = 48.5, 8.9                 # 34-way IDC socket body
CA_RZ = 4.05                           # ribbon centre inside the socket (between body and cover)
RIB_Y2 = 232.0                         # run behind both units (room for the 44 mm rise to the entry)
CB_FACE = Y0 + CL - RP_IN              # Cumana rear panel face, world y (135.5)
CB_LX = -131.0                         # entry, Cumana local x: top corner of the panel nearest the BBC
CB_X = W / 2 + 50 + CW / 2 + CB_LX     # (user photo: ribbon leaves at the top right seen from the rear)
CB_Z = 44.5                            # just under the lid overhang, above heatsink 3 (top z 40)
RIB_TILE = 10.0                        # print texture repeats every 10 mm along the cable

def rib_shell(bm, uvl, f, w, origin, secs):
    """One closed ribbon segment. f, w: horizontal unit vectors (forward, towards the
    red edge). secs: (sL, sR, z, slope) per section; sL/sR are the forward distances of
    the left/right edge (unequal at a diagonal fold end), slope = dz/ds."""
    Zv = Vector((0, 0, 1))
    rings, vs = [], []
    for sL, sR, z, k in secs:
        n = (-k * f + Zv).normalized()
        ring = []
        for side, sx in ((-1, sL), (1, sR)):
            c = origin + f * sx + Zv * z + w * (side * RA)
            ring.append((c - n * (RIB_T / 2), c + n * (RIB_T / 2)))
        L, Rr = ring
        rings.append([bm.verts.new(L[0] * M), bm.verts.new(Rr[0] * M), bm.verts.new(Rr[1] * M), bm.verts.new(L[1] * M)])
        vs.append((sL + sR) / 2)
    U = (0.0, 1.0, 1.0, 0.0)               # u per corner: L=0, R=1 (red stripe at u=1)
    def face(vv, uvs):
        fc = bm.faces.new(vv)
        for lp, uv in zip(fc.loops, uvs):
            lp[uvl].uv = uv
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        va, vb = vs[i] / RIB_TILE, vs[i + 1] / RIB_TILE
        for c0, c1 in ((0, 1), (1, 2), (2, 3), (3, 0)):
            face((a[c0], a[c1], b[c1], b[c0]), ((U[c0], va), (U[c1], va), (U[c1], vb), (U[c0], vb)))
    face(rings[0][::-1], [(U[c], vs[0] / RIB_TILE) for c in (3, 2, 1, 0)])
    face(rings[-1], [(U[c], vs[-1] / RIB_TILE) for c in range(4)])

def rib_fold(bm, uvl, p0, p1, out, zc, u0, u1):
    """Rounded edge of a flat 45 deg fold: half-cylinder along the diagonal p0->p1 on
    the outer side `out`, joining the lower layer (Z1) and the folded layer (Z2). The
    flat side sits 0.3 mm inside the overlap so no face lies in a ribbon end plane."""
    r = (Z2 - Z1) / 2 + RIB_T / 2
    Zv = Vector((0, 0, 1))
    seg = 8
    ends = []
    for p in (p0, p1):
        base = Vector((p[0], p[1], zc)) - out * 0.3
        ends.append([bm.verts.new((base + out * (r * math.cos(a)) + Zv * (r * math.sin(a))) * M)
                     for a in [-math.pi / 2 + math.pi * i / seg for i in range(seg + 1)]])
    A, B = ends
    for i in range(seg):
        fc = bm.faces.new((A[i], B[i], B[i + 1], A[i + 1]))
        for lp, uv in zip(fc.loops, ((u0, i / seg), (u1, i / seg), (u1, (i + 1) / seg), (u0, (i + 1) / seg))):
            lp[uvl].uv = uv
    for ring, u in ((A, u0), (B, u1)):
        fc = bm.faces.new(ring if ring is B else ring[::-1])
        for lp in fc.loops:
            lp[uvl].uv = (u, 0.5)
    fc = bm.faces.new((A[seg], B[seg], B[0], A[0]))     # flat side
    for lp, uv in zip(fc.loops, ((u0, 1.0), (u1, 1.0), (u1, 0.0), (u0, 0.0))):
        lp[uvl].uv = uv

def smooth_s(s0, s1, z0, z1, n):
    """S-curve (smoothstep) samples from (s0, z0) to (s1, z1): (s, z, slope)."""
    out = []
    for i in range(n + 1):
        t = i / n
        out.append((s0 + (s1 - s0) * t, z0 + (z1 - z0) * (3 * t * t - 2 * t ** 3),
                    (z1 - z0) * (6 * t - 6 * t * t) / (s1 - s0)))
    return out

bm = bmesh.new()
uvl = bm.loops.layers.uv.new("print")
X_, Y_ = Vector((1, 0, 0)), Vector((0, 1, 0))
# S1: heading +Y (w=+X), from inside the socket down to the desk, to the first fold
secs = [(CA_Y - 3, CA_Y - 3, CA_RZ, 0), (CA_Y + 6, CA_Y + 6, CA_RZ, 0)]
secs += [(s, s, z, k) for s, z, k in smooth_s(CA_Y + 6, CA_Y + 34, CA_RZ, Z1, 10)[1:]]
secs += [(RIB_Y2 - RA, RIB_Y2 + RA, Z1, 0)]
rib_shell(bm, uvl, Y_, X_, Vector((CA_X, 0, 0)), secs)
# F1: fold line (1,1) through the square, outer side towards (-1, 1)
rib_fold(bm, uvl, (CA_X - RA, RIB_Y2 - RA), (CA_X + RA, RIB_Y2 + RA), Vector((-1, 1, 0)).normalized(),
         (Z1 + Z2) / 2, 0.0, 1.0)
# S2: heading +X (w=+Y), starts on top of S1, drops to the desk, runs to the second fold
x0 = CA_X + RA
secs = [(CA_X - RA, CA_X + RA, Z2, 0), (x0 + 2, x0 + 2, Z2, 0)]
secs += [(s, s, z, k) for s, z, k in smooth_s(x0 + 2, x0 + 26, Z2, Z1, 6)[1:]]
secs += [(CB_X + RA, CB_X - RA, Z1, 0)]
rib_shell(bm, uvl, X_, Y_, Vector((0, RIB_Y2, 0)), secs)
# F2: fold line (1,-1), outer side towards (1, 1)
rib_fold(bm, uvl, (CB_X - RA, RIB_Y2 + RA), (CB_X + RA, RIB_Y2 - RA), Vector((1, 1, 0)).normalized(),
         (Z1 + Z2) / 2, 1.0, 0.0)
# S3: heading -Y (w=-X, s = -y), starts on top of S2, S-bend up into the clamp block
y_in = RIB_Y2 - RA - 2
secs = [(-(RIB_Y2 - RA), -(RIB_Y2 + RA), Z2, 0), (-y_in, -y_in, Z2, 0)]
secs += [(s, s, z, k) for s, z, k in smooth_s(-y_in, -(CB_FACE + 20), Z2, CB_Z, 16)[1:]]
secs += [(-(CB_FACE - 14.0), -(CB_FACE - 14.0), CB_Z, 0)]   # end buried 14 mm inside, in the dark slot pocket
rib_shell(bm, uvl, -Y_, -X_, Vector((CB_X, 0, 0)), secs)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
rib = mk_obj("bbc_cable_disc_ribbon", bm_to_mesh(bm, "bbc_cable_disc_ribbon"), C_BBC, bbc, material=MAT["ribbon"])

def build_ribbon(coll):                # 34 conductors across the width, red pin-1 stripe at u=1
    a_rect(coll, 0, 0, 2 * RA, RIB_TILE, "#aeb0aa")
    for k in range(1, RIB_N):
        a_rect(coll, k * RIB_P - 0.12, 0, k * RIB_P + 0.12, RIB_TILE, "#80827c", z=0.1)
    for k in range(RIB_N):             # soft highlight down each conductor ridge
        c = (k + 0.5) * RIB_P
        a_rect(coll, c - 0.18, 0, c + 0.18, RIB_TILE, "#c4c6c0", z=0.1)
    a_rect(coll, (RIB_N - 1) * RIB_P + 0.12, 0, 2 * RA, RIB_TILE, "#b3302a", z=0.2)
render_atlas("bbc_ribbon_cable", 2 * RA, RIB_TILE, 40.0, build_ribbon)
add_print(MAT["ribbon"], "bbc_ribbon_cable", ext="REPEAT")

# connector A: 34-way IDC socket on the BBC's disc drive header (mating face up into
# the strip pocket, top 0.2 mm into the pocket floor), cover clamping the ribbon
bm = bmesh.new()
box_bm(bm, CA_X - CA_L / 2, CA_X + CA_L / 2, CA_Y - CA_W / 2, CA_Y + CA_W / 2, CA_RZ + 0.25, US_Z + 0.2)   # body
box_bm(bm, CA_X - 2.5, CA_X + 2.5, CA_Y - CA_W / 2 - 1.0, CA_Y - CA_W / 2 + 0.5, CA_RZ + 1.5, US_Z - 0.5)  # polarising key
box_bm(bm, CA_X - CA_L / 2 - 1.0, CA_X + CA_L / 2 + 1.0, CA_Y - CA_W / 2 - 0.6, CA_Y + CA_W / 2 + 0.6,
       CA_RZ - 1.45, CA_RZ - 0.25)                                                                         # cover
for sx in (-1, 1):                                                                                         # cover latches
    xe = CA_X + sx * (CA_L / 2 + 0.4)
    box_bm(bm, xe - 0.9, xe + 0.9, CA_Y - 2.0, CA_Y + 2.0, CA_RZ - 1.2, CA_RZ + 2.2)
# raised '1' pin-1 mark on the cover's underside (the photo's loose IDC end carries a '1');
# x mirrored so it reads correctly seen from below
_one = [(0, 0), (1.6, 0), (1.6, 0.35), (1.0, 0.35), (1.0, 2.6), (0.7, 2.6), (0.1, 2.0), (0.25, 1.85), (0.65, 2.15),
        (0.65, 0.35), (0, 0.35)]
_ox, _oy = CA_X + CA_L / 2 - 2.5, CA_Y - 1.3
for f in prism_bm(bm, [(_ox - x, _oy + y) for x, y in _one], CA_RZ - 1.65, CA_RZ - 1.25):
    f.material_index = 1
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
_me = bm_to_mesh(bm, "bbc_cable_disc_connector_a")
_me.materials.append(MAT["idc"]); _me.materials.append(MAT["connector"])
mk_obj("bbc_cable_disc_connector_a", _me, C_BBC, bbc)

# drive end: no connector or clamp shows. The ribbon comes out of the drive through an
# open slot at the top corner of the rear panel (user photo); the slot is a real hole
# through the panel and continues as a dark pocket into the body, where the ribbon end
# is buried out of sight.
cutter("cut_cumana_cable_entry", box_mesh("cut_cumana_cable_entry", CB_LX - 23.5, CB_LX + 23.5, PF - 7.0, PF + 2,
       CB_Z - 1.6, CB_Z + 1.6), [C_CUT_PANEL], cum, MAT["cum_slot"])
cutter("cut_cumana_cable_pocket", box_mesh("cut_cumana_cable_pocket", CB_LX - 23.7, CB_LX + 23.7, PF - 26.0, PF - 4.0,
       CB_Z - 1.8, CB_Z + 1.8), [C_CUT_CUM], cum, MAT["cum_slot"])

bpy.data.scenes.remove(ATL)
_acd = _acam.data
bpy.data.objects.remove(_acam, do_unlink=True)
bpy.data.cameras.remove(_acd)

# ================================================================ APPLY + UV
def mesh_objects():
    return [o for o in bpy.data.objects if o.type == "MESH" and o.users_collection
            and not any(c.name.startswith(("cutters", "bbc_cut", "cumana_cut")) or c.name == "render_rig"
                        for c in o.users_collection)]

def apply_modifiers(ob):
    if not ob.modifiers:
        return
    dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    old = ob.data
    ob.modifiers.clear()
    ob.data = new
    nm = old.name
    if old.users == 0:
        bpy.data.meshes.remove(old)
    new.name = nm

def clean_mesh(ob):
    """Merge boolean sliver verts, drop unused material slots, recalc normals."""
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.005 * M)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=0.005 * M)
    bm.to_mesh(ob.data); bm.free()
    used = {p.material_index for p in ob.data.polygons}
    for i in reversed(range(len(ob.data.materials))):
        if i not in used and len(ob.data.materials) > 1:
            for p in ob.data.polygons:
                if p.material_index > i:
                    p.material_index -= 1
            ob.data.materials.pop(index=i)

def smart_uv(ob):
    me = ob.data
    if "UVMap" not in me.uv_layers:
        me.uv_layers.new(name="UVMap")
    me.uv_layers.active = me.uv_layers["UVMap"]
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.003, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.pack_islands(rotate=True, margin=0.004)
    bpy.ops.object.mode_set(mode="OBJECT")
    ob.select_set(False)

def print_uv(ob, rules):
    """'print' UV layer. rules: list of (material name, normal (local), fn(local_co_mm) -> (u, v))."""
    me = ob.data
    lay = me.uv_layers.get("print") or me.uv_layers.new(name="print")
    me.uv_layers.active = me.uv_layers["UVMap"]
    names = [m.name if m else "" for m in me.materials]
    hit = 0
    for p in me.polygons:
        fn = None
        for mname, nrm, f in rules:
            if names[p.material_index] == mname and p.normal.dot(Vector(nrm)) > 0.995:
                fn = f
                break
        for li in p.loop_indices:
            if fn:
                lay.data[li].uv = fn(me.vertices[me.loops[li].vertex_index].co / M)
            else:
                lay.data[li].uv = (-1.0, -1.0)
        hit += bool(fn)
    return hit

if not LIVE:
    bpy.context.view_layer.update()
    # apply in dependency order: inner booleans (pins, bnc) first, then the shells
    for ob in mesh_objects():
        apply_modifiers(ob)
    for ob in list(C_CUT.all_objects):
        d = ob.data
        bpy.data.objects.remove(ob, do_unlink=True)
        if d and d.users == 0:
            bpy.data.meshes.remove(d)
    for c in list(C_CUT.children_recursive) + [C_CUT]:
        bpy.data.collections.remove(c)
    for ob in mesh_objects():
        clean_mesh(ob)
    # bake UVs (UVMap): keycaps keep their legend-atlas UVs, everything else smart-projected
    done = set()
    for ob in mesh_objects():
        if ob.name.startswith("bbc_key_") or ob.data.name in done:
            continue
        smart_uv(ob)
        done.add(ob.data.name)
    # print UVs (decal lookup) on the objects that carry prints
    tf_inv = (top.matrix_world.inverted() @ case.matrix_world)
    def recess_uv(co):
        lc = tf_inv @ (co * M) / M
        return ((lc.x - LEDP[0]) / (LEDP[2] - LEDP[0]), (lc.y - LEDP[1]) / (LEDP[3] - LEDP[1]))
    lid_n = (case.matrix_world.to_3x3().inverted() @ top.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()
    hits = {}
    hits["case"] = print_uv(case, [
        ("bbc_fascia_panel", tuple(lid_n), recess_uv),
        ("bbc_rear_plate", (0, 1, 0), lambda c: (((W / 2 - c.x) - PLATE[0]) / (PLATE[1] - PLATE[0]),
                                                 (c.z - PLATE[2]) / (PLATE[3] - PLATE[2]))),
        ("bbc_mains_panel", (0, 1, 0), lambda c: (((W / 2 - c.x) - MAINS[0]) / (MAINS[1] - MAINS[0]),
                                                  (c.z - MAINS[2]) / (MAINS[3] - MAINS[2]))),
        ("bbc_underside_strip", (0, 0, -1), lambda c: ((US[1] - c.x) / (US[1] - US[0]), (c.y - US[2]) / (US[3] - US[2]))),
    ])
    hits["strip"] = print_uv(strip, [("bbc_fascia_strip", (0, 0, 1),
                                      lambda c: ((c.x - STRIP_U0) / (STRIP_U1 - STRIP_U0), (c.y - STRIP_V0) / (STRIP_V1 - STRIP_V0)))])
    for nm, R, mn in (("bbc_label_warning", WARN, "bbc_label_warning"), ("bbc_label_aux", AUX, "bbc_label_aux")):
        hits[nm] = print_uv(bpy.data.objects[nm], [(mn, (0, 0, -1), lambda c, R=R: ((R[1] - c.x) / (R[1] - R[0]),
                                                                                     (c.y - R[2]) / (R[3] - R[2])))])
    for drive, cx in (("1", -80.0), ("0", 80.0)):
        hits["cumana_label_" + drive] = print_uv(bpy.data.objects["cumana_label_" + drive], [
            ("cumana_label", (0, -1, 0), lambda c, cx=cx: ((c.x - cx - LAB[0]) / (LAB[1] - LAB[0]), (c.z - LAB[2]) / (LAB[3] - LAB[2])))])
        off = 0.0 if drive == "1" else 0.5
        hits["cumana_numbox_" + drive] = print_uv(bpy.data.objects["cumana_numbox_" + drive], [
            ("cumana_number_box", (0, -1, 0), lambda c, cx=cx, off=off: (off + 0.5 * (c.x - cx - NB[0]) / (NB[1] - NB[0]),
                                                                          (c.z - NB[2]) / (NB[3] - NB[2])))])
    hits["cumana_rear_label"] = print_uv(bpy.data.objects["cumana_rear_label"], [
        ("cumana_rear_label", (0, 1, 0), lambda c: ((RL[1] - c.x) / (RL[1] - RL[0]), (c.z - RL[2]) / (RL[3] - RL[2])))])
    hits["cumana_rear_panel"] = print_uv(bpy.data.objects["cumana_rear_panel"], [
        ("cumana_rear_panel", (0, 1, 0), lambda c: ((SWP[1] - c.x) / (SWP[1] - SWP[0]), (c.z - SWP[2]) / (SWP[3] - SWP[2])))])
    print("PRINT_FACES", hits)
    # smooth shading with sharp edges above 35 deg (glTF keeps the split normals)
    for me in {o.data for o in mesh_objects()}:
        bm = bmesh.new(); bm.from_mesh(me)
        sharp = [e.index for e in bm.edges if len(e.link_faces) != 2 or e.calc_face_angle(0) > math.radians(35)]
        bm.free()
        for p in me.polygons:
            p.use_smooth = True
        att = me.attributes.get("sharp_edge") or me.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
        vals = [False] * len(me.edges)
        for i in sharp:
            vals[i] = True
        att.data.foreach_set("value", vals)

# ================================================================ checks
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
checks = {"keys": n_keys, "live": LIVE}
tris, per = 0, {}
nonman = {}
for ob in bpy.data.objects:
    if ob.type in ("MESH", "CURVE") and not ob.hide_render and ob.users_collection \
            and ob.users_collection[0].name != "render_rig":
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        n = len(me.loop_triangles)
        tris += n
        grp = "cumana" if ob.name.startswith("cumana") else ("keys" if ob.name.startswith("bbc_key_") else ob.name)
        per[grp] = per.get(grp, 0) + n
        b = bmesh.new(); b.from_mesh(me)
        nm_e = sum(1 for e in b.edges if not e.is_manifold)
        if nm_e:
            nonman[ob.name] = nm_e
        b.free()
        if ob.name in ("bbc_case", "cumana_body", "cumana_bezel", "bbc_fascia_strip"):
            checks[ob.name + "_dims_mm"] = [round(d / M, 1) for d in ev.dimensions]
        ev.to_mesh_clear()
checks["total_tris"] = tris
checks["tris_by_part"] = dict(sorted(per.items(), key=lambda kv: -kv[1])[:14])
checks["nonmanifold_edges"] = nonman
checks["uhf_world_x_mm"] = round(bpy.data.objects["bbc_port_uhf_out"].matrix_world.translation.x / M, 1)
checks["key_escape_world"] = [round(c / M, 1) for c in bpy.data.objects["bbc_key_escape"].matrix_world.translation]
_ws = [case.matrix_world @ Vector(c) for c in case.bound_box]
checks["case_bbox_mm"] = [round((max(p[i] for p in _ws) - min(p[i] for p in _ws)) / M, 1) for i in range(3)]
_cv = [case.matrix_world @ v.co for v in case.data.vertices]
checks["case_top_z_front_rear_mm"] = [round(max(p.z for p in _cv if p.y < (Y0 + 1) * M) / M, 1), round(max(p.z for p in _cv if p.y > (Y1 - 1) * M) / M, 1)]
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
light("under_area", "AREA", (0.0, -0.3, -0.5), (150, 0, 0), 35, 1.5)
light("rear_fill", "AREA", (0.3, 1.4, 0.35), (-75, 0, 180), 90, 1.2)   # only matters for the underside view

XC = (X0 + W / 2 + 50 + CW) / 2 * M         # centre of both objects in x
def target(name, loc_mm):
    return empty(name, C_RIG, loc=loc_mm)

def camera(name, loc, rot=None, ortho=None, lens=50, tgt=None):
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
    if tgt:
        c = ob.constraints.new("TRACK_TO"); c.target = tgt
        c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"
    return ob

t_all = target("cam_target", (XC / M - 60, 0, 25))
t_kb = target("cam_target_keyboard", (40, -60, 55))
t_rear = target("cam_target_rear", (60, Y1, 30))
t_under = target("cam_target_under", (0, Y0 + 50, 5))
t_cum = target("cam_target_cumana", (W / 2 + 50 + CW / 2, Y0, 28))
t_cable = target("cam_target_cable", (150, 150, 5))
t_mains = target("cam_target_mains", (X(368), Y1, 28))
t_cumrear = target("cam_target_cumana_rear", (W / 2 + 50 + CW / 2, Y0 + CL, 24))
cams = {
    "front": (camera("cam_front", (XC, -3.0, 0.04), (90, 0, 0), ortho=0.86), (1800, 520), False),
    "side_left": (camera("cam_side_left", (-3.0, 0.0, 0.04), (90, 0, -90), ortho=0.42), (1400, 520), False),
    "top": (camera("cam_top", (XC, 0.0, 3.0), (0, 0, 0), ortho=0.86), (1800, 900), False),
    "three_quarter": (camera("cam_three_quarter", (-0.55, -0.95, 0.62), lens=42, tgt=t_all), (1800, 1100), False),
    "rear": (camera("cam_rear", (XC, 3.0, 0.04), (90, 0, 180), ortho=0.86), (1800, 520), False),
    "close_keyboard": (camera("cam_close_keyboard", (-0.10, -0.42, 0.36), lens=40, tgt=t_kb), (1800, 1100), False),
    "close_rear_plate": (camera("cam_close_rear_plate", (0.02, 0.42, 0.11), lens=45, tgt=t_rear), (1800, 900), False),
    # straight up from below, image up = machine rear (same orientation as ca_bbc_iss1_underneath.jpg)
    "close_underside": (camera("cam_close_underside", (0.0, (Y0 + 75) / 1000, -0.42), (180, 0, 180), lens=35), (1800, 1100), True),
    "close_cumana_front": (camera("cam_close_cumana_front", ((W / 2 + 50 + CW / 2) / 1000 + 0.05, -0.55, 0.12), lens=50,
                                  tgt=t_cum), (1800, 800), False),
    "close_rear_mains": (camera("cam_close_rear_mains", (-0.13, 0.36, 0.09), lens=55, tgt=t_mains), (1600, 900), False),
    "close_disc_cable": (camera("cam_close_disc_cable", (0.62, 0.80, 0.42), lens=35, tgt=t_cable), (1800, 1100), False),
    # rear of the drive from behind its +X end, slightly raised, like the user's photo
    "close_cumana_rear": (camera("cam_close_cumana_rear", ((W / 2 + 50 + CW / 2) / 1000 + 0.12, 0.62, 0.17), lens=40,
                                 tgt=t_cumrear), (1800, 1000), False),
}

scene.render.engine = "BLENDER_EEVEE"
try:
    scene.eevee.taa_render_samples = 64
except Exception:
    pass
scene.render.image_settings.file_format = "PNG"
scene.view_settings.exposure = -0.3
scene.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in type(scene.view_settings).bl_rna.properties["view_transform"].enum_items] else "Filmic"

out_blend = os.path.join(ROOT, "bbc-micro-model-b.blend")
bpy.ops.wm.save_as_mainfile(filepath=out_blend, compress=True)
bpy.ops.file.make_paths_relative()
bpy.ops.wm.save_as_mainfile(filepath=out_blend, compress=True)
print("SAVED", out_blend, [i.filepath for i in bpy.data.images])

if DO_RENDER:
    out_dir = os.path.join(ROOT, "renders", "final")
    os.makedirs(out_dir, exist_ok=True)
    for nm, (cam, (rx, ry), hide_floor) in cams.items():
        if ARGS and any(a.startswith("--only=") for a in ARGS):
            only = [a.split("=", 1)[1] for a in ARGS if a.startswith("--only=")][0].split(",")
            if nm not in only:
                continue
        floor.hide_render = hide_floor
        scene.camera = cam
        scene.render.resolution_x, scene.render.resolution_y = rx, ry
        scene.render.resolution_percentage = 100
        scene.render.filepath = os.path.join(out_dir, nm + ".png")
        bpy.ops.render.render(write_still=True)
        print("RENDERED", scene.render.filepath)
    floor.hide_render = False
    scene.camera = cams["three_quarter"][0]
    bpy.ops.wm.save_as_mainfile(filepath=out_blend, compress=True, relative_remap=True)
