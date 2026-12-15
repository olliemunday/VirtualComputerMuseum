// The Apple II's two Disk II drives (apple-ii.glb: 'Floppy Drive N', its 'Floppy Drive N Slot Cover' latch and its
// 'Floppy Drive N Indicator' IN USE lamp, N = 1, 2). The drives are library media slots (vms.ts APPLE_II fd0 / fd1,
// machines.ts `slots`); media/scene.ts slides the disks in and out and says through floppy-drive.ts's state map
// (keyed by the latch, media/drive-parts.ts `latch`) when the latch should be up: while a held disk is aimed at the
// drive, and while a disk goes in or sticks out. Here:
//  - the latch swings up about its top edge (its bottom lifts out) and back down over a disk that is in;
//  - a click on a drive with a disk in ejects it (the latch lifts at once, then the disk comes out);
//  - setLed(drive, on) lights the red IN USE lamp (the VM's drive motor, worker floppyStatus).
// The latch and lamp meshes share the drive's material, so the lamp gets its own copy. Clicks are taken in the capture
// phase, before OrbitControls, as pc-build/floppy-drive.ts does. Returns the same shape as initFloppyDrives.
import * as THREE from 'three';
import { driveState, setDriveState, type FloppyDrives } from './pc-build/floppy-drive';

const LATCH_ANGLE = 1.5;     // rad: how far the latch lifts (about 86 degrees: out level, clear of the slit under its hinge)
const LATCH_SECONDS = 0.25;
const CLICK_MAX_MOVE = 5;    // px: more than this between down and up is an orbit drag, not a click

type Latch = { node: THREE.Object3D; rest: THREE.Vector3; hinge: THREE.Vector3; open: number };
type Drive = { latch: Latch | null; lamp: THREE.MeshStandardMaterial | null; parts: THREE.Object3D[] };

function named(model: THREE.Object3D, name: string): THREE.Object3D | undefined {
  let f: THREE.Object3D | undefined;
  model.traverse((o) => { if (!f && ((o.userData?.name as string | undefined) ?? o.name) === name) f = o; });
  return f;
}

/** The latch's hinge: the middle of its top edge, in its parent's frame relative to the node's origin (scale applied). */
function latchOf(node: THREE.Object3D | undefined): Latch | null {
  const mesh = node as THREE.Mesh | undefined;
  if (!mesh?.isMesh) return null;
  mesh.geometry.computeBoundingBox();
  const b = mesh.geometry.boundingBox!;
  const hinge = new THREE.Vector3((b.min.x + b.max.x) / 2, b.max.y, (b.min.z + b.max.z) / 2).multiply(mesh.scale);
  return { node: mesh, rest: mesh.position.clone(), hinge, open: 0 };
}

