"""Preview renders (adds a temporary floor under the stand; the .blend is not saved).

  Blender --background teletype-model-33-asr.blend --python scripts/render.py -- OUTDIR view [view ...]
          [res=WxH] [samples=N] [lid=DEG] [hide=Name,Name]

The floor is at z = -0.6223 m, under the feet of the pedestal stand.  hide=Stand,StandFeet renders
the console alone (floating; add your own desk).
"""
import bpy, math, sys
from mathutils import Vector

PFX = 'TTY33_'
CAMS = {  # name: (location m, target m, lens mm)
    'full': ((-1.25, -2.05, 0.55), (0.0, 0.0, -0.2), 50),
    'full_front': ((0.0, -3.0, -0.1), (0.0, 0.0, -0.22), 80),
    'full_side': ((3.0, 0.0, -0.1), (0.0, 0.0, -0.22), 80),
    'full_rear': ((1.1, 2.1, 0.5), (0.0, 0.0, -0.2), 50),
    'hero': ((-0.62, -0.98, 0.66), (0.0, 0.0, 0.09), 50),
    'front': ((0.0, -1.9, 0.28), (0.0, 0.0, 0.10), 80),
    'left': ((-1.9, 0.0, 0.14), (0.0, 0.0, 0.10), 80),
    'right': ((0.95, -0.85, 0.5), (0.02, 0.0, 0.09), 50),
    'rside': ((1.9, 0.0, 0.14), (0.0, 0.0, 0.10), 80),
    'rear': ((0.5, 1.15, 0.6), (0.0, 0.0, 0.1), 50),
    'top': ((0.0, -0.75, 1.25), (0.0, -0.01, 0.1), 60),
    'keyboard': ((0.0, -0.52, 0.5), (0.0, -0.13, 0.09), 60),
    'punch_reader': ((-0.62, -0.5, 0.42), (-0.2, -0.08, 0.1), 60),
    'lid_open': ((-0.3, -0.75, 0.62), (0.0, 0.0, 0.14), 50),
    'window': ((0.0, -0.32, 0.62), (0.0, 0.0, 0.2), 50),
}


def setup_floor(sc):
    m = bpy.data.materials.new('tmp_floor')
    if m.node_tree is None:
        m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (0.32, 0.32, 0.33, 1)
    b.inputs['Roughness'].default_value = 0.6
    for name, x0, x1, y0, y1, z0, z1 in (('tmp_floor', -30, 30, -30, 30, -0.6323, -0.6223),):
        me = bpy.data.meshes.new(name)
        v = [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        me.from_pydata(v, [], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
        me.materials.append(m)
        sc.collection.objects.link(bpy.data.objects.new(name, me))


def main(outdir, views, res=(1600, 1200), samples=96, lid=None, hide=()):
    sc = bpy.context.scene
    setup_floor(sc)
    for n in hide:
        ob = bpy.data.objects.get(PFX + n)
        if ob:
            ob.hide_render = True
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
        angle = lid if lid is not None else (70.0 if v == 'lid_open' else 0.0)
        bpy.data.objects[PFX + 'Lid'].rotation_euler = (-math.radians(angle), 0.0, 0.0)   # opens upward
        cam.location = loc
        cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        cam.data.lens = lens
        sc.render.filepath = '%s/%s.png' % (outdir, v)
        bpy.ops.render.render(write_still=True)


argv = sys.argv[sys.argv.index('--') + 1:]
out = argv[0]
res, samples, views, lid, hide = (1600, 1200), 96, [], None, ()
for a in argv[1:]:
    if a.startswith('res='):
        res = tuple(int(x) for x in a[4:].split('x'))
    elif a.startswith('samples='):
        samples = int(a[8:])
    elif a.startswith('lid='):
        lid = float(a[4:])
    elif a.startswith('hide='):
        hide = tuple(a[5:].split(','))
    else:
        views.append(a)
main(out, views, res, samples, lid, hide)
