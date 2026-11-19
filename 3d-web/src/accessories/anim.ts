// A small timeline of tweens for accessories: each runs from `start` for `dur` seconds of the timeline's own clock,
// which only moves when update(dt) is called (so a test can step it), and `finish()` plays everything left to its end.
// A tween's `begin` runs just before its first frame (reparenting, picking up where the object is now), so tweens
// chained one after another always start from wherever the last one left the object.
import * as THREE from 'three';

export type Ease = (t: number) => number;
export const linear: Ease = (t) => t;
export const easeInOut: Ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
export const easeOut: Ease = (t) => 1 - (1 - t) ** 3;
export const easeIn: Ease = (t) => t * t * t;

type Item = { start: number; dur: number; ease: Ease; update: (k: number) => void; begin?: () => void; end?: () => void; started: boolean; seq: number };

export class Timeline {
  private time = 0;
  private seq = 0;
  private items: Item[] = [];

  get busy(): boolean { return this.items.length > 0; }

  /** Run `update(k)` (k eased, 0..1) from `delay` seconds from now, for `dur` seconds. */
  add(delay: number, dur: number, update: (k: number) => void, o: { begin?: () => void; end?: () => void; ease?: Ease } = {}): void {
    this.items.push({ start: this.time + delay, dur, update, begin: o.begin, end: o.end, ease: o.ease ?? easeInOut, started: false, seq: this.seq++ });
  }

  /** Advance by dt seconds. True if anything ran. */
  update(dt: number): boolean {
    if (!this.items.length) return false;
    this.time += Math.min(dt, 0.25);   // a long pause (a hidden tab) does not skip the animation
    this.run(false);
    return true;
  }

  /** Play everything left to its end, in order, right now. */
  finish(): void {
    for (let guard = 0; this.items.length && guard < 100; guard++) {
      this.time = Math.max(this.time, ...this.items.map((i) => i.start + i.dur));
      this.run(true);
    }
  }

  /** Drop everything left, where it is. */
  clear(): void { this.items = []; }

  private run(all: boolean) {
    // In start order (then the order added), so begins see the effect of earlier tweens.
    const due = this.items.filter((i) => all || i.start <= this.time).sort((a, b) => a.start - b.start || a.seq - b.seq);
    for (const i of due) {
      if (!i.started) { i.started = true; i.begin?.(); }
      const k = all || i.dur <= 0 ? 1 : THREE.MathUtils.clamp((this.time - i.start) / i.dur, 0, 1);
      i.update(i.ease(k));
      if (k >= 1) { this.items.splice(this.items.indexOf(i), 1); i.end?.(); }
    }
  }
}

/**
 * Move `obj` (in its parent's frame, which `begin` may change first) to `pos` and/or turn it to `quat`.
 * `yEase` eases the height separately: easeOut rises first then travels, easeIn travels first then drops.
 */
export function tweenTo(tl: Timeline, obj: THREE.Object3D, delay: number, dur: number,
  to: { pos?: THREE.Vector3; quat?: THREE.Quaternion }, o: { ease?: Ease; yEase?: Ease; begin?: () => void; end?: () => void } = {}): void {
  const p0 = new THREE.Vector3(), q0 = new THREE.Quaternion();
  const ease = o.ease ?? easeInOut;
  tl.add(delay, dur, (t) => {
    // (`t` is linear here: each axis is eased below.)
    if (to.pos) {
      const k = ease(t), ky = (o.yEase ?? ease)(t);
      obj.position.set(p0.x + (to.pos.x - p0.x) * k, p0.y + (to.pos.y - p0.y) * ky, p0.z + (to.pos.z - p0.z) * k);
    }
    if (to.quat) obj.quaternion.slerpQuaternions(q0, to.quat, ease(t));
  }, { ease: linear, begin: () => { o.begin?.(); p0.copy(obj.position); q0.copy(obj.quaternion); }, end: o.end });
}

/** Turn `obj` about one of its own axes to `angle` (radians, its Euler rotation). */
export function turnTo(tl: Timeline, obj: THREE.Object3D, delay: number, dur: number, axis: 'x' | 'y' | 'z', angle: number, ease: Ease = easeInOut): void {
  let a0 = 0;
  tl.add(delay, dur, (k) => { obj.rotation[axis] = a0 + (angle - a0) * k; }, { ease, begin: () => { a0 = obj.rotation[axis]; } });
}
