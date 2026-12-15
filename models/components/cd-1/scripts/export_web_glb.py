"""Export the compact disc for 3d-web (public/cd-1.glb).

Run from the repository root:
  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
      --python models/components/cd-1/scripts/export_web_glb.py
Then run 3d-web/build.sh for the ?v= hash.

Source: models/components/cd-1/source/compact-disc.blend (built at real size by source/build-model.py; "Compact Disc",
SEMA Game Studio, CC BY; see credits.txt). It is read only, never saved.

What the export does (no remodelling):
- Clears the object's rotation (the mesh lies in local XY, printed face +Z), so in glTF (Y up) the disc lies flat
  with the printed face +Y, centred on the hole. Root `CompactDisc`, mesh node `CompactDisc_Disc`.
- Materials, by face (media plan "Label texture generation"). The mesh has rings at r 7.5 (hole), 17.4, 18.4, 19.5
  (end of the clear hub), 59.6 and 60 mm; the source drew the clear parts with a low atlas alpha, which a cut-out
  cannot show (a 39 mm "hole", no edge). Now:
  `Label`: the printed face (largest +Z UV island) outside the hub, non-metallic (printed lacquer, as in README.md),
    UVs of the whole island remapped to fill 0..1 (so r_px = r_mm / 60 * 256 on a 512 canvas), its own base-colour
    image cropped from the atlas (alpha MASK 0.5).
  `Disc`: the data side outside the hub and the outer wall: OPAQUE, silver metal (the atlas base colour is CD-R dye
    khaki, dropped), the source normal map kept.
  `Hub`: every face inside r 19.5 (both faces, stacking ring, hole wall): clear polycarbonate, alpha BLEND 0.3.
- Textures downscaled (normal 1024, label 512), WEBP 88, Draco 6.
"""
import bpy, bmesh, math, os
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(os.path.dirname(MODEL)))
SRC = os.path.join(MODEL, 'source', 'compact-disc.blend')
OUT = os.path.join(REPO, '3d-web', 'public', 'cd-1.glb')

ROOT = 'CompactDisc'
TEX_SIZE = {'base': 1024, 'normal': 1024}
LABEL_TEX = 512

bpy.ops.wm.open_mainfile(filepath=SRC)
for o in list(bpy.data.objects):
    if o.type != 'MESH':
        bpy.data.objects.remove(o)
disc = next(o for o in bpy.data.objects if o.type == 'MESH')
disc.animation_data_clear()
disc.parent = None
disc.rotation_mode = 'XYZ'
disc.location, disc.rotation_euler, disc.scale = (0, 0, 0), (0, 0, 0), (1, 1, 1)
disc.name = disc.data.name = 'CompactDisc_Disc'
root = bpy.data.objects.new(ROOT, None)
bpy.context.scene.collection.objects.link(root)
disc.parent = root
bpy.context.view_layer.update()

src_mat = disc.data.materials[0]
role = {}
for n in src_mat.node_tree.nodes:
    if n.type == 'TEX_IMAGE':
        to = [l.to_node.type for l in n.outputs['Color'].links]
        if 'BSDF_PRINCIPLED' in to:
            role['base'] = n.image
        elif 'NORMAL_MAP' in to:
            role['normal'] = n.image
# the BSDF alpha comes from a second node loading the same colour PNG: take it from the base node instead so the
# exporter writes one downscaled RGBA image
nt = src_mat.node_tree
base_node = next(n for n in nt.nodes if n.type == 'TEX_IMAGE' and n.image == role['base'])
bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
for l in list(bsdf.inputs['Alpha'].links):
    other = l.from_node
    nt.links.remove(l)
    if other != base_node and other.type == 'TEX_IMAGE' and other.image.filepath == role['base'].filepath:
        nt.nodes.remove(other)
    nt.links.new(base_node.outputs['Alpha'], bsdf.inputs['Alpha'])
atlas = role['base']
A_W, A_H = atlas.size
atlas_px = np.array(atlas.pixels[:], dtype=np.float32).reshape(A_H, A_W, 4)

disc_mat = src_mat.copy()
disc_mat.name = 'Disc'
label_mat = bpy.data.materials.new('Label')
hub_mat = bpy.data.materials.new('Hub')
disc.data.materials.clear()
disc.data.materials.append(disc_mat)
disc.data.materials.append(label_mat)
disc.data.materials.append(hub_mat)
HUB_R = 0.01955   # every vertex inside the 19.5 mm ring: clear hub

# ---- printed face: largest UV island facing +Z ---------------------------------------------------------------
bm = bmesh.new()
bm.from_mesh(disc.data)
uvl = bm.loops.layers.uv.active
bm.faces.ensure_lookup_table()
parent = list(range(len(bm.faces)))


def find(i):
    while parent[i] != i:
        parent[i] = parent[parent[i]]
        i = parent[i]
    return i


for e in bm.edges:
    if len(e.link_faces) != 2:
        continue
    f0, f1 = e.link_faces
    uv0 = {l.vert: l[uvl].uv.copy() for l in f0.loops}
    uv1 = {l.vert: l[uvl].uv.copy() for l in f1.loops}
    if all((uv0[v] - uv1[v]).length < 1e-5 for v in e.verts):
        parent[find(f0.index)] = find(f1.index)
islands = {}
for f in bm.faces:
    islands.setdefault(find(f.index), []).append(f)


def facing(fs):
    return sum((f.normal * f.calc_area() for f in fs), Vector()).normalized()


