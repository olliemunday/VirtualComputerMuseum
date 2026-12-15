"""Optimise the Teletype Model 33 ASR and export it as a Draco-compressed GLB (the .blend is not modified).

  Blender --background teletype-model-33-asr.blend --python scripts/export.py [-- [--no-stand] [OUT.glb]]

Default output: teletype-model-33-asr.glb next to the .blend, copied to 3d-web/public/.
--no-stand: desktop variant without the stand, its feet and the chad box that hangs into it
  (default output teletype-model-33-asr-no-stand.glb). The machine base is already at z=0.
Optimisation:
  * every static part is joined into one mesh (TTY33_Body), one glTF primitive per material
  * parts the app may move or hide stay separate nodes with their origins and custom properties:
      Lid (its window, logo and cutting edge joined into it; hinge origin), Paper, PaperRoll, Platen,
      PlatenKnob, Carriage, Stand, StandFeet, and every key under TTY33_Keyboard
  * coincident vertices are merged, loose geometry dropped
  * textures keep their PNG format (the legend atlas needs alpha; the paper texture is meant to be
    replaced by a canvas, see PAPER_RIG.md); geometry is Draco-compressed
"""
import bpy, bmesh, os, sys, shutil

NAME = 'teletype-model-33-asr'
ROOT = os.path.dirname(bpy.data.filepath)
PUBLIC = os.path.normpath(os.path.join(ROOT, '..', '..', '..', '3d-web', 'public'))
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
NO_STAND = '--no-stand' in argv
argv = [a for a in argv if a != '--no-stand']
if NO_STAND:
    NAME += '-no-stand'
OUT = argv[0] if argv else os.path.join(ROOT, NAME + '.glb')
PFX = 'TTY33_'

STAND = ['Stand', 'StandFeet', 'ChadBox']
MOVING = ['Lid', 'Paper', 'PaperRoll', 'Platen', 'PlatenKnob', 'Carriage'] + ([] if NO_STAND else ['Stand', 'StandFeet'])

root = bpy.data.objects[PFX + 'Root']
keyboard = bpy.data.objects[PFX + 'Keyboard']
meshes = [o for o in root.children_recursive if o.type == 'MESH']
if NO_STAND:
    meshes = [o for o in meshes if o.name not in {PFX + n for n in STAND}]
lid = bpy.data.objects[PFX + 'Lid']
lid_parts = [o for o in lid.children_recursive if o.type == 'MESH']
keys = [o for o in keyboard.children if o.type == 'MESH' and (o.name.startswith(PFX + 'Key_') or o.name == PFX + 'SpaceBar')]
moving = [bpy.data.objects[PFX + n] for n in MOVING]
static = [o for o in meshes if o not in moving and o not in lid_parts and o not in keys]


def join(target, parts):
    bpy.ops.object.select_all(action='DESELECT')
    for o in [target] + parts:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.join()


# make every mesh single-user (and modifier-free) so join and cleanup don't touch shared data
dg = bpy.context.evaluated_depsgraph_get()
for o in meshes:
    if o.modifiers or o.data.users > 1:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        o.modifiers.clear()
        o.data = me

join(lid, lid_parts)

# join the static parts into TTY33_Body, origin at the root
body = static[0]
join(body, static[1:])
body.name = body.data.name = PFX + 'Body'
mw = body.matrix_world.copy()
body.parent = root
body.data.transform(root.matrix_world.inverted() @ mw)
body.matrix_world = root.matrix_world.copy()

out_meshes = [body] + moving + keys
for o in out_meshes:
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00005)
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context='VERTS')
    bm.to_mesh(o.data)
    bm.free()
    used = {p.material_index for p in o.data.polygons}
    bpy.context.view_layer.objects.active = o
    for i in reversed(range(len(o.material_slots))):
        if i not in used:
            o.active_material_index = i
            bpy.ops.object.material_slot_remove()

bpy.ops.object.select_all(action='DESELECT')
for ob in [root, keyboard] + out_meshes:
    ob.hide_set(False)
    ob.select_set(True)
bpy.context.view_layer.objects.active = root
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=True, export_apply=True,
                          export_yup=True, export_extras=True, export_image_format='AUTO',
                          export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
                          export_draco_position_quantization=14, export_draco_normal_quantization=10,
                          export_draco_texcoord_quantization=12,
                          export_cameras=False, export_lights=False)
tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in out_meshes)
mats = {s.material.name for o in out_meshes for s in o.material_slots if s.material}
print('EXPORTED', OUT, os.path.getsize(OUT) // 1024, 'KB', 'tris', tris, 'materials', len(mats),
      'mesh nodes', len(out_meshes))
if not argv and os.path.isdir(PUBLIC):
    shutil.copy2(OUT, os.path.join(PUBLIC, NAME + '.glb'))
    print('COPIED', os.path.join(PUBLIC, NAME + '.glb'))
