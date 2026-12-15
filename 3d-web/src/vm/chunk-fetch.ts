// Page side of the chunk worker (chunk-worker.ts), which fetches disk chunks ahead of the emulators so a guest's
// disk read rarely waits on the network: a disk's hot list (disk/hot.json: the chunk hashes a boot reads, in order)
// while its machine is on show, then what each running VM asks for, with read-ahead.
import { createMailbox } from '../media/mailbox';

let worker: Worker | null = null;
const chunkWorker = () => (worker ??= new Worker(new URL('chunk-worker.js', import.meta.url), { type: 'module' }));

/** The URL of chunk `hash` of a chunked disk. */
export const chunkUrl = (chunksUrl: string, hash: string) => `${chunksUrl.replace(/\/$/, '')}/${hash}.chunk`;

/** Drops the hot-list fetches not started yet (another machine is on show now). */
export function cancelHot() {
  worker?.postMessage({ type: 'cancel-hot' });
}

/** Starts fetching a disk's hot list (hot.json next to its manifest), if it has one. Never throws. */
export async function prefetchHot(manifestUrl: URL, chunksUrl: string): Promise<void> {
  try {
    const r = await fetch(new URL('hot.json', manifestUrl), { cache: 'no-cache' });
    if (!r.ok) return;
    const hashes = await r.json() as string[];
    chunkWorker().postMessage({ type: 'hot', urls: hashes.map((h) => chunkUrl(chunksUrl, h)) });
  } catch { /* no hot list */ }
}

export type ChunkDisk = { chunksUrl: string; hashes: string[]; flags: SharedArrayBuffer };

/**
 * Has the chunk worker serve a VM's chunked disks (index = the disk's handle in the mailbox; null: not served). Returns the mailbox
 * for the VM worker (WorkerConfig.chunkMailbox) and a function that stops serving it.
 */
export function serveVm(disks: (ChunkDisk | null)[]): { mailbox: SharedArrayBuffer; stop: () => void } {
  const mailbox = createMailbox(512 * 1024);   // a chunk: 256 KB raw at most
  chunkWorker().postMessage({ type: 'vm', mailbox, disks });
  return { mailbox, stop: () => worker?.postMessage({ type: 'vm-stop', mailbox }) };
}