label = max((fs for fs in islands.values() if facing(fs).z > 0.99), key=lambda fs: sum(f.calc_area() for f in fs))
us = [l[uvl].uv.x for f in label for l in f.loops]
vs = [l[uvl].uv.y for f in label for l in f.loops]
u0, u1, v0, v1 = min(us), max(us), min(vs), max(vs)
# alpha the source atlas feeds into the BSDF, sampled at the disc's (non-label) face centres
alpha = []
label_set = set(label)
for f in bm.faces:
    if f in label_set:
        continue
    c = sum((l[uvl].uv for l in f.loops), Vector((0, 0))) / len(f.loops)
    alpha.append(atlas_px[min(int(c.y * A_H), A_H - 1), min(int(c.x * A_W), A_W - 1), 3])
r3 = []
for f in label:
    f.material_index = 1
    for l in f.loops:
        l[uvl].uv = ((l[uvl].uv.x - u0) / (u1 - u0), (l[uvl].uv.y - v0) / (v1 - v0))
        r3.append((l[uvl].uv - Vector((0.5, 0.5))).length)
z_label = sum(f.calc_center_median().z for f in label) / len(label)
counts = [0, 0, 0]
for f in bm.faces:
    if all(v.co.xy.length <= HUB_R for v in f.verts):
        f.material_index = 2
    counts[f.material_index] += 1
bm.to_mesh(disc.data)
bm.free()

x0, x1 = int(round(u0 * A_W)), int(round(u1 * A_W))
y0, y1 = int(round(v0 * A_H)), int(round(v1 * A_H))
crop = atlas_px[y0:y1, x0:x1].copy()
img = bpy.data.images.new('CompactDisc_Label', crop.shape[1], crop.shape[0], alpha=True)
img.pixels = crop.ravel()
img.scale(LABEL_TEX, LABEL_TEX)
label_mat.use_nodes = True
nt = label_mat.node_tree
bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
tex = nt.nodes.new('ShaderNodeTexImage')
tex.image = img
nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
bsdf.inputs['Metallic'].default_value = 0.0
bsdf.inputs['Roughness'].default_value = 0.5
# the atlas alpha leaves the clear hub (r < ~21 mm) and the outer ~1.5 mm unprinted: keep that as glTF MASK
# (alphaCutoff 0.5, via a Round node) so the printed face stays opaque with no blend sorting
rnd = nt.nodes.new('ShaderNodeMath')
rnd.operation = 'ROUND'
nt.links.new(tex.outputs['Alpha'], rnd.inputs[0])
nt.links.new(rnd.outputs[0], bsdf.inputs['Alpha'])

# data side: opaque silver (no base colour image, no alpha), normal map kept
nt = disc_mat.node_tree
bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
for name in ('Base Color', 'Alpha'):
    for l in list(bsdf.inputs[name].links):
        nt.links.remove(l)
for n in [n for n in nt.nodes if n.type == 'TEX_IMAGE' and n.image == role['base']]:
    nt.nodes.remove(n)
bsdf.inputs['Base Color'].default_value = (0.86, 0.87, 0.89, 1.0)
bsdf.inputs['Alpha'].default_value = 1.0
bsdf.inputs['Metallic'].default_value = 1.0
bsdf.inputs['Roughness'].default_value = 0.2
if hasattr(disc_mat, 'surface_render_method'):
    disc_mat.surface_render_method = 'DITHERED'
del role['base']

# clear hub: polycarbonate, see-through
hub_mat.use_nodes = True
bsdf = next(n for n in hub_mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
bsdf.inputs['Base Color'].default_value = (0.92, 0.94, 0.96, 1.0)
bsdf.inputs['Metallic'].default_value = 0.0
bsdf.inputs['Roughness'].default_value = 0.08
bsdf.inputs['Alpha'].default_value = 0.3
if hasattr(hub_mat, 'surface_render_method'):
    hub_mat.surface_render_method = 'BLENDED'

# ---- textures ------------------------------------------------------------------------------------------------
for k, im in role.items():
    if im.size[0] > TEX_SIZE[k]:
        im.scale(TEX_SIZE[k], TEX_SIZE[k])

# ---- report + export -----------------------------------------------------------------------------------------
bpy.context.view_layer.update()
vs3 = [disc.matrix_world @ v.co for v in disc.data.vertices]
dims = [max(p[i] for p in vs3) - min(p[i] for p in vs3) for i in range(3)]
rad = [math.hypot(p.x, p.y) for p in vs3]
print('WEB EXPORT dims mm (Blender X, Y, Z):', [round(d * 1000, 2) for d in dims],
      'hole/outer radius mm', round(min(rad) * 1000, 2), round(max(rad) * 1000, 2))
print('WEB EXPORT label: %d faces at z %.2f mm, atlas uv u %.4f-%.4f v %.4f-%.4f, remapped uv radius %.4f..%.4f about (0.5, 0.5)' % (
    len(label), z_label * 1000, u0, u1, v0, v1, min(r3), max(r3)))
print('WEB EXPORT source alpha at non-label face centres: min %.3f mean %.3f' % (min(alpha), sum(alpha) / len(alpha)))
print('WEB EXPORT faces Disc %d, Label %d, Hub %d' % tuple(counts))
for o in bpy.context.scene.objects:
    o.select_set(o in (root, disc))
bpy.ops.export_scene.gltf(
    filepath=OUT, export_format='GLB', use_selection=True, export_apply=True,
    export_yup=True, export_texcoords=True, export_normals=True, export_materials='EXPORT',
    export_image_format='WEBP', export_image_quality=88,
    export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
    export_draco_position_quantization=14, export_draco_normal_quantization=10,
    export_cameras=False, export_lights=False, export_animations=False)
print('WEB EXPORT OK ->', OUT, os.path.getsize(OUT))
