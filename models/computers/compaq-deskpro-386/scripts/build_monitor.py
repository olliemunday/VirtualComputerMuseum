"""Compaq Color Monitor (as shipped with the Deskpro 386) - additive build.

Run inside Blender AFTER build.py:  exec(open(__file__).read())
Only creates/replaces the 'DP386_Monitor' collection; the system unit is untouched.
Note: build.py's reset() clears every object, so re-run this after build.py.

Dimensions: Compaq spec sheet, COMPAQ COLOR MONITOR 13.93 x 11.83 x 14.96 in
(354 x 300 x 380 mm); front layout measured off front_isolated_edit.jpg /
front_straight.jpg.  Monitor local coords (mm): x from the left edge seen from the
front, d = depth back from the front face, z = up from the monitor's base.
"""
import bpy, math, os

ROOT = '/Volumes/Extreme Pro/Projects/Virtual iMac/models/computers/compaq-deskpro-386'
TEX = ROOT + '/textures'

# reuse the helpers (MB, pbr_mat, srgb, ...) from build.py without running it
_src = open(ROOT + '/scripts/build.py').read().replace('\nRESULT = main()', '\n')
B = {'__file__': ROOT + '/scripts/build.py', '__name__': 'dp386_build_lib'}
exec(compile(_src, B['__file__'], 'exec'), B)
MB, pbr_mat, srgb, PFX, MM = B['MB'], B['pbr_mat'], B['srgb'], B['PFX'], B['MM']
CASE_W, CASE_D = B['W'], B['D']

MW, MH, MD = 354.0, 310.0, 380.0      # shell width / body height / depth
BODY_Z = 46.0                          # underside of the shell above the base
TOP_Z = BODY_Z + MH
CX = MW / 2
# placement on the system unit: centred, front face 40 mm behind the case front,
# base resting on the cover (top at z = 161.8 mm)
OFF_D, OFF_Z = 40.0, 161.8


def Pm(x, d, z):
    return ((x - MW / 2) * MM, (d + OFF_D - CASE_D / 2) * MM, (z + OFF_Z) * MM)


P_CASE = B['P']   # system-unit frame (for the cable ends plugged into the case)
B['P'] = Pm       # MB.vert() looks P up in build.py's namespace


# --------------------------------------------------------------------------
def clear_previous():
    coll = bpy.data.collections.get(PFX + 'Monitor')
    if coll:
        for o in list(coll.objects):
            me = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if me is not None and me.users == 0:
                bpy.data.meshes.remove(me)
        bpy.data.collections.remove(coll)
    for sc in list(bpy.data.scenes):
        if sc.name == PFX + 'MonitorDecalAtlas':
            bpy.data.scenes.remove(sc)


def mat(name):
    return bpy.data.materials[PFX + name]


