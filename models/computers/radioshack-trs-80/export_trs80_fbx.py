import bpy
import os
import mathutils

# Real-world reference: TRS-80 Model I keyboard/CPU unit
# Museums Victoria measurement: 424mm wide x 205mm deep x 85mm high
TARGET_WIDTH_M = 0.424

def world_size(obj):
    xs, ys, zs = [], [], []
    for c in obj.bound_box:
        w = obj.matrix_world @ mathutils.Vector(c)
        xs.append(w[0]); ys.append(w[1]); zs.append(w[2])
    return (max(xs)-min(xs), max(ys)-min(ys), max(zs)-min(zs))

# Ensure depsgraph updated for accurate measurement
bpy.context.view_layer.update()

ref = bpy.data.objects.get('clavier_cache')
if ref is None:
    raise RuntimeError("clavier_cache object not found!")

measured = world_size(ref)
print(f"clavier_cache world size before: X={measured[0]:.4f} Y={measured[1]:.4f} Z={measured[2]:.4f} (m in scene units)")

factor = TARGET_WIDTH_M / measured[0]
print(f"Scale factor to reach {TARGET_WIDTH_M}m width: {factor:.8f}")

# Apply uniform scale to all root objects (except cameras) so whole
# system (keyboard + CRT + cables) scales together, preserving layout.
for obj in bpy.data.objects:
    if obj.parent is None and obj.type != 'CAMERA':
        obj.scale[0] *= factor
        obj.scale[1] *= factor
        obj.scale[2] *= factor
        obj.location *= factor

bpy.context.view_layer.update()

measured_after = world_size(ref)
print(f"clavier_cache world size after: X={measured_after[0]:.4f} Y={measured_after[1]:.4f} Z={measured_after[2]:.4f}")

# Full model bounds check
mins = [1e9, 1e9, 1e9]; maxs = [-1e9, -1e9, -1e9]
for o in bpy.data.objects:
    if o.type != 'MESH':
        continue
    for c in o.bound_box:
        w = o.matrix_world @ mathutils.Vector(c)
        for i in range(3):
            mins[i] = min(mins[i], w[i])
            maxs[i] = max(maxs[i], w[i])
print(f"FULL MODEL world size after: {[round(maxs[i]-mins[i],4) for i in range(3)]}")

output_path = "/Volumes/Extreme Pro/Projects/Retro PC Simulator/RetroPCSimulator/Assets/Models/All-In-One/TRS-80/TRS-80.fbx"
os.makedirs(os.path.dirname(output_path), exist_ok=True)

bpy.ops.object.select_all(action='DESELECT')
for obj in bpy.data.objects:
    if obj.type == 'MESH':
        obj.select_set(True)

bpy.ops.export_scene.fbx(
    filepath=output_path,
    use_selection=True,
    global_scale=1.0,
    apply_unit_scale=True,
    apply_scale_options='FBX_SCALE_ALL',
    axis_forward='-Z',
    axis_up='Y',
    object_types={'MESH'},
    use_mesh_modifiers=True,
    mesh_smooth_type='FACE',
    use_tspace=True,
    use_custom_props=True,
    add_leaf_bones=False,
    primary_bone_axis='Y',
    secondary_bone_axis='X',
    bake_anim=False
)

print(f"Successfully exported scaled TRS-80 to {output_path}")
