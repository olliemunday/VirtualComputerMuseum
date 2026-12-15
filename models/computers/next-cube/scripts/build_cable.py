"""NeXT cables - additive build:
  * monitor cable (MegaPixel Display <-> Cube 'Monitor' port)
  * coiled keyboard cord (keyboard rear <-> monitor keyboard port)

Run inside Blender AFTER build.py, build_monitor.py and build_keyboard.py:  exec(open(__file__).read())
Only creates/replaces the 'NeXT_Cables' collection.  The plug positions are read from
the port objects in the scene (NeXT_Monitor_Port_Video_DB19, NeXT_Port_Monitor_DB19),
so the cable follows the Cube / Monitor if they move.

From the rear photo: a D-sub hood on each end with its cable leaving the bottom of the
hood through a strain relief, a ferrite bead on the drop behind the monitor, and the
cable lying on the desk behind the two machines.
"""
import bpy, bmesh, math
from mathutils import Matrix, Vector

ROOT = '/Volumes/Extreme Pro/Projects/Virtual iMac/models/computers/next-cube'

_src = open(ROOT + '/scripts/build.py').read().replace('\nRESULT = main()', '\n')
B = {'__file__': ROOT + '/scripts/build.py', '__name__': 'nextcube_build_lib'}
exec(compile(_src, B['__file__'], 'exec'), B)
MB0, PFX, MM, S, plain_mat = B['MB'], B['PFX'], B['MM'], B['S'], B['plain_mat']

CR = 3.6            # cable radius (mm)


class CB(MB0):
    """MB taking world-space mm (x, y, z) instead of the Cube build frame."""

    @staticmethod
    def b(x, y, z):
        return x + S / 2, y + S / 2, z

    def box(self, x0, x1, y0, y1, z0, z1, bev=0.0, seg=2):
        a, b = self.b(x0, y0, z0), self.b(x1, y1, z1)
        return MB0.box(self, a[0], b[0], a[1], b[1], a[2], b[2], bev, seg)

    def cyl_y(self, x, z, y0, y1, r, n=24, r2=None):
        a = self.b(x, y0, z)
        return MB0.cyl(self, a[0], a[2], a[1], a[1] + (y1 - y0), r, n, r2)

    def cyl_z(self, x, y, z0, z1, r, n=24, r2=None):
        """Cone along z: radius r at z1 (top), r2 at z0 (bottom)."""
        before = set(self.bm.faces)
        bx, by, _ = self.b(x, y, 0)
        bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=n,
                              radius1=r if r2 is None else r2, radius2=r, depth=z1 - z0,
                              matrix=Matrix.Translation((bx, by, (z0 + z1) / 2)))
        self._tag(before)
        return self


def port_box(name):
    ob = bpy.data.objects.get(PFX + name)
    if ob is None:
        raise RuntimeError('missing %s%s - run build.py and build_monitor.py first' % (PFX, name))
    pts = [ob.matrix_world @ Vector(c) / MM for c in ob.bound_box]
    return (Vector([min(p[i] for p in pts) for i in range(3)]),
            Vector([max(p[i] for p in pts) for i in range(3)]))


def curve_eval(name, pts, radius, poly=False, bevel_res=4, res_u=14):
    """Evaluate a curve through pts (world mm) to a mesh: a tube of `radius` (mm), or
    with radius 0 just the centre polyline.  Smooth Bezier unless poly=True."""
    cu = bpy.data.curves.new(PFX + name + '_tmp', 'CURVE')
    cu.dimensions = '3D'
    cu.resolution_u = res_u
    cu.bevel_depth = radius * MM
    cu.bevel_resolution = bevel_res
    cu.use_fill_caps = radius > 0
    if poly:
        sp = cu.splines.new('POLY')
        sp.points.add(len(pts) - 1)
        for pt, p in zip(sp.points, pts):
            pt.co = (*(Vector(p) * MM), 1.0)
    else:
        sp = cu.splines.new('BEZIER')
        sp.bezier_points.add(len(pts) - 1)
        for bp, p in zip(sp.bezier_points, pts):
            bp.co = Vector(p) * MM
            bp.handle_left_type = bp.handle_right_type = 'AUTO'
    tmp = bpy.data.objects.new(PFX + name + '_tmp', cu)
    bpy.context.scene.collection.objects.link(tmp)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmp, do_unlink=True)
    bpy.data.curves.remove(cu)
    return me


