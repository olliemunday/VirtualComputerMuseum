"""Import ArcadeCabin.fbx, wire Unity PBR textures, save atari-pong.blend.
Run: /Applications/Blender.app/Contents/MacOS/Blender -b -P scripts/fbx_to_blend.py
"""
import bpy, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=os.path.join(ROOT, "ArcadeCabin.fbx"))

def img(name, suffix, srgb):
    p = os.path.join(ROOT, f"ArcadeCabin_{name}_{suffix}.png")
    if not os.path.exists(p): return None
    i = bpy.data.images.load(p)
    i.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
    i.pack()
    return i

def tex(nt, image, x, y):
    n = nt.nodes.new("ShaderNodeTexImage"); n.image = image; n.location = (x, y); return n

for m in bpy.data.materials:
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear(); L = nt.links
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (600, 0)
    b = nt.nodes.new("ShaderNodeBsdfPrincipled"); b.location = (300, 0)
    L.new(b.outputs[0], out.inputs[0])
    a = img(m.name, "AlbedoTransparency", True)
    if a:
        t = tex(nt, a, -500, 300)
        L.new(t.outputs["Color"], b.inputs["Base Color"])
        if m.name == "Glass":
            L.new(t.outputs["Alpha"], b.inputs["Alpha"]); m.blend_method = "BLEND"
    ms = img(m.name, "MetallicSmoothness", False)
    if ms:
        t = tex(nt, ms, -500, 0)
        sep = nt.nodes.new("ShaderNodeSeparateColor"); sep.location = (-200, 0)
        inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1; inv.location = (0, -100)
        L.new(t.outputs["Color"], sep.inputs[0])
        L.new(sep.outputs[0], b.inputs["Metallic"])
        L.new(t.outputs["Alpha"], inv.inputs[1])  # Unity smoothness in alpha
        L.new(inv.outputs[0], b.inputs["Roughness"])
    nm = img(m.name, "Normal", False)
    if nm:
        t = tex(nt, nm, -500, -300)
        nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.location = (0, -300)
        L.new(t.outputs["Color"], nmap.inputs["Color"]); L.new(nmap.outputs[0], b.inputs["Normal"])
    em = img(m.name, "Emission", True)
    if em:
        t = tex(nt, em, -500, -600)
        L.new(t.outputs["Color"], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 1.0

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "atari-pong.blend"))
print("SAVED", [(o.name, tuple(round(d,2) for d in o.dimensions)) for o in bpy.data.objects])
