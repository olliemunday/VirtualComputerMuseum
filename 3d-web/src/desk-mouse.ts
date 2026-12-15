// The desk mouse (the Apple Pro Mouse in front of the iMac G4): drag it around the table top.
//
// It slides on the table: the grabbed spot follows the pointer across a horizontal plane at its
// own height. It stays on the table and does not pass through the keyboard or the machine's base;
// against them it slides along their edge, and it stops at a gap too narrow for it, or where its
// cable runs out (the cable decides, see cable.ts: it does not stretch). Moves are taken in small steps, so however fast the pointer goes, the mouse never
// jumps across an obstacle.
import * as THREE from 'three';

const STEP = 0.004;     // metres per collision step
const CLICK_MAX_MOVE = 5;    // px: a press that moves less than this and is let go of soon is a click
const CLICK_MAX_MS = 500;
const PRESS_DEPTH = 0.0008;  // metres the shell dips when clicked (the whole Pro Mouse is the button)
const PRESS_MS = 90;
const MARGIN = 0.004;   // gap kept from obstacles and the table edge

export type DeskMouse = {
  /** Changes whenever the mouse moves (for redrawing shadows). */
  readonly pose: string;
  /**
   * Slide the mouse by (dx, dz) metres on the table, as a hand would (used to mirror input going to
   * the Mac). It stops at obstacles and when the cable is taut, like a drag. Does not call onMove.
   */
  nudge(dx: number, dz: number): void;
  /** Hold button part `i` of `buttons` down or let it up (the hand clicks while the Mac has the mouse). */
  hold(i: number, down: boolean): void;
  dispose(): void;
};

export type DeskMouseOptions = {
  /** Called when a drag ends. */
  onDrop?: () => void;
  /**
   * Called when the mouse is clicked (pressed and let go of without moving it), with the index in
   * `buttons` of the button clicked, or -1 (the shell, or a mouse without separate buttons).
   */
  onClick?: (button: number) => void;
  /** Separate button parts (children of the mouse): clicking one presses just it, and onClick says which. */
  buttons?: THREE.Object3D[];
  /** The shell does not click or dip when pressed (a mouse with buttons: only they do); it can still be dragged. */
  inertShell?: boolean;
  /** Called as a drag moves the mouse, with how far it went (metres on the table, x and z). */
  onMove?: (dx: number, dz: number) => void;
  /** Its cable: given where the mouse wants to go, says where it can (see cable.ts). */
  tether?: (to: THREE.Vector3) => { pos: THREE.Vector3; commit(): void };
  /**
   * The parts that make up the machine, when `base` also holds the mouse, keyboard and so on (a
   * model with its own mouse): its footprint and what hides the mouse from the pointer come from
   * these only.
   */
  baseParts?: THREE.Object3D[];
};

type Rect = { minX: number; maxX: number; minZ: number; maxZ: number };

/**
 * @param mouse   the mouse object (moved in its parent's space, which must not be rotated or scaled)
 * @param table   the table it stands on (its bounds limit where the mouse can go)
 * @param blockers objects it cannot pass through, by footprint (e.g. the keyboard)
 * @param base    the machine: the parts standing on the table form a round footprint it avoids
 */
