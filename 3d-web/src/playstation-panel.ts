// The PlayStation's power LED and reset button (its power button is power.ts, its lid hinged-lid.ts).
//
// The LED is dark while the console is off and lights green while it runs. The reset button sinks while held
// and, clicked while the console runs, resets it (a hard reset, like the real one).
import * as THREE from 'three';

const LED_NODE = 'Power LED';
const RESET_NODE = 'Reset Button';
const LED_ON = new THREE.Color(0x10ff28);
const LED_ON_INTENSITY = 3;           // HDR, so it blooms a little
const LED_OFF_TINT = new THREE.Color(0x26302a);   // unlit: the dark green lens
const PRESS_DEPTH = 0.0018;           // metres the reset button sinks, straight down
const CLICK_MAX_MOVE = 5;             // px: more than this between down and up is an orbit drag, not a press

export type PlaystationPanel = { setLed(on: boolean): void; dispose(): void };

/** null if the model has neither part. `onReset` is called for a click on the reset button. */
export function initPlaystationPanel(model: THREE.Object3D, camera: THREE.Camera, canvas: HTMLCanvasElement, onReset: () => void): PlaystationPanel | null {
  let led: THREE.Object3D | undefined, reset: THREE.Object3D | undefined;
  model.traverse((o) => {
    // three.js turns spaces in node names into underscores; the original is kept in userData.
    const name = (o.userData?.name as string | undefined) ?? o.name;
    if (name === LED_NODE) led = o;
    if (name === RESET_NODE) reset = o;
  });
  if (!led && !reset) return null;

  // The LED shares the details material (whose emissive map lights other parts) with the rest of the
  // console: give it its own copy, so it can go dark and come on by itself.
  const ledMeshes: THREE.Mesh[] = [];
  led?.traverse((m) => { if ((m as THREE.Mesh).isMesh) ledMeshes.push(m as THREE.Mesh); });
  const ledMats = ledMeshes.map((m) => {
    const mat = (m.material as THREE.MeshStandardMaterial).clone();
    mat.emissiveMap = null;
    m.material = mat;
    return mat;
  });
  const setLed = (on: boolean) => ledMats.forEach((mat) => {
    mat.color.copy(on ? LED_ON : LED_OFF_TINT);
    mat.emissive.copy(on ? LED_ON : new THREE.Color(0));
    mat.emissiveIntensity = on ? LED_ON_INTENSITY : 0;
  });
  setLed(false);

  const listeners = new AbortController();
  const { signal } = listeners;
  if (reset) {
    const button = reset;
    const meshes: THREE.Object3D[] = [];
    button.traverse((m) => { if ((m as THREE.Mesh).isMesh) meshes.push(m); });
    const rest = button.position.clone();
    const sink = (down: boolean) => {
      button.position.copy(rest);
      if (down && button.parent) {
        button.parent.updateWorldMatrix(true, false);
        button.updateWorldMatrix(true, false);
        const w = button.getWorldPosition(new THREE.Vector3());
        w.y -= PRESS_DEPTH;
        button.position.copy(button.parent.worldToLocal(w));
      }
      button.updateMatrixWorld(true);   // the release's hit test must see it back at rest
    };

    const raycaster = new THREE.Raycaster();
    const ndc = new THREE.Vector2();
    const over = (e: PointerEvent): boolean => {
      const r = canvas.getBoundingClientRect();
      ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
      raycaster.setFromCamera(ndc, camera);
      const hit = raycaster.intersectObjects(meshes, false)[0];
      if (!hit) return false;
      const first = raycaster.intersectObject(model, true)[0];   // not if the lid or something else is in front
      return !first || meshes.includes(first.object) || first.distance > hit.distance - 1e-4;
    };

    let down: { x: number; y: number } | null = null;
    canvas.addEventListener('pointerdown', (e) => {
      if (e.button !== 0 || !over(e)) return;
      down = { x: e.clientX, y: e.clientY };
      sink(true);
    }, { signal });
    const up = (e: PointerEvent) => {
      const d = down; down = null;
      if (!d) return;
      sink(false);
      if (e.type === 'pointerup' && Math.hypot(e.clientX - d.x, e.clientY - d.y) <= CLICK_MAX_MOVE && over(e)) onReset();
    };
    window.addEventListener('pointerup', up, { signal });
    window.addEventListener('pointercancel', up, { signal });
    canvas.addEventListener('pointermove', (e) => { if (!down && !e.buttons && over(e)) canvas.style.cursor = 'pointer'; }, { signal });
  }

  return {
    setLed,
    dispose() { listeners.abort(); setLed(false); },
  };
}
