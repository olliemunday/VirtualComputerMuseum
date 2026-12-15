// The media I/O worker: one per page, the only owner of media file access. It opens items (linked files through
// their File System Access handles, or bytes kept in IndexedDB), serves each running VM's mailbox (mailbox.ts), and
// keeps floppy writes in an OPFS overlay (vm/disk-overlay.ts). Linked files are never written.
//   media-overlays/<itemId>/overlay.{dat,idx}       an item's changes (shared by every machine)
//   vm-disks/floppy-<id>/fd-<id>.img/...             a floppy migrated from computeum-floppies keeps its old overlay
// Page messages and replies: see IoRequest in io-client.ts.
import { DiskOverlay, overlayDirName } from '../vm/disk-overlay';
import { DEFAULT_CHUNK_SIZE, type DiskManifest } from '../vm/shared';
import { MailboxServer, type MailboxRequest } from './mailbox';
import { MEDIA_CHUNK, MediaError, MediaOp, type MediaItem } from './types';

declare const FileReaderSync: { new(): { readAsArrayBuffer(b: Blob): ArrayBuffer } };

export const MEDIA_OVERLAY_ROOT = 'media-overlays';

interface OpenItem {
  itemId: string;
  files: { blob: Blob; size: number }[];
  writable: boolean;
  overlay: DiskOverlay | null;
  /** Chunks of files[0] written this session (also the copy used when the overlay could not be opened). */
  mem: Map<number, Uint8Array>;
}

const opens = new Map<number, OpenItem>();
const servers = new Map<SharedArrayBuffer, MailboxServer>();
let nextHandle = 1;
let reader: { readAsArrayBuffer(b: Blob): ArrayBuffer } | null = null;

const post = (m: unknown, transfer: Transferable[] = []) => (self as unknown as Worker).postMessage(m, transfer);
const note = (text: string) => post({ type: 'note', text });

function readBlob(blob: Blob, start: number, end: number): Uint8Array {
  reader ??= new FileReaderSync();
  return new Uint8Array(reader.readAsArrayBuffer(blob.slice(start, end)));
}

function baseChunk(o: OpenItem, index: number): Uint8Array {
  const chunk = new Uint8Array(MEDIA_CHUNK);
  const f = o.files[0];
  const start = index * MEDIA_CHUNK;
  if (start < f.size) chunk.set(readBlob(f.blob, start, Math.min(f.size, start + MEDIA_CHUNK)));
  return chunk;
}

function chunkOf(o: OpenItem, index: number): Uint8Array {
  const m = o.mem.get(index);
  if (m) return m;
  if (o.overlay?.has(index)) {
    const c = new Uint8Array(MEDIA_CHUNK);
    o.overlay.read(index, c);
    return c;
  }
  return baseChunk(o, index);
}

/** Reads into `out` (at least `length` bytes); returns bytes read. */
export function readRange(o: OpenItem, file: number, offset: number, length: number, out: Uint8Array): number {
  const f = o.files[file];
  if (!f) return MediaError.BAD_HANDLE;
  length = Math.max(0, Math.min(length, f.size - offset));
  if (length === 0) return 0;
  const layered = file === 0 && (o.mem.size > 0 || (o.overlay?.usedChunks ?? 0) > 0);
  if (!layered) {
    out.set(readBlob(f.blob, offset, offset + length));
    return length;
  }
  let done = 0;
  while (done < length) {
    const pos = offset + done;
    const index = Math.floor(pos / MEDIA_CHUNK), at = pos - index * MEDIA_CHUNK;
    const n = Math.min(MEDIA_CHUNK - at, length - done);
    out.set(chunkOf(o, index).subarray(at, at + n), done);
    done += n;
  }
  return length;
}

export function writeRange(o: OpenItem, file: number, offset: number, length: number, data: Uint8Array): number {
  if (!o.writable || file !== 0) return MediaError.READ_ONLY;
  const f = o.files[0];
  length = Math.max(0, Math.min(length, f.size - offset));
  let done = 0;
  while (done < length) {
    const pos = offset + done;
    const index = Math.floor(pos / MEDIA_CHUNK), at = pos - index * MEDIA_CHUNK;
    const n = Math.min(MEDIA_CHUNK - at, length - done);
    const chunk = chunkOf(o, index);
    chunk.set(data.subarray(done, done + n), at);
    o.mem.set(index, chunk);
    o.overlay?.write(index, chunk, at, n);
    done += n;
  }
  return length;
}

