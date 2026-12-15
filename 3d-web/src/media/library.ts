// The media library: item metadata and the users' file handles in IndexedDB ('computeum-media'). Bytes are not
// copied: an item links the user's own file (File System Access handle, Chromium only), and access may need to be
// granted again in a new session (permission(), requestAccess() from a click). Floppies from the old
// computeum-floppies library (pc-build/floppy-images.ts) are copied in with their ids, so their saved changes
// (vm-disks/floppy-<id>/) keep working; the old library stays as it is until the custom PC moves over.
import { listFloppyImages } from '../pc-build/floppy-images';
import { mediaIo } from './io-client';
import { createNativeHdd, deleteNativeMedia } from '../vm/native';
import { detect } from './detect';
import { kindDef } from './kinds';
import type { MediaFile, MediaItem, MediaKind, MediaLook, MediaPermission } from './types';

const DB = 'computeum-media', ITEMS = 'items', META = 'meta';

type PermissionHandle = FileSystemFileHandle & {
  queryPermission?(d: { mode: 'read' | 'readwrite' }): Promise<PermissionState>;
  requestPermission?(d: { mode: 'read' | 'readwrite' }): Promise<PermissionState>;
};

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB, 1);
    req.onupgradeneeded = () => {
      req.result.createObjectStore(ITEMS, { keyPath: 'id' });
      req.result.createObjectStore(META);
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}
/** One connection, kept open (opening one per request made every read slow); opened again if the browser closes it. */
let conn: Promise<IDBDatabase> | null = null;
function db(): Promise<IDBDatabase> {
  conn ??= openDb().then((d) => {
    d.onclose = () => { conn = null; };
    d.onversionchange = () => { d.close(); conn = null; };
    return d;
  }, (e) => { conn = null; throw e; });
  return conn;
}
async function tx<T>(store: string, mode: IDBTransactionMode, run: (s: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  let d = await db(), t: IDBTransaction;
  try { t = d.transaction(store, mode); }
  catch { conn = null; d = await db(); t = d.transaction(store, mode); }   // (closed under us)
  return new Promise<T>((resolve, reject) => {
    const req = run(t.objectStore(store));
    t.oncomplete = () => resolve(req.result);
    t.onerror = () => reject(t.error ?? req.error);
    t.onabort = () => reject(t.error ?? new Error('aborted'));
  });
}

const listeners = new Set<() => void>();
const changed = () => { for (const cb of listeners) cb(); };

const rawGet = (id: string) => tx(ITEMS, 'readonly', (s) => s.get(id) as IDBRequest<MediaItem | undefined>).catch(() => undefined);
/** An object's copy of a package disk is stored without files (its template's are filled in when read). */
const stored = (item: MediaItem): MediaItem => (item.base ? { ...item, files: [] } : item);
const withFiles = (item: MediaItem, template: MediaItem | undefined): MediaItem | undefined =>
  !item.base ? item : template ? { ...item, files: template.files } : undefined;

export const newMediaId = () => `${Date.now().toString(36)}${crypto.getRandomValues(new Uint32Array(2)).reduce((s, n) => s + n.toString(36), '')}`.slice(0, 20);

/** Media import links files: needs the File System Access API (Chromium). */
export const mediaSupported = () => typeof (window as unknown as { showOpenFilePicker?: unknown }).showOpenFilePicker === 'function';

export const library = {
  onChange(cb: () => void): () => void { listeners.add(cb); return () => listeners.delete(cb); },

  async list(): Promise<MediaItem[]> {
    await migrate();
    const raw = await library.records();
    const byId = new Map(raw.map((i) => [i.id, i]));
    const items = raw.map((i) => withFiles(i, byId.get(i.base ?? ''))).filter((i): i is MediaItem => !!i);
    return items.sort((a, b) => b.added - a.added);
  },

  /** The item, its files filled in (an object's copy of a package disk reads its template's; undefined once that is gone). */
  async get(id: string): Promise<MediaItem | undefined> {
    const item = await rawGet(id);
    return item?.base ? withFiles(item, await rawGet(item.base)) : item;
  },

  /** Every stored record as it is (an object's disk copies without their files): for housekeeping. */
  records: () => tx(ITEMS, 'readonly', (s) => s.getAll() as IDBRequest<MediaItem[]>).catch(() => [] as MediaItem[]),

  async add(item: MediaItem) {
    await tx(ITEMS, 'readwrite', (s) => s.put(stored(item)));
    changed();
    return item;
  },

  async update(id: string, change: (item: MediaItem) => MediaItem) {
    const item = await library.get(id);
    if (!item) return;
    await tx(ITEMS, 'readwrite', (s) => s.put(stored(change(item))));
    changed();
  },

  rename: (id: string, name: string) => library.update(id, (i) => ({ ...i, name: name.trim() || i.name })),
  setLook: (id: string, look: MediaLook) => library.update(id, (i) => ({ ...i, look: { ...i.look, ...look } })),
  setKind: (id: string, kind: MediaKind, format?: string) => library.update(id, (i) => ({ ...i, kind, format: format ?? i.format })),

  /** Forgets the item and its saved changes. The user's own files are never touched. */
  async remove(id: string) {
    const item = await rawGet(id);
    if (!item) return;
    const r = await mediaIo.deleteOverlay(id);
    if (!r.ok) throw new Error(r.error ?? 'could not delete');
    // A disk the app made lives in its folder: removing it erases that file (imported files are never touched). An
    // object's copy of a package disk has no files of its own (its template's download stays).
    if (!item.base && item.files.some((f) => f.source.type === 'native' || f.source.type === 'remote')) await deleteNativeMedia(id);
    await tx(ITEMS, 'readwrite', (s) => s.delete(id));
    // A migrated floppy must not come back on the next migration pass.
    if (item.legacyOverlay) await addTombstone(id);
    changed();
  },

  /** Whether the item's linked files can be read now ('prompt': needs requestAccess from a click). */
  async permission(item: MediaItem): Promise<MediaPermission> {
    let state: MediaPermission = 'stored';
    for (const f of item.files) {
      if (f.source.type !== 'handle') continue;
      const h = f.source.handle as PermissionHandle;
      const p = h.queryPermission ? await h.queryPermission({ mode: 'read' }).catch(() => 'prompt' as PermissionState) : 'granted';
      if (p === 'denied') return 'denied';
      if (p === 'prompt') state = 'prompt';
      else if (state === 'stored') state = 'granted';
    }
    return state;
  },

  /** Asks for read access to the item's linked files. Call from a click (user gesture). */
  async requestAccess(item: MediaItem): Promise<MediaPermission> {
    for (const f of item.files) {
      if (f.source.type !== 'handle') continue;
      const h = f.source.handle as PermissionHandle;
      if (!h.requestPermission) continue;
      const p = await h.requestPermission({ mode: 'read' });
      if (p !== 'granted') return p === 'denied' ? 'denied' : 'prompt';
    }
    return library.permission(item);
  },
};

/** A new item from files (files[0] the main one), with the kind's defaults. */
export function makeItem(name: string, kind: MediaKind, format: string, files: MediaFile[]): MediaItem {
  const def = kindDef(kind);
  return {
    id: newMediaId(), name, kind, format, files,
    writable: def?.writable ?? false,
    look: { ...(def?.look ?? {}) },
    added: Date.now(), version: 1,
  };
}

export type HddGeometry = { cylinders: number; heads: number; sectors: number };
export const hddBytes = (g: HddGeometry) => g.cylinders * g.heads * g.sectors * 512;
/** CHS for a size in MB: 16 heads, 63 sectors, as many cylinders as fit (size is rounded down to a whole cylinder). */
export const geometryForMb = (mb: number): HddGeometry => ({ cylinders: Math.max(1, Math.floor((mb * 1048576) / (16 * 63 * 512))), heads: 16, sectors: 63 });

/**
 * Creates a blank hard disk image in the desktop app's folder (media/<id>/disk.img, sparse) and adds it to the
 * library. Throws on the website, where there is no app folder.
 */
export async function createHddImage(name: string, geometry: HddGeometry): Promise<MediaItem> {
  const id = newMediaId();
  const bytes = hddBytes(geometry);
  const rel = await createNativeHdd(id, 'disk', bytes);
  if (!rel) throw new Error('Disk images can only be created in the desktop app.');
  const item: MediaItem = {
    ...makeItem(name.trim() || 'New disk', 'hdd', 'img', [{ name: 'disk.img', size: bytes, source: { type: 'native', path: rel } }]),
    id, writable: true, geometry,
  };
  try { await library.add(item); } catch (e) { await deleteNativeMedia(id).catch(() => undefined); throw e; }
  return item;
}

const getMeta = <T>(key: string) => tx(META, 'readonly', (s) => s.get(key) as IDBRequest<T | undefined>);
const setMeta = (key: string, value: unknown) => tx(META, 'readwrite', (s) => s.put(value, key));
async function addTombstone(id: string) {
  const dead = (await getMeta<string[]>('legacy-deleted')) ?? [];
  if (!dead.includes(id)) await setMeta('legacy-deleted', [...dead, id]);
}

let migrating: Promise<void> | null = null;
/**
 * Copies floppies from computeum-floppies that are not here yet (same id; skipped once deleted here). Runs on each
 * list(): the old manager is still in use until the custom PC reads this library.
 */
function migrate(): Promise<void> {
  migrating ??= (async () => {
    try {
      const old = await listFloppyImages();
      if (!old.length) return;
      const have = new Set(await tx(ITEMS, 'readonly', (s) => s.getAllKeys() as IDBRequest<string[]>));
      const dead = new Set((await getMeta<string[]>('legacy-deleted')) ?? []);
      let added = 0;
      for (const img of old) {
        if (have.has(img.id) || dead.has(img.id)) continue;
        const size = img.data.byteLength;
        const d = detect(`${img.name}.img`, size);
        const kind = d.kind.startsWith('floppy') && d.confidence > 0 ? d.kind : 'floppy-3.5';
        const item: MediaItem = {
          ...makeItem(img.name, kind, 'img', [{ name: `fd-${img.id}.img`, size, source: { type: 'blob', blob: new Blob([img.data]) } }]),
          id: img.id, writable: true, legacyOverlay: true,
        };
        await tx(ITEMS, 'readwrite', (s) => s.put(item));
        added++;
      }
      if (added) changed();
    } catch (e) {
      console.warn('media: floppy migration skipped:', e);
    } finally {
      migrating = null;
    }
  })();
  return migrating;
}
