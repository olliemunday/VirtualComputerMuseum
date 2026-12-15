"""
Procedural build of the Intel 80286 in its 68-lead PLCC package (N80286-12).

Run headless:
    blender -b -P scripts/build.py

Outputs (relative to the model folder):
    textures/marking.png      top marking, rendered orthographically from text objects
    intel-80286.blend
    intel-80286.glb           (also copied to 3d-web/public/intel-80286.glb)
    renders/preview.png

Units: metres. Blender Z-up; glTF export with +Y up, so Blender -Y = glTF +Z = "front".
The pin-1 chamfer corner sits at back-left (-X, +Y), text reads along +X, upright toward +Y,
matching the reference photo (reference/n80286-12_commons.png).

Dimension sources (see reference/sources.txt):
  * NXP SOT188-3 (PLCC68, JEDEC MO-047) package summary:
        body length/width  24.13 / 24.23 / 24.33 mm  -> BODY = 24.23 mm
        seated height      4.19 / 4.38 / 4.57 mm     -> HEIGHT = 4.38 mm
        body thickness     3.56 mm                   -> body bottom 4.38-3.56 = 0.82 mm above seating plane
        pitch              1.27 mm, 17 leads per side
  * JEDEC MO-047AE lead span ("D") 0.985-0.995 in = 25.02-25.27 mm (E-tec 68-PLCC socket table and
    Intel packaging databook value) -> SPAN = 25.15 mm, i.e. leads stand ~0.46 mm proud of the body.
  * Approximate MO-047 lead values (typical, not read off a drawing here):
        shoulder (upper) lead width 0.66-0.81 mm -> 0.71
        contact (lower) lead width 0.33-0.53 mm  -> 0.46
        lead thickness ~0.20-0.25 mm             -> 0.23
        lead exit height above seating plane ~2.3-3.0 mm -> 2.45
  * Marking layout, dimple positions/sizes and pin-1 chamfer measured from the reference photo
    (body spans ~576 px for 24.23 mm, ~23.8 px/mm).
"""
import bpy, bmesh, math, os, shutil
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TEX_DIR = os.path.join(ROOT, "textures")
REN_DIR = os.path.join(ROOT, "renders")
PUBLIC = os.path.abspath(os.path.join(ROOT, "..", "..", "..", "3d-web", "public", "intel-80286.glb"))
os.makedirs(TEX_DIR, exist_ok=True)
os.makedirs(REN_DIR, exist_ok=True)

MM = 0.001
BODY = 24.23 * MM          # body square (D1)
HEIGHT = 4.38 * MM         # seated height (top of body above seating plane)
BODY_Z0 = 0.82 * MM        # body underside above seating plane
SPAN = 25.15 * MM          # over-leads span (D)
PITCH = 1.27 * MM
NPS = 17                   # leads per side
CHAMFER = 1.1 * MM         # pin-1 corner chamfer (photo)
PART_Z0 = 2.25 * MM        # parting band (vertical side) bottom
PART_Z1 = 2.65 * MM        # parting band top
TOP_INSET = 0.22 * MM      # mould draft, upper body
BOT_INSET = 0.30 * MM      # mould draft, lower body
LEAD_Z = 2.45 * MM         # lead exit centreline height
LEAD_T = 0.23 * MM
LEAD_W_SH = 0.71 * MM
LEAD_W = 0.46 * MM
TEX_RES = 2048

# marking colours (linear) -- dark epoxy and faint grey laser print, as in the photo
EPOXY_LIN = 0.018
INK_LIN = 0.11


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def set_engine(scene):
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            scene.render.engine = eng
            return
        except TypeError:
            pass


# --------------------------------------------------------------------------- marking texture
def photo_to_body(px, py):
    """Reference-photo pixel -> body-local metres (x right, y up). Body spans x 52..628, y 48..622."""
    u = (px - 52) / 576.0
    v = (py - 48) / 574.0
    return ((u - 0.5) * BODY, (0.5 - v) * BODY)


DIMPLES = [  # (photo x, photo y, radius mm, depth mm)
    (127, 115, 0.70, 0.08),   # pin-1 dot (small)
    (566, 113, 1.15, 0.10),   # ejector pin dimples
    (127, 548, 1.15, 0.10),
    (566, 548, 1.15, 0.10),
]


