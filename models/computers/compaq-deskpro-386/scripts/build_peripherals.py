"""Compaq Enhanced Keyboard + generic 1986 two-button serial mouse - additive build.

Run inside Blender AFTER build.py (and build_monitor.py if wanted):
    exec(open(__file__).read())
Only creates/replaces the 'DP386_Keyboard' and 'DP386_Mouse' collections.
build.py's reset() clears every object, so re-run this after build.py.

Keyboard: spec sheet 19.25 x 1.50 x 8.30 in (489 x 38 x 211 mm), layout/colours from
front_isolated_edit.jpg / front_straight.jpg (101-key enhanced layout).
Mouse: not in the references - an original, generic boxy two-button serial mouse,
its cable plugged into the system unit's serial port (DE-9) at the rear.
"""
import bpy, bmesh, math, os
from mathutils import Vector, Matrix

ROOT = '/Volumes/Extreme Pro/Projects/Virtual iMac/models/computers/compaq-deskpro-386'
TEX = ROOT + '/textures'

_src = open(ROOT + '/scripts/build.py').read().replace('\nRESULT = main()', '\n')
B = {'__file__': ROOT + '/scripts/build.py', '__name__': 'dp386_build_lib'}
exec(compile(_src, B['__file__'], 'exec'), B)
MB, pbr_mat, srgb, PFX, MM = B['MB'], B['pbr_mat'], B['srgb'], B['PFX'], B['MM']
P_CASE = B['P']                     # system-unit frame: x from left, d from bezel front, z up
CASE_W, CASE_D = B['W'], B['D']

# ---------------------------------------------------------------- keyboard frame
U = 19.05
FRONT_M = 12.0                      # plate in front of the space-bar row
REAR_M = 35.3                       # plate behind the function row (badge strip)
FN_GAP = 104.8                      # space-bar row front -> function row front
SIDE_M = 18.1                       # plate either side of the key field
KW = 22.5 * U + 2 * SIDE_M          # 465 mm
KD = FRONT_M + FN_GAP + U + REAR_M  # 171 mm
KB_R = 5.0                          # corner radius of the case in plan
KB_RT = 3.0                         # roll-over radius on the top edge
KB_SKIRT = 8.0                      # top case depth below the top surface (parting line)
KH_F, KH_B = 26.0, 38.0             # top-plate height at front / back
TILT = math.atan((KH_B - KH_F) / KD)
GAP = 35.0                          # keyboard back edge to bezel front
KYF = -CASE_D / 2 - GAP - KD        # world y (mm) of the keyboard's front edge
KX = 0.0                            # world x (mm) of the keyboard's centre


def P_top(x, d, z):
    """Tilted top-plate frame: x across, z = depth from the front edge, d = -height above plate top."""
    h = -d
    ly = z * math.cos(TILT) - h * math.sin(TILT)
    lz = KH_F + z * math.sin(TILT) + h * math.cos(TILT)
    return ((KX + x - KW / 2) * MM, (KYF + ly) * MM, lz * MM)


def P_flat(x, d, z):
    """Desk frame for the keyboard body: d = depth from the front edge, z = height."""
    return ((KX + x - KW / 2) * MM, (KYF + d) * MM, z * MM)


PLATE_T = 6.0


def plate_bottom_z(dep):
    zz = (dep - PLATE_T * math.sin(TILT)) / math.cos(TILT)
    return KH_F + zz * math.sin(TILT) - PLATE_T * math.cos(TILT)


# ---------------------------------------------------------------- mouse frame
ML, MWID = 102.0, 60.0              # 1983-style "green-eye" two-button mouse
MOUSE_X, MOUSE_Y = 330.0, -360.0    # world mm, centre of the mouse footprint


def P_mouse(x, d, z):
    """Mouse frame: x across, d from the front (cable/button end, facing the computer) back to the palm."""
    return ((MOUSE_X + x - MWID / 2) * MM, (MOUSE_Y + ML / 2 - d) * MM, z * MM)


# ---------------------------------------------------------------- housekeeping
def clear_previous():
    for cn in ('Keyboard', 'Mouse'):
        coll = bpy.data.collections.get(PFX + cn)
        if coll:
            for o in list(coll.objects):
                me = o.data
                bpy.data.objects.remove(o, do_unlink=True)
                if me is not None and me.users == 0 and isinstance(me, bpy.types.Mesh):
                    bpy.data.meshes.remove(me)
            bpy.data.collections.remove(coll)
    for sc in list(bpy.data.scenes):
        if sc.name == PFX + 'KeyboardDecalAtlas':
            bpy.data.scenes.remove(sc)


def make_materials():
    M = {}
    M['kb'] = pbr_mat('Keyboard_Plastic', srgb(214, 208, 186), rough=0.5, grain=900, bump=0.55,
                      dirt=0.8, var=0.05, tint=srgb(214, 196, 140), tint_amt=0.25, dust=0.15)
    M['well'] = pbr_mat('Keyboard_Well', srgb(70, 66, 60), rough=0.55, grain=1000, bump=0.4, dirt=0.6)
    M['key_l'] = pbr_mat('Key_Light', srgb(228, 222, 200), rough=0.42, grain=1600, bump=0.25,
                         dirt=0.7, var=0.05, tint=srgb(220, 204, 150), tint_amt=0.25)
    M['key_g'] = pbr_mat('Key_Grey', srgb(170, 166, 152), rough=0.42, grain=1600, bump=0.25,
                         dirt=0.7, var=0.05)
    M['cable'] = pbr_mat('Cable_Black', srgb(22, 22, 22), rough=0.42, grain=1500, bump=0.12,
                         dirt=0.1, var=0.03)
    M['conn'] = pbr_mat('Connector_Grey', srgb(112, 112, 108), rough=0.5, grain=1300, bump=0.3, dirt=0.5)
    M['mouse'] = pbr_mat('Mouse_Plastic', srgb(236, 226, 196), rough=0.5, grain=1200, bump=0.35,
                         dirt=0.6, var=0.04, tint=srgb(226, 208, 160), tint_amt=0.2, dust=0.1)
    M['mbtn'] = pbr_mat('Mouse_Button', srgb(18, 112, 88), rough=0.28, grain=1400, bump=0.2, dirt=0.4)
    M['mslot'] = bpy.data.materials[PFX + 'Interior_Black']
    M['steel'] = bpy.data.materials[PFX + 'Steel_Bright']
    m = bpy.data.materials.get(PFX + 'Keyboard_Decals')
    if m:
        bpy.data.materials.remove(m)
    m = bpy.data.materials.new(PFX + 'Keyboard_Decals')
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    bsdf.inputs['Roughness'].default_value = 0.45
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.name = 'DECALS'
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    nt.links.new(tex.outputs['Alpha'], bsdf.inputs['Alpha'])
    M['decal'] = m
    return M


