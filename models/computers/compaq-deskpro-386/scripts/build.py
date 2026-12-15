"""Compaq Deskpro 386 (1986) system unit - procedural build.

Run inside Blender:  exec(open(__file__).read())
All dimensions in millimetres, taken from the Compaq spec sheet
(19.8 x 6.4 x 16.5 in  ->  503 x 163 x 419 mm) and measured off the
reference photos.  Local coords: x = from left edge (seen from the front),
d = depth from the bezel front, z = up from the desk.
"""
import bpy, bmesh, math, os
from mathutils import Vector

ROOT = '/Volumes/Extreme Pro/Projects/Virtual iMac/models/computers/compaq-deskpro-386'
TEX = ROOT + '/textures'
W, D, H = 503.0, 419.0, 163.0
MM = 0.001
PFX = 'DP386_'


def P(x, d, z):
    return ((x - W / 2) * MM, (d - D / 2) * MM, z * MM)


# --------------------------------------------------------------------------
# scene reset
# --------------------------------------------------------------------------
def reset():
    for sc in list(bpy.data.scenes):
        if sc.name.startswith(PFX):
            bpy.data.scenes.remove(sc)
    scene = bpy.context.scene
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in list(bpy.data.collections):
        bpy.data.collections.remove(coll)
    for blk in (bpy.data.meshes, bpy.data.materials, bpy.data.curves, bpy.data.cameras,
                bpy.data.lights, bpy.data.images, bpy.data.node_groups):
        for b in list(blk):
            if b.users == 0:
                blk.remove(b)
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.length_unit = 'MILLIMETERS'
    return scene


