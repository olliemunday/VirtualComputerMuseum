"""Apple Power Macintosh G3 (Blue & White, "Yosemite", 1999) - procedural build.

Run inside Blender:  exec(open(__file__).read())   (or blender -b file.blend --python build.py)

Height and depth from Apple's spec sheet (432 mm high, 467 mm deep).  The width follows
the photos instead of the spec's 226 mm: front.png measures 531 x 1156 px for the front loop
(about 198 mm wide at 432 mm high), and the round fan in rear-angle.png agrees.
Front-panel layout measured off reference/front.png, side layout off side.png /
side-angle.png, rear layout off rear-angle.png / rear-io.png.

Build coords (mm): x = right as seen from the front, y = depth back from the
front plane (0 = front of the handles, D = rear), z = up from the desk.
World: metres, front faces -Y, centred on x/y, standing on z = 0.

Parts
  * Frame loops (front / rear): ice-white translucent handles.  Each is one loft
    around the front-view outline: thin quarter-round strips down the sides that
    deepen into the triangular corner "ears" and the ribbed top handle / foot.
  * Blue core: the translucent blue shell (front, saddle top with finger wells
    under the handles, rear, bottom) that sits inside the two loops.
  * Side panels: frosted ice shells with curled top / bottom edges, blurred grey
    "G3" print and a raised blue Apple; the right one is the door with its latch.
"""
import bpy, bmesh, math, os
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

ROOT = '/Volumes/Extreme Pro/Projects/Virtual iMac/models/computers/apple-powermac-g3'
TEX = ROOT + '/textures'
LOGO_SVG = ROOT + '/scripts/apple_logo.svg'
FONT_BLACK = '/System/Library/Fonts/Supplemental/Arial Black.ttf'
FONT = '/System/Library/Fonts/Supplemental/Arial.ttf'
FONT_B = '/System/Library/Fonts/Supplemental/Arial Bold.ttf'
PFX = 'PMG3_'
MM = 0.001

H = 432.0            # overall height
W2 = 97.0            # half width: silhouette fit to front.png (camera recovered from its keystone) gives
                     # 194 mm; Apple's spec sheet says 8.9 in (226 mm), visibly too wide in every photo
SX = W2 / 113.0      # front-view x below was first traced at the spec width: rescale to W2
D = 467.0            # overall depth

# front-view outline of the handle loops ------------------------------------
Z_TS = 339.3         # top seam: side strip -> top handle
Z_BS = 72.0          # bottom seam: side strip -> foot
# right half of the top arch (x, z), traced off front.png
# silhouette of the front loop in front.png, keystone-corrected (x measured at W2 = 97.5)
TOP_ARCH = [(x * W2 / 97.5, z) for (x, z) in (
    (95.0, 339.3), (93.1, 352.6), (91.4, 361.2), (89.5, 369.8), (87.3, 376.2), (85.0, 382.6), (82.0, 389.0),
    (77.5, 397.5), (71.3, 406.0), (62.6, 414.5), (56.5, 418.7), (48.6, 422.9), (37.8, 427.1), (17.7, 431.3),
    (0.0, 432.0))]
BOT_ARCH = [(x * W2 / 97.5, z) for (x, z) in (
    (94.0, 72.0), (92.1, 64.6), (90.7, 57.4), (89.2, 50.2), (87.2, 43.0), (84.6, 35.7), (79.8, 26.0),
    (75.7, 21.2), (67.2, 13.9), (59.8, 9.0), (47.1, 4.1), (36.0, 1.2), (20.0, 0.1), (0.0, 0.0))]
# the sides are straight between z ~110 and ~300 and draw in a few mm towards each arch
SIDE_TAPER = ((300.0, 339.3, 97.5 - 95.0), (110.0, 72.0, 97.5 - 94.0))

STRIP_T = 9.0        # side strip width seen from the front (front.png: ~8 mm frosted before the blue)
STRIP_D = 18.0       # side strip depth seen from the side
TOP_T, TOP_TB = 28.5, 16.0     # top handle: front height (inner edge at z 403.5), back height on the shoulders
TOP_R1 = 9.0                    # its front-top roundover: front.png shows a crisp top edge
# Top surface: seen from the side the whole top is one smooth banana curve - each handle's frosted
# top sweeps down from its end face and the blue carries the same curve on to the middle.  One
# height field drives both: the front-view arch, scaled down about the tray height by ban_r(depth).
# The top handle itself is a ring: a bar along the end face, an open slot behind it (the finger hole
# in the front runs up through it, so front.png and the top views see straight through) and a back
# rim low enough on the banana curve to stay under the line of sight through the hole.
TOP_D = 92.0                    # depth of the top handle (end face -> back edge of the rim)
RIM_T = 6.0                     # thickness of the frosted plastic at its back edge
BAN_A, BAN_B, BAN_Q = 11.0, 150.0, 0.875  # banana: full height up to BAN_A from the end face, down to the tray by BAN_B
# (TOP_D and BAN_* fitted to the top silhouette in the top-down photo through its fitted camera)
RISE = 11.0                     # the bar's underside climbs this much behind the end face (open hole)
SLOT_X, SLOT_R, SLOT_V0, SLOT_V1 = 52.0, 16.0, 31.0, 75.0   # slot: half width, corner radius, from / to (mm from the end face)
HOLE_X0, HOLE_X1 = 50.0, 68.0   # finger hole -> shoulder transition (front-view |x|)
# grooves moulded across the front of the handle / foot: distances in from the outer edge (mm, at full
# thickness), half-width, depth.  front.png: five grooves 3 mm apart just under the handle's top edge
TOP_GROOVES = ((4.5, 7.5, 10.5, 13.5, 16.5), 1.1, 0.55)
BOT_GROOVES = ((3.0, 5.6), 0.9, 0.4)
BOT_T, BOT_TB, BOT_D = 10.5, 10.0, 70.0      # foot (front.png: ~10 mm front face at the centre)

FACE_Y = 3.0         # blue front face sits this far behind the frame front
CORE_X = W2 - STRIP_T - 0.5   # half width of the blue core (just inside the loops' inner edge)
Z_LIP = 383.5        # blue front face top edge under the top handle (centre; rises 3 mm by x = 45)
Z_BLIP = 42.5        # blue front face bottom edge over the foot (centre; drops towards the sides)
Z_BOT = 40.0         # blue bottom surface

# side-panel layout: traced off side.png, which was shot from well below (it hides how far the
# handles stand up).  The top-down photo's camera, fitted to the four panel screws and the
# handle tops, puts every panel feature 4.4 % lower about the panel's bottom edge.
SIDE_S = 0.956


def sz(z):
    return 18.0 + SIDE_S * (z - 18.0)


PANEL_T = 3.5        # side panel shell thickness
ZP_TOP, R_TOP = sz(406.0), 20.0     # side panel cross-section: top edge (388.8), roundover radius
ZP_BOT, R_BOT = 18.0, 18.0
Z_MID = ZP_TOP - 1.5  # blue top between the handles: a shallow tray just under the panels' rims
# envelope the corner ears fill out to behind the front face (rounded box, front view):
# the front face keeps the photo's arch, the ears behind it stand flush with the side panels
ENV_T, ENV_RT = ZP_TOP + 1.5, R_TOP + 1.5     # top: hug the panels' rounded top edges
ENV_RB = 44.0                                  # bottom: largest radius that covers the panels' corners


def lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def srgb(r, g, b, a=1.0):
    return (lin(r), lin(g), lin(b), a)


def smoothstep(e0, e1, x):
    t = min(max((x - e0) / (e1 - e0), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def smin(a, b, k):
    h = max(k - abs(a - b), 0.0) / k
    return min(a, b) - h * h * k * 0.25


def smax(a, b, k):
    return -smin(-a, -b, k)


def W(x, y, z):
    """build mm -> world metres"""
    return (x * MM, (y - D / 2) * MM, z * MM)


# --------------------------------------------------------------------------
# scene reset (only PMG3_ datablocks)
# --------------------------------------------------------------------------
def reset():
    for o in list(bpy.data.objects):
        if o.name.startswith(PFX):
            bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections):
        if c.name.startswith(PFX):
            bpy.data.collections.remove(c)
    for blk in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.curves,
                bpy.data.lights, bpy.data.cameras, bpy.data.node_groups):
        for b in list(blk):
            if b.name.startswith(PFX) or (b.users == 0 and b.name in ('Material', 'Cube')):
                blk.remove(b)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.length_unit = 'MILLIMETERS'
    sc.unit_settings.scale_length = 1.0
    return sc


COLL = {}
ROOT_OB = [None]


def collection(name):
    if name not in COLL:
        c = bpy.data.collections.new(PFX + name)
        top = COLL.get('__top__')
        (top.children if top else bpy.context.scene.collection.children).link(c)
        COLL[name] = c
    return COLL[name]


def link(ob, coll='Body', parent=True):
    collection(coll).objects.link(ob)
    if parent and ROOT_OB[0] is not None:
        ob.parent = ROOT_OB[0]
    return ob


