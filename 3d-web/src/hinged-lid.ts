// A top-loading console's hinged lid (the PlayStation's, the Dreamcast's): pressing the eject button pushes it
// down and the lid pops up on its hinge at the back. Pressing the button again, or pushing the lid down (a click
// or a drag), shuts it.
//
// Returns the same shape as the iMac's DVD drive so main.ts can run it in the same place.
import * as THREE from 'three';
import type { OpticalDrive } from './optical-drive';
import { playKey } from './key-sound';

export type HingedLidSpec = {
  /** Nodes that swing up together. Each turns about its parent's X axis through its own origin, so each must sit on the hinge. */
  nodes: string[];
  /** The eject button: it sinks straight down (its parent's -y) when pressed. */
  button: string;
  /** How far the lid rises, degrees. */
  openDegrees: number;
  /** Button travel, in the button's parent's units. */
  pressDepth: number;
  /**
   * The lid itself is dragged round its hinge (0..openDegrees) and has physics, like the iMac G3's I/O door: let go and
   * it swings on with the speed the hand had, falls shut under its weight unless it is nearly upright (hinge friction
   * holds it there), bounces at the stops, and latches with a click. A click flips it fully open, or shuts it when it is
   * open at all. The NES's cartridge flap, whose button is the flap. No pop.
   */
  freeDrag?: boolean;
};

const OPEN_SECONDS = 0.45;
const CLOSE_SECONDS = 0.4;
const PRESS_SECONDS = 0.12;   // down; it comes back up at the same speed
const CLICK_MAX_MOVE = 5;     // px: more than this between down and up is a drag, not a click
const DRAG_PX = 110;          // dragging the lid this far down shuts it from fully open
// freeDrag physics (the same shape as io-door.ts, but the lid hangs from a hinge at the back, so it falls shut)
const GRAVITY = 30;           // rad/s^2 pulling it shut (times cos of the angle: none once it is upright)
const FRICTION = 8;           // rad/s^2: hinge friction; it rests wherever gravity pulls less than this (near upright)
const DAMPING = 2.2;          // 1/s: angular velocity lost
const LATCH = THREE.MathUtils.degToRad(5);   // inside this it is drawn firmly shut
const LATCH_PULL = 900;       // rad/s^2 per rad inside the latch zone
const BOUNCE = 0.3;           // share of speed kept when it hits shut
const BOUNCE_OPEN = 0.08;     // ...and when it hits fully open (the friction holds it there)
const CLICK_KICK = 10;        // rad/s: a click flips it open this hard
const CLOSE_SPEED = 4;        // rad/s: a click pushes an open lid shut this fast
const STEP = 1 / 240;         // s per physics step

/**
 * null if the model has no lid. `onUser(open)`: the user opened or shut it (the button, pushing it shut, a drag let go),
 * not setOpen() (the media scene opens and shuts it around a disc going in).
 */
