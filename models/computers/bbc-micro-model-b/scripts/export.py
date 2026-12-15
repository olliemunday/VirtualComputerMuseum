"""Bake, optimise and export the BBC Micro Model B + Cumana dual drive as a Draco + WebP GLB for 3d-web.

  blender -b <COPY of bbc-micro-model-b.blend> --python scripts/export.py -- [--work DIR] [--no-copy] [--check-render]

Run it on a copy of the .blend: the script never saves, but it rewires materials in the open file.
Outputs (paths come from this script's location, not the .blend's):
  WORK/bbc-micro-model-b.glb and WORK/*.png (baked maps; WORK defaults to a new temp dir)
  3d-web/public/bbc-micro-model-b.glb (unless --no-copy). Run 3d-web/build.sh afterwards for the ?v= hash.
  --check-render: re-import the GLB into an empty scene and render renders/final/glb_check.png.

What it does (see NOTES.md, 'What the export stage must do'):
  * drops render_rig (floor, lights, cameras); exports only the bbc_micro and cumana_drive hierarchies
  * bakes four atlases with Cycles, from our own geometry and print atlases only:
      bbc_shell    the case plastic faces: base colour (+ light AO), ORM (AO, roughness with a coarse procedural
                   grain), normal (the grain). 2048 / ORM 1024
      cumana_shell the Cumana cream cover faces: base colour + AO, ORM. 1024
      print        every printed face of both units (rear plate, fascia strip + LED labels, mains panel, underside
                   strip and labels, Cumana labels, number boxes, rear label and switch legend), islands weighted so
                   text gets the most texels (about 7 px/mm). Printed faces longer than 10 cm are cut by world
                   x / y planes first (about +110 tris) so no island caps the atlas scale. base colour 2048, ORM 1024
      keycaps      base colour of all 74 caps into the existing key-legend layout on UVMap; one texture shared by
                   the bbc_keycap_black and bbc_keycap_red materials. 2048
  * everything else keeps a plain factor material (metal, rubber, interiors, switches, levers, heatsinks...);
    the 5 LED materials, cumana_power_switch_mat and bbc_fascia_clear (alpha BLEND) stay separate and untouched
  * the ribbon keeps its tiling print UV (now its only UVMap) with its 10 mm tile flattened over the base colour
    and resized to 1024x256 (REPEAT)
  * deletes the 'print' UV layer: every mesh leaves with one UV set
  * shared meshes stay shared (BBC feet, Cumana feet); keycaps cannot share (each has its own legend UVs)
  * moves both roots so the floor centre of the BBC case + Cumana cover bounding box is the origin
  * glTF +Y up: front faces +Z. Key press = local -Y in glTF (local -Z in Blender)
"""
import bpy, bmesh, math, os, sys, time, shutil, tempfile
import numpy as np
from bpy_extras import mesh_utils
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.dirname(HERE)
TEX = os.path.join(MODEL, 'textures')
REPO = os.path.normpath(os.path.join(MODEL, '..', '..', '..'))
PUBLIC = os.path.join(REPO, '3d-web', 'public')
NAME = 'bbc-micro-model-b'
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def arg(flag, default=None):
    return argv[argv.index(flag) + 1] if flag in argv else default


WORK = os.path.abspath(arg('--work') or tempfile.mkdtemp(prefix='bbc-export-'))
os.makedirs(WORK, exist_ok=True)
GLB = os.path.join(WORK, NAME + '.glb')
SRC_BLEND = os.path.join(MODEL, NAME + '.blend')
assert os.path.realpath(bpy.data.filepath) != os.path.realpath(SRC_BLEND), 'run this on a copy of the .blend'

SIZE = {'bbc_shell': 2048, 'cumana_shell': 1024, 'print': 2048, 'keycaps': 2048}
ORM_SIZE = {'bbc_shell': 1024, 'cumana_shell': 1024, 'print': 1024}
WEBP_QUALITY = 90
AO_DISTANCE = 0.03         # metres
AO_IN_COLOR = 0.3          # share of the occlusion multiplied into the base colour
GRAIN_SCALE = 450.0        # noise scale on world metres: features about 2 mm (finer would alias at ~2.5 px/mm)
GRAIN_HEIGHT = 2e-4        # metres of relief, peak to peak (the noise is normalised to its own spread)
GRAIN_ROUGH = 0.10         # roughness swing across the grain

SHELL = {'bbc_shell': {'bbc_case_plastic'}, 'cumana_shell': {'cumana_body'}}
# printed materials and their island weight (texel density relative to the best-served text)
PRINT_W = {'bbc_rear_plate': 1.0, 'bbc_fascia_strip': 1.0, 'bbc_mains_panel': 1.0, 'bbc_fascia_panel': 0.8,
           'cumana_label': 1.0, 'cumana_number_box': 1.0, 'cumana_rear_label': 1.0, 'cumana_rear_panel': 0.6,
           'bbc_underside_strip': 0.6, 'bbc_label_warning': 0.5, 'bbc_label_aux': 0.8}
KEYCAP_MATS = {'bbc_keycap_black', 'bbc_keycap_red'}
AO_HIDE = {'bbc_fascia_clear'}   # 0.2 mm over the print layer: it would black out the fascia in the AO pass