def mesh_object(name, bm, mats, coll='Body', smooth=True):
    me = bpy.data.meshes.new(PFX + name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    if smooth:
        me.shade_smooth()
    ob = bpy.data.objects.new(PFX + name, me)
    return link(ob, coll)


# --------------------------------------------------------------------------
# curves
# --------------------------------------------------------------------------
def catmull(pts, pre, post, n=40):
    """centripetal-ish Catmull-Rom through pts (list of 2-tuples) with phantom ends."""
    P = [np.array(pre)] + [np.array(p) for p in pts] + [np.array(post)]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 +
                              (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(np.array(pts[-1]))
    return np.array(out)


def resample(poly, n):
    """n points evenly spaced along polyline poly (first and last included)."""
    seg = np.linalg.norm(np.diff(poly, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    t = np.linspace(0, s[-1], n)
    return np.stack([np.interp(t, s, poly[:, 0]), np.interp(t, s, poly[:, 1])], axis=1)


def loop_outline():
    """Closed CCW outline (front view) of the handle loop.
    Returns arrays P (N,2) of (x, z), region code (0 side, 1 top, 2 bottom) and w (0..1
    height fraction into the arch)."""
    x0t, x0b = TOP_ARCH[0][0], BOT_ARCH[0][0]
    top = catmull(TOP_ARCH, (x0t + 0.6, 326.0), (-TOP_ARCH[-2][0], TOP_ARCH[-2][1]), 60)
    bot = catmull(BOT_ARCH, (x0b + 0.6, 80.0), (-BOT_ARCH[-2][0], BOT_ARCH[-2][1]), 60)
    top_r = resample(top, 96)                     # (W2, Z_TS) -> (0, H)
    bot_r = resample(bot, 72)[::-1]               # (0, 0) -> (W2, Z_BS)
    zs = np.linspace(Z_BS, Z_TS, 30)
    side = np.stack([np.array([W2 - side_taper(z) for z in zs]), zs], axis=1)
    mirror = lambda a: a * np.array([-1.0, 1.0])
    segs = [
        bot_r[:-1],                         # bottom centre -> right
        side[:-1],                          # up the right side
        top_r[:-1],                         # right shoulder -> top centre
        mirror(top_r[::-1])[:-1],           # top centre -> left shoulder
        side[::-1][:-1] * np.array([-1.0, 1.0]),   # down the left side
        mirror(bot_r[::-1])[:-1],           # left -> bottom centre
    ]
    regions = [2, 0, 1, 1, 0, 2]
    P, R = [], []
    for s, r in zip(segs, regions):
        P.append(s)
        R += [r] * len(s)
    P = np.concatenate(P)
    R = np.array(R)
    w = np.zeros(len(P))
    w[R == 1] = np.clip((P[R == 1, 1] - Z_TS) / (H - Z_TS), 0, 1)
    w[R == 2] = np.clip((Z_BS - P[R == 2, 1]) / Z_BS, 0, 1)
    return P, R, w


def side_taper(z):
    t = 0.0
    for (z0, z1, d) in SIDE_TAPER:
        t += d * smoothstep(z0, z1, z)
    return t


def panel_sdf(x, z):
    """signed distance to the side-panel cross-section (rounded rectangle, front view)"""
    ax = abs(x)
    if z > ZP_TOP - R_TOP and ax > W2 - R_TOP:
        return math.hypot(ax - (W2 - R_TOP), z - (ZP_TOP - R_TOP)) - R_TOP
    if z < ZP_BOT + R_BOT and ax > W2 - R_BOT:
        return math.hypot(ax - (W2 - R_BOT), z - (ZP_BOT + R_BOT)) - R_BOT
    return max(ax - W2, z - ZP_TOP, ZP_BOT - z)


def env_sdf(x, z):
    ax = abs(x)
    if z > ENV_T - ENV_RT and ax > W2 - ENV_RT:
        return math.hypot(ax - (W2 - ENV_RT), z - (ENV_T - ENV_RT)) - ENV_RT
    if z < ENV_RB and ax > W2 - ENV_RB:
        return math.hypot(ax - (W2 - ENV_RB), z - ENV_RB) - ENV_RB
    return max(ax - W2, z - ENV_T, -z)


def push_to_panel(p, n, sdf=None):
    """move outline point p outward (along -n) onto the envelope if it lies inside it"""
    sdf = sdf or env_sdf
    f = lambda t: sdf(p[0] - t * n[0], p[1] - t * n[1])
    if f(0.0) >= 0.0:
        return p.copy()
    lo, hi = 0.0, 40.0
    if f(hi) < 0:
        return p - hi * n
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        if f(mid) < 0:
            lo = mid
        else:
            hi = mid
    return p - hi * n


def loop_normals(P):
    t = np.roll(P, -1, axis=0) - np.roll(P, 1, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    return np.stack([-t[:, 1], t[:, 0]], axis=1)       # inward for a CCW loop


# --------------------------------------------------------------------------
# handle loop profile
# --------------------------------------------------------------------------
def frame_params(region, w, x):
    """Cross-section parameters of the loop at one outline sample."""
    drop, rise = 0.0, 0.0
    if region == 1:
        e = w ** 0.7
        T = STRIP_T + (TOP_T - STRIP_T) * e
        Dp = STRIP_D + (TOP_D - STRIP_D) * w ** 0.85
        Tb = STRIP_T + (TOP_TB - STRIP_T) * e    # (the top's fall towards the back is applied in build_frame)
        rise = RISE * (1.0 - smoothstep(HOLE_X0, HOLE_X1, abs(x))) * e
        R1 = 7.0 + (TOP_R1 - 7.0) * w ** 0.8
        R2 = min(1.5 + (10.0 - 1.5) * (1.0 - smoothstep(0.0, 0.3, w)), 0.45 * Tb)
        R3 = 1.0 + 2.0 * w
        R4 = min(1.0 + 2.0 * w, 0.45 * Tb)
        rib = 1.0 - smoothstep(74.0, 89.0, abs(x))
        ribs = (tuple(c * T / TOP_T for c in TOP_GROOVES[0]), TOP_GROOVES[1], TOP_GROOVES[2])
    elif region == 2:
        e = w ** 0.7
        T = STRIP_T + (BOT_T - STRIP_T) * e
        Tb = STRIP_T + (BOT_TB - STRIP_T) * e
        Dp = STRIP_D + (BOT_D - STRIP_D) * w ** 0.85
        R1 = 7.0 - 4.5 * w            # crisp front-bottom edge (front.png)
        R2 = 1.5 + 6.5 * w
        R3 = 1.0 + 0.5 * w
        R4 = 1.0 + 1.0 * w
        rib = 1.0 - smoothstep(62.0, 82.0, abs(x))
        ribs = (tuple(c * T / BOT_T for c in BOT_GROOVES[0]), BOT_GROOVES[1], BOT_GROOVES[2])
    else:
        T, Tb, Dp, R1, R2, R3, R4, rib, ribs = STRIP_T, STRIP_T, STRIP_D, 7.0, 1.5, 1.0, 1.0, 0.0, ((), 0.1, 0)
    return T, Tb, Dp, R1, R2, R3, R4, rib, ribs, drop, rise


def ban_r(yy):
    """banana profile: the fraction of its height above the tray the top keeps at depth yy from the end face"""
    return (1.0 - smoothstep(BAN_A, BAN_B, yy)) ** BAN_Q


_ARCH_X = np.array([p[0] for p in TOP_ARCH[::-1]])
_ARCH_Z = np.array([p[1] for p in TOP_ARCH[::-1]])


def top_z(x, yy):
    """height of the top surface (frosted handle top, then the blue) at (x, depth yy from the end face):
    the front-view arch, its crown rounded off behind the grip bar down to the arms' height (so the
    side view runs smoothly from the bar onto the arms beside the slot), scaled down about the tray
    height along the banana curve"""
    za = float(np.interp(abs(x), _ARCH_X, _ARCH_Z))
    z_arm = float(np.interp(SLOT_X, _ARCH_X, _ARCH_Z))
    crown = H + 6.0 - (H + 6.0 - z_arm) * smoothstep(SLOT_V0 - 22.0, SLOT_V0, yy)
    za = max(smin(za, crown, 4.0), Z_MID)
    z = Z_MID + (za - Z_MID) * ban_r(yy)
    # out over the panels' rounded rims the shoulders come down to the rims' height by the back of the
    # corner ears, so frosted plastic and blue both meet the panels flush there
    side = smoothstep(64.0, 78.0, abs(x)) * smoothstep(20.0, 70.0, yy)
    return z - max(0.0, z - ENV_T) * side


def arc(cx, cy, r, a0, a1, n, endpoint=False):
    out = []
    for k in range(n + (1 if endpoint else 0)):
        a = math.radians(a0 + (a1 - a0) * k / n)
        out.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return out


def frame_profile(T, Tb, Dp, R1, R2, R3, R4, rib, ribs, drop=0.0, rise=0.0):
    """Closed (u, v) profile: u inward from the outline, v back from the front.
    Fixed point count so neighbouring sections can be bridged."""
    pts = []
    centres, hw, depth = ribs

    def groove(u):
        """groove depth at distance u in from the outer edge (front view)"""
        g = 0.0
        for c in centres:
            d = (u - c) / hw
            if abs(d) < 1 and c + hw < T - R3:
                g += 0.5 * (1 + math.cos(math.pi * d))
        return depth * rib * g
    # front face (inner-front corner -> outer-front corner), grooved
    n0 = 36
    for k in range(n0):
        t = k / n0
        u = (T - R3) + (R1 - (T - R3)) * t
        pts.append((u, groove(u)))
    # outer-front arc R1 (front face -> outer face), grooves continue onto it
    n1 = 16
    for k in range(n1):
        a = k / n1
        ang = math.radians(270.0 - 90.0 * a)
        u0 = R1 + R1 * math.cos(ang)
        r = R1 - groove(u0)
        pts.append((R1 + r * math.cos(ang), R1 + r * math.sin(ang)))
    # outer face, following the top surface down towards the back (top handle seen from the side)
    uo = drop if callable(drop) else (lambda v: 0.0)
    slope = (uo(Dp - R2) - uo(Dp - R2 - 0.5)) / 0.5
    th0 = math.pi - math.atan(slope)                          # outer-back arc starts tangent to the face
    ve = Dp - R2 * (1.0 - math.sin(th0))
    for k in range(10):
        t = k / 10
        v = R1 + (ve - R1) * t
        pts.append((uo(v), v))
    cu = uo(ve) - R2 * math.cos(th0)
    # outer-back arc R2
    pts += arc(cu, Dp - R2, R2, math.degrees(th0), 90.0, 8)
    # back face
    for k in range(3):
        t = k / 3
        pts.append((cu + (Tb - R4 - cu) * t, Dp))
    # inner-back arc R4
    pts += arc(Tb - R4, Dp - R4, R4, 90.0, 0.0, 4)
    # inner face (back -> front): the bar's underside climbs behind the end face (`rise`), then
    # drops to the rim's back edge (the slot cut through the middle removes the part between)
    vb = Dp - R4
    v0 = min(SLOT_V0, 0.5 * (vb + R3))
    for k in range(12):
        v = vb + (R3 - vb) * k / 12
        uf = T - rise * smoothstep(R3, v0, v)
        pts.append((uf + (Tb - uf) * smoothstep(v0, vb, v), v))
    # inner-front arc R3
    pts += arc(T - R3, R3, R3, 0.0, -90.0, 4)
    return pts


FRAME_INFO = {}


def build_frame_data():
    P, R, w = loop_outline()
    N = loop_normals(P)
    params = [frame_params(R[i], w[i], P[i, 0]) for i in range(len(P))]
    FRAME_INFO.update(P=P, R=R, w=w, N=N, params=params)
    # inner outline at the front plane (u = T) and seam depth per height
    inner = np.array([P[i] + params[i][0] * N[i] for i in range(len(P))])
    FRAME_INFO['inner'] = inner
    # outline the loop grows into with depth: the side panel's cross-section, so the
    # corner ears meet the panels flush while the front face keeps the photo's arch
    Q = np.array([push_to_panel(P[i], N[i]) for i in range(len(P))])
    FRAME_INFO['Q'] = Q
    return FRAME_INFO


def blend_w(v, Dp):
    return smoothstep(0.0, min(Dp * 0.65, 52.0), v)


def z_inner_top(x):
    """height of the loop's inner (front) edge in the top arch at |x|"""
    inn, R = FRAME_INFO['inner'], FRAME_INFO['R']
    sel = inn[(R == 1) & (FRAME_INFO['P'][:, 0] >= 0)]
    sel = sel[np.argsort(sel[:, 0])]
    return float(np.interp(abs(x), sel[:, 0], sel[:, 1]))


def z_inner_bot(x):
    inn, R = FRAME_INFO['inner'], FRAME_INFO['R']
    sel = inn[(R == 2) & (FRAME_INFO['P'][:, 0] >= 0)]
    sel = sel[np.argsort(sel[:, 0])]
    return float(np.interp(abs(x), sel[:, 0], sel[:, 1]))


def seam_depth_at(x, z):
    """depth of the loop's corner ear where it meets the side-panel cross-section at (x, z)"""
    if Z_BS <= z <= Z_TS:
        return STRIP_D
    P, R, N, params = FRAME_INFO['P'], FRAME_INFO['R'], FRAME_INFO['N'], FRAME_INFO['params']
    reg = 1 if z > Z_TS else 2
    best, bd = None, 1e9
    for i in range(len(P)):
        if R[i] != reg or P[i, 0] < 0:
            continue
        # distance from (x, z) to the outline normal line through sample i
        dx, dz = abs(x) - P[i, 0], z - P[i, 1]
        d = abs(dx * N[i, 1] - dz * N[i, 0])
        if d < bd:
            bd, best = d, i
    return params[best][2]


def seam_depth(z):
    """depth of the loop's corner ear at the side panel plane, at height z"""
    P, R, params = FRAME_INFO['P'], FRAME_INFO['R'], FRAME_INFO['params']
    if Z_BS <= z <= Z_TS:
        return STRIP_D
    if z > Z_TS:
        idx = [i for i in range(len(P)) if R[i] == 1 and P[i, 0] >= 0]
    else:
        idx = [i for i in range(len(P)) if R[i] == 2 and P[i, 0] >= 0]
    zs = np.array([P[i, 1] for i in idx])
    ds = np.array([params[i][2] for i in idx])
    o = np.argsort(zs)
    return float(np.interp(z, zs[o], ds[o]))


def top_sag(x, v):
    """how far the top surface has fallen at depth v below where it starts at the end face"""
    return top_z(x, 0.0) - top_z(x, v)


def build_frame(rear, mats):
    P, N, params, Q, R = FRAME_INFO['P'], FRAME_INFO['N'], FRAME_INFO['params'], FRAME_INFO['Q'], FRAME_INFO['R']
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new('UVMap')
    rows = []
    for i in range(len(P)):
        prof = frame_profile(*params[i])
        Dp = params[i][2]
        row = []
        for (u, v) in prof:
            b = blend_w(v, Dp)
            ox = P[i, 0] + (Q[i, 0] - P[i, 0]) * b
            oz = P[i, 1] + (Q[i, 1] - P[i, 1]) * b
            x = ox + u * N[i, 0]
            z = oz + u * N[i, 1]
            if R[i] == 1:
                # the top handle sags along the top surface's banana curve, measured where each point
                # actually lies, so its top lands exactly on top_z and meets the blue flush; the bar's
                # underside (the top of the finger hole) stays put so the hole stays open
                m = 1.0 - (1.0 - smoothstep(SLOT_V0, SLOT_V1, v)) * smoothstep(0.35, 0.75, u / params[i][0])
                z -= top_sag(x, v) * m
            y = D - v if rear else v
            row.append(bm.verts.new(W(x, y, z)))
        rows.append(row)
    n, m = len(rows), len(rows[0])
    for i in range(n):
        for j in range(m):
            a, b = rows[i][j], rows[(i + 1) % n][j]
            c, d = rows[(i + 1) % n][(j + 1) % m], rows[i][(j + 1) % m]
            f = bm.faces.new((a, b, c, d) if not rear else (d, c, b, a))
            for lp, (ii, jj) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)) if not rear
                                    else ((i, j + 1), (i + 1, j + 1), (i + 1, j), (i, j))):
                lp[uvl].uv = (ii / n, jj / m)
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_object('Frame_Rear' if rear else 'Frame_Front', bm, mats)


# --------------------------------------------------------------------------
# blue core shell
# --------------------------------------------------------------------------
def z_face_top(x):
    """top edge of the blue front face (hole lip, rising into the loop's inner edge)"""
    return smin(Z_LIP + 3.2 * (x / 45.0) ** 2, z_inner_top(x) - 0.6, 7.0)


def z_face_bot(x):
    return smax(Z_BLIP - 8.5 * (abs(x) / 65.0) ** 4, z_inner_bot(x) + 0.6, 6.0)


def panel_inner_top(x):
    """height of the side panels' inner surface at |x| (under the top roundover)"""
    ax = abs(x)
    cx, cz, r = W2 - R_TOP, ZP_TOP - R_TOP, R_TOP - PANEL_T
    if ax <= cx:
        return ZP_TOP - PANEL_T + 50.0
    if ax >= cx + r:
        return cz
    return cz + math.sqrt(r * r - (ax - cx) ** 2)


def panel_inner_bot(x):
    ax = abs(x)
    cx, cz, r = W2 - R_BOT, ZP_BOT + R_BOT, R_BOT - PANEL_T
    if ax <= cx:
        return ZP_BOT + PANEL_T - 50.0
    if ax >= cx + r:
        return cz
    return cz - math.sqrt(r * r - (ax - cx) ** 2)


def slot_cutter(rear):
    """vertical rounded rectangle cutting the slot behind the top handle's bar"""
    r = SLOT_R
    pts = []
    for (cx, cv, a0) in ((SLOT_X - r, SLOT_V1 - r, 90.0), (SLOT_X - r, SLOT_V0 + r, 0.0)):
        for k in range(10):
            a = math.radians(a0 - 90.0 * k / 9)
            pts.append((cx + r * math.cos(a), cv + r * math.sin(a)))
    pts += [(-px, py) for (px, py) in pts[::-1]]
    bm = bmesh.new()
    z0, z1 = Z_MID + 2.0, H + 20.0
    lo = [bm.verts.new(W(px, D - py if rear else py, z0)) for (px, py) in pts]
    hi = [bm.verts.new(W(px, D - py if rear else py, z1)) for (px, py) in pts]
    bm.faces.new(lo)
    bm.faces.new(hi[::-1])
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(PFX + 'cut_slot')
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(PFX + 'cut_slot_' + ('rear' if rear else 'front'), me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def core_top_z(x, y, zt):
    yy = min(y, D - y)
    F = 1.0 - smoothstep(0.0, 110.0, yy)
    d = (yy - 34.0) / 30.0
    G = 0.5 * (1 + math.cos(math.pi * d)) if abs(d) < 1 else 0.0
    dip = 6.0 * (1.0 - smoothstep(HOLE_X0, HOLE_X1, abs(x)))     # finger well under the wedge
    z = Z_MID + (zt - Z_MID) * F - dip * G
    # behind the slot the blue carries the top surface's banana curve on to the middle, just under the
    # frosted plastic where the arms cover it; across the finger hole it stays under the line of
    # sight through the hole (front.png sees straight through)
    ax = abs(x)
    zf = top_z(x, yy) - 0.8
    hole = 1.0 - smoothstep(HOLE_X1 - 6.0, HOLE_X1 + 6.0, ax)
    if hole > 0.0:
        zf = smin(zf, Z_LIP - 2.0 + 0.33 * yy + (1.0 - hole) * 60.0, 3.0)
    on = smoothstep(SLOT_V1 - 40.0, SLOT_V1, yy)
    z += (smax(z, zf, 3.0) - z) * on
    cap = panel_inner_top(x) - 0.6
    if yy > 30.0:
        z = smin(z, cap, 3.0)
    return z


def core_bot_z(x, y, zb):
    yy = min(y, D - y)
    F = 1.0 - smoothstep(0.0, 110.0, yy)
    z = Z_BOT + (zb - Z_BOT) * F
    if yy > 30.0:
        z = smax(z, panel_inner_bot(x) + 0.6, 3.0)
    return z


def core_profile(x):
    zt, zb = z_face_top(x), z_face_bot(x)
    rf, rb = 5.0, 5.0
    y0, y1 = FACE_Y, D - FACE_Y
    pts = []          # (y, z, kind)  kind: 0 front, 1 top, 2 rear, 3 bottom
    # front face bottom -> top
    for k in range(10):
        t = k / 10
        pts.append((y0, (zb + rb) + ((zt - rf) - (zb + rb)) * t, 0))
    for (yy, zz) in arc(y0 + rf, zt - rf, rf, 180.0, 90.0, 6):
        pts.append((yy, zz, 0))
    # top surface front -> rear (dense near the wells)
    ys = np.concatenate([np.linspace(y0 + rf, 150.0, 30, endpoint=False),
                         np.linspace(150.0, D - 150.0, 8, endpoint=False),
                         np.linspace(D - 150.0, y1 - rf, 30, endpoint=False)])
    for yy in ys:
        pts.append((yy, core_top_z(x, yy, zt), 1))
    for (yy, zz) in arc(y1 - rf, zt - rf, rf, 90.0, 0.0, 6):
        pts.append((yy, zz, 1))
    # rear face top -> bottom
    for k in range(10):
        t = k / 10
        pts.append((y1, (zt - rf) + ((zb + rb) - (zt - rf)) * t, 2))
    for (yy, zz) in arc(y1 - rb, zb + rb, rb, 0.0, -90.0, 6):
        pts.append((yy, zz, 2))
    ys = np.concatenate([np.linspace(y1 - rb, D - 110.0, 14, endpoint=False),
                         np.linspace(D - 110.0, 110.0, 4, endpoint=False),
                         np.linspace(110.0, y0 + rb, 14, endpoint=False)])
    for yy in ys:
        pts.append((yy, core_bot_z(x, yy, zb), 3))
    for (yy, zz) in arc(y0 + rb, zb + rb, rb, 270.0, 180.0, 6):
        pts.append((yy, zz, 3))
    return pts


def build_core(mat_blue, mat_inner):
    xm = 60.0 * SX
    xs = np.concatenate([np.linspace(-CORE_X, -xm, 36, endpoint=False),
                         np.linspace(-xm, xm, 30, endpoint=False),
                         np.linspace(xm, CORE_X, 37)])
    bm = bmesh.new()
    rows = []
    kinds = None
    for x in xs:
        prof = core_profile(float(x))
        kinds = [p[2] for p in prof]
        rows.append([bm.verts.new(W(float(x), p[0], p[1])) for p in prof])
    n, m = len(rows), len(rows[0])
    for i in range(n - 1):
        for j in range(m):
            f = bm.faces.new((rows[i][j], rows[i][(j + 1) % m], rows[i + 1][(j + 1) % m], rows[i + 1][j]))
            f.material_index = 0
    for row in (rows[0], rows[-1]):
        f = bm.faces.new(row)
        f.material_index = 1
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = mesh_object('Core', bm, [mat_blue, mat_inner])
    for p in ob.data.polygons:
        if p.material_index == 1:
            p.use_smooth = False
    sol = ob.modifiers.new('Shell', 'SOLIDIFY')
    sol.thickness = 2.5 * MM
    sol.offset = -1.0
    sol.use_even_offset = True
    sol.material_offset = 1          # inside faces use the interior material
    return ob


# --------------------------------------------------------------------------
# side panels
# --------------------------------------------------------------------------
def panel_rows():
    """outer-surface cross-section of a side panel (right side): (x, z, nx, nz, zref)"""
    rows = []
    cb = (W2 - R_BOT, ZP_BOT + R_BOT)
    for k in range(10):
        a = math.radians(-90.0 + 90.0 * k / 10)
        rows.append((cb[0] + R_BOT * math.cos(a), cb[1] + R_BOT * math.sin(a), math.cos(a), math.sin(a)))
    zs = np.linspace(ZP_BOT + R_BOT, ZP_TOP - R_TOP, 60, endpoint=False)
    for z in zs:
        rows.append((W2, float(z), 1.0, 0.0))
    ct = (W2 - R_TOP, ZP_TOP - R_TOP)
    for k in range(13):
        a = math.radians(90.0 * k / 12)
        rows.append((ct[0] + R_TOP * math.cos(a), ct[1] + R_TOP * math.sin(a), math.cos(a), math.sin(a)))
    return rows


def build_side_panel(side, mats):
    """side = +1 right (door), -1 left"""
    rows = panel_rows()
    NJ = 110
    gap = 0.35
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new('UVMap')
    grid = []
    for (x, z, nx, nz) in rows:
        yf = seam_depth_at(x, z) + gap
        yr = D - yf
        grid.append([(x, yf + (yr - yf) * j / NJ, z) for j in range(NJ + 1)])
    verts = [[bm.verts.new(W(side * p[0], p[1], p[2])) for p in row] for row in grid]
    for r in range(len(grid) - 1):
        for j in range(NJ):
            q = (verts[r][j], verts[r][j + 1], verts[r + 1][j + 1], verts[r + 1][j])
            idx = ((r, j), (r, j + 1), (r + 1, j + 1), (r + 1, j))
            if side < 0:
                q, idx = q[::-1], idx[::-1]
            f = bm.faces.new(q)
            for lp, (rr, jj) in zip(f.loops, idx):
                _, y, z = grid[rr][jj]
                u = y / D if side > 0 else 1.0 - y / D
                lp[uvl].uv = (u, z / H)
    bm.normal_update()
    # outward normals: right panel +x, left panel -x
    for f in bm.faces:
        if f.normal.x * side < 0 and abs(f.normal.x) > 0.5:
            pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # recalc on an open sheet is ambiguous - enforce outward by checking the mid face
    mid = [f for f in bm.faces if abs(f.normal.x) > 0.9]
    if mid and (sum(f.normal.x for f in mid) * side) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    ob = mesh_object('SidePanel_' + ('Right' if side > 0 else 'Left'), bm, mats)
    sol = ob.modifiers.new('Shell', 'SOLIDIFY')
    sol.thickness = PANEL_T * MM
    sol.offset = -1.0
    sol.use_even_offset = True
    sol.use_rim = True
    return ob


# --------------------------------------------------------------------------
# generic geometry helpers (build mm)
# --------------------------------------------------------------------------
def rrect(x0, x1, z0, z1, rt, rb=None, n=8):
    """CCW rounded rectangle in the (x, z) plane; rt top corner radius, rb bottom."""
    rb = rt if rb is None else rb
    pts = []
    for (cx, cz, r, a0) in ((x1 - rb, z0 + rb, rb, -90.0), (x1 - rt, z1 - rt, rt, 0.0),
                            (x0 + rt, z1 - rt, rt, 90.0), (x0 + rb, z0 + rb, rb, 180.0)):
        if r <= 0.01:
            pts.append((cx + r * math.cos(math.radians(a0)), cz + r * math.sin(math.radians(a0))))
            pts.append((cx + r * math.cos(math.radians(a0 + 90)), cz + r * math.sin(math.radians(a0 + 90))))
            continue
        for k in range(n + 1):
            a = math.radians(a0 + 90.0 * k / n)
            pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    return pts


def ellipse(cx, cz, rx, rz, n=48, a0=0.0, a1=360.0):
    full = abs(a1 - a0) >= 359.99
    m = n if full else n + 1
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * k / n)),
             cz + rz * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(m)]


