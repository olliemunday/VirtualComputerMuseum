// The Compaq Deskpro 386's two floppy drives (compaq-deskpro-386.glb, front +z): drive A: the 1.2 MB 5.25"
// ('DP386_Floppy_*': bezel, slot, a turn latch, LED) and drive B: the 1.44 MB 3.5" ('DP386_Floppy35_*': bezel, slot,
// spring door, eject button, LED). They are library media slots (vms.ts PC_DESKPRO386 fd0 / fd1, machines.ts `slots`);
// media/scene.ts slides the disks in and out and says through floppy-drive.ts's state map (keyed by the 5.25"'s latch
// and the 3.5"'s eject button, media/drive-parts.ts `latch` / `button`) when a disk is in and when one goes in or out.
// Here:
//  - the 5.25"'s latch lies level (open) and turns 90 degrees down about its round hub, across the slot, over a disk
//    that is in; a click on the drive turns it up at once and ejects the disk;
//  - the 3.5"'s eject button stands out while a disk is in; a click on the drive pushes it and ejects the disk; the
//    door behind the slot swings in while a disk goes in or sticks out;
//  - setLed(drive, on) lights the drive's LED (the VM's drive motor, worker floppyStatus).
// The parts share the model's one material, so each LED gets its own copy. Clicks are taken in the capture phase,
// before OrbitControls, as apple2-drives.ts does. Returns the same shape as initFloppyDrives.
import * as THREE from 'three';
import { driveState, setDriveState, type FloppyDrives } from './pc-build/floppy-drive';

const LATCH_ANGLE = Math.PI / 2;   // rad: level (open) to straight down (closed)
const LATCH_SECONDS = 0.25;
const DOOR_ANGLE = 1.4;            // rad: the 3.5"'s door swings in about its top edge
const DOOR_SECONDS = 0.15;
const BUTTON_OUT = 0.002;          // m: the eject button stands out this far with a disk in
const BUTTON_PRESS = 0.0015;       // m: and goes this far in when pushed
const BUTTON_SECONDS = 0.12;
const CLICK_MAX_MOVE = 5;          // px: more than this between down and up is an orbit drag, not a click

type Turn = { node: THREE.Object3D; rest: THREE.Vector3; pivot: THREE.Vector3; axis: THREE.Vector3; angle: number; seconds: number; t: number };
type Drive = { key: THREE.Object3D | undefined; parts: THREE.Object3D[]; lamp: THREE.MeshStandardMaterial | null };

function named(model: THREE.Object3D, name: string): THREE.Object3D | undefined {
  let f: THREE.Object3D | undefined;
  model.traverse((o) => { if (!f && ((o.userData?.name as string | undefined) ?? o.name) === name) f = o; });
  return f;
}

function box(node: THREE.Object3D | undefined): THREE.Box3 | null {
  const mesh = node as THREE.Mesh | undefined;
  if (!mesh?.isMesh) return null;
  mesh.geometry.computeBoundingBox();
  return mesh.geometry.boundingBox!;
}

/** A part that turns about `pivot` (its own frame, scale applied) and `axis` (its parent's frame). */
function turnOf(node: THREE.Object3D | undefined, pivot: (b: THREE.Box3) => THREE.Vector3, axis: THREE.Vector3, angle: number, seconds: number): Turn | null {
  const b = box(node);
  if (!node || !b) return null;
  return { node, rest: node.position.clone(), pivot: pivot(b).multiply(node.scale), axis, angle, seconds, t: 0 };
}

function stepTurn(r: Turn, want: number, dt: number): boolean {
  if (r.t === want) return false;
  r.t = want > r.t ? Math.min(r.t + dt / r.seconds, 1) : Math.max(r.t - dt / r.seconds, 0);
  const k = r.t * r.t * (3 - 2 * r.t);   // ease in and out
  r.node.quaternion.setFromAxisAngle(r.axis, r.angle * k);
  r.node.position.copy(r.rest).add(r.pivot).sub(r.pivot.clone().applyQuaternion(r.node.quaternion));
  r.node.updateMatrixWorld(true);
  return true;
}

function resetTurn(r: Turn | null) {
  if (!r) return;
  r.node.quaternion.identity(); r.node.position.copy(r.rest); r.t = 0;
}

