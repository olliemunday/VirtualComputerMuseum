// One package script in a QuickJS sandbox (docs/package-plan.md section 3). No DOM, no three: runs in script-worker.ts or node.
// The script sees only the `host` object built by PRELUDE. Tweens and waits run inside the sandbox (advanced by frame()), so the
// outside sees one small list of node changes per frame. Every call has a time limit; a breach stops the script for good.
// @ts-ignore vendored bundle, no types
import { loadQuickJS } from '../../vendor/quickjs/quickjs.mjs';

export type Vec3 = [number, number, number];
/** A node's transform as the script last set it (only the fields that changed this frame). */
export interface NodeChange { role: string; position?: Vec3; rotation?: Vec3; scale?: Vec3; visible?: boolean }
/** What the script asks the app to do besides moving nodes (src/package/script-client.ts checks and applies each). Roles name manifest nodes; ids name script callbacks. */
export type Cmd =
  | { k: 'targets'; t: Record<string, { hint?: string; click?: number; tap?: boolean; drag?: string; highlight?: string }> }
  | { k: 'hold'; role: string; label: string; rest: number; rot: Vec3; onPlace?: number; onCancel?: number; into: { role: string; hint: string; fits: boolean; put?: number }[] }
  | { k: 'letgo' }
  | { k: 'chooser'; c: null | { title: string; anchor?: string; rows: { id: string; label: string; icon?: string; role: string }[]; pick?: number; all?: { label: string; run: number }; actions?: { label: string; run: number }[] } }
  | { k: 'actions'; list: { label: string; run: number }[] }
  | { k: 'remove'; keep?: boolean }
  | { k: 'spill'; done?: number }
  /** Move a node under another node (null: the table, the object's root) keeping where it is in the world; the app answers with the node's new local transform (Sandbox.reparented). */
  | { k: 'reparent'; role: string; parent: string | null; token: number }
  /** Put a media slot's library item in the user's hand. */
  | { k: 'take'; id: string }
  | { k: 'putaway'; id: string }
  | { k: 'accept'; on: boolean }
  | { k: 'seal'; on: boolean }
  /** The script's state to keep (host.save), as JSON-able data: handed back as host.saved when the object is brought back. */
  | { k: 'save'; data: unknown }
  /** Set a node's material (every mesh under it). color/emissive 0xrrggbb, opacity 0..1, map a texture (null clears). */
  | { k: 'mat'; role: string; color?: number; emissive?: number; opacity?: number; map?: TexRef | null }
  /** Draw ops on a script canvas (CanvasOp lists are replayed by the app's own whitelist: no code crosses over). */
  | { k: 'canvas'; id: number; w: number; h: number; ops: CanvasOp[] }
  | { k: 'sound'; name: string; volume: number; rate: number };
/** A texture a script can use: a package file (by asset name or path), a script canvas, or a media slot's drawn label. */
export type TexRef = { t: 'asset'; path: string } | { t: 'canvas'; id: number } | { t: 'label'; slot: string };
/** One drawing step: [name, ...args]. */
export type CanvasOp = (string | number | boolean | null | TexRef | { grad: [number, number, number, number, [number, string][]] } | number[])[];
/** A media slot as the script sees it (host.media.list). state: 'in' = still in the object, 'out' = on the table, in the hand or in a drive. */
export interface MediaSlotInfo { id: string; kind: string; label: string; bound: boolean; name?: string; state: 'unbound' | 'in' | 'out'; /** Out and in a drive (not lying about). */ inDrive?: boolean }
/** A callback to run in the script: a handler id from a Cmd, and its argument (a row id, ...). */
export interface ScriptEvent { h: number; a?: string }
export interface Frame { changes: NodeChange[]; cmds: Cmd[] }
export interface NodeInit { position: Vec3; rotation: Vec3; scale: Vec3; visible: boolean; /** Bounding box size when the script started (metres, in the world frame). */ size?: Vec3 }

export const SANDBOX_LIMITS = { saveChars: 16384, heapBytes: 32 << 20, stackBytes: 512 << 10, maxMs: 50, startupMs: 500, maxChangesPerFrame: 1000, maxCmdsPerFrame: 200, maxCanvasOps: 2000, maxCanvases: 16, maxCanvasSide: 2048, maxLogChars: 2000 };

