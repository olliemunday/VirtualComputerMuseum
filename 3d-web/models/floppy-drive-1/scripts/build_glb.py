"""Optimised GLB export of sony_mpf920_beige.blend. Never saves the .blend.
Usage: blender -b sony_mpf920_beige.blend --python build_glb.py -- OUT.glb
"""
import bpy, sys, re, os, collections, tempfile

OUT = sys.argv[sys.argv.index('--') + 1]
SMALL = 0.006          # parts under 6 mm get a single-segment bevel
TEX_MAX = 1024

def log(*a): print("BUILD", *a, flush=True)

def stats():
    dg = bpy.context.evaluated_depsgraph_get(); t = 0
    for o in bpy.context.scene.objects:
        if o.type == 'MESH':
            e = o.evaluated_get(dg); m = e.to_mesh()
            t += sum(len(p.vertices) - 2 for p in m.polygons); e.to_mesh_clear()
    return t

# 1. Studio rig out (cameras, lights).
for o in list(bpy.data.objects):
    if o.type in ('CAMERA', 'LIGHT'):
        bpy.data.objects.remove(o)
log("tris before", stats())

# 2. Cheaper bevels on tiny parts.
for o in bpy.data.objects:
    if o.type == 'MESH' and max(o.dimensions) < SMALL:
        for md in o.modifiers:
            if md.type == 'BEVEL': md.segments = 1

# 2b. Trim interior: drop every part no outside ray can reach with the drive closed.
#     Rays come from 96 directions on a sphere, aimed at up to 96 sample points
#     (vertices + face centres) of each part. A part counts as visible if any ray's
#     first hit is on it, or lands within TOL of its sample (coplanar decals/markings).
#     Parts behind the bottom-plate windows or the rear apertures survive naturally.
import math, random
from mathutils import Vector
from mathutils.bvhtree import BVHTree
TRIM = '--no-trim' not in sys.argv
if TRIM:
    TOL, NDIR, NSAMP = 0.00005, 96, 96
    dg = bpy.context.evaluated_depsgraph_get()
    parts = [o for o in bpy.data.objects if o.type in ('MESH', 'FONT', 'CURVE')]
    verts, polys, owner, samples = [], [], [], {}
    rnd = random.Random(1)
    for idx, o in enumerate(parts):
        e = o.evaluated_get(dg); m = e.to_mesh(); mw = o.matrix_world
        base_i = len(verts); vw = [mw @ v.co for v in m.vertices]; verts += vw
        for p in m.polygons:
            polys.append([base_i + i for i in p.vertices]); owner.append(idx)
        pts = vw + [mw @ p.center for p in m.polygons]
        samples[idx] = rnd.sample(pts, min(NSAMP, len(pts))) if pts else []
        e.to_mesh_clear()
    bvh = BVHTree.FromPolygons(verts, polys, epsilon=0.0)
    lo = Vector([min(v[i] for v in verts) for i in range(3)]); hi = Vector([max(v[i] for v in verts) for i in range(3)])
    centre, far = (lo + hi) / 2, (hi - lo).length * 2
    golden = math.pi * (3 - math.sqrt(5))
    dirs = []
    for k in range(NDIR):
        z = 1 - 2 * (k + 0.5) / NDIR; r = math.sqrt(1 - z * z)
        dirs.append(Vector((r * math.cos(golden * k), r * math.sin(golden * k), z)))
    visible = set()
    for idx, pts in samples.items():
        for s in pts:
            if idx in visible: break
            for d in dirs:
                origin = s + d * far
                hit, _, fi, dist = bvh.ray_cast(origin, -d, far * 2)
                if hit is None: continue
                if owner[fi] == idx or (hit - s).length < TOL:
                    visible.add(idx); break
    gone = collections.Counter()
    for idx, o in enumerate(parts):
        if idx not in visible:
            gone[next((c.name for c in o.users_collection), '?')] += 1
            bpy.data.objects.remove(o)
    if '--diag' in sys.argv:
        dgx = bpy.context.evaluated_depsgraph_get(); agg = collections.Counter(); cnt = collections.Counter()
        for o in bpy.data.objects:
            if o.type in ('MESH','FONT','CURVE'):
                e = o.evaluated_get(dgx); m = e.to_mesh(); k = (next((c.name for c in o.users_collection), '?'), re.sub(r'[\s.]*\d+$', '', o.name.split(' · ')[0])[:40])
                agg[k] += sum(len(q.vertices) - 2 for q in m.polygons); cnt[k] += 1; e.to_mesh_clear()
        for k, v in agg.most_common(25): log("kept", v, cnt[k], k)
    log("trim: kept", len(visible), "of", len(parts), "removed by collection", dict(gone))

