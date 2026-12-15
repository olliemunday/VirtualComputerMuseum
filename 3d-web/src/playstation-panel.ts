// The PlayStation's power LED and reset button (its power button is power.ts, its lid hinged-lid.ts). Also the
// Dreamcast's LED and the Apple II's: the monitor's 'Power LED' and the keyboard's POWER lamp. And the BBC Micro's
// CAPS LOCK LED (RED_LED_NODES). And the NES's red power LED and reset button.
//
// The LED is dark while the console is off and lights green while it runs. The reset button sinks while held
// and, clicked while the console runs, resets it (a hard reset, like the real one).
import * as THREE from 'three';

// 'Power LED' (PlayStation, Dreamcast, Apple II monitor); the SGI Indigo2's case and monitor power LEDs.
const LED_NODES = ['Power LED', 'power_led', 'monitor_led_power'];
// Reset buttons by node name, and the world direction each sinks: the PlayStation's on its top, the NES's on its front.
const RESET_NODES: Record<string, [number, number, number]> = { 'Reset Button': [0, -1, 0], reset_button: [0, 0, -1] };
const LED_ON = new THREE.Color(0x10ff28);
const LED_ON_INTENSITY = 3;           // HDR, so it blooms a little
const LED_OFF_TINT = new THREE.Color(0x26302a);   // unlit: the dark green lens
const LAMP_NODE = 'Keyboard Power LED';           // the Apple II's POWER key
const LAMP_ON = new THREE.Color(0xfff2d0);        // warm white through the cap
const LAMP_ON_INTENSITY = 0.6;
// The BBC Micro's CAPS LOCK LED: the MOS starts with CAPS LOCK on, so it lights at power on. It keeps its red dome
// colour and only glows (it does not follow the guest's lock state: the emulator does not report it).
// The NES's power LED ('status_led') is red too.
const RED_LED_NODES = ['bbc_led_caps_lock', 'status_led'];
const RED_LED_ON = new THREE.Color(0xff2a10);
const RED_LED_ON_INTENSITY = 2.5;
const NES_LED_ON = new THREE.Color(1, 0.06, 0.03);   // the NES's 'status_led' (its own 'LED | status red' material)
const NES_LED_ON_INTENSITY = 4;
const PRESS_DEPTH = 0.0018;          // metres the reset button sinks (along its RESET_NODES direction)
const CLICK_MAX_MOVE = 5;             // px: more than this between down and up is an orbit drag, not a press

export type PlaystationPanel = { setLed(on: boolean): void; dispose(): void };

/** null if the model has neither part. `onReset` is called for a click on the reset button. */
export function initPlaystationPanel(model: THREE.Object3D, camera: THREE.Camera, canvas: HTMLCanvasElement, onReset: () => void): PlaystationPanel | null {
  let reset: THREE.Object3D | undefined, lamp: THREE.Object3D | undefined;
  let resetDir = new THREE.Vector3(0, -1, 0);
  const leds: THREE.Object3D[] = [], redLeds: THREE.Object3D[] = [];
  model.traverse((o) => {
    // three.js turns spaces in node names into underscores; the original is kept in userData.
    const name = (o.userData?.name as string | undefined) ?? o.name;
    if (LED_NODES.includes(name)) leds.push(o);
    if (RESET_NODES[name]) { reset = o; resetDir = new THREE.Vector3(...RESET_NODES[name]); }
    if (name === LAMP_NODE) lamp = o;
    if (RED_LED_NODES.includes(name)) redLeds.push(o);
  });
  if (!leds.length && !reset && !lamp && !redLeds.length) return null;

  // The LED shares the details material (whose emissive map lights other parts) with the rest of the
  // console: give it its own copy, so it can go dark and come on by itself.
  const ledMeshes: THREE.Mesh[] = [];
  leds.forEach((o) => o.traverse((m) => { if ((m as THREE.Mesh).isMesh) ledMeshes.push(m as THREE.Mesh); }));
  const ledMats = ledMeshes.map((m) => {
    const mat = (m.material as THREE.MeshStandardMaterial).clone();
    mat.emissiveMap = null;
    m.material = mat;
    return mat;
  });
  // The Apple II's POWER key is a lamp: its cap keeps its own colour and glows from behind.
  const lampMats: THREE.MeshStandardMaterial[] = [];
  lamp?.traverse((m) => {
    if (!(m as THREE.Mesh).isMesh) return;
    const mesh = m as THREE.Mesh;
    const mat = (mesh.material as THREE.MeshStandardMaterial).clone();
    mat.emissiveMap = null;
    mesh.material = mat;
    lampMats.push(mat);
  });
  const redMats: THREE.MeshStandardMaterial[] = [], redIsNes: boolean[] = [];
  redLeds.forEach((o) => o.traverse((m) => {
    if ((m as THREE.Mesh).isMesh) redIsNes.push(((o.userData?.name as string | undefined) ?? o.name) === 'status_led');
    if (!(m as THREE.Mesh).isMesh) return;
    const mesh = m as THREE.Mesh;
    const mat = (mesh.material as THREE.MeshStandardMaterial).clone();
    mat.emissiveMap = null;
    mesh.material = mat;
    redMats.push(mat);
  }));
  const setLed = (on: boolean) => {
    redMats.forEach((mat, i) => {
      const nes = redIsNes[i];
      mat.emissive.copy(on ? (nes ? NES_LED_ON : RED_LED_ON) : new THREE.Color(0));
      mat.emissiveIntensity = on ? (nes ? NES_LED_ON_INTENSITY : RED_LED_ON_INTENSITY) : 0;
    });
    ledMats.forEach((mat) => {
      mat.color.copy(on ? LED_ON : LED_OFF_TINT);
      mat.emissive.copy(on ? LED_ON : new THREE.Color(0));
      mat.emissiveIntensity = on ? LED_ON_INTENSITY : 0;
    });
    lampMats.forEach((mat) => {
      mat.emissive.copy(on ? LAMP_ON : new THREE.Color(0));
      mat.emissiveIntensity = on ? LAMP_ON_INTENSITY : 0;
    });
  };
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
        w.addScaledVector(resetDir, PRESS_DEPTH);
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