type QJS = { newRuntime(): any };
let qjsPromise: Promise<QJS> | null = null;
/** Load the QuickJS wasm once. `wasm` is the bytes of vendor/quickjs/quickjs.wasm. */
export function initQuickJS(wasm: ArrayBuffer): Promise<QJS> {
  return (qjsPromise ??= loadQuickJS(wasm));
}

// Runs inside the sandbox. Gets `native` = { log, notice } and returns { start, frame }. Nothing here leaks to the script
// except `host`; Date and Math.random are removed (host.now() / host.random() instead).
const PRELUDE = `(function (native) {
  'use strict';
  const EASE = {
    linear: (t) => t, easeIn: (t) => t * t, easeOut: (t) => 1 - (1 - t) * (1 - t),
    easeInOut: (t) => (t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2),
  };
  let now = 0, seed = 0x9e3779b9;
  const rand = () => { seed ^= seed << 13; seed ^= seed >>> 17; seed ^= seed << 5; return (seed >>> 0) / 4294967296; };
  Math.random = rand;
  globalThis.Date = undefined;
  const nodes = new Map(), dirty = new Set(), tweens = [], waits = [];
  const handlers = [], cmds = [];
  let mediaSnap = [];
  const mediaHandlers = [];
  let targets = null;
  let savedState;
  const fnId = (f) => { if (f === undefined || f === null) return undefined; if (typeof f !== 'function') throw new TypeError('a callback must be a function'); handlers.push(f); return handlers.length - 1; };
  const roleOf = (n, what) => { if (!n || !nodes.has(n.role) || nodes.get(n.role).node !== n) throw new TypeError(what + ' must be a node from host.node()'); return n.role; };
  const text = (v, max, what) => { if (typeof v !== 'string' || v.length > max) throw new TypeError(what + ' must be a string of up to ' + max + ' characters'); return v; };
  const vec = (v, what) => {
    if (!Array.isArray(v) || v.length !== 3 || !v.every((x) => typeof x === 'number' && isFinite(x))) throw new TypeError(what + ' must be [x, y, z] numbers');
    return [v[0], v[1], v[2]];
  };
  const LIM = native.limits;

  // ---- Materials, canvases, sound ----
  const matDirty = new Map();
  const canvases = [];
  let opCount = 0;
  const colorOf = (v, what) => {
    if (typeof v === 'number' && isFinite(v) && v >= 0 && v <= 0xffffff) return v | 0;
    if (typeof v === 'string') { const m = /^#([0-9a-fA-F]{6})$/.exec(v) || (/^#([0-9a-fA-F]{3})$/.test(v) && [0, v.slice(1).split('').map((c) => c + c).join('')]); if (m) return parseInt(m[1], 16); }
    throw new TypeError(what + ' must be a colour like "#ff8800" or 0xff8800');
  };
  const isTex = (v) => v && typeof v === 'object' && (v.t === 'asset' || v.t === 'canvas' || v.t === 'label');
  const mkTex = (o) => Object.freeze(o);
  const hostTexture = (name) => mkTex({ t: 'asset', path: text(name, 240, 'texture name') });
  const matState = (role) => { let d = matDirty.get(role); if (!d) { d = {}; matDirty.set(role, d); } return d; };
  function addMaterialProps(node, role) {
    const cur = {};
    const def = (name, conv) => Object.defineProperty(node, name, { enumerable: true, get: () => cur[name], set: (v) => { cur[name] = v === null ? null : conv(v); matState(role)[name] = cur[name]; } });
    def('color', (v) => colorOf(v, 'color'));
    def('emissive', (v) => colorOf(v, 'emissive'));
    def('opacity', (v) => { v = Number(v); if (!(v >= 0 && v <= 1)) throw new TypeError('opacity must be 0 to 1'); return v; });
    def('map', (v) => { if (!isTex(v)) throw new TypeError('map must be a texture from host.texture(), a canvas or host.media.label()'); return v; });
  }
  const num = (v, what) => { if (typeof v !== 'number' || !isFinite(v)) throw new TypeError(what + ' must be a number'); return v; };
  const STYLE = ['fillStyle', 'strokeStyle', 'lineWidth', 'font', 'textAlign', 'textBaseline', 'globalAlpha'];
  function makeCanvas(w, h) {
    w = Math.floor(num(w, 'width')); h = Math.floor(num(h, 'height'));
    if (w < 1 || h < 1 || w > LIM.side || h > LIM.side) throw new RangeError('canvas size must be 1 to ' + LIM.side);
    if (canvases.length >= LIM.canvases) throw new RangeError('too many canvases (max ' + LIM.canvases + ')');
    const id = canvases.length, ops = [];
    const rec = (...op) => { if (++opCount > LIM.ops) throw new RangeError('too many canvas operations in one frame'); ops.push(op); };
    const ctx = {};
    const state = {};
    for (const p of STYLE) Object.defineProperty(ctx, p, { enumerable: true, get: () => state[p], set: (v) => {
      if (p === 'lineWidth' || p === 'globalAlpha') num(v, p);
      else if (p === 'fillStyle' || p === 'strokeStyle') { if (typeof v !== 'string' && !(v && v.grad)) throw new TypeError(p + ' must be a colour string or a gradient'); if (typeof v === 'string') text(v, 100, p); }
      else text(v, 100, p);
      state[p] = v; rec('set', p, v);
    } });
    const nums = (names) => (...a) => { for (let i = 0; i < names.length; i++) num(a[i], names[i]); return a.slice(0, names.length); };
    const simple = { fillRect: 4, strokeRect: 4, clearRect: 4, moveTo: 2, lineTo: 2, translate: 2, scale: 2, rotate: 1, arc: 5, roundRect: 5 };
    for (const name in simple) ctx[name] = (...a) => { if (a.length < simple[name]) throw new TypeError(name + ' needs ' + simple[name] + ' numbers'); const v = a.slice(0, simple[name]); v.forEach((x) => num(x, name)); rec(name, ...v); };
    for (const name of ['beginPath', 'closePath', 'fill', 'stroke', 'save', 'restore']) ctx[name] = () => rec(name);
    ctx.fillText = (t, x, y, maxW) => rec('fillText', text(String(t), 400, 'text'), num(x, 'x'), num(y, 'y'), maxW === undefined ? null : num(maxW, 'maxWidth'));
    ctx.strokeText = (t, x, y) => rec('strokeText', text(String(t), 400, 'text'), num(x, 'x'), num(y, 'y'));
    ctx.drawImage = (tex, x, y, dw, dh) => { if (!isTex(tex) || tex.t === 'canvas' && tex.id === id) throw new TypeError('drawImage needs a texture from host.texture() or another canvas'); rec('drawImage', tex, num(x, 'x'), num(y, 'y'), num(dw, 'w'), num(dh, 'h')); };
    // Text that shrinks and wraps to fit a box (the app's label fitter).
    ctx.fitText = (t, x, y, bw, bh, o) => { o = o || {}; rec('fitText', text(String(t), 400, 'text'), num(x, 'x'), num(y, 'y'), num(bw, 'w'), num(bh, 'h'), Math.max(1, Math.min(8, o.maxLines | 0 || 2)), o.color ? text(o.color, 100, 'color') : null, o.align === 'left' || o.align === 'right' ? o.align : 'center'); };
    ctx.linearGradient = (x0, y0, x1, y1, stops) => {
      if (!Array.isArray(stops) || stops.length < 1 || stops.length > 8) throw new TypeError('gradient needs 1 to 8 colour stops');
      return { grad: [num(x0, 'x0'), num(y0, 'y0'), num(x1, 'x1'), num(y1, 'y1'), stops.map((s) => [Math.max(0, Math.min(1, num(s[0], 'stop'))), text(s[1], 100, 'colour')])] };
    };
    const canvas = { width: w, height: h, ctx, texture: mkTex({ t: 'canvas', id }), _ops: ops, _w: w, _h: h, _sent: false };
    canvases.push(canvas);
    return Object.freeze({ width: w, height: h, ctx, texture: canvas.texture });
  }
  const sounds = new Map();
  const rateLimit = [];
  const hostSound = (name) => {
    name = text(name, 240, 'sound name');
    return Object.freeze({ play(o) { o = o || {}; const vol = o.volume === undefined ? 1 : Math.max(0, Math.min(1, num(o.volume, 'volume'))); const rate = o.rate === undefined ? 1 : Math.max(0.25, Math.min(4, num(o.rate, 'rate')));
      cmds.push({ k: 'sound', name, volume: vol, rate }); } });
  };
  const FIELDS = ['position', 'rotation', 'scale'];
  const reparents = new Map();
  let reToken = 0;
  function makeNode(role, init) {
    const st = { position: init.position.slice(), rotation: init.rotation.slice(), scale: init.scale.slice(), visible: init.visible };
    const mark = (f) => { st.dirty = st.dirty || {}; st.dirty[f] = true; dirty.add(role); };
    const node = { role };
    for (const f of FIELDS) Object.defineProperty(node, f, { enumerable: true, get: () => st[f].slice(), set: (v) => { st[f] = vec(v, f); mark(f); } });
    Object.defineProperty(node, 'visible', { enumerable: true, get: () => st.visible, set: (v) => { st.visible = !!v; mark('visible'); } });
    addMaterialProps(node, role);
    const size = (init.size || [0, 0, 0]).slice();
    Object.defineProperty(node, 'size', { enumerable: true, get: () => size.slice() });
    // Move under another node (or null: the table) keeping the world pose; resolves once the new local pose is known.
    node.reparent = (parent) => {
      const pr = parent === null || parent === undefined ? null : roleOf(parent, 'reparent');
      return new Promise((resolve) => { const token = ++reToken; reparents.set(token, { resolve, st }); cmds.push({ k: 'reparent', role, parent: pr, token }); });
    };
    node.tween = (props, ms, ease) => {
      if (typeof props !== 'object' || props === null) throw new TypeError('tween needs an object');
      const fn = EASE[ease === undefined ? 'easeOut' : ease];
      if (!fn) throw new TypeError('unknown ease: ' + ease);
      ms = Number(ms);
      if (!(ms >= 0) || !isFinite(ms)) throw new TypeError('tween duration must be a number of ms');
      const to = {};
      for (const f of FIELDS) if (props[f] !== undefined) to[f] = vec(props[f], f);
      return new Promise((resolve) => {
        // A later tween of the same field takes it over: the older one stops touching it.
        for (const tw of tweens) if (tw.node === node) for (const f in to) delete tw.to[f];
        tweens.push({ node, from: Object.fromEntries(Object.keys(to).map((f) => [f, st[f].slice()])), to, ms, fn, t: 0, resolve, st, mark });
      });
    };
    nodes.set(role, { st, node });
    return node;
  }
  const host = Object.freeze({
    node(role) { const n = nodes.get(role); if (!n) throw new Error('no node with role "' + role + '" (add it to "nodes" in the manifest)'); return n.node; },
    wait(ms) { ms = Number(ms); if (!(ms >= 0)) throw new TypeError('wait needs ms'); return new Promise((resolve) => waits.push({ left: ms, resolve })); },
    now: () => now,
    random: rand,
    log: (...a) => native.log(a.map((x) => { try { return typeof x === 'string' ? x : JSON.stringify(x); } catch { return String(x); } }).join(' ')),
    notice: (t) => native.notice(String(t)),
    // What the pointer can do over a node (and its children): a hint, a click, a drag, a highlight.
    target(node, spec) {
      const role = roleOf(node, 'target');
      spec = spec || {};
      targets = targets || {};
      targets[role] = {
        hint: spec.hint === undefined ? undefined : text(spec.hint, 120, 'hint'),
        click: fnId(spec.click),
        tap: !!spec.tap,
        drag: spec.drag ? roleOf(spec.drag, 'drag') : undefined,
        highlight: spec.highlight ? roleOf(spec.highlight, 'highlight') : undefined,
      };
    },
    untarget(node) { const role = roleOf(node, 'untarget'); if (targets) { delete targets[role]; } else targets = {}; },
    // Pick a node up into the user's hand.
    hold(node, o) {
      o = o || {};
      const into = (o.into || []).map((t) => ({ role: roleOf(t.node, 'into.node'), hint: text(t.hint || 'Put it back', 120, 'into.hint'), fits: t.fits !== false, put: fnId(t.onPut) }));
      cmds.push({ k: 'hold', role: roleOf(node, 'hold'), label: text(o.label || 'it', 60, 'label'), rest: Number(o.rest) || 0,
        rot: o.rotation ? vec(o.rotation, 'rotation') : [0, 0, 0], onPlace: fnId(o.onPlace), onCancel: fnId(o.onCancel), into });
    },
    letGo() { cmds.push({ k: 'letgo' }); },
    // A panel beside the object listing what can be taken out; host.chooser(null) closes it.
    chooser(c) {
      if (c === null) { cmds.push({ k: 'chooser', c: null }); return; }
      const rows = (c.rows || []).map((r) => ({ id: text(r.id, 64, 'row id'), label: text(r.label, 80, 'row label'), icon: r.icon === undefined ? undefined : text(r.icon, 2000, 'row icon'), role: roleOf(r.node, 'row node') }));
      cmds.push({ k: 'chooser', c: { title: text(c.title || '', 80, 'title'), anchor: c.anchor ? roleOf(c.anchor, 'anchor') : undefined, rows, pick: fnId(c.onPick),
        all: c.all ? { label: text(c.all.label, 60, 'label'), run: fnId(c.all.onClick) } : undefined,
        actions: (c.actions || []).map((a) => ({ label: text(a.label, 60, 'label'), run: fnId(a.onClick) })) } });
    },
    // Entries in the accessories menu beside Remove ("Pack away").
    actions(list) { cmds.push({ k: 'actions', list: (list || []).map((a) => ({ label: text(a.label, 60, 'label'), run: fnId(a.onClick) })) }); },
    remove(o) { cmds.push({ k: 'remove', keep: !!(o && o.keep) }); },
    // State to keep across reloads (JSON data); host.saved gives it back, with the poses of the object's parts lying on
    // the table ({ data, poses: { role: { position, rotation } } }), when the scene brings the object back.
    save(data) {
      let json;
      try { json = JSON.stringify(data === undefined ? null : data); } catch { throw new TypeError('save needs JSON data'); }
      if (json.length > native.limits.save) throw new RangeError('saved state is over ' + native.limits.save + ' characters');
      cmds.push({ k: 'save', data: JSON.parse(json) });
    },
    get saved() { return savedState === undefined ? undefined : JSON.parse(JSON.stringify(savedState)); },
    texture: hostTexture,
    canvas: makeCanvas,
    sound: hostSound,
    // The object's media slots (disks, discs): what is in each, and a way to take one out into the hand.
    media: Object.freeze({
      list: () => mediaSnap.map((m) => Object.assign({}, m)),
      state: (id) => { const m = mediaSnap.find((x) => x.id === id); return m ? m.state : undefined; },
      take(id) { cmds.push({ k: 'take', id: text(id, 64, 'id') }); },
      // Every disk still in the object onto the table beside it (not the hand); done runs once they are all out.
      spill(done) { cmds.push({ k: 'spill', done: fnId(done) }); },
      // Put a slot's disk away (off the table or out of the hand; one in a drive stays).
      putAway(id) { cmds.push({ k: 'putaway', id: text(id, 64, 'id') }); },
      // Take any disk the user holds and aims at the object into its next free slot (those with no disk of their own) while on.
      accept(on) { cmds.push({ k: 'accept', on: !!on }); },
      // While on, a disk held over the object cannot go back into its own slot (a closed case).
      seal(on) { cmds.push({ k: 'seal', on: !!on }); },
      onChange(fn) { if (typeof fn !== 'function') throw new TypeError('onChange needs a function'); mediaHandlers.push(fn); },
      // The slot's item's drawn label as a texture (for a screen or a case's window).
      label(id) { return mkTex({ t: 'label', slot: text(id, 64, 'id') }); },
    }),
  });
  return {
    host,
    setSaved(json) { savedState = json ? JSON.parse(json) : undefined; },
    setNodes(map, seedValue) { for (const role in map) makeNode(role, map[role]); seed = (seedValue | 0) || seed; },
    // Advance by dt ms; returns the changes as JSON.
    frame(dt, t) {
      now = t;
      for (let i = 0; i < tweens.length; ) {
        const tw = tweens[i];
        tw.t = Math.min(tw.ms, tw.t + dt);
        const k = tw.ms === 0 ? 1 : tw.fn(tw.t / tw.ms);
        for (const f in tw.to) { tw.st[f] = tw.from[f].map((a, j) => a + (tw.to[f][j] - a) * k); tw.mark(f); }
        if (tw.t >= tw.ms) { tweens.splice(i, 1); tw.resolve(); } else i++;
      }
      for (let i = 0; i < waits.length; ) { const w = waits[i]; w.left -= dt; if (w.left <= 0) { waits.splice(i, 1); w.resolve(); } else i++; }
      return null;
    },
    setMedia(json) {
      const next = JSON.parse(json), old = new Map(mediaSnap.map((m) => [m.id, m.state]));
      mediaSnap = next;
      for (const m of next) if (old.get(m.id) !== m.state) for (const f of mediaHandlers) f(m.id, m.state);
    },
    reparented(token, json) {
      const r = reparents.get(token); if (!r) return;
      reparents.delete(token);
      const t = JSON.parse(json);
      for (const f of FIELDS) if (Array.isArray(t[f]) && t[f].length === 3 && t[f].every((x) => typeof x === 'number' && isFinite(x))) r.st[f] = t[f].slice();
      r.resolve();
    },
    event(h, a) { const f = handlers[h]; if (typeof f === 'function') return f(a); },
    collect() {
      const out = [];
      for (const role of dirty) {
        const { st } = nodes.get(role), c = { role };
        for (const f in st.dirty) c[f] = f === 'visible' ? st.visible : st[f].slice();
        st.dirty = null;
        out.push(c);
      }
      dirty.clear();
      if (targets) { cmds.push({ k: 'targets', t: targets }); targets = null; }
      // Canvases first: a material may use one made in the same frame.
      for (let id = 0; id < canvases.length; id++) { const c = canvases[id]; if (c._ops.length || !c._sent) { cmds.push({ k: 'canvas', id, w: c._w, h: c._h, ops: c._ops.splice(0) }); c._sent = true; } }
      for (const [role, d] of matDirty) cmds.push(Object.assign({ k: 'mat', role }, d));
      matDirty.clear();
      opCount = 0;
      const c = cmds.splice(0, cmds.length);
      return JSON.stringify({ changes: out, cmds: c });
    },
  };
})`;