# --------------------------------------------------------------------------
# materials (procedural source materials - baked to atlases by bake.py)
# --------------------------------------------------------------------------
def srgb(r, g, b):
    def f(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (f(r), f(g), f(b), 1.0)


def pbr_mat(name, color, rough=0.5, grain=1200.0, bump=0.3, metallic=0.0, dirt=0.5,
            var=0.06, tint=None, tint_amt=0.0, dust=0.0, spangle=False, grain_detail=2.0):
    m = bpy.data.materials.get(PFX + name)
    if m:
        bpy.data.materials.remove(m)
    m = bpy.data.materials.new(PFX + name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N = nt.nodes.new
    L = nt.links.new
    out = N('ShaderNodeOutputMaterial')
    bsdf = N('ShaderNodeBsdfPrincipled')
    bsdf.name = 'BSDF'
    L(bsdf.outputs[0], out.inputs[0])
    bsdf.inputs['Metallic'].default_value = metallic
    tc = N('ShaderNodeTexCoord')

    def noise(scale, detail=3.0, rough_=0.55):
        n = N('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough_
        L(tc.outputs['Object'], n.inputs['Vector'])
        return n

    def mix(a, b, fac, blend='MIX'):
        mx = N('ShaderNodeMix')
        mx.data_type = 'RGBA'
        mx.blend_type = blend
        for sock, val in ((mx.inputs[0], fac), (mx.inputs[6], a), (mx.inputs[7], b)):
            if hasattr(val, 'links'):
                L(val, sock)
            else:
                sock.default_value = val
        return mx.outputs[2]

    def maprange(src, a, b, c, d):
        mr = N('ShaderNodeMapRange')
        mr.inputs[1].default_value = a
        mr.inputs[2].default_value = b
        mr.inputs[3].default_value = c
        mr.inputs[4].default_value = d
        L(src, mr.inputs[0])
        return mr.outputs[0]

    def math_(op, a, b):
        mt = N('ShaderNodeMath')
        mt.operation = op
        mt.use_clamp = True
        for sock, val in ((mt.inputs[0], a), (mt.inputs[1], b)):
            if hasattr(val, 'links'):
                L(val, sock)
            else:
                sock.default_value = val
        return mt.outputs[0]

    col = color
    # large scale tone variation (non repeating)
    big = noise(7.0, 4.0)
    v = maprange(big.outputs['Fac'], 0.3, 0.7, 1.0 - var, 1.0 + var * 0.5)
    rgbv = N('ShaderNodeCombineColor')
    for i in range(3):
        L(v, rgbv.inputs[i])
    col = mix(col, rgbv.outputs[0], 1.0, 'MULTIPLY')
    if tint is not None:
        tn = noise(3.5, 3.0)
        tf = maprange(tn.outputs['Fac'], 0.35, 0.75, 0.0, tint_amt)
        col = mix(col, tint, tf)
    if spangle:
        vo = N('ShaderNodeTexVoronoi')
        vo.inputs['Scale'].default_value = 230.0
        L(tc.outputs['Object'], vo.inputs['Vector'])
        bw = N('ShaderNodeRGBToBW')
        L(vo.outputs['Color'], bw.inputs[0])
        sp = maprange(bw.outputs[0], 0.0, 1.0, 0.9, 1.05)
        rgbs = N('ShaderNodeCombineColor')
        for i in range(3):
            L(sp, rgbs.inputs[i])
        col = mix(col, rgbs.outputs[0], 1.0, 'MULTIPLY')
    # fine speckle
    fine = noise(grain, grain_detail, 0.6)
    fv = maprange(fine.outputs['Fac'], 0.25, 0.75, 0.965, 1.03)
    rgbf = N('ShaderNodeCombineColor')
    for i in range(3):
        L(fv, rgbf.inputs[i])
    col = mix(col, rgbf.outputs[0], 1.0, 'MULTIPLY')
    # grime in crevices
    rough_sock = None
    dirtf = None
    if dirt > 0:
        ao = N('ShaderNodeAmbientOcclusion')
        ao.samples = 12
        ao.inputs['Distance'].default_value = 0.014
        gn = noise(60.0, 4.0)
        aom = maprange(ao.outputs['AO'], 0.45, 0.95, 1.0, 0.0)
        gm = maprange(gn.outputs['Fac'], 0.3, 0.7, 0.45, 1.0)
        dirtf = math_('MULTIPLY', aom, gm)
        dirtf = math_('MULTIPLY', dirtf, dirt)
        gr = (color[0] * 0.28, color[1] * 0.24, color[2] * 0.18, 1.0)
        col = mix(col, gr, dirtf)
    dustf = None
    if dust > 0:
        geo = N('ShaderNodeNewGeometry')
        sep = N('ShaderNodeSeparateXYZ')
        L(geo.outputs['True Normal'], sep.inputs[0])
        up = maprange(sep.outputs['Z'], 0.6, 1.0, 0.0, 1.0)
        dn = noise(22.0, 5.0, 0.65)
        dm = maprange(dn.outputs['Fac'], 0.35, 0.75, 0.15, 1.0)
        dustf = math_('MULTIPLY', up, dm)
        dustf = math_('MULTIPLY', dustf, dust)
        col = mix(col, (0.55, 0.52, 0.47, 1.0), dustf)
    if hasattr(col, 'links'):
        L(col, bsdf.inputs['Base Color'])
    else:
        bsdf.inputs['Base Color'].default_value = col
    # roughness
    rn = noise(45.0, 4.0)
    r = maprange(rn.outputs['Fac'], 0.25, 0.75, rough - 0.07, rough + 0.07)
    if spangle:
        r2 = maprange(bw.outputs[0], 0.0, 1.0, -0.05, 0.06)
        r = math_('ADD', r, r2)
    if dirtf is not None:
        r = math_('ADD', r, math_('MULTIPLY', dirtf, 0.3))
    if dustf is not None:
        r = math_('ADD', r, math_('MULTIPLY', dustf, 0.35))
    L(r, bsdf.inputs['Roughness'])
    # bump
    if bump > 0:
        bp = N('ShaderNodeBump')
        bp.inputs['Strength'].default_value = bump
        bp.inputs['Distance'].default_value = 0.0003
        L(fine.outputs['Fac'], bp.inputs['Height'])
        L(bp.outputs[0], bsdf.inputs['Normal'])
    return m


def make_materials():
    M = {}
    yellow = srgb(214, 190, 128)
    M['bezel'] = pbr_mat('Plastic_Beige', srgb(216, 207, 178), rough=0.5, grain=850, bump=0.6,
                         dirt=0.8, var=0.05, tint=yellow, tint_amt=0.3, dust=0.12)
    M['cover'] = pbr_mat('Paint_Cover', srgb(205, 201, 186), rough=0.55, grain=1300, bump=0.4,
                         dirt=0.7, var=0.05, tint=srgb(190, 182, 160), tint_amt=0.3, dust=0.25,
                         grain_detail=3.0)
    M['dark'] = pbr_mat('Plastic_Dark', srgb(47, 42, 36), rough=0.48, grain=900, bump=0.6,
                        dirt=0.7, var=0.07, dust=0.2)
    M['drive'] = pbr_mat('Plastic_Drive', srgb(30, 30, 28), rough=0.4, grain=1300, bump=0.35,
                         dirt=0.4, var=0.06, dust=0.2)
    M['black'] = pbr_mat('Interior_Black', srgb(8, 8, 8), rough=0.85, bump=0, dirt=0, var=0.0)
    M['gloss'] = pbr_mat('Plastic_Black_Gloss', srgb(18, 18, 18), rough=0.3, grain=900, bump=0.05,
                         dirt=0.3, var=0.03)
    M['zinc'] = pbr_mat('Steel_Zinc', srgb(176, 182, 190), rough=0.42, grain=2200, bump=0.08,
                        metallic=1.0, dirt=0.6, var=0.12, tint=srgb(150, 150, 140), tint_amt=0.5,
                        spangle=True)
    M['steel'] = pbr_mat('Steel_Bright', srgb(200, 202, 205), rough=0.3, grain=2500, bump=0.04,
                         metallic=1.0, dirt=0.5, var=0.08)
    M['chrome'] = pbr_mat('Lock_Chrome', srgb(205, 200, 190), rough=0.22, bump=0, metallic=1.0,
                          dirt=0.5, var=0.04)
    M['brass'] = pbr_mat('Brass', srgb(196, 160, 88), rough=0.35, bump=0, metallic=1.0, dirt=0.3)
    M['rubber'] = pbr_mat('Rubber', srgb(22, 22, 22), rough=0.8, grain=1800, bump=0.25, dirt=0.2)
    M['led'] = pbr_mat('LED_Lens', srgb(60, 10, 8), rough=0.18, bump=0, dirt=0.2, var=0.0)
    M['label'] = pbr_mat('Badge_Aluminium', srgb(196, 196, 192), rough=0.35, bump=0,
                         metallic=1.0, dirt=0.2)
    # decals: image based
    m = bpy.data.materials.get(PFX + 'Decals')
    if m:
        bpy.data.materials.remove(m)
    m = bpy.data.materials.new(PFX + 'Decals')
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    bsdf.inputs['Roughness'].default_value = 0.42
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.name = 'DECALS'
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    M['decal'] = m
    return M


# --------------------------------------------------------------------------
# mesh builder
# --------------------------------------------------------------------------
class MB:
    def __init__(s, name):
        s.name = name
        s.v = []
        s.f = []
        s.fm = []
        s.mats = []
        s.uv = {}
        s.fp = []
        s.parts = []
        s.cur = 0

    def part(s, name):
        """Following faces belong to the object PFX + name."""
        if name not in s.parts:
            s.parts.append(name)
        s.cur = s.parts.index(name)

    def mi(s, mat):
        if mat not in s.mats:
            s.mats.append(mat)
        return s.mats.index(mat)

    def vert(s, x, d, z):
        s.v.append(P(x, d, z))
        return len(s.v) - 1

    def face(s, idx, mat):
        s.f.append(tuple(idx))
        s.fm.append(s.mi(mat))
        if not s.parts:
            s.part(s.name)
        s.fp.append(s.cur)
        return len(s.f) - 1

    def box(s, x0, x1, d0, d1, z0, z1, mat):
        i = [s.vert(x, d, z) for z in (z0, z1) for d in (d0, d1) for x in (x0, x1)]
        for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
            s.face([i[k] for k in q], mat)

    def plate(s, x0, x1, z0, z1, d0, d1, holes, mat, wall_mat=None):
        """Rectangular plate in the x-z plane with rectangular through holes."""
        wall_mat = wall_mat or mat
        rd = lambda a: round(a, 4)
        xs = sorted(set([rd(x0), rd(x1)] + [rd(c) for h in holes for c in h[:2] if x0 < c < x1]))
        zs = sorted(set([rd(z0), rd(z1)] + [rd(c) for h in holes for c in h[2:] if z0 < c < z1]))
        nx, nz = len(xs) - 1, len(zs) - 1

        def solid(i, j):
            if i < 0 or j < 0 or i >= nx or j >= nz:
                return False
            cx = (xs[i] + xs[i + 1]) / 2
            cz = (zs[j] + zs[j + 1]) / 2
            return not any(h[0] < cx < h[1] and h[2] < cz < h[3] for h in holes)
        cache = {}

        def V(i, j, k):
            key = (i, j, k)
            if key not in cache:
                cache[key] = s.vert(xs[i], (d0, d1)[k], zs[j])
            return cache[key]
        for i in range(nx):
            for j in range(nz):
                if not solid(i, j):
                    continue
                s.face([V(i, j, 0), V(i + 1, j, 0), V(i + 1, j + 1, 0), V(i, j + 1, 0)], mat)
                s.face([V(i, j, 1), V(i, j + 1, 1), V(i + 1, j + 1, 1), V(i + 1, j, 1)], mat)
                if not solid(i - 1, j):
                    s.face([V(i, j, 0), V(i, j + 1, 0), V(i, j + 1, 1), V(i, j, 1)], wall_mat)
                if not solid(i + 1, j):
                    s.face([V(i + 1, j, 0), V(i + 1, j, 1), V(i + 1, j + 1, 1), V(i + 1, j + 1, 0)], wall_mat)
                if not solid(i, j - 1):
                    s.face([V(i, j, 0), V(i, j, 1), V(i + 1, j, 1), V(i + 1, j, 0)], wall_mat)
                if not solid(i, j + 1):
                    s.face([V(i, j + 1, 0), V(i + 1, j + 1, 0), V(i + 1, j + 1, 1), V(i, j + 1, 1)], wall_mat)

    def loft(s, loops, mat, n=6):
        """Closed loft through rounded rectangles (x0,x1,z0,z1,d,r)."""
        rings = []
        for (x0, x1, z0, z1, d, r) in loops:
            r = max(r, 0.05)
            ring = []
            for cx, cz, a0 in ((x1 - r, z1 - r, 0), (x0 + r, z1 - r, 90), (x0 + r, z0 + r, 180), (x1 - r, z0 + r, 270)):
                for i in range(n + 1):
                    a = math.radians(a0 + 90.0 * i / n)
                    ring.append(s.vert(cx + r * math.cos(a), d, cz + r * math.sin(a)))
            rings.append(ring)
        m = len(rings[0])
        for k in range(len(rings)):
            a, b = rings[k], rings[(k + 1) % len(rings)]
            for i in range(m):
                j = (i + 1) % m
                s.face([a[i], a[j], b[j], b[i]], mat)

    def cyl(s, cx, cz, r, d0, d1, mat, seg=24, cap_mat=None):
        r0 = [s.vert(cx + r * math.cos(2 * math.pi * i / seg), d0, cz + r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
        r1 = [s.vert(cx + r * math.cos(2 * math.pi * i / seg), d1, cz + r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
        for i in range(seg):
            j = (i + 1) % seg
            s.face([r0[i], r0[j], r1[j], r1[i]], mat)
        s.face(r0, cap_mat or mat)
        s.face(r1[::-1], cap_mat or mat)

    def tube(s, cx, cz, ro, ri, d0, d1, mat, seg=24):
        rr = []
        for r, d in ((ro, d0), (ro, d1), (ri, d1), (ri, d0)):
            rr.append([s.vert(cx + r * math.cos(2 * math.pi * i / seg), d, cz + r * math.sin(2 * math.pi * i / seg)) for i in range(seg)])
        for k in range(4):
            a, b = rr[k], rr[(k + 1) % 4]
            for i in range(seg):
                j = (i + 1) % seg
                s.face([a[i], a[j], b[j], b[i]], mat)

    def cylz(s, cx, cd, r, z0, z1, mat, seg=24):
        r0 = [s.vert(cx + r * math.cos(2 * math.pi * i / seg), cd + r * math.sin(2 * math.pi * i / seg), z0) for i in range(seg)]
        r1 = [s.vert(cx + r * math.cos(2 * math.pi * i / seg), cd + r * math.sin(2 * math.pi * i / seg), z1) for i in range(seg)]
        for i in range(seg):
            j = (i + 1) % seg
            s.face([r0[i], r0[j], r1[j], r1[i]], mat)
        s.face(r0, mat)
        s.face(r1[::-1], mat)

    def extrude_xz(s, pts, d0, d1, mat):
        a = [s.vert(x, d0, z) for x, z in pts]
        b = [s.vert(x, d1, z) for x, z in pts]
        n = len(pts)
        for i in range(n):
            j = (i + 1) % n
            s.face([a[i], a[j], b[j], b[i]], mat)
        s.face(a, mat)
        s.face(b[::-1], mat)

    def extrude_dz(s, pts, x0, x1, mat):
        """Profile given as (d, z) points, extruded along x."""
        a = [s.vert(x0, d, z) for d, z in pts]
        b = [s.vert(x1, d, z) for d, z in pts]
        n = len(pts)
        for i in range(n):
            j = (i + 1) % n
            s.face([a[i], a[j], b[j], b[i]], mat)
        s.face(a, mat)
        s.face(b[::-1], mat)

    # decal quads (explicit winding + uv)
    def decal_front(s, x0, x1, z0, z1, d, uvr, mat):
        i = [s.vert(x0, d, z0), s.vert(x1, d, z0), s.vert(x1, d, z1), s.vert(x0, d, z1)]
        f = s.face(i, mat)
        u0, v0, u1, v1 = uvr
        s.uv[f] = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]

    def decal_rear_sloped(s, u0_, u1_, z0, z1, d0, d1, uvr, mat):
        """Rear decal on a face tilted about x: depth d0 at z0, d1 at z1."""
        i = [s.vert(W - u0_, d0, z0), s.vert(W - u1_, d0, z0), s.vert(W - u1_, d1, z1), s.vert(W - u0_, d1, z1)]
        f = s.face(i, mat)
        u0, v0, u1, v1 = uvr
        s.uv[f] = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]

    def decal_rear(s, u0_, u1_, z0, z1, d, uvr, mat):
        i = [s.vert(W - u0_, d, z0), s.vert(W - u1_, d, z0), s.vert(W - u1_, d, z1), s.vert(W - u0_, d, z1)]
        f = s.face(i, mat)
        u0, v0, u1, v1 = uvr
        s.uv[f] = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]

    def finalize(s, coll, root, atlas, bevel=0.0, dissolve=False, recalc=True, smooth=35.0):
        """Build the whole set as one mesh (so bevel/dissolve behave exactly as before),
        then split it into one object per part, origin at the part's bounding-box centre."""
        me = bpy.data.meshes.new(s.name)
        me.from_pydata(s.v, [], s.f)
        for m in s.mats:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', s.fm)
        pa = me.attributes.new('part', 'INT', 'FACE')
        pa.data.foreach_set('value', s.fp)
        if s.uv:
            uvl = me.uv_layers.new(name='UVMap')
            for fi, uvs in s.uv.items():
                p = me.polygons[fi]
                for k, li in enumerate(p.loop_indices):
                    uvl.data[li].uv = uvs[k]
        me.update()
        bm = bmesh.new()
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
        if recalc:
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if dissolve:
            bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(0.5), verts=bm.verts, edges=bm.edges,
                                     delimit={'MATERIAL'})
        if bevel > 0:
            bm.edges.ensure_lookup_table()
            edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(30)]
            # material=-1: bevel faces inherit the adjacent face's material (default 0
            # would paint them all with the mesh's first material).
            bmesh.ops.bevel(bm, geom=edges, offset=bevel * MM, offset_type='OFFSET', segments=2,
                            profile=0.5, affect='EDGES', clamp_overlap=True, material=-1)
        out = []
        for pid, pname in enumerate(s.parts):
            b2 = bm.copy()
            lay = b2.faces.layers.int.get('part')
            bmesh.ops.delete(b2, geom=[f for f in b2.faces if f[lay] != pid], context='FACES')
            bmesh.ops.delete(b2, geom=[v for v in b2.verts if not v.link_faces], context='VERTS')
            if not b2.faces:
                b2.free()
                continue
            xs = [v.co.x for v in b2.verts]
            ys = [v.co.y for v in b2.verts]
            zs = [v.co.z for v in b2.verts]
            c = Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2))
            for v in b2.verts:
                v.co -= c
            used = sorted({f.material_index for f in b2.faces})
            remap = {o: n for n, o in enumerate(used)}
            for f in b2.faces:
                f.material_index = remap[f.material_index]
            name = PFX + pname
            me = bpy.data.meshes.new(name)
            b2.to_mesh(me)
            b2.free()
            if 'part' in me.attributes:
                me.attributes.remove(me.attributes['part'])
            for o in used:
                me.materials.append(s.mats[o])
            ob = bpy.data.objects.new(name, me)
            coll.objects.link(ob)
            ob.parent = root
            ob.location = c
            ob['atlas'] = atlas
            if smooth:
                for p in me.polygons:
                    p.use_smooth = True
                me.set_sharp_from_angle(angle=math.radians(smooth))
                if bevel > 0:
                    mod = ob.modifiers.new('WN', 'WEIGHTED_NORMAL')
                    mod.keep_sharp = True
                    mod.weight = 60
                    with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob]):
                        bpy.ops.object.modifier_apply(modifier=mod.name)
            out.append(ob)
        bm.free()
        return out


