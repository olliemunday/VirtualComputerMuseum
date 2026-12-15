"""Game Boy Color: FBX + textures -> optimised .blend + .glb. Run: blender -b --python build.py"""
import bpy, os, numpy as np
from mathutils import Vector, Matrix
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEX, OPT = f'{D}/textures', f'{D}/opt_tex'
os.makedirs(OPT, exist_ok=True)
WIDTH_M = 0.075      # real Game Boy Color is 75 mm wide
SIZE = 1024

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=f'{D}/source/Gameboy.fbx')
for o in list(bpy.data.objects):          # drop the stray ground plane
    if o.name.startswith('Plane'): bpy.data.objects.remove(o, do_unlink=True)
body = bpy.data.objects['Box001']; body.name = 'Game Boy Color'
for o in bpy.data.objects: o.select_set(o is body)
bpy.context.view_layer.objects.active = body
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
me = body.data

# --- orientation: screen normal -> +Z, device top -> +Y, from the UV atlas ---
uv = me.uv_layers.active.data
def region_faces(u0, u1, v0, v1):
    out = []
    for p in me.polygons:
        c = np.mean([uv[l].uv for l in p.loop_indices], axis=0)
        if u0 <= c[0] <= u1 and v0 <= c[1] <= v1: out.append(p)
    return out
scr = region_faces(0.10, 0.34, 0.36, 0.56)   # LCD on the atlas (v flipped: image y 350-500 of 768)
dpad = region_faces(0.09, 0.18, 0.13, 0.27)
n = sum((p.normal * p.area for p in scr), Vector()).normalized()
sc = sum((p.center for p in scr), Vector()) / len(scr)
dc = sum((p.center for p in dpad), Vector()) / len(dpad)
print('screen normal', n, 'faces', len(scr), len(dpad))
q = n.rotation_difference(Vector((0, 0, 1)))
body.data.transform(q.to_matrix().to_4x4())
up = (q @ (sc - dc)); up.z = 0
ang = up.normalized().rotation_difference(Vector((0, 1, 0)))
body.data.transform(ang.to_matrix().to_4x4())
# metres, centred on XY, base on the table
bb = [Vector(c) for c in body.bound_box]
w = max(v.x for v in bb) - min(v.x for v in bb)
body.data.transform(Matrix.Scale(WIDTH_M / w, 4))
bb = [Vector(c) for c in body.bound_box]
cx = (max(v.x for v in bb) + min(v.x for v in bb)) / 2; cy = (max(v.y for v in bb) + min(v.y for v in bb)) / 2
body.data.transform(Matrix.Translation((-cx, -cy, -min(v.z for v in bb))))
bpy.context.view_layer.update(); print('dims m', tuple(body.dimensions))

# --- textures ---
def load(name):
    im = bpy.data.images.load(f'{TEX}/{name}'); im.scale(SIZE, SIZE); return im, np.array(im.pixels[:], dtype=np.float32).reshape(-1, 4)
def make(name, px, cs):
    im = bpy.data.images.new(name, SIZE, SIZE, alpha=False); im.pixels.foreach_set(px.ravel()); im.filepath_raw = f'{OPT}/{name}.png'; im.file_format = 'PNG'; im.save()
    bpy.data.images.remove(im); im = bpy.data.images.load(f'{OPT}/{name}.png'); im.colorspace_settings.name = cs; im.pack(); return im
_, base = load('DefaultMaterial_Base_Color.png')
_, ao = load('GB_occlusion.png')
_, rough = load('DefaultMaterial_Roughness.png')
_, metal = load('DefaultMaterial_Metallic.png')
_, nrm = load('DefaultMaterial_Normal_DirectX.png')
_, emi = load('DefaultMaterial_Base_Emissive.png')
b = base.copy(); b[:, :3] *= (0.55 + 0.45 * ao[:, :1]); b[:, 3] = 1
orm = np.ones_like(base); orm[:, 1] = rough[:, 0]; orm[:, 2] = metal[:, 0]
n2 = nrm.copy(); n2[:, 1] = 1 - n2[:, 1]; n2[:, 3] = 1
e = emi.copy(); e[:, 3] = 1
imgs = dict(base=make('gbc_base', b, 'sRGB'), orm=make('gbc_orm', orm, 'Non-Color'),
            nrm=make('gbc_normal', n2, 'Non-Color'), emi=make('gbc_emissive', e, 'sRGB'))
for im in bpy.data.images:
    if im.name not in [i.name for i in imgs.values()]: bpy.data.images.remove(im)

# --- one material for the whole atlas ---
mat = bpy.data.materials.new('Game Boy Color'); mat.use_nodes = True
nt = mat.node_tree; nt.nodes.clear()
out = nt.nodes.new('ShaderNodeOutputMaterial'); bs = nt.nodes.new('ShaderNodeBsdfPrincipled'); nt.links.new(bs.outputs[0], out.inputs[0])
def tex(im): t = nt.nodes.new('ShaderNodeTexImage'); t.image = im; return t
nt.links.new(tex(imgs['base']).outputs[0], bs.inputs['Base Color'])
sp = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(tex(imgs['orm']).outputs[0], sp.inputs[0])
nt.links.new(sp.outputs[1], bs.inputs['Roughness']); nt.links.new(sp.outputs[2], bs.inputs['Metallic'])
nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(tex(imgs['nrm']).outputs[0], nm.inputs['Color']); nt.links.new(nm.outputs[0], bs.inputs['Normal'])
nt.links.new(tex(imgs['emi']).outputs[0], bs.inputs['Emission Color']); bs.inputs['Emission Strength'].default_value = 1.0
me.materials.clear(); me.materials.append(mat)
for p in me.polygons: p.material_index = 0
me.update()
bpy.ops.object.shade_smooth() if False else None

bpy.ops.wm.save_as_mainfile(filepath=f'{D}/game-boy-color.optimised.blend')
bpy.ops.export_scene.gltf(filepath=f'{D}/game-boy-color.glb', export_format='GLB', export_image_format='WEBP',
    export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6, export_yup=True, use_selection=False)
