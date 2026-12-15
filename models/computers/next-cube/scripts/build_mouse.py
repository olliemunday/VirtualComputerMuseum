"""NeXT Mouse (two-button, 1988) - additive build.

Run inside Blender AFTER build.py:  exec(open(__file__).read())
Only creates/replaces the 'NeXT_Mouse' collection; everything else is untouched.
Note: build.py's reset() clears every NeXT_ object, so re-run this after build.py.

From the three reference photos (top, underside, 3/4 front): a rounded rectangular
box - a top shell whose front third is split into two buttons, sitting on a lower
base with a glossy black band between them - with the embossed cube badge on the
palm end.  Underneath: two glide strips, four screws, a label and the ball with its
twist-off retaining ring.  Mouse local coords (mm): x across from the left, d from
the palm end towards the buttons / cable, h up from the desk.
"""
import bpy, bmesh, math
from mathutils import Vector

ROOT = '/Volumes/Extreme Pro/Projects/Virtual iMac/models/computers/next-cube'

# reuse the keyboard builder (and through it build.py's helpers) without running it
_src = open(ROOT + '/scripts/build_keyboard.py').read().replace('\nRESULT = main()', '\n')
K = {'__file__': ROOT + '/scripts/build_keyboard.py', '__name__': 'nextkeyboard_build_lib'}
exec(compile(_src, K['__file__'], 'exec'), K)
B, KB, MB0, PFX, plain_mat = K['B'], K['KB'], K['MB0'], K['PFX'], K['plain_mat']

MW, ML = 60.0, 95.0          # plan size
R = 7.0                      # plan corner radius
BASE0, BASE1 = 0.5, 9.0      # lower base (glide strips take it off the desk)
BAND = 12.0                  # glossy band 9..12, top shell above it
HT, TE = 27.0, 5.0           # top height / top edge radius
DB = ML * 0.70               # button seam (buttons are the front 30 %)
SEAM = 0.25                  # half-width of the seams
# placement in the Cube's build frame: to the right of the keyboard, cable to the back
MOX = K['KOX'] + K['W'] + 45.0
MOD = K['KOD'] + K['D'] / 2 - ML / 2


class MS(KB):
    ORG = Vector((MOX, MOD, 0.0))
    TILT_ = 0.0


def rings_box(x0, x1, d0, d1, r, h0, h1, e0=0.0, e1=0.0, steps=3):
    """Rings for a rounded-rect prism h0..h1 with edge radius e0 at the bottom, e1 at the top."""
    out = []
    for s in range(steps + 1) if e0 else [steps]:
        t = math.radians(90 * s / steps)
        i = e0 * (1 - math.sin(t))
        out.append((x0 + i, x1 - i, d0 + i, d1 - i, h0 + e0 * (1 - math.cos(t)), r - i))
    for s in range(steps + 1) if e1 else [0]:
        t = math.radians(90 * s / steps)
        i = e1 * (1 - math.cos(t))
        out.append((x0 + i, x1 - i, d0 + i, d1 - i, h1 - e1 + e1 * math.sin(t), r - i))
    return out


def cut(m, co, no, gap_mat):
    """Keep the side of plane (co, no) that no points away from, and cap the cut."""
    bm = m.bm
    r = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-4,
                               plane_co=m.p(*co), plane_no=no, clear_outer=True)
    edges = [e for e in r['geom_cut'] if isinstance(e, bmesh.types.BMEdge)]
    m.mat(gap_mat)
    f = bmesh.ops.contextual_create(bm, geom=edges)
    for face in f['faces']:
        face.material_index = m.cur
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])


def bool_cut(ob, cutter):
    """Exact boolean difference, applied into ob's mesh; the cutter is deleted."""
    mod = ob.modifiers.new('cut', 'BOOLEAN')
    mod.operation, mod.solver, mod.object = 'DIFFERENCE', 'EXACT', cutter
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    old = ob.data
    ob.modifiers.remove(mod)
    ob.data = me
    nm = old.name
    bpy.data.meshes.remove(old)
    me.name = nm
    me.set_sharp_from_angle(angle=math.radians(35))
    cm = cutter.data
    bpy.data.objects.remove(cutter, do_unlink=True)
    bpy.data.meshes.remove(cm)


