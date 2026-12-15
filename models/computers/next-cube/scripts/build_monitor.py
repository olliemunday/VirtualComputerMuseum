"""NeXT MegaPixel Display (17" monochrome, 1988) - additive build.

Run inside Blender AFTER build.py:  exec(open(__file__).read())
Only creates/replaces the 'NeXT_Monitor' collection; the Cube is untouched.
Note: build.py's reset() clears every NeXT_ object, so re-run this after build.py.

Shape and proportions estimated from reference/front-view.jpg (3/4 front) and
reference/top-view.jpg (from above/behind): a flat-faced bezel box, a finned
band like the Cube's, a narrower rear electronics box with a vented top, on a
tilt/swivel stand.  Monitor local coords (mm): x from the left edge seen from
the front, d = depth back from the bezel face, z = up from the desk.
"""
import bpy, bmesh, math
from mathutils import Matrix, Vector

ROOT = '/Volumes/Extreme Pro/Projects/Virtual iMac/models/computers/next-cube'

# reuse the helpers (MB, materials, ...) from build.py without running it
_src = open(ROOT + '/scripts/build.py').read().replace('\nRESULT = main()', '\n')
B = {'__file__': ROOT + '/scripts/build.py', '__name__': 'nextcube_build_lib'}
exec(compile(_src, B['__file__'], 'exec'), B)
MB0, PFX, plain_mat, srgb = B['MB'], B['PFX'], B['plain_mat'], B['srgb']

MW = 400.0                 # bezel width
HZ0, HH = 80.0, 336.0      # head underside above the desk, head height
HZ1 = HZ0 + HH
CX = MW / 2
FD = 96.0                  # depth of the bezel box
F0, F1 = FD - 2.0, 214.0   # finned band
RB0, RB1 = 212.0, 345.0    # rear electronics box
# placement in the Cube's build frame: to the right of the Cube, set back a little
OX, OD = 420.0, 70.0


def P(x, d, z):
    return Vector((OX + x, OD + d, z))


