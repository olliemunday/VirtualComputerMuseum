// Rigid-body physics for a device that is only shown (the iPad, the iPhone 4 on the website): the same simulation
// as the iPhone (src/phone-physics.ts) with grab-and-throw, and the same damage: cracked glass, dents and scuffs.
// There is no emulator, so the screen itself does not glitch or die.
import * as THREE from 'three';
import { initPhonePhysics, type PhoneWorld } from './phone-physics';
import { initPhoneCracks } from './phone-cracks';
import { initPhoneDamage, IPAD_PARTS, IPHONE_4_PARTS, IPHONE_18_PRO_PARTS, IPHONE_16_PRO_PARTS, type DamageParts } from './phone-damage';

export type DisplayPhysics = {
  setPhysics(on: boolean): void;
  /** Back to the starting pose, at rest, and mended. */
  resetPose(): void;
  /** Bumped whenever physics moved the device. */
  readonly version: number;
  dispose(): void;
};

/** What a device's shell is made of, and its front glass. */
export type DisplayLook = { parts: DamageParts; glass: string; corner: number };
export const IPAD_LOOK: DisplayLook = { parts: IPAD_PARTS, glass: 'Glass Bezel', corner: 0.012 };
export const IPHONE_4_LOOK: DisplayLook = { parts: IPHONE_4_PARTS, glass: 'black front.002', corner: 0.008 };
export const IPHONE_18_PRO_LOOK: DisplayLook = { parts: IPHONE_18_PRO_PARTS, glass: 'Front_Panel', corner: 0.0095 };
export const IPHONE_16_PRO_LOOK: DisplayLook = { parts: IPHONE_16_PRO_PARTS, glass: 'Front_Panel', corner: 0.0095 };

const CRACK_SPEED = 2.2;     // m/s: the glass hitting a surface this hard (a drop of about 25 cm) cracks

export function initDisplayPhysics(model: THREE.Object3D, screen: THREE.Mesh, camera: THREE.Camera, canvas: HTMLCanvasElement, world: PhoneWorld, look: DisplayLook): DisplayPhysics {
  // Cracks and dents are laid out in the model's upright frame: set up with a leant-back model (the iPad) untilted.
  const tilt = model.quaternion.clone();
  model.quaternion.identity(); model.updateWorldMatrix(true, true);
  const restWorldInverse = model.matrixWorld.clone().invert();
  const restMatrix = model.matrixWorld.clone();
  const restCentre = new THREE.Box3().setFromObject(model).getCenter(new THREE.Vector3());
  const cracks = initPhoneCracks(model, screen, restWorldInverse, look);
  const damage = initPhoneDamage(model, look.parts);
  model.quaternion.copy(tilt); model.updateWorldMatrix(true, true);

  const physics = initPhonePhysics(model, camera, canvas, world);
  physics.onScrape = (sc) => damage.scrape(sc.world, sc.normal, sc.slide);
  physics.onImpact = (hit) => {
    const struck = damage.hit({ point: hit.world, normal: hit.normal, speed: hit.speed, corners: hit.corners, edge: hit.edge, slide: hit.slide });
    const crack = (local: THREE.Vector3, speed: number) => cracks.add(local, Math.min(1, (speed - 2) / 5));
    const g = hit.glass;
    if (g && g.speed > CRACK_SPEED) crack(g.local.clone().add(restCentre), g.speed);
    // A corner or edge of the front glass hit (its black border): cracks from there.
    else if (struck?.glass && hit.speed > CRACK_SPEED) {
      crack(struck.point.clone().applyMatrix4(model.matrixWorld.clone().invert()).applyMatrix4(restMatrix), hit.speed);
    }
  };

  const ac = new AbortController();
  const opts = { capture: true, signal: ac.signal } as const;
  const swallow = (e: Event) => { e.preventDefault(); e.stopImmediatePropagation(); };
  let last = performance.now(), raf = 0;
  const animate = () => {
    raf = requestAnimationFrame(animate);
    const now = performance.now();
    physics.update((now - last) / 1000);
    last = now;
  };
  raf = requestAnimationFrame(animate);

  window.addEventListener('pointerdown', (e) => {
    if (!physics.enabled || e.target !== canvas || (e.pointerType === 'mouse' && e.button !== 0)) return;
    if (physics.grab(e)) swallow(e);
  }, opts);
  window.addEventListener('pointermove', (e) => { if (physics.grabbing) { physics.moveGrab(e); swallow(e); } }, opts);
  const lift = (e: PointerEvent) => { if (physics.grabbing) { physics.release(); swallow(e); } };
  window.addEventListener('pointerup', lift, opts);
  window.addEventListener('pointercancel', lift, opts);

  const mend = () => { cracks.clear(); damage.reset(); };
  return {
    get version() { return physics.version; },
    setPhysics(on) { physics.setEnabled(on); if (!on) mend(); },
    resetPose() { physics.reset(); mend(); },
    dispose() { ac.abort(); cancelAnimationFrame(raf); physics.reset(); cracks.dispose(); damage.dispose(); },
  };
}