def make_materials():
    M = {}
    M['plastic'] = pbr_mat('Monitor_Plastic', srgb(212, 197, 156), rough=0.5, grain=850, bump=0.6,
                           dirt=0.8, var=0.05, tint=srgb(214, 188, 122), tint_amt=0.4, dust=0.15)
    # clear glass over a separate display surface
    m = bpy.data.materials.get(PFX + 'Monitor_CRT_Glass')
    if m:
        bpy.data.materials.remove(m)
    m = bpy.data.materials.new(PFX + 'Monitor_CRT_Glass')
    m.use_nodes = True
    bsdf = m.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (0.93, 0.96, 0.95, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.03
    bsdf.inputs['IOR'].default_value = 1.52
    bsdf.inputs['Transmission Weight'].default_value = 1.0
    for attr, val in (('use_raytrace_refraction', True), ('surface_render_method', 'BLENDED'),
                      ('use_transparency_overlap', False)):
        if hasattr(m, attr):
            try:
                setattr(m, attr, val)
            except Exception:
                pass
    M['glass'] = m
    M['display'] = pbr_mat('Monitor_Display', srgb(34, 40, 38), rough=0.35, bump=0, dirt=0,
                           var=0.03, dust=0.02)
    M['wheel'] = pbr_mat('Monitor_Thumbwheel', srgb(58, 54, 48), rough=0.55, grain=1400, bump=0.4,
                         dirt=0.5)
    M['inside'] = mat('Interior_Black')
    M['badge'] = mat('Badge_Aluminium')
    M['led'] = mat('LED_Lens')
    M['steel'] = mat('Steel_Bright')
    M['gloss'] = mat('Plastic_Black_Gloss')
    M['brass'] = mat('Brass')
    M['cable'] = pbr_mat('Monitor_Cable', srgb(24, 24, 24), rough=0.42, grain=1500, bump=0.12,
                         dirt=0.3, var=0.03)
    M['conn'] = pbr_mat('Monitor_Connector', srgb(112, 112, 108), rough=0.5, grain=1300, bump=0.3,
                        dirt=0.5)
    # alpha decals (badge + control icons)
    m = bpy.data.materials.get(PFX + 'Monitor_Decals')
    if m:
        bpy.data.materials.remove(m)
    m = bpy.data.materials.new(PFX + 'Monitor_Decals')
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    bsdf.inputs['Roughness'].default_value = 0.42
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.name = 'DECALS'
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    nt.links.new(tex.outputs['Alpha'], bsdf.inputs['Alpha'])
    M['decal'] = m
    return M


# --------------------------------------------------------------------------
# decal sheet: 1024 x 1024, transparent background (pixel rects, y up from the bottom)
AW, AH = 1024, 1024
DEC = {
    'badge': (0, 352, 640, 512),       # 61 x 15 mm
    'sun': (0, 192, 128, 320),
    'contrast': (144, 192, 272, 320),
    'power': (288, 192, 416, 320),
    # rear
    'rating': (0, 512, 700, 912),      # 109 x 62 mm rating sticker
    'warn': (0, 916, 740, 1016),       # 96 x 13 mm caution sticker
    'lbl_video': (712, 520, 1000, 600),
    'lbl_ac': (712, 620, 1000, 700),
}


def uvr(k):
    x0, y0, x1, y1 = DEC[k]
    return (x0 / AW, y0 / AH, x1 / AW, y1 / AH)


def build_decals():
    sc = bpy.data.scenes.new(PFX + 'MonitorDecalAtlas')
    coll = sc.collection
    S = 1.0 / 512
    zc = [0.0]
    mats = {}

    def emat(c):
        c = tuple(round(v, 4) for v in c)
        if c not in mats:
            m = bpy.data.materials.new(PFX + 'matlas_%d' % len(mats))
            m.use_nodes = True
            nt = m.node_tree
            nt.nodes.clear()
            o = nt.nodes.new('ShaderNodeOutputMaterial')
            e = nt.nodes.new('ShaderNodeEmission')
            e.inputs[0].default_value = (c[0], c[1], c[2], 1)
            nt.links.new(e.outputs[0], o.inputs[0])
            mats[c] = m
        return mats[c]

    def nz():
        zc[0] += 0.001
        return zc[0]

    def poly(pts, c):
        me = bpy.data.meshes.new('p')
        z = nz()
        me.from_pydata([(x * S, y * S, z) for x, y in pts], [], [tuple(range(len(pts)))])
        me.materials.append(emat(c))
        coll.objects.link(bpy.data.objects.new('p', me))

    def rect(x0, y0, x1, y1, c):
        poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], c)

    def disc(cx, cy, r, c, n=48):
        poly([(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)], c)

    def ring(cx, cy, r0, r1, c, n=48):
        me = bpy.data.meshes.new('ring')
        z = nz()
        vs = []
        for r in (r1, r0):
            vs += [((cx + r * math.cos(2 * math.pi * i / n)) * S, (cy + r * math.sin(2 * math.pi * i / n)) * S, z) for i in range(n)]
        fs = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        me.from_pydata(vs, [], fs)
        me.materials.append(emat(c))
        coll.objects.link(bpy.data.objects.new('ring', me))

    def text(body, x, y, size, c, fnt, align='LEFT', shear=0.0, sx=1.0):
        cu = bpy.data.curves.new('t', 'FONT')
        cu.body = body
        p = '/System/Library/Fonts/Supplemental/' + fnt
        if os.path.exists(p):
            cu.font = bpy.data.fonts.load(p, check_existing=True)
        cu.size = size * S
        cu.align_x = align
        cu.shear = shear
        cu.materials.append(emat(c))
        ob = bpy.data.objects.new('t', cu)
        ob.location = (x * S, y * S, nz())
        ob.scale = (sx, 1, 1)
        coll.objects.link(ob)

    K = srgb(24, 24, 26)
    G = srgb(70, 64, 56)        # moulded icon colour (darker beige-grey)
    # ---- COMPAQ badge: brushed silver plate, italic logotype, rainbow stripe
    bx, by = DEC['badge'][:2]
    rect(bx, by, bx + 640, by + 160, srgb(150, 150, 146))
    rect(bx + 6, by + 6, bx + 634, by + 154, srgb(214, 214, 210))
    rect(bx + 6, by + 6, bx + 634, by + 40, srgb(200, 200, 196))
    text('COMPAQ', bx + 590, by + 66, 70, K, 'Arial Black.ttf', 'RIGHT', 0.42, 1.2)
    # stripe: yellow (left) -> orange -> red (right), thickening to the right
    stops = [(255, 214, 40), (250, 160, 30), (238, 90, 30), (210, 30, 30)]
    x0, x1 = bx + 120, bx + 590
    N = 40
    for i in range(N):
        t = i / (N - 1)
        k = min(int(t * 3), 2)
        f = t * 3 - k
        c = tuple(stops[k][j] + (stops[k + 1][j] - stops[k][j]) * f for j in range(3))
        xa = x0 + (x1 - x0) * i / N
        xb = x0 + (x1 - x0) * (i + 1) / N + 0.5
        h = 6 + 7 * t
        rect(xa, by + 48, xb, by + 48 + h, srgb(*c))
    # ---- control icons (moulded into the strip)
    sx_, sy_ = DEC['sun'][:2]
    cx, cy = sx_ + 64, sy_ + 64
    ring(cx, cy, 18, 26, G)
    for i in range(8):
        a = 2 * math.pi * i / 8
        disc(cx + 40 * math.cos(a), cy + 40 * math.sin(a), 6, G, 16)
    cx, cy = DEC['contrast'][0] + 64, DEC['contrast'][1] + 64
    ring(cx, cy, 30, 38, G)
    poly([(cx + 30 * math.cos(math.pi / 2 + math.pi * i / 24), cy + 30 * math.sin(math.pi / 2 + math.pi * i / 24)) for i in range(25)], G)
    cx, cy = DEC['power'][0] + 64, DEC['power'][1] + 64
    ring(cx, cy, 30, 38, G)
    rect(cx - 5, cy - 22, cx + 5, cy + 22, G)

    # ---- rear rating sticker (off-white, black header band)
    PAPER, INK, WHITE = srgb(236, 233, 222), srgb(28, 28, 30), srgb(240, 240, 236)
    bx, by = DEC['rating'][:2]
    rect(bx, by, bx + 700, by + 400, srgb(150, 148, 140))
    rect(bx + 4, by + 4, bx + 696, by + 396, PAPER)
    rect(bx + 4, by + 318, bx + 696, by + 396, INK)
    text('COMPAQ', bx + 28, by + 336, 58, WHITE, 'Arial Black.ttf', 'LEFT', 0.42, 1.1)
    text('COLOR MONITOR', bx + 672, by + 342, 34, WHITE, 'Arial Bold.ttf', 'RIGHT')
    text('INPUT RATING:   120V ~   60Hz   0.9A', bx + 30, by + 274, 27, INK, 'Arial Bold.ttf')
    text('VIDEO INPUT:   9-PIN D-SUB', bx + 30, by + 238, 24, INK, 'Arial.ttf')
    text('SERIAL NO.', bx + 30, by + 200, 22, INK, 'Arial Bold.ttf')
    import random
    rnd = random.Random(386)
    x = bx + 30
    while x < bx + 400:                     # barcode
        w = rnd.choice((2, 2, 3, 4, 6))
        rect(x, by + 140, x + w, by + 190, INK)
        x += w + rnd.choice((2, 3, 4, 5))
    text('6731 HQ2 0457', bx + 30, by + 112, 24, INK, 'Arial.ttf')
    ring(bx + 570, by + 205, 40, 47, INK)   # UL listed mark
    text('UL', bx + 570, by + 190, 44, INK, 'Arial Bold.ttf', 'CENTER')
    text('LISTED', bx + 570, by + 132, 20, INK, 'Arial Bold.ttf', 'CENTER')
    text('THIS DEVICE COMPLIES WITH PART 15 OF THE FCC RULES.', bx + 30, by + 66, 20, INK,
         'Arial Narrow.ttf')
    text('COMPAQ COMPUTER CORPORATION   HOUSTON, TEXAS  U.S.A.', bx + 30, by + 34, 20, INK,
         'Arial Narrow.ttf')
    # ---- caution sticker
    bx, by = DEC['warn'][:2]
    rect(bx, by, bx + 740, by + 100, srgb(150, 148, 140))
    rect(bx + 3, by + 3, bx + 737, by + 97, PAPER)
    text('CAUTION:  RISK OF ELECTRIC SHOCK.  DO NOT OPEN.', bx + 370, by + 56, 30, INK,
         'Arial Narrow Bold.ttf', 'CENTER')
    text('NO USER-SERVICEABLE PARTS INSIDE. REFER SERVICING TO QUALIFIED PERSONNEL.', bx + 370,
         by + 20, 22, INK, 'Arial Narrow.ttf', 'CENTER')
    # ---- connector labels (printed onto the IO housing)
    bx, by = DEC['lbl_video'][:2]
    text('VIDEO', bx + 144, by + 22, 46, G, 'Arial Bold.ttf', 'CENTER')
    bx, by = DEC['lbl_ac'][:2]
    text('AC INPUT', bx + 144, by + 24, 42, G, 'Arial Bold.ttf', 'CENTER')
    # render
    cam = bpy.data.cameras.new('MAtlasCam')
    cam.type = 'ORTHO'
    cam.ortho_scale = max(AW, AH) * S
    co = bpy.data.objects.new('MAtlasCam', cam)
    co.location = (AW * S / 2, AH * S / 2, 5.0)
    coll.objects.link(co)
    sc.camera = co
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_x, sc.render.resolution_y = AW, AH
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = True
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.look = 'None'
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    path = TEX + '/deskpro386_monitor_decals.png'
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True, scene=sc.name)
    old = bpy.data.images.get('deskpro386_monitor_decals.png')
    if old:
        bpy.data.images.remove(old)
    return bpy.data.images.load(path)


