// The power button on the base: click (or tap) it to switch the Mac on.
import * as THREE from 'three';
import { initPowerHint, type PowerHint } from './power-hint';

const CLICK_MAX_MOVE = 5;    // px: more than this between down and up is an orbit drag, not a press
const PRESS_DEPTH = 0.0012;  // metres the button sinks while it is held down

/**
 * How a machine's button moves and where its hint points. All vectors are in world coordinates (the
 * model stands upright, unrotated). Without any of it, the button sinks towards the model's vertical axis.
 */
export type PowerOptions = {
  /** Direction the button faces (default: out from the model's vertical axis); for the hint and "round the back". */
  facing?: [number, number, number];
  /** Sink along this direction instead of towards the axis. */
  inward?: [number, number, number];
  /** Metres it sinks (default 0.0012). */
  depth?: number;
  /**
   * A rocker switch: it tips about `axis` through its centre by `degrees` (positive = right-handed turn
   * about the axis) while held, and stays tipped while the machine is on.
   */
  rocker?: { axis: [number, number, number]; degrees: number };
  /**
   * A toggle switch (the IBM PC 5150's): flicks about `axis` to `onDegrees` when the machine is switched on
   * and to `offDegrees` when it is off. Clicking it while the machine runs flicks it off and stops the
   * machine hard (no shutdown). `pivot` is the hinge's offset from the switch's centre, in metres.
   */
  toggle?: { axis: [number, number, number]; onDegrees: number; offDegrees: number; pivot?: [number, number, number]; /** The hinge is the part's own origin (a node modelled with its origin on the pivot), not its centre. */ atOrigin?: boolean };
  /** A push button that also switches the machine off: pressed while it runs, it stops it hard (no shutdown), as a toggle does. */
  latch?: boolean;
  /** A push-push button (the Apple II monitor's): it stays sunk while the machine is on and pops back up when it goes off. */
  stayDown?: boolean;
  /** The hint's second line while the button is out of sight (default "The power button is on the back"). */
  hiddenHint?: string;
  /** No "Press to turn on" label (a TV's button, beside the machine's own, which has the hint). */
  noHint?: boolean;
  /** Asked on every press: true refuses it (the machine stays off), e.g. a native-only machine on the website (src/platform.ts). */
  refuse?: () => boolean;
};

export type Power = { readonly on: boolean; press(): void; off(): void; /** Remove the hint and every listener. */ dispose(): void };