# ---------------------------------------------------------------- keyboard layout
X0 = SIDE_M                         # left edge of the key field


def row_front(r):
    """Depth of the front edge of key row r (0 = function row, 1 = numbers ... 5 = space)."""
    return FRONT_M + (FN_GAP if r == 0 else (5 - r) * U)


# top heights (front, back) above the plate per row - sculpted profile
ROW_H = {0: (8.4, 8.6), 1: (8.8, 10.0), 2: (8.2, 9.0), 3: (7.8, 8.1), 4: (8.1, 7.9), 5: (8.6, 8.0)}

L, G = 'L', 'G'      # light / grey keycap
KEYS = []            # (id, legend, x_u, row, w_u, h_rows, colour)


def k(id_, leg, x, r, w=1.0, h=1, c=L):
    KEYS.append((id_, leg, x, r, w, h, c))


# function row
k('Esc', 'Esc', 0, 0, c=G)
for i in range(4):
    k('F%d' % (i + 1), 'F%d' % (i + 1), 2 + i, 0)
for i in range(4):
    k('F%d' % (i + 5), 'F%d' % (i + 5), 6.5 + i, 0, c=G)
for i in range(4):
    k('F%d' % (i + 9), 'F%d' % (i + 9), 11 + i, 0)
k('PrintScreen', 'Print\nScrn\n\nSysRq', 15.25, 0, c=G)
k('ScrollLock', 'Scroll\nLock', 16.25, 0, c=G)
k('Pause', 'Pause\n\n\nBreak', 17.25, 0, c=G)
# number row
for i, (sym, dig) in enumerate(zip('~!@#$%^&*()_+', '`1234567890-=')):
    k({'`': 'Grave', '-': 'Minus', '=': 'Equals'}.get(dig, dig), sym + '\n' + dig, i, 1)
k('Backspace', '← Backspace', 13, 1, 2.0, c=G)
k('Insert', 'Insert', 15.25, 1, c=G)
k('Home', 'Home', 16.25, 1, c=G)
k('PageUp', 'Page\nUp', 17.25, 1, c=G)
k('NumLock', 'Num\nLock', 18.5, 1, c=G)
k('NumDivide', '/', 19.5, 1, c=G)
k('NumMultiply', '*', 20.5, 1, c=G)
k('NumMinus', '–', 21.5, 1, c=G)
# QWERTY row
k('Tab', '⇤\nTab ⇥', 0, 2, 1.5, c=G)
for i, ch in enumerate('QWERTYUIOP'):
    k(ch, ch, 1.5 + i, 2)
k('LeftBracket', '{\n[', 11.5, 2)
k('RightBracket', '}\n]', 12.5, 2)
k('Backslash', '|\n\\', 13.5, 2, 1.5)
k('Delete', 'Delete', 15.25, 2, c=G)
k('End', 'End', 16.25, 2, c=G)
k('PageDown', 'Page\nDown', 17.25, 2, c=G)
k('Num7', '7\nHome', 18.5, 2)
k('Num8', '8\n↑', 19.5, 2)
k('Num9', '9\nPg Up', 20.5, 2)
k('NumPlus', '+', 21.5, 2, 1.0, 2, G)
# home row
k('CapsLock', 'Caps Lock', 0, 3, 1.75, c=G)
for i, ch in enumerate('ASDFGHJKL'):
    k(ch, ch, 1.75 + i, 3)
k('Semicolon', ':\n;', 10.75, 3)
k('Quote', '"\n\'', 11.75, 3)
k('Enter', '↵ Enter', 12.75, 3, 2.25, c=G)
k('Num4', '4\n←', 18.5, 3)
k('Num5', '5', 19.5, 3)
k('Num6', '6\n→', 20.5, 3)
# shift row
k('LeftShift', '⇧ Shift', 0, 4, 2.25, c=G)
for i, ch in enumerate('ZXCVBNM'):
    k(ch, ch, 2.25 + i, 4)
k('Comma', '<\n,', 9.25, 4)
k('Period', '>\n.', 10.25, 4)
k('Slash', '?\n/', 11.25, 4)
k('RightShift', '⇧ Shift', 12.25, 4, 2.75, c=G)
k('Up', '↑', 16.25, 4, c=G)
k('Num1', '1\nEnd', 18.5, 4)
k('Num2', '2\n↓', 19.5, 4)
k('Num3', '3\nPg Dn', 20.5, 4)
k('NumEnter', 'Enter', 21.5, 4, 1.0, 2, G)
# bottom row
k('LeftCtrl', 'Ctrl', 0, 5, 1.5, c=G)
k('LeftAlt', 'Alt', 2.5, 5, 1.5, c=G)
k('Space', '', 4, 5, 7.0)
k('RightAlt', 'Alt', 11, 5, 1.5, c=G)
k('RightCtrl', 'Ctrl', 13.5, 5, 1.5, c=G)
k('Left', '←', 15.25, 5, c=G)
k('Down', '↓', 16.25, 5, c=G)
k('Right', '→', 17.25, 5, c=G)
k('Num0', '0\nIns', 18.5, 5, 2.0)
k('NumDecimal', '.\nDel', 20.5, 5)
assert len(KEYS) == 101, len(KEYS)
LED_KEYS = {'CapsLock', 'NumLock', 'ScrollLock'}

