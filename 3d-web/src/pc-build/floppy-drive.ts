// The custom tower's floppy drives (floppy-drive-1.glb, fitted by assemble.ts): the eject button sinks while
// pressed and, on a click, calls onEject(drive) (the VM ejects the disk while it runs); setLed(drive, on) lights the
// green activity LED (driven by the VM's floppy motor status).
//
// The drives are looked up live from the tower on every pointer event, so a drive swapped by the picker needs no
// re-init. Clicks are taken in the capture phase, before OrbitControls, as slide-drive.ts does.

import * as THREE from 'three';
import { type Tower, named } from './assemble';

const PRESS_SECONDS = 0.12;
const PRESS_DEPTH = 0.0015;   // m the button sinks (back, along the drive's -z)
const CLICK_MAX_MOVE = 5;     // px: more than this between down and up is an orbit drag, not a click

export type FloppyDrives = {
  setLed(drive: number, on: boolean): void;
  update(dt: number): void;
  /** Changes whenever anything moves or lights (for redrawing shadows). */
  readonly version: number;
  dispose(): void;
};

type Btn = {
  node: THREE.Object3D; rest: THREE.Vector3; press: number;
  pop: number;                       // 0 = flush (empty drive), 1 = stuck out (disk in)
  flap: Flap | null; flapOpen: number; // the disk door: 0 shut, 1 swung all the way in
};
type Flap = { node: THREE.Object3D; hinge: THREE.Vector3; rest: THREE.Vector3 };

const POP_DEPTH = 0.0025;   // m: the eject button stands this far out while a disk is in
const POP_SECONDS = 0.25;
const FLAP_ANGLE = 1.2;     // rad: how far the door swings in (hinged along its top edge)
const FLAP_SECONDS = 0.22;

/**
 * What the media scene says about a drive, keyed by its EjectButton node, or a Disk II's latch (media/drive-parts.ts sets
 * it): a disk is all the way in, its door is open (a disk going in or out), a held disk is aimed at it.
 */
export type DriveState = { disk: boolean; flap: boolean; aim: boolean };
export const driveState = new WeakMap<THREE.Object3D, DriveState>();
export function setDriveState(button: THREE.Object3D, s: Partial<DriveState>) {
  const cur = driveState.get(button) ?? { disk: false, flap: false, aim: false };
  driveState.set(button, { ...cur, ...s });
}

/** The flap's hinge: the top edge of its door, mid-width, in the flap node's own frame. */
function flapOf(drive: THREE.Object3D): Flap | null {
  const node = named(drive, 'Shutter');
  if (!node) return null;
  node.updateWorldMatrix(true, true);
  const inv = node.matrixWorld.clone().invert();
  const box = new THREE.Box3();
  node.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh) return;
    m.geometry.computeBoundingBox();
    box.union(m.geometry.boundingBox!.clone().applyMatrix4(new THREE.Matrix4().multiplyMatrices(inv, m.matrixWorld)));
  });
  if (box.isEmpty()) return null;
  return { node, rest: node.position.clone(), hinge: new THREE.Vector3((box.min.x + box.max.x) / 2, box.max.y, (box.min.z + box.max.z) / 2) };
}

