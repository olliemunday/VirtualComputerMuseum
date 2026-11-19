"""Diamond SpeedStar PRO VLB (Cirrus Logic CL-GD5428, REV A4, 1993), 2 MB - procedural build for Blender 5.x.

Run:  /Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup --python <ROOT>/scripts/build.py
Saves <ROOT>/diamond-speedstar-pro-vlb.blend.  No bake, no export, no render.

Measured off reference/top.png and bottom.png (rectified, 12 px/mm; see reference/NOTES.md), about +-0.5 mm.
Scale is from the edge fingers: ISA 2.54 mm and VLB 1.27 mm pitch, cross-checked against the DIP pin pitch.
Photo frame: u = mm from the VLB (far) end toward the bracket, t = mm down from the top edge,
z = mm off the component face (negative = solder side).  Textures span u 0-248.3, t 0-87.2; past u 238.6 they
show the chrome bracket's reflection of the board, which no face uses.

Scene frame: metres.  Origin = on the bracket's inner face, level with the bottom of the edge fingers, at the PCB
mid-plane.  +y toward the bracket (the rear of the case), +z up out of the slot, +x = the component side.
That is the board's frame (asus-pvi-486sp3: +y = rear edge, +z up), so the card drops into a slot by translation alone.
ISA cards face the CPU (board +x, toward the SIMM edge); PCI cards face the other way. That is what lets ISA1 and PCI3
share one bracket position.  Seen from the component side with the fingers down, the bracket is on the right, as in the photo.
"""
import bpy, bmesh, math, os
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REF = os.path.join(ROOT, 'reference')
BLEND = os.path.join(ROOT, 'diamond-speedstar-pro-vlb.blend')
PFX = 'SSPRO_'
MM = 0.001

TEX_W, TEX_H = 248.3, 87.2          # texture span (mm)
L_PCB = 238.6                       # PCB end at the bracket
U_BR = 239.1                        # bracket inner face
T_BOT = 87.2                        # bottom of the edge fingers
T_REC = 79.4                        # board edge between / beside the finger tabs
TH = 1.6
BR_T = 0.8                          # bracket steel

# --- edge connector, photo-measured -------------------------------------------------------------
VLB_TAB = (0.0, 73.8)
VLB_KEY = (14.2, 15.9)              # key notch, up to T_REC, round top
ISA_TAB = (136.3, 217.5)


def isa_u(n):                        # A_n / B_n contact centre; A1 nearest the bracket (A1 itself is unplated)
    return 215.04 - 2.54 * (n - 1)


ISA_A = [2, 3, 4, 5, 6, 7, 8, 9] + list(range(17, 32))          # plated on the component side
ISA_B = [1, 2, 3, 4, 10, 12, 29, 30, 31]                         # plated on the solder side
VLB_F = [6.8, 9.4, 11.7, 13.0, 16.9, 18.1, 19.4, 20.7, 21.9, 23.2, 24.4, 27.1, 28.2, 29.3, 30.8, 31.9, 33.3,
         34.5, 35.9, 37.0, 38.4, 39.7, 41.0, 42.2, 43.5] + [round(48.7 + 1.27 * k, 2) for k in range(20)]
VLB_B = [26.1, 35.0, 36.2, 40.1, 42.4] + [round(48.9 + 1.257 * k, 2) for k in range(20)]

HOLES = [(3.3, 3.3, 1.5), (235.0, 3.3, 1.6), (236.7, 75.8, 1.6)]

# --- parts (u0, u1, t0, t1) ------------------------------------------------------------------------
GD5428 = (32.9, 61.3, 15.8, 44.2)                       # PQFP-160 body; leads to (31.3, 62.5, 13.8, 46.7)
DRAM_U = [101.65, 114.15, 126.95, 139.55]               # Oki M514256B-70 DIP-20 centres, 2 rows
DRAM_T = [(4.2, 28.75), (32.1, 56.7)]
F245 = [('U16', 45.9, 68.4), ('U18', 75.5, 68.4), ('U17', 105.0, 68.4), ('U19', 134.6, 68.4), ('U27', 223.3, 65.45)]
SOJ = [('U24', 155.4, 15.8), ('U25', 155.4, 43.55)]     # 256K x 16 SOJ-40 400 mil: the 2nd MB (pads empty in the photo)
BIOS = (170.2, 211.0, 57.5, 73.3)                       # socket; chip 170.8-210.4 x 59-72.2
TANT = [(10.0, 11.7), (8.3, 51.3), (4.6, 69.2), (40.0, 51.7), (54.2, 55.8), (61.3, 54.6), (92.5, 41.7)]
DSUB_T = 35.45                                          # P1 DE-15 centre line (t); 25.0 mm screw spacing
DSUB_Z = 6.3                                            # centre height above the component face (provisional)