T0 = time.time()
scene = bpy.context.scene
vl = bpy.context.view_layer
D = bpy.data


def log(*a):
    print('[export %6.1fs]' % (time.time() - T0), *a, flush=True)


# ---------------------------------------------------------------- 1. images, scene clean-up, Cycles
for im in D.images:
    if im.source == 'FILE':
        im.filepath = os.path.join(TEX, os.path.basename(im.filepath))
        im.reload()
        assert im.size[0] > 0, 'missing texture ' + im.filepath

rig = D.collections.get('render_rig')
if rig:
    for o in list(rig.all_objects):
        D.objects.remove(o)
    D.collections.remove(rig)

roots = [D.objects['bbc_micro'], D.objects['cumana_drive']]
keep = set(roots) | {c for r in roots for c in r.children_recursive}
for o in list(D.objects):
    if o not in keep:
        D.objects.remove(o)
meshes = sorted((o for o in keep if o.type == 'MESH'), key=lambda o: o.name)   # stable order: the unwrap depends on it
for o in meshes:
    assert not o.modifiers, o.name
    o.hide_set(False)
    o.hide_render = False

scene.render.engine = 'CYCLES'
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for dv in prefs.devices:
        dv.use = True
    scene.cycles.device = 'GPU'
except Exception as e:
    log('GPU unavailable', e)
if scene.world is None:
    scene.world = D.worlds.new('World')
scene.world.light_settings.distance = AO_DISTANCE
scene.cycles.use_denoising = False


def only(ob):
    for o in vl.objects:
        o.select_set(False)
    ob.select_set(True)
    vl.objects.active = ob


def mat_names(o):
    return [m.name if m else '' for m in o.data.materials]


def printed_mask(o):
    """Per face: True where a print material has print UVs inside the atlas (unprinted faces sit at (-1, -1))."""
    me = o.data
    n = len(me.polygons)
    if 'print' not in me.uv_layers:
        return np.zeros(n, bool)
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers['print'].data.foreach_get('uv', uv)
    uv = uv.reshape(-1, 2)
    ls = np.empty(n, np.int32); me.polygons.foreach_get('loop_start', ls)
    if not n:
        return np.zeros(0, bool)
    # the atlases use Clip extension: a face whose print UVs miss 0..1 entirely shows only the base colour
    umin, umax = np.minimum.reduceat(uv[:, 0], ls), np.maximum.reduceat(uv[:, 0], ls)
    vmin, vmax = np.minimum.reduceat(uv[:, 1], ls), np.maximum.reduceat(uv[:, 1], ls)
    all_off = ~((umax > 0) & (umin < 1) & (vmax > 0) & (vmin < 1))
    mi = np.empty(n, np.int32); me.polygons.foreach_get('material_index', mi)
    names = mat_names(o)
    is_print_mat = np.array([names[i] in PRINT_W for i in mi], bool)
    return is_print_mat & ~all_off


# ---------------------------------------------------------------- 2. classify every face into an atlas
RIBBON = D.objects['bbc_cable_disc_ribbon']


def classify():
    fa = {}                # object -> array of atlas keys ('' = keeps its factor material)
    for o in meshes:
        if o is RIBBON:
            continue
        names = mat_names(o)
        mi = np.empty(len(o.data.polygons), np.int32)
        o.data.polygons.foreach_get('material_index', mi)
        pm = printed_mask(o)
        a = np.array([''] * len(mi), dtype=object)
        for i, m in enumerate(mi):
            nm = names[m]
            if pm[i]:
                a[i] = 'print'
            elif nm in KEYCAP_MATS:
                a[i] = 'keycaps'
            else:
                for k, s in SHELL.items():
                    if nm in s:
                        a[i] = k
        fa[o] = a
    return fa


# Long printed strips (fascia, rear plate, underside strip...) would cap the print atlas scale at about
# 2048 px / 0.4 m. Their printed faces are cut by planes of constant world x / y (a few extra triangles), and
# the unwrap splits the islands along those cuts.
MAX_PRINT_SPAN = 0.10
CUTS = []                  # (axis, world coordinate)
face_atlas = classify()
tris_before = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes)
for o in list(face_atlas):
    for axis in (0, 1):
        fa = classify()[o] if CUTS else face_atlas[o]
        sel = np.nonzero(fa == 'print')[0]
        if not len(sel):
            break
        mw = o.matrix_world
        me = o.data
        cs = [(mw @ me.vertices[v].co)[axis] for i in sel for v in me.polygons[i].vertices]
        span = max(cs) - min(cs)
        if span <= MAX_PRINT_SPAN:
            continue
        n = math.ceil(span / MAX_PRINT_SPAN)
        planes = [min(cs) + span * k / n for k in range(1, n)]
        bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
        tag = bm.faces.layers.int.new('prt')
        for i in sel:
            bm.faces[i][tag] = 1
        m3 = mw.to_3x3()
        nw = Vector((1.0, 0.0, 0.0)) if axis == 0 else Vector((0.0, 1.0, 0.0))
        for c in planes:
            faces = [f for f in bm.faces if f[tag]]
            geom = list({e for f in faces for e in f.edges}) + list({v for f in faces for v in f.verts}) + faces
            co = mw.inverted() @ (nw * c)
            no = (m3.transposed() @ nw).normalized()
            bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-7, plane_co=co, plane_no=no)
            CUTS.append((axis, c))
        bm.faces.layers.int.remove(tag)
        bm.to_mesh(me); bm.free()
        me.update()
        log('cut', o.name, 'xy'[axis], 'print span %.0f mm at' % (span * 1000), ['%.3f' % x for x in planes])
