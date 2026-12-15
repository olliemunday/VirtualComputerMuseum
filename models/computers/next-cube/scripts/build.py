"""NeXT Computer ("the Cube", N1000, 1988) system unit - procedural build.

Run inside Blender:  exec(open(__file__).read())
Dimensions in millimetres: the case is a 1 ft (305 mm) die-cast magnesium cube.
Layout measured off reference/front-view.jpg and reference/rear-view.jpg.

Build coords (mm): x = from the left edge seen from the front, d = depth back
from the front face, z = up from the desk.  Rear-panel features use (u, v):
u = from the left edge seen from the REAR, v = down from the top of the case.
Every part is its own object (no merged meshes), parented to NeXT_Cube.
"""
import bpy, bmesh, math, os
import numpy as np
from mathutils import Matrix, Vector

ROOT = '/Volumes/Extreme Pro/Projects/Virtual iMac/models/computers/next-cube'
TEX = ROOT + '/textures'
REF = ROOT + '/reference'
FONT = '/System/Library/Fonts/Supplemental/Arial.ttf'
FONT_B = '/System/Library/Fonts/Supplemental/Arial Bold.ttf'
PFX = 'NeXT_'
MM = 0.001
S = 305.0            # cube edge
FOOT = 9.0           # foot height (case underside above the desk)
TOP = FOOT + S
TILE = 60.0          # mm covered by one repeat of the grain textures
PD = S - 2.5         # depth of the recessed rear panel plane
# Cube placement on the desk (mm, applied to the NeXT_Cube root at the end of main()):
# +y puts its front in line with the monitor bezel (build_monitor.py OD), +x brings it
# closer to the monitor
CUBE_OFFSET = (40.0, 70.0)

BODY_RGB = (31, 32, 34)
LABEL_RGB = (27, 28, 30)
INK_RGB = (205, 205, 203)


def lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def srgb(r, g, b, a=1.0):
    return (lin(r), lin(g), lin(b), a)


# --------------------------------------------------------------------------
# scene reset (only removes NeXT_ datablocks and the untouched default cube)
# --------------------------------------------------------------------------
def reset():
    for o in list(bpy.data.objects):
        if o.name.startswith(PFX) or (o.name == 'Cube' and o.type == 'MESH'):
            bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections):
        if c.name.startswith(PFX):
            bpy.data.collections.remove(c)
    for blk in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.lights):
        for b in list(blk):
            if b.name.startswith(PFX) or (b.users == 0 and b.name == 'Cube'):
                blk.remove(b)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.length_unit = 'MILLIMETERS'
    return sc


# --------------------------------------------------------------------------
# grain textures (tileable, generated with numpy)
# --------------------------------------------------------------------------
def band_noise(n, lo, hi, seed):
    rng = np.random.default_rng(seed)
    f = np.fft.fft2(rng.standard_normal((n, n)))
    fx = np.fft.fftfreq(n) * n
    r = np.sqrt(fx[None, :] ** 2 + fx[:, None] ** 2)
    f *= (r >= lo) & (r <= hi)
    out = np.real(np.fft.ifft2(f))
    return out / out.std()


def save_image(name, rgb, colorspace):
    n = rgb.shape[0]
    path = os.path.join(TEX, name + '.png')
    img = bpy.data.images.new(PFX + 'tmp', n, n, alpha=False)
    px = np.ones((n, n, 4), dtype=np.float32)
    px[..., :3] = np.clip(rgb, 0, 1)
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)
    return load_image(name, colorspace)


def load_image(name, colorspace='sRGB'):
    img = bpy.data.images.load(os.path.join(TEX, name + '.png'))
    img.name = PFX + name
    img.colorspace_settings.name = colorspace
    return img


def make_grain_textures():
    os.makedirs(TEX, exist_ok=True)
    n = 1024
    # smooth satin black plastic: no per-pixel grain, only a faint soft
    # orange-peel undulation and gentle roughness variation
    mid = band_noise(n, 8, 24, 2)
    low = band_noise(n, 1, 6, 3)
    # base colour: neutral near-white, multiplied by each material's colour
    v = np.full_like(low, 0.95)
    base = np.repeat(v[..., None], 3, axis=2)
    # soft orange-peel height -> tangent normal
    h = mid
    k = 0.12
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k
    nz = np.ones_like(h)
    ln = np.sqrt(dx * dx + dy * dy + nz * nz)
    nrm = np.stack([-dx / ln, -dy / ln, nz / ln], axis=2) * 0.5 + 0.5
    # ORM: occlusion / roughness / metallic
    rough = np.full_like(h, 0.40)
    orm = np.stack([np.ones_like(h), rough, np.zeros_like(h)], axis=2)
    return (save_image('nextcube_body_basecolor', base, 'sRGB'),
            save_image('nextcube_body_normal', nrm, 'Non-Color'),
            save_image('nextcube_body_orm', orm, 'Non-Color'))


