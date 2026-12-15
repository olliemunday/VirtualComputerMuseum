"""Frutiger Aero home office: build the .blend procedurally.

Run headless:  blender -b -P scripts/build.py
Writes models/scenes/frutiger-aero/frutiger-aero.blend.

Collections
  FA_Room      the interior (every mesh tagged ob['atlas'] = Floor / Shell / Props, or a
               special part: Glass*, FishbowlWater, AuroraScreen)
  FA_Near / FA_Exterior / FA_Assets  the modelled 3D landscape, see scripts/exterior.py (near zone
               exported as geometry, far zone rendered into the sky panorama). No photographs.
  FA_Rig       sun lamp FA_Sun (with the physical sky world FA_Sky), cameras
Third-party CC0 assets (Poly Haven) are read from assets/, see credits.txt.

Blender is Z up. The glTF export (+Y up) maps Blender (x, y, z) -> three (x, z, -y):
back wall (window) inner face at Blender y = +0.75, front wall at y = -6,
left glass at x = -3.5, right wall x = +3.5, floor z = 0, ceiling z = 3.
The table area (x in [-1.4, 1.4], y in [-0.7, 0.6]) stays empty (the rug only).
"""
import bpy, bmesh, math, random
from mathutils import Vector, Matrix, noise

ROOT = '/Volumes/Extreme Pro/Projects/Virtual iMac/models/scenes/frutiger-aero'
X0, X1, YB, YF, H, WALL = -3.5, 3.5, 0.75, -6.0, 3.0, 0.15
SILL, HEAD, KERB = 0.45, 2.75, 0.10
PANO_AT = Vector((0.0, -1.5, 1.4))

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
R = random.Random(7)


def coll(name):
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c


C_ROOM, C_EXT, C_RIG = coll('FA_Room'), coll('FA_Exterior'), coll('FA_Rig')


