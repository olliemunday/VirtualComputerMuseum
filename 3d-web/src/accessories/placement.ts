// Where accessories go on the table: pure functions of the table, the boxes of what stands on it and the home
// view's camera (no DOM, no scene), so they can be tested without a browser. Used by src/accessories.ts.
import * as THREE from 'three';
import type { Accessory } from './types';

/** What the table looks like to placement. */
export type TableScene = {
  /** The table (its top is at `top`). */
  table: THREE.Box3;
  top: number;
  /** World boxes of everything standing on it (each mesh on its own): what an accessory must not stand in, or be hidden behind. */
  solids: THREE.Box3[];
  /** A camera at the home view. */
  eye: THREE.Camera;
  /** The machine itself (not its peripherals): accessories prefer to stand nearer the camera than its front. */
  machine: THREE.Box3;
  /** Everything mounted for it (machine, peripherals, monitor, speakers, placard). */
  group: THREE.Box3;
};

export const EDGE = 0.02;   // m kept clear of the table's edges
/** The part of the home view things should be in (normalised device coordinates): a margin all round, and above the capsule. */
export const VIEW = new THREE.Box2(new THREE.Vector2(-0.88, -0.66), new THREE.Vector2(0.88, 0.84));
const PAD = 0.01;           // m: solids are this much bigger for standing-in tests

/** How far a box's outline on screen reaches out of VIEW (0: wholly inside). */
export function outOfView(eye: THREE.Camera, b: THREE.Box3): number {
  const r = new THREE.Box2();
  for (let i = 0; i < 8; i++) {
    const v = new THREE.Vector3(i & 1 ? b.max.x : b.min.x, i & 2 ? b.max.y : b.min.y, i & 4 ? b.max.z : b.min.z).project(eye);
    r.expandByPoint(new THREE.Vector2(v.x, v.y));
  }
  return new THREE.Vector2().subVectors(r.max, VIEW.max).max(new THREE.Vector2()).length() + new THREE.Vector2().subVectors(VIEW.min, r.min).max(new THREE.Vector2()).length();
}

/** The share (0..1) of a box's top corners, upper face centre and front-face points that the home camera cannot see past `solids`. */
export function hiddenShare(eye: THREE.Camera, b: THREE.Box3, solids: THREE.Box3[]): number {
  const from = eye.getWorldPosition(new THREE.Vector3());
  const c = b.getCenter(new THREE.Vector3());
  const pts = [
    new THREE.Vector3(b.min.x, b.max.y, b.min.z), new THREE.Vector3(b.max.x, b.max.y, b.min.z),
    new THREE.Vector3(b.min.x, b.max.y, b.max.z), new THREE.Vector3(b.max.x, b.max.y, b.max.z),
    new THREE.Vector3(c.x, b.max.y, c.z), c.clone(),
    new THREE.Vector3(b.min.x, c.y, b.max.z), new THREE.Vector3(b.max.x, c.y, b.max.z), new THREE.Vector3(c.x, c.y, b.max.z),
  ];
  const ray = new THREE.Ray(), hit = new THREE.Vector3();
  // Only solids that could be in the way: not the ones the box itself is in.
  const near = solids.filter((s) => !s.intersectsBox(b));
  let hidden = 0;
  for (const p of pts) {
    const d = p.distanceTo(from);
    ray.set(from, p.clone().sub(from).normalize());
    if (near.some((s) => ray.intersectBox(s, hit) && hit.distanceTo(from) < d - 0.005)) hidden++;
  }
  return hidden / pts.length;
}

/** The share of a box's table area overlapping solids at its height (plus a quarter per solid touched), and hanging off the table (doubled). */
export function overlapCost(b: THREE.Box3, solids: THREE.Box3[], table: THREE.Box3): number {
  const area = Math.max(1e-6, (b.max.x - b.min.x) * (b.max.z - b.min.z));
  let c = 0;
  for (const s of solids) {
    if (s.max.y + PAD <= b.min.y + 0.001 || s.min.y - PAD >= b.max.y) continue;
    const ix = Math.min(b.max.x, s.max.x + PAD) - Math.max(b.min.x, s.min.x - PAD), iz = Math.min(b.max.z, s.max.z + PAD) - Math.max(b.min.z, s.min.z - PAD);
    if (ix > 0 && iz > 0) c += 0.25 + (ix * iz) / area;
  }
  const inX = Math.max(0, Math.min(b.max.x, table.max.x - EDGE) - Math.max(b.min.x, table.min.x + EDGE));
  const inZ = Math.max(0, Math.min(b.max.z, table.max.z - EDGE) - Math.max(b.min.z, table.min.z + EDGE));
  return c + (1 - (inX * inZ) / area) * 2;
}

/** How bad a spot is for something lying on the table (0: free, on the table, wholly in view and seen). */
export function spotCost(b: THREE.Box3, s: TableScene): number {
  const o = overlapCost(b, s.solids, s.table);
  return o + outOfView(s.eye, b) * 4 + hiddenShare(s.eye, b, s.solids) * 2;
}

