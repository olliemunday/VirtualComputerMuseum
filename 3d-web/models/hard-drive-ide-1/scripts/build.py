"""3.5-inch IDE (ATA) hard drive, c. 1997 (generic, invented brand "MERIDIAN Stratus 1280A") - procedural build.

Run:  /Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup --python <ROOT>/scripts/build.py
Saves <ROOT>/hard-drive-ide-1.blend and <ROOT>/textures/label.png (the top label, drawn here and rendered flat).
No GLB export, no bake.

Size (SFF-8301, 3.5" low-profile form factor, all mm):
    101.6 wide x 146.05 long x 25.4 high.
    Side mounting holes (6-32): 6.35 above the bottom, 28.5 / 88.5 / 130.1 from the connector end.
    Bottom mounting holes (6-32): 95.25 apart across, 41.28 / 85.73 / 117.48 from the connector end.
    40-pin ATA header (2.54 pitch, pin 20 absent, key slot up), jumper block, 4-pin 5.08 pitch power header.
The label carries no capacity or geometry, so one model serves every catalog.json hdd entry.

Scene frame: metres, Z up.  Origin = bottom centre / depth centre (floppy-drive-1 convention, so it drops on a
Mount_Bay* empty).  Front = -Y, connectors face +Y (into the case), label up (+Z), PCB down.
Seen from the rear, label up: ATA header left (+X), jumpers, power right (-X).
Everything is parented to the HDD1_Root empty at the origin.
"""
import bpy, bmesh, math, os, random
from mathutils import Matrix, Vector
from mathutils.geometry import convex_hull_2d

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BLEND = os.path.join(ROOT, 'hard-drive-ide-1.blend')
TEX = os.path.join(ROOT, 'textures')
LABEL_PNG = os.path.join(TEX, 'label.png')
PFX = 'HDD1_'
MM = 0.001
FONT_DIR = '/System/Library/Fonts/Supplemental/'

BRAND, MODEL = 'MERIDIAN', 'Stratus 1280A'

# ---- envelope
W, L, H = 101.6, 146.05, 25.4
HW, HL = W / 2, L / 2
RAIL = 5.0                       # side rail thickness
Z_PCB0, Z_PCB1 = 2.2, 3.8        # PCB underside / top
Z_FLOOR = 4.0                    # casting underside between the rails
Z_POCKET = 15.5                  # casting underside over the connectors
Y_POCKET = 60.5                  # connector pocket starts here
Z_CAST = 23.6                    # casting top
Z_PLATE = 24.4                   # cover plate top
Z_EMB = 25.3                     # embossed plateau top
SPINDLE = (-2.0, -22.5)
PIVOT = (16.0, 40.0)
SIDE_HOLES = [28.5, 88.5, 130.1]           # from the connector end
BOT_HOLES = [41.28, 85.73, 117.48]
LBL_W, LBL_H = 62.0, 50.0
LBL_C = SPINDLE

# rear connectors: x spans
MOLEX_X = (-44.25, -23.25)
JMP_X = (-21.75, -13.75)
IDE_X = (-12.25, 44.25)


