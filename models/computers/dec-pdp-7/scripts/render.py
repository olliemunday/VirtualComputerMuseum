"""Preview renders (adds a temporary floor; the .blend is not saved).

  Blender --background dec-pdp-7.blend --python scripts/render.py -- OUTDIR view [view ...] [res=WxH] [samples=N]
"""
import bpy, sys
from mathutils import Vector

CAMS = {  # name: (location m, target m, lens mm)
    'hero': ((-2.5, -4.0, 1.75), (0.0, -0.3, 0.85), 40),
    'front': ((0.0, -6.0, 1.0), (0.0, 0.0, 0.88), 60),
    'right': ((3.2, -3.4, 1.5), (0.0, -0.3, 0.85), 40),
    'left': ((-6.0, -0.2, 1.0), (0.0, -0.2, 0.88), 60),
    'rear': ((2.4, 4.2, 1.8), (0.0, 0.0, 0.85), 40),
    'top': ((0.0, -0.9, 6.0), (0.0, -0.4, 0.8), 50),
    'bay2': ((-0.25, -2.6, 1.3), (0.0, -0.5, 1.2), 50),
    'console': ((-0.12, -1.25, 1.05), (0.0, -0.5, 0.81), 50),
    'reader': ((0.35, -1.25, 1.15), (0.0, -0.5, 1.01), 50),
    'indicator': ((-0.7, -1.1, 1.62), (-0.5, -0.34, 1.67), 50),
    'table': ((-1.6, -2.4, 1.5), (0.0, -0.9, 0.7), 40),
    'base': ((-1.4, -1.6, 0.45), (-0.5, -0.34, 0.1), 40),
}


def setup_floor(sc, z=0.0):
    me = bpy.data.meshes.new('tmp_floor')
    s = 30.0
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


def main(outdir, views, res=(1600, 1200), samples=96):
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
res, samples, views = (1600, 1200), 96, []
for a in argv[1:]:
    if a.startswith('res='):
        res = tuple(int(x) for x in a[4:].split('x'))
    elif a.startswith('samples='):
        samples = int(a[8:])
    else:
        views.append(a)
main(out, views, res, samples)