# --------------------------------------------------------------------------
def cylx(mb, x0, x1, cd, cz, r, mt, seg=24):
    """Cylinder with its axis along x."""
    a = [mb.vert(x0, cd + r * math.cos(2 * math.pi * i / seg), cz + r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
    b = [mb.vert(x1, cd + r * math.cos(2 * math.pi * i / seg), cz + r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
    for i in range(seg):
        j = (i + 1) % seg
        mb.face([a[i], a[j], b[j], b[i]], mt)
    mb.face(a[::-1], mt)
    mb.face(b, mt)


def frustum_z(mb, rings, mt):
    """Stacked horizontal rectangles (x0, x1, d0, d1, z), capped top and bottom."""
    idx = []
    for x0, x1, d0, d1, z in rings:
        idx.append([mb.vert(x0, d0, z), mb.vert(x1, d0, z), mb.vert(x1, d1, z), mb.vert(x0, d1, z)])
    for k in range(len(idx) - 1):
        a, b = idx[k], idx[k + 1]
        for i in range(4):
            j = (i + 1) % 4
            mb.face([a[i], a[j], b[j], b[i]], mt)
    mb.face(idx[0][::-1], mt)
    mb.face(idx[-1], mt)


# --------------------------------------------------------------------------
# CRT glass / display: regular quad grids with analytic normals
GRID_STEP = 2.5        # mm between grid lines


def pillow(dx, dz, GA, GB, DE, BULGE):
    """Depth of the screen surface at (dx, dz) from the centre, and its slopes.
    Full bulge in the middle, exactly zero along the glass rectangle's edges."""
    qx = max(-1.0, min(1.0, dx / GA))
    qz = max(-1.0, min(1.0, dz / GB))
    fx_, fz_ = 1 - qx * qx, 1 - qz * qz
    d = DE - BULGE * fx_ * fz_
    return d, 2 * BULGE * qx * fz_ / GA, 2 * BULGE * qz * fx_ / GB


def rr_map(u, v, A, Bh, r):
    """Square grid coords (u, v in -1..1) -> point in a rounded rectangle (half sizes A, Bh,
    corner radius r).  Straight regions are untouched; each corner square is squeezed onto
    its quarter disc (elliptical grid mapping), so grid lines stay continuous."""
    dx, dz = u * A, v * Bh
    cx_, cz_ = A - r, Bh - r
    ex, ez = abs(dx) - cx_, abs(dz) - cz_
    if ex > 0 and ez > 0:
        a_, b_ = ex / r, ez / r
        ex2 = a_ * math.sqrt(max(0.0, 1 - b_ * b_ / 2))
        ez2 = b_ * math.sqrt(max(0.0, 1 - a_ * a_ / 2))
        dx = math.copysign(cx_ + ex2 * r, dx)
        dz = math.copysign(cz_ + ez2 * r, dz)
    return dx, dz


def screen_grid(cx_, cz_, A, Bh, r, GA, GB, DE, BULGE, off):
    """One curved surface: returns (verts world, front-facing normals, uvs, grid index fn,
    boundary loop (CCW seen from the front), NU, NV)."""
    NU = max(8, round(2 * A / GRID_STEP))
    NV = max(8, round(2 * Bh / GRID_STEP))
    verts, nrms, uvs = [], [], []
    for j in range(NV + 1):
        for i in range(NU + 1):
            u, v = -1 + 2 * i / NU, -1 + 2 * j / NV
            dx, dz = rr_map(u, v, A, Bh, r)
            d, fx_, fz_ = pillow(dx, dz, GA, GB, DE, BULGE)
            verts.append(Vector(Pm(cx_ + dx, d + off, cz_ + dz)))
            nrms.append(Vector((fx_, -1.0, fz_)).normalized())      # (x, d, z) -> world axes
            uvs.append(((u + 1) / 2, (v + 1) / 2))
    idx = lambda i, j: j * (NU + 1) + i
    loop = ([idx(i, 0) for i in range(NU)] + [idx(NU, j) for j in range(NV)] +
            [idx(i, NV) for i in range(NU, 0, -1)] + [idx(0, j) for j in range(NV, 0, -1)])
    return verts, nrms, uvs, idx, loop, NU, NV


def make_surface_obj(name, verts, faces, loop_nrms, mat, coll, root, uvs=None):
    c = Vector([(min(v[k] for v in verts) + max(v[k] for v in verts)) / 2 for k in range(3)])
    me = bpy.data.meshes.new(PFX + name)
    me.from_pydata([v - c for v in verts], [], faces)
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    if uvs is not None:
        uvl = me.uv_layers.new(name='UVMap')
        for p in me.polygons:
            for li in p.loop_indices:
                uvl.data[li].uv = uvs[me.loops[li].vertex_index]
    me.normals_split_custom_set(loop_nrms(me))
    me.update()
    ob = bpy.data.objects.new(PFX + name, me)
    coll.objects.link(ob)
    ob.parent = root
    ob.location = c
    ob['atlas'] = 'Monitor'
    return ob


def crt_glass(M, coll, root, cx_, cz_, GA, GB, r, DE, BULGE, GT):
    """Clear glass as a thin closed shell: front + back surface joined by a rim."""
    vf, nf, _, idx, loop, NU, NV = screen_grid(cx_, cz_, GA, GB, r, GA, GB, DE, BULGE, 0.0)
    vb, _, _, _, _, _, _ = screen_grid(cx_, cz_, GA, GB, r, GA, GB, DE, BULGE, GT)
    nb = len(vf)
    verts = vf + vb
    faces, kind = [], []
    for j in range(NV):
        for i in range(NU):
            q = [idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)]
            faces.append(q)
            kind.append(0)
            faces.append([nb + k for k in q[::-1]])
            kind.append(1)
    L = len(loop)
    for k in range(L):
        a0, a1 = loop[k], loop[(k + 1) % L]
        faces.append([a1, a0, nb + a0, nb + a1])
        kind.append(2)

    def loop_nrms(me):
        out = []
        for p in me.polygons:
            for li in p.loop_indices:
                vi = me.loops[li].vertex_index
                if kind[p.index] == 0:
                    out.append(tuple(nf[vi]))
                elif kind[p.index] == 1:
                    out.append(tuple(-nf[vi - nb]))
                else:
                    out.append(tuple(p.normal))
        return out
    return [make_surface_obj('Monitor_CRT_Glass', verts, faces, loop_nrms, M['glass'], coll, root)]


def crt_display(M, coll, root, cx_, cz_, GA, GB, grow, r, DE, BULGE, off):
    """The display surface: same curve, smaller outline, UVs 0..1 across it."""
    A, Bh = GA + grow, GB + grow
    v, n, uv, idx, _, NU, NV = screen_grid(cx_, cz_, A, Bh, r, GA, GB, DE, BULGE, off)
    faces = [[idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)]
             for j in range(NV) for i in range(NU)]

    def loop_nrms(me):
        return [tuple(n[me.loops[li].vertex_index]) for p in me.polygons for li in p.loop_indices]
    return [make_surface_obj('Monitor_Display', v, faces, loop_nrms, M['display'], coll, root, uvs=uv)]


def build_monitor(M, coll, root):
    objs = []
    PL = M['plastic']
    Z0, Z1 = BODY_Z, TOP_Z

    # ===== front shell + screen surround (one moulding) =====
    s = MB('MonitorShell')
    s.part('Monitor_Front_Shell')
    R, RC = 6.0, 10.0
    loops = [(12, MW - 12, Z0 + 14, Z1 - 12, 150, 8),        # inner edge of the step to the rear hood
             (0, MW, Z0, Z1, 150, RC),
             (0, MW, Z0, Z1, R, RC)]
    for th in (30, 60, 90):
        i = R * (1 - math.cos(math.radians(th)))
        loops.append((i, MW - i, Z0 + i, Z1 - i, R * (1 - math.sin(math.radians(th))), RC - i))
    # screen surround: groove, inset frame, sloped lip down to the glass
    SX0, SX1, SZ0, SZ1 = 37.5, MW - 37.5, 101.0, 311.0      # visible glass, 279 x 210 mm
    loops += [
        (18.0, MW - 18.0, 85.0, 334.0, 0.0, 3.0),
        (18.0, MW - 18.0, 85.0, 334.0, 2.5, 3.0),             # groove round the inset frame
        (20.0, MW - 20.0, 87.0, 332.0, 2.5, 3.0),
        (21.5, MW - 21.5, 88.5, 330.5, 1.0, 3.5),             # bevelled frame edge
        (31.0, MW - 31.0, 94.0, 325.0, 1.0, 8.0),             # flat frame face
        (32.5, MW - 32.5, 95.5, 323.5, 2.6, 9.0),
        (SX0, SX1, SZ0, SZ1, 14.0, 11.0),                     # lip meets the glass
    ]
    s.loft(loops, PL, n=6)
    objs += s.finalize(coll, root, 'Monitor', bevel=0.35)

    # ===== rear hood (tapers back to the neck cover) =====
    h = MB('MonitorHood')
    h.part('Monitor_Rear_Hood')
    h.loft([(12, MW - 12, Z0 + 14, Z1 - 12, 150, 8),
            (40, MW - 40, Z0 + 32, Z1 - 26, 300, 14),
            (66, MW - 66, Z0 + 50, Z1 - 44, 376, 18),
            (70, MW - 70, Z0 + 54, Z1 - 48, 380, 15),
            (CX - 1, CX + 1, 205, 207, 380, 0.6)], PL, n=6)
    objs += h.finalize(coll, root, 'Monitor', bevel=0.35)

    # ===== CRT glass + display: curved face, rounded-rectangle outline =====
    # Built directly as regular quad grids (no rings/fans) with analytic normals, so the
    # shading is perfectly smooth.  Outline = the lip opening's rounded rectangle (r 11);
    # glass grown 0.8 mm so its rim tucks behind the lip, display 1 mm inside the opening.
    EXP = 0.8
    DSP_GROW = -1.0
    DE, BULGE = 14.4, 8.5                  # rim depth (lip ends at 14.0), centre bulge
    GT = 0.5                               # glass thickness
    DSP_OFF = GT + 1.0                     # display set back behind the black mask
    gcx, gcz = CX, (SZ0 + SZ1) / 2
    GA, GB = (SX1 - SX0) / 2 + EXP, (SZ1 - SZ0) / 2 + EXP     # glass half sizes (bulge frame)
    objs += crt_glass(M, coll, root, gcx, gcz, GA, GB, 11.0 + EXP, DE, BULGE, GT)
    objs += crt_display(M, coll, root, gcx, gcz, GA, GB, DSP_GROW - EXP, 11.0 + DSP_GROW,
                        DE, BULGE, DSP_OFF)

    # black filler ring (cross-section in g = growth beyond the lip opening, d = depth):
    # front face buried behind the lip, steps round the glass edge, then a thin black mask
    # just behind the glass that overlaps the display edge by 1 mm
    gk = MB('MonitorScreenSurround')
    gk.part('Monitor_Screen_Surround')
    MK0, MK1 = DE + GT + 0.1, DE + GT + 0.4          # mask between glass back and display
    sec = [(12.0, 13.2), (EXP + 0.4, 13.2), (EXP + 0.4, MK0), (DSP_GROW - 1.0, MK0),
           (DSP_GROW - 1.0, MK1), (12.0, MK1)]
    gk.loft([(SX0 - gg, SX1 + gg, SZ0 - gg, SZ1 + gg, dd, max(11.0 + gg, 0.5)) for gg, dd in sec],
            M['inside'], n=8)
    objs += gk.finalize(coll, root, 'Monitor', bevel=0, smooth=30)

    # ===== badge, control strip, buttons, thumbwheels =====
    f = MB('MonitorFront')
    dec = MB('MonitorDecals')
    f.part('Monitor_Badge_Plate')
    f.box(36.0, 97.0, -0.6, 0.5, 66.0, 81.0, M['badge'])
    dec.part('Monitor_Label_Badge')
    dec.decal_front(36.15, 96.85, 66.15, 80.85, -0.68, uvr('badge'), M['decal'])
    # control strip along the bottom edge, proud of the face
    SD0, SZB, SZT = -2.0, Z0, 63.0
    f.part('Monitor_Control_Strip')
    f.box(6.0, 299.5, SD0, 8.0, SZB, SZT, PL)
    f.part('Monitor_Power_Button')
    f.box(300.2, 324.8, SD0 - 0.6, 8.0, SZB + 0.6, SZT - 0.6, PL)
    f.part('Monitor_Control_Strip_End')
    f.box(325.5, MW - 6.0, SD0, 8.0, SZB, SZT, PL)
    f.part('Monitor_Power_LED')
    f.box(282.0, 286.5, SD0 - 0.3, SD0 + 0.5, 54.0, 56.5, M['led'])
    iz = (SZB + SZT) / 2
    dec.part('Monitor_Label_Controls')
    for key, x in (('sun', 49.0), ('contrast', 84.0)):
        dec.decal_front(x - 3.5, x + 3.5, iz - 3.5, iz + 3.5, SD0 - 0.08, uvr(key), M['decal'])
    dec.decal_front(312.5 - 3.5, 312.5 + 3.5, iz - 3.5, iz + 3.5, SD0 - 0.68, uvr('power'), M['decal'])
    # brightness / contrast thumbwheels peeking out under the strip
    for name, x in (('Monitor_Thumbwheel_Brightness', 49.0), ('Monitor_Thumbwheel_Contrast', 84.0)):
        f.part(name)
        cylx(f, x - 7.0, x + 7.0, 7.0, Z0 + 1.0, 8.0, M['wheel'], seg=36)
    objs += f.finalize(coll, root, 'Monitor', bevel=0.3)
    objs += dec.finalize(coll, root, 'MonitorDecal', bevel=0, recalc=False, smooth=0)

    # ===== tilt / swivel stand =====
    st = MB('MonitorStand')
    BCD = 125.0                                   # base centre depth
    st.part('Monitor_Base')
    frustum_z(st, [(CX - 125, CX + 125, BCD - 115, BCD + 115, 0.0),
                   (CX - 125, CX + 125, BCD - 115, BCD + 115, 8.0),
                   (CX - 88, CX + 88, BCD - 80, BCD + 80, 24.0)], PL)
    st.part('Monitor_Swivel')
    st.cylz(CX, BCD - 10, 55.0, 24.0, BODY_Z, PL, seg=64)
    objs += st.finalize(coll, root, 'Monitor', bevel=1.2, smooth=40)
    return objs


# --------------------------------------------------------------------------
# rear IO, stickers and cables
def decal_back(mb, x0, x1, z0, z1, d, uvr, mt):
    """Decal facing +d (seen from behind, so u runs towards -x)."""
    i = [mb.vert(x1, d, z0), mb.vert(x0, d, z0), mb.vert(x0, d, z1), mb.vert(x1, d, z1)]
    f = mb.face(i, mt)
    u0, v0, u1, v1 = uvr
    mb.uv[f] = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def rbox(mb, x0, x1, z0, z1, d0, d1, r, mt, taper=None):
    """Closed rounded box along d; taper=(x0, x1, z0, z1, r) sets the far-end section."""
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    e = taper or (x0, x1, z0, z1, r)
    ecx, ecz = (e[0] + e[1]) / 2, (e[2] + e[3]) / 2
    mb.loft([(cx - 0.2, cx + 0.2, cz - 0.2, cz + 0.2, d0, 0.1),
             (x0, x1, z0, z1, d0, r), (e[0], e[1], e[2], e[3], d1, e[4]),
             (ecx - 0.2, ecx + 0.2, ecz - 0.2, ecz + 0.2, d1, 0.1)], mt, n=5)


def tube(name, pts_m, radius_m, mt, coll, root):
    """Cable along a smooth bezier through world-space points (metres)."""
    cu = bpy.data.curves.new(name + '_crv', 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = radius_m
    cu.bevel_resolution = 3
    cu.use_fill_caps = True
    cu.resolution_u = 12
    sp = cu.splines.new('BEZIER')
    sp.bezier_points.add(len(pts_m) - 1)
    for i, p in enumerate(pts_m):
        bp = sp.bezier_points[i]
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = 'AUTO'
    tmp = bpy.data.objects.new(name + '_tmp', cu)
    coll.objects.link(tmp)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp, do_unlink=True)
    bpy.data.curves.remove(cu)
    me.name = PFX + name
    vs = [v.co for v in me.vertices]
    c = Vector([(min(v[i] for v in vs) + max(v[i] for v in vs)) / 2 for i in range(3)])
    me.transform(Matrix.Translation(-c))
    me.materials.append(mt)
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(PFX + name, me)
    coll.objects.link(ob)
    ob.parent = root
    ob.location = c
    ob['atlas'] = 'Monitor'
    return ob


# rear face of the hood: flat at d = 380, x 70..284, z 100..308 (r 15)
RD = 380.0
IO_D = 384.0                              # face of the moulded connector housing
# x is measured from the left as seen from the FRONT, so from behind the AC inlet is on
# the left and the video input on the right (each above its socket on the case).
VX, VZ = 125.0, 140.0                     # video input
AX, AZ = 215.0, 140.0                     # IEC power inlet
# case-side sockets (system-unit frame, from build.py)
CV_X, CV_Z = CASE_W - (268.6 + 3 * 20.32 + 9.15), (86.0 + 116.8) / 2    # Port_Video
CP_X, CP_Z, CP_D = CASE_W - 242.0, 64.0, 413.6                          # Monitor_Power_Socket


def build_rear(M, coll, root):
    objs = []
    PL = M['plastic']
    r = MB('MonitorRear')
    dec = MB('MonitorRearDecals')

    # ---- moulded connector housing proud of the rear face
    r.part('Monitor_Rear_IO_Housing')
    rbox(r, 98.0, 252.0, 112.0, 166.0, RD - 1.0, IO_D, 6.0, PL)

    # ---- video input: female DE-9, long axis horizontal
    r.part('Monitor_Video_Input')
    r.box(VX - 15.4, VX + 15.4, IO_D, IO_D + 0.8, VZ - 6.25, VZ + 6.25, M['steel'])
    shell = [(VX - 8.4, VZ + 3.9), (VX - 7.1, VZ - 3.9), (VX + 7.1, VZ - 3.9), (VX + 8.4, VZ + 3.9)]
    r.extrude_xz(shell, IO_D + 0.8, IO_D + 6.0, M['steel'])
    ins = [(VX - 7.5, VZ + 3.1), (VX - 6.4, VZ - 3.1), (VX + 6.4, VZ - 3.1), (VX + 7.5, VZ + 3.1)]
    r.extrude_xz(ins, IO_D + 5.0, IO_D + 6.1, M['gloss'])
    for x in (VX - 12.5, VX + 12.5):
        r.cyl(x, VZ, 2.6, IO_D + 0.8, IO_D + 5.6, M['steel'], seg=6)

    # ---- IEC C14 inlet
    r.part('Monitor_AC_Inlet')
    r.plate(AX - 13.2, AX + 13.2, AZ - 9.7, AZ + 9.7, IO_D, IO_D + 3.0,
            [(AX - 10.5, AX + 10.5, AZ - 7.0, AZ + 7.0)], M['gloss'])
    r.box(AX - 13.2, AX + 13.2, IO_D - 0.4, IO_D + 0.2, AZ - 9.7, AZ + 9.7, M['gloss'])
    for dx, dz in ((-5.5, -1.8), (0.0, 2.6), (5.5, -1.8)):
        r.box(AX + dx - 0.7, AX + dx + 0.7, IO_D + 0.2, IO_D + 6.0, AZ + dz - 2.0, AZ + dz + 2.0,
              M['brass'])

    # ---- plugs seated in them
    r.part('Monitor_Video_Plug_Shell')
    r.box(VX - 9.6, VX + 9.6, IO_D + 6.0, IO_D + 8.5, VZ - 5.0, VZ + 5.0, M['steel'])
    r.part('Monitor_Video_Plug_Hood')
    rbox(r, VX - 16.5, VX + 16.5, VZ - 7.5, VZ + 7.5, IO_D + 8.5, IO_D + 34.0, 2.0, M['conn'],
         taper=(VX - 8.0, VX + 8.0, VZ - 5.0, VZ + 5.0, 3.0))
    r.part('Monitor_Video_Plug_Thumbscrews')
    for x in (VX - 12.5, VX + 12.5):
        r.cyl(x, VZ, 1.6, IO_D + 5.6, IO_D + 30.0, M['steel'], seg=16)
        r.cyl(x, VZ, 3.4, IO_D + 30.0, IO_D + 36.0, M['conn'], seg=20)
    r.part('Monitor_Video_Cable_Boot')
    r.cyl(VX, VZ, 4.0, IO_D + 33.0, IO_D + 44.0, M['cable'], seg=24)
    r.part('Monitor_Power_Cord_Plug')
    rbox(r, AX - 10.2, AX + 10.2, AZ - 6.7, AZ + 6.7, IO_D + 0.6, IO_D + 4.0, 1.5, M['conn'])
    rbox(r, AX - 12.5, AX + 12.5, AZ - 9.0, AZ + 9.0, IO_D + 4.0, IO_D + 30.0, 2.5, M['conn'],
         taper=(AX - 6.0, AX + 6.0, AZ - 5.0, AZ + 5.0, 2.8))
    r.part('Monitor_Power_Cord_Boot')
    r.cyl(AX, AZ, 4.2, IO_D + 29.0, IO_D + 40.0, M['cable'], seg=24)
    objs += r.finalize(coll, root, 'Monitor', bevel=0.3)

    # ---- stickers / printed labels
    dec.part('Monitor_Label_Rating')
    decal_back(dec, 122.5, 231.5, 198.0, 260.3, RD + 0.08, uvr('rating'), M['decal'])
    dec.part('Monitor_Label_Caution')
    decal_back(dec, 129.0, 225.0, 270.0, 283.0, RD + 0.08, uvr('warn'), M['decal'])
    dec.part('Monitor_Label_IO')
    decal_back(dec, VX - 9.0, VX + 9.0, 118.0, 123.0, IO_D + 0.06, uvr('lbl_video'), M['decal'])
    decal_back(dec, AX - 9.0, AX + 9.0, 118.0, 123.0, IO_D + 0.06, uvr('lbl_ac'), M['decal'])
    objs += dec.finalize(coll, root, 'MonitorDecal', bevel=0, recalc=False, smooth=0)

    # ---- case ends (system-unit frame)
    B['P'] = P_CASE
    c = MB('MonitorCaseEnds')
    c.part('Monitor_Video_Case_Plug_Shell')
    c.box(CV_X - 4.9, CV_X + 4.9, 416.4, 419.5, CV_Z - 9.6, CV_Z + 9.6, M['steel'])
    c.part('Monitor_Video_Case_Plug_Hood')
    rbox(c, CV_X - 7.5, CV_X + 7.5, CV_Z - 16.5, CV_Z + 16.5, 419.5, 445.0, 2.0, M['conn'],
         taper=(CV_X - 5.0, CV_X + 5.0, CV_Z - 8.0, CV_Z + 8.0, 3.0))
    c.part('Monitor_Video_Case_Plug_Thumbscrews')
    for zz in (CV_Z - 12.8, CV_Z + 12.8):
        c.cyl(CV_X, zz, 1.6, 416.4, 441.0, M['steel'], seg=16)
        c.cyl(CV_X, zz, 3.4, 441.0, 447.0, M['conn'], seg=20)
    c.part('Monitor_Video_Case_Cable_Boot')
    c.cyl(CV_X, CV_Z, 4.0, 444.0, 455.0, M['cable'], seg=24)
    c.part('Monitor_Power_Cord_Case_Plug')
    c.cyl(CP_X, CP_Z, 5.3, CP_D - 2.4, CP_D + 0.2, M['conn'], seg=28)
    rbox(c, CP_X - 9.6, CP_X + 9.6, CP_Z - 9.6, CP_Z + 9.6, CP_D, CP_D + 24.0, 9.5, M['conn'],
         taper=(CP_X - 5.0, CP_X + 5.0, CP_Z - 5.0, CP_Z + 5.0, 4.9))
    c.part('Monitor_Power_Cord_Case_Boot')
    c.cyl(CP_X, CP_Z, 4.2, CP_D + 23.0, CP_D + 34.0, M['cable'], seg=24)
    objs += c.finalize(coll, root, 'Monitor', bevel=0.3)

    # ---- cables: out of the monitor, droop behind the case, into the rear sockets
    mp = lambda x, d, z: Vector(Pm(x, d, z))
    cp = lambda x, d, z: Vector(P_CASE(x, d, z))
    vd = IO_D + 44.0
    video = [mp(VX, vd, VZ), mp(VX, vd + 12, VZ - 3), mp(VX + 2, vd + 28, VZ - 32),
             cp(190, 498, 165), cp(176, 494, 128), cp(167, 482, 104), cp(CV_X, 466, CV_Z),
             cp(CV_X, 455.0, CV_Z)]
    objs.append(tube('Monitor_Video_Cable', video, 3.0 * MM, M['cable'], coll, root))
    pd = IO_D + 40.0
    power = [mp(AX, pd, AZ), mp(AX, pd + 12, AZ - 2), mp(AX - 2, pd + 28, AZ - 30),
             cp(286, 492, 160), cp(275, 494, 120), cp(266, 488, 85), cp(CP_X, 470, CP_Z + 2),
             cp(CP_X, CP_D + 34.0, CP_Z)]
    objs.append(tube('Monitor_Power_Cord', power, 3.2 * MM, M['cable'], coll, root))
    B['P'] = Pm
    return objs


def main():
    clear_previous()
    scene = [s_ for s_ in bpy.data.scenes if not s_.name.endswith('DecalAtlas')][0]
    M = make_materials()
    M['decal'].node_tree.nodes['DECALS'].image = build_decals()
    coll = bpy.data.collections.new(PFX + 'Monitor')
    scene.collection.children.link(coll)
    root = bpy.data.objects.new(PFX + 'CompaqMonitor', None)
    root.empty_display_type = 'PLAIN_AXES'
    root.empty_display_size = 0.05
    coll.objects.link(root)
    objs = build_monitor(M, coll, root)
    objs += build_rear(M, coll, root)
    for o in objs:                      # make sure the decal UVs are the render UVs
        if o.type == 'MESH' and o.data.uv_layers:
            uv = o.data.uv_layers[0]
            o.data.uv_layers.active = uv
            uv.active_render = True
    # root at the centre of the base underside so the monitor moves as one
    L = Vector(Pm(CX, 125.0, 0.0))
    root.location = L
    for o in objs:
        o.location = o.location - L
    return {o.name: (len(o.data.vertices), len(o.data.polygons)) for o in objs}


from mathutils import Vector, Matrix
RESULT = main()
