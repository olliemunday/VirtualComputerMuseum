"""Fit the Glass to the screen opening and build a CRT TV face (Display) inside the hood.
Reads atari-pong.blend (never overwritten), saves atari-pong-crt.blend.
Run: /Applications/Blender.app/Contents/MacOS/Blender -b atari-pong.blend -P scripts/fix_crt.py

Frame: the yellow front panel is a tilted plane (top leans forward). U = viewer right (-Y),
V = up along the panel, N_IN = into the cabinet. "depth" = distance behind the panel's front face.
Reference look: display_reference.png (black surround, stepped TV bezel, bulging rounded CRT).
"""
import bpy, bmesh, math, os
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "atari-pong.blend")
OUT = os.path.join(ROOT, "atari-pong-crt.blend")
assert os.path.abspath(bpy.data.filepath) == SRC, f"open atari-pong.blend first, got {bpy.data.filepath}"
assert OUT != SRC

# ---- tunable layout (scene units, ~1 unit = 10 cm) ----
GLASS_DEPTH = 0.085     # just behind the inner edge of the opening's lip (lip ends ~0.058)
GLASS_TUCK = 0.004      # glass edge pushed into the hood walls (no gap)
PLATE_DEPTH = 1.20      # black surround plate, set deep in the hood (display_reference_2.png); was 0.20
BACK_CLEAR = 0.05       # min gap between the TV and the hood back wall / floor behind it
PLATE_THICK = 0.04
PLATE_TUCK = 0.012
TV_W, TV_H, TV_R = 3.40, 2.66, 0.15   # hole in the plate = TV bezel outer edge
TV_BOTTOM_GAP = 0.22    # plate hole bottom above the hood floor (photo: ~5% of height)
SCR_INSET = 0.24        # screen half-size = TV half-size - this
SCR_N = 4.0             # superellipse exponent of the CRT outline
SCR_R = 8.0             # face radius of the CRT glass (bulge)
SCR_Z0 = 0.19           # screen centre depth behind plate front
GRID_U, GRID_V = 48, 36

# (shrink, depth behind plate front, material) for the stepped TV bezel, outer -> inner
STEPS = [
    (0.00, 0.000, "Display_Frame"),  # hole edge on the plate front
    (0.00, 0.050, "Display_Frame"),  # hole wall (plate thickness)
    (0.09, 0.075, "Display_Frame"),  # outer bezel band
    (0.10, 0.130, "Display_Frame"),  # step wall
    (0.16, 0.150, "Display_Frame"),  # inner bezel band
    (0.20, 0.240, "Display_Mask"),   # sloped mask wall down to the tube
]

# ---- reference frame from InnerCase ----
inner = bpy.data.objects["InnerCase"]
M = inner.matrix_world
bm = bmesh.new(); bm.from_mesh(inner.data); bm.faces.ensure_lookup_table()
seen = set(); hood = None
for f in bm.faces:
    if f.index in seen: continue
    st = [f]; seen.add(f.index); fs = []
    while st:
        c = st.pop(); fs.append(c)
        for e in c.edges:
            for n in e.link_faces:
                if n.index not in seen: seen.add(n.index); st.append(n)
    ws = [M @ v.co for x in fs for v in x.verts]
    mn = [min(c[i] for c in ws) for i in range(3)]; mx = [max(c[i] for c in ws) for i in range(3)]
    # hood island: front panel + screen tunnel, x 0.36..4.12, z -3.28..4.64
    if abs(mn[0] - 0.36) < .05 and abs(mx[0] - 4.12) < .05 and abs(mx[2] - 4.64) < .05: hood = fs
assert hood, "hood island not found"
R3 = M.to_3x3()
def wn(f): return (R3 @ f.normal).normalized()
panel = max((f for f in hood if wn(f).dot(Vector((-0.978, 0, -0.21))) > 0.99), key=lambda f: f.calc_area())
N_OUT = wn(panel); N_IN = -N_OUT
P_FRONT = M @ panel.verts[0].co
U = Vector((0, -1, 0))
V = N_OUT.cross(U).normalized()
assert V.z > 0.9 and abs(U.cross(V).dot(N_OUT) - 1) < 1e-6
walls = [f for f in hood if abs(wn(f).dot(N_OUT)) < 0.995]
wv = [M @ v.co for v in bm.verts]
bvh = BVHTree.FromPolygons(wv, [[v.index for v in f.verts] for f in walls])
bm.free()

