// A package object's media slots (docs/package-plan.md sections 2 and 5).
//
// Every copy of an object on the table is its own thing (accessories.ts keys: `pkg:<id>#<copy>`), with its own disks:
//  - Templates: for each slot with a shipped file (or a download), one library item `pkg-<package>-<slot>` holds the
//    bytes (a byte range of the package file, a stored Blob, or the desktop app's download). Never on the table or in
//    a drive, never bound to anything, hidden in the library.
//  - Copies: a new object gets one new library item per shipped slot, `base` = the template (library.ts fills its files
//    in from there: bytes are never copied). Its saved changes, name and look are its own, so a new object always
//    brings fresh disks, and two objects never share one.
//  - Bindings (localStorage): copy key -> slot -> library item id. One item is in one slot of one object at most
//    (bindSlot enforces it). Nothing is ever bound at load: only a new object, a disk put into an open case (accept),
//    and taking an object away change them.
//  - Taking an object off the table for good (releaseCopy): its disks lying about go with it (or stay, with
//    `keep`, as plain disks), its own copies still in it are deleted, a disk in a drive stays there. A disk that
//    belongs to no object and is nowhere any more is swept away (sweepOrphans).
import { library, makeItem, newMediaId } from '../media/library';
import { sceneSpawner, onSceneChange, type ItemPose } from '../media/scene-hook';
import { slots as slotState } from '../media/slots';
import { bytesId, isRemote, prefetchItems, remoteState } from '../media/prepare';
import type { MediaFile, MediaItem } from '../media/types';
import { shipped, type PackageManifest, type PackageMedia } from './manifest';
import { nativeMediaReady, nativeStore } from '../vm/native';
import type { OpenedPackage } from './manifest';
import type { MediaSlotInfo } from './sandbox';

const KEY = 'computeum-object-media';
/** Older per-package storage (one object per package): dropped once, objects come back fresh. */
const OLD_KEYS = ['computeum-package-media'];
type Bindings = Record<string, Record<string, string>>;
const listeners = new Set<() => void>();

let migrated = false;
function load(): Bindings {
  if (!migrated) { migrated = true; try { for (const k of OLD_KEYS) localStorage.removeItem(k); } catch { /* private window */ } }
  try { const v = JSON.parse(localStorage.getItem(KEY) ?? '{}') as unknown; return v && typeof v === 'object' && !Array.isArray(v) ? v as Bindings : {}; }
  catch { return {}; }
}
function store(b: Bindings) { try { localStorage.setItem(KEY, JSON.stringify(b)); } catch { /* private window */ } for (const cb of listeners) cb(); }

/** Library id of a package slot's template (the shipped bytes). */
export const templateId = (pkgId: string, slot: string) => `pkg-${pkgId}-${slot}`.slice(0, 80);
/** Is this a template (never a disk of its own)? */
export const isTemplateId = (id: string) => id.startsWith('pkg-');

/** The library id of a slot's disk in one object (null: an empty place). */
export const boundId = (key: string, slot: string): string | null => load()[key]?.[slot] ?? null;
/** Does this object have media bindings at all (made when it was first put down)? */
export const hasCopy = (key: string): boolean => key in load();

/** Put an item in a slot of one object (null: empty it). The item leaves any other slot it was in. */
export function bindSlot(key: string, slot: string, itemId: string | null) {
  const b = load();
  if (itemId) for (const slots of Object.values(b)) for (const k of Object.keys(slots)) if (slots[k] === itemId) delete slots[k];
  const mine = (b[key] ??= {});
  if (itemId) mine[slot] = itemId; else delete mine[slot];
  store(b);
}

/** Take an item out of whatever object it belongs to (it is being taken off the table for good). */
export function unbindItem(itemId: string) {
  const b = load();
  let any = false;
  for (const slots of Object.values(b)) for (const k of Object.keys(slots)) if (slots[k] === itemId) { delete slots[k]; any = true; }
  if (any) store(b);
}