face_atlas = classify()
log('print cuts added', sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes) - tris_before, 'tris')
for k in SIZE:
    n = sum(int((a == k).sum()) for a in face_atlas.values())
    log('atlas', k, n, 'faces in', sum(1 for a in face_atlas.values() if (a == k).any()), 'objects')


def build_job(name, pick):
    """World-space copy of the faces pick(o) selects, joined into one object; faces carry src_o / src_f."""
    srcs = [o for o in meshes if o in face_atlas and pick(o).any()]
    parts = []
    for idx, o in enumerate(srcs):
        me = o.data.copy()
        n = len(me.polygons)
        at = me.attributes.new('src_o', 'INT', 'FACE'); at.data.foreach_set('value', [meshes.index(o)] * n)
        at = me.attributes.new('src_f', 'INT', 'FACE'); at.data.foreach_set('value', list(range(n)))
        sel = pick(o)
        bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if not sel[f.index]], context='FACES')
        bm.to_mesh(me); bm.free()
        me.transform(o.matrix_world)
        ob = D.objects.new(name + '_part', me)
        scene.collection.objects.link(ob)
        parts.append(ob)
    bpy.ops.object.select_all(action='DESELECT')
    for p in parts:
        p.select_set(True)
    vl.objects.active = parts[0]
    bpy.ops.object.join()
    job = vl.objects.active
    job.name = job.data.name = name
    return job, srcs


def loop_map(job):
    """For every job loop: (source object, source loop index). Checks the positions match."""
    me = job.data
    n = len(me.polygons)
    so = np.empty(n, np.int32); me.attributes['src_o'].data.foreach_get('value', so)
    sf = np.empty(n, np.int32); me.attributes['src_f'].data.foreach_get('value', sf)
    lt = np.empty(n, np.int32); me.polygons.foreach_get('loop_total', lt)
    ls = np.empty(n, np.int32); me.polygons.foreach_get('loop_start', ls)
    jv = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', jv)
    jco = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', jco)
    jco = jco.reshape(-1, 3)
    out = {}
    for oi in np.unique(so):
        o = meshes[oi]
        sm = o.data
        sls = np.empty(len(sm.polygons), np.int32); sm.polygons.foreach_get('loop_start', sls)
        faces = np.nonzero(so == oi)[0]
        jl = np.concatenate([np.arange(ls[f], ls[f] + lt[f]) for f in faces])
        sl = np.concatenate([np.arange(sls[sf[f]], sls[sf[f]] + lt[f]) for f in faces])
        sv = np.empty(len(sm.loops), np.int32); sm.loops.foreach_get('vertex_index', sv)
        sco = np.empty(len(sm.vertices) * 3, np.float32); sm.vertices.foreach_get('co', sco)
        sco = sco.reshape(-1, 3)
        mw = np.array(o.matrix_world)
        w = sco[sv[sl]] @ mw[:3, :3].T + mw[:3, 3]
        err = np.abs(w - jco[jv[jl]]).max()
        assert err < 1e-5, (o.name, err)
        out[o] = (jl, sl)
    return out


def shelf_pack(me, uv, comps, S, margin_px=6):
    """Pack rectangular flat regions (lists of face indices) into 0..1 with a shelf packer, as large as fits.
    Blender's packer left most of the square empty on these thin strips."""
    loops = []
    for c in comps:
        loops.append(np.concatenate([np.arange(me.polygons[i].loop_start, me.polygons[i].loop_start + me.polygons[i].loop_total) for i in c]))
    rects = []
    for c, li in zip(comps, loops):
        # turn each region to its smallest bounding box (candidate angles: the directions of its edges)
        best = None
        for i in c:
            p = me.polygons[i]
            f = uv[p.loop_start:p.loop_start + p.loop_total]
            for d in np.roll(f, -1, 0) - f:
                if np.hypot(*d) < 1e-9:
                    continue
                a = math.atan2(d[1], d[0])
                r = np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])
                q = uv[li] @ r.T
                area = np.prod(q.max(0) - q.min(0))
                if best is None or area < best[0]:
                    best = (area, q)
        q = best[1] - best[1].min(0)
        w, h = q.max(0)
        if w < h:                                  # lay every region landscape
            q = np.stack([q[:, 1], w - q[:, 0]], 1)
            w, h = h, w
        uv[li] = q
        rects.append((w, h))
    m = margin_px / S
    order = sorted(range(len(rects)), key=lambda i: -rects[i][1])

    def fit(sc):
        x = y = m
        row = 0.0
        pos = {}
        for i in order:
            w, h = rects[i][0] * sc, rects[i][1] * sc
            if w + 2 * m > 1:
                return None
            if x + w + m > 1:
                x, y, row = m, y + row + m, 0.0
            pos[i] = (x, y)
            x += w + m
            row = max(row, h)
        return pos if y + row + m <= 1 else None

    lo, hi = 0.0, 1.0
    while fit(hi):
        hi *= 2
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if fit(mid) else (lo, mid)
    pos = fit(lo)
    for i, li in enumerate(loops):
        uv[li] = uv[li] * lo + np.array(pos[i])
    return uv


