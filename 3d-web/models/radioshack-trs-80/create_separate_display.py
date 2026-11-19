import bpy
import bmesh
from mathutils import Vector

# Distance to offset the display behind the glass (in Blender units)
OFFSET_DISTANCE = 0.005  # 5mm offset

print("=" * 50)
print("Creating separate Display mesh object")
print("=" * 50)

# Find the ECRAN object
ecran = bpy.data.objects.get("ECRAN")

if not ecran:
    print("ERROR: ECRAN object not found")
else:
    print(f"Found ECRAN object")
    
    # Make sure we're in object mode
    bpy.ops.object.mode_set(mode='OBJECT')
    
    # Deselect all
    bpy.ops.object.select_all(action='DESELECT')
    
    # Select the ECRAN object
    bpy.context.view_layer.objects.active = ecran
    ecran.select_set(True)
    
    # Get the original material index (should be 0 for Mat.24)
    original_material_index = 0
    
    # Create a bmesh from the object
    bm = bmesh.new()
    bm.from_mesh(ecran.data)
    bm.faces.ensure_lookup_table()
    
    # Find all faces with the original material
    glass_faces = [f for f in bm.faces if f.material_index == original_material_index]
    
    if not glass_faces:
        print("ERROR: No faces found with original material")
        bm.free()
    else:
        print(f"Found {len(glass_faces)} glass faces")
        
        # Create new mesh for Display
        display_mesh = bpy.data.meshes.new("Display_Mesh")
        display_obj = bpy.data.objects.new("Display", display_mesh)
        
        # Link to collection
        bpy.context.collection.objects.link(display_obj)
        
        # Create new bmesh for the display
        display_bm = bmesh.new()
        
        # Duplicate vertices and faces, offsetting along face normals
        vert_map = {}
        
        for face in glass_faces:
            face_verts = []
            for vert in face.verts:
                if vert not in vert_map:
                    # Offset vertex along the face normal (inward)
                    new_pos = vert.co - face.normal * OFFSET_DISTANCE
                    new_vert = display_bm.verts.new(new_pos)
                    vert_map[vert] = new_vert
                face_verts.append(vert_map[vert])
            
            # Create new face
            try:
                display_bm.faces.new(face_verts)
            except ValueError:
                # Face already exists, skip
                pass
        
        # Write bmesh to mesh
        display_bm.to_mesh(display_mesh)
        display_bm.free()
        bm.free()
        
        display_mesh.update()
        
        # Create or get Display material
        display_mat = bpy.data.materials.get("Display")
        if display_mat is None:
            display_mat = bpy.data.materials.new(name="Display")
            nodes = display_mat.node_tree.nodes
            nodes.clear()
            
            # Output node
            output = nodes.new('ShaderNodeOutputMaterial')
            output.location = (300, 0)
            
            # Emission shader for display
            emission = nodes.new('ShaderNodeEmission')
            emission.location = (0, 0)
            emission.inputs['Color'].default_value = (0.0, 1.0, 0.0, 1.0)  # Green for visibility
            emission.inputs['Strength'].default_value = 2.0
            
            # Connect
            display_mat.node_tree.links.new(emission.outputs['Emission'], output.inputs['Surface'])
        
        # Assign material to Display object
        display_obj.data.materials.append(display_mat)
        
        # Copy transform from ECRAN
        display_obj.matrix_world = ecran.matrix_world.copy()
        
        print(f"Created Display object with {len(display_mesh.polygons)} faces")
        print(f"Display object name: {display_obj.name}")
        
        # Now remove the Display material faces from ECRAN (if they exist)
        display_mat_index = -1
        for i, mat_slot in enumerate(ecran.material_slots):
            if mat_slot.material and mat_slot.material.name == "Display":
                display_mat_index = i
                break
        
        if display_mat_index != -1:
            print(f"Removing Display faces from ECRAN object...")
            
            # Select ECRAN and enter edit mode
            bpy.context.view_layer.objects.active = ecran
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_all(action='DESELECT')
            bpy.ops.object.mode_set(mode='OBJECT')
            
            # Select faces with Display material
            for face in ecran.data.polygons:
                if face.material_index == display_mat_index:
                    face.select = True
            
            # Delete selected faces
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.delete(type='FACE')
            bpy.ops.object.mode_set(mode='OBJECT')
            
            # Remove Display material slot from ECRAN
            ecran.active_material_index = display_mat_index
            bpy.ops.object.material_slot_remove()
            
            print("Removed duplicate Display faces from ECRAN")
        
        # Save the file
        bpy.ops.wm.save_mainfile()
        print("File saved")
        print(f"\nSUCCESS: Separate Display mesh object created")

print("=" * 50)
