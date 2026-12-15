"""Optimise the Xerox Alto, save it as Xerox_Alto.optimised.blend and export a Draco GLB (source .blend untouched).

  Blender --background Xerox_Alto.blend --python scripts/export.py [-- OUT.glb]

Default output: xerox-alto.glb next to the .blend, copied to 3d-web/public/xerox-alto.glb.
Separable parts stay separate nodes for the app: Main Unit, Keyboard, Mouse, Display (screen),
CRT Glass, CRT Seal, Power Switch, monitor body, plus the small Group#5 / Group#13 meshes.
Optimisation: Main Unit children joined into one mesh (the main switch label split off as `Power Switch`), monitor body + rear grille joined,
connectors and grille decimated, coincident vertices merged, unused slots/materials dropped,
Draco-compressed geometry.
"""
import bpy, bmesh, os, sys, shutil

BLEND = bpy.data.filepath
ROOT = os.path.dirname(BLEND)
PUBLIC = os.path.normpath(os.path.join(ROOT, '..', '..', '..', '3d-web', 'public'))
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = argv[0] if argv else os.path.join(ROOT, 'xerox-alto.glb')
OPT_BLEND = os.path.join(ROOT, 'Xerox_Alto.optimised.blend')
D = bpy.data.objects

def tris(objs):
    return sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs if o.type == 'MESH')
before = tris(D)

# single-user meshes, decimate small/hidden detail, apply modifiers
for o in [o for o in D if o.type == 'MESH']:
    o.data = o.data.copy()
dg = bpy.context.evaluated_depsgraph_get()
def decimate(o, ratio):
    m = o.modifiers.new('dec', 'DECIMATE'); m.ratio = ratio
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    o.modifiers.clear(); o.data = me
for o in list(D):
    if o.type == 'MESH' and 'pinConnecter' in o.name:
        decimate(o, 0.4)
decimate(D['Display Rear Grille'], 0.4)

def join(objs, active, name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = active
    bpy.ops.object.join()
    active.name = name; active.data.name = name
    return active

main = D['Main Unit']
join([o for o in main.children if o.type == 'MESH'], D['Group#12:faces'], 'Main Unit Body')
join([D['Display Body'], D['Display Rear Grille']], D['Display Body'], 'Monitor Body')

def split_material(obj, matname, name):
    """Cut the faces using material `matname` out of `obj` into their own object (the app presses it as a button)."""
    idx = {i for i, s in enumerate(obj.material_slots) if s.material and s.material.name == matname}
    new = obj.copy(); new.data = obj.data.copy(); new.name = name; new.data.name = name
    for c in obj.users_collection: c.objects.link(new)
    for o, keep in ((obj, False), (new, True)):
        bm = bmesh.new(); bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if (f.material_index in idx) != keep], context='FACES')
        bm.to_mesh(o.data); bm.free()
    return new

# the main switch's label is a quad of its own: the app's power button
split_material(D['Main Unit Body'], 'Alto_MainSw', 'Power Switch')

# clean up every mesh
for o in [o for o in D if o.type == 'MESH']:
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00002)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(o.data); bm.free()
    used = {p.material_index for p in o.data.polygons}
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True); bpy.context.view_layer.objects.active = o
    for i in reversed(range(len(o.material_slots))):
        if i not in used:
            o.active_material_index = i
            bpy.ops.object.material_slot_remove()

bpy.ops.outliner.orphans_purge(do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=OPT_BLEND)

bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=True, export_apply=True,
                          export_yup=True, export_extras=True, export_image_format='AUTO',
                          export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
                          export_draco_position_quantization=14, export_draco_normal_quantization=10,
                          export_draco_texcoord_quantization=12,
                          export_cameras=False, export_lights=False)
print('EXPORTED', OUT, os.path.getsize(OUT) // 1024, 'KB', 'tris', before, '->', tris(D), 'objects', len(D))
if not argv and os.path.isdir(PUBLIC):
    shutil.copy2(OUT, os.path.join(PUBLIC, 'xerox-alto.glb'))
    print('COPIED', os.path.join(PUBLIC, 'xerox-alto.glb'))