def cable_mesh(name, pts, mat, radius=CR, poly=False, bevel_res=4):
    """Round cable through pts (world mm), converted to a mesh object."""
    me = curve_eval(name, pts, radius, poly, bevel_res)
    me.name = PFX + name
    me.materials.clear()
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(PFX + name, me)
    MB0.coll.objects.link(ob)
    ob.parent = MB0.root
    return ob


def coiled(pts, coil_z, R=4.5, pitch=5.5, seg=12, ramp=14.0):
    """Centre line of a coiled cord: a smooth path through pts (world mm) wound into a
    helix of radius R wherever the path lies on the desk (z <= coil_z + 0.5), with the
    coil radius ramping in and out over `ramp` mm.  Parallel-transport frames keep the
    coils from twisting."""
    me = curve_eval('coil_path', pts, 0.0, res_u=48)
    P = [Vector(v.co) / MM for v in me.vertices]
    bpy.data.meshes.remove(me)
    L = [0.0]
    for a, b in zip(P, P[1:]):
        L.append(L[-1] + (b - a).length)
    total = L[-1]

    def at(s):
        s = min(max(s, 0.0), total)
        lo, hi = 0, len(L) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if L[mid] <= s:
                lo = mid
            else:
                hi = mid
        t = (s - L[lo]) / max(L[hi] - L[lo], 1e-9)
        return P[lo].lerp(P[hi], t)

    on = [p.z <= coil_z + 0.5 for p in P]
    s0 = next(L[i] for i in range(len(P)) if on[i])
    s1 = next(L[i] for i in range(len(P) - 1, -1, -1) if on[i])
    out, s = [], 0.0
    T = (at(1.0) - at(0.0)).normalized()
    N = Vector((0, 0, 1)) - T * T.z
    N = N.normalized() if N.length > 1e-6 else Vector((1, 0, 0))
    while True:
        Tn = (at(s + 0.5) - at(s - 0.5)).normalized()
        N = (T.rotation_difference(Tn) @ N).normalized()
        T = Tn
        Bn = T.cross(N)
        k = 0.0
        if s0 < s < s1:
            k = min(1.0, (s - s0) / ramp, (s1 - s) / ramp)
        phi = math.tau * (s - s0) / pitch
        out.append(at(s) + R * k * (math.cos(phi) * N + math.sin(phi) * Bn))
        if s >= total:
            break
        s = min(total, s + (pitch / seg if s0 - 2 < s < s1 + 2 else 2.0))
    return out


def ray_y(x, y_from, z):
    """First surface hit looking along -y from (x, y_from, z) (world mm)."""
    dg = bpy.context.evaluated_depsgraph_get()
    ok, loc, *_ = bpy.context.scene.ray_cast(dg, Vector((x, y_from, z)) * MM, Vector((0, -1, 0)))
    return loc.y / MM if ok else None