class MB(MB0):
    """MB with monitor-local coords and a few extra primitives."""

    def v(self, x, d, z):
        return self.bm.verts.new(P(x, d, z))

    def box(self, x0, x1, d0, d1, z0, z1, bev=0.0, seg=2):
        p0, p1 = P(x0, d0, z0), P(x1, d1, z1)
        return MB0.box(self, p0.x, p1.x, p0.y, p1.y, p0.z, p1.z, bev, seg)

    def cyl(self, x, z, d0, d1, r, n=32, r2=None):
        return MB0.cyl(self, OX + x, z, OD + d0, OD + d1, r, n, r2)

    def cyl_x(self, x0, x1, d, z, r, n=48):
        """Cylinder with its axis along x."""
        before = set(self.bm.faces)
        p = P((x0 + x1) / 2, d, z)
        mat = Matrix.Translation(p) @ Matrix.Rotation(math.pi / 2, 4, 'Y')
        bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=n, radius1=r,
                              radius2=r, depth=x1 - x0, matrix=mat)
        self._tag(before)
        return self

    def wedge(self, x0, x1, db0, db1, dt0, dt1, z0, z1, bev=0.0, seg=2):
        """Box whose bottom spans d db0..db1 and top spans dt0..dt1 (sloped front/back)."""
        before = set(self.bm.faces)
        bm = self.bm
        vs = {}
        for i, x in enumerate((x0, x1)):
            for j in range(2):
                for k, z in enumerate((z0, z1)):
                    d = (db0, db1)[j] if k == 0 else (dt0, dt1)[j]
                    vs[i, j, k] = bm.verts.new(P(x, d, z))
        quads = [((0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)), ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)),
                 ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)), ((0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)),
                 ((0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)), ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1))]
        fs = [bm.faces.new([vs[q] for q in quad]) for quad in quads]
        bmesh.ops.recalc_face_normals(bm, faces=fs)
        if bev:
            edges = list({e for f in fs for e in f.edges})
            bmesh.ops.bevel(bm, geom=edges, offset=bev, offset_type='OFFSET', segments=seg,
                            profile=0.5, affect='EDGES')
        self._tag(before)
        return self

    def loft(self, rings, mats, cap0=None, cap1=None, n=6):
        """rings: (x0, x1, z0, z1, d, r) rounded rectangles in x/z stacked along d.
        mats[i] = material of the band between ring i and i+1; cap0/cap1 close the ends."""
        bm = self.bm
        loops = []
        for (x0, x1, z0, z1, d, r) in rings:
            r = max(0.3, min(r, (x1 - x0) / 2 - 0.01, (z1 - z0) / 2 - 0.01))
            pts = []
            for cx_, cz_, a0 in ((x1 - r, z1 - r, 0), (x0 + r, z1 - r, 90),
                                 (x0 + r, z0 + r, 180), (x1 - r, z0 + r, 270)):
                for s in range(n + 1):
                    a = math.radians(a0 + 90 * s / n)
                    pts.append(self.v(cx_ + r * math.cos(a), d, cz_ + r * math.sin(a)))
            loops.append(pts)
        new = []
        for i in range(len(loops) - 1):
            a, b = loops[i], loops[i + 1]
            self.mat(mats[i])
            L = len(a)
            for k in range(L):
                f = bm.faces.new((a[k], a[(k + 1) % L], b[(k + 1) % L], b[k]))
                f.material_index = self.cur
                new.append(f)
        for cap, lp in ((cap0, loops[0]), (cap1, loops[-1])):
            if cap is not None:
                self.mat(cap)
                f = bm.faces.new(lp)
                f.material_index = self.cur
                new.append(f)
        bmesh.ops.recalc_face_normals(bm, faces=new)
        return self

    def recess_top(self, zt, x0, x1, d0, d1, depth, floor_mat=None):
        """Sink a rectangle on an upward face at height zt."""
        bm = self.bm
        p0, p1 = P(x0, d0, zt), P(x1, d1, zt)
        for co, no in (((p0.x, 0, 0), (1, 0, 0)), ((p1.x, 0, 0), (1, 0, 0)),
                       ((0, p0.y, 0), (0, 1, 0)), ((0, p1.y, 0), (0, 1, 0))):
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-4,
                                   plane_co=co, plane_no=no)
        bm.normal_update()
        e = 1e-3
        inside = lambda c: p0.x - e < c.x < p1.x + e and p0.y - e < c.y < p1.y + e
        faces = [f for f in bm.faces if f.normal.z > 0.99 and abs(f.calc_center_median().z - zt) < e
                 and inside(f.calc_center_median())]
        r = bmesh.ops.extrude_face_region(bm, geom=faces)
        nv = [g for g in r['geom'] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, verts=nv, vec=(0, 0, -depth))
        left = [f for f in faces if f.is_valid]
        if left:
            bmesh.ops.delete(bm, geom=left, context='FACES_ONLY')
        bm.normal_update()
        if floor_mat is not None:
            self.mat(floor_mat)
            for f in bm.faces:
                c = f.calc_center_median()
                if abs(c.z - (zt - depth)) < e and inside(c):
                    f.material_index = self.cur
        return self


def rounded(x0, x1, z0, z1, r, d0, d1, er, steps=3):
    """Rings for a rounded-rect prism from d0 to d1 with edge radius er at both ends."""
    out = []
    for d_edge, sgn in ((d0, 1), (d1, -1)):
        seq = range(steps + 1) if sgn > 0 else range(steps, -1, -1)
        for s in seq:
            t = math.radians(90 * s / steps)
            i = er * (1 - math.sin(t))
            out.append((x0 + i, x1 - i, z0 + i, z1 - i, d_edge + sgn * er * (1 - math.cos(t)), r - i))
    return out


# --------------------------------------------------------------------------
# CRT glass / display (curved, rounded-rectangle outline, regular quad grid)
# --------------------------------------------------------------------------
GRID = 4.0


def screen_pts(A, Bh, r, GA, GB, DE, BULGE, off):
    NU, NV = max(8, round(2 * A / GRID)), max(8, round(2 * Bh / GRID))
    pts = []
    for j in range(NV + 1):
        row = []
        for i in range(NU + 1):
            u, w = -1 + 2 * i / NU, -1 + 2 * j / NV
            dx, dz = u * A, w * Bh
            ex, ez = abs(dx) - (A - r), abs(dz) - (Bh - r)
            if ex > 0 and ez > 0:                       # squeeze corner squares onto the arc
                a_, b_ = ex / r, ez / r
                dx = math.copysign(A - r + a_ * math.sqrt(max(0, 1 - b_ * b_ / 2)) * r, dx)
                dz = math.copysign(Bh - r + b_ * math.sqrt(max(0, 1 - a_ * a_ / 2)) * r, dz)
            qx, qz = max(-1, min(1, dx / GA)), max(-1, min(1, dz / GB))
            row.append((dx, DE - BULGE * (1 - qx * qx) * (1 - qz * qz) + off, dz))
        pts.append(row)
    return pts, NU, NV


