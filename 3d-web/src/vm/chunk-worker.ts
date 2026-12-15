// The chunk worker: one per page. Fetches disk chunks ahead of the emulators and keeps their bytes (as served:
// raw, or raw-DEFLATE for the web build) in memory until an emulator takes them. Emulator workers block in
// Atomics.wait while they run, so they never see messages: each running VM reaches this worker through a mailbox
// (media/mailbox.ts), and learns that a chunk has arrived from its disk's byte-per-chunk flags (CHUNK_READY).
//
//   page -> here   { type: 'hot', urls }                 fetch these at the lowest priority (a machine on show)
//                  { type: 'cancel-hot' }                 drop the hot fetches not started (another machine on show)
//                  { type: 'vm', mailbox, disks }          serve a VM: disks[i] = { chunksUrl, hashes, flags }
//                  { type: 'vm-stop', mailbox }            stop serving it
//   VM -> here (mailbox, handle = disk index)
//                  CHUNK_OP.READ  offset = chunk index      -> the chunk's bytes (status = length), or 0 if not here
//                  CHUNK_OP.WANT  data = Uint32 indices, file = 1 if the first is what the guest waits on -> 0
import { MailboxServer, type MailboxRequest } from '../media/mailbox';
import { CHUNK_OP, CHUNK_READY } from './chunk-shared';

enum Priority { Demand, ReadAhead, Hot }
const CONCURRENCY = 6;
/** Bytes kept before the oldest chunks no VM has taken are dropped (a machine shown, never started). */
const MAX_HELD = 512 * 1024 * 1024;

type Job = { url: string; priority: Priority };
const queues: Job[][] = [[], [], []];
const queued = new Map<string, Job>();
const held = new Map<string, Uint8Array>();   // insertion order = age
let heldBytes = 0;
let active = 0;
/** Flags to set when a URL arrives: per VM disk that maps a chunk index to it. */
const waiting = new Map<string, { flags: Uint8Array; index: number }[]>();

type VmDisk = { chunksUrl: string; hashes: string[]; flags: Uint8Array };
const vms = new Map<SharedArrayBuffer, { server: MailboxServer; disks: (VmDisk | null)[] }>();

const urlOf = (d: VmDisk, i: number) => `${d.chunksUrl}/${d.hashes[i]}.chunk`;

function want(url: string, priority: Priority) {
  if (held.has(url)) return;
  const job = queued.get(url);
  if (job) {
    if (priority < job.priority) {
      const q = queues[job.priority], i = q.indexOf(job);
      if (i >= 0) q.splice(i, 1);
      job.priority = priority;
      queues[priority].push(job);
    }
    return;
  }
  const j = { url, priority };
  queued.set(url, j);
  queues[priority].push(j);
  pump();
}

function pump() {
  while (active < CONCURRENCY) {
    const job = queues[0].shift() ?? queues[1].shift() ?? queues[2].shift();
    if (!job) return;
    active++;
    fetch(job.url, { priority: job.priority === Priority.Demand ? 'high' : 'low' } as RequestInit)
      .then((r) => (r.ok ? r.arrayBuffer() : null), () => null)
      .then((buf) => {
        active--;
        queued.delete(job.url);
        if (buf) hold(job.url, new Uint8Array(buf));
        // Flag it either way: on a failed fetch the emulator's own read tries again and reports the error.
        for (const w of waiting.get(job.url) ?? []) Atomics.store(w.flags, w.index, CHUNK_READY);
        waiting.delete(job.url);
        pump();
      });
  }
}

function hold(url: string, bytes: Uint8Array) {
  held.set(url, bytes);
  heldBytes += bytes.length;
  while (heldBytes > MAX_HELD && held.size > 1) {
    const [oldest, b] = held.entries().next().value as [string, Uint8Array];
    held.delete(oldest);
    heldBytes -= b.length;
    unflag(oldest);
  }
}

/** A dropped chunk is no longer READY for any VM disk that maps to it (its emulator would block on it otherwise). */
function unflag(url: string) {
  for (const vm of vms.values()) {
    for (const d of vm.disks) {
      if (!d) continue;
      const prefix = `${d.chunksUrl}/`;
      if (!url.startsWith(prefix)) continue;
      const i = d.hashes.indexOf(url.slice(prefix.length, -'.chunk'.length));
      if (i >= 0 && Atomics.load(d.flags, i) === CHUNK_READY) Atomics.store(d.flags, i, 0);
    }
  }
}

function serve(disks: (VmDisk | null)[], req: MailboxRequest): { status: number } {
  const d = disks[req.handle];
  if (!d) return { status: -1 };
  if (req.op === CHUNK_OP.READ) {
    const url = urlOf(d, req.offset), b = held.get(url);
    if (!b || b.length > req.data.length) return { status: 0 };
    req.data.set(b);
    held.delete(url);   // the emulator keeps it from here on
    heldBytes -= b.length;
    return { status: b.length };
  }
  if (req.op === CHUNK_OP.WANT) {
    const list = new Uint32Array(req.data.buffer, req.data.byteOffset, Math.floor(req.length / 4));
    list.forEach((index, k) => {
      if (!d.hashes[index]) return;
      const url = urlOf(d, index);
      if (held.has(url)) { Atomics.store(d.flags, index, CHUNK_READY); return; }
      (waiting.get(url) ?? waiting.set(url, []).get(url)!).push({ flags: d.flags, index });
      want(url, k === 0 && req.file === 1 ? Priority.Demand : Priority.ReadAhead);
    });
    return { status: 0 };
  }
  return { status: -1 };
}

self.addEventListener('message', (e: MessageEvent) => {
  const m = e.data;
  if (m.type === 'hot') for (const url of m.urls as string[]) want(url, Priority.Hot);
  else if (m.type === 'cancel-hot') for (const job of queues[Priority.Hot].splice(0)) queued.delete(job.url);
  else if (m.type === 'vm') {
    const disks: (VmDisk | null)[] = (m.disks as ({ chunksUrl: string; hashes: string[]; flags: SharedArrayBuffer } | null)[])
      .map((d) => d && { chunksUrl: d.chunksUrl.replace(/\/$/, ''), hashes: d.hashes, flags: new Uint8Array(d.flags) });
    // What is already here (fetched while the machine was on show) is ready from the start.
    for (const d of disks) d?.hashes.forEach((h, i) => { if (h && held.has(urlOf(d, i))) Atomics.store(d.flags, i, CHUNK_READY); });
    vms.set(m.mailbox, { server: new MailboxServer(m.mailbox, (req) => serve(disks, req)), disks });
  } else if (m.type === 'vm-stop') {
    vms.get(m.mailbox)?.server.stop();
    vms.delete(m.mailbox);
  }
});

