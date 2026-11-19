import * as THREE from 'three';
import type { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';

/**
 * Runtime rig for the iMac G4 arm. The arm keeps its modelled, fixed length. Three joints:
 *   arm     swings on the lower hinge. Hard stop when the arm is fully vertical (backward)
 *   swivel  ±90° (180° total) about the base's vertical axis, carrying arm + display
 *   tilt    35° total: 5° forward of vertical … 30° back (the model rests at 14° back)
 *
 * The GLB already separates the pieces we need:
 *   "Arm motion | lower hinge - rotate local X"  – the arm, origin on the lower hinge
 *   "Display assembly | tilt -14 degrees"        – the display, whose upper hinge barrel
 *                                                  sits exactly on the arm's upper pivot
 * so no model changes are needed: we re-parent the display under a pivot on the arm and
 * put the arm + lower hinge parts under a swivel node at the base axis.
 */

const ARM_NAME = 'Arm motion | lower hinge - rotate local X';
const DISPLAY_NAME = 'Display assembly | tilt -14 degrees';
const DOME_NAME = 'Base | flowing hemispherical polycarbonate shell';
// Root-level parts of the lower hinge that must turn with the swivel (the dished socket is a symmetric disc).
const LOWER_PARTS = [
  'Arm | lower neck hinge insert', 'Arm | lower neck hinge lug',
  'Arm | lower transverse hinge barrel', 'Arm | short lower pivot neck',
];
const UPPER_PIVOT = new THREE.Vector3(0, 0.1419, 0.0354); // arm-local
const PHI0 = Math.atan2(UPPER_PIVOT.z, UPPER_PIVOT.y);    // arm's lean from vertical at rest (≈14°)

const D2R = Math.PI / 180;
export const ARM_MIN = -PHI0;          // arm exactly vertical: can't swing back any further
export const ARM_MAX = 0.9;            // forward limit (the dome stops it sooner)
export const SWIVEL_MAX = 90 * D2R;    // ±90° = 180° total
const REST_LEAN = 14;                  // model's resting lean-back, degrees
const LEAN_MIN = -5, LEAN_MAX = 30;    // 5° forward … 30° back = 35° total
const TILT_MIN = (REST_LEAN - LEAN_MAX) * D2R;
const TILT_MAX = (REST_LEAN - LEAN_MIN) * D2R;
const DOME_MARGIN = 0.004;

export interface Pose { arm: number; swivel: number; tilt: number } // radians (arm/tilt = change from rest)
export interface Rig {
  getPose(): Pose;
  setPose(arm: number, swivel: number, tilt: number): void;
  reset(): void;
  /** Dance for `seconds`, then settle back to where the display was. Calling it while dancing stops it. */
  dance(seconds?: number): void;
  isDancing(): boolean;
  /** Ease the shown pose toward the dragged-to pose; call every frame with seconds elapsed. */
  update(dt: number): void;
  /** Stop listening for drags (the machine is being replaced). */
  dispose(): void;
}

function byName(root: THREE.Object3D, name: string): THREE.Object3D {
  let found: THREE.Object3D | undefined;
  root.traverse((o) => { if ((o.userData?.name ?? o.name) === name) found = o; });
  if (!found) throw new Error(`Rig: node "${name}" not found`);
  return found;
}

export function initRig(model: THREE.Object3D, camera: THREE.Camera, canvas: HTMLCanvasElement, controls: OrbitControls): Rig {
  model.updateMatrixWorld(true);
  const arm = byName(model, ARM_NAME);
  const display = byName(model, DISPLAY_NAME);
  const dome = byName(model, DOME_NAME);

  // Swivel: vertical axis through the base centre (the arm's origin sits on it).
  const swivel = new THREE.Object3D();
  swivel.name = 'Swivel (runtime)';
  arm.parent!.add(swivel);
  swivel.attach(arm);
  for (const n of LOWER_PARTS) swivel.attach(byName(model, n));

  // Tilt joint on the upper hinge, carried by the arm.
  const pivot = new THREE.Object3D();
  pivot.name = 'Display pivot (runtime)';
  pivot.position.copy(UPPER_PIVOT);
  arm.add(pivot);
  pivot.updateMatrixWorld(true);
  pivot.attach(display); // world transform unchanged: rest pose is preserved

  // Dome collision (hemisphere) against points on the display's outline.
  const domeBox = new THREE.Box3().setFromObject(dome);
  const domeCenter = new THREE.Vector3((domeBox.min.x + domeBox.max.x) / 2, domeBox.min.y, (domeBox.min.z + domeBox.max.z) / 2);
  const domeRadius = (domeBox.max.x - domeBox.min.x) / 2 + DOME_MARGIN;
  const probe: THREE.Vector3[] = [];
  for (const x of [-0.2, 0, 0.2]) for (const y of [-0.159, 0, 0.159]) for (const z of [-0.025, 0.005]) probe.push(new THREE.Vector3(x, y, z));
  const tmp = new THREE.Vector3();
  const collides = () => {
    for (const p of probe) {
      display.localToWorld(tmp.copy(p));
      if (tmp.y > domeCenter.y && tmp.distanceTo(domeCenter) < domeRadius) return true;
    }
    return false;
  };

  // Two poses: `goal` is where the pointer wants the display, always a reachable, collision-free
  // pose; `pose` is what is shown, and eases toward the goal each frame (update()) at a limited
  // speed. Pointer input never moves the display directly, so it cannot jump, however the pointer
  // moves or however fast events arrive.
  type P = { a: number; s: number; w: number };
  const pose: P = { a: 0, s: 0, w: 0 };
  let goal: P = { a: 0, s: 0, w: 0 };
  const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));
  const limit = (p: P): P => ({ a: clamp(p.a, ARM_MIN, ARM_MAX), s: clamp(p.s, -SWIVEL_MAX, SWIVEL_MAX), w: clamp(p.w, TILT_MIN, TILT_MAX) });
  const mix = (p: P, q: P, m: number): P => ({ a: p.a + (q.a - p.a) * m, s: p.s + (q.s - p.s) * m, w: p.w + (q.w - p.w) * m });

  function applyRaw(a: number, s: number, w: number) {
    swivel.rotation.y = s;
    arm.rotation.x = a;
    pivot.rotation.x = w - a; // tilt is in world space: swinging the arm doesn't change it
    swivel.updateMatrixWorld(true);
  }
  const apply = (p: P) => applyRaw(p.a, p.s, p.w);

  /**
   * The furthest pose along the straight line from `from` (valid) toward `to` that is within the
   * joint limits and keeps the display clear of the dome. It poses the scene while testing, so
   * callers re-apply the pose they want shown afterwards.
   */
  function reach(from: P, to: P): P {
    to = limit(to);
    apply(to);
    if (!collides()) return to;
    let lo = 0, hi = 1;
    for (let i = 0; i < 12; i++) {
      const m = (lo + hi) / 2;
      apply(mix(from, to, m));
      if (collides()) hi = m; else lo = m;
    }
    return mix(from, to, lo);
  }

  /** Jump straight to a pose (no easing), e.g. reset. */
  function setPose(a: number, s: number, w: number) {
    const p = reach(pose, { a, s, w });
    Object.assign(pose, p);
    goal = { ...p };
    apply(pose);
  }

  // Easing: exponential approach (time constant TAU) capped at MAX_SPEED rad/s per joint.
  const TAU = 0.06, MAX_SPEED = 2.5, EPS = 1e-5;
  // ---- Dance: the arm bobs the display up and down on the beat, with a sway and a nod ----
  const BEAT = 0.8;   // seconds per beat (75 bpm)
  let dancing: { t: number; len: number; from: P } | null = null;
  const smooth = (x: number) => x * x * (3 - 2 * x);
  function danceStep(dt: number) {
    const d = dancing!;
    d.t += dt;
    if (d.t >= d.len) { dancing = null; setPose(d.from.a, d.from.s, d.from.w); return; }
    // Ease in over the first beat and out over the last, so it starts and ends from the resting pose.
    const env = smooth(clamp(Math.min(d.t, d.len - d.t) / (BEAT * 1.5), 0, 1));
    const ph = (d.t / BEAT) * Math.PI * 2;                       // one turn per beat
    // A slow swing from side to side (one sweep per four beats) with a smaller sway on top.
    // Bar position 0..1 over 4 beats; the middle of the dance gets a bouncier double-time bob.
    const accent = 0.75 + 0.25 * Math.sin(ph / 4) ** 2;          // every other beat dips a little deeper
    const bounce = Math.sin(clamp(d.t / d.len, 0, 1) * Math.PI) ** 2;
    const bob = (0.5 - 0.5 * Math.cos(ph)) * accent + 0.12 * bounce * Math.sin(ph * 2);
    const target: P = {
      a: ARM_MIN + 0.02 + 0.5 * bob,                             // arm vertical (display high) to leaning forward (low)
      s: 0.85 * Math.sin(ph / 4) + 0.25 * Math.sin(ph / 2),
      w: 0.22 * Math.sin(ph / 2 + 1) + 0.1 * Math.sin(ph) - 0.02,  // the display nods and cocks back and forth
    };
    const next = reach(pose, mix(d.from, target, env));
    Object.assign(pose, next);
    goal = { ...next };
    apply(pose);
  }
  function dance(seconds = 10) {
    if (dancing) { const f = dancing.from; dancing = null; setPose(f.a, f.s, f.w); return; }
    dancing = { t: 0, len: seconds, from: { ...pose } };
  }

  function update(dt: number) {
    if (dancing) { danceStep(Math.min(dt, 0.05)); return; }
    const da = goal.a - pose.a, ds = goal.s - pose.s, dw = goal.w - pose.w;
    if (Math.abs(da) < EPS && Math.abs(ds) < EPS && Math.abs(dw) < EPS) return;
    dt = Math.min(dt, 0.05);   // a long pause (tab in background) is not a reason to jump
    const k = 1 - Math.exp(-dt / TAU), cap = MAX_SPEED * dt;
    const step = (d: number) => Math.abs(d) < EPS ? d : clamp(d * k, -cap, cap);
    const next = reach(pose, { a: pose.a + step(da), s: pose.s + step(ds), w: pose.w + step(dw) });
    Object.assign(pose, next);
    apply(pose);
  }

  // ---- Pointer interaction ----
  const raycaster = new THREE.Raycaster();
  const ndc = new THREE.Vector2();
  const setRay = (e: PointerEvent) => {
    const r = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    raycaster.setFromCamera(ndc, camera);
  };
  const hitDisplay = (e: PointerEvent): THREE.Intersection | null => {
    setRay(e);
    return raycaster.intersectObject(display, true)[0] ?? null;
  };

  type Drag = { mode: 'move' | 'tilt'; w0: number; y0: number; plane: THREE.Plane; grab: THREE.Vector3 };
  let drag: Drag | null = null;
  const lowerHinge = new THREE.Vector3(0, 0.174, 0); // arm origin, in swivel space

  // Solve for the goal pose that puts the grabbed spot under the pointer: a few damped
  // Gauss-Newton steps from the current goal, each kept within limits and clear of the dome.
  // Damping (LAMBDA2, m^2) and the per-step cap keep it from lurching when the grabbed spot is
  // close to a joint's axis, where a small pointer move would otherwise ask for a large turn.
  const ITER = 8, GAIN = 0.8, STEP = 0.06, LAMBDA2 = 0.004;
  const axis = new THREE.Vector3(), now = new THREE.Vector3(), nl = new THREE.Vector3(), tl = new THREE.Vector3();
  function solveMove(target: THREE.Vector3, grab: THREE.Vector3) {
    let g = { ...goal };
    for (let i = 0; i < ITER; i++) {
      apply(g);
      display.localToWorld(now.copy(grab));
      if (now.distanceToSquared(target) < 1e-8) break;
      // Swivel: about the vertical axis through the base (wherever the model stands), which moves
      // a point (x, z) relative to the axis by θ·(z, −x).
      swivel.getWorldPosition(axis);
      const rx = now.x - axis.x, rz = now.z - axis.z;
      const ex = target.x - now.x, ez = target.z - now.z;
      const dS = clamp(GAIN * (ex * rz - ez * rx) / (rx * rx + rz * rz + LAMBDA2), -STEP, STEP);
      // Arm swing: about the lower hinge's X axis, in swivel space (y, z): moves (y, z) by a·(−z, y).
      swivel.worldToLocal(nl.copy(now)).sub(lowerHinge);
      swivel.worldToLocal(tl.copy(target)).sub(lowerHinge);
      const ey = tl.y - nl.y, ezl = tl.z - nl.z;
      const dA = clamp(GAIN * (-ey * nl.z + ezl * nl.y) / (nl.y * nl.y + nl.z * nl.z + LAMBDA2), -STEP, STEP);
      if (Math.abs(dS) < 1e-6 && Math.abs(dA) < 1e-6) break;
      g = reach(g, { a: g.a + dA, s: g.s + dS, w: g.w });
    }
    goal = g;
    apply(pose);   // the solve posed the scene; put back what is shown
  }

  const listeners = new AbortController();
  const { signal } = listeners;
  canvas.addEventListener('pointerdown', (e) => {
    const hit = hitDisplay(e);
    if (!hit) return;
    if (dancing) { dancing = null; goal = { ...pose }; } // grabbing the display ends the dance where it is
    e.stopImmediatePropagation(); // keep OrbitControls out of it
    e.preventDefault();
    try { canvas.setPointerCapture(e.pointerId); } catch { /* synthetic or already-ended pointer */ }
    const camDir = camera.getWorldDirection(new THREE.Vector3());
    drag = {
      mode: e.shiftKey || e.altKey || e.button === 2 ? 'tilt' : 'move',
      w0: goal.w, y0: e.clientY,
      plane: new THREE.Plane().setFromNormalAndCoplanarPoint(camDir, hit.point),
      grab: display.worldToLocal(hit.point.clone()), // the grabbed spot, in display space
    };
    canvas.style.cursor = 'grabbing';
  }, { capture: true, signal });

  canvas.addEventListener('pointermove', (e) => {
    if (!drag) { canvas.style.cursor = hitDisplay(e) ? 'grab' : ''; return; }
    if (drag.mode === 'tilt') {
      goal = reach(goal, { ...goal, w: drag.w0 + (e.clientY - drag.y0) * 0.008 });
      apply(pose);
      return;
    }
    setRay(e);
    const target = new THREE.Vector3();
    if (!raycaster.ray.intersectPlane(drag.plane, target)) return;
    solveMove(target, drag.grab);
  }, { signal });

  const end = (e: PointerEvent) => {
    if (!drag) return;
    if (canvas.hasPointerCapture(e.pointerId)) canvas.releasePointerCapture(e.pointerId);
    drag = null;
    canvas.style.cursor = hitDisplay(e) ? 'grab' : '';
  };
  canvas.addEventListener('pointerup', end, { signal });
  canvas.addEventListener('pointercancel', end, { signal });
  canvas.addEventListener('contextmenu', (e) => e.preventDefault(), { signal });
  void controls;

  return {
    getPose: () => ({ arm: pose.a, swivel: pose.s, tilt: pose.w }),
    setPose,
    reset: () => { dancing = null; setPose(0, 0, 0); },
    dance,
    isDancing: () => !!dancing,
    update,
    dispose: () => { listeners.abort(); canvas.style.cursor = ''; },
  };
}