def lin(hexcol):
    def f(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    h = hexcol.lstrip('#')
    return tuple(f(int(h[i:i + 2], 16)) for i in (0, 2, 4))


def mat(name, color, metal=0.0, rough=0.5):
    m = bpy.data.materials.new(PFX + name)
    m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (*lin(color), 1)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    m.diffuse_color = (*lin(color), 1)
    return m


class Part:
    """Accumulates primitives (mm) into one mesh object."""

    def __init__(self, name, material):
        self.name, self.material, self.bm = name, material, bmesh.new()

    def box(self, x0, x1, y0, y1, z0, z1):
        c = Vector(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)) * MM
        s = Matrix.Diagonal((abs(x1 - x0) * MM, abs(y1 - y0) * MM, abs(z1 - z0) * MM, 1))
        bmesh.ops.create_cube(self.bm, size=1.0, matrix=Matrix.Translation(c) @ s)
        return self

    def rbox(self, cx, cy, cz, sx, sy, sz, ang):
        """Box centred at (cx, cy, cz), turned ang radians about Z."""
        m = Matrix.Translation(Vector((cx, cy, cz)) * MM) @ Matrix.Rotation(ang, 4, 'Z') \
            @ Matrix.Diagonal((sx * MM, sy * MM, sz * MM, 1))
        bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        return self

    def cyl(self, cx, cy, cz, r, depth, axis='Z', seg=24):
        rot = {'Z': Matrix.Identity(4), 'X': Matrix.Rotation(math.pi / 2, 4, 'Y'),
               'Y': Matrix.Rotation(math.pi / 2, 4, 'X')}[axis]
        bmesh.ops.create_cone(self.bm, cap_ends=True, segments=seg, radius1=r * MM, radius2=r * MM,
                              depth=depth * MM, matrix=Matrix.Translation(Vector((cx, cy, cz)) * MM) @ rot)
        return self

    def prism(self, pts, z0, z1):
        """Closed prism from a CCW xy outline."""
        lo = [self.bm.verts.new((x * MM, y * MM, z0 * MM)) for x, y in pts]
        hi = [self.bm.verts.new((x * MM, y * MM, z1 * MM)) for x, y in pts]
        n = len(pts)
        self.bm.faces.new(hi)
        self.bm.faces.new(lo[::-1])
        for i in range(n):
            j = (i + 1) % n
            self.bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
        return self

    def ring_y(self, outer, inner, y0, y1):
        """Open sleeve along Y from matching CCW (x, z) outer / inner outlines (seen from +Y... either way: normals fixed)."""
        n = len(outer)
        def loop(pts, y):
            return [self.bm.verts.new((x * MM, y * MM, z * MM)) for x, z in pts]
        o0, o1, i0, i1 = loop(outer, y0), loop(outer, y1), loop(inner, y0), loop(inner, y1)
        for i in range(n):
            j = (i + 1) % n
            self.bm.faces.new((o0[i], o0[j], o1[j], o1[i]))
            self.bm.faces.new((i0[j], i0[i], i1[i], i1[j]))
            self.bm.faces.new((o1[i], o1[j], i1[j], i1[i]))
            self.bm.faces.new((o0[j], o0[i], i0[i], i0[j]))
        return self

    def finish(self, bevel=0.0, smooth=True, segments=2):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces[:])
        me = bpy.data.meshes.new(PFX + self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        me.materials.append(self.material)
        ob = bpy.data.objects.new(PFX + self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        if smooth:
            for p in me.polygons:
                p.use_smooth = True
            me.set_sharp_from_angle(angle=math.radians(35))
        if bevel:
            md = ob.modifiers.new('Bevel', 'BEVEL')
            md.width, md.segments, md.limit_method, md.angle_limit = bevel * MM, segments, 'ANGLE', math.radians(40)
            md.harden_normals = True
        ob.parent = ROOT_OB
        return ob


def y_from_rear(d):
    return HL - d


# ------------------------------------------------------------------ label texture
def draw_label():
    """Lay the label out as text / planes in its own scene, render it flat (Workbench) to LABEL_PNG."""
    os.makedirs(TEX, exist_ok=True)
    sc = bpy.data.scenes.new(PFX + 'LabelBake')
    made = []
    fonts = {k: bpy.data.fonts.load(FONT_DIR + f) for k, f in
             (('b', 'Arial Bold.ttf'), ('r', 'Arial.ttf'), ('n', 'Arial Narrow Bold.ttf'))}
    cols = {k: bpy.data.materials.new(PFX + 'lbl_' + k) for k in ('white', 'ink', 'blue', 'red')}
    cols['white'].diffuse_color = (0.93, 0.93, 0.91, 1)
    cols['ink'].diffuse_color = (0.02, 0.02, 0.025, 1)
    cols['blue'].diffuse_color = (0.02, 0.09, 0.35, 1)
    cols['red'].diffuse_color = (0.55, 0.03, 0.03, 1)

    def rect(x0, y0, x1, y1, col, z=0.0):
        me = bpy.data.meshes.new(PFX + 'lblrect')
        me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)])
        me.materials.append(cols[col])
        ob = bpy.data.objects.new(PFX + 'lblrect', me)
        sc.collection.objects.link(ob)
        made.append(ob)

    def text(s, x, y, size, font='r', col='ink', align='LEFT', z=0.02):
        cu = bpy.data.curves.new(PFX + 'lbltxt', 'FONT')
        cu.body, cu.font, cu.size, cu.align_x = s, fonts[font], size, align
        cu.materials.append(cols[col])
        ob = bpy.data.objects.new(PFX + 'lbltxt', cu)
        ob.location = (x, y, z)
        sc.collection.objects.link(ob)
        made.append(ob)

    Wl, Hl = LBL_W, LBL_H                      # label mm, origin bottom-left
    rect(-2, -2, Wl + 2, Hl + 2, 'white', -0.01)
    rect(0, Hl - 11.5, Wl, Hl, 'blue')
    text(BRAND, 3, Hl - 8.6, 7.2, 'b', 'white')
    text('3.5-INCH SERIES', Wl - 3, Hl - 5.2, 2.1, 'b', 'white', 'RIGHT')
    text('AT / IDE HARD DISK DRIVE', Wl - 3, Hl - 8.8, 2.1, 'r', 'white', 'RIGHT')
    text(MODEL, 3, Hl - 18.6, 5.4, 'b')
    rect(3, Hl - 20.6, Wl - 3, Hl - 20.3, 'ink')
    text('ENHANCED IDE   ATA-2   PIO MODE 4', 3, Hl - 24.0, 2.35, 'b')
    text('5400 RPM      128 KB BUFFER', 3, Hl - 27.2, 2.1)
    text('+5 V  0.55 A     +12 V  0.34 A', 3, Hl - 30.2, 2.1)
    # jumper table
    jx, jy = 3.0, 6.3
    text('JUMPERS', jx, jy + 9.4, 1.9, 'b')
    for i, nm in enumerate(('MASTER', 'SLAVE', 'CABLE SEL')):
        x = jx + i * 10.5
        for k in range(3):
            for r in range(2):
                rect(x + k * 1.7, jy + 4.6 + r * 1.7, x + k * 1.7 + 1.0, jy + 5.6 + r * 1.7, 'ink')
        if i != 1:
            k = 0 if i == 0 else 2
            rect(x + k * 1.7 - 0.35, jy + 4.25, x + k * 1.7 + 1.35, jy + 7.65, 'blue', 0.01)
        text(nm, x, jy + 1.9, 1.5, 'n')
    # barcode + serial
    rnd = random.Random(1997)
    bx = 36.0
    while bx < Wl - 3.5:
        w = rnd.choice((0.3, 0.3, 0.6, 0.9))
        rect(bx, jy + 3.2, min(bx + w, Wl - 3), jy + 11.2, 'ink')
        bx += w + rnd.choice((0.3, 0.3, 0.6))
    text('S/N  MS7120438816', Wl - 3, jy + 0.9, 1.7, 'r', 'ink', 'RIGHT')
    rect(3, 4.9, Wl - 3, 5.1, 'ink')
    text('DATE 03/97    P/N 1280A-0410    FW A03.11', 3, 2.6, 1.55)
    text('MADE IN SINGAPORE', Wl - 3, 2.6, 1.55, 'b', 'ink', 'RIGHT')
    text('WARRANTY VOID IF SEAL IS BROKEN.  DO NOT COVER BREATHER HOLE.', 3, 0.7, 1.15, 'n')

    cam_d = bpy.data.cameras.new(PFX + 'lblcam')
    cam_d.type, cam_d.ortho_scale = 'ORTHO', Wl
    cam = bpy.data.objects.new(PFX + 'lblcam', cam_d)
    cam.location = (Wl / 2, Hl / 2, 10)
    sc.collection.objects.link(cam)
    made.append(cam)
    sc.camera = cam
    sc.render.engine = 'BLENDER_WORKBENCH'
    sc.display.shading.light, sc.display.shading.color_type = 'FLAT', 'MATERIAL'
    sc.display.render_aa = '16'
    sc.view_settings.view_transform = 'Standard'
    sc.render.resolution_x, sc.render.resolution_y = 1240, 1000
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format, sc.render.image_settings.color_mode = 'PNG', 'RGB'
    sc.render.filepath = LABEL_PNG
    bpy.ops.render.render(write_still=True, scene=sc.name)

    for ob in made:
        data = ob.data
        bpy.data.objects.remove(ob)
        for coll in (bpy.data.meshes, bpy.data.curves, bpy.data.cameras):
            if data and data.name in coll and coll[data.name] == data:
                coll.remove(data)
                break
    for m in cols.values():
        bpy.data.materials.remove(m)
    for f in fonts.values():
        bpy.data.fonts.remove(f)
    bpy.data.scenes.remove(sc)


