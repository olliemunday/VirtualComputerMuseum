"""Frutiger Aero exterior: a modelled 3D landscape (exec'd by build.py, shares its namespace).

Collections
  FA_Near      near zone (inside the 38 m sky dome), exported to the GLB: TerrainNear_Inner/_Outer,
               Water_Lake, instanced grass/flowers (Empty 'Near<proto>' + linked duplicates), shrubs,
               rocks, one tree. Each object carries ob['near'] = terrain / veg / water.
  FA_Exterior  far zone, rendered into the panorama only: TerrainFar, LakeBody, scattered grass /
               flowers / trees / shrubs (geometry-nodes instances of the Poly Haven CC0 models),
               towers, skybridge, biodome, wind turbines, volumetric cumulus.
  FA_Assets    the imported CC0 prototypes (excluded from the view layer; instanced from).
Light: physical sky (FA_Sky, multiple scattering, sun disc off) + sun lamp FA_Sun (same direction). The visible sun
is a camera/glossy-only glow lobe in the world shader (no light added), so it follows SUN_DIR.
Look (stage-1 rework 2026-11): Frutiger Aero day - cobalt sky, bright white cumulus, lime meadow full of dandelions,
blue glass skyline under a giant transparent bubble dome.
All geometry shares one height field terrain_h(), so the near zone and the panorama meet exactly.
"""
import numpy as np

C_NEAR = coll('FA_Near')
C_ASSETS = coll('FA_Assets')
bpy.context.view_layer.layer_collection.children['FA_Assets'].exclude = True
NP = np.random.default_rng(11)
PX, PY = PANO_AT.x, PANO_AT.y
R_NEAR = 37.3                     # near-zone radius round the pano point (dome r = 38)
WATER_Z = -5.6                    # the room stands on a meadow bluff above the lake
ROOM_RECT = (-3.625, 3.625, -6.125, 0.875)
SUN_EL = math.radians(32.0)
# azimuth from +X towards +Y. +Y = out of the back window (ahead of the main camera), -X = out of the left glass:
# 122 deg puts the sun ahead-left, in the back-glass / left-glass corner of the main view (three dir ~(-0.45, 0.53, -0.72)).
SUN_AZ = math.radians(122.0)
SUN_DIR = Vector((math.cos(SUN_AZ) * math.cos(SUN_EL), math.sin(SUN_AZ) * math.cos(SUN_EL), math.sin(SUN_EL)))
TEXD = ASSETS + '/tex'


# ------------------------------------------------------------------ height field
def _waves(seed, n, kmin, kmax):
    r = np.random.default_rng(seed)
    a = r.uniform(0, 2 * np.pi, n)
    k = np.exp(r.uniform(np.log(kmin), np.log(kmax), n))
    return np.stack([np.cos(a) * k, np.sin(a) * k, r.uniform(0, 2 * np.pi, n), 1.0 / np.sqrt(k)], 1)


W_SMALL, W_MED, W_BIG = _waves(1, 24, 1 / 9.0, 1 / 3.0), _waves(2, 24, 1 / 70.0, 1 / 18.0), _waves(3, 24, 1 / 900.0, 1 / 180.0)


def fbm(x, y, W):
    s = np.zeros_like(x)
    for kx, ky, ph, a in W:
        s += a * np.sin(kx * x + ky * y + ph)
    return s / np.sum(W[:, 3]) * 1.6