# 3. Merge duplicate materials (".001" copies) and images.
def base(n): return re.sub(r'\.\d{3}$', '', n)
mats = {m.name: m for m in bpy.data.materials}
for o in bpy.data.objects:
    for s in o.material_slots:
        if s.material and base(s.material.name) != s.material.name and base(s.material.name) in mats:
            s.material = mats[base(s.material.name)]
imgs = {i.name: i for i in bpy.data.images}
for m in bpy.data.materials:
    if m.node_tree:
        for n in m.node_tree.nodes:
            if n.type == 'TEX_IMAGE' and n.image and base(n.image.name) != n.image.name and base(n.image.name) in imgs:
                n.image = imgs[base(n.image.name)]

# 4. Downscale textures to TEX_MAX (in memory only).
for i in bpy.data.images:
    if i.source == 'FILE' and i.size[0] and max(i.size) > TEX_MAX:
        f = TEX_MAX / max(i.size); i.scale(int(i.size[0] * f), int(i.size[1] * f))

# 4b. Bump(height) -> tangent-space normal maps; glTF has no bump, and the exporter would
#     otherwise put the raw grayscale height in the normal slot.
import numpy as np
def height_to_normal(img, strength):
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[..., :3].mean(axis=2)
    dx = (np.roll(px, -1, 1) - np.roll(px, 1, 1)) * 0.5
    dy = (np.roll(px, -1, 0) - np.roll(px, 1, 0)) * 0.5
    nx, ny, nz = -dx * strength, -dy * strength, np.ones_like(px)
    l = np.sqrt(nx * nx + ny * ny + nz * nz)
    out = np.dstack([nx / l * 0.5 + 0.5, ny / l * 0.5 + 0.5, nz / l * 0.5 + 0.5, np.ones_like(px)])
    n = bpy.data.images.new(img.name + '_normal', w, h, alpha=False)
    n.colorspace_settings.name = 'Non-Color'
    n.pixels.foreach_set(out.astype(np.float32).ravel()); n.pack()
    return n
done = {}
for m in bpy.data.materials:
    if not m.node_tree: continue
    nt = m.node_tree
    for b in [n for n in nt.nodes if n.type == 'BUMP']:
        hl = b.inputs['Height'].links
        if not hl or hl[0].from_node.type != 'TEX_IMAGE': continue
        tex = hl[0].from_node
        k = (tex.image.name, round(b.inputs['Strength'].default_value, 3), round(b.inputs['Distance'].default_value, 5))
        if k not in done:
            # scale gradient by strength * distance relative to texel size (empirical, tuned for micro-grain)
            done[k] = height_to_normal(tex.image, 8.0 * b.inputs['Strength'].default_value)
        tex.image = done[k]
        nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = 1.0
        nt.links.new(tex.outputs['Color'], nm.inputs['Color'])
        for l in list(b.outputs['Normal'].links):
            nt.links.new(nm.outputs['Normal'], l.to_socket)
        nt.nodes.remove(b)
log("normal maps", list(done))

# 5. Apply modifiers, then join per (group, material) into few meshes.
EJECT = bpy.data.objects['EJECT BUTTON | moving actuator']
KEEP = {  # node name -> objects kept as their own movable node
    'Eject button actuator': [c for c in EJECT.children_recursive if c.type == 'MESH'],
    'Disk shutter': [bpy.data.objects['Disk shutter | single flush plate']],
}
kept = {o for v in KEEP.values() for o in v}

def group_of(o):
    for c in o.users_collection:
        if c.name[:2].isdigit(): return re.sub(r'^\d+\s*•\s*', '', c.name)
    return 'Details'

def props(name):
    o = bpy.data.objects[name]; return {k: o[k] for k in o.keys() if not k.startswith('_')}