# plane origin: the point on the front plane with y = cabinet centre, near the opening middle
guess = Vector((2.0, inner.matrix_world.translation.y, 1.8))
P0 = guess - (guess - P_FRONT).dot(N_OUT) * N_OUT
def W(u, v, d): return P0 + u * U + v * V + d * N_IN
def cast(u, v, d, du, dv):
    o = W(u, v, d); dr = (du * U + dv * V).normalized()
    hit, _, _, dist = bvh.ray_cast(o, dr, 20.0)
    assert hit is not None, f"no wall hit from {(u, v, d)} dir {(du, dv)}"
    return dist
def section_vrange(d):
    up = cast(0, 0, d, 0, 1); dn = cast(0, 0, d, 0, -1)
    return -dn, up

# ---- 1. Glass: same 20 verts / UVs, moved onto the hood section at GLASS_DEPTH ----
glass = bpy.data.objects["Glass"]
gmw = glass.matrix_world; gim = gmw.inverted()
v0, v1 = section_vrange(GLASS_DEPTH); vc = (v0 + v1) / 2
old_n = (gmw.to_3x3() @ glass.data.polygons[0].normal).normalized()
for v in glass.data.vertices:
    q = gmw @ v.co - P0
    du, dv = q.dot(U), q.dot(V) - vc
    t = cast(0, vc, GLASS_DEPTH, du, dv) + GLASS_TUCK
    s = t / math.hypot(du, dv)
    v.co = gim @ W(du * s, vc + dv * s, GLASS_DEPTH)
glass.data.update()
assert (gmw.to_3x3() @ glass.data.polygons[0].normal).normalized().dot(old_n) > 0.99

# ---- 2. Display ----
if "Display" in bpy.data.objects:
    bpy.data.objects.remove(bpy.data.objects["Display"], do_unlink=True)
pv0, pv1 = section_vrange(PLATE_DEPTH)
TVC = (0.0, pv0 + TV_BOTTOM_GAP + TV_H / 2)   # TV centre (u, v) on the plate

def rrect_t(hw, hh, r, cx, cy):
    """distance from centre to rounded-rect boundary along direction (cx, cy) (unit)."""
    def sd(x, y):
        qx, qy = abs(x) - (hw - r), abs(y) - (hh - r)
        return math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - r
    lo, hi = 0.0, hw + hh
    for _ in range(60):
        m = (lo + hi) / 2
        if sd(m * cx, m * cy) < 0: lo = m
        else: hi = m
    return lo

SA, SB = TV_W / 2 - SCR_INSET, TV_H / 2 - SCR_INSET
def se_t(cx, cy, a=1.0, b=1.0, n=SCR_N):
    return (abs(cx / a) ** n + abs(cy / b) ** n) ** (-1 / n)
def scr_depth(x, y): return SCR_Z0 + (x * x + y * y) / (2 * SCR_R)

# screen grid (squircle mapping: square grid -> superellipse disc)
grid = {}
for i in range(GRID_U + 1):
    for j in range(GRID_V + 1):
        s, t = -1 + 2 * i / GRID_U, -1 + 2 * j / GRID_V
        rho = max(abs(s), abs(t)); L = math.hypot(s, t)
        if L == 0: x = y = 0.0
        else:
            dx, dy = s / L, t / L
            k = rho * se_t(dx, dy)
            x, y = SA * dx * k, SB * dy * k
        grid[i, j] = (x, y)
ring = ([(i, 0) for i in range(GRID_U)] + [(GRID_U, j) for j in range(GRID_V)]
        + [(i, GRID_V) for i in range(GRID_U, 0, -1)] + [(0, j) for j in range(GRID_V, 0, -1)])
