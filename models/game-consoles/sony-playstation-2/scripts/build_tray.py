# PlayStation 2 with a working disc tray, for 3d-web (machines.ts 'ps2': slideDrive + slots).
#
# Built on the Sketchfab GLB (playstation_2.glb in this folder, which 3d-web shipped as-is before: its node names,
# transforms and textures stay), with the black tray body taken from playstation_2.blend ('Disk Tray', the faces in
# PS2_Tray_MouldedBlack; that file is the same model at real size in metres: x1397.06 + offset maps it exactly).
#
#   PS2_Tray            empty at the tray's front centre (slides out along -x, Blender/model frame; +z in 3d-web)
#     disk_drive        the shipped front plate (unchanged), and Plane (the PlayStation logo plate on it)
#     PS2_Tray_Body     black tray: 122 mm disc recess and pickup cutout; hidden in the case while closed
#     PS2_Tray_Seat     empty where a disc's centre lies on the recess floor (machines.ts slots[].seated)
#   front_but_reset     the top front cap (RESET, the power button here) + its icon
#   front_but_eject     the bottom front cap (EJECT) + its icon
#
# Run (writes playstation_2.tray.blend beside this folder and the GLB in 3d-web/public):
#   /Applications/Blender.app/Contents/MacOS/Blender -b --python build_tray.py
# Export only, from an edited playstation_2.tray.blend:
#   /Applications/Blender.app/Contents/MacOS/Blender -b ../playstation_2.tray.blend --python build_tray.py -- --export-only
# Then run 3d-web/build.sh (the GLB's ?v= hash).
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(MODEL_DIR, '..', '..', '..'))
SRC_BLEND = os.path.join(MODEL_DIR, 'playstation_2.blend')
TRAY_BLEND = os.path.join(MODEL_DIR, 'playstation_2.tray.blend')
SRC_GLB = os.path.join(MODEL_DIR, 'playstation_2.glb')
GLB = os.environ.get('PS2_GLB_OUT') or os.path.join(REPO, '3d-web', 'public', 'playstation-2.glb')

# playstation_2.blend (metres, origin at the centre) -> the GLB's frame as Blender imports it (fitted on 9 shared
# meshes, residual < 0.0001).
SCALE = 1397.0637
OFFSET = Vector((-187.3933, 282.5827, 231.2692))
MODEL_SCALE = 0.00072   # machines.ts: model units -> metres
DISC_HALF = 0.6         # mm: half a disc's thickness
SEAT_GAP = 0.3          # mm: clear of the floor


def export():
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.export_scene.gltf(filepath=GLB, export_format='GLB', export_extras=True, export_apply=False)
    print('PS2: wrote', GLB)


