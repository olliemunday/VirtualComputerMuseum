// The custom tower's CD-ROM drive (cd-drive-1.glb, fitted by assemble.ts): its tray slides out of the bezel along the
// drive's +z and back, and its eject button sinks while pressed. It has the OpticalDrive shape (optical-drive.ts), so
// main.ts uses it as the tower's `drive`: the VM's tray events move it (onCdromTray), and media/scene.ts opens and
// closes it to put a disc on it or take one off (a 'tray' part, media/drive-parts.ts, from assemble.ts towerSlots).
//
//  - The eject button: with the PC on, out of the running VM (a disc in: the slot's eject, so a locked drive says
//    why; empty: the drive's own button, the VM then opens or closes the tray). With the PC off the tray is worked
//    by hand: a disc in the drive comes out on it (the slot state lets go of it), else the tray just goes out or in.
//  - Clicking the tray while it is out pushes it in (through the VM while it runs, by hand while it is off), as the
//    iMac's (slide-drive.ts). A closed tray does nothing when clicked, as on a real drive: the eject button opens it.
//
// The drive is looked up live from the tower, so a drive swapped by the picker needs no re-init (a new one starts
// closed). Clicks are taken in the capture phase, before OrbitControls; the accessories' hand comes first (it was
// set up earlier), so a held disc aimed at the tray goes onto it rather than pushing it, and a disc lying on the tray
// is picked up.

import * as THREE from 'three';
import type { OpticalDrive } from '../optical-drive';
import type { Vm } from '../vm/host';
import { slots as mediaSlots } from '../media/slots';
import { type Tower, CD_TRAY, named } from './assemble';
import { CDROM_SLOT_ID, PC_VM_ID } from './media-slots';

const PRESS_SECONDS = 0.12;
const PRESS_DEPTH = 0.0015;   // m the button sinks (back, along the drive's -z)
const CLICK_MAX_MOVE = 5;     // px: more than this between down and up is an orbit drag, not a click

/** How far (m) each drive's tray is out now, keyed by the drive's handle (media/drive-parts.ts seats a disc by it). */
const trayOut = new WeakMap<THREE.Object3D, number>();
export const cdTrayOut = (drive: THREE.Object3D) => trayOut.get(drive) ?? 0;

type Parts = {
  drive: THREE.Object3D;
  tray: THREE.Object3D; trayRest: THREE.Vector3; trayStep: THREE.Vector3;       // trayStep: 1 m out, in its parent's frame
  button: THREE.Object3D | null; buttonRest: THREE.Vector3; buttonStep: THREE.Vector3;
  trayMeshes: THREE.Object3D[]; buttonMeshes: THREE.Object3D[];
};

/** A vector in the drive's frame (metres) as one in node's parent frame. */
function inParent(drive: THREE.Object3D, node: THREE.Object3D, v: THREE.Vector3): THREE.Vector3 {
  const a = drive.localToWorld(new THREE.Vector3()), b = drive.localToWorld(v.clone());
  return node.parent!.worldToLocal(b).sub(node.parent!.worldToLocal(a));
}