# --------------------------------------------------------------------------
# decal textures (text + logo laid out in a temp scene, rendered orthographic)
# --------------------------------------------------------------------------
class Decal:
    def __init__(self, name, w, h, ppm, bg=None):
        self.name, self.w, self.h, self.ppm = name, w, h, ppm
        self.sc = bpy.data.scenes.new(PFX + 'decal_tmp')
        self.objs, self.mats = [], {}
        self.z = 0.0
        if bg:
            self.rect(0, w, 0, h, bg)

    def emit(self, rgb):
        if rgb not in self.mats:
            m = bpy.data.materials.new(PFX + 'decal_tmp')
            m.use_nodes = True
            nt = m.node_tree
            nt.nodes.clear()
            e = nt.nodes.new('ShaderNodeEmission')
            e.inputs['Color'].default_value = srgb(*rgb)
            o = nt.nodes.new('ShaderNodeOutputMaterial')
            nt.links.new(e.outputs[0], o.inputs['Surface'])
            self.mats[rgb] = m
        return self.mats[rgb]

    def link(self, ob, rgb):
        self.z += 0.02
        ob.location.z = self.z
        if rgb is not None:
            ob.data.materials.clear()
            ob.data.materials.append(self.emit(rgb))
        for c in list(ob.users_collection):
            c.objects.unlink(ob)
        self.sc.collection.objects.link(ob)
        self.objs.append(ob)
        return ob

    def rect(self, x0, x1, y0, y1, rgb):
        me = bpy.data.meshes.new(PFX + 'decal_tmp')
        me.from_pydata([(x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0)], [], [(0, 1, 2, 3)])
        return self.link(bpy.data.objects.new(PFX + 'decal_tmp', me), rgb)

    def disc(self, x, y, r, rgb):
        me = bpy.data.meshes.new(PFX + 'decal_tmp')
        pts = [(x + r * math.cos(a * math.tau / 48), y + r * math.sin(a * math.tau / 48), 0) for a in range(48)]
        me.from_pydata(pts, [], [list(range(48))])
        return self.link(bpy.data.objects.new(PFX + 'decal_tmp', me), rgb)

    def text(self, s, x, y, size, rgb=INK_RGB, bold=False, align='CENTER', rot=0.0, spacing=1.0):
        cu = bpy.data.curves.new(PFX + 'decal_tmp', 'FONT')
        cu.body = s
        cu.size = size
        cu.align_x = align
        cu.align_y = 'CENTER'
        cu.space_character = spacing
        cu.font = bpy.data.fonts.load(FONT_B if bold else FONT, check_existing=True)
        ob = bpy.data.objects.new(PFX + 'decal_tmp', cu)
        ob.location = (x, y, 0)
        ob.rotation_euler = (0, 0, math.radians(rot))
        return self.link(ob, rgb)

    def logo(self, x0, y0, w, face_rgb=None, letter_rgb=None):
        """NeXT logo from the reference SVG, fitted to width w with its lower-left at (x0, y0)."""
        before = set(bpy.data.objects)
        colls = set(bpy.data.collections)
        bpy.ops.import_curve.svg(filepath=REF + '/NeXT_logo.svg')
        new = sorted([o for o in bpy.data.objects if o not in before], key=lambda o: o.name)
        bpy.context.view_layer.update()
        pts = [o.matrix_world @ Vector(c) for o in new for c in o.bound_box]
        mn = Vector((min(p.x for p in pts), min(p.y for p in pts), 0))
        s = w / (max(p.x for p in pts) - mn.x)
        colours = [(0, 0, 0)] * 3 + [(241, 71, 41), (225, 3, 140), (23, 174, 101), (253, 224, 18)]
        for i, o in enumerate(new):
            m = Matrix.Translation((x0, y0, 0)) @ Matrix.Scale(s, 4) @ Matrix.Translation(-mn) @ o.matrix_world
            rgb = colours[i] if i < len(colours) else (0, 0, 0)
            if i < 3 and face_rgb:
                rgb = face_rgb
            if i >= 3 and letter_rgb:
                rgb = letter_rgb
            o.matrix_world = m
            self.link(o, rgb)
            o.location.z = self.z
        for c in list(bpy.data.collections):
            if c not in colls:
                bpy.data.collections.remove(c)

    def render(self):
        sc = self.sc
        cam = bpy.data.cameras.new(PFX + 'decal_tmp')
        cam.type = 'ORTHO'
        cam.ortho_scale = max(self.w, self.h)
        cam.clip_start, cam.clip_end = 0.1, 100
        co = bpy.data.objects.new(PFX + 'decal_tmp', cam)
        co.location = (self.w / 2, self.h / 2, 50)
        sc.collection.objects.link(co)
        self.objs.append(co)
        sc.camera = co
        r = sc.render
        r.engine = 'BLENDER_EEVEE'
        r.resolution_x, r.resolution_y = int(self.w * self.ppm), int(self.h * self.ppm)
        r.resolution_percentage = 100
        r.film_transparent = True
        r.image_settings.file_format = 'PNG'
        r.image_settings.color_mode = 'RGBA'
        sc.view_settings.view_transform = 'Standard'
        sc.view_settings.look = 'None'
        r.filepath = os.path.join(TEX, self.name + '.png')
        bpy.ops.render.render(write_still=True, scene=sc.name)
        for o in self.objs:
            d = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if d and d.users == 0:
                bpy.data.batch_remove([d])
        for m in self.mats.values():
            bpy.data.materials.remove(m)
        bpy.data.scenes.remove(sc)
        return load_image(self.name)