# ------------------------------------------------------------------ build
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.cameras, bpy.data.lights, bpy.data.curves):
    for d in list(coll):
        coll.remove(d)

draw_label()
scene = bpy.context.scene
scene.unit_settings.system, scene.unit_settings.scale_length = 'METRIC', 1.0

ROOT_OB = bpy.data.objects.new(PFX + 'Root', None)
ROOT_OB.empty_display_size = 0.02
scene.collection.objects.link(ROOT_OB)

M_CAST = mat('CastAluminium', '#8f9194', 1.0, 0.58)
M_COVER = mat('CoverPlate', '#c4c6c8', 1.0, 0.32)
M_SCREW = mat('Screw', '#3a3b3d', 1.0, 0.45)
M_PCB = mat('PCB', '#1d5631', 0.0, 0.45)
M_CHIP = mat('ChipBlack', '#161616', 0.0, 0.6)
M_TIN = mat('Tin', '#b9bbbd', 1.0, 0.35)
M_BLACK = mat('BlackPlastic', '#101010', 0.0, 0.5)
M_NYLON = mat('Nylon', '#e6dfc9', 0.0, 0.55)
M_GOLD = mat('GoldPin', '#c9a24a', 1.0, 0.3)
M_SHUNT = mat('JumperShunt', '#1c3f9a', 0.0, 0.5)
M_MOTOR = mat('MotorCap', '#55585b', 1.0, 0.4)
M_FOIL = mat('FoilSeal', '#e2e3e4', 1.0, 0.18)
M_PAPER = mat('Paper', '#ecebe6', 0.0, 0.6)
M_FLEX = mat('Flex', '#b8651a', 0.0, 0.4)
M_TANT = mat('Tantalum', '#c08a1e', 0.0, 0.5)
M_PRINT = mat('ChipPrint', '#7d7d7d', 0.0, 0.6)
M_SILK = mat('Silkscreen', '#dfe3dc', 0.0, 0.6)

