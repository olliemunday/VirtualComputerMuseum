import bpy
import bmesh
from mathutils import Vector

# Distance to offset the display behind the glass (in Blender units)
OFFSET_DISTANCE = 0.005  # 5mm offset, adjust as needed

def find_crt_glass_object():
    """Find the object containing the CRT Glass submesh"""
    # Check for ECRAN object (screen in French)
    ecran = bpy.data.objects.get("ECRAN")
    if ecran and ecran.type == 'MESH':
        return ecran
    
    # Fallback: search for CRT Glass in material names
    for obj in bpy.data.objects:
        if obj.type == 'MESH':
            for mat_slot in obj.material_slots:
                if mat_slot.material and 'CRT Glass' in mat_slot.material.name:
                    return obj
            # Also check if the object itself is named CRT Glass
            if 'CRT Glass' in obj.name:
                return obj
    return None

def create_display_submesh(obj):
    """Create Display submesh from CRT Glass geometry"""
    
    # Make sure we're in object mode
    bpy.ops.object.mode_set(mode='OBJECT')
    
    # Select the object
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    # Get the mesh data
    mesh = obj.data
    
    # Find faces assigned to CRT Glass material or use all faces if it's the ECRAN object
    crt_glass_material_index = -1
    for i, mat_slot in enumerate(obj.material_slots):
        if mat_slot.material and 'CRT Glass' in mat_slot.material.name:
            crt_glass_material_index = i
            break
    
    # If no CRT Glass material found and this is the ECRAN object, use the first material
    if crt_glass_material_index == -1 and obj.name == "ECRAN":
        print(f"Using ECRAN object with material: {obj.material_slots[0].material.name if len(obj.material_slots) > 0 else 'None'}")
        crt_glass_material_index = 0
    
    if crt_glass_material_index == -1:
        print("Could not find CRT Glass material")
        return False
    
    # Create a bmesh from the object
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    
    # Find all faces with the CRT Glass material
    glass_faces = [f for f in bm.faces if f.material_index == crt_glass_material_index]
    
    if not glass_faces:
        print("No faces found with CRT Glass material")
        bm.free()
        return False
    
    print(f"Found {len(glass_faces)} faces with CRT Glass material")
    
    # Duplicate the glass faces
    new_verts = []
    new_faces = []
    vert_map = {}
    
    for face in glass_faces:
        face_verts = []
        for vert in face.verts:
            if vert not in vert_map:
                # Offset vertex along its normal (inward)
                new_pos = vert.co - face.normal * OFFSET_DISTANCE
                new_vert = bm.verts.new(new_pos)
                vert_map[vert] = new_vert
                new_verts.append(new_vert)
            face_verts.append(vert_map[vert])
        
        # Create new face
        try:
            new_face = bm.faces.new(face_verts)
            new_faces.append(new_face)
        except ValueError:
            # Face already exists, skip
            pass
    
    # Create or get Display material
    display_mat = bpy.data.materials.get("Display")
    if display_mat is None:
        display_mat = bpy.data.materials.new(name="Display")
        display_mat.use_nodes = True
        # Set up a basic emissive material for the display
        nodes = display_mat.node_tree.nodes
        nodes.clear()
        
        # Output node
        output = nodes.new('ShaderNodeOutputMaterial')
        output.location = (300, 0)
        
        # Emission shader for display
        emission = nodes.new('ShaderNodeEmission')
        emission.location = (0, 0)
        emission.inputs['Color'].default_value = (0.0, 0.0, 0.0, 1.0)  # Black when off
        emission.inputs['Strength'].default_value = 1.0
        
        # Connect
        display_mat.node_tree.links.new(emission.outputs['Emission'], output.inputs['Surface'])
    
    # Add Display material if not already in slots
    display_mat_index = -1
    for i, mat_slot in enumerate(obj.material_slots):
        if mat_slot.material and mat_slot.material.name == "Display":
            display_mat_index = i
            break
    
    if display_mat_index == -1:
        obj.data.materials.append(display_mat)
        display_mat_index = len(obj.material_slots) - 1
    
    # Assign Display material to new faces
    for face in new_faces:
        face.material_index = display_mat_index
    
    # Update the mesh
    bm.to_mesh(mesh)
    bm.free()
    
    mesh.update()
    
    print(f"Created {len(new_faces)} Display faces")
    print(f"Assigned to material slot {display_mat_index}")
    
    return True

# Main execution
print("=" * 50)
print("Creating Display submesh")
print("=" * 50)

# Find the object with CRT Glass
obj = find_crt_glass_object()

if obj is None:
    print("ERROR: Could not find object with CRT Glass submesh")
    print("Available objects:")
    for o in bpy.data.objects:
        if o.type == 'MESH':
            print(f"  - {o.name}")
            for mat_slot in o.material_slots:
                if mat_slot.material:
                    print(f"    Material: {mat_slot.material.name}")
else:
    print(f"Found CRT Glass in object: {obj.name}")
    if create_display_submesh(obj):
        print("SUCCESS: Display submesh created")
        # Save the file
        bpy.ops.wm.save_mainfile()
        print("File saved")
    else:
        print("FAILED: Could not create Display submesh")

print("=" * 50)
