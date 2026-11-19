// A top-loading console's hinged lid (the PlayStation's, the Dreamcast's): pressing the eject button pushes it
// down and the lid pops up on its hinge at the back. Pressing the button again, or pushing the lid down (a click
// or a drag), shuts it.
//
// Returns the same shape as the iMac's DVD drive so main.ts can run it in the same place.
import * as THREE from 'three';
import type { OpticalDrive } from './optical-drive';

export type HingedLidSpec = {
  /** Nodes that swing up together. Each turns about its parent's X axis through its own origin, so each must sit on the hinge. */
  nodes: string[];
  /** The eject button: it sinks straight down (its parent's -y) when pressed. */
  button: string;
  /** How far the lid rises, degrees. */
  openDegrees: number;
  /** Button travel, in the button's parent's units. */
  pressDepth: number;
};

const OPEN_SECONDS = 0.45;
const CLOSE_SECONDS = 0.4;
const PRESS_SECONDS = 0.12;   // down; it comes back up at the same speed
const CLICK_MAX_MOVE = 5;     // px: more than this between down and up is a drag, not a click
const DRAG_PX = 110;          // dragging the lid this far down shuts it from fully open

/** null if the model has no lid. */
export function initHingedLid(model: THREE.Object3D, spec: HingedLidSpec, camera: THREE.Camera, canvas: HTMLCanvasElement): OpticalDrive | null {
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
    return buttonMeshes.includes(first.object) || (wanted && lidMeshes.includes(first.object));
  };
  const toggle = () => {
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
  }, { capture: true, signal });
  // Dragging the open lid: it follows the pointer's downward movement, then shuts or springs back on release.
  window.addEventListener('pointermove', (e) => {
    const d = down;
    if (!d || e.pointerId !== d.id || d.onButton || !wanted) return;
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
    if (dragging) {
      dragging = false;
      wanted = phase >= 0.5;   // let go past halfway and it falls shut; otherwise it springs back up
      return;
    }
    if (e.type !== 'pointerup' || Math.hypot(e.clientX - d.x, e.clientY - d.y) > CLICK_MAX_MOVE || !hit(e)) return;
    if (overButton(e)) toggle();
    else { wanted = false; popping = false; pressing = false; }   // pushed the open lid shut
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
    setOpen(open) { wanted = open; },
    update(dt) {
      const step = Math.min(dt, 0.05);
      let moved = false;
      if (pressing) {
        pressT += step / (PRESS_SECONDS * 2);
        if (pressT >= 1) { pressing = false; pressT = 1; }
        moved = true;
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
      wanted = pressing = dragging = popping = false;
      phase = 0;
      pose();
    },
  };
}
