"""Export the 5.25" floppy for 3d-web (public/5.25-floppy.glb).

Run from the repository root:
  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
      --python models/components/5.25-floppy/scripts/export_web_glb.py
Then run 3d-web/build.sh for the ?v= hash.

Source: models/components/5.25-floppy/5.25-floppy.glb (Sketchfab "5.25" Floppy Disk", Kami Rapacz, CC BY-NC; see
credits.txt). It is read only, never written. The FBX and loose textures next to it are the same asset.

What the export does (no remodelling):
- Drops the Sketchfab empties, bakes each part's world rotation and scale into its mesh (metres), keeps the
  magnetic disk as its own node with its pivot, under one root `Floppy525`.
- Frame (glTF, Y up): lying flat, label face +Y, head-window (insertion) edge toward -Z, centred on its bounding box.
- Materials: jacket `Shell`, magnetic disk `Media` (copies of the one source material; images shared).
  There is no `Label` material: the paper label is painted into the jacket's front UV island and has no faces of
  its own (no face lies inside it), so splitting it out would mean cutting new geometry. The label's atlas rect
  and 3D rect are printed below for the app.
- The 8 identical UV layers are reduced to the one the textures use.
- Base colour kept at 2048 (the label has no own image, so the app composites into this atlas); normal 1024,
  ORM 512. WEBP 88, Draco 6.
"""
import bpy, os
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(os.path.dirname(MODEL)))
SRC = os.path.join(MODEL, '5.25-floppy.glb')
OUT = os.path.join(REPO, '3d-web', 'public', '5.25-floppy.glb')

ROOT = 'Floppy525'
TEX_SIZE = {'base': 2048, 'normal': 1024, 'orm': 512}   # base kept at 2048: the app draws the label into it

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
bpy.context.view_layer.update()

# ---- frame: the '5¼_inch_Floppy' node's axes (rotation + translation, no scale) -------------------------------
frame_node = next(o for o in bpy.context.scene.objects if o.name.endswith('_inch_Floppy'))
loc, rot, _ = frame_node.matrix_world.decompose()
F_inv = (Matrix.Translation(loc) @ rot.to_matrix().to_4x4()).inverted()

parts = {}
for o in list(bpy.context.scene.objects):
    if o.type != 'MESH':
        continue
    name, mat_name = ('Floppy525_Disk', 'Media') if 'Magnetic' in o.name else ('Floppy525_Jacket', 'Shell')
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

# ---- UV layers: keep only the render layer (all 8 are identical; the image nodes use the default one) ----------
for o, _ in parts.values():
    uvs = o.data.uv_layers
    keep = next(u for u in uvs if u.active_render).name
    for u in [u for u in uvs if u.name != keep]:
        uvs.remove(u)
    uvs[keep].name = 'UVMap'

# ---- materials -----------------------------------------------------------------------------------------------
src_mat = parts['Floppy525_Jacket'][0].data.materials[0]
role = {}
for n in src_mat.node_tree.nodes:
    if n.type == 'TEX_IMAGE':
        to = [l.to_node.type for l in n.outputs['Color'].links]
        role['base' if 'BSDF_PRINCIPLED' in to else 'normal' if 'NORMAL_MAP' in to else 'orm'] = n.image
for n in src_mat.node_tree.nodes:                     # normal map node names the UV layer explicitly
    if n.type == 'NORMAL_MAP':
        n.uv_map = 'UVMap'
for name, (o, mat_name) in parts.items():
    m = src_mat.copy()
    m.name = mat_name
    o.data.materials.clear()
    o.data.materials.append(m)

# ---- label report: bright paper pixels in the jacket front island -> atlas rect -> 3D rect ----------------------
bpy.context.view_layer.update()
atlas = role['base']
A_W, A_H = atlas.size
px = np.array(atlas.pixels[:], dtype=np.float32).reshape(A_H, A_W, 4)
ys, xs = np.nonzero(px[..., :3].mean(-1) > 0.5)
sel = (xs < A_W * 0.55) & (ys > A_H * 0.45)          # the sticker sits in the front island (upper-left quarter)
xs, ys = xs[sel], ys[sel]
u0, u1, v0, v1 = xs.min() / A_W, (xs.max() + 1) / A_W, ys.min() / A_H, (ys.max() + 1) / A_H
jacket = parts['Floppy525_Jacket'][0]
me = jacket.data
uv = me.uv_layers['UVMap'].data
A, B = [], []
for p in me.polygons:
    if p.normal.z < 0.99:
        continue
    for li, vi in zip(p.loop_indices, p.vertices):
        q = uv[li].uv
        if q.x <= 0.5 and q.y >= 0.5:
            A.append([q.x, q.y, 1.0])
            B.append(list(jacket.matrix_world @ me.vertices[vi].co))
X = np.linalg.lstsq(np.array(A), np.array(B), rcond=None)[0]
corners = [np.array([a, b, 1.0]) @ X for a in (u0, u1) for b in (v0, v1)]
print('WEB EXPORT label (painted, no own faces): atlas uv u %.4f-%.4f v %.4f-%.4f' % (u0, u1, v0, v1))
print('WEB EXPORT label 3D (Blender, mm): x %.1f..%.1f y %.1f..%.1f z %.2f; +u -> %s, +v -> %s' % (
    min(c[0] for c in corners) * 1000, max(c[0] for c in corners) * 1000,
    min(c[1] for c in corners) * 1000, max(c[1] for c in corners) * 1000, corners[0][2] * 1000,
    np.round(X[0] / np.linalg.norm(X[0]), 2), np.round(X[1] / np.linalg.norm(X[1]), 2)))

# ---- textures ------------------------------------------------------------------------------------------------
for k, im in role.items():
    if im.size[0] > TEX_SIZE[k]:
        im.scale(TEX_SIZE[k], TEX_SIZE[k])

# ---- report + export -----------------------------------------------------------------------------------------
bpy.context.view_layer.update()
pts = [o.matrix_world @ v.co for o, _ in parts.values() for v in o.data.vertices]
dims = [max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3)]
print('WEB EXPORT dims mm (Blender X, Y, Z):', [round(d * 1000, 2) for d in dims])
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