def build_keyboard_cable(M):
    """Coiled keyboard cord: monitor rear keyboard port -> round the left of the stand -> keyboard rear."""
    KR = 1.6                                         # cord radius
    kp0, kp1 = port_box('Monitor_Port_Keyboard_MiniDIN')
    case = bpy.data.objects.get(PFX + 'Keyboard_Case')
    if case is None:
        raise RuntimeError('missing %sKeyboard_Case - run build_keyboard.py first' % PFX)
    cp = [case.matrix_world @ Vector(c) / MM for c in case.bound_box]
    kx = (min(p.x for p in cp) + max(p.x for p in cp)) / 2 - 12.0   # just left of the badge
    kz = 13.0
    ky = ray_y(kx, max(p.y for p in cp) + 10.0, kz)

    # moulded mini-DIN plugs, straight, cable out of the back
    mx, mz, my = (kp0.x + kp1.x) / 2, (kp0.z + kp1.z) / 2, kp1.y
    p = CB('Cable_Keyboard_Plug_Monitor').mat(M['plastic'])
    p.cyl_y(mx, mz, my + 0.2, my + 13.0, 4.0, 24)
    p.cyl_y(mx, mz, my + 13.0, my + 19.0, 3.1, 20, 2.3)
    p.finish(sharp=40)
    p = CB('Cable_Keyboard_Plug_Keyboard').mat(M['plastic'])
    p.cyl_y(kx, kz, ky - 0.5, ky + 12.0, 4.0, 24)
    p.cyl_y(kx, kz, ky + 12.0, ky + 18.0, 3.1, 20, 2.3)
    p.finish(sharp=40)
    A = Vector((mx, my + 18.5, mz))
    K = Vector((kx, ky + 17.5, kz))

    # route: drop behind the monitor, left along the desk, forward past the left side of
    # the stand (where the coils show in the reference), then right to the keyboard
    stand = bpy.data.objects[PFX + 'Monitor_Stand_Knob_L']
    sp = [stand.matrix_world @ Vector(c) / MM for c in stand.bound_box]
    lx = min(p.x for p in sp) - 18.0                # run just outside the left stand knob
    fy = min(p.y for p in sp) - 14.0                # in front of the stand
    zc = 4.5 + KR                                   # coils resting on the desk
    pts = [A, A + Vector((0, 4, 0)),
           Vector((A.x, A.y + 10, A.z - 8)),
           Vector((A.x, A.y + 15, A.z - 30)),
           Vector((A.x, A.y + 16, 40)),
           Vector((A.x - 2, A.y + 17, 16)),
           Vector((A.x - 14, A.y + 20, zc)),
           Vector((A.x - 70, A.y + 12, zc)),
           Vector((lx + 10, A.y - 25, zc)),
           Vector((lx, A.y - 90, zc)),
           Vector((lx - 2, 60, zc)),
           Vector((lx, fy + 50, zc)),
           Vector((lx + 14, fy + 6, zc)),
           Vector((lx + 60, fy - 4, zc)),
           Vector((K.x - 30, fy - 6, zc)),
           Vector((K.x - 3, K.y + 12, zc)),
           Vector((K.x, K.y + 6, kz - 3)),
           K + Vector((0, 3, 0)), K]
    cable_mesh('Cable_Keyboard', coiled(pts, zc), M['cable'], radius=KR, poly=True, bevel_res=2)