# ---- casting: full block, minus the PCB recess, connector pocket and mounting holes
cast = Part('Casting', M_CAST).box(-HW, HW, -HL, HL, 0, Z_CAST).finish(smooth=False)
cut = Part('cutter', M_CAST)
cut.box(-HW + RAIL, HW - RAIL, -HL - 5, HL + 5, -1, Z_FLOOR)
cut.box(-HW + RAIL, HW - RAIL, Y_POCKET, HL + 5, -1, Z_POCKET)
for s in (-1, 1):                               # shallow cast pockets along both side faces
    cut.box(s * (HW - 0.6), s * (HW + 2), -62.0, 50.0, 11.0, 20.5)
for d in SIDE_HOLES:
    for s in (-1, 1):
        cut.cyl(s * (HW - 2.0), y_from_rear(d), 6.35, 1.5, 8.0, 'X', 20)
for d in BOT_HOLES:
    for s in (-1, 1):
        cut.cyl(s * 95.25 / 2, y_from_rear(d), 1.0, 1.5, 8.0, 'Z', 20)
cutter = cut.finish(smooth=False)
md = cast.modifiers.new('Cut', 'BOOLEAN')
md.operation, md.solver, md.object = 'DIFFERENCE', 'EXACT', cutter
md.use_self = True
bpy.context.view_layer.objects.active = cast
cast.select_set(True)
bpy.ops.object.modifier_apply(modifier='Cut')
cme = cutter.data
bpy.data.objects.remove(cutter)
bpy.data.meshes.remove(cme)
for p in cast.data.polygons:
    p.use_smooth = True
cast.data.set_sharp_from_angle(angle=math.radians(35))
md = cast.modifiers.new('Bevel', 'BEVEL')
md.width, md.segments, md.limit_method, md.angle_limit = 0.45 * MM, 2, 'ANGLE', math.radians(40)
md.harden_normals = True

# spindle motor boss on the underside (ahead of the PCB)
boss = Part('SpindleBoss', M_CAST).cyl(SPINDLE[0], SPINDLE[1], Z_FLOOR - 0.9, 16.0, 1.8, 'Z', 48)
for i in range(10):                             # cast stiffening ribs around the boss
    a = 2 * math.pi * (i + 0.5) / 10
    boss.rbox(SPINDLE[0] + 24.5 * math.cos(a), SPINDLE[1] + 24.5 * math.sin(a), Z_FLOOR - 0.5, 18.0, 1.6, 1.0, a)
boss.finish(0.3)
mscr = Part('MotorScrews', M_SCREW)
for i in range(3):
    a = 2 * math.pi * i / 3 + 0.5
    mscr.cyl(SPINDLE[0] + 12.6 * math.cos(a), SPINDLE[1] + 12.6 * math.sin(a), Z_FLOOR - 2.0, 1.5, 0.5, 'Z', 12)
mscr.finish(0.1, segments=1)
Part('MotorFlex', M_FLEX).box(SPINDLE[0] - 4.0, SPINDLE[0] + 4.0, SPINDLE[1] + 8.0, 1.5, Z_PCB0 - 0.16, Z_PCB0 - 0.04) \
    .finish(smooth=False)
