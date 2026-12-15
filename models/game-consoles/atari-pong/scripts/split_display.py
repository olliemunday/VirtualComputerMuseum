"""Split the display (CRT screen part) out of InnerCase in atari-pong.blend.
Run: Blender -b atari-pong.blend -P scripts/split_display.py
"""
import bpy, bmesh
assert "Display" not in bpy.data.objects, "already split"
o = bpy.data.objects["InnerCase"]
bm = bmesh.new(); bm.from_mesh(o.data)
bm.faces.ensure_lookup_table()
seen = set(); best = None
for f in bm.faces:
    if f.index in seen: continue
    st = [f]; seen.add(f.index); fs = []
    while st:
        c = st.pop(); fs.append(c)
        for e in c.edges:
            for n in e.link_faces:
                if n.index not in seen: seen.add(n.index); st.append(n)
    xs = [v.co for x in fs for v in x.verts]
    mn = [min(c[i] for c in xs) for i in range(3)]; mx = [max(c[i] for c in xs) for i in range(3)]
    # display: 256-face island, x 0.69..1.41, y +-2.16, z -1.03..3.03
    if len(fs) == 256 and abs(mn[0]-0.69) < .05 and abs(mx[1]-2.16) < .05: best = fs
assert best, "display island not found"
for f in bm.faces: f.select = False
for f in best: f.select = True
bm.to_mesh(o.data); bm.free()
bpy.ops.object.select_all(action="DESELECT")
bpy.context.view_layer.objects.active = o; o.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.separate(type="SELECTED")
bpy.ops.object.mode_set(mode="OBJECT")
new = [x for x in bpy.data.objects if x.name.startswith("InnerCase.")][0]
new.name = "Display"; new.data.name = "Display"
print("RES", [(x.name, len(x.data.polygons)) for x in bpy.data.objects if x.name in ("InnerCase", "Display")])
bpy.ops.wm.save_mainfile()
