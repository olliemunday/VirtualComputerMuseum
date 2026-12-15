/**
 * Render on demand: the main loop (main.ts) draws the scene only while something changes, and slowly otherwise.
 * Code that changes the scene outside the loop's own checks (camera, poses, input) calls wake() so the next
 * frames are drawn at full rate.
 */
let until = 0;

/** Draw at full rate for at least `ms` from now (0: just the next frame). */
export function wake(ms = 0) {
  const t = performance.now() + ms;
  if (t > until) until = t;
}

/** True while a wake() is still running. */
export function isAwake(now: number) { return now <= until; }
