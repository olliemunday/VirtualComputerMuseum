"""Intel Intellec 8 (imm8-80, 1973) - procedural build.

Run headless:  blender -b -P scripts/build.py   (writes intel-intellec-8.blend)
or inside Blender: exec(open(path).read())

All sizes in millimetres. Overall size from the Intel spec table: 7" x 17-1/8" x 12-1/4"
(177.8 x 435.0 x 311.2 mm). Front panel layout measured off the 3888 px photo
(reference/photos/01, 6.584 px/mm) - see reference/SPECS.md.
Local coords: x = from the left edge (seen from the front), d = depth from the front,
z = up from the desk. Panel coords (u, v) = mm from the bezel's top-left outer corner.
"""
import bpy, bmesh, math, os, random
from mathutils import Vector, Matrix

ROOT = '/Volumes/Extreme Pro/Projects/Virtual iMac/models/computers/intel-intellec-8'
TEX = ROOT + '/textures'
W, D, H = 435.0, 311.2, 177.8
Z0 = 6.0                      # rubber feet lift the case
MM = 0.001
PFX = 'INT8_'

# ---- front panel grid (measured)
PITCH = 12.7                  # 0.5" switch / LED pitch
C0 = 50.4                     # column 0 centre (u)


def C(i):
    return C0 + PITCH * i


LED_V = (46.8, 65.6, 84.4)
SWA_V, SWB_V = 117.0, 148.6
LOCK_U, LOCK_V = 379.0, 60.0
ZIF_U, ZIF_V = 379.6, 135.9
PWR_U, PWR_V = 318.2, 117.7
# bezel opening (panel visible area) and panel plate extents
OPEN = (13.6, 421.4, 14.0, 170.0)          # u0, u1, v0, v1
PLATE = (12.0, 423.0, 12.5, 171.5)
PANEL_D = 5.0                               # panel front face depth behind the bezel front
PANEL_T = 1.6
CHAMF = 4.5


def X(u):
    return u


def Zv(v):
    return Z0 + H - v


def P(x, d, z):
    return ((x - W / 2) * MM, (d - D / 2) * MM, z * MM)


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
                bpy.data.lights, bpy.data.images, bpy.data.node_groups, bpy.data.worlds):
        for b in list(blk):
            if b.users == 0:
                blk.remove(b)
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.length_unit = 'MILLIMETERS'
    return scene


