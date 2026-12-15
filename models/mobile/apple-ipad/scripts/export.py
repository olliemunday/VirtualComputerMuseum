"""Optimise the Apple iPad (1st gen) and export it as a Draco + WebP GLB for 3d-web (the .blend is not saved).

  blender -b --factory-startup apple-ipad.blend --python scripts/export.py [-- OUT.glb]

Default output: 3d-web/public/apple-ipad.glb. Run 3d-web/build.sh afterwards for the ?v= hash.

Orientation: the scene is already modelled glTF-style (Y up, front +z, origin bottom-centre, z 0 at the
back apex), so it is exported with export_yup=False: Blender coordinates pass through unchanged and the
iPad stands upright in portrait, screen facing +z. The lowest point is y = 0 (machines.ts: scale 1).

Optimisation:
  * only the `iPad` empty and its meshes are exported (no cameras, lights, source curves)
  * Mic Grille, Speaker Grille and Dock Connector are joined into Body (same material: fewer draw calls)
  * Glass is split by material: `Glass` = the clear window (top face only; the slab's bottom faces sit behind
    the display / under the opaque bezel and are never seen), `Glass Bezel` = the black printed border.
    frost.ts glassParts() matches meshes by name, so `Glass` can be swapped for clear glass on its own.
  * kept as named nodes: display, Home Button, Sleep Button, Volume Rocker, Rotation Lock, Back Logo,
    Back Wordmark (the CC BY-SA adapted meshes, see credits.txt), Body, Glass, Glass Bezel
  * textures: base colour 2048, ORM and normal downsized to 1024, all WebP; geometry Draco (16-bit positions,
    so flush inlays quantised per primitive stay flush)
"""
import bpy, bmesh, os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.dirname(HERE)
TEX = os.path.join(MODEL, 'textures')
PUBLIC = os.path.normpath(os.path.join(MODEL, '..', '..', '..', '3d-web', 'public'))
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.join(PUBLIC, 'apple-ipad.glb')

SIZES = {'ipad_body_basecolor.png': 2048, 'ipad_body_orm.png': 1024, 'ipad_body_normal.png': 1024}
WEBP_QUALITY = 90

root = bpy.data.objects['iPad']
O = bpy.data.objects


def select_only(objs, active):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = active


def keep_faces(o, keep):
    """Delete the faces of o for which keep(material_name, polygon) is False, then drop unused slots."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    names = [s.material.name if s.material else '' for s in o.material_slots]
    dead = [f for f in bm.faces if not keep(names[f.material_index], f)]
    bmesh.ops.delete(bm, geom=dead, context='FACES')
    bm.to_mesh(o.data)
    bm.free()
    prune_slots(o)


def prune_slots(o):
    used = {p.material_index for p in o.data.polygons}
    bpy.context.view_layer.objects.active = o
    for i in reversed(range(len(o.material_slots))):
        if i not in used:
            o.active_material_index = i
            bpy.ops.object.material_slot_remove()


# 1. textures: resolve from the model folder (works on a copy of the .blend too), downsize into a temp dir
tmp = tempfile.mkdtemp(prefix='ipad-export-')
for img in bpy.data.images:
    base = os.path.basename(img.filepath)
    if base not in SIZES:
        continue
    src = os.path.join(TEX, base)
    size = SIZES[base]
    im = bpy.data.images.load(src, check_existing=False)
    if im.size[0] != size:
        im.scale(size, size)
    dst = os.path.join(tmp, base)
    im.filepath_raw = dst
    im.file_format = 'PNG'
    im.save()
    bpy.data.images.remove(im)
    img.filepath = dst
    img.reload()
    print('TEXTURE', base, tuple(img.size))

# 2. make every mesh single-user and modifier-free
dg = bpy.context.evaluated_depsgraph_get()
meshes = [o for o in root.children_recursive if o.type == 'MESH']
for o in meshes:
    if o.modifiers or o.data.users > 1:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        o.modifiers.clear()
        o.data = me

# 3. join the small aluminium parts into Body
body = O['Body']
small = [O[n] for n in ('Mic Grille', 'Speaker Grille', 'Dock Connector')]
select_only([body] + small, body)
bpy.ops.object.join()
old = bpy.data.meshes.get('Body')
if old and old != body.data:
    old.name = 'Body.unused'
body.data.name = 'Body'

# 4. split Glass into the clear window (top face only) and the opaque bezel
glass = O['Glass']
bezel = glass.copy()
bezel.data = glass.data.copy()
for c in glass.users_collection:
    c.objects.link(bezel)
bezel.parent = root
bezel.matrix_world = glass.matrix_world.copy()
bezel.name = bezel.data.name = 'Glass Bezel'
glass.data.name = 'Glass'
keep_faces(glass, lambda m, f: m == 'ipad_glass_clear' and f.normal.z > 0.5)
keep_faces(bezel, lambda m, f: m == 'ipad_glass')

# 5. drop loose vertices / edges
out = [o for o in root.children_recursive if o.type == 'MESH']
for o in out:
    bm = bmesh.new()
    bm.from_mesh(o.data)
    loose_e = [e for e in bm.edges if not e.link_faces]
    bmesh.ops.delete(bm, geom=loose_e, context='EDGES')
    loose_v = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose_v, context='VERTS')
    bm.to_mesh(o.data)
    bm.free()
    prune_slots(o)

# 6. export the iPad empty and its meshes only
select_only([root] + out, root)
os.makedirs(os.path.dirname(OUT), exist_ok=True)
bpy.ops.export_scene.gltf(
    filepath=OUT, export_format='GLB', use_selection=True, export_apply=True,
    export_yup=False, export_extras=False, export_cameras=False, export_lights=False,
    export_image_format='WEBP', export_image_quality=WEBP_QUALITY,
    export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
    export_draco_position_quantization=16, export_draco_normal_quantization=10,
    export_draco_texcoord_quantization=12)

tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in out)
mats = sorted({s.material.name for o in out for s in o.material_slots if s.material})
print('EXPORTED', OUT, os.path.getsize(OUT) // 1024, 'KB', 'tris', tris, 'meshes', sorted(o.name for o in out),
      'materials', mats)
