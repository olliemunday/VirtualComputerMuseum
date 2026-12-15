"""ENIAC build library: units, per-material mesh builder, booleans, UVs.

Geometry is authored in inches, local cell space: x across the cell (cell width
24 in, centred), y front/back (front panel face y=0, fronts face +Y, housing
back y=-24), z up from the floor. Meshes are scaled to metres on emit.
"""
import bpy, bmesh, math
from mathutils import Matrix, Vector

IN = 0.0254
CRACKLE_TILE = 0.30          # metres per repeat of the crackle texture set
ATLAS_PX = 2048
BLACK_UV = (2040.0 / ATLAS_PX, 1.0 - 2040.0 / ATLAS_PX)   # pure-black pixel of the atlas
UVN = "UVMap"


def new_bm():
    bm = bmesh.new()
    bm.loops.layers.uv.new(UVN)
    return bm


def _faces_of(verts):
    fs = set()
    for v in verts:
        fs.update(v.link_faces)
    return fs


def merge(dst, src):
    """Append bmesh src into dst (via a temp mesh, keeps the UV layer)."""
    me = bpy.data.meshes.new("_merge")
    src.to_mesh(me)
    dst.from_mesh(me)
    bpy.data.meshes.remove(me)


def tile_uv(tile):
    """atlas pixel rect (x0, y0, x1, y1), y down -> (u0, v0, u1, v1), v up."""
    x0, y0, x1, y1 = tile
    return (x0 / ATLAS_PX, 1.0 - y1 / ATLAS_PX, x1 / ATLAS_PX, 1.0 - y0 / ATLAS_PX)


def uv_front(bm, faces, tile, ny=1.0):
    """Planar-map the faces of a label part whose normal points along +Y*ny onto
    an atlas tile; every other face gets the black pixel. u runs to the viewer's
    right (local -X for a +Y facing part), v up (z)."""
    uvl = bm.loops.layers.uv[UVN]
    fr = [f for f in faces if f.normal.y * ny > 0.9]
    vs = {v for f in fr for v in f.verts}
    if vs:
        xs = [v.co.x for v in vs]
        zs = [v.co.z for v in vs]
        xmin, xmax, zmin, zmax = min(xs), max(xs), min(zs), max(zs)
    u0, v0, u1, v1 = tile_uv(tile)
    for f in faces:
        for l in f.loops:
            if f in fr:
                t = (xmax - l.vert.co.x) / max(xmax - xmin, 1e-9)
                if ny < 0:
                    t = 1.0 - t
                s = (l.vert.co.z - zmin) / max(zmax - zmin, 1e-9)
                l[uvl].uv = (u0 + t * (u1 - u0), v0 + s * (v1 - v0))
            else:
                l[uvl].uv = BLACK_UV


