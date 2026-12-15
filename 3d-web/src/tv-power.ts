// The power button and LED of a stand-alone TV or monitor (tvs.ts). The TV starts off: its picture stays dark
// (screen.ts setTvPowered) and its LED unlit until the button is pressed; pressing it again switches it off.
// It is independent of the machine's own power, so a console can run behind a dark screen.
import * as THREE from 'three';
import { initPower, type Power } from './power';
import { releaseTv, setTvPowered, showTvOsd } from './screen';

export type TvPowerSpec = {
  /** The button's node name in the TV's model. */
  button: string;
  /** The power LED's node name, if the model has one. */
  led?: string;
  /** Direction the button sinks, in world coordinates (the TV stands unrotated, front towards +z). */
  inward: [number, number, number];
  /** Metres it sinks. */
  depth: number;
  /** The input label shown top right for a few seconds after it comes on ("AV 1"); set from the TV and the machine's input (tvs.ts). */
  osd?: string;
};

export type TvPower = { readonly on: boolean; dispose(): void };

const LED_ON = new THREE.Color(0x10ff28);
const LED_ON_INTENSITY = 3;                       // HDR, so it blooms a little
const LED_OFF_TINT = new THREE.Color(0x26302a);   // unlit: the dark green lens

const nameOf = (o: THREE.Object3D) => (o.userData?.name as string | undefined) ?? o.name;

/** null if the TV's model has no such button. */
export function initTvPower(tv: THREE.Object3D, spec: TvPowerSpec, camera: THREE.Camera, canvas: HTMLCanvasElement): TvPower | null {
  let hasButton = false;
  const ledMats: THREE.MeshStandardMaterial[] = [];
  tv.traverse((o) => {
    const name = nameOf(o);
    if (name === spec.button) hasButton = true;
    if (spec.led && name === spec.led) {
      o.traverse((m) => {
        if (!(m as THREE.Mesh).isMesh) return;
        // Its own copy of the material, so it can go dark and come on by itself.
        const mesh = m as THREE.Mesh;
        const mat = (mesh.material as THREE.MeshStandardMaterial).clone();
        mat.emissiveMap = null;
        mesh.material = mat;
        ledMats.push(mat);
      });
    }
  });
  if (!hasButton) return null;
  const setLed = (on: boolean) => ledMats.forEach((mat) => {
    mat.color.copy(on ? LED_ON : LED_OFF_TINT);
    mat.emissive.copy(on ? LED_ON : new THREE.Color(0));
    mat.emissiveIntensity = on ? LED_ON_INTENSITY : 0;
  });
  const set = (on: boolean) => {
    setTvPowered(on); setLed(on);
    showTvOsd(on ? spec.osd ?? null : null);   // the input label, for a few seconds after it comes on
  };
  set(false);
  // A push-push button: it stays sunk while the TV is on, and pressing it again switches it off.
  const power: Power = initPower(tv, [spec.button], camera, canvas, () => set(true),
    { inward: spec.inward, depth: spec.depth, latch: true, stayDown: true, facing: [0, 0, 1], noHint: true }, () => set(false));
  return {
    get on() { return power.on; },
    dispose() { power.dispose(); setLed(false); releaseTv(); },   // the next machine's TV is not dark because this one was
  };
}