export function initFloppyDrives(tower: Tower, camera: THREE.Camera, canvas: HTMLCanvasElement,
  onEject: (drive: number) => void): FloppyDrives {
  const leds = [false, false];
  const buttons = new Map<THREE.Object3D, Btn>();   // keyed by the drive's handle
  let version = 0;
  let pressed: { drive: number; x: number; y: number; id: number } | null = null;

  const button = (drive: number): Btn | null => {
    const d = tower.drive(drive);
    if (!d) return null;
    let b = buttons.get(d);
    if (!b) {
      const node = named(d, 'EjectButton');
      if (!node) return null;
      b = { node, rest: node.position.clone(), press: 0, pop: 0, flap: flapOf(d), flapOpen: 0 };
      buttons.set(d, b);
    }
    return b;
  };
  // Each drive gets its own LED material, so lighting A: doesn't light B:.
  const ledMaterial = (drive: number): THREE.MeshStandardMaterial | null => {
    const d = tower.drive(drive);
    const led = d && named(d, 'LED_Green') as THREE.Mesh | undefined;
    if (!led || !led.isMesh) return null;
    if (!led.userData.ownMaterial) {
      led.material = (led.material as THREE.Material).clone();
      led.userData.ownMaterial = true;
      const m = led.material as THREE.MeshStandardMaterial;
      led.userData.offEmissive = m.emissive?.clone() ?? new THREE.Color(0);
      led.userData.offIntensity = m.emissiveIntensity ?? 1;
    }
    return led.material as THREE.MeshStandardMaterial;
  };
  const showLed = (drive: number) => {
    const m = ledMaterial(drive);
    if (!m || !m.emissive) return;
    const led = named(tower.drive(drive)!, 'LED_Green')!;
    if (leds[drive]) { m.emissive.setRGB(0.15, 1, 0.2); m.emissiveIntensity = 2.5; }
    else { m.emissive.copy(led.userData.offEmissive as THREE.Color); m.emissiveIntensity = led.userData.offIntensity as number; }
    version++;
  };
  // A drive swapped in by the picker shows the LED state of its drive letter.
  tower.onChange(() => { showLed(0); showLed(1); });

  const raycaster = new THREE.Raycaster(), ndc = new THREE.Vector2();
  const overButton = (e: PointerEvent): number | null => {
    const r = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    raycaster.setFromCamera(ndc, camera);
    const first = raycaster.intersectObject(tower.root, true)[0];
    if (!first) return null;
    for (const i of [0, 1]) {
      const b = button(i);
      if (!b) continue;
      let o: THREE.Object3D | null = first.object;
      while (o && o !== b.node) o = o.parent;
      if (o) return i;
    }
    return null;
  };

  const listeners = new AbortController();
  const { signal } = listeners;
  let hover = false;
  canvas.addEventListener('pointerdown', (e) => {
    if (e.button !== 0) return;
    const drive = overButton(e);
    if (drive === null) return;
    e.stopImmediatePropagation();   // keep OrbitControls (and the cover) out of it
    pressed = { drive, x: e.clientX, y: e.clientY, id: e.pointerId };
  }, { capture: true, signal });
  const up = (e: PointerEvent) => {
    const p = pressed;
    if (!p || e.pointerId !== p.id) return;
    pressed = null;
    if (e.type === 'pointerup' && Math.hypot(e.clientX - p.x, e.clientY - p.y) <= CLICK_MAX_MOVE) onEject(p.drive);
  };
  window.addEventListener('pointerup', up, { signal });
  window.addEventListener('pointercancel', up, { signal });
  canvas.addEventListener('pointermove', (e) => {
    if (e.buttons) return;
    const o = overButton(e) !== null;
    if (o) canvas.style.cursor = 'pointer';
    else if (hover && canvas.style.cursor === 'pointer') canvas.style.cursor = '';
    hover = o;
  }, { signal });

  return {
    setLed(drive, on) { leds[drive] = on; showLed(drive); },
    update(dt) {
      for (const i of [0, 1]) {
        const b = button(i);
        if (!b) continue;
        const st = driveState.get(b.node);
        const want = pressed?.drive === i ? 1 : 0;
        const step = (v: number, to: number, secs: number) => (to > v ? Math.min(v + dt / secs, 1) : Math.max(v - dt / secs, 0));
        const wantPop = st?.disk ? 1 : 0, wantFlap = st?.flap ? 1 : 0;
        if (b.press !== want || b.pop !== wantPop) {
          b.press = step(b.press, want, PRESS_SECONDS);
          b.pop = step(b.pop, wantPop, POP_SECONDS);
          // The drive's front is +z in its own frame: a disk in stands the button out, a press sinks it.
          b.node.position.copy(b.rest).z += POP_DEPTH * b.pop - PRESS_DEPTH * b.press;
          b.node.updateMatrixWorld(true);
          version++;
        }
        const f = b.flap;
        if (f && b.flapOpen !== wantFlap) {
          b.flapOpen = step(b.flapOpen, wantFlap, FLAP_SECONDS);
          const e = b.flapOpen * b.flapOpen * (3 - 2 * b.flapOpen);   // ease in and out
          f.node.quaternion.setFromAxisAngle(new THREE.Vector3(1, 0, 0), FLAP_ANGLE * e);   // bottom edge swings in (-z)
          f.node.position.copy(f.rest).add(f.hinge).sub(f.hinge.clone().applyQuaternion(f.node.quaternion));
          f.node.updateMatrixWorld(true);
          version++;
        }
      }
    },
    get version() { return version; },
    dispose() {
      listeners.abort();
      if (hover) canvas.style.cursor = '';
      for (const b of buttons.values()) {
        b.node.position.copy(b.rest);
        if (b.flap) { b.flap.node.quaternion.identity(); b.flap.node.position.copy(b.flap.rest); }
      }
    },
  };
}