/** Which object and slot hold this item, if any. */
export function ownerOf(itemId: string): { key: string; slot: string } | undefined {
  for (const [key, slots] of Object.entries(load())) for (const [slot, id] of Object.entries(slots)) if (id === itemId) return { key, slot };
  return undefined;
}

/** Forget every binding of the objects of one package (it was removed or replaced). */
export function forgetPackage(pkgId: string) {
  const b = load();
  for (const key of Object.keys(b)) if (key === `pkg:${pkgId}` || key.startsWith(`pkg:${pkgId}#`)) delete b[key];
  store(b);
}

const baseName = (path: string) => path.slice(path.lastIndexOf('/') + 1);
const extOf = (path: string) => { const n = baseName(path); const i = n.lastIndexOf('.'); return i > 0 ? n.slice(i + 1).toLowerCase() : ''; };

/** Package file handles seen by ensureTemplates (an imported package read in place). */
const handles = new Map<string, FileSystemFileHandle>();

const templating = new Map<string, Promise<void>>();
/** Resolves once the package's template items are written (never rejects): a spawn waits for it before reading them. */
export const templatesReady = (pkgId: string): Promise<void> => templating.get(pkgId) ?? Promise.resolve();

/**
 * Make (or refresh) the template items for the package's shipped media. `handle` is the package file (File System
 * Access, or the app's copy): templates then read it in place. Without one (a built-in, a console test) the bytes are
 * kept as a Blob, read from the package only when the template is new or changed (a built-in's disk images are not
 * fetched again on every load). Binds nothing. Runs after any earlier call for the same package.
 */
export function ensureTemplates(pkg: OpenedPackage, handle?: FileSystemFileHandle): Promise<void> {
  const id = pkg.manifest.id;
  const run = (templating.get(id) ?? Promise.resolve()).then(() => writeTemplates(pkg, handle));
  templating.set(id, run.catch((e) => console.warn(`[package] ${id}: disk templates:`, e instanceof Error ? e.message : e)));
  return run;
}

async function writeTemplates(pkg: OpenedPackage, handle?: FileSystemFileHandle): Promise<void> {
  const m = pkg.manifest;
  if (handle) handles.set(m.id, handle);
  for (const slot of m.media) {
    if (!shipped(slot)) continue;
    const id = templateId(m.id, slot.id);
    let name: string, size: number, ext: string, type: MediaFile['source']['type'], offset = -1;
    let source: () => Promise<MediaFile['source']>;
    if (slot.local) {
      // A file already in the desktop app's media folder (a developer's test disc): read in place, never copied.
      name = slot.name!; size = slot.size!; ext = extOf(name); type = 'native';
      const src: MediaFile['source'] = { type: 'native', path: slot.local };
      source = async () => src;
    } else if (slot.url) {
      // Downloaded by the desktop app on first use (media/prepare.ts), not now: the package opens at once.
      name = slot.name!; size = slot.unpackedSize ?? slot.size!; ext = extOf(name); type = 'remote';
      const src: MediaFile['source'] = { type: 'remote', url: slot.url, size: slot.size!, hash: slot.hash, member: slot.member, name };
      source = async () => src;
    } else {
      const r = await pkg.range(slot.file!);
      name = baseName(slot.file!); size = r.size; ext = extOf(slot.file!); offset = r.offset;
      type = handle ? 'package' : 'blob';
      source = handle
        ? async () => ({ type: 'package', handle, offset: r.offset, size: r.size, packageId: m.id })
        : async () => ({ type: 'blob', blob: await pkg.src.read(r.offset, r.offset + r.size) });
    }
    const old = await library.get(id);
    const f0 = old?.files[0];
    // Kept while it is the same file.
    const same = f0 && f0.name === name && f0.size === size && f0.source.type === type
      && (type !== 'native' || (f0.source.type === 'native' && f0.source.path === slot.local))
      && (type !== 'package' || (f0.source.type === 'package' && f0.source.offset === offset && f0.source.handle === handle));
    if (old && same && old.kind === slot.kind && old.name === slot.label) continue;
    const file: MediaFile = { name, size, lastModified: 0, source: await source() };
    await library.add({ ...makeItem(slot.label, slot.kind, ext, [file]), id, from: m.name, writable: false });
  }
}

