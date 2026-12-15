"""Optimise the PDP-7 and export it as a Draco-compressed GLB (the .blend is not modified).

  Blender --background dec-pdp-7.blend --python scripts/export.py [-- OUT.glb]

Default output: dec-pdp-7.glb next to the .blend, copied to 3d-web/public/dec-pdp-7.glb.
Optimisation:
  * every static part is joined into one mesh (PDP7_Body), one glTF primitive per material;
    the 10 doors stay separate nodes (origin on the hinge edge) so they can be opened in the app,
    and so does PDP7_Sw_POWER (origin on its pivot), the app's power switch
  * casters (hidden under the toe-kick) are rebuilt at low resolution by decimation
  * coincident vertices are merged, loose geometry dropped
  * the legend atlas is exported as JPEG; geometry is Draco-compressed
"""
import bpy, bmesh, os, sys, shutil

ROOT = os.path.dirname(bpy.data.filepath)
PUBLIC = os.path.normpath(os.path.join(ROOT, '..', '..', '..', '3d-web', 'public'))
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = argv[0] if argv else os.path.join(ROOT, 'dec-pdp-7.glb')
PFX = 'PDP7_'

root = bpy.data.objects[PFX + 'Root']
kids = [o for o in root.children_recursive if o.type == 'MESH']
doors = [o for o in kids if o.name.startswith(PFX + 'Door_')]
# the console POWER toggle stays its own node (origin on its pivot) so the app can flick it
switches = [o for o in kids if o.name == PFX + 'Sw_POWER']
static = [o for o in kids if o not in doors and o not in switches]

# low-poly casters: nobody sees them under the toe-kick
for o in static:
    if o.name == PFX + 'Casters':
        m = o.modifiers.new('dec', 'DECIMATE')
        m.ratio = 0.35

# make every mesh single-user and apply modifiers so join keeps the geometry
dg = bpy.context.evaluated_depsgraph_get()
for o in static + doors + switches:
    if o.modifiers:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        o.modifiers.clear()
        o.data = me

# join the static parts into PDP7_Body (origin at the root)
bpy.ops.object.select_all(action='DESELECT')
body = static[0]
for o in static:
    o.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.object.join()
body.name = PFX + 'Body'
body.data.name = PFX + 'Body'
# move the joined mesh's origin to the root so it sits at (0, 0, 0) under it
mw = body.matrix_world.copy()
body.data.transform(root.matrix_world.inverted() @ mw)
body.matrix_world = root.matrix_world.copy()

# clean: merge coincident vertices, remove loose bits
for o in [body] + doors + switches:
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00005)
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context='VERTS')
    bm.to_mesh(o.data)
    bm.free()

# drop unused material slots on the body
used = {p.material_index for p in body.data.polygons}
for i in reversed(range(len(body.material_slots))):
    if i not in used:
        body.active_material_index = i
        bpy.ops.object.material_slot_remove()

bpy.ops.object.select_all(action='DESELECT')
for ob in [root, body] + doors + switches:
    ob.hide_set(False)
    ob.select_set(True)
bpy.context.view_layer.objects.active = root
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=True, export_apply=True,
                          export_yup=True, export_extras=True, export_image_format='JPEG', export_image_quality=82,
                          export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
                          export_draco_position_quantization=14, export_draco_normal_quantization=10,
                          export_draco_texcoord_quantization=12,
                          export_cameras=False, export_lights=False)
tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in [body] + doors + switches)
print('EXPORTED', OUT, os.path.getsize(OUT) // 1024, 'KB', 'tris', tris, 'materials', len(body.material_slots),
      'nodes', 2 + len(doors) + len(switches))
if not argv and os.path.isdir(PUBLIC):
    shutil.copy2(OUT, os.path.join(PUBLIC, 'dec-pdp-7.glb'))
    print('COPIED', os.path.join(PUBLIC, 'dec-pdp-7.glb'))
