// Main-thread side of package scripts: one shared worker, one handle per placed object. Applies the worker's node changes
// to the objects the manifest named (every change is checked: finite numbers, kept near the node's own rest pose).
import { Box3 } from 'three';
import type * as THREE from 'three';
import type { Cmd, Frame, MediaSlotInfo, ScriptEvent } from './sandbox';
import type { FromWorker, ToWorker } from './script-worker';

/** How far from its starting position a script may move a node, metres per axis. */
export const MAX_MOVE = 2;

export interface ScriptOptions {
  script: string;
  /** Manifest role -> the node it names. */
  nodes: Record<string, THREE.Object3D>;
  scriptMs: number;
  /** The object's media slots as they are at start. */
  media?: MediaSlotInfo[];
  /** What the script saved before (host.saved). */
  saved?: unknown;
  onLog?: (text: string) => void;
  onNotice?: (text: string) => void;
  /** The script stopped (error or time limit); the model stays as it is. */
  onFail?: (error: string) => void;
  /** The scene changed because of the script (so shadows redraw). */
  onChange?: () => void;
  /** Hold, chooser, targets, actions, remove: what the script asked of the app (roles in them are manifest roles). */
  onCommand?: (cmd: Cmd) => void;
}

export interface ScriptHandle {
  /** Resolves when init() has run and its changes are applied. Rejects with the failure. */
  readonly ready: Promise<void>;
  /** Run a script callback (a click, a pick...) at the next frame. */
  send(ev: ScriptEvent): void;
  /** The media slots changed. */
  setMedia(slots: MediaSlotInfo[]): void;
  /** Answer a 'reparent' command with the node's new local transform. */
  reparented(token: number, role: string): void;
  dispose(): void;
}

let worker: Worker | null = null;
let nextId = 1;
const handles = new Map<number, { o: ScriptOptions; queue: ScriptEvent[]; rest: Map<string, THREE.Vector3>; resolve(): void; reject(e: Error): void }>();

function ensureWorker(): Worker {
  if (worker) return worker;
  const w = (worker = new Worker(new URL('script-worker.js', import.meta.url), { type: 'module' }));
  w.onmessage = (ev: MessageEvent<FromWorker>) => {
    const m = ev.data;
    if (m.t === 'changes') { for (const { id, frame } of m.list) apply(id, frame); return; }
    const h = handles.get(m.id);
    if (!h) return;
    if (m.t === 'ready') { apply(m.id, m.frame); h.resolve(); }
    else if (m.t === 'log') h.o.onLog?.(m.text);
    else if (m.t === 'notice') h.o.onNotice?.(m.text);
    else if (m.t === 'failed') { handles.delete(m.id); h.o.onFail?.(m.error); h.reject(new Error(m.error)); }
  };
  return w;
}

const sizeOf = (obj: THREE.Object3D): [number, number, number] => {
  obj.updateWorldMatrix(true, true);
  const b = new Box3().setFromObject(obj);
  return b.isEmpty() ? [0, 0, 0] : [b.max.x - b.min.x, b.max.y - b.min.y, b.max.z - b.min.z];
};
const finite3 = (v: unknown): v is [number, number, number] => Array.isArray(v) && v.length === 3 && v.every((x) => Number.isFinite(x));

function apply(id: number, frame: Frame) {
  const h = handles.get(id);
  if (!h) return;
  let any = false;
  for (const c of frame.changes) {
    const obj = h.o.nodes[c.role];
    if (!obj) continue;
    if (finite3(c.position)) {
      const rest = h.rest.get(c.role)!;
      obj.position.set(
        Math.max(rest.x - MAX_MOVE, Math.min(rest.x + MAX_MOVE, c.position[0])),
        Math.max(rest.y - MAX_MOVE, Math.min(rest.y + MAX_MOVE, c.position[1])),
        Math.max(rest.z - MAX_MOVE, Math.min(rest.z + MAX_MOVE, c.position[2])));
      any = true;
    }
    if (finite3(c.rotation)) { obj.rotation.set(c.rotation[0], c.rotation[1], c.rotation[2]); any = true; }
    if (finite3(c.scale)) { obj.scale.set(...(c.scale.map((s) => Math.max(1e-3, Math.min(100, s))) as [number, number, number])); any = true; }
    if (typeof c.visible === 'boolean') { obj.visible = c.visible; any = true; }
  }
  // Commands after the moves: a hold or a reparent sees where the script put the node.
  for (const cmd of frame.cmds) h.o.onCommand?.(cmd);
  if (any) h.o.onChange?.();
}

/** Start a script for one placed object. The node objects' current transforms are what the script sees first. */
export function startScript(o: ScriptOptions): ScriptHandle {
  const id = nextId++;
  const nodes: Record<string, { position: [number, number, number]; rotation: [number, number, number]; scale: [number, number, number]; visible: boolean }> = {};
  const rest = new Map<string, THREE.Vector3>();
  for (const [role, obj] of Object.entries(o.nodes)) {
    nodes[role] = {
      position: [obj.position.x, obj.position.y, obj.position.z], rotation: [obj.rotation.x, obj.rotation.y, obj.rotation.z],
      scale: [obj.scale.x, obj.scale.y, obj.scale.z], visible: obj.visible,
      size: sizeOf(obj),
    };
    rest.set(role, obj.position.clone());
  }
  let resolve!: () => void, reject!: (e: Error) => void;
  const ready = new Promise<void>((res, rej) => { resolve = res; reject = rej; });
  ready.catch(() => { /* reported through onFail */ });
  handles.set(id, { o, queue: [], rest, resolve, reject });
  startLoop();
  const msg: ToWorker = { t: 'init', id, script: o.script, nodes, scriptMs: o.scriptMs, media: o.media, saved: o.saved === undefined ? undefined : JSON.stringify(o.saved) };
  ensureWorker().postMessage(msg);
  return {
    ready,
    send(ev) { handles.get(id)?.queue.push(ev); },
    reparented(token, role) {
      const obj = o.nodes[role];
      if (!obj || !handles.has(id)) return;
      worker?.postMessage({ t: 'reparented', id, token, position: obj.position.toArray(), rotation: [obj.rotation.x, obj.rotation.y, obj.rotation.z], scale: obj.scale.toArray() } satisfies ToWorker);
    },
    setMedia(slots) { if (handles.has(id)) worker?.postMessage({ t: 'media', id, slots } satisfies ToWorker); },
    dispose() {
      if (!handles.delete(id)) return;
      worker?.postMessage({ t: 'dispose', id } satisfies ToWorker);
    },
  };
}

let looping = false, last = 0;
/** One message per animation frame while any script lives: the time step and the queued events of every script. */
function startLoop() {
  if (looping) return;
  looping = true; last = performance.now();
  const step = (now: number) => {
    if (!handles.size) { looping = false; return; }
    const dt = Math.min((now - last) / 1000, 0.1);
    last = now;
    const events: { id: number; ev: ScriptEvent }[] = [];
    for (const [id, h] of handles) for (const ev of h.queue.splice(0)) events.push({ id, ev });
    worker?.postMessage({ t: 'frame', dt, events } satisfies ToWorker);
    requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}