def prism(bm, outline, y0, y1, mat_index=0, bevel=0.0, bevel_seg=2, uv=None, front_only_bevel=True):
    """Extrude a CCW (x, z) outline between depths y0 (front) and y1 (back).
    Returns the new faces.  uv(x, z) -> (u, v) for planar mapping."""
    before = set(bm.faces)
    fv = [bm.verts.new(W(x, y0, z)) for (x, z) in outline]
    bv = [bm.verts.new(W(x, y1, z)) for (x, z) in outline]
    n = len(outline)
    front = bm.faces.new(fv)                # CCW seen from the front -> normal -y
    back = bm.faces.new(bv[::-1])
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((fv[i], bv[i], bv[j], fv[j]))
    new = [f for f in bm.faces if f not in before]
    for f in new:
        f.material_index = mat_index
    if bevel > 0:
        edges = list(front.edges) if front_only_bevel else list({e for f in new for e in f.edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel * MM, offset_type='OFFSET', segments=bevel_seg,
                        profile=0.5, affect='EDGES', clamp_overlap=True)
        new = [f for f in bm.faces if f not in before]
        for f in new:
            f.material_index = mat_index
    if uv is not None:
        uvl = bm.loops.layers.uv.active or bm.loops.layers.uv.new('UVMap')
        for f in new:
            for lp in f.loops:
                co = lp.vert.co
                lp[uvl].uv = uv(co.x / MM, co.z / MM)
    return new


def disc_y(bm, cx, cz, y0, y1, r, n=32, mat_index=0, bevel=0.0, seg=3, uv=None):
    return prism(bm, ellipse(cx, cz, r, r, n), y0, y1, mat_index, bevel, seg, uv)


def new_bm():
    bm = bmesh.new()
    bm.loops.layers.uv.new('UVMap')
    return bm


def apply_mods(ob):
    """bake the modifier stack into the mesh"""
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    me.name = old.name
    bpy.data.meshes.remove(old)
    return ob


def cutter(name, outline, y0, y1, bevel=0.0):
    bm = new_bm()
    prism(bm, outline, y0, y1, bevel=bevel, front_only_bevel=False)
    me = bpy.data.meshes.new(PFX + 'cut_' + name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(PFX + 'cut_' + name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def boolean_cut(target, cutters):
    for c in cutters:
        mod = target.modifiers.new('cut_' + c.name, 'BOOLEAN')
        mod.operation = 'DIFFERENCE'
        mod.solver = 'EXACT'
        mod.object = c
    return target


def text_mesh(name, body, size, font=None, align='CENTER', extrude=0.0, spacing=1.0):
    """flat (x, z) text mesh centred on the origin, in build mm, lying in the front plane"""
    cu = bpy.data.curves.new(PFX + 'tmp_text', 'FONT')
    cu.body = body
    cu.size = size * MM
    cu.align_x = align
    cu.align_y = 'CENTER'
    cu.space_character = spacing
    cu.extrude = extrude * MM / 2
    cu.font = bpy.data.fonts.load(font or FONT_B, check_existing=True)
    ob = bpy.data.objects.new(PFX + 'tmp_text', cu)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    me.name = PFX + name
    # text is built in XY; stand it up in XZ facing -Y
    me.transform(Matrix.Rotation(math.radians(90), 4, 'X'))
    return me


def svg_logo_mesh(name, height, extrude):
    """Apple logo from scripts/apple_logo.svg as a mesh in the XZ plane (facing -Y), centred,
    `height` mm tall, `extrude` mm thick (front face at y=0, back at +extrude)."""
    before = set(bpy.data.objects)
    colls = set(bpy.data.collections)
    bpy.ops.import_curve.svg(filepath=LOGO_SVG)
    new = [o for o in bpy.data.objects if o not in before]
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    for o in new:
        o.data.extrude = 0.0
        o.data.fill_mode = 'BOTH'
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    for o in new:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        me.transform(o.matrix_world)
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    for o in new:
        d = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if d and d.users == 0:
            bpy.data.curves.remove(d)
    for c in list(bpy.data.collections):
        if c not in colls:
            bpy.data.collections.remove(c)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    s = height * MM / (max(ys) - min(ys))
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    for v in bm.verts:
        v.co = Vector(((v.co.x - cx) * s, 0.0, (v.co.y - cy) * s))
    # extrude to thickness along +y
    if extrude > 0:
        ret = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces))
        vv = [e for e in ret['geom'] if isinstance(e, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, verts=vv, vec=(0, extrude * MM, 0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(PFX + name)
    bm.to_mesh(me)
    bm.free()
    return me


# --------------------------------------------------------------------------
# textures (numpy -> PNG in textures/)
# --------------------------------------------------------------------------
RIB_PITCH = 2.6                # mm between the moulded ribs on the drive doors
RIB_TILE = 8 * RIB_PITCH       # mm covered by one repeat of the rib normal map


def save_png(name, rgb, colorspace='sRGB', alpha=None):
    """rgb: (h, w, 3) float 0..1, row 0 = bottom.  Writes textures/<name>.png and loads it."""
    os.makedirs(TEX, exist_ok=True)
    h, w = rgb.shape[:2]
    img = bpy.data.images.new(PFX + 'tmp', w, h, alpha=alpha is not None)
    px = np.ones((h, w, 4), dtype=np.float32)
    px[..., :3] = np.clip(rgb, 0, 1)
    if alpha is not None:
        px[..., 3] = np.clip(alpha, 0, 1)
    img.pixels.foreach_set(px.ravel())
    path = os.path.join(TEX, name + '.png')
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)
    im = bpy.data.images.load(path, check_existing=False)
    im.name = PFX + name
    im.colorspace_settings.name = colorspace
    return im


def height_to_normal(h, k):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * k
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * k
    nz = np.ones_like(h)
    ln = np.sqrt(dx * dx + dy * dy + nz * nz)
    return np.stack([-dx / ln, -dy / ln, nz / ln], axis=2) * 0.5 + 0.5


def aa(d, px):
    """antialiased step: 1 inside (d < 0), 0 outside, d in the same units as px (one pixel)"""
    return np.clip(0.5 - d / px, 0, 1)


def make_textures():
    T = {}
    # drive-door ribs: rounded ridges with narrow grooves, running vertically
    n = 512
    f = (np.arange(n) % (n // 8)) / (n // 8)
    prof = np.sqrt(np.clip(1.0 - (2 * f - 1) ** 2, 0, 1)) ** 0.6
    h = np.tile(prof[None, :], (n, 1))
    T['rib_n'] = save_png('pmg3_rib_normal', height_to_normal(h, 6.0), 'Non-Color')

    # speaker grille: perforated metal disc, hex holes (40 mm square)
    n, size = 512, 40.0
    mm = (np.arange(n) + 0.5) / n * size - size / 2
    X, Z = np.meshgrid(mm, mm)
    p = 2.3
    hp = p * math.sqrt(3)
    d1 = np.hypot((X + p / 2) % p - p / 2, (Z + hp / 2) % hp - hp / 2)
    d2 = np.hypot(X % p - p / 2, Z % hp - hp / 2)
    d = np.minimum(d1, d2) - 0.68
    hole = aa(d, size / n)
    mesh_c = np.array([0.0, 0.30, 0.48])      # the door's own blue plastic, perforated
    hole_c = np.array([0.0, 0.035, 0.07])     # dark speaker cone behind
    rgb = mesh_c[None, None, :] * (1 - hole[..., None]) + hole_c[None, None, :] * hole[..., None]
    T['grille'] = save_png('pmg3_speaker_grille', rgb)
    hh = 1.0 - hole
    T['grille_n'] = save_png('pmg3_speaker_grille_normal', height_to_normal(hh, 1.5), 'Non-Color')

    # front buttons: power, reset, interrupt (light grey caps with dark symbols)
    n = 256
    c = (np.arange(n) + 0.5) / n - 0.5
    X, Y = np.meshgrid(c, c)
    px1 = 1.0 / n
    cap = np.array([0.80, 0.81, 0.83])
    ink = np.array([0.22, 0.24, 0.27])
    r = np.hypot(X, Y)
    ang = np.degrees(np.arctan2(X, Y))           # 0 at top
    ring = aa(np.abs(r - 0.25) - 0.035, px1) * (np.abs(ang) > 38)
    bar = aa(np.maximum(np.abs(X) - 0.035, np.abs(Y - 0.17) - 0.14), px1)
    sym = np.maximum(ring, bar)
    T['btn_power'] = save_png('pmg3_btn_power', cap * (1 - sym[..., None]) + ink * sym[..., None])

    def tri_outline(pts, w):
        # distance to a triangle outline
        dmin = np.full(X.shape, 1e9)
        for i in range(3):
            ax, ay = pts[i]
            bx, by = pts[(i + 1) % 3]
            ex, ey = bx - ax, by - ay
            t = np.clip(((X - ax) * ex + (Y - ay) * ey) / (ex * ex + ey * ey), 0, 1)
            dmin = np.minimum(dmin, np.hypot(X - ax - t * ex, Y - ay - t * ey))
        return aa(dmin - w, px1)
    sym = tri_outline([(0.2, 0.22), (0.2, -0.22), (-0.2, 0.0)], 0.04)
    T['btn_reset'] = save_png('pmg3_btn_reset', cap * (1 - sym[..., None]) + ink * sym[..., None])
    sym = np.maximum(tri_outline([(-0.17, 0.12), (0.17, 0.12), (0.0, -0.18)], 0.035),
                     aa(np.abs(r - 0.33) - 0.03, px1))
    T['btn_int'] = save_png('pmg3_btn_interrupt', cap * (1 - sym[..., None]) + ink * sym[..., None])
    return T


# --------------------------------------------------------------------------
# front panel: drive bays, buttons, logo  (layout from reference/front.png)
# --------------------------------------------------------------------------
# front.png was taken from close up and a little above, pitched down: the camera below was
# recovered by fitting the model's rendered silhouette to the photo's (render.py 'front_photo'),
# and photo pixels are placed on the front by casting rays through it.
FRONT_CAM = dict(d=336.456, zc=267.483, th=0.134, f=921.132, cy=640.0)   # mm from the front plane, rad, px


def photo_ray(px, py, y0):
    """front.png pixel -> (x, z) on the plane y = y0 (bay assembly centred on column 482.5)"""
    c = FRONT_CAM
    r, u = (px - 482.5) / c['f'], -(py - c['cy']) / c['f']
    st, ct = math.sin(c['th']), math.cos(c['th'])
    t = (y0 + c['d']) / (u * st + ct)
    return t * r, c['zc'] + t * (u * ct - st)


def fz(py, y0=4.0):
    return photo_ray(482.5, py, y0)[1]


def fx(px, py=650.0, y0=4.0):
    return photo_ray(px, py, y0)[0]


# tray edges 255 / 710 px at row 450; door edges 271 / 693 px at row 640 (same width all the way down)
BAY_X, DOOR_X = -fx(255.0, 450.0, FACE_Y), -fx(271.0, 640.0)
BAY = (-BAY_X, BAY_X, fz(928), fz(382))      # opening in the blue front (bay tray edges)
DOORS = {
    'Door_Optical': (-DOOR_X, DOOR_X, fz(512.5), fz(402.5), 1.2, 1.2),
    'Door_Zip':     (-DOOR_X, DOOR_X, fz(620.0), fz(517.5), 1.2, 1.2),
    'Door_Lower':   (-DOOR_X, DOOR_X, fz(920.0), fz(625.0), 1.2, 6.0),
}
DOOR_Y = 4.6          # door front face depth


def ring_y(bm, cx, cz, y0, y1, r_in, r_out, n=48, mat_index=0):
    before = set(bm.faces)
    fo, fi, bo, bi = [], [], [], []
    for k in range(n):
        a = math.tau * k / n
        ca, sa = math.cos(a), math.sin(a)
        fo.append(bm.verts.new(W(cx + r_out * ca, y0, cz + r_out * sa)))
        fi.append(bm.verts.new(W(cx + r_in * ca, y0, cz + r_in * sa)))
        bo.append(bm.verts.new(W(cx + r_out * ca, y1, cz + r_out * sa)))
        bi.append(bm.verts.new(W(cx + r_in * ca, y1, cz + r_in * sa)))
    for k in range(n):
        j = (k + 1) % n
        bm.faces.new((fo[k], fo[j], fi[j], fi[k]))
        bm.faces.new((bo[k], bi[k], bi[j], bo[j]))
        bm.faces.new((fo[k], bo[k], bo[j], fo[j]))
        bm.faces.new((fi[k], fi[j], bi[j], bi[k]))
    new = [f for f in bm.faces if f not in before]
    bmesh.ops.recalc_face_normals(bm, faces=new)
    for f in new:
        f.material_index = mat_index
    return new


def disc_uv(cx, cz, r):
    return lambda x, z: ((x - cx) / (2 * r) + 0.5, (z - cz) / (2 * r) + 0.5)


def front_details(M, core):
    coll = 'Front'
    # opening for the bay doors, cut through the blue shell
    cut = cutter('bay', rrect(BAY[0], BAY[1], BAY[2], BAY[3], 4.0, 8.0, 8), -5.0, 14.0)
    boolean_cut(core, [cut])

    # blue bezel tray the doors sit in, dark drive bay behind it
    bm = new_bm()
    prism(bm, rrect(BAY[0] + 0.3, BAY[1] - 0.3, BAY[2] + 0.3, BAY[3] - 0.3, 3.8, 7.8), 7.9, 9.4)
    mesh_object('Bay_Tray', bm, [M['blue']], coll)
    bm = new_bm()
    prism(bm, rrect(BAY[0] + 1, BAY[1] - 1, BAY[2] + 1, BAY[3] - 1, 4.0, 8.0), 9.6, 40.0)
    mesh_object('Bay_Interior', bm, [M['bay_dark']], coll)

    # doors: ribbed translucent blue plates
    rib_uv = lambda x, z: (x / RIB_TILE, z / RIB_TILE)
    for name, (x0, x1, z0, z1, rt, rb) in DOORS.items():
        bm = new_bm()
        prism(bm, rrect(x0, x1, z0, z1, rt, rb, 6), DOOR_Y, DOOR_Y + 3.0, bevel=0.5, uv=rib_uv)
        mesh_object(name, bm, [M['blue_rib']], coll)

    dots = [(fx(px, py), fz(py)) for (px, py) in (
        (297.5, 417.5), (482.5, 418.5), (669, 418.5), (299, 491), (315, 491), (665, 491), (300, 534),
        (665, 535), (301, 597.5), (662.5, 600), (304, 641), (660, 642), (309, 902.5), (652.5, 905), (481, 861.5))]
    bm = new_bm()
    for (x, z) in dots:
        disc_y(bm, x, z, DOOR_Y - 0.08, DOOR_Y + 0.5, 0.6, 12)
    mesh_object('Door_Dots', bm, [M['black']], coll)

    # optical door: pill-shaped door release
    zc = fz(494.0)
    bm = new_bm()
    prism(bm, rrect(-10.8 * SX, 10.8 * SX, zc - 3.7, zc + 3.7, 3.7, 3.7, 8), DOOR_Y - 0.1, DOOR_Y + 0.6)
    mesh_object('Door_Optical_PillSocket', bm, [M['blue_dark']], coll)
    bm = new_bm()
    prism(bm, rrect(-9.3 * SX, 9.3 * SX, zc - 2.7, zc + 2.7, 2.7, 2.7, 8), DOOR_Y - 1.5, DOOR_Y + 0.2, bevel=1.0, bevel_seg=4)
    mesh_object('Door_Optical_Button', bm, [M['pill']], coll)

    # zip door: slot bezel, slot, finger tab, eject button, logo
    bm = new_bm()
    prism(bm, rrect(fx(342, 556), fx(620, 556), fz(577.5), fz(535), 3.2, 3.2, 6), DOOR_Y - 1.0, DOOR_Y + 0.3, bevel=0.6)
    mesh_object('Zip_Bezel', bm, [M['blue']], coll)
    bm = new_bm()
    prism(bm, rrect(fx(352, 556), fx(612, 556), fz(569), fz(544), 1.0, 1.0, 4), DOOR_Y - 1.08, DOOR_Y - 0.5)
    mesh_object('Zip_Slot', bm, [M['slot']], coll)
    bm = new_bm()
    tab = ellipse(fx(478.5), fz(570.5), 18.5 * SX, 9.3, 32, 180.0, 360.0)
    prism(bm, tab, DOOR_Y - 1.25, DOOR_Y + 0.2, bevel=0.5)
    mesh_object('Zip_Tab', bm, [M['blue']], coll)
    ex, ez = fx(569, 582.5), fz(582.5)
    bm = new_bm()
    ring_y(bm, ex, ez, DOOR_Y - 0.15, DOOR_Y + 0.4, 4.0, 4.8, 32)
    mesh_object('Zip_Eject_Ring', bm, [M['blue_dark']], coll)
    bm = new_bm()
    disc_y(bm, ex, ez, DOOR_Y - 1.0, DOOR_Y + 0.3, 3.9, 32, bevel=0.8)
    mesh_object('Zip_Eject_Button', bm, [M['blue']], coll)
    me = text_mesh('Zip_Logo', 'zip', 4.0, FONT_B, extrude=0.3)
    ob = bpy.data.objects.new(PFX + 'Zip_Logo', me)
    ob.location = W(fx(480), DOOR_Y - 0.12, fz(607))
    link(ob, coll)
    me.materials.append(M['blue_dark'])

    # lower panel: speaker grille, power button + LEDs, reset / interrupt
    gx, gz = fx(482.5), fz(705)
    bm = new_bm()
    ring_y(bm, gx, gz, DOOR_Y - 0.9, DOOR_Y + 0.4, 18.0, 20.4, 64)
    mesh_object('Speaker_Rim', bm, [M['blue_dark']], coll)
    bm = new_bm()
    disc_y(bm, gx, gz, DOOR_Y - 0.2, DOOR_Y + 0.3, 18.05, 64, uv=lambda x, z: ((x - gx) / 40 + 0.5, (z - gz) / 40 + 0.5))
    mesh_object('Speaker_Grille', bm, [M['grille']], coll)

    bm = new_bm()
    disc_y(bm, fx(481), fz(791.5), DOOR_Y - 0.25, DOOR_Y + 0.3, 0.9, 16)
    mesh_object('Power_LED', bm, [M['led']], coll)

    px_, pz_ = fx(480), fz(827.5)
    bm = new_bm()
    ring_y(bm, px_, pz_, DOOR_Y - 0.6, DOOR_Y + 0.4, 6.5, 8.4, 48)
    mesh_object('Power_Bezel', bm, [M['blue_dark']], coll)
    bm = new_bm()
    disc_y(bm, px_, pz_, DOOR_Y - 2.2, DOOR_Y + 0.2, 6.4, 48, bevel=1.4, seg=4, uv=disc_uv(px_, pz_, 6.4))
    mesh_object('Power_Button', bm, [M['btn_power']], coll)

    for nm, bx, mat in (('Reset', fx(461), 'btn_reset'), ('Interrupt', fx(499), 'btn_int')):
        bz = fz(905)
        bm = new_bm()
        ring_y(bm, bx, bz, DOOR_Y - 0.4, DOOR_Y + 0.4, 3.45, 4.4, 32)
        mesh_object(nm + '_Bezel', bm, [M['blue_dark']], coll)
        bm = new_bm()
        disc_y(bm, bx, bz, DOOR_Y - 1.2, DOOR_Y + 0.2, 3.4, 32, bevel=0.7, seg=3, uv=disc_uv(bx, bz, 3.4))
        mesh_object(nm + '_Button', bm, [M[mat]], coll)

    # frosted Apple on the blue face above the bays
    me = svg_logo_mesh('Front_Apple', 16.0, 0.9)
    me.materials.append(M['ice_logo'])
    me.shade_smooth()
    ob = bpy.data.objects.new(PFX + 'Front_Apple', me)
    ob.location = W(fx(481.5, 327.5, FACE_Y), FACE_Y - 0.45, fz(327.5, FACE_Y))
    link(ob, coll)
    return cut


# --------------------------------------------------------------------------
# side panels: G3 print, Apple badges, screws, door latch; corner-ear screws
# (layout from reference/side.png, front on the left of that photo = right panel)
# --------------------------------------------------------------------------
G3_LAYOUT = {'G': (138.0, sz(208.0)), '3': (322.0, sz(207.0))}      # (u mm from the reading start, z)
G3_HEIGHT = 120.0 * SIDE_S
APPLE_U, APPLE_Z, APPLE_H = 229.0, sz(219.0), 104.0 * SIDE_S
PANEL_SCREWS = [(72.0, sz(362.0)), (D - 72.0, sz(362.0)), (72.0, sz(66.0)), (D - 72.0, sz(66.0))]
LATCH_Y, LATCH_Z, LATCH_R, LATCH_W = D / 2, sz(352.0), 23.0, 46.0
EAR_SCREWS = ((32.0, 384.0, 1.0), (34.0, 35.0, -1.0))    # (mm from the end face, z, up/down) - top-down photo


def raster_mesh(me, w, h, x0, x1, y0, y1, ss=2):
    """coverage (h, w) of a flat mesh (XY plane, metres) over the box x0..x1, y0..y1 (metres)"""
    W_, H_ = w * ss, h * ss
    cov = np.zeros((H_, W_), dtype=np.float32)
    me.calc_loop_triangles()
    co = np.array([v.co[:2] for v in me.vertices])
    px = (co[:, 0] - x0) / (x1 - x0) * W_
    py = (co[:, 1] - y0) / (y1 - y0) * H_
    for t in me.loop_triangles:
        a, b, c = t.vertices
        xs, ys = px[[a, b, c]], py[[a, b, c]]
        i0, i1 = max(int(xs.min()), 0), min(int(xs.max()) + 2, W_)
        j0, j1 = max(int(ys.min()), 0), min(int(ys.max()) + 2, H_)
        if i0 >= i1 or j0 >= j1:
            continue
        gx, gy = np.meshgrid(np.arange(i0, i1) + 0.5, np.arange(j0, j1) + 0.5)
        d = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
        if abs(d) < 1e-12:
            continue
        l1 = ((ys[1] - ys[2]) * (gx - xs[2]) + (xs[2] - xs[1]) * (gy - ys[2])) / d
        l2 = ((ys[2] - ys[0]) * (gx - xs[2]) + (xs[0] - xs[2]) * (gy - ys[2])) / d
        inside = (l1 >= 0) & (l2 >= 0) & (l1 + l2 <= 1)
        cov[j0:j1, i0:i1] = np.maximum(cov[j0:j1, i0:i1], inside)
    return cov.reshape(h, ss, w, ss).mean(axis=(1, 3))


def gauss_blur(a, sigma_px):
    h, w = a.shape
    fy = np.fft.fftfreq(h)[:, None]
    fx_ = np.fft.fftfreq(w)[None, :]
    g = np.exp(-2 * (math.pi ** 2) * (sigma_px ** 2) * (fx_ ** 2 + fy ** 2))
    pad = int(sigma_px * 3)
    ap = np.pad(a, pad, mode='edge')
    h2, w2 = ap.shape
    fy = np.fft.fftfreq(h2)[:, None]
    fx_ = np.fft.fftfreq(w2)[None, :]
    g = np.exp(-2 * (math.pi ** 2) * (sigma_px ** 2) * (fx_ ** 2 + fy ** 2))
    out = np.real(np.fft.ifft2(np.fft.fft2(ap) * g))
    return out[pad:pad + h, pad:pad + w]


def make_g3_texture():
    """Side-panel print: big soft grey G and 3 (printed inside the frosted panel), white
    elsewhere; u runs along the panel in reading direction, v up (whole panel 467 x 432 mm)."""
    w, h = 1024, int(1024 * H / D)
    cov = np.zeros((h, w), dtype=np.float32)
    for ch, (u, z) in G3_LAYOUT.items():
        cu = bpy.data.curves.new(PFX + 'tmp', 'FONT')
        cu.body = ch
        cu.size = 1.0
        cu.align_x = 'CENTER'
        cu.align_y = 'CENTER'
        cu.font = bpy.data.fonts.load(FONT_BLACK, check_existing=True)
        ob = bpy.data.objects.new(PFX + 'tmp', cu)
        bpy.context.scene.collection.objects.link(ob)
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        bpy.data.objects.remove(ob)
        bpy.data.curves.remove(cu)
        ys = [v.co.y for v in me.vertices]
        xs = [v.co.x for v in me.vertices]
        s = G3_HEIGHT / (max(ys) - min(ys))
        cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
        for v in me.vertices:
            v.co.x = (v.co.x - cx) * s + u
            v.co.y = (v.co.y - cy) * s + z
        cov = np.maximum(cov, raster_mesh(me, w, h, 0.0, D, 0.0, H))
        bpy.data.meshes.remove(me)
    soft = gauss_blur(cov, 7.5 * w / D)
    soft = np.clip(soft * 1.15, 0, 1)
    rng = np.random.default_rng(3)
    mottle = gauss_blur(rng.standard_normal((h, w)).astype(np.float32), 14.0 * w / D)
    mottle = mottle / (np.abs(mottle).max() + 1e-6)
    soft = soft * np.clip(0.88 + 0.12 * mottle, 0, 1)
    base = np.array([0.93, 0.945, 0.955])
    ink = np.array([0.60, 0.61, 0.62])
    rgb = base[None, None, :] * (1 - soft[..., None]) + ink[None, None, :] * soft[..., None]
    return save_png('pmg3_side_g3_print', rgb)


def place_on_surface(bvh, origin, direction, offset=0.0):
    hit = bvh.ray_cast(Vector(origin), Vector(direction).normalized())
    if hit[0] is None:
        return None, None
    return hit[0] + hit[1] * offset, hit[1]


def oriented(me, loc, normal, up=Vector((0, 0, 1))):
    """mesh built facing -Y (front plane) -> placed at loc facing `normal`"""
    n = Vector(normal).normalized()
    z = (up - n * up.dot(n)).normalized()
    x = z.cross(n)
    # columns: local x -> x, local -y -> n, local z -> z
    m = Matrix(((x.x, -n.x, z.x, 0), (x.y, -n.y, z.y, 0), (x.z, -n.z, z.z, 0), (0, 0, 0, 1)))
    me.transform(m)
    me.transform(Matrix.Translation(loc))
    return me


def screw_meshes(r_boss, r_head):
    """screw built at the origin facing -Y: frosted boss, domed steel head, cross recess"""
    bm = new_bm()
    disc_y(bm, 0, 0, -0.6, 0.8, r_boss, 32, bevel=0.35, seg=2)
    boss = bmesh_to_mesh('tmp_boss', bm)
    bm = new_bm()
    disc_y(bm, 0, 0, -1.25, 0.2, r_head, 24, bevel=0.55, seg=3)
    head = bmesh_to_mesh('tmp_head', bm)
    bm = new_bm()
    for (a, b) in (((-r_head * 0.6, r_head * 0.6), (-0.28, 0.28)), ((-0.28, 0.28), (-r_head * 0.6, r_head * 0.6))):
        prism(bm, [(a[0], b[0]), (a[1], b[0]), (a[1], b[1]), (a[0], b[1])], -1.32, -0.9)
    slot = bmesh_to_mesh('tmp_slot', bm)
    for me in (boss, head, slot):                 # undo W()'s depth centring: local origin
        me.transform(Matrix.Translation((0, D / 2 * MM, 0)))
    return boss, head, slot


def bmesh_to_mesh(name, bm):
    me = bpy.data.meshes.new(PFX + name)
    bm.to_mesh(me)
    bm.free()
    return me


class Batch:
    """collects many small placed meshes into one object per material"""
    def __init__(self, name, mat, coll):
        self.name, self.mat, self.coll = name, mat, coll
        self.bm = bmesh.new()

    def add(self, me, matrix=None):
        if matrix is not None:
            me = me.copy()
            me.transform(matrix)
        self.bm.from_mesh(me)
        if matrix is not None:
            bpy.data.meshes.remove(me)

    def finish(self, smooth=True):
        return mesh_object(self.name, self.bm, [self.mat], self.coll, smooth)


def frame_matrix(loc, normal, up=Vector((0, 0, 1))):
    n = Vector(normal).normalized()
    if abs(n.dot(up)) > 0.95:
        up = Vector((0, 1, 0))
    z = (up - n * up.dot(n)).normalized()
    x = z.cross(n)                       # right-handed: local x -> the viewer's right
    return Matrix(((x.x, -n.x, z.x, loc.x), (x.y, -n.y, z.y, loc.y), (x.z, -n.z, z.z, loc.z), (0, 0, 0, 1)))


def side_details(M, panels, frames, T):
    coll = 'Sides'
    boss, head, slot = screw_meshes(4.6, 2.5)
    bosses = Batch('Screw_Bosses', M['ice'], coll)
    heads = Batch('Screw_Heads', M['screw'], coll)
    slots = Batch('Screw_Recesses', M['black'], coll)
    for side in (+1, -1):
        for (y, z) in PANEL_SCREWS:
            m = frame_matrix(Vector(W(side * W2, y, z)), Vector((side, 0, 0)))
            bosses.add(boss, m)
            heads.add(head, m)
            slots.add(slot, m)
    # corner ears: screw + oval ridge on each of the eight ears
    dg = bpy.context.evaluated_depsgraph_get()
    ridge = Batch('Ear_Ovals', M['ice_clear'], coll)
    for fr, rear in ((frames[0], False), (frames[1], True)):
        bvh = BVHTree.FromObject(fr, dg)
        for side in (+1, -1):
            for (dy, z, oz) in EAR_SCREWS:
                y = D - dy if rear else dy
                loc, nrm = place_on_surface(bvh, W(side * 200.0, y, z), (-side, 0, 0))
                if loc is None:
                    continue
                loc = fr.matrix_world @ loc
                m = frame_matrix(loc, nrm)
                bosses.add(boss, m @ Matrix.Scale(0.85, 4))
                heads.add(head, m @ Matrix.Scale(0.85, 4))
                slots.add(slot, m @ Matrix.Scale(0.85, 4))
                # oval ridge on the ear, long axis along the corner diagonal
                dyc = -1.0 if rear else 1.0          # towards the middle of the case
                dzc = -oz
                ang = math.atan2(dzc, dyc)
                cy, cz = y - 6.0 * dyc, z - 9.0 * dzc
                pts = []
                for k in range(40):
                    a_ = math.tau * k / 40
                    lu, lv = 15.0 * math.cos(a_), 10.0 * math.sin(a_)
                    py_ = cy + lu * math.cos(ang) - lv * math.sin(ang)
                    pz_ = cz + lu * math.sin(ang) + lv * math.cos(ang)
                    hit, hn = place_on_surface(bvh, W(side * 200.0, py_, pz_), (-side, 0, 0))
                    if hit is None:
                        pts = []
                        break
                    pts.append(fr.matrix_world @ (hit + hn * 0.2 * MM))
                if pts:
                    cu = bpy.data.curves.new(PFX + 'tmp_oval', 'CURVE')
                    cu.dimensions = '3D'
                    cu.bevel_depth = 0.9 * MM
                    cu.bevel_resolution = 2
                    sp = cu.splines.new('POLY')
                    sp.points.add(len(pts) - 1)
                    for pt, p in zip(sp.points, pts):
                        pt.co = (*p, 1.0)
                    sp.use_cyclic_u = True
                    ob = bpy.data.objects.new(PFX + 'tmp_oval', cu)
                    bpy.context.scene.collection.objects.link(ob)
                    dg2 = bpy.context.evaluated_depsgraph_get()
                    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg2))
                    bpy.data.objects.remove(ob)
                    bpy.data.curves.remove(cu)
                    ridge.add(me)
                    bpy.data.meshes.remove(me)
    bosses.finish()
    heads.finish()
    slots.finish()
    ridge.finish()
    for me in (boss, head, slot):
        bpy.data.meshes.remove(me)

    # Apple badges: raised translucent blue, one per side
    for side in (+1, -1):
        me = svg_logo_mesh('Side_Apple_' + ('Right' if side > 0 else 'Left'), APPLE_H, 1.6)
        u = APPLE_U if side > 0 else D - APPLE_U
        m = frame_matrix(Vector(W(side * (W2 + 1.0), u, APPLE_Z)), Vector((side, 0, 0)))
        me.transform(m)
        bm = bmesh.new()
        bm.from_mesh(me)
        bevel_edges = [e for e in bm.edges if len(e.link_faces) == 2 and
                       abs(e.link_faces[0].normal.dot(e.link_faces[1].normal)) < 0.5]
        bmesh.ops.bevel(bm, geom=bevel_edges, offset=0.5 * MM, segments=2, affect='EDGES', clamp_overlap=True)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(M['blue_badge'])
        me.shade_smooth()
        ob = bpy.data.objects.new(PFX + 'Side_Apple_' + ('Right' if side > 0 else 'Left'), me)
        link(ob, coll)

    # door latch on the right panel: U pocket from the top edge with a blue pull ring
    out = []
    pocket = rrect(LATCH_Y - LATCH_W / 2, LATCH_Y + LATCH_W / 2, LATCH_Z - LATCH_R, ZP_TOP + 20, 0.0, LATCH_R, 12)
    bm = bmesh.new()
    x0, x1 = W2 - 2.2, W2 + 20.0
    v0 = [bm.verts.new(W(x0, yy, zz)) for (yy, zz) in pocket]
    v1 = [bm.verts.new(W(x1, yy, zz)) for (yy, zz) in pocket]
    bm.faces.new(v0)
    bm.faces.new(v1[::-1])
    for i in range(len(pocket)):
        j = (i + 1) % len(pocket)
        bm.faces.new((v0[i], v0[j], v1[j], v1[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bmesh_to_mesh('cut_latch', bm)
    cob = bpy.data.objects.new(PFX + 'cut_latch', me)
    bpy.context.scene.collection.objects.link(cob)
    boolean_cut(panels[0], [cob])
    out.append(cob)
    # pull ring lying in the pocket, hinged at the top
    cu = bpy.data.curves.new(PFX + 'tmp_ringc', 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = 2.0 * MM
    cu.bevel_resolution = 4
    sp = cu.splines.new('POLY')
    sp.points.add(47)
    for k, pt in enumerate(sp.points):
        a_ = math.tau * k / 48
        pt.co = (*W(W2 - 1.4, LATCH_Y + 12.0 * math.cos(a_), LATCH_Z + 12.0 * math.sin(a_)), 1.0)
    sp.use_cyclic_u = True
    ob = bpy.data.objects.new(PFX + 'tmp_ringc', cu)
    bpy.context.scene.collection.objects.link(ob)
    dg2 = bpy.context.evaluated_depsgraph_get()
    me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg2))
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    bm = bmesh.new()
    bm.from_mesh(me2)
    bpy.data.meshes.remove(me2)
    # hinge tab
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(W(W2 - 1.6, LATCH_Y, LATCH_Z + 15.5)) @
                          Matrix.Diagonal((2.6 * MM, 9.0 * MM, 5.0 * MM, 1.0)))
    mesh_object('Door_Latch_Ring', bm, [M['blue_badge']], coll)
    return out


# --------------------------------------------------------------------------
# rear panel (layout from reference/rear-angle.png, cross-checked with rear-io.png)
# x is still the build x: seen from behind, +x is on the LEFT.
# --------------------------------------------------------------------------
YR = D - FACE_Y                      # outer surface of the blue rear face
RX = (W2 - STRIP_T) / 102.5          # rear layout was measured on a 2 x 102.5 mm visible face


def rx(x0, x1=None):
    """rear x: regions (x0, x1) stretch with the face, single x is a scaled centre"""
    return x0 * RX if x1 is None else (x0 * RX, x1 * RX)


def rxc(x0, x1):
    """fixed-size part (port, connector) whose centre follows the face"""
    c, hw = (x0 + x1) / 2 * RX, (x1 - x0) / 2
    return c - hw, c + hw


PORT_RECESS = (*rx(19.0, 97.0), 167.8, 338.5)      # x0, x1, z0, z1 (x1 must clear the core side wall)
PORT_PLATE = (*rx(30.8, 78.6), 175.5, 330.7)
PORT_DEPTH = 12.0
PCI_RECESS = (*rx(-17.0, 92.5), 77.7, 164.6)
PCI_DEPTH = 10.0
FAN_C, FAN_R = (rx(-40.9), 305.9), 40.0
PWR_RECESS = (*rx(-74.8, 0.9), 212.8, 250.0)
LABEL = (*rx(-66.8, 0.9), 183.3, 212.8)
VENT_POLY = [((102.5 - u) * RX, z) for (u, z) in ((104, 180), (194, 180), (194, 60), (142, 60), (142, 132))]
# seam of the motherboard door (the ports / PCI side drops down with the right side panel):
# runs down beside the port recess, steps in under the label, then turns along under the PCI bay
DOOR_SEAM = [((102.5 - u) * RX, z) for (u, z) in ((90, 379), (90, 192), (132, 144), (132, 70), (5.5, 70))]
DOOR_SEAM_W, DOOR_SEAM_DEPTH = 1.4, 1.4
PILL_R = (*rx(23.6, 67.5), 352.5, 362.0)


def rear_prism(bm, outline, y_out, y_in, mat_index=0, bevel=0.0, seg=2, uv=None):
    """prism whose visible face is at y_out (> y_in), facing +y (out of the back)"""
    new = prism(bm, outline, y_in, y_out, mat_index, 0.0, seg, uv)
    if bevel > 0:
        back = [f for f in new if f.normal.y > 0.9]
        edges = list({e for f in back for e in f.edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel * MM, offset_type='OFFSET', segments=seg,
                        profile=0.5, affect='EDGES', clamp_overlap=True)
    return new


def rear_uv(x0, x1, z0, z1):
    """planar UV for things seen from behind: u to the viewer's right (-x)"""
    return lambda x, z: ((x1 - x) / (x1 - x0), (z - z0) / (z1 - z0))


def pocket_liner(name, outline, y_face, depth, inset, mat, coll):
    """walls + floor of a recess cut through the shell; outline in (x, z) at the face"""
    cx = sum(p[0] for p in outline) / len(outline)
    cz = sum(p[1] for p in outline) / len(outline)
    bm = new_bm()
    top = [bm.verts.new(W(x, y_face + 0.6, z)) for (x, z) in outline]
    inner = []
    for (x, z) in outline:
        dx, dz = cx - x, cz - z
        L = math.hypot(dx, dz) or 1.0
        inner.append(bm.verts.new(W(x + dx / L * inset, y_face - depth, z + dz / L * inset)))
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((top[i], top[j], inner[j], inner[i]))
    floor = bm.faces.new(inner)
    bm.normal_update()
    # normals should face out of the case (towards +y) on the floor
    if floor.normal.y < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    ob = mesh_object(name, bm, [mat], coll)
    sol = ob.modifiers.new('Shell', 'SOLIDIFY')
    sol.thickness = 1.6 * MM
    sol.offset = -1.0
    apply_mods(ob)
    return ob


def ribbon(path, w):
    """closed CCW (x, z) outline of a strip of width w along an open polyline (mitred joins)"""
    def offs(sign):
        pts = []
        n = len(path)
        for i in range(n):
            dirs = []
            for a, b in ((i - 1, i), (i, i + 1)):
                if 0 <= a and b < n:
                    dx, dz = path[b][0] - path[a][0], path[b][1] - path[a][1]
                    L = math.hypot(dx, dz)
                    dirs.append((-dz / L, dx / L))           # left normal
            nx = sum(d[0] for d in dirs)
            nz = sum(d[1] for d in dirs)
            L = math.hypot(nx, nz)
            nx, nz = nx / L, nz / L
            k = 1.0 / max(0.3, nx * dirs[0][0] + nz * dirs[0][1])   # mitre length
            pts.append((path[i][0] + sign * nx * w / 2 * k, path[i][1] + sign * nz * w / 2 * k))
        return pts
    out = offs(1.0) + offs(-1.0)[::-1]
    area = sum(out[i][0] * out[(i + 1) % len(out)][1] - out[(i + 1) % len(out)][0] * out[i][1] for i in range(len(out)))
    return out if area > 0 else out[::-1]


def hex_holes(poly, pitch, r, margin, row_pitch=None):
    """centres of an offset-row grid of holes inside polygon (x, z), keeping `margin` from the edge
    (row_pitch defaults to a regular hex grid)"""
    def inside(px, pz):
        c = False
        for i in range(len(poly)):
            (x1, z1), (x2, z2) = poly[i], poly[(i + 1) % len(poly)]
            if (z1 > pz) != (z2 > pz) and px < (x2 - x1) * (pz - z1) / (z2 - z1) + x1:
                c = not c
        return c

    def edge_dist(px, pz):
        d = 1e9
        for i in range(len(poly)):
            (x1, z1), (x2, z2) = poly[i], poly[(i + 1) % len(poly)]
            ex, ez = x2 - x1, z2 - z1
            t = max(0.0, min(1.0, ((px - x1) * ex + (pz - z1) * ez) / (ex * ex + ez * ez)))
            d = min(d, math.hypot(px - x1 - t * ex, pz - z1 - t * ez))
        return d
    xs = [p[0] for p in poly]
    zs = [p[1] for p in poly]
    out = []
    hz = row_pitch or pitch * math.sqrt(3) / 2
    row = 0
    z = min(zs)
    while z <= max(zs):
        off = (pitch / 2) if row % 2 else 0.0
        x = min(xs) + off
        while x <= max(xs):
            if inside(x, z) and edge_dist(x, z) >= margin + r:
                out.append((x, z))
            x += pitch
        z += hz
        row += 1
    return out


def rear_details(M, core, T):
    coll = 'Rear'
    cuts = []
    port_out = rrect(PORT_RECESS[0], PORT_RECESS[1], PORT_RECESS[2], PORT_RECESS[3], 12.0, 12.0, 8)
    pci_out = rrect(PCI_RECESS[0], PCI_RECESS[1], PCI_RECESS[2], PCI_RECESS[3], 8.0, 8.0, 8)
    pwr_out = rrect(PWR_RECESS[0], PWR_RECESS[1], PWR_RECESS[2], PWR_RECESS[3], 4.0, 4.0, 6)
    fan_out = ellipse(FAN_C[0], FAN_C[1], FAN_R, FAN_R, 64)
    for nm, o in (('port', port_out), ('pci', pci_out), ('pwr', pwr_out), ('fan', fan_out)):
        cuts.append(cutter('rear_' + nm, o, YR - 8.0, YR + 5.0))
    holes = hex_holes(VENT_POLY, 9.6, 2.3, 1.2, row_pitch=5.6)
    bm = new_bm()
    for (x, z) in holes:
        prism(bm, ellipse(x, z, 2.3, 2.3, 12), YR - 6.0, YR + 4.0)
    me = bmesh_to_mesh('cut_rear_vents', bm)
    cv = bpy.data.objects.new(PFX + 'cut_rear_vents', me)
    bpy.context.scene.collection.objects.link(cv)
    cuts.append(cv)
    cuts.append(cutter('rear_door_seam', ribbon(DOOR_SEAM, DOOR_SEAM_W), YR - DOOR_SEAM_DEPTH, YR + 5.0))
    boolean_cut(core, cuts)

    # recess liners (blue) and what sits in them
    pocket_liner('Port_Recess', port_out, YR, PORT_DEPTH, 4.0, M['blue'], coll)
    pocket_liner('PCI_Recess', pci_out, YR, PCI_DEPTH, 3.0, M['blue'], coll)

    # I/O plate: printed light-cyan panel with the ports
    bm = new_bm()
    po = rrect(PORT_PLATE[0], PORT_PLATE[1], PORT_PLATE[2], PORT_PLATE[3], 1.5, 1.5, 4)
    rear_prism(bm, po, YR - PORT_DEPTH + 1.2, YR - PORT_DEPTH, uv=rear_uv(*PORT_PLATE))
    mesh_object('IO_Plate', bm, [M['ioplate']], coll)
    io_ports(M, coll)

    # PCI slot brackets + cards' connectors
    pci_brackets(M, coll)

    # power supply face: dark plate behind the recess, IEC inlet / outlet, voltage switch
    bm = new_bm()
    rear_prism(bm, rrect(PWR_RECESS[0] - 2, PWR_RECESS[1] + 2, PWR_RECESS[2] - 2, PWR_RECESS[3] + 2, 4, 4), YR - 3.5, YR - 6.0)
    mesh_object('PSU_Face', bm, [M['psu']], coll)
    for nm, cx, female in (('Power_Inlet', rx(-17.0), False), ('Power_Outlet', rx(-57.7), True)):
        iec_socket(M, coll, nm, cx, 232.5, female)
    bm = new_bm()
    rear_prism(bm, rrect(*rxc(-39.5, -34.3), 229.0, 239.0, 0.8, 0.8, 3), YR - 1.2, YR - 3.5, bevel=0.4)
    mesh_object('Voltage_Switch', bm, [M['red']], coll)

    # fan: blue grille rings + spokes in the opening, dark fan behind
    fan_parts(M, coll)

    # vent holes look into the dark power supply
    bm = new_bm()
    vp = VENT_POLY
    rear_prism(bm, [(x, z) for (x, z) in vp][::-1] if False else vp, YR - 9.0, YR - 11.0)
    mesh_object('PSU_Vent_Backing', bm, [M['psu']], coll)

    # serial label
    bm = new_bm()
    rear_prism(bm, rrect(LABEL[0], LABEL[1], LABEL[2], LABEL[3], 1.0, 1.0, 3), YR + 0.15, YR - 0.2, uv=rear_uv(*LABEL))
    mesh_object('Serial_Label', bm, [M['label']], coll)

    # translucent white pill and small ring at the top
    bm = new_bm()
    rear_prism(bm, rrect(PILL_R[0], PILL_R[1], PILL_R[2], PILL_R[3], 4.75, 4.75, 8), YR + 2.4, YR - 1.0, bevel=1.6, seg=4)
    mesh_object('Rear_Pill', bm, [M['ice_logo']], coll)
    bm = new_bm()
    ring_y(bm, rx(-9.9), 356.5, YR - 0.5, YR + 1.0, 2.2, 3.8, 32)
    mesh_object('Rear_Ring', bm, [M['blue_dark']], coll)
    bm = new_bm()
    rear_prism(bm, ellipse(rx(-9.9), 356.5, 2.25, 2.25, 24), YR - 0.4, YR - 3.0)
    mesh_object('Rear_Ring_Hole', bm, [M['black']], coll)

    # small round foot-plate with a slot under the PCI recess
    bm = new_bm()
    ring_y(bm, rx(11.7), 54.5, YR - 0.4, YR + 0.9, 6.0, 8.0, 40)
    mesh_object('Rear_Round_Rim', bm, [M['blue']], coll)
    bm = new_bm()
    rear_prism(bm, rrect(*rxc(7.5, 15.9), 53.5, 55.5, 1.0, 1.0, 3), YR + 0.05, YR - 1.0)
    mesh_object('Rear_Round_Slot', bm, [M['black']], coll)

    # screws
    boss, head, slot = screw_meshes(3.6, 2.2)
    heads = Batch('Rear_Screw_Heads', M['screw'], coll)
    slots = Batch('Rear_Screw_Recesses', M['black'], coll)
    for (x, z) in ((rx(6.9), 236.6), (rx(-79.5), 202.0)):
        m = frame_matrix(Vector(W(x, YR, z)), Vector((0, 1, 0)))
        heads.add(head, m)
        slots.add(slot, m)
    for (x, z) in ((PORT_PLATE[0] + 3, PORT_PLATE[3] - 4), (PORT_PLATE[0] + 3, PORT_PLATE[2] + 4)):
        m = frame_matrix(Vector(W(x, YR - PORT_DEPTH + 1.2, z)), Vector((0, 1, 0))) @ Matrix.Scale(0.8, 4)
        heads.add(head, m)
        slots.add(slot, m)
    heads.finish()
    slots.finish()
    for me in (boss, head, slot):
        bpy.data.meshes.remove(me)
    return cuts


def io_ports(M, coll):
    y0 = YR - PORT_DEPTH + 1.2           # plate surface
    dark = Batch('IO_Port_Openings', M['black'], coll)
    shell = Batch('IO_Port_Shells', M['port_metal'], coll)
    plastic_in = Batch('IO_Port_Inserts', M['port_insert'], coll)

    def block(batch, outline, y_out, y_in, bevel=0.0):
        bm = new_bm()
        rear_prism(bm, outline, y_out, y_in, bevel=bevel)
        me = bmesh_to_mesh('tmp_port', bm)
        batch.add(me)
        bpy.data.meshes.remove(me)

    # FireWire x2 (horizontal), ADB (round), Ethernet, USB x2 (vertical), audio x2
    for z in (323.0, 307.5):
        block(shell, rrect(*rxc(57.6, 75.6), z - 4.3, z + 4.3, 1.5, 1.5, 3), y0 + 0.8, y0 - 0.5, 0.3)
        block(dark, rrect(*rxc(59.0, 74.2), z - 3.1, z + 3.1, 1.0, 1.0, 3), y0 + 0.85, y0 - 0.5)
        block(plastic_in, rrect(*rxc(61.5, 71.7), z - 1.2, z + 1.2, 0.5, 0.5, 2), y0 + 0.88, y0 - 0.5)
    adb = rx(69.8)
    block(shell, ellipse(adb, 289.4, 5.4, 5.4, 32), y0 + 0.8, y0 - 0.5, 0.3)
    block(dark, ellipse(adb, 289.4, 4.4, 4.4, 32), y0 + 0.85, y0 - 0.5)
    for (dx, dz) in ((-1.6, 1.2), (1.6, 1.2), (-1.8, -1.0), (1.8, -1.0)):
        block(shell, ellipse(adb + dx, 289.4 + dz, 0.45, 0.45, 8), y0 + 0.95, y0 - 0.5)
    block(shell, rrect(*rxc(61.6, 75.6), 264.2, 279.2, 0.8, 0.8, 2), y0 + 0.8, y0 - 0.5, 0.3)
    block(dark, rrect(*rxc(62.8, 74.4), 265.4, 277.4, 0.5, 0.5, 2), y0 + 0.85, y0 - 0.5)
    for x in (rx(70.4), rx(62.8)):
        block(shell, rrect(x - 3.4, x + 3.4, 229.6, 243.6, 0.5, 0.5, 2), y0 + 0.8, y0 - 0.5, 0.2)
        block(dark, rrect(x - 2.6, x + 2.6, 230.4, 242.8, 0.3, 0.3, 2), y0 + 0.85, y0 - 0.5)
        block(plastic_in, rrect(x - 0.7, x + 2.0, 231.4, 241.8, 0.2, 0.2, 2), y0 + 0.88, y0 - 0.5)
    for (x, z) in ((rx(68.6), 219.6), (rx(55.5), 217.5)):
        block(shell, ellipse(x, z, 3.4, 3.4, 24), y0 + 0.7, y0 - 0.5, 0.3)
        block(dark, ellipse(x, z, 1.8, 1.8, 16), y0 + 0.75, y0 - 0.5)
    # modem bay cover
    block(shell, rrect(*rxc(31.5, 37.5), 274.0, 290.0, 0.5, 0.5, 2), y0 + 0.6, y0 - 0.5)
    dark.finish()
    shell.finish()
    plastic_in.finish()


def pci_brackets(M, coll):
    yb = YR - PCI_DEPTH + 1.0
    steel = Batch('PCI_Brackets', M['bracket'], coll)
    conn = Batch('PCI_Connectors', M['port_metal'], coll)
    dark = Batch('PCI_Connector_Inserts', M['black'], coll)

    def block(batch, outline, y_out, y_in, bevel=0.0):
        bm = new_bm()
        rear_prism(bm, outline, y_out, y_in, bevel=bevel)
        me = bmesh_to_mesh('tmp_pci', bm)
        batch.add(me)
        bpy.data.meshes.remove(me)
    x0, x1 = rx(-13.0, 88.0)
    sh = lambda poly, c: [(x + c * (RX - 1.0), z) for (x, z) in poly]     # move a fixed-size outline with its centre c
    for k in range(4):
        zt = 159.5 - k * 17.6
        block(steel, [(x0, zt - 16.6), (x1, zt - 16.6), (x1, zt), (x0, zt)], yb + 0.6, yb - 0.4, 0.2)
        # stiffening rib along the bracket
        block(steel, rrect(x0 + 4, x1 - 6, zt - 9.5, zt - 7.5, 0.8, 0.8, 2), yb + 1.1, yb + 0.2)
    # slot 1: VGA (DB15) on the graphics card
    zc = 159.5 - 8.3
    block(conn, rrect(*rxc(36.0, 58.0), zc - 4.8, zc + 4.8, 1.2, 1.2, 3), yb + 4.0, yb, 0.4)
    block(dark, sh([(38.5, zc + 3.0), (55.5, zc + 3.0), (54.0, zc - 3.0), (40.0, zc - 3.0)], 47.0), yb + 4.05, yb)
    for x in (32.0, 62.0):
        block(conn, ellipse(x + 47.0 * (RX - 1.0), zc, 1.9, 1.9, 12), yb + 3.0, yb)
    # slots 3, 4: SCSI-68 connectors
    for k in (2, 3):
        zc = 159.5 - k * 17.6 - 8.3
        block(conn, rrect(*rxc(10.0, 48.0), zc - 4.2, zc + 4.2, 1.0, 1.0, 3), yb + 5.0, yb, 0.4)
        block(dark, sh([(12.5, zc + 2.6), (45.5, zc + 2.6), (44.0, zc - 2.6), (14.0, zc - 2.6)], 29.0), yb + 5.05, yb)
        for x in (5.0, 53.0):
            block(conn, ellipse(x + 29.0 * (RX - 1.0), zc, 2.1, 2.1, 12), yb + 5.6, yb)
    steel.finish()
    conn.finish()
    dark.finish()


def iec_socket(M, coll, name, cx, cz, female):
    """IEC 60320 C14 inlet / C13 outlet, mounted upright (24 x 30 mm)"""
    bm = new_bm()
    rear_prism(bm, rrect(cx - 12, cx + 12, cz - 15, cz + 15, 2.0, 2.0, 3), YR - 0.6, YR - 3.6, bevel=0.6)
    # keyed recess: upright trapezoid-ish hexagon
    hx, hz = 8.0, 11.5
    rec = [(cx - hx, cz - hz + 3.5), (cx - hx + 3.5, cz - hz), (cx + hx - 3.5, cz - hz), (cx + hx, cz - hz + 3.5),
           (cx + hx, cz + hz), (cx - hx, cz + hz)]
    rear_prism(bm, rec[::-1] if False else rec, YR - 0.55, YR - 0.7)
    ob = mesh_object(name, bm, [M['black']], coll)
    bm = new_bm()
    if female:
        for (dx, dz, w, h) in ((-4.5, 4.0, 1.8, 5.6), (4.5, 4.0, 1.8, 5.6), (0.0, -6.0, 5.6, 1.8)):
            rear_prism(bm, rrect(cx + dx - w / 2, cx + dx + w / 2, cz + dz - h / 2, cz + dz + h / 2, 0.3, 0.3, 2),
                       YR - 0.5, YR - 0.8)
        mesh_object(name + '_Holes', bm, [M['slot']], coll)
    else:
        for (dx, dz, w, h) in ((-4.5, 4.0, 1.4, 5.0), (4.5, 4.0, 1.4, 5.0), (0.0, -6.0, 5.0, 1.4)):
            rear_prism(bm, rrect(cx + dx - w / 2, cx + dx + w / 2, cz + dz - h / 2, cz + dz + h / 2, 0.2, 0.2, 2),
                       YR - 1.5, YR - 9.0)
        mesh_object(name + '_Pins', bm, [M['screw']], coll)
    return ob


def fan_parts(M, coll):
    cx, cz = FAN_C
    y_out = YR + 0.2
    bm = new_bm()
    for (ri, ro) in ((FAN_R - 2.6, FAN_R + 0.8), (28.0, 31.0), (18.0, 21.0)):
        ring_y(bm, cx, cz, y_out - 0.0, y_out - 4.0, ri, ro, 72)
    for k in range(8):
        a = math.radians(22.5 + 45.0 * k)
        ca, sa = math.cos(a), math.sin(a)
        r0, r1, w = 9.0, FAN_R - 1.0, 1.4
        out = [(cx + r0 * ca - w * sa, cz + r0 * sa + w * ca), (cx + r1 * ca - w * sa, cz + r1 * sa + w * ca),
               (cx + r1 * ca + w * sa, cz + r1 * sa - w * ca), (cx + r0 * ca + w * sa, cz + r0 * sa - w * ca)]
        rear_prism(bm, out[::-1], y_out - 0.3, y_out - 3.6)
    rear_prism(bm, ellipse(cx, cz, 10.0, 10.0, 40), y_out - 0.3, y_out - 4.0, bevel=0.8)
    for f in bm.faces:
        f.material_index = 0
    mesh_object('Fan_Grille', bm, [M['blue']], coll)
    # fan behind the grille
    bm = new_bm()
    yb = YR - 9.0
    rear_prism(bm, ellipse(cx, cz, 15.0, 15.0, 40), yb, yb - 12.0, bevel=1.0)
    for k in range(7):
        a0 = math.radians(360.0 / 7 * k)
        blade = []
        for t in np.linspace(0, 1, 6):
            r = 15.0 + (FAN_R - 3.0 - 15.0) * t
            a = a0 + math.radians(32.0 * t)
            blade.append((cx + r * math.cos(a), cz + r * math.sin(a)))
        for t in np.linspace(1, 0, 6):
            r = 15.0 + (FAN_R - 3.0 - 15.0) * t
            a = a0 + math.radians(32.0 * t + 34.0)
            blade.append((cx + r * math.cos(a), cz + r * math.sin(a)))
        rear_prism(bm, blade, yb - 1.0, yb - 2.2)
    mesh_object('Fan_Rotor', bm, [M['fan']], coll)
    bm = new_bm()
    sq = 41.0
    rear_prism(bm, rrect(cx - sq, cx + sq, cz - sq, cz + sq, 4, 4, 4), yb - 12.5, yb - 14.0)
    mesh_object('Fan_Housing_Back', bm, [M['psu']], coll)


# --------------------------------------------------------------------------
# rear print textures: I/O plate and serial label
# --------------------------------------------------------------------------
FONT_U = '/System/Library/Fonts/Supplemental/Arial Unicode.ttf'


def text_cov(w, h, wmm, hmm, items):
    """rasterised text coverage (h, w); items: (text, x mm, y mm (centre), size mm, font, align)"""
    cov = np.zeros((h, w), dtype=np.float32)
    for (body, x, y, size, font, align) in items:
        cu = bpy.data.curves.new(PFX + 'tmp', 'FONT')
        cu.body = body
        cu.size = size
        cu.align_x = align
        cu.align_y = 'CENTER'
        cu.font = bpy.data.fonts.load(font, check_existing=True)
        ob = bpy.data.objects.new(PFX + 'tmp', cu)
        bpy.context.scene.collection.objects.link(ob)
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        bpy.data.objects.remove(ob)
        bpy.data.curves.remove(cu)
        for v in me.vertices:
            v.co.x += x
            v.co.y += y
        if len(me.vertices):
            cov = np.maximum(cov, raster_mesh(me, w, h, 0.0, wmm, 0.0, hmm, ss=3))
        bpy.data.meshes.remove(me)
    return cov


def make_rear_textures():
    T = {}
    # I/O plate (seen from behind): u from the plate's left edge, v up from its bottom
    wmm = PORT_PLATE[1] - PORT_PLATE[0]
    hmm = PORT_PLATE[3] - PORT_PLATE[2]
    ppm = 10
    w, h = int(wmm * ppm), int(hmm * ppm)
    U, V = np.meshgrid((np.arange(w) + 0.5) / ppm, (np.arange(h) + 0.5) / ppm)
    base = np.array([0.66, 0.86, 0.91])
    waves = np.zeros_like(U)
    for k, (sp, amp, lam, ph) in enumerate(((3.2, 1.1, 7.0, 0.0), (3.2, 1.1, 7.0, math.pi))):
        z = V - amp * np.sin(2 * math.pi * U / lam + ph)
        d = np.abs(((z + sp * k / 2) % sp) - sp / 2)
        waves = np.maximum(waves, aa(d - 0.22, 1.0 / ppm))
    rgb = base[None, None, :] * (1 - waves[..., None] * 0.55) + np.array([1, 1, 1]) * waves[..., None] * 0.55
    ink = np.array([0.12, 0.2, 0.26])
    pu = lambda x: PORT_PLATE[1] - x
    pv = lambda z: z - PORT_PLATE[2]
    items = [
        ('Y', pu(rx(66.6)) + 12.5, pv(323.0), 4.2, FONT_B, 'CENTER'),
        ('Y', pu(rx(66.6)) + 12.5, pv(307.5), 4.2, FONT_B, 'CENTER'),
        ('1', pu(rx(66.6)) + 9.0, pv(323.0), 2.2, FONT_B, 'CENTER'),
        ('2', pu(rx(66.6)) + 9.0, pv(307.5), 2.2, FONT_B, 'CENTER'),
        ('↕', pu(rx(69.8)) + 10.0, pv(289.4), 4.0, FONT_U, 'CENTER'),
        ('‹···›', pu(rx(68.6)) + 13.0, pv(271.7), 3.4, FONT_U, 'CENTER'),
        ('☎', pu(rx(34.5)) - 6.0, pv(286.0), 4.0, FONT_U, 'CENTER'),
        ('1', pu(rx(70.4)), pv(248.0), 2.4, FONT_B, 'CENTER'),
        ('2', pu(rx(62.8)), pv(248.0), 2.4, FONT_B, 'CENTER'),
        ('Ψ', pu(rx(62.8)) + 10.5, pv(236.6), 4.0, FONT_U, 'CENTER'),
        ('●', pu(rx(68.6)), pv(212.5), 1.6, FONT_U, 'CENTER'),
        ('◀', pu(rx(55.5)), pv(210.5), 2.0, FONT_U, 'CENTER'),
        ('FC', pu(rx(42.0)), pv(218.0), 5.0, FONT_B, 'CENTER'),
        ('Apple Computer, Inc.', pu(rx(36.0)), pv(262.0), 1.5, FONT, 'CENTER'),
        ('Cupertino, CA', pu(rx(36.0)), pv(259.8), 1.5, FONT, 'CENTER'),
        ('100-240V ~ 50-60Hz', pu(rx(36.0)), pv(255.0), 1.4, FONT, 'CENTER'),
        ('Model No.: M7895', pu(rx(36.0)), pv(252.8), 1.4, FONT, 'CENTER'),
        ('Power Macintosh G3', pu(rx(54.7)), pv(195.5), 2.7, FONT, 'CENTER'),
        ('Assembled in Ireland', pu(rx(54.7)), pv(191.8), 2.5, FONT, 'CENTER'),
        ('© 1999 Apple Computer, Inc.  All rights reserved.', pu(rx(54.7)), pv(181.0), 1.2, FONT, 'CENTER'),
    ]
    cov = text_cov(w, h, wmm, hmm, items)
    # rounded box round the model line
    bx0, bx1, bz0, bz1 = pu(rx(76.0)), pu(rx(33.0)), pv(188.0), pv(199.5)
    dbox = np.maximum(np.maximum(bx0 - U, U - bx1), np.maximum(bz0 - V, V - bz1))
    cov = np.maximum(cov, aa(np.abs(dbox) - 0.12, 1.0 / ppm) * 0.8)
    rgb = rgb * (1 - cov[..., None]) + ink[None, None, :] * cov[..., None]
    T['ioplate'] = save_png('pmg3_io_plate', rgb)

    # serial / config label
    wmm, hmm = LABEL[1] - LABEL[0], LABEL[3] - LABEL[2]
    ppm = 10
    w, h = int(wmm * ppm), int(hmm * ppm)
    U, V = np.meshgrid((np.arange(w) + 0.5) / ppm, (np.arange(h) + 0.5) / ppm)
    rgb = np.ones((h, w, 3)) * np.array([0.90, 0.90, 0.88])
    items = [
        ('05-Apr-1999 10:18:27', 3.0, hmm - 3.4, 2.3, FONT, 'LEFT'),
        ('Serial #  XB9150XQEZ', 3.0, hmm - 7.0, 2.2, FONT, 'LEFT'),
        ('Ethernet id: 0050E4E07C0E', 3.0, hmm - 15.5, 2.1, FONT, 'LEFT'),
        ('400MHz/1M cache/CD-ROM', 3.0, hmm - 19.0, 2.1, FONT, 'LEFT'),
        ('128MB SDRAM/9GB Ultra2 SCSI', 3.0, hmm - 22.5, 2.1, FONT, 'LEFT'),
    ]
    cov = text_cov(w, h, wmm, hmm, items)
    rng = np.random.default_rng(7)
    bars = np.zeros(w)
    x = 3.0
    while x < wmm - 6:
        bw = rng.choice([0.25, 0.25, 0.5, 0.75])
        if rng.random() < 0.55:
            bars[int(x * ppm):int((x + bw) * ppm)] = 1
        x += bw
    band = (V > hmm - 13.5) & (V < hmm - 9.0)
    cov = np.maximum(cov, band * bars[None, :])
    rgb = rgb * (1 - cov[..., None] * 0.92)
    T['label'] = save_png('pmg3_serial_label', rgb)
    return T


# --------------------------------------------------------------------------
# materials
# --------------------------------------------------------------------------
def new_mat(name):
    m = bpy.data.materials.new(PFX + name)
    m.use_nodes = True
    nt = m.node_tree
    return m, nt, nt.nodes['Principled BSDF']


def set_in(b, name, val):
    if name in b.inputs:
        b.inputs[name].default_value = val


def plastic(name, rgb, rough, transmission=0.0, ior=1.586, coat=0.0, sss=0.0, alpha=1.0,
            sss_radius=(0.4, 0.7, 1.0), sss_scale=0.004):
    m, nt, b = new_mat(name)
    set_in(b, 'Base Color', srgb(*rgb))
    set_in(b, 'Roughness', rough)
    set_in(b, 'IOR', ior)
    set_in(b, 'Transmission Weight', transmission)
    set_in(b, 'Coat Weight', coat)
    set_in(b, 'Coat Roughness', 0.05)
    if sss:
        set_in(b, 'Subsurface Weight', sss)
        set_in(b, 'Subsurface Radius', sss_radius)
        set_in(b, 'Subsurface Scale', sss_scale)
    return m


def metal(name, rgb, rough):
    m, nt, b = new_mat(name)
    set_in(b, 'Base Color', srgb(*rgb))
    set_in(b, 'Metallic', 1.0)
    set_in(b, 'Roughness', rough)
    return m


def tex_node(nt, img, uv='UVMap', extension='REPEAT'):
    t = nt.nodes.new('ShaderNodeTexImage')
    t.image = img
    t.extension = extension
    u = nt.nodes.new('ShaderNodeUVMap')
    u.uv_map = uv
    nt.links.new(u.outputs['UV'], t.inputs['Vector'])
    return t


def normal_node(nt, b, img, strength, inp='Normal'):
    t = tex_node(nt, img)
    nm = nt.nodes.new('ShaderNodeNormalMap')
    nm.inputs['Strength'].default_value = strength
    nt.links.new(t.outputs['Color'], nm.inputs['Color'])
    nt.links.new(nm.outputs['Normal'], b.inputs[inp])
    return nm


def textured(name, img, rough, metallic=0.0, normal=None, nstrength=1.0, extension='EXTEND'):
    m, nt, b = new_mat(name)
    t = tex_node(nt, img, extension=extension)
    nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    set_in(b, 'Roughness', rough)
    set_in(b, 'Metallic', metallic)
    if normal is not None:
        normal_node(nt, b, normal, nstrength)
    return m


BLUE = (0, 128, 180)         # between the azure of front.png and the teal of side-angle / rear photos
BLUE_SSS = dict(sss=0.5, sss_radius=(0.2, 0.6, 1.0), sss_scale=0.006)


def make_materials(T):
    M = {}
    M['blue'] = plastic('Blue_Polycarbonate', BLUE, 0.2, coat=0.3, **BLUE_SSS)
    m = plastic('Blue_Ribbed_Door', (0, 115, 172), 0.35, coat=0.15, **BLUE_SSS)   # fine ribs: duller, a shade deeper
    normal_node(m.node_tree, m.node_tree.nodes['Principled BSDF'], T['rib_n'], 0.5)
    M['blue_rib'] = m
    M['blue_dark'] = plastic('Blue_Trim_Dark', (12, 62, 112), 0.25, coat=0.5)
    m = plastic('Ice_Frosted_Print', (255, 255, 255), 0.42, transmission=0.45)
    t = tex_node(m.node_tree, T['g3'], extension='EXTEND')
    m.node_tree.links.new(t.outputs['Color'], m.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
    M['ice_print'] = m
    M['ice'] = plastic('Ice_Frosted', (226, 232, 236), 0.42, transmission=0.45)
    M['ice_clear'] = plastic('Ice_Handle', (236, 240, 242), 0.5, transmission=0.6, sss=0.2, sss_scale=0.01)
    M['ice_logo'] = plastic('Ice_Logo', (236, 240, 244), 0.45, transmission=0.3)
    M['blue_badge'] = plastic('Blue_Badge', (0, 150, 200), 0.15, coat=0.6, sss=0.5, sss_scale=0.004)
    M['interior'] = plastic('Interior_Shadow', (40, 46, 52), 0.6)
    M['bay_dark'] = plastic('Bay_Dark', (10, 16, 26), 0.5)
    M['black'] = plastic('Black_Plastic', (18, 20, 24), 0.4)
    M['slot'] = plastic('Slot_Black', (8, 9, 11), 0.55)
    M['button'] = plastic('Button_Grey', (205, 208, 212), 0.35)
    M['pill'] = plastic('Pill_Grey_Translucent', (176, 184, 192), 0.22, transmission=0.35)
    M['led'] = plastic('LED_Lens', (20, 40, 26), 0.1, transmission=0.4)
    M['grille'] = textured('Speaker_Grille', T['grille'], 0.4, normal=T['grille_n'], nstrength=0.6)
    M['btn_power'] = textured('Button_Power', T['btn_power'], 0.35)
    M['btn_reset'] = textured('Button_Reset', T['btn_reset'], 0.35)
    M['btn_int'] = textured('Button_Interrupt', T['btn_int'], 0.35)
    M['chassis'] = metal('Chassis_Steel', (150, 152, 156), 0.45)
    M['psu'] = plastic('PSU_Dark', (26, 28, 31), 0.55)
    M['fan'] = plastic('Fan_Blades', (34, 36, 40), 0.45)
    M['red'] = plastic('Switch_Red', (196, 30, 26), 0.35)
    M['port_metal'] = metal('Port_Shell', (176, 178, 182), 0.3)
    M['port_insert'] = plastic('Port_Insert', (40, 42, 46), 0.45)
    M['bracket'] = metal('PCI_Bracket', (170, 174, 178), 0.38)
    M['ioplate'] = textured('IO_Plate_Print', T['ioplate'], 0.45)
    M['label'] = textured('Serial_Label', T['label'], 0.35, metallic=0.3)
    M['screw'] = metal('Screw_Steel', (190, 192, 196), 0.28)
    return M


# --------------------------------------------------------------------------
def main():
    sc = reset()
    top = bpy.data.collections.new(PFX + 'PowerMac_G3')
    sc.collection.children.link(top)
    COLL['__top__'] = top
    root = bpy.data.objects.new(PFX + 'PowerMac_G3', None)
    root.empty_display_type = 'PLAIN_AXES'
    root.empty_display_size = 0.05
    top.objects.link(root)
    ROOT_OB[0] = root

    T = make_textures()
    T['g3'] = make_g3_texture()
    T.update(make_rear_textures())
    M = make_materials(T)
    build_frame_data()
    build_frame(False, [M['ice_clear']])
    build_frame(True, [M['ice_clear']])
    frames = [bpy.data.objects[PFX + 'Frame_Front'], bpy.data.objects[PFX + 'Frame_Rear']]
    slots = [slot_cutter(False), slot_cutter(True)]
    for fr, sc_ in zip(frames, slots):
        boolean_cut(fr, [sc_])
        apply_mods(fr)
    for c in slots:
        bpy.data.objects.remove(c, do_unlink=True)
    core = build_core(M['blue'], M['interior'])
    panels = [build_side_panel(+1, [M['ice_print']]), build_side_panel(-1, [M['ice_print']])]
    cuts = [front_details(M, core)]
    cuts += side_details(M, panels, frames, T)
    cuts += rear_details(M, core, T)
    for ob in [core] + panels:
        apply_mods(ob)
    for c in cuts:
        bpy.data.objects.remove(c, do_unlink=True)
    return {'objects': len(top.all_objects),
            'hole_end_top': [round(x, 1) for x in (z_inner_top(0), z_inner_top(60), z_inner_top(80), z_inner_top(90))],
            'seam': [round(seam_depth_at(r[0], r[1]), 1) for r in panel_rows()[::6]]}


RESULT = main()