export function initAppleDrives(model: THREE.Object3D, scene: THREE.Object3D, camera: THREE.Camera, canvas: HTMLCanvasElement,
  onEject: (drive: number) => void, holding: () => boolean): FloppyDrives {
  const drives: Drive[] = [1, 2].map((n) => {
    const lampMesh = named(model, `Floppy Drive ${n} Indicator`) as THREE.Mesh | undefined;
    let lamp: THREE.MeshStandardMaterial | null = null;
    if (lampMesh?.isMesh) {
      lamp = (lampMesh.material as THREE.MeshStandardMaterial).clone();
      lampMesh.material = lamp;
    }
    const parts = [`Floppy Drive ${n}`, `Floppy Drive ${n} Slot Cover`, `Floppy Drive ${n} Indicator`]
      .map((x) => named(model, x)).filter((o): o is THREE.Object3D => !!o);
    return { latch: latchOf(named(model, `Floppy Drive ${n} Slot Cover`)), lamp, parts };
  });
  const lampOff = drives.map((d) => ({ color: d.lamp?.emissive.clone() ?? new THREE.Color(0), intensity: d.lamp?.emissiveIntensity ?? 1 }));
  let version = 0;

  const state = (i: number) => (drives[i].latch ? driveState.get(drives[i].latch!.node) : undefined);
  /** A disk is all the way in drive i (nothing in the hand): a click ejects it. */
  const ejectable = (i: number) => !!state(i)?.disk && !holding();

  const raycaster = new THREE.Raycaster(), ndc = new THREE.Vector2();
  const shown = (o: THREE.Object3D) => { for (let p: THREE.Object3D | null = o; p; p = p.parent) if (!p.visible) return false; return true; };
  /** The drive with a disk in it under the pointer: the whole scene is cast (a box or a disk in front of it wins), only while one has a disk. */
  const overDrive = (e: PointerEvent): number => {
    if (!drives.some((_, i) => ejectable(i))) return -1;
    const r = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    raycaster.setFromCamera(ndc, camera);
    const first = raycaster.intersectObject(scene, true).find((h) => (h.object as THREE.Mesh).isMesh && shown(h.object))?.object;
    const d = first ? drives.findIndex((x) => x.parts.includes(first)) : -1;
    return d >= 0 && ejectable(d) ? d : -1;
  };

  const listeners = new AbortController();
  const { signal } = listeners;
  let pressed: { drive: number; x: number; y: number; id: number } | null = null;
  let hover = false;
  canvas.addEventListener('pointerdown', (e) => {
    if (e.button !== 0) return;
    const d = overDrive(e);
    if (d < 0) return;
    e.stopImmediatePropagation();   // keep OrbitControls (and the accessories) out of it
    pressed = { drive: d, x: e.clientX, y: e.clientY, id: e.pointerId };
  }, { capture: true, signal });
  const up = (e: PointerEvent) => {
    const p = pressed;
    if (!p || e.pointerId !== p.id) return;
    pressed = null;
    if (e.type !== 'pointerup' || Math.hypot(e.clientX - p.x, e.clientY - p.y) > CLICK_MAX_MOVE || !ejectable(p.drive)) return;
    const latch = drives[p.drive].latch;
    if (latch) setDriveState(latch.node, { flap: true });   // up at once; the disk follows (media/scene.ts ejectOut)
    onEject(p.drive);
  };
  window.addEventListener('pointerup', up, { signal });
  window.addEventListener('pointercancel', up, { signal });
  canvas.addEventListener('pointermove', (e) => {
    if (e.buttons) return;
    const o = overDrive(e) >= 0;
    if (o) canvas.style.cursor = 'pointer';
    else if (hover && canvas.style.cursor === 'pointer') canvas.style.cursor = '';
    hover = o;
  }, { signal });

  const X = new THREE.Vector3(1, 0, 0);
  return {
    setLed(drive, on) {
      const m = drives[drive]?.lamp;
      if (!m) return;
      if (on) { m.emissive.setRGB(1, 0.08, 0.04); m.emissiveIntensity = 3; }
      else { m.emissive.copy(lampOff[drive].color); m.emissiveIntensity = lampOff[drive].intensity; }
      version++;
    },
    update(dt) {
      drives.forEach((d, i) => {
        const l = d.latch;
        if (!l) return;
        const st = state(i);
        const want = st && (st.flap || st.aim) ? 1 : 0;
        if (l.open === want) return;
        l.open = want > l.open ? Math.min(l.open + dt / LATCH_SECONDS, 1) : Math.max(l.open - dt / LATCH_SECONDS, 0);
        const k = l.open * l.open * (3 - 2 * l.open);   // ease in and out
        // About the top edge, the bottom swinging out (+z) and up.
        l.node.quaternion.setFromAxisAngle(X, -LATCH_ANGLE * k);
        l.node.position.copy(l.rest).add(l.hinge).sub(l.hinge.clone().applyQuaternion(l.node.quaternion));
        l.node.updateMatrixWorld(true);
        version++;
      });
    },
    get version() { return version; },
    dispose() {
      listeners.abort();
      if (hover) canvas.style.cursor = '';
      for (const d of drives) {
        if (d.latch) { d.latch.node.quaternion.identity(); d.latch.node.position.copy(d.latch.rest); d.latch.open = 0; }
      }
      drives.forEach((_, i) => { const m = drives[i].lamp; if (m) { m.emissive.copy(lampOff[i].color); m.emissiveIntensity = lampOff[i].intensity; } });
    },
  };
}