# --------------------------------------------------------------------------
# decal atlas (rendered with EEVEE from text objects)
# --------------------------------------------------------------------------
AW, AH = 2048, 1024
DEC = {  # pixel rects x0,y0,x1,y1
    'badge': (0, 512, 1184, 1024),
    'type': (1200, 704, 1792, 1024),
    'nstick': (1800, 688, 2040, 1024),
    'slots': (0, 400, 1998, 490),
    'psu': (0, 10, 196, 381),
    'rocker': (220, 10, 380, 250),
}


def uvr(key):
    x0, y0, x1, y1 = DEC[key]
    return (x0 / AW, y0 / AH, x1 / AW, y1 / AH)


def build_decal_atlas():
    sc = bpy.data.scenes.new(PFX + 'DecalAtlas')
    coll = sc.collection
    FD = '/System/Library/Fonts/Supplemental/'
    fonts = {}

    def font(n):
        if n not in fonts:
            p = FD + n
            fonts[n] = bpy.data.fonts.load(p) if os.path.exists(p) else None
        return fonts[n]
    emats = {}

    def emat(c):
        c = tuple(round(v, 4) for v in c)
        if c not in emats:
            m = bpy.data.materials.new(PFX + 'atlas_%d' % len(emats))
            m.use_nodes = True
            nt = m.node_tree
            nt.nodes.clear()
            o = nt.nodes.new('ShaderNodeOutputMaterial')
            e = nt.nodes.new('ShaderNodeEmission')
            e.inputs[0].default_value = (c[0], c[1], c[2], 1)
            nt.links.new(e.outputs[0], o.inputs[0])
            emats[c] = m
        return emats[c]
    S = 1.0 / 1024
    zc = [0.0]

    def nz():
        zc[0] += 0.001
        return zc[0]

    def rect(x0, y0, x1, y1, c):
        me = bpy.data.meshes.new('r')
        z = nz()
        me.from_pydata([(x0 * S, y0 * S, z), (x1 * S, y0 * S, z), (x1 * S, y1 * S, z), (x0 * S, y1 * S, z)], [], [(0, 1, 2, 3)])
        me.materials.append(emat(c))
        coll.objects.link(bpy.data.objects.new('r', me))

    def disc(cx, cy, r, c):
        me = bpy.data.meshes.new('c')
        z = nz()
        n = 48
        me.from_pydata([((cx + r * math.cos(2 * math.pi * i / n)) * S, (cy + r * math.sin(2 * math.pi * i / n)) * S, z) for i in range(n)], [], [tuple(range(n))])
        me.materials.append(emat(c))
        coll.objects.link(bpy.data.objects.new('c', me))

    def text(body, x, y, size, c, fnt='Arial Bold.ttf', align='LEFT', shear=0.0, sx=1.0, spacing=1.0):
        cu = bpy.data.curves.new('t', 'FONT')
        cu.body = body
        f = font(fnt)
        if f:
            cu.font = f
        cu.size = size * S
        cu.align_x = align
        cu.shear = shear
        cu.space_character = spacing
        cu.materials.append(emat(c))
        ob = bpy.data.objects.new('t', cu)
        ob.location = (x * S, y * S, nz())
        ob.scale = (sx, 1, 1)
        coll.objects.link(ob)
    K = srgb(18, 18, 18)
    Wt = srgb(238, 236, 228)
    # ---- badge 1184x512 (37 x 16 mm)
    bx, by = DEC['badge'][0], DEC['badge'][1]
    rect(bx, by, bx + 1184, by + 512, srgb(203, 203, 198))
    rect(bx + 14, by + 14, bx + 1170, by + 498, srgb(226, 226, 221))
    text('COMPAQ', bx + 1120, by + 318, 196, K, 'Arial Black.ttf', 'RIGHT', 0.42, 1.18, 0.98)
    rect(bx + 70, by + 262, bx + 1120, by + 278, srgb(30, 30, 30))
    # striped DESKPRO block
    for i in range(11):
        y0 = by + 70 + i * 15
        rect(bx + 70, y0, bx + 720, y0 + 8, srgb(120, 120, 118))
    text('DESKPRO', bx + 88, by + 92, 138, srgb(232, 232, 228), 'Arial Bold Italic.ttf', 'LEFT', 0.2, 1.12)
    text('386', bx + 1120, by + 76, 190, K, 'Arial Black.ttf', 'RIGHT', 0.42, 1.1)
    # ---- drive type label 592x320 (37 x 20 mm)
    tx, ty = DEC['type'][0], DEC['type'][1]
    rect(tx, ty, tx + 592, ty + 320, srgb(170, 170, 165))
    rect(tx + 5, ty + 5, tx + 587, ty + 315, Wt)
    text('Type', tx + 36, ty + 212, 92, K, 'Arial Bold.ttf')
    text('17', tx + 400, ty + 216, 84, srgb(40, 40, 60), 'Arial.ttf', 'CENTER')
    rect(tx + 270, ty + 198, tx + 540, ty + 204, K)
    for i, ln in enumerate(('Please record this informa-', 'tion for future reference in', 'your Operations Guide.')):
        text(ln, tx + 36, ty + 140 - i * 44, 36, srgb(60, 60, 60), 'Arial.ttf')
    # ---- "N" monitor power sticker 240x336 (20 x 28 mm)
    nx, ny = DEC['nstick'][0], DEC['nstick'][1]
    rect(nx, ny, nx + 240, ny + 336, srgb(180, 180, 176))
    rect(nx + 4, ny + 4, nx + 236, ny + 332, Wt)
    disc(nx + 120, ny + 220, 86, K)
    disc(nx + 120, ny + 220, 72, Wt)
    text('N', nx + 120, ny + 178, 118, K, 'Arial Bold.ttf', 'CENTER')
    text('COMPAQ MONITOR', nx + 120, ny + 84, 22, K, 'Arial Bold.ttf', 'CENTER')
    text('12 VDC, 25 W', nx + 120, ny + 52, 22, K, 'Arial.ttf', 'CENTER')
    text('108090-001', nx + 120, ny + 20, 18, srgb(70, 70, 70), 'Arial.ttf', 'CENTER')
    # ---- slot label strip 1998x90 (222 x 10 mm, 9 px/mm)
    sx0, sy0 = DEC['slots'][0], DEC['slots'][1]
    rect(sx0, sy0, sx0 + 1998, sy0 + 90, srgb(196, 197, 196))
    text('COMPAQ MONITOR', sx0 + 14, sy0 + 50, 27, K, 'Arial Bold.ttf')
    text('POWER INTERFACE', sx0 + 14, sy0 + 16, 27, K, 'Arial Bold.ttf')
    for i in range(8):
        cx = sx0 + (268.6 + i * 20.32 + 9.15 - 218) * 9
        text('SLOT', cx, sy0 + 50, 27, K, 'Arial Bold.ttf', 'CENTER')
        text(str(8 - i), cx, sy0 + 16, 27, K, 'Arial Bold.ttf', 'CENTER')
    # ---- PSU rating label 196x371 (37 x 70 mm)
    px, py = DEC['psu'][0], DEC['psu'][1]
    rect(px, py, px + 196, py + 371, srgb(184, 184, 180))
    rect(px + 3, py + 3, px + 193, py + 368, Wt)
    text('S/N', px + 12, py + 344, 15, K, 'Arial Bold.ttf')
    import random
    rnd = random.Random(386)
    x = px + 46
    while x < px + 180:
        w = rnd.choice((2, 2, 3, 5))
        rect(x, py + 330, x + w, py + 360, K)
        x += w + rnd.choice((2, 3, 4))
    lines = ['Compaq Computer', 'Corporation', 'Model: DESKPRO 386', '120 V~  60 Hz  5 A', '', 'This product is covered', 'by one or more U.S.', 'patents.']
    for i, ln in enumerate(lines):
        text(ln, px + 12, py + 302 - i * 21, 15 if i > 4 else 16, K, 'Arial Bold.ttf' if i < 2 else 'Arial.ttf')
    rect(px + 12, py + 118, px + 184, py + 120, K)
    disc(px + 58, py + 62, 40, K)
    disc(px + 58, py + 62, 34, Wt)
    text('UL', px + 58, py + 48, 38, K, 'Arial Black.ttf', 'CENTER')
    disc(px + 142, py + 62, 40, K)
    disc(px + 142, py + 62, 34, Wt)
    text('FCC', px + 142, py + 52, 26, K, 'Arial Bold.ttf', 'CENTER')
    # ---- rocker 160x240
    rx, ry = DEC['rocker'][0], DEC['rocker'][1]
    rect(rx, ry, rx + 160, ry + 240, srgb(16, 16, 16))
    rect(rx + 72, ry + 148, rx + 88, ry + 216, Wt)
    disc(rx + 80, ry + 62, 36, Wt)
    disc(rx + 80, ry + 62, 24, srgb(16, 16, 16))
    # camera + render
    cam = bpy.data.cameras.new('AtlasCam')
    cam.type = 'ORTHO'
    cam.ortho_scale = 2.0
    co = bpy.data.objects.new('AtlasCam', cam)
    co.location = (1.0, 0.5, 5.0)
    coll.objects.link(co)
    sc.camera = co
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_x = AW
    sc.render.resolution_y = AH
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.look = 'None'
    sc.display_settings.display_device = 'sRGB'
    sc.world = bpy.data.worlds.new(PFX + 'AtlasWorld')
    sc.world.use_nodes = True
    sc.world.node_tree.nodes['Background'].inputs[0].default_value = (0, 0, 0, 1)
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    path = TEX + '/deskpro386_decals.png'
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True, scene=sc.name)
    old = bpy.data.images.get('deskpro386_decals.png')
    if old:
        bpy.data.images.remove(old)
    return bpy.data.images.load(path)