def make_decals():
    # rear label plate: 154 x 122 mm, coords x from plate left (seen from rear), v down from plate top
    W, H = 154.0, 122.0
    d = Decal('nextcube_rear_label', W, H, 14, bg=LABEL_RGB)
    Y = lambda v: H - v
    d.logo(67.0, Y(31.5), 20.0, face_rgb=(200, 200, 198), letter_rgb=LABEL_RGB)
    d.text('Computer', 77, Y(38.5), 8.6, bold=True)
    d.text('Model No: N1000', 77, Y(47.0), 2.5, bold=True)
    d.text('Part No: 23', 77, Y(50.4), 2.5, bold=True)
    d.rect(59.5, 94.5, Y(59.6), Y(53.6), (222, 222, 216))
    d.text('AAK0016440', 77, Y(56.6), 4.0, rgb=(30, 30, 30), spacing=1.25)
    fine = ['© 1988 NeXT, Inc., Redwood City, California. NeXT and the NeXT logo are trademarks of NeXT, Inc.',
            'This equipment has been tested and complies with the limits for a Class A computing device',
            'pursuant to Part 15 of FCC Rules. Operation in a residential area may cause interference to',
            'radio and TV reception, requiring the operator to take whatever steps are necessary to correct it.',
            'Made in U.S.A.']
    for i, s in enumerate(fine):
        d.text(s, 77, Y(63.5 + i * 2.3), 1.55)
    for i, s in enumerate(['~  50–60 Hz', '100-240 VAC', '300 Watts 5 Amps']):
        d.text(s, 6, Y(96.0 + i * 3.2), 2.4, bold=True, align='LEFT')
    for cx, s in ((107.0, 'UL'), (121.0, 'SA')):
        d.disc(cx, Y(96.5), 3.3, INK_RGB)
        d.disc(cx, Y(96.5), 2.8, LABEL_RGB)
        d.text(s, cx, Y(96.5), 2.6, bold=True)
        d.text('LISTED', cx, Y(101.6), 1.2)
    label = d.render()

    # port legends: plate 28 x 270 mm, legends run up the left edge
    W, H = 28.0, 270.0
    d = Decal('nextcube_port_labels', W, H, 10, bg=BODY_RGB)
    for s, v in (('DSP', 61.5), ('A — Serial — B', 103.0), ('SCSI', 156.5), ('Printer', 202.0),
                 ('E-net', 227.0), ('Monitor', 258.0)):
        d.text(s, 4.6, H - (v - 20.0), 3.1, bold=True, rot=90)
    ports = d.render()

    # left-hand (video board) port legends: plate 21.5 x 270 mm
    W = 21.5
    d = Decal('nextcube_port_labels_2', W, H, 10, bg=BODY_RGB)
    for s, v in (('Video Out', 45.0), ('Video In', 103.0), ('Monitor', 252.0)):
        d.text(s, 3.4, H - (v - 20.0), 2.8, bold=True, rot=90)
    ports2 = d.render()

    # front badge: full-colour logo with alpha
    d = Decal('nextcube_logo', 30.0, 36.6, 20)
    d.logo(0.3, 0.3, 29.4)
    logo = d.render()
    return label, ports, ports2, logo


