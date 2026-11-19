"""Preview renders (adds a temporary floor; the .blend is not saved).

  Blender --background acorn-a3010.blend --python scripts/render.py -- OUTDIR view [view ...] [res=WxH] [samples=N]
"""
import bpy, math, sys
from mathutils import Vector

CAMS = {  # name: (location m, target m, lens mm)
    'hero': ((-0.36, -0.70, 0.46), (0.0, 0.01, 0.03), 40),
    'top': ((0.0, -0.30, 1.20), (0.0, 0.0, 0.03), 40),
    'front': ((0.0, -1.3, 0.16), (0.0, 0.0, 0.035), 55),
    'left': ((-1.3, 0.0, 0.05), (0.0, 0.0, 0.035), 70),
    'right': ((1.3, 0.0, 0.05), (0.0, 0.0, 0.035), 70),
    'rear': ((0.0, 1.3, 0.12), (0.0, 0.0, 0.03), 55),
    'rear_angle': ((-0.25, 0.62, 0.28), (0.0, 0.08, 0.03), 40),
    'ports': ((0.0, 0.42, 0.09), (0.0, 0.13, 0.02), 45),
    'floppy': ((0.50, 0.12, 0.10), (0.24, 0.07, 0.04), 50),
    'badge': ((0.14, -0.20, 0.22), (0.17, 0.0, 0.055), 50),
    'keys': ((-0.12, -0.32, 0.25), (-0.08, -0.04, 0.04), 50),
    'logo': ((-0.20, -0.06, 0.30), (-0.18, 0.08, 0.07), 50),
    'power': ((-0.30, 0.36, 0.11), (-0.18, 0.13, 0.035), 60),
    'mouse': ((0.40, -0.20, 0.16), (0.30, -0.035, 0.012), 50),
    'mouse_plug': ((-0.02, 0.27, 0.06), (-0.049, 0.134, 0.015), 60),
    'switch': ((-0.215, 0.26, 0.05), (-0.193, 0.134, 0.0164), 70),
}


def setup_floor(sc, z=0.0):
    me = bpy.data.meshes.new('tmp_floor')
    s = 6.0
    me.from_pydata([(-s, -s, z), (s, -s, z), (s, s, z), (-s, s, z)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new('tmp_floor', me)
    sc.collection.objects.link(ob)
    m = bpy.data.materials.new('tmp_floor')
    if m.node_tree is None:
        m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (0.32, 0.32, 0.33, 1)
    b.inputs['Roughness'].default_value = 0.6
    me.materials.append(m)
    return ob


def main(outdir, views, res=(1600, 1000), samples=96):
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
    cam = sc.camera
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.cycles.samples = samples
    sc.render.image_settings.file_format = 'PNG'
    for v in views:
        loc, tgt, lens = CAMS[v]
        cam.location = loc
        cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        cam.data.lens = lens
        sc.render.filepath = '%s/%s.png' % (outdir, v)
        bpy.ops.render.render(write_still=True)


argv = sys.argv[sys.argv.index('--') + 1:]
out = argv[0]
res, samples, views = (1600, 1000), 96, []
for a in argv[1:]:
    if a.startswith('res='):
        res = tuple(int(x) for x in a[4:].split('x'))
    elif a.startswith('samples='):
        samples = int(a[8:])
    else:
        views.append(a)
main(out, views, res, samples)
