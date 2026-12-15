"""Export the pc-tower-3 parts as separate GLBs (+ mount empties) into 3d-web/public/ so the web app can assemble the tower at runtime.

Run:  /Applications/Blender.app/Contents/MacOS/Blender -b pc-tower-3.blend --python export_parts_glb.py
Never saves or alters any source .blend (everything is appended / edited in this session only).

Outputs (public/):
  pc-case-vionex.glb     case + LEDs, no internals, ALL slot brackets / bay blanks kept; Empties Mount_Board, Mount_Bay35_1/2, Mount_Bay525_1/2
  pc-board-pvi486.glb    PVI_* board, PVI_Root at origin (board frame); Empties Mount_CPU/SIMM1/SIMM2/VLB/ISA1-4/PCI1-3 (children of PVI_Root)
  pc-simm-72pin.glb      SIMM16_* (root = mount root)
  pc-gpu-sspro.glb       SSPRO_*  (root = mount root)
  pc-cpu-486dx4.glb      'CPU 486 - *' (root 'CPU 486 - root' = mount root)
  pc-parts-mounts.json   every mount's transform in its file's frame (glTF Y-up, metres, quaternion xyzw) + Blender Z-up values
Placing a part's root at a Mount_* empty with identity local transform reproduces the merged pc-tower-3.glb placement (export_web_glb.py).

Mount derivation
  Mount_Board  : exactly the board root constants of export_web_glb.py: (0.0852, 0.0845, 0.14358) m, -90 deg about Y.
  Mount_Bay*   : Blender frame, front = -Y, up = +Z, identity rotation (the floppy GLB also has front = -Y, up = +Z).
                 x = centre of the bay's blank cover, z = underside (bottom) of the blank cover, y = -141 mm, i.e. a 148 mm
                 deep drive whose origin is at its depth centre / bottom centre (floppy-drive-1 convention) has its front face
                 at y = -215 mm = the front face of the blank covers (flush with the bezel).
                 Covers (bbox mm): 3.5 bay1 x[-74,27.6] z[229.6,255]; 3.5 bay2 z[204.2,229.6]; 5.25 bay1 x[-74,74] z[297,339]; 5.25 bay2 z[255,297].
  Board mounts : board frame mm, x = 109 - t, y = 127 - u. See SPECS.md section 3 and asus-pvi-486sp3/scripts/build.py (ISA_T, PCI_T).
"""
import bpy, math, os, json
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(bpy.data.filepath))
MODELS = os.path.dirname(os.path.dirname(HERE))   # repo-root models/
PUB = os.path.join(os.path.dirname(MODELS), '3d-web', 'public')
MM = 0.001
EXPORT_ROOTS = ['Baby AT Case', '05 Indicator LEDs']
T = Matrix.Translation
RX = lambda a: Matrix.Rotation(math.radians(a), 4, 'X')
RY = lambda a: Matrix.Rotation(math.radians(a), 4, 'Y')
RZ = lambda a: Matrix.Rotation(math.radians(a), 4, 'Z')
MOUNTS = {}   # file -> {name: Blender world matrix}


def append(path, keep):
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = [n for n in src.objects if keep(n)]
    return [o for o in dst.objects if o is not None]


def walk(c):
    yield c
    for ch in c.children:
        yield from walk(ch)


def empty(name, mw, coll, parent=None, size=0.01):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type, e.empty_display_size = 'ARROWS', size
    coll.objects.link(e)
    if parent is not None:
        e.parent = parent
        e.matrix_parent_inverse = Matrix.Identity(4)
        e.matrix_basis = mw
    else:
        e.matrix_world = mw
    return e


def do_export(path, objs):
    bpy.context.view_layer.update()
    sel = set(objs)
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
    bpy.ops.export_scene.gltf(
        filepath=path, export_format='GLB', use_selection=True, export_apply=True,
        export_yup=True, export_texcoords=True, export_normals=True, export_materials='EXPORT',
        export_image_format='WEBP', export_image_quality=88,
        export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
        export_cameras=False, export_lights=False, export_animations=False)
    print('PARTS EXPORT', os.path.basename(path), len(sel), 'objects', os.path.getsize(path), 'bytes')


