// The iMac G3's I/O door: the hinged flap over the ports on its right side.
//
//  - Drag it to move it by hand: it follows the pointer round its hinge, between shut and fully open.
//    Let go and it falls open under its own weight (it hangs from the bottom edge), and a flick of the
//    drag throws it. Click it to pop it open (it falls), or, when it is open, to push it shut.
//  - It latches: the last few degrees it is drawn firmly in, it bounces back a touch and clicks, and
//    shut it stays shut.
//  - The hinge is the door's bottom edge. The model has the door as one mesh with no pivot, so the
//    hinge is worked out from the mesh itself (doorFrame): the door is a flat-ish plate, so its
//    principal axes give the long edge (the hinge line), "up" in its plane, and the way it faces.
import * as THREE from 'three';
import { playKey } from './key-sound';

const CLICK_MAX_MOVE = 5;    // px: a press that moves less than this is a click, not a drag
const GRAVITY = 30;       // rad/s^2: how hard it falls open (times sin of the angle)
const DAMPING = 2.2;      // 1/s: angular velocity lost
const LATCH = THREE.MathUtils.degToRad(5);   // inside this it is drawn firmly in; further open it falls
const LATCH_PULL = 900;   // rad/s^2 per rad inside the latch zone
const BOUNCE = 0.3;       // share of speed kept when it hits shut (or fully open)
const CLICK_KICK = 4;  // rad/s: a click pops it ajar this hard
const CLOSE_SPEED = 4;    // rad/s: a click pushes an open door shut this fast
const STEP = 1 / 240;     // s per physics step

/** The door's own frame in the world, with it shut. */
export type DoorFrame = {
  /** Centre of the door's bounding box in its own frame. */
  centre: THREE.Vector3;
  /** Along the hinge line (the door's long edge), pointing towards +z. */
  along: THREE.Vector3;
  /** In the door's plane, from the hinge up the door. */
  up: THREE.Vector3;
  /** Out of the door's face. */
  out: THREE.Vector3;
  /** The door's extents from `centre` along each axis: [min, max]. */
  a: [number, number];
  u: [number, number];
  n: [number, number];
  /** The middle of the hinge line (bottom edge, middle of the door's thickness). */
  pivot: THREE.Vector3;
  /** Axis to turn about so that a positive angle swings the door open (up towards out). */
  axis: THREE.Vector3;
};

/** The door's frame from its (shut) mesh, or, for a door that is not a mesh, every mesh under it (a door of several materials loads as a group: the SGI Indigo2's bezel). `outHint` is roughly the way it faces. */
export function doorFrame(door: THREE.Object3D, outHint: THREE.Vector3): DoorFrame {
  door.updateWorldMatrix(true, true);
  const pts: THREE.Vector3[] = [];
  // A door that is a mesh is measured by its own geometry (not its children: the G3's finger grommet).
  const meshes: THREE.Mesh[] = [];
  if ((door as THREE.Mesh).isMesh) meshes.push(door as THREE.Mesh);
  else door.traverse((o) => { if ((o as THREE.Mesh).isMesh) meshes.push(o as THREE.Mesh); });
  for (const m of meshes) {
    const pos = m.geometry.getAttribute('position');
    for (let i = 0; i < pos.count; i++) pts.push(new THREE.Vector3().fromBufferAttribute(pos, i).applyMatrix4(m.matrixWorld));
  }
  const c = new THREE.Vector3();
  for (const p of pts) c.add(p);
  c.divideScalar(pts.length);
  // Covariance and its principal axes by power iteration.
  const M = [[0, 0, 0], [0, 0, 0], [0, 0, 0]];
  const d = new THREE.Vector3();
  for (const p of pts) {
    d.subVectors(p, c);
    const v = [d.x, d.y, d.z];
    for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) M[i][j] += v[i] * v[j];
  }
  const principal = (against: THREE.Vector3[]) => {
    const x = new THREE.Vector3(1, 0.3, 0.2);
    for (let k = 0; k < 100; k++) {
      const y = new THREE.Vector3(
        M[0][0] * x.x + M[0][1] * x.y + M[0][2] * x.z,
        M[1][0] * x.x + M[1][1] * x.y + M[1][2] * x.z,
        M[2][0] * x.x + M[2][1] * x.y + M[2][2] * x.z);
      for (const e of against) y.addScaledVector(e, -y.dot(e));
      x.copy(y).normalize();
    }
    return x;
  };
  const along = principal([]);
  const up = principal([along]);
  const out = new THREE.Vector3().crossVectors(along, up).normalize();
  if (along.z < 0) along.negate();
  if (up.y < 0) up.negate();
  if (out.dot(outHint) < 0) out.negate();
  // Re-orthogonalise after the flips.
  up.addScaledVector(along, -up.dot(along)).normalize();
  const ext = (axis: THREE.Vector3): [number, number] => {
    let lo = Infinity, hi = -Infinity;
    for (const p of pts) { const t = d.subVectors(p, c).dot(axis); lo = Math.min(lo, t); hi = Math.max(hi, t); }
    return [lo, hi];
  };
  const a = ext(along), u = ext(up), n = ext(out);
  const pivot = c.clone().addScaledVector(along, (a[0] + a[1]) / 2).addScaledVector(up, u[0]).addScaledVector(out, (n[0] + n[1]) / 2);
  const axis = along.clone();
  if (new THREE.Vector3().crossVectors(axis, up).dot(out) < 0) axis.negate();
  return { centre: c, along, up, out, a, u, n, pivot, axis };
}