# --------------------------------------------------------------------------
# model
# --------------------------------------------------------------------------
def build_model(M, coll):
    objs = []
    root = bpy.data.objects.new(PFX + 'DeskPro386', None)
    root.empty_display_type = 'PLAIN_AXES'
    root.empty_display_size = 0.05
    coll.objects.link(root)
    dec = MB('Decals')

    # ============ BEZEL (injection moulded front frame) ============
    b = MB('Bezel')
    b.part('Bezel')
    # R: small roundover on the front edge; RC: tight outline corner, concentric with the cover
    ZB, ZT, BD, R, RC = 11.0, 163.0, 42.0, 3.5, 5.0      # bezel runs nearly to the desk
    loops = [(0, W, ZB, ZT, BD, RC), (0, W, ZB, ZT, R, RC)]
    for th in (15, 30, 45, 60, 75, 90):
        i = R * (1 - math.cos(math.radians(th)))
        loops.append((i, W - i, ZB + i, ZT - i, R * (1 - math.sin(math.radians(th))), RC - i))
    loops += [
        (12.2, W - 12.2, 40.2, 149.8, 0.0, 3.0),     # flat front face up to the opening
        (12.9, W - 12.9, 40.9, 149.1, 0.2, 2.8),
        (13.5, W - 13.5, 41.5, 148.5, 0.9, 2.6),     # rounded opening edge
        (21.3, W - 21.3, 44.0, 144.0, 15.0, 2.0),    # sloped inner walls / bottom sill
        (22.2, W - 22.2, 49.6, 143.4, 16.4, 1.6),    # riser at the back of the sill
        (23.0, W - 23.0, 50.0, 143.0, 18.0, 1.5),
        (23.0, W - 23.0, 50.0, 143.0, BD, 1.5),
    ]
    b.loft(loops, M['bezel'], n=6)
    # skirt under the bezel
    b.part('Bezel_Skirt')
    b.box(14.0, W - 14.0, 16.0, 43.0, 5.0, 14.0, M['bezel'])     # thin base set back under the bezel
    objs += b.finalize(coll, root, 'Front', bevel=0.45)

    # ============ FRONT PANELS ============
    f = MB('FrontPanels')
    DK, DR, BK = M['dark'], M['drive'], M['black']
    # 5.25" diskette slot: a disk is 133.35 mm square, ~1.6 mm thick -> 140 x 3.6 mm opening
    # 5.25" drive sits in the lower half of the centre bay; a 3.5" drive takes the upper half
    FX0, FX1, FZ0 = 170.7, 316.3, 54.9
    FSZ, FSH = FZ0 + 24.3, 3.6
    fslot = (FX0 + 2.8, FX1 - 2.8, FSZ, FSZ + FSH)
    # 3.5" 1.44 MB drive: 101.6 x 25.4 mm bezel centred in the upper half bay on an adapter plate
    TCX, TCZ = (FX0 + FX1) / 2, (96.7 + 138.1) / 2
    TX0, TX1, TZ0, TZ1 = TCX - 50.8, TCX + 50.8, TCZ - 12.7, TCZ + 12.7
    TSZ, TSH = TCZ + 2.0, 3.0                                  # 3.5" disk slot (~92 x 3 mm)
    tslot = (TCX - 46.0, TCX + 46.0, TSZ, TSZ + TSH)
    f.part('Front_Backing')
    f.plate(23.2, 479.8, 50.2, 142.8, 23.0, 25.0, [fslot, tslot], BK)   # dark backing behind everything
    # --- left panel with louvres + keyboard socket
    vents = []
    for i in range(7):
        z = 60.0 + i * 4.4
        vents.append((60.0 if i < 2 else 30.0, 158.0, z, z + 2.6))
    vents.append((39.0, 49.0, 53.5, 63.5))                     # keyboard DIN socket
    f.part('Panel_Left')
    f.plate(23.4, 164.6, 50.3, 142.7, 18.0, 22.0, vents, DK)
    # keyboard socket (5 pin DIN)
    f.part('Keyboard_Socket')
    f.tube(44.0, 58.5, 7.4, 5.2, 17.4, 21.0, M['zinc'], seg=28)
    f.cyl(44.0, 58.5, 5.2, 22.0, 23.0, M['gloss'], seg=28)
    for a in (-90, -45, 0, 45, 90):
        f.cyl(44.0 + 3.4 * math.sin(math.radians(a)), 58.5 + 3.4 * math.cos(math.radians(a)) * 1.0 - 0.6, 0.55, 21.8, 22.1, BK, seg=8)
    # lock
    LX, LZ = 143.0, 123.0
    f.part('Lock_Bezel')
    f.tube(LX, LZ, 10.6, 5.2, 15.6, 18.2, M['gloss'], seg=32)
    f.part('Lock_Cylinder')
    f.cyl(LX, LZ, 5.2, 15.2, 18.2, M['chrome'], seg=32)
    f.box(LX - 0.6, LX + 0.6, 15.1, 15.5, LZ - 3.4, LZ + 3.4, BK)
    # badge plate
    f.part('Badge_Plate')
    f.box(28.0, 65.0, 17.2, 18.1, 114.0, 130.0, M['label'])
    dec.part('Label_Badge')
    dec.decal_front(28.15, 64.85, 114.15, 129.85, 17.12, uvr('badge'), M['decal'])
    # --- drive bay surrounds
    f.part('Bay_Surround_Center')
    f.plate(165.4, 321.6, 50.3, 142.7, 16.5, 22.5, [(170.5, 316.5, 54.7, 138.3)], DK)
    f.part('Bay_Surround_Right')
    f.plate(322.4, 479.6, 50.3, 142.7, 16.5, 22.5, [(328.0, 474.0, 54.7, 138.3)], DK)

    def vent_row(x0, z0, n=20, rows=2):
        hs = []
        for r_ in range(rows):
            for k in range(n):
                hs.append((x0 + k * 5.6, x0 + k * 5.6 + 4.0, z0 + r_ * 4.0, z0 + r_ * 4.0 + 2.2))
        return hs
    # --- centre bay, bottom: 5.25" 1.2 MB diskette drive
    X0, X1, Z0, Z1 = FX0, FX1, FZ0, 96.3
    SZ = FSZ                                                   # slot height
    slot = fslot
    recess = (X0 + 34.0, X0 + 92.0, Z0 + 3.2, Z1)
    f.part('Floppy_Bezel')
    f.plate(X0, X1, Z0, Z1, 19.5, 23.0, [slot, recess], DR)
    f.box(recess[0], recess[1], 21.8, 23.0, recess[2], SZ, DR)       # recessed finger area
    f.box(recess[0], recess[1], 21.8, 23.0, SZ + FSH, Z1, DR)
    # latch lever
    # channel behind the slot, deep enough to take a whole disk (150 mm from the bezel face)
    f.part('Floppy_Slot_Channel')
    sx0, sx1, CD = fslot[0], fslot[1], 170.0
    f.box(sx0 - 1.0, sx1 + 1.0, 25.0, CD, SZ - 1.0, SZ, BK)                 # floor
    f.box(sx0 - 1.0, sx1 + 1.0, 25.0, CD, SZ + FSH, SZ + FSH + 1.0, BK)     # roof
    f.box(sx0 - 1.0, sx0, 25.0, CD, SZ, SZ + FSH, BK)                       # sides
    f.box(sx1, sx1 + 1.0, 25.0, CD, SZ, SZ + FSH, BK)
    f.box(sx0, sx1, CD, CD + 1.0, SZ, SZ + FSH, BK)                         # back stop
    f.part('Floppy_Latch')
    f.cyl(X0 + 34.0, Z1 - 5.0, 5.0, 15.2, 19.6, DR, seg=28)
    f.box(X0 + 34.0, X0 + 68.0, 16.0, 19.6, Z1 - 9.0, Z1 - 1.0, DR)
    # activity led
    f.part('Floppy_LED')
    f.cyl(X0 + 119.0, Z1 - 8.0, 1.7, 19.0, 19.7, M['led'], seg=16)
    # --- centre bay, top: 3.5" 1.44 MB diskette drive on a 5.25" adapter plate
    f.part('Floppy35_Adapter')
    f.plate(X0, X1, 96.7, 138.1, 19.5, 22.0, [(TX0, TX1, TZ0, TZ1)], DK)
    f.part('Floppy35_Bezel')
    f.plate(TX0, TX1, TZ0, TZ1, 20.3, 23.0, [tslot], DR)
    f.part('Floppy35_Slot_Channel')
    sx0, sx1, CD = tslot[0], tslot[1], 125.0
    f.box(sx0 - 1.0, sx1 + 1.0, 25.0, CD, TSZ - 1.0, TSZ, BK)                 # floor
    f.box(sx0 - 1.0, sx1 + 1.0, 25.0, CD, TSZ + TSH, TSZ + TSH + 1.0, BK)     # roof
    f.box(sx0 - 1.0, sx0, 25.0, CD, TSZ, TSZ + TSH, BK)                       # sides
    f.box(sx1, sx1 + 1.0, 25.0, CD, TSZ, TSZ + TSH, BK)
    f.box(sx0, sx1, CD, CD + 1.0, TSZ, TSZ + TSH, BK)                         # back stop
    f.part('Floppy35_Door')                                    # spring flap just behind the slot
    f.box(sx0, sx1, 23.6, 24.2, TSZ, TSZ + TSH, BK)
    f.part('Floppy35_Eject')
    f.box(TX1 - 22.0, TX1 - 8.0, 18.9, 20.4, TZ0 + 4.0, TZ0 + 9.5, DR)
    f.part('Floppy35_LED')
    f.box(TX0 + 10.0, TX0 + 16.0, 19.9, 20.4, TZ0 + 5.5, TZ0 + 8.0, M['led'])
    # --- right bay: full height fixed disk behind two bezels
    X0, X1 = 328.2, 473.8
    f.part('HDD_Bezel_Upper')
    f.plate(X0, X1, 96.7, 138.1, 19.5, 22.0, vent_row(X0 + 17.8, 112.0), DK)
    f.part('HDD_Bezel_Lower')
    f.plate(X0, X1, 54.9, 96.3, 19.5, 22.0, vent_row(X0 + 28.0, 59.0), DK)
    dec.part('Label_DriveType')
    dec.decal_front(332.0, 369.0, 73.0, 93.0, 19.42, uvr('type'), M['decal'])
    objs += f.finalize(coll, root, 'Front', bevel=0.22, dissolve=True)

    # ============ COVER (painted sheet steel hood) ============
    c = MB('Cover')
    xl, xr, zb, zt, ro, t = 1.5, W - 1.5, 11.0, 161.8, 3.5, 1.2   # ro = bezel RC - 1.5 inset
    pts = [(xl, zb)]
    for i in range(5):
        a = math.radians(180 - 90 * i / 4)
        pts.append((xl + ro + ro * math.cos(a), zt - ro + ro * math.sin(a)))
    for i in range(5):
        a = math.radians(90 - 90 * i / 4)
        pts.append((xr - ro + ro * math.cos(a), zt - ro + ro * math.sin(a)))
    pts.append((xr, zb))
    ri = ro - t
    pts.append((xr - t, zb))
    for i in range(5):
        a = math.radians(90 * i / 4)
        pts.append((xr - ro + ri * math.cos(a), zt - ro + ri * math.sin(a)))
    for i in range(5):
        a = math.radians(90 + 90 * i / 4)
        pts.append((xl + ro + ri * math.cos(a), zt - ro + ri * math.sin(a)))
    pts.append((xl + t, zb))
    c.extrude_xz(pts, BD - 0.2, D, M['cover'])
    objs += c.finalize(coll, root, 'Body', bevel=0.25)

    # ============ CHASSIS, REAR PANEL ============
    h = MB('Chassis')
    ZN, ST = M['zinc'], M['steel']
    U = lambda u0, u1: (W - u1, W - u0)
    h.part('Base_Tray')
    # base tray: sides 0.1 mm inside the cover's inner wall (x = 2.7), back stops at the rear panel's inner face
    h.box(2.8, W - 2.8, 38.0, 414.5, 11.0, 25.0, ZN)    # underside flush with the cover's bottom edge (z = 11)
    # rear wall
    RD0, RD1 = 414.5, 416.0
    psu_hole = U(16, 202) + (46.0, 126.0)
    slot_hole = U(218, 432) + (38.0, 128.0)
    h.part('Rear_Panel')
    h.plate(2.8, W - 2.8, 11.5, 160.5, RD0, RD1, [psu_hole, slot_hole], ZN)
    # power supply face
    ph = []
    for cu in (54, 89, 124):
        for i in range(13):
            ph.append(U(cu, cu + 30) + (56.0 + i * 5.0, 58.8 + i * 5.0))
    ph.append(U(20, 47) + (58.0, 78.0))       # IEC inlet
    ph.append(U(25, 43) + (92.0, 120.0))      # rocker
    h.part('PSU_Panel')
    h.plate(*U(14, 204), 44.0, 128.0, RD1, 417.0, ph, ZN)
    h.part('PSU_Interior')
    h.box(*U(16, 202), 406.0, 407.0, 46.0, 126.0, BK)
    # IEC C14 inlet
    h.part('Power_Inlet')
    x0, x1 = U(20.3, 46.7)
    h.plate(x0, x1, 58.3, 77.7, 409.0, 417.7, [U(23, 44) + (61.0, 75.0)], M['gloss'])
    h.box(x0, x1, 408.0, 409.0, 58.3, 77.7, M['gloss'])
    for uc, zc in ((28.0, 66.0), (33.5, 69.0), (39.0, 66.0)):
        h.box(*U(uc - 0.7, uc + 0.7), 409.0, 415.6, zc - 2.0, zc + 2.0, M['brass'])
    # rocker switch
    h.part('Power_Switch_Border')
    h.plate(*U(24.6, 43.4), 91.6, 120.4, 415.0, 417.9, [U(26.5, 41.5) + (93.5, 118.5)], M['gloss'])
    # rocker in the ON position: 'I' end (top) pressed near flush, 'O' end (bottom) raised
    h.part('Power_Switch_Rocker')
    RZ0, RZ1, RD_LO, RD_HI = 93.7, 118.3, 420.8, 418.2      # face depth at bottom / top
    h.extrude_dz([(412.0, RZ0), (RD_LO, RZ0), (RD_HI, RZ1), (412.0, RZ1)], *U(26.7, 41.3), M['gloss'])
    dec.part('Label_PowerSwitch')
    face_d = lambda z: RD_LO + (RD_HI - RD_LO) * (z - RZ0) / (RZ1 - RZ0) + 0.08
    dec.decal_rear_sloped(27.2, 40.8, 95.0, 117.0, face_d(95.0), face_d(117.0), uvr('rocker'), M['decal'])
    dec.part('Label_PSU_Rating')
    dec.decal_rear(160, 197, 52, 122, 417.08, uvr('psu'), M['decal'])
    # expansion slot window
    h.part('Slot_Window_Backing')
    h.box(*U(216, 434), 403.0, 404.0, 36.0, 130.0, BK)
    h.part('Monitor_Power_Plate')
    h.box(*U(220, 264), 409.5, 410.3, 39.0, 127.5, ZN)                # monitor power interface plate
    h.part('Monitor_Power_Socket')
    h.tube(W - 242.0, 64.0, 8.2, 5.6, 410.3, 413.6, ST, seg=28)
    h.cyl(W - 242.0, 64.0, 5.6, 410.3, 411.0, M['gloss'], seg=28)
    dec.part('Label_MonitorPower')
    dec.decal_rear(232, 252, 88, 116, 410.38, uvr('nstick'), M['decal'])
    for i in range(8):
        u0 = 268.6 + i * 20.32
        h.part('Slot_Cover_%d' % (8 - i))
        h.box(*U(u0, u0 + 18.3), 409.5, 410.3, 39.0, 127.5, ST)

    def dsub(uc, z0, z1, name):
        h.part(name)
        h.box(*U(uc - 6.2, uc + 6.2), 410.3, 411.1, z0, z1, ST)                    # flange
        h.box(*U(uc - 4.2, uc + 4.2), 411.1, 416.3, z0 + 5.4, z1 - 5.4, ST)        # shell
        h.box(*U(uc - 3.3, uc + 3.3), 416.3, 416.4, z0 + 6.3, z1 - 6.3, M['gloss'])
        for zz in (z0 + 2.6, z1 - 2.6):
            h.cyl(W - uc, zz, 2.5, 411.1, 415.4, ST, seg=6)
    u7 = 268.6 + 1 * 20.32 + 9.15
    dsub(u7, 95.5, 126.3, 'Port_Serial')          # serial (9 pin)
    dsub(u7, 40.5, 93.5, 'Port_Parallel')           # parallel (25 pin)
    u5 = 268.6 + 3 * 20.32 + 9.15
    dsub(u5, 86.0, 116.8, 'Port_Video')          # video (9 pin)
    dec.part('Label_SlotStrip')
    dec.decal_rear(218, 440, 129.2, 139.2, RD1 + 0.08, uvr('slots'), M['decal'])

    def screw(u, z, d):
        h.cyl(W - u, z, 3.3, d, d + 1.5, ST, seg=16)
        h.box(*U(u - 2.3, u + 2.3), d + 1.3, d + 1.56, z - 0.4, z + 0.4, BK)
        h.box(*U(u - 0.4, u + 0.4), d + 1.3, d + 1.56, z - 2.3, z + 2.3, BK)
    for u, z in ((8, 152), (8, 92), (8, 33), (495, 152), (495, 92), (495, 33), (210, 150), (210, 32),
                 (452, 150), (452, 32), (330, 150), (110, 150), (110, 33)):
        h.part('Screws_Rear_Panel')
        screw(u, z, RD1)
    for u, z in ((19, 48.5), (199, 48.5), (19, 124), (199, 124)):
        h.part('Screws_PSU')
        screw(u, z, 417.0)
    # feet
    for x in (48.0, W - 48.0):
        for d in (62.0, 372.0):
            h.part('Foot_%s%s' % ('Front' if d < 200 else 'Rear', 'Left' if x < W / 2 else 'Right'))
            h.cylz(x, d, 11.0, 0.0, 11.0, M['rubber'], seg=28)   # reach the tray underside
    objs += h.finalize(coll, root, 'Body', bevel=0.2, dissolve=True)

    objs += dec.finalize(coll, root, 'Decal', bevel=0, recalc=False, smooth=0)
    return objs


