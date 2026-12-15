"""Export the CD drive to a Unity-ready GLB at real-world scale.

The source .blend is authored without meaningful scene units: the drive is
roughly 7.2 x 2.0 x 9.8 Blender units, which the glTF exporter writes as
metres. Unity therefore imports it as a ~7 m wide drive.

This script bakes every mesh into world space, uniformly scales the whole
assembly so the faceplate is the standard 5.25-inch drive width (146 mm),
centres it on X/Y, and sits it on Z = 0. glTF's Y-up conversion then gives
Unity X = width, Y = height, Z = depth.

Run from the repository root:
    blender -b "models/hardware/Media Hardware/cd-drive-1/cd drive.blend" \
        --python "models/hardware/Media Hardware/cd-drive-1/export_glb_unity.py"

Output:
    models/hardware/Media Hardware/cd-drive-1/cd-drive.glb
"""

import os

import bpy
from mathutils import Matrix, Vector

# Standard 5.25-inch half-height optical drive faceplate width (metres).
TARGET_WIDTH = 0.146

BLEND_DIR = os.path.dirname(bpy.data.filepath)
OUT_PATH = os.path.join(BLEND_DIR, "cd-drive.glb")


def convert_metaballs_to_meshes():
    """The indicator LED is a metaball; make it a real mesh before baking."""
    for obj in list(bpy.context.scene.objects):
        if obj.type == "META":
            bpy.ops.object.select_all(action="DESELECT")
            bpy.context.view_layer.objects.active = obj
            obj.select_set(True)
            bpy.ops.object.convert(target="MESH")


def bake_world_transforms(objects):
    """Apply each object's full world transform to its mesh data."""
    for obj in objects:
        obj.data.transform(obj.matrix_world)
        obj.data.update()
        obj.parent = None
        obj.matrix_world = Matrix.Identity(4)


def mesh_bounds(objects):
    minimum = Vector((float("inf"),) * 3)
    maximum = Vector((float("-inf"),) * 3)
    for obj in objects:
        for vertex in obj.data.vertices:
            co = vertex.co
            for axis in range(3):
                minimum[axis] = min(minimum[axis], co[axis])
                maximum[axis] = max(maximum[axis], co[axis])
    return minimum, maximum


def main():
    convert_metaballs_to_meshes()

    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    if not meshes:
        raise RuntimeError("No mesh objects to export")

    bake_world_transforms(meshes)

    minimum, maximum = mesh_bounds(meshes)
    width = maximum.x - minimum.x
    if width <= 0:
        raise RuntimeError("Drive has zero width")

    scale = TARGET_WIDTH / width
    center = (minimum + maximum) * 0.5
    # Scale around the origin, centre on X/Y, and put the bottom on Z = 0.
    transform = (
        Matrix.Diagonal(Vector((scale, scale, scale, 1.0)))
        @ Matrix.Translation(-Vector((center.x, center.y, minimum.z)))
    )
    for obj in meshes:
        obj.data.transform(transform)
        obj.data.update()

    minimum, maximum = mesh_bounds(meshes)
    final_size = maximum - minimum
    print(
        "Final dimensions: "
        f"{final_size.x * 1000:.1f} x {final_size.y * 1000:.1f} x "
        f"{final_size.z * 1000:.1f} mm (W x D x H)"
    )

    bpy.ops.object.select_all(action="DESELECT")
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]

    # Export the base meshes, not modifier results, to match the original GLB.
    bpy.ops.export_scene.gltf(
        filepath=OUT_PATH,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_texcoords=True,
        export_normals=True,
        export_tangents=False,
        export_materials="EXPORT",
        export_cameras=False,
        export_lights=False,
    )
    print(f"Exported {len(meshes)} mesh object(s) to {OUT_PATH}")


if __name__ == "__main__":
    main()
