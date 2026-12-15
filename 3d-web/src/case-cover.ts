// A PC tower's case cover (the Baby AT tower's one-piece top-and-sides shell): click it to take it off and see
// inside, click it again (where it has been set down) to put it back.
//
// Taking it off goes the way it does on the real thing, in one quick movement (~1.2 s):
//  - the rear case screws spin and back out of the cover, and are put away (hidden);
//  - the cover slides straight back off the chassis until it clears the rear panel;
//  - it is carried round to the right (away from the monitor, which stands on the left) and set down on the
//    table beside the tower, a little back, so the open chassis is seen from the front and when orbiting.
// Putting it back plays the same movement in reverse. A drag that starts on the cover orbits the view as usual;
// only a click (a press that hardly moves) works the cover.
//
// Nodes are found by their names in the model (three.js turns spaces into underscores; the original name is kept
// in userData.name), so the same spec works for any export that keeps the names. Missing screws are skipped.
import * as THREE from 'three';
import { playKey } from './key-sound';

export type CaseCoverSpec = {
  /** The cover's node: it is moved as a whole (with any children). */
  node: string;
  /** Screws holding it on, backed out first (they go along their parent's direction for world -z, out of the rear). */
  screws?: string[];
  /** Where it is set down, as a world offset in metres from where it sits on the chassis. Default: beside the tower on the right, a little back. */
  aside?: [number, number, number];
  /** How far it slides back before it is carried away, metres. Default: its own depth plus 2 cm (clear of the chassis). */
  slide?: number;
  /**
   * Once the cover is off, turn the whole tower this many degrees about the vertical (positive: its front swings
   * to the right), so an open side that faces left (toward the monitor) is turned to the viewer. It also moves right
   * as needed so it doesn't swing into the monitor. The cover stays where it was set down.
   */
  turn?: number;
  /**
   * Other parts that take the cover off when clicked while it is on: where the cover hardly shows from the front
   * (the ATX case's bezel wraps over the top of it). They don't put it back; only the cover does.
   */
  alsoOpens?: string[];
};

export type CaseCover = {
  /** Off (or coming off). */
  readonly open: boolean;
  setOpen(open: boolean): void;
  /** Advance the animation; call every frame. */
  update(dt: number): void;
  /** Changes whenever the cover moves (for redrawing shadows). */
  readonly version: number;
  dispose(): void;
};

const SECONDS = 1.2;          // the whole movement, either way (without a turn)
const TURN_SECONDS = 0.9;     // added for the tower's turn
// Phase boundaries (0..1 of the movement before any turn): screws out, then the slide, then the carry.
const SCREWS_END = 0.25;
const SLIDE_END = 0.6;
const SCREW_TRAVEL = 0.009;   // m a screw backs out before it is taken away
const SCREW_TURNS = 3;
const CARRY_LIFT = 0.04;      // m it is lifted clear of the table while carried
const CLICK_MAX_MOVE = 5;     // px: more than this between down and up is a drag (an orbit), not a click

const easeInOut = (t: number) => t * t * (3 - 2 * t);
const easeOut = (t: number) => 1 - (1 - t) * (1 - t) * (1 - t);
const easeIn = (t: number) => t * t * t;
const seg = (p: number, a: number, b: number) => THREE.MathUtils.clamp((p - a) / (b - a), 0, 1);

/**
 * @param occluders other things in front of it that should take the click instead (the monitor)
 * @param onSettle  called when a movement finishes (to refresh reflections)
 * @param onToggle  called when it is told to come off (true) or go back on (false): clicked, or setOpen
 * @returns null if the model has no such cover
 */
