"""ENIAC textures: procedural wrinkled-black crackle set (numpy) and the
lettering atlas (rendered from text objects in a throwaway Workbench scene).

No photo-derived pixels (decisions.md #4). Outputs go to model/textures/.
"""
import bpy, math, os
import numpy as np

ATLAS_PX = 2048


# ------------------------------------------------------------------ crackle set
def _band(rng, fr, f0, bw, n):
    w = rng.standard_normal((n, n))
    F = np.fft.fft2(w) * np.exp(-((fr - f0) / bw) ** 2)
    b = np.real(np.fft.ifft2(F))
    return b / np.abs(b).max()


def _save(name, arr, path, srgb):
    """arr: (n, n, 3|4) float, row 0 = bottom (Blender convention)."""
    n = arr.shape[0]
    if arr.shape[2] == 3:
        arr = np.concatenate([arr, np.ones((n, n, 1), np.float32)], axis=2)
    img = bpy.data.images.get(name) or bpy.data.images.new(name, n, n, alpha=False, float_buffer=False)
    img.colorspace_settings.name = 'sRGB' if srgb else 'Non-Color'
    img.pixels.foreach_set(arr.astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    return img


def _to_srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def crackle_set(outdir, n=1024, seed=1946):
    """Tileable wrinkled ("crackle") black finish: albedo, roughness, normal.
    One repeat covers CRACKLE_TILE metres (0.30 m), so the wrinkle cells are
    about 2-3 mm, like baked wrinkle enamel."""
    rng = np.random.default_rng(seed)
    f = np.fft.fftfreq(n) * n
    fx, fy = np.meshgrid(f, f)
    fr = np.hypot(fx, fy)
    r1 = 1.0 - np.abs(_band(rng, fr, 110, 35, n))       # ridge network, main wrinkle
    r2 = 1.0 - np.abs(_band(rng, fr, 260, 70, n))       # fine secondary wrinkle
    low = _band(rng, fr, 6, 4, n)                        # slow mottling
    h = 0.75 * r1 ** 5 + 0.25 * r2 ** 5
    h = (h - h.min()) / (h.max() - h.min())
    # normal (OpenGL / glTF convention), row index = v
    s = 9.0
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * s
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * s
    nz = np.ones_like(h)
    ln = np.sqrt(dx * dx + dy * dy + 1)
    nrm = np.stack([-dx / ln, -dy / ln, nz / ln], axis=2) * 0.5 + 0.5
    # albedo: near-black paint, ridges a touch lighter, faint mottling (linear)
    alb = 0.022 + 0.012 * h + 0.004 * low
    alb = _to_srgb(np.stack([alb, alb, alb * 1.02], axis=2))
    # roughness: ridges glossier than valleys (semi-matte enamel)
    rough = np.clip(0.72 - 0.22 * h + 0.03 * low, 0.35, 0.9)
    rough = np.stack([rough, rough, rough], axis=2)
    os.makedirs(outdir, exist_ok=True)
    return {
        "albedo": _save("ENIAC_Crackle_Albedo", alb, os.path.join(outdir, "eniac_crackle_albedo.png"), True),
        "rough": _save("ENIAC_Crackle_Rough", rough, os.path.join(outdir, "eniac_crackle_rough.png"), False),
        "normal": _save("ENIAC_Crackle_Normal", nrm, os.path.join(outdir, "eniac_crackle_normal.png"), False),
    }


# ------------------------------------------------------------------ atlas layout
PROG_LABELS = ["α", "β", "γ", "δ", "ε", "0", "A", "AS", "S"]


def atlas_layout(plates):
    """plates: list of (key, [lines]). Returns {key: (x0, y0, x1, y1)} in px, y down,
    plus the draw list. Simple shelf packer, 4 px gutters."""
    items = []
    for key, lines in plates:
        items.append((key, 504, 81 if len(lines) == 1 else 147, ("plate", lines)))
    items.sort(key=lambda it: it[2])            # single-line rows first
    for n in range(1, 13):
        items.append(("prog_%d" % n, 124, 124, ("prog", n)))
    items += [("repeat", 124, 124, ("dial", [str(i) for i in range(1, 10)])),
              ("decade", 124, 124, ("dial", [str(i) for i in range(10)])),
              ("acc_hours", 124, 220, ("hours", None)),
              ("sigfig", 92, 188, ("sigfig", None)),
              ("meter", 252, 252, ("meter", None)),
              ("crt", 252, 252, ("crt", None)),
              ("placard", 508, 232, ("placard", None)),
              ("card_init", 252, 132, ("card", 5)),
              ("card_cyc", 252, 188, ("card", 7)),
              ("white_sq", 124, 110, ("card", 2)),
              ("white_strip", 508, 28, ("card", 0))]
    tiles, draw = {}, []
    x = y = rowh = 0
    for key, w, h, spec in items:
        if x + w + 4 > ATLAS_PX:
            x, y, rowh = 0, y + rowh + 4, 0
        r = (x + 2, y + 2, x + 2 + w, y + 2 + h)
        tiles[key] = r
        draw.append((key, r, spec))
        x += w + 4
        rowh = max(rowh, h)
    assert y + rowh < ATLAS_PX - 32, "atlas overflow"
    return tiles, draw


# ------------------------------------------------------------------ atlas render
class _Canvas:
    def __init__(self, scene):
        self.sc = scene
        self.coll = scene.collection
        self.mats = {}

    def mat(self, rgb):
        key = tuple(round(c, 3) for c in rgb)
        if key not in self.mats:
            m = bpy.data.materials.new("_atlas_%d" % len(self.mats))
            m.diffuse_color = (*rgb, 1)
            self.mats[key] = m
        return self.mats[key]

    def rect(self, x0, y0, x1, y1, rgb, z=0.0):
        me = bpy.data.meshes.new("_r")
        me.from_pydata([(x0, -y0, z), (x1, -y0, z), (x1, -y1, z), (x0, -y1, z)], [], [(0, 3, 2, 1)])
        me.materials.append(self.mat(rgb))
        ob = bpy.data.objects.new("_r", me)
        self.coll.objects.link(ob)

    def frame(self, r, rgb, t=2, inset=4, z=0.5):
        x0, y0, x1, y1 = r[0] + inset, r[1] + inset, r[2] - inset, r[3] - inset
        self.rect(x0, y0, x1, y0 + t, rgb, z)
        self.rect(x0, y1 - t, x1, y1, rgb, z)
        self.rect(x0, y0, x0 + t, y1, rgb, z)
        self.rect(x1 - t, y0, x1, y1, rgb, z)

    def disc(self, cx, cy, r, rgb, z=0.0, seg=64):
        vs = [(cx, -cy, z)] + [(cx + r * math.cos(2 * math.pi * i / seg), -cy - r * math.sin(2 * math.pi * i / seg), z)
                               for i in range(seg)]
        fs = [(0, 1 + (i + 1) % seg, 1 + i) for i in range(seg)]
        me = bpy.data.meshes.new("_d")
        me.from_pydata(vs, [], fs)
        me.materials.append(self.mat(rgb))
        ob = bpy.data.objects.new("_d", me)
        self.coll.objects.link(ob)

    def line(self, x0, y0, x1, y1, w, rgb, z=1.0):
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy) or 1
        nx, ny = -dy / L * w / 2, dx / L * w / 2
        me = bpy.data.meshes.new("_l")
        me.from_pydata([(x0 + nx, -(y0 + ny), z), (x1 + nx, -(y1 + ny), z),
                        (x1 - nx, -(y1 - ny), z), (x0 - nx, -(y0 - ny), z)], [], [(0, 1, 2, 3)])
        me.materials.append(self.mat(rgb))
        ob = bpy.data.objects.new("_l", me)
        self.coll.objects.link(ob)
        # winding may face down: workbench renders both sides, fine

    def text(self, s, cx, cy, size, rgb=(1, 1, 1), maxw=None, z=2.0, align='CENTER'):
        cu = bpy.data.curves.new("_t", 'FONT')
        cu.body = s
        cu.align_x = align
        cu.align_y = 'CENTER'
        cu.size = size
        cu.space_character = 1.08
        ob = bpy.data.objects.new("_t", cu)
        ob.location = (cx, -cy, z)
        cu.materials.append(self.mat(rgb))
        self.coll.objects.link(ob)
        if maxw:
            bpy.context.view_layer.update()
            w = ob.dimensions.x
            if w > maxw:
                cu.size = size * maxw / w
        return ob


