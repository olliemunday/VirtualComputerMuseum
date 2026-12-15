// The PlayStation 2's front LEDs (SCPH-3xxxx/5xxxx). Each front cap has a small round lens in one corner of its
// face: top right on RESET (green while on), bottom right on EJECT (blue while on). Both are dark while off. The icons are
// only print. The model has no lens parts, so each lens is a small disc added here as a child of its cap node, so
// it moves with the cap when pressed.
import * as THREE from 'three';

// Positions in the GLB's own space (mm; the model faces -x, y up). Cap faces are at x = -317.06; RESET spans
// y 259.9..272.8, EJECT y 233.3..246.0, both z -103.4..-90.8 (z -90.8 is the right edge seen from the front).
const FACE_X = -317.06 - 0.06;   // a hair proud of the face, so the disc never fights with it
const RIGHT_Z = -90.81 - 1.75;   // 1.75 mm in from the right edge
const LENSES = [
  { cap: 'front_but_reset', y: 272.75 - 1.75 },   // top right
  { cap: 'front_but_eject', y: 233.35 + 1.75 },   // bottom right
] as const;
const RADIUS = 0.6;              // mm: a 1.2 mm lens
const GREEN = new THREE.Color(0x14ff30), BLUE = new THREE.Color(0x2a6dff);
const DARK = new THREE.Color(0x2b2b2d);   // unlit: the smoky lens
const LIT = 3;                            // HDR emissive, so it blooms a little

export type Ps2Leds = { set(on: boolean): void; dispose(): void };

/** null when the model has neither cap. Starts off (both dark). */
export function initPs2Leds(model: THREE.Object3D): Ps2Leds | null {
  model.updateMatrixWorld(true);
  const geo = new THREE.CircleGeometry(RADIUS, 20);
  const made: { mesh: THREE.Mesh; mat: THREE.MeshStandardMaterial }[] = [];
  for (const l of LENSES) {
    const cap = model.getObjectByName(l.cap);
    if (!cap) continue;
    const mat = new THREE.MeshStandardMaterial({ color: DARK, roughness: 0.15, metalness: 0 });
    const mesh = new THREE.Mesh(geo, mat);
    mesh.name = `${l.cap}_led`;
    mesh.position.set(FACE_X, l.y, RIGHT_Z);
    mesh.rotation.y = -Math.PI / 2;   // the disc faces +z; turn it to face -x (out of the front)
    model.add(mesh);
    mesh.updateMatrixWorld(true);
    cap.attach(mesh);                 // keep its place, ride with the cap
    made.push({ mesh, mat });
  }
  if (!made.length) { geo.dispose(); return null; }
  const light = (i: number, colour: THREE.Color | null) => {
    const m = made[i]?.mat;
    if (!m) return;
    if (colour) { m.color.copy(colour); m.emissive.copy(colour); m.emissiveIntensity = LIT; }
    else { m.color.copy(DARK); m.emissive.setRGB(0, 0, 0); m.emissiveIntensity = 0; }
  };
  const set = (on: boolean) => { light(0, on ? GREEN : null); light(1, on ? BLUE : null); };
  set(false);
  return {
    set,
    dispose() { for (const { mesh, mat } of made) { mesh.removeFromParent(); mat.dispose(); } geo.dispose(); },
  };
}