Part('MotorFlexSocket', M_NYLON).box(SPINDLE[0] - 5.5, SPINDLE[0] + 5.5, -0.8, 2.6, Z_PCB0 - 1.3, Z_PCB0).finish(smooth=False)
Part('SpindleCap', M_MOTOR).cyl(SPINDLE[0], SPINDLE[1], Z_FLOOR - 1.6, 9.0, 1.6, 'Z', 40) \
    .cyl(SPINDLE[0], SPINDLE[1], Z_FLOOR - 2.2, 3.0, 1.2, 'Z', 24).finish(0.25)

# ---- top cover: stamped plate + embossed plateau over the platters and actuator
hull_pts = []
for (cx, cy), r in ((SPINDLE, 45.0), (PIVOT, 24.0)):
    for i in range(96):
        a = 2 * math.pi * i / 96
        hull_pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
idx = convex_hull_2d([Vector(p) for p in hull_pts])
cover = Part('Cover', M_COVER)
cover.box(-HW + 1.0, HW - 1.0, -HL + 1.2, HL - 1.2, Z_CAST, Z_PLATE)
cover.prism([hull_pts[i] for i in idx], Z_PLATE - 0.3, Z_EMB)
cover.finish(0.5, segments=3)

screws = Part('Screws', M_SCREW)
COVER_SCREWS = [(-45.5, -67.5), (45.5, -67.5), (-45.5, 67.5), (45.5, 67.5), (-46.3, 14.0), (46.3, 14.0)]
for x, y in COVER_SCREWS:
    screws.cyl(x, y, Z_PLATE + 0.3, 2.3, 0.6, 'Z', 20)
screws.cyl(PIVOT[0], PIVOT[1], Z_EMB - 0.05, 2.6, 0.2, 'Z', 20)   # actuator pivot screw, flush
PCB_Y0, PCB_Y1 = -2.0, HL - 0.6
PCB_SCREWS = [(-40.0, 3.5), (40.0, 3.5), (-40.0, 54.0), (40.0, 54.0)]
for x, y in PCB_SCREWS:
    screws.cyl(x, y, Z_PCB0 - 0.4, 2.3, 0.8, 'Z', 20)
screws.finish(0.15)
# Torx recesses (dark dots)
rec = Part('ScrewRecess', M_BLACK)
for x, y in COVER_SCREWS:
    rec.cyl(x, y, Z_PLATE + 0.6, 0.95, 0.04, 'Z', 6)
rec.cyl(PIVOT[0], PIVOT[1], Z_EMB + 0.05, 1.1, 0.04, 'Z', 6)
for x, y in PCB_SCREWS:
    rec.cyl(x, y, Z_PCB0 - 0.8, 0.95, 0.04, 'Z', 6)
rec.cyl(40.0, -60.0, Z_PLATE + 0.04, 0.7, 0.06, 'Z', 12)           # breather hole
rec.finish(smooth=False)

# foil seals over the servo-writer ports, paper ring round the breather, barcode sticker on the front face
Part('FoilSeals', M_FOIL).cyl(-10.0, 20.0, Z_EMB + 0.02, 4.5, 0.05, 'Z', 28).cyl(6.0, 56.0, Z_EMB + 0.02, 4.5, 0.05, 'Z', 28) \
    .finish(smooth=False)
stick = Part('Stickers', M_PAPER).cyl(40.0, -60.0, Z_PLATE + 0.02, 3.0, 0.05, 'Z', 24)
stick.box(-32.0, 8.0, -HL - 0.03, -HL + 0.02, 7.5, 17.5)
stick.finish(smooth=False)
bars = Part('StickerBars', M_BLACK)
rnd = random.Random(42)
bx = -29.5
while bx < 5.0:
    bw = rnd.choice((0.35, 0.35, 0.7, 1.05))
    bars.box(bx, bx + bw, -HL - 0.05, -HL, 10.5, 16.0)
    bx += bw + rnd.choice((0.35, 0.35, 0.7))
bars.box(-29.5, -12.0, -HL - 0.05, -HL, 8.6, 9.3)                    # stand-in for the serial line
bars.finish(smooth=False)

