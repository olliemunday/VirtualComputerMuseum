// Page side of the media I/O worker (io-worker.ts): spawns it on first use and turns its replies into promises.
// Requests: open {item} -> {handle, sizes, note} | {code: 'permission'|'missing'|'busy'|'io', error};
// close {handle}; attach {mailbox, mode?} -> {mode}; detach {mailbox}; read {handle, file, offset, length} -> {data};
// delete {itemId} (removes the item's saved changes); usage -> {bytes}.
import type { MediaItem } from './types';
import { prepareItem } from './prepare';

export type IoReply = { ok: boolean; error?: string; code?: string; [k: string]: unknown };

let worker: Worker | null = null;
let nextId = 1;
const waiting = new Map<number, (r: IoReply) => void>();
const noteListeners = new Set<(text: string) => void>();

function io(): Worker {
  if (worker) return worker;
  // Built next to main.js by build.sh (dist/assets/io-worker.js).
  worker = new Worker(new URL('io-worker.js', import.meta.url), { type: 'module' });
  worker.onmessage = (e: MessageEvent) => {
    const m = e.data as IoReply & { id?: number; type: string; text?: string };
    if (m.type === 'note') { for (const cb of noteListeners) cb(m.text ?? ''); if (!noteListeners.size) console.info(`media: ${m.text}`); return; }
    const done = m.id !== undefined ? waiting.get(m.id) : undefined;
    if (done) { waiting.delete(m.id!); done(m); }
  };
  worker.onerror = (e) => console.error('media I/O worker failed:', e.message);
  return worker;
}

export function ioRequest(type: string, body: Record<string, unknown> = {}, transfer: Transferable[] = []): Promise<IoReply> {
  const id = nextId++;
  return new Promise((resolve) => {
    waiting.set(id, resolve);
    io().postMessage({ ...body, type, id }, transfer);
  });
}

export const mediaIo = {
  open: async (item: MediaItem) => {
    const p = await prepareItem(item, (text) => { for (const cb of noteListeners) cb(text); });
    return typeof p === 'string' ? ({ ok: false, code: 'io', error: p } as IoReply) : ioRequest('open', { item: p });
  },
  close: (handle: number) => ioRequest('close', { handle }),
  attach: (mailbox: SharedArrayBuffer, mode?: 'auto' | 'async' | 'poll') => ioRequest('attach', { mailbox, mode }),
  detach: (mailbox: SharedArrayBuffer) => ioRequest('detach', { mailbox }),
  read: (handle: number, offset: number, length: number, file = 0) => ioRequest('read', { handle, file, offset, length }),
  deleteOverlay: (itemId: string) => ioRequest('delete', { itemId }),
  usage: () => ioRequest('usage'),
  onNote(cb: (text: string) => void): () => void { noteListeners.add(cb); return () => noteListeners.delete(cb); },
};
