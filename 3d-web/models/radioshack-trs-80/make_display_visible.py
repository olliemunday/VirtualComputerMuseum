import bpy
import bmesh

print("=" * 50)
print("Adjusting Display submesh visibility")
print("=" * 50)

# Find the ECRAN object
ecran = bpy.data.objects.get("ECRAN")

if not ecran:
    print("ERROR: ECRAN object not found")
else:
    # Make sure we're in object mode
    bpy.ops.object.mode_set(mode='OBJECT')
    
    # Select the object
    bpy.context.view_layer.objects.active = ecran
    ecran.select_set(True)
    
    # Get the Display material index
    display_mat_index = -1
    for i, mat_slot in enumerate(ecran.material_slots):
        if mat_slot.material and mat_slot.material.name == "Display":
            display_mat_index = i
            break
    
    if display_mat_index == -1:
        print("ERROR: Display material not found")
    else:
        print(f"Display material at slot {display_mat_index}")
        
        # Make Display material visible with a bright color for testing
        display_mat = ecran.material_slots[display_mat_index].material
        nodes = display_mat.node_tree.nodes
        
        # Find emission node
        emission = None
        for node in nodes:
            if node.type == 'EMISSION':
                emission = node
                break
        
        if emission:
            # Set to bright green for visibility testing
            emission.inputs['Color'].default_value = (0.0, 1.0, 0.0, 1.0)
            emission.inputs['Strength'].default_value = 2.0
            print("Set Display to bright green (test color)")
        
        # Now let's check the actual geometry offset
        mesh = ecran.data
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.faces.ensure_lookup_table()
        bm.verts.ensure_lookup_table()
        
        # Get Display faces
        display_faces = [f for f in bm.faces if f.material_index == display_mat_index]
        glass_faces = [f for f in bm.faces if f.material_index != display_mat_index]
        
        if display_faces and glass_faces:
            # Calculate average center of each material
            from mathutils import Vector
            display_center = Vector((0, 0, 0))
            for f in display_faces[:100]:
                display_center += f.calc_center_median()
            display_center /= min(100, len(display_faces))
            
            glass_center = Vector((0, 0, 0))
            for f in glass_faces[:100]:
                glass_center += f.calc_center_median()
            glass_center /= min(100, len(glass_faces))
            
            distance = (display_center - glass_center).length
            print(f"\nGeometry info:")
            print(f"  Display faces: {len(display_faces)}")
            print(f"  Glass faces: {len(glass_faces)}")
            print(f"  Approximate offset distance: {distance:.6f} units")
            
            if distance < 0.001:
                print("  WARNING: Display is very close to glass, may be overlapping!")
        
        bm.free()
        
        # Save
        bpy.ops.wm.save_mainfile()
        print("\nFile saved with visible Display material")

print("=" * 50)
