// Knocks to the iPhone's body: dents pressed into the shell and scuffs on its finish.
//
// A dent takes the shape of what made it. The table or floor is flat, so every dent has a flattened floor where the
// shell met it, with walls sloping up to the undamaged shell, and a ragged outline:
//  - a corner coming down crushes a small facet on to the corner;
//  - an edge coming down leaves a long, narrow dent along that edge;
//  - a face landing (never quite flat) leaves a ding stretched the way the phone was skidding.
// Dents are made two ways at once:
//  - the shell's own vertices are pushed in (along the way the surface pushed), which shows in the outline where the
//    shell is finely made (its rounded edges and corners). Each vertex can only ever go in so far (MAX_DEPTH), so
//    however often it is hit the phone keeps its shape;
//  - the shell's material shades every dent (its normals tilted per pixel by the same shape), so they show on the
//    flat back too, which has too few vertices to bend.
//
// Scuffs are decals: the triangles of the part that was hit, under the impact point, with a texture of scratches
// and abrasion projected on to them, lined up with the dent (and the skid). A corner skidding along a surface leaves
// streaks of scratches along its path. They are children of the part, so they move with the phone, and they are
// dented along with it.
//
// The front glass's border (Object_5) never dents or scuffs: a hit there is handed back to crack the glass.
// `reset()` puts the shell back and removes the scuffs.
import * as THREE from 'three';

const MAX_DEPTH = 0.0022;     // m: no part of the shell is ever pushed in further than this, in total
const DENT_SPEED = 2.0;       // m/s: corner and edge hits faster than this dent the shell (flat landings: a bit more)
const MAX_DENTS = 24;         // shaded dents kept (the oldest goes)
const DENT_SHADE = 4.5;       // how much the shading exaggerates a dent's slope (a 1 mm dent should still read)
const MAX_DECALS = 90;
const FINE_EDGE = 0.004;      // m: vertices on triangles bigger than this are not moved (the shading shows the dent there)        // scuffs and scrapes kept (the oldest goes)

export type DamageParts = Record<string, { scuff: number; dents: boolean; glass?: boolean }>;

/** Does mesh `m` come from the glTF node called `name`? (three.js sanitises names, and splits a node with several
 *  materials into meshes called name, name_1, ...) */
export function isPart(m: THREE.Object3D, name: string): boolean {
  const clean = name.replace(/\s/g, '_').replace(/[[\].:/]/g, '');
  for (const n of [m.userData?.name as string | undefined, m.name]) {
    if (!n) continue;
    for (const c of [n, n.replace(/_\d+$/, '')]) if (c === name || c === clean) return true;
  }
  return false;
}

/** The shell's parts (the glTF's names) and the colour of a scuff on each: bare aluminium shows bright through
 *  scraped anodising, black plastic goes grey, the chrome bezel dulls. */
export const IPHONE_PARTS: DamageParts = {
  Object_4: { scuff: 0xe6e9ec, dents: true },    // the aluminium back
  Object_11: { scuff: 0x8a8d90, dents: true },   // the black plastic foot
  Object_13: { scuff: 0x9a9da2, dents: true },   // the chrome bezel round the outside
  Object_10: { scuff: 0xb0b0b0, dents: false },  // the dock connector surround
  Object_5: { scuff: 0, dents: false, glass: true },   // the front glass's black border: it cracks (phone-cracks.ts), never dents
};
/** The iPad: an aluminium back and sides, and the glass with its black border. */
export const IPAD_PARTS: DamageParts = {
  Body: { scuff: 0xe2e4e6, dents: true },
  'Glass Bezel': { scuff: 0, dents: false, glass: true },
};
/** The iPhone 18 Pro Max: aluminium frame and antenna bands, frosted glass back; the front glass cracks. */
export const IPHONE_18_PRO_PARTS: DamageParts = {
  Side_Panel: { scuff: 0xdcd6d7, dents: true },
  Antenna: { scuff: 0xd6c9cb, dents: true },
  Back_Panel: { scuff: 0xe4dadc, dents: true },
  Front_Panel: { scuff: 0, dents: false, glass: true },
};
/** The iPhone 16 Pro: titanium frame, frosted glass back (and its camera plateau); the front glass cracks. */
export const IPHONE_16_PRO_PARTS: DamageParts = {
  Side_Panel: { scuff: 0xb9b9bb, dents: true },
  Antenna: { scuff: 0xa8a8aa, dents: true },
  Back_Panel: { scuff: 0xc8c8ca, dents: true },
  Back_Panel_CamBump: { scuff: 0xc8c8ca, dents: true },
  Front_Panel: { scuff: 0, dents: false, glass: true },
};
/** The iPhone 4: the steel band and glass back are one part; the front glass's black border cracks. */
export const IPHONE_4_PARTS: DamageParts = {
  'main part.002': { scuff: 0xc4c6c9, dents: true },
  'black front.002': { scuff: 0, dents: false, glass: true },
};