class MB:
    """Per-material bmesh builder. mirror=True flips x so front layouts are
    authored as seen by a viewer standing in front (author +x = viewer's right;
    the viewer looks along -Y, so the viewer's right is local -X)."""

    def __init__(self, mirror=False):
        self.bms = {}
        self.sx = -1.0 if mirror else 1.0

    def bm(self, mat):
        if mat not in self.bms:
            self.bms[mat] = new_bm()
        return self.bms[mat]

    # ------------------------------------------------------------ primitives
    def box(self, mat, x0, x1, y0, y1, z0, z1, bevel=0.0, tile=None, smooth=False):
        x0, x1 = sorted((x0 * self.sx, x1 * self.sx))
        m = Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)) @ \
            Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1))
        if bevel <= 0:
            bm = self.bm(mat)
            vs = bmesh.ops.create_cube(bm, size=1.0, matrix=m)["verts"]
            if tile:
                uv_front(bm, _faces_of(vs), tile)
            return
        t = new_bm()
        bmesh.ops.create_cube(t, size=1.0, matrix=m)
        bev = min(bevel, (x1 - x0) * 0.45, (y1 - y0) * 0.45, (z1 - z0) * 0.45)
        bmesh.ops.bevel(t, geom=list(t.edges), offset=bev, segments=1,
                        affect='EDGES', profile=0.5, clamp_overlap=True)
        if tile:
            uv_front(t, list(t.faces), tile)
        merge(self.bm(mat), t)
        t.free()

    def obox(self, mat, center, size, axis, angle):
        """Box rotated by angle about axis ('X','Y','Z') through its centre (author coords)."""
        if self.sx < 0 and axis in ('Y', 'Z'):
            angle = -angle
        c = Vector((center[0] * self.sx, center[1], center[2]))
        m = Matrix.Translation(c) @ Matrix.Rotation(angle, 4, axis) @ Matrix.Diagonal((*size, 1))
        bmesh.ops.create_cube(self.bm(mat), size=1.0, matrix=m)

    def cyl_y(self, mat, x, z, y0, y1, r, seg=12, r_front=None, tile=None, smooth=True):
        """Cylinder (or cone) along Y. r = back radius, r_front = front radius."""
        x *= self.sx
        rf = r if r_front is None else r_front
        m = Matrix.Translation((x, (y0 + y1) / 2, z)) @ Matrix.Rotation(-math.pi / 2, 4, 'X')
        bm = self.bm(mat)
        vs = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=rf,
                                   depth=abs(y1 - y0), matrix=m)["verts"]
        fs = _faces_of(vs)
        for f in fs:
            f.smooth = smooth and abs(f.normal.y) < 0.9
        if tile:
            uv_front(bm, fs, tile)

    def cyl_z(self, mat, x, y, z0, z1, r, seg=10):
        x *= self.sx
        m = Matrix.Translation((x, y, (z0 + z1) / 2))
        bm = self.bm(mat)
        vs = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r,
                                   depth=abs(z1 - z0), matrix=m)["verts"]
        for f in _faces_of(vs):
            f.smooth = abs(f.normal.z) < 0.9

    def ring_y(self, mat, x, z, y0, y1, r_in, r_out, seg=12):
        """Closed annular tube along Y (jack rims, bezels)."""
        x *= self.sx
        bm = self.bm(mat)
        loops = []
        for (y, r) in ((y1, r_out), (y1, r_in), (y0, r_in), (y0, r_out)):
            loops.append([bm.verts.new((x + r * math.cos(2 * math.pi * i / seg), y,
                                        z + r * math.sin(2 * math.pi * i / seg)))
                          for i in range(seg)])
        faces = []
        for a in range(4):
            la, lb = loops[a], loops[(a + 1) % 4]
            for i in range(seg):
                j = (i + 1) % seg
                faces.append(bm.faces.new((la[i], la[j], lb[j], lb[i])))
        bmesh.ops.recalc_face_normals(bm, faces=faces)
        for f in faces:
            f.smooth = abs(f.normal.y) < 0.9

    def emit(self, name, coll, mats, origin=(0, 0, 0)):
        """Scale to metres, box-project UVs (except label faces), create one object
        per material. Returns the created objects."""
        obs = []
        for mat, bm in self.bms.items():
            if not bm.faces:
                bm.free()
                continue
            bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(origin) * -1)
            bmesh.ops.scale(bm, verts=bm.verts, vec=(IN, IN, IN))
            if mat != "labels":
                box_project(bm)
            me = bpy.data.meshes.new("%s_%s" % (name, mat.capitalize()))
            bm.to_mesh(me)
            bm.free()
            me.materials.append(mats[mat])
            ob = bpy.data.objects.new(me.name, me)
            coll.objects.link(ob)
            obs.append(ob)
        self.bms = {}
        return obs


def box_project(bm, tile=CRACKLE_TILE):
    uvl = bm.loops.layers.uv[UVN]
    for f in bm.faces:
        n = f.normal
        a = max(range(3), key=lambda i: abs(n[i]))
        i, j = ((1, 2), (0, 2), (0, 1))[a]
        for l in f.loops:
            co = l.vert.co
            l[uvl].uv = (co[i] / tile, co[j] / tile)