def srgb(r, g, b):
    def f(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (f(r), f(g), f(b), 1.0)


# --------------------------------------------------------------------------
# procedural source materials (baked to atlases by bake.py)
# --------------------------------------------------------------------------
def pbr_mat(name, color, rough=0.5, grain=1200.0, bump=0.3, metallic=0.0, dirt=0.5,
            var=0.06, tint=None, tint_amt=0.0, dust=0.0, grain_detail=2.0, image=None,
            grime=None, brushed=0.0, smudge=0.0):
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

    def noise(scale, detail=3.0, rough_=0.55, vec=None):
        n = N('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough_
        L(vec if vec is not None else tc.outputs['Object'], n.inputs['Vector'])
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

    def gray(v):
        c = N('ShaderNodeCombineColor')
        for i in range(3):
            L(v, c.inputs[i])
        return c.outputs[0]

    base = color
    if image is not None:
        uvn = N('ShaderNodeUVMap')
        uvn.uv_map = 'UVMap'
        ti = N('ShaderNodeTexImage')
        ti.image = image
        ti.extension = 'EXTEND'
        ti.interpolation = 'Cubic'
        L(uvn.outputs[0], ti.inputs['Vector'])
        col = ti.outputs['Color']
    else:
        col = color
    big = noise(7.0, 4.0)
    col = mix(col, gray(maprange(big.outputs['Fac'], 0.3, 0.7, 1.0 - var, 1.0 + var * 0.5)), 1.0, 'MULTIPLY')
    if tint is not None:
        tn = noise(3.5, 3.0)
        col = mix(col, tint, maprange(tn.outputs['Fac'], 0.35, 0.75, 0.0, tint_amt))
    vec = tc.outputs['Object']
    if brushed > 0:
        mp = N('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (1.0, 1.0, 60.0)     # streaks run along x
        L(tc.outputs['Object'], mp.inputs['Vector'])
        bn = noise(900.0, 3.0, 0.6, mp.outputs[0])
        col = mix(col, gray(maprange(bn.outputs['Fac'], 0.3, 0.7, 1.0 - brushed, 1.0 + brushed * 0.5)), 1.0, 'MULTIPLY')
    fine = noise(grain, grain_detail, 0.6)
    col = mix(col, gray(maprange(fine.outputs['Fac'], 0.25, 0.75, 0.965, 1.03)), 1.0, 'MULTIPLY')
    dirtf = None
    if dirt > 0:
        ao = N('ShaderNodeAmbientOcclusion')
        ao.samples = 12
        ao.inputs['Distance'].default_value = 0.012
        gn = noise(60.0, 4.0)
        dirtf = math_('MULTIPLY', maprange(ao.outputs['AO'], 0.45, 0.95, 1.0, 0.0),
                      maprange(gn.outputs['Fac'], 0.3, 0.7, 0.45, 1.0))
        dirtf = math_('MULTIPLY', dirtf, dirt)
        g = grime or (color[0] * 0.3, color[1] * 0.26, color[2] * 0.2, 1.0)
        col = mix(col, g, dirtf)
    smf = None
    if smudge > 0:
        sn = noise(9.0, 6.0, 0.7)
        smf = math_('MULTIPLY', maprange(sn.outputs['Fac'], 0.52, 0.7, 0.0, 1.0), smudge)
        col = mix(col, (0.3, 0.32, 0.4, 1.0), math_('MULTIPLY', smf, 0.12))
    dustf = None
    if dust > 0:
        geo = N('ShaderNodeNewGeometry')
        sep = N('ShaderNodeSeparateXYZ')
        L(geo.outputs['True Normal'], sep.inputs[0])
        dn = noise(22.0, 5.0, 0.65)
        dustf = math_('MULTIPLY', maprange(sep.outputs['Z'], 0.6, 1.0, 0.0, 1.0),
                      maprange(dn.outputs['Fac'], 0.35, 0.75, 0.15, 1.0))
        dustf = math_('MULTIPLY', dustf, dust)
        col = mix(col, (0.55, 0.52, 0.47, 1.0), dustf)
    if hasattr(col, 'links'):
        L(col, bsdf.inputs['Base Color'])
    else:
        bsdf.inputs['Base Color'].default_value = col
    rn = noise(45.0, 4.0)
    r = maprange(rn.outputs['Fac'], 0.25, 0.75, rough - 0.07, rough + 0.07)
    if dirtf is not None:
        r = math_('ADD', r, math_('MULTIPLY', dirtf, 0.3))
    if dustf is not None:
        r = math_('ADD', r, math_('MULTIPLY', dustf, 0.35))
    if smf is not None:
        r = math_('SUBTRACT', r, math_('MULTIPLY', smf, 0.18))
    L(r, bsdf.inputs['Roughness'])
    if bump > 0:
        bp = N('ShaderNodeBump')
        bp.inputs['Strength'].default_value = bump
        bp.inputs['Distance'].default_value = 0.0003
        L(fine.outputs['Fac'], bp.inputs['Height'])
        L(bp.outputs[0], bsdf.inputs['Normal'])
    return m


def make_materials(silk):
    M = {}
    teal = srgb(36, 124, 150)
    navy = srgb(16, 22, 74)
    M['teal'] = pbr_mat('Paint_Teal', teal, rough=0.55, grain=700, bump=0.9, dirt=0.7, var=0.05,
                        tint=srgb(40, 112, 128), tint_amt=0.3, dust=0.15, grain_detail=3.0)
    M['navy'] = pbr_mat('Panel_Navy', navy, rough=0.5, grain=900, bump=0.25, dirt=0.4, var=0.05)
    M['panel'] = pbr_mat('Panel_Silkscreen', navy, rough=0.5, grain=900, bump=0.2, dirt=0.45,
                         var=0.05, image=silk, grime=srgb(14, 16, 30), smudge=0.22)
    M['cream'] = pbr_mat('Plastic_Cream', srgb(238, 227, 182), rough=0.38, grain=1100, bump=0.15,
                         dirt=0.8, var=0.04, tint=srgb(222, 206, 160), tint_amt=0.35, dust=0.1)
    M['black'] = pbr_mat('Interior_Black', srgb(10, 10, 11), rough=0.85, bump=0, dirt=0, var=0.0)
    M['housing'] = pbr_mat('Plastic_Black', srgb(20, 20, 21), rough=0.55, grain=1200, bump=0.2,
                           dirt=0.3, var=0.04)
    M['led'] = pbr_mat('LED_Lens', srgb(70, 12, 10), rough=0.15, bump=0, dirt=0.15, var=0.03)
    M['chrome'] = pbr_mat('Chrome', srgb(212, 210, 205), rough=0.16, bump=0, metallic=1.0,
                          dirt=0.5, var=0.04)
    M['nickel'] = pbr_mat('Key_Nickel', srgb(196, 192, 182), rough=0.28, bump=0.05, metallic=1.0,
                          dirt=0.6, var=0.06)
    M['brass'] = pbr_mat('Brass', srgb(205, 170, 96), rough=0.3, bump=0, metallic=1.0, dirt=0.5)
    M['gold'] = pbr_mat('Contact_Gold', srgb(214, 176, 92), rough=0.25, bump=0, metallic=1.0, dirt=0.3)
    M['zif'] = pbr_mat('Plastic_ZIF_Green', srgb(78, 196, 128), rough=0.42, grain=1100, bump=0.2,
                       dirt=0.6, var=0.05)
    M['alu'] = pbr_mat('Aluminium', srgb(170, 174, 176), rough=0.38, grain=2400, bump=0.06,
                       metallic=1.0, dirt=0.6, var=0.08, brushed=0.08, grime=srgb(60, 60, 58))
    M['steel'] = pbr_mat('Steel_Screw', srgb(190, 192, 194), rough=0.3, bump=0, metallic=1.0,
                         dirt=0.6, var=0.08)
    M['wire'] = pbr_mat('Steel_Wire', srgb(200, 200, 198), rough=0.25, bump=0, metallic=1.0,
                        dirt=0.4, var=0.05)
    M['rubber'] = pbr_mat('Rubber', srgb(24, 24, 24), rough=0.85, grain=1800, bump=0.3, dirt=0.2)
    M['blue'] = pbr_mat('Plastic_Blue', srgb(40, 120, 200), rough=0.4, bump=0.1, dirt=0.4)
    M['white'] = pbr_mat('Plastic_White', srgb(226, 226, 220), rough=0.4, bump=0.1, dirt=0.3)
    M['fan'] = pbr_mat('Fan_Black', srgb(26, 26, 27), rough=0.6, grain=1200, bump=0.2, dirt=0.3,
                       dust=0.3)
    # decal sheet (image based, unbaked)
    m = bpy.data.materials.get(PFX + 'Decals')
    if m:
        bpy.data.materials.remove(m)
    m = bpy.data.materials.new(PFX + 'Decals')
    m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Roughness'].default_value = 0.4
    t = m.node_tree.nodes.new('ShaderNodeTexImage')
    t.name = 'DECALS'
    m.node_tree.links.new(t.outputs['Color'], b.inputs['Base Color'])
    M['decal'] = m
    return M


# --------------------------------------------------------------------------
# mesh builder
# --------------------------------------------------------------------------
class MB:
    def __init__(s, name):
        s.name = name
        s.v, s.f, s.fm, s.mats, s.fp, s.parts = [], [], [], [], [], []
        s.uv = {}
        s.cur = 0

    def part(s, name):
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

    def boxc(s, cx, cz, w, h, d0, d1, mat):
        s.box(cx - w / 2, cx + w / 2, d0, d1, cz - h / 2, cz + h / 2, mat)

    def plate(s, x0, x1, z0, z1, d0, d1, holes, mat, wall_mat=None, front_part=None, uvfn=None):
        """Plate in the x-z plane (thickness d0..d1) with rectangular through holes.
        front_part: the d0 faces go to this part; uvfn(x, z) -> uv for those faces."""
        wall_mat = wall_mat or mat
        rd = lambda a: round(a, 4)
        xs = sorted(set([rd(x0), rd(x1)] + [rd(c) for h in holes for c in h[:2] if x0 < c < x1]))
        zs = sorted(set([rd(z0), rd(z1)] + [rd(c) for h in holes for c in h[2:] if z0 < c < z1]))
        nx, nz = len(xs) - 1, len(zs) - 1
        own = s.cur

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
                if front_part:
                    s.part(front_part)
                f = s.face([V(i, j, 0), V(i + 1, j, 0), V(i + 1, j + 1, 0), V(i, j + 1, 0)], mat)
                if uvfn:
                    s.uv[f] = [uvfn(xs[i], zs[j]), uvfn(xs[i + 1], zs[j]), uvfn(xs[i + 1], zs[j + 1]), uvfn(xs[i], zs[j + 1])]
                s.cur = own
                s.face([V(i, j, 1), V(i, j + 1, 1), V(i + 1, j + 1, 1), V(i + 1, j, 1)], mat)
                if not solid(i - 1, j):
                    s.face([V(i, j, 0), V(i, j + 1, 0), V(i, j + 1, 1), V(i, j, 1)], wall_mat)
                if not solid(i + 1, j):
                    s.face([V(i + 1, j, 0), V(i + 1, j, 1), V(i + 1, j + 1, 1), V(i + 1, j + 1, 0)], wall_mat)
                if not solid(i, j - 1):
                    s.face([V(i, j, 0), V(i, j, 1), V(i + 1, j, 1), V(i + 1, j, 0)], wall_mat)
                if not solid(i, j + 1):
                    s.face([V(i, j + 1, 0), V(i + 1, j + 1, 0), V(i + 1, j + 1, 1), V(i, j + 1, 1)], wall_mat)

    @staticmethod
    def rrect(x0, x1, z0, z1, r, n=6):
        r = max(r, 0.05)
        pts = []
        for cx, cz, a0 in ((x1 - r, z1 - r, 0), (x0 + r, z1 - r, 90), (x0 + r, z0 + r, 180), (x1 - r, z0 + r, 270)):
            for i in range(n + 1):
                a = math.radians(a0 + 90.0 * i / n)
                pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))
        return pts

    def loft_pts(s, loops, mat, closed=True, mats=None):
        """loops: [(pts_xz, d)], all with the same point count; consecutive rings bridged."""
        rings = [[s.vert(x, d, z) for x, z in pts] for pts, d in loops]
        m = len(rings[0])
        nloop = len(rings) if closed else len(rings) - 1
        for k in range(nloop):
            a, b = rings[k], rings[(k + 1) % len(rings)]
            mt = mats[k] if mats else mat
            for i in range(m):
                j = (i + 1) % m
                s.face([a[i], a[j], b[j], b[i]], mt)
        return rings

    def cyl(s, cx, cz, r, d0, d1, mat, seg=24, cap_mat=None, caps=True):
        r0 = [s.vert(cx + r * math.cos(2 * math.pi * i / seg), d0, cz + r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
        r1 = [s.vert(cx + r * math.cos(2 * math.pi * i / seg), d1, cz + r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
        for i in range(seg):
            j = (i + 1) % seg
            s.face([r0[i], r0[j], r1[j], r1[i]], mat)
        if caps:
            s.face(r0, cap_mat or mat)
            s.face(r1[::-1], cap_mat or mat)

    def tube(s, cx, cz, ro, ri, d0, d1, mat, seg=32):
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

    def torus(s, cx, cz, d, R, r, mat, seg=64, rseg=8):
        """Ring of wire in the x-z plane at depth d."""
        rings = []
        for i in range(seg):
            a = 2 * math.pi * i / seg
            ring = []
            for k in range(rseg):
                b = 2 * math.pi * k / rseg
                rr = R + r * math.cos(b)
                ring.append(s.vert(cx + rr * math.cos(a), d + r * math.sin(b), cz + rr * math.sin(a)))
            rings.append(ring)
        for i in range(seg):
            a, b2 = rings[i], rings[(i + 1) % seg]
            for k in range(rseg):
                l = (k + 1) % rseg
                s.face([a[k], a[l], b2[l], b2[k]], mat)

    def rod(s, p0, p1, r, mat, seg=10):
        """Cylinder between (x,d,z) points."""
        a, b = Vector(p0), Vector(p1)
        ax = (b - a).normalized()
        t = Vector((0, 0, 1)) if abs(ax.z) < 0.9 else Vector((1, 0, 0))
        u = ax.cross(t).normalized()
        w = ax.cross(u).normalized()
        r0, r1 = [], []
        for i in range(seg):
            ang = 2 * math.pi * i / seg
            o = u * (r * math.cos(ang)) + w * (r * math.sin(ang))
            r0.append(s.vert(*(a + o)))
            r1.append(s.vert(*(b + o)))
        for i in range(seg):
            j = (i + 1) % seg
            s.face([r0[i], r0[j], r1[j], r1[i]], mat)
        s.face(r0[::-1], mat)
        s.face(r1, mat)

    def extrude_dz(s, pts, x0, x1, mat):
        """Profile of (d, z) points extruded along x."""
        a = [s.vert(x0, d, z) for d, z in pts]
        b = [s.vert(x1, d, z) for d, z in pts]
        n = len(pts)
        for i in range(n):
            j = (i + 1) % n
            s.face([a[i], a[j], b[j], b[i]], mat)
        s.face(a, mat)
        s.face(b[::-1], mat)

    def extrude_xz(s, pts, d0, d1, mat):
        a = [s.vert(x, d0, z) for x, z in pts]
        b = [s.vert(x, d1, z) for x, z in pts]
        n = len(pts)
        for i in range(n):
            j = (i + 1) % n
            s.face([a[i], a[j], b[j], b[i]], mat)
        s.face(a, mat)
        s.face(b[::-1], mat)

    def decal(s, corners, uvr, mat):
        """corners: 4 (x,d,z) in BL, BR, TR, TL order as seen by the viewer."""
        i = [s.vert(*c) for c in corners]
        f = s.face(i, mat)
        u0, v0, u1, v1 = uvr
        s.uv[f] = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]

    def finalize(s, coll, root, atlas, bevel=0.0, recalc=True, smooth=35.0, bevel_angle=30.0):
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
        if bevel > 0:
            bm.edges.ensure_lookup_table()
            edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(bevel_angle)]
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
            out.append(ob)
        bm.free()
        return out


def boolean_cut(ob, cutters):
    """Real holes: difference each cutter (list of (kind, params)) from ob, applied."""
    tmp = []
    for kind, prm in cutters:
        me = bpy.data.meshes.new('cut')
        bm = bmesh.new()
        if kind == 'cyl':          # (cx, cz, r, d0, d1) world mm, axis along d
            cx, cz, r, d0, d1 = prm
            bmesh.ops.create_cone(bm, cap_ends=True, segments=64, radius1=r * MM, radius2=r * MM,
                                  depth=(d1 - d0) * MM)
            bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, 'X'))
            loc = Vector(P(cx, (d0 + d1) / 2, cz))
        else:                      # 'box' (x0, x1, d0, d1, z0, z1)
            x0, x1, d0, d1, z0, z1 = prm
            bmesh.ops.create_cube(bm, size=1.0)
            bmesh.ops.scale(bm, verts=bm.verts, vec=((x1 - x0) * MM, (d1 - d0) * MM, (z1 - z0) * MM))
            loc = Vector(P((x0 + x1) / 2, (d0 + d1) / 2, (z0 + z1) / 2))
        bm.to_mesh(me)
        bm.free()
        co = bpy.data.objects.new('cut', me)
        bpy.context.scene.collection.objects.link(co)
        co.location = loc
        tmp.append(co)
    bpy.context.view_layer.update()
    for co in tmp:
        md = ob.modifiers.new('cut', 'BOOLEAN')
        md.operation = 'DIFFERENCE'
        md.solver = 'EXACT'
        md.object = co
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    me.name = ob.name
    bpy.data.meshes.remove(old)
    for co in tmp:
        m = co.data
        bpy.data.objects.remove(co, do_unlink=True)
        bpy.data.meshes.remove(m)
    # hole walls come from the (material-less) cutters: give them the part's own material
    base = next((m for m in me.materials if m is not None), None)
    for i, m in enumerate(me.materials):
        if m is None:
            me.materials[i] = base
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(35))


