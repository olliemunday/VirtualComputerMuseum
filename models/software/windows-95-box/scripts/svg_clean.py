"""Rewrite SVG path data to absolute M/L/C/Z (handles m l h v c s z, implicit repeats). Usage: in.svg out.svg"""
import re, sys
NUM = r'[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?'
def conv(d):
    toks = re.findall(r'[MmLlHhVvCcSsZz]|' + NUM, d)
    i, out = 0, []
    cx = cy = sx = sy = 0.0; lc = None; cmd = None
    def f(v): return ('%.4f' % v).rstrip('0').rstrip('.')
    while i < len(toks):
        if re.match(r'[A-Za-z]', toks[i]): cmd = toks[i]; i += 1
        rel = cmd.islower(); c = cmd.upper()
        def n(k): 
            nonlocal i
            v = [float(x) for x in toks[i:i + k]]; i += k; return v
        if c == 'Z':
            out.append('Z'); cx, cy = sx, sy; lc = None; continue
        if c == 'M':
            x, y = n(2)
            if rel: x += cx; y += cy
            out.append('M%s %s' % (f(x), f(y))); cx, cy = sx, sy = x, y; lc = None
            cmd = 'l' if rel else 'L'; continue
        if c in 'LHV':
            if c == 'L': x, y = n(2); x, y = (x + cx, y + cy) if rel else (x, y)
            elif c == 'H': (x,) = n(1); x = x + cx if rel else x; y = cy
            else: (y,) = n(1); y = y + cy if rel else y; x = cx
            out.append('L%s %s' % (f(x), f(y))); cx, cy = x, y; lc = None; continue
        if c == 'C':
            a = n(6)
            if rel: a = [a[k] + (cx if k % 2 == 0 else cy) for k in range(6)]
        elif c == 'S':
            b = n(4)
            if rel: b = [b[k] + (cx if k % 2 == 0 else cy) for k in range(4)]
            x1, y1 = (2 * cx - lc[0], 2 * cy - lc[1]) if lc else (cx, cy)
            a = [x1, y1] + b
        out.append('C' + ' '.join(f(v) for v in a)); cx, cy = a[4], a[5]; lc = (a[2], a[3])
    return ' '.join(close_subpaths(out))
def close_subpaths(ops, eps=1.0):
    """Blender's SVG fill breaks when an outline ends a hair off its start: snap it shut and close it."""
    res, start, sub = [], None, []
    def flush():
        if not sub: return
        if sub[-1] == 'Z': sub.pop()
        x0, y0 = map(float, sub[0][1:].split())
        last = sub[-1][1:].split()
        lx, ly = float(last[-2]), float(last[-1])
        if len(sub) > 1 and abs(lx - x0) < eps and abs(ly - y0) < eps:
            if sub[-1][0] == 'L': sub.pop()
            else: last[-2], last[-1] = sub[0][1:].split(); sub[-1] = sub[-1][0] + ' '.join(last)
        res.extend(sub + ['Z']); sub.clear()
    for o in ops:
        if o[0] == 'M': flush()
        sub.append(o)
    flush()
    return res
src = open(sys.argv[1]).read()
open(sys.argv[2], 'w').write(re.sub(r' d="([^"]*)"', lambda m: ' d="%s"' % conv(m.group(1)), src))
