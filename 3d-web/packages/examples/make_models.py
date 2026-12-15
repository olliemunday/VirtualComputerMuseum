#!/usr/bin/env python3
"""Writes the three example models (plain-box, drawer, media-case) as small GLBs with named nodes. Run once; the GLBs are kept."""
import json, struct
from pathlib import Path

def cube(w, h, d, ox=0, oy=0, oz=0):
    """Box of size w x h x d with its bottom centre at (ox, oy, oz): positions, normals, uvs, indices."""
    x0, x1, y0, y1, z0, z1 = ox - w/2, ox + w/2, oy, oy + h, oz - d/2, oz + d/2
    faces = [((0,0,1),[(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]), ((0,0,-1),[(x1,y0,z0),(x0,y0,z0),(x0,y1,z0),(x1,y1,z0)]),
             ((1,0,0),[(x1,y0,z1),(x1,y0,z0),(x1,y1,z0),(x1,y1,z1)]), ((-1,0,0),[(x0,y0,z0),(x0,y0,z1),(x0,y1,z1),(x0,y1,z0)]),
             ((0,1,0),[(x0,y1,z1),(x1,y1,z1),(x1,y1,z0),(x0,y1,z0)]), ((0,-1,0),[(x0,y0,z0),(x1,y0,z0),(x1,y0,z1),(x0,y0,z1)])]
    pos, nor, uv, idx = [], [], [], []
    for n, vs in faces:
        b = len(pos)
        for v, t in zip(vs, [(0,1),(1,1),(1,0),(0,0)]):
            pos.append(v); nor.append(n); uv.append(t)
        idx += [b, b+1, b+2, b, b+2, b+3]
    return pos, nor, uv, idx

def write(path, nodes, materials):
    """nodes: list of dicts {name, t:(x,y,z), mesh:(cube args)|None, mat:index, children:[names]}; first is the root."""
    bin_, views, accs, meshes, gnodes = bytearray(), [], [], [], []
    idx_of = {n['name']: i for i, n in enumerate(nodes)}
    def add(data, target, comp, typ, count, extra=None):
        while len(bin_) % 4: bin_.append(0)
        views.append({'buffer': 0, 'byteOffset': len(bin_), 'byteLength': len(data), 'target': target}); bin_.extend(data)
        a = {'bufferView': len(views) - 1, 'componentType': comp, 'count': count, 'type': typ}; a.update(extra or {}); accs.append(a); return len(accs) - 1
    for n in nodes:
        g = {'name': n['name'], 'translation': list(n.get('t', (0, 0, 0)))}
        if n.get('children'): g['children'] = [idx_of[c] for c in n['children']]
        if n.get('mesh'):
            pos, nor, uv, idx = cube(*n['mesh'])
            xs = [p[0] for p in pos]; ys = [p[1] for p in pos]; zs = [p[2] for p in pos]
            ap = add(struct.pack('<%df' % (len(pos) * 3), *[c for p in pos for c in p]), 34962, 5126, 'VEC3', len(pos), {'min': [min(xs), min(ys), min(zs)], 'max': [max(xs), max(ys), max(zs)]})
            an = add(struct.pack('<%df' % (len(nor) * 3), *[c for p in nor for c in p]), 34962, 5126, 'VEC3', len(nor))
            au = add(struct.pack('<%df' % (len(uv) * 2), *[c for p in uv for c in p]), 34962, 5126, 'VEC2', len(uv))
            ai = add(struct.pack('<%dH' % len(idx), *idx), 34963, 5123, 'SCALAR', len(idx))
            meshes.append({'name': n['name'], 'primitives': [{'attributes': {'POSITION': ap, 'NORMAL': an, 'TEXCOORD_0': au}, 'indices': ai, 'material': n.get('mat', 0)}]})
            g['mesh'] = len(meshes) - 1
        gnodes.append(g)
    mats = [{'name': f'm{i}', 'pbrMetallicRoughness': {'baseColorFactor': c + [1], 'metallicFactor': 0, 'roughnessFactor': 0.7}} for i, c in enumerate(materials)]
    js = {'asset': {'version': '2.0', 'generator': 'make_models.py'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': gnodes, 'meshes': meshes,
          'materials': mats, 'accessors': accs, 'bufferViews': views, 'buffers': [{'byteLength': len(bin_)}]}
    j = json.dumps(js, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4)
    b = bytes(bin_) + b'\0' * (-len(bin_) % 4)
    Path(path).write_bytes(struct.pack('<4sII', b'glTF', 2, 12 + 8 + len(j) + 8 + len(b)) + struct.pack('<I4s', len(j), b'JSON') + j + struct.pack('<I4s', len(b), b'BIN\0') + b)

here = Path(__file__).parent
# Plain box: a body and a lid on a back hinge. The lid node's origin is the hinge, so rotating it swings it open.
write(here / 'plain-box/model.glb', [
    {'name': 'Root', 'children': ['Body', 'Lid']},
    {'name': 'Body', 'mesh': (0.2, 0.08, 0.14), 'mat': 0},
    {'name': 'Lid', 't': (0, 0.08, -0.07), 'children': ['LidPlate']},
    {'name': 'LidPlate', 't': (0, 0, 0.07), 'mesh': (0.2, 0.012, 0.14), 'mat': 1},
], [[0.55, 0.36, 0.2], [0.7, 0.5, 0.3]])
# Drawer: a cabinet and a drawer that slides out along +z.
write(here / 'drawer/model.glb', [
    {'name': 'Root', 'children': ['Cabinet', 'Drawer']},
    {'name': 'Cabinet', 'mesh': (0.24, 0.16, 0.2), 'mat': 0},
    {'name': 'Drawer', 't': (0, 0.04, 0.0), 'children': ['DrawerFront', 'DrawerTray']},
    {'name': 'DrawerFront', 't': (0, 0, 0.101), 'mesh': (0.2, 0.08, 0.012), 'mat': 1},
    {'name': 'DrawerTray', 't': (0, 0.002, 0), 'mesh': (0.19, 0.03, 0.18), 'mat': 2},
], [[0.3, 0.3, 0.34], [0.8, 0.8, 0.82], [0.2, 0.2, 0.22]])
# Media case: a flat case with a lid on a back hinge and a floppy disk (with a label plate) inside.
write(here / 'media-case/model.glb', [
    {'name': 'Root', 'children': ['Case', 'Lid', 'Disk']},
    {'name': 'Case', 'mesh': (0.11, 0.02, 0.1), 'mat': 0},
    {'name': 'Lid', 't': (0, 0.02, -0.05), 'children': ['LidPlate']},
    {'name': 'LidPlate', 't': (0, 0, 0.05), 'mesh': (0.11, 0.006, 0.1), 'mat': 0},
    {'name': 'Disk', 't': (0, 0.012, 0), 'children': ['DiskBody', 'DiskLabel']},
    {'name': 'DiskBody', 'mesh': (0.09, 0.003, 0.09), 'mat': 1},
    {'name': 'DiskLabel', 't': (0, 0.0031, 0.012), 'mesh': (0.06, 0.0005, 0.04), 'mat': 2},
], [[0.12, 0.12, 0.14], [0.15, 0.15, 0.2], [0.95, 0.95, 0.9]])
print('ok')