def record(fname, e):
    MOUNTS.setdefault(fname, {})[e.name] = e.matrix_world.copy()


def seatless(fname, objs, root):
    """export a part with its root at the origin"""
    root.parent = None
    root.matrix_world = Matrix.Identity(4)
    do_export(os.path.join(PUB, fname), objs)


# ---- case: flat materials (same as export_web_glb.py) --------------------------------------------
FLAT = {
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

# ---- 1. case --------------------------------------------------------------------------------------
case_sel = set()
for r in EXPORT_ROOTS:
    for c in walk(bpy.data.collections[r]):
        if c.hide_render:
            continue
        for o in c.objects:
            if not o.hide_render:
                case_sel.add(o)
for o in [o for o in case_sel if o.type in ('CURVE', 'FONT')]:
    bpy.context.view_layer.objects.active = o
    with bpy.context.temp_override(selected_editable_objects=[o], active_object=o, object=o):
        bpy.ops.object.convert(target='MESH')

mc = bpy.data.collections['Baby AT Case']
FRONT_Y = -141 * MM
bays = {   # name: (x centre mm, z bottom mm)  from the blank-cover world bboxes
    'Mount_Bay35_1': (-23.2, 229.6), 'Mount_Bay35_2': (-23.2, 204.2),
    'Mount_Bay525_1': (0.0, 297.0), 'Mount_Bay525_2': (0.0, 255.0),
}
# verify against the actual covers so the numbers can't drift
for nm, cover in (('Mount_Bay35_1', '3.5 Bay 1 blank cover'), ('Mount_Bay35_2', '3.5 Bay 2 blank cover'),
                  ('Mount_Bay525_1', '5.25 Bay 1 blank cover'), ('Mount_Bay525_2', '5.25 Bay 2 blank cover')):
    o = bpy.data.objects[cover]
    pts = [o.matrix_world @ Vector(v) for v in o.bound_box]
    bays[nm] = (round((min(p.x for p in pts) + max(p.x for p in pts)) / 2 / MM, 3), round(min(p.z for p in pts) / MM, 3))
    bays[nm + '_y'] = round(min(p.y for p in pts) / MM, 3)
print('BAYS', bays)
new = [empty('Mount_Board', T((0.0852, 0.0845, 0.14358)) @ RY(-90), mc, size=0.03)]
for nm in ('Mount_Bay35_1', 'Mount_Bay35_2', 'Mount_Bay525_1', 'Mount_Bay525_2'):
    x, z = bays[nm]
    new.append(empty(nm, T((x * MM, FRONT_Y, z * MM)), mc, size=0.02))
bpy.context.view_layer.update()
for e in new:
    record('pc-case-vionex.glb', e)
do_export(os.path.join(PUB, 'pc-case-vionex.glb'), case_sel | set(new))
for e in new:
    bpy.data.objects.remove(e)

hw = bpy.data.collections.new('parts scratch')
mc.children.link(hw)


def cleanup(objs):
    for o in objs:
        bpy.data.objects.remove(o)


# ---- 2. board -------------------------------------------------------------------------------------
board = append(os.path.join(MODELS, 'motherboards', 'asus-pvi-486sp3', 'asus-pvi-486sp3.blend'),
               lambda n: n.startswith('PVI_') and n not in ('PVI_Camera', 'PVI_Sun'))
for o in board:
    hw.objects.link(o)
broot = bpy.data.objects['PVI_Root']
broot.parent = None
broot.matrix_world = Matrix.Identity(4)
bm = {}
bm['Mount_CPU'] = T((79.25 * MM, -45.5 * MM, 9.2 * MM))   # (0.8 + 9.0 - 0.6) mm, see export_web_glb.py
for n, t in ((1, 20.75), (2, 31.0)):
    bm[f'Mount_SIMM{n}'] = T(((109 - t) * MM, 54.5 * MM, 2.8 * MM)) @ RY(22) @ RZ(-90)
PITCH = 20.32
ISA_T = {n: 212.5 - (4 - n) * PITCH for n in (1, 2, 3, 4)}
PCI_T = {n: ISA_T[1] - 14.8 - (3 - n) * PITCH for n in (1, 2, 3)}
card = lambda t: T(((109 - t) * MM, 128.31 * MM, 7.3 * MM))
bm['Mount_VLB'] = card(ISA_T[1])                          # = (-42.54, 128.31, 7.3) mm
for n, t in ISA_T.items():
    bm[f'Mount_ISA{n}'] = card(t)
for n, t in PCI_T.items():
    bm[f'Mount_PCI{n}'] = card(t)
new = [empty(k, v, hw, parent=broot, size=0.01) for k, v in bm.items()]
bpy.context.view_layer.update()
for e in new:
    record('pc-board-pvi486.glb', e)
do_export(os.path.join(PUB, 'pc-board-pvi486.glb'), set(board) | set(new))
cleanup(new + board)

# ---- 3. GPU ---------------------------------------------------------------------------------------
gpu = append(os.path.join(MODELS, 'expansion-cards', 'diamond-speedstar-pro-vlb', 'diamond-speedstar-pro-vlb.blend'), lambda n: n.startswith('SSPRO_'))
for o in gpu:
    hw.objects.link(o)
seatless('pc-gpu-sspro.glb', gpu, bpy.data.objects['SSPRO_Root'])
cleanup(gpu)

# ---- 4. SIMM --------------------------------------------------------------------------------------
simm = append(os.path.join(MODELS, 'memory', 'simm-72pin-16mb', 'simm-72pin-16mb.blend'), lambda s: s.startswith('SIMM16_'))
for o in simm:
    hw.objects.link(o)
seatless('pc-simm-72pin.glb', simm, next(o for o in simm if o.type == 'EMPTY'))
cleanup(simm)

# ---- 5. CPU ---------------------------------------------------------------------------------------
cpu = [o for o in append(os.path.join(MODELS, 'cpus', 'intel-486-dx2', 'intel-486-dx2.blend'), lambda n: True) if o.type == 'MESH']
for o in cpu:
    hw.objects.link(o)
names = {'Pins': 'CPU 486 - pins', 'Куб': 'CPU 486 - package', 'Куб.001': 'CPU 486 - key pin'}
croot = bpy.data.objects.new('CPU 486 - root', None)
hw.objects.link(croot)
for o in cpu:
    o.name = names.get(o.name, 'CPU 486 - ' + o.name)
    mw = o.matrix_world.copy()
    o.parent = croot
    o.matrix_parent_inverse = Matrix.Identity(4)
    o.matrix_basis = mw
do_export(os.path.join(PUB, 'pc-cpu-486dx4.glb'), cpu + [croot])
cleanup(cpu + [croot])


# ---- mounts json ----------------------------------------------------------------------------------
def to_y_up(m):
    c = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))   # Blender Z-up -> glTF Y-up
    return c @ m @ c.inverted()


out = {'_doc': 'World transform of each mount empty in its own file frame. glTF Y-up metres, rotation = quaternion xyzw; '
               'blender_* = Blender Z-up frame (metres, quaternion wxyz). Board mounts are in the board frame (PVI_Root at origin).',
       'files': {}}
for f, d in MOUNTS.items():
    out['files'][f] = {}
    for k, m in d.items():
        g = to_y_up(m)
        t, q = g.to_translation(), g.to_quaternion()
        bt, bq = m.to_translation(), m.to_quaternion()
        out['files'][f][k] = {'position': [round(v, 6) for v in t], 'quaternion': [round(q.x, 6), round(q.y, 6), round(q.z, 6), round(q.w, 6)],
                              'blender_position': [round(v, 6) for v in bt], 'blender_quaternion_wxyz': [round(v, 6) for v in bq]}
with open(os.path.join(PUB, 'pc-parts-mounts.json'), 'w') as fh:
    json.dump(out, fh, indent=1)
print('PARTS DONE')
