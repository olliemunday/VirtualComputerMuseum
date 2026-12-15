"""Export the 3.5" floppy for 3d-web (public/3.5-floppy.glb).

Run from the repository root:
  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
      --python models/components/3.5-floppy/scripts/export_web_glb.py
Then run 3d-web/build.sh for the ?v= hash.

Source: models/components/3.5-floppy/3.5-floppy.glb (Sketchfab "3.5" High Density Floppy Disk", Kami Rapacz,
CC BY-NC; see credits.txt). It is read only, never written.

What the export does (no remodelling):
- Drops the Sketchfab empties, bakes each part's world rotation and scale into its mesh (metres), keeps the moving
  parts as their own nodes with their original pivots, under one root `Floppy35`.
- Frame (glTF, Y up): lying flat, label face +Y, shutter (insertion) edge toward -Z, centred on its bounding box.
- Materials (media plan "Label texture generation"): the label recess island on the case becomes `Label` with its
  UVs remapped to fill 0..1 (unmirrored, image top toward the shutter) and its own base-colour image cropped from the atlas (default look unchanged);
  the rest of the case is `Shell`; shutter, write-protect slider and magnetic disk get their own copies
  `Shutter`, `Slider`, `Media` so tinting `Shell` does not tint them. Images are shared.
- Textures downscaled (base colour and normal 1024, ORM 512), WEBP 88, Draco 6.
"""
import bpy, bmesh, os
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(os.path.dirname(MODEL)))
SRC = os.path.join(MODEL, '3.5-floppy.glb')
OUT = os.path.join(REPO, '3d-web', 'public', '3.5-floppy.glb')

ROOT = 'Floppy35'
PARTS = {  # source mesh name suffix -> (node name, material name)
    '_Floppy__0': ('Floppy35_Case', 'Shell'),
    '_Shutter__0': ('Floppy35_Shutter', 'Shutter'),
    '_Copy_Protection_Slider__0': ('Floppy35_Slider', 'Slider'),
    '_Magnetic_Disk__0': ('Floppy35_Disk', 'Media'),
}
TEX_SIZE = {'base': 1024, 'normal': 1024, 'orm': 512}
LABEL_TEX_W = 512

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
bpy.context.view_layer.update()

# ---- frame: the '3_5_inch_Floppy' node's axes (rotation + translation, no scale) ------------------------------
frame_node = next(o for o in bpy.context.scene.objects if o.name.endswith('_inch_Floppy'))
loc, rot, _ = frame_node.matrix_world.decompose()
F_inv = (Matrix.Translation(loc) @ rot.to_matrix().to_4x4()).inverted()

parts = {}
for o in list(bpy.context.scene.objects):
    if o.type != 'MESH':
        continue
    key = next(k for k in PARTS if o.name.endswith(k))
    name, mat_name = PARTS[key]
    mw = F_inv @ o.matrix_world
    o.parent = None
    if o.data.users > 1:
        o.data = o.data.copy()
    t, r, s = mw.decompose()
    o.data.transform(r.to_matrix().to_4x4() @ Matrix.Diagonal(s.to_4d()))
    o.matrix_world = Matrix.Translation(t)
    o.name = name
    o.data.name = name
    parts[name] = (o, mat_name)
for o in list(bpy.context.scene.objects):
    if o.type == 'EMPTY':
        bpy.data.objects.remove(o)

# ---- centre on the bounding box ------------------------------------------------------------------------------
pts = [o.matrix_world @ v.co for o, _ in parts.values() for v in o.data.vertices]
lo = Vector([min(p[i] for p in pts) for i in range(3)])
hi = Vector([max(p[i] for p in pts) for i in range(3)])
centre = (lo + hi) / 2
for o, _ in parts.values():
    o.location -= centre
root = bpy.data.objects.new(ROOT, None)
bpy.context.scene.collection.objects.link(root)
for o, _ in parts.values():
    o.parent = root
    o.matrix_parent_inverse = Matrix.Identity(4)

# ---- materials -----------------------------------------------------------------------------------------------
src_mat = bpy.data.materials['Scene_-_Root']
role = {}
for n in src_mat.node_tree.nodes:
    if n.type == 'TEX_IMAGE':
        to = [l.to_node.type for l in n.outputs['Color'].links]
        role['base' if 'BSDF_PRINCIPLED' in to else 'normal' if 'NORMAL_MAP' in to else 'orm'] = n.image
