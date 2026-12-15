"""ENIAC stage (floor, lights, cameras) and final Eevee renders.

setup_stage() is called by eniac_build.py. render_all() runs on the saved blend:
    exec(open('.../eniac_render.py').read()); render_all()   (or import it)
Env ENIAC_ONLY=front,3q renders a subset. Output: model/final/*.png.
"""
import bpy, math, os
from mathutils import Vector, Matrix

MODEL = "/Volumes/Extreme Pro/Projects/Virtual iMac/models/computers/eniac/model"
FINAL = os.path.join(MODEL, "final")
IN = 0.0254


def _stage_coll(scene):
    c = bpy.data.collections.get("ENIAC_Stage")
    if not c:
        c = bpy.data.collections.new("ENIAC_Stage")
        scene.collection.children.link(c)
    return c


def _light(stage, name, kind, loc, rot, energy, size=None, angle=None):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy
    if size and kind == 'AREA':
        ld.shape = 'RECTANGLE'
        ld.size, ld.size_y = size
    if angle is not None:
        ld.angle = angle
    ob = bpy.data.objects.new(name, ld)
    ob.location = loc
    ob.rotation_euler = rot
    stage.objects.link(ob)
    return ob


def _camera(stage, name, loc, target, ortho=None, lens=35):
    cd = bpy.data.cameras.new(name)
    if ortho:
        cd.type = 'ORTHO'
        cd.ortho_scale = ortho
    cd.lens = lens
    cd.clip_start = 0.02
    cd.clip_end = 200
    ob = bpy.data.objects.new(name, cd)
    ob.location = loc
    d = Vector(target) - Vector(loc)
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    stage.objects.link(ob)
    return ob


def _cell_frame(name):
    """(origin at front-panel face centre on the floor, front dir, right dir as seen by viewer)."""
    ob = bpy.data.objects[name]
    M = ob.matrix_world
    o = M.translation.copy()
    front = (M.to_3x3() @ Vector((0, 1, 0))).normalized()
    right = (M.to_3x3() @ Vector((-1, 0, 0))).normalized()
    return o, front, right