# --------------------------------------------------------------------------
# silkscreen + decal sheet (rendered with EEVEE from text objects, mm units)
# --------------------------------------------------------------------------
FD = '/System/Library/Fonts/Supplemental/'
SILK_W = 4096
SILK_H = int(round(SILK_W * (PLATE[3] - PLATE[2]) / (PLATE[1] - PLATE[0])))


class Sheet:
    """A little 2D canvas: everything placed in mm on a scene's XY plane, y up."""

    def __init__(s, name):
        s.sc = bpy.data.scenes.new(PFX + name)
        s.coll = s.sc.collection
        s.fonts = {}
        s.mats = {}
        s.z = 0.0

    def font(s, n):
        if n not in s.fonts:
            p = FD + n
            s.fonts[n] = bpy.data.fonts.load(p, check_existing=True) if os.path.exists(p) else None
        return s.fonts[n]

    def emat(s, c):
        c = tuple(round(v, 4) for v in c[:3])
        if c not in s.mats:
            m = bpy.data.materials.new(PFX + 'sheet_%d' % len(s.mats))
            m.use_nodes = True
            nt = m.node_tree
            nt.nodes.clear()
            o = nt.nodes.new('ShaderNodeOutputMaterial')
            e = nt.nodes.new('ShaderNodeEmission')
            e.inputs[0].default_value = (c[0], c[1], c[2], 1)
            nt.links.new(e.outputs[0], o.inputs[0])
            s.mats[c] = m
        return s.mats[c]

    def nz(s):
        s.z += 0.002
        return s.z

    def poly(s, pts, c):
        me = bpy.data.meshes.new('p')
        z = s.nz()
        me.from_pydata([(x, y, z) for x, y in pts], [], [tuple(range(len(pts)))])
        me.materials.append(s.emat(c))
        s.coll.objects.link(bpy.data.objects.new('p', me))

    def rect(s, x0, y0, x1, y1, c):
        s.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], c)

    def disc(s, cx, cy, r, c, n=64):
        s.poly([(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)], c)

    def text(s, body, x, y, size, c, fnt='Arial Bold.ttf', ax='CENTER', ay='CENTER', sx=1.0, spacing=1.0):
        cu = bpy.data.curves.new('t', 'FONT')
        cu.body = body
        f = s.font(fnt)
        if f:
            cu.font = f
        cu.size = size
        cu.align_x = ax
        cu.align_y = ay
        cu.space_character = spacing
        cu.materials.append(s.emat(c))
        ob = bpy.data.objects.new('t', cu)
        ob.location = (x, y, s.nz())
        ob.scale = (sx, 1, 1)
        s.coll.objects.link(ob)
        return ob

    def width(s, ob):
        vl = s.sc.view_layers[0]
        vl.update()
        ev = ob.evaluated_get(vl.depsgraph)
        me = ev.to_mesh()
        xs = [v.co.x for v in me.vertices] or [0.0]
        w = (max(xs) - min(xs)) * ob.scale.x
        ev.to_mesh_clear()
        return w

    def logo(s, rest, x, ybase, size, c, fnt='Arial Bold.ttf', drop=0.2, gap=0.03):
        """Intel logotype: 'int' + dropped 'e' + rest. Returns total width."""
        x1 = x
        for txt, dr in (('int', 0), ('e', drop), (rest, 0)):
            ob = s.text(txt, x1, ybase - dr * size, size, c, fnt, 'LEFT', 'BOTTOM_BASELINE')
            x1 += s.width(ob) + size * gap
        return x1 - x

    def render(s, x0, y0, x1, y1, rx, ry, path, bg):
        cam = bpy.data.cameras.new(PFX + 'SheetCam')
        cam.type = 'ORTHO'
        cam.ortho_scale = max(x1 - x0, (y1 - y0) * rx / ry)
        cam.clip_start = 0.1
        cam.clip_end = 100
        co = bpy.data.objects.new(PFX + 'SheetCam', cam)
        co.location = ((x0 + x1) / 2, (y0 + y1) / 2, 50.0)
        s.coll.objects.link(co)
        sc = s.sc
        sc.camera = co
        sc.render.engine = 'BLENDER_EEVEE'
        sc.render.resolution_x = rx
        sc.render.resolution_y = ry
        sc.render.resolution_percentage = 100
        sc.render.film_transparent = False
        sc.render.filter_size = 0.8
        sc.view_settings.view_transform = 'Standard'
        sc.view_settings.look = 'None'
        sc.display_settings.display_device = 'sRGB'
        sc.world = bpy.data.worlds.new(PFX + 'SheetWorld')
        sc.world.use_nodes = True
        sc.world.node_tree.nodes['Background'].inputs[0].default_value = bg
        try:
            sc.eevee.taa_render_samples = 32
        except Exception:
            pass
        sc.render.image_settings.file_format = 'PNG'
        sc.render.image_settings.color_mode = 'RGB'
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True, scene=sc.name)
        name = os.path.basename(path)
        old = bpy.data.images.get(name)
        if old:
            bpy.data.images.remove(old)
        return bpy.data.images.load(path)


