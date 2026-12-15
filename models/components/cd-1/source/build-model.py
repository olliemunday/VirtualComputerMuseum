"""Build the CD model at real-world scale.

Run from the repository root:

    blender -b --python models/components/cd-1/source/build-model.py

Inputs:
    models/components/cd-1/compact-disc_001.fbx     (seed model)

Outputs:
    models/components/cd-1/source/compact-disc.blend
    models/components/cd-1/compact-disc_001.fbx     (normalised source)
    RetroPCSimulator/Assets/Models/Media/cd-1/compact-disc_001.fbx

The seed model is 124 mm across and 1.89 mm thick, and Unity used to compensate
with an import globalScale of 96.776. The normalised mesh is a real CD, so the
Unity importer can stay at globalScale 1.

Targets:
    outer diameter     120.0 mm
    centre hole         15.0 mm
    thickness            1.2 mm

The radial transform preserves UVs and the texture layout. Object rotation is
left untouched so the existing prefab basis keeps working.
"""

import math
import os
import shutil

import bpy

OUTER_RADIUS_MM = 60.0
INNER_RADIUS_MM = 7.5
THICKNESS_MM = 1.2
MM = 0.001

SOURCE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.dirname(SOURCE_DIR)
REPO_ROOT = os.path.normpath(os.path.join(MODEL_DIR, "..", "..", ".."))
SEED_FBX = os.path.join(MODEL_DIR, "compact-disc_001.fbx")
SOURCE_BLEND = os.path.join(SOURCE_DIR, "compact-disc.blend")
UNITY_FBX = os.path.join(
    REPO_ROOT,
    "RetroPCSimulator",
    "Assets",
    "Models",
    "Media",
    "cd-1",
    "compact-disc_001.fbx",
)


def import_seed() -> bpy.types.Object:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=SEED_FBX)

    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    if len(meshes) != 1:
        raise RuntimeError(f"Expected one mesh object, found {len(meshes)}")
    return meshes[0]


def normalise(obj: bpy.types.Object) -> None:
    mesh = obj.data

    xs = [vertex.co.x for vertex in mesh.vertices]
    ys = [vertex.co.y for vertex in mesh.vertices]
    zs = [vertex.co.z for vertex in mesh.vertices]

    cx = (min(xs) + max(xs)) * 0.5
    cy = (min(ys) + max(ys)) * 0.5
    z_min, z_max = min(zs), max(zs)
    z_mid = (z_min + z_max) * 0.5

    radii = [math.hypot(v.co.x - cx, v.co.y - cy) for v in mesh.vertices]
    radius_inner = min(radii)
    radius_outer = max(radii)

    radial_scale = (OUTER_RADIUS_MM - INNER_RADIUS_MM) * MM / (
        radius_outer - radius_inner
    )
    radial_offset = INNER_RADIUS_MM * MM - radius_inner * radial_scale
    height_scale = THICKNESS_MM * MM / (z_max - z_min)

    for vertex in mesh.vertices:
        x = vertex.co.x - cx
        y = vertex.co.y - cy
        radius = math.hypot(x, y)
        factor = (radius * radial_scale + radial_offset) / radius if radius else 0.0
        vertex.co.x = x * factor
        vertex.co.y = y * factor
        vertex.co.z = (vertex.co.z - z_mid) * height_scale

    mesh.update()

    obj["cdOuterDiameterMm"] = OUTER_RADIUS_MM * 2.0
    obj["cdInnerDiameterMm"] = INNER_RADIUS_MM * 2.0
    obj["cdThicknessMm"] = THICKNESS_MM

    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0


def main() -> None:
    obj = import_seed()
    normalise(obj)

    # The mesh lies in local XY. Blender's Z-up -> FBX Y-up conversion then
    # gives Unity the clean default basis X=-90, Y=0, Z=0, i.e. lying flat.
    obj.rotation_mode = "XYZ"
    obj.rotation_euler = (0.0, 0.0, 0.0)
    obj.location = (0.0, 0.0, 0.0)
    obj.scale = (1.0, 1.0, 1.0)
    bpy.context.view_layer.update()

    bpy.ops.wm.save_as_mainfile(filepath=SOURCE_BLEND, compress=True)

    # FBX_SCALE_ALL writes metre units; Unity then imports at 0.12 m with its
    # globalScale left at 1.
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    temp_fbx = os.path.join(SOURCE_DIR, "compact-disc_001.fbx.tmp")
    bpy.ops.export_scene.fbx(
        filepath=temp_fbx,
        use_selection=True,
        object_types={"MESH"},
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Z",
        axis_up="Y",
        use_mesh_modifiers=True,
        path_mode="RELATIVE",
        embed_textures=False,
    )

    shutil.move(temp_fbx, SEED_FBX)
    shutil.copy2(SEED_FBX, UNITY_FBX)

    size = obj.dimensions
    print(
        "Built CD: %.1f mm outer, %.1f mm inner, %.2f mm thick"
        % (OUTER_RADIUS_MM * 2.0, INNER_RADIUS_MM * 2.0, THICKNESS_MM)
    )
    print(
        "Mesh bounds: %.4f x %.4f x %.4f m"
        % (size.x, size.y, size.z)
    )
    print(f"Wrote {SEED_FBX}")
    print(f"Wrote {UNITY_FBX}")


if __name__ == "__main__":
    main()
