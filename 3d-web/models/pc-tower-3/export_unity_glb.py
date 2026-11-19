"""Export separate mesh objects with validated, portable PBR textures.
Run in Blender. Never saves or alters the source .blend on disk.
"""
import bpy
import numpy as np
import os
import time

OUT_DIR = os.path.dirname(bpy.data.filepath)
OUT_GLB = os.path.join(OUT_DIR, "pc-tower-3-unity.glb")
TEXTURE_DIR = os.path.join(OUT_DIR, "baked_textures")
os.makedirs(TEXTURE_DIR, exist_ok=True)
start = time.time()

def log(message):
    print(f"[UNITY EXPORT {time.time()-start:.1f}s] {message}", flush=True)

def pbr(mat):
    if not mat or not mat.use_nodes:
        return None
    return next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)

def pixels(image):
    data = np.empty(len(image.pixels), dtype=np.float32)
    image.pixels.foreach_get(data)
    return data.reshape((-1, 4))

def bake_emit(obj, mat, socket, name, color_space="Non-Color"):
    """Bake any shader output without lighting, using a temporary Emission node."""
    image = bpy.data.images.new(name, 1024, 1024, alpha=False)
    image.colorspace_settings.name = color_space
    nt = mat.node_tree
    # Image nodes may explicitly reference UV0; the bake uses normalized UV1.
    uv_nodes = [(n, n.uv_map) for n in nt.nodes if n.type == "UVMAP"]
    for node, _ in uv_nodes:
        node.uv_map = "UnityBakeUV"
    target = nt.nodes.new("ShaderNodeTexImage")
    target.image = image
    nt.nodes.active = target
    for slot in obj.material_slots:
        if not slot.material or not slot.material.use_nodes:
            continue
        other = slot.material.node_tree
        if other == nt:
            continue
        other_target = other.nodes.new("ShaderNodeTexImage")
        other_target.image = image
        other.nodes.active = other_target
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.is_active_output = True
    emit = nt.nodes.new("ShaderNodeEmission")
    if socket:
        nt.links.new(socket, emit.inputs["Color"])
    nt.links.new(emit.outputs[0], out.inputs["Surface"])
    bpy.ops.object.select_all(action="DESELECT")
    obj.hide_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.bake(type="EMIT")
    nt.links.remove(emit.outputs[0].links[0])
    nt.nodes.remove(emit)
    nt.nodes.remove(out)
    nt.nodes.remove(target)
    for node, original_uv in uv_nodes:
        node.uv_map = original_uv
    return image

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 8
scene.cycles.use_denoising = True
scene.render.bake.use_selected_to_active = False
scene.render.bake.use_clear = True
scene.render.bake.margin = 16
scene.render.bake.use_cage = False

convert = [o for o in scene.objects if o.type in {"FONT", "CURVE", "META", "SURFACE"} and not o.hide_render]
bpy.ops.object.select_all(action="DESELECT")
for obj in convert:
    obj.hide_set(False)
    obj.select_set(True)
if convert:
    bpy.context.view_layer.objects.active = convert[0]
    bpy.ops.object.convert(target="MESH")
    log(f"Converted {len(convert)} text/curve objects individually")

objects = [o for o in scene.objects if o.type == "MESH" and not o.hide_render and not o.hide_get()]
for obj in objects:
    if not obj.data.uv_layers:
        bpy.ops.object.select_all(action="DESELECT")
        obj.hide_set(False)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=1.1519173, island_margin=0.02)
        bpy.ops.object.mode_set(mode="OBJECT")

# Bake every material that needs it into object-local, normalized UV space.
# This avoids degenerate/tiny UV islands and out-of-range source UVs. Direct
# image-based label materials retain their original UVs and are not baked.
bake_jobs = {}
for obj in objects:
    for slot in obj.material_slots:
        mat = slot.material
        p = pbr(mat)
        if not p:
            continue
        procedural_color = p.inputs["Base Color"].is_linked and p.inputs["Base Color"].links[0].from_node.type != "TEX_IMAGE"
        needs = procedural_color or p.inputs["Normal"].is_linked or p.inputs["Roughness"].is_linked or p.inputs["Metallic"].is_linked
        if needs:
            # Temporary UV1 is used for baking, then moved to UV0 for export.
            bake_jobs[(obj.as_pointer(), mat.as_pointer())] = (obj, mat)
            if "UnitySourceUV" not in obj.data.uv_layers and obj.data.uv_layers:
                source_uv = obj.data.uv_layers.new(name="UnitySourceUV")
                source = obj.data.uv_layers[0]
                for dst, src in zip(source_uv.data, source.data):
                    dst.uv = src.uv
            if "UnityBakeUV" in obj.data.uv_layers:
                uv = obj.data.uv_layers["UnityBakeUV"]
            else:
                uv = obj.data.uv_layers.new(name="UnityBakeUV")
            obj.data.uv_layers.active_index = len(obj.data.uv_layers) - 1
            for layer in obj.data.uv_layers:
                layer.active_render = False
            uv.active_render = True
            bpy.ops.object.select_all(action="DESELECT")
            obj.hide_set(False)
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.smart_project(angle_limit=1.1519173, island_margin=0.015)
            bpy.ops.object.mode_set(mode="OBJECT")