/** Turned towards the home camera: 15 to 25 degrees, whichever way it is. */
export function faceCamera(eye: THREE.Camera, x: number, z: number): number {
  const p = eye.getWorldPosition(new THREE.Vector3());
  const a = Math.atan2(p.x - x, p.z - z);
  return (a < 0 ? -1 : 1) * THREE.MathUtils.clamp(Math.abs(a), THREE.MathUtils.degToRad(15), THREE.MathUtils.degToRad(25));
}

/** The world box of a w x d x h footprint standing at (x, top, z), turned by `yaw`. */
export function footprintBox(x: number, z: number, top: number, yaw: number, f: { w: number; d: number; h: number }): THREE.Box3 {
  const c = Math.abs(Math.cos(yaw)), s = Math.abs(Math.sin(yaw));
  const hw = (f.w * c + f.d * s) / 2, hd = (f.w * s + f.d * c) / 2;
  return new THREE.Box3(new THREE.Vector3(x - hw, top, z - hd), new THREE.Vector3(x + hw, top + f.h, z + hd));
}

/** The room an accessory's `clearance` would take beside a box standing at `b`: to its right, left and in front. */
export function clearanceRooms(b: THREE.Box3, cl: { w: number; d: number }, top: number): THREE.Box3[] {
  const cz = (b.min.z + b.max.z) / 2, cx = (b.min.x + b.max.x) / 2;
  const box = (x0: number, z0: number) => new THREE.Box3(new THREE.Vector3(x0, top, z0), new THREE.Vector3(x0 + cl.w, top + 0.03, z0 + cl.d));
  return [box(b.max.x + 0.03, cz - cl.d / 2), box(b.min.x - 0.03 - cl.w, cz - cl.d / 2), box(cx - cl.w / 2, b.max.z + 0.03),
    // behind it, off to either side (so it hides little of it)
    box(b.min.x + 0.06, b.min.z - 0.03 - cl.d), box(b.max.x - 0.06 - cl.w, b.min.z - 0.03 - cl.d)];
}

export type Spot = { x: number; z: number; yaw: number; score: number; detail: Record<string, number> };

/**
 * A spot for `def`, judged at every 3 cm of the table top by:
 *  - standing in something (the machine, keyboard, a speaker, the placard, another accessory): ruled out unless
 *    nowhere is free;
 *  - being out of the home view, or hidden from it behind something;
 *  - standing further back than the machine's front (the front of the table, beside the keyboard, is preferred);
 *  - for one with `clearance`: how free, in view and seen that much room is to its right, left or in front;
 *  - distance from everything mounted (beside it is best), the right a little preferred (the placard favours the left).
 * It is turned 15-25 degrees towards the camera. The cheap tests go first; the best 60 get the sight-line tests.
 */
export function findSpot(def: Accessory, s: TableScene): Spot {
  const { table: tb, top } = s, f = def.footprint, cl = def.clearance;
  const gc = s.group.isEmpty() ? new THREE.Vector3() : s.group.getCenter(new THREE.Vector3());
  const front = s.machine.isEmpty() ? gc.z : s.machine.max.z;
  const padded = s.solids.map((o) => o.clone().expandByScalar(PAD));
  const cands: Spot[] = [];
  for (let x = tb.min.x + EDGE + f.w / 2; x <= tb.max.x - EDGE - f.w / 2; x += 0.03) {
    for (let z = tb.min.z + EDGE + f.w / 2; z <= tb.max.z - EDGE - f.w / 2; z += 0.03) {
      const yaw = faceCamera(s.eye, x, z);
      const b = footprintBox(x, z, top, yaw, f);
      const view = outOfView(s.eye, b) * 10;
      const stand = padded.some((o) => o.intersectsBox(b)) ? 100 + overlapCost(b, s.solids, tb) : 0;
      const back = z < front ? 1 + (front - z) * 6 : 0;   // strongly: in front of the machine, nearer the camera
      let near = 0;
      if (!s.group.isEmpty()) {
        const dx = Math.max(s.group.min.x - b.max.x, b.min.x - s.group.max.x, 0), dz = Math.max(s.group.min.z - b.max.z, b.min.z - s.group.max.z, 0);
        near = Math.hypot(dx, dz) * 0.6 + (x < gc.x ? 0.05 : 0);
      }
      cands.push({ x, z, yaw, score: view + stand + back + near, detail: { view, stand, back, near } });
    }
  }
  cands.sort((a, b) => a.score - b.score);
  let best: Spot | null = null;
  for (const c of cands.slice(0, 60)) {
    const b = footprintBox(c.x, c.z, top, c.yaw, f);
    const hidden = hiddenShare(s.eye, b, s.solids) * 8;
    const withBox = { ...s, solids: [...s.solids, b] };   // (the accessory itself may hide some of the room)
    const room = cl ? 2 * Math.min(...clearanceRooms(b, cl, top).map((r) => spotCost(r, withBox))) : 0;
    const score = c.score + hidden + room;
    if (!best || score < best.score) best = { ...c, score, detail: { ...c.detail, hidden, room } };
  }
  return best ?? { x: gc.x + 0.4, z: gc.z + 0.2, yaw: 0, score: Infinity, detail: {} };
}