def build(M):
    # ---- monitor end: hood on the horizontal DB19, cable straight down out of its bottom ----
    a0, a1 = port_box('Monitor_Port_Video_DB19')
    mx, mz, my = (a0.x + a1.x) / 2, (a0.z + a1.z) / 2, a1.y          # port face (facing +y)
    hy0, hy1 = my + 0.3, my + 21.0
    hz0 = mz - 11.0
    p = CB('Cable_Video_Plug_Monitor').mat(M['plastic'])
    p.box(mx - 26, mx + 26, hy0, hy1, hz0, mz + 11.0, bev=2.0)
    p.box(mx - 18.5, mx + 18.5, hy0, hy1 + 1.5, hz0 + 3, mz + 8.0, bev=1.5)          # raised back
    p.mat(M['screw'])
    for sx in (-1, 1):                                                         # thumbscrews
        p.cyl_y(mx + sx * 22.5, mz, hy1, hy1 + 5.5, 3.6, 20)
    p.mat(M['plastic'])
    # straight plug: strain relief straight out of the back of the hood
    p.cyl_y(mx, mz, hy1 + 1.0, hy1 + 17.0, 6.8, 24, 4.6)
    p.finish(sharp=40)
    mon_end = Vector((mx, hy1 + 16.5, mz))

    # ---- cube end: hood on the vertical DB19 at the foot of the port column ----
    c0, c1 = port_box('Port_Monitor_DB19')
    cx, cz, cy = (c0.x + c1.x) / 2, (c0.z + c1.z) / 2, c1.y
    hy0, hy1 = cy + 0.3, cy + 20.0
    hz0, hz1 = c0.z - 10.0, c1.z + 10.0
    p = CB('Cable_Video_Plug_Cube').mat(M['plastic'])
    p.box(cx - 12.0, cx + 12.0, hy0, hy1, hz0, hz1, bev=2.0)
    p.box(cx - 8.5, cx + 8.5, hy0, hy1 + 1.5, hz0 + 8, hz1 - 3, bev=1.5)
    p.mat(M['screw'])
    for z in (hz0 + 4.5, hz1 - 4.5):
        p.cyl_y(cx, z, hy1, hy1 + 5.5, 3.6, 20)
    p.mat(M['plastic'])
    bz = cz - 8.0                                   # cable leaves the lower half of the hood
    p.cyl_y(cx, bz, hy1 + 1.0, hy1 + 15.0, 6.4, 24, 4.6)
    p.finish(sharp=40)
    cube_end = Vector((cx, hy1 + 14.5, bz))

    # ---- the cable: drops behind the monitor, runs along the desk behind both machines,
    #      and rises into the Cube plug ----
    # (both plugs are straight: the cable comes out of the back of each hood and
    #  sags down under its own weight, as in the rear photo)
    r = CR
    drop_y = mon_end.y + 22.0                      # where the drop behind the monitor hangs
    back = drop_y + 20.0
    pts = [mon_end,
           mon_end + Vector((0, 4, 0)),
           Vector((mon_end.x, mon_end.y + 15, mon_end.z - 9)),
           Vector((mon_end.x, drop_y, mon_end.z - 32)),
           Vector((mon_end.x, drop_y + 1, 36)),
           Vector((mon_end.x - 2, drop_y + 6, 12)),
           Vector((mon_end.x - 10, back + 4, r)),
           Vector((mon_end.x - 60, back + 18, r)),
           Vector(((mon_end.x + cube_end.x) / 2 + 40, back + 26, r)),
           Vector((cube_end.x + 120, back + 14, r)),
           Vector((cube_end.x + 25, cube_end.y + 45, r)),
           Vector((cube_end.x + 2, cube_end.y + 24, r + 2)),
           Vector((cube_end.x, cube_end.y + 15, cube_end.z - 18)),
           Vector((cube_end.x, cube_end.y + 8, cube_end.z - 4)),
           cube_end + Vector((0, 4, 0)),
           cube_end]
    cable_mesh('Cable_Video', pts, M['cable'])

    # ---- ferrite bead on the drop behind the monitor ----
    f = CB('Cable_Video_Ferrite').mat(M['plastic'])
    fx, fy = mon_end.x, drop_y + 0.7
    f.cyl_z(fx, fy, 40.0, 42.0, 8.0, 32, 7.0)
    f.cyl_z(fx, fy, 42.0, 66.0, 8.5, 32)
    f.cyl_z(fx, fy, 66.0, 68.0, 7.0, 32, 8.0)
    f.finish(sharp=40)


def main():
    old = bpy.data.collections.get(PFX + 'Cables')
    if old:
        for o in list(old.objects):
            me = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if me is not None and me.users == 0:
                bpy.data.meshes.remove(me)
        bpy.data.collections.remove(old)
    need = ('BlackPlastic', 'Screw')
    missing = [n for n in need if PFX + n not in bpy.data.materials]
    if missing:
        raise RuntimeError('run build.py first (missing materials: %s)' % missing)
    M = {'plastic': bpy.data.materials[PFX + 'BlackPlastic'], 'screw': bpy.data.materials[PFX + 'Screw']}
    m = bpy.data.materials.get(PFX + 'Cable')
    if m:
        bpy.data.materials.remove(m)
    M['cable'] = plain_mat('Cable', (20, 20, 21), 0.55)

    coll = bpy.data.collections.new(PFX + 'Cables')
    bpy.context.scene.collection.children.link(coll)
    root = bpy.data.objects.new(PFX + 'Cables', None)
    root.empty_display_size = 0.05
    coll.objects.link(root)
    MB0.coll, MB0.root = coll, root
    build(M)
    build_keyboard_cable(M)
    meshes = [o for o in coll.objects if o.type == 'MESH']
    for o in meshes:
        o.data.calc_loop_triangles()
    return {'objects': len(meshes), 'tris': sum(len(o.data.loop_triangles) for o in meshes)}


RESULT = main()
