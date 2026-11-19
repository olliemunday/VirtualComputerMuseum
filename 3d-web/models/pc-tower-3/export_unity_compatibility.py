"""Build a conservative Unity PBR GLB, preserving every mesh object."""
import bpy
import os
import json
import struct

ROOT = os.path.dirname(bpy.data.filepath)
OUTPUT = os.path.join(ROOT, 'pc-tower-3-unity.glb')

# Convert non-mesh renderable objects individually; never join.
bpy.ops.object.select_all(action='DESELECT')
convert = [o for o in bpy.context.scene.objects if o.type in {'FONT','CURVE','META','SURFACE'} and not o.hide_render]
for o in convert:
    o.hide_set(False)
    o.select_set(True)
if convert:
    bpy.context.view_layer.objects.active = convert[0]
    bpy.ops.object.convert(target='MESH')
objects = [o for o in bpy.context.scene.objects if o.type == 'MESH' and not o.hide_render]
for o in objects:
    o.hide_set(False)

# Use only exporter-native Principled BSDF properties for solid-color materials.
# The CD face had baked textures in the correct sRGB color, but some Unity glTF
# importers do not assign them. Base-color factors avoid that failure entirely.
for mat in bpy.data.materials:
    if not mat.use_nodes:
        continue
    p = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if not p:
        continue
    if mat.name in {'BEIGE PLASTIC', '05 | Charcoal ABS · fine molded grain', 'Indicators - Clear Glass'}:
        for name in ['Base Color','Metallic','Roughness','Normal','Transmission Weight','Coat Weight']:
            for link in list(p.inputs[name].links):
                mat.node_tree.links.remove(link)
        if mat.name == 'BEIGE PLASTIC':
            p.inputs['Base Color'].default_value = (0.53, 0.44, 0.30, 1.0)
            p.inputs['Metallic'].default_value = 0.0
            p.inputs['Roughness'].default_value = 0.32
        elif mat.name == 'Indicators - Clear Glass':
            mat.name = 'Indicators - Opaque PBR'
            p.inputs['Base Color'].default_value = (0.85, 0.92, 0.90, 1.0)
            p.inputs['Metallic'].default_value = 0.0
            p.inputs['Roughness'].default_value = 0.18
            p.inputs['Transmission Weight'].default_value = 0.0
            p.inputs['Coat Weight'].default_value = 0.0
            p.inputs['Alpha'].default_value = 1.0
        else:
            p.inputs['Metallic'].default_value = 0.0
            p.inputs['Roughness'].default_value = 0.75

# Remove all unsupported optional shader extensions from other materials too.
# Standard glTF metallic-roughness is recognized by glTFast and UnityGLTF.
for mat in bpy.data.materials:
    if not mat.use_nodes:
        continue
    for p in [n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED']:
        p.inputs['Transmission Weight'].default_value = 0.0
        p.inputs['Coat Weight'].default_value = 0.0
        p.inputs['Specular IOR Level'].default_value = 0.5
        for link in list(p.inputs['Transmission Weight'].links):
            mat.node_tree.links.remove(link)

bpy.ops.object.select_all(action='DESELECT')
for o in objects:
    o.select_set(True)
bpy.context.view_layer.objects.active = objects[0]
bpy.ops.export_scene.gltf(
    filepath=OUTPUT,
    export_format='GLB',
    use_selection=True,
    export_apply=True,
    export_texcoords=True,
    export_normals=True,
    export_materials='EXPORT',
    export_image_format='AUTO',
    export_cameras=False,
    export_lights=False,
    export_animations=False,
    export_extras=True,
    export_yup=True,
)

# Use base-color factors for the few materials with explicit solid-color image
# textures. This is lossless for their intended color and avoids relying on a
# particular glTF importer's texture binding behavior.
with open(OUTPUT, 'rb') as f:
    f.read(12)
    json_length, json_type = struct.unpack('<II', f.read(8))
    gltf = json.loads(f.read(json_length))
    bin_length, bin_type = struct.unpack('<II', f.read(8))
    binary = f.read(bin_length)

for mat in gltf.get('materials', []):
    pbr = mat.get('pbrMetallicRoughness', {})
    if mat.get('name') in {'Drive Face | BEIGE PLASTIC', 'Tray Front | BEIGE PLASTIC', 'Button1 | BEIGE PLASTIC', 'Button2 | BEIGE PLASTIC', 'Eject Stop - Embossed Mesh | BEIGE PLASTIC', 'Fast Forward - Embossed Mesh | BEIGE PLASTIC', 'Volume Slider | BEIGE PLASTIC'}:
        pbr.pop('baseColorTexture', None)
        pbr.pop('metallicRoughnessTexture', None)
        pbr['baseColorFactor'] = [0.53, 0.44, 0.30, 1.0]
        pbr['metallicFactor'] = 0.0
        pbr['roughnessFactor'] = 0.32
        mat.pop('normalTexture', None)
    elif mat.get('name') == 'Tray | Beige + Creative + 52mx':
        # Preserve the baked Creative/52mx artwork on the tray's base-color texture.
        pbr['baseColorFactor'] = [1.0, 1.0, 1.0, 1.0]
        pbr['metallicFactor'] = 0.0
        pbr['roughnessFactor'] = 0.32
        mat.pop('normalTexture', None)
    elif mat.get('name') in {'Indicators - Opaque PBR', 'Indicators - Unity PBR Lens'}:
        pbr.pop('baseColorTexture', None)
        pbr['baseColorFactor'] = [0.85, 0.92, 0.90, 1.0]
        pbr['metallicFactor'] = 0.0
        pbr['roughnessFactor'] = 0.18
        mat.pop('extensions', None)
        mat.pop('normalTexture', None)
        mat['alphaMode'] = 'OPAQUE'

encoded = json.dumps(gltf, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
encoded += b' ' * ((-len(encoded)) % 4)
with open(OUTPUT, 'wb') as f:
    f.write(struct.pack('<4sII', b'glTF', 2, 12 + 8 + len(encoded) + 8 + len(binary)))
    f.write(struct.pack('<II', len(encoded), 0x4E4F534A))
    f.write(encoded)
    f.write(struct.pack('<II', len(binary), 0x004E4942))
    f.write(binary)
print('UNITY_COMPAT_EXPORT', OUTPUT, len(objects), os.path.getsize(OUTPUT), flush=True)