def build_silkscreen():
    """Front panel legend sheet. Sheet coords: x = u, y = -v (mm)."""
    sh = Sheet('Silkscreen')
    WH = srgb(232, 230, 216)
    LOGO = srgb(212, 212, 204)
    NAVY = srgb(16, 22, 74)
    sh.rect(PLATE[0] - 2, -PLATE[3] - 2, PLATE[1] + 2, -PLATE[2] + 2, NAVY)
    LS = 2.45            # label font size (1.8 mm caps)
    RULE = 0.42

    def T(body, u, v, size=LS, ax='CENTER', fnt='Arial Bold.ttf', c=WH, sx=0.97, sp=1.0):
        return sh.text(body, u, -v, size, c, fnt, ax, 'CENTER', sx, sp)

    def rule(u0, u1, v):
        sh.rect(u0, -v - RULE / 2, u1, -v + RULE / 2, WH)

    def title(body, u, v, u_end):
        ob = T(body, u, v, ax='LEFT')
        w = sh.width(ob)
        rule(u + w + 1.0, u_end, v - 0.45)

    def labels(cols, names, v1):
        for i, nm in zip(cols, names):
            ln = nm.split('|')
            if len(ln) == 1:
                T(ln[0], C(i), v1)
            else:
                T(ln[0], C(i), v1 - 3.25)
                T(ln[1], C(i), v1)

    L8 = range(0, 8)
    R8 = range(9, 17)
    # ---- logos
    t = T('mcs', 46.8, 25.4, size=17.6, ax='LEFT', fnt='Arial Rounded Bold.ttf', c=LOGO, sx=1.0, sp=0.98)
    # intellec 8 (Intel logotype: the first e drops below the line)
    def intel_word(parts, u, vbase, size, target_w=None):
        obs = []
        x = u
        for txt, drop in parts:
            ob = sh.text(txt, x, -vbase - drop * size, size, LOGO, 'Arial Rounded Bold.ttf', 'LEFT', 'BOTTOM_BASELINE', 1.0, 0.98)
            w = sh.width(ob)
            obs.append((ob, x - u, w))
            x += w + size * 0.035
        total = x - u - size * 0.035
        if target_w:
            k = target_w / total
            for ob, off, w in obs:
                ob.scale.x = k
                ob.location.x = u + off * k
        return obs
    intel_word([('int', 0), ('e', 0.2), ('llec 8', 0)], 335.7, 27.8, 13.6, target_w=51.4)
    intel_word([('int', 0), ('e', 0.2), ('l corporation', 0)], 44.7, 166.8, 2.6, target_w=28.2)
    # ---- LED block
    title('STATUS', C(0) - 3.9, 37.3, C(7) + 7.0)
    title('CYCLE', C(9) - 3.9, 37.3, C(16) + 8.0)
    labels(L8, ['RUN', 'WAIT', 'HALT', 'HOLD', 'SRCH|COMPL', 'ACCESS|REQ', 'INT|REQ', 'INT|DISABLE'], 43.7)
    labels(R8, ['FETCH', 'MEM', 'I/O', 'DA', 'READ/|INPUT', 'WRITE /|OUTPUT', 'INT', 'STACK'], 43.7)
    title('ADDRESS', C(0) - 3.9, 56.1, C(16) + 8.0)
    T('HIGH', (C(3) + C(4)) / 2, 59.3)
    T('LOW', (C(12) + C(13)) / 2, 59.3)
    for k, i in enumerate(L8):
        T(str(15 - k), C(i), 62.4)
    for k, i in enumerate(R8):
        T(str(7 - k), C(i), 62.4)
    title('INSTRUCTION / DATA', C(0) - 3.9, 75.2, C(7) + 7.0)
    title('REGISTER / FLAG  DATA', C(9) - 3.9, 75.2, C(16) + 8.0)
    for k, i in enumerate(L8):
        T(str(7 - k), C(i), 81.0)
    for k, i in enumerate(R8):
        T(str(7 - k), C(i), 81.0)
    for ch, i in zip('CPZS', range(13, 17)):
        T(ch, C(i), 77.8)
    for a, b in ((0, 1), (2, 4), (5, 7)):           # octal grouping
        rule(C(a) - 5.2, C(b) + 5.2, 87.2)
    # ---- switch block, row A
    title('ADDRESS / DATA', C(0) - 3.9, 97.4, C(7) + 7.0)
    T('MEM ADDRESS HIGH  /  I/O ADDRESS  /  SENSE DATA', (C(0) + C(7)) / 2 + 3.0, 101.6)
    title('ADDRESS / INSTRUCTION / DATA', C(9) - 3.9, 97.4, C(16) + 8.0)
    T('MEM ADDRESS LOW  /  INT INST / DATA  /  PASS COUNT', (C(9) + C(16)) / 2 + 3.0, 101.6)
    for k, i in enumerate(L8):
        T(str(15 - k), C(i), 105.0)
    for k, i in enumerate(R8):
        T(str(7 - k), C(i), 105.0)
    for u in (C(0) - 8.0, C(16) + 8.6):
        T('1', u, 109.4)
        T('0', u, 124.3)
    for a, b in ((9, 10), (11, 13), (14, 16)):
        rule(C(a) - 5.2, C(b) + 5.2, 127.4)
    # ---- row B
    title('ADDRESS CONTROL', C(0) - 3.9, 130.6, C(3) + 6.0)
    title('MODE', C(5) - 3.9, 130.6, C(9) + 6.5)
    title('CONTROL', C(12) - 3.9, 130.6, C(16) + 8.0)
    labels(range(0, 4), ['LOAD|PASS', 'DECR', 'INCR', 'LOAD'], 137.1)
    labels(range(5, 10), ['SENSE', 'I/O|ACCESS', 'MEM|ACCESS', 'SRCH—|WAIT', 'WAIT'], 137.1)
    labels(range(12, 17), ['STEP/|CONT', 'DEP', 'DEP|AT HLT', 'INT', 'RESET'], 137.1)
    # ---- right column
    T('OFF', LOCK_U, 44.6)
    T('ON', LOCK_U + 18.4, 61.5, ax='LEFT')
    T('POWER', LOCK_U, 77.6)
    for k, w in enumerate(('PRGM', 'PROM', 'PWR')):
        T(w, PWR_U, 98.8 + k * 2.95)
    T('ON', PWR_U + 9.4, 113.0, ax='LEFT')
    T('OFF', PWR_U + 9.4, 127.9, ax='LEFT')
    T('PRGM', ZIF_U, 102.6)
    T('PROM', ZIF_U, 105.6)
    path = TEX + '/intellec8_panel_silk.png'
    return sh.render(PLATE[0], -PLATE[3], PLATE[1], -PLATE[2], SILK_W, SILK_H, path, (0, 0, 0, 1))


