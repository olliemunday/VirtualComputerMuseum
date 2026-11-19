// The iMac G4's tray-loading DVD drive, in the front of the dome: a flush door that swings open out
// of the way, and a tray that slides out through the opening.
//
//  - setOpen(open) moves it (the VM decides: see onCdromTray in main.ts). Opening, the door swings
//    open first and then the tray comes out; closing, the tray goes in and then the door shuts.
//  - Clicking the tray (or the open door) while it is out calls onPush: the drive closes it.
//
// The model names the two moving parts and keeps their travel in the nodes' extras (GLTFLoader puts
// them in userData). It was modelled Z-up in Blender: "local X" is glTF X, "local Y" is glTF -Z.
import * as THREE from 'three';

const DOOR_NODE = 'Optical drive | door hinge | rotate local X';
const TRAY_NODE = 'Optical drive | tray | slide local Y';
const DOOR_SECONDS = 0.35;   // door swing
const TRAY_SECONDS = 1.4;    // tray travel (140 mm)
const CLICK_MAX_MOVE = 5;    // px: more than this between down and up is an orbit drag, not a click

export type OpticalDrive = {
  readonly open: boolean;
  setOpen(open: boolean): void;
  /** Advance the animation; call every frame. */
  update(dt: number): void;
  /** Changes whenever the door or tray moves (for redrawing shadows). */
  readonly version: number;
  dispose(): void;
};

/** null if the model has no drive. */
export function initOpticalDrive(model: THREE.Object3D, camera: THREE.Camera, canvas: HTMLCanvasElement,
  onPush: () => void): OpticalDrive | null {
  let door: THREE.Object3D | undefined, tray: THREE.Object3D | undefined;
  model.traverse((o) => {
    const name = (o.userData?.name as string | undefined) ?? o.name;
    if (name === DOOR_NODE) door = o;
    if (name === TRAY_NODE) tray = o;
  });
  if (!door || !tray) return null;
  const doorNode = door, trayNode = tray;

  const openDeg = Number(doorNode.userData['Open rotation X (deg)'] ?? 115);
  const openMm = Number(trayNode.userData['Open location Y offset (mm)'] ?? -140);
  const doorRest = doorNode.quaternion.clone();
  const doorOpen = doorRest.clone().multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), THREE.MathUtils.degToRad(openDeg)));
  const trayRest = trayNode.position.clone();
  const trayOut = new THREE.Vector3(0, 0, -openMm / 1000);   // Blender local Y = glTF -Z

  // 0 closed .. 1 door open .. 2 tray out.
  let phase = 0, target = 0, version = 0, wanted = false;
  const ease = (t: number) => t * t * (3 - 2 * t);
  const pose = () => {
    doorNode.quaternion.slerpQuaternions(doorRest, doorOpen, ease(Math.min(phase, 1)));
    trayNode.position.copy(trayRest).addScaledVector(trayOut, ease(Math.max(phase - 1, 0)));
    doorNode.updateMatrixWorld(true);
    trayNode.updateMatrixWorld(true);
    version++;
  };

  // ---- Clicking the open tray ---------------------------------------------------------------------
  const parts: THREE.Object3D[] = [];
  for (const n of [doorNode, trayNode]) n.traverse((o) => { if ((o as THREE.Mesh).isMesh) parts.push(o); });
  const raycaster = new THREE.Raycaster();
  const ndc = new THREE.Vector2();
  const overTray = (e: PointerEvent): boolean => {
    if (phase <= 1) return false;   // only once the tray has started to come out
    const r = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    raycaster.setFromCamera(ndc, camera);
    const first = raycaster.intersectObject(model, true)[0];
    return !!first && parts.includes(first.object);
  };

  const listeners = new AbortController();
  const { signal } = listeners;
  let down: { x: number; y: number; id: number } | null = null;
  let hover = false;
  canvas.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 || !overTray(e)) return;
    e.stopImmediatePropagation();   // keep OrbitControls (and the arm) out of it
    down = { x: e.clientX, y: e.clientY, id: e.pointerId };
  }, { capture: true, signal });
  const up = (e: PointerEvent) => {
    const d = down;
    if (!d || e.pointerId !== d.id) return;
    down = null;
    if (e.type === 'pointerup' && Math.hypot(e.clientX - d.x, e.clientY - d.y) <= CLICK_MAX_MOVE && overTray(e)) onPush();
  };
  window.addEventListener('pointerup', up, { signal });
  window.addEventListener('pointercancel', up, { signal });
  canvas.addEventListener('pointermove', (e) => {
    if (e.buttons) return;
    const over = overTray(e);
    if (over) canvas.style.cursor = 'pointer';
    else if (hover && canvas.style.cursor === 'pointer') canvas.style.cursor = '';
    hover = over;
  }, { signal });

  return {
    get open() { return wanted; },
    setOpen(open) { wanted = open; target = open ? 2 : 0; },
    update(dt) {
      if (phase === target) return;
      // The door swings faster than the tray slides.
      const rate = (phase < 1 || (phase === 1 && target < 1)) ? 1 / DOOR_SECONDS : 1 / TRAY_SECONDS;
      const step = Math.min(dt, 0.05) * rate;
      if (target > phase) {
        const stop = phase < 1 ? 1 : target;   // pause at the boundary so each part's speed applies
        phase = Math.min(phase + step, stop);
      } else {
        const stop = phase > 1 ? 1 : target;
        phase = Math.max(phase - step, stop);
      }
      pose();
    },
    get version() { return version; },
    dispose() {
      listeners.abort();
      if (hover) canvas.style.cursor = '';
      phase = target = 0;
      pose();
    },
  };
}