/** A media[].local file: is it in the desktop app's media folder, at its size? (False on the website.) */
export async function localReady(slot: PackageMedia): Promise<boolean> {
  if (!slot.local || !nativeStore()) return false;
  const [dir, file] = slot.local.split('/');
  return nativeMediaReady(dir, { name: file, size: slot.size! });
}
/** What to say when a media[].local file cannot be used. */
export const localMissing = (slot: PackageMedia) => nativeStore()
  ? `${slot.label}: file missing. Put it (or a symlink to it) at media/${slot.local} in the app's data folder, ${slot.size} bytes.`
  : `${slot.label} is a local file of the Virtual Computer Museum desktop app; it can't be used in the browser.`;

/** Template ids of a package (its shipped slots). */
export const templateIds = (m: PackageManifest): string[] => m.media.filter(shipped).map((s) => templateId(m.id, s.id));

/** Library items that are copies of these templates (any object's disks from this package). */
export async function copiesOf(templates: string[]): Promise<MediaItem[]> {
  const set = new Set(templates);
  return (await library.records()).filter((i) => i.base && set.has(i.base));
}

/**
 * A new object: its own disk for each shipped slot, as it came in the box. Empty slots (a case) stay empty. Any
 * bindings left under this key are replaced.
 */
export async function newCopyMedia(m: PackageManifest, key: string): Promise<void> {
  const mine: Record<string, string> = {};
  for (const slot of m.media) {
    if (!shipped(slot)) continue;
    const t = await library.get(templateId(m.id, slot.id));
    if (!t) continue;   // (the package's files could not be read: the slot stays empty)
    const id = newMediaId();
    await library.add({ ...makeItem(slot.label, slot.kind, t.format, []), id, base: t.id, from: m.name });
    mine[slot.id] = id;
  }
  const b = load();
  b[key] = mine;
  store(b);
}

/**
 * The object is being taken off the table for good. Each of its disks: in a drive -> stays there (it belongs to no
 * object now); lying on the table or in the hand -> taken away with it, or with `keepLoose` left where it is as a
 * plain disk; still in it -> deleted if it is one of the object's own copies (a disk of the user's own library that
 * was put into a case just goes back to being a library disk).
 */
export async function releaseCopy(key: string, keepLoose: boolean): Promise<void> {
  const b = load(), mine = b[key] ?? {};
  delete b[key];
  store(b);
  const sp = sceneSpawner();
  for (const id of Object.values(mine)) {
    if (slotState.where(id)) continue;
    const onTable = !!sp?.holds(id);
    if (onTable && keepLoose) continue;
    if (onTable) sp!.remove(id);
    const rec = (await library.records()).find((i) => i.id === id);
    if (rec?.base) await library.remove(id).catch((e) => console.warn('[package] could not delete a disk copy:', e));
  }
}

/**
 * Delete object disk copies that nothing points at any more: in no object, in no drive, on no table (`referenced`),
 * and forget bindings of objects that no longer exist (`alive`: on a table, or loading). Templates and the user's own
 * library items are never touched.
 */
export async function sweepOrphans(o: { alive(key: string): boolean; referenced(itemId: string): boolean }): Promise<void> {
  const b = load();
  let changedB = false;
  for (const key of Object.keys(b)) if (!o.alive(key)) { delete b[key]; changedB = true; }
  if (changedB) store(b);
  const bound = new Set(Object.values(b).flatMap((s) => Object.values(s)));
  for (const rec of await library.records()) {
    if (!rec.base || bound.has(rec.id) || slotState.where(rec.id) || o.referenced(rec.id)) continue;
    await library.remove(rec.id).catch(() => { /* in use: next time */ });
  }
}

