"""Export pc-tower-3 for 3d-web (public/pc-tower-3.glb) with the PVI-486 Windows 95 hardware fitted inside.

Run:  /Applications/Blender.app/Contents/MacOS/Blender -b pc-tower-3.blend --python export_web_glb.py
Never saves or alters the source .blend: the hardware is appended into this session only, then exported.

Hardware (matches 3d-web/vms/pc-pvi486-win95/files/86box.cfg):
  ASUS PVI-486SP3 board        ../../components/asus-pvi-486sp3/asus-pvi-486sp3.blend       (PVI_*)
  486 CPU in Socket 3          ../../components/intel-486-dx2/intel-486-dx2.blend           (the model is labelled DX2; the VM runs a DX4-100)
  2 x 16 MB 72-pin SIMM        ../../components/simm-72pin-16mb/simm-72pin-16mb.blend       (SIMM16_*), in SIMM1 + SIMM2, 22 deg angled sockets
  Diamond SpeedStar PRO VLB    ../../components/diamond-speedstar-pro-vlb/diamond-speedstar-pro-vlb.blend (SSPRO_*), in ISA1 + VLB, bracket in slot opening 4
The card replaces the case's blank cover in opening 4 and its stand-in VGA connector, which are left out.
Placement (see each model's reference/NOTES.md and SPECS.md):
  board root in the case: (0.0852, 0.0845, 0.14358) m, rotated -90 deg about Y (component side toward -x)
  in the board's frame (mm): card root (-42.54, 128.31, 7.3); SIMM roots (109 - t, 54.5, 2.8) with t = 20.75 / 31.0,
  rotated -90 deg about Z then 22 deg about Y; CPU centred on the Socket 3 pin field (79.25, -45.5), body on the socket top (9.8).
"""
import bpy, math, os
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(bpy.data.filepath))
MODELS = os.path.dirname(os.path.dirname(HERE))   # repo-root models/
OUT = os.path.join(os.path.dirname(MODELS), '3d-web', 'public', 'pc-tower-3.glb')
MM = 0.001
EXPORT_ROOTS = ['Baby AT Case', '05 Indicator LEDs']
LEAVE_OUT = {'Expansion slot 4 - bracket', 'Expansion slot 4 - bracket screw tab', 'VGA card - HD-15 video connector'}


def append(path, keep):
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = [n for n in src.objects if keep(n)]
    return [o for o in dst.objects if o is not None]


def walk(c):
    yield c
    for ch in c.children:
        yield from walk(ch)


hw = bpy.data.collections.new('10 Motherboard, CPU, RAM and cards')
bpy.data.collections['Baby AT Case'].children.link(hw)


def add(objs):
    for o in objs:
        hw.objects.link(o)
    return objs


# ---- board ---------------------------------------------------------------------------------------
board = add(append(os.path.join(MODELS, 'motherboards', 'asus-pvi-486sp3', 'asus-pvi-486sp3.blend'),
                   lambda n: n.startswith('PVI_') and n not in ('PVI_Camera', 'PVI_Sun')))
broot = bpy.data.objects['PVI_Root']
broot.matrix_world = Matrix.Translation((0.0852, 0.0845, 0.14358)) @ Matrix.Rotation(-math.pi / 2, 4, 'Y')


def seat(root, local):
    root.parent = broot
    root.matrix_parent_inverse = Matrix.Identity(4)
    root.matrix_basis = local


# ---- card ----------------------------------------------------------------------------------------
card = add(append(os.path.join(MODELS, 'expansion-cards', 'diamond-speedstar-pro-vlb', 'diamond-speedstar-pro-vlb.blend'),
                  lambda n: n.startswith('SSPRO_')))
seat(bpy.data.objects['SSPRO_Root'], Matrix.Translation((-42.54 * MM, 128.31 * MM, 7.3 * MM)))

# ---- SIMMs ---------------------------------------------------------------------------------------
for n, t in ((1, 20.75), (2, 31.0)):
    objs = add(append(os.path.join(MODELS, 'memory', 'simm-72pin-16mb', 'simm-72pin-16mb.blend'), lambda s: s.startswith('SIMM16_')))
    for o in objs:
        o.name = o.name.replace('SIMM16_', f'SIMM{n}_16MB_')
    root = next(o for o in objs if o.type == 'EMPTY')
    seat(root, Matrix.Translation(((109 - t) * MM, 54.5 * MM, 2.8 * MM))
         @ Matrix.Rotation(math.radians(22), 4, 'Y') @ Matrix.Rotation(-math.pi / 2, 4, 'Z'))