def island_unwrap(job, S, weight_of_face):
    """Unwrap (smart project, or a planar projection for the print job), give every island one density times its weight, pack. Returns px/mm at weight 1.
    The unwrap runs on a copy with a single UV layer (the job keeps 'print' for the bake) and is copied back."""
    tmp_me = job.data.copy()
    while tmp_me.uv_layers:
        tmp_me.uv_layers.remove(tmp_me.uv_layers[0])
    tmp_me.uv_layers.new(name='AtlasUV')
    planar = job.name == 'print'
    if planar:
        # printed faces are flat: split at the strip cuts and at every crease, then project each connected flat
        # region onto its own plane (exact scale, no smart-project stretch on the concave n-gons)
        bm = bmesh.new(); bm.from_mesh(tmp_me)
        cut = {e for e in bm.edges if any(abs(e.verts[0].co[ax] - c) < 1e-5 and abs(e.verts[1].co[ax] - c) < 1e-5 for ax, c in CUTS)}
        ncut = len(cut)
        for e in bm.edges:
            if len(e.link_faces) == 2 and e.link_faces[0].normal.angle(e.link_faces[1].normal, 0.0) > math.radians(1):
                cut.add(e)
        bmesh.ops.split_edges(bm, edges=list(cut))
        bm.faces.ensure_lookup_table()
        bm.faces.index_update()
        uvl = bm.loops.layers.uv['AtlasUV']
        seen = set()
        ncomp = 0
        comps = []
        for f in bm.faces:
            if f in seen:
                continue
            comp, stack = [], [f]
            seen.add(f)
            while stack:
                g = stack.pop()
                comp.append(g)
                for e in g.edges:
                    for h in e.link_faces:
                        if h not in seen:
                            seen.add(h)
                            stack.append(h)
            comps.append([g.index for g in comp])
            n = sum((g.normal * g.calc_area() for g in comp), Vector()).normalized()
            t = n.orthogonal().normalized()
            bt = n.cross(t)
            w = max(weight_of_face[g.index] for g in comp)
            pts = [(w * l.vert.co.dot(t), w * l.vert.co.dot(bt)) for g in comp for l in g.loops]
            u0, v0 = min(p[0] for p in pts), min(p[1] for p in pts)
            ox = 0.5 * ncomp          # regions on parallel planes would overlap: lay them out apart before packing
            ncomp += 1
            for g in comp:
                for l in g.loops:
                    l[uvl].uv = (w * l.vert.co.dot(t) - u0 + ox, w * l.vert.co.dot(bt) - v0)
        bm.to_mesh(tmp_me); bm.free()
        assert len(tmp_me.loops) == len(job.data.loops) and len(tmp_me.polygons) == len(job.data.polygons)
        lt1 = np.empty(len(tmp_me.polygons), np.int32); tmp_me.polygons.foreach_get('loop_start', lt1)
        lt2 = np.empty(len(job.data.polygons), np.int32); job.data.polygons.foreach_get('loop_start', lt2)
        assert np.array_equal(lt1, lt2)

        def loop_co(m):
            v = np.empty(len(m.loops), np.int32); m.loops.foreach_get('vertex_index', v)
            c = np.empty(len(m.vertices) * 3, np.float32); m.vertices.foreach_get('co', c)
            return c.reshape(-1, 3)[v]
        assert np.abs(loop_co(tmp_me) - loop_co(job.data)).max() < 1e-7
        log('  split', ncut, 'cut edges,', len(cut) - ncut, 'crease edges')
    tmp = D.objects.new(job.name + '_unwrap', tmp_me)
    scene.collection.objects.link(tmp)
    only(tmp)
    if not planar:
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0, area_weight=0.0,
                                 correct_aspect=False, scale_to_bounds=False)
        bpy.ops.object.mode_set(mode='OBJECT')
    me = tmp_me
    uv = np.empty(len(me.loops) * 2, np.float64)
    me.uv_layers['AtlasUV'].data.foreach_get('uv', uv)
    uv = uv.reshape(-1, 2)
    for isl in ([] if planar else mesh_utils.mesh_linked_uv_islands(me)):     # planar UVs are metric already
        li = np.concatenate([np.arange(me.polygons[i].loop_start, me.polygons[i].loop_start + me.polygons[i].loop_total)
                             for i in isl])
        a3 = sum(me.polygons[i].area for i in isl)
        a2 = 0.0
        for i in isl:
            p = me.polygons[i]
            q = uv[p.loop_start:p.loop_start + p.loop_total]
            a2 += abs(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1])) / 2
        if a2 < 1e-14:
            continue
        s = math.sqrt(a3 / a2) * max(weight_of_face[i] for i in isl)
        c = uv[li].mean(0)
        uv[li] = c + (uv[li] - c) * s
    pre = uv.copy()
    top = max(weight_of_face)
    sel = [(p.loop_start, p.loop_start + p.loop_total) for p in me.polygons if weight_of_face[p.index] == top]
    sel_a3 = sum(p.area for p in me.polygons if weight_of_face[p.index] == top)   # edit mode invalidates polygon refs

    def density(u):
        a2 = sum(abs(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1])) / 2
                 for q in (u[a:b] for a, b in sel))
        return S * math.sqrt(a2 / sel_a3) / 1000.0

    # the packer's result varies run to run: try both shape methods a few times and keep the densest
    if planar:
        uv = shelf_pack(me, uv, comps, S)
        best_d = density(uv)
    else:
        # the packer's result varies run to run: try both shape methods a few times and keep the densest
        best_d, best_uv = -1.0, None
        for shape in ('AABB', 'CONCAVE', 'CONCAVE', 'AABB'):
            me.uv_layers['AtlasUV'].data.foreach_set('uv', pre.reshape(-1))
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_all(action='SELECT')
            bpy.ops.uv.select_all(action='SELECT')
            bpy.ops.uv.pack_islands(rotate=True, scale=True, shape_method=shape, margin_method='FRACTION', margin=4.0 / S)
            bpy.ops.object.mode_set(mode='OBJECT')
            me.uv_layers['AtlasUV'].data.foreach_get('uv', uv.reshape(-1))
            d = density(uv)
            if d > best_d:
                best_d, best_uv = d, uv.copy()
        uv = best_uv
    D.objects.remove(tmp)
    D.meshes.remove(tmp_me)
    lay = job.data.uv_layers.new(name='AtlasUV')
    lay.data.foreach_set('uv', uv.reshape(-1).astype(np.float32))
    job.data.uv_layers.active = lay
    for l in job.data.uv_layers:
        l.active_render = (l.name == 'AtlasUV')
    return best_d