def _draw_tile(cv, key, r, spec):
    kind, arg = spec
    x0, y0, x1, y1 = r
    w, h = x1 - x0, y1 - y0
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    W, G, K = (0.92, 0.92, 0.88), (0.45, 0.45, 0.43), (0.0, 0.0, 0.0)
    if kind == "plate":                     # etched zinc name plate: white caps, edge line
        cv.frame(r, G, t=2, inset=5)
        n = len(arg)
        lh = (h - 22) / n
        for i, s in enumerate(arg):
            cv.text(s, cx, y0 + 11 + lh * (i + 0.5), lh * 0.62, W, maxw=w - 48)
    elif kind == "prog":                    # accumulator program switch legend
        cv.text(str(arg), x0 + 16, y0 + 18, 22, W)
        cv.text("C", cx + 22, y0 + 14, 13, W)
        R = w * 0.38
        for i, s in enumerate(PROG_LABELS):
            a = math.radians(205 - i * (230 / (len(PROG_LABELS) - 1)))
            cv.text(s, cx + R * math.cos(a), cy + 12 - R * math.sin(a), 13, W)
    elif kind == "dial":
        R = w * 0.36
        n = len(arg)
        for i, s in enumerate(arg):
            a = math.radians(220 - i * (260 / (n - 1)))
            cv.text(s, cx + R * math.cos(a), cy + 6 - R * math.sin(a), 16, W)
    elif kind == "hours":
        cv.rect(cx - 22, y0 + 14, cx + 22, y0 + 34, (0.8, 0.8, 0.76), 0.5)
        cv.text("HOURS", cx, y0 + 48, 13, W)
        cv.text("ACCUMULATOR", cx, y0 + 92, 12, W, maxw=w - 10)
        cv.text("HEATERS", cx, y0 + 150, 12, W)
        cv.text("OFF       ON", cx, y0 + 196, 11, W)
    elif kind == "sigfig":
        for i in range(11):
            cv.text(str(10 - i), x0 + 18, y0 + 18 + i * 13, 11, W)
        cv.text("SIG", cx + 14, y1 - 30, 11, W)
        cv.text("FIG", cx + 14, y1 - 16, 11, W)
    elif kind == "meter":                   # moving-coil meter face (white, black scale)
        cv.disc(cx, cy, w * 0.48, W, 0.0)
        R = w * 0.38
        for i in range(21):
            a = math.radians(150 - i * 6)
            L = 18 if i % 5 == 0 else 10
            cv.line(cx + R * math.cos(a), cy + 20 - R * math.sin(a),
                    cx + (R - L) * math.cos(a), cy + 20 - (R - L) * math.sin(a), 3, K)
        for i, s in enumerate(("0", "5", "10", "15", "20")):
            a = math.radians(150 - i * 30)
            cv.text(s, cx + (R - 34) * math.cos(a), cy + 20 - (R - 34) * math.sin(a), 16, K)
        cv.text("VOLTS", cx, cy + 52, 18, K)
        a = math.radians(105)
        cv.line(cx, cy + 20, cx + (R - 6) * math.cos(a), cy + 20 - (R - 6) * math.sin(a), 4, K, 1.5)
        cv.disc(cx, cy + 20, 9, K, 1.6)
    elif kind == "crt":                     # cathode-ray tube face, dark green graticule
        cv.disc(cx, cy, w * 0.48, (0.035, 0.07, 0.05), 0.0)
        for i in range(-4, 5):
            c = (0.12, 0.22, 0.15)
            cv.line(cx - w * 0.36, cy + i * 22, cx + w * 0.36, cy + i * 22, 2, c)
            cv.line(cx + i * 22, cy - w * 0.36, cx + i * 22, cy + w * 0.36, 2, c)
    elif kind == "placard":                 # initiating unit placard (photo reading, approximate)
        cv.frame(r, G, t=3, inset=6)
        rows = [("THE ENIAC", 34, 46), ("ELECTRONIC NUMERICAL INTEGRATOR AND COMPUTER", 13, 26),
                ("BUILT FOR THE", 12, 24), ("ORDNANCE DEPARTMENT, U.S. ARMY", 13, 24),
                ("MOORE SCHOOL OF ELECTRICAL ENGINEERING", 13, 24), ("UNIVERSITY OF PENNSYLVANIA", 13, 24)]
        y = y0 + 38
        for s, sz, adv in rows:
            cv.text(s, cx, y, sz, W, maxw=w - 48)
            y += adv
    elif kind == "card":                    # white card with typed lines (illegible, drawn as bars)
        cv.rect(x0, y0, x1, y1, W, 0.0)
        for i in range(arg):
            yy = y0 + 18 + i * ((h - 30) / max(arg, 1))
            cv.rect(x0 + 14, yy, x1 - 14 - (i * 37 % 60), yy + 6, (0.35, 0.35, 0.35), 0.5)