export class SandboxError extends Error {}

export interface SandboxOptions {
  /** The script source (an ES module exporting init and optionally update). */
  script: string;
  nodes: Record<string, NodeInit>;
  /** Per-call time limit, ms (clamped to SANDBOX_LIMITS.maxMs). */
  scriptMs: number;
  seed?: number;
  /** The object's media slots, known before init runs. */
  media?: MediaSlotInfo[];
  /** What the script saved last time (host.saved), JSON. */
  saved?: string;
  /** Called with log lines and notices. */
  onLog?: (text: string) => void;
  onNotice?: (text: string) => void;
  /** A clock for tests; default performance.now / Date.now. */
  clock?: () => number;
}

/** One script instance. Create with Sandbox.create; frame() after that; dispose() when the object goes. */
export class Sandbox {
  #rt: any; #ctx: any; #prelude: any; #collect: any; #frame: any; #event: any; #setMedia: any; #reparented: any;
  #deadline = Infinity;
  /** Handles made during one call: all freed when it ends, even when it fails (a leak aborts the wasm at runtime free). */
  #tmp: any[] = [];
  /** Handles kept for the sandbox's life. */
  #keep: any[] = [];
  #own = <T>(h: T): T => { this.#tmp.push(h); return h; };
  #hold = <T>(h: T): T => { this.#keep.push(h); return h; };
  #clock: () => number;
  #ms: number;
  #t = 0;
  /** Set when the script threw or ran out of time: no more calls are made. */
  failed: string | null = null;