function errorCode(e: unknown): number {
  const name = e instanceof DOMException ? e.name : '';
  return name === 'NotAllowedError' || name === 'SecurityError' ? MediaError.PERMISSION : MediaError.IO;
}

function serve(req: MailboxRequest): { status: number; result?: number } {
  const o = opens.get(req.handle);
  if (!o) return { status: MediaError.BAD_HANDLE };
  try {
    switch (req.op) {
      case MediaOp.READ: return { status: readRange(o, req.file, req.offset, req.length, req.data) };
      case MediaOp.WRITE: return { status: writeRange(o, req.file, req.offset, req.length, req.data) };
      case MediaOp.FLUSH: o.overlay?.flush(); return { status: 0 };
      case MediaOp.SIZE: return o.files[req.file] ? { status: 0, result: o.files[req.file].size } : { status: MediaError.BAD_HANDLE };
      default: return { status: MediaError.BAD_OP };
    }
  } catch (e) {
    note(`Media read failed: ${e instanceof Error ? e.message : String(e)}`);
    return { status: errorCode(e) };
  }
}

async function overlayFor(item: MediaItem, first: { blob: Blob; size: number }): Promise<{ overlay: DiskOverlay | null; note: string }> {
  const onError = (m: string) => note(`${item.name}: ${m}`);
  if (item.legacyOverlay) {
    // Exactly what host.ts diskManifest makes for an in-memory floppy, or the old overlay would be discarded.
    const name = `fd-${item.id}.img`;
    const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', await first.blob.arrayBuffer()));
    const hex = [...digest].map((b) => b.toString(16).padStart(2, '0')).join('');
    const manifest: DiskManifest = { name, totalSize: first.size, chunkSize: DEFAULT_CHUNK_SIZE, chunks: Array<string>(Math.ceil(first.size / DEFAULT_CHUNK_SIZE)).fill(`mem:${hex}`) };
    return DiskOverlay.open(`floppy-${item.id}`, manifest, onError);
  }
  const stamp = first.blob instanceof File ? first.blob.lastModified : 0;
  const manifest: DiskManifest = {
    name: item.files[0].name, totalSize: first.size, chunkSize: MEDIA_CHUNK,
    chunks: Array<string>(Math.ceil(first.size / MEDIA_CHUNK)).fill(`media:${first.size}:${stamp}`),
  };
  return DiskOverlay.openAt([MEDIA_OVERLAY_ROOT, overlayDirName(item.id)], manifest, onError);
}

/** A file the app's server serves from its data folder (a downloaded image). The browser keeps big blobs on disk. */
async function fetchBlob(name: string, s: { url: string; token: string }): Promise<Blob> {
  const r = await fetch(s.url, { headers: { 'X-Computeum-Token': s.token } });
  if (!r.ok) throw new Error(`${name} could not be read (${r.status}).`);
  return r.blob();
}