for index, (key, (obj, mat)) in enumerate(bake_jobs.items(), 1):
    p = pbr(mat)
    base_name = f"pc_tower_{index:03d}"
    # Keep source UV0, add UV1 exclusively for normalized baking/export.
    base_socket = p.inputs["Base Color"].links[0].from_socket if p.inputs["Base Color"].is_linked else None
    # This Blender version flattens the procedural Color Ramp in an emission
    # bake. Use the material's intended beige instead of grayscale output.
    if base_socket and base_socket.node.type == "VALTORGB":
        base_socket = None
    base_image = bake_emit(obj, mat, base_socket, base_name + "_BaseColor", "sRGB")
    if not base_socket:
        base_image.generated_color = p.inputs["Base Color"].default_value
        base_image.pixels.foreach_set(np.tile(np.array(p.inputs["Base Color"].default_value, dtype=np.float32), 1024 * 1024))
        base_image.update()
    rough_socket = p.inputs["Roughness"].links[0].from_socket if p.inputs["Roughness"].is_linked else None
    rough_image = bake_emit(obj, mat, rough_socket, base_name + "_Roughness")
    if not rough_socket:
        rough_image.pixels.foreach_set(np.tile(np.array([p.inputs["Roughness"].default_value] * 3 + [1.0], dtype=np.float32), 1024 * 1024))
        rough_image.update()
    metal_socket = p.inputs["Metallic"].links[0].from_socket if p.inputs["Metallic"].is_linked else None
    metal_image = bake_emit(obj, mat, metal_socket, base_name + "_Metallic")
    if not metal_socket:
        metal_image.pixels.foreach_set(np.tile(np.array([p.inputs["Metallic"].default_value] * 3 + [1.0], dtype=np.float32), 1024 * 1024))
        metal_image.update()

    base_pixels = pixels(base_image)
    if base_pixels[:, :3].max() <= 0.0001:
        raise RuntimeError(f"Black base color bake: {obj.name} / {mat.name}")
    rough_pixels = pixels(rough_image)
    metal_pixels = pixels(metal_image)
    orm_pixels = np.ones((1024 * 1024, 4), dtype=np.float32)
    orm_pixels[:, 1] = rough_pixels[:, 0]
    orm_pixels[:, 2] = metal_pixels[:, 0]
    orm_image = bpy.data.images.new(base_name + "_ORM", 1024, 1024, alpha=False)
    orm_image.colorspace_settings.name = "Non-Color"
    orm_image.pixels.foreach_set(orm_pixels.ravel())
    orm_image.update()

    new_mat = bpy.data.materials.new(f"{obj.name} | {mat.name}")
    new_mat.use_nodes = True
    nt = new_mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    shader = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(shader.outputs["BSDF"], out.inputs["Surface"])
    for socket_name in ("IOR", "Alpha", "Coat Weight", "Coat Roughness", "Transmission Weight", "Emission Color", "Emission Strength"):
        if socket_name in p.inputs and not p.inputs[socket_name].is_linked:
            shader.inputs[socket_name].default_value = p.inputs[socket_name].default_value
    uv_node = nt.nodes.new("ShaderNodeUVMap")
    uv_node.uv_map = "UnityBakeUV"
    color_node = nt.nodes.new("ShaderNodeTexImage")
    color_node.image = base_image
    nt.links.new(uv_node.outputs["UV"], color_node.inputs["Vector"])
    nt.links.new(color_node.outputs["Color"], shader.inputs["Base Color"])
    orm_node = nt.nodes.new("ShaderNodeTexImage")
    orm_node.image = orm_image
    nt.links.new(uv_node.outputs["UV"], orm_node.inputs["Vector"])
    split = nt.nodes.new("ShaderNodeSeparateColor")
    split.mode = "RGB"
    nt.links.new(orm_node.outputs["Color"], split.inputs["Color"])
    nt.links.new(split.outputs["Green"], shader.inputs["Roughness"])
    nt.links.new(split.outputs["Blue"], shader.inputs["Metallic"])
    if p.inputs["Normal"].is_linked:
        normal_image = bpy.data.images.new(base_name + "_Normal", 1024, 1024, alpha=False)
        normal_image.colorspace_settings.name = "Non-Color"
        for node in mat.node_tree.nodes:
            if node.type == "UVMAP":
                node.uv_map = "UnityBakeUV"
        for slot in obj.material_slots:
            if slot.material and slot.material.use_nodes:
                target = slot.material.node_tree.nodes.new("ShaderNodeTexImage")
                target.image = normal_image
                slot.material.node_tree.nodes.active = target
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.bake(type="NORMAL")
        normal_node = nt.nodes.new("ShaderNodeTexImage")
        normal_node.image = normal_image
        nt.links.new(uv_node.outputs["UV"], normal_node.inputs["Vector"])
        normal_map = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(normal_node.outputs["Color"], normal_map.inputs["Color"])
        nt.links.new(normal_map.outputs["Normal"], shader.inputs["Normal"])

    for image in [base_image, orm_image] + ([normal_image] if p.inputs["Normal"].is_linked else []):
        image.filepath_raw = os.path.join(TEXTURE_DIR, image.name + ".png")
        image.file_format = "PNG"
        image.save()
        image.pack()
    bpy.data.images.remove(rough_image)
    bpy.data.images.remove(metal_image)
    bake_jobs[key] = new_mat
    log(f"Baked {index}/{len(bake_jobs)}: {obj.name} / {mat.name}; mean RGB {base_pixels[:, :3].mean(axis=0).round(3).tolist()}")