AW, AH = 2048, 1024
DEC = {   # sheet rects in mm (sheet = 204.8 x 102.4 mm at 10 px/mm)
    'label': (0.0, 52.0, 142.0, 102.4),        # 71 x 29 rear label at 2x
    'fan': (144.0, 52.0, 194.0, 102.0),        # fan hub disc
    'fuse': (0.0, 30.0, 20.0, 50.0),
    'j43': (22.0, 40.0, 38.0, 50.0),
}


def uvr(key):
    x0, y0, x1, y1 = DEC[key]
    return (x0 / 204.8, y0 / 102.4, x1 / 204.8, y1 / 102.4)


def build_decals():
    sh = Sheet('DecalAtlas')
    K = srgb(16, 16, 16)
    Wt = srgb(240, 240, 234)
    BL = srgb(36, 104, 186)
    # ---- rear serial label (sheet at 2x scale: 142 x 50.4 ~ 71 x 25.2... drawn at 2x)
    x0, y0, x1, y1 = DEC['label']
    sh.rect(x0, y0, x1, y1, BL)
    sh.rect(x0 + 1.2, y0 + 1.2, x1 - 1.2, y1 - 1.2, srgb(44, 116, 198))
    lw = sh.logo('l', x0 + 6, y1 - 15.5, 13.0, Wt)
    sh.text('CORP.', x0 + 8 + lw, y1 - 15.5, 4.2, Wt, 'Arial Bold.ttf', 'LEFT', 'BOTTOM_BASELINE')
    for k, ln in enumerate(('3065 BOWERS AVE.', 'SANTA CLARA', 'CALIF. 95051')):
        sh.text(ln, x0 + 92, y1 - 6.0 - k * 4.6, 3.6, Wt, 'Arial Bold.ttf', 'LEFT')
    sh.text('Serial No.', x0 + 5, y1 - 25.0, 5.0, Wt, 'Arial Bold.ttf', 'LEFT')
    sh.rect(x0 + 32, y1 - 28.5, x0 + 58, y1 - 21.5, Wt)
    sh.text('383', x0 + 45, y1 - 25.0, 4.6, K, 'Arial.ttf')
    sh.text('intellec', x0 + 66, y1 - 25.0, 6.4, Wt, 'Arial Rounded Bold.ttf', 'LEFT')
    sh.rect(x0 + 104, y1 - 28.5, x0 + 136, y1 - 21.5, Wt)
    sh.text('880A', x0 + 120, y1 - 25.0, 4.6, K, 'Arial.ttf')
    sh.text('115 V', x0 + 8, y1 - 33.0, 4.6, Wt, 'Arial Bold.ttf', 'LEFT')
    sh.text('230 V', x0 + 8, y1 - 39.0, 4.6, Wt, 'Arial Bold.ttf', 'LEFT')
    sh.rect(x0 + 24, y1 - 35.0, x0 + 30, y1 - 31.0, Wt)
    sh.rect(x0 + 24, y1 - 41.0, x0 + 30, y1 - 37.0, Wt)
    sh.text('X', x0 + 27, y1 - 33.0, 3.8, K, 'Arial.ttf')
    sh.text('50-60 HZ', x0 + 40, y1 - 36.0, 4.6, Wt, 'Arial Bold.ttf', 'LEFT')
    sh.text('SD', x0 + 90, y1 - 36.0, 4.6, Wt, 'Arial Bold.ttf', 'LEFT')
    sh.rect(x0 + 100, y1 - 39.0, x0 + 124, y1 - 33.0, Wt)
    sh.text('3-75', x0 + 112, y1 - 36.0, 4.2, K, 'Arial.ttf')
    sh.text('Made in U.S.A.', (x0 + x1) / 2, y0 + 4.0, 4.0, Wt, 'Arial Bold.ttf')
    # ---- fan hub label: cream with a black spiral, Howard Cyclone
    x0, y0, x1, y1 = DEC['fan']
    cx, cy, R = (x0 + x1) / 2, (y0 + y1) / 2, 24.6
    sh.rect(x0, y0, x1, y1, K)
    sh.disc(cx, cy, R, srgb(226, 214, 176))
    for k in range(10):                        # spiral arms
        pts = []
        a0 = k * 2 * math.pi / 10
        for i in range(25):
            t = i / 24
            a = a0 + t * 1.9
            r = 6 + t * (R - 6.4)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        for i in range(24, -1, -1):
            t = i / 24
            a = a0 + t * 1.9 + 0.22 + t * 0.12
            r = 6 + t * (R - 6.4)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        sh.poly(pts, K)
    sh.disc(cx, cy, 11.5, srgb(226, 214, 176))
    sh.text('HOWARD', cx, cy + 4.6, 3.6, K, 'Arial Black.ttf')
    sh.text('cyclone', cx, cy + 0.2, 4.0, K, 'Arial Bold Italic.ttf')
    sh.text('MODEL 2450FN', cx, cy - 4.0, 2.3, K, 'Arial Bold.ttf')
    sh.text('115V 50/60 Hz', cx, cy - 7.0, 1.9, K, 'Arial.ttf')
    sh.disc(cx, cy, 1.4, K)
    # ---- fuse cap legend
    x0, y0, x1, y1 = DEC['fuse']
    sh.rect(x0, y0, x1, y1, srgb(12, 12, 12))
    sh.text('FUSE', (x0 + x1) / 2, y0 + 12.5, 4.2, Wt, 'Arial Bold.ttf')
    sh.rect(x0 + 9.6, y0 + 7.6, x0 + 10.4, y0 + 9.4, Wt)
    sh.text('PRESS', (x0 + x1) / 2, y0 + 4.5, 3.4, Wt, 'Arial Bold.ttf')
    # ---- J43 legend (black ink on aluminium)
    x0, y0, x1, y1 = DEC['j43']
    sh.rect(x0, y0, x1, y1, srgb(170, 174, 176))
    sh.text('J43', (x0 + x1) / 2, (y0 + y1) / 2, 5.6, K, 'Arial.ttf')
    path = TEX + '/intellec8_decals.png'
    return sh.render(0, 0, 204.8, 102.4, AW, AH, path, (0, 0, 0, 1))