# ---- label: one quad, 0-1 UV, text reads with the connector end toward the reader
img = bpy.data.images.load(LABEL_PNG)
img.name = PFX + 'label'
M_LABEL = mat('Label', '#ffffff', 0.0, 0.42)
nt = M_LABEL.node_tree
tex = nt.nodes.new('ShaderNodeTexImage')
tex.image = img
nt.links.new(tex.outputs['Color'], nt.nodes['Principled BSDF'].inputs['Base Color'])
zl = (Z_EMB + 0.04) * MM
cx, cy = LBL_C
corners = [(cx + LBL_W / 2, cy + LBL_H / 2), (cx - LBL_W / 2, cy + LBL_H / 2),
           (cx - LBL_W / 2, cy - LBL_H / 2), (cx + LBL_W / 2, cy - LBL_H / 2)]
lme = bpy.data.meshes.new(PFX + 'Label')
lme.from_pydata([(x * MM, y * MM, zl) for x, y in corners], [], [(0, 1, 2, 3)])
uv = lme.uv_layers.new(name='UVMap')
for li, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
    uv.data[li].uv = c
lme.materials.append(M_LABEL)
lob = bpy.data.objects.new(PFX + 'Label', lme)
scene.collection.objects.link(lob)
lob.parent = ROOT_OB

# ---- PCB (underside), components face down
Part('PCB', M_PCB).box(-45.3, 45.3, PCB_Y0, PCB_Y1, Z_PCB0, Z_PCB1).finish(smooth=False)
chips, leads = Part('Chips', M_CHIP), Part('ChipLeads', M_TIN)
CHIPS = [  # cx, cy, w (x), d (y), h, lead overhang
    (-14.0, 26.0, 20.0, 20.0, 1.5, 1.3),     # drive controller QFP
    (17.0, 34.0, 14.0, 14.0, 1.4, 1.2),      # read channel QFP
    (22.0, 12.0, 11.5, 14.0, 1.6, 0.9),      # flash PLCC
    (-26.0, 6.0, 7.5, 12.8, 1.5, 1.4),       # motor driver SOIC
    (2.0, 9.0, 7.5, 10.3, 1.5, 1.4),         # RAM SOJ
    (34.0, 46.0, 5.0, 9.0, 1.3, 1.1),
]
for x, y, w, d, h, ov in CHIPS:
    chips.box(x - w / 2, x + w / 2, y - d / 2, y + d / 2, Z_PCB0 - h, Z_PCB0)
    leads.box(x - w / 2 - ov, x + w / 2 + ov, y - d / 2 + 0.8, y + d / 2 - 0.8, Z_PCB0 - 0.25, Z_PCB0)
    if abs(w - d) < 3:                       # quad packs: leads on all four sides
        leads.box(x - w / 2 + 0.8, x + w / 2 - 0.8, y - d / 2 - ov, y + d / 2 + ov, Z_PCB0 - 0.25, Z_PCB0)
rnd = random.Random(7)
for _ in range(34):                          # passives
    x, y = rnd.uniform(-41, 41), rnd.uniform(PCB_Y0 + 3, 58)
    if any(abs(x - c[0]) < c[2] / 2 + 3 and abs(y - c[1]) < c[3] / 2 + 3 for c in CHIPS):
        continue
    if any(abs(x - sx) < 4 and abs(y - sy) < 4 for sx, sy in PCB_SCREWS):
        continue
    w, d = (2.0, 1.25) if rnd.random() < 0.5 else (1.25, 2.0)
    (chips if rnd.random() < 0.45 else leads).box(x - w / 2, x + w / 2, y - d / 2, y + d / 2, Z_PCB0 - 0.6, Z_PCB0)
leads.box(-6.0, 5.4, 46.0, 50.6, Z_PCB0 - 1.9, Z_PCB0)        # crystal can
for x, y, w, d in ((-36.0, 20.0, 3.5, 2.8), (-36.0, 26.0, 3.5, 2.8), (33.0, 22.0, 2.8, 3.5), (8.0, 54.0, 3.5, 2.8)):
    leads.box(x - w / 2 - 0.5, x + w / 2 + 0.5, y - 0.9, y + 0.9, Z_PCB0 - 0.3, Z_PCB0) if w > d else \
        leads.box(x - 0.9, x + 0.9, y - d / 2 - 0.5, y + d / 2 + 0.5, Z_PCB0 - 0.3, Z_PCB0)
chips.box(-38.5, -31.5, 34.0, 41.0, Z_PCB0 - 1.9, Z_PCB0)       # shielded inductor
chips.finish(0.12, segments=1)