def grid_faces(mb, pts, NU, NV, cx_, cz_, flip=False):
    vs = [[mb.v(cx_ + p[0], p[1], cz_ + p[2]) for p in row] for row in pts]
    fs = []
    for j in range(NV):
        for i in range(NU):
            q = [vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]]
            fs.append(mb.bm.faces.new(q[::-1] if flip else q))
    return vs, fs


# --------------------------------------------------------------------------
# rear label (MegaPixel Display, N4000A) - laid out from the rear photo
# --------------------------------------------------------------------------
def make_label():
    Decal, LABEL_RGB, INK = B['Decal'], B['LABEL_RGB'], B['INK_RGB']
    W, H = 168.5, 146.0
    d = Decal('megapixel_rear_label', W, H, 12, bg=LABEL_RGB)
    Y = lambda v: H - v
    d.logo(W / 2 - 8.5, Y(28.0), 17.0, face_rgb=(200, 200, 198), letter_rgb=LABEL_RGB)
    d.text('MegaPixel Display', W / 2, Y(34.5), 6.6, bold=True)
    d.text('2-channel digital audio', W / 2, Y(41.0), 3.3, bold=True)
    d.text('Model No: N4000A', W / 2, Y(47.0), 2.6, bold=True)
    d.text('Part No: 1403', W / 2, Y(50.4), 2.6, bold=True)
    d.rect(W / 2 - 34, W / 2 + 34, Y(61.5), Y(52.8), (14, 14, 15))
    d.text('SRB Manufactured : March 1992', W / 2 - 31, Y(55.3), 2.5, align='LEFT')
    d.text('Serial Number  :  AAA 1025224', W / 2 - 31, Y(59.2), 2.5, align='LEFT')
    fine = ['© 1991  NeXT Computer, Inc., Redwood City, California. Patented. U.S. Patent Nos. 4,846,461; D312,929 and D312,630.',
            'NeXT is a trademark of NeXT Computer, Inc.  This equipment has been tested and complies with the limits',
            'for a Class A computing device pursuant to Part 15 of FCC Rules. Operation in a residential area may cause',
            'unacceptable interference to radio and TV reception requiring the operator to take whatever steps are',
            'necessary to correct the interference.  This product complies with DHHS Rules 21 CFR Chapter 1, Subchapter J.',
            'Assembled in San Diego, CA, U.S.A.']
    for i, t in enumerate(fine):
        d.text(t, W / 2, Y(66.0 + i * 2.2), 1.4)
    d.text('VCCI-1', 88.0, Y(84.5), 2.0, bold=True)
    for cx, t in ((38.0, 'UL'), (66.0, 'UL')):
        d.disc(cx, Y(90.0), 3.4, INK)
        d.disc(cx, Y(90.0), 2.9, LABEL_RGB)
        d.text(t, cx, Y(90.0), 2.6, bold=True)
    d.text('TÜV', 52.0, Y(90.0), 2.6, bold=True)
    warn = ['Warning: To prevent electrical shock, do not remove',
            'cover. No user-serviceable parts inside. Refer servicing',
            'to qualified personnel.',
            'Attention: Pour éviter les chocs électriques, ne pas',
            'enlever le couvercle. Confier l\'entretien à un',
            'personnel qualifié.',
            'Warnung: Vorsicht Spannung. Gerät nicht öffnen.']
    d.text('!', 103.0, Y(87.5), 3.0, bold=True)
    for i, t in enumerate(warn):
        d.text(t, 108.0, Y(86.0 + i * 2.0), 1.35, align='LEFT')
    # port icons above the connector row (x = label coords, from the rear photo)
    iv = 133.0
    d.text('Ω', 11.0, Y(iv), 5.0, bold=True)                         # headphones
    d.text('L', 29.0, Y(iv), 2.8, bold=True)
    d.text('LINE', 37.5, Y(iv - 1.2), 1.8, bold=True)
    d.text('OUT', 37.5, Y(iv + 1.2), 1.8, bold=True)
    d.text('R', 46.0, Y(iv), 2.8, bold=True)
    d.rect(80.5, 89.5, Y(iv + 5.0), Y(iv - 5.0), INK)                # monitor
    d.rect(81.5, 88.5, Y(iv + 2.5), Y(iv - 4.0), LABEL_RGB)
    d.rect(81.5, 88.5, Y(iv + 4.0), Y(iv + 3.2), LABEL_RGB)
    d.rect(111.0, 127.0, Y(iv + 2.6), Y(iv - 2.6), INK)              # keyboard
    for kx in range(7):
        for ky in range(2):
            d.rect(112.2 + kx * 2.1, 113.6 + kx * 2.1, Y(iv - 1.6 + ky * 2.0 + 0.6), Y(iv - 1.6 + ky * 2.0 - 0.6),
                   LABEL_RGB)
    d.rect(137.6, 140.4, Y(iv + 1.0), Y(iv - 3.5), INK)              # microphone
    d.rect(138.8, 139.2, Y(iv + 4.0), Y(iv + 1.0), INK)
    return d.render()