export function initDeskproDrives(model: THREE.Object3D, scene: THREE.Object3D, camera: THREE.Camera, canvas: HTMLCanvasElement,
  onEject: (drive: number) => void, holding: () => boolean): FloppyDrives {
  const Z = new THREE.Vector3(0, 0, 1), X = new THREE.Vector3(1, 0, 0);
  // The latch is a round hub at its left end with the lever reaching right: it turns about the hub (+z out of the
  // front), the lever swinging down (clockwise, seen from the front).
  const latchNode = named(model, 'DP386_Floppy_Latch');
  const latch = turnOf(latchNode, (b) => new THREE.Vector3(b.min.x + (b.max.y - b.min.y) / 2, (b.min.y + b.max.y) / 2, 0), Z, -LATCH_ANGLE, LATCH_SECONDS);
  // The 3.5"'s door hangs from its top edge and swings in (its bottom towards -z).
  const door = turnOf(named(model, 'DP386_Floppy35_Door'), (b) => new THREE.Vector3(0, b.max.y, 0), X, DOOR_ANGLE, DOOR_SECONDS);
  const button = named(model, 'DP386_Floppy35_Eject');
  const buttonRest = button?.position.clone();
  let pop = 0, press = 0;

  const lampOf = (name: string) => {
    const m = named(model, name) as THREE.Mesh | undefined;
    if (!m?.isMesh) return null;
    const mat = (m.material as THREE.MeshStandardMaterial).clone();
    m.material = mat;
    return mat;
  };
  const parts = (names: string[]) => names.map((n) => named(model, n)).filter((o): o is THREE.Object3D => !!o);
  const drives: Drive[] = [
    { key: latchNode, parts: parts(['DP386_Floppy_Bezel', 'DP386_Floppy_Latch', 'DP386_Floppy_LED', 'DP386_Floppy_Slot_Channel']), lamp: lampOf('DP386_Floppy_LED') },
    { key: button, parts: parts(['DP386_Floppy35_Bezel', 'DP386_Floppy35_Eject', 'DP386_Floppy35_Door', 'DP386_Floppy35_LED', 'DP386_Floppy35_Slot_Channel']), lamp: lampOf('DP386_Floppy35_LED') },
  ];
  const lampOff = drives.map((d) => ({ color: d.lamp?.emissive.clone() ?? new THREE.Color(0), intensity: d.lamp?.emissiveIntensity ?? 1 }));
  let version = 0;

  const state = (i: number) => { const k = drives[i].key; return k ? driveState.get(k) : undefined; };
  /** A disk is all the way in drive i (nothing in the hand): a click ejects it. */
  const ejectable = (i: number) => { const s = state(i); return !!s?.disk && !s.flap && !holding(); };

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
    const k = drives[p.drive].key;
    if (k) setDriveState(k, { flap: true });   // the latch turns up (the door swings in) at once; the disk follows (media/scene.ts ejectOut)
    if (p.drive === 1) press = 1;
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

  const toward = (v: number, want: number, step: number) => (want > v ? Math.min(v + step, want) : Math.max(v - step, want));
  return {
    setLed(drive, on) {
      const m = drives[drive]?.lamp;
      if (!m) return;
      if (on) { m.emissive.setRGB(1, 0.75, 0.1); m.emissiveIntensity = 3; }
      else { m.emissive.copy(lampOff[drive].color); m.emissiveIntensity = lampOff[drive].intensity; }
      version++;
    },
    update(dt) {
      const a = state(0), b = state(1);
      if (latch && stepTurn(latch, a?.disk && !a.flap ? 1 : 0, dt)) version++;
      if (door && stepTurn(door, b?.flap ? 1 : 0, dt)) version++;
      if (button && buttonRest) {
        const p0 = pop, r0 = press;
        pop = toward(pop, b?.disk && !b.flap ? 1 : 0, dt / BUTTON_SECONDS);
        if (press > 0 && pop === 0) press = toward(press, 0, dt / BUTTON_SECONDS);
        if (pop !== p0 || press !== r0) {
          button.position.copy(buttonRest).add(new THREE.Vector3(0, 0, BUTTON_OUT * pop - BUTTON_PRESS * press));
          button.updateMatrixWorld(true);
          version++;
        }
      }
    },
    get version() { return version; },
    dispose() {
      listeners.abort();
      if (hover) canvas.style.cursor = '';
      resetTurn(latch); resetTurn(door);
      if (button && buttonRest) { button.position.copy(buttonRest); pop = press = 0; }
      drives.forEach((d, i) => { if (d.lamp) { d.lamp.emissive.copy(lampOff[i].color); d.lamp.emissiveIntensity = lampOff[i].intensity; } });
    },
  };
}
