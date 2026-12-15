"""ENIAC checks: coplanar-face scan, GLB export, GLB parse (sizes, triangles, bbox)."""
import bpy, bmesh, json, math, os, struct
from mathutils import Matrix, Vector, Quaternion


# ------------------------------------------------------------------ coplanar scan
def _collect(bm, coll, mat):
    """Append all mesh objects of a collection (recursing into children) into bm."""
    for ob in coll.objects:
        if ob.type == 'MESH':
            me = ob.data.copy()
            me.transform(mat @ ob.matrix_world)
            bm.from_mesh(me)
            bpy.data.meshes.remove(me)
    for ch in coll.children:
        _collect(bm, ch, mat)


def _sat2d(a, b, eps):
    """True if 2D triangles a, b (lists of (u, v)) overlap by more than eps."""
    for tri in (a, b):
        for k in range(3):
            p, q = tri[k], tri[(k + 1) % 3]
            ax, ay = q[1] - p[1], p[0] - q[0]
            L = math.hypot(ax, ay)
            if L < 1e-12:
                continue
            ax, ay = ax / L, ay / L
            pa = [x * ax + y * ay for x, y in a]
            pb = [x * ax + y * ay for x, y in b]
            if min(max(pa), max(pb)) - max(min(pa), min(pb)) <= eps:
                return False
    return True


def coplanar_scan(groups, tol=0.0005, eps=2e-5, max_angle_deg=0.5):
    """groups: {name: [(collection, Matrix), ...]}. For each group, merge the meshes
    and count triangle pairs that are parallel (within max_angle_deg), lie in the same
    plane (every vertex of each within tol metres of the other's plane), overlap in
    that plane by more than eps and share no vertex.
    'same' = same facing (z-fight risk), 'opp' = opposite facing (hidden contact).
    Frame independent: the group is centred on its bbox, normals are bucketed with
    neighbour lookup and the plane test is per vertex, not by comparing plane offsets."""
    cos_max = math.cos(math.radians(max_angle_deg))
    DB = 0.005                                   # coarse plane-offset bucket (m)
    out = {}
    for name, parts in groups.items():
        bm = bmesh.new()
        for coll, mat in parts:
            _collect(bm, coll, mat)
        ctr = Vector((0, 0, 0))
        if bm.verts:
            lo = Vector([min(v.co[i] for v in bm.verts) for i in range(3)])
            hi = Vector([max(v.co[i] for v in bm.verts) for i in range(3)])
            ctr = (lo + hi) / 2
            bmesh.ops.translate(bm, vec=-ctr, verts=bm.verts)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        bm.normal_update()
        buckets = {}
        info = []
        for f in bm.faces:
            if f.calc_area() < 1e-9:
                continue
            n = f.normal.copy()
            sgn = 1
            for c in n:
                if abs(c) > 1e-6:
                    sgn = 1 if c > 0 else -1
                    break
            n *= sgn
            d = n.dot(f.verts[0].co)
            nk = (round(n.x * 100), round(n.y * 100), round(n.z * 100))
            a = max(range(3), key=lambda i: abs(n[i]))
            i2, j2 = ((1, 2), (0, 2), (0, 1))[a]
            tri = [(v.co[i2], v.co[j2]) for v in f.verts]
            idx = len(info)
            info.append((sgn, d, tri, {v.index for v in f.verts}, f.calc_center_median(), n,
                         [v.co.copy() for v in f.verts], (i2, j2)))
            buckets.setdefault((nk, math.floor(d / DB)), []).append(idx)
        same = opp = 0
        ex = []
        exo = []
        seen = set()
        offs = [(dx, dy, dz, de) for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1) for de in (-1, 0, 1)]
        for key, lst in buckets.items():
            nk, db = key
            cand = list(lst)
            for dx, dy, dz, de in offs:
                k2 = ((nk[0] + dx, nk[1] + dy, nk[2] + dz), db + de)
                if k2 > key and k2 in buckets:
                    cand += buckets[k2]
            nl = len(lst)
            for ii in range(nl):
                A = info[lst[ii]]
                bxA = (min(p[0] for p in A[2]), max(p[0] for p in A[2]), min(p[1] for p in A[2]), max(p[1] for p in A[2]))
                for jj in range(ii + 1, len(cand)):
                    B = info[cand[jj]]
                    if (A[3] & B[3]) or abs(A[5].dot(B[5])) < cos_max:
                        continue
                    if max(abs(A[5].dot(p) - A[1]) for p in B[6]) > tol or \
                            max(abs(B[5].dot(p) - B[1]) for p in A[6]) > tol:
                        continue
                    # project B onto A's axis plane (45 deg faces can pick a different dominant axis)
                    tb = B[2] if B[7] == A[7] else [(p[A[7][0]], p[A[7][1]]) for p in B[6]]
                    if (max(p[0] for p in tb) < bxA[0] + eps or min(p[0] for p in tb) > bxA[1] - eps or
                            max(p[1] for p in tb) < bxA[2] + eps or min(p[1] for p in tb) > bxA[3] - eps):
                        continue
                    if not _sat2d(A[2], tb, eps):
                        continue
                    if A[0] == B[0]:
                        same += 1
                        key = tuple(round(c / 0.0254) for c in A[4])
                        if len(ex) < 40 and key not in seen:
                            seen.add(key)
                            ex.append([[round(c / 0.0254, 2) for c in A[4]], [round(c / 0.0254, 2) for c in B[4]]])
                    else:
                        opp += 1
                        key = ("o",) + tuple(round(c / 0.0254) for c in A[4])
                        if len(exo) < 30 and key not in seen:
                            seen.add(key)
                            exo.append([[round(c / 0.0254, 2) for c in A[4]], [round(c / 0.0254, 2) for c in B[4]]])
        out[name] = {"tris": len(info), "same": same, "opp": opp, "same_examples_in": ex,
                     "opp_examples_in": exo,
                     "centre_in": [round(c / 0.0254, 2) for c in ctr]}
        bm.free()
    return out