for obj in objects:
    for slot in obj.material_slots:
        if slot.material:
            key = (obj.as_pointer(), slot.material.as_pointer())
            if key in bake_jobs and isinstance(bake_jobs[key], bpy.types.Material):
                slot.material = bake_jobs[key]

# Give every material its main PBR textures on TEXCOORD_0, the UV channel
# handled most consistently by Unity's built-in glTF importers.
for obj in objects:
    if "UnityBakeUV" in obj.data.uv_layers:
        source = obj.data.uv_layers[0]
        source.name = "UnityOriginalUV"
        bake_uv = obj.data.uv_layers["UnityBakeUV"]
        obj.data.uv_layers.active_index = next(i for i, layer in enumerate(obj.data.uv_layers) if layer.name == "UnityBakeUV")
        bpy.ops.object.select_all(action="DESELECT")
        obj.hide_set(False)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=1.1519173, island_margin=0.015)
        bpy.ops.object.mode_set(mode="OBJECT")
        obj.data.uv_layers.active_index = next(i for i, layer in enumerate(obj.data.uv_layers) if layer.name == "UnityBakeUV")
        obj.data.uv_layers.remove(obj.data.uv_layers[0])
        obj.data.uv_layers[0].name = "UVMap"
        obj.data.uv_layers.active_index = 0
        obj.data.uv_layers[0].active_render = True

# Replace unsupported glass/transmission with a standard opaque, textured PBR
# material. KHR_materials_transmission otherwise produces a pink Unity shader.
led_material = bpy.data.materials.new("Indicators - Unity PBR Lens")
led_material.use_nodes = True
nt = led_material.node_tree
nt.nodes.clear()
output = nt.nodes.new("ShaderNodeOutputMaterial")
shader = nt.nodes.new("ShaderNodeBsdfPrincipled")
nt.links.new(shader.outputs["BSDF"], output.inputs["Surface"])
shader.inputs["Metallic"].default_value = 0.0
shader.inputs["Roughness"].default_value = 0.18
shader.inputs["IOR"].default_value = 1.46
led_image = bpy.data.images.new("indicator_lens_BaseColor", 64, 64, alpha=False)
led_image.generated_color = (0.92, 0.97, 0.96, 1.0)
led_image.pixels.foreach_set(np.tile(np.array([0.92, 0.97, 0.96, 1.0], dtype=np.float32), 64 * 64))
led_image.update()
led_image.filepath_raw = os.path.join(TEXTURE_DIR, "indicator_lens_BaseColor.png")
led_image.file_format = "PNG"
led_image.save()
led_image.pack()
texture = nt.nodes.new("ShaderNodeTexImage")
texture.image = led_image
nt.links.new(texture.outputs["Color"], shader.inputs["Base Color"])
for obj in objects:
    for slot in obj.material_slots:
        if slot.material and slot.material.name == "Indicators - Clear Glass":
            slot.material = led_material

bpy.ops.object.select_all(action="DESELECT")
for obj in objects:
    obj.select_set(True)
bpy.context.view_layer.objects.active = objects[0]
log(f"Exporting {len(objects)} separate mesh objects")
bpy.ops.export_scene.gltf(
    filepath=OUT_GLB,
    export_format="GLB",
    use_selection=True,
    export_apply=True,
    export_texcoords=True,
    export_normals=True,
    export_tangents=False,
    export_materials="EXPORT",
    export_image_format="AUTO",
    export_cameras=False,
    export_lights=False,
    export_animations=False,
    export_extras=True,
    export_yup=True,
)
log(f"Finished: {OUT_GLB} ({os.path.getsize(OUT_GLB):,} bytes)")
result = {"status": "ok", "glb": OUT_GLB, "mesh_objects": len(objects), "baked_materials": len(bake_jobs)}