async function open(item: MediaItem) {
  if (item.writable && [...opens.values()].some((o) => o.itemId === item.id && o.writable))
    return { ok: false, code: 'busy', error: 'This disk is already in a drive.' };
  const files: { blob: Blob; size: number }[] = [];
  for (const f of item.files) {
    try {
      const s = f.source;
      if (s.type === 'native') return { ok: false, code: 'io', error: `${f.name} is a hard disk kept in the app folder: a PC uses it, it does not go in a drive.` };
      const blob = s.type === 'handle' ? await s.handle.getFile()
        : s.type === 'package' ? (await s.handle.getFile()).slice(s.offset, s.offset + s.size)
        : s.type === 'fetch' ? await fetchBlob(f.name, s)
        : s.type === 'remote' ? (() => { throw new Error('This image is downloaded by the desktop app; it is not available in the browser.'); })()
        : s.blob;
      files.push({ blob, size: blob.size });
    } catch (e) {
      const name = e instanceof DOMException ? e.name : '';
      if (name === 'NotAllowedError' || name === 'SecurityError') return { ok: false, code: 'permission', error: `Access to ${f.name} needs permission again.` };
      if (name === 'NotFoundError') return { ok: false, code: 'missing', error: `${f.name} was moved or deleted.` };
      return { ok: false, code: 'io', error: `${f.name}: ${e instanceof Error ? e.message : String(e)}` };
    }
  }
  let overlay: DiskOverlay | null = null, overlayNote = '';
  if (item.writable && files.length) ({ overlay, note: overlayNote } = await overlayFor(item, files[0]));
  const handle = nextHandle++;
  opens.set(handle, { itemId: item.id, files, writable: item.writable, overlay, mem: new Map() });
  return { ok: true, handle, sizes: files.map((f) => f.size), note: overlayNote };
}

async function removeOverlay(itemId: string) {
  if ([...opens.values()].some((o) => o.itemId === itemId)) return { ok: false, error: 'This item is in use.' };
  try {
    const root = await navigator.storage.getDirectory();
    const dir = await root.getDirectoryHandle(MEDIA_OVERLAY_ROOT);
    await dir.removeEntry(overlayDirName(itemId), { recursive: true });
  } catch { /* nothing saved */ }
  return { ok: true };
}

/** Bytes of all items' saved changes. */
async function usage() {
  let bytes = 0;
  try {
    const root = await navigator.storage.getDirectory();
    const dir = await root.getDirectoryHandle(MEDIA_OVERLAY_ROOT);
    type Dir = { values(): AsyncIterable<FileSystemHandle> };
    for await (const sub of (dir as unknown as Dir).values()) {
      if (sub.kind !== 'directory') continue;
      for await (const f of (sub as unknown as Dir).values())
        if (f.kind === 'file') bytes += (await (f as FileSystemFileHandle).getFile()).size;
    }
  } catch { /* none yet */ }
  return { ok: true, bytes };
}

async function handle(m: { type: string; [k: string]: unknown }): Promise<Record<string, unknown> & { transfer?: Transferable[] }> {
  switch (m.type) {
    case 'open': return open(m.item as MediaItem);
    case 'close': {
      const o = opens.get(m.handle as number);
      o?.overlay?.close();
      opens.delete(m.handle as number);
      return { ok: true };
    }
    case 'attach': {
      const sab = m.mailbox as SharedArrayBuffer;
      let s = servers.get(sab);
      if (!s) { s = new MailboxServer(sab, serve, (m.mode as 'auto' | 'async' | 'poll') ?? 'auto'); servers.set(sab, s); }
      return { ok: true, mode: s.mode };
    }
    case 'detach': {
      servers.get(m.mailbox as SharedArrayBuffer)?.stop();
      servers.delete(m.mailbox as SharedArrayBuffer);
      return { ok: true };
    }
    case 'read': {
      const o = opens.get(m.handle as number);
      if (!o) return { ok: false, error: 'not open' };
      const out = new Uint8Array(m.length as number);
      try {
        const n = readRange(o, (m.file as number) ?? 0, m.offset as number, m.length as number, out);
        if (n < 0) return { ok: false, error: `status ${n}` };
        const data = out.slice(0, n).buffer;
        return { ok: true, data, transfer: [data] };
      } catch (e) {
        return { ok: false, code: errorCode(e) === MediaError.PERMISSION ? 'permission' : 'io', error: e instanceof Error ? e.message : String(e) };
      }
    }
    case 'delete': return removeOverlay(m.itemId as string);
    case 'usage': return usage();
    default: return { ok: false, error: `unknown request ${m.type}` };
  }
}

self.onmessage = (e: MessageEvent) => {
  const m = e.data as { id: number; type: string };
  handle(m).then(
    ({ transfer, ...r }) => post({ ...r, id: m.id, type: 'reply' }, transfer ?? []),
    (err) => post({ id: m.id, type: 'reply', ok: false, error: err instanceof Error ? err.message : String(err) }),
  );
};