# ------------------------------------------------------------------ export
def export_glb(path, root_coll_name, draco=True, image_format='JPEG'):
    vl = bpy.context.view_layer
    lc = vl.layer_collection.children[root_coll_name]
    vl.active_layer_collection = lc
    kw = dict(filepath=path, export_format='GLB', use_active_collection=True,
              use_active_collection_with_nested=True, use_selection=False, use_visible=False,
              export_apply=True, export_yup=True, export_texcoords=True, export_normals=True,
              export_tangents=False, export_materials='EXPORT', export_image_format=image_format, export_jpeg_quality=92,
              export_cameras=False, export_lights=False, export_extras=True,
              export_animations=False, export_draco_mesh_compression_enable=draco,
              export_draco_mesh_compression_level=6, export_draco_position_quantization=14,
              export_draco_normal_quantization=10, export_draco_texcoord_quantization=12)
    # silence the Draco encoder's C-level stdout (it floods the MCP result channel)
    devnull = os.open(os.devnull, os.O_WRONLY)
    saved = os.dup(1)
    os.dup2(devnull, 1)
    try:
        bpy.ops.export_scene.gltf(**kw)
    finally:
        os.dup2(saved, 1)
        os.close(devnull)
        os.close(saved)
    return path


# ------------------------------------------------------------------ GLB parse
def _trs(n):
    if "matrix" in n:
        m = n["matrix"]
        return Matrix([m[0:4], m[4:8], m[8:12], m[12:16]]).transposed()
    t = Vector(n.get("translation", (0, 0, 0)))
    r = n.get("rotation", (0, 0, 0, 1))
    s = n.get("scale", (1, 1, 1))
    return Matrix.Translation(t) @ Quaternion((r[3], r[0], r[1], r[2])).to_matrix().to_4x4() @ \
        Matrix.Diagonal((*s, 1))


def glb_stats(path):
    data = open(path, "rb").read()
    magic, ver, length = struct.unpack_from("<III", data, 0)
    jl, jt = struct.unpack_from("<II", data, 12)
    js = json.loads(data[20:20 + jl])
    acc = js.get("accessors", [])
    mesh_tris = []
    mesh_box = []
    for m in js.get("meshes", []):
        t = 0
        lo, hi = [1e9] * 3, [-1e9] * 3
        for p in m["primitives"]:
            if "indices" in p:
                t += acc[p["indices"]]["count"] // 3
            else:
                t += acc[p["attributes"]["POSITION"]]["count"] // 3
            a = acc[p["attributes"]["POSITION"]]
            lo = [min(lo[i], a["min"][i]) for i in range(3)]
            hi = [max(hi[i], a["max"][i]) for i in range(3)]
        mesh_tris.append(t)
        mesh_box.append((lo, hi))
    nodes = js.get("nodes", [])
    inst_tris = 0
    blo, bhi = [1e9] * 3, [-1e9] * 3
    used_mesh_nodes = 0

    def walk(i, M):
        nonlocal inst_tris, used_mesh_nodes, blo, bhi
        n = nodes[i]
        W = M @ _trs(n)
        if "mesh" in n:
            used_mesh_nodes += 1
            inst_tris += mesh_tris[n["mesh"]]
            lo, hi = mesh_box[n["mesh"]]
            for c in [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]:
                w = W @ Vector(c)
                blo = [min(blo[k], w[k]) for k in range(3)]
                bhi = [max(bhi[k], w[k]) for k in range(3)]
        for c in n.get("children", []):
            walk(c, W)

    for sc in js.get("scenes", []):
        for r in sc["nodes"]:
            walk(r, Matrix.Identity(4))
    size = [bhi[k] - blo[k] for k in range(3)]       # glTF is Y up: x, y(height), z
    return {
        "bytes": len(data), "MB": round(len(data) / 1e6, 2),
        "meshes": len(mesh_tris), "nodes": len(nodes), "mesh_nodes": used_mesh_nodes,
        "materials": len(js.get("materials", [])), "images": len(js.get("images", [])),
        "textures": len(js.get("textures", [])),
        "unique_tris": sum(mesh_tris), "instanced_tris": inst_tris,
        "bbox_in": {"x": round(size[0] / 0.0254, 2), "height": round(size[1] / 0.0254, 2),
                    "z": round(size[2] / 0.0254, 2)},
        "extensions": js.get("extensionsUsed", []),
        "image_bytes": sum(js["bufferViews"][im["bufferView"]]["byteLength"]
                           for im in js.get("images", []) if "bufferView" in im),
    }