# ---------------------------------------------------------------- decal atlas
AW = AH = 2048
CELL = 128
BADGE_RECT = (0, AH - 160, 600, AH)          # 40 x 11 mm badge


def layout_cells():
    cells = {}
    cx, cy = 0, AH - 160 - 16 - CELL
    for kk in KEYS:
        if not kk[1]:
            continue
        w = 2 if kk[4] >= 1.5 else 1
        if cx + w * CELL > AW:
            cx, cy = 0, cy - CELL - 8
        cells[kk[0]] = (cx, cy, cx + w * CELL, cy + CELL, w)
        cx += w * CELL + 8
    return cells


CELLS = layout_cells()


def uv_of(rect):
    x0, y0, x1, y1 = rect[:4]
    return (x0 / AW, y0 / AH, x1 / AW, y1 / AH)


def build_atlas():
    sc = bpy.data.scenes.new(PFX + 'KeyboardDecalAtlas')
    coll = sc.collection
    S = 2.0 / AW
    zc = [0.0]
    mats = {}

    def emat(c):
        c = tuple(round(v, 4) for v in c)
        if c not in mats:
            m = bpy.data.materials.new(PFX + 'katlas_%d' % len(mats))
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
        zc[0] += 0.0005
        return zc[0]

    def poly(pts, c):
        me = bpy.data.meshes.new('p')
        z = nz()
        me.from_pydata([(x * S, y * S, z) for x, y in pts], [], [tuple(range(len(pts)))])
        me.materials.append(emat(c))
        coll.objects.link(bpy.data.objects.new('p', me))

    def rect(x0, y0, x1, y1, c):
        poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], c)

    def disc(cx, cy, r, c, n=32):
        poly([(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)], c)

    def text(body, x, y, size, c, fnt='Arial Unicode.ttf', align='LEFT', shear=0.0, sx=1.0, spacing=1.0,
             bold=None):
        cu = bpy.data.curves.new('t', 'FONT')
        cu.body = body
        p = '/System/Library/Fonts/Supplemental/' + fnt
        if os.path.exists(p):
            cu.font = bpy.data.fonts.load(p, check_existing=True)
        if bold and os.path.exists('/System/Library/Fonts/Supplemental/' + bold):
            # bold face for plain characters; symbols (arrows etc.) stay in the base font,
            # which has the glyphs the bold face lacks
            cu.font_bold = bpy.data.fonts.load('/System/Library/Fonts/Supplemental/' + bold,
                                               check_existing=True)
            for i, ch in enumerate(body):
                if ch != '\n':
                    cu.body_format[i].use_bold = ord(ch) < 128
        cu.size = size * S
        cu.align_x = align
        cu.shear = shear
        cu.space_line = spacing
        cu.materials.append(emat(c))
        ob = bpy.data.objects.new('t', cu)
        ob.location = (x * S, y * S, nz())
        ob.scale = (sx, 1, 1)
        coll.objects.link(ob)
        return ob

    INK = srgb(28, 28, 30)
    PAD = 12
    # legend size per class (px in a 128 px cell); every key of a class gets the same size
    SIZE = {'char': 69.0, 'pair': 62.0, 'fkey': 57.0, 'word': 46.0}
    SPACING = {'char': 0.95, 'pair': 0.82, 'fkey': 0.95, 'word': 0.95, 'dual': 0.95}

    def legend_class(lines):
        if any(not l for l in lines):
            return 'dual'                      # main + front-style legend (Print Scrn / SysRq)
        if len(lines) == 1 and lines[0][:1] == 'F' and lines[0][1:].isdigit() and len(lines[0]) > 1:
            return 'fkey'
        if all(len(l) <= 2 for l in lines):
            return 'char' if len(lines) == 1 else 'pair'
        return 'word'

    vl = sc.view_layers[0]

    def measure(ob):
        vl.update()
        ev = ob.evaluated_get(vl.depsgraph)
        xs = [v[0] for v in ev.bound_box]
        ys = [v[1] for v in ev.bound_box]
        return (max(xs) - min(xs)) / S, (max(ys) - min(ys)) / S

    def place(ob, x0, y1, size, cls):
        ob.data.size = size * S
        ob.data.space_line = SPACING[cls]
        ob.location = ((x0 + PAD) * S, (y1 - PAD - size * 0.78) * S, ob.location.z)

    # key legends (Model-M style: printed at the top-left of the cap), bold
    # ---- solid drawn icons (font arrow glyphs are thin, small and the shift one is hollow)
    def ic_shift(x, b, h):
        w = 0.95 * h
        hy = b + 0.48 * h
        poly([(x + w / 2, b + h), (x + w, hy), (x + w * 0.72, hy), (x + w * 0.72, b),
              (x + w * 0.28, b), (x + w * 0.28, hy), (x, hy)], INK)
        return w

    def ic_arrow(x, b, h, L, right=False):
        cy, hh, hd, t = b + h / 2, 0.44 * h, 0.55 * h, 0.24 * h
        pts = [(0, 0), (hd, hh), (hd, t / 2), (L, t / 2), (L, -t / 2), (hd, -t / 2), (hd, -hh)]
        poly([((x + L - px) if right else (x + px), cy + py) for px, py in pts], INK)
        return L

    def ic_enter(x, b, h):
        w, t, hh, hd = 1.45 * h, 0.24 * h, 0.36 * h, 0.5 * h
        cy = b + hh
        poly([(x, cy), (x + hd, cy + hh), (x + hd, cy + t / 2), (x + w - t, cy + t / 2),
              (x + w - t, b + h), (x + w, b + h), (x + w, cy - t / 2), (x + hd, cy - t / 2),
              (x + hd, cy - hh)], INK)
        return w

    def ic_tab(x, b, h, right=False):
        t, L = 0.2 * h, 1.3 * h
        if right:
            ic_arrow(x, b, h, L, right=True)
            rect(x + L + 0.06 * h, b, x + L + 0.06 * h + t, b + h, INK)
        else:
            rect(x, b, x + t, b + h, INK)
            ic_arrow(x + t + 0.06 * h, b, h, L)
        return L + t + 0.06 * h

    ICON_LEGENDS = {'← Backspace', '⇤\nTab ⇥', '↵ Enter', '⇧ Shift'}
    iconic = []

    items = []
    dual = []
    for kk in KEYS:
        id_, leg = kk[0], kk[1]
        if not leg:
            continue
        x0, y0, x1, y1, w = CELLS[id_]
        if leg in ICON_LEGENDS:
            iconic.append((leg, x0, y0, x1, y1))
            continue
        cls = legend_class(leg.split('\n'))
        if cls == 'dual':
            # main legend at the top, secondary legend anchored to the bottom of the cap
            lines = leg.split('\n')
            top = '\n'.join(lines[:lines.index('')])
            bot = '\n'.join(l for l in lines[lines.index(''):] if l)
            ah = (y1 - y0) - 2 * PAD
            n_top = top.count('\n') + 1
            dual.append((top, bot, x0, y1, y0, ah, n_top))
            continue
        size = SIZE.get(cls, SIZE['word'])
        ob = text(leg, x0 + PAD, y1 - PAD - size * 0.78, size, INK, spacing=SPACING[cls],
                  bold='Arial Bold.ttf')
        aw = (x1 - x0) - 2 * PAD - (24 if id_ in LED_KEYS else 0)
        ah = (y1 - y0) - 2 * PAD
        items.append((ob, cls, size, aw, ah, x0, y1))
        if id_ in LED_KEYS:
            disc(x1 - 22, y1 - 22, 7, srgb(40, 70, 40))

    def fit_k(ob, aw, ah):
        wpx, hpx = measure(ob)
        return min(1.0, aw / wpx if wpx else 1.0, ah / hpx if hpx else 1.0)

    # one shared size per class: the largest that lets every legend of the class fit
    for cls in ('char', 'pair', 'fkey', 'word'):
        grp = [it for it in items if it[1] == cls]
        if not grp:
            continue
        k = min(fit_k(ob, aw, ah) for ob, _, _, aw, ah, _, _ in grp)
        SIZE[cls] *= k
        for ob, _, _, aw, ah, x0, y1 in grp:
            place(ob, x0, y1, SIZE[cls], cls)
    # dual legends use the word size unless the two blocks would collide
    for top, bot, x0, y1, y0, ah, n_top in dual:
        s = min(SIZE['word'], ah / (0.78 + 0.95 * (n_top - 1) + 0.72 + 0.12))
        text(top, x0 + PAD, y1 - PAD - s * 0.78, s, INK, spacing=0.95, bold='Arial Bold.ttf')
        text(bot, x0 + PAD, y0 + PAD + 2, s, INK, spacing=0.95, bold='Arial Bold.ttf')
    # icon + word legends, laid out token by token at the shared word size
    s = SIZE['word']
    h = 0.82 * s                                  # icons a little taller than the caps
    gap = 0.28 * s
    for leg, x0, y0, x1, y1 in iconic:
        avail = (x1 - x0) - 2 * PAD
        if '⇤' in leg:
            # Tab: back-tab over tab in one aligned column, the word beside them
            top = y1 - PAD - s * 0.78
            bot = top - 0.95 * s
            cw = ic_tab(x0 + PAD, top - 0.02 * s, h)
            ic_tab(x0 + PAD, bot - 0.02 * s, h, right=True)
            text('Tab', x0 + PAD + cw + gap, (top + bot) / 2, s, INK, bold='Arial Bold.ttf')
            continue
        for li, line in enumerate(leg.split('\n')):
            base = y1 - PAD - s * 0.78 - li * 0.95 * s
            bi = base - 0.02 * s
            cur = x0 + PAD
            toks = line.split(' ')
            words = ' '.join(tk for tk in toks if tk not in '←⇤⇥↵⇧')
            for tk in toks:
                if tk == '⇧':
                    cur += ic_shift(cur, bi, h) + gap
                elif tk == '↵':
                    cur += ic_enter(cur, bi, h) + gap
                elif tk == '⇤':
                    cur += ic_tab(cur, bi, h) + gap
                elif tk == '⇥':
                    cur += ic_tab(cur, bi, h, right=True) + gap
                elif tk == '←':
                    # long backspace arrow: whatever room the word leaves, within reason
                    tw = measure(text(words, -10000, 0, s, INK, bold='Arial Bold.ttf'))[0] if words else 0
                    L = max(1.3 * h, min(2.6 * h, avail - tw - gap))
                    cur += ic_arrow(cur, bi, h, L) + gap
                else:
                    ob = text(tk, cur, base, s, INK, spacing=0.95, bold='Arial Bold.ttf')
                    cur += measure(ob)[0] + gap
    # drop the measuring helpers parked off-sheet
    for ob in [o for o in coll.objects if o.type == 'FONT' and o.location.x < -1.0]:
        coll.objects.unlink(ob)
    sc['legend_sizes'] = {k: round(v, 1) for k, v in SIZE.items()}
    # COMPAQ badge (orange plate, black italic logotype)
    bx0, by0, bx1, by1 = BADGE_RECT
    rect(bx0, by0, bx1, by1, srgb(150, 70, 40))
    N = 24
    for i in range(N):
        t = i / (N - 1)
        c = (240 - 10 * t, 150 - 45 * t, 100 - 40 * t)
        rect(bx0 + 6 + (bx1 - bx0 - 12) * i / N, by0 + 6, bx0 + 6 + (bx1 - bx0 - 12) * (i + 1) / N + 0.5, by1 - 6, srgb(*c))
    text('COMPAQ', (bx0 + bx1) / 2, by0 + 44, 82, srgb(60, 18, 14), 'Arial Black.ttf', 'CENTER', 0.42, 1.15)
    rect(bx0 + 70, by0 + 28, bx1 - 70, by0 + 34, srgb(60, 18, 14))
    # render
    cam = bpy.data.cameras.new('KAtlasCam')
    cam.type = 'ORTHO'
    cam.ortho_scale = 2.0
    co = bpy.data.objects.new('KAtlasCam', cam)
    co.location = (1.0, 1.0, 5.0)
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
    path = TEX + '/deskpro386_keyboard_decals.png'
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True, scene=sc.name)
    old = bpy.data.images.get('deskpro386_keyboard_decals.png')
    if old:
        bpy.data.images.remove(old)
    return bpy.data.images.load(path)