atlas = role['base']
A_W, A_H = atlas.size
atlas_px = np.array(atlas.pixels[:], dtype=np.float32).reshape(A_H, A_W, 4)   # before downscaling

for name, (o, mat_name) in parts.items():
    m = src_mat.copy()
    m.name = mat_name
    o.data.materials.clear()
    o.data.materials.append(m)

# Label: the largest +Z UV island of the case that sits below the top face (the label recess)
case = parts['Floppy35_Case'][0]
bm = bmesh.new()
bm.from_mesh(case.data)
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
top = max(v.co.z for v in bm.verts)


def is_label(fs):
    n = sum((f.normal * f.calc_area() for f in fs), Vector()).normalized()
    z = sum(f.calc_center_median().z for f in fs) / len(fs)
    return n.z > 0.99 and top - 0.001 < z < top - 0.0002          # flat, facing up, 0.2-1 mm below the top face


label = max((fs for fs in islands.values() if is_label(fs)), key=lambda fs: sum(f.calc_area() for f in fs))
us = [l[uvl].uv.x for f in label for l in f.loops]
vs = [l[uvl].uv.y for f in label for l in f.loops]
u0, u1, v0, v1 = min(us), max(us), min(vs), max(vs)
label_mat = bpy.data.materials.new('Label')
case.data.materials.append(label_mat)
for f in label:
    f.material_index = 1
    for l in f.loops:
        l[uvl].uv = ((u1 - l[uvl].uv.x) / (u1 - u0), (l[uvl].uv.y - v0) / (v1 - v0))   # U flipped, see below
lp = [f.calc_center_median() for f in label]
bm.to_mesh(case.data)
bm.free()

x0, x1 = int(round(u0 * A_W)), int(round(u1 * A_W))
y0, y1 = int(round(v0 * A_H)), int(round(v1 * A_H))
# The source atlas stores the label mirrored and its UVs mirror it back. Flip both, so the label image (and the
# app's canvas) is stored upright and unmirrored: +u -> +X, image top -> the shutter edge (-Z in glTF).
crop = atlas_px[y0:y1, x0:x1][:, ::-1].copy()
crop[..., 3] = 1.0
img = bpy.data.images.new('Floppy35_Label', crop.shape[1], crop.shape[0], alpha=False)
img.pixels = crop.ravel()
img.scale(LABEL_TEX_W, max(1, round(LABEL_TEX_W * crop.shape[0] / crop.shape[1])))
label_mat.use_nodes = True
nt = label_mat.node_tree
bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
tex = nt.nodes.new('ShaderNodeTexImage')
tex.image = img
nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
bsdf.inputs['Metallic'].default_value = 0.0
bsdf.inputs['Roughness'].default_value = 0.6

# ---- textures ------------------------------------------------------------------------------------------------
for k, im in role.items():
    if im.size[0] > TEX_SIZE[k]:
        im.scale(TEX_SIZE[k], TEX_SIZE[k])

# ---- report + export -----------------------------------------------------------------------------------------
bpy.context.view_layer.update()
pts = [o.matrix_world @ v.co for o, _ in parts.values() for v in o.data.vertices]
dims = [max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3)]
print('WEB EXPORT dims mm (Blender X, Y, Z):', [round(d * 1000, 2) for d in dims])
print('WEB EXPORT label island: %d faces, atlas uv u %.4f-%.4f v %.4f-%.4f, 3D x %.1f..%.1f y %.1f..%.1f z %.2f mm' % (
    len(label), u0, u1, v0, v1, min(p.x for p in lp) * 1000, max(p.x for p in lp) * 1000,
    (min(p.y for p in lp) - centre.y) * 1000, (max(p.y for p in lp) - centre.y) * 1000, (lp[0].z - centre.z) * 1000))
for o in bpy.context.scene.objects:
    o.select_set(True)
bpy.ops.export_scene.gltf(
    filepath=OUT, export_format='GLB', use_selection=True, export_apply=True,
    export_yup=True, export_texcoords=True, export_normals=True, export_materials='EXPORT',
    export_image_format='WEBP', export_image_quality=88,
    export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
    export_draco_position_quantization=14, export_draco_normal_quantization=10,
    export_cameras=False, export_lights=False, export_animations=False)
print('WEB EXPORT OK ->', OUT, os.path.getsize(OUT))