export function initCaseCover(model: THREE.Object3D, spec: CaseCoverSpec, occluders: THREE.Object3D[],
  camera: THREE.Camera, canvas: HTMLCanvasElement, onSettle?: () => void, onToggle?: (open: boolean) => void): CaseCover | null {
  let cover: THREE.Object3D | undefined;
  const screws: THREE.Object3D[] = [];
  model.traverse((o) => {
    const name = (o.userData?.name as string | undefined) ?? o.name;
    if (name === spec.node) cover = o;
    if (spec.screws?.includes(name)) screws.push(o);
  });
  if (!cover || !cover.parent) return null;
  const node = cover as THREE.Object3D;
  model.updateMatrixWorld(true);

  // The movement, worked out in the world and turned into offsets in the cover's parent.
  const box = new THREE.Box3().setFromObject(node);
  const size = box.getSize(new THREE.Vector3());
  const slide = spec.slide ?? size.z + 0.02;
  const aside = new THREE.Vector3(...(spec.aside ?? [size.x + 0.05, 0, -0.18]));
  const restLocal = node.position.clone();
  const restWorld = node.getWorldPosition(new THREE.Vector3());
  const toLocal = (worldOffset: THREE.Vector3) => node.parent!.worldToLocal(restWorld.clone().add(worldOffset)).sub(node.parent!.worldToLocal(restWorld.clone()));
  const slideBack = new THREE.Vector3(0, 0, -slide);
  const off = new THREE.Vector3();
  const restWorldQ = node.getWorldQuaternion(new THREE.Quaternion());

  // The tower's turn: about the vertical through the middle of its footprint, then moved right just enough that the
  // turned footprint reaches no further left than it did (the monitor stands on the left).
  const turnRad = THREE.MathUtils.degToRad(spec.turn ?? 0);
  const modelBox = new THREE.Box3().setFromObject(model);
  const pivot = modelBox.getCenter(new THREE.Vector3());
  let turnShift = 0;
  if (turnRad) {
    const c = Math.cos(turnRad), s = Math.sin(turnRad);
    let minX = Infinity;
    for (const x of [modelBox.min.x, modelBox.max.x]) for (const z of [modelBox.min.z, modelBox.max.z]) {
      const dx = x - pivot.x, dz = z - pivot.z;
      minX = Math.min(minX, pivot.x + dx * c + dz * s);
    }
    turnShift = Math.max(0, modelBox.min.x - minX) + 0.01;
  }
  const modelPos0 = model.position.clone();
  const modelQ0 = model.quaternion.clone();
  const yAxis = new THREE.Vector3(0, 1, 0);
  const turnQ = new THREE.Quaternion();
  const tmpV = new THREE.Vector3();
  const tmpQ = new THREE.Quaternion();
  // Of the whole movement, the part before the turn (screws, slide, carry) and the turn.
  const total = SECONDS + (turnRad ? TURN_SECONDS : 0);
  const preEnd = SECONDS / total;

  // Each screw backs out along world -z (in its parent's coordinates), turning about that line.
  const screwRest = screws.map((s) => {
    const back = new THREE.Vector3(0, 0, -1).transformDirection(new THREE.Matrix4().copy(s.parent!.matrixWorld).invert()).normalize();
    // transformDirection drops scale: the travel is scaled by hand so it is SCREW_TRAVEL metres in the world.
    const scale = s.parent!.getWorldScale(new THREE.Vector3()).x || 1;
    return { s, pos: s.position.clone(), q: s.quaternion.clone(), back, travel: SCREW_TRAVEL / scale, visible: s.visible };
  });
  const turn = new THREE.Quaternion();

  let wanted = false, phase = 0, version = 0;

  const pose = () => {
    const p = Math.min(phase / preEnd, 1);
    // The tower's turn (after the cover is down); the cover is then put back where it was set down, in the world.
    if (turnRad) {
      const t = easeInOut(seg(phase, preEnd, 1));
      turnQ.setFromAxisAngle(yAxis, turnRad * t);
      tmpV.copy(modelPos0).sub(pivot).applyQuaternion(turnQ).add(pivot);
      tmpV.x += turnShift * t;
      model.position.copy(tmpV);
      model.quaternion.copy(turnQ).multiply(modelQ0);
      model.updateMatrixWorld(true);
    }
    // Screws: out, turning anticlockwise as seen from behind, then put away.
    const sp = easeInOut(seg(p, 0, SCREWS_END * 0.9));
    for (const r of screwRest) {
      r.s.position.copy(r.pos).addScaledVector(r.back, r.travel * sp);
      r.s.quaternion.copy(r.q).premultiply(turn.setFromAxisAngle(r.back, -sp * SCREW_TURNS * Math.PI * 2));
      r.s.visible = r.visible && p < SCREWS_END;
      r.s.updateMatrixWorld(true);
    }
    // Cover: slides back, then is carried out to the side (sideways first, so it clears the chassis) and set down.
    const sl = easeInOut(seg(p, SCREWS_END, SLIDE_END));
    const c = seg(p, SLIDE_END, 1);
    off.copy(slideBack).multiplyScalar(sl);
    if (c > 0) {
      off.x += aside.x * easeOut(c);
      off.z += (aside.z + slide) * easeIn(c);   // from slid-back to aside
      off.y += aside.y * easeInOut(c) + CARRY_LIFT * Math.sin(Math.PI * c);
    }
    if (turnRad) {
      // Placed in the world, so the tower turning doesn't carry it.
      node.position.copy(node.parent!.worldToLocal(tmpV.copy(restWorld).add(off)));
      node.quaternion.copy(node.parent!.getWorldQuaternion(tmpQ).invert().multiply(restWorldQ));
    } else {
      node.position.copy(restLocal).add(toLocal(off));
    }
    node.updateMatrixWorld(true);
    version++;
  };

  // ---- Clicking ------------------------------------------------------------------------------------
  const coverMeshes = new Set<THREE.Object3D>();
  node.traverse((o) => { if ((o as THREE.Mesh).isMesh) coverMeshes.add(o); });
  const handleMeshes = new Set<THREE.Object3D>();
  if (spec.alsoOpens?.length) model.traverse((o) => {
    if (spec.alsoOpens!.includes((o.userData?.name as string | undefined) ?? o.name)) o.traverse((m) => { if ((m as THREE.Mesh).isMesh) handleMeshes.add(m); });
  });
  const raycaster = new THREE.Raycaster();
  const ndc = new THREE.Vector2();
  /** The cover is the first thing under the pointer (not the power button on the bezel, not the monitor in front). */
  const over = (e: PointerEvent): boolean => {
    const r = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    raycaster.setFromCamera(ndc, camera);
    const first = raycaster.intersectObjects([model, ...occluders], true).find((h) => h.object.visible)?.object;
    return !!first && (coverMeshes.has(first) || (!wanted && handleMeshes.has(first)));
  };

  const listeners = new AbortController();
  const { signal } = listeners;
  let down: { x: number; y: number; id: number } | null = null;
  let hover = false;
  // Not stopped from reaching the orbit controls: a drag from the cover turns the view, a click works the cover.
  canvas.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 || !over(e)) return;
    down = { x: e.clientX, y: e.clientY, id: e.pointerId };
  }, { signal });
  const up = (e: PointerEvent) => {
    const d = down;
    if (!d || e.pointerId !== d.id) return;
    down = null;
    if (e.type !== 'pointerup' || Math.hypot(e.clientX - d.x, e.clientY - d.y) > CLICK_MAX_MOVE || !over(e)) return;
    wanted = !wanted;   // mid-movement, a click sends it back the way it came
    onToggle?.(wanted);
  };
  window.addEventListener('pointerup', up, { signal });
  window.addEventListener('pointercancel', up, { signal });
  canvas.addEventListener('pointermove', (e) => {
    if (e.buttons) return;
    const o = over(e);
    if (o) canvas.style.cursor = 'pointer';
    else if (hover && canvas.style.cursor === 'pointer') canvas.style.cursor = '';
    hover = o;
  }, { signal });

  return {
    get open() { return wanted; },
    setOpen(open) { if (wanted === open) return; wanted = open; onToggle?.(open); },
    get version() { return version; },
    update(dt) {
      const target = wanted ? 1 : 0;
      if (phase === target) return;
      const step = Math.min(dt, 0.05) / total;
      phase = target > phase ? Math.min(phase + step, 1) : Math.max(phase - step, 0);
      pose();
      if (phase === target) {
        if (!wanted) playKey(true, 0.6);   // the cover seats on the chassis
        onSettle?.();
      }
    },
    dispose() {
      listeners.abort();
      if (hover) canvas.style.cursor = '';
      down = null;
      wanted = false;
      phase = 0;
      pose();
    },
  };
}