# ------------------------------------------------------------------ booleans
def boolean(solid, cutter, op='DIFFERENCE'):
    """Return a new bmesh = solid (op) cutter. Inputs are left untouched."""
    me_s = bpy.data.meshes.new("_bool_s")
    solid.to_mesh(me_s)
    me_c = bpy.data.meshes.new("_bool_c")
    cutter.to_mesh(me_c)
    so = bpy.data.objects.new("_bool_s", me_s)
    co = bpy.data.objects.new("_bool_c", me_c)
    sc = bpy.context.scene.collection
    sc.objects.link(so)
    sc.objects.link(co)
    md = so.modifiers.new("b", 'BOOLEAN')
    md.operation = op
    md.object = co
    try:
        md.solver = 'MANIFOLD'
    except TypeError:
        md.solver = 'EXACT'
    dg = bpy.context.evaluated_depsgraph_get()
    ev = so.evaluated_get(dg)
    em = ev.to_mesh()
    out = bmesh.new()
    out.from_mesh(em)
    if not out.faces and solid.faces:      # manifold solver refused: fall back to exact
        out.free()
        md.solver = 'EXACT'
        md.use_hole_tolerant = True
        ev.to_mesh_clear()
        dg = bpy.context.evaluated_depsgraph_get()
        ev = so.evaluated_get(dg)
        out = bmesh.new()
        out.from_mesh(ev.to_mesh())
    ev.to_mesh_clear()
    if UVN not in out.loops.layers.uv:
        out.loops.layers.uv.new(UVN)
    bpy.data.objects.remove(so)
    bpy.data.objects.remove(co)
    bpy.data.meshes.remove(me_s)
    bpy.data.meshes.remove(me_c)
    return out


class Cutters:
    """Collects cutter primitives (inches, local, already mirrored by the MB)."""

    def __init__(self, mb):
        self.bm = new_bm()
        self.sx = mb.sx
        self.n = 0

    def box(self, x0, x1, y0, y1, z0, z1):
        x0, x1 = sorted((x0 * self.sx, x1 * self.sx))
        m = Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)) @ \
            Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1))
        bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        self.n += 1

    def cyl_y(self, x, z, y0, y1, r, seg=10):
        m = Matrix.Translation((x * self.sx, (y0 + y1) / 2, z)) @ Matrix.Rotation(-math.pi / 2, 4, 'X')
        bmesh.ops.create_cone(self.bm, cap_ends=True, segments=seg, radius1=r, radius2=r,
                              depth=abs(y1 - y0), matrix=m)
        self.n += 1

    def cyl_z(self, x, y, z0, z1, r, seg=12):
        m = Matrix.Translation((x * self.sx, y, (z0 + z1) / 2))
        bmesh.ops.create_cone(self.bm, cap_ends=True, segments=seg, radius1=r, radius2=r,
                              depth=abs(z1 - z0), matrix=m)
        self.n += 1


def solid_box(x0, x1, y0, y1, z0, z1, bevel=0.0, sx=1.0):
    x0, x1 = sorted((x0 * sx, x1 * sx))
    t = new_bm()
    m = Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)) @ \
        Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1))
    bmesh.ops.create_cube(t, size=1.0, matrix=m)
    if bevel > 0:
        bev = min(bevel, (x1 - x0) * 0.45, (y1 - y0) * 0.45, (z1 - z0) * 0.45)
        bmesh.ops.bevel(t, geom=list(t.edges), offset=bev, segments=1,
                        affect='EDGES', profile=0.5, clamp_overlap=True)
    return t


def cut_into(mb, mat, solid, cutters):
    """Boolean-subtract cutters from solid and append the result to mb[mat]."""
    if cutters.n:
        res = boolean(solid, cutters.bm)
        merge(mb.bm(mat), res)
        res.free()
    else:
        merge(mb.bm(mat), solid)
    solid.free()
    cutters.bm.free()