def build(M):
    body, dark, plastic = M['body'], M['dark'], M['plastic']

    # ===== bezel box: rounded rear, flat front face, sloped lip into the glass =====
    R_OUT = 14.0                                # corner radius of the head silhouette
    OX0, OX1, OZ0, OZ1 = 25.0, MW - 25.0, HZ0 + 38.0, HZ1 - 22.0     # front-face opening
    LIP = 9.0
    GX0, GX1, GZ0, GZ1 = OX0 + LIP, OX1 - LIP, OZ0 + LIP, OZ1 - LIP  # glass outline
    rings = [(0, MW, HZ0, HZ1, FD, R_OUT)]
    ER = 5.0
    for s in range(4):                          # rounded front edge
        t = math.radians(90 * s / 3)
        i = ER * (1 - math.cos(t))
        rings.append((i, MW - i, HZ0 + i, HZ1 - i, ER * (1 - math.sin(t)), R_OUT - i))
    rings += [(OX0 - 1.2, OX1 + 1.2, OZ0 - 1.2, OZ1 + 1.2, 0.0, 9.0),   # flat face
              (OX0, OX1, OZ0, OZ1, 1.0, 8.0),                          # small round-over
              (GX0, GX1, GZ0, GZ1, 11.0, 5.0),                         # lip down to the glass
              (GX0, GX1, GZ0, GZ1, 24.0, 5.0)]                         # dark tube behind the glass
    mats = [body] * 7 + [dark]
    bezel = MB('Monitor_Bezel_Shell').loft(rings, mats, cap0=body, cap1=dark).finish()

    # ===== finned band: core + 8 fins stepping down from the bezel box to the rear box =====
    # (reference/top-view.jpg: each fin is smaller than the one in front of it, so the band
    # slopes in on every side like a stepped pyramid)
    # rear box: 229 wide, nearly the head's height (rear photo + side photo)
    RX0, RX1, RZ0, RZ1 = CX - 114.5, CX + 114.5, HZ0 + 4, HZ1 - 32
    front_o = (2.0, MW - 2.0, HZ0 + 2.0, HZ1 - 2.0)
    rear_o = (RX0 - 10, RX1 + 10, max(RZ0 - 10, HZ0 + 2.0), RZ1 + 10)
    FIN_H = 10.0                                # how far the fins stand off the core

    def fin_outline(d, grow=0.0):
        t = min(1.0, max(0.0, (d - FD) / (RB0 - FD)))
        a = [front_o[k] + (rear_o[k] - front_o[k]) * t for k in range(4)]
        return a[0] - grow, a[1] + grow, a[2] - grow, a[3] + grow

    c0, c1 = fin_outline(FD, -FIN_H), fin_outline(RB0, -FIN_H)
    MB('Monitor_Fin_Core').mat(body).loft(
        [c0 + (F0, 10.0), c1 + (F1, 10.0)], [body], body, body).finish()
    NF, FT = 8, 6.0
    gap = (F1 - 4 - FD - NF * FT) / NF
    for i in range(NF):
        d0 = FD + gap + i * (FT + gap)
        x0, x1, z0, z1 = fin_outline(d0 + FT / 2)
        MB('Monitor_Fin_%02d' % (i + 1)).mat(body).loft(
            rounded(x0, x1, z0, z1, 13, d0, d0 + FT, 1.2, 2), [body] * 5, body, body).finish()

    # ===== rear electronics box: vented top, label plate, screws, connector row =====
    m = MB('Monitor_Rear_Box').loft(rounded(RX0, RX1, RZ0, RZ1, 14, RB0, RB1, 6.0, 3),
                                   [body] * 7, body, body)
    VX0, VX1, VD0, VD1 = RX0 + 16, RX1 - 16, RB0 + 18, RB1 - 22
    m.recess_top(RZ1, VX0, VX1, VD0, VD1, 9.0, dark)
    m.finish()

    g = MB('Monitor_Vent_Grille').mat(plastic)
    pitch, bw = 6.0, 3.0
    nrow = int((VD1 - VD0 - 4) // pitch)
    dstart = VD0 + (VD1 - VD0 - (nrow * pitch - (pitch - bw))) / 2
    for i in range(nrow):
        d = dstart + i * pitch
        g.box(VX0 + 0.2, VX1 - 0.2, d, d + bw, RZ1 - 7.0, RZ1 - 1.5, bev=0.4, seg=1)
    for xr in (VX0 + (VX1 - VX0) / 3, VX0 + 2 * (VX1 - VX0) / 3):
        g.box(xr - 2.5, xr + 2.5, VD0 + 0.2, VD1 - 0.2, RZ1 - 7.0, RZ1 - 1.0, bev=0.4, seg=1)
    g.finish()

    # rear face layout measured off the rear photo (229 x 312 px-scaled mm, u from the
    # left SEEN FROM THE REAR, v down from the top of the box), scaled to the box
    ku, kv = (RX1 - RX0) / 229.0, (RZ1 - RZ0) / 312.0
    X = lambda u: RX1 - u * ku
    Z = lambda v: RZ1 - v * kv
    RF = RB1                                     # rear face plane

    lu0, lu1, lv0, lv1 = 29.0, 197.5, 128.0, 274.0
    x0, x1, z0, z1 = X(lu1), X(lu0), Z(lv1), Z(lv0)
    p0, p1 = P(x0, RF, z0), P(x1, RF, z1)
    MB('Monitor_Rear_Label_Plate').mat(M['label']).box(x0, x1, RF - 0.5, RF + 0.6, z0, z1, bev=0.5, seg=2) \
        .finish(decal=(1, p0.x, p1.x, p0.z, p1.z))

    for i, (u, v) in enumerate(((19, 36), (210, 36), (19, 285), (210, 285))):
        s_ = MB('Monitor_Rear_Screw_%d' % (i + 1)).mat(M['screw']).cyl(X(u), Z(v), RF - 0.5, RF + 1.4, 3.2, r2=2.7)
        s_.mat(dark).cyl(X(u), Z(v), RF + 1.1, RF + 1.46, 1.4, n=6)
        s_.finish()

    pv = 285.0
    zc = Z(pv)

    def jack(name, u, ring_mat, r_ring=4.6, length=2.4):
        j = MB(name).mat(ring_mat).cyl(X(u), zc, RF - 0.5, RF + length, r_ring)
        j.mat(dark).cyl(X(u), zc, RF + length - 0.3, RF + length + 0.06, r_ring * 0.45)
        j.finish()

    jack('Monitor_Port_Headphone', 40.0, M['metal'])
    for nm, u in (('L', 58.0), ('R', 75.0)):
        j = MB('Monitor_Port_LineOut_' + nm).mat(M['gold']).cyl(X(u), zc, RF - 0.5, RF + 2.0, 5.4, n=6)
        j.cyl(X(u), zc, RF + 2.0, RF + 9.0, 4.0)
        j.mat(dark).cyl(X(u), zc, RF + 8.7, RF + 9.06, 1.7)
        j.finish()

    # monitor DB19 (D-sub with hex standoffs)
    dx = X(114.0)
    d_ = MB('Monitor_Port_Video_DB19').mat(M['metal'])
    d_.box(dx - 24, dx + 24, RF - 0.5, RF + 0.8, zc - 7.5, zc + 7.5, bev=0.5, seg=1)
    sh = d_.bm
    before = set(sh.verts)
    d_.box(dx - 17, dx + 17, RF + 0.8, RF + 6.5, zc - 5.2, zc + 5.2, bev=1.2, seg=2)
    for v in sh.verts:                            # taper the shell into a D
        if v not in before and v.co.z < zc - 0.1:
            v.co.x = dx + OX + (v.co.x - dx - OX) * 0.82
    d_.mat(M['insert']).box(dx - 14.5, dx + 14.5, RF + 1.5, RF + 6.56, zc - 3.6, zc + 3.6)
    d_.mat(M['metal'])
    for sx in (-20.5, 20.5):
        d_.cyl(dx + sx, zc, RF + 0.8, RF + 6.0, 2.6, n=6)
        d_.mat(dark).cyl(dx + sx, zc, RF + 5.8, RF + 6.06, 1.2, n=12).mat(M['metal'])
    d_.finish()

    k = MB('Monitor_Port_Keyboard_MiniDIN').mat(M['metal']).cyl(X(148.0), zc, RF - 0.5, RF + 2.0, 6.0)
    k.mat(M['insert']).cyl(X(148.0), zc, RF + 1.6, RF + 2.06, 4.9)
    k.finish()
    jack('Monitor_Port_Mic', 168.0, M['metal'])

    # ===== front details: logo badge and microphone grille on the chin =====
    LW, LH = 22.0, 22.0 * 36.6 / 30.0          # hangs just below the screen opening
    lx0, lz0 = CX - LW / 2, OZ0 - 6.0 - LH
    # embossed cube badge in a shallow pocket (shared with the Cube: build.py emboss_badge)
    B['emboss_badge']('Monitor_Front_Logo', bezel, OX + lx0, OD, lz0, LW, M['badge'], body)

    mx, mz = 112.0, lz0 + LH / 2
    m = MB('Monitor_Mic_Grille').mat(plastic).box(mx - 4.5, mx + 4.5, -0.5, 0.6, mz - 5.5, mz + 5.5,
                                                   bev=0.6, seg=2)
    m.mat(dark)
    for k in (-3.0, 0.0, 3.0):
        m.box(mx - 3.0, mx + 3.0, -0.62, -0.4, mz + k - 0.6, mz + k + 0.6)
    m.finish()

    # ===== CRT glass + display =====
    DE, BULGE, GT = 11.6, 6.0, 0.6
    gcx, gcz = (GX0 + GX1) / 2, (GZ0 + GZ1) / 2
    GA, GB = (GX1 - GX0) / 2 + 0.8, (GZ1 - GZ0) / 2 + 0.8        # glass tucks behind the lip
    glass = MB('Monitor_CRT_Glass').mat(M['glass'])
    fr, NU, NV = screen_pts(GA, GB, 5.8, GA, GB, DE, BULGE, 0.0)
    bk, _, _ = screen_pts(GA, GB, 5.8, GA, GB, DE, BULGE, GT)
    vf, _ = grid_faces(glass, fr, NU, NV, gcx, gcz)
    vb, _ = grid_faces(glass, bk, NU, NV, gcx, gcz, flip=True)
    ring = ([(0, i) for i in range(NU)] + [(j, NU) for j in range(NV)] +
            [(NV, i) for i in range(NU, 0, -1)] + [(j, 0) for j in range(NV, 0, -1)])
    for k in range(len(ring)):
        (j0, i0), (j1, i1) = ring[k], ring[(k + 1) % len(ring)]
        glass.bm.faces.new((vf[j0][i0], vf[j1][i1], vb[j1][i1], vb[j0][i0]))
    bmesh.ops.recalc_face_normals(glass.bm, faces=glass.bm.faces[:])
    glass.finish(sharp=60)

    # visible raster area (1120 x 832) inside a black border; UVs 0..1 across it
    DA = 157.0
    DB = DA * 832.0 / 1120.0
    disp = MB('Monitor_Display').mat(M['display'])
    pts, NU, NV = screen_pts(DA, DB, 3.0, GA, GB, DE, BULGE, GT + 1.0)
    grid_faces(disp, pts, NU, NV, gcx, gcz)
    p0, p1 = P(gcx - DA, 0, gcz - DB), P(gcx + DA, 0, gcz + DB)
    disp.finish(decal=(-1, p0.x, p1.x, p0.z, p1.z), sharp=60)

    # ===== stand: one C-shaped moulding seen from the side (reference: side photo) =====
    # Lower leg = base plate running forward almost to the bezel; it bends round at the
    # rear and the upper arm runs forward again, rising slightly, to a split tilt joint
    # under the finned band.  Profile in (d, z); extruded across x.
    FZ = 3.0                                    # rubber feet under the base
    SW0, SW1 = CX - 130, CX + 130               # stand width (rear photo)
    BC, BCZ = 245.0, FZ + 28.0                  # rear bend centre
    RO, RI = 28.0, 8.0                          # bend outer / inner radius
    TD, TZ, TR = 112.0, HZ0 - 13.0, 14.0        # tilt joint (arm tip) centre / radius

    BT = BCZ - RI                               # base top
    DCUT = 205.0                                # ribs only behind this depth (under the rear box)
    TA = math.radians(80)                       # where the arm top meets the tip arc

    def arc(prof, cd, cz, r, a0, a1, n=12):
        for k in range(n + 1):
            a = math.radians(a0 + (a1 - a0) * k / n)
            prof.append((cd + r * math.cos(a), cz + r * math.sin(a)))

    def lerp_z(pa, pb, d):
        t = (d - pa[0]) / (pb[0] - pa[0])
        return pa[1] + (pb[1] - pa[1]) * t

    def arm_lines(off):
        top = ((BC, BCZ + RO - off), (TD + (TR - off) * math.cos(TA), TZ + (TR - off) * math.sin(TA)))
        under = ((TD, TZ - TR + off), (BC, BCZ + RI + off))
        return top, under

    def rear_piece(off, cut):
        """Rear bend part of the C (behind d = cut), shrunk inward by off."""
        top, under = arm_lines(off)
        prof = [(cut, FZ + off)]
        arc(prof, BC, BCZ, RO - off, -90, 90)
        prof += [(cut, lerp_z(top[0], top[1], cut)), (cut, lerp_z(under[0], under[1], cut))]
        arc(prof, BC, BCZ, RI + off, 90, -90)
        prof.append((cut, BT - off))
        return prof

    def base_front(cut):
        rt = (BT - FZ) / 2
        prof = []
        arc(prof, 8.0 + rt, FZ + rt, rt, 90, 270)
        return prof + [(cut, FZ), (cut, BT)]

    def arm_front(cut):
        top, under = arm_lines(0.0)
        prof = [(cut, lerp_z(top[0], top[1], cut))]
        arc(prof, TD, TZ, TR, 80, 270, 10)
        return prof + [(cut, lerp_z(under[0], under[1], cut))]

    def extrude(name, prof, x0, x1, mat, bev):
        m = MB(name).mat(mat)
        bm = m.bm
        f = bm.faces.new([m.v(x0, d, z) for d, z in prof])
        r = bmesh.ops.extrude_face_region(bm, geom=[f])
        nv = [g for g in r['geom'] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, verts=nv, vec=(x1 - x0, 0, 0))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        caps = [fc for fc in bm.faces if abs(fc.normal.x) > 0.99]
        edges = list({e for fc in caps for e in fc.edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bev, offset_type='OFFSET', segments=2, profile=0.5,
                        affect='EDGES')
        m.finish(sharp=40)

    # front-facing parts are plain: base plate and upper arm (they run 3 mm under the ribs)
    extrude('Monitor_Stand_Base', base_front(DCUT + 3), SW0, SW1, body, 3.0)
    extrude('Monitor_Stand_Arm', arm_front(DCUT + 3), SW0, SW1, body, 3.0)
    # the rear bend is a row of ribs on a solid core 4 mm inside them (rear photo)
    extrude('Monitor_Stand_Core', rear_piece(4.0, DCUT - 1), SW0 + 3, SW1 - 3, body, 1.0)
    NR, RT = 16, 11.0
    rgap = (SW1 - SW0 - NR * RT) / (NR - 1)
    for i in range(NR):
        x0 = SW0 + i * (RT + rgap)
        extrude('Monitor_Stand_Rib_%02d' % (i + 1), rear_piece(0.0, DCUT), x0, x0 + RT, body, 1.6)

    # split tilt joint at the arm tip (the two rounded halves seen under the bezel)
    MB('Monitor_Tilt_Joint_L').mat(plastic).cyl_x(CX - 92, CX - 1.0, TD, TZ, TR + 1.5).finish()
    MB('Monitor_Tilt_Joint_R').mat(plastic).cyl_x(CX + 1.0, CX + 92, TD, TZ, TR + 1.5).finish()
    # knobs on the sides of the base plate's front end, on the axis of its rounded tip
    KZ = (FZ + BT) / 2
    KD = 8.0 + (BT - FZ) / 2
    for nm, a, b in (('L', SW0 - 34, SW0), ('R', SW1, SW1 + 34)):
        MB('Monitor_Stand_Knob_' + nm).mat(plastic).cyl_x(a, b, KD, KZ, 9.5).finish()
    for i, (x, d) in enumerate(((SW0 + 20, 30), (SW1 - 20, 30), (SW0 + 20, 250), (SW1 - 20, 250))):
        MB('Monitor_Foot_%d' % (i + 1)).mat(M['rubber']).box(x - 9, x + 9, d - 9, d + 9, 0, FZ + 0.5,
                                                              bev=1.2).finish()


def main():
    old = bpy.data.collections.get(PFX + 'Monitor')
    if old:
        for o in list(old.objects):
            me = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if me is not None and me.users == 0:
                bpy.data.meshes.remove(me)
        bpy.data.collections.remove(old)

    need = ('Body', 'Cavity', 'BlackPlastic', 'Rubber', 'Screw', 'Logo', 'Badge', 'ConnectorMetal',
            'ConnectorGold', 'ConnectorInsert')
    missing = [n for n in need if PFX + n not in bpy.data.materials]
    if missing:
        raise RuntimeError('run build.py first (missing materials: %s)' % missing)
    M = {k: bpy.data.materials[PFX + n] for k, n in
         (('body', 'Body'), ('dark', 'Cavity'), ('plastic', 'BlackPlastic'), ('rubber', 'Rubber'),
          ('screw', 'Screw'), ('logo', 'Logo'), ('metal', 'ConnectorMetal'), ('gold', 'ConnectorGold'),
          ('insert', 'ConnectorInsert'))}
    old_label = bpy.data.materials.get(PFX + 'MonitorRearLabel')
    if old_label:
        bpy.data.materials.remove(old_label)
    old_img = bpy.data.images.get(PFX + 'megapixel_rear_label')
    if old_img:
        bpy.data.images.remove(old_img)
    M['label'] = B['decal_mat']('MonitorRearLabel', make_label(), None, rough=0.46)
    M['badge'] = bpy.data.materials[PFX + 'Badge']

    for n in ('MonitorGlass', 'MonitorDisplay'):
        m = bpy.data.materials.get(PFX + n)
        if m:
            bpy.data.materials.remove(m)
    g = bpy.data.materials.new(PFX + 'MonitorGlass')
    g.use_nodes = True
    b = g.node_tree.nodes['Principled BSDF']
    # thin clear glass as a glossy alpha-blended shell (shows the display behind it in
    # EEVEE without raytraced refraction, and exports cleanly to glTF)
    b.inputs['Base Color'].default_value = (0.02, 0.025, 0.025, 1.0)
    b.inputs['Roughness'].default_value = 0.05
    b.inputs['IOR'].default_value = 1.52
    b.inputs['Alpha'].default_value = 0.18
    g.surface_render_method = 'BLENDED'
    g.use_transparency_overlap = False
    M['glass'] = g
    # CRT switched off: dark grey-green phosphor; UVs 0..1 for a live screen texture
    M['display'] = plain_mat('MonitorDisplay', (36, 41, 39), 0.35)

    coll = bpy.data.collections.new(PFX + 'Monitor')
    bpy.context.scene.collection.children.link(coll)
    root = bpy.data.objects.new(PFX + 'Monitor', None)
    root.empty_display_size = 0.05
    coll.objects.link(root)
    MB0.coll, MB0.root = coll, root
    build(M)
    meshes = [o for o in coll.objects if o.type == 'MESH']
    for o in meshes:
        o.data.calc_loop_triangles()
    return {'objects': len(meshes), 'tris': sum(len(o.data.loop_triangles) for o in meshes)}


RESULT = main()