# --------------------------------------------------------------------------
# materials
# --------------------------------------------------------------------------
def grain_nodes(nt, bsdf, tex, strength, uv=None, orm=True):
    uvn = None
    if uv:
        uvn = nt.nodes.new('ShaderNodeUVMap')
        uvn.uv_map = uv
    if strength > 0:
        n = nt.nodes.new('ShaderNodeTexImage')
        n.image = tex[1]
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nm.inputs['Strength'].default_value = strength
        nt.links.new(n.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
        if uvn:
            nt.links.new(uvn.outputs['UV'], n.inputs['Vector'])
    if orm:
        o = nt.nodes.new('ShaderNodeTexImage')
        o.image = tex[2]
        sep = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(o.outputs['Color'], sep.inputs['Color'])
        nt.links.new(sep.outputs['Green'], bsdf.inputs['Roughness'])
        nt.links.new(sep.outputs['Blue'], bsdf.inputs['Metallic'])
        if uvn:
            nt.links.new(uvn.outputs['UV'], o.inputs['Vector'])


def new_mat(name):
    m = bpy.data.materials.new(PFX + name)
    m.use_nodes = True
    return m, m.node_tree, m.node_tree.nodes['Principled BSDF']


def painted_mat(name, rgb, tex, bump=0.0):
    """Smooth plastic: grain base colour x tint, ORM, normal."""
    m, nt, b = new_mat(name)
    t = nt.nodes.new('ShaderNodeTexImage')
    t.image = tex[0]
    mix = nt.nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mix.blend_type = 'MULTIPLY'
    mix.inputs['Factor'].default_value = 1.0
    nt.links.new(t.outputs['Color'], mix.inputs['A'])
    mix.inputs['B'].default_value = srgb(*rgb)
    nt.links.new(mix.outputs['Result'], b.inputs['Base Color'])
    grain_nodes(nt, b, tex, bump)
    return m


def plain_mat(name, rgb, rough, metallic=0.0, emit=None):
    m, nt, b = new_mat(name)
    b.inputs['Base Color'].default_value = srgb(*rgb)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metallic
    if emit:
        b.inputs['Emission Color'].default_value = srgb(*emit)
        b.inputs['Emission Strength'].default_value = 0.4
    return m


def decal_mat(name, img, tex, rough=0.5, alpha=False):
    m, nt, b = new_mat(name)
    uvn = nt.nodes.new('ShaderNodeUVMap')
    uvn.uv_map = 'UVMap'
    t = nt.nodes.new('ShaderNodeTexImage')
    t.image = img
    t.extension = 'EXTEND'
    nt.links.new(uvn.outputs['UV'], t.inputs['Vector'])
    nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = rough
    if alpha:
        nt.links.new(t.outputs['Alpha'], b.inputs['Alpha'])
        m.surface_render_method = 'BLENDED'
    else:
        grain_nodes(nt, b, tex, 0.0, uv='Grain', orm=False)
    return m


# --------------------------------------------------------------------------
# mesh builder
# --------------------------------------------------------------------------
class MB:
    """bmesh in build coords (x, d, z) mm; finish() makes a world-space object."""
    root = None
    coll = None

    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.mats = []
        self.cur = 0

    def mat(self, m):
        if m not in self.mats:
            self.mats.append(m)
        self.cur = self.mats.index(m)
        return self

    def _tag(self, before):
        for f in self.bm.faces:
            if f not in before:
                f.material_index = self.cur

    def box(self, x0, x1, d0, d1, z0, z1, bev=0.0, seg=2):
        before = set(self.bm.faces)
        mat = Matrix.Translation(((x0 + x1) / 2, (d0 + d1) / 2, (z0 + z1) / 2)) @ \
            Matrix.Diagonal((abs(x1 - x0), abs(d1 - d0), abs(z1 - z0), 1.0))
        r = bmesh.ops.create_cube(self.bm, size=1.0, matrix=mat)
        if bev:
            edges = list({e for v in r['verts'] for e in v.link_edges})
            bmesh.ops.bevel(self.bm, geom=edges, offset=bev, offset_type='OFFSET', segments=seg,
                            profile=0.5, affect='EDGES')
        self._tag(before)
        return self

    def cyl(self, x, z, d0, d1, r, n=32, r2=None):
        """Cylinder with its axis along d."""
        before = set(self.bm.faces)
        mat = Matrix.Translation((x, (d0 + d1) / 2, z)) @ Matrix.Rotation(-math.pi / 2, 4, 'X')
        bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=n, radius1=r,
                              radius2=r if r2 is None else r2, depth=d1 - d0, matrix=mat)
        self._tag(before)
        return self

    def recess(self, face_d, sign, x0, x1, z0, z1, depth, floor_mat=None):
        """Sink the rectangle on the face at d=face_d (normal = sign * +d) by depth."""
        bm = self.bm
        for co, no in (((x0, 0, 0), (1, 0, 0)), ((x1, 0, 0), (1, 0, 0)),
                       ((0, 0, z0), (0, 0, 1)), ((0, 0, z1), (0, 0, 1))):
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-4,
                                   plane_co=co, plane_no=no)
        bm.normal_update()
        e = 1e-3
        faces = []
        for f in bm.faces:
            c = f.calc_center_median()
            if f.normal.y * sign > 0.99 and abs(c.y - face_d) < e and x0 - e < c.x < x1 + e and z0 - e < c.z < z1 + e:
                faces.append(f)
        r = bmesh.ops.extrude_face_region(bm, geom=faces)
        nv = [g for g in r['geom'] if isinstance(g, bmesh.types.BMVert)]
        nf = [g for g in r['geom'] if isinstance(g, bmesh.types.BMFace)]
        bmesh.ops.translate(bm, verts=nv, vec=(0, -sign * depth, 0))
        left = [f for f in faces if f.is_valid]
        if left:
            bmesh.ops.delete(bm, geom=left, context='FACES_ONLY')
        bm.normal_update()
        if floor_mat is not None:
            self.mat(floor_mat)
            fd = face_d - sign * depth
            for f in bm.faces:
                c = f.calc_center_median()
                if abs(c.y - fd) < e and x0 - e < c.x < x1 + e and z0 - e < c.z < z1 + e:
                    f.material_index = self.cur
        return self

    def finish(self, decal=None, sharp=35.0):
        """decal = (sign, x0, x1, z0, z1): faces with normal sign*+d get 0-1 UVs over that rect."""
        bm = self.bm
        bm.normal_update()
        uv = bm.loops.layers.uv.new('UVMap')
        grain = bm.loops.layers.uv.new('Grain') if decal else uv
        for f in bm.faces:
            n = f.normal
            ax = max(range(3), key=lambda i: abs(n[i]))
            a, b = ((1, 2), (0, 2), (0, 1))[ax]
            for l in f.loops:
                l[grain].uv = (l.vert.co[a] / TILE, l.vert.co[b] / TILE)
            if decal:
                sg, x0, x1, z0, z1 = decal
                on = n.y * sg > 0.9
                for l in f.loops:
                    if on:
                        c = l.vert.co
                        u = (x1 - c.x) / (x1 - x0) if sg > 0 else (c.x - x0) / (x1 - x0)
                        l[uv].uv = (min(max(u, 0.004), 0.996), min(max((c.z - z0) / (z1 - z0), 0.004), 0.996))
                    else:
                        l[uv].uv = (0.004, 0.004)
        cos = [v.co.copy() for v in bm.verts]
        mn = Vector((min(c.x for c in cos), min(c.y for c in cos), min(c.z for c in cos)))
        mx = Vector((max(c.x for c in cos), max(c.y for c in cos), max(c.z for c in cos)))
        ctr = (mn + mx) / 2
        for v in bm.verts:
            v.co = (v.co - ctr) * MM
        me = bpy.data.meshes.new(PFX + self.name)
        bm.to_mesh(me)
        bm.free()
        for m in self.mats:
            me.materials.append(m)
        for p in me.polygons:
            p.use_smooth = True
        me.set_sharp_from_angle(angle=math.radians(sharp))
        ob = bpy.data.objects.new(PFX + self.name, me)
        ob.location = ((ctr.x - S / 2) * MM, (ctr.y - S / 2) * MM, ctr.z * MM)
        MB.coll.objects.link(ob)
        ob.parent = MB.root
        return ob