export type IoDoor = {
  /** 0 shut .. 1 fully open. */
  readonly openness: number;
  /** Advance the physics; call every frame. */
  update(dt: number): void;
  /** Changes whenever the door moves (for redrawing shadows). */
  readonly version: number;
  dispose(): void;
};

/**
 * @param door      the door mesh (its children, the finger grommet, go with it)
 * @param occluders what can hide it from the pointer (the machine's shell, the keyboard, the mouse)
 */
export function initIoDoor(door: THREE.Object3D, outHint: THREE.Vector3, maxDegrees: number, occluders: THREE.Object3D[],
  camera: THREE.Camera, canvas: HTMLCanvasElement, onChange?: () => void): IoDoor {
  const f = doorFrame(door, outHint);
  const parent = door.parent!;
  parent.updateWorldMatrix(true, false);
  // The hinge: a pivot in the door's parent, at the hinge line, that the door hangs from.
  const pivot = new THREE.Group();
  pivot.name = 'iMac_G3_IO_Door_Hinge';
  pivot.position.copy(parent.worldToLocal(f.pivot.clone()));
  parent.add(pivot);
  pivot.updateMatrixWorld(true);
  pivot.attach(door);
  const parentQ = parent.getWorldQuaternion(new THREE.Quaternion());
  const axisLocal = f.axis.clone().applyQuaternion(parentQ.clone().invert());
  const max = THREE.MathUtils.degToRad(maxDegrees);

  let angle = 0, speed = 0, version = 0, dragging = false, latched = true, closing = false, acc = 0;
  const set = (a: number) => {
    angle = THREE.MathUtils.clamp(a, 0, max);
    pivot.quaternion.setFromAxisAngle(axisLocal, angle);
    pivot.updateMatrixWorld(true);
    version++;
    onChange?.();
  };
  /** The latch's click: once each time it shuts. */
  const click = () => { if (latched) return; latched = true; playKey(true, 0.7); setTimeout(() => playKey(false, 0.8), 45); };

  const raycaster = new THREE.Raycaster();
  const ndc = new THREE.Vector2();
  const setRay = (e: PointerEvent) => {
    const r = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    raycaster.setFromCamera(ndc, camera);
  };
  const overDoor = (e: PointerEvent): boolean => {
    setRay(e);
    const hit = raycaster.intersectObject(door, true)[0];
    if (!hit) return false;
    const first = raycaster.intersectObjects(occluders, true)[0];
    return !first || first.distance > hit.distance - 0.003;
  };

  // Where the pointer is, as an angle about the hinge: the ray meets the plane through the hinge at right angles to it.
  const plane = new THREE.Plane();
  const pointerAngle = (e: PointerEvent): number | null => {
    plane.setFromNormalAndCoplanarPoint(f.axis, f.pivot);
    setRay(e);
    const p = raycaster.ray.intersectPlane(plane, new THREE.Vector3());
    if (!p) return null;
    p.sub(f.pivot);
    // In that plane, `up` is angle 0 and `out` is a quarter turn open (positive).
    return Math.atan2(p.dot(f.out), p.dot(f.up));
  };

  const listeners = new AbortController();
  const { signal } = listeners;
  let down: { x: number; y: number; id: number; grab: number; from: number; moved: boolean; last: number; t: number } | null = null;
  let hover = false;

  canvas.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 || !overDoor(e)) return;
    e.stopImmediatePropagation();   // keep OrbitControls out of it
    e.preventDefault();
    try { canvas.setPointerCapture(e.pointerId); } catch { /* synthetic or already-ended pointer */ }
    down = { x: e.clientX, y: e.clientY, id: e.pointerId, grab: pointerAngle(e) ?? 0, from: angle, moved: false, last: angle, t: performance.now() };
    speed = 0; closing = false;
    dragging = true;   // held: it does not fall
  }, { capture: true, signal });

  canvas.addEventListener('pointermove', (e) => {
    if (!down) {
      if (e.buttons) return;
      const over = overDoor(e);
      if (over) canvas.style.cursor = 'pointer';
      else if (hover && canvas.style.cursor === 'pointer') canvas.style.cursor = '';
      hover = over;
      return;
    }
    if (!down.moved && Math.hypot(e.clientX - down.x, e.clientY - down.y) <= CLICK_MAX_MOVE) return;
    down.moved = true;
    dragging = true;
    const a = pointerAngle(e);
    if (a === null) return;
    // The door follows the pointer round the hinge, from where it was grabbed.
    let d = a - down.grab;
    d = Math.atan2(Math.sin(d), Math.cos(d));
    const to = THREE.MathUtils.clamp(down.from + d, 0, max);
    // How fast the hand is turning it, for a flick on letting go (smoothed).
    const now = performance.now(), dt = Math.max(0.001, (now - down.t) / 1000);
    speed = speed * 0.6 + ((to - down.last) / dt) * 0.4;
    down.last = to; down.t = now;
    if (to > LATCH) latched = false;
    set(to);
  }, { signal });

  const end = (e: PointerEvent) => {
    if (!down) return;
    if (canvas.hasPointerCapture(e.pointerId)) canvas.releasePointerCapture(e.pointerId);
    const d = down;
    down = null;
    dragging = false;
    // A click pops it ajar; after a drag it goes on with the speed the hand had (none if the hand had stopped).
    if (!d.moved && e.type === 'pointerup') {
      if (angle > LATCH * 1.5) { closing = true; latched = false; } else { speed = CLICK_KICK; latched = false; }
    }
    else if (performance.now() - d.t > 120) speed = 0;
    canvas.style.cursor = overDoor(e) ? 'pointer' : '';
  };
  canvas.addEventListener('pointerup', end, { signal });
  canvas.addEventListener('pointercancel', end, { signal });

  return {
    get openness() { return angle / max; },
    get version() { return version; },
    update(dt) {
      if (dragging) return;
      if (angle === 0 && speed === 0) return;
      acc = Math.min(acc + dt, 0.05);
      while (acc >= STEP) {
        acc -= STEP;
        // Falls open under its weight, slowed by friction; inside the latch it is drawn firmly shut.
        let a = GRAVITY * Math.sin(angle) - DAMPING * speed;
        if (angle < LATCH) a -= LATCH_PULL * angle;
        speed += a * STEP;
        if (closing) { speed = -CLOSE_SPEED; if (angle < LATCH) closing = false; }   // pushed shut by hand
        let next = angle + speed * STEP;
        if (next <= 0) {
          // Hit shut: it bounces back a touch, and clicks.
          click();
          speed = speed < -0.6 ? -speed * BOUNCE : 0;
          next = 0;
        } else if (next >= max) { speed = -Math.abs(speed) * BOUNCE; next = max; }
        if (next > LATCH * 1.5) latched = false;
        if (next !== angle) set(next);
        if (angle === 0 && speed === 0) break;
      }
    },
    dispose() {
      listeners.abort();
      if (hover || down) canvas.style.cursor = '';
      down = null;
      set(0);
      pivot.attach(door);
      parent.attach(door);
      parent.remove(pivot);
    },
  };
}