H_DIP, H_PQFP, H_SOJ, H_SOCK = 4.0, 3.4, 3.6, 4.2


def V(u, t, z):
    return Vector(((TH / 2 + z) * MM, (u - U_BR) * MM, (T_BOT - t) * MM))


def lin(hexcol):
    def f(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    h = hexcol.lstrip('#')
    return tuple(f(int(h[i:i + 2], 16)) for i in (0, 2, 4))


MATS, PHOTO = {}, {}


def mat(name, color, metal=0.0, rough=0.5, image=None):
    m = bpy.data.materials.new(PFX + name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (*lin(color), 1)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    if image:
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = image
        t.location = (-320, 300)
        nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
        PHOTO[m.name] = image
    m.diffuse_color = (*lin(color), 1)
    MATS[name] = m
    return m


ROOT_OB = None
COLL = None


class B:
    def __init__(self, name):
        self.name = PFX + name
        self.bm = bmesh.new()
        self.mats = []

    def mi(self, name):
        m = MATS[name]
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def quad(self, pts, m):
        f = self.bm.faces.new([self.bm.verts.new(p) for p in pts])
        f.material_index = self.mi(m)
        return f

    def box(self, u0, u1, t0, t1, z0, z1, m, top=None):
        vs = [self.bm.verts.new(V(*p)) for p in [
            (u0, t0, z0), (u1, t0, z0), (u1, t1, z0), (u0, t1, z0),
            (u0, t0, z1), (u1, t0, z1), (u1, t1, z1), (u0, t1, z1)]]
        i = self.mi(m)
        for q in [(0, 1, 2, 3), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
            self.bm.faces.new([vs[k] for k in q]).material_index = i
        f = self.bm.faces.new([vs[k] for k in (4, 5, 6, 7)])
        f.material_index = self.mi(top) if top else i

    def cyl(self, u, t, r, z0, z1, m, n=16, sz=1.0):
        """Upright cylinder (along z); sz squashes it along t."""
        lo = [self.bm.verts.new(V(u + r * math.cos(a), t + sz * r * math.sin(a), z0))
              for a in (2 * math.pi * k / n for k in range(n))]
        hi = [self.bm.verts.new(V(u + r * math.cos(a), t + sz * r * math.sin(a), z1))
              for a in (2 * math.pi * k / n for k in range(n))]
        i = self.mi(m)
        for k in range(n):
            self.bm.faces.new([lo[k], lo[(k + 1) % n], hi[(k + 1) % n], hi[k]]).material_index = i
        self.bm.faces.new(lo).material_index = i
        self.bm.faces.new(hi).material_index = i

    def bead(self, u, t, r, h, m, n=12, rings=6):
        """Dipped tantalum: a squashed dome sitting on the board."""
        bm = self.bm
        i = self.mi(m)
        prev = None
        for j in range(rings + 1):
            ph = (math.pi / 2) * j / rings
            rr, zz = r * math.cos(ph), 0.6 + (h - 0.6) * math.sin(ph)
            ring = [bm.verts.new(V(u + rr * math.cos(2 * math.pi * k / n), t + 0.8 * rr * math.sin(2 * math.pi * k / n), zz))
                    for k in range(n)] if j < rings else [bm.verts.new(V(u, t, h))]
            if prev is None:
                bm.faces.new(list(reversed(ring))).material_index = i
            elif len(ring) == 1:
                for k in range(n):
                    bm.faces.new([prev[k], prev[(k + 1) % n], ring[0]]).material_index = i
            else:
                for k in range(n):
                    bm.faces.new([prev[k], prev[(k + 1) % n], ring[(k + 1) % n], ring[k]]).material_index = i
            prev = ring

    def finish(self):
        bm = self.bm
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        uv = bm.loops.layers.uv.new('UVMap')
        names = [m.name for m in self.mats]
        for f in bm.faces:
            if names and names[f.material_index] in PHOTO:
                for l in f.loops:
                    u = l.vert.co.y / MM + U_BR
                    t = T_BOT - l.vert.co.z / MM
                    l[uv].uv = (u / TEX_W, 1.0 - t / TEX_H)
        me = bpy.data.meshes.new(self.name)
        bm.to_mesh(me)
        bm.free()
        for m in self.mats:
            me.materials.append(m)
        ob = bpy.data.objects.new(self.name, me)
        COLL.objects.link(ob)
        ob.parent = ROOT_OB
        return ob


def circle2(cu, ct, r, n=20):
    return [(cu + r * math.cos(2 * math.pi * k / n), ct + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def outline():
    c = 0.6                                                     # finger-tab corner chamfer
    pts = [(0.0, 0.0), (L_PCB, 0.0), (L_PCB, T_REC)]
    a, b = ISA_TAB
    pts += [(b, T_REC), (b, T_BOT - c), (b - c, T_BOT), (a + c, T_BOT), (a, T_BOT - c), (a, T_REC)]
    a, b = VLB_TAB
    pts += [(b, T_REC), (b, T_BOT - c), (b - c, T_BOT)]
    k0, k1 = VLB_KEY                                            # key notch with a round top
    r = (k1 - k0) / 2
    pts += [(k1, T_BOT)]
    for j in range(7):
        ang = (math.pi) * j / 6
        pts.append(((k0 + k1) / 2 + r * math.cos(ang), T_REC + r - r * math.sin(ang)))
    pts += [(k0, T_BOT), (a + c, T_BOT), (a, T_BOT - c)]
    return pts


def setup():
    global ROOT_OB, COLL
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.length_unit = 'MILLIMETERS'
    COLL = bpy.data.collections.new(PFX + 'Card')
    sc.collection.children.link(COLL)
    ROOT_OB = bpy.data.objects.new(PFX + 'Root', None)
    ROOT_OB.empty_display_size = 0.02
    COLL.objects.link(ROOT_OB)
    top = bpy.data.images.load(os.path.join(REF, 'top.png'))
    bot = bpy.data.images.load(os.path.join(REF, 'bottom.png'))
    top.name, bot.name = PFX + 'top', PFX + 'bottom'
    mat('PCB_Top', '#1f6b3a', rough=0.35, image=top)
    mat('PCB_Bottom', '#1f6b3a', rough=0.35, image=bot)
    mat('PCB_Edge', '#9fae7c', rough=0.6)
    mat('PhotoTop', '#222326', rough=0.55, image=top)
    mat('ChipBlack', '#1b1c1f', rough=0.6)
    mat('Tin', '#c9c9c4', metal=1.0, rough=0.35)
    mat('Gold', '#d6a64a', metal=1.0, rough=0.3)
    mat('SocketBlack', '#232325', rough=0.7)
    mat('Tantalum', '#d9a441', rough=0.45)
    mat('CrystalCan', '#bfc2c4', metal=1.0, rough=0.3)
    mat('Plastic', '#151517', rough=0.5)
    mat('Zinc', '#b8bcbf', metal=1.0, rough=0.4)
    mat('Bracket', '#d9dcde', metal=1.0, rough=0.18)


def build_pcb():
    loops = [outline()] + [circle2(*h) for h in HOLES]
    co, faces, n = [], [], 0
    for lp in loops:
        co += [Vector(p) for p in lp]
        faces.append(list(range(n, n + len(lp))))
        n += len(lp)
    vo, _, fo, ov, _, _ = delaunay_2d_cdt(co, [], faces, 2, 1e-6)
    remap = {}
    for i, src in enumerate(ov):
        for s in src:
            remap[s] = i
    b = B('PCB')
    bm = b.bm
    vf = [bm.verts.new(V(p.x, p.y, 0)) for p in vo]
    vb = [bm.verts.new(V(p.x, p.y, -TH)) for p in vo]
    i_f, i_b, i_e, i_h = b.mi('PCB_Top'), b.mi('PCB_Bottom'), b.mi('PCB_Edge'), b.mi('Tin')
    for f in fo:
        bm.faces.new([vf[k] for k in f]).material_index = i_f
        bm.faces.new([vb[k] for k in reversed(f)]).material_index = i_b
    for li, lp in enumerate(faces):
        for k in range(len(lp)):
            a, c = remap[lp[k]], remap[lp[(k + 1) % len(lp)]]
            if a == c:
                continue
            bm.faces.new([vf[a], vf[c], vb[c], vb[a]]).material_index = i_e if li == 0 else i_h
    return b.finish()


def build_fingers():
    b = B('EdgeFingers')
    for n in ISA_A:
        b.box(isa_u(n) - 0.89, isa_u(n) + 0.89, 80.0, 86.2, 0.0, 0.03, 'Gold')
    for n in ISA_B:
        b.box(isa_u(n) - 0.89, isa_u(n) + 0.89, 80.0, 86.2, -TH - 0.03, -TH, 'Gold')
    for u in VLB_F:
        b.box(u - 0.4, u + 0.4, 81.1, 85.6, 0.0, 0.03, 'Gold')
    for u in VLB_B:
        b.box(u - 0.4, u + 0.4, 81.1, 85.6, -TH - 0.03, -TH, 'Gold')
    return b.finish()


def dip_long_u(b, uc, tc, pins, row, body_w, h):
    """DIP lying along u; leads on the t sides (rows +-row/2)."""
    n = pins // 2
    blen = (n - 1) * 2.54 + 2.6
    b.box(uc - blen / 2, uc + blen / 2, tc - body_w / 2, tc + body_w / 2, 0.5, h, 'ChipBlack', top='PhotoTop')
    for k in range(n):
        u = uc + (k - (n - 1) / 2) * 2.54
        for s in (-1, 1):
            t_in, t_out = tc + s * body_w / 2, tc + s * row / 2
            b.box(u - 0.25, u + 0.25, min(t_in, t_out), max(t_in, t_out) + 0.0, 0.0, 1.6, 'Tin')


def dip_long_t(b, uc, tc, pins, row, body_w, h):
    """DIP lying along t; leads on the u sides."""
    n = pins // 2
    blen = (n - 1) * 2.54 + 2.6
    b.box(uc - body_w / 2, uc + body_w / 2, tc - blen / 2, tc + blen / 2, 0.5, h, 'ChipBlack', top='PhotoTop')
    for k in range(n):
        t = tc + (k - (n - 1) / 2) * 2.54
        for s in (-1, 1):
            u_in, u_out = uc + s * body_w / 2, uc + s * row / 2
            b.box(min(u_in, u_out), max(u_in, u_out), t - 0.25, t + 0.25, 0.0, 1.6, 'Tin')


def build_ics():
    b = B('ICs')
    u0, u1, t0, t1 = GD5428                                     # CL-GD5428-80QC-A, PQFP-160, 40 leads a side
    b.box(u0, u1, t0, t1, 0.3, H_PQFP, 'ChipBlack', top='PhotoTop')
    for k in range(40):
        f = (k + 0.5) / 40
        u = u0 + 0.6 + f * (u1 - u0 - 1.2)
        t = t0 + 0.6 + f * (t1 - t0 - 1.2)
        b.box(u - 0.15, u + 0.15, t0 - 2.0, t0, 0.0, 1.0, 'Tin')
        b.box(u - 0.15, u + 0.15, t1, t1 + 2.5, 0.0, 1.0, 'Tin')
        b.box(u0 - 1.6, u0, t - 0.15, t + 0.15, 0.0, 1.0, 'Tin')
        b.box(u1, u1 + 1.2, t - 0.15, t + 0.15, 0.0, 1.0, 'Tin')
    for uc in DRAM_U:                                           # 8 x Oki M514256B-70 (256K x 4), 1 MB
        for ta, tb in DRAM_T:
            dip_long_t(b, uc, (ta + tb) / 2, 20, 7.62, 6.6, H_DIP)
    for _, uc, tc in F245:                                      # 4 x MC74F245N + SN74LS245N
        dip_long_u(b, uc, tc, 20, 7.62, 6.4, H_DIP)
    dip_long_t(b, 5.4, 34.2, 14, 7.62, 6.4, H_DIP)              # U22 MC74F32N
    for _, uc, tc in SOJ:                                       # 2nd MB: 2 x 256K x 16 SOJ-40
        b.box(uc - 4.75, uc + 4.75, tc - 13.0, tc + 13.0, 0.8, H_SOJ, 'ChipBlack')
        for k in range(20):
            t = tc + (k - 9.5) * 1.27
            for s in (-1, 1):
                b.box(min(uc + s * 4.75, uc + s * 5.6), max(uc + s * 4.75, uc + s * 5.6), t - 0.22, t + 0.22, 0.0, 2.2, 'Tin')
    u0, u1, t0, t1 = BIOS                                       # U20 socket + SpeedStar PRO V3.04 BIOS
    b.box(u0, u1, t0, t1, 0.0, H_SOCK, 'SocketBlack')
    b.box(170.8, 210.4, 59.0, 72.2, H_SOCK, H_SOCK + 3.6, 'ChipBlack', top='PhotoTop')
    for k in range(16):
        u = 171.5 + k * 2.54
        for t_a, t_b in ((57.9, 59.0), (72.2, 73.0)):
            b.box(u - 0.3, u + 0.3, t_a, t_b, H_SOCK - 0.2, H_SOCK + 1.6, 'Tin')
    return b.finish()


def build_misc():
    b = B('Discretes')
    b.box(6.0, 39.2, 1.5, 7.5, 0.0, 2.5, 'Plastic')             # J1 feature connector 2 x 13
    for k in range(13):
        for t in (3.23, 5.77):
            u = 7.36 + k * 2.54
            b.box(u - 0.32, u + 0.32, t - 0.32, t + 0.32, 2.5, 8.5, 'Gold')
    b.box(23.6, 28.3, 9.8, 19.6, 0.0, 3.8, 'CrystalCan')         # U26 14.318 MHz
    b.box(50.0, 75.4, 2.1, 4.6, 0.0, 5.0, 'Plastic')             # RP1 / RP2 / RP3 SIP networks
    b.box(50.0, 75.4, 5.0, 7.5, 0.0, 5.0, 'Plastic')
    b.box(83.5, 86.0, 9.2, 34.2, 0.0, 5.0, 'Plastic')
    for u, t in TANT:
        b.bead(u, t, 2.3, 5.0, 'Tantalum')
    b.cyl(68.3, 55.4, 2.3, 0.0, 4.6, 'Plastic', sz=0.75)         # Q1 TO-92
    for t0 in (26.7, 33.75, 41.7):                               # L1-L3 SMD ferrites
        b.box(212.9, 218.75, t0, t0 + 2.5, 0.0, 1.8, 'ChipBlack')
    b.box(194.0, 198.75, 75.0, 77.0, 0.0, 2.5, 'Plastic')        # IRQ2 header + cap
    b.box(194.0, 196.4, 74.9, 77.1, 2.5, 8.0, 'Plastic')
    return b.finish()


def build_dsub():
    b = B('VGA_DE15')
    tc, zc = DSUB_T, DSUB_Z
    b.box(223.3, U_BR - 1.0, 19.2, 51.7, 0.0, 12.6, 'Plastic', top='PhotoTop')   # right-angle body + board locks
    u_f0, u_f1 = U_BR - 1.0, U_BR - 0.05             # flange inside the bracket; the shell and hex posts go through it
    b.box(u_f0, u_f1, tc - 15.4, tc + 15.4, zc - 6.25, zc + 6.25, 'Zinc')
    bm = b.bm                                                                    # D shell, 6 mm deep
    i = b.mi('Zinc')
    for (w_long, w_short, h, d) in ((16.3, 13.3, 8.2, 0.0),):
        def ring(u, inset):
            q = [(tc - (w_long / 2 - inset), zc + h / 2 - inset), (tc + (w_long / 2 - inset), zc + h / 2 - inset),
                 (tc + (w_short / 2 - inset), zc - h / 2 + inset), (tc - (w_short / 2 - inset), zc - h / 2 + inset)]
            return [bm.verts.new(V(u, t, z)) for t, z in q]
        o0, o1 = ring(u_f1, 0.0), ring(u_f1 + 6.0, 0.0)
        i0, i1 = ring(u_f1, 0.5), ring(u_f1 + 6.0, 0.5)          # shell, 6 mm proud of the flange
        for k in range(4):
            j = (k + 1) % 4
            bm.faces.new([o0[k], o0[j], o1[j], o1[k]]).material_index = i
            bm.faces.new([i0[j], i0[k], i1[k], i1[j]]).material_index = i
            bm.faces.new([o1[k], o1[j], i1[j], i1[k]]).material_index = i
        inner_face = ring(u_f1 + 0.2, 0.5)
        bm.faces.new(inner_face).material_index = b.mi('Plastic')
    for s in (-1, 1):                                                            # 4-40 hex posts, outside the bracket
        lo = [bm.verts.new(V(U_BR + BR_T, tc + s * 12.5 + 2.4 * math.cos(math.pi / 3 * k), zc + 2.4 * math.sin(math.pi / 3 * k))) for k in range(6)]
        hi = [bm.verts.new(V(U_BR + BR_T + 4.8, tc + s * 12.5 + 2.4 * math.cos(math.pi / 3 * k), zc + 2.4 * math.sin(math.pi / 3 * k))) for k in range(6)]
        for k in range(6):
            bm.faces.new([lo[k], lo[(k + 1) % 6], hi[(k + 1) % 6], hi[k]]).material_index = i
        bm.faces.new(lo).material_index = i
        bm.faces.new(hi).material_index = i
    return b.finish()


# ISA bracket (IBM PC/AT style): 120 mm from foot to tongue tip, 18.4 mm wide, 0.8 mm steel, foot bent inward.
BR_W0, BR_W1 = DSUB_Z - 9.2, DSUB_Z + 9.2       # across the card (z): centred on the DE-15
BR_TOP = -12.4                                  # foot underside, 12.4 mm above the card's top edge
BR_TIP = 106.8


def build_bracket():
    b = B('Bracket')
    bm = b.bm
    i = b.mi('Bracket')
    w0, w1 = BR_W0, BR_W1
    # plate outline in (t, w); the tongue narrows toward the component-side edge and ends in a chamfer
    outer = [(BR_TOP, w0), (BR_TOP, w1), (93.0, w1), (96.0, w1 - 4.0), (BR_TIP - 3.0, w1 - 4.0),
             (BR_TIP, w1 - 7.0), (BR_TIP, w0 + 4.5), (96.0, w0 + 4.5), (93.0, w0)]
    tc, zc = DSUB_T, DSUB_Z
    dhole = [(tc - 8.6, zc + 4.4), (tc - 7.1, zc - 4.4), (tc + 7.1, zc - 4.4), (tc + 8.6, zc + 4.4)]
    loops = [outer, dhole, circle2(tc - 12.5, zc, 1.6, 12), circle2(tc + 12.5, zc, 1.6, 12), circle2(100.5, w0 + 9.5, 1.9, 12)]
    co, faces, n = [], [], 0
    for lp in loops:
        co += [Vector(p) for p in lp]
        faces.append(list(range(n, n + len(lp))))
        n += len(lp)
    vo, _, fo, ov, _, _ = delaunay_2d_cdt(co, [], faces, 2, 1e-6)
    remap = {}
    for k, src in enumerate(ov):
        for s in src:
            remap[s] = k
    va = [bm.verts.new(V(U_BR, p.x, p.y)) for p in vo]
    vb = [bm.verts.new(V(U_BR + BR_T, p.x, p.y)) for p in vo]
    for f in fo:
        bm.faces.new([va[k] for k in f]).material_index = i
        bm.faces.new([vb[k] for k in reversed(f)]).material_index = i
    for lp in faces:
        for k in range(len(lp)):
            a, c = remap[lp[k]], remap[lp[(k + 1) % len(lp)]]
            if a != c:
                bm.faces.new([va[a], va[c], vb[c], vb[a]]).material_index = i
    # foot: 11.4 mm inward over the card, with the screw slot open at its inner end
    fl = [(U_BR + BR_T, w0), (U_BR + BR_T, w1), (U_BR - 10.6, w1), (U_BR - 10.6, w0 + 6.8),
          (U_BR - 3.2, w0 + 6.8), (U_BR - 3.2, w0 + 2.6), (U_BR - 10.6, w0 + 2.6), (U_BR - 10.6, w0)]
    lo = [bm.verts.new(V(u, BR_TOP, w)) for u, w in fl]
    hi = [bm.verts.new(V(u, BR_TOP - BR_T, w)) for u, w in fl]
    for k in range(len(fl)):
        j = (k + 1) % len(fl)
        bm.faces.new([lo[k], lo[j], hi[j], hi[k]]).material_index = i
    bm.faces.new(lo).material_index = i
    bm.faces.new(hi).material_index = i
    return b.finish()


def main():
    setup()
    build_pcb()
    build_fingers()
    build_ics()
    build_misc()
    build_dsub()
    build_bracket()
    tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == 'MESH' for p in o.data.polygons)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND, relative_remap=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_mainfile()
    print(f'SSPRO build OK: {sum(1 for o in bpy.data.objects if o.type == "MESH")} mesh objects, {tris} triangles -> {BLEND}')


main()