export function initCdDrive(tower: Tower, camera: THREE.Camera, canvas: HTMLCanvasElement, vm: () => Vm | undefined): OpticalDrive {
  let parts: Parts | null = null;
  let phase = 0, target = 0, wanted = false, press = 0, pressing = false, version = 0;

  const meshes = (o: THREE.Object3D | null) => { const out: THREE.Object3D[] = []; o?.traverse((n) => { if ((n as THREE.Mesh).isMesh) out.push(n); }); return out; };
  /** The fitted drive's moving parts (found again when the picker swaps the drive: a new one starts closed). */
  const find = (): Parts | null => {
    const drive = tower.cdrom();
    if (parts?.drive === drive) return parts;
    parts = null;
    phase = target = 0; wanted = false;
    const tray = drive && named(drive, CD_TRAY.node);
    if (!drive || !tray?.parent) return null;
    drive.updateWorldMatrix(true, true);
    const button = named(drive, CD_TRAY.button) ?? null;
    parts = {
      drive, tray, trayRest: tray.position.clone(), trayStep: inParent(drive, tray, new THREE.Vector3(0, 0, 1)),
      button, buttonRest: button?.position.clone() ?? new THREE.Vector3(),
      buttonStep: button?.parent ? inParent(drive, button, new THREE.Vector3(0, 0, -PRESS_DEPTH)) : new THREE.Vector3(),
      trayMeshes: meshes(tray), buttonMeshes: meshes(button),
    };
    trayOut.set(drive, 0);
    return parts;
  };

  const ease = (t: number) => t * t * (3 - 2 * t);
  const pose = (p: Parts) => {
    const out = CD_TRAY.travel * ease(phase);
    p.tray.position.copy(p.trayRest).addScaledVector(p.trayStep, out);
    p.tray.updateMatrixWorld(true);
    trayOut.set(p.drive, out);
    if (p.button) { p.button.position.copy(p.buttonRest).addScaledVector(p.buttonStep, press); p.button.updateMatrixWorld(true); }
    version++;
  };

  const running = () => { const v = vm(); return v && v.status !== 'stopped' && v.status !== 'error' ? v : undefined; };
  const recorded = () => mediaSlots.list().some((r) => r.vmId === PC_VM_ID && r.slot === CDROM_SLOT_ID);
  const setOpen = (open: boolean) => { wanted = open; target = open ? 1 : 0; };
  const eject = () => {
    const v = running();
    if (v) {
      // A library disc in the drive: out through the media slot. Else the drive's own button.
      // PC VM seam: v.cdromEject() is the pc-parts VM's tray button (its tray event comes back as onCdromTray in main.ts).
      if (v.mediaIn(CDROM_SLOT_ID) && !v.mediaStatus(CDROM_SLOT_ID)?.trayOpen) v.mediaEject(CDROM_SLOT_ID); else v.cdromEject();
    } else if (recorded() && !wanted) mediaSlots.eject(PC_VM_ID, CDROM_SLOT_ID);   // (media/scene.ts brings it out on the tray)
    else setOpen(!wanted);
  };
  const push = () => {
    const v = running();
    if (v) v.cdromCloseTray();   // PC VM seam: the pc-parts VM closes its tray (and takes a disc on it, media/scene.ts)
    else setOpen(false);
  };

  const raycaster = new THREE.Raycaster(), ndc = new THREE.Vector2();
  /** What the pointer is over: the tray (only once it is out), the eject button, or neither. */
  const over = (e: PointerEvent): 'tray' | 'button' | null => {
    const p = find();
    if (!p) return null;
    const r = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    raycaster.setFromCamera(ndc, camera);
    const first = raycaster.intersectObject(tower.root, true)[0];
    if (!first) return null;
    if (p.buttonMeshes.includes(first.object)) return 'button';
    if (phase > 0.1 && p.trayMeshes.includes(first.object)) return 'tray';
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
    e.stopImmediatePropagation();   // keep OrbitControls (and the cover) out of it
    down = { x: e.clientX, y: e.clientY, id: e.pointerId, what };
    if (what === 'button') pressing = true;
  }, { capture: true, signal });
  const up = (e: PointerEvent) => {
    const d = down;
    if (!d || e.pointerId !== d.id) return;
    down = null; pressing = false;
    // No second hit test on release (slide-drive.ts): the button has sunk and the tray may have moved.
    if (e.type === 'pointerup' && Math.hypot(e.clientX - d.x, e.clientY - d.y) <= CLICK_MAX_MOVE) {
      if (d.what === 'button') eject(); else push();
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
    setOpen(open) {
      find();   // (a drive swapped since the last frame starts closed first)
      setOpen(open);
    },
    update(dt) {
      const p = find();
      if (!p) return;
      const pt = pressing ? 1 : 0;
      let moved = false;
      if (press !== pt) { press = pt > press ? Math.min(press + dt / PRESS_SECONDS, 1) : Math.max(press - dt / PRESS_SECONDS, 0); moved = true; }
      if (phase !== target) {
        const step = Math.min(dt, 0.05) / CD_TRAY.seconds;
        phase = target > phase ? Math.min(phase + step, target) : Math.max(phase - step, target);
        moved = true;
      }
      if (moved) pose(p);
    },
    get version() { return version; },
    dispose() {
      listeners.abort();
      if (hover) canvas.style.cursor = '';
      phase = target = press = 0; pressing = false; wanted = false;
      if (parts) pose(parts);
    },
  };
}
