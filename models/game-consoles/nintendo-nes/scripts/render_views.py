"""Render review views of an NES-001 .blend without saving it.

Usage:
  Blender -b NES-001_final.blend --python scripts/render_views.py -- <out_dir> [view ...]

Adds a temporary camera, lights and a light studio world in memory only.
The .blend on disk is never written. Views: front back left right top q34
q34_rear under, plus close-ups flap power ports grille rear side_av
side_vents flap_open, and bay_open_top (flap open and hidden, straight down) / bay_open_low / flap_hinge (flap open, upper shell hidden). Default: all.
"""
import bpy, sys, os, math
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
out_dir = argv[0] if argv else "/tmp/nes_renders"
os.makedirs(out_dir, exist_ok=True)
MM = 0.001

# name -> (camera location mm, target mm, ortho scale mm or None for perspective lens mm)
VIEWS = {
    "front":    ((0, -900, 45), (0, 0, 45), ("ORTHO", 290)),
    "back":     ((0, 900, 45), (0, 0, 45), ("ORTHO", 290)),
    "left":     ((-900, 0, 45), (0, 0, 45), ("ORTHO", 230)),
    "right":    ((900, 0, 45), (0, 0, 45), ("ORTHO", 230)),
    "top":      ((0, 0, 900), (0, 0, 0), ("ORTHO", 290)),
    "under":    ((0, 0, -900), (0, 0, 0), ("ORTHO", 290)),
    "q34":      ((-420, -560, 380), (0, 0, 35), ("PERSP", 62)),
    "q34_rear": ((470, 560, 360), (0, 0, 35), ("PERSP", 62)),
    "flap":     ((-110, -380, 150), (-30, -97, 66), ("PERSP", 62)),
    "flap_open":((-170, -330, 260), (-22, -80, 70), ("PERSP", 85)),
    "power":    ((-150, -300, 75), (-63, -98, 25), ("PERSP", 85)),
    "ports":    ((120, -290, 70), (75, -97, 28), ("PERSP", 85)),
    "grille":   ((-60, -170, 260), (75, -10, 86), ("PERSP", 70)),
    "rear":     ((150, 330, 90), (80, 95, 22), ("PERSP", 95)),
    "side_av":  ((360, 150, 70), (120, 50, 24), ("PERSP", 105)),
    "side_vents":((-340, -120, 40), (-122, -10, 22), ("PERSP", 70)),
    # Bay views with the flap at -65 deg. The raised flap covers the opening in
    # plan, so bay_open_top hides the flap parts to look straight down;
    # flap_hinge hides the upper shell to show the left pivot pin.
    "bay_open_top":((-20, -77, 600), (-20, -77, 0), ("PERSP", 85)),
    "bay_open_low":((-20, -330, 67), (-20, -40, 63), ("PERSP", 60)),
    "flap_hinge":((-230, -170, 140), (-94, -66, 84), ("PERSP", 105)),
}
OPEN_VIEWS = ("flap_open", "bay_open_top", "bay_open_low", "flap_hinge")
HIDE = {"bay_open_top": lambda o: o.parent is not None and o.parent.name == "Cartridge flap pivot",
        "flap_hinge": lambda o: o.name == "Upper shell"}
sel = argv[1:] or list(VIEWS)

scn = bpy.context.scene
scn.render.engine = 'BLENDER_EEVEE'
scn.render.resolution_x = 1200
scn.render.resolution_y = 900
scn.render.resolution_percentage = 100
scn.render.film_transparent = False
try:
    scn.view_settings.view_transform = 'Standard'
    scn.view_settings.look = 'None'
except Exception:
    pass
try:
    scn.eevee.taa_render_samples = 64
    scn.eevee.use_shadows = True
except Exception:
    pass
try:
    scn.eevee.use_raytracing = True   # keeps world light from flooding deep recesses
except Exception:
    pass

world = bpy.data.worlds.new("_review_world")
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (0.82, 0.83, 0.85, 1)
bg.inputs[1].default_value = 0.26
scn.world = world

def add_light(name, typ, loc, energy, size, rot_target=(0, 0, 0.04)):
    ld = bpy.data.lights.new(name, typ)
    ld.energy = energy
    if typ == 'AREA':
        ld.size = size
    ob = bpy.data.objects.new(name, ld)
    scn.collection.objects.link(ob)
    ob.location = loc
    d = Vector(rot_target) - Vector(loc)
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return ob

add_light("_key", 'AREA', (-0.25, -0.35, 1.0), 9, 0.9)
add_light("_fill", 'AREA', (0.45, -0.7, 0.3), 6, 1.2)
add_light("_rim", 'AREA', (0.2, 0.8, 0.6), 7, 1.0)
add_light("_under", 'AREA', (0.0, 0.0, -0.6), 2.5, 1.0)

# Floor-free studio: no ground plane, so the underside view stays readable.
cd = bpy.data.cameras.new("_review_cam")
cam = bpy.data.objects.new("_review_cam", cd)
scn.collection.objects.link(cam)
scn.camera = cam
cd.clip_start = 0.005
cd.clip_end = 5

pivot = bpy.data.objects.get("Cartridge flap pivot")
for o in bpy.data.objects:
    if o.type == 'MESH' and o.hide_render:
        o["_rv_hidden"] = True   # remember objects already hidden in the file (never saved)
for v in sel:
    loc, tgt, (mode, val) = VIEWS[v]
    if pivot:
        pivot.rotation_euler.x = math.radians(-65) if v in OPEN_VIEWS else 0.0
    cam.location = Vector(loc) * MM
    d = Vector(tgt) * MM - cam.location
    up = 'Y' if v not in ("top", "under") else 'Y'
    q = d.to_track_quat('-Z', 'Y')
    if v == "top":
        cam.rotation_euler = (0, 0, 0)
    elif v == "under":
        cam.rotation_euler = (math.pi, 0, 0)
    else:
        cam.rotation_euler = q.to_euler()
    if mode == "ORTHO":
        cd.type = 'ORTHO'
        cd.ortho_scale = val * MM
    else:
        cd.type = 'PERSP'
        cd.lens = val
    for o in bpy.data.objects:
        if o.type == 'MESH':
            o.hide_render = bool(HIDE.get(v, lambda _o: False)(o)) or o.get("_rv_hidden", False)
    scn.render.filepath = os.path.join(out_dir, v + ".png")
    bpy.ops.render.render(write_still=True)
    print("rendered", scn.render.filepath)
if pivot:
    pivot.rotation_euler.x = 0.0