def build_marking_texture(path):
    sc = bpy.data.scenes.new("MarkingBake")
    set_engine(sc)
    sc.render.resolution_x = sc.render.resolution_y = TEX_RES
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.filepath = path
    world = bpy.data.worlds.new("MarkWorld")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (EPOXY_LIN, EPOXY_LIN, EPOXY_LIN, 1)
    bg.inputs[1].default_value = 1.0
    sc.world = world

    def emit_mat(name, v):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        e = nt.nodes.new("ShaderNodeEmission")
        e.inputs[0].default_value = (v, v, v, 1)
        e.inputs[1].default_value = 1.0
        o = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(e.outputs[0], o.inputs[0])
        return m

    ink = emit_mat("Ink", INK_LIN)
    dimple = emit_mat("DimpleShade", EPOXY_LIN * 0.55)

    def link(ob):
        sc.collection.objects.link(ob)
        return ob

    def text(body, x0, y0, x1, y1, font=None):
        """Text object fitted to the photo bbox (photo px)."""
        cu = bpy.data.curves.new("t_" + body, "FONT")
        cu.body = body
        if font:
            cu.font = font
        cu.size = 1.0
        ob = link(bpy.data.objects.new("t_" + body, cu))
        ob.data.materials.append(ink)
        bpy.context.view_layer.update()
        # measure via evaluated mesh
        dg = bpy.context.evaluated_depsgraph_get()
        me = ob.evaluated_get(dg).to_mesh()
        xs = [v.co.x for v in me.vertices]
        ys = [v.co.y for v in me.vertices]
        ob.evaluated_get(dg).to_mesh_clear()
        bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)
        ax0, ay1 = photo_to_body(x0, y0)
        ax1, ay0 = photo_to_body(x1, y1)
        sx = (ax1 - ax0) / (bx1 - bx0)
        sy = (ay1 - ay0) / (by1 - by0)
        ob.scale = (sx, sy, 1)
        ob.location = (ax0 - bx0 * sx, ay0 - by0 * sy, 0)
        return ob

    def rect(x0, y0, x1, y1, mat=ink):
        ax0, ay1 = photo_to_body(x0, y0)
        ax1, ay0 = photo_to_body(x1, y1)
        me = bpy.data.meshes.new("r")
        me.from_pydata([(ax0, ay0, 0), (ax1, ay0, 0), (ax1, ay1, 0), (ax0, ay1, 0)], [], [(0, 1, 2, 3)])
        ob = link(bpy.data.objects.new("rect", me))
        me.materials.append(mat)
        return ob

    def disc(cx, cy, r_out, r_in=0.0, mat=ink, z=0.0):
        x, y = photo_to_body(cx, cy)
        bm = bmesh.new()
        n = 64
        outer = [bm.verts.new((x + r_out * math.cos(2 * math.pi * i / n),
                               y + r_out * math.sin(2 * math.pi * i / n), z)) for i in range(n)]
        if r_in <= 0:
            bm.faces.new(outer)
        else:
            inner = [bm.verts.new((x + r_in * math.cos(2 * math.pi * i / n),
                                   y + r_in * math.sin(2 * math.pi * i / n), z)) for i in range(n)]
            for i in range(n):
                j = (i + 1) % n
                bm.faces.new((outer[i], outer[j], inner[j], inner[i]))
        me = bpy.data.meshes.new("disc")
        bm.to_mesh(me)
        bm.free()
        ob = link(bpy.data.objects.new("disc", me))
        me.materials.append(mat)
        return ob

    font = None
    for fp in ("/System/Library/Fonts/Supplemental/Arial Narrow.ttf",
               "/System/Library/Fonts/Supplemental/Arial.ttf"):
        if os.path.exists(fp):
            font = bpy.data.fonts.load(fp)
            break

    # Text lines, bboxes measured on the reference photo (px)
    text("N80286-12", 188, 222, 478, 258, font)
    text("L0411459", 190, 272, 446, 308, font)
    # Intel "i" logo: square dot + stem
    rect(156, 312, 177, 324)
    rect(156, 331, 177, 410)
    # circled m and circled c (trademark / copyright)
    r_ring_out, r_ring_in = 0.80 * MM, 0.66 * MM
    disc(210, 393, r_ring_out, r_ring_in)
    disc(265, 393, r_ring_out, r_ring_in)
    text("m", 201, 388, 219, 400, font)
    text("c", 259, 388, 271, 400, font)
    text("’82 ’85", 314, 380, 510, 410, font)
    # darker, glossier-looking dimple floors
    for (px, py, r, d) in DIMPLES:
        disc(px, py, r * MM, mat=dimple, z=-0.0001)

    cam_d = bpy.data.cameras.new("MarkCam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = BODY
    cam_d.clip_start = 0.001
    cam_d.clip_end = 1.0
    cam = link(bpy.data.objects.new("MarkCam", cam_d))
    cam.location = (0, 0, 0.05)
    sc.camera = cam
    bpy.ops.render.render(write_still=True, scene=sc.name)

    # clean up bake scene
    for ob in list(sc.collection.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.scenes.remove(sc)
    bpy.data.worlds.remove(world)
    for m in (ink, dimple):
        bpy.data.materials.remove(m)


# --------------------------------------------------------------------------- body
def body_outline(inset):
    """Square outline (CCW seen from +Z) of half-size BODY/2-inset with the pin-1 corner (-X,+Y) chamfered."""
    h = BODY / 2 - inset
    c = CHAMFER - inset * (2 - math.sqrt(2))  # keep chamfer face parallel under inset
    return [(-h, -h), (h, -h), (h, h), (-h + c, h), (-h, h - c)]


def build_body(epoxy, epoxy_top):
    rings = [(BODY_Z0, BOT_INSET), (PART_Z0, 0.0), (PART_Z1, 0.0), (HEIGHT, TOP_INSET)]
    bm = bmesh.new()
    loops = []
    for z, ins in rings:
        loops.append([bm.verts.new((x, y, z)) for x, y in body_outline(ins)])
    n = len(loops[0])
    for a, b in zip(loops[:-1], loops[1:]):
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = 0
    bot = bm.faces.new(list(reversed(loops[0])))
    bot.material_index = 0
    top = bm.faces.new(loops[-1])
    top.material_index = 1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new("Body")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("Body", me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(epoxy)
    me.materials.append(epoxy_top)

    # small edge bevel
    bv = ob.modifiers.new("Bevel", "BEVEL")
    bv.width = 0.12 * MM
    bv.segments = 2
    bv.limit_method = "ANGLE"
    bv.angle_limit = math.radians(25)
    bv.harden_normals = False
    apply_mods(ob)

    # moulded dimples (pin-1 dot + ejector pins): boolean with flattened spheres
    for (px, py, r, d) in DIMPLES:
        x, y = photo_to_body(px, py)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=12, radius=1.0,
                                             location=(x, y, HEIGHT))
        cutter = bpy.context.active_object
        cutter.scale = (r * MM, r * MM, d * MM * 2)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        # flatten the floor: make it a spherical cap with steeper wall
        bo = ob.modifiers.new("Dimple", "BOOLEAN")
        bo.operation = "DIFFERENCE"
        bo.object = cutter
        bo.solver = "EXACT"
        apply_mods(ob)
        bpy.data.objects.remove(cutter, do_unlink=True)

    # top faces (normal +Z, high) -> marking material, others plain epoxy
    me = ob.data
    for p in me.polygons:
        p.material_index = 1 if (p.normal.z > 0.5 and p.center.z > HEIGHT - 0.3 * MM) else 0
    # planar UVs over the body square: U = +X, V = +Y
    while me.uv_layers:  # boolean cutters bring their own UV layers; start clean
        me.uv_layers.remove(me.uv_layers[0])
    uv = me.uv_layers.new(name="UVMap")
    for loop in me.loops:
        co = me.vertices[loop.vertex_index].co
        uv.data[loop.index].uv = (co.x / BODY + 0.5, co.y / BODY + 0.5)
    for p in me.polygons:
        p.use_smooth = False
    return ob


def apply_mods(ob):
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)


# --------------------------------------------------------------------------- leads
def lead_path():
    """Centreline of one J-lead in (u, z): u = outward distance from the body face (m)."""
    t2 = LEAD_T / 2
    u_out = (SPAN - BODY) / 2 - t2          # outer face of lead at SPAN/2
    pts = []
    pts.append((-0.25 * MM, LEAD_Z, LEAD_W_SH))
    r1 = 0.22 * MM
    pts.append((u_out - r1, LEAD_Z, LEAD_W_SH))
    c1 = (u_out - r1, LEAD_Z - r1)
    for k in range(1, 7):
        a = math.pi / 2 - (math.pi / 2) * k / 6
        w = LEAD_W_SH + (LEAD_W - LEAD_W_SH) * k / 6
        pts.append((c1[0] + r1 * math.cos(a), c1[1] + r1 * math.sin(a), w))
    # down the outside to the J
    r2 = 0.62 * MM                           # J radius (centreline)
    zc = t2 + r2                             # bottom of lead touches z=0
    pts.append((u_out, zc, LEAD_W))
    c2 = (u_out - r2, zc)
    for k in range(1, 15):
        a = -(math.pi * 165 / 180) * k / 14  # 0 -> -165 deg
        pts.append((c2[0] + r2 * math.cos(a), c2[1] + r2 * math.sin(a), LEAD_W))
    return pts


def build_lead_mesh(bm, side_rot, offset):
    """Sweep a rectangle along lead_path; place on a side (rotation about Z) at tangential offset."""
    pts = lead_path()
    half = BODY / 2
    rings = []
    for i, (u, z, w) in enumerate(pts):
        if i == 0:
            du, dz = pts[1][0] - u, pts[1][1] - z
        elif i == len(pts) - 1:
            du, dz = u - pts[i - 1][0], z - pts[i - 1][1]
        else:
            du, dz = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
        L = math.hypot(du, dz)
        nu, nz = -dz / L, du / L               # in-plane normal
        ring = []
        for (sw, sn) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            uu = u + sn * nu * LEAD_T / 2
            zz = z + sn * nz * LEAD_T / 2
            # local: x tangential, -y outward (front side), then rotate
            p = Vector((offset + sw * w / 2, -(half + uu), zz))
            ring.append(bm.verts.new(side_rot @ p))
        rings.append(ring)
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(4):
            j = (k + 1) % 4
            bm.faces.new((a[k], a[j], b[j], b[k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])


def build_leads(tin):
    bm = bmesh.new()
    for s in range(4):
        rot = Matrix.Rotation(math.pi / 2 * s, 3, "Z")
        for i in range(NPS):
            build_lead_mesh(bm, rot, (i - (NPS - 1) / 2) * PITCH)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new("Leads")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("Leads", me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(tin)
    me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        p.use_smooth = False
    return ob


# --------------------------------------------------------------------------- materials
def principled(name, color, rough, metal=0.0, image=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if image:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = image
        tex.location = (-400, 200)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return m


# --------------------------------------------------------------------------- preview
def render_preview(path):
    sc = bpy.context.scene
    set_engine(sc)
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1100
    sc.view_settings.view_transform = "AgX"
    sc.render.filepath = path
    world = bpy.data.worlds.new("PreviewWorld")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.35, 0.36, 0.38, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.35
    sc.world = world
    # table
    bpy.ops.mesh.primitive_plane_add(size=0.3, location=(0, 0, 0))
    table = bpy.context.active_object
    table.name = "PreviewTable"
    table.data.materials.append(principled("PreviewTable", (0.55, 0.45, 0.35), 0.6))
    # soft key light
    ld = bpy.data.lights.new("Key", "AREA")
    ld.energy = 1.2
    ld.size = 0.12
    key = bpy.data.objects.new("Key", ld)
    sc.collection.objects.link(key)
    key.location = (-0.06, -0.08, 0.12)
    key.rotation_euler = (Vector((0, 0, 0)) - key.location).to_track_quat("-Z", "Y").to_euler()
    cd = bpy.data.cameras.new("PreviewCam")
    cd.lens = 85
    cam = bpy.data.objects.new("PreviewCam", cd)
    sc.collection.objects.link(cam)
    cam.location = (0.035, -0.085, 0.075)
    target = Vector((0, 0, 0.0015))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    bpy.ops.render.render(write_still=True)


# --------------------------------------------------------------------------- main
def main():
    reset()
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    tex_path = os.path.join(TEX_DIR, "marking.png")
    build_marking_texture(tex_path)
    img = bpy.data.images.load(tex_path)
    img.name = "intel-80286-marking"

    epoxy = principled("Epoxy", (EPOXY_LIN,) * 3, 0.75)
    epoxy_top = principled("EpoxyMarked", (EPOXY_LIN,) * 3, 0.75, image=img)
    tin = principled("TinLead", (0.72, 0.72, 0.70), 0.42, metal=1.0)

    body = build_body(epoxy, epoxy_top)
    leads = build_leads(tin)

    # join into a single object, origin bottom-centre (seating plane at z=0)
    for o in bpy.context.selected_objects:
        o.select_set(False)
    body.select_set(True)
    leads.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    chip = bpy.context.active_object
    chip.name = "Intel80286_PLCC68"
    chip.data.name = "Intel80286_PLCC68"
    zmin = min(v.co.z for v in chip.data.vertices)
    for v in chip.data.vertices:
        v.co.z -= zmin
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    blend = os.path.join(ROOT, "intel-80286.blend")
    glb = os.path.join(ROOT, "intel-80286.glb")

    # export only the chip
    for o in bpy.context.scene.objects:
        o.select_set(o == chip)
    bpy.context.view_layer.objects.active = chip
    bpy.ops.export_scene.gltf(
        filepath=glb,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_materials="EXPORT",
        export_image_format="WEBP",
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,
        export_draco_position_quantization=14,
        export_draco_normal_quantization=10,
        export_draco_texcoord_quantization=12,
        export_cameras=False,
        export_lights=False,
    )
    shutil.copyfile(glb, PUBLIC)

    render_preview(os.path.join(REN_DIR, "preview.png"))
    bpy.ops.wm.save_as_mainfile(filepath=blend, compress=True)
    print("DONE", glb, os.path.getsize(glb))


main()