# --------------------------------------------------------------------------
# the model
# --------------------------------------------------------------------------
def build_model(M, coll):
    root = bpy.data.objects.new(PFX + 'Intellec8', None)
    root.empty_display_type = 'PLAIN_AXES'
    root.empty_display_size = 0.2
    coll.objects.link(root)
    objs = []
    TOP = Z0 + H
    T = 1.4                                   # cover sheet thickness

    # ---------------- cover (U-shaped wrap: top + sides), real vent slots cut later
    cv = MB('cover')
    cv.part('Cover')
    r = 3.0
    outer, inner = [], []
    for i in range(7):                        # left bend
        a = math.radians(180 - 90 * i / 6)
        outer.append((r + r * math.cos(a), TOP - r + r * math.sin(a)))
    for i in range(7):
        a = math.radians(90 - 90 * i / 6)
        outer.append((W - r + r * math.cos(a), TOP - r + r * math.sin(a)))
    ri = r - T
    for i in range(7):
        a = math.radians(90 * i / 6)
        inner.append((W - r + ri * math.cos(a), TOP - r + ri * math.sin(a)))
    for i in range(7):
        a = math.radians(90 + 90 * i / 6)
        inner.append((r + ri * math.cos(a), TOP - r + ri * math.sin(a)))
    prof = [(0.0, Z0)] + outer + [(W, Z0), (W - T, Z0)] + inner + [(T, Z0)]
    cv.extrude_xz(prof, 0.3, D, M['teal'])
    objs_cover = cv.finalize(coll, root, 'Body', bevel=0.35, smooth=40)
    cover = objs_cover[0]
    vents = []
    for k in range(10):
        x = W / 2 + (k - 4.5) * 36.0
        vents.append(('box', (x - 14.0, x + 14.0, 34.0, 37.5, TOP - 5, TOP + 5)))
    boolean_cut(cover, vents)
    objs += objs_cover

    # ---------------- bezel: chamfered frame inside the cover
    bz = MB('bezel')
    bz.part('Bezel')
    BX0, BX1, BZ0, BZ1 = 2.0, W - 2.0, Z0, TOP - 2.0
    BD = 22.0
    n = 4
    o_pts = MB.rrect(BX0, BX1, BZ0, BZ1, 1.2, n)
    ch = MB.rrect(OPEN[0] - CHAMF, OPEN[1] + CHAMF, Zv(OPEN[3]) - CHAMF * 0.55, Zv(OPEN[2]) + CHAMF, 1.6, n)
    op = MB.rrect(OPEN[0], OPEN[1], Zv(OPEN[3]), Zv(OPEN[2]), 0.8, n)
    bz.loft_pts([(o_pts, 0.0), (o_pts, BD), (op, BD), (op, PANEL_D + 0.6), (ch, 0.0)], M['teal'])
    objs += bz.finalize(coll, root, 'Front', bevel=0.5, smooth=40)

    # ---------------- bottom pan, interior liner (black, blocks the view into an empty box)
    bt = MB('body')
    bt.part('Bottom_Pan')
    bt.box(2.0, W - 2.0, BD + 0.5, D - 0.6, Z0, Z0 + 1.2, M['alu'])
    bt.part('Interior')
    bt.box(4.5, W - 4.5, 13.5, D - 44.0, Z0 + 1.7, TOP - 2.6, M['black'])
    # feet
    for x in (28.0, W - 28.0):
        for d in (36.0, D - 36.0):
            bt.part('Foot_%s%s' % ('Front' if d < D / 2 else 'Rear', 'Left' if x < W / 2 else 'Right'))
            bt.cylz(x, d, 9.0, 0.0, Z0 + 0.6, M['rubber'], seg=28)
    objs += bt.finalize(coll, root, 'Body', bevel=0.3, smooth=40)

    # ---------------- front panel (plate with real cut-outs) + silkscreen face
    pn = MB('panel')
    pn.part('Panel')
    holes = []

    def hole(cu, cv_, w, h):
        holes.append((cu - w / 2, cu + w / 2, Zv(cv_) - h / 2, Zv(cv_) + h / 2))
    LED_W, LED_H = 3.2, 1.8
    SW_HW, SW_HH = 11.2, 18.4
    led_cols = [i for i in range(17) if i != 8]
    for v in LED_V:
        for i in led_cols:
            hole(C(i), v, LED_W, LED_H)
    swa = [i for i in range(17) if i != 8]
    swb = list(range(0, 4)) + list(range(5, 10)) + list(range(12, 17))
    switches = [(C(i), SWA_V, 'A%02d' % i) for i in swa] + [(C(i), SWB_V, 'B%02d' % i) for i in swb]
    switches.append((PWR_U, PWR_V, 'PROM_PWR'))
    for u, v, _ in switches:
        hole(u, v, SW_HW, SW_HH)
    hole(LOCK_U, LOCK_V, 17.0, 17.0)
    hole(ZIF_U, ZIF_V, 19.0, 42.4)
    su = lambda x, z: ((x - PLATE[0]) / (PLATE[1] - PLATE[0]), (z - Zv(PLATE[3])) / (Zv(PLATE[2]) - Zv(PLATE[3])))
    pn.plate(PLATE[0], PLATE[1], Zv(PLATE[3]), Zv(PLATE[2]), PANEL_D, PANEL_D + PANEL_T, holes,
             M['navy'], M['navy'], front_part='Panel_Face', uvfn=su)
    # switch bodies behind the cut-outs (black housings)
    for u, v, nm in switches:
        pn.part('Switch_Housings')
        pn.boxc(u, Zv(v), SW_HW + 1.2, SW_HH + 1.2, PANEL_D + PANEL_T + 0.6, 15.0, M['housing'])
    objs_panel = pn.finalize(coll, root, 'Front', bevel=0.0, smooth=30)
    for o in objs_panel:
        if o.name == PFX + 'Panel_Face':
            o['atlas'] = 'Panel'
            o.data.materials[0] = M['panel']
    objs += objs_panel

    # ---------------- switch paddles, LEDs
    sw = MB('switches')
    pd = PANEL_D
    for u, v, nm in switches:
        sw.part('Switch_' + nm)
        z = Zv(v)
        h2 = 8.6
        prof = [(pd + 5.0, z + h2), (pd - 3.0, z + h2), (pd - 7.2, z - 1.2), (pd - 5.4, z - h2), (pd + 5.0, z - h2)]
        sw.extrude_dz(prof, u - 5.1, u + 5.1, M['cream'])
    objs += sw.finalize(coll, root, 'Front', bevel=0.55, smooth=30)
    ld = MB('leds')
    ld.part('LEDs')
    for vi, v in enumerate(LED_V):
        for k, i in enumerate(led_cols):
            # Bottom row, left half (INSTRUCTION / DATA 7-0) is the OUT FFh front-panel byte (src/intellec8.ts
            # panel()): one node per lamp, INT8_LED_7 (leftmost) .. INT8_LED_0, so the page can light each one.
            ld.part('LED_%d' % (7 - k) if vi == 2 and k < 8 else 'LEDs')
            ld.boxc(C(i), Zv(v), LED_W - 0.3, LED_H - 0.3, pd + 0.45, pd + 3.5, M['led'])
    for o in ld.finalize(coll, root, 'Front', bevel=0.12, smooth=30):
        if o.name.startswith(PFX + 'LED_'):
            o['atlas'] = 'Led'      # bake.py: unbaked, own emissive material per lamp
        objs.append(o)

    # ---------------- key lock + key
    lk = MB('lock')
    lz = Zv(LOCK_V)
    lk.part('KeyLock')
    lk.cyl(LOCK_U, lz, 13.3, pd - 2.2, pd + 1.0, M['chrome'], seg=48)
    lk.cyl(LOCK_U, lz, 10.2, pd - 3.4, pd - 1.6, M['chrome'], seg=48)
    lk.cyl(LOCK_U, lz, 8.0, pd - 4.0, pd - 3.0, M['nickel'], seg=40)
    lk.boxc(LOCK_U, lz + 0.6, 2.4, 8.0, pd - 4.4, pd - 2.0, M['black'])
    lk.part('Key')
    kd0 = pd - 4.1
    lk.box(LOCK_U - 0.8, LOCK_U + 0.8, kd0 - 9.0, kd0 + 0.5, lz - 2.6, lz + 3.8, M['nickel'])
    bow = []
    for i in range(28):
        a = 2 * math.pi * i / 28
        bow.append((kd0 - 16.0 + 9.0 * math.cos(a), lz + 0.6 + 10.5 * math.sin(a)))
    lk.extrude_dz(bow, LOCK_U - 1.1, LOCK_U + 1.1, M['nickel'])
    objs += lk.finalize(coll, root, 'Front', bevel=0.3, smooth=40)

    # ---------------- ZIF socket (Textool 24 pin) with lever
    zf = MB('zif')
    zf.part('ZIF_Socket')
    zx, zz = ZIF_U, Zv(ZIF_V)
    ZW, ZH = 21.3, 44.7
    zfront = pd - 9.0
    slots = []
    xs_col = (zx - ZW / 2 + 3.3, zx + ZW / 2 - 3.3)
    top_slot = zz + ZH / 2 - 9.0
    for c in xs_col:
        for k in range(12):
            sz = top_slot - k * 2.54
            slots.append((c - 0.85, c + 0.85, sz - 0.6, sz + 0.6))
    # body: front plate with real slots, then the rest of the block behind it
    zf.plate(zx - ZW / 2, zx + ZW / 2, zz - ZH / 2, zz + ZH / 2 - 6.0, zfront, zfront + 3.0, slots,
             M['zif'], M['black'])
    zf.box(zx - ZW / 2, zx + ZW / 2, zfront - 1.4, pd + 1.0, zz + ZH / 2 - 6.0, zz + ZH / 2, M['zif'])
    zf.box(zx - ZW / 2, zx + ZW / 2, zfront + 3.6, pd + 1.0, zz - ZH / 2, zz + ZH / 2 - 6.4, M['zif'])
    for c in xs_col:                                       # side rails
        zf.box(c - 2.9 if c < zx else c + 1.6, c - 1.6 if c < zx else c + 2.9, zfront - 0.6, zfront + 0.6,
               zz - ZH / 2 + 1.0, zz + ZH / 2 - 7.0, M['zif'])
    for bx in (-3.4, 3.4):
        for bzz in (9.0, -13.0):
            zf.cyl(zx + bx, zz + bzz, 1.6, zfront - 0.7, zfront + 0.4, M['zif'], seg=20)
    zf.part('ZIF_Contacts')
    for (a, b, c, d) in slots:
        zf.box(a + 0.3, b - 0.3, zfront + 1.6, zfront + 3.2, c + 0.2, d - 0.2, M['gold'])
    zf.part('ZIF_Lever')
    lx = zx - ZW / 2 - 1.3
    ly = zz + ZH / 2 - 3.0
    zf.rod((lx + 3.0, zfront + 1.5, ly), (lx, zfront + 1.5, ly), 0.75, M['wire'])
    zf.rod((lx, zfront + 1.5, ly), (lx - 0.8, zfront + 1.5, ly + 24.0), 0.75, M['wire'])
    zf.cyl(lx - 0.8, ly + 24.6, 1.3, zfront + 0.3, zfront + 2.7, M['white'], seg=16)
    objs += zf.finalize(coll, root, 'Front', bevel=0.25, smooth=35)

    # ---------------- rear panel (aluminium, real holes)
    RD0, RD1 = D - 2.9, D - 1.3              # plate inner / outer face
    RX0, RX1 = 3.8, W - 3.8
    RZ0, RZ1 = Z0 + 1.4, TOP - 3.4
    rp = MB('rear')
    rp.part('Rear_Panel')
    rp.box(RX0, RX1, RD0, RD1, RZ0, RZ1, M['alu'])
    rear_objs = rp.finalize(coll, root, 'Body', bevel=0.0, smooth=30)
    rear = rear_objs[0]
    FX, FZ = 209.5, RZ1 - 81.0              # fan centre
    k = 25.4
    feat = {   # (dx, dz) inches from the fan centre, from photo 05 (vertical /0.82)
        'J48': (-3.40, -0.91), 'J43': (-3.46, -2.76), 'SLOT': (-3.58, 0.91),
        'F1': (3.40, -0.38), 'F2': (3.40, -1.54), 'SEL': (3.33, 0.77), 'AC': (3.21, -2.61),
    }
    F = {kk: (FX - a * k, FZ + b * k) for kk, (a, b) in feat.items()}   # photo seen from the rear
    cuts = [('cyl', (FX, FZ, 56.0, RD0 - 2, RD1 + 2)),
            ('cyl', (F['J48'][0], F['J48'][1], 14.0, RD0 - 2, RD1 + 2)),
            ('box', (F['J43'][0] - 9.0, F['J43'][0] + 9.0, RD0 - 2, RD1 + 2, F['J43'][1] - 5.5, F['J43'][1] + 5.5)),
            ('box', (F['SLOT'][0] - 13.5, F['SLOT'][0] + 13.5, RD0 - 2, RD1 + 2, F['SLOT'][1] - 2.2, F['SLOT'][1] + 2.2)),
            ('box', (F['F1'][0] - 7.5, F['F1'][0] + 7.5, RD0 - 2, RD1 + 2, F['F1'][1] - 7.5, F['F1'][1] + 7.5)),
            ('box', (F['F2'][0] - 7.5, F['F2'][0] + 7.5, RD0 - 2, RD1 + 2, F['F2'][1] - 7.5, F['F2'][1] + 7.5)),
            ('box', (F['SEL'][0] - 5.0, F['SEL'][0] + 5.0, RD0 - 2, RD1 + 2, F['SEL'][1] - 2.0, F['SEL'][1] + 2.0)),
            ('box', (F['AC'][0] - 11.0, F['AC'][0] + 11.0, RD0 - 2, RD1 + 2, F['AC'][1] - 5.0, F['AC'][1] + 5.0))]
    for sx in (-9.0, 9.0):                 # selector screw holes
        cuts.append(('cyl', (F['SEL'][0] + sx, F['SEL'][1], 1.3, RD0 - 2, RD1 + 2)))
    for sx, sz in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        cuts.append(('cyl', (FX + sx * 52.4, FZ + sz * 52.4, 1.9, RD0 - 2, RD1 + 2)))
    boolean_cut(rear, cuts)
    objs += rear_objs

    hw = MB('rearhw')
    # fan: square frame with round bore, hub, blades
    hw.part('Fan_Frame')
    fd1 = RD0 - 0.5
    fd0 = fd1 - 38.0
    sq = MB.rrect(FX - 60.0, FX + 60.0, FZ - 60.0, FZ + 60.0, 4.0, 8)
    m = len(sq)
    circ = []
    for (x, z) in sq:
        a = math.atan2(z - FZ, x - FX)
        circ.append((FX + 57.5 * math.cos(a), FZ + 57.5 * math.sin(a)))
    hw.loft_pts([(sq, fd0), (sq, fd1), (circ, fd1), (circ, fd0)], M['fan'])
    hw.part('Fan_Hub')
    hw.cyl(FX, FZ, 21.0, fd0 + 4.0, fd1 - 9.5, M['fan'], seg=48)
    hw.part('Fan_Blades')
    nb = 7
    for b in range(nb):
        a0 = 2 * math.pi * b / nb
        A, B = [], []                       # [i][side] front / back skin
        for i in range(6):
            t = i / 5
            rr = 20.8 + t * 35.0
            span = 0.55 + 0.25 * t
            ra, rb = [], []
            for side in (0, 1):
                aa = a0 + (span if side else 0.0) + t * 0.18
                dd = fd1 - 14.0 + (6.0 if side else -6.0)
                x, z = FX + rr * math.cos(aa), FZ + rr * math.sin(aa)
                ra.append(hw.vert(x, dd, z))
                rb.append(hw.vert(x, dd + 1.0, z))
            A.append(ra)
            B.append(rb)
        for i in range(5):
            hw.face([A[i][0], A[i + 1][0], A[i + 1][1], A[i][1]], M['fan'])
            hw.face([B[i][1], B[i + 1][1], B[i + 1][0], B[i][0]], M['fan'])
            for sd in (0, 1):
                hw.face([A[i][sd], B[i][sd], B[i + 1][sd], A[i + 1][sd]], M['fan'])
        for i in (0, 5):
            hw.face([A[i][0], A[i][1], B[i][1], B[i][0]], M['fan'])
    # finger guard (wire, outside the plate)
    hw.part('Fan_Guard')
    gd = RD1 + 1.6
    for R in (54.0, 38.0, 22.0):
        hw.torus(FX, FZ, gd, R, 0.9, M['wire'], seg=72 if R > 30 else 48)
    hw.rod((FX - 52.4, gd - 0.2, FZ - 52.4), (FX + 52.4, gd - 0.2, FZ + 52.4), 1.0, M['wire'])
    hw.rod((FX - 52.4, gd - 0.2, FZ + 52.4), (FX + 52.4, gd - 0.2, FZ - 52.4), 1.0, M['wire'])
    for sx, sz in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        hw.torus(FX + sx * 52.4, FZ + sz * 52.4, gd - 0.5, 3.2, 1.0, M['wire'], seg=16, rseg=6)

    def screw(x, z, d, r=3.2):
        hw.cyl(x, z, r, d - 0.4, d + 1.6, M['steel'], seg=20)
        hw.box(x - r * 0.75, x + r * 0.75, d + 1.25, d + 1.75, z - 0.35, z + 0.35, M['black'])
        hw.box(x - 0.35, x + 0.35, d + 1.25, d + 1.75, z - r * 0.75, z + r * 0.75, M['black'])
    hw.part('Screws_Rear')
    for sx, sz in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        screw(FX + sx * 52.4, FZ + sz * 52.4, gd + 0.6, 3.0)
    for x, z in ((RX0 + 20, RZ1 - 30), (RX0 + 80, RZ1 - 28), (RX1 - 60, RZ1 - 30), (RX1 - 15, RZ1 - 32),
                 (RX0 + 90, FZ), (RX1 - 98, FZ - 40), (RX0 + 85, RZ0 + 38), (RX1 - 45, RZ0 + 12),
                 (RX0 + 30, RZ0 + 12), (FX - 40, RZ0 + 12), (FX + 45, RZ0 + 12)):
        screw(x, z, RD1)
    for sx in (-9.0, 9.0):
        screw(F['SEL'][0] + sx, F['SEL'][1], RD1, 1.8)
    # J48 TTY socket (grey cap in a round hole)
    hw.part('J48_Socket')
    jx, jz = F['J48']
    hw.cyl(jx, jz, 13.6, RD0 - 14.0, RD1 - 0.8, M['housing'], seg=40)
    hw.tube(jx, jz, 16.5, 13.4, RD1 - 0.2, RD1 + 1.2, M['steel'], seg=40)
    # J43 Molex
    hw.part('J43_Connector')
    mx, mz = F['J43']
    hw.box(mx - 8.6, mx + 8.6, RD0 - 8.0, RD1 + 5.5, mz - 5.2, mz + 5.2, M['housing'])
    for i in range(3):
        for j in range(2):
            hw.boxc(mx - 5.0 + i * 5.0, mz - 2.2 + j * 4.4, 2.6, 2.6, RD1 + 5.0, RD1 + 6.0, M['white'])
    # fuse holders (blue square bezels, black caps)
    for nm in ('F1', 'F2'):
        hw.part('Fuse_' + nm)
        fx, fz = F[nm]
        hw.box(fx - 9.5, fx + 9.5, RD1 - 0.2, RD1 + 2.2, fz - 9.5, fz + 9.5, M['blue'])
        hw.box(fx - 7.0, fx + 7.0, RD0 - 18.0, RD1 + 3.4, fz - 7.0, fz + 7.0, M['housing'])
    # 115/230 selector slot
    hw.part('Voltage_Selector')
    sx_, sz_ = F['SEL']
    hw.box(sx_ - 4.6, sx_ + 4.6, RD0 - 6.0, RD1 - 1.0, sz_ - 1.7, sz_ + 1.7, M['housing'])
    hw.box(sx_ - 1.4, sx_ + 1.4, RD1 - 1.2, RD1 + 0.6, sz_ - 1.2, sz_ + 1.2, M['white'])
    # AC inlet (chrome oval flange, black insert with two blades)
    hw.part('AC_Inlet')
    ax_, az_ = F['AC']
    ov_o = MB.rrect(ax_ - 15.0, ax_ + 15.0, az_ - 8.0, az_ + 8.0, 8.0, 8)
    ov_i = MB.rrect(ax_ - 10.8, ax_ + 10.8, az_ - 4.8, az_ + 4.8, 4.8, 8)
    hw.loft_pts([(ov_o, RD1 - 0.2), (ov_o, RD1 + 1.4), (ov_i, RD1 + 1.4), (ov_i, RD1 - 0.2)], M['chrome'])
    hw.box(ax_ - 11.0, ax_ + 11.0, RD0 - 12.0, RD1 - 3.0, az_ - 5.0, az_ + 5.0, M['housing'])
    for bx in (-3.8, 3.8):
        hw.box(ax_ + bx - 0.5, ax_ + bx + 0.5, RD1 - 3.4, RD1 - 0.8, az_ - 2.5, az_ + 2.5, M['steel'])
    # serial label plate (aluminium, decal face on top)
    hw.part('Label_Plate')
    LW, LH = 71.0, 29.0
    lx0, lz1 = FX - LW / 2 + 5.0, FZ - 60.0
    hw.box(lx0, lx0 + LW, RD1 - 0.2, RD1 + 0.5, lz1 - LH, lz1, M['alu'])
    objs += hw.finalize(coll, root, 'Body', bevel=0.25, smooth=35)

    # ---------------- decals (separate quads, >= 0.4 mm off their surfaces)
    dc = MB('decals')
    dD = RD1 + 0.5 + 0.4

    def rear_quad(x0, x1, z0, z1, d, key):
        # seen from the rear: viewer's left is +x
        dc.decal([(x1, d, z0), (x0, d, z0), (x0, d, z1), (x1, d, z1)], uvr(key), M['decal'])
    dc.part('Decal_Serial_Label')
    rear_quad(lx0 + 0.3, lx0 + LW - 0.3, lz1 - LH + 0.3, lz1 - 0.3, dD, 'label')
    dc.part('Decal_Fan_Hub')
    rear_quad(FX - 20.5, FX + 20.5, FZ - 20.5, FZ + 20.5, fd1 - 9.1, 'fan')
    dc.part('Decal_Fuse')
    fx, fz = F['F2']
    rear_quad(fx - 6.6, fx + 6.6, fz - 6.6, fz + 6.6, RD1 + 3.8, 'fuse')
    dc.part('Decal_J43')
    mx, mz = F['J43']
    rear_quad(mx - 19.0, mx - 11.0, mz - 2.5, mz + 2.5, RD1 + 0.4, 'j43')
    objs += dc.finalize(coll, root, 'Decal', bevel=0, recalc=False, smooth=0)
    # fan hub label disc: trim the decal quad to a circle via the sheet's black corners is not
    # enough, so shape it: replace the quad by a 40-gon
    hub = bpy.data.objects.get(PFX + 'Decal_Fan_Hub')
    if hub:
        me = hub.data
        bm = bmesh.new()
        u0, v0, u1, v1 = uvr('fan')
        cu, cv_ = (u0 + u1) / 2, (v0 + v1) / 2
        ru, rv = (u1 - u0) / 2 * (20.0 / 25.0), (v1 - v0) / 2 * (20.0 / 25.0)
        vs = []
        for i in range(40):
            a = 2 * math.pi * i / 40
            vs.append(bm.verts.new(((-20.0 * math.cos(a)) * MM, 0.0, (20.0 * math.sin(a)) * MM)))
        f = bm.faces.new(vs)
        uvl = bm.loops.layers.uv.new('UVMap')
        for i, l in enumerate(f.loops):
            a = 2 * math.pi * i / 40
            l[uvl].uv = (cu + ru * math.cos(a), cv_ + rv * math.sin(a))
        f.normal_update()
        if f.normal.y < 0:
            bmesh.ops.reverse_faces(bm, faces=[f])
        bm.to_mesh(me)
        bm.free()
    return objs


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
    silk = build_silkscreen()
    dimg = build_decals()
    M = make_materials(silk)
    M['decal'].node_tree.nodes['DECALS'].image = dimg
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
if bpy.app.background:
    bpy.ops.wm.save_as_mainfile(filepath=ROOT + '/intel-intellec-8.blend')
    print('BUILD_OK', len(RESULT), 'objects')