# ---------------------------------------------------------------- 3. bake helpers
def new_img(name, S, colorspace, float_buffer=False):
    im = D.images.new(name, S, S, alpha=False, float_buffer=float_buffer)
    im.colorspace_settings.name = colorspace
    return im


def px(im):
    S = im.size[0]
    a = np.empty(S * S * 4, np.float32)
    im.pixels.foreach_get(a)
    return a.reshape(S, S, 4)


def save(im, arr, fname, size=None):
    im.pixels.foreach_set(arr.reshape(-1))
    if size and size != im.size[0]:
        im.scale(size, size)
    im.filepath_raw = os.path.join(WORK, fname)
    im.file_format = 'PNG'
    im.save()
    return im


def principled(m):
    return next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def prep(mats, im):
    for m in mats:
        nt = m.node_tree
        if 'BAKE_IMG' not in nt.nodes:
            n = nt.nodes.new('ShaderNodeTexImage'); n.name = 'BAKE_IMG'
            e = nt.nodes.new('ShaderNodeEmission'); e.name = 'BAKE_EMIT'
        n = nt.nodes['BAKE_IMG']
        n.image = im
        for o in nt.nodes:
            o.select = False
        n.select = True
        nt.nodes.active = n


def emit(mats, what):
    """Route base colour / grain height / coverage to an emission shader; None restores the BSDF."""
    for m in mats:
        nt = m.node_tree
        p = principled(m)
        out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output)
        e = nt.nodes['BAKE_EMIT']
        for l in list(e.inputs['Color'].links):
            nt.links.remove(l)
        if what is None:
            nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
            continue
        if what == 'base':
            s = p.inputs['Base Color']
            if s.is_linked:
                nt.links.new(s.links[0].from_socket, e.inputs['Color'])
            else:
                e.inputs['Color'].default_value = s.default_value[:]
        elif what == 'one':
            e.inputs['Color'].default_value = (1, 1, 1, 1)
        elif what == 'grain':
            if 'GRAIN' not in nt.nodes:
                tc = nt.nodes.new('ShaderNodeTexCoord')
                nz = nt.nodes.new('ShaderNodeTexNoise'); nz.name = 'GRAIN'
                nz.inputs['Scale'].default_value = GRAIN_SCALE
                nz.inputs['Detail'].default_value = 3.0
                nz.inputs['Roughness'].default_value = 0.55
                nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
            nt.links.new(nt.nodes['GRAIN'].outputs['Fac'], e.inputs['Color'])
        nt.links.new(e.outputs['Emission'], out.inputs['Surface'])


def bake(job, kind, samples, margin=4):
    scene.cycles.samples = samples
    bk = scene.render.bake
    bk.margin, bk.use_selected_to_active, bk.use_clear, bk.target = margin, False, True, 'IMAGE_TEXTURES'
    only(job)
    bpy.ops.object.bake(type=kind)


def texel_size(me, S):
    uv = np.empty(len(me.loops) * 2, np.float64)
    me.uv_layers['AtlasUV'].data.foreach_get('uv', uv)
    uv = uv.reshape(-1, 2)
    a2 = a3 = 0.0
    for p in me.polygons:
        q = uv[p.loop_start:p.loop_start + p.loop_total]
        a2 += abs(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1])) / 2
        a3 += p.area
    return math.sqrt(a3 / a2) / S


