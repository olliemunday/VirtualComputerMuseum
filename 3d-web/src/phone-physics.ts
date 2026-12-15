// A small rigid-body simulation for the iPhone: a box that falls under gravity, lands on the table top (or the
// floor), slides and tumbles, bounces off the room's walls, and can be grabbed and thrown with the pointer.
// It moves the model's own transform; `reset()` puts it back exactly where it started.
import * as THREE from 'three';

const GRAVITY = 9.81;
const MASS = 0.135;                 // kg: the original iPhone
const FRICTION = 0.5;               // wood and glass
const RESTITUTION = 0.22;
const SUBSTEPS = 8;
const ITERATIONS = 5;
const MAX_SPEED = 9;                // m/s: the fastest a throw can go
const GRAB_STIFFNESS = 320;         // 1/s^2: how hard the hand pulls the grabbed point
const GRAB_MAX_ACCEL = 700;         // m/s^2
const SCRAPE_SPEED = 0.35;         // m/s: a corner skidding along a surface faster than this scrapes it
const SCRAPE_EVERY = 0.05;         // s
const IMPACT_SPEED = 1.2;           // m/s: a corner hitting a surface faster than this is reported (scuffs; harder: dents, cracks)

export type PhoneWorld = {
  /** The table: its top is a surface (the phone can slide off its edges). */
  table: THREE.Box3;
  /** The room the phone stays inside (walls, ceiling), when the environment has one. */
  room?: () => THREE.Box3 | undefined;
};

export type PhoneImpact = {
  /** The fastest corner's speed into the surface, m/s. */
  speed: number;
  /** Where it hit: the mean of the corners that hit, in the body's frame (metres from its centre, axes as at rest)... */
  local: THREE.Vector3;
  /** ...and in the world, as the phone is now. */
  world: THREE.Vector3;
  /** The surface's normal (world), pointing out of it: the way the surface pushed the phone. */
  normal: THREE.Vector3;
  /** How many of the box's 8 corners hit: 1 a corner, 2 an edge, 4 a face landing flat. */
  corners: number;
  /** The glass face came down on the surface: its speed and where on it (body frame); null when not. */
  glass: { speed: number; local: THREE.Vector3 } | null;
  /** For an edge (2 corners): the edge's direction (world, unit); null otherwise. */
  edge: THREE.Vector3 | null;
  /** How the hit point was skidding across the surface as it hit (world, m/s, along the surface). */
  slide: THREE.Vector3;
};

/** A corner sliding along a surface (the phone skidding, or being dragged): where, and how fast which way. */
export type PhoneScrape = { world: THREE.Vector3; normal: THREE.Vector3; slide: THREE.Vector3 };

export type PhonePhysics = {
  enabled: boolean;
  /** Bumped whenever the phone moved (the shadow map needs redrawing). */
  readonly version: number;
  readonly grabbing: boolean;
  setEnabled(on: boolean): void;
  /** Take hold of the phone where the pointer is. False when it is not over the phone. */
  grab(e: PointerEvent): boolean;
  moveGrab(e: PointerEvent): void;
  release(): void;
  update(dt: number): void;
  /** Back to the starting pose, at rest. */
  reset(): void;
  isOver(e: PointerEvent): boolean;
  /** A hit on a surface (see PhoneImpact). */
  onImpact?: (hit: PhoneImpact) => void;
  /** A corner skidding along a surface faster than SCRAPE_SPEED (at most every SCRAPE_EVERY s). */
  onScrape?: (scrape: PhoneScrape) => void;
};