  static async create(qjs: QJS, o: SandboxOptions): Promise<Sandbox> {
    const s = new Sandbox(qjs, o);
    s.#run(() => s.#boot(o), 'startup', SANDBOX_LIMITS.startupMs);
    return s;
  }

  private constructor(qjs: QJS, o: SandboxOptions) {
    this.#clock = o.clock ?? (() => performance.now());
    this.#ms = Math.max(1, Math.min(SANDBOX_LIMITS.maxMs, o.scriptMs));
    const rt = (this.#rt = qjs.newRuntime());
    rt.setMemoryLimit(SANDBOX_LIMITS.heapBytes);
    rt.setMaxStackSize(SANDBOX_LIMITS.stackBytes);
    rt.setInterruptHandler(() => this.#clock() > this.#deadline);
    rt.setModuleLoader((name: string) => (name === 'main.js' ? o.script : { error: new Error('Scripts cannot import ' + name) }),
      (_base: string, name: string) => name);
    this.#ctx = rt.newContext();
  }

  #boot(o: SandboxOptions) {
    const ctx = this.#ctx, own = this.#own, hold = this.#hold;
    const native = own(ctx.newObject());
    const fn = (name: string, cb: (text: string) => void) => {
      const f = own(ctx.newFunction(name, (arg: any) => { cb(ctx.getString(arg).slice(0, SANDBOX_LIMITS.maxLogChars)); }));
      ctx.setProp(native, name, f);
    };
    const lim = own(ctx.unwrapResult(ctx.evalCode(`({ ops: ${SANDBOX_LIMITS.maxCanvasOps}, canvases: ${SANDBOX_LIMITS.maxCanvases}, side: ${SANDBOX_LIMITS.maxCanvasSide}, save: ${SANDBOX_LIMITS.saveChars} })`, 'limits.js')));
    ctx.setProp(native, 'limits', lim);
    fn('log', (t) => o.onLog?.(t));
    fn('notice', (t) => o.onNotice?.(t));
    const make = own(ctx.unwrapResult(ctx.evalCode(PRELUDE, 'prelude.js')));
    const res = (this.#prelude = hold(ctx.unwrapResult(ctx.callFunction(make, ctx.undefined, native))));
    const setNodes = own(ctx.getProp(res, 'setNodes'));
    const arg = own(ctx.unwrapResult(ctx.evalCode(`(${JSON.stringify(o.nodes)})`, 'nodes.js')));
    const seed = own(ctx.newNumber(o.seed ?? 0x1234567));
    own(ctx.unwrapResult(ctx.callFunction(setNodes, res, arg, seed)));
    this.#frame = hold(ctx.getProp(res, 'frame')); this.#collect = hold(ctx.getProp(res, 'collect')); this.#event = hold(ctx.getProp(res, 'event')); this.#setMedia = hold(ctx.getProp(res, 'setMedia')); this.#reparented = hold(ctx.getProp(res, 'reparented'));
    if (o.media?.length) this.#callMedia(o.media);
    if (o.saved) { const f = own(ctx.getProp(res, 'setSaved')), j = own(ctx.newString(o.saved)); own(ctx.unwrapResult(ctx.callFunction(f, res, j))); }
    // Load the script as a module and call init(host).
    own(ctx.unwrapResult(ctx.evalCode(`import * as m from 'main.js'; globalThis.__main = m;`, 'loader.js', { type: 'module' })));
    this.#pending();
    const main = own(ctx.getProp(ctx.global, '__main'));
    ctx.setProp(ctx.global, '__main', ctx.undefined);
    const init = own(ctx.getProp(main, 'init'));
    if (ctx.typeof(init) === 'function') {
      const host = own(ctx.getProp(res, 'host'));
      own(ctx.unwrapResult(ctx.callFunction(init, main, host)));
    }
    const update = ctx.getProp(main, 'update');
    if (ctx.typeof(update) === 'function') this.#update = hold(update); else update.dispose();
    this.#pending();
  }
  #update: any = null;

  #callMedia(slots: MediaSlotInfo[]) {
    const ctx = this.#ctx;
    const json = this.#own(ctx.newString(JSON.stringify(slots)));
    this.#own(ctx.unwrapResult(ctx.callFunction(this.#setMedia, this.#prelude, json)));
    this.#pending();
  }

  /** The slots changed (an item went out or came back): tell the script (its onChange handlers run). */
  setMedia(slots: MediaSlotInfo[]) {
    if (this.failed || !this.#ctx) return;
    this.#run(() => this.#callMedia(slots), 'media');
  }

  /** The app moved a node under another one (a 'reparent' command): the node's new local pose. */
  reparented(token: number, pose: { position: Vec3; rotation: Vec3; scale: Vec3 }) {
    if (this.failed || !this.#ctx) return;
    this.#run(() => {
      const ctx = this.#ctx;
      const t = this.#own(ctx.newNumber(token)), j = this.#own(ctx.newString(JSON.stringify(pose)));
      this.#own(ctx.unwrapResult(ctx.callFunction(this.#reparented, this.#prelude, t, j)));
      this.#pending();
    }, 'reparent');
  }

  #freeTmp() {
    for (const h of this.#tmp.reverse()) try { h.dispose(); } catch { /* already gone */ }
    this.#tmp = [];
  }

  #pending() {
    // Run promise jobs (awaits, tween resolutions); a thrown job error stops the script.
    const r = this.#rt.executePendingJobs();
    if (r.error) { const e = this.#ctx.dump(r.error); r.error.dispose(); throw new SandboxError(describe(e)); }
  }

  /** Run `fn` against the time limit; any failure marks the sandbox failed and rethrows. */
  #run<T>(fn: () => T, what: string, budget = this.#ms): T {
    this.#deadline = this.#clock() + budget;
    try { const r = fn(); this.#freeTmp(); return r; }
    catch (e) {
      this.failed = e instanceof SandboxError ? e.message : describe(e);
      this.dispose();
      throw new SandboxError(`${what}: ${this.failed}`);
    } finally { this.#deadline = Infinity; }
  }

  /** Advance by `dt` seconds: tweens, update(dt), pending promises. Returns what changed. Throws SandboxError (once) on a failure. */
  frame(dt: number, events: ScriptEvent[] = []): Frame {
    if (this.failed || !this.#ctx) return { changes: [], cmds: [] };
    return this.#run(() => {
      const ctx = this.#ctx;
      this.#t += dt * 1000;
      const own = this.#own;
      const a = own(ctx.newNumber(dt * 1000)), b = own(ctx.newNumber(this.#t));
      own(ctx.unwrapResult(ctx.callFunction(this.#frame, this.#prelude, a, b)));
      this.#pending();
      for (const e of events) {
        const h = own(ctx.newNumber(e.h)), a = e.a === undefined ? ctx.undefined : own(ctx.newString(e.a));
        own(ctx.unwrapResult(ctx.callFunction(this.#event, this.#prelude, h, a)));
        this.#pending();
      }
      if (this.#update) {
        const d = own(ctx.newNumber(dt));
        own(ctx.unwrapResult(ctx.callFunction(this.#update, ctx.undefined, d)));
        this.#pending();
      }
      const json = own(ctx.unwrapResult(ctx.callFunction(this.#collect, this.#prelude)));
      const text = ctx.getString(json);
      return checkFrame(JSON.parse(text) as Frame);
    }, 'frame');
  }

  /** Changes made during startup (init may have set poses): call once after create. */
  initial(): Frame {
    if (this.failed) return { changes: [], cmds: [] };
    return this.#run(() => {
      const ctx = this.#ctx;
      const json = this.#own(ctx.unwrapResult(ctx.callFunction(this.#collect, this.#prelude)));
      return checkFrame(JSON.parse(ctx.getString(json)) as Frame);
    }, 'startup');
  }

  dispose() {
    if (!this.#ctx) return;
    this.#freeTmp();
    for (const h of this.#keep.reverse()) try { h.dispose(); } catch { /* already gone */ }
    this.#keep = [];
    this.#update = this.#collect = this.#frame = this.#event = this.#setMedia = this.#reparented = this.#prelude = null;
    try { this.#ctx.dispose(); } catch { /* leaked handles: the runtime goes next */ }
    this.#ctx = null;
    try { this.#rt.dispose(); } catch { /* ditto */ }
    this.#rt = null;
  }
}

function checkFrame(f: Frame): Frame {
  if (f.changes.length > SANDBOX_LIMITS.maxChangesPerFrame) throw new SandboxError('too many node changes in one frame');
  if (f.cmds.length > SANDBOX_LIMITS.maxCmdsPerFrame) throw new SandboxError('too many requests in one frame');
  return f;
}

function describe(e: unknown): string {
  if (e && typeof e === 'object') {
    const o = e as { name?: string; message?: string; stack?: string };
    const line = /(?:main\.js|eval\.js):(\d+)/.exec(o.stack ?? '');
    return `${o.name ?? 'Error'}: ${o.message ?? String(e)}${line ? ` (line ${line[1]})` : ''}`;
  }
  return String(e);
}