export type PhoneHit = {
  /** Where (world), the surface pushing along `normal` (world, out of the surface), `speed` m/s into it. */
  point: THREE.Vector3; normal: THREE.Vector3; speed: number;
  /** How many of the box's corners touched (1 corner, 2 edge, 4 flat), the edge's direction for 2. */
  corners: number; edge: THREE.Vector3 | null;
  /** How it was skidding along the surface (world, m/s). */
  slide: THREE.Vector3;
};

export type PhoneDamage = {
  /** A knock. Returns what was hit: the glass (to crack) or the shell; null when nothing was found. */
  hit(h: PhoneHit): { glass: boolean; point: THREE.Vector3 } | null;
  /** A corner skidding along a surface at `point` (world), the surface's `normal`, `slide` its velocity along it. */
  scrape(point: THREE.Vector3, normal: THREE.Vector3, slide: THREE.Vector3): void;
  reset(): void;
  dispose(): void;
};

/** A dent's shape: centre, push direction (into the phone), long axis across the surface; radii along and across
 *  the long axis; depth; the fraction of it that is flattened floor; a seed for its ragged outline. */
type Dent = { c: THREE.Vector3; dir: THREE.Vector3; axis: THREE.Vector3; ra: number; rb: number; depth: number; floor: number; seed: number };
/** `fine`: the vertex (and every vertex at the same spot) sits only on small triangles, so it can move without
 *  bending a big flat face out of shape. */
type Deformable = { geometry: THREE.BufferGeometry; rest: Float32Array; restNormal: Float32Array; pushed: Float32Array; fine: Uint8Array };
type Part = { mesh: THREE.Mesh; scuff: number; dents: boolean; glass?: boolean; shell: Deformable };
type Decal = { part: Part; mesh: THREE.Mesh; deform: Deformable; streak: boolean };

/** The outline's raggedness at angle `a` (1 on average). Shared by the CPU and the shader (see SHAPE_GLSL). */
const ragged = (a: number, seed: number) => 1 + 0.07 * Math.sin(3 * a + seed) + 0.05 * Math.sin(5 * a + seed * 2.3) + 0.03 * Math.sin(11 * a + seed * 3.7);
/** Depth profile (1 at the floor, 0 at the rim) and its slope d/ds, for s = 0 (centre) .. 1 (rim). */
function profile(s: number, floor: number): [number, number] {
  if (s <= floor) return [1, 0];
  const k = (s - floor) / (1 - floor);
  return [0.5 * (1 + Math.cos(Math.PI * k)), -0.5 * Math.PI / (1 - floor) * Math.sin(Math.PI * k)];
}

