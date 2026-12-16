/**
 * Auto graphics: keeps the frame rate steady at the target (Graphics > Frame rate cap, or the display's
 * own rate) by changing the render scale while the scene runs, and by stepping quality settings down
 * (or back up) when the scale alone is not enough.
 *
 * The signal is measured, not guessed from the GPU's name:
 * - Every drawn frame: how long until the next display tick. A frame the GPU did not finish in time
 *   pushes that tick back, so a long gap is a missed frame. Works in every browser.
 * - Where the browser has a GPU timer (EXT_disjoint_timer_query_webgl2): the GPU time of each draw,
 *   which also says how much room there is to raise the scale again.
 * Cost grows with the pixel count, so the scale moves by the square root of the time ratio.
 *
 * Quality steps only touch settings the user never picked (main.ts: graphicsChoice handles).
 * The step and scale are saved, so the next visit starts where this one settled.
 */

const STORE = 'imac-gfx-auto';
const WINDOW_MS = 500;        // a decision at most this often
const MIN_SAMPLES = 12;       // drawn frames needed before a window counts
const STALL_MS = 250;         // a gap this long is a load or compile stall: not a GPU measure
const SETTLE_MS = 1500;       // ignore frames this long after a stall
const MISS_DOWN = 0.12;       // share of missed frames that lowers the scale
const UP_CLEAN_WINDOWS = 6;   // clean windows in a row before a blind step up (no GPU timer)
const UP_BLOCK_MS = 30000;    // after a step up that failed, no more for this long

export type AutoState = { scale: number; step: number };

export type AutoHooks = {
  /** Device pixel ratio cap: the most the scale goes to (min(dpr, 2)). */
  maxRatio(): number;
  /** Set the pixel ratio (and resize buffers). */
  setRatio(r: number): void;
  /** How many quality steps exist; step 0 is full quality. */
  steps: number;
  /** Apply quality step n (0: defaults). */
  setStep(n: number): void;
  /** Target frame interval in ms from the frame cap (0: none, use the display rate). */
  capMs(): number;
};

export class AutoGraphics {
  enabled = false;
  /** Scale as a share of maxRatio (1: full). */
  scale = 1;
  step = 0;
  refreshMs = 1000 / 60;
  hasGpu = false;

  private hooks: AutoHooks;
  private winStart = 0;
  private samples = 0;
  private misses = 0;
  /** Frames far over (4x the target): loads and compiles, unless most frames are like that. */
  private hitches = 0;
  private cpuBound = 0;
  private gpuSum = 0;
  private gpuN = 0;
  private settleUntil = 0;
  private clean = 0;
  private upBlockedUntil = 0;
  /** After a blind step up: the scale and step to go back to if it misses. */
  private probe: { scale: number; step: number; until: number } | null = null;
  private saveTimer = 0;

  constructor(hooks: AutoHooks) {
    this.hooks = hooks;
    try {
      const s = JSON.parse(localStorage.getItem(STORE) ?? 'null') as AutoState | null;
      if (s && Number.isFinite(s.scale) && Number.isFinite(s.step)) {
        this.scale = Math.min(1, Math.max(this.hardFloor(), s.scale));
        this.step = Math.min(hooks.steps, Math.max(0, Math.round(s.step)));
      } else {
        this.firstGuess();
      }
    } catch { /* storage unavailable */ }
  }

  /** First visit only: software renderers start low. Everything else starts at full and is measured. */
  private firstGuess() {
    let name = '';
    try {
      const gl = document.createElement('canvas').getContext('webgl2');
      const ext = gl?.getExtension('WEBGL_debug_renderer_info');
      name = String(gl && ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl?.getParameter(gl.RENDERER) ?? '');
      (gl?.getExtension('WEBGL_lose_context'))?.loseContext();
    } catch { /* no WebGL here: main.ts will say so */ }
    if (/swiftshader|llvmpipe|software|basic render/i.test(name)) { this.step = this.hooks.steps; this.scale = 0.6; }
  }

  /** The lowest scale while quality steps are left: a little blur before giving up effects. */
  private softFloor() {
    const max = this.hooks.maxRatio();
    return Math.min(1, Math.max(Math.min(1, max), max * 0.6) / max);
  }
  /** The lowest scale at all. */
  private hardFloor() {
    return Math.max(0.3, 0.6 / this.hooks.maxRatio());   // never under a 0.6 pixel ratio
  }
  private floor() { return this.step < this.hooks.steps ? this.softFloor() : this.hardFloor(); }

  /** Pixel ratio to draw at now. */
  ratio() {
    const max = this.hooks.maxRatio();
    return Math.max(0.5, Math.round(max * this.scale * 20) / 20);
  }

  /** Start (or stop) adapting; applies the saved scale and step. */
  setEnabled(on: boolean) {
    this.enabled = on;
    this.reset(performance.now());
    if (on) { this.hooks.setStep(this.step); this.hooks.setRatio(this.ratio()); }
    else this.hooks.setStep(0);   // a fixed scale: the user's own settings, at their defaults
  }

  private targetMs() { return Math.max(this.hooks.capMs(), this.refreshMs); }

