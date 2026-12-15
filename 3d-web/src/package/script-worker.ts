// Worker that runs package scripts (one Sandbox each). Talks to script-client.ts; see docs/package-plan.md section 3.
import quickjsWasm from '../../vendor/quickjs/quickjs.wasm';
import { initQuickJS, Sandbox, type Frame, type MediaSlotInfo, type NodeInit, type ScriptEvent } from './sandbox';

export type ToWorker =
  | { t: 'init'; id: number; script: string; nodes: Record<string, NodeInit>; scriptMs: number; seed?: number; media?: MediaSlotInfo[]; saved?: string }
  | { t: 'frame'; dt: number; events?: { id: number; ev: ScriptEvent }[] }
  | { t: 'media'; id: number; slots: MediaSlotInfo[] }
  | { t: 'reparented'; id: number; token: number; position: [number, number, number]; rotation: [number, number, number]; scale: [number, number, number] }
  | { t: 'dispose'; id: number };

export type FromWorker =
  | { t: 'ready'; id: number; frame: Frame }
  | { t: 'changes'; list: { id: number; frame: Frame }[] }
  | { t: 'log' | 'notice'; id: number; text: string }
  | { t: 'failed'; id: number; error: string };

const post = (m: FromWorker) => (self as unknown as Worker).postMessage(m);
const live = new Map<number, Sandbox>();
const pendingInit = new Set<number>();
let qjs: Promise<Awaited<ReturnType<typeof initQuickJS>>> | null = null;
const loadQjs = () => (qjs ??= fetch(quickjsWasm as unknown as string).then((r) => r.arrayBuffer()).then(initQuickJS));

self.onmessage = async (ev: MessageEvent<ToWorker>) => {
  const m = ev.data;
  if (m.t === 'init') {
    pendingInit.add(m.id);
    try {
      const q = await loadQjs();
      if (!pendingInit.delete(m.id)) return; // disposed while loading
      const sb = await Sandbox.create(q, {
        script: m.script, nodes: m.nodes, scriptMs: m.scriptMs, seed: m.seed, media: m.media, saved: m.saved,
        onLog: (text) => post({ t: 'log', id: m.id, text }), onNotice: (text) => post({ t: 'notice', id: m.id, text }),
      });
      live.set(m.id, sb);
      post({ t: 'ready', id: m.id, frame: sb.initial() });
    } catch (e) { pendingInit.delete(m.id); post({ t: 'failed', id: m.id, error: e instanceof Error ? e.message : String(e) }); }
  } else if (m.t === 'frame') {
    const list: { id: number; frame: Frame }[] = [];
    for (const [id, sb] of live) {
      try {
        const frame = sb.frame(m.dt, (m.events ?? []).filter((e) => e.id === id).map((e) => e.ev));
        if (frame.changes.length || frame.cmds.length) list.push({ id, frame });
      } catch (e) { live.delete(id); post({ t: 'failed', id, error: e instanceof Error ? e.message : String(e) }); }
    }
    if (list.length) post({ t: 'changes', list });
  } else if (m.t === 'media') {
    try { live.get(m.id)?.setMedia(m.slots); }
    catch (e) { live.delete(m.id); post({ t: 'failed', id: m.id, error: e instanceof Error ? e.message : String(e) }); }
  } else if (m.t === 'reparented') {
    try { live.get(m.id)?.reparented(m.token, { position: m.position, rotation: m.rotation, scale: m.scale }); }
    catch (e) { live.delete(m.id); post({ t: 'failed', id: m.id, error: e instanceof Error ? e.message : String(e) }); }
  } else if (m.t === 'dispose') {
    pendingInit.delete(m.id);
    live.get(m.id)?.dispose();
    live.delete(m.id);
  }
};