def shell(name, M):
    m = MS(name).mat(M['body'])
    m.loft_h(rings_box(0, MW, 0, ML, R, BAND, HT, 0.0, TE), cap_bottom=True)
    return m


def make_label():
    Decal, INK = B['Decal'], (24, 24, 26)
    W, H = 44.0, 17.0
    d = Decal('nextmouse_label', W, H, 24, bg=(132, 132, 134))
    d.rect(10.0, W - 1.5, H - 6.2, H - 1.2, (236, 236, 234))
    d.logo(1.4, H - 7.6, 6.6, face_rgb=(210, 210, 208), letter_rgb=(132, 132, 134))
    d.text('NeXT, Inc. Redwood City, CA', 10.0, H - 7.6, 1.3, rgb=INK, align='LEFT')
    d.text('Made in Japan', W - 1.6, H - 7.6, 1.3, rgb=INK, align='RIGHT')
    for i, s in enumerate(['Listed Accessory for use', 'with NeXT Monitor,', 'model N4000A', 'Part 193']):
        d.text(s, 10.0, H - 9.5 - i * 1.7, 1.25, rgb=INK, align='LEFT')
    for cx, s in ((31.5, 'UL'), (38.5, 'SA')):
        d.disc(cx, 4.6, 2.3, INK)
        d.disc(cx, 4.6, 1.9, (132, 132, 134))
        d.text(s, cx, 4.6, 1.6, rgb=INK, bold=True)
    d.text('LR93621', 38.5, 1.4, 1.0, rgb=INK)
    return d.render()


def build(M):
    # ---- top shell: palm part + two buttons, split by thin seams ----
    body = shell('Mouse_Shell', M)
    cut(body, (0, DB - SEAM, 0), (0, 1, 0), M['dark'])
    body = body.finish()
    for side, sx in (('L', -1), ('R', 1)):
        b = shell('Mouse_Button_' + side, M)
        cut(b, (0, DB + SEAM, 0), (0, -1, 0), M['dark'])
        cut(b, (MW / 2 + sx * SEAM, 0, 0), (-sx, 0, 0), M['dark'])
        b.finish()

    # ---- glossy band and the lower base ----
    MS('Mouse_Band').mat(M['plastic']).loft_h(
        rings_box(-0.7, MW + 0.7, -0.7, ML + 0.7, R + 0.7, BASE1, BAND, 1.0, 1.0, 2), cap_bottom=True)\
        .finish()
    base = MS('Mouse_Base').mat(M['body']).loft_h(
        rings_box(0, MW, 0, ML, R, BASE0, BASE1 + 0.5, 1.5, 0.0), cap_bottom=True).finish()
    # dark filler inside the shell, so the seams read as dark slits
    MS('Mouse_Inner').mat(M['dark']).loft_h(
        rings_box(2.0, MW - 2.0, 2.0, ML - 2.0, R - 2.0, BASE1 + 0.5, HT - 3.0), cap_bottom=True).finish()

    # ---- embossed badge on the palm end ----
    bw = 11.0
    bh = bw * 36.6 / 30.0
    K['top_badge']('Mouse_Logo', body, MW / 2 - bw / 2, ML * 0.25 - bh / 2, bw, M['badge'], M['body'],
                   pocket=0.5, grow=0.8, cls=MS, HC=HT)

    # ---- cable strain relief at the button end (cable itself left out) ----
    m = MS('Mouse_Cable_Boot').mat(M['plastic'])
    hc = BASE1 + 1.5
    m.cyl(MW / 2, hc, ML - 1.0, ML + 21.0, 3.9, 24, 2.6)
    for i in range(6):
        d0 = ML + 1.0 + i * 3.2
        r0 = 4.6 - i * 0.24
        m.cyl(MW / 2, hc, d0, d0 + 2.0, r0, 24, r0 - 0.15)
    m.finish(sharp=50)

    # ---- underside ----
    for nm, d0, d1 in (('Rear', 6.0, 12.0), ('Front', ML - 16.0, ML - 10.0)):
        MS('Mouse_Glide_' + nm).mat(M['glide']).box(12.0, MW - 12.0, d0, d1, 0.0, BASE0 + 0.2, bev=0.3).finish()
    for i, (x, d) in enumerate(((8.0, 7.0), (MW - 8.0, 7.0), (8.0, ML - 6.0), (MW - 8.0, ML - 6.0))):
        MS('Mouse_Screw_%d' % (i + 1)).mat(M['screw']).cyl_z(x, d, BASE0 - 0.25, BASE0 + 0.1, 2.0, 20).finish()
    lx0, ld0 = MW / 2 - 22.0, 56.0
    MS('Mouse_Label').mat(M['label']).box(lx0, lx0 + 44.0, ld0, ld0 + 17.0, BASE0 - 0.08, BASE0 + 0.1)\
        .finish(top_uv=(lx0, lx0 + 44.0, ld0, ld0 + 17.0), uv_sign=-1)

    # ball cage: twist-off retaining ring (with its two grip lugs) around the ball
    BD, BR = 32.0, 8.5
    # opening in the base for the ball (dark socket walls)
    c = MS('Mouse_Ball_Cutter').mat(M['dark']).cyl_z(MW / 2, BD, BASE0 - 1.0, BASE1 - 1.0, 9.6, 48)
    bool_cut(base, c.finish())
    m = MS('Mouse_Ball_Ring').mat(M['plastic'])
    bm = m.bm
    n = 48
    rings = []
    for rad, h in ((16.0, BASE0 + 0.1), (16.0, BASE0 - 0.2), (15.4, BASE0 - 0.4),
                   (10.2, BASE0 - 0.4), (9.6, BASE0 - 0.2), (9.6, BASE0 + 0.1)):
        rings.append([m.v(MW / 2 + rad * math.cos(a * math.tau / n), BD + rad * math.sin(a * math.tau / n), h)
                      for a in range(n)])
    fs = []
    for j in range(len(rings)):
        a_, b_ = rings[j], rings[(j + 1) % len(rings)]
        for i in range(n):
            fs.append(bm.faces.new((a_[i], a_[(i + 1) % n], b_[(i + 1) % n], b_[i])))
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    for a in (40, 220):
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        m.cyl_z(MW / 2 + 12.8 * ca, BD + 12.8 * sa, BASE0 - 0.45, BASE0 - 0.1, 1.4, 12)
    m.finish(sharp=40)
    m = MS('Mouse_Ball').mat(M['ball'])
    bmesh.ops.create_uvsphere(m.bm, u_segments=32, v_segments=16, radius=BR,
                              matrix=K['Matrix'].Translation(m.p(MW / 2, BD, BR)))
    m._tag(set())
    m.finish(sharp=80)