tant = Part('Tantalums', M_TANT)
for x, y, w, d in ((-36.0, 20.0, 3.5, 2.8), (-36.0, 26.0, 3.5, 2.8), (33.0, 22.0, 2.8, 3.5), (8.0, 54.0, 3.5, 2.8)):
    tant.box(x - w / 2, x + w / 2, y - d / 2, y + d / 2, Z_PCB0 - 1.9, Z_PCB0)
tant.finish(0.12, segments=1)

prnt = Part('ChipPrint', M_PRINT)                # laser marks: two text lines + pin-1 dot per package
for x, y, w, d, h, ov in CHIPS:
    zt = Z_PCB0 - h
    for k, frac in ((0.16, 0.62), (-0.08, 0.45)):
        prnt.box(x - w * frac / 2, x + w * frac / 2, y + d * k - d * 0.045, y + d * k + d * 0.045, zt - 0.03, zt + 0.02)
    prnt.cyl(x + w / 2 - 1.2, y - d / 2 + 1.2, zt, 0.45, 0.06, 'Z', 10)
prnt.finish(smooth=False)
fx, fy, fw, fd, fh, _ = CHIPS[2]                  # firmware sticker on the flash
Part('FlashSticker', M_PAPER).box(fx - fw * 0.36, fx + fw * 0.36, fy - fd * 0.3, fy + fd * 0.38, Z_PCB0 - fh - 0.06, Z_PCB0 - fh + 0.02) \
    .finish(smooth=False)

silk = Part('Silkscreen', M_SILK)                # outlines round the big packages + a board ID bar
for x, y, w, d, h, ov in CHIPS[:3]:
    a, b, t = w / 2 + ov + 0.9, d / 2 + ov + 0.9, 0.25
    for sx in (-1, 1):
        silk.box(x + sx * a - t, x + sx * a + t, y - b, y + b, Z_PCB0 - 0.03, Z_PCB0)
        silk.box(x - a, x + a, y + sx * b - t, y + sx * b + t, Z_PCB0 - 0.03, Z_PCB0)
silk.box(-43.0, -25.0, 60.5, 62.3, Z_PCB0 - 0.03, Z_PCB0)
silk.box(-43.0, -33.0, 63.2, 64.2, Z_PCB0 - 0.03, Z_PCB0)
silk.finish(smooth=False)

