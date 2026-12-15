// Remote images (MediaSource 'remote', from a package's media[].url): before an item opens, the desktop app downloads
// and unpacks them into its data folder, and the item is opened from there through the server's /native/ route.
// On the website there is no bridge, so such an item cannot open. No three.
import { fetchNativeMedia, nativeMediaReady, nativeStore } from '../vm/native';
import type { MediaItem } from './types';

const state = new Map<string, 'loading' | 'ready'>();
/** 'ready' once the item's remote files are on disk, 'loading' while they download; undefined = not asked yet (or failed). */
export const remoteState = (itemId: string) => state.get(itemId);
export const isRemote = (item: MediaItem) => item.files.some((f) => f.source.type === 'remote');
/** Whose downloaded files an item uses: an object's copy of a package disk shares its template's (media/<template id>/). */
export const bytesId = (item: MediaItem) => item.base ?? item.id;

/**
 * Fetch the remote files of `items` ahead of use (one after the other: disks of one archive share its download).
 * `notice` gets a progress line about every 2 s, and a last line when something had to be downloaded. Says nothing when
 * everything is already on disk, or when there are no remote items.
 */
export async function prefetchItems(items: MediaItem[], notice: (text: string) => void): Promise<void> {
  const todo = [...new Map(items.filter((i) => isRemote(i) && !state.has(bytesId(i))).map((i) => [bytesId(i), i])).values()];
  if (!todo.length) return;
  let last = 0, spoke = false;
  const say = (t: string) => { const now = Date.now(); if (now - last > 2000) { last = now; spoke = true; notice(t); } };
  for (const item of todo) state.set(bytesId(item), 'loading');
  for (const item of todo) {
    const r = await prepareItem(item, say);
    if (typeof r === 'string') { state.delete(bytesId(item)); notice(r); return; }
    state.set(bytesId(item), 'ready');
  }
  if (spoke) notice(`${todo.length > 1 ? `${todo.length} disks` : todo[0].name} downloaded and ready.`);
}

/** Mark an item's remote files as on disk (after a download). */
export const clearRemoteReady = (itemId: string) => { state.delete(itemId); };
export const markRemoteReady = (itemId: string) => { state.set(itemId, 'ready'); };
/** Are all of the item's remote files on disk already? (False on the website.) */
export async function remoteOnDisk(item: MediaItem): Promise<boolean> {
  for (const f of item.files) {
    const s = f.source;
    if (s.type === 'remote' && !(await nativeMediaReady(bytesId(item), { name: s.name, size: s.size, member: s.member, unpackedSize: f.size }))) return false;
  }
  return true;
}

const inflight = new Map<string, Promise<string | null>>();
const mb = (n: number) => (n / 1048576).toFixed(n < 1e7 ? 1 : 0);

/** The item ready for the I/O worker, or a plain error message. `note` gets progress text. */
export async function prepareItem(item: MediaItem, note: (text: string) => void, onProgress?: (p: { url: string; phase: 'download' | 'unpack'; done: number; total: number }) => void): Promise<MediaItem | string> {
  if (!item.files.some((f) => f.source.type === 'remote')) return item;
  const store = nativeStore();
  if (!store) return 'This disk is downloaded by the Virtual Computer Museum desktop app. It is not available in the browser.';
  const files = [];
  for (const f of item.files) {
    const s = f.source;
    if (s.type !== 'remote') { files.push(f); continue; }
    const key = `${bytesId(item)}/${s.name}`;
    let job = inflight.get(key);
    if (!job) {
      job = fetchNativeMedia(bytesId(item), { url: s.url, size: s.size, hash: s.hash, member: s.member, name: s.name, unpackedSize: f.size }, (p) => {
        onProgress?.({ url: s.url, ...p });
        note(p.phase === 'download' ? `Downloading ${s.name}: ${mb(p.done)} of ${mb(p.total)} MB` : `Unpacking ${s.name}…`);
      }).finally(() => inflight.delete(key));
      inflight.set(key, job);
    }
    try {
      const rel = await job;
      if (!rel) return 'Download is only available in the desktop app.';
      files.push({ ...f, source: { type: 'fetch' as const, url: `/native/media/${rel.split('/').map(encodeURIComponent).join('/')}`, token: store.token } });
    } catch (e) { return `${s.name}: ${e instanceof Error ? e.message.replace(/^Error invoking remote method '[^']*': (Error: )?/, '') : String(e)}`; }
  }
  return { ...item, files };
}