def setup_stage(scene, MAT):
    bpy.context.view_layer.update()          # parented cell matrices are lazy
    stage = _stage_coll(scene)
    me = bpy.data.meshes.new("ENIAC_Stage_Floor")
    s = (13.0, 9.0)
    me.from_pydata([(-s[0], -s[1], -0.001), (s[0], -s[1], -0.001), (s[0], s[1], -0.001), (-s[0], s[1], -0.001)],
                   [], [(0, 1, 2, 3)])
    m = bpy.data.materials.new("ENIAC_Stage_FloorMat")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.16, 0.15, 0.14, 1)
    b.inputs["Roughness"].default_value = 0.55
    me.materials.append(m)
    fl = bpy.data.objects.new("ENIAC_Stage_Floor", me)
    stage.objects.link(fl)

    _light(stage, "ENIAC_Stage_Sun", 'SUN', (0, 0, 10),
           (math.radians(38), math.radians(12), math.radians(35)), 2.4, angle=math.radians(3))
    _light(stage, "ENIAC_Stage_Ceiling", 'AREA', (0.3, 0, 4.2), (0, 0, 0), 1100, size=(9.0, 4.6))
    _light(stage, "ENIAC_Stage_KeyClose", 'AREA', (0, 0, -50), (0, 0, 0), 0, size=(1.2, 1.2))

    world = bpy.data.worlds.new("ENIAC_World")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.55, 0.57, 0.6, 1)
    bg.inputs["Strength"].default_value = 0.35
    scene.world = world

    # bottom run front y, top run front y (metres)
    yb = bpy.data.objects["ENIAC_Acc_05"].matrix_world.translation.y
    yt = bpy.data.objects["ENIAC_Acc_17"].matrix_world.translation.y
    cams = {}
    cams["front"] = _camera(stage, "ENIAC_Cam_Front", (0.345, yt - 0.3, 1.3), (0.345, -20, 1.3), ortho=9.85)
    cams["side"] = _camera(stage, "ENIAC_Cam_Side", (14, 0, 1.3), (-10, 0, 1.3), ortho=7.6)
    cams["top"] = _camera(stage, "ENIAC_Cam_Top", (0.0, 0, 25), (0.0, 0.0001, 0), ortho=11.2)
    cams["3q"] = _camera(stage, "ENIAC_Cam_3Q", (10.6, 1.6, 4.4), (-0.6, -0.4, 0.9), lens=24)
    cams["rear"] = _camera(stage, "ENIAC_Cam_Rear", (6.8, yb - 6.6, 2.4), (0.6, yb - 0.6, 1.2), lens=30)

    def close(key, cell, dist, h, side, look_h, lens, rear=False):
        o, f, r = _cell_frame(cell)
        if rear:
            o = o - f * 24 * IN
            f = -f
            r = -r
        loc = o + f * dist + r * side + Vector((0, 0, h))
        cams[key] = _camera(stage, "ENIAC_Cam_" + key.capitalize(), loc, o + Vector((0, 0, look_h)), lens=lens)

    close("close_acc", "ENIAC_Acc_05", 1.55, 1.4, -0.35, 1.32, 45)
    close("close_mult", "ENIAC_Mult_P2", 2.4, 1.45, 0.45, 1.3, 35)
    close("close_ct_prt", "ENIAC_Prt_P1", 3.2, 1.5, 0.4, 1.25, 35)
    close("close_rear", "ENIAC_Acc_05", 2.9, 1.7, 1.1, 1.25, 32, rear=True)
    close("close_cables", "ENIAC_Acc_05", 2.3, 1.25, 0.25, 0.95, 32)
    # inside corner of the U between the bottom run (Acc 9) and the leg (Acc 10)
    o9 = bpy.data.objects["ENIAC_Acc_09"].matrix_world.translation
    o10 = bpy.data.objects["ENIAC_Acc_10"].matrix_world.translation
    tgt = Vector((o10.x + 0.12, o9.y + 0.2, 0.75))
    cams["corner"] = _camera(stage, "ENIAC_Cam_Corner", tgt + Vector((1.7, 1.25, 0.85)), tgt, lens=28)
    for k, c in cams.items():
        c["eniac_view"] = k
    scene.camera = cams["3q"]

    sc = scene
    sc.render.engine = 'BLENDER_EEVEE'
    ee = sc.eevee
    for attr, val in (("taa_render_samples", 48), ("use_shadows", True), ("use_raytracing", True),
                      ("shadow_ray_count", 2), ("shadow_step_count", 8), ("use_gtao", True)):
        if hasattr(ee, attr):
            setattr(ee, attr, val)
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.render.film_transparent = False
    sc.view_settings.view_transform = 'AgX'
    try:
        sc.view_settings.look = 'AgX - Medium High Contrast'
    except TypeError:
        pass
    sc.view_settings.exposure = 0.0
    return cams


def render_all(only=None):
    sc = bpy.context.scene
    want = only or [s for s in os.environ.get("ENIAC_ONLY", "").split(",") if s] or \
        ["front", "side", "top", "3q", "rear", "close_acc", "close_mult", "close_ct_prt", "close_rear",
         "close_cables", "corner"]
    os.makedirs(FINAL, exist_ok=True)
    key = bpy.data.objects["ENIAC_Stage_KeyClose"]
    ceiling = bpy.data.objects["ENIAC_Stage_Ceiling"]
    done = []
    for k in want:
        cam = next(o for o in bpy.data.objects if o.get("eniac_view") == k)
        sc.camera = cam
        if k.startswith("close") or k == "corner":
            # soft key light up and to the left of the camera, aimed at the subject
            M = cam.matrix_world
            key.location = M @ Vector((-0.6, 0.7, 0.3))
            key.rotation_euler = cam.rotation_euler
            key.data.energy = 90
            ceiling.data.energy = 800
        else:
            key.data.energy = 0
            ceiling.data.energy = 250 if k == "top" else 1100
        sc.render.filepath = os.path.join(FINAL, "final_%s.png" % k)
        bpy.ops.render.render(write_still=True)
        done.append(sc.render.filepath)
    key.data.energy = 0
    return done
