// The iMac G3's tray-loading CD drive: a tray (the drawer and the front plate on it) that slides out of the
// front of the case, and an eject button on the front that works while the Mac is on.
//
//  - setOpen(open) moves the tray (the VM decides: see onCdromTray in main.ts).
//  - Pressing the eject button calls onEject (the VM opens or closes the tray); it only works while canEject().
//  - Clicking the tray while it is out calls onPush: the drive closes it.
// It has the same shape as the iMac G4's drive (optical-drive.ts), so the stage treats them alike.
import * as THREE from 'three';
import type { OpticalDrive } from './optical-drive';

export type SlideDriveSpec = {
  /** Nodes that slide out together (the drawer and the plate on its front). */
  tray: string[];
  /**
   * Meshes elsewhere in the model (by material name) that are part of the tray all the same: the iMac G3's
   * tray face panel is a piece of the case mesh, sitting inside the tray plate.
   */
  trayMaterials?: string[];
  /** The eject button's mesh: it is on the tray's front plate, so it comes out with it, and sinks while pressed. */
  button: string;
  /**
   * The eject button is on the case, not on the tray (the PlayStation 2's), so it stays put; and it works the tray by
   * hand, powered or not (main.ts: the tray's disc comes out with it, and goes in when it is closed: media/scene.ts).
   */
  byHand?: boolean;
  /** Which way the tray slides out, in world coordinates. */
  direction: [number, number, number];
  /** How far it comes out, in metres. */
  travel: number;
};

const TRAY_SECONDS = 1.3;
const PRESS_SECONDS = 0.25;
const PRESS_DEPTH = 0.0012;   // metres the button sinks
const CLICK_MAX_MOVE = 5;     // px: more than this between down and up is an orbit drag, not a click

/** null if the model lacks the parts. */
export function initSlideDrive(model: THREE.Object3D, spec: SlideDriveSpec, camera: THREE.Camera, canvas: HTMLCanvasElement,
  onPush: () => void, onEject: () => void, canEject: () => boolean): OpticalDrive | null {
  const named = (n: string) => { let f: THREE.Object3D | undefined; model.traverse((o) => { if (!f && ((o.userData?.name as string | undefined) ?? o.name) === n) f = o; }); return f; };
  const trayNodes = spec.tray.map(named);
  const button = named(spec.button);
  if (trayNodes.some((n) => !n) || !button) return null;
  const nodes = trayNodes as THREE.Object3D[];
  if (spec.trayMaterials?.length) {
    const inTray = new Set<THREE.Object3D>();
    for (const n of nodes) n.traverse((o) => inTray.add(o));
    model.traverse((o) => {
      const m = (o as THREE.Mesh).material as THREE.Material | THREE.Material[] | undefined;
      if (!(o as THREE.Mesh).isMesh || inTray.has(o) || !m) return;
      if ((Array.isArray(m) ? m : [m]).some((x) => spec.trayMaterials!.includes(x.name))) nodes.push(o);
    });
  }

  model.updateWorldMatrix(true, true);
  const dir = new THREE.Vector3(...spec.direction).normalize();
  // A world-space offset as a local one for a node, in its parent's frame.
  const local = (o: THREE.Object3D, world: THREE.Vector3) => {
    const p = o.getWorldPosition(new THREE.Vector3());
    return o.parent!.worldToLocal(p.clone().add(world)).sub(o.parent!.worldToLocal(p));
  };
  const rest = nodes.map((n) => n.position.clone());
  const out = nodes.map((n) => local(n, dir.clone().multiplyScalar(spec.travel)));
  const buttonRest = button.position.clone();
  // On the tray's front plate it rides out with it; on the case (byHand) it stays.
  const buttonOut = spec.byHand ? new THREE.Vector3() : local(button, dir.clone().multiplyScalar(spec.travel));
  const buttonIn = local(button, dir.clone().multiplyScalar(-PRESS_DEPTH));

  let phase = 0, target = 0, version = 0, wanted = false, press = 0, pressing = false;
  const ease = (t: number) => t * t * (3 - 2 * t);
  const pose = () => {
    const e = ease(phase);
    nodes.forEach((n, i) => { n.position.copy(rest[i]).addScaledVector(out[i], e); n.updateMatrixWorld(true); });
    button.position.copy(buttonRest).addScaledVector(buttonOut, e).addScaledVector(buttonIn, press);
    button.updateMatrixWorld(true);
    version++;
  };

  const trayParts: THREE.Object3D[] = [];
  for (const n of nodes) n.traverse((o) => { if ((o as THREE.Mesh).isMesh) trayParts.push(o); });
  const buttonParts: THREE.Object3D[] = [];
  button.traverse((o) => { if ((o as THREE.Mesh).isMesh) buttonParts.push(o); });

  const raycaster = new THREE.Raycaster();
  const ndc = new THREE.Vector2();
  /** What the pointer is over: the tray (only once it is out), the eject button, or neither. */
  const over = (e: PointerEvent): 'tray' | 'button' | null => {
    const r = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    raycaster.setFromCamera(ndc, camera);
    const first = raycaster.intersectObject(model, true)[0];
    if (!first) return null;
    if (buttonParts.includes(first.object)) return canEject() ? 'button' : null;
    if (phase > 0.1 && trayParts.includes(first.object)) return 'tray';
    return null;
  };

  const listeners = new AbortController();
  const { signal } = listeners;
  let down: { x: number; y: number; id: number; what: 'tray' | 'button' } | null = null;
  let hover = false;
  canvas.addEventListener('pointerdown', (e) => {
    if (e.button !== 0) return;
    const what = over(e);
    if (!what) return;
    e.stopImmediatePropagation();   // keep OrbitControls out of it
    down = { x: e.clientX, y: e.clientY, id: e.pointerId, what };
    if (what === 'button') pressing = true;
  }, { capture: true, signal });
  const up = (e: PointerEvent) => {
    const d = down;
    if (!d || e.pointerId !== d.id) return;
    down = null; pressing = false;
    // No second hit test on release: by then the button has sunk into its recess (and the tray may have
    // moved), so a ray at the same spot can meet the plate around it instead and the click would be lost.
    if (e.type === 'pointerup' && Math.hypot(e.clientX - d.x, e.clientY - d.y) <= CLICK_MAX_MOVE) {
      if (d.what === 'button') onEject(); else onPush();
    }
  };
  window.addEventListener('pointerup', up, { signal });
  window.addEventListener('pointercancel', up, { signal });
  canvas.addEventListener('pointermove', (e) => {
    if (e.buttons) return;
    const o = !!over(e);
    if (o) canvas.style.cursor = 'pointer';
    else if (hover && canvas.style.cursor === 'pointer') canvas.style.cursor = '';
    hover = o;
  }, { signal });

  return {
    get open() { return wanted; },
    setOpen(open) { wanted = open; target = open ? 1 : 0; },
    update(dt) {
      const pt = pressing ? 1 : 0;
      let moved = false;
      if (press !== pt) { press = pt > press ? Math.min(press + dt / PRESS_SECONDS, 1) : Math.max(press - dt / PRESS_SECONDS, 0); moved = true; }
      if (phase !== target) {
        const step = Math.min(dt, 0.05) / TRAY_SECONDS;
        phase = target > phase ? Math.min(phase + step, target) : Math.max(phase - step, target);
        moved = true;
      }
      if (moved) pose();
    },
    get version() { return version; },
    dispose() {
      listeners.abort();
      if (hover) canvas.style.cursor = '';
      phase = target = press = 0; pressing = false;
      pose();
    },
  };
}