export function initPower(model: THREE.Object3D, partNames: string[], camera: THREE.Camera, canvas: HTMLCanvasElement, onPress: () => void, options: PowerOptions = {}, onSwitchOff?: () => void): Power {
  const parts: THREE.Object3D[] = [];
  model.traverse((o) => {
    // GLTFLoader sanitises names; the original is kept in userData.name.
    if (!partNames.includes((o.userData?.name as string | undefined) ?? o.name)) return;
    // A part with several materials loads as a group of meshes: take the meshes.
    o.traverse((m) => { if ((m as THREE.Mesh).isMesh && !parts.includes(m)) parts.push(m); });
  });
  if (!parts.length) throw new Error(`Power: mesh "${partNames[0]}" not found in model`);

  // The button travels along the line from its centre to the base's vertical axis (or `options.inward`).
  const union = new THREE.Box3();
  parts.forEach((p) => union.expandByObject(p));
  const centreWorld = union.getCenter(new THREE.Vector3());
  const centre = new THREE.Box3().setFromObject(parts[0]).getCenter(new THREE.Vector3()).sub(model.getWorldPosition(new THREE.Vector3()));
  const inward = (options.inward ? new THREE.Vector3(...options.inward) : new THREE.Vector3(-centre.x, 0, -centre.z))
    .normalize().multiplyScalar(options.depth ?? PRESS_DEPTH);
  const rest = parts.map((p) => p.position.clone());
  const restQuat = parts.map((p) => p.quaternion.clone());
  const rocker = options.rocker;
  const holds = !!rocker || !!options.stayDown;   // stays down (or tipped) while the machine is on
  const rockQuat = rocker ? new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(...rocker.axis).normalize(), THREE.MathUtils.degToRad(rocker.degrees)) : null;
  const tg = options.toggle;
  const tgAxis = tg ? new THREE.Vector3(...tg.axis).normalize() : null;
  const tgPivot = tg ? (tg.atOrigin ? parts[0].getWorldPosition(new THREE.Vector3()) : centreWorld.clone().add(new THREE.Vector3(...(tg.pivot ?? [0, 0, 0])))) : null;
  let angle = tg ? tg.offDegrees : 0;   // where the toggle switch is now, in degrees
  let anim = 0;
  /** Put a toggle switch at `deg`, turned about its hinge from its modelled pose. */
  const setAngle = (deg: number) => {
    angle = deg;
    const q = new THREE.Quaternion().setFromAxisAngle(tgAxis!, THREE.MathUtils.degToRad(deg));
    parts.forEach((p, i) => {
      p.position.copy(rest[i]);
      p.quaternion.copy(restQuat[i]);
      if (!p.parent) return;
      p.parent.updateWorldMatrix(true, false);
      p.updateWorldMatrix(true, false);
      p.getWorldPosition(wp);
      p.getWorldQuaternion(wq);
      wp.sub(tgPivot!).applyQuaternion(q).add(tgPivot!);
      wq.premultiply(q);
      p.position.copy(p.parent.worldToLocal(wp));
      p.parent.getWorldQuaternion(pq);
      p.quaternion.copy(pq.invert().multiply(wq));
      p.updateMatrixWorld(true);
    });
  };
  /** Flick to `deg` with a quick ease-out and a little overshoot, as a spring-loaded lever settles. */
  const flickTo = (deg: number) => {
    cancelAnimationFrame(anim);
    const from = angle, t0 = performance.now(), dur = 160;
    const step = (now: number) => {
      const t = Math.min(1, (now - t0) / dur);
      const e = 1 - Math.pow(1 - t, 3) + Math.sin(t * Math.PI) * 0.08;
      setAngle(from + (deg - from) * e);
      if (t < 1) anim = requestAnimationFrame(step); else setAngle(deg);
    };
    anim = requestAnimationFrame(step);
  };
  const wp = new THREE.Vector3(), wq = new THREE.Quaternion(), pq = new THREE.Quaternion();
  if (tg) setAngle(tg.offDegrees);
  /** `down`: held (or, for a rocker, tipped); false: back at rest. */
  const sink = (down: boolean) => parts.forEach((p, i) => {
    p.position.copy(rest[i]);
    p.quaternion.copy(restQuat[i]);
    if (down && p.parent) {
      p.parent.updateWorldMatrix(true, false);
      if (rockQuat) {
        // Turn about the axis through the button's centre, in world space.
        p.updateWorldMatrix(true, false);
        p.getWorldPosition(wp);
        p.getWorldQuaternion(wq);
        wp.sub(centreWorld).applyQuaternion(rockQuat).add(centreWorld);
        wq.premultiply(rockQuat);
        p.position.copy(p.parent.worldToLocal(wp));
        p.parent.getWorldQuaternion(pq);
        p.quaternion.copy(pq.invert().multiply(wq));
      } else {
        // Move by `inward` in world space, whatever the parent's transform is.
        const a = p.parent.worldToLocal(p.getWorldPosition(new THREE.Vector3()).add(inward));
        p.position.copy(a);
      }
    }
    // The hit test on release must see the button back at rest, not where the last drawn frame
    // left it (sunk behind the bezel on the iMac G3, so the release missed it).
    p.updateMatrixWorld(true);
  });

  const raycaster = new THREE.Raycaster();
  const ndc = new THREE.Vector2();
  const overButton = (e: PointerEvent): boolean => {
    const r = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    raycaster.setFromCamera(ndc, camera);
    const hit = raycaster.intersectObjects(parts, false)[0];
    if (!hit) return false;
    // Not if something else (the display, the arm) is in front of it.
    const first = raycaster.intersectObject(model, true)[0];
    return !first || parts.includes(first.object) || first.distance > hit.distance - (tg ? 0.03 : 1e-4);   // a toggle sits half hidden in its bezel
  };

  let on = false;
  // "Press to turn on", pointing at the button wherever it is on screen (while the Mac is off).
  let hint: PowerHint | null = options.noHint ? null : initPowerHint(model, parts, camera, canvas, options.facing, options.hiddenHint ? { on: 'Press to turn on', hidden: options.hiddenHint } : undefined);

  function press() {
    if (on || options.refuse?.()) return;
    on = true;
    hint?.dispose();
    hint = null;
    if (tg) flickTo(tg.onDegrees);
    else if (holds) sink(true);   // a rocker stays tipped, a push-push button down, while the machine is on
    onPress();
  }

  /** The Mac has shut down: the button can switch it on again. */
  function off() {
    if (!on) return;
    on = false;
    if (tg) flickTo(tg.offDegrees);
    else if (holds) sink(false);
    hint = options.noHint ? null : initPowerHint(model, parts, camera, canvas, options.facing, options.hiddenHint ? { on: 'Press to turn on', hidden: options.hiddenHint } : undefined);
  }

  const listeners = new AbortController();
  const { signal } = listeners;
  let down: { x: number; y: number } | null = null;
  canvas.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 || !overButton(e)) return;
    down = { x: e.clientX, y: e.clientY };
    if (!tg) sink(true);
  }, { signal });
  const up = (e: PointerEvent) => {
    const d = down; down = null;
    if (!d) return;
    if (!tg) sink(false);
    const click = e.type === 'pointerup' && Math.hypot(e.clientX - d.x, e.clientY - d.y) <= CLICK_MAX_MOVE && overButton(e);
    if (click && (tg || options.latch) && on) { off(); onSwitchOff?.(); return; }   // flicked down / pressed again: stop the machine hard
    if (click) press();
    if (holds && on && !tg) sink(true);
  };
  window.addEventListener('pointerup', up, { signal });
  window.addEventListener('pointercancel', up, { signal });
  // After the rig's own pointermove handler, which sets the cursor for the display.
  canvas.addEventListener('pointermove', (e) => { if (!down && !e.buttons && overButton(e)) canvas.style.cursor = 'pointer'; }, { signal });

  return {
    get on() { return on; }, press, off,
    dispose() { cancelAnimationFrame(anim); listeners.abort(); hint?.dispose(); hint = null; },
  };
}
