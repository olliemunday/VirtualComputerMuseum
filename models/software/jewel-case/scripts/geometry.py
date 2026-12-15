"""Small mesh helpers. Drawing dimensions are in mm; Blender uses metres."""
import math

import bpy


class Mesh:
    def __init__(self):
        self.vertices, self.faces, self.surfaces = [], [], []

    def add(self, points, faces, surfaces):
        n = len(self.vertices)
        self.vertices.extend(points)
        self.faces.extend(tuple(i+n for i in face) for face in faces)
        self.surfaces.extend(s if isinstance(s, tuple) else (s, None) for s in surfaces)

    def slab(self, x0, x1, y0, y1, z0, z1, base, **print_faces):
        points = [(x, y, z) for z in (z0,z1) for y in (y0,y1) for x in (x0,x1)]
        faces = [(0,2,3,1),(4,5,7,6),(0,1,5,4),(3,2,6,7),(2,0,4,6),(1,3,7,5)]
        self.add(points, faces, [print_faces.get(side, base) for side in
                                 ('bottom','top','front','back','left','right')])

    def prism(self, outline, lo, hi, base, axis='y', first=None, last=None):
        # The outline is counter-clockwise in XY (axis=z) or XZ (axis=y).
        n = len(outline)
        if axis == 'y':
            points = [(a,d,b) for d in (lo,hi) for a,b in outline]
            low = tuple(range(n))
        else:
            points = [(a,b,d) for d in (lo,hi) for a,b in outline]
            low = tuple(reversed(range(n)))
        faces = [low, tuple(i+n for i in reversed(low))]
        faces += [(i+n,i,j,j+n) for i,j in zip(low, low[1:]+low[:1])]
        self.add(points, faces, [first or base, last or base] + [base]*n)

    def ring(self, radii, y0, y1, edge, front, back, steps=128):
        r0, r1 = radii
        points = [(r*math.cos(i*math.tau/steps), y, r*math.sin(i*math.tau/steps))
                  for y in (y0,y1) for r in (r0,r1) for i in range(steps)]
        faces, surfaces = [], []
        n = steps
        for i in range(n):
            j = (i+1)%n
            faces += [(i,n+i,n+j,j), (2*n+i,2*n+j,3*n+j,3*n+i),
                      (n+i,3*n+i,3*n+j,n+j), (i,j,2*n+j,2*n+i)]
            surfaces += [front, back, edge, edge]
        self.add(points, faces, surfaces)

    def object(self, name, loc=(0,0,0), parent=None, bevel=0):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([tuple(v*.001 for v in p) for p in self.vertices], [], self.faces)
        mesh.update()
        uv = mesh.uv_layers.new(name='Print UV')
        mats = list(dict.fromkeys(mat for mat,_ in self.surfaces))
        for mat in mats:
            mesh.materials.append(mat)
        for poly,(mat, project) in zip(mesh.polygons, self.surfaces):
            poly.material_index = mats.index(mat)
            if project:
                for i in poly.loop_indices:
                    uv.data[i].uv = project(*self.vertices[mesh.loops[i].vertex_index])
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        obj.parent = parent
        obj.location = tuple(v*.001 for v in loc)
        if bevel:
            mod = obj.modifiers.new('Edge highlights', 'BEVEL')
            mod.width, mod.segments = bevel*.001, 2
            mod = obj.modifiers.new('Weighted normals', 'WEIGHTED_NORMAL')
            mod.keep_sharp = True
        return obj