def smooth01(e0, e1, v):
    t = np.clip((v - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def room_dist(x, y):
    x0, x1, y0, y1 = ROOM_RECT
    dx = np.maximum(np.maximum(x0 - x, 0), x - x1)
    dy = np.maximum(np.maximum(y0 - y, 0), y - y1)
    return np.hypot(dx, dy)


def shore_y(x):
    return 19.0 + 3.5 * np.sin(x / 23.0 + 0.4) + 2.0 * np.sin(x / 8.5 + 1.0) + 0.00012 * x * x


def lake_factor(x, y):
    far = 430.0 + 50 * np.sin(x / 160.0) + 25 * np.sin(x / 61.0)
    lf = smooth01(shore_y(x), shore_y(x) + 9.0, y) * (1 - smooth01(far - 25, far, y))
    lf *= smooth01(-330.0, -230.0, x) * (1 - smooth01(1150.0, 1350.0, x))
    return lf


def terrain_h(x, y):
    x = np.asarray(x, dtype=np.float64); y = np.asarray(y, dtype=np.float64)
    d = room_dist(x, y)
    r = np.hypot(x - PX, y - PY)
    near = smooth01(1.5, 30.0, d)
    h = -0.015 + near * (0.10 * fbm(x, y, W_SMALL) + 0.5 * fbm(x, y, W_MED) + 0.25)
    h -= 6.3 * smooth01(1.0, 24.0, y - ROOM_RECT[3]) * smooth01(-260.0, -150.0, x)   # meadow falls to the lake
    h += smooth01(25.0, 140.0, r) * (3.0 * fbm(x, y, W_MED) + 9.0 * (fbm(x, y, W_BIG) + 0.6))
    # big hills: the ridge to the left (turbines) and the hills behind the far shore (towers)
    h += 75.0 * smooth01(160.0, 900.0, -x) * (0.65 + 0.35 * fbm(x * 0.7, y * 0.7, W_BIG))
    h += 55.0 * smooth01(520.0, 1500.0, y) * (0.6 + 0.4 * fbm(y * 0.8, x * 0.8, W_BIG))
    lf = lake_factor(x, y)
    bed = WATER_Z - 0.35 - 3.0 * smooth01(0.0, 1.0, lf)
    return h * (1 - lf) + bed * lf


# ------------------------------------------------------------------ terrain mesh (one tensor grid, split near / far)
def axis_lines(lo_anchor, hi_anchor, inner_step, s0, growth, extent):
    inner = list(np.arange(lo_anchor, hi_anchor + 1e-6, inner_step))
    up, s, v = [], s0, hi_anchor
    while v < extent:
        v += s; s *= growth; up.append(v)
    dn, s, v = [], s0, lo_anchor
    while v > -extent:
        v -= s; s *= growth; dn.append(v)
    return np.array(dn[::-1] + inner + up)


GX = axis_lines(ROOM_RECT[0], ROOM_RECT[1], 0.25, 0.25, 1.045, 3400.0)
GY = axis_lines(ROOM_RECT[2], ROOM_RECT[3], 0.25, 0.25, 1.045, 3400.0)
XX, YY = np.meshgrid(GX, GY)
ZZ = terrain_h(XX, YY)
nx_, ny_ = len(GX), len(GY)
vid = np.arange(nx_ * ny_).reshape(ny_, nx_)
quads = np.stack([vid[:-1, :-1], vid[:-1, 1:], vid[1:, 1:], vid[1:, :-1]], -1).reshape(-1, 4)
cx = (XX[:-1, :-1] + XX[1:, 1:]).ravel() / 2
cy = (YY[:-1, :-1] + YY[1:, 1:]).ravel() / 2
in_room = (cx > ROOM_RECT[0]) & (cx < ROOM_RECT[1]) & (cy > ROOM_RECT[2]) & (cy < ROOM_RECT[3])
cr = np.hypot(cx - PX, cy - PY)
# near zone: only what the glass walls can see (the left glass looks at -X, the back window at +Y)
corner_r = np.max(np.hypot(XX[:-1, :-1].ravel() - PX, YY[:-1, :-1].ravel() - PY))
qr = np.max(np.stack([np.hypot(XX.ravel()[quads[:, k]] - PX, YY.ravel()[quads[:, k]] - PY) for k in range(4)], 1), 1)
is_near = (~in_room) & (qr < R_NEAR) & ((cx < ROOM_RECT[0]) | (cy > ROOM_RECT[3]))
INNER = (-16.0, 12.0, -14.0, 14.0)           # 28 x 28 m high-res bake rect
is_inner = is_near & (cx > INNER[0]) & (cx < INNER[1]) & (cy > INNER[2]) & (cy < INNER[3])
verts_all = np.stack([XX.ravel(), YY.ravel(), ZZ.ravel()], 1)


def mesh_from(name, sel, c):
    q = quads[sel]
    used = np.unique(q)
    remap = -np.ones(len(verts_all), dtype=np.int64); remap[used] = np.arange(len(used))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts_all[used].tolist(), [], remap[q].tolist())
    for p in me.polygons:
        p.use_smooth = True
    ob = mesh_ob(name, me, c)
    return ob


# ---- terrain material (Cycles): meadow grass scan + hue patches, sandy shore, aerial grass far away
def tex_file(key, kind):
    import glob
    f = glob.glob('%s/%s/%s_%s_*' % (TEXD, key, key, kind))
    return f[0] if f else None


def planar_img(nt, path, size, cs='sRGB'):
    tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (1 / size, 1 / size, 1 / size)
    nt.links.new(tc.outputs['Object'], mp.inputs[0])
    ti = nt.nodes.new('ShaderNodeTexImage'); ti.image = img(path, cs)
    nt.links.new(mp.outputs[0], ti.inputs['Vector'])
    return ti


def haze(m, dist=9000.0, col=None):
    """Aerial perspective on camera rays: mix towards the horizon sky by ray length."""
    col = col or HAZE_COL
    nt = m.node_tree
    out = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'][0]
    if not out.inputs[0].links:
        return
    src = out.inputs[0].links[0].from_socket
    lp = nt.nodes.new('ShaderNodeLightPath')
    ex = nt.nodes.new('ShaderNodeMath'); ex.operation = 'MULTIPLY'; ex.inputs[1].default_value = -1.0 / dist
    nt.links.new(lp.outputs['Ray Length'], ex.inputs[0])
    ep = nt.nodes.new('ShaderNodeMath'); ep.operation = 'EXPONENT'; nt.links.new(ex.outputs[0], ep.inputs[0])
    fa = nt.nodes.new('ShaderNodeMath'); fa.operation = 'SUBTRACT'; fa.inputs[0].default_value = 1.0
    nt.links.new(ep.outputs[0], fa.inputs[1])
    cm = nt.nodes.new('ShaderNodeMath'); cm.operation = 'MULTIPLY'
    nt.links.new(fa.outputs[0], cm.inputs[0]); nt.links.new(lp.outputs['Is Camera Ray'], cm.inputs[1])
    em = nt.nodes.new('ShaderNodeEmission'); em.inputs[0].default_value = (*col, 1); em.inputs[1].default_value = HAZE_LEVEL
    mx = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(cm.outputs[0], mx.inputs[0]); nt.links.new(src, mx.inputs[1]); nt.links.new(em.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs[0])


HAZE_LEVEL = 1.0      # matched by hand to the horizon sky radiance (render a test pano, compare the horizon)
HAZE_COL = (0.62, 0.78, 1.0)
SKY_ALT, SKY_AIR, SKY_AEROSOL, SKY_OZONE = 1500.0, 1.0, 0.12, 3.0
SUN_GLOW = ((60000.0, 80.0), (3000.0, 14.0), (300.0, 3.0), (40.0, 0.8), (6.0, 0.25))   # (cos-power, strength): disc, halo, glow, sky

M_GROUND, nt, b = principled('FA_Ground', (0.2, 0.35, 0.1), 0.85)
g1 = planar_img(nt, tex_file('leafy_grass', 'diff'), 1.6)
g2 = planar_img(nt, tex_file('aerial_grass_rock', 'diff'), 24.0)
sd = planar_img(nt, tex_file('coast_sand_02', 'diff'), 2.5)
# the leafy_grass scan is tan leaf litter (avg sRGB 0.59 / 0.52 / 0.35): keep only its luminance as detail and
# colour it lime with the patch ramp below (no brown near the room)
hs = nt.nodes.new('ShaderNodeHueSaturation'); hs.inputs['Saturation'].default_value = 0.0; hs.inputs['Value'].default_value = 3.6
nt.links.new(g1.outputs[0], hs.inputs['Color'])
# lush / sun-bleached patches
tc = nt.nodes.new('ShaderNodeTexCoord')
pn = nt.nodes.new('ShaderNodeTexNoise'); pn.inputs['Scale'].default_value = 0.06; pn.inputs['Detail'].default_value = 5
nt.links.new(tc.outputs['Object'], pn.inputs['Vector'])
pr = nt.nodes.new('ShaderNodeValToRGB')
pr.color_ramp.elements[0].position = 0.35; pr.color_ramp.elements[0].color = (0.34, 0.80, 0.05, 1)
pr.color_ramp.elements[1].position = 0.68; pr.color_ramp.elements[1].color = (0.56, 0.92, 0.08, 1)
nt.links.new(pn.outputs['Fac'], pr.inputs[0])
tm, tA, tB, tR = mixc(nt, 'MULTIPLY', 1.0); nt.links.new(hs.outputs[0], tA); nt.links.new(pr.outputs[0], tB)
# far: aerial grass map, saturated to match
hs2 = nt.nodes.new('ShaderNodeHueSaturation'); hs2.inputs['Saturation'].default_value = 0.0
hs2.inputs['Value'].default_value = 5.5               # luminance detail only, tinted lime below
nt.links.new(g2.outputs[0], hs2.inputs['Color'])
lm2, lA2, lB2, lR2 = mixc(nt, 'MULTIPLY', 1.0); nt.links.new(hs2.outputs[0], lA2); lB2.default_value = (0.40, 0.85, 0.07, 1)
sx = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Object'], sx.inputs[0])
dl = nt.nodes.new('ShaderNodeVectorMath'); dl.operation = 'DISTANCE'; dl.inputs[1].default_value = (PX, PY, 0)
nt.links.new(tc.outputs['Object'], dl.inputs[0])
fr = nt.nodes.new('ShaderNodeMapRange'); fr.inputs[1].default_value = 90; fr.inputs[2].default_value = 400
nt.links.new(dl.outputs['Value'], fr.inputs[0])
fm, fA, fB, fR = mixc(nt, 'MIX'); nt.links.new(fr.outputs[0], fm.inputs['Factor']); nt.links.new(tR, fA); nt.links.new(lR2, fB)
# shore sand below z ~ -0.25 (noisy edge), darker when wet
en = nt.nodes.new('ShaderNodeTexNoise'); en.inputs['Scale'].default_value = 0.7
nt.links.new(tc.outputs['Object'], en.inputs['Vector'])
ez = nt.nodes.new('ShaderNodeMath'); ez.operation = 'MULTIPLY_ADD'
nt.links.new(en.outputs['Fac'], ez.inputs[0]); ez.inputs[1].default_value = 0.35; nt.links.new(sx.outputs['Z'], ez.inputs[2])
sr = nt.nodes.new('ShaderNodeMapRange'); sr.inputs[1].default_value = WATER_Z + 0.55; sr.inputs[2].default_value = WATER_Z + 0.35
nt.links.new(ez.outputs[0], sr.inputs[0])
wm, wA, wB, wR = mixc(nt, 'MIX'); nt.links.new(sr.outputs[0], wm.inputs['Factor']); nt.links.new(fR, wA); nt.links.new(sd.outputs[0], wB)
nt.links.new(wR, b.inputs['Base Color'])
gr = planar_img(nt, tex_file('leafy_grass', 'rough'), 1.6, 'Non-Color')
nt.links.new(gr.outputs[0], b.inputs['Roughness'])
gn = planar_img(nt, tex_file('leafy_grass', 'nor_gl'), 1.6, 'Non-Color')
nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = 0.6
nt.links.new(gn.outputs[0], nm.inputs['Color']); nt.links.new(nm.outputs[0], b.inputs['Normal'])

t_near_in = mesh_from('TerrainNear_Inner', is_inner, C_NEAR)
t_near_out = mesh_from('TerrainNear_Outer', is_near & ~is_inner, C_NEAR)
t_far = mesh_from('TerrainFar', (~in_room) & (~is_near), C_EXT)
for o_, bounds in ((t_near_in, INNER), (t_near_out, (PX - R_NEAR, PX + R_NEAR, PY - R_NEAR, PY + R_NEAR))):
    o_['near'] = 'terrain'
    o_['bake_rect'] = bounds
    me = o_.data
    uv = me.uv_layers.new(name='BakeUV')
    x0, x1, y0, y1 = bounds
    for p in me.polygons:
        for li in p.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = ((co.x - x0) / (x1 - x0), (co.y - y0) / (y1 - y0))
for o_ in (t_near_in, t_near_out, t_far):
    o_.data.materials.append(M_GROUND)

# ---- lake: closed water body for Cycles (glass surface + absorbing volume); a near surface patch for the GLB
M_LAKE, nt, b = principled('FA_LakeWater', (1, 1, 1), 0.015)
b.inputs['Transmission Weight'].default_value = 1.0
b.inputs['IOR'].default_value = 1.333
tc = nt.nodes.new('ShaderNodeTexCoord')
wn_ = nt.nodes.new('ShaderNodeTexNoise'); wn_.inputs['Scale'].default_value = 0.9; wn_.inputs['Detail'].default_value = 6
mpw = nt.nodes.new('ShaderNodeMapping'); mpw.inputs['Scale'].default_value = (1.0, 2.2, 1.0)
nt.links.new(tc.outputs['Object'], mpw.inputs[0]); nt.links.new(mpw.outputs[0], wn_.inputs['Vector'])
bump_from(nt, b, wn_.outputs['Fac'], 0.12, 0.04)
va = nt.nodes.new('ShaderNodeVolumeAbsorption'); va.inputs['Color'].default_value = (0.45, 0.80, 0.78, 1); va.inputs['Density'].default_value = 0.35
nt.links.new(va.outputs[0], nt.nodes['Material Output'].inputs['Volume'])
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
bmesh.ops.scale(bm, vec=(1900.0, 700.0, 5.5), verts=bm.verts)
bmesh.ops.translate(bm, vec=(450.0, 362.0, WATER_Z - 2.75), verts=bm.verts)   # y from 12 m
me = bpy.data.meshes.new('LakeBody'); bm.to_mesh(me); bm.free()
lake = mesh_ob('LakeBody', me, C_EXT, None, M_LAKE)
# near surface patch (exported as Water_Lake; never rendered by Cycles: it would be coplanar with LakeBody)
wx = np.arange(PX - R_NEAR, PX + R_NEAR + 0.01, 0.5)
wy = np.arange(8.0, PY + R_NEAR + 0.01, 0.5)
WXX, WYY = np.meshgrid(wx, wy)
WZ = terrain_h(WXX, WYY)
wv = np.stack([WXX.ravel(), WYY.ravel(), np.full(WXX.size, WATER_Z)], 1)
wid = np.arange(WXX.size).reshape(WXX.shape)
wq = np.stack([wid[:-1, :-1], wid[:-1, 1:], wid[1:, 1:], wid[1:, :-1]], -1).reshape(-1, 4)
wqr = np.max(np.stack([np.hypot(wv[wq[:, k], 0] - PX, wv[wq[:, k], 1] - PY) for k in range(4)], 1), 1)
wqz = np.min(np.stack([WZ.ravel()[wq[:, k]] for k in range(4)], 1), 1)
wsel = (wqr < R_NEAR) & (wqz < WATER_Z + 0.02)
used = np.unique(wq[wsel]); remap = -np.ones(len(wv), dtype=np.int64); remap[used] = np.arange(len(used))
me = bpy.data.meshes.new('Water_Lake'); me.from_pydata(wv[used].tolist(), [], remap[wq[wsel]].tolist())
wobj = mesh_ob('Water_Lake', me, C_NEAR)
wobj['near'] = 'water'
wobj.hide_render = True
M_WATER_NEAR, nt, b = principled('FA_WaterLake', (0.02, 0.05, 0.06), 0.1)
me.materials.append(M_WATER_NEAR)


# ------------------------------------------------------------------ CC0 assets
def load_asset(key, keep=None, scale=1.0):
    before = set(bpy.data.objects)
    import glob
    bpy.ops.import_scene.gltf(filepath=glob.glob('%s/models/%s/*.gltf' % (ASSETS, key))[0])
    new = [o for o in bpy.data.objects if o not in before]
    out = []
    for o in new:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        if o.type != 'MESH' or (keep and not any(k in o.name for k in keep)):
            bpy.data.objects.remove(o)
            continue
        C_ASSETS.objects.link(o)
        o.data.transform(o.matrix_world)
        o.matrix_world = Matrix.Identity(4)
        co = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
        sh = Vector((-(co[:, 0].min() + co[:, 0].max()) / 2, -(co[:, 1].min() + co[:, 1].max()) / 2, -co[:, 2].min()))
        o.data.transform(Matrix.Translation(sh))
        if scale != 1.0:
            o.data.transform(Matrix.Scale(scale, 4))
        for m in o.data.materials:
            if m and not m.get('fa_haze'):
                m['fa_haze'] = 1
        out.append(o)
    return sorted(out, key=lambda o: o.name)


GRASS = load_asset('grass_medium_01', ('LOD0',)) + load_asset('grass_medium_02')
FLOWERS = load_asset('dandelion_01', ('_c_', '_d_')) + load_asset('celandine_01') + load_asset('flower_gazania', ('LOD0',))
SHRUBS = load_asset('shrub_02') + load_asset('shrub_04')
FERNS = load_asset('fern_02')
ROCKS = load_asset('boulder_01') + load_asset('rock_07')
TREE = load_asset('jacaranda_tree')[0]
for o_ in GRASS + FLOWERS:
    o_.data.transform(Matrix.Scale(1.5, 4))       # meadow grass ~0.3 - 0.5 m


def proto_coll(name, objs):
    c = bpy.data.collections.new(name)
    C_ASSETS.children.link(c)
    for o_ in objs:
        c.objects.link(o_)
    return c


# ------------------------------------------------------------------ scatter (points mesh + geometry nodes instancing)
def scatter_tree(coll_):
    ng = bpy.data.node_groups.get('FA_Scatter_' + coll_.name)
    if ng:
        return ng
    ng = bpy.data.node_groups.new('FA_Scatter_' + coll_.name, 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N = ng.nodes
    gi = N.new('NodeGroupInput'); go = N.new('NodeGroupOutput')
    mp = N.new('GeometryNodeMeshToPoints')
    ci = N.new('GeometryNodeCollectionInfo'); ci.transform_space = 'ORIGINAL'
    ci.inputs['Separate Children'].default_value = True; ci.inputs['Reset Children'].default_value = True
    io = N.new('GeometryNodeInstanceOnPoints'); io.inputs['Pick Instance'].default_value = True
    ai = N.new('GeometryNodeInputNamedAttribute'); ai.data_type = 'INT'; ai.inputs['Name'].default_value = 'inst'
    ar = N.new('GeometryNodeInputNamedAttribute'); ar.data_type = 'FLOAT'; ar.inputs['Name'].default_value = 'rot'
    asc = N.new('GeometryNodeInputNamedAttribute'); asc.data_type = 'FLOAT'; asc.inputs['Name'].default_value = 'scl'
    cb = N.new('ShaderNodeCombineXYZ')
    L = ng.links.new
    L(gi.outputs[0], mp.inputs['Mesh'])
    ci.inputs['Collection'].default_value = coll_
    L(mp.outputs[0], io.inputs['Points'])
    L(ci.outputs[0], io.inputs['Instance'])
    L(ai.outputs['Attribute'], io.inputs['Instance Index'])
    L(ar.outputs['Attribute'], cb.inputs['Z'])
    L(cb.outputs[0], io.inputs['Rotation'])
    L(asc.outputs['Attribute'], io.inputs['Scale'])
    L(io.outputs[0], go.inputs[0])
    return ng


def scatter(name, xy, n_proto, coll_, smin, smax, sink=0.02, c=C_EXT, zfun=None):
    z = terrain_h(xy[:, 0], xy[:, 1]) - sink if zfun is None else zfun(xy)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(xy))
    me.vertices.foreach_set('co', np.stack([xy[:, 0], xy[:, 1], z], 1).astype(np.float32).ravel())
    a = me.attributes.new('inst', 'INT', 'POINT'); a.data.foreach_set('value', NP.integers(0, n_proto, len(xy)).astype(np.int32))
    a = me.attributes.new('rot', 'FLOAT', 'POINT'); a.data.foreach_set('value', NP.uniform(0, 2 * np.pi, len(xy)).astype(np.float32))
    a = me.attributes.new('scl', 'FLOAT', 'POINT'); a.data.foreach_set('value', NP.uniform(smin, smax, len(xy)).astype(np.float32))
    ob = bpy.data.objects.new(name, me); c.objects.link(ob)
    md = ob.modifiers.new('Scatter', 'NODES'); md.node_group = scatter_tree(coll_)
    return ob


def sample_density(n_target, rmax, rho, visible_only=True, extra=None):
    """Rejection-sample points round the pano point with density rho(r, x, y) (per m^2, <= rho_max)."""
    pts = []
    rho_max = float(rho(np.array([0.0]), np.array([PX]), np.array([PY]))[0]) if extra is None else extra
    area = (2 * rmax) ** 2
    batch = 400000
    expected = 0
    while expected < n_target * 4 and len(pts) < 200:
        x = NP.uniform(PX - rmax, PX + rmax, batch); y = NP.uniform(PY - rmax, PY + rmax, batch)
        r = np.hypot(x - PX, y - PY)
        keep = NP.uniform(0, rho_max, batch) < rho(r, x, y)
        keep &= r < rmax
        keep &= room_dist(x, y) > 0.3
        if visible_only:
            keep &= (x < -3.0) | (y > 0.3)
        keep &= lake_factor(x, y) < 0.02
        keep &= terrain_h(x, y) > WATER_Z + 0.12
        pts.append(np.stack([x[keep], y[keep]], 1))
        expected += batch * rho_max / area * 0 + 1
        if sum(len(p) for p in pts) >= n_target:
            break
    return np.concatenate(pts)[:n_target]


C_GRASS = proto_coll('P_Grass', GRASS)
C_FLOWER = proto_coll('P_Flowers', FLOWERS)
C_SHRUB = proto_coll('P_Shrubs', SHRUBS)
C_FERN = proto_coll('P_Ferns', FERNS)
C_ROCK = proto_coll('P_Rocks', ROCKS)
C_TREE = proto_coll('P_Tree', [TREE])


def rho_grass(r, x, y):
    return np.where(r < 70, 14.0, 14.0 * (70 / np.maximum(r, 1)) ** 1.6) * (r < 320)


def rho_flower(r, x, y):
    patch = 0.65 + 0.35 * np.sin(x / 7.0 + np.sin(y / 5.0)) * np.sin(y / 9.0 + 1.3)
    return np.where(r < 70, 4.5, 4.5 * (70 / np.maximum(r, 1)) ** 1.3) * patch * (r < 420)


xy = sample_density(800000, 320.0, rho_grass)
scatter('ScatterGrass', xy, len(GRASS), C_GRASS, 0.75, 1.2)
xy = sample_density(110000, 250.0, rho_flower, extra=2.2)          # (kept: same NP stream as before)
scatter('ScatterFlowers', xy, len(FLOWERS), C_FLOWER, 0.9, 1.4)
# extra dandelions / wildflowers on the meadow and the hills (own RNG so the near-zone layout does not move)
_NP0, NP = NP, np.random.default_rng(101)
DANDELIONS = [o for o in FLOWERS if 'dandelion' in o.name]
C_DANDE = proto_coll('P_Dandelions', DANDELIONS)
xy = sample_density(260000, 420.0, rho_flower, extra=4.5)
scatter('ScatterDandelions', xy, len(DANDELIONS), C_DANDE, 1.0, 1.6)
xy = sample_density(90000, 420.0, rho_flower, extra=4.5)
scatter('ScatterFlowers2', xy, len(FLOWERS), C_FLOWER, 1.0, 1.5)
NP = _NP0

# far trees: groves on the left slopes, a forest edge along the far shore and round the towers
TREE_PTS = []
for cx_, cy_, rr_, n_ in ((-140, 60, 45, 9), (-210, -60, 60, 12), (-300, 160, 80, 16), (-90, 190, 40, 6),
                          (-420, -220, 120, 22), (60, 470, 140, 26), (380, 520, 160, 30), (-180, 430, 90, 14),
                          (700, 470, 200, 26), (-60, -160, 35, 5), (-520, 300, 150, 18)):
    a = NP.uniform(0, 2 * np.pi, n_); d = np.sqrt(NP.uniform(0, 1, n_)) * rr_
    TREE_PTS.append(np.stack([cx_ + d * np.cos(a), cy_ + d * np.sin(a)], 1))
tp = np.concatenate(TREE_PTS)
tp = tp[(lake_factor(tp[:, 0], tp[:, 1]) < 0.01) & (np.hypot(tp[:, 0] - PX, tp[:, 1] - PY) > 55)]
scatter('ScatterTrees', tp, 1, C_TREE, 0.55, 0.9, sink=0.3)
sp = sample_density(2500, 300.0, lambda r, x, y: np.where((r > 40) & (r < 300), 0.03, 0.0), extra=0.03)
scatter('ScatterShrubs', sp, len(SHRUBS), C_SHRUB, 0.8, 1.4, sink=0.1)

# ------------------------------------------------------------------ near zone: instanced grass / flowers, shrubs, rocks, a tree
def near_instances(protos, n_each, band, rho_fn, smin, smax, prefix):
    out = []
    for p, n in zip(protos, n_each):
        e = bpy.data.objects.new('Near%s_%s' % (prefix, p.name.split('_')[-1] if len(p.name.split('_')) > 1 else p.name), None)
        e.name = 'Near%s%d' % (prefix, len(out))
        C_NEAR.objects.link(e)
        e['near'] = 'veg_group'
        x = NP.uniform(PX - 12, PX + 12, n * 30); y = NP.uniform(-14, 12, n * 30)
        d = room_dist(x, y)
        k = (d > 0.22) & (d < band) & ((x < ROOM_RECT[0]) | (y > ROOM_RECT[3])) & (NP.uniform(0, 1, len(x)) < rho_fn(d))
        k &= terrain_h(x, y) > WATER_Z + 0.1
        x, y = x[k][:n], y[k][:n]
        z = terrain_h(x, y) - 0.015
        for i in range(len(x)):
            o_ = bpy.data.objects.new('%s_i%d' % (e.name, i), p.data)
            C_NEAR.objects.link(o_)
            o_.parent = e
            s_ = float(NP.uniform(smin, smax))
            o_.matrix_world = Matrix.LocRotScale(Vector((x[i], y[i], z[i])), Euler((0, 0, float(NP.uniform(0, 6.283)))), Vector((s_, s_, s_)))
            o_['near'] = 'veg'
        out.append((e, p))
    return out


from mathutils import Euler
NEAR_GRASS_PROTOS = [o for o in GRASS if 'grass_medium_02' in o.name]      # 4 clumps, 0.7k - 2.5k tris
NEAR_SETS = near_instances(NEAR_GRASS_PROTOS, (260, 70, 120, 30), 7.5, lambda d: np.clip(1.25 - d / 6.0, 0.15, 1), 0.9, 1.5, 'Grass')
NEAR_FLOWER_PROTOS = [o for o in FLOWERS if 'gazania' in o.name][:2] + [o for o in FLOWERS if 'celandine' in o.name][:2]
NEAR_SETS += near_instances(NEAR_FLOWER_PROTOS, (24, 24, 28, 28), 7.0, lambda d: np.clip(1.1 - d / 7.0, 0.2, 1), 0.9, 1.3, 'Flower')
_NP0, NP = NP, np.random.default_rng(102)
NEAR_DANDE_PROTOS = [o for o in FLOWERS if 'dandelion' in o.name][:2]
NEAR_SETS += near_instances(NEAR_DANDE_PROTOS, (90, 90), 7.5, lambda d: np.clip(1.2 - d / 7.0, 0.25, 1), 1.0, 1.5, 'Dande')
NP = _NP0

# hedge of shrubs at ~24-32 m beyond the left glass (hides the dome seam there), a few by the lake path
SHRUB_NEAR = []
for i, (sx_, sy_) in enumerate([(-29, -16), (-30.5, -12.5), (-31, -8.5), (-30, -4.5), (-31.5, -0.5), (-30.0, 3.5), (-31.0, 7.5),
                                 (-29.5, 10.0), (-27.5, 12.0), (-26.5, -20.5), (-17.0, 12.5), (-24.5, 9.5),
                                 (25.0, 12.0), (28.0, 8.0)]):
    p = SHRUBS[i % 4] if i % 5 else SHRUBS[-1]
    o_ = bpy.data.objects.new('NearShrub_%d' % i, p.data.copy())
    C_NEAR.objects.link(o_)
    s_ = float(NP.uniform(1.0, 1.4))
    o_.matrix_world = Matrix.LocRotScale(Vector((sx_, sy_, float(terrain_h(sx_, sy_)) - 0.08)), Euler((0, 0, float(NP.uniform(0, 6.3)))), Vector((s_, s_, s_)))
    o_['near'] = 'veg_solo'
    SHRUB_NEAR.append(o_)
for i, (rx, ry, rs) in enumerate([(-9.0, 9.5, 0.8), (-12.5, 15.5, 1.1), (6.5, 16.2, 0.9), (-6.0, 17.5, 0.6), (14.0, 18.0, 1.3)]):
    o_ = bpy.data.objects.new('NearRock_%d' % i, ROCKS[0].data.copy())
    C_NEAR.objects.link(o_)
    o_.matrix_world = Matrix.LocRotScale(Vector((rx, ry, float(terrain_h(rx, ry)) - 0.25 * rs)), Euler((0, 0, float(NP.uniform(0, 6.3)))), Vector((rs, rs, rs)))
    o_['near'] = 'veg_solo'
    o_['decimate'] = 0.05


def light_tree(src, name, keep_leaves=0.035, grow=2.3):
    """Real-time copy of the jacaranda: keep a random 3.5 % of the leaf triangles (each grown about its centre so
    the crown stays full), decimate branches / trunk."""
    me = src.data
    n = len(me.polygons)
    mi = np.empty(n, dtype=np.int32); me.polygons.foreach_get('material_index', mi)
    leaf_idx = [i for i, m in enumerate(me.materials) if 'leaves' in m.name][0]
    lv = np.empty(n * 3, dtype=np.int32); me.polygons.foreach_get('vertices', lv); lv = lv.reshape(-1, 3)
    co = np.empty(len(me.vertices) * 3, dtype=np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    uvs = np.empty(n * 3 * 2, dtype=np.float32); me.uv_layers[0].data.foreach_get('uv', uvs); uvs = uvs.reshape(-1, 3, 2)
    sel_leaf = np.where((mi == leaf_idx) & (NP.uniform(0, 1, n) < keep_leaves))[0]
    sel_wood = np.where((mi != leaf_idx) & (NP.uniform(0, 1, n) < 0.06))[0]   # placeholder; wood is decimated below
    parts = []
    # leaves: separate triangles grown about their centroid
    tri = co[lv[sel_leaf]]
    c = tri.mean(1, keepdims=True)
    tri = c + (tri - c) * grow
    lme = bpy.data.meshes.new(name + '_leaves')
    lme.from_pydata(tri.reshape(-1, 3).tolist(), [], np.arange(len(sel_leaf) * 3).reshape(-1, 3).tolist())
    ul = lme.uv_layers.new(name='UVMap'); ul.data.foreach_set('uv', uvs[sel_leaf].ravel())
    lme.materials.append(me.materials[leaf_idx])
    for p in lme.polygons:
        p.use_smooth = True
    # wood: copy, delete leaves, decimate
    wob = bpy.data.objects.new(name + '_wood', me.copy())
    scene.collection.objects.link(wob)          # evaluated depsgraph only sees view-layer objects
    bmw = bmesh.new(); bmw.from_mesh(wob.data)
    bmesh.ops.delete(bmw, geom=[f for f in bmw.faces if f.material_index == leaf_idx], context='FACES')
    bmw.to_mesh(wob.data); bmw.free()
    dm = wob.modifiers.new('Dec', 'DECIMATE'); dm.ratio = 0.035
    dg = bpy.context.evaluated_depsgraph_get()
    wme = bpy.data.meshes.new_from_object(wob.evaluated_get(dg))
    print('TREE wood faces', len(wme.polygons), 'leaves', len(sel_leaf))
    bpy.data.objects.remove(wob)
    lob = bpy.data.objects.new(name + '_tmpL', lme); C_ASSETS.objects.link(lob)
    wob = bpy.data.objects.new(name, wme); C_ASSETS.objects.link(wob)
    bpy.context.view_layer.layer_collection.children['FA_Assets'].exclude = False
    for o_ in bpy.context.view_layer.objects:          # (the glTF import left every asset selected)
        o_.select_set(False)
    lob.select_set(True); wob.select_set(True)
    bpy.context.view_layer.objects.active = wob
    bpy.ops.object.join()
    bpy.context.view_layer.layer_collection.children['FA_Assets'].exclude = True
    return wob


NT = light_tree(TREE, 'NearTree_mesh')
for i, (tx_, ty_, ts_, tr_) in enumerate([(-22.0, 5.0, 0.62, 0.7), (21.0, 13.0, 0.55, 2.4)]):
    o_ = bpy.data.objects.new('NearTree_%d' % i, NT.data)
    C_NEAR.objects.link(o_)
    o_.matrix_world = Matrix.LocRotScale(Vector((tx_, ty_, float(terrain_h(tx_, ty_)) - 0.25)), Euler((0, 0, tr_)), Vector((ts_, ts_, ts_)))
    o_['near'] = 'veg_solo'
    # the panorama's own copy of a near tree must not exist: the far scatter keeps > 55 m

# ------------------------------------------------------------------ architecture (far shore, 380 - 900 m)
def ext_principled(name, color, rough, coat=0.0):
    m, nt, b = principled(name, color, rough, 0.0, coat)
    m['fa_haze'] = 1
    return m, nt, b


M_TW, nt, b = ext_principled('FA_TowerWhite', (0.86, 0.87, 0.88), 0.28, 0.3)
M_TG, nt, b = ext_principled('FA_TowerGlass', (0.10, 0.42, 0.85), 0.05)
b.inputs['Metallic'].default_value = 0.7            # reflective blue curtain wall: mirrors the sky, tinted cyan-cobalt
b.inputs['IOR'].default_value = 1.52
# faint warm interiors behind the glass at random floors
tcg = nt.nodes.new('ShaderNodeTexCoord')
vn = nt.nodes.new('ShaderNodeTexVoronoi'); vn.inputs['Scale'].default_value = 0.35
mpg = nt.nodes.new('ShaderNodeMapping'); mpg.inputs['Scale'].default_value = (1.0, 1.0, 0.55)
nt.links.new(tcg.outputs['Object'], mpg.inputs[0]); nt.links.new(mpg.outputs[0], vn.inputs['Vector'])
vr = nt.nodes.new('ShaderNodeValToRGB'); vr.color_ramp.elements[0].color = (0.04, 0.22, 0.70, 1); vr.color_ramp.elements[1].color = (0.20, 0.70, 0.95, 1)
nt.links.new(vn.outputs['Distance'], vr.inputs[0]); nt.links.new(vr.outputs[0], b.inputs['Base Color'])
M_DOME = transmissive('FA_DomeGlass', (0.92, 0.98, 1.0), 0.02, 1.5)
M_DOME['fa_haze'] = 1
M_GREEN, nt, b = ext_principled('FA_RoofGarden', (0.10, 0.30, 0.06), 0.8)
noise_mix(nt, b, (0.06, 0.22, 0.04), (0.20, 0.42, 0.08), scale=0.4, bump=0.6, bscale=3.0)


def polar(az_deg, d):
    a = math.radians(az_deg)
    return PX + d * math.cos(a), PY + d * math.sin(a)


def gz(x, y):
    return float(terrain_h(np.array([x]), np.array([y]))[0])


def tower(name, x, y, H, r0, taper=0.32, bulge=0.12, floors=4.2, gardens=(), crown='dome', fins=24):
    z0 = gz(x, y) - 2.0
    nseg = 72
    def rad(z):
        t = z / H
        return r0 * (1 - taper * t ** 1.4 + bulge * math.sin(math.pi * t))
    prof = [(rad(z), z) for z in np.linspace(0, H, 60)]
    core = lathe(name + '_glass', [(p[0] * 0.985, p[1]) for p in prof] + [(0.0, H)], nseg, M_TG, None, C_EXT)
    core.location = (x, y, z0)
    # floor slabs: white bevelled rings every `floors` m (proud of the glass by 0.7 m)
    bm = bmesh.new()
    k = 1
    while k * floors < H - 3:
        z = k * floors
        rr = rad(z)
        g = 0.0 if not any(a <= z <= b_ for a, b_ in gardens) else 1.2
        r = bmesh.ops.create_cone(bm, cap_ends=True, segments=nseg, radius1=rr + 0.7 + g, radius2=rr + 0.7 + g, depth=0.55)
        bmesh.ops.translate(bm, vec=(0, 0, z), verts=r['verts'])
        k += 1
    me = bpy.data.meshes.new(name + '_slabs'); bm.to_mesh(me); bm.free()
    sl = mesh_ob(name + '_slabs', me, C_EXT, None, M_TW); sl.location = (x, y, z0)
    smooth(sl, 40)
    # vertical white fins (structure) following the profile
    for f in range(fins):
        a = 2 * math.pi * f / fins
        pts = [((p[0] + 0.45), p[1]) for p in prof]
        verts = []
        for (rr, z) in pts:
            for side in (-0.35, 0.35):
                for dr in (-0.5, 0.45):
                    ca, sa = math.cos(a), math.sin(a)
                    verts.append(((rr + dr) * ca - side * sa, (rr + dr) * sa + side * ca, z))
        faces = []
        for i in range(len(pts) - 1):
            b0, b1 = i * 4, (i + 1) * 4
            for (p0, p1) in ((0, 1), (1, 3), (3, 2), (2, 0)):
                faces.append((b0 + p0, b0 + p1, b1 + p1, b1 + p0))
        faces.append((len(verts) - 4, len(verts) - 3, len(verts) - 1, len(verts) - 2))
        me = bpy.data.meshes.new(name + '_fin')
        me.from_pydata(verts, [], faces)
        me.validate()
        fo = mesh_ob('%s_fin%d' % (name, f), me, C_EXT, None, M_TW)
        fo.location = (x, y, z0)
        bmf = bmesh.new(); bmf.from_mesh(me); bmesh.ops.recalc_face_normals(bmf, faces=bmf.faces); bmf.to_mesh(me); bmf.free()
    # sky gardens: green planting on the widened slabs + small trees (shrub instances)
    for a_, b_ in gardens:
        rr = rad(a_)
        g = lathe(name + '_garden', [(rr + 0.5, a_ + 0.3), (rr + 1.75, a_ + 0.3), (rr + 1.75, a_ + 1.1), (rr + 0.5, a_ + 1.1)], nseg, M_GREEN, None, C_EXT)
        g.location = (x, y, z0)
        pts = []
        for j in range(40):
            aa = 2 * math.pi * j / 40 + NP.uniform(-0.05, 0.05)
            pts.append((x + (rr + 1.1) * math.cos(aa), y + (rr + 1.1) * math.sin(aa)))
        zz = z0 + a_ + 1.0
        scatter(name + '_gardenShrubs', np.array(pts), len(SHRUBS), C_SHRUB, 1.2, 2.0, zfun=lambda p, zz=zz: np.full(len(p), zz))
    top = z0 + H
    rt = rad(H) * 0.985
    if crown == 'dome':
        bmd = bmesh.new()
        bmesh.ops.create_uvsphere(bmd, u_segments=48, v_segments=24, radius=rt * 0.92)
        bmesh.ops.delete(bmd, geom=[v for v in bmd.verts if v.co.z < -0.01], context='VERTS')
        med = bpy.data.meshes.new(name + '_dome'); bmd.to_mesh(med); bmd.free()
        do = mesh_ob(name + '_dome', med, C_EXT, None, M_DOME); do.location = (x, y, top)
        wf = do.modifiers.new('Frame', 'WIREFRAME'); wf.thickness = 0.35; wf.use_replace = False
        wf.material_offset = 1; med.materials.append(M_TW)
        smooth(do, 50)
        ring = lathe(name + '_crownring', [(rt + 0.8, -0.6), (rt + 0.8, 0.6), (rt * 0.9, 0.6), (rt * 0.9, -0.6)], nseg, M_TW, None, C_EXT)
        ring.location = (x, y, top)
        scatter(name + '_domeTrees', np.array([(x + NP.uniform(-1, 1) * rt * 0.4, y + NP.uniform(-1, 1) * rt * 0.4) for _ in range(5)]),
                1, C_TREE, 0.18, 0.26, zfun=lambda p, t=top: np.full(len(p), t))
    elif crown == 'disc':
        dsc = lathe(name + '_disc', [(0.0, 0.0), (rt * 2.1, 2.0), (rt * 2.2, 4.5), (rt * 1.9, 7.0), (0.0, 7.5)], nseg, M_TW, None, C_EXT)
        dsc.location = (x, y, top)
        gl = lathe(name + '_discglass', [(rt * 2.12, 2.6), (rt * 2.18, 5.4)], nseg, M_TG, None, C_EXT, cap_top=False, cap_bot=False)
        gl.location = (x, y, top)
        sp = lathe(name + '_mast', [(0.9, 0), (0.2, 34), (0.0, 34.5)], 16, M_TW, None, C_EXT)
        sp.location = (x, y, top + 7.5)
    return z0, rad


TW = []
for nm_, az, dd, H, r0, kw in (('TowerA', 92, 560, 214, 21, dict(gardens=((70, 78), (138, 146)), crown='dome')),
                              ('TowerB', 76, 640, 168, 17, dict(gardens=((96, 104),), crown='dome', taper=0.2)),
                              ('TowerC', 66, 700, 152, 16, dict(crown='disc', taper=0.15, bulge=0.05)),
                              ('TowerD', 108, 520, 118, 15, dict(gardens=((52, 60),), crown='dome', taper=0.25)),
                              ('TowerE', 121, 680, 96, 18, dict(crown='dome', bulge=0.2)),
                              ('TowerF', 55, 880, 132, 15, dict(crown='disc', taper=0.1))):
    tx, ty = polar(az, dd)
    z0, rad = tower(nm_, tx, ty, H, r0, **kw)
    TW.append((nm_, tx, ty, z0, H, rad))
# more blue glass towers so the far shore reads as a skyline (own RNG: the turbines / clouds keep their layout)
_NP0, NP = NP, np.random.default_rng(104)
for nm_, az, dd, H, r0, kw in (('TowerG', 84, 780, 186, 15, dict(crown='disc', taper=0.18, bulge=0.06)),
                              ('TowerH', 100, 640, 146, 14, dict(gardens=((60, 68),), crown='dome', taper=0.22)),
                              ('TowerI', 117, 560, 104, 13, dict(crown='dome', bulge=0.18)),
                              ('TowerJ', 70, 580, 124, 13, dict(crown='dome', taper=0.3)),
                              ('TowerK', 88, 1000, 158, 16, dict(crown='disc', taper=0.12, bulge=0.04))):
    tx, ty = polar(az, dd)
    z0, rad = tower(nm_, tx, ty, H, r0, **kw)
    TW.append((nm_, tx, ty, z0, H, rad))
NP = _NP0

# skybridge between TowerB and TowerC at 112 m: glass tube with white ribs
(_, bx, by, bz, _, brad), (_, cx2, cy2, cz2, _, crad) = TW[1], TW[2]
zb = max(bz, cz2) + 112.0
A_, B_ = Vector((bx, by, zb)), Vector((cx2, cy2, zb))
dv = B_ - A_
L_ = dv.length
tube = lathe('Skybridge_glass', [(4.2, 0.0), (4.2, L_)], 48, M_TG, None, C_EXT, cap_top=False, cap_bot=False)
tube.matrix_world = Matrix.Translation(A_) @ dv.to_track_quat('Z', 'Y').to_matrix().to_4x4()
deck = box('Skybridge_deck', (-5.0, -1.0, 0.0), (5.0, 0.0, L_), M_TW, None, bev=0.3, c=C_EXT)
deck.matrix_world = Matrix.Translation(A_ + Vector((0, 0, -3.6))) @ dv.to_track_quat('Z', 'Y').to_matrix().to_4x4()
for k in range(int(L_ / 6)):
    rb = torus('Skybridge_rib%d' % k, 4.45, 0.32, (0, 0, 0), M_TW, None, C_EXT, 48, 8)
    rb.matrix_world = Matrix.Translation(A_ + dv.normalized() * (3 + k * 6)) @ dv.to_track_quat('Z', 'Y').to_matrix().to_4x4()

# podium: a low white crescent with terraced roof gardens linking the tower feet along the far shore
for i, (az, dd, w, d_, h_) in enumerate(((84, 600, 160, 34, 18), (100, 545, 120, 30, 12), (66, 715, 110, 28, 14))):
    px_, py_ = polar(az, dd)
    for lvl in range(3):
        hb = box('Podium%d_%d' % (i, lvl), (-w / 2 + lvl * 8, -d_ / 2 + lvl * 5, -3 + lvl * h_ / 3), (w / 2 - lvl * 8, d_ / 2 - lvl * 5, -3 + (lvl + 1) * h_ / 3),
                 M_TW, None, bev=1.5, seg=4, c=C_EXT)
        hb.location = (px_, py_, gz(px_, py_) + hb.location.z)
        hb.rotation_euler = (0, 0, math.radians(az + 90))
        gr_ = box('PodiumGreen%d_%d' % (i, lvl), (-w / 2 + lvl * 8 + 2, -d_ / 2 + lvl * 5 + 2, -3 + (lvl + 1) * h_ / 3 - 0.2),
                  (w / 2 - lvl * 8 - 2, d_ / 2 - lvl * 5 - 2, -3 + (lvl + 1) * h_ / 3 + 0.5), M_GREEN, None, bev=0.4, c=C_EXT)
        gr_.location = (px_, py_, gz(px_, py_) + gr_.location.z)
        gr_.rotation_euler = (0, 0, math.radians(az + 90))

# biodome on the far shore: geodesic glass sphere cap with a white frame and trees inside
# (moved west of the city in the 2026-11 rework, clear of the bubble dome and the lake)
bx_, by_ = polar(128, 560)
bmd = bmesh.new()
bmesh.ops.create_icosphere(bmd, subdivisions=4, radius=38.0)
bmesh.ops.delete(bmd, geom=[v for v in bmd.verts if v.co.z < -6], context='VERTS')
med = bpy.data.meshes.new('Biodome'); bmd.to_mesh(med); bmd.free()
bdo = mesh_ob('Biodome', med, C_EXT, None, M_DOME)
bdo.location = (bx_, by_, gz(bx_, by_) - 2)
wf = bdo.modifiers.new('Frame', 'WIREFRAME'); wf.thickness = 0.5; wf.use_replace = False; wf.material_offset = 1
med.materials.append(M_TW)
scatter('BiodomeTrees', np.array([(bx_ + NP.uniform(-20, 20), by_ + NP.uniform(-20, 20)) for _ in range(9)]), 1, C_TREE, 0.5, 0.8)

# giant transparent bubble dome over the city core (TowerA / B / G / H): a sphere cap bigger than a hemisphere,
# one surface (no refraction): mostly transparent, soft iridescent reflections that grow to a pale blue rim.
# Casts no shadow (the city under it stays sunlit). Panorama only.
BUB_C = (0.0, 720.0)       # ring clear of the lake's far shore
BUB_R = 265.0                      # sphere radius
BUB_UP = 95.0                      # sphere centre above the ground: ring radius sqrt(R^2 - UP^2) ~ 247 m
M_BUB = bpy.data.materials.new('FA_BubbleDome'); M_BUB.use_nodes = True
nt = M_BUB.node_tree
nt.nodes.remove(nt.nodes['Principled BSDF'])
out_ = nt.nodes['Material Output']
tr_ = nt.nodes.new('ShaderNodeBsdfTransparent'); tr_.inputs['Color'].default_value = (0.95, 0.985, 1.0, 1)
gl_ = nt.nodes.new('ShaderNodeBsdfPrincipled')
gl_.inputs['Base Color'].default_value = (1, 1, 1, 1); gl_.inputs['Metallic'].default_value = 1.0
gl_.inputs['Roughness'].default_value = 0.02
gl_.inputs['Thin Film Thickness'].default_value = 420.0; gl_.inputs['Thin Film IOR'].default_value = 1.33
lw_ = nt.nodes.new('ShaderNodeLayerWeight'); lw_.inputs['Blend'].default_value = 0.5
pw_ = nt.nodes.new('ShaderNodeMath'); pw_.operation = 'POWER'; pw_.inputs[1].default_value = 2.5
nt.links.new(lw_.outputs['Facing'], pw_.inputs[0])
fa_ = nt.nodes.new('ShaderNodeMapRange'); fa_.inputs[3].default_value = 0.07; fa_.inputs[4].default_value = 0.55
nt.links.new(pw_.outputs[0], fa_.inputs[0])
mx_ = nt.nodes.new('ShaderNodeMixShader')
nt.links.new(fa_.outputs[0], mx_.inputs[0]); nt.links.new(tr_.outputs[0], mx_.inputs[1]); nt.links.new(gl_.outputs[0], mx_.inputs[2])
# faint blue rim glow (camera rays only)
pr_ = nt.nodes.new('ShaderNodeMath'); pr_.operation = 'POWER'; pr_.inputs[1].default_value = 5.0
nt.links.new(lw_.outputs['Facing'], pr_.inputs[0])
lp_ = nt.nodes.new('ShaderNodeLightPath')
gm_ = nt.nodes.new('ShaderNodeMath'); gm_.operation = 'MULTIPLY'
nt.links.new(pr_.outputs[0], gm_.inputs[0]); nt.links.new(lp_.outputs['Is Camera Ray'], gm_.inputs[1])
em_ = nt.nodes.new('ShaderNodeEmission'); em_.inputs['Color'].default_value = (0.45, 0.78, 1.0, 1)
gs_ = nt.nodes.new('ShaderNodeMath'); gs_.operation = 'MULTIPLY'; gs_.inputs[1].default_value = 0.35
nt.links.new(gm_.outputs[0], gs_.inputs[0]); nt.links.new(gs_.outputs[0], em_.inputs['Strength'])
ad_ = nt.nodes.new('ShaderNodeAddShader')
nt.links.new(mx_.outputs[0], ad_.inputs[0]); nt.links.new(em_.outputs[0], ad_.inputs[1])
nt.links.new(ad_.outputs[0], out_.inputs['Surface'])
bmb = bmesh.new()
bmesh.ops.create_uvsphere(bmb, u_segments=192, v_segments=96, radius=BUB_R)
bmesh.ops.delete(bmb, geom=[v for v in bmb.verts if v.co.z < -BUB_UP - 25.0], context='VERTS')
meb = bpy.data.meshes.new('BubbleDome'); bmb.to_mesh(meb); bmb.free()
for p_ in meb.polygons:
    p_.use_smooth = True
bub = mesh_ob('BubbleDome', meb, C_EXT, None, M_BUB)
bub.location = (BUB_C[0], BUB_C[1], gz(*BUB_C) + BUB_UP)
bub.visible_shadow = False
bub.visible_diffuse = False
print('BUBBLE ring lake max', float(np.max(lake_factor(BUB_C[0] + 247 * np.cos(np.linspace(0, 6.28, 90)),
                                                        BUB_C[1] + 247 * np.sin(np.linspace(0, 6.28, 90))))))
for nm_, tx, ty, z0, H, rad in TW:
    d_ = math.hypot(tx - BUB_C[0], ty - BUB_C[1])
    if d_ < BUB_R:
        print('BUBBLE clearance', nm_, round(gz(*BUB_C) + BUB_UP + math.sqrt(BUB_R ** 2 - d_ ** 2) - (z0 + H), 1))

# ------------------------------------------------------------------ wind turbines on the left ridge
M_TURB, nt, b = ext_principled('FA_TurbineWhite', (0.84, 0.85, 0.86), 0.35, 0.2)


def blade_mesh(name):
    """55 m blade: tapered, twisted airfoil section (rounded leading edge), root cylinder."""
    secs = []
    for t in np.linspace(0, 1, 22):
        z = t * 55.0
        chord = 1.0 + 3.2 * math.sin(min(t / 0.22, 1) * math.pi / 2) * (1 - 0.82 * max(0, t - 0.22) / 0.78) if t > 0.04 else 1.0
        thick = chord * (0.9 if t < 0.04 else 0.42 - 0.24 * t)
        tw = math.radians(16 * (1 - t))
        ring = []
        for k in range(12):
            a = 2 * math.pi * k / 12
            u = 0.5 * chord * math.cos(a) * (1.0 if math.cos(a) > 0 else 0.6)
            v = 0.5 * thick * math.sin(a) * (1 - 0.3 * math.cos(a))
            ring.append((u * math.cos(tw) - v * math.sin(tw), u * math.sin(tw) + v * math.cos(tw), z))
        secs.append(ring)
    verts = [p for r in secs for p in r]
    faces = []
    for i in range(len(secs) - 1):
        for k in range(12):
            faces.append((i * 12 + k, i * 12 + (k + 1) % 12, (i + 1) * 12 + (k + 1) % 12, (i + 1) * 12 + k))
    faces.append(tuple(range(11, -1, -1)))
    faces.append(tuple(range((len(secs) - 1) * 12, len(secs) * 12)))
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.validate()
    for p in me.polygons:
        p.use_smooth = True
    return me


BLADE = blade_mesh('TurbineBlade')
for k, (az, dd) in enumerate(((158, 640), (171, 820), (184, 700), (197, 980), (210, 860), (224, 1150), (238, 1000), (146, 1050), (252, 1400))):
    tx, ty = polar(az, dd)
    z0 = gz(tx, ty) - 1.0
    hh = float(NP.uniform(98, 106))
    pole = lathe('TurbinePole%d' % k, [(2.4, 0), (2.25, 4), (1.35, hh), (0, hh)], 40, M_TURB, None, C_EXT)
    pole.location = (tx, ty, z0)
    yaw = math.radians(205.0) + math.radians(NP.uniform(-8, 8))   # all face the (south-west) wind
    fwd = Vector((math.cos(yaw), math.sin(yaw), 0))
    nac = box('TurbineNacelle%d' % k, (-6.0, -2.0, -2.1), (5.0, 2.0, 2.0), M_TURB, None, bev=0.9, seg=4, c=C_EXT)
    nac.location = Vector((tx, ty, z0 + hh + 1.8)) - fwd * 0.6
    nac.rotation_euler = (0, 0, yaw)
    hub = Vector((tx, ty, z0 + hh + 1.8)) + fwd * 5.6
    spin = lathe('TurbineSpinner%d' % k, [(0.0, 3.4), (1.2, 2.6), (1.95, 1.0), (2.0, 0.0), (0.0, 0.0)], 32, M_TURB, None, C_EXT)
    spin.matrix_world = Matrix.Translation(hub - fwd * 0.6) @ fwd.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    ph = float(NP.uniform(0, 2 * math.pi))
    for j in range(3):
        bl = bpy.data.objects.new('TurbineBlade%d_%d' % (k, j), BLADE)
        C_EXT.objects.link(bl)
        bl.data.materials.clear() if j == 0 and k == 0 else None
        if not BLADE.materials:
            BLADE.materials.append(M_TURB)
        bl.matrix_world = (Matrix.Translation(hub) @ Matrix.Rotation(ph + j * 2 * math.pi / 3, 4, fwd)
                           @ Matrix.Rotation(yaw + math.pi / 2, 4, 'Z') @ Matrix.Rotation(math.radians(4), 4, 'X') @ Matrix.Translation((0, 0, 1.6)))

# ------------------------------------------------------------------ volumetric cumulus (points -> fog volume, eroded by noise)
CLOUD_FILL = 0.45
CLOUD_DENS = 0.09          # optically thick: white, sunlit tops, soft blue-grey bases (0.028 read grey and smoky)
ngc = bpy.data.node_groups.new('FA_Cloud', 'GeometryNodeTree')
ngc.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
ngc.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
gi = ngc.nodes.new('NodeGroupInput'); go = ngc.nodes.new('NodeGroupOutput')
mp = ngc.nodes.new('GeometryNodeMeshToPoints')
pv = ngc.nodes.new('GeometryNodePointsToVolume')
print('PTV inputs', [(i.name, getattr(i, 'default_value', None)) for i in pv.inputs])
if hasattr(pv, 'resolution_mode'):
    pv.resolution_mode = 'VOXEL_SIZE'
else:
    for i in pv.inputs:
        if i.name.startswith('Resolution'):
            for v in ('Size', 'Voxel Size', 'VOXEL_SIZE'):
                try:
                    i.default_value = v; print('PTV mode', v); break
                except Exception as e:
                    print('PTV no', v, e)
pv.inputs['Voxel Size'].default_value = 7.0; pv.inputs['Density'].default_value = 1.0
ra = ngc.nodes.new('GeometryNodeInputNamedAttribute'); ra.data_type = 'FLOAT'; ra.inputs['Name'].default_value = 'crad'
sm = ngc.nodes.new('GeometryNodeSetMaterial')
ngc.links.new(gi.outputs[0], mp.inputs['Mesh']); ngc.links.new(mp.outputs[0], pv.inputs['Points'])
ngc.links.new(ra.outputs['Attribute'], pv.inputs['Radius'])
ngc.links.new(pv.outputs[0], sm.inputs['Geometry']); ngc.links.new(sm.outputs[0], go.inputs[0])
M_CLOUD = bpy.data.materials.new('FA_Cloud'); M_CLOUD.use_nodes = True
nt = M_CLOUD.node_tree
nt.nodes.remove(nt.nodes['Principled BSDF'])
pvn = nt.nodes.new('ShaderNodeVolumePrincipled')
pvn.inputs['Color'].default_value = (1, 1, 1, 1); pvn.inputs['Anisotropy'].default_value = 0.2
tc = nt.nodes.new('ShaderNodeTexCoord')
n1 = nt.nodes.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = 0.011; n1.inputs['Detail'].default_value = 7
n1.inputs['Roughness'].default_value = 0.6
nt.links.new(tc.outputs['Object'], n1.inputs['Vector'])
er = nt.nodes.new('ShaderNodeMapRange'); er.inputs[1].default_value = 0.47; er.inputs[2].default_value = 0.66
er.inputs[3].default_value = 0.0; er.inputs[4].default_value = CLOUD_DENS
nt.links.new(n1.outputs['Fac'], er.inputs[0])
sxc = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Object'], sxc.inputs[0])
fb = nt.nodes.new('ShaderNodeMapRange'); fb.inputs[1].default_value = 0.0; fb.inputs[2].default_value = 25.0
nt.links.new(sxc.outputs['Z'], fb.inputs[0])
mu = nt.nodes.new('ShaderNodeMath'); mu.operation = 'MULTIPLY'
nt.links.new(er.outputs[0], mu.inputs[0]); nt.links.new(fb.outputs[0], mu.inputs[1])
nt.links.new(mu.outputs[0], pvn.inputs['Density'])
# ambient (multiple-scattering) fill: a thick cloud saturates at emission / extinction = CLOUD_FILL, so backlit cores and
# bases read soft blue-grey instead of dark grey (4 volume bounces cannot carry the real cumulus brightness)
fl = nt.nodes.new('ShaderNodeMath'); fl.operation = 'MULTIPLY'; fl.inputs[1].default_value = CLOUD_FILL   # emission per metre = FILL x density
nt.links.new(mu.outputs[0], fl.inputs[0])
ga = nt.nodes.new('ShaderNodeAttribute'); ga.attribute_name = 'density'      # emission is not scaled by the grid itself
fg = nt.nodes.new('ShaderNodeMath'); fg.operation = 'MULTIPLY'
nt.links.new(fl.outputs[0], fg.inputs[0]); nt.links.new(ga.outputs['Fac'], fg.inputs[1])
nt.links.new(fg.outputs[0], pvn.inputs['Emission Strength'])
pvn.inputs['Emission Color'].default_value = (0.72, 0.84, 1.0, 1)   # blue-grey undersides (offsets the lime ground bounce)
nt.links.new(pvn.outputs[0], nt.nodes['Material Output'].inputs['Volume'])
sm.inputs['Material'].default_value = M_CLOUD
CLOUDS = [(70, 2600, 850, 520), (98, 3200, 1000, 700), (125, 2400, 780, 420), (150, 3000, 900, 600), (40, 3400, 1100, 650),
          (180, 2200, 820, 380), (205, 3300, 950, 720), (15, 2800, 900, 480), (112, 1900, 1200, 300), (230, 2700, 880, 520),
          (82, 4200, 1050, 800), (60, 1800, 1300, 260), (140, 4300, 1150, 900), (195, 4000, 1000, 640)]
_cr = np.random.default_rng(105)
# more cumulus scattered over the whole sky (15 - 60 deg elevation), smaller and higher the more overhead
for k in range(22):
    el_ = math.radians(_cr.uniform(14, 58)); base_ = float(_cr.uniform(900, 1500))
    CLOUDS.append((float(_cr.uniform(0, 360)), base_ / math.tan(el_), base_, float(_cr.uniform(170, 330))))
for k, (az, dd, base, size) in enumerate(CLOUDS):
    cx_, cy_ = polar(az, dd)
    n = 110
    pts, rads = [], []
    for i in range(n):
        u = NP.normal(0, 1, 3) * np.array([0.42, 0.42, 0.18]) * size
        r_ = size * NP.uniform(0.20, 0.36) * (1.0 - 0.5 * min(1, np.linalg.norm(u[:2]) / size))
        zc = max(r_ * 0.35, u[2] + size * 0.22 + r_ * 0.25)
        pts.append((u[0], u[1], zc)); rads.append(r_)
    me = bpy.data.meshes.new('Cloud%d' % k)
    me.from_pydata(pts, [], [])
    a = me.attributes.new('crad', 'FLOAT', 'POINT'); a.data.foreach_set('value', np.array(rads, dtype=np.float32))
    co_ = bpy.data.objects.new('Cloud%d' % k, me); C_EXT.objects.link(co_)
    co_.location = (cx_, cy_, base)
    md = co_.modifiers.new('Cloud', 'NODES'); md.node_group = ngc
    co_['cloud'] = 1

# ------------------------------------------------------------------ physical sky + sun
W_SKY = bpy.data.worlds.new('FA_Sky')
W_SKY.use_nodes = True
nt = W_SKY.node_tree
bg = nt.nodes['Background']
sk = nt.nodes.new('ShaderNodeTexSky')
sk.sky_type = 'MULTIPLE_SCATTERING'
sk.sun_disc = False
sk.sun_elevation = SUN_EL
sk.sun_rotation = math.pi / 2 - SUN_AZ          # Blender sky: azimuth = 90 deg - rotation (checked on a render)
sk.altitude = SKY_ALT
sk.air_density = SKY_AIR
sk.aerosol_density = SKY_AEROSOL         # clean air: deep cobalt overhead, pale blue horizon
sk.ozone_density = SKY_OZONE
nt.links.new(sk.outputs[0], bg.inputs['Color'])
bg.inputs['Strength'].default_value = 0.15
# visible sun: a big soft glow round SUN_DIR, camera and glossy rays only (adds no light; FA_Sun lights the scene)
tcw = nt.nodes.new('ShaderNodeTexCoord')
dtw = nt.nodes.new('ShaderNodeVectorMath'); dtw.operation = 'DOT_PRODUCT'; dtw.inputs[1].default_value = SUN_DIR
nt.links.new(tcw.outputs['Generated'], dtw.inputs[0])
cl_ = nt.nodes.new('ShaderNodeMath'); cl_.operation = 'MAXIMUM'; cl_.inputs[1].default_value = 0.0
nt.links.new(dtw.outputs['Value'], cl_.inputs[0])
acc = None
for ex_, k_ in SUN_GLOW:
    pw = nt.nodes.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = ex_
    nt.links.new(cl_.outputs[0], pw.inputs[0])
    mu_ = nt.nodes.new('ShaderNodeMath'); mu_.operation = 'MULTIPLY'; mu_.inputs[1].default_value = k_
    nt.links.new(pw.outputs[0], mu_.inputs[0])
    if acc is not None:
        ad = nt.nodes.new('ShaderNodeMath'); ad.operation = 'ADD'
        nt.links.new(acc, ad.inputs[0]); nt.links.new(mu_.outputs[0], ad.inputs[1]); acc = ad.outputs[0]
    else:
        acc = mu_.outputs[0]
lpw = nt.nodes.new('ShaderNodeLightPath')
gt = nt.nodes.new('ShaderNodeMath'); gt.operation = 'MAXIMUM'
nt.links.new(lpw.outputs['Is Camera Ray'], gt.inputs[0]); nt.links.new(lpw.outputs['Is Glossy Ray'], gt.inputs[1])
gm = nt.nodes.new('ShaderNodeMath'); gm.operation = 'MULTIPLY'
nt.links.new(acc, gm.inputs[0]); nt.links.new(gt.outputs[0], gm.inputs[1])
gbg = nt.nodes.new('ShaderNodeBackground'); gbg.inputs['Color'].default_value = (1.0, 0.98, 0.93, 1)
nt.links.new(gm.outputs[0], gbg.inputs['Strength'])
adw = nt.nodes.new('ShaderNodeAddShader')
wout = [n for n in nt.nodes if n.type == 'OUTPUT_WORLD'][0]
nt.links.new(bg.outputs[0], adw.inputs[0]); nt.links.new(gbg.outputs[0], adw.inputs[1])
nt.links.new(adw.outputs[0], wout.inputs['Surface'])
scene.world = W_SKY

sun_d = bpy.data.lights.new('FA_Sun', 'SUN')
sun_d.energy = 11.0               # (sun lower than before: 32 deg)
sun_d.angle = math.radians(0.55)
sun_d.color = (1.0, 0.97, 0.92)
sun = bpy.data.objects.new('FA_Sun', sun_d)
C_RIG.objects.link(sun)
sun.rotation_euler = SUN_DIR.to_track_quat('Z', 'Y').to_euler()

for m in bpy.data.materials:
    if m.get('fa_haze') or m in (M_GROUND,):
        haze(m)
print('EXTERIOR OK', len(C_NEAR.objects), 'near objects', len(C_EXT.objects), 'far objects')