def dilate(h, inside, n=24):
    h, m = h * inside, inside.copy()
    for _ in range(n):
        acc, cnt = np.zeros_like(h), np.zeros(h.shape, np.float32)
        for ax, d in ((0, 1), (0, -1), (1, 1), (1, -1)):
            acc += np.roll(h * m, d, ax)
            cnt += np.roll(m, d, ax)
        new = (~m) & (cnt > 0)
        if not new.any():
            break
        h[new] = acc[new] / cnt[new]
        m = m | new
    return h


def normal_from_height(h, ts):
    """Tangent-space normal map (OpenGL / glTF convention) from heights in metres, texel size ts metres."""
    du = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * ts)
    dv = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * ts)
    n = np.stack([-du, -dv, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    out = np.ones(h.shape + (4,), np.float32)
    out[:, :, :3] = n * 0.5 + 0.5
    return out


occl_ng = D.node_groups.get('glTF Material Output')       # the exporter's occlusion socket
if occl_ng is None:
    occl_ng = D.node_groups.new('glTF Material Output', 'ShaderNodeTree')
    occl_ng.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')


def atlas_material(name, col, orm=None, nrm=None, rough=None):
    am = D.materials.new(name)
    am.use_nodes = True
    nt = am.node_tree
    p = principled(am)
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = col
    nt.links.new(t.outputs['Color'], p.inputs['Base Color'])
    if orm is not None:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = orm
        sep = nt.nodes.new('ShaderNodeSeparateColor')
        g = nt.nodes.new('ShaderNodeGroup'); g.node_tree = occl_ng
        nt.links.new(t.outputs['Color'], sep.inputs['Color'])
        nt.links.new(sep.outputs[0], g.inputs['Occlusion'])
        nt.links.new(sep.outputs[1], p.inputs['Roughness'])
        nt.links.new(sep.outputs[2], p.inputs['Metallic'])
    else:
        p.inputs['Roughness'].default_value = rough
        p.inputs['Metallic'].default_value = 0.0
    if nrm is not None:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = nrm
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nt.links.new(t.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], p.inputs['Normal'])
    return am


# ---------------------------------------------------------------- 4. bake the atlases
new_uv = {o: np.zeros((len(o.data.loops), 2), np.float32) for o in face_atlas}
new_mat = {o: [None] * len(o.data.polygons) for o in face_atlas}
report = {}
for key in ('bbc_shell', 'cumana_shell', 'print', 'keycaps'):
    S = SIZE[key]
    job, srcs = build_job(key, lambda o, k=key: face_atlas[o] == k)
    me = job.data
    mats = [m for m in me.materials if m]
    log(key, len(srcs), 'objects', len(me.polygons), 'faces, atlas', S)
    if key == 'keycaps':
        me.uv_layers.active = me.uv_layers['UVMap']
        dens = None
    else:
        names = [m.name if m else '' for m in me.materials]
        mi = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('material_index', mi)
        w = [PRINT_W.get(names[i], 1.0) for i in mi] if key == 'print' else [1.0] * len(mi)
        dens = island_unwrap(job, S, w)
        log(key, 'density %.2f px/mm (weight 1)' % dens)
    report[key] = dens

    # the sources are hidden while baking; the faces of theirs outside this atlas stay as occluders
    occ = None
    if key != 'keycaps':
        rest = [o for o in srcs if (face_atlas[o] != key).any()]
        if rest:
            occ, _ = build_job(key + '_occluders', lambda o, k=key: face_atlas[o] != k if o in rest else np.zeros(len(face_atlas[o]), bool))
    for o in meshes:
        o.hide_render = (o in srcs) or (o.name in AO_HIDE)
    if key == 'keycaps':
        for o in meshes:
            o.hide_render = o in srcs

    prep(mats, None)
    col = new_img(f'{key}_basecolor', S, 'sRGB')
    prep(mats, col); emit(mats, 'base'); bake(job, 'EMIT', 16 if key in ('print', 'keycaps') else 4, margin=8)
    log(key, 'base colour')
    emit(mats, None)
    orm_im = nrm_im = None
    if key != 'keycaps':
        rgh = new_img(f'{key}_rough_tmp', S, 'Non-Color')
        prep(mats, rgh); bake(job, 'ROUGHNESS', 4)
        aoi = new_img(f'{key}_ao_tmp', S, 'Non-Color')
        prep(mats, aoi); bake(job, 'AO', 96)
        log(key, 'roughness, occlusion')
        ao = px(aoi)[:, :, 0]
        r = px(rgh)[:, :, 0]
        if key == 'bbc_shell':
            hgt = new_img('bbc_shell_height_tmp', S, 'Non-Color', float_buffer=True)
            prep(mats, hgt); emit(mats, 'grain'); bake(job, 'EMIT', 4, margin=0)
            ins = new_img('bbc_shell_inside_tmp', S, 'Non-Color')
            prep(mats, ins); emit(mats, 'one'); bake(job, 'EMIT', 1, margin=0)
            emit(mats, None)
            g = px(hgt)[:, :, 0] - 0.5
            inside = px(ins)[:, :, 0] > 0.5
            g = dilate(g, inside)
            g = np.clip((g - g[inside].mean()) / (4 * g[inside].std()), -0.5, 0.5)
            ts = texel_size(me, S)
            log(key, 'grain; texel %.3f mm' % (ts * 1000))
            r = np.clip(r + GRAIN_ROUGH * g * 2, 0.0, 1.0)
            nrm_im = new_img('bbc_shell_normal', S, 'Non-Color')
            save(nrm_im, normal_from_height(g * GRAIN_HEIGHT, ts), 'bbc_shell_normal.png')
            for im in (hgt, ins):
                D.images.remove(im)
        c = px(col)
        c[:, :, :3] *= (1.0 - AO_IN_COLOR * (1.0 - ao))[:, :, None]
        c[:, :, 3] = 1.0
        orm = np.ones((S, S, 4), np.float32)
        orm[:, :, 0], orm[:, :, 1], orm[:, :, 2] = ao, r, 0.0
        orm_im = new_img(f'{key}_orm', S, 'Non-Color')
        save(orm_im, orm, f'{key}_orm.png', ORM_SIZE[key])
        save(col, c, f'{key}_basecolor.png')
        for im in (rgh, aoi):
            D.images.remove(im)
    else:
        c = px(col); c[:, :, 3] = 1.0
        save(col, c, 'keycaps_basecolor.png')

    # write the atlas UVs back to the sources and note each face's new material
    if key == 'keycaps':
        # NOTES keeps the red and black key materials apart for the app; both read the one baked texture
        rough = principled(D.materials['bbc_keycap_black']).inputs['Roughness'].default_value
        kmat = {}
        for nm in sorted(KEYCAP_MATS):
            D.materials[nm].name = nm + '_src'
            kmat[nm + '_src'] = atlas_material(nm, col, rough=rough)
        for o in srcs:
            names = mat_names(o)
            mi = np.empty(len(o.data.polygons), np.int32); o.data.polygons.foreach_get('material_index', mi)
            new_mat[o] = [kmat[names[mi[i]]] if face_atlas[o][i] == key else new_mat[o][i] for i in range(len(mi))]
    else:
        am = atlas_material({'bbc_shell': 'bbc_case_plastic_baked', 'cumana_shell': 'cumana_body_baked',
                             'print': 'bbc_cumana_print_baked'}[key], col, orm_im, nrm_im)
        juv = np.empty(len(me.loops) * 2, np.float32)
        me.uv_layers['AtlasUV'].data.foreach_get('uv', juv)
        juv = juv.reshape(-1, 2)
        for o, (jl, sl) in loop_map(job).items():
            new_uv[o][sl] = juv[jl]
            for i in np.nonzero(face_atlas[o] == key)[0]:
                new_mat[o][i] = am
    for o in meshes:
        o.hide_render = False
    for ob in (job, occ):
        if ob:
            m2 = ob.data
            D.objects.remove(ob)
            D.meshes.remove(m2)
    for m in mats:
        nt = m.node_tree
        for n in ('BAKE_IMG', 'BAKE_EMIT', 'GRAIN'):
            if n in nt.nodes:
                nt.nodes.remove(nt.nodes[n])
        emit_restore = principled(m)
        out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output)
        nt.links.new(emit_restore.outputs['BSDF'], out.inputs['Surface'])