# ---- CPU -----------------------------------------------------------------------------------------
cpu = add(append(os.path.join(MODELS, 'cpus', 'intel-486-dx2', 'intel-486-dx2.blend'), lambda n: True))
cpu = [o for o in cpu if o.type == 'MESH']
names = {'Pins': 'CPU 486 - pins', 'Куб': 'CPU 486 - package', 'Куб.001': 'CPU 486 - key pin'}
croot = bpy.data.objects.new('CPU 486 - root', None)
hw.objects.link(croot)
for o in cpu:
    o.name = names.get(o.name, 'CPU 486 - ' + o.name)
    mw = o.matrix_world.copy()
    o.parent = croot
    o.matrix_parent_inverse = Matrix.Identity(4)
    o.matrix_basis = mw
body_bottom = 0.6 * MM                                        # package underside in the CPU model
seat(croot, Matrix.Translation((79.25 * MM, -45.5 * MM, (0.8 + 9.0) * MM - body_bottom)))

# ---- procedural materials -> flat glTF factors ----------------------------------------------------
# The glTF exporter can't read noise-driven colours and writes them with no colour at all, which shows as white.
# These are the case's procedural materials, with the beige the earlier web export used.
FLAT = {  # name prefix: (base colour, metallic, roughness)
    'Case - Warm Beige ABS Plastic': ((0.5841, 0.4851, 0.3140, 1), 0.0, 0.34),
    'Chassis - Galvanised Steel': ((0.50, 0.51, 0.52, 1), 1.0, 0.45),
    'Fasteners - Silver Zinc-Plated Steel': ((0.62, 0.63, 0.65, 1), 1.0, 0.30),
    'Rear - Slot Bracket Bright Zinc': ((0.60, 0.62, 0.64, 1), 1.0, 0.28),
    'Rear - Zinc-Plated Steel': ((0.55, 0.56, 0.58, 1), 1.0, 0.38),
}
for mat in bpy.data.materials:
    spec = next((v for k, v in FLAT.items() if mat.name.startswith(k)), None)
    if spec is None or not mat.use_nodes:
        continue
    p = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    for name in ('Base Color', 'Metallic', 'Roughness', 'Normal'):
        for link in list(p.inputs[name].links):
            mat.node_tree.links.remove(link)
    p.inputs['Base Color'].default_value, p.inputs['Metallic'].default_value, p.inputs['Roughness'].default_value = spec

# ---- export --------------------------------------------------------------------------------------
bpy.context.view_layer.update()
sel = set()
for r in EXPORT_ROOTS:
    for c in walk(bpy.data.collections[r]):
        if c.hide_render:
            continue
        for o in c.objects:
            if o.hide_render or o.name in LEAVE_OUT:
                continue
            sel.add(o)
# parents of selected objects travel with them (empties for the board, card, SIMM and CPU roots)
for o in list(sel):
    p = o.parent
    while p is not None:
        sel.add(p)
        p = p.parent
for o in bpy.context.view_layer.objects:
    o.hide_set(False)
    o.select_set(o in sel)
for c in walk(bpy.context.view_layer.layer_collection):
    c.hide_viewport = False

# curves (text labels) export as meshes only when converted
for o in [o for o in sel if o.type in ('CURVE', 'FONT')]:
    bpy.context.view_layer.objects.active = o
    with bpy.context.temp_override(selected_editable_objects=[o], active_object=o, object=o):
        bpy.ops.object.convert(target='MESH')

meshes = [o for o in sel if o.type == 'MESH']
tris = sum(sum(len(p.vertices) - 2 for p in o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.polygons) for o in meshes)
print(f'WEB EXPORT: {len(sel)} objects, {len(meshes)} meshes, {tris} triangles (evaluated)')
bpy.ops.export_scene.gltf(
    filepath=OUT, export_format='GLB', use_selection=True, export_apply=True,
    export_yup=True, export_texcoords=True, export_normals=True, export_materials='EXPORT',
    export_image_format='WEBP', export_image_quality=88,
    export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
    export_cameras=False, export_lights=False, export_animations=False)
print('WEB EXPORT OK ->', OUT, os.path.getsize(OUT))