# ---------------------------------------------------------------- geometry helpers
def cap(mb, x0, x1, z0, z1, hb, hft, hbt, s, f, b, mt):
    """Keycap frustum in the top-plate frame (heights above the plate top)."""
    bot = [mb.vert(x0, -hb, z0), mb.vert(x1, -hb, z0), mb.vert(x1, -hb, z1), mb.vert(x0, -hb, z1)]
    top = [mb.vert(x0 + s, -hft, z0 + f), mb.vert(x1 - s, -hft, z0 + f),
           mb.vert(x1 - s, -hbt, z1 - b), mb.vert(x0 + s, -hbt, z1 - b)]
    mb.face(bot[::-1], mt)
    mb.face(top, mt)
    for i in range(4):
        j = (i + 1) % 4
        mb.face([bot[i], bot[j], top[j], top[i]], mt)


def quad_top(mb, x0, x1, z0, z1, hz, uvr, mt):
    """Decal quad lying on a keycap top; hz(z) gives the height of the top at depth z."""
    i = [mb.vert(x0, -hz(z0), z0), mb.vert(x1, -hz(z0), z0), mb.vert(x1, -hz(z1), z1), mb.vert(x0, -hz(z1), z1)]
    fi = mb.face(i, mt)
    u0, v0, u1, v1 = uvr
    mb.uv[fi] = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def cylx(mb, x0, x1, cd, cz, r, mt, seg=24):
    a = [mb.vert(x0, cd + r * math.cos(2 * math.pi * i / seg), cz + r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
    b = [mb.vert(x1, cd + r * math.cos(2 * math.pi * i / seg), cz + r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
    for i in range(seg):
        j = (i + 1) % seg
        mb.face([a[i], a[j], b[j], b[i]], mt)
    mb.face(a[::-1], mt)
    mb.face(b, mt)


def catmull(pts, n=10):
    P_ = [Vector(p) for p in pts]
    P_ = [P_[0] * 2 - P_[1]] + P_ + [P_[-1] * 2 - P_[-2]]
    out = []
    for i in range(1, len(P_) - 2):
        p0, p1, p2, p3 = P_[i - 1], P_[i], P_[i + 1], P_[i + 2]
        for s in range(n):
            t = s / n
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P_[-2])
    return out


def coil_points(center, coil_r, pitch, ramp):
    """Helix wound round a centre-line polyline (parallel-transport frames)."""
    n = len(center)
    seg = [(center[i + 1] - center[i]).length for i in range(n - 1)]
    total = sum(seg)
    out = []
    s = 0.0
    T_prev = (center[1] - center[0]).normalized()
    N = T_prev.orthogonal().normalized()
    for i in range(n):
        T = (center[min(i + 1, n - 1)] - center[max(i - 1, 0)]).normalized()
        N = (N - T * N.dot(T)).normalized()
        Bv = T.cross(N)
        rr = coil_r * min(1.0, s / ramp, (total - s) / ramp)
        th = 2 * math.pi * s / pitch
        out.append(center[i] + (N * math.cos(th) + Bv * math.sin(th)) * rr)
        if i < n - 1:
            s += seg[i]
    return out


def tube(name, pts_m, radius_m, mt, coll, root, poly=False):
    cu = bpy.data.curves.new(name + '_crv', 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = radius_m
    cu.bevel_resolution = 3
    cu.use_fill_caps = True
    cu.resolution_u = 1 if poly else 10
    if poly:
        sp = cu.splines.new('POLY')
        sp.points.add(len(pts_m) - 1)
        for i, p in enumerate(pts_m):
            sp.points[i].co = (p[0], p[1], p[2], 1.0)
    else:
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
    me.materials.clear()
    me.materials.append(mt)
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(PFX + name, me)
    coll.objects.link(ob)
    ob.parent = root
    ob.location = c
    return ob


def case_pt(x, d, z):
    return Vector(P_CASE(x, d, z))


# ---------------------------------------------------------------- keyboard
def build_keyboard(M, coll, root):
    objs = []
    # ---- body (desk frame) + top plate with the two key wells (tilted frame)
    # Two-part case, rounded in plan: base (small bottom chamfer, parting groove) and a
    # top case whose top edge rolls over and into which the key wells are cut.
    B['P'] = P_flat
    h_top = lambda d: KH_F + d * math.tan(TILT)        # top surface height over plan depth d
    h_part = lambda d: h_top(d) - KB_SKIRT             # parting line

    def outline(i, n=6):
        x0, x1, d0, d1 = i, KW - i, i, KD - i
        r = max(KB_R - i, 0.4)
        pts = []
        for cx, cd, a0 in ((x1 - r, d1 - r, 0), (x0 + r, d1 - r, 90), (x0 + r, d0 + r, 180),
                           (x1 - r, d0 + r, 270)):
            for k in range(n + 1):
                a = math.radians(a0 + 90.0 * k / n)
                pts.append((cx + r * math.cos(a), cd + r * math.sin(a)))
        return pts

    def shell(mb, rings, mt):
        """Stack of plan outlines: rings = [(inset, z(d))]; capped bottom and top."""
        vv = [[mb.vert(x, d, zf(d)) for x, d in outline(i)] for i, zf in rings]
        m_ = len(vv[0])
        for a, b in zip(vv, vv[1:]):
            for k in range(m_):
                j = (k + 1) % m_
                mb.face([a[k], a[j], b[j], b[k]], mt)
        mb.face(vv[0][::-1], mt)
        mb.face(vv[-1], mt)

    bd = MB('KeyboardBody')
    bd.part('Keyboard_Base')
    shell(bd, [(1.5, lambda d: 0.0), (0.0, lambda d: 1.5),
               (0.0, lambda d: h_part(d) - 0.6),
               (0.9, lambda d: h_part(d) - 0.6),             # parting groove
               (0.9, lambda d: h_part(d) + 0.6)], M['kb'])
    objs += bd.finalize(coll, root, 'Keyboard', bevel=0.5)

    tc = MB('KeyboardTopCase')
    tc.part('Keyboard_Top_Bezel')
    rings = [(0.0, lambda d: h_part(d) + 0.6), (0.0, lambda d: h_top(d) - KB_RT)]
    for k in range(1, 7):
        th = math.radians(90.0 * k / 6)
        ins, dz = KB_RT * (1 - math.cos(th)), KB_RT * (1 - math.sin(th))
        rings.append((ins, (lambda dz_: (lambda d: h_top(d) - dz_))(dz)))
    shell(tc, rings, M['kb'])
    top_objs = tc.finalize(coll, root, 'Keyboard', bevel=0, smooth=0)

    # key wells: cut into the top case, dark floor just below the cut
    B['P'] = P_top
    fw = (X0 - 3.0, X0 + 18.25 * U + 3.0, row_front(0) - 3.0, row_front(0) + U + 3.0)
    mw = (X0 - 3.0, X0 + 22.5 * U + 3.0, row_front(5) - 3.0, row_front(1) + U + 3.0)
    cut = MB('KeyboardWellCutters')
    cut.part('Keyboard_Well_Cutter')
    for wx0, wx1, wz0, wz1 in (fw, mw):
        cut.box(wx0, wx1, -6.0, PLATE_T - 0.1, wz0, wz1, M['well'])
    cutters = cut.finalize(coll, root, 'Keyboard', bevel=0, smooth=0)
    bpy.context.view_layer.update()
    for ob in top_objs:
        for c_ in cutters:
            mod = ob.modifiers.new('Well', 'BOOLEAN')
            mod.operation = 'DIFFERENCE'
            mod.solver = 'EXACT'
            mod.object = c_
        mod = ob.modifiers.new('Edge', 'BEVEL')
        mod.width = 0.7 * MM
        mod.segments = 2
        mod.limit_method = 'ANGLE'
        mod.angle_limit = math.radians(40)
        mod.use_clamp_overlap = True
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        old = ob.data
        ob.modifiers.clear()
        ob.data = me
        bpy.data.meshes.remove(old)
        me.name = ob.name
        for p in me.polygons:
            p.use_smooth = True
        me.set_sharp_from_angle(angle=math.radians(35))
    for c_ in cutters:
        me = c_.data
        bpy.data.objects.remove(c_, do_unlink=True)
        bpy.data.meshes.remove(me)
    objs += top_objs
    tp = MB('KeyboardTop')
    tp.part('Keyboard_Key_Wells')
    for wx0, wx1, wz0, wz1 in (fw, mw):
        tp.box(wx0, wx1, PLATE_T - 0.4, PLATE_T, wz0, wz1, M['well'])
    objs += tp.finalize(coll, root, 'Keyboard', bevel=0.9)

    # ---- keycaps (one object per key, legend joined in)
    caps = MB('KeyboardKeys')
    legs = MB('KeyboardLegends')
    legs.part('Keyboard_Badge')
    bz1 = KD - 8.0
    hz0 = lambda z: 0.05
    quad_top(legs, X0 + 1.0, X0 + 41.0, bz1 - 11.0, bz1, hz0, uv_of(BADGE_RECT), M['decal'])
    HB = PLATE_T - 2.0                       # cap skirts stop 2 mm above the well floor
    for id_, leg, xu, r, w, hr, col in KEYS:
        name = 'Key_' + id_
        x0 = X0 + xu * U + 0.5
        x1 = X0 + (xu + w) * U - 0.5
        z0 = row_front(r + hr - 1) + 0.5
        z1 = row_front(r) + U - 0.5
        hft, hbt = ROW_H[r + hr - 1][0], ROW_H[r][1]
        s_, f_, b_ = 2.6, 3.0, 1.6
        caps.part(name)
        cap(caps, x0, x1, z0, z1, -HB, hft, hbt, s_, f_, b_, M['key_g' if col == G else 'key_l'])
        if leg:
            tz0, tz1 = z0 + f_, z1 - b_
            tx0, tx1 = x0 + s_, x1 - s_
            hz = (lambda a, b_h, za, zb: (lambda z: a + (b_h - a) * (z - za) / (zb - za) + 0.05))(hft, hbt, tz0, tz1)
            asp = CELLS[id_][4]
            Lq = tz1 - tz0 - 0.6
            qw = min(tx1 - tx0 - 0.6, asp * Lq)
            qh = qw / asp
            legs.part(name + '_Legend')
            quad_top(legs, tx0 + 0.3, tx0 + 0.3 + qw, tz1 - 0.3 - qh, tz1 - 0.3, hz, uv_of(CELLS[id_]), M['decal'])
    key_objs = caps.finalize(coll, root, 'Keyboard', bevel=0.7)
    leg_objs = legs.finalize(coll, root, 'KeyboardDecal', bevel=0, recalc=False, smooth=0)
    # join each legend into its keycap so a key moves as one object
    by_name = {o.name: o for o in key_objs}
    for lo in list(leg_objs):
        if lo.name.endswith('_Legend'):
            ko = by_name[lo.name[:-len('_Legend')]]
            with bpy.context.temp_override(active_object=ko, selected_editable_objects=[ko, lo],
                                           selected_objects=[ko, lo]):
                bpy.ops.object.join()
            leg_objs.remove(lo)
    objs += key_objs + leg_objs

    # ---- coiled cable into the system unit's front keyboard socket (case x 44, z 58.5)
    B['P'] = P_CASE
    pl = MB('KeyboardPlug')
    pl.part('Keyboard_Cable_Plug')
    pl.cyl(44.0, 58.5, 7.6, -6.0, 17.3, M['cable'], seg=32)
    pl.cyl(44.0, 58.5, 4.6, -16.0, -6.0, M['cable'], seg=24)
    objs += pl.finalize(coll, root, 'Keyboard', bevel=0.6)
    ctrl = [(44, -16, 58.5), (44, -20, 52), (44, -21, 36), (44, -20, 18), (42, -18, 6.5),
            (30, -17, 6.5), (18, -22, 6.5), (26, -28, 6.5), (50, -29, 8), (64, -30, 11.5)]
    centre = catmull([case_pt(*p) for p in ctrl], 24)
    coil = coil_points(centre, 4.5 * MM, 3.4 * MM, 8.0 * MM)
    exit_pt = Vector(P_flat(60.0, KD, 12.0))
    coil = [case_pt(44, -16, 58.5)] + coil + [exit_pt + Vector((0, 0.004, 0)), exit_pt]
    objs.append(tube('Keyboard_Cable', coil, 1.45 * MM, M['cable'], coll, root, poly=True))
    return objs


# ---------------------------------------------------------------- mouse
# Faceted wedge body: steep flat front face (carrying the two buttons) running almost
# down to the base, flat top with big chamfers down the sides, short sloped tail.
# the front plane passes just below the base at d = 0, so the button face runs straight
# down into the base (no front band)
MS_FRONT_H, MS_TOP_H, MS_TAIL_H = -1.0, 40.0, 30.0
MS_D_BAND, MS_D_TOP, MS_D_TAIL = 0.0, 30.0, 84.0
MS_TZ, MS_TX = 17.0, 13.0  # the single side chamfer: height and inset (top flat 34 mm wide)
MS_R_BODY, MS_R_BASE = 6.0, 1.2   # roll-over radius on the shell edges / round the base


def mouse_section():
    """Constant cross-section (x, z): vertical sides, one chamfer each side, flat top."""
    hw, h = MWID / 2, MS_TOP_H
    return [(-hw, 0.0), (hw, 0.0), (hw, h - MS_TZ), (hw - MS_TX, h), (-hw + MS_TX, h), (-hw, h - MS_TZ)]


def cut_plane(bm, ob, a, b, outside, cx):
    """Slice bm (object-local) by the plane through the x-parallel line (d,z) a->b, drop the
    side containing the (d,z) point `outside`, and cap the cut."""
    inv = ob.matrix_world.inverted()
    L = lambda d, z, dx=0.0: inv @ Vector(P_mouse(cx + dx, d, z))
    p1, p2, px = L(*a), L(*b), L(a[0], a[1], 1.0)
    nrm = (p2 - p1).cross(px - p1).normalized()
    if (L(*outside) - p1).dot(nrm) < 0:
        nrm = -nrm
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=p1, plane_no=nrm, clear_outer=True)
    edges = [e for e in bm.edges if e.is_boundary]
    bmesh.ops.holes_fill(bm, edges=edges, sides=0)


def front_face_frame():
    """Origin, slope direction and outward normal of the button face, in (d, z)."""
    t = Vector((MS_D_TOP - MS_D_BAND, MS_TOP_H - MS_FRONT_H))
    L = t.length
    t /= L
    n = Vector((-t.y, t.x))           # points forward (-d) and up
    return Vector((MS_D_BAND, MS_FRONT_H)), t, n, L


def pill(cu, s0, s1, r, seg=10):
    """Pill outline in face coords (u across, s up the slope)."""
    pts = []
    for i in range(seg + 1):
        a = math.pi + math.pi * i / seg
        pts.append((cu + r * math.cos(a), s0 + r + r * math.sin(a)))
    for i in range(seg + 1):
        a = math.pi * i / seg
        pts.append((cu + r * math.cos(a), s1 - r + r * math.sin(a)))
    return pts


def build_mouse(M, coll, root):
    objs = []
    B['P'] = P_mouse
    cx = MWID / 2
    bd = MB('MouseBody')
    bd.part('Mouse_Body')
    # one prism the full length, then the front button face and the tail are planar cuts,
    # so each side keeps a single chamfer plane like the real moulding
    rings = [[bd.vert(cx + x, d, z) for x, z in mouse_section()] for d in (0.0, ML)]
    a, b = rings
    for i in range(len(a)):
        j = (i + 1) % len(a)
        bd.face([a[i], a[j], b[j], b[i]], M['mouse'])
    bd.face(a, M['mouse'])
    bd.face(b[::-1], M['mouse'])
    body = bd.finalize(coll, root, 'Mouse', bevel=0, smooth=0)
    bpy.context.view_layer.update()          # matrix_world is needed for the cut planes
    for ob in body:
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        cut_plane(bm, ob, (MS_D_BAND, MS_FRONT_H), (MS_D_TOP, MS_TOP_H), (0.0, MS_TOP_H), cx)
        cut_plane(bm, ob, (MS_D_TAIL, MS_TOP_H), (ML, MS_TAIL_H), (ML, MS_TOP_H), cx)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        # big roll-over on every shell edge, but not round the base (that gets a small one)
        bw = bm.edges.layers.float.new('bevel_weight_edge')
        mw = ob.matrix_world
        for e in bm.edges:
            on_base = all((mw @ v.co).z < 0.1 * MM for v in e.verts)
            e[bw] = 0.0 if on_base else 1.0
        bm.to_mesh(ob.data)
        bm.free()
    # the real shell is soft: round every facet edge generously, then bake the bevel in
    for ob in body:
        mod = ob.modifiers.new('Round', 'BEVEL')
        mod.width = MS_R_BODY * MM
        mod.segments = 8
        mod.limit_method = 'WEIGHT'
        mod.use_clamp_overlap = True
        mod = ob.modifiers.new('RoundBase', 'BEVEL')
        mod.width = MS_R_BASE * MM
        mod.segments = 5
        mod.limit_method = 'ANGLE'
        mod.angle_limit = math.radians(30)
        mod.harden_normals = True          # flat faces stay flat, the roll-overs shade smooth
        mod.use_clamp_overlap = True
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        old = ob.data
        ob.modifiers.clear()
        ob.data = me
        bpy.data.meshes.remove(old)
        me.name = ob.name
        for p in me.polygons:
            p.use_smooth = True
        for e in me.edges:
            e.use_edge_sharp = False
    objs += body
    m = MB('Mouse')

    # two green pill buttons up the front face, each in a dark slot
    O, t, n, L = front_face_frame()

    def fv(mb, u, s, w):
        p = O + t * s + n * w
        return mb.vert(cx + u, p.x, p.y)

    BS0, BS1, BR = 13.0, 39.0, 5.4
    for name, cu in (('Mouse_Button_Left', -10.5), ('Mouse_Button_Right', 10.5)):
        m.part(name + '_Slot')
        sl = pill(cu, BS0 - 1.3, BS1 + 1.3, BR + 1.3)
        m.face([fv(m, u, s, 0.06) for u, s in sl], M['mslot'])
        m.part(name)
        out = pill(cu, BS0, BS1, BR)
        top = pill(cu, BS0 + 1.0, BS1 - 1.0, BR - 1.0)
        rr = [[fv(m, u, s, w) for u, s in pts] for pts, w in ((out, -1.5), (out, 2.6), (top, 3.6))]
        k = len(out)
        for a, b in zip(rr, rr[1:]):
            for i in range(k):
                j = (i + 1) % k
                m.face([a[i], a[j], b[j], b[i]], M['mbtn'])
        m.face(rr[0][::-1], M['mbtn'])
        m.face(rr[-1], M['mbtn'])
    # cable grommet at the foot of the front face
    m.part('Mouse_Cable_Boot')
    m.cyl(cx, 4.5, 2.6, 1.5, 8.0, M['cable'], seg=24)
    objs += m.finalize(coll, root, 'Mouse', bevel=0.5, smooth=20)

    # ---- DE-9 plug on the system unit's serial port (slot 7, upper connector)
    B['P'] = P_CASE
    ux = CASE_W - (268.6 + 1 * 20.32 + 9.15)          # serial port centre x in the case frame
    pz = (95.5 + 126.3) / 2
    c = MB('MousePlug')
    c.part('Mouse_Serial_Plug_Shell')
    c.box(ux - 4.9, ux + 4.9, 416.4, 419.5, pz - 9.6, pz + 9.6, M['steel'])
    c.part('Mouse_Serial_Plug_Flange')
    c.box(ux - 0.5, ux + 0.5, 419.5, 421.5, pz - 15.4, pz + 15.4, M['steel'])
    # flat cream slab hood (open sides show the flange), stepped lid at the cable end
    c.part('Mouse_Serial_Plug_Hood')
    c.box(ux - 6.5, ux + 6.5, 421.5, 452.0, pz - 19.5, pz + 19.5, M['mouse'])
    c.box(ux - 6.5, ux + 6.5, 419.5, 421.5, pz - 19.5, pz - 15.9, M['mouse'])
    c.box(ux - 6.5, ux + 6.5, 419.5, 421.5, pz + 15.9, pz + 19.5, M['mouse'])
    c.part('Mouse_Serial_Plug_Lid')
    c.box(ux - 7.3, ux + 7.3, 443.0, 452.6, pz - 19.9, pz + 19.9, M['mouse'])
    objs += c.finalize(coll, root, 'Mouse', bevel=0.4)
    # cable: hood -> down behind the case -> round the right side -> mouse front
    ctrl = [(ux, 452.4, pz), (ux, 462, pz - 4), (ux + 0.6, 470, pz - 23), (ux + 3, 474, 50), (ux + 15, 474, 14),
            (ux + 45, 470, 2.2), (330, 468, 2.2), (450, 462, 2.2), (515, 440, 2.2), (528, 360, 2.2),
            (540, 180, 2.2), (560, 20, 2.2)]
    mfront = Vector(P_mouse(cx, 1.5, 4.5))
    pts = [case_pt(*p) for p in ctrl] + [mfront + Vector((0, 0.05, -0.0023)), mfront + Vector((0, 0.012, -0.0006)), mfront]
    objs.append(tube('Mouse_Cable', pts, 1.9 * MM, M['cable'], coll, root))
    return objs


def make_root(coll, name):
    r = bpy.data.objects.new(PFX + name, None)
    r.empty_display_type = 'PLAIN_AXES'
    r.empty_display_size = 0.05
    coll.objects.link(r)
    return r


def reroot(root, objs, L):
    root.location = L
    for o in objs:
        o.location = o.location - L


def main():
    clear_previous()
    scene = [s_ for s_ in bpy.data.scenes if not s_.name.endswith('DecalAtlas')][0]
    M = make_materials()
    M['decal'].node_tree.nodes['DECALS'].image = build_atlas()
    kc = bpy.data.collections.new(PFX + 'Keyboard')
    mc = bpy.data.collections.new(PFX + 'Mouse')
    scene.collection.children.link(kc)
    scene.collection.children.link(mc)
    kr = make_root(kc, 'Keyboard')
    mr = make_root(mc, 'Mouse')
    kobjs = build_keyboard(M, kc, kr)
    mobjs = build_mouse(M, mc, mr)
    B['P'] = P_CASE
    reroot(kr, kobjs, Vector(((KX) * MM, (KYF + KD / 2) * MM, 0.0)))
    reroot(mr, mobjs, Vector((MOUSE_X * MM, MOUSE_Y * MM, 0.0)))
    # Joined meshes come out with no active/render UV map, so Cycles samples the
    # legend atlas at the wrong coordinates (opaque blocks); flag it explicitly.
    for o in kobjs + mobjs:
        if o.type == 'MESH' and o.data.uv_layers:
            uv = o.data.uv_layers[0]
            o.data.uv_layers.active = uv
            uv.active_render = True
    return {'keyboard_parts': len(kobjs), 'mouse_parts': len(mobjs),
            'mouse': sorted(o.name for o in mobjs),
            'keyboard_nonkeys': sorted(o.name for o in kobjs if not o.name.startswith(PFX + 'Key_'))}


RESULT = main()
