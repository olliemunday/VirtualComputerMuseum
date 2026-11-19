"""Preview renders.  exec with VIEWS, OUTDIR and optional RES, SAMPLES, TILT_DEG in the namespace.
Adds a temporary floor; do not save the file afterwards."""
import bpy, math
from mathutils import Vector

CAMS = {  # name: (location m, target m, lens mm)
    'hero': ((-0.62, -0.92, 0.46), (0.0, 0.0, 0.2), 55),
    'front': ((0.0, -1.35, 0.24), (0.0, 0.0, 0.2), 70),
    'side': ((-1.3, 0.0, 0.22), (0.0, 0.0, 0.19), 70),
    'rear': ((0.7, 0.95, 0.45), (0.0, 0.02, 0.19), 55),
    'rear_straight': ((0.0, 1.3, 0.25), (0.0, 0.0, 0.2), 70),
    'chin': ((0.18, -0.42, 0.12), (0.09, -0.05, 0.085), 70),
    'ports': ((0.12, 0.42, 0.06), (0.0, 0.05, 0.1), 50),
    'hinge': ((-0.35, 0.35, 0.3), (0.0, 0.04, 0.16), 60),
    'bezel_corner': ((-0.32, -0.38, 0.42), (-0.15, -0.06, 0.33), 70),
    'top': ((-0.4, -0.25, 0.95), (0.0, 0.02, 0.2), 50),
}


def setup_floor(sc):
    me = bpy.data.meshes.new('tmp_floor')
    s = 6.0
    me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new('tmp_floor', me)
    sc.collection.objects.link(ob)
    m = bpy.data.materials.new('tmp_floor')
    if m.node_tree is None:
        m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (0.16, 0.16, 0.165, 1)
    b.inputs['Roughness'].default_value = 0.55
    me.materials.append(m)


def render(views, outdir, res=(1400, 1050), samples=96):
    sc = bpy.context.scene
    setup_floor(sc)
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'METAL'
        prefs.get_devices()
        for dv in prefs.devices:
            dv.use = True
        sc.cycles.device = 'GPU'
    except Exception:
        pass
    if 'TILT_DEG' in globals():
        bpy.data.objects['LCD1_Head'].rotation_euler.x = math.radians(-TILT_DEG)
    cam = sc.camera
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.cycles.samples = samples
    sc.render.image_settings.file_format = 'PNG'
    out = []
    for v in views:
        loc, tgt, lens = CAMS[v]
        cam.location = loc
        cam.data.lens = lens
        cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = '%s/%s.png' % (outdir, v)
        bpy.ops.render.render(write_still=True)
        out.append(sc.render.filepath)
    return out


RESULT = render(VIEWS, OUTDIR, globals().get('RES', (1400, 1050)), globals().get('SAMPLES', 96))