pads = Part('TestPads', M_GOLD)
for i in range(12):
    pads.box(26.0 + (i % 6) * 2.2, 27.2 + (i % 6) * 2.2, 0.6 + (i // 6) * 2.2, 1.8 + (i // 6) * 2.2, Z_PCB0 - 0.04, Z_PCB0)
pads.finish(smooth=False)

for col in range(20):                            # through-hole solder joints under the rear connectors
    for row in range(2):
        if row == 1 and col == 9:
            continue
        x = (IDE_X[0] + IDE_X[1]) / 2 - 9.5 * 2.54 + col * 2.54
        y = HL - 5.2 - row * 2.54
        leads.box(x - 0.5, x + 0.5, y - 0.5, y + 0.5, Z_PCB0 - 0.5, Z_PCB0)
for i in range(4):
    x = (MOLEX_X[0] + MOLEX_X[1]) / 2 + (i - 1.5) * 5.08
    leads.cyl(x, HL - 8.5, Z_PCB0 - 0.4, 1.5, 0.8, 'Z', 10)
for col in range(3):
    for row in range(2):
        x = (JMP_X[0] + JMP_X[1]) / 2 + (col - 1) * 2.54
        leads.box(x - 0.5, x + 0.5, HL - 5.2 - row * 2.54 - 0.5, HL - 5.2 - row * 2.54 + 0.5, Z_PCB0 - 0.5, Z_PCB0)
leads.finish(smooth=False)

# ---- rear connectors, on the PCB top inside the casting pocket, facing +Y
Y_FACE = HL - 0.3                # mating faces just inside the envelope

# 40-pin ATA shrouded header
ix0, ix1 = IDE_X
icx = (ix0 + ix1) / 2
iz0, iz1 = Z_PCB1, Z_PCB1 + 8.9
iy0 = Y_FACE - 9.2
ide = Part('IDE_Shroud', M_BLACK)
wall = 1.15
ide.box(ix0, ix1, iy0, iy0 + 1.6, iz0, iz1)                         # back
ide.box(ix0, ix1, iy0, Y_FACE, iz0, iz0 + wall)                     # bottom
ide.box(ix0, ix0 + wall, iy0, Y_FACE, iz0, iz1)                     # ends
ide.box(ix1 - wall, ix1, iy0, Y_FACE, iz0, iz1)
ide.box(ix0, icx - 2.25, iy0, Y_FACE, iz1 - wall, iz1)              # top, split by the key slot
ide.box(icx + 2.25, ix1, iy0, Y_FACE, iz1 - wall, iz1)
ide.finish(smooth=False)

pins = Part('Pins', M_GOLD)
izc = (iz0 + iz1) / 2
for col in range(20):
    for row in range(2):                     # row 0 = top (odd pins, key side), row 1 = bottom (even pins)
        if row == 1 and col == 9:            # pin 20: keyed out
            continue
        x = icx - 9.5 * 2.54 + col * 2.54    # pin 1 at the power-connector end (-X)
        z = izc + (1.27 if row == 0 else -1.27)
        pins.box(x - 0.32, x + 0.32, iy0 + 1.6, Y_FACE - 1.2, z - 0.32, z + 0.32)

# jumper block: 2 x 3 header + one shunt (master)
jx0, jx1 = JMP_X
jcx = (jx0 + jx1) / 2
jy0 = Y_FACE - 8.2
Part('JumperBase', M_BLACK).box(jx0, jx1, jy0, jy0 + 2.5, Z_PCB1, Z_PCB1 + 5.6).finish(smooth=False)
jzc = Z_PCB1 + 2.8
for col in range(3):
    for row in range(2):
        x = jcx + (col - 1) * 2.54
        z = jzc + (1.27 if row == 0 else -1.27)
        pins.box(x - 0.32, x + 0.32, jy0 + 2.5, Y_FACE - 0.6, z - 0.32, z + 0.32)
Part('JumperShunt', M_SHUNT).box(jcx - 2.54 - 1.2, jcx - 2.54 + 1.2, jy0 + 2.6, jy0 + 7.4, jzc - 2.5, jzc + 2.5) \
    .finish(0.2, segments=1)

# 4-pin power header (5.08 pitch), D-shaped nylon shell
mx0, mx1 = MOLEX_X
mcx = (mx0 + mx1) / 2
mz0, mz1 = Z_PCB1, Z_PCB1 + 11.2
my0 = Y_FACE - 12.0
ch, t = 2.6, 1.3
outer = [(mx0, mz0), (mx1, mz0), (mx1, mz1 - ch), (mx1 - ch, mz1), (mx0 + ch, mz1), (mx0, mz1 - ch)]
k = t * math.tan(math.radians(22.5))
inner = [(mx0 + t, mz0 + t), (mx1 - t, mz0 + t), (mx1 - t, mz1 - ch - k), (mx1 - ch - k, mz1 - t),
         (mx0 + ch + k, mz1 - t), (mx0 + t, mz1 - ch - k)]
molex = Part('Power_Shell', M_NYLON)
molex.ring_y(outer, inner, my0, Y_FACE)
molex.box(mx0 + 0.2, mx1 - 0.2, my0, my0 + 2.0, mz0 + 0.2, mz1 - ch)                 # back wall
molex.box(mx0 + ch, mx1 - ch, my0, my0 + 2.0, mz1 - ch - 0.1, mz1 - 0.2)
molex.finish(smooth=False)
ppins = Part('Power_Pins', M_TIN)
for i in range(4):
    ppins.cyl(mcx + (i - 1.5) * 5.08, (my0 + 2.0 + Y_FACE - 1.5) / 2, (mz0 + mz1) / 2 - 0.3, 1.06,
              Y_FACE - 1.5 - my0 - 2.0, 'Y', 16)
ppins.finish()
pins.finish(smooth=False)

# ---- report + save
dg = bpy.context.evaluated_depsgraph_get()
lo, hi, tris = Vector((1e9,) * 3), Vector((-1e9,) * 3), 0
for o in scene.objects:
    if o.type != 'MESH':
        continue
    e = o.evaluated_get(dg)
    m = e.to_mesh()
    tris += sum(len(p.vertices) - 2 for p in m.polygons)
    for v in m.vertices:
        w = e.matrix_world @ v.co
        lo, hi = Vector(map(min, lo, w)), Vector(map(max, hi, w))
    e.to_mesh_clear()
print('HDD1 bbox mm', [round(x / MM, 2) for x in lo], [round(x / MM, 2) for x in hi],
      'size', [round((b - a) / MM, 2) for a, b in zip(lo, hi)], 'tris', tris)

bpy.context.preferences.filepaths.save_version = 0      # no .blend1
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
bpy.ops.file.make_paths_relative()
bpy.ops.wm.save_mainfile()
print('HDD1 saved', BLEND)