# ---------------------------------------------------------------- 5. materials, UVs
def flatten_print_material(m):
    """A print material keeps only its unprinted faces: base colour = its plain RGB."""
    nt = m.node_tree
    p = principled(m)
    rgb = next((n for n in nt.nodes if n.type == 'RGB'), None)
    if p.inputs['Base Color'].is_linked:
        for l in list(p.inputs['Base Color'].links):
            nt.links.remove(l)
        if rgb:
            p.inputs['Base Color'].default_value = rgb.outputs[0].default_value[:]
    for n in list(nt.nodes):
        if n.type in ('RGB', 'UVMAP', 'TEX_IMAGE', 'MIX'):
            nt.nodes.remove(n)


for o in face_atlas:
    me = o.data
    old = list(me.materials)
    mi = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('material_index', mi)
    per_face = [new_mat[o][i] or old[mi[i]] for i in range(len(mi))]
    uniq = []
    for m in per_face:
        if m not in uniq:
            uniq.append(m)
    me.materials.clear()
    for m in uniq:
        me.materials.append(m)
    me.polygons.foreach_set('material_index', np.array([uniq.index(m) for m in per_face], np.int32))
    if (face_atlas[o] == 'keycaps').any():
        for l in [l for l in me.uv_layers if l.name != 'UVMap']:
            me.uv_layers.remove(l)
    else:
        for l in list(me.uv_layers):
            me.uv_layers.remove(l)
        lay = me.uv_layers.new(name='UVMap')
        lay.data.foreach_set('uv', new_uv[o].reshape(-1))
    me.update()

for nm in PRINT_W:
    if nm in D.materials:
        flatten_print_material(D.materials[nm])