/** The state of one slot now: empty, still in the object, or out (on the table, in the hand, in a drive). */
async function slotInfo(key: string, slot: PackageManifest['media'][number]): Promise<{ info: MediaSlotInfo; item?: MediaItem }> {
  const id = boundId(key, slot.id);
  const item = id ? await library.get(id) : undefined;
  if (!item) return { info: { id: slot.id, kind: slot.kind, label: slot.label, bound: false, state: 'unbound' } };
  // Out while the scene has its model at all: also while it flies back in (it shows in the object once it has landed).
  const inDrive = !!slotState.where(item.id), out = inDrive || !!sceneSpawner()?.holds(item.id);
  return { info: { id: slot.id, kind: slot.kind, label: slot.label, bound: true, name: item.name, state: out ? 'out' : 'in', inDrive }, item };
}

export interface MediaWatch {
  /** The slots now (also pushed to `onChange` after anything moves). */
  read(): Promise<{ infos: MediaSlotInfo[]; items: Map<string, MediaItem> }>;
  /** Put a slot's item in the user's hand (lifted from `from()`, the disk's pose in the object); says why not through `notice`. */
  take(slotId: string, notice: (text: string) => void, from?: () => (ItemPose & { yaw: number }) | null, onTable?: { x: number; z: number; yaw: number }): Promise<void>;
  dispose(): void;
}

/** Watch one object's slots: calls `onChange` when a binding, the library, the table or a drive changes. */
export function watchMedia(m: PackageManifest, key: string, onChange: (infos: MediaSlotInfo[], items: Map<string, MediaItem>) => void): MediaWatch {
  const read = async () => {
    const infos: MediaSlotInfo[] = [], items = new Map<string, MediaItem>();
    for (const s of m.media) { const { info, item } = await slotInfo(key, s); infos.push(info); if (item) items.set(s.id, item); }
    return { infos, items };
  };
  let last = '';
  let pending = false;
  const push = () => {
    if (pending) return;
    pending = true;
    queueMicrotask(async () => {
      pending = false;
      const r = await read();
      // (The items too: a renamed or relabelled disk redraws its label in the object.)
      const sig = JSON.stringify([r.infos, [...r.items.values()].map((i) => [i.id, i.name, i.look])]);
      if (sig !== last) { last = sig; onChange(r.infos, r.items); }
    });
  };
  const offs = [onSceneChange(push), slotState.onChange(push), library.onChange(push), (() => { listeners.add(push); return () => listeners.delete(push); })()];
  return {
    read,
    async take(slotId, notice, from, onTable) {
      const slot = m.media.find((s) => s.id === slotId);
      if (!slot) { notice(`${m.name}: no media slot "${slotId}"`); return; }
      const { info, item } = await slotInfo(key, slot);
      if (!item) { notice(`${slot.label} is not in ${m.name}.`); return; }
      if (info.state === 'out') { notice(`${slot.label} is already out.`); return; }
      if (isRemote(item) && remoteState(bytesId(item)) !== 'ready') {
        if (remoteState(bytesId(item)) === undefined) await prefetchItems([item], notice);   // not started, or failed before: try now
        if (remoteState(bytesId(item)) === 'loading') { notice(`${slot.label} is still downloading. Try again when it is ready.`); return; }
        if (remoteState(bytesId(item)) !== 'ready') return;   // prefetchItems said why
      }
      if (slot.local && !(await localReady(slot))) { notice(localMissing(slot)); return; }
      const sp = sceneSpawner();
      if (!sp?.ready()) { notice('Put the machine on show first.'); return; }
      if (!sp.shows(item.kind)) { notice(`There is no model for ${slot.label} yet.`); return; }
      if (!(await sp.put(item, from?.() ?? undefined, onTable))) notice(`Could not take ${slot.label}.`);
    },
    dispose() { for (const f of offs) f(); },
  };
}