export function initPhoneDamage(model: THREE.Object3D, partNames: DamageParts = IPHONE_PARTS): PhoneDamage {
  const parts: Part[] = [];
  let decals: Decal[] = [];
  let currentUnit = 1;   // mesh units per metre of the part being prepared
  model.traverse((o) => {
    const m = o as THREE.Mesh;
    const key = m.isMesh ? Object.keys(partNames).find((k) => isPart(m, k)) : undefined;
    const spec = key ? partNames[key] : undefined;
    if (!m.isMesh || !spec) return;
    // Its own copy of the geometry (the loaded model's may be shared with a cached copy).
    m.geometry = m.geometry.clone();
    m.updateWorldMatrix(true, false);
    currentUnit = 1 / new THREE.Vector3().setFromMatrixScale(m.matrixWorld).x;
    parts.push({ mesh: m, ...spec, shell: deformable(m.geometry) });
    if (spec.dents) shadeDents(m);
  });
  const meshes = parts.map((p) => p.mesh);
  model.updateWorldMatrix(true, true);
  const middleLocal = model.worldToLocal(new THREE.Box3().setFromObject(model).getCenter(new THREE.Vector3()));

  function deformable(geometry: THREE.BufferGeometry): Deformable {
    const pos = geometry.getAttribute('position') as THREE.BufferAttribute;
    if (!geometry.getAttribute('normal')) geometry.computeVertexNormals();
    const nor = geometry.getAttribute('normal') as THREE.BufferAttribute;
    return { geometry, rest: Float32Array.from(pos.array as ArrayLike<number>), restNormal: Float32Array.from(nor.array as ArrayLike<number>), pushed: new Float32Array(pos.count), fine: fineVertices(geometry) };
  }
  /** Which vertices only touch triangles with edges under FINE_EDGE (in the geometry's units, via its mesh's scale
   *  at the time: decals inherit their part's). Copies of a vertex at the same spot (split for normals or UVs) count
   *  together, so a seam never opens. */
  function fineVertices(geometry: THREE.BufferGeometry, unit = currentUnit) {
    const pos = geometry.getAttribute('position') as THREE.BufferAttribute;
    const index = geometry.getIndex();
    const longest = new Float32Array(pos.count);
    const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
    const tris = index ? index.count / 3 : pos.count / 3;
    for (let t = 0; t < tris; t++) {
      const ia = index ? index.getX(t * 3) : t * 3, ib = index ? index.getX(t * 3 + 1) : t * 3 + 1, ic = index ? index.getX(t * 3 + 2) : t * 3 + 2;
      a.fromBufferAttribute(pos, ia); b.fromBufferAttribute(pos, ib); c.fromBufferAttribute(pos, ic);
      const l = Math.max(a.distanceTo(b), b.distanceTo(c), c.distanceTo(a));
      for (const i of [ia, ib, ic]) longest[i] = Math.max(longest[i], l);
    }
    const key = (i: number) => `${pos.getX(i).toFixed(4)},${pos.getY(i).toFixed(4)},${pos.getZ(i).toFixed(4)}`;
    const atSpot = new Map<string, number>();
    for (let i = 0; i < pos.count; i++) { const k = key(i); atSpot.set(k, Math.max(atSpot.get(k) ?? 0, longest[i])); }
    const fine = new Uint8Array(pos.count);
    for (let i = 0; i < pos.count; i++) fine[i] = atSpot.get(key(i))! < FINE_EDGE * unit ? 1 : 0;
    return fine;
  }

  /** Push a dent (its centre, axes and sizes already in the mesh's units and frame) into a mesh's vertices. */
  function dent(d: Deformable, dn: Dent, max: number) {
    const pos = d.geometry.getAttribute('position') as THREE.BufferAttribute;
    const p = pos.array as Float32Array;
    const { c, dir, axis, ra, rb, depth, floor, seed } = dn;
    const bx = dir.y * axis.z - dir.z * axis.y, by = dir.z * axis.x - dir.x * axis.z, bz = dir.x * axis.y - dir.y * axis.x;   // dir x axis
    const reach = Math.max(ra, rb) * 1.4;
    let moved = false;
    for (let i = 0, k = 0; i < pos.count; i++, k += 3) {
      if (!d.fine[i]) continue;
      const dx = p[k] - c.x, dy = p[k + 1] - c.y, dz = p[k + 2] - c.z;
      const along = dx * dir.x + dy * dir.y + dz * dir.z;
      if (Math.abs(along) > reach) continue;
      const u = (dx * axis.x + dy * axis.y + dz * axis.z) / ra, v = (dx * bx + dy * by + dz * bz) / rb;
      const e = Math.sqrt(u * u + v * v);
      const m = ragged(Math.atan2(v, u), seed), s = e / m;
      if (s >= 1) continue;
      const [h] = profile(s, floor);
      const want = Math.min(d.pushed[i] + depth * h, max);
      const step = want - d.pushed[i];
      if (step <= 0) continue;
      d.pushed[i] = want;
      p[k] += dir.x * step; p[k + 1] += dir.y * step; p[k + 2] += dir.z * step;
      // (Normals are left alone: the material shades the dent, per pixel.)
      moved = true;
    }
    if (moved) {
      pos.needsUpdate = true;
      d.geometry.computeBoundingSphere(); d.geometry.computeBoundingBox();
    }
  }

  // --- shaded dents ---
  // Kept in the model's own frame (sizes in metres); passed to the shader in view space every frame (the phone
  // moves), where the fragment's position is at hand.
  const shaded: Dent[] = [];
  const uC = Array.from({ length: MAX_DENTS }, () => new THREE.Vector4());   // centre, ra
  const uD = Array.from({ length: MAX_DENTS }, () => new THREE.Vector4());   // push direction, depth
  const uA = Array.from({ length: MAX_DENTS }, () => new THREE.Vector4());   // long axis, rb
  const uE = Array.from({ length: MAX_DENTS }, () => new THREE.Vector4());   // floor, seed
  const uN = { value: 0 };
  const toView = new THREE.Matrix4(), tmp = new THREE.Vector3();
  function shadeDents(mesh: THREE.Mesh) {
    const material = (mesh.material as THREE.MeshStandardMaterial).clone();   // its own (the loaded one may be shared)
    mesh.material = material;
    material.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, { uDentC: { value: uC }, uDentD: { value: uD }, uDentA: { value: uA }, uDentE: { value: uE }, uDentN: uN });
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <common>', `#include <common>
uniform vec4 uDentC[${MAX_DENTS}];
uniform vec4 uDentD[${MAX_DENTS}];
uniform vec4 uDentA[${MAX_DENTS}];
uniform vec4 uDentE[${MAX_DENTS}];
uniform int uDentN;`)
        .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
{
  // Dents (see phone-damage.ts): a flattened floor, walls sloping up to a ragged rim; on the walls the normal
  // tilts in towards the floor.
  vec3 vp = -vViewPosition;
  for (int i = 0; i < ${MAX_DENTS}; i++) {
    if (i >= uDentN) break;
    float ra = uDentC[i].w, rb = uDentA[i].w;
    vec3 d = vp - uDentC[i].xyz, dir = uDentD[i].xyz, ax = uDentA[i].xyz, bx = cross(dir, ax);
    float along = dot(d, dir);
    if (abs(along) > max(ra, rb) * 1.4) continue;
    float u = dot(d, ax) / ra, v = dot(d, bx) / rb;
    float e = length(vec2(u, v));
    float seed = uDentE[i].y, a = atan(v, u);
    float m = 1.0 + 0.07 * sin(3.0 * a + seed) + 0.05 * sin(5.0 * a + seed * 2.3) + 0.03 * sin(11.0 * a + seed * 3.7);
    float s = e / m, fl = uDentE[i].x;
    if (s >= 1.0 || s <= fl || e < 1e-6) continue;
    float k = (s - fl) / (1.0 - fl);
    float dh = -0.5 * 3.1415927 / (1.0 - fl) * sin(3.1415927 * k);
    vec3 grad = (u / ra * ax + v / rb * bx) / (m * e);
    vec3 tilt = uDentD[i].w * dh * grad * ${DENT_SHADE.toFixed(2)};
    float tl = length(tilt);
    if (tl > 1.1) tilt *= 1.1 / tl;
    normal = normalize(normal + tilt);
  }
}`);
    };
    material.customProgramCacheKey = () => 'phone-dents-2';
    mesh.onBeforeRender = (_r, _s, camera) => {
      toView.multiplyMatrices(camera.matrixWorldInverse, model.matrixWorld);
      shaded.forEach((d, i) => {
        tmp.copy(d.c).applyMatrix4(toView); uC[i].set(tmp.x, tmp.y, tmp.z, d.ra);
        tmp.copy(d.dir).transformDirection(toView); uD[i].set(tmp.x, tmp.y, tmp.z, d.depth);
        tmp.copy(d.axis).transformDirection(toView); uA[i].set(tmp.x, tmp.y, tmp.z, d.rb);
        uE[i].set(d.floor, d.seed, 0, 0);
      });
      uN.value = shaded.length;
    };
  }

  // --- scuffs ---
  /** A scuff's texture: scratches running along x (the dent's long axis, or the skid), a haze of abrasion and a few
   *  chips for a knock; long parallel streaks for a scrape. It fades out to transparent well inside its edges (the
   *  decal's triangles reach beyond it and sample the clear border). */
  function scuffTexture(strength: number, streak: boolean) {
    const S = 256, c = document.createElement('canvas');
    c.width = c.height = S;
    const g = c.getContext('2d')!;
    g.lineCap = 'round';
    const lines = streak ? 18 + strength * 40 : 50 + strength * 100;
    for (let i = 0; i < lines; i++) {
      const a = (Math.random() - 0.5) * (streak ? 0.06 : 0.45);
      const x = S / 2 + (Math.random() - 0.5) * S * (streak ? 0.2 : 0.5), y = S / 2 + (Math.random() - 0.5) * S * (streak ? 0.5 : 0.45);
      const l = streak ? S * (0.4 + Math.random() * 0.5) : 10 + Math.random() * 70 * (0.5 + strength);
      g.strokeStyle = `rgba(255,255,255,${((streak ? 0.35 : 0.2) + Math.random() * 0.6).toFixed(2)})`;
      g.lineWidth = streak ? 0.6 + Math.random() * 2.2 : 0.5 + Math.random() * 1.8;
      g.beginPath(); g.moveTo(x - Math.cos(a) * l / 2, y - Math.sin(a) * l / 2); g.lineTo(x + Math.cos(a) * l / 2, y + Math.sin(a) * l / 2); g.stroke();
    }
    if (!streak) {
      // Abrasion: a soft haze where the finish has been rubbed.
      const haze = g.createRadialGradient(S / 2, S / 2, 0, S / 2, S / 2, S * 0.32);
      haze.addColorStop(0, `rgba(255,255,255,${(0.3 + 0.35 * strength).toFixed(2)})`); haze.addColorStop(1, 'rgba(255,255,255,0)');
      g.fillStyle = haze; g.fillRect(0, 0, S, S);
      // Chips: little bright flecks.
      for (let i = 0; i < 8 + strength * 24; i++) {
        g.fillStyle = `rgba(255,255,255,${(0.5 + Math.random() * 0.5).toFixed(2)})`;
        g.beginPath(); g.arc(S / 2 + (Math.random() - 0.5) * S * 0.4, S / 2 + (Math.random() - 0.5) * S * 0.35, 0.6 + Math.random() * 2.2 * strength, 0, Math.PI * 2); g.fill();
      }
    }
    // Fade to nothing at the edges (an ellipse once stretched over the decal).
    g.globalCompositeOperation = 'destination-in';
    const mask = g.createRadialGradient(S / 2, S / 2, S * 0.2, S / 2, S / 2, S * 0.49);
    mask.addColorStop(0, 'rgba(0,0,0,1)'); mask.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = mask; g.fillRect(0, 0, S, S);
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.wrapS = tex.wrapT = THREE.ClampToEdgeWrapping;
    return tex;
  }

  /** The part's triangles under a `sx` x `sy` (m) rectangle centred on `point`, facing `out` (world, out of the
   *  surface), its x along `axis`, as a decal with a scuff texture. */
  function scuff(part: Part, point: THREE.Vector3, out: THREE.Vector3, axis: THREE.Vector3, sx: number, sy: number, strength: number, streak: boolean) {
    const mesh = part.mesh;
    mesh.updateWorldMatrix(true, false);
    const z = out.clone().normalize();
    const x = axis.clone().addScaledVector(z, -axis.dot(z));
    if (x.lengthSq() < 1e-8) return;
    x.normalize();
    const y = z.clone().cross(x);
    const projector = new THREE.Matrix4().makeBasis(x, y, z).setPosition(point);
    const toProjector = projector.clone().invert().multiply(mesh.matrixWorld);

    const geo = mesh.geometry;
    const pos = geo.getAttribute('position') as THREE.BufferAttribute, nor = geo.getAttribute('normal') as THREE.BufferAttribute;
    const index = geo.getIndex();
    const tris = index ? index.count / 3 : pos.count / 3;
    const hx = sx / 2, hy = sy / 2, deep = Math.max(sx, sy) * 0.5;
    const outP: number[] = [], outN: number[] = [], outUv: number[] = [];
    const pa = new THREE.Vector3(), pb = new THREE.Vector3(), pc = new THREE.Vector3(), nw = new THREE.Vector3();
    const fa = new THREE.Vector3(), fb = new THREE.Vector3();
    // Mesh units per metre (the model is scaled down), for lifting the decal off the surface a hair.
    const unit = 1 / new THREE.Vector3().setFromMatrixScale(mesh.matrixWorld).x;
    for (let t = 0; t < tris; t++) {
      const ia = index ? index.getX(t * 3) : t * 3, ib = index ? index.getX(t * 3 + 1) : t * 3 + 1, ic = index ? index.getX(t * 3 + 2) : t * 3 + 2;
      pa.fromBufferAttribute(pos, ia).applyMatrix4(toProjector); pb.fromBufferAttribute(pos, ib).applyMatrix4(toProjector); pc.fromBufferAttribute(pos, ic).applyMatrix4(toProjector);
      // Wholly outside the projector's box: skip.
      if (pa.x > hx && pb.x > hx && pc.x > hx || pa.x < -hx && pb.x < -hx && pc.x < -hx) continue;
      if (pa.y > hy && pb.y > hy && pc.y > hy || pa.y < -hy && pb.y < -hy && pc.y < -hy) continue;
      if (pa.z > deep && pb.z > deep && pc.z > deep || pa.z < -deep && pb.z < -deep && pc.z < -deep) continue;
      // Facing away from the projector (the far side of a thin part): skip. (The face's own normal, in projector
      // space: a big flat face's corner vertices may have normals bent round the rounded edges.)
      fa.subVectors(pb, pa).cross(fb.subVectors(pc, pa));
      if (fa.z < 0.25 * fa.length()) continue;
      for (const [i, p] of [[ia, pa], [ib, pb], [ic, pc]] as const) {
        nw.fromBufferAttribute(nor, i);
        outP.push(pos.getX(i) + nw.x * 0.00005 * unit, pos.getY(i) + nw.y * 0.00005 * unit, pos.getZ(i) + nw.z * 0.00005 * unit);
        outN.push(nw.x, nw.y, nw.z);
        outUv.push(p.x / sx + 0.5, p.y / sy + 0.5);
      }
    }
    if (!outP.length) return;
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(outP, 3));
    g.setAttribute('normal', new THREE.Float32BufferAttribute(outN, 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(outUv, 2));
    const material = new THREE.MeshStandardMaterial({ map: scuffTexture(strength, streak), color: part.scuff, roughness: 0.7, metalness: 0.35,
      transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4 });
    const decal = new THREE.Mesh(g, material);
    decal.raycast = () => {};
    decal.castShadow = false;
    decal.renderOrder = 5;
    mesh.add(decal);
    currentUnit = unit;
    decals.push({ part, mesh: decal, deform: deformable(g), streak });
    // Over the limit: the oldest scrape streak goes first (a long drag should not wipe out the knocks).
    while (decals.length > MAX_DECALS) {
      const i = decals.findIndex((d) => d.streak);
      drop(decals.splice(i >= 0 ? i : 0, 1)[0]);
    }
  }
  function drop(d: Decal) {
    d.mesh.removeFromParent(); d.mesh.geometry.dispose();
    const m = d.mesh.material as THREE.MeshStandardMaterial;
    m.map?.dispose(); m.dispose();
  }

  /** The shell where a hit at `point` lands: from a little way out, in towards the phone's middle. */
  const raycaster = new THREE.Raycaster();
  function find(point: THREE.Vector3) {
    const middle = model.localToWorld(middleLocal.clone());
    const inward = middle.sub(point).normalize();
    raycaster.set(point.clone().addScaledVector(inward, -0.02), inward);
    raycaster.far = 0.06;
    const found = raycaster.intersectObjects(meshes, false)[0];
    return found ? { part: parts.find((p) => p.mesh === found.object)!, point: found.point.clone() } : null;
  }
  /** A unit vector across the surface (perpendicular to `n`): `want` flattened on to it, or any if that is too short. */
  function across(n: THREE.Vector3, want: THREE.Vector3 | null) {
    const t = want ? want.clone().addScaledVector(n, -want.dot(n)) : new THREE.Vector3();
    if (t.lengthSq() < 1e-6) {
      t.set(Math.random() - 0.5, Math.random() - 0.5, Math.random() - 0.5);
      t.addScaledVector(n, -t.dot(n));
    }
    return t.normalize();
  }

  return {
    hit({ point, normal, speed, corners, edge, slide }) {
      const flat = corners >= 3;
      const at = point.clone();
      // A flat landing never comes down quite flat: one place takes the blow, somewhere across the face.
      if (flat) at.add(across(normal, null).multiplyScalar((Math.random() - 0.5) * 0.05)).add(across(normal, null).multiplyScalar((Math.random() - 0.5) * 0.03));
      const found = find(at);
      if (!found) return null;
      const { part } = found;
      if (part.glass) return { glass: true, point: found.point };   // the glass: cracks, not dents
      const strength = Math.min(1, (speed - 1.2) / 5);
      const skid = slide.length();

      // The dent's shape, from how it was hit.
      let axis: THREE.Vector3, ra: number, rb: number, floor: number;
      if (corners === 2 && edge) {            // along the edge that came down
        axis = across(normal, edge); ra = 0.009 + 0.006 * strength; rb = 0.0032 + 0.0015 * strength; floor = 0.35;
      } else if (flat) {                      // a ding stretched by the skid
        axis = across(normal, skid > 0.2 ? slide : null);
        const stretch = Math.min(1.8, 1 + skid * 0.4);
        ra = (0.0045 + 0.003 * strength) * stretch; rb = 0.003 + 0.0015 * strength; floor = 0.15;
      } else {                                // a corner: a crushed facet
        axis = across(normal, skid > 0.2 ? slide : null); ra = 0.0045 + 0.0025 * strength; rb = 0.0038 + 0.002 * strength; floor = 0.5;
      }

      // A scuff over it, its scratches running the same way.
      scuff(part, found.point, normal.clone().negate(), axis, ra * 2.6 + 0.003, rb * 2.6 + 0.003, flat ? strength * 0.7 : strength, false);

      // A flat landing spreads the blow (and so only dents from a harder fall); a corner or edge takes it all.
      if (speed < DENT_SPEED + (flat ? 0.8 : 0)) return { glass: false, point: found.point };
      const depth = Math.min(MAX_DEPTH, 0.0004 + (speed - DENT_SPEED) * 0.0004) * (flat ? 0.85 : 1);
      const seed = Math.random() * 100;
      const toModel = model.matrixWorld.clone().invert();
      shaded.push({ c: found.point.clone().applyMatrix4(toModel), dir: normal.clone().transformDirection(toModel), axis: axis.clone().transformDirection(toModel), ra, rb, depth, floor, seed });
      if (shaded.length > MAX_DENTS) shaded.shift();
      for (const p of parts) {
        if (!p.dents) continue;
        // In the part's own units and frame.
        const inv = p.mesh.matrixWorld.clone().invert();
        const unit = 1 / new THREE.Vector3().setFromMatrixScale(p.mesh.matrixWorld).x;
        const local: Dent = { c: found.point.clone().applyMatrix4(inv), dir: normal.clone().transformDirection(inv), axis: axis.clone().transformDirection(inv),
          ra: ra * unit, rb: rb * unit, depth: depth * unit, floor, seed };
        dent(p.shell, local, MAX_DEPTH * unit);
        for (const d of decals) if (d.part === p) dent(d.deform, local, MAX_DEPTH * unit);
      }
      return { glass: false, point: found.point };
    },
    scrape(point, normal, slide) {
      const found = find(point);
      if (!found || found.part.glass) return;
      const speed = slide.length();
      // A streak of scratches the length of the skid since the last one (about 1/20 s), along it.
      const length = Math.min(0.04, Math.max(0.006, speed * 0.06));
      scuff(found.part, found.point.clone().addScaledVector(slide, -0.025), normal.clone().negate(), slide, length, 0.003 + Math.min(0.003, speed * 0.0015),
        Math.min(1, speed / 2), true);
    },
    reset() {
      for (const d of decals) drop(d);
      decals = [];
      shaded.length = 0; uN.value = 0;
      for (const p of parts) {
        const s = p.shell;
        (s.geometry.getAttribute('position').array as Float32Array).set(s.rest);
        (s.geometry.getAttribute('normal').array as Float32Array).set(s.restNormal);
        s.geometry.getAttribute('position').needsUpdate = true; s.geometry.getAttribute('normal').needsUpdate = true;
        s.pushed.fill(0);
        s.geometry.computeBoundingSphere(); s.geometry.computeBoundingBox();
      }
    },
    dispose() { this.reset(); },
  };
}