dirs = []
for key in ring:
    x, y = grid[key]; L = math.hypot(x, y); dirs.append((x / L, y / L))
NR = len(ring)

me = bpy.data.meshes.new("Display")
dobj = bpy.data.objects.new("Display", me)
bpy.context.scene.collection.objects.link(dobj)
ORIGIN = W(TVC[0], TVC[1], PLATE_DEPTH)
dobj.location = ORIGIN
mats = {}
def mat(name, base, rough, coat=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*base, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = 0.0
    b.inputs["IOR"].default_value = 1.52
    b.inputs["Coat Weight"].default_value = coat
    m.diffuse_color = (*base, 1)
    if name not in [x.name for x in me.materials]: me.materials.append(m)
    mats[name] = [x.name for x in me.materials].index(name)
mat("Display_Bezel", (0.012, 0.012, 0.013), 0.32)
mat("Display_Frame", (0.045, 0.047, 0.05), 0.5)
mat("Display_Mask", (0.008, 0.008, 0.008), 0.8)
mat("Display_Screen", (0.032, 0.038, 0.037), 0.05, coat=0.3)

b = bmesh.new()
def P(u, v, d):  # local (u, v around TV centre, depth behind plate front) -> object-local co
    return W(TVC[0] + u, TVC[1] + v, PLATE_DEPTH + d) - ORIGIN
def loop(pts): return [b.verts.new(p) for p in pts]
def bridge(a, c, mname):
    out = []
    for k in range(len(a)):
        k2 = (k + 1) % len(a)
        f = b.faces.new((a[k], a[k2], c[k2], c[k])); f.material_index = mats[mname]; out.append(f)
    return out

# plate: outer edge on the hood walls (cast from TV centre along the same directions)
outer_t = [cast(TVC[0], TVC[1], PLATE_DEPTH, dx, dy) + PLATE_TUCK for dx, dy in dirs]
hole_t = [rrect_t(TV_W / 2, TV_H / 2, TV_R, dx, dy) for dx, dy in dirs]
outer_back = loop([P(dx * t, dy * t, PLATE_THICK) for (dx, dy), t in zip(dirs, outer_t)])
plate_loops = [outer_back]
for f in (0.0, 0.35, 0.7):
    plate_loops.append(loop([P(dx * (t + (h - t) * f), dy * (t + (h - t) * f), 0.0)
                             for (dx, dy), t, h in zip(dirs, outer_t, hole_t)]))
step_loops = []
for shrink, d, _ in STEPS:
    if d == 0.0 and shrink == 0.0: step_loops.append(None); continue
    step_loops.append(loop([P(dx * rrect_t(TV_W / 2 - shrink, TV_H / 2 - shrink, max(TV_R - shrink * .3, .05), dx, dy),
                              dy * rrect_t(TV_W / 2 - shrink, TV_H / 2 - shrink, max(TV_R - shrink * .3, .05), dx, dy), d)
                            for dx, dy in dirs]))
hole_front = loop([P(dx * h, dy * h, 0.0) for (dx, dy), h in zip(dirs, hole_t)])
plate_loops.append(hole_front)
step_loops[0] = hole_front
bridge(plate_loops[0], plate_loops[1], "Display_Bezel")          # rim tucked in the walls
for a, c in zip(plate_loops[1:-1], plate_loops[2:]): bridge(a, c, "Display_Bezel")
for k in range(1, len(STEPS)): bridge(step_loops[k - 1], step_loops[k], STEPS[k][2])

# screen
gv = {}
for key, (x, y) in grid.items():
    gv[key] = b.verts.new(P(x, y, scr_depth(x, y)))
uvl = b.loops.layers.uv.new("UVMap")
scr_faces = []
for i in range(GRID_U):
    for j in range(GRID_V):
        f = b.faces.new((gv[i, j], gv[i + 1, j], gv[i + 1, j + 1], gv[i, j + 1]))
        f.material_index = mats["Display_Screen"]; scr_faces.append(f)
bridge(step_loops[-1], [gv[k] for k in ring], "Display_Mask")      # tube edge skirt
# UVs: screen 0..1 over its extents, u -> viewer right (-Y), v -> up the panel
for f in scr_faces:
    for l in f.loops:
        q = l.vert.co + ORIGIN - W(TVC[0], TVC[1], 0)
        l[uvl].uv = ((q.dot(U) / SA + 1) / 2, (q.dot(V) / SB + 1) / 2)
b.normal_update()
b.to_mesh(me); b.free()
me.shade_smooth()
me.set_sharp_from_angle(angle=math.radians(35))

# ---- checks ----
mw = dobj.matrix_world.to_3x3()
scr = [p for p in me.polygons if me.materials[p.material_index].name == "Display_Screen"]
assert all((mw @ p.normal).dot(N_OUT) > 0.9 for p in scr), "screen faces must face the viewer"
front = [p for p in me.polygons if me.materials[p.material_index].name == "Display_Bezel" and (mw @ p.normal).dot(N_OUT) > 0.5]
assert len(front) == 3 * NR, f"plate front faces {len(front)}"
uvd = me.uv_layers["UVMap"].data
best = max(((uvd[li].uv[0], (dobj.matrix_world @ me.vertices[me.loops[li].vertex_index].co).y)
            for p in scr for li in p.loop_indices))
miny = min((dobj.matrix_world @ me.vertices[me.loops[li].vertex_index].co).y for p in scr for li in p.loop_indices)
assert abs(best[1] - miny) < 1e-3, "screen u must increase toward -Y (viewer right)"
# hole really open: ray along N_IN through TV centre must hit the screen, not the plate
dbvh = BVHTree.FromObject(dobj, bpy.context.evaluated_depsgraph_get())
o = dobj.matrix_world.inverted() @ (W(TVC[0], TVC[1], -1.0))
hit, nrm, idx, dist = dbvh.ray_cast(o, (dobj.matrix_world.inverted().to_3x3() @ N_IN).normalized(), 10)
assert hit is not None and me.materials[me.polygons[idx].material_index].name == "Display_Screen"

# TV must not poke through the hood back wall / floor: ray along N_IN from just behind the
# panel through each TV vertex must hit InnerCase beyond that vertex
ibvh = BVHTree.FromObject(inner, bpy.context.evaluated_depsgraph_get())
iinv = inner.matrix_world.inverted(); idir = (iinv.to_3x3() @ N_IN).normalized()
worst = 9.0
for v in me.vertices:
    wco = dobj.matrix_world @ v.co
    q = wco - P0; u_, v_, d_ = q.dot(U), q.dot(V), q.dot(N_IN)
    if abs(u_ - TVC[0]) > TV_W / 2 - 0.02 or abs(v_ - TVC[1]) > TV_H / 2 - 0.02: continue   # plate verts
    hit, _, _, dist = ibvh.ray_cast(iinv @ W(u_, v_, 0.1), idir, 20)
    assert hit is not None, f"no back wall behind TV vertex {(u_, v_, d_)}"
    worst = min(worst, (0.1 + dist) - d_)
assert worst > BACK_CLEAR, f"TV pokes through / too close to the back wall: clearance {worst:.3f}"
print("TV back-wall clearance", round(worst, 3))

gws = [gmw @ v.co for v in glass.data.vertices]
print("GLASS", [round(min(c[i] for c in gws), 3) for i in range(3)], [round(max(c[i] for c in gws), 3) for i in range(3)])
dws = [dobj.matrix_world @ v.co for v in me.vertices]
print("DISPLAY", len(me.polygons), [round(min(c[i] for c in dws), 3) for i in range(3)], [round(max(c[i] for c in dws), 3) for i in range(3)])
print("FRAME P0", tuple(round(c, 3) for c in P0), "N_OUT", tuple(round(c, 3) for c in N_OUT), "glass v", round(v0, 3), round(v1, 3), "plate v", round(pv0, 3), round(pv1, 3))
print("SCREEN centre depth", round(PLATE_DEPTH + SCR_Z0, 3), "world", tuple(round(c, 3) for c in W(TVC[0], TVC[1], PLATE_DEPTH + SCR_Z0)))

bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("SAVED", OUT)