def render_atlas(draw, path):
    """Render the atlas into path (2048 px PNG) from a throwaway scene."""
    main = bpy.context.window.scene if bpy.context.window else bpy.context.scene
    sc = bpy.data.scenes.new("_AtlasScene")
    wd = bpy.data.worlds.new("_atlas_world")
    wd.color = (0, 0, 0)
    sc.world = wd
    if bpy.context.window:
        bpy.context.window.scene = sc
    cv = _Canvas(sc)
    for key, r, spec in draw:
        _draw_tile(cv, key, r, spec)
    cam = bpy.data.objects.new("_atlas_cam", bpy.data.cameras.new("_atlas_cam"))
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = ATLAS_PX
    cam.location = (ATLAS_PX / 2, -ATLAS_PX / 2, 50)
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.engine = 'BLENDER_WORKBENCH'
    sc.display.shading.light = 'FLAT'
    sc.display.shading.color_type = 'MATERIAL'
    sc.display.render_aa = '16'
    sc.view_settings.view_transform = 'Standard'
    sc.render.resolution_x = sc.render.resolution_y = ATLAS_PX
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.filepath = path
    with bpy.context.temp_override(scene=sc):
        bpy.ops.render.render(write_still=True, scene=sc.name)
    # clean up everything the canvas made
    for ob in list(sc.collection.objects):
        data = ob.data
        bpy.data.objects.remove(ob)
        if isinstance(data, bpy.types.Mesh):
            bpy.data.meshes.remove(data)
        elif isinstance(data, bpy.types.Curve):
            bpy.data.curves.remove(data)
        elif isinstance(data, bpy.types.Camera):
            bpy.data.cameras.remove(data)
    for m in cv.mats.values():
        bpy.data.materials.remove(m)
    bpy.data.scenes.remove(sc)
    bpy.data.worlds.remove(wd)
    if bpy.context.window:
        bpy.context.window.scene = main
    img = bpy.data.images.load(path, check_existing=True)
    img.name = "ENIAC_Labels_Atlas"
    img.colorspace_settings.name = 'sRGB'
    return img