def main():
    old = bpy.data.collections.get(PFX + 'Mouse')
    if old:
        for o in list(old.objects):
            me = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if me is not None and me.users == 0:
                bpy.data.meshes.remove(me)
        bpy.data.collections.remove(old)

    need = ('Body', 'Cavity', 'BlackPlastic', 'Screw', 'Badge')
    missing = [n for n in need if PFX + n not in bpy.data.materials]
    if missing:
        raise RuntimeError('run build.py first (missing materials: %s)' % missing)
    M = {k: bpy.data.materials[PFX + n] for k, n in
         (('body', 'Body'), ('dark', 'Cavity'), ('plastic', 'BlackPlastic'), ('screw', 'Screw'),
          ('badge', 'Badge'))}
    for n in ('MouseGlide', 'MouseBall', 'MouseLabel'):
        m = bpy.data.materials.get(PFX + n)
        if m:
            bpy.data.materials.remove(m)
    img = bpy.data.images.get(PFX + 'nextmouse_label')
    if img:
        bpy.data.images.remove(img)
    M['glide'] = plain_mat('MouseGlide', (168, 178, 188), 0.65)
    M['ball'] = plain_mat('MouseBall', (226, 218, 204), 0.35)
    M['label'] = B['decal_mat']('MouseLabel', make_label(), None, rough=0.45)

    coll = bpy.data.collections.new(PFX + 'Mouse')
    bpy.context.scene.collection.children.link(coll)
    root = bpy.data.objects.new(PFX + 'Mouse', None)
    root.empty_display_size = 0.05
    coll.objects.link(root)
    MB0.coll, MB0.root = coll, root
    build(M)
    meshes = [o for o in coll.objects if o.type == 'MESH']
    for o in meshes:
        o.data.calc_loop_triangles()
    return {'objects': len(meshes), 'tris': sum(len(o.data.loop_triangles) for o in meshes)}


RESULT = main()