export function initPhonePhysics(model: THREE.Object3D, camera: THREE.Camera, canvas: HTMLCanvasElement, world: PhoneWorld): PhonePhysics {
  model.updateWorldMatrix(true, true);
  const rest = { p: model.position.clone(), q: model.quaternion.clone() };
  // The box is measured with the model un-tilted (a leant-back iPad would otherwise get a fat world-aligned box),
  // then the body starts tilted as the model is: its axes are the model's own.
  model.quaternion.identity(); model.updateWorldMatrix(true, true);
  const box0 = new THREE.Box3().setFromObject(model);
  model.quaternion.copy(rest.q); model.updateWorldMatrix(true, true);
  const half = box0.getSize(new THREE.Vector3()).multiplyScalar(0.5);
  // Where the box's centre is from the model's origin, in the body's frame.
  const local = box0.getCenter(new THREE.Vector3()).sub(rest.p);
  const centre0 = rest.p.clone().add(local.clone().applyQuaternion(rest.q));
  // The model's origin relative to the body's centre, in the body's frame.
  const offset = local.clone().negate();

  // The body: centre, orientation, velocities.
  const c = centre0.clone(), q = rest.q.clone(), v = new THREE.Vector3(), w = new THREE.Vector3();
  const inertia = new THREE.Vector3(
    MASS / 3 * (half.y * half.y + half.z * half.z),
    MASS / 3 * (half.x * half.x + half.z * half.z),
    MASS / 3 * (half.x * half.x + half.y * half.y));
  const corners: THREE.Vector3[] = [];
  for (const sx of [-1, 1]) for (const sy of [-1, 1]) for (const sz of [-1, 1]) corners.push(new THREE.Vector3(sx * half.x, sy * half.y, sz * half.z));

  let enabled = false, version = 0, asleep = true, clock = 0, lastImpact = -1;
  const frontAxis = new THREE.Vector3();
  // The corners that hit this step (a bit each), the fastest, and the glass face's share.
  let hitMask = 0, frontMask = 0, hitSpeed = 0, frontSpeed = 0;
  const hitNormal = new THREE.Vector3(), hitSlide = new THREE.Vector3();
  // The fastest-skidding corner in contact this step.
  let scrapeSpeed = 0, lastScrape = -1;
  const scrapeAt = new THREE.Vector3(), scrapeNormal = new THREE.Vector3(), scrapeSlide = new THREE.Vector3();
  let grabbed: { local: THREE.Vector3; target: THREE.Vector3; plane: THREE.Plane; id: number } | null = null;

  // --- helpers (module-scope temporaries, to keep the step allocation-free) ---
  const tmpA = new THREE.Vector3(), tmpB = new THREE.Vector3(), tmpC = new THREE.Vector3(), tmpD = new THREE.Vector3();
  const qInv = new THREE.Quaternion();
  /** I^-1 * x, with I in world space: rotate into the body, scale, rotate back. */
  const invInertia = (x: THREE.Vector3, out: THREE.Vector3) => {
    qInv.copy(q).invert();
    out.copy(x).applyQuaternion(qInv);
    out.set(out.x / inertia.x, out.y / inertia.y, out.z / inertia.z).applyQuaternion(q);
    return out;
  };
  const applyImpulse = (j: THREE.Vector3, r: THREE.Vector3) => {
    v.addScaledVector(j, 1 / MASS);
    w.add(invInertia(tmpA.copy(r).cross(j), tmpB));
  };
  /** 1/m + n . ((I^-1 (r x n)) x r): the inverse effective mass along n at the contact. */
  const effMass = (n: THREE.Vector3, r: THREE.Vector3) => {
    tmpA.copy(r).cross(n);
    invInertia(tmpA, tmpB).cross(r);
    return 1 / MASS + n.dot(tmpB);
  };

  // The surfaces the corners can hit.
  type Plane = { n: THREE.Vector3; d: number; /** Only counts when the corner is over this rectangle (the table top). */ rect?: THREE.Box3 };
  const planes = (): Plane[] => {
    const list: Plane[] = [
      { n: new THREE.Vector3(0, 1, 0), d: 0 },   // the floor
      { n: new THREE.Vector3(0, 1, 0), d: world.table.max.y, rect: world.table },
    ];
    const room = world.room?.();
    if (room) {
      const m = 0.02;
      list.push(
        { n: new THREE.Vector3(1, 0, 0), d: room.min.x + m }, { n: new THREE.Vector3(-1, 0, 0), d: -(room.max.x - m) },
        { n: new THREE.Vector3(0, 0, 1), d: room.min.z + m }, { n: new THREE.Vector3(0, 0, -1), d: -(room.max.z - m) },
        { n: new THREE.Vector3(0, -1, 0), d: -(room.max.y - m) });
    }
    return list;
  };

  function step(dt: number) {
    // Gravity and the hand.
    v.y -= GRAVITY * dt;
    if (grabbed) {
      const r = tmpC.copy(grabbed.local).applyQuaternion(q);
      const pw = tmpD.copy(c).add(r);
      const vp = new THREE.Vector3().copy(w).cross(r).add(v);
      const accel = new THREE.Vector3().copy(grabbed.target).sub(pw).multiplyScalar(GRAB_STIFFNESS)
        .addScaledVector(vp, -2 * Math.sqrt(GRAB_STIFFNESS) * 0.85);
      if (accel.length() > GRAB_MAX_ACCEL) accel.setLength(GRAB_MAX_ACCEL);
      applyImpulse(accel.multiplyScalar(MASS * dt), r.clone());
      w.multiplyScalar(1 / (1 + 7 * dt));   // a held phone does not spin wildly
    }
    v.multiplyScalar(1 / (1 + 0.05 * dt));
    w.multiplyScalar(1 / (1 + 0.25 * dt));
    if (v.length() > MAX_SPEED) v.setLength(MAX_SPEED);
    if (w.length() > 40) w.setLength(40);

    // Integrate.
    c.addScaledVector(v, dt);
    const dq = new THREE.Quaternion(w.x * dt * 0.5, w.y * dt * 0.5, w.z * dt * 0.5, 0).multiply(q);
    q.set(q.x + dq.x, q.y + dq.y, q.z + dq.z, q.w + dq.w).normalize();

    // Contacts: every corner against every surface.
    clock += dt;
    hitMask = 0; frontMask = 0; hitSpeed = 0; frontSpeed = 0; scrapeSpeed = 0;
    frontAxis.set(0, 0, 1).applyQuaternion(q);
    const list = planes();
    for (let it = 0; it < ITERATIONS; it++) {
      let deepest = 0, push: THREE.Vector3 | null = null;
      for (let ci = 0; ci < corners.length; ci++) {
        const corner = corners[ci];
        const r = tmpC.copy(corner).applyQuaternion(q);
        const p = tmpD.copy(c).add(r);
        for (const pl of list) {
          const pen = pl.d - pl.n.dot(p);
          if (pen <= 0) continue;
          if (pl.rect) {
            // The table top: only for a corner over it that has come down on to it (not one below the table).
            if (p.x < pl.rect.min.x || p.x > pl.rect.max.x || p.z < pl.rect.min.z || p.z > pl.rect.max.z) continue;
            if (pen > 0.06 || c.y < pl.d) continue;
          }
          const rr = r.clone();
          const vp = new THREE.Vector3().copy(w).cross(rr).add(v);
          const vn = vp.dot(pl.n);
          if (it === 0) {
            // Skidding along it (before this step's friction).
            const ts = Math.sqrt(Math.max(0, vp.lengthSq() - vn * vn));
            if (ts > scrapeSpeed) { scrapeSpeed = ts; scrapeAt.copy(p); scrapeNormal.copy(pl.n); scrapeSlide.copy(vp).addScaledVector(pl.n, -vn); }
          }
          if (vn < 0) {
            if (-vn > IMPACT_SPEED) {
              hitMask |= 1 << ci;
              if (-vn > hitSpeed) { hitSpeed = -vn; hitNormal.copy(pl.n); hitSlide.copy(vp).addScaledVector(pl.n, -vn); }
              // The glass (the +z face) coming down on the surface.
              if (corner.z > 0 && pl.n.dot(frontAxis) < -0.5) { frontMask |= 1 << ci; frontSpeed = Math.max(frontSpeed, -vn); }
            }
            const e = vn < -0.6 ? RESTITUTION : 0;
            const j = -(1 + e) * vn / effMass(pl.n, rr);
            applyImpulse(new THREE.Vector3().copy(pl.n).multiplyScalar(j), rr);
            // Friction against the sliding that is left.
            const vp2 = new THREE.Vector3().copy(w).cross(rr).add(v);
            const vt = vp2.addScaledVector(pl.n, -vp2.dot(pl.n));
            const speed = vt.length();
            if (speed > 1e-5) {
              const t = vt.divideScalar(speed);
              const jt = Math.min(speed / effMass(t, rr), FRICTION * j);
              applyImpulse(t.multiplyScalar(-jt), rr);
            }
          }
          if (pen > deepest) { deepest = pen; push = pl.n; }
        }
      }
      if (push && it === ITERATIONS - 1) c.addScaledVector(push, deepest * 0.85);
    }
    if (hitMask && clock - lastImpact > 0.25) {
      lastImpact = clock;
      writeModel();   // (the model where the body is now, for whoever finds the hit on it)
      const mean = (mask: number) => {
        const sum = new THREE.Vector3();
        let n = 0;
        corners.forEach((k, i) => { if (mask & (1 << i)) { sum.add(k); n++; } });
        return { at: sum.divideScalar(n), n };
      };
      const all = mean(hitMask);
      let edge: THREE.Vector3 | null = null;
      if (all.n === 2) {
        const [i, j] = corners.map((_, k) => k).filter((k) => hitMask & (1 << k));
        edge = corners[i].clone().sub(corners[j]).applyQuaternion(q).normalize();
      }
      api.onImpact?.({
        edge, slide: hitSlide.clone(),
        speed: hitSpeed, local: all.at, corners: all.n, normal: hitNormal.clone(),
        world: all.at.clone().applyQuaternion(q).add(c),
        glass: frontMask ? { speed: frontSpeed, local: mean(frontMask).at } : null,
      });
    }
    if (scrapeSpeed > SCRAPE_SPEED && clock - lastScrape > SCRAPE_EVERY) {
      lastScrape = clock;
      writeModel();
      api.onScrape?.({ world: scrapeAt.clone(), normal: scrapeNormal.clone(), slide: scrapeSlide.clone() });
    }
  }

  function writeModel() {
    model.quaternion.copy(q);
    model.position.copy(c).addScaledVector(tmpA.copy(offset).applyQuaternion(q), 1);
    model.updateMatrixWorld(true);
    version++;
  }

  function update(dt: number) {
    if (!enabled) return;
    if (asleep && !grabbed) return;
    dt = Math.min(dt, 1 / 30);
    for (let i = 0; i < SUBSTEPS; i++) step(dt / SUBSTEPS);
    // At rest: stop.
    if (!grabbed && v.length() < 0.02 && w.length() < 0.08 && c.y - half.y * 0 > -10) {
      // only when something is holding it up: its lowest corner is on a surface
      let low = Infinity;
      for (const corner of corners) low = Math.min(low, tmpA.copy(corner).applyQuaternion(q).add(c).y);
      const onTable = c.x >= world.table.min.x && c.x <= world.table.max.x && c.z >= world.table.min.z && c.z <= world.table.max.z;
      if (Math.abs(low - world.table.max.y) < 0.002 && onTable || Math.abs(low) < 0.002) { v.set(0, 0, 0); w.set(0, 0, 0); asleep = true; }
    }
    writeModel();
  }

  // --- the pointer ---
  const raycaster = new THREE.Raycaster(), ndc = new THREE.Vector2();
  const ray = (e: PointerEvent) => {
    const r = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    raycaster.setFromCamera(ndc, camera);
  };
  const isOver = (e: PointerEvent) => { if (!enabled) return false; ray(e); return raycaster.intersectObject(model, true).length > 0; };

  function grab(e: PointerEvent) {
    if (!enabled) return false;
    ray(e);
    const hit = raycaster.intersectObject(model, true)[0];
    if (!hit) return false;
    const point = hit.point.clone();
    const plane = new THREE.Plane().setFromNormalAndCoplanarPoint(camera.getWorldDirection(new THREE.Vector3()).negate(), point);
    qInv.copy(q).invert();
    grabbed = { local: point.clone().sub(c).applyQuaternion(qInv), target: point.clone(), plane, id: e.pointerId };
    asleep = false;
    try { canvas.setPointerCapture(e.pointerId); } catch { /* synthetic or already released */ }
    return true;
  }
  function moveGrab(e: PointerEvent) {
    if (!grabbed || e.pointerId !== grabbed.id) return;
    ray(e);
    const p = raycaster.ray.intersectPlane(grabbed.plane, tmpA);
    if (!p) return;
    // Never pull it through the table or the floor.
    const floor = 0.01;
    grabbed.target.copy(p);
    if (grabbed.target.y < floor) grabbed.target.y = floor;
    asleep = false;
  }
  function release() { grabbed = null; }

  function reset() {
    grabbed = null;
    v.set(0, 0, 0); w.set(0, 0, 0);
    c.copy(centre0); q.copy(rest.q);
    asleep = true;
    model.position.copy(rest.p); model.quaternion.copy(rest.q);
    model.updateMatrixWorld(true);
    version++;
  }

  const api: PhonePhysics = {
    get enabled() { return enabled; },
    set enabled(on: boolean) { this.setEnabled(on); },
    get version() { return version; },
    get grabbing() { return grabbed !== null; },
    setEnabled(on: boolean) {
      if (on === enabled) return;
      enabled = on;
      if (!on) reset();            // physics off: back where it started (standing on its edge, until it is touched)
    },
    grab, moveGrab, release, update, reset, isOver,
  };
  return api;
}