# --------------------------------------------------------------------------
# stage (not exported)
# --------------------------------------------------------------------------
def build_stage(scene):
    coll = bpy.data.collections.new(PFX + 'Stage')
    scene.collection.children.link(coll)
    me = bpy.data.meshes.new(PFX + 'Floor')
    s = 3.0
    me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    fm = bpy.data.materials.new(PFX + 'Stage_Floor')
    fm.use_nodes = True
    bs = fm.node_tree.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value = (0.33, 0.31, 0.29, 1)
    bs.inputs['Roughness'].default_value = 0.6
    me.materials.append(fm)
    coll.objects.link(bpy.data.objects.new(PFX + 'Floor', me))

    def area(name, loc, rot, size, energy, color=(1, 1, 1)):
        l = bpy.data.lights.new(PFX + name, 'AREA')
        l.size = size
        l.energy = energy
        l.color = color
        o = bpy.data.objects.new(PFX + name, l)
        o.location = loc
        o.rotation_euler = [math.radians(a) for a in rot]
        coll.objects.link(o)
    area('Key', (-0.9, -1.1, 1.3), (48, 0, -40), 1.2, 70, (1.0, 0.97, 0.93))
    area('Fill', (1.2, -0.9, 0.6), (70, 0, 52), 1.5, 22, (0.92, 0.96, 1.0))
    area('Rim', (0.3, 1.3, 1.0), (-55, 0, 10), 1.0, 35)
    cam = bpy.data.cameras.new(PFX + 'Camera')
    cam.lens = 60
    co = bpy.data.objects.new(PFX + 'Camera', cam)
    coll.objects.link(co)
    scene.camera = co
    w = scene.world or bpy.data.worlds.new(PFX + 'World')
    scene.world = w
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (0.55, 0.57, 0.6, 1)
    w.node_tree.nodes['Background'].inputs[1].default_value = 0.3
    return coll


def main():
    os.makedirs(TEX, exist_ok=True)
    scene = reset()
    M = make_materials()
    img = build_decal_atlas()
    M['decal'].node_tree.nodes['DECALS'].image = img
    coll = bpy.data.collections.new(PFX + 'Model')
    scene.collection.children.link(coll)
    objs = build_model(M, coll)
    build_stage(scene)
    scene.render.engine = 'CYCLES'
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'METAL'
        prefs.get_devices()
        for dv in prefs.devices:
            dv.use = True
        scene.cycles.device = 'GPU'
    except Exception as e:
        print('GPU setup failed', e)
    scene.cycles.samples = 96
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = 'AgX'
    return {o.name: (len(o.data.vertices), len(o.data.polygons)) for o in objs}


RESULT = main()
