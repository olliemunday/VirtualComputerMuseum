"""Preview renders.  exec with VIEWS = [...names] and optional RES, SAMPLES, OUTDIR in the namespace."""
import bpy, math
from mathutils import Vector

ROOT = '/Volumes/Extreme Pro/Projects/Virtual iMac/models/computers/compaq-deskpro-386'
CAMS = {  # name: (location m, target m, lens)
    'hero': ((-0.62, -0.95, 0.42), (0.0, -0.03, 0.07), 60),
    'front': ((0.0, -1.45, 0.20), (0.0, 0.0, 0.085), 80),
    'front_high': ((0.0, -1.25, 0.55), (0.0, -0.05, 0.08), 70),
    'left_detail': ((-0.22, -0.52, 0.16), (-0.15, -0.2, 0.095), 70),
    'drives': ((0.12, -0.55, 0.17), (0.07, -0.2, 0.095), 60),
    'rear': ((0.72, 0.95, 0.42), (0.0, 0.05, 0.08), 60),
    'rear_straight': ((0.0, 1.3, 0.12), (0.0, 0.0, 0.09), 80),
    'psu': ((0.3, 0.55, 0.14), (0.16, 0.2, 0.09), 70),
    'slots': ((-0.22, 0.6, 0.14), (-0.08, 0.2, 0.085), 70),
    'top': ((-0.5, -0.7, 1.0), (0.0, 0.0, 0.05), 60),
}


def render(views, res=(1400, 875), samples=64, outdir=ROOT + '/renders', suffix=''):
    sc = bpy.data.scenes[0] if not bpy.context.scene.name.startswith('Scene') else bpy.context.scene
    for s in bpy.data.scenes:
        if not s.name.endswith('DecalAtlas'):
            sc = s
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
        d = Vector(tgt) - Vector(loc)
        cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = '%s/%s%s.png' % (outdir, v, suffix)
        bpy.ops.render.render(write_still=True, scene=sc.name)
        out.append(sc.render.filepath)
    return out


RESULT = render(globals().get('VIEWS', ['hero']), globals().get('RES', (1400, 875)),
                globals().get('SAMPLES', 64), globals().get('OUTDIR', ROOT + '/renders'),
                globals().get('SUFFIX', ''))