export function initHingedLid(model: THREE.Object3D, spec: HingedLidSpec, camera: THREE.Camera, canvas: HTMLCanvasElement,
  onUser?: (open: boolean) => void): OpticalDrive | null {
  const lids: THREE.Object3D[] = [];
  let button: THREE.Object3D | undefined;
  model.traverse((o) => {
    // three.js turns spaces in node names into underscores; the original is kept in userData.
    const name = (o.userData?.name as string | undefined) ?? o.name;
    if (spec.nodes.includes(name)) lids.push(o);
    if (name === spec.button) button = o;
  });
  if (!lids.length || !button) return null;
  const buttonNode = button as THREE.Object3D;

  const lidRest = lids.map((l) => l.quaternion.clone());
  // Turned about the parent's X (the hinge runs side to side), whatever the node's own rest rotation.
  const lift = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), -THREE.MathUtils.degToRad(spec.openDegrees));
  const lidOpen = lidRest.map((q) => q.clone().premultiply(lift));
  const buttonRest = buttonNode.position.clone();

  let wanted = false;
  let phase = 0;       // lid: 0 shut .. 1 open
  let pressT = 1;      // button: 0 at rest, rising to 1 fully down, then it is released
  let pressing = false;
  let version = 0;
  let popping = false;  // the lid is springing open from the button, so it overshoots
  let dragging = false; // the lid is following the pointer
  // freeDrag physics
  let speed = 0;                     // rad/s, positive opening
  let closing = false;               // pushed shut by a click
  let latched = true;
  let forced: number | null = null;  // setOpen(): swung to this phase without physics
  let acc = 0, lastT = 0, lastPhase = 0, userAct = false;

  const easeOut = (t: number) => 1 - Math.pow(1 - t, 3);
  // Pops up with a little overshoot and settles.
  const pop = (t: number) => { const c = 2.2; return 1 + (c + 1) * Math.pow(t - 1, 3) + c * Math.pow(t - 1, 2); };

  const pose = () => {
    const t = popping && wanted ? pop(phase) : phase;
    lids.forEach((l, i) => l.quaternion.slerpQuaternions(lidRest[i], lidOpen[i], t));
    const depth = pressing ? Math.sin(Math.min(pressT, 1) * Math.PI) : 0;
    buttonNode.position.copy(buttonRest).y -= spec.pressDepth * easeOut(depth);
    for (const n of [...lids, buttonNode]) n.updateMatrixWorld(true);
    version++;
  };

  // ---- Clicking ------------------------------------------------------------------------------------
  const buttonMeshes: THREE.Object3D[] = [];
  buttonNode.traverse((o) => { if ((o as THREE.Mesh).isMesh) buttonMeshes.push(o); });
  const lidMeshes: THREE.Object3D[] = [];
  for (const l of lids) l.traverse((o) => { if ((o as THREE.Mesh).isMesh) lidMeshes.push(o); });
  const raycaster = new THREE.Raycaster();
  const ndc = new THREE.Vector2();
  const hit = (e: PointerEvent): boolean => {
    const r = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    raycaster.setFromCamera(ndc, camera);
    const first = raycaster.intersectObject(model, true)[0];
    if (!first) return false;
    return buttonMeshes.includes(first.object) || ((wanted || !!spec.freeDrag) && lidMeshes.includes(first.object));
  };

  // freeDrag: the phase whose lid pose puts the grabbed point nearest the pointer on screen. Searched over the whole
  // swing (not a ray against the plane across the hinge: seen from the front, that plane is nearly edge-on).
  const hinge = new THREE.Vector3(), hingeAxis = new THREE.Vector3(), grabArm = new THREE.Vector3();
  let grabPhase = 0;
  const openRad = THREE.MathUtils.degToRad(spec.openDegrees);
  /** Note the hinge and where on the lid the pointer took hold of it (the ray already cast by hit()). */
  const grab = (): void => {
    const lid = lids[0];
    lid.updateWorldMatrix(true, false);
    lid.getWorldPosition(hinge);
    // The hinge is the parent's X (pose() turns the rest rotation about it).
    hingeAxis.set(1, 0, 0).transformDirection(lid.parent!.matrixWorld);
    const p = raycaster.intersectObjects(lidMeshes, false)[0]?.point;
    grabArm.copy(p ?? hinge).sub(hinge);
    grabPhase = phase;
  };
  const tmpQ = new THREE.Quaternion(), tmpV = new THREE.Vector3();
  const pointerPhase = (e: PointerEvent): number => {
    const r = canvas.getBoundingClientRect();
    const px = ((e.clientX - r.left) / r.width) * 2 - 1, py = -((e.clientY - r.top) / r.height) * 2 + 1;
    let best = grabPhase, bestD = Infinity;
    const N = 180;
    for (let i = 0; i <= N; i++) {
      const t = i / N;
      // Opening turns about -X: from the grab pose to phase t is -(t - grabPhase) * openRad about the hinge.
      tmpQ.setFromAxisAngle(hingeAxis, -(t - grabPhase) * openRad);
      tmpV.copy(grabArm).applyQuaternion(tmpQ).add(hinge).project(camera);
      const d = (tmpV.x - px) ** 2 + (tmpV.y - py) ** 2;
      if (d < bestD) { bestD = d; best = t; }
    }
    return best;
  };

  const toggle = () => {
    if (spec.freeDrag) {
      // A click shuts it if it is open at all, otherwise flips it open.
      if (phase * openRad > LATCH * 1.5) { closing = true; latched = false; }
      else { speed = CLICK_KICK; latched = false; }
      userAct = true;
      return;
    }
    wanted = !wanted;
    popping = wanted;
    // Only the button is pressed; pushing the lid down by hand leaves it alone.
    pressing = true;
    pressT = 0;
  };

  const listeners = new AbortController();
  const { signal } = listeners;
  let down: { x: number; y: number; id: number; onButton: boolean; startPhase: number } | null = null;
  const overButton = (e: PointerEvent): boolean => {
    const r = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    raycaster.setFromCamera(ndc, camera);
    const first = raycaster.intersectObject(model, true)[0];
    return !!first && buttonMeshes.includes(first.object);
  };
  canvas.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 || !hit(e)) return;
    e.stopImmediatePropagation();   // keep OrbitControls out of it
    down = { x: e.clientX, y: e.clientY, id: e.pointerId, onButton: overButton(e), startPhase: phase };
    if (spec.freeDrag) { grab(); speed = 0; closing = false; forced = null; lastT = performance.now(); lastPhase = phase; }
  }, { capture: true, signal });
  // freeDrag: the lid follows the pointer round its hinge, from shut or open, and stays where it is let go.
  window.addEventListener('pointermove', (e) => {
    const d = down;
    if (!spec.freeDrag || !d || e.pointerId !== d.id) return;
    if (!dragging && Math.hypot(e.clientX - d.x, e.clientY - d.y) <= CLICK_MAX_MOVE) return;
    dragging = true;
    popping = false;
    pressing = false;
    phase = pointerPhase(e);
    // How fast the hand is turning it, for a flick on letting go (smoothed).
    const now = performance.now(), dt = Math.max(0.001, (now - lastT) / 1000);
    speed = speed * 0.6 + (((phase - lastPhase) * openRad) / dt) * 0.4;
    lastT = now; lastPhase = phase;
    if (phase * openRad > LATCH) latched = false;
    pose();
  }, { signal });
  // Dragging the open lid: it follows the pointer's downward movement, then shuts or springs back on release.
  window.addEventListener('pointermove', (e) => {
    const d = down;
    if (!d || e.pointerId !== d.id || d.onButton || !wanted || spec.freeDrag) return;
    if (!dragging && Math.hypot(e.clientX - d.x, e.clientY - d.y) <= CLICK_MAX_MOVE) return;
    dragging = true;
    popping = false;
    phase = Math.min(Math.max(d.startPhase - (e.clientY - d.y) / DRAG_PX, 0), 1);
    pose();
  }, { signal });
  const up = (e: PointerEvent) => {
    const d = down;
    if (!d || e.pointerId !== d.id) return;
    down = null;
    if (dragging && spec.freeDrag) {
      dragging = false;
      if (performance.now() - lastT > 120) speed = 0;   // the hand had stopped
      userAct = true;
      return;
    }
    if (dragging) {
      dragging = false;
      wanted = phase >= 0.5;   // let go past halfway and it falls shut; otherwise it springs back up
      if (!wanted) onUser?.(false);
      return;
    }
    if (e.type !== 'pointerup' || Math.hypot(e.clientX - d.x, e.clientY - d.y) > CLICK_MAX_MOVE || !hit(e)) return;
    if (overButton(e)) toggle();
    else { wanted = false; popping = false; pressing = false; }   // pushed the open lid shut
    onUser?.(wanted);
  };
  window.addEventListener('pointerup', up, { signal });
  window.addEventListener('pointercancel', up, { signal });
  let hover = false;
  canvas.addEventListener('pointermove', (e) => {
    if (e.buttons) return;
    const over = hit(e);
    if (over) canvas.style.cursor = 'pointer';
    else if (hover && canvas.style.cursor === 'pointer') canvas.style.cursor = '';
    hover = over;
  }, { signal });

  return {
    get open() { return wanted; },
    setOpen(open) { wanted = open; if (spec.freeDrag) { forced = open ? 1 : 0; speed = 0; closing = false; } },
    update(dt) {
      const step = Math.min(dt, 0.05);
      let moved = false;
      if (pressing) {
        pressT += step / (PRESS_SECONDS * 2);
        if (pressT >= 1) { pressing = false; pressT = 1; }
        moved = true;
      }
      if (spec.freeDrag) {
        if (dragging) return;
        if (forced !== null) {
          // setOpen(): swing to it by the tween, then the physics take over.
          phase = forced > phase ? Math.min(phase + step / OPEN_SECONDS, forced) : Math.max(phase - step / CLOSE_SECONDS, forced);
          if (phase === forced) { forced = null; speed = 0; }
          pose();
          return;
        }
        if (phase === 0 && speed === 0 && !closing) return;
        acc = Math.min(acc + step, 0.05);
        while (acc >= STEP) {
          acc -= STEP;
          let ang = phase * openRad;
          const pull = GRAVITY * Math.cos(ang);
          let a = -DAMPING * speed;
          // Hinge friction holds it still where gravity pulls less than it (near upright); a push gets past it.
          if (Math.abs(speed) < 0.05 && pull < FRICTION && !closing) speed = 0;
          else a -= pull + Math.sign(speed) * FRICTION;
          if (ang < LATCH) a -= LATCH_PULL * ang;
          speed += a * STEP;
          if (closing) { speed = -CLOSE_SPEED; if (ang < LATCH) closing = false; }
          let next = ang + speed * STEP;
          if (next <= 0) {
            if (!latched) { latched = true; playKey(true, 0.7); setTimeout(() => playKey(false, 0.8), 45); }
            speed = speed < -0.6 ? -speed * BOUNCE : 0;
            next = 0;
          } else if (next >= openRad) { speed = -Math.abs(speed) * BOUNCE_OPEN; next = openRad; }
          if (next > LATCH * 1.5) latched = false;
          phase = next / openRad;
          if (phase === 0 && speed === 0) break;
        }
        const open = phase > 0.001;
        if (open !== wanted) { wanted = open; if (userAct) onUser?.(open); }
        if (speed === 0 && !closing) userAct = false;
        pose();
        return;
      }
      const target = wanted ? 1 : 0;
      if (!dragging && phase !== target) {
        phase = target > phase
          ? Math.min(phase + step / OPEN_SECONDS, 1)
          : Math.max(phase - step / CLOSE_SECONDS, 0);
        moved = true;
      }
      if (moved) pose();
    },
    get version() { return version; },
    dispose() {
      listeners.abort();
      if (hover) canvas.style.cursor = '';
      wanted = pressing = dragging = popping = closing = false;
      speed = 0; forced = null; latched = true;
      phase = 0;
      pose();
    },
  };
}
