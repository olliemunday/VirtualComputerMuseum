"""Bake the original Creative/52mx placement into Tray, then remove the decals.

Run: blender -b pc-tower-3.blend --python-exit-code 1 --python bake_tray_decals.py
Only the tray's visible front faces use the baked texture. No decal objects
remain in the saved scene, and every other tray face uses plain plastic.
"""
import bpy
import numpy as np
import os

RESOLUTION = 2048
ROOT = os.path.dirname(bpy.data.filepath)
OUTPUT = os.path.join(ROOT, "textures", "tray_creative_52mx_basecolor.png")
tray = bpy.data.objects["Tray"]
plain = bpy.data.materials["BEIGE PLASTIC"]

# Exact positions of the original source meshes in Tray local coordinates.
# Bounds are (left, right, bottom, top); texture V follows tray local +Z.
placements = {
    "Creative Logo": (-22.269588470458984, -8.312597274780273,
                       0.11586761474609375, 2.8224258422851562),
    "52mx": (13.204292297363281, 21.73060417175293,
             0.2539825439453125, 2.6843185424804688),
}
sources = []
for name, bounds in placements.items():
    decal = bpy.data.objects.get(name)
    if decal is None:
        raise RuntimeError(f"Missing original decal source: {name}")
    image = next(n.image for n in decal.data.materials[0].node_tree.nodes
                 if n.type == "TEX_IMAGE" and n.image)
    pixels = np.empty(len(image.pixels), dtype=np.float32)
    image.pixels.foreach_get(pixels)
    width, height = image.size
    sources.append((name, pixels.reshape((height, width, 4)).copy(), bounds))

# This is the actual front plane, immediately behind the original decal quads.
front_polygons = {
    p.index for p in tray.data.polygons
    if p.normal.y < -0.999 and abs(p.center.y + 35.131980895996094) < 0.001
}
assert len(front_polygons) == 46, sorted(front_polygons)
points = [tray.data.vertices[v].co for p in tray.data.polygons
          if p.index in front_polygons for v in p.vertices]
x_min, x_max = min(p.x for p in points), max(p.x for p in points)
z_min, z_max = min(p.z for p in points), max(p.z for p in points)
span_x, span_z = x_max - x_min, z_max - z_min

# One continuous planar UV map, with no old UVs left on other faces.
uv = tray.data.uv_layers.active
uv.name = "UVMap"
uv.active_render = True
for loop in uv.data:
    loop.uv = (0.0, 0.0)
for poly in tray.data.polygons:
    if poly.index not in front_polygons:
        continue
    for li in poly.loop_indices:
        co = tray.data.vertices[tray.data.loops[li].vertex_index].co
        uv.data[li].uv = ((co.x - x_min) / span_x, (co.z - z_min) / span_z)

# Rasterize directly into the shared front UV space. No transform-dependent
# triangle projection: the source and destination both use tray-local X/Z.
canvas = np.empty((RESOLUTION, RESOLUTION, 4), dtype=np.float32)
canvas[:, :] = (0.53, 0.44, 0.30, 1.0)
v, u = np.meshgrid((np.arange(RESOLUTION) + 0.5) / RESOLUTION,
                   (np.arange(RESOLUTION) + 0.5) / RESOLUTION, indexing="ij")
x = x_min + u * span_x
z = z_min + v * span_z
for name, source, (left, right, bottom, top) in sources:
    mask = (x >= left) & (x <= right) & (z >= bottom) & (z <= top)
    height, width = source.shape[:2]
    sx = np.clip((x[mask] - left) / (right - left) * (width - 1), 0, width - 1)
    sy = np.clip((z[mask] - bottom) / (top - bottom) * (height - 1), 0, height - 1)
    ix, iy = np.floor(sx).astype(int), np.floor(sy).astype(int)
    fx, fy = (sx - ix)[:, None], (sy - iy)[:, None]
    ix1, iy1 = np.minimum(ix + 1, width - 1), np.minimum(iy + 1, height - 1)
    sampled = (source[iy, ix] * (1 - fx) * (1 - fy)
               + source[iy, ix1] * fx * (1 - fy)
               + source[iy1, ix] * (1 - fx) * fy
               + source[iy1, ix1] * fx * fy)
    alpha = sampled[:, 3:4]
    canvas[mask, :3] = sampled[:, :3] * alpha + canvas[mask, :3] * (1 - alpha)
    print("BAKED", name, "bounds", (left, right, bottom, top), flush=True)

# Replace the entire packed datablock: image.pack() alone can retain old bytes.
old = bpy.data.images.get("Tray_Creative_52mx_BaseColor")
if old:
    bpy.data.images.remove(old)
image = bpy.data.images.new("Tray_Creative_52mx_BaseColor", RESOLUTION, RESOLUTION, alpha=True)
image.colorspace_settings.name = "sRGB"
image.pixels.foreach_set(canvas.ravel())
image.update()
os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
image.filepath_raw = OUTPUT
image.file_format = "PNG"
image.save()
image.pack()
image.filepath = "//textures/tray_creative_52mx_basecolor.png"

material = bpy.data.materials.get("Tray | Beige + Creative + 52mx")
if material is None:
    material = plain.copy()
    material.name = "Tray | Beige + Creative + 52mx"
nt = material.node_tree
nt.nodes.clear()
output = nt.nodes.new("ShaderNodeOutputMaterial")
shader = nt.nodes.new("ShaderNodeBsdfPrincipled")
texture = nt.nodes.new("ShaderNodeTexImage")
texture.image = image
texture.extension = "EXTEND"
texture.interpolation = "Linear"
shader.inputs["Metallic"].default_value = 0.0
shader.inputs["Roughness"].default_value = 0.32
shader.inputs["IOR"].default_value = 1.46
nt.links.new(texture.outputs["Color"], shader.inputs["Base Color"])
nt.links.new(shader.outputs["BSDF"], output.inputs["Surface"])
material.diffuse_color = (0.53, 0.44, 0.30, 1.0)

# Keep exactly two material slots: baked front and untextured plastic.
tray.data.materials.clear()
tray.data.materials.append(material)
tray.data.materials.append(plain)
for poly in tray.data.polygons:
    poly.material_index = 0 if poly.index in front_polygons else 1

# These are no longer separate objects in any form, including hidden sources.
for name in placements:
    obj = bpy.data.objects.get(name)
    if obj:
        mesh = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)
for name in ("Creative Logo", "52xlogo"):
    mat = bpy.data.materials.get(name)
    if mat and mat.users == 0:
        bpy.data.materials.remove(mat)
for name in ("creative.png", "52x.png"):
    img = bpy.data.images.get(name)
    if img and img.users == 0:
        bpy.data.images.remove(img)

tray["Baked decals"] = "Creative Logo; 52mx"
tray["Decal projection"] = "Original source positions baked into front UVMap; source objects removed"
bpy.ops.object.select_all(action="DESELECT")
tray.select_set(True)
bpy.context.view_layer.objects.active = tray
assert all(bpy.data.objects.get(name) is None for name in placements)
assert all(0 <= value <= 1 for data in uv.data for value in data.uv)
bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)
print("BAKE_RESULT", {"saved": bpy.data.filepath, "texture": OUTPUT,
      "packed": bool(image.packed_file), "front_faces": len(front_polygons),
      "remaining_decal_objects": []}, flush=True)
