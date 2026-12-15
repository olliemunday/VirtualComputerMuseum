"""Write the clean logo SVGs used by build_finish.py into reference/logos/.

Run once (headless):  blender -b --factory-startup --python scripts/make_logo_svgs.py

- indigo2_logo_1993.svg       : copy of Commons "SGI Indigo2 logo.svg" (SGI 1993, public domain).
- siliconGraphics_wordmark.svg: the "SiliconGraphics" line only, re-written as absolute cubic
                                paths from reference/silicon-graphics-logo-svg-vector.svg (the
                                "Computer Systems" line is dropped).  Two <path>s: Silicon, Graphics.
- sgi_cube_badge.svg          : the SGI cube badge, authored here as geometry traced by eye from
                                the Rules666 front photo badge and the enwiki cube: six rounded
                                triangular tube rings filling a pointy-top hexagon (C, H_i, H_i+1),
                                separated by thin gaps.  Even-odd fill (outer ring + inner hole).
"""
import bpy, os, math, shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF = os.path.join(ROOT, 'reference')
OUT = os.path.join(REF, 'logos')
os.makedirs(OUT, exist_ok=True)

# 1. era-correct Indigo2 script mark (public domain)
shutil.copyfile(os.path.join(REF, 'SGI_Indigo2_logo.svg'), os.path.join(OUT, 'indigo2_logo_1993.svg'))

# 2. SiliconGraphics wordmark: import, keep the top line, write absolute cubic paths
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_curve.svg(filepath=os.path.join(REF, 'silicon-graphics-logo-svg-vector.svg'))
cu = max((o for o in bpy.data.objects if o.type == 'CURVE'), key=lambda o: len(o.data.splines)).data
sp = [s for s in cu.splines if min(p.co.y for p in s.bezier_points) > 0.315]      # top line only
allx = [p.co.x for s in sp for p in s.bezier_points]; ally = [p.co.y for s in sp for p in s.bezier_points]
x0, y1 = min(allx), max(ally)
K = 1000.0 / 0.282222   # back to ~SVG px (importer: 90 dpi)
def P(v): return '%.3f %.3f' % ((v.x - x0) * K, (y1 - v.y) * K)
def path_d(splines):
    d = []
    for s in splines:
        b = s.bezier_points; n = len(b)
        seg = ['M ' + P(b[0].co)]
        for i in range(n):
            j = (i + 1) % n
            seg.append('C %s %s %s' % (P(b[i].handle_right), P(b[j].handle_left), P(b[j].co)))
        d.append(' '.join(seg) + ' Z')
    return ' '.join(d)
split_x = 0.428                       # gap between "n" and "G"
sil = [s for s in sp if max(p.co.x for p in s.bezier_points) < split_x]
gra = [s for s in sp if max(p.co.x for p in s.bezier_points) >= split_x]
W = (max(allx) - x0) * K; H = (y1 - min(ally)) * K
with open(os.path.join(OUT, 'siliconGraphics_wordmark.svg'), 'w') as f:
    f.write('<?xml version="1.0" encoding="UTF-8"?>\n')
    f.write('<!-- "SiliconGraphics" wordmark (Silicon Graphics, Inc. trademark; museum display use only).\n'
            '     Re-written from reference/silicon-graphics-logo-svg-vector.svg by scripts/make_logo_svgs.py -->\n')
    f.write('<svg xmlns="http://www.w3.org/2000/svg" width="%.2f" height="%.2f" viewBox="0 0 %.2f %.2f">\n' % (W, H, W, H))
    f.write(' <path id="silicon" fill="#000" fill-rule="evenodd" d="%s"/>\n' % path_d(sil))
    f.write(' <path id="graphics" fill="#000" fill-rule="evenodd" d="%s"/>\n' % path_d(gra))
    f.write('</svg>\n')

# 3. cube badge: six rounded triangular rings in a pointy-top hexagon (R = 100)
R, GAP, TUBE, RO, RI = 100.0, 2.5, 14.0, 6.0, 2.0
CX = CY = 110.0
def H(i):
    a = math.radians(90 + 60 * i)
    return (R * math.cos(a), R * math.sin(a))
def rounded_tri(tri, f, rc, n=3):
    """triangle scaled by f about its incentre, corners rounded with radius rc."""
    ix = sum(p[0] for p in tri) / 3; iy = sum(p[1] for p in tri) / 3
    T = [(ix + (p[0] - ix) * f, iy + (p[1] - iy) * f) for p in tri]
    pts = []
    for k in range(3):
        p, a, b = T[k], T[k - 1], T[(k + 1) % 3]
        # arc centre: toward the incentre by rc / sin(30 deg)
        dx, dy = ix - p[0], iy - p[1]; L = math.hypot(dx, dy)
        c = (p[0] + dx / L * 2 * rc, p[1] + dy / L * 2 * rc)
        # tangent points: feet of the perpendiculars from c onto the two edges
        def foot(q):
            ex, ey = q[0] - p[0], q[1] - p[1]; el = math.hypot(ex, ey); ex, ey = ex / el, ey / el
            t = (c[0] - p[0]) * ex + (c[1] - p[1]) * ey
            return (p[0] + ex * t, p[1] + ey * t)
        fa, fb = foot(a), foot(b)
        a0 = math.atan2(fa[1] - c[1], fa[0] - c[0]); a1 = math.atan2(fb[1] - c[1], fb[0] - c[0])
        while a1 - a0 > math.pi: a1 -= 2 * math.pi
        while a0 - a1 > math.pi: a1 += 2 * math.pi
        for s in range(n + 1):
            t = a0 + (a1 - a0) * s / n
            pts.append((c[0] + rc * math.cos(t), c[1] + rc * math.sin(t)))
    return pts
r_in = R / (2 * math.sqrt(3))                  # inradius of each (equilateral) sixth
f_out = (r_in - GAP) / r_in
f_in = (r_in - GAP - TUBE) / r_in
paths = []
for i in range(6):
    tri = [(0.0, 0.0), H(i), H(i + 1)]
    o = rounded_tri(tri, f_out, RO); n = rounded_tri(tri, f_in, RI)[::-1]
    fmt = lambda q: '%.3f %.3f' % (CX + q[0], CY - q[1])
    paths.append('M ' + ' L '.join(fmt(q) for q in o) + ' Z M ' + ' L '.join(fmt(q) for q in n) + ' Z')
with open(os.path.join(OUT, 'sgi_cube_badge.svg'), 'w') as f:
    f.write('<?xml version="1.0" encoding="UTF-8"?>\n')
    f.write('<!-- SGI cube badge (Silicon Graphics, Inc. trademark; museum display use only).\n'
            '     Authored by scripts/make_logo_svgs.py: geometry traced by eye from the badge in\n'
            '     commons_SGI_Indigo2_Front.jpg (Rules666, CC BY-SA 4.0). Not the 1999 logo. -->\n')
    f.write('<svg xmlns="http://www.w3.org/2000/svg" width="220" height="220" viewBox="0 0 220 220">\n')
    for k, d in enumerate(paths):
        f.write(' <path id="ring%d" fill="#000" fill-rule="evenodd" d="%s"/>\n' % (k, d))
    f.write('</svg>\n')
print('LOGOS written to', OUT, 'silicon splines', len(sil), 'graphics splines', len(gra))