  /**
   * Each display tick. `gap`: ms since the previous tick; `drewLast`: the previous tick drew a frame;
   * `cpuLast`: main-thread ms that frame took.
   */
  tick(now: number, gap: number, drewLast: boolean, cpuLast: number) {
    if (gap <= 0) return;
    // The refresh rate: any short gap is a display tick (pulls the estimate down fast); idle ticks, after no draw,
    // are pure display ticks (follow them both ways, for a move to a slower screen).
    if (gap > 3 && gap < this.refreshMs * 0.95) this.refreshMs += (gap - this.refreshMs) * 0.2;
    else if (!drewLast && gap > 3 && gap < 60) this.refreshMs += (gap - this.refreshMs) * 0.05;
    if (!drewLast) return;
    if (!this.enabled || document.hidden) return;
    if (gap > STALL_MS) { this.settleUntil = now + SETTLE_MS; this.reset(now); return; }
    if (now < this.settleUntil) return;
    const target = this.targetMs();
    const late = gap > Math.max(this.refreshMs * 1.5, target * 1.2);
    this.samples++;
    if (gap > target * 4) this.hitches++;
    else if (late) {
      this.misses++;
      if (cpuLast > target * 0.8) this.cpuBound++;   // the main thread was the slow part: pixels will not help
    }
    if (now - this.winStart >= WINDOW_MS && this.samples >= MIN_SAMPLES) this.decide(now);
  }

  /** A GPU timer result for one draw, in ms. */
  gpu(ms: number) {
    this.hasGpu = true;
    if (!this.enabled || ms <= 0 || ms > STALL_MS) return;
    this.gpuSum += ms; this.gpuN++;
  }

  private reset(now: number) {
    this.winStart = now;
    this.samples = this.misses = this.hitches = this.cpuBound = this.gpuN = 0;
    this.gpuSum = 0;
  }

  private decide(now: number) {
    const target = this.targetMs();
    const misses = this.misses + (this.hitches > this.samples / 2 ? this.hitches : 0);
    const missRate = misses / this.samples;
    const gpuBoundMisses = misses - this.cpuBound;
    const gpuAvg = this.gpuN >= MIN_SAMPLES / 2 ? this.gpuSum / this.gpuN : 0;
    let scale = this.scale, step = this.step;

    const overGpu = gpuAvg > target * 0.9;
    const missing = missRate > MISS_DOWN && gpuBoundMisses > this.cpuBound;
    if (overGpu || missing) {
      // Down. With a GPU time, aim for 75% of the budget; else a fixed step.
      const f = gpuAvg ? Math.min(0.95, Math.max(0.7, Math.sqrt(target * 0.75 / gpuAvg))) : 0.85;
      if (this.probe) { scale = this.probe.scale; step = this.probe.step; this.upBlockedUntil = now + UP_BLOCK_MS; this.probe = null; }
      else if (scale > this.floor() + 0.01) scale = Math.max(this.floor(), scale * f);
      else if (step < this.hooks.steps) step++;
      else scale = Math.max(this.hardFloor(), scale * f);
      this.clean = 0;
    } else {
      if (this.probe && now > this.probe.until) this.probe = null;   // the step up held
      this.clean = missRate < 0.02 ? this.clean + 1 : 0;
      const roomy = gpuAvg ? gpuAvg < target * 0.55 && missRate < 0.02 : this.clean >= UP_CLEAN_WINDOWS;
      if (roomy && !this.probe && now >= this.upBlockedUntil) {
        const from = { scale, step };
        if (step > 0 && scale >= 0.99) step--;   // full resolution and room to spare: bring an effect back
        else if (scale < 1) scale = Math.min(1, scale * (gpuAvg ? Math.min(1.12, Math.sqrt(target * 0.7 / gpuAvg)) : 1.08));
        if (scale !== from.scale || step !== from.step) {
          // Effects cost more than their pixels say, and without a GPU timer an up step is a guess: try it, keep it if it holds.
          if (!gpuAvg || step !== from.step) this.probe = { ...from, until: now + 2500 };
          this.clean = 0;
        }
      }
    }
    if (step !== this.step) { this.step = step; this.hooks.setStep(step); this.settleUntil = now + SETTLE_MS; }
    if (Math.abs(scale - this.scale) > 0.001) {
      const before = this.ratio();
      this.scale = scale;
      if (this.ratio() !== before) this.hooks.setRatio(this.ratio());
    }
    this.save();
    this.reset(now);
  }

  private save() {
    clearTimeout(this.saveTimer);
    this.saveTimer = window.setTimeout(() => {
      try { localStorage.setItem(STORE, JSON.stringify({ scale: +this.scale.toFixed(3), step: this.step } satisfies AutoState)); } catch { /* ignore */ }
    }, 2000);
  }

  /** Start over from full quality (Graphics > Re-detect). */
  redetect() {
    this.scale = 1; this.step = 0; this.probe = null; this.clean = 0; this.upBlockedUntil = 0;
    try { localStorage.removeItem(STORE); } catch { /* ignore */ }
    if (this.enabled) { this.hooks.setStep(0); this.hooks.setRatio(this.ratio()); }
    this.reset(performance.now());
  }
}