# --------------------------------------------------------------------------
# embossed logo badge (shared with build_monitor.py)
# --------------------------------------------------------------------------
LOGO_FACES = [((17.444, 130.65), (100.061, 173.399), (144.148, 92.941), (61.44, 50.281)),
              ((16.984, 127.05), (60.05, 48.302), (48.75, 11.761), (9.852, 82.772)),
              ((127.85, 49.649), (50.42, 9.599), (62.367, 48.3), (142.855, 89.789))]
LOGO_HEX = [(100.061, 173.399), (144.148, 92.941), (127.85, 49.649), (49.6, 10.7),
            (9.852, 82.772), (17.444, 130.65)]


def emboss_badge(name, shell, x0, d0, z0, w, badge_mat, pocket_mat, pocket=0.9, grow=1.3):
    """NeXT cube badge on a front face (plane d = d0, facing -d), in build coords.
    The logo's three cube faces (from NeXT_logo.svg) sit about flush with the face with a
    faint tilt between them, inside a shallow pocket that follows the cube outline; the
    pocket is cut into `shell` with an exact boolean.  (x0, z0) / w = lower-left corner and
    width of the 30 x 36.6 logo canvas, so the logo texture maps on by planar projection."""
    sc, k = 29.4 / 179.06, w / 30.0
    h = w * 36.6 / 30.0

    def xz(px, py):
        X, Y = 1.3333 * px - 13.135, -1.3333 * py + 231.2
        return x0 + (0.3 + X * sc) * k, z0 + (0.3 + (218.4 - Y) * sc) * k

    heights = [(0.15, 0.0, 0.15, 0.3), (0.15, 0.3, 0.15, 0.0), (0.0, 0.15, 0.3, 0.15)]
    m = MB(name).mat(badge_mat)
    bm = m.bm
    for quad, hs in zip(LOGO_FACES, heights):
        top, bot = [], []
        for (px, py), hh in zip(quad, hs):
            x, z = xz(px, py)
            top.append(bm.verts.new((x, d0 - 0.05 - hh, z)))
            bot.append(bm.verts.new((x, d0 + pocket + 0.3, z)))
        fs = [bm.faces.new(top), bm.faces.new(bot[::-1])]
        for i in range(4):
            fs.append(bm.faces.new((top[i], bot[i], bot[(i + 1) % 4], top[(i + 1) % 4])))
        bmesh.ops.recalc_face_normals(bm, faces=fs)
    badge = m.finish(decal=(-1, x0, x0 + w, z0, z0 + h), sharp=20)

    pts = [xz(*q) for q in LOGO_HEX]
    cx = sum(q[0] for q in pts) / 6
    cz = sum(q[1] for q in pts) / 6
    ring = []
    for x, z in pts:
        r = math.hypot(x - cx, z - cz)
        ring.append((cx + (x - cx) * (r + grow) / r, cz + (z - cz) * (r + grow) / r))
    c = MB(name + '_PocketCutter').mat(pocket_mat)
    top = [c.bm.verts.new((x, d0 - 3.0, z)) for x, z in ring]
    bot = [c.bm.verts.new((x, d0 + pocket, z)) for x, z in ring]
    fs = [c.bm.faces.new(top), c.bm.faces.new(bot[::-1])]
    for i in range(6):
        fs.append(c.bm.faces.new((top[i], bot[i], bot[(i + 1) % 6], top[(i + 1) % 6])))
    bmesh.ops.recalc_face_normals(c.bm, faces=fs)
    cutter = c.finish()
    mod = shell.modifiers.new('logo_pocket', 'BOOLEAN')
    mod.operation, mod.solver, mod.object = 'DIFFERENCE', 'EXACT', cutter
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(shell.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    old = shell.data
    shell.modifiers.remove(mod)
    shell.data = me
    nm = old.name
    bpy.data.meshes.remove(old)
    me.name = nm
    me.set_sharp_from_angle(angle=math.radians(35))
    cm = cutter.data
    bpy.data.objects.remove(cutter, do_unlink=True)
    bpy.data.meshes.remove(cm)
    return badge


def rr(u0, u1, v0, v1):
    """Rear-panel rect (u from left seen from rear, v down from top) -> x0, x1, z0, z1."""
    return S - u1, S - u0, TOP - v1, TOP - v0


# --------------------------------------------------------------------------
# build
# --------------------------------------------------------------------------
def main():
    sc = reset()
    tex = make_grain_textures()
    label_img, ports_img, ports2_img, logo_img = make_decals()

    M = dict(
        body=painted_mat('Body', BODY_RGB, tex),
        bezel=painted_mat('Bezel', (28, 29, 31), tex),
        panel=painted_mat('SlotCover', (43, 44, 46), tex),
        dark=plain_mat('Cavity', (5, 5, 6), 0.9),
        rubber=plain_mat('Rubber', (18, 18, 18), 0.85),
        metal=plain_mat('ConnectorMetal', (196, 194, 188), 0.33, 1.0),
        insert=plain_mat('ConnectorInsert', (22, 22, 25), 0.5),
        plastic=plain_mat('BlackPlastic', (16, 16, 17), 0.42),
        screw=plain_mat('Screw', (42, 42, 44), 0.42, 1.0),
        led=plain_mat('LED', (40, 62, 42), 0.3),
        label=decal_mat('RearLabel', label_img, tex, rough=0.46),
        ports=decal_mat('PortPlate', ports_img, tex, rough=0.55),
        ports2=decal_mat('PortPlate2', ports2_img, tex, rough=0.55),
        gold=plain_mat('ConnectorGold', (214, 164, 72), 0.3, 1.0),
        logo=decal_mat('Logo', logo_img, tex, rough=0.25, alpha=True),
        badge=decal_mat('Badge', logo_img, tex, rough=0.22),   # opaque, for the embossed badges
    )

    coll = bpy.data.collections.new(PFX + 'Cube')
    sc.collection.children.link(coll)
    root = bpy.data.objects.new(PFX + 'Cube', None)
    root.empty_display_size = 0.05
    coll.objects.link(root)
    MB.coll, MB.root = coll, root

    # ---- case: front shell / finned band / rear shell -------------------
    F0, F1 = 62.0, 150.0                  # finned band, depth range
    BX0, BX1 = 76.5, 228.5                # drive bezel opening
    BT = TOP - 12.0                       # bezel top (z); b = mm down from here
    BH = 162.0
    m = MB('Front_Shell').mat(M['body'])
    m.box(0, S, 0, F0, FOOT, TOP, bev=1.5, seg=3)
    m.recess(0.0, -1, BX0, BX1, BT - BH, BT, 5.0)
    front_shell = m.finish()

    MB('Fin_Core').mat(M['body']).box(16, S - 16, F0 - 2, F1 + 2, FOOT + 16, TOP - 16).finish()
    NF, FT = 8, 4.0
    gap = (F1 - F0 - NF * FT) / (NF + 1)
    for i in range(NF):
        d0 = F0 + gap + i * (FT + gap)
        MB('Fin_%02d' % (i + 1)).mat(M['body']).box(0, S, d0, d0 + FT, FOOT, TOP, bev=0.7).finish()

    m = MB('Rear_Shell').mat(M['body'])
    m.box(0, S, F1, S, FOOT, TOP, bev=1.5, seg=3)
    m.recess(S, 1, 3.5, S - 3.5, FOOT + 3.5, TOP - 3.5, S - PD)
    FAN = rr(77, 231, 20.5, 161)
    m.recess(PD, 1, *FAN, 10.0)
    m.finish()

    for i, (x, d) in enumerate(((30, 25), (S - 60, 25), (30, S - 55), (S - 60, S - 55))):
        MB('Foot_%d' % (i + 1)).mat(M['rubber']).box(x, x + 30, d, d + 30, 0, FOOT + 1, bev=1.5).finish()

    # ---- front: drive bezel ---------------------------------------------
    bz = lambda b: BT - b
    MB('Bezel_Back').mat(M['bezel']).box(BX0 + 0.4, BX1 - 0.4, 4.3, 5.2, bz(BH - 0.4), bz(0.4)).finish()

    def slats(name, b0, count):
        mb = MB(name).mat(M['bezel'])
        for i in range(count):
            b = b0 + 6.0 * i
            mb.box(BX0 + 3, BX1 - 3, 1.0, 4.5, bz(b + 4.0), bz(b), bev=0.6, seg=1)
        return mb.finish()

    slats('Bezel_Louvres_Upper', 3.0, 6)
    slats('Bezel_Louvres_Lower', 61.0, 11)

    m = MB('Optical_Drive_Door').mat(M['bezel'])
    m.box(BX0 + 3, BX1 - 3, 1.0, 5.0, bz(58.0), bz(41.0), bev=0.5, seg=1)
    m.recess(1.0, -1, BX0 + 9, BX1 - 9, bz(51.6), bz(48.2), 3.0, floor_mat=M['dark'])
    m.finish()
    m = MB('Optical_Drive_Tabs').mat(M['bezel'])
    for x in (BX0 + 5.2, BX1 - 7.8):
        m.box(x, x + 2.6, 0.7, 1.2, bz(52.4), bz(47.4), bev=0.2, seg=1)
    m.finish()

    m = MB('Bezel_Lower_Surround').mat(M['bezel'])
    m.box(BX0 + 3, BX1 - 3, 1.0, 5.0, bz(BH - 3.0), bz(127.0), bev=0.5, seg=1)
    m.recess(1.0, -1, BX0 + 9, BX1 - 9, bz(146.5), bz(131.0), 3.0, floor_mat=M['dark'])
    m.finish()

    MB('Drive_LED').mat(M['led']).box(BX1 - 8.0, BX1 - 5.8, 0.6, 1.1, bz(94.0), bz(92.0)).finish()

    # front badge
    emboss_badge('Front_Logo', front_shell, S / 2 - 15.0, 0.0, FOOT + 8.0, 30.0, M['badge'], M['body'])

    # ---- rear panel -------------------------------------------------------
    V0, V1 = 20.0, 290.0
    for i, (u0, u1) in enumerate(((15, 44), (271, 294))):
        x0, x1, z0, z1 = rr(u0, u1, V0, V1)
        MB('Slot_Cover_%d' % (i + 1)).mat(M['panel']).box(x0, x1, PD - 0.5, PD + 1.2, z0, z1, bev=0.5).finish()

    # fan grille
    x0, x1, z0, z1 = FAN
    MB('Fan_Backing').mat(M['dark']).box(x0, x1, PD - 10.3, PD - 9.8, z0, z1).finish()
    MB('Fan_Hub').mat(M['plastic']).cyl((x0 + x1) / 2, (z0 + z1) / 2, PD - 9.8, PD - 8.6, 21.0, n=48) \
        .cyl((x0 + x1) / 2, (z0 + z1) / 2, PD - 9.8, PD - 9.3, 62.0, n=64).finish()
    m = MB('Fan_Grille_Slats').mat(M['body'])
    NS = 27
    pitch = (z1 - z0) / NS
    for i in range(NS):
        za = z0 + 0.95 + i * pitch
        m.box(x0, x1, PD - 3.0, PD, za, za + 3.3, bev=0.4, seg=1)
    m.finish()
    m = MB('Fan_Grille_Ribs').mat(M['body'])
    for f in (0.2, 0.4, 0.6, 0.8):
        xc = x0 + (x1 - x0) * f
        m.box(xc - 1.3, xc + 1.3, PD - 4.5, PD - 0.6, z0, z1)
    m.finish()

    # label plate + power inlet
    LBL = rr(77, 231, 168, 290)
    x0, x1, z0, z1 = LBL
    MB('Rear_Label_Plate').mat(M['label']).box(x0, x1, PD - 0.5, PD + 0.8, z0, z1, bev=0.3, seg=1) \
        .finish(decal=(1, x0, x1, z0, z1))
    # IEC C14 inlet: raised flange, deep socket, three blades
    x0, x1, z0, z1 = rr(134, 168, 249.5, 276)
    m = MB('Power_Inlet').mat(M['plastic'])
    m.box(x0, x1, PD - 18.0, PD + 2.4, z0, z1, bev=0.8)
    m.recess(PD + 2.4, 1, x0 + 4.5, x1 - 4.5, z0 + 4.5, z1 - 4.5, 15.0, floor_mat=M['insert'])
    m.finish()
    xc, zc = (x0 + x1) / 2, (z0 + z1) / 2
    m = MB('Power_Inlet_Keys').mat(M['plastic'])      # the two chamfered top corners of a C14
    for sg in (-1, 1):
        m.box(xc + sg * 12.5 - 2.6, xc + sg * 12.5 + 2.6, PD - 12.6, PD + 2.2, z1 - 4.5 - 5.2, z1 - 4.5)
    for v in m.bm.verts:
        if v.co.z < z1 - 7.0 and abs(v.co.x - xc) < 11.0:
            v.co.z = z1 - 4.6
    m.finish()
    m = MB('Power_Inlet_Pins').mat(M['metal'])
    for dx, dz in ((-7.0, -2.2), (7.0, -2.2), (0.0, 2.6)):
        m.box(xc + dx - 1.1, xc + dx + 1.1, PD - 12.8, PD + 0.6, zc + dz - 2.6, zc + dz + 2.6, bev=0.4, seg=1)
    m.finish()

    # port plate + connectors
    x0, x1, z0, z1 = rr(237, 265, V0, V1)
    MB('Port_Plate').mat(M['ports']).box(x0, x1, PD - 0.5, PD + 1.0, z0, z1, bev=0.4, seg=1) \
        .finish(decal=(1, x0, x1, z0, z1))
    SD = PD + 1.0
    px = S - 254.0

    def dsub(name, v, L, px=px):
        zc = TOP - v
        mb = MB(name).mat(M['metal'])
        mb.box(px - 6.2, px + 6.2, SD, SD + 0.8, zc - L / 2, zc + L / 2, bev=0.3, seg=1)
        mb.box(px - 4.2, px + 4.2, SD + 0.8, SD + 6.0, zc - L / 2 + 6.5, zc + L / 2 - 6.5, bev=1.1)
        for sgn in (-1, 1):
            mb.cyl(px, zc + sgn * (L / 2 - 3.2), SD + 0.8, SD + 5.2, 2.5, n=6)
        mb.mat(M['insert']).box(px - 2.9, px + 2.9, SD + 5.0, SD + 6.06, zc - L / 2 + 7.9, zc + L / 2 - 7.9)
        mb.mat(M['dark'])
        for sgn in (-1, 1):
            mb.cyl(px, zc + sgn * (L / 2 - 3.2), SD + 5.0, SD + 5.26, 1.2, n=16)
        return mb.finish()

    def minidin(name, v, px=px):
        zc = TOP - v
        mb = MB(name).mat(M['metal']).cyl(px, zc, SD, SD + 1.4, 4.9)
        mb.mat(M['insert']).cyl(px, zc, SD + 1.0, SD + 1.46, 4.0)
        mb.mat(M['dark']).box(px - 1.6, px + 1.6, SD + 1.0, SD + 1.5, zc - 3.2, zc - 2.2)
        return mb.finish()

    def rca(name, v, px):
        zc = TOP - v
        mb = MB(name).mat(M['gold']).cyl(px, zc, SD, SD + 1.8, 5.6, n=6).cyl(px, zc, SD + 1.8, SD + 9.5, 4.1)
        mb.mat(M['dark']).cyl(px, zc, SD + 9.0, SD + 9.56, 3.1)
        return mb.finish()

    dsub('Port_DSP_DB15', 61.5, 39.0)
    minidin('Port_Serial_A', 95.0)
    minidin('Port_Serial_B', 111.0)
    dsub('Port_SCSI_DB25', 156.5, 53.0)
    dsub('Port_Printer_DB9', 202.0, 31.0)
    zc = TOP - 227.0
    m = MB('Port_Ethernet_BNC').mat(M['metal'])
    m.cyl(px, zc, SD, SD + 2.2, 6.6, n=6).cyl(px, zc, SD + 2.2, SD + 13.0, 4.8)
    m.box(px - 5.8, px + 5.8, SD + 8.6, SD + 10.2, zc - 0.8, zc + 0.8)
    m.cyl(px, zc, SD + 2.2, SD + 12.0, 0.8, n=12)
    m.mat(M['insert']).cyl(px, zc, SD + 12.6, SD + 13.06, 3.6)
    m.finish()
    dsub('Port_Monitor_DB19', 258.0, 45.0)

    # left-hand port column (video board), from reference/cube-rearview-2.jpg
    x0, x1, z0, z1 = rr(50.5, 72, V0, V1)
    MB('Port_Plate_2').mat(M['ports2']).box(x0, x1, PD - 0.5, PD + 1.0, z0, z1, bev=0.4, seg=1) \
        .finish(decal=(1, x0, x1, z0, z1))
    p2 = S - 63.5
    dsub('Port2_Video_Out_DB15', 45.0, 39.0, p2)
    minidin('Port2_MiniDIN_1', 73.0, p2)
    minidin('Port2_MiniDIN_2', 88.0, p2)
    for i, v in enumerate((103.0, 117.0, 133.0)):
        rca('Port2_Video_RCA_%d' % (i + 1), v, p2)
    dsub('Port2_Monitor_DB19', 252.0, 45.0, p2)

    # panel screws
    for i, (u, v) in enumerate(((41, 12), (264, 12), (41, 293), (264, 293))):
        m = MB('Rear_Screw_%d' % (i + 1)).mat(M['screw']).cyl(S - u, TOP - v, PD, PD + 1.3, 2.8, r2=2.3)
        m.mat(M['dark']).cyl(S - u, TOP - v, PD + 1.0, PD + 1.36, 1.3, n=6)
        m.finish()

    root.location = (CUBE_OFFSET[0] * MM, CUBE_OFFSET[1] * MM, 0.0)

    return {'objects': len(coll.objects), 'tris': sum(len(o.data.loop_triangles) or
            (o.data.calc_loop_triangles() or len(o.data.loop_triangles)) for o in coll.objects if o.type == 'MESH')}


RESULT = main()