# ribbon: flatten the 10 mm tile over the base colour, keep its tiling print UV as the only UVMap
rm = D.materials['bbc_ribbon_cable']
nt = rm.node_tree
tile = next(n for n in nt.nodes if n.type == 'TEX_IMAGE').image
base = next(n for n in nt.nodes if n.type == 'RGB').outputs[0].default_value[:3]
w, h = tile.size
a = np.empty(w * h * 4, np.float32); tile.pixels.foreach_get(a); a = a.reshape(h, w, 4)
flat = np.ones_like(a)
# the RGB node holds linear colour; the PNG holds sRGB: mix in display space like the sRGB-tagged texture would read
lin2s = lambda x: np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(np.maximum(x, 0), 1 / 2.4) - 0.055)
bs = lin2s(np.array(base, np.float32))
flat[:, :, :3] = bs * (1 - a[:, :, 3:4]) + a[:, :, :3] * a[:, :, 3:4]
rib = D.images.new('bbc_ribbon_cable_flat', w, h, alpha=False)
rib.pixels.foreach_set(flat.reshape(-1))
rib.scale(1024, 256)
rib.filepath_raw = os.path.join(WORK, 'bbc_ribbon_cable_flat.png'); rib.file_format = 'PNG'; rib.save()
for n in list(nt.nodes):
    if n.type in ('RGB', 'UVMAP', 'TEX_IMAGE', 'MIX'):
        nt.nodes.remove(n)
t = nt.nodes.new('ShaderNodeTexImage'); t.image = rib; t.extension = 'REPEAT'
nt.links.new(t.outputs['Color'], principled(rm).inputs['Base Color'])
rme = RIBBON.data
rme.uv_layers.remove(rme.uv_layers['UVMap'])
rme.uv_layers['print'].name = 'UVMap'

for o in meshes:
    assert len(o.data.uv_layers) == 1 and o.data.uv_layers[0].name == 'UVMap', o.name
for k in list(D.materials):
    if k.users == 0:
        D.materials.remove(k)
D.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)

# ---------------------------------------------------------------- 6. origin: floor centre of case + cover
vl.update()
pts = [D.objects[n].matrix_world @ Vector(c) for n in ('bbc_case', 'cumana_body') for c in D.objects[n].bound_box]
cx = (min(p.x for p in pts) + max(p.x for p in pts)) / 2
cy = (min(p.y for p in pts) + max(p.y for p in pts)) / 2
zmin = min((o.matrix_world @ v.co).z for o in meshes for v in o.data.vertices)
for r in roots:
    r.location.x -= cx
    r.location.y -= cy
    r.location.z -= zmin
vl.update()
log('origin shift x %.4f y %.4f z %.4f' % (-cx, -cy, -zmin))

# ---------------------------------------------------------------- 7. export
bpy.ops.object.select_all(action='DESELECT')
for o in keep:
    o.select_set(True)
vl.objects.active = roots[0]
bpy.ops.export_scene.gltf(filepath=GLB, export_format='GLB', use_selection=True, export_apply=False, export_yup=True,
                          export_materials='EXPORT', export_image_format='WEBP', export_image_quality=WEBP_QUALITY,
                          export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
                          export_draco_position_quantization=15, export_draco_normal_quantization=10,
                          export_draco_texcoord_quantization=14, export_extras=False,
                          export_cameras=False, export_lights=False, export_animations=False)
tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes)
log('EXPORTED', GLB, os.path.getsize(GLB), 'bytes', tris, 'tris', len(meshes), 'mesh nodes',
    'density', {k: round(v, 2) for k, v in report.items() if v})
if '--no-copy' not in argv:
    shutil.copy2(GLB, os.path.join(PUBLIC, NAME + '.glb'))
    log('COPIED', os.path.join(PUBLIC, NAME + '.glb'))

# ---------------------------------------------------------------- 8. optional check render of the GLB
if '--check-render' in argv:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=GLB)
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
    sc.view_settings.view_transform = 'AgX'
    w = bpy.data.worlds.new('w'); sc.world = w
    w.color = (0.35, 0.36, 0.38)
    bpy.ops.mesh.primitive_plane_add(size=4)
    fl = bpy.context.object
    fm = bpy.data.materials.new('floor'); principled_floor = fm.node_tree.nodes.get('Principled BSDF')
    principled_floor.inputs['Base Color'].default_value = (0.25, 0.26, 0.28, 1)
    fl.data.materials.append(fm)
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(-35))
    sc.collection.objects.link(sun)
    area = bpy.data.objects.new('fill', bpy.data.lights.new('fill', 'AREA'))
    area.data.energy, area.data.size = 120, 1.5
    area.location = (-0.8, -0.9, 0.9)
    sc.collection.objects.link(area)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    cam.data.lens = 50
    cam.location = (0.42, -1.05, 0.62)
    sc.collection.objects.link(cam)
    tgt = bpy.data.objects.new('tgt', None); tgt.location = (0.0, -0.02, 0.02)
    sc.collection.objects.link(tgt)
    c = cam.constraints.new('TRACK_TO'); c.target = tgt; c.track_axis = 'TRACK_NEGATIVE_Z'; c.up_axis = 'UP_Y'
    sc.camera = cam
    out = os.path.join(MODEL, 'renders', 'final', 'glb_check.png')
    sc.render.filepath = out
    bpy.ops.render.render(write_still=True)
    log('RENDERED', out)
