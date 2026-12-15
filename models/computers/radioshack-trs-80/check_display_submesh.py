import bpy

print("=" * 50)
print("Checking Display submesh")
print("=" * 50)

# Find the ECRAN object
ecran = bpy.data.objects.get("ECRAN")

if ecran:
    print(f"ECRAN object found")
    print(f"  Materials: {len(ecran.material_slots)}")
    
    for i, mat_slot in enumerate(ecran.material_slots):
        if mat_slot.material:
            print(f"    Slot {i}: {mat_slot.material.name}")
    
    # Count faces per material
    mesh = ecran.data
    material_counts = {}
    
    for face in mesh.polygons:
        mat_idx = face.material_index
        if mat_idx not in material_counts:
            material_counts[mat_idx] = 0
        material_counts[mat_idx] += 1
    
    print(f"\n  Face counts by material slot:")
    for mat_idx, count in sorted(material_counts.items()):
        mat_name = ecran.material_slots[mat_idx].material.name if mat_idx < len(ecran.material_slots) and ecran.material_slots[mat_idx].material else "None"
        print(f"    Slot {mat_idx} ({mat_name}): {count} faces")
    
    # Check if Display material exists
    display_mat = bpy.data.materials.get("Display")
    if display_mat:
        print(f"\n  Display material exists")
        print(f"    Use nodes: {display_mat.use_nodes}")
        if display_mat.use_nodes:
            print(f"    Nodes: {[node.type for node in display_mat.node_tree.nodes]}")
    else:
        print(f"\n  Display material NOT found")
        
else:
    print("ECRAN object NOT found")

print("=" * 50)