def mesh_split(obj, keep):
    """Keep only the faces for which keep(world centre) is true."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    mw = obj.matrix_world
    drop = [f for f in bm.faces if not keep(mw @ f.calc_center_median())]
    bmesh.ops.delete(bm, geom=drop, context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(obj.data)
    bm.free()


def reparent(obj, parent):
    mw = obj.matrix_world.copy()
    obj.parent = parent
    obj.matrix_parent_inverse = Matrix.Identity(4)
    obj.matrix_world = mw


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=SRC_GLB)
    O = bpy.data.objects
    drive, plane, plate = O['disk_drive'], O['Plane'], O['disk_drive_SURFACE_0']
    root = drive.parent
    bpy.context.view_layer.update()

    # ---- The tray: an empty at the front plate's front centre, the plate and logo on it --------------------------------
    pv = [plate.matrix_world @ v.co for v in plate.data.vertices]
    lo = Vector([min(v[i] for v in pv) for i in range(3)])
    hi = Vector([max(v[i] for v in pv) for i in range(3)])
    front = Vector((lo.x, (lo.y + hi.y) / 2, (lo.z + hi.z) / 2))
    tray = O.new('PS2_Tray', None)
    tray.empty_display_type = 'ARROWS'
    tray.empty_display_size = 20
    root.users_collection[0].objects.link(tray)
    tray.parent = root
    tray.matrix_world = Matrix.Translation(front)
    bpy.context.view_layer.update()
    reparent(drive, tray)
    reparent(plane, tray)

    # ---- The tray body: the black faces of the source's 'Disk Tray', in the GLB's frame, local to PS2_Tray -------------
    with bpy.data.libraries.load(SRC_BLEND, link=False) as (src, dst):
        dst.objects = ['Disk Tray']
    st = dst.objects[0]
    black = next(i for i, s in enumerate(st.material_slots) if s.material and s.material.name == 'PS2_Tray_MouldedBlack')
    mat = st.material_slots[black].material
    mat.name = 'PS2_Tray_Black'
    bm = bmesh.new()
    bm.from_mesh(st.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index != black], context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    to_local = Matrix.Translation(-front) @ Matrix.Translation(OFFSET) @ Matrix.Scale(SCALE, 4) @ st.matrix_world
    bm.transform(to_local)
    for f in bm.faces:
        f.material_index = 0
    me = bpy.data.meshes.new('PS2_Tray_Body')
    bm.to_mesh(me)
    bm.free()
    me.materials.clear()
    me.materials.append(mat)
    body = O.new('PS2_Tray_Body', me)
    tray.users_collection[0].objects.link(body)
    body.parent = tray
    body.matrix_parent_inverse = Matrix.Identity(4)
    body.matrix_basis = Matrix.Identity(4)
    bpy.data.objects.remove(st)

    # ---- The seat: the recess centre (circle fit on the source's recess wall), on the floor where a disc's rim rests ----
    centre = OFFSET + SCALE * Vector((-0.02115, -0.05914, 0)) - front
    r0, r1 = 45 / MODEL_SCALE / 1000, 58 / MODEL_SCALE / 1000
    floor = max(v.co.z for v in me.vertices if r0 <= (Vector((v.co.x, v.co.y)) - centre.xy).length <= r1)
    seat = O.new('PS2_Tray_Seat', None)
    seat.empty_display_size = 10
    tray.users_collection[0].objects.link(seat)
    seat.parent = tray
    seat.matrix_parent_inverse = Matrix.Identity(4)
    seat.location = (centre.x, centre.y, floor + (DISC_HALF + SEAT_GAP) / MODEL_SCALE / 1000)
    print('PS2: tray front', tuple(round(x, 2) for x in front), 'seat', tuple(round(x, 2) for x in seat.location))

    # ---- Front buttons: RESET (top cap) and EJECT (bottom cap) apart, each with its icon --------------------------------
    but, fb = O['front_but'], O['front_but_SURFACE_0']
    icons = O['but_but_0']
    bv = [fb.matrix_world @ v.co for v in fb.data.vertices]
    mid = (min(v.z for v in bv) + max(v.z for v in bv)) / 2
    for part, top in (('reset', True), ('eject', False)):
        node = but.copy()
        node.name = f'front_but_{part}'
        but.users_collection[0].objects.link(node)
        node.parent = but.parent
        node.matrix_parent_inverse = but.matrix_parent_inverse.copy()
        node.matrix_basis = but.matrix_basis.copy()
        bpy.context.view_layer.update()
        for src_mesh, name in ((fb, f'front_but_{part}_SURFACE_0'), (icons, f'front_but_{part}_but_0')):
            m = src_mesh.copy()
            m.data = src_mesh.data.copy()
            m.name = name
            m.data.name = name
            src_mesh.users_collection[0].objects.link(m)
            bpy.context.view_layer.update()
            mesh_split(m, (lambda c: c.z > mid) if top else (lambda c: c.z <= mid))
            reparent(m, node)
    for o in (fb, icons, O['but'], but):
        bpy.data.objects.remove(o)
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=TRAY_BLEND)
    print('PS2: saved', TRAY_BLEND)


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    if '--export-only' not in args:
        build()
    export()
