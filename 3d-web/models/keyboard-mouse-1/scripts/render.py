"""Preview renders (adds a temporary floor; the .blend is not saved).

  Blender --background keyboard-mouse-1.blend --python scripts/render.py -- OUTDIR view [view ...] [res=WxH] [samples=N]
Views ending in _under hide the floor and the cables and look up from below (the keyboard as if flipped towards you).
"""
import bpy, math, sys
from mathutils import Vector, Quaternion

CAMS = {  # name: (location m, target m, lens mm)
    'hero': ((-0.30, -0.62, 0.42), (0.06, 0.01, 0.0), 36),
    'top': ((0.045, 0.02, 1.15), (0.045, 0.02, 0.0), 32),
    'front': ((0.045, -1.1, 0.14), (0.045, 0.0, 0.025), 55),
    'left': ((-1.05, -0.02, 0.07), (0.0, -0.02, 0.022), 85),
    'rear': ((0.25, 0.85, 0.40), (0.05, 0.05, 0.01), 40),
    'keys': ((-0.13, -0.24, 0.17), (-0.12, 0.0, 0.025), 50),
    'hotkeys': ((0.05, -0.10, 0.20), (0.05, 0.085, 0.03), 45),
    'numpad': ((0.20, -0.20, 0.17), (0.17, 0.02, 0.025), 55),
    'mouse': ((0.20, -0.16, 0.13), (0.325, -0.012, 0.018), 60),
    'mouse_front': ((0.42, 0.10, 0.10), (0.325, -0.01, 0.018), 60),
    'mouse_side': ((0.56, -0.015, 0.025), (0.325, -0.015, 0.019), 85),
    'mouse_top': ((0.325, -0.015, 0.45), (0.325, -0.015, 0.0), 70),
    'plugs': ((0.02, 0.17, 0.10), (0.09, 0.26, 0.004), 55),
    'kb_under': ((0.0, -0.06, -0.80), (0.0, -0.02, 0.0), 30),
    'mouse_under': ((0.325, -0.03, -0.30), (0.325, -0.012, 0.0), 60),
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
    b.inputs['Base Color'].default_value = (0.16, 0.16, 0.165, 1)
    b.inputs['Roughness'].default_value = 0.55
    me.materials.append(m)
    return ob


def main(outdir, views, res=(1600, 1000), samples=96):
    sc = bpy.context.scene
    floor = setup_floor(sc)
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
    cables = bpy.data.collections.get('KBM1_Cables')
    out = []
    for v in views:
        under = v.endswith('_under')
        floor.hide_render = under
        if cables:
            cables.hide_render = under
        loc, tgt, lens = CAMS[v]
        cam.location = loc
        cam.data.lens = lens
        q = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y')
        if v == 'mouse_under':
            q = q @ Quaternion((0.0, 0.0, 1.0), math.pi)     # cable end at the top of the frame
        cam.rotation_euler = q.to_euler()
        sc.render.filepath = '%s/%s.png' % (outdir, v)
        bpy.ops.render.render(write_still=True)
        out.append(sc.render.filepath)
    return out


argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = argv[0]
VIEWS = [a for a in argv[1:] if '=' not in a]
opts = dict(a.split('=') for a in argv[1:] if '=' in a)
RES = tuple(int(x) for x in opts.get('res', '1600x1000').split('x'))
print('RENDERED', main(OUT, VIEWS, RES, int(opts.get('samples', 96))))
