"""Optimise the Atari 1040STF and export it as a Draco + WebP GLB for 3d-web (the .blend is not saved).

  Blender -b atari-1040st.blend --python scripts/export.py [-- OUT.glb]

Works on a copy of the .blend too: textures resolve from this script's model folder.
Default output: atari-1040st.glb next to the .blend, copied to 3d-web/public/.
Run 3d-web/build.sh afterwards for the ?v= hash.

Orientation: modelled in metres, origin at the base centre, front at -Y, Z up. export_yup=True turns that
into glTF Y up with the front facing +Z and the feet on y = 0. No transforms are applied, so the keys keep
their deck tilt and power_button keeps its pivot origin.

Optimisation (46k tris is far under budget, so no decimation or face culling; every part is manifold and
the hidden pockets are already low texel weight in the atlas):
  * screw_01..10 joined into one mesh `screws` (replaces the `screws` empty, parent `underside`)
  * badge_plate / fuji / atari / 1040 / st / f joined into one mesh `badge` (replaces the `badge` empty)
  * kept as separate nodes: case, fkey_strip, every key_* (95, keys material; per-key press animation stays
    possible), led_power, led_disk (own flat materials), floppy_slot, floppy_eject, power_button,
    reset_button, blank_tv_panel, every port_*, feet, underside_label, and all wiring empties
  * unused material slots dropped; only ST1040_Root and its descendants are exported
  * textures WebP q90: case basecolor + ORM halved to 2048; case normal stays 4096 (the moulded rear and
    end labels/icons are normal-map relief only and smear at 2048); keys and details atlases 2048
  * geometry Draco, 16-bit positions so flush decals (badge, legends, LEDs) stay flush
"""
import bpy, os, sys, shutil, tempfile

NAME = 'atari-1040st'
HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.dirname(HERE)
TEX = os.path.join(MODEL, 'textures')
PUBLIC = os.path.normpath(os.path.join(MODEL, '..', '..', '..', '3d-web', 'public'))
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.join(MODEL, NAME + '.glb')
WEBP_QUALITY = 90

# atlas file -> exported size
SIZES = {
    'st1040_case_basecolor.png': 2048, 'st1040_case_orm.png': 2048, 'st1040_case_normal.png': 4096,
    'st1040_keys_basecolor.png': 2048, 'st1040_keys_orm.png': 2048, 'st1040_keys_normal.png': 2048,
    'st1040_details_basecolor.png': 2048, 'st1040_details_orm.png': 2048, 'st1040_details_normal.png': 2048,
}
O = bpy.data.objects
root = O['ST1040_Root']


def select_only(objs, active):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = active


def prune_slots(o):
    used = {p.material_index for p in o.data.polygons}
    bpy.context.view_layer.objects.active = o
    for i in reversed(range(len(o.material_slots))):
        if i not in used:
            o.active_material_index = i
            bpy.ops.object.material_slot_remove()


def join_into(empty_name, part_names, new_parent):
    """Join the named parts into one mesh that takes over the empty's name and place in the hierarchy."""
    parts = [O[n] for n in part_names]
    target = parts[0]
    select_only(parts, target)
    bpy.ops.object.join()
    mw = target.matrix_world.copy()
    target.parent = new_parent
    target.matrix_world = mw
    empty = O[empty_name]
    assert empty.type == 'EMPTY' and not empty.children, (empty_name, [c.name for c in empty.children])
    bpy.data.objects.remove(empty)
    target.name = empty_name
    target.data.name = empty_name
    return target


# 1. textures: load from the model folder, resize into a temp dir (textures/ is never written)
tmp = tempfile.mkdtemp(prefix='st1040-export-')
seen = set()
for img in bpy.data.images:
    base = os.path.basename(img.filepath)
    if base not in SIZES:
        continue
    size = SIZES[base]
    src = os.path.join(TEX, base)
    im = bpy.data.images.load(src, check_existing=False)
    if im.size[0] != size:
        im.scale(size, size)
        dst = os.path.join(tmp, base)
        im.filepath_raw = dst
        im.file_format = 'PNG'
        im.save()
        src = dst
    bpy.data.images.remove(im)
    img.filepath = src
    img.reload()
    assert tuple(img.size) == (size, size), (base, tuple(img.size))
    seen.add(base)
    print('TEXTURE', base, tuple(img.size))
assert seen == set(SIZES), set(SIZES) - seen

# 2. merges
screws = join_into('screws', sorted(n for n in O.keys() if n.startswith('screw_')), O['underside'])
badge = join_into('badge', [n for n in ('badge_plate', 'badge_fuji', 'badge_atari', 'badge_1040', 'badge_st', 'badge_f')],
                  root)

# 3. tidy
meshes = [o for o in root.children_recursive if o.type == 'MESH']
for o in meshes:
    prune_slots(o)

# 4. export ST1040_Root and everything under it
select_only([root] + list(root.children_recursive), root)
bpy.ops.export_scene.gltf(
    filepath=OUT, export_format='GLB', use_selection=True, export_apply=True,
    export_yup=True, export_extras=True, export_cameras=False, export_lights=False,
    export_materials='EXPORT', export_image_format='WEBP', export_image_quality=WEBP_QUALITY,
    export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
    export_draco_position_quantization=16, export_draco_normal_quantization=10,
    export_draco_texcoord_quantization=14)

tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes)
mats = {s.material.name for o in meshes for s in o.material_slots if s.material}
print('EXPORTED', OUT, os.path.getsize(OUT) // 1024, 'KB', 'tris', tris, 'materials', len(mats),
      'mesh nodes', len(meshes), 'nodes', 1 + len(root.children_recursive))
if not argv and os.path.isdir(PUBLIC):
    shutil.copy2(OUT, os.path.join(PUBLIC, NAME + '.glb'))
    print('COPIED', os.path.join(PUBLIC, NAME + '.glb'))
shutil.rmtree(tmp, ignore_errors=True)