EXTRAS = {  # node names kept from the previous floppy-drive-1.glb, with the source's notes
    'FloppyDrive': {'Dimensions (mm)': '101.6 W × 148 D × 25.4 H',
                    'Orientation': 'Front = -Y, up = +Z, origin = bottom center',
                    'Top cover': "Hide node 'Removable top cover' to inspect the loading mechanism."},
    'EjectButton': props('EJECT BUTTON | moving actuator'),
    'EjectButton_Cap': props('Eject button | extended-depth cap'),
    'Shutter': props('Disk shutter | single flush plate'),
    'Bezel': props('Bezel | 101.6 mm × 25.4 mm'),
}
RENAME = {  # generated name -> legacy name
    'Eject button actuator': 'EjectButton',
    'Eject button actuator · Eject button ABS': 'EjectButton_Cap',
    'Disk shutter': 'Shutter',
    'Front bezel · Charcoal ABS · fine molded grain': 'Bezel',
    'Front bezel · Green activity light lens': 'LED_Green',
}

meshes = [o for o in bpy.data.objects if o.type in ('MESH', 'FONT', 'CURVE')]
for o in meshes:
    o['grp'] = next((k for k, v in KEEP.items() if o in v), None) or group_of(o)
bpy.ops.object.select_all(action='DESELECT')
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.convert(target='MESH')               # applies modifiers
for o in meshes:                                     # flatten hierarchy, keep world transform
    mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
for o in list(bpy.data.objects):
    if o.type == 'EMPTY' and o is not EJECT: bpy.data.objects.remove(o)
eject_mw = EJECT.matrix_world.copy(); bpy.data.objects.remove(EJECT)

# split every mesh by material so joins can be per material
bpy.ops.object.select_all(action='DESELECT')
for o in meshes:
    if len(o.material_slots) > 1:
        bpy.context.view_layer.objects.active = o; o.select_set(True)
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.separate(type='MATERIAL'); bpy.ops.object.mode_set(mode='OBJECT')
        o.select_set(False)
buckets = collections.defaultdict(list)
for o in [o for o in bpy.data.objects if o.type == 'MESH']:
    g = o['grp']
    m = o.material_slots[0].material if o.material_slots and o.material_slots[0].material else None
    if o.data.polygons:
        buckets[(g, m.name if m else 'none')].append(o)
    else:
        bpy.data.objects.remove(o)

root = bpy.data.objects.new('Floppy Drive 1', None); bpy.context.scene.collection.objects.link(root)
parents = {}
for (g, mname), objs in sorted(buckets.items()):
    if g not in parents:
        p = bpy.data.objects.new(g, None); bpy.context.scene.collection.objects.link(p)
        p.parent = root
        if g == 'Eject button actuator': p.matrix_world = eject_mw
        parents[g] = p
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1: bpy.ops.object.join()
    j = objs[0]
    j.name = f"{g} · {re.sub(r'^\d+\s*\|\s*', '', mname)}"
    j.data.name = j.name
    # strip unused material slots left over from the join
    bpy.ops.object.material_slot_remove_unused()
    mw = j.matrix_world.copy(); j.parent = parents[g]; j.matrix_world = mw
    # bake transform relative to parent so nodes are clean
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

root.name = 'FloppyDrive'
for o in list(bpy.data.objects):
    for k in [k for k in o.keys() if not k.startswith('_')]: del o[k]   # drop per-part notes/'grp'
    if o.name in RENAME:
        n = RENAME[o.name]; o.name = n
        if o.type == 'MESH': o.data.name = n
for n, ex in EXTRAS.items():
    for k, v in ex.items(): bpy.data.objects[n][k] = v

log("objects", len([o for o in bpy.data.objects if o.type == 'MESH']), "tris after", stats())

# 6. Export: Draco, JPEG images (PNG kept where alpha), no studio.
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.export_scene.gltf(
    filepath=OUT, export_format='GLB', use_selection=False,
    export_apply=True, export_cameras=False, export_lights=False,
    export_image_format='JPEG', export_jpeg_quality=85,
    export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
    export_draco_position_quantization=14, export_draco_normal_quantization=10,
    export_draco_texcoord_quantization=12,
    export_yup=True, export_extras=True)
log("wrote", OUT, os.path.getsize(OUT))
