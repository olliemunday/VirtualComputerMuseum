"""Preview renders.  blender -b intel-intellec-8.blend -P scripts/render.py -- outdir view [view ...]"""
import bpy, sys
from mathutils import Vector

CAMS = {  # name: (location m, target m, lens)
    'hero': ((-0.55, -0.85, 0.45), (0.0, -0.02, 0.09), 55),
    'front': ((0.0, -1.5, 0.095), (0.0, 0.0, 0.095), 85),
    'panel_left': ((-0.05, -0.42, 0.14), (-0.09, -0.15, 0.1), 60),
    'panel_right': ((0.23, -0.42, 0.14), (0.15, -0.15, 0.1), 60),
    'rear': ((0.6, 0.95, 0.4), (0.0, 0.05, 0.09), 55),
    'rear_straight': ((0.0, 1.4, 0.095), (0.0, 0.0, 0.095), 85),
    'side': ((-1.2, 0.0, 0.1), (0.0, 0.0, 0.09), 85),
    'top': ((-0.3, -0.6, 0.9), (0.0, 0.0, 0.08), 55),
}
argv = sys.argv[sys.argv.index('--') + 1:]
outdir, views = argv[0], argv[1:] or ['hero']
sc = [s for s in bpy.data.scenes if not s.name.startswith('INT8_')][0]
cam = sc.camera
sc.render.resolution_x, sc.render.resolution_y = 1400, 875
sc.render.resolution_percentage = 100
sc.cycles.samples = int(next((v[2:] for v in views if v.startswith('s=')), 48))
views = [v for v in views if not v.startswith('s=')]
for v in views:
    loc, tgt, lens = CAMS[v]
    cam.location = loc
    cam.data.lens = lens
    cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = '%s/%s.png' % (outdir, v)
    bpy.ops.render.render(write_still=True, scene=sc.name)