export function initDeskMouse(mouse: THREE.Object3D, table: THREE.Object3D, blockers: THREE.Object3D[],
  base: THREE.Object3D | null, camera: THREE.Camera, canvas: HTMLCanvasElement,
  { onDrop, onClick, onMove, tether, baseParts, buttons = [], inertShell }: DeskMouseOptions = {}): DeskMouse {
  const meshes: THREE.Mesh[] = [];
  mouse.traverse((o) => { if ((o as THREE.Mesh).isMesh) meshes.push(o as THREE.Mesh); });

  // Footprints, in world x/z. The mouse's is taken relative to its position.
  mouse.updateMatrixWorld(true);
  const mbox = new THREE.Box3().setFromObject(mouse);
  const mpos = mouse.getWorldPosition(new THREE.Vector3());
  const foot: Rect = { minX: mbox.min.x - mpos.x, maxX: mbox.max.x - mpos.x, minZ: mbox.min.z - mpos.z, maxZ: mbox.max.z - mpos.z };
  const tbox = new THREE.Box3().setFromObject(table);
  const area: Rect = {
    minX: tbox.min.x + MARGIN - foot.minX, maxX: tbox.max.x - MARGIN - foot.maxX,
    minZ: tbox.min.z + MARGIN - foot.minZ, maxZ: tbox.max.z - MARGIN - foot.maxZ,
  };
  // Each box obstacle grown by the mouse's footprint: the mouse's position must stay outside it.
  const boxes: Rect[] = blockers.map((b) => {
    const r = new THREE.Box3().setFromObject(b);
    return { minX: r.min.x - MARGIN - foot.maxX, maxX: r.max.x + MARGIN - foot.minX, minZ: r.min.z - MARGIN - foot.maxZ, maxZ: r.max.z + MARGIN - foot.minZ };
  });
  // The base: everything of the machine that touches the table top, as a circle.
  let disc: { x: number; z: number; r: number } | null = null;
  const baseRoots = baseParts ?? (base ? [base] : []);
  if (baseRoots.length) {
    const top = tbox.max.y, u = new THREE.Box3(), b = new THREE.Box3();
    for (const root of baseRoots) root.traverse((o) => {
      if (!(o as THREE.Mesh).isMesh) return;
      b.setFromObject(o);
      if (b.min.y < top + 0.01) u.union(b);
    });
    if (!u.isEmpty()) {
      const c = u.getCenter(new THREE.Vector3()), s = u.getSize(new THREE.Vector3());
      disc = { x: c.x, z: c.z, r: Math.max(s.x, s.z) / 2 + MARGIN };
    }
  }

  /** Push world position `p` (x, z) out of every obstacle and back onto the table. */
  const resolve = (p: THREE.Vector3) => {
    for (const r of boxes) {
      if (p.x <= r.minX || p.x >= r.maxX || p.z <= r.minZ || p.z >= r.maxZ) continue;
      // Out the nearest side (with small steps, the side it came in through).
      const d = [p.x - r.minX, r.maxX - p.x, p.z - r.minZ, r.maxZ - p.z];
      const i = d.indexOf(Math.min(...d));
      if (i === 0) p.x = r.minX; else if (i === 1) p.x = r.maxX; else if (i === 2) p.z = r.minZ; else p.z = r.maxZ;
    }
    if (disc) {
      // Nearest point of the mouse's footprint to the disc's centre.
      const nx = THREE.MathUtils.clamp(disc.x, p.x + foot.minX, p.x + foot.maxX);
      const nz = THREE.MathUtils.clamp(disc.z, p.z + foot.minZ, p.z + foot.maxZ);
      let dx = nx - disc.x, dz = nz - disc.z;
      const len = Math.hypot(dx, dz);
      if (len < disc.r) {
        if (len < 1e-6) { dx = p.x - disc.x; dz = p.z - disc.z; }
        const l = Math.hypot(dx, dz) || 1;
        const push = disc.r - len;
        p.x += (dx / l) * push;
        p.z += (dz / l) * push;
      }
    }
    p.x = THREE.MathUtils.clamp(p.x, area.minX, area.maxX);
    p.z = THREE.MathUtils.clamp(p.z, area.minZ, area.maxZ);
  };

  const EPS = 1e-6;
  const blocked = (p: THREE.Vector3) => {
    if (p.x < area.minX - EPS || p.x > area.maxX + EPS || p.z < area.minZ - EPS || p.z > area.maxZ + EPS) return true;
    for (const r of boxes) if (p.x > r.minX + EPS && p.x < r.maxX - EPS && p.z > r.minZ + EPS && p.z < r.maxZ - EPS) return true;
    if (disc) {
      const nx = THREE.MathUtils.clamp(disc.x, p.x + foot.minX, p.x + foot.maxX);
      const nz = THREE.MathUtils.clamp(disc.z, p.z + foot.minZ, p.z + foot.maxZ);
      if (Math.hypot(nx - disc.x, nz - disc.z) < disc.r - EPS) return true;
    }
    return false;
  };

  const parentToWorld = (v: THREE.Vector3) => mouse.parent ? mouse.parent.localToWorld(v) : v;
  const worldToParent = (v: THREE.Vector3) => mouse.parent ? mouse.parent.worldToLocal(v) : v;
  const world = parentToWorld(mouse.position.clone());

  /** Move toward world position `to` in small steps, sliding along whatever is in the way. */
  const moveTo = (to: THREE.Vector3) => {
    const steps = Math.min(200, Math.ceil(Math.hypot(to.x - world.x, to.z - world.z) / STEP));
    const p = world.clone(), q = new THREE.Vector3();
    for (let i = 1; i <= steps; i++) {
      const k = 1 / (steps - i + 1);   // the remaining distance, split evenly
      q.set(p.x + (to.x - p.x) * k, p.y, p.z + (to.z - p.z) * k);
      // Pushing out of one obstacle can push into another (a gap too narrow for the mouse):
      // settle it, and if it cannot be settled, stay put.
      for (let n = 0; n < 4 && blocked(q); n++) resolve(q);
      if (blocked(q)) break;
      if (tether) {
        // The cable may hold it back (it does not stretch).
        let t = tether(q);
        q.x = t.pos.x; q.z = t.pos.z;
        if (blocked(q)) {
          // Pulled against an obstacle: slide off it, and ask the cable again.
          for (let n = 0; n < 4 && blocked(q); n++) resolve(q);
          t = tether(q);
          q.x = t.pos.x; q.z = t.pos.z;
        }
        if (blocked(q) || Math.hypot(q.x - p.x, q.z - p.z) < 1e-5) break;
        t.commit();
      }
      p.copy(q);
    }
    world.copy(p);
    mouse.position.copy(worldToParent(p.clone()));
    mouse.updateMatrixWorld(true);
  };

  const raycaster = new THREE.Raycaster();
  const ndc = new THREE.Vector2();
  const setRay = (e: PointerEvent) => {
    const r = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    raycaster.setFromCamera(ndc, camera);
  };
  const hitMouse = (e: PointerEvent) => {
    setRay(e);
    const hit = raycaster.intersectObjects(meshes, false)[0];
    if (!hit) return null;
    // Not if something (the keyboard, the machine) is in front of it.
    const first = raycaster.intersectObjects([...blockers, ...baseRoots], true)[0];
    return !first || first.distance > hit.distance ? hit : null;
  };

  /** Which of `buttons` an object belongs to, or -1. */
  const buttonOf = (o: THREE.Object3D | null) => {
    for (; o && o !== mouse; o = o.parent) { const i = buttons.indexOf(o); if (i >= 0) return i; }
    return -1;
  };
  const buttonRest = buttons.map((b) => b.position.clone());
  let drag: { plane: THREE.Plane; offset: THREE.Vector3; x: number; y: number; t: number; moved: boolean; button: number } | null = null;
  let pressTimer = 0;
  /** Dip the shell briefly, as the button clicks; or just the button pressed, when it is a part of its own. */
  const press = (button: number) => {
    clearTimeout(pressTimer);
    if (button >= 0) {
      const b = buttons[button], rest = buttonRest[button];
      // PRESS_DEPTH down in the world, in the button's parent's frame.
      const p = b.parent!, w = p.localToWorld(rest.clone());
      b.position.copy(p.worldToLocal(w.add(new THREE.Vector3(0, -PRESS_DEPTH, 0))));
      b.updateMatrixWorld(true);
      pressTimer = window.setTimeout(() => { b.position.copy(rest); b.updateMatrixWorld(true); }, PRESS_MS);
      return;
    }
    mouse.position.copy(worldToParent(world.clone().add(new THREE.Vector3(0, -PRESS_DEPTH, 0))));
    mouse.updateMatrixWorld(true);
    pressTimer = window.setTimeout(() => {
      mouse.position.copy(worldToParent(world.clone()));
      mouse.updateMatrixWorld(true);
    }, PRESS_MS);
  };
  let hover = false;
  const listeners = new AbortController();
  const { signal } = listeners;

  canvas.addEventListener('pointerdown', (e) => {
    if (e.button !== 0) return;
    const hit = hitMouse(e);
    if (!hit) return;
    e.stopImmediatePropagation();   // keep OrbitControls (and the arm) out of it
    e.preventDefault();
    try { canvas.setPointerCapture(e.pointerId); } catch { /* synthetic or already-ended pointer */ }
    drag = {
      plane: new THREE.Plane(new THREE.Vector3(0, 1, 0), -hit.point.y),
      offset: world.clone().sub(hit.point),
      x: e.clientX, y: e.clientY, t: performance.now(), moved: false, button: buttonOf(hit.object),
    };
    canvas.style.cursor = 'grabbing';
  }, { capture: true, signal });

  // Registered after the arm's and power button's handlers, which set the cursor for their parts.
  canvas.addEventListener('pointermove', (e) => {
    if (!drag) {
      if (e.buttons) return;
      const over = !!hitMouse(e);
      if (over) canvas.style.cursor = 'grab';
      else if (hover && canvas.style.cursor === 'grab') canvas.style.cursor = '';
      hover = over;
      return;
    }
    // Small jitter while clicking does not move it (and so does not nudge the Mac's pointer).
    if (!drag.moved && Math.hypot(e.clientX - drag.x, e.clientY - drag.y) <= CLICK_MAX_MOVE) return;
    drag.moved = true;
    setRay(e);
    const p = new THREE.Vector3();
    if (!raycaster.ray.intersectPlane(drag.plane, p)) return;
    const x0 = world.x, z0 = world.z;
    moveTo(p.add(drag.offset));
    if (world.x !== x0 || world.z !== z0) onMove?.(world.x - x0, world.z - z0);
  }, { signal });

  const end = (e: PointerEvent) => {
    if (!drag) return;
    if (canvas.hasPointerCapture(e.pointerId)) canvas.releasePointerCapture(e.pointerId);
    const d = drag;
    drag = null;
    if (!d.moved && e.type === 'pointerup' && performance.now() - d.t <= CLICK_MAX_MS && !(inertShell && d.button < 0)) { press(d.button); onClick?.(d.button); }
    canvas.style.cursor = hitMouse(e) ? 'grab' : '';
    onDrop?.();
  };
  canvas.addEventListener('pointerup', end, { signal });
  canvas.addEventListener('pointercancel', end, { signal });

  return {
    get pose() { return `${world.x.toFixed(5)} ${world.z.toFixed(5)}`; },
    hold(i, down) {
      const b = buttons[i];
      if (!b || drag) return;
      clearTimeout(pressTimer);
      const rest = buttonRest[i], p = b.parent!;
      b.position.copy(down ? p.worldToLocal(p.localToWorld(rest.clone()).add(new THREE.Vector3(0, -PRESS_DEPTH, 0))) : rest);
      b.updateMatrixWorld(true);
    },
    nudge(dx, dz) { if (!drag) moveTo(world.clone().add(new THREE.Vector3(dx, 0, dz))); },
    dispose() {
      listeners.abort(); clearTimeout(pressTimer); if (drag || hover) canvas.style.cursor = ''; drag = null;
      buttons.forEach((b, i) => b.position.copy(buttonRest[i]));
    },
  };
}