# ------------------------------------------------------------------ materials
def principled(name, color=(1, 1, 1), rough=0.3, metal=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    b.name = 'BSDF'
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    b.inputs['Coat Weight'].default_value = coat
    return m, nt, b


def noise_mix(nt, b, c1, c2, scale=3.0, detail=6.0, lo=0.35, hi=0.65, coord='Object', rough=None, bump=0.0, bscale=None):
    """Base colour = mix(c1, c2) by a noise texture; optional roughness variation and bump."""
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = scale
    nz.inputs['Detail'].default_value = detail
    nt.links.new(tc.outputs[coord], nz.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = lo
    ramp.color_ramp.elements[0].color = (*c1, 1)
    ramp.color_ramp.elements[1].position = hi
    ramp.color_ramp.elements[1].color = (*c2, 1)
    nt.links.new(nz.outputs['Fac'], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], b.inputs['Base Color'])
    if rough:
        mr = nt.nodes.new('ShaderNodeMapRange')
        mr.inputs[3].default_value, mr.inputs[4].default_value = rough
        nt.links.new(nz.outputs['Fac'], mr.inputs[0])
        nt.links.new(mr.outputs[0], b.inputs['Roughness'])
    if bump:
        n2 = nt.nodes.new('ShaderNodeTexNoise')
        n2.inputs['Scale'].default_value = bscale or scale * 20
        n2.inputs['Detail'].default_value = 4
        nt.links.new(tc.outputs[coord], n2.inputs['Vector'])
        bp = nt.nodes.new('ShaderNodeBump')
        bp.inputs['Strength'].default_value = bump
        bp.inputs['Distance'].default_value = 0.002
        nt.links.new(n2.outputs['Fac'], bp.inputs['Height'])
        nt.links.new(bp.outputs[0], b.inputs['Normal'])
    return nz


def mixc(nt, blend='MIX', fac=None):
    """ShaderNodeMix in RGBA mode; returns (node, A, B, Result) colour sockets."""
    m = nt.nodes.new('ShaderNodeMix')
    m.data_type = 'RGBA'
    m.blend_type = blend
    if fac is not None:
        m.inputs['Factor'].default_value = fac
    A = [x for x in m.inputs if x.name == 'A' and x.type == 'RGBA'][0]
    B = [x for x in m.inputs if x.name == 'B' and x.type == 'RGBA'][0]
    Rs = [x for x in m.outputs if x.type == 'RGBA'][0]
    return m, A, B, Rs


def emissive(name, color, strength):
    m, nt, b = principled(name, color, 0.25)
    b.inputs['Emission Color'].default_value = (*color, 1)
    b.inputs['Emission Strength'].default_value = strength
    return m


def glass_mat(name, color=(0.78, 0.95, 1.0), alpha=0.12, rough=0.02):
    """glTF-friendly blended glass (exported as alphaMode BLEND)."""
    m, nt, b = principled(name, color, rough)
    b.inputs['Alpha'].default_value = alpha
    b.inputs['IOR'].default_value = 1.5
    m.surface_render_method = 'BLENDED'
    m.use_backface_culling = False
    return m


def transmissive(name, color, rough=0.0, ior=1.45, film=0.0):
    """Cycles-only real glass for the exterior."""
    m, nt, b = principled(name, color, rough)
    b.inputs['Transmission Weight'].default_value = 1.0
    b.inputs['IOR'].default_value = ior
    if film:
        b.inputs['Thin Film Thickness'].default_value = film
        b.inputs['Thin Film IOR'].default_value = 1.33
    return m


# interior: real-world materials (Poly Haven CC0 scans where a scan helps, see credits.txt)
ASSETS = ROOT + '/assets'


def img(path, cs='sRGB'):
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = cs
    return im


def box_tex(nt, path, size, cs='sRGB', blend=0.25):
    """Image texture box-projected on Object coords (= world coords in the bake), size = metres per repeat."""
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (1 / size, 1 / size, 1 / size)
    nt.links.new(tc.outputs['Object'], mp.inputs[0])
    ti = nt.nodes.new('ShaderNodeTexImage')
    ti.image = img(path, cs)
    ti.projection = 'BOX'
    ti.projection_blend = blend
    nt.links.new(mp.outputs[0], ti.inputs['Vector'])
    return ti


def bump_from(nt, b, sock, strength, dist=0.001):
    bp = nt.nodes.new('ShaderNodeBump')
    bp.inputs['Strength'].default_value = strength
    bp.inputs['Distance'].default_value = dist
    nt.links.new(sock, bp.inputs['Height'])
    nt.links.new(bp.outputs[0], b.inputs['Normal'])
    return bp


def scan_mat(name, key, size, tint=(1, 1, 1), sat=1.0, gain=1.0, mix_white=0.0, rough=(0.3, 0.8), bump=0.3, base=(1, 1, 1)):
    """Poly Haven scan: tinted/desaturated diffuse, roughness map remapped, bump from the AO/height-ish map."""
    m, nt, b = principled(name, base, 0.5)
    d = box_tex(nt, '%s/tex/%s/%s_diff_2k.jpg' % (ASSETS, key, key), size)
    hs = nt.nodes.new('ShaderNodeHueSaturation')
    hs.inputs['Saturation'].default_value = sat
    hs.inputs['Value'].default_value = gain
    nt.links.new(d.outputs[0], hs.inputs['Color'])
    mx, A, B, Rs = mixc(nt, 'MIX', mix_white)
    nt.links.new(hs.outputs[0], A)
    B.default_value = (*base, 1)
    mt, tA, tB, tR = mixc(nt, 'MULTIPLY', 1.0)
    nt.links.new(Rs, tA)
    tB.default_value = (*tint, 1)
    nt.links.new(tR, b.inputs['Base Color'])
    r = box_tex(nt, '%s/tex/%s/%s_rough_2k.jpg' % (ASSETS, key, key), size, 'Non-Color')
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs[3].default_value, mr.inputs[4].default_value = rough
    nt.links.new(r.outputs[0], mr.inputs[0])
    nt.links.new(mr.outputs[0], b.inputs['Roughness'])
    if bump:
        ao = box_tex(nt, '%s/tex/%s/%s_ao_2k.jpg' % (ASSETS, key, key), size, 'Non-Color')
        bump_from(nt, b, ao.outputs[0], bump, 0.0015)
    return m, nt, b


# floor: large-format honed porcelain in a light warm stone look; veins are per tile (offset by a
# hash of the 0.6 m tile cell) so they break at the joints like real tiles
M_TILE, nt, b = principled('FA_FloorTile', (0.88, 0.88, 0.87), 0.06, coat=0.7)     # glossy white (reflective)
b.inputs['Coat Roughness'].default_value = 0.02
tc = nt.nodes.new('ShaderNodeTexCoord')
cell = nt.nodes.new('ShaderNodeVectorMath'); cell.operation = 'SNAP'; cell.inputs[1].default_value = (0.6, 0.6, 1000.0)
off = nt.nodes.new('ShaderNodeVectorMath'); off.operation = 'ADD'; off.inputs[1].default_value = (0.3, 0.3, 0.0)
nt.links.new(tc.outputs['Object'], off.inputs[0]); nt.links.new(off.outputs[0], cell.inputs[0])
wn = nt.nodes.new('ShaderNodeTexWhiteNoise'); wn.noise_dimensions = '3D'
nt.links.new(cell.outputs[0], wn.inputs['Vector'])
sc = nt.nodes.new('ShaderNodeVectorMath'); sc.operation = 'SCALE'; sc.inputs['Scale'].default_value = 40.0
nt.links.new(wn.outputs['Color'], sc.inputs[0])
pv = nt.nodes.new('ShaderNodeVectorMath'); pv.operation = 'ADD'
nt.links.new(tc.outputs['Object'], pv.inputs[0]); nt.links.new(sc.outputs[0], pv.inputs[1])
dist = nt.nodes.new('ShaderNodeTexNoise'); dist.inputs['Scale'].default_value = 1.4; dist.inputs['Detail'].default_value = 6
nt.links.new(pv.outputs[0], dist.inputs['Vector'])
wv = nt.nodes.new('ShaderNodeTexWave'); wv.wave_type = 'BANDS'; wv.bands_direction = 'DIAGONAL'
wv.inputs['Scale'].default_value = 0.7; wv.inputs['Distortion'].default_value = 14.0
wv.inputs['Detail'].default_value = 8; wv.inputs['Detail Scale'].default_value = 1.6
nt.links.new(pv.outputs[0], wv.inputs['Vector'])
vr = nt.nodes.new('ShaderNodeValToRGB')
vr.color_ramp.elements[0].position = 0.0; vr.color_ramp.elements[0].color = (0.80, 0.80, 0.80, 1)
vr.color_ramp.elements[1].position = 0.05; vr.color_ramp.elements[1].color = (0.88, 0.88, 0.875, 1)
e = vr.color_ramp.elements.new(0.6); e.color = (0.91, 0.91, 0.905, 1)
nt.links.new(wv.outputs['Fac'], vr.inputs[0])
cl, cA, cB, cR = mixc(nt, 'MULTIPLY', 0.12)
nt.links.new(vr.outputs[0], cA)
nt.links.new(dist.outputs['Color'], cB)
nt.links.new(cR, b.inputs['Base Color'])
fine = nt.nodes.new('ShaderNodeTexNoise'); fine.inputs['Scale'].default_value = 900; fine.inputs['Detail'].default_value = 3
nt.links.new(tc.outputs['Object'], fine.inputs['Vector'])
bump_from(nt, b, fine.outputs['Fac'], 0.04, 0.0005)
M_GROUT, nt, b = principled('FA_Grout', (0.55, 0.55, 0.53), 0.85)
noise_mix(nt, b, (0.50, 0.50, 0.48), (0.60, 0.60, 0.58), scale=60, rough=(0.75, 0.95), bump=0.2)
# walls / ceiling: white emulsion over plaster (scan detail kept, colour mostly white)
M_WALL, nt, b = scan_mat('FA_WallWhite', 'white_plaster_02', 1.8, sat=0.0, gain=1.25, mix_white=0.86,
                         rough=(0.78, 0.92), bump=0.12, base=(0.80, 0.80, 0.79))
M_CEIL, nt, b = scan_mat('FA_Ceiling', 'white_plaster_02', 2.4, sat=0.0, gain=1.25, mix_white=0.9,
                         rough=(0.85, 0.95), bump=0.08, base=(0.84, 0.84, 0.835))
# satin white powder-coat / lacquer (frames, sill, pedestal, chair shell)
M_GLOSS, nt, b = principled('FA_GlossWhite', (0.83, 0.835, 0.83), 0.22, coat=0.5)
b.inputs['Coat Roughness'].default_value = 0.1
noise_mix(nt, b, (0.82, 0.825, 0.82), (0.845, 0.85, 0.845), scale=4.0, rough=(0.18, 0.26), bump=0.02, bscale=600)
# anodised / brushed aluminium. Kept non-metallic in the bake on purpose: three.js has no env map
# here, so a metallic surface would render black (the old "ticks" on the ring light).
M_ALU, nt, b = principled('FA_Aluminium', (0.60, 0.61, 0.62), 0.32)
tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping')
mp.inputs['Scale'].default_value = (900, 900, 6)
nt.links.new(tc.outputs['Object'], mp.inputs[0])
nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 1.0; nz.inputs['Detail'].default_value = 4
nt.links.new(mp.outputs[0], nz.inputs['Vector'])
vr = nt.nodes.new('ShaderNodeValToRGB')
vr.color_ramp.elements[0].color = (0.55, 0.56, 0.57, 1); vr.color_ramp.elements[1].color = (0.66, 0.67, 0.68, 1)
nt.links.new(nz.outputs['Fac'], vr.inputs[0]); nt.links.new(vr.outputs[0], b.inputs['Base Color'])
M_CHROME = M_ALU
# egg-chair upholstery and rug: woven linen scan (light blue as photographed)
M_AQUA_FABRIC, nt, b = scan_mat('FA_AquaFabric', 'rough_linen', 0.35, tint=(0.82, 0.95, 0.98), sat=0.9, gain=1.0,
                                rough=(0.8, 1.0), bump=0.35)
b.inputs['Sheen Weight'].default_value = 0.4
M_RUG, nt, b = scan_mat('FA_Rug', 'rough_linen', 0.9, tint=(0.93, 0.93, 0.9), sat=0.12, gain=1.12,
                        rough=(0.9, 1.0), bump=0.6)
b.inputs['Sheen Weight'].default_value = 0.6
M_SOIL, nt, b = principled('FA_Soil', (0.12, 0.08, 0.05), 0.95)
noise_mix(nt, b, (0.07, 0.045, 0.03), (0.2, 0.14, 0.09), scale=80, bump=0.6)
# fishbowl gravel: natural river pebbles (greys, sand, a few dark ones)
M_PEBBLES = []
for k, c_ in enumerate(((0.62, 0.60, 0.56), (0.42, 0.40, 0.37), (0.75, 0.70, 0.60), (0.25, 0.24, 0.23))):
    m_, nt, b = principled('FA_Pebble%d' % k, c_, 0.45, coat=0.3)
    noise_mix(nt, b, tuple(v * 0.82 for v in c_), c_, scale=300, bump=0.3)
    M_PEBBLES.append(m_)
M_FISH, nt, b = principled('FA_Fish', (1.0, 0.45, 0.05), 0.3, coat=0.6)
tc = nt.nodes.new('ShaderNodeTexCoord'); sx = nt.nodes.new('ShaderNodeSeparateXYZ')
nt.links.new(tc.outputs['Object'], sx.inputs[0])
fr = nt.nodes.new('ShaderNodeMapRange'); fr.inputs[1].default_value = -0.012; fr.inputs[2].default_value = 0.014
nt.links.new(sx.outputs['Z'], fr.inputs[0])
frr = nt.nodes.new('ShaderNodeValToRGB')
frr.color_ramp.elements[0].color = (0.95, 0.75, 0.45, 1)
frr.color_ramp.elements[1].color = (0.85, 0.28, 0.02, 1)
nt.links.new(fr.outputs[0], frr.inputs[0]); nt.links.new(frr.outputs[0], b.inputs['Base Color'])
M_FIN, nt, b = principled('FA_FishFin', (0.98, 0.70, 0.42), 0.4)
M_EYE, nt, b = principled('FA_FishEye', (0.01, 0.01, 0.012), 0.05, coat=1.0)
M_LED = emissive('FA_LedAqua', (0.55, 0.90, 1.0), 5.0)
M_RING = emissive('FA_RingLight', (1.0, 0.97, 0.92), 10.0)
M_DIFFUSER, nt, b = principled('FA_Diffuser', (0.97, 0.99, 1.0), 0.3)
M_GLASS = glass_mat('FA_Glass', (0.86, 0.93, 0.93), 0.08, 0.0)
M_BOWL = glass_mat('FA_BowlGlass', (0.90, 0.97, 0.97), 0.10, 0.0)
# clear water with a faint aqua body colour; a little emission keeps it from reading dark in three.js
M_WATER = glass_mat('FA_Water', (0.72, 0.93, 0.95), 0.16, 0.02)
M_WATER.node_tree.nodes['BSDF'].inputs['Emission Color'].default_value = (0.55, 0.85, 0.88, 1)
M_WATER.node_tree.nodes['BSDF'].inputs['Emission Strength'].default_value = 0.35

# aurora screen: emissive image generated by bake.py (numpy); a placeholder procedural here
M_AURORA, nt, b = principled('FA_AuroraScreen', (0.02, 0.15, 0.4), 0.05, coat=1.0)
b.inputs['Emission Color'].default_value = (0.05, 0.4, 0.9, 1)
b.inputs['Emission Strength'].default_value = 3.0


# ------------------------------------------------------------------ mesh helpers
def link(ob, c):
    c.objects.link(ob)
    return ob


def mesh_ob(name, me, c=C_ROOM, atlas=None, mat=None):
    ob = bpy.data.objects.new(name, me)
    link(ob, c)
    if mat:
        me.materials.append(mat)
    if atlas:
        ob['atlas'] = atlas
    return ob


def smooth(ob, angle=35):
    for p in ob.data.polygons:
        p.use_smooth = True
    try:
        ob.data.set_sharp_from_angle(angle=math.radians(angle))
    except Exception:
        pass


def bevel(ob, w, seg=3, angle=40):
    m = ob.modifiers.new('Bevel', 'BEVEL')
    m.width = w
    m.segments = seg
    m.limit_method = 'ANGLE'
    m.angle_limit = math.radians(angle)
    m.harden_normals = False
    return m


def box(name, lo, hi, mat, atlas='Shell', bev=0.01, seg=3, c=C_ROOM):
    """Axis-aligned box from corner lo to corner hi, bevelled."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sz = [hi[i] - lo[i] for i in range(3)]
    ctr = [(hi[i] + lo[i]) / 2 for i in range(3)]
    bmesh.ops.scale(bm, vec=sz, verts=bm.verts)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    ob = mesh_ob(name, me, c, atlas, mat)
    ob.location = ctr
    if bev:
        bevel(ob, min(bev, min(sz) * 0.45), seg)
    smooth(ob)
    return ob


def lathe(name, prof, seg=64, mat=None, atlas='Props', c=C_ROOM, cap_top=True, cap_bot=True):
    """Surface of revolution about local Z from a list of (r, z)."""
    verts, faces = [], []
    n = len(prof)
    for i in range(seg):
        a = 2 * math.pi * i / seg
        for r, z in prof:
            verts.append((r * math.cos(a), r * math.sin(a), z))
    for i in range(seg):
        j = (i + 1) % seg
        for k in range(n - 1):
            faces.append((i * n + k, j * n + k, j * n + k + 1, i * n + k + 1))
    if cap_bot and prof[0][0] > 1e-6:
        faces.append(tuple(i * n for i in reversed(range(seg))))
    if cap_top and prof[-1][0] > 1e-6:
        faces.append(tuple(i * n + n - 1 for i in range(seg)))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.validate()
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    ob = mesh_ob(name, me, c, atlas, mat)
    smooth(ob, 50)
    return ob


def rounded_rect(name, w, h, rad, depth, mat, atlas, c=C_ROOM, seg=10, bev=0.006):
    """Rounded rectangle slab in local XY, extruded along +Z by depth."""
    pts = []
    for cx, cy, a0 in ((w / 2 - rad, h / 2 - rad, 0), (-w / 2 + rad, h / 2 - rad, 90),
                       (-w / 2 + rad, -h / 2 + rad, 180), (w / 2 - rad, -h / 2 + rad, 270)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg)
            pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, 0)) for x, y in pts]
    f = bm.faces.new(vs)
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=(0, 0, depth), verts=[v for v in r['geom'] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    ob = mesh_ob(name, me, c, atlas, mat)
    if bev:
        bevel(ob, bev, 3, 30)
    smooth(ob, 30)
    return ob


def sphere(name, r, loc=(0, 0, 0), mat=None, atlas='Props', c=C_ROOM, seg=48, rings=24, scale=(1, 1, 1)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    ob = mesh_ob(name, me, c, atlas, mat)
    ob.location = loc
    ob.scale = scale
    smooth(ob, 80)
    return ob


def ico(name, r, sub=3, loc=(0, 0, 0), mat=None, atlas=None, c=C_EXT, scale=(1, 1, 1)):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    ob = mesh_ob(name, me, c, atlas, mat)
    ob.location = loc
    ob.scale = scale
    smooth(ob, 80)
    return ob


def torus(name, R_, r, loc, mat, atlas='Shell', c=C_ROOM, seg=128, mseg=20):
    verts, faces = [], []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        for j in range(mseg):
            b_ = 2 * math.pi * j / mseg
            rr = R_ + r * math.cos(b_)
            verts.append((rr * math.cos(a), rr * math.sin(a), r * math.sin(b_)))
    for i in range(seg):
        for j in range(mseg):
            i2, j2 = (i + 1) % seg, (j + 1) % mseg
            faces.append((i * mseg + j, i2 * mseg + j, i2 * mseg + j2, i * mseg + j2))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    ob = mesh_ob(name, me, c, atlas, mat)
    ob.location = loc
    smooth(ob, 80)
    return ob


def boolean(ob, cutter, op='DIFFERENCE'):
    m = ob.modifiers.new('Bool', 'BOOLEAN')
    m.operation = op
    m.object = cutter
    m.solver = 'EXACT'
    cutter.hide_render = True
    cutter.hide_viewport = True
    # boolean before bevel
    while ob.modifiers[0] != m:
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_move_up(modifier=m.name)
    return m


# =================================================================== ROOM
# ---- floor: 0.6 m glossy tiles with real 3 mm grout joints
T, GAP, TH = 0.6, 0.003, 0.012
bm = bmesh.new()
for ix in range(12):
    for iy in range(12):
        cx = -3.3 + ix * T
        cy = 0.6 - iy * T
        r = bmesh.ops.create_cube(bm, size=1.0)
        vs = r['verts']
        bmesh.ops.scale(bm, vec=(T - GAP, T - GAP, TH), verts=vs)
        bmesh.ops.translate(bm, vec=(cx, cy, -TH / 2), verts=vs)
me = bpy.data.meshes.new('FloorTiles')
bm.to_mesh(me); bm.free()
tiles = mesh_ob('FloorTiles', me, C_ROOM, 'Floor', M_TILE)
bevel(tiles, 0.0016, 2)
smooth(tiles)
# grout: strips under the joints (x strips 0.5 mm below the y strips: no coplanar crossings)
bm = bmesh.new()
for k in range(13):
    gx_ = -3.6 + k * T
    r = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.005, 7.24, 0.02), verts=r['verts'])
    bmesh.ops.translate(bm, vec=(gx_, -2.7, -0.014), verts=r['verts'])
    gy_ = 0.9 - k * T
    r = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(7.24, 0.005, 0.02), verts=r['verts'])
    bmesh.ops.translate(bm, vec=(0.0, gy_, -0.0145), verts=r['verts'])
me = bpy.data.meshes.new('FloorGrout'); bm.to_mesh(me); bm.free()
mesh_ob('FloorGrout', me, C_ROOM, 'Floor', M_GROUT)

# ---- walls (overlap the floor below and the ceiling above: no coplanar seams)
box('WallFront', (X0 - WALL, YF - WALL, -0.02), (X1 + WALL, YF, H + 0.02), M_WALL, bev=0.008)
box('WallRight', (X1, YF - WALL, -0.02), (X1 + WALL, YB + WALL, H + 0.02), M_WALL, bev=0.008)
box('WallBackBelow', (X0 - WALL, YB, -0.02), (X1 + WALL, YB + WALL, SILL), M_WALL, bev=0.015)
box('WallBackAbove', (X0 - WALL, YB, HEAD), (X1 + WALL, YB + WALL, H + 0.02), M_WALL, bev=0.025)
box('WallLeftKerb', (X0 - WALL, YF - 0.01, -0.02), (X0, YB + 0.01, KERB), M_WALL, bev=0.02)
# baseboards: thin glossy skirting on the solid walls
box('SkirtingFront', (X0 + 0.02, YF - 0.005, -0.005), (X1 - 0.001, YF + 0.012, 0.08), M_GLOSS, bev=0.004)
box('SkirtingRight', (X1 - 0.012, YF + 0.013, -0.005), (X1 + 0.005, YB - 0.001, 0.08), M_GLOSS, bev=0.004)

# ---- ceiling with a round coffer for the ring lights (real boolean)
ceil = box('Ceiling', (X0 - WALL, YF - WALL, H), (X1 + WALL, YB + WALL, H + 0.12), M_CEIL, bev=0)
bm = bmesh.new()
bmesh.ops.create_cone(bm, cap_ends=True, segments=128, radius1=1.4, radius2=1.4, depth=0.16)
me = bpy.data.meshes.new('CofferCut'); bm.to_mesh(me); bm.free()
cut = mesh_ob('CofferCut', me, C_RIG, None, M_CEIL)
cut.location = (0, -2.0, H)                   # recess 3.00 .. 3.08
boolean(ceil, cut)
bevel(ceil, 0.02, 4, 30)

# perimeter cove soffits (front + right walls) with aqua LED strips on their inner edge
box('SoffitFront', (X0 + 0.001, YF - 0.01, 2.82), (X1 + 0.01, YF + 0.32, H + 0.02), M_WALL, bev=0.02)
box('SoffitRight', (X1 - 0.32, YF + 0.15, 2.8215), (X1 + 0.01, YB + 0.01, H + 0.02), M_WALL, bev=0.02)
box('LedCoveFront', (X0 + 0.02, YF + 0.322, 2.79), (X1 - 0.34, YF + 0.342, 2.818), M_LED, bev=0.008)
box('LedCoveRight', (X1 - 0.342, YF + 0.36, 2.79), (X1 - 0.322, YB - 0.02, 2.818), M_LED, bev=0.008)

# ---- back window: sill ledge, LED strip under its lip, rounded mullions
box('Sill', (X0 - 0.02, YB - 0.15, SILL - 0.02), (X1 + 0.02, YB + 0.05, SILL + 0.025), M_GLOSS, bev=0.012)
box('LedSill', (X0 + 0.04, YB - 0.142, SILL - 0.045), (X1 - 0.04, YB - 0.115, SILL - 0.0215), M_LED, bev=0.008)
for i in (1, 2, 3):
    x = X0 + i * (X1 - X0) / 4
    box('MullionBack_%d' % i, (x - 0.03, YB + 0.03, SILL + 0.01), (x + 0.03, YB + 0.12, HEAD + 0.01), M_ALU, bev=0.026, seg=5)
# head rail of the back window
box('HeadRailBack', (X0 - 0.01, YB - 0.02, HEAD - 0.03), (X1 + 0.01, YB + 0.03, HEAD + 0.004), M_ALU, bev=0.012)

# ---- left glass wall: mullions, corner posts, head rail, LED on the kerb
for i in (1, 2, 3):
    y = YB - i * (YB - YF) / 4
    box('MullionLeft_%d' % i, (X0 - 0.12, y - 0.03, KERB - 0.01), (X0 - 0.03, y + 0.03, H + 0.01), M_ALU, bev=0.026, seg=5)
box('CornerPostBack', (X0 - 0.15, YB - 0.06, -0.01), (X0 + 0.04, YB + 0.13, H + 0.01), M_ALU, bev=0.04, seg=6)
box('CornerPostFront', (X0 - 0.15, YF - 0.13, -0.01), (X0 + 0.04, YF + 0.06, H + 0.01), M_ALU, bev=0.04, seg=6)
box('HeadRailLeft', (X0 - 0.13, YF + 0.05, H - 0.04), (X0 + 0.02, YB - 0.05, H + 0.01), M_ALU, bev=0.015)
box('LedKerb', (X0 + 0.004, YF + 0.08, KERB + 0.001), (X0 + 0.032, YB - 0.08, KERB + 0.022), M_LED, bev=0.008)

# ---- glass panes (exported with blended glass; named Glass*)
def plane(name, corners, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata(corners, [], [(0, 1, 2, 3)])
    me.uv_layers.new(name='UVMap')
    for i, l in enumerate(me.uv_layers[0].data):
        l.uv = ((0, 0), (1, 0), (1, 1), (0, 1))[i]
    ob = mesh_ob(name, me, C_ROOM, None, mat)
    ob['special'] = 'glass'
    return ob


gy = YB + 0.075
plane('GlassBack', [(X0, gy, SILL - 0.01), (X1, gy, SILL - 0.01), (X1, gy, HEAD + 0.01), (X0, gy, HEAD + 0.01)], M_GLASS)
gx = X0 - 0.075
plane('GlassLeft', [(gx, YB + 0.05, KERB - 0.01), (gx, YF - 0.05, KERB - 0.01), (gx, YF - 0.05, H + 0.01), (gx, YB + 0.05, H + 0.01)], M_GLASS)

# ---- double ring light hanging in the coffer
torus('RingLightOuter', 1.1, 0.035, (0, -2.0, 2.985), M_RING)
torus('RingLightInner', 0.6, 0.026, (0, -2.0, 2.99), M_RING)
for _r in ('RingLightOuter', 'RingLightInner'):   # exported with a plain emissive material (no atlas seams)
    bpy.data.objects[_r]['special'] = 'ring'
    del bpy.data.objects[_r]['atlas']

# ---- aurora panel on the right wall: white rounded frame + glossy emissive screen
fr_ = rounded_rect('AuroraFrame', 2.72, 1.54, 0.16, 0.06, M_GLOSS, 'Shell', bev=0.012)
fr_.rotation_euler = (math.radians(90), 0, math.radians(-90))
fr_.location = (X1 + 0.02, -2.4, 1.65)       # back face buried in the wall, front at x = 3.46
scr = rounded_rect('AuroraScreen', 2.56, 1.38, 0.11, 0.03, M_AURORA, None, bev=0.006)
scr.rotation_euler = (math.radians(90), 0, math.radians(-90))
scr.location = (X1 - 0.025, -2.4, 1.65)      # 3.445 .. 3.475: overlaps the frame volume, proud by 1.5 cm
scr['special'] = 'aurora'

# ---- fishbowl on a pedestal, back-right corner
BX, BY = X1 - 0.45, YB - 0.45
ped = lathe('Pedestal', [(0.0, 0.001), (0.27, 0.001), (0.285, 0.012), (0.285, 0.05), (0.26, 0.075), (0.2, 0.11),
                         (0.185, 0.8), (0.21, 0.84), (0.235, 0.87), (0.24, 0.89), (0.23, 0.9), (0.0, 0.9)], 96, M_GLOSS)
ped.location = (BX, BY, 0)
BZ, BR = 1.19, 0.30
bm = bmesh.new()
bmesh.ops.create_uvsphere(bm, u_segments=96, v_segments=48, radius=BR)
for co, no in (((0, 0, BR * math.cos(0.22 * math.pi)), (0, 0, 1)), ((0, 0, 0.901 - BZ), (0, 0, -1))):
    g = bm.verts[:] + bm.edges[:] + bm.faces[:]
    r = bmesh.ops.bisect_plane(bm, geom=g, plane_co=co, plane_no=no, clear_outer=True)
cut_edges = [e for e in bm.edges if e.is_boundary]
bot = [e for e in cut_edges if e.verts[0].co.z < 0]
bmesh.ops.edgeloop_fill(bm, edges=bot)
me = bpy.data.meshes.new('GlassFishbowl'); bm.to_mesh(me); bm.free()
bowl = mesh_ob('GlassFishbowl', me, C_ROOM, None, M_BOWL)
bowl['special'] = 'glass'
bowl.location = (BX, BY, BZ)
sol = bowl.modifiers.new('Solid', 'SOLIDIFY'); sol.thickness = 0.004; sol.offset = -1
smooth(bowl, 60)
# water
WR = 0.291
bm = bmesh.new()
bmesh.ops.create_uvsphere(bm, u_segments=96, v_segments=48, radius=WR)
for co, no in (((0, 0, WR * math.cos(0.32 * math.pi)), (0, 0, 1)), ((0, 0, 0.912 - BZ), (0, 0, -1))):
    g = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=g, plane_co=co, plane_no=no, clear_outer=True)
bnd = [e for e in bm.edges if e.is_boundary]
bmesh.ops.edgeloop_fill(bm, edges=[e for e in bnd if e.verts[0].co.z > 0])
bmesh.ops.edgeloop_fill(bm, edges=[e for e in bm.edges if e.is_boundary])
me = bpy.data.meshes.new('FishbowlWater'); bm.to_mesh(me); bm.free()
water = mesh_ob('FishbowlWater', me, C_ROOM, None, M_WATER)
water['special'] = 'water'
water.location = (BX, BY, BZ)
smooth(water, 60)
for p in water.data.polygons:
    if abs(p.normal.z) > 0.999:
        p.use_smooth = False
# pebbles (one mesh, per-pebble random colour through a face attribute baked away)
pebs = []
for i in range(85):
    a = R.uniform(0, 2 * math.pi)
    d = math.sqrt(R.uniform(0, 1)) * 0.2
    s = R.uniform(0.011, 0.019)
    z = max(0.915 + s * 0.6, BZ - math.sqrt(max(0.0, 0.282 ** 2 - (d + s) ** 2)) + s * 0.8) + R.uniform(0, 0.006)
    p = ico('Peb', s, 2, (BX + d * math.cos(a), BY + d * math.sin(a), z), R.choice(M_PEBBLES), None, C_ROOM,
            (R.uniform(0.9, 1.3), R.uniform(0.8, 1.1), R.uniform(0.55, 0.75)))
    p.rotation_euler = (R.uniform(-0.3, 0.3), R.uniform(-0.3, 0.3), R.uniform(0, 6.3))
    pebs.append(p)

# fish: body + tail + dorsal fin + eyes, origin at the body's centre, swimming along +X
def fish(name, loc, heading):
    parts = []
    body = sphere(name + '_b', 1.0, (0, 0, 0), M_FISH, None, C_ROOM, 32, 16, (0.036, 0.014, 0.022))
    parts.append(body)
    tail = bpy.data.meshes.new(name + '_t')
    tv = [(-0.03, 0, 0), (-0.062, 0, 0.022), (-0.056, 0, 0), (-0.062, 0, -0.022)]
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in tv]
    f = bm.faces.new(vs)
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=(0, 0.003, 0), verts=[v for v in r['geom'] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.translate(bm, vec=(0, -0.0015, 0), verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(tail); bm.free()
    to = mesh_ob(name + '_t', tail, C_ROOM, None, M_FIN)
    bevel(to, 0.0012, 2, 30)
    parts.append(to)
    dv = bpy.data.meshes.new(name + '_d')
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in [(-0.012, 0, 0.017), (0.012, 0, 0.019), (-0.02, 0, 0.032)]]
    f = bm.faces.new(vs)
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=(0, 0.002, 0), verts=[v for v in r['geom'] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.translate(bm, vec=(0, -0.001, 0), verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(dv); bm.free()
    parts.append(mesh_ob(name + '_d', dv, C_ROOM, None, M_FIN))
    for sgn in (1, -1):
        parts.append(sphere(name + '_e', 0.0035, (0.024, sgn * 0.0105, 0.005), M_EYE, None, C_ROOM, 12, 8))
    # apply + join
    for p in parts:
        bpy.context.view_layer.objects.active = p
    for o in bpy.data.objects:
        o.select_set(False)
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for p in parts:
        bpy.context.view_layer.objects.active = p
        for m in list(p.modifiers):
            bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    body.name = name
    body.data.name = name
    body['atlas'] = 'Props'
    body.location = loc
    body.rotation_euler = (0, 0, heading)
    return body


for i, (rr, dz, a) in enumerate(((0.08, -0.06, 0.4), (0.125, -0.005, 2.6), (0.165, 0.045, 4.4))):
    fish('Fish_%d' % (i + 1), (BX + rr * math.cos(a), BY + rr * math.sin(a), BZ + dz), a + math.pi / 2)

# ---- potted plants: Poly Haven CC0 scans (potted_plant_01 / _02), baked into their own 'Plants' atlas
def potted_plant(key, name, x, y, scale, rot, decimate=()):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath='%s/models/%s/%s_2k.gltf' % (ASSETS, key, key))
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        C_ROOM.objects.link(o)
    for o in new:
        if o.type != 'MESH':
            continue
        o.matrix_world = (Matrix.Translation((x, y, 0)) @ Matrix.Rotation(rot, 4, 'Z') @ Matrix.Scale(scale, 4)) @ o.matrix_world
        o.name = '%s_%s' % (name, o.name.replace(key + '_', '').capitalize())
        o['atlas'] = 'Plants'
        if any(k in o.name.lower() for k in decimate):      # hidden soil/pebble detail: 10 % of the faces
            dm = o.modifiers.new('Dec', 'DECIMATE'); dm.ratio = 0.1
        for sl in o.material_slots:
            m = sl.material
            if m is None or m.get('fa_fixed'):
                continue
            m['fa_fixed'] = 1
            m.surface_render_method = 'DITHERED'
            nt_ = m.node_tree
            bs = [n for n in nt_.nodes if n.bl_idname == 'ShaderNodeBsdfPrincipled'][0]
            bs.name = 'BSDF'
            bs.inputs['Alpha'].default_value = 1.0
            for l in list(bs.inputs['Alpha'].links):
                nt_.links.remove(l)
            uvname = o.data.uv_layers[0].name
            for n in [n for n in nt_.nodes if n.bl_idname == 'ShaderNodeTexImage' and not n.inputs['Vector'].links]:
                u = nt_.nodes.new('ShaderNodeUVMap'); u.uv_map = uvname
                nt_.links.new(u.outputs[0], n.inputs['Vector'])
            for n in nt_.nodes:
                if n.bl_idname == 'ShaderNodeNormalMap':
                    n.uv_map = uvname
    for o in new:
        if o.type != 'MESH':
            bpy.data.objects.remove(o)


potted_plant('potted_plant_01', 'PlanterBackLeft', X0 + 0.6, YB - 0.6, 1.2, 0.6, ('pebbles',))
potted_plant('potted_plant_02', 'PlanterFrontRight', X1 - 0.62, YF + 0.65, 1.3, 2.2, ('dirt',))

# ---- ball / egg chair by the left glass, facing the room
CH = Vector((X0 + 0.95, -3.4, 0))
CHR = math.radians(116.6)
cut_no = Vector((0, -1, 0.28)).normalized()


def shell_mesh(name, r, mat, flip=False, plane_off=-0.16):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=96, v_segments=48, radius=r)
    bmesh.ops.scale(bm, vec=(1, 1, 1.12), verts=bm.verts)
    g = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=g, plane_co=cut_no * -plane_off * -1, plane_no=cut_no, clear_outer=True)
    if flip:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = mesh_ob(name, me, C_ROOM, 'Props', mat)
    ob.location = CH + Vector((0, 0, 0.95))
    ob.rotation_euler = (0, 0, CHR)
    smooth(ob, 70)
    return ob


cut_no = Vector((0, -1, 0.28)).normalized()
shell = shell_mesh('EggChairShell', 0.55, M_GLOSS, plane_off=0.18)
s = shell.modifiers.new('Solid', 'SOLIDIFY'); s.thickness = 0.035; s.offset = 1.0; s.use_rim = True
bevel(shell, 0.012, 4, 30)
lin = shell_mesh('EggChairLining', 0.544, M_AQUA_FABRIC, flip=True, plane_off=0.18)
# lining rim sits 6 mm inside the shell rim: shrink it a touch along the cut plane
sl = lin.modifiers.new('Solid', 'SOLIDIFY'); sl.thickness = 0.012; sl.offset = 1.0
seat = lathe('EggChairCushion', [(0.0, 0.0), (0.36, 0.0), (0.4, 0.02), (0.41, 0.05), (0.39, 0.085), (0.34, 0.1), (0.0, 0.1)], 64, M_AQUA_FABRIC)
seat.location = CH + Vector((0, 0, 0.57))
seat.rotation_euler = (0, 0, CHR)
back = sphere('EggChairPillow', 1.0, CH + Vector((0, 0, 0)), M_AQUA_FABRIC, 'Props', C_ROOM, 48, 24, (0.26, 0.09, 0.2))
off = Matrix.Rotation(CHR, 4, 'Z') @ Vector((0, 0.40, 0.98))
back.location = CH + off
back.rotation_euler = (math.radians(-12), 0, CHR)
stem = lathe('EggChairStem', [(0.045, 0.02), (0.04, 0.2), (0.05, 0.36)], 32, M_CHROME)
stem.location = CH
foot = lathe('EggChairFoot', [(0.0, 0.001), (0.33, 0.001), (0.345, 0.008), (0.34, 0.022), (0.3, 0.035), (0.08, 0.05), (0.0, 0.05)], 96, M_GLOSS)
foot.location = CH

# ---- pale aqua oval rug under the table area
rug = lathe('Rug', [(0.0, 0.001), (1.69, 0.001), (1.7, 0.006), (1.692, 0.012), (1.66, 0.013), (0.0, 0.013)], 160, M_RUG)
rug.location = (0, -0.6, 0)
rug.scale = (1, 0.75, 1)

# =================================================================== FRUTIGER AERO OFFICE DECOR (2026-11 rework)
# Everything sits along the walls / in the corners: the table area (x -1.2..1.2, y -0.8..0.8) and the camera
# zone (x -1..2.5, y -5.5..-1.5) stay clear.
#   ceiling island (elliptic annulus round the ring-light coffer, lime edge strips, 8 downlights) + 4 ceiling downlights
#   door on the right wall (white frame, frosted lime glass leaf, chrome bar handle)
#   lime glass leaf-pattern partition fin off the right wall between the aurora panel and the door
#   curved white reception counter in the front-left corner, shrub tree behind it
#   slim white columns, shrub trees in white planters, round white lounge table by the egg chair,
#   glossy lime accent panel on the front wall
M_LIME_LED = emissive('FA_LedLime', (0.55, 1.0, 0.18), 6.0)
M_DOWN = emissive('FA_Downlight', (1.0, 0.98, 0.94), 14.0)
M_LIME_GLOSS, nt, b = principled('FA_LimeGloss', (0.42, 0.82, 0.10), 0.12, coat=1.0)
b.inputs['Coat Roughness'].default_value = 0.03
M_LIME_GLASS = glass_mat('FA_LimeGlass', (0.62, 0.95, 0.42), 0.30, 0.15)
M_LEAF_ETCH = glass_mat('FA_LeafEtch', (0.48, 0.86, 0.20), 0.80, 0.30)
M_DOOR_GLASS = glass_mat('FA_DoorGlass', (0.74, 0.95, 0.62), 0.55, 0.30)
M_PLANTER, nt, b = principled('FA_PlanterWhite', (0.90, 0.905, 0.90), 0.12, coat=0.8)
M_TRUNK, nt, b = principled('FA_Trunk', (0.22, 0.15, 0.09), 0.7)


def ring_loop(cx, cy, rfun, n, z):
    return [(cx + rfun(2 * math.pi * k / n) * math.cos(2 * math.pi * k / n),
             cy + rfun(2 * math.pi * k / n) * math.sin(2 * math.pi * k / n), z) for k in range(n)]


def loft_ring(name, loops, mat, atlas, closed=True, c=C_ROOM):
    """Quads between consecutive closed vertex loops (same count); closed=True also joins last to first."""
    n = len(loops[0])
    verts = [v for lp in loops for v in lp]
    faces = []
    L = len(loops) if closed else len(loops) - 1
    for i in range(L):
        a, b_ = i % len(loops), (i + 1) % len(loops)
        for k in range(n):
            k2 = (k + 1) % n
            faces.append((a * n + k, a * n + k2, b_ * n + k2, b_ * n + k))
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.validate()
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    ob = mesh_ob(name, me, c, atlas, mat)
    smooth(ob, 45)
    return ob


# ---- floating ceiling island: elliptic annulus round the coffer (the ring lights stay visible through the hole)
IC = (0.0, -2.0)
IA, IB, IR = 2.35, 1.72, 1.52          # outer semi-axes (x, y), inner hole radius
IZ0, IZ1 = 2.70, 2.82                  # underside / top (0.18 m below the ceiling: floats)
def ell(t):
    return 1.0 / math.sqrt((math.cos(t) / IA) ** 2 + (math.sin(t) / IB) ** 2)
NI = 160
E = 0.035                              # rounded edge
isl = loft_ring('CeilingIsland', [
    ring_loop(*IC, lambda t: ell(t) - E, NI, IZ1),
    ring_loop(*IC, lambda t: ell(t), NI, IZ1 - E),
    ring_loop(*IC, lambda t: ell(t), NI, IZ0 + E),
    ring_loop(*IC, lambda t: ell(t) - E, NI, IZ0),
    ring_loop(*IC, lambda t: IR + E, NI, IZ0),
    ring_loop(*IC, lambda t: IR, NI, IZ0 + E),
    ring_loop(*IC, lambda t: IR, NI, IZ1 - E),
    ring_loop(*IC, lambda t: IR + E, NI, IZ1)], M_GLOSS, 'Shell')
# lime edge strips (emissive bands round the lower outer and inner edges)
loft_ring('CeilingIslandLimeOuter', [ring_loop(*IC, lambda t: ell(t) + 0.004, NI, IZ0 + 0.012),
                                     ring_loop(*IC, lambda t: ell(t) + 0.004, NI, IZ0 + 0.040),
                                     ring_loop(*IC, lambda t: ell(t) - 0.002, NI, IZ0 + 0.040),
                                     ring_loop(*IC, lambda t: ell(t) - 0.002, NI, IZ0 + 0.012)], M_LIME_LED, 'Props')
loft_ring('CeilingIslandLimeInner', [ring_loop(*IC, lambda t: IR - 0.004, NI, IZ0 + 0.012),
                                     ring_loop(*IC, lambda t: IR - 0.004, NI, IZ0 + 0.040),
                                     ring_loop(*IC, lambda t: IR + 0.002, NI, IZ0 + 0.040),
                                     ring_loop(*IC, lambda t: IR + 0.002, NI, IZ0 + 0.012)], M_LIME_LED, 'Props')
# hanger rods
for k in range(4):
    t = math.radians(45 + 90 * k)
    rr = (ell(t) + IR) / 2
    rod = lathe('CeilingIslandRod%d' % k, [(0.008, 0.0), (0.008, H - IZ1 + 0.01)], 12, M_ALU)
    rod.location = (IC[0] + rr * math.cos(t), IC[1] + rr * math.sin(t), IZ1 - 0.005)


def downlight(name, x, y, z, r=0.055):
    trim = lathe(name + 'Trim', [(r - 0.006, 0.0), (r + 0.02, 0.0), (r + 0.022, -0.006), (r - 0.004, -0.008)], 48, M_ALU)
    trim.location = (x, y, z)
    disc = lathe(name, [(0.0, -0.004), (r, -0.004)], 48, M_DOWN)
    disc.location = (x, y, z)
    return disc


for k in range(8):
    t = 2 * math.pi * k / 8 + math.pi / 8
    rr = (ell(t) + IR) / 2
    downlight('IslandDownlight%d' % k, IC[0] + rr * math.cos(t), IC[1] + rr * math.sin(t), IZ0 - 0.001)
for k, (x, y) in enumerate(((-2.65, -5.0), (2.55, -5.0), (-2.65, 0.05), (2.3, 0.05))):
    downlight('CeilingDownlight%d' % k, x, y, H - 0.001, 0.06)

# ---- door on the right wall (front end): white frame, frosted lime glass leaf, chrome bar handle
DY0, DY1, DH = -5.42, -4.42, 2.22
box('DoorFrameFront', (X1 - 0.05, DY0 - 0.07, -0.005), (X1 + 0.005, DY0, DH + 0.07), M_GLOSS, 'Props', bev=0.012)
box('DoorFrameBack', (X1 - 0.05, DY1, -0.005), (X1 + 0.005, DY1 + 0.07, DH + 0.07), M_GLOSS, 'Props', bev=0.012)
box('DoorFrameHead', (X1 - 0.05, DY0 - 0.07, DH), (X1 + 0.005, DY1 + 0.07, DH + 0.07), M_GLOSS, 'Props', bev=0.012)
box('DoorRecess', (X1 - 0.004, DY0, 0.0), (X1 + 0.002, DY1, DH), M_GLOSS, 'Props', bev=0.0)   # backing behind the glass
box('DoorRailTop', (X1 - 0.042, DY0 + 0.005, DH - 0.11), (X1 - 0.012, DY1 - 0.005, DH - 0.005), M_GLOSS, 'Props', bev=0.006)
box('DoorRailBottom', (X1 - 0.042, DY0 + 0.005, 0.01), (X1 - 0.012, DY1 - 0.005, 0.16), M_GLOSS, 'Props', bev=0.006)
box('DoorStileFront', (X1 - 0.042, DY0 + 0.005, 0.01), (X1 - 0.012, DY0 + 0.06, DH - 0.005), M_GLOSS, 'Props', bev=0.006)
box('DoorStileBack', (X1 - 0.042, DY1 - 0.06, 0.01), (X1 - 0.012, DY1 - 0.005, DH - 0.005), M_GLOSS, 'Props', bev=0.006)
dg = box('GlassDoor', (X1 - 0.032, DY0 + 0.06, 0.16), (X1 - 0.022, DY1 - 0.06, DH - 0.11), M_DOOR_GLASS, None, bev=0.0)
dg['special'] = 'glass'
hb = lathe('DoorHandle', [(0.0, 0.0), (0.014, 0.0), (0.014, 0.62), (0.0, 0.62)], 24, M_ALU)
hb.location = (X1 - 0.11, DY1 - 0.13, 0.72)
for k, z in enumerate((0.78, 1.28)):
    box('DoorHandleStandoff%d' % k, (X1 - 0.11, DY1 - 0.14, z - 0.01), (X1 - 0.04, DY1 - 0.12, z + 0.01), M_ALU, 'Props', bev=0.004)

# ---- lime glass partition fin off the right wall (between the aurora panel and the door), leaf / vine etch
PY_, PX0, PX1, PH = -3.97, 2.58, X1 - 0.01, 2.30
box('PartitionPost', (PX0 - 0.03, PY_ - 0.03, 0.0), (PX0 + 0.03, PY_ + 0.03, PH + 0.06), M_GLOSS, 'Props', bev=0.025, seg=5)
box('PartitionWallStrip', (PX1 - 0.04, PY_ - 0.03, 0.0), (PX1 + 0.01, PY_ + 0.03, PH + 0.06), M_GLOSS, 'Props', bev=0.01)
box('PartitionRailTop', (PX0, PY_ - 0.022, PH), (PX1, PY_ + 0.022, PH + 0.06), M_GLOSS, 'Props', bev=0.01)
box('PartitionRailBottom', (PX0, PY_ - 0.022, 0.0), (PX1, PY_ + 0.022, 0.07), M_GLOSS, 'Props', bev=0.01)
pg = box('GlassPartition', (PX0 + 0.03, PY_ - 0.006, 0.07), (PX1 - 0.04, PY_ + 0.006, PH), M_LIME_GLASS, None, bev=0.0)
pg['special'] = 'glass'
lv, lf_ = [], []
for side in (-1, 1):
    yy = PY_ + side * 0.0075
    for vine in range(3):
        ph0 = vine * 2.1
        for j in range(26):
            t = j / 25.0
            z = 0.15 + t * (PH - 0.25)
            xc = PX0 + 0.08 + (PX1 - PX0 - 0.2) * (0.5 + 0.38 * math.sin(t * 7.0 + ph0) * (0.6 + 0.4 * math.sin(vine + t * 3)))
            if xc < PX0 + 0.06 or xc > PX1 - 0.07:
                continue
            ang = (1 if j % 2 else -1) * math.radians(50) + math.cos(t * 7.0 + ph0) * 0.6
            sz = 0.055 + 0.03 * math.sin(j * 1.7 + vine)
            base = len(lv)
            for k in range(10):           # leaf: pointed ellipse
                a = 2 * math.pi * k / 10
                u, w = sz * math.cos(a), 0.42 * sz * math.sin(a) * (1 - 0.35 * math.cos(a))
                lv.append((xc + u * math.cos(ang) - w * math.sin(ang), yy, z + u * math.sin(ang) + w * math.cos(ang)))
            lf_.append(tuple(range(base, base + 10)))
me = bpy.data.meshes.new('GlassPartitionLeaves'); me.from_pydata(lv, [], lf_); me.validate()
pl = mesh_ob('GlassPartitionLeaves', me, C_ROOM, None, M_LEAF_ETCH)
pl['special'] = 'glass'


# ---- curved white reception counter in the front-left corner (quarter ring round the corner)
def arc_solid(name, cx, cy, r0, r1, a0, a1, z0, z1, mat, atlas, n=64, bev=0.02):
    loops = []
    for (r, z) in ((r0, z0), (r1, z0), (r1, z1), (r0, z1)):
        loops.append([(cx + r * math.cos(a0 + (a1 - a0) * k / (n - 1)), cy + r * math.sin(a0 + (a1 - a0) * k / (n - 1)), z) for k in range(n)])
    verts = [v for lp in loops for v in lp]
    faces = []
    for i in range(4):
        a, b_ = i, (i + 1) % 4
        for k in range(n - 1):
            faces.append((a * n + k, a * n + k + 1, b_ * n + k + 1, b_ * n + k))
    faces.append(tuple(i * n for i in range(4)))
    faces.append(tuple(i * n + n - 1 for i in reversed(range(4))))
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.validate()
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    ob = mesh_ob(name, me, C_ROOM, atlas, mat)
    if bev:
        bevel(ob, bev, 4, 30)
    smooth(ob, 30)
    return ob


KC = (X0, YF)                       # corner
ka0, ka1 = math.radians(2), math.radians(86)
arc_solid('CounterBody', *KC, 1.38, 1.80, ka0, ka1, 0.0, 1.02, M_GLOSS, 'Props', bev=0.03)
arc_solid('CounterTop', *KC, 1.30, 1.90, ka0 - 0.02, ka1 + 0.02, 1.02, 1.07, M_GLOSS, 'Props', bev=0.015)
arc_solid('CounterDesk', *KC, 1.05, 1.40, ka0 + 0.02, ka1 - 0.02, 0.72, 0.755, M_GLOSS, 'Props', bev=0.01)
arc_solid('CounterLimeStrip', *KC, 1.805, 1.815, ka0 + 0.01, ka1 - 0.01, 0.86, 0.885, M_LIME_LED, 'Props', bev=0.0)
arc_solid('CounterKick', *KC, 1.40, 1.76, ka0 + 0.01, ka1 - 0.01, -0.001, 0.06, M_LIME_GLOSS, 'Props', bev=0.005)


# ---- standard trees in white planters (Poly Haven CC0 shrub scan as the canopy on a modelled trunk)
def tree_planter(name, key, x, y, height, rot):
    pl_ = lathe(name + 'Pot', [(0.0, 0.0), (0.17, 0.0), (0.2, 0.02), (0.27, 0.35), (0.28, 0.52), (0.265, 0.55), (0.24, 0.55),
                               (0.235, 0.50), (0.0, 0.50)], 64, M_PLANTER)
    pl_.location = (x, y, 0)
    soil = lathe(name + 'Soil', [(0.0, 0.0), (0.238, 0.0)], 48, M_SOIL)
    soil.location = (x, y, 0.505)
    before = set(bpy.data.objects)
    import glob
    bpy.ops.import_scene.gltf(filepath=glob.glob('%s/models/%s/*.gltf' % (ASSETS, key))[0])
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == 'MESH']
    bpy.context.view_layer.update()
    for o in meshes:                       # bake the import transform (parent empties) into the mesh first
        mw = o.matrix_world.copy()
        o.parent = None
        o.data.transform(mw)
        o.matrix_world = Matrix.Identity(4)
    for o in new:
        for c in list(o.users_collection):
            c.objects.unlink(o)
    for o in new:
        if o.type != 'MESH':
            bpy.data.objects.remove(o)
    # the scan file holds several shrub variants side by side: keep the biggest one only
    meshes.sort(key=lambda o: -len(o.data.polygons))
    for o in meshes[1:]:
        bpy.data.objects.remove(o)
    meshes = meshes[:1]
    from mathutils import Vector as V_
    mn = V_((1e9, 1e9, 1e9)); mx = V_((-1e9, -1e9, -1e9))
    for o in meshes:                       # (bound_box is stale after data.transform: use the vertices)
        for v_ in o.data.vertices:
            w = v_.co
            mn = V_((min(mn.x, w.x), min(mn.y, w.y), min(mn.z, w.z))); mx = V_((max(mx.x, w.x), max(mx.y, w.y), max(mx.z, w.z)))
    s_ = height / max(mx.z - mn.z, 1e-3)
    for i, o in enumerate(meshes):
        C_ROOM.objects.link(o)
        o.matrix_world = (Matrix.Translation((x, y, 0.5)) @ Matrix.Rotation(rot, 4, 'Z') @ Matrix.Scale(s_, 4)
                          @ Matrix.Translation((-(mn.x + mx.x) / 2, -(mn.y + mx.y) / 2, -mn.z))) @ o.matrix_world
        o.name = '%s_Leaves%d' % (name, i)
        o['atlas'] = 'Plants'
        # exact fit from the vertices: canopy at most 1.1 m across, centred on the pot, standing on the soil
        import numpy as _np
        co_ = _np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get('co', co_); co_ = co_.reshape(-1, 3)
        M_ = _np.array(o.matrix_world); wv_ = co_ @ M_[:3, :3].T + M_[:3, 3]
        lo_, hi_ = wv_.min(0), wv_.max(0)
        k_ = min(1.0, 1.1 / max(hi_[0] - lo_[0], hi_[1] - lo_[1]))
        ctr_ = Vector(((lo_[0] + hi_[0]) / 2, (lo_[1] + hi_[1]) / 2, lo_[2]))
        o.matrix_world = Matrix.Translation(Vector((x, y, 1.08))) @ Matrix.Scale(k_, 4) @ Matrix.Translation(-ctr_) @ o.matrix_world
    # standard (lollipop) tree: slim trunk from the soil up into the canopy
    tk = lathe(name + 'Trunk', [(0.0, 0.0), (0.03, 0.0), (0.022, 0.62), (0.012, 0.75), (0.0, 0.75)], 16, M_TRUNK)
    tk.location = (x, y, 0.5)
        for sl in o.material_slots:
            if sl.material:
                sl.material.surface_render_method = 'DITHERED'


tree_planter('TreeBackRight', 'shrub_04', X1 - 0.52, -0.42, 1.55, 0.4)
tree_planter('TreeFrontLeft', 'shrub_04', X0 + 0.55, YF + 0.55, 1.6, 1.9)

# ---- slim white round columns near the walls
for k, (x, y) in enumerate(((X0 + 0.38, -1.75), (X1 - 0.30, -0.98))):
    col = lathe('Column%d' % k, [(0.0, 0.0), (0.11, 0.0), (0.11, 0.05), (0.075, 0.08), (0.075, H - 0.08), (0.11, H - 0.05),
                                 (0.11, H + 0.005), (0.0, H + 0.005)], 48, M_GLOSS)
    col.location = (x, y, 0)
    lr = lathe('ColumnLime%d' % k, [(0.0765, 0.0), (0.0765, 0.03)], 48, M_LIME_LED, cap_top=False, cap_bot=False)
    lr.location = (x, y, 1.9)

# ---- round white lounge table by the egg chair
lt = lathe('LoungeTable', [(0.0, 0.0), (0.24, 0.0), (0.25, 0.012), (0.22, 0.03), (0.05, 0.09), (0.035, 0.42), (0.06, 0.46),
                           (0.30, 0.47), (0.31, 0.49), (0.30, 0.505), (0.0, 0.505)], 72, M_GLOSS)
lt.location = (-1.80, -4.15, 0)

# ---- glossy lime accent panel on the front wall (behind the camera) with a white frame and a soft wave
af = rounded_rect('AccentPanelFrame', 3.06, 1.46, 0.2, 0.03, M_GLOSS, 'Shell', bev=0.01)
af.rotation_euler = (math.radians(-90), 0, 0); af.location = (0.8, YF - 0.01, 1.55)
ap = rounded_rect('AccentPanel', 2.94, 1.34, 0.16, 0.035, M_LIME_GLOSS, 'Props', bev=0.008)
ap.rotation_euler = (math.radians(-90), 0, 0); ap.location = (0.8, YF - 0.005, 1.55)
for k in range(3):                     # glossy white wave ribbons across the panel
    pts = []
    for j in range(60):
        u = j / 59.0
        pts.append((-1.40 + 2.8 * u, 0.25 * math.sin(u * 5.0 + k * 0.7) - 0.25 + k * 0.17))
    vs, fs = [], []
    for j, (u, v) in enumerate(pts):
        w = 0.012 + 0.018 * math.sin(math.pi * j / 59.0)
        vs += [(0.8 + u, YF + 0.0315, 1.55 + v - w), (0.8 + u, YF + 0.0315, 1.55 + v + w)]
        if j:
            fs.append((2 * j - 2, 2 * j, 2 * j + 1, 2 * j - 1))
    me = bpy.data.meshes.new('AccentWave%d' % k); me.from_pydata(vs, [], fs); me.validate()
    wo = mesh_ob('AccentWave%d' % k, me, C_ROOM, 'Props', M_GLOSS)
    bmw_ = bmesh.new(); bmw_.from_mesh(me)                 # face +Y (into the room), 2 mm thick
    for f in bmw_.faces:
        if f.normal.y < 0:
            f.normal_flip()
    bmw_.to_mesh(me); bmw_.free()
    so_ = wo.modifiers.new('Solid', 'SOLIDIFY'); so_.thickness = 0.002; so_.offset = 1.0

# =================================================================== EXTERIOR
exec(open(ROOT + '/scripts/exterior.py').read())

pc = bpy.data.cameras.new('FA_PanoCam')
pc.type = 'PANO'
pc.panorama_type = 'EQUIRECTANGULAR'
pc.clip_start = 0.05
pc.clip_end = 9000
pcam = bpy.data.objects.new('FA_PanoCam', pc)
C_RIG.objects.link(pcam)
pcam.location = PANO_AT
pcam.rotation_euler = (math.radians(90), 0, 0)     # +Y (back window) at u = 0.5, +X at u = 0.75


def look_cam(name, loc, tgt, lens=22):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = 0.05
    cd.clip_end = 6000
    co = bpy.data.objects.new(name, cd)
    C_RIG.objects.link(co)
    co.location = loc
    co.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return co


# three (1.5, 1.5, 5.2) -> (-0.5, 1.2, -1)   ==   Blender (1.5, -5.2, 1.5) -> (-0.5, 1.0, 1.2)
look_cam('FA_CamMain', (1.5, -5.2, 1.5), (-0.5, 1.0, 1.2))
look_cam('FA_CamLeft', (2.8, -4.5, 1.6), (-3.5, -0.5, 1.3))
look_cam('FA_CamClose', (1.6, -2.4, 1.4), (0.0, 0.0, 1.0))
# three (-0.5, 1.5, 1.0) -> (3.5, 1.2, 4.5): the right wall / front corner (door, partition, counter side)
look_cam('FA_CamRight', (-0.5, -1.0, 1.5), (3.5, -4.5, 1.2))
scene.camera = bpy.data.objects['FA_CamMain']

# ---- apply all modifiers on room meshes (bake joins evaluated geometry)
dg = bpy.context.evaluated_depsgraph_get()
for ob in list(C_ROOM.objects):
    if ob.type != 'MESH' or not ob.modifiers:
        continue
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    me.name = ob.name
    if old.users == 0:
        bpy.data.meshes.remove(old)
# pebbles -> one mesh (keeps per-pebble random colour by baking it; object random is per object)
for o in bpy.data.objects:
    o.select_set(False)
for p in pebs:
    p.select_set(True)
bpy.context.view_layer.objects.active = pebs[0]
bpy.ops.object.join()
pebs[0].name = 'FishbowlPebbles'
pebs[0]['atlas'] = 'Props'
# delete faces nobody inside the room can see (frees atlas space, keeps the lightmap exposure honest)
for ob in list(C_ROOM.objects):
    if ob.type != 'MESH' or ob.get('atlas') not in ('Shell', 'Floor'):
        continue
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bm.transform(ob.matrix_world)
    dead = []
    for f in bm.faces:
        n, c = f.normal, f.calc_center_median()
        if (n.z > 0.9 and c.z > 3.005) or (n.z < -0.9 and c.z < -0.0005) or \
           (abs(n.x) > 0.9 and (c.x > 3.6 or c.x < -3.6) and n.x * c.x > 0) or \
           (abs(n.y) > 0.9 and (c.y > 0.86 or c.y < -6.1) and n.y * (c.y + 2.6) > 0):
            dead.append(f)
    bmesh.ops.delete(bm, geom=dead, context='FACES')
    bm.transform(ob.matrix_world.inverted())
    bm.to_mesh(ob.data); bm.free()
# delete the boolean cutter
bpy.data.objects.remove(bpy.data.objects['CofferCut'])

scene.render.engine = 'CYCLES'
bpy.ops.wm.save_as_mainfile(filepath=ROOT + '/frutiger-aero.blend', compress=True)
print('BUILD OK', len(C_ROOM.objects), 'room objects', len(C_EXT.objects), 'exterior objects')
