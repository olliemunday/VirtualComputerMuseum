// The custom PCs, kept in localStorage ('pc-builds:v2'): the saved PCs, each with its name, monitor (monitors.ts)
// and Build (its parts), and at most one unsaved draft (the PC being put together from "Add Custom PC"). Each saved
// PC's id is its Build's buildId, so its hard disk and NVRAM (vm.ts storage keys) are its own.
//
// One PC is *active*: the one on the table (main.ts calls setActivePc when a custom PC's stage is activated). The
// pickers (picker.ts, setup.ts) and the VM boot path act on it through currentBuild()/setBuild()/monitorId()/
// setMonitor() and listen with onBuildChanged(); needsRestart() is true while the running VM was started from an
// older build (call markApplied() when booting). onPcsChanged() fires when the list of saved PCs or a name changes.
//
// A draft starts empty: no monitor (''), no case (''), no board or CPU (''), nothing fitted. It can be saved once it
// has a name and validateBuild() passes. Saves from 'pc-build:v1' (one PC) whose setup was done become one saved PC
// named "Custom PC" under the same buildId, so its disk and NVRAM carry over.

import type { Build } from './types';
import { findPart } from './types';
import { newBuildId } from './presets';
import { DEFAULT_MONITOR, findMonitor } from './monitors';
import { validateBuild } from './compat';
import { memSizeKB } from './config';

export type SavedPc = { id: string; name: string; monitor: string; build: Build; savedAt: number };
export type Draft = { name: string; monitor: string; build: Build };
export type BuildChange = { parts: boolean; monitor: boolean };
/** 'draft' or a saved PC's id. */
export type PcKey = string;
export const DRAFT: PcKey = 'draft';

const KEY = 'pc-builds:v2';
const V1_KEY = 'pc-build:v1';
/** Machine ids: 'custom-pc' is "Add Custom PC" (the draft); a saved PC is 'custom-pc-<id>'. */
export const ADD_PC_ID = 'custom-pc';
const SAVED_PREFIX = 'custom-pc-';
export const machineIdFor = (pcId: string) => SAVED_PREFIX + pcId;
/** The PC a machine id shows: DRAFT for "Add Custom PC", a saved id, or null for other machines. */
export function pcKeyFor(machineId: string): PcKey | null {
  if (machineId === ADD_PC_ID) return DRAFT;
  return machineId.startsWith(SAVED_PREFIX) ? machineId.slice(SAVED_PREFIX.length) : null;
}

export const copyBuild = (b: Build): Build => ({ ...b, ram: [...b.ram], fdd: [b.fdd[0], b.fdd[1]] });

/** An empty build: a case, board and CPU are '' until picked. */
export function emptyBuild(buildId = newBuildId()): Build {
  return { buildId, case: '', board: '', cpu: '', ram: [], gpu: null, sound: null, hdd: null, hddImage: null, cdrom: null, fdd: [null, null] };
}

type Store = { pcs: SavedPc[]; draft: Draft | null };

function validBuild(b: unknown): b is Build {
  const x = b as Build | null;
  return !!x && typeof x.buildId === 'string' && Array.isArray(x.ram) && Array.isArray(x.fdd);
}

function load(): Store {
  try {
    const raw = localStorage.getItem(KEY);
    if (raw) {
      const s = JSON.parse(raw) as Partial<Store>;
      const pcs = (Array.isArray(s.pcs) ? s.pcs : []).filter((p) => p && typeof p.id === 'string' && validBuild(p.build) && findPart('board', p.build.board))
        .map((p) => ({ ...p, name: String(p.name || 'Custom PC'), monitor: findMonitor(p.monitor) ? p.monitor : DEFAULT_MONITOR, build: { ...p.build, buildId: p.id } }));
      const d = s.draft;
      const draft = d && validBuild(d.build) ? { name: String(d.name ?? ''), monitor: findMonitor(d.monitor) ? d.monitor : '', build: d.build } : null;
      return { pcs, draft };
    }
    // Migrate the one PC of 'pc-build:v1', if its setup was done.
    const v1 = localStorage.getItem(V1_KEY);
    if (v1) {
      const s = JSON.parse(v1) as { build?: Build; monitor?: string; setupDone?: boolean };
      if (s && s.setupDone === true && validBuild(s.build) && findPart('board', s.build.board)) {
        const store: Store = { pcs: [{ id: s.build.buildId, name: 'Custom PC', monitor: findMonitor(s.monitor) ? s.monitor! : DEFAULT_MONITOR, build: s.build, savedAt: Date.now() }], draft: null };
        persist(store);
        return store;
      }
    }
  } catch { /* storage unavailable or corrupt: start afresh */ }
  return { pcs: [], draft: null };
}

function persist(s: Store) {
  try { localStorage.setItem(KEY, JSON.stringify(s)); } catch { /* private window: kept for this page only */ }
}

let store = load();
let active: PcKey = DRAFT;
let applied: string | null = null;   // JSON of the build the running VM was started from, or null when none runs
const listeners = new Set<(build: Build, what: BuildChange) => void>();
const pcListeners = new Set<() => void>();

function save() { persist(store); }
function emit(what: BuildChange) {
  const b = currentBuild();
  for (const cb of listeners) { try { cb(b, what); } catch (e) { console.error(e); } }
}
function emitPcs() { for (const cb of pcListeners) { try { cb(); } catch (e) { console.error(e); } } }

function draft(): Draft {
  if (!store.draft) { store = { ...store, draft: { name: '', monitor: '', build: emptyBuild() } }; save(); }
  return store.draft!;
}
const savedPc = (id: PcKey) => store.pcs.find((p) => p.id === id);

/** Which PC the pickers act on. */
export function setActivePc(key: PcKey) { active = key === DRAFT || savedPc(key) ? key : DRAFT; }
export function activePc(): PcKey { return active; }
export const isDraftActive = () => active === DRAFT;

/** The build of a PC (a copy): the draft's or a saved one's. */
export function buildOf(key: PcKey): Build {
  const p = key === DRAFT ? null : savedPc(key);
  return copyBuild(p ? p.build : draft().build);
}
/** The monitor of a PC ('' = none picked yet, a draft only). */
export function monitorOf(key: PcKey): string {
  const p = key === DRAFT ? null : savedPc(key);
  return p ? p.monitor : draft().monitor;
}

/** The active PC's build (a copy). */
export function currentBuild(): Build { return buildOf(active); }

/** Replace the active PC's whole build (a saved PC keeps its buildId). */
export function setBuild(build: Build) {
  const p = active === DRAFT ? null : savedPc(active);
  if (p) {
    store = { ...store, pcs: store.pcs.map((x) => x === p ? { ...x, build: { ...copyBuild(build), buildId: p.id } } : x) };
  } else {
    const d = draft();
    store = { ...store, draft: { ...d, build: { ...copyBuild(build), buildId: d.build.buildId } } };
  }
  save();
  emit({ parts: true, monitor: false });
  if (p) emitPcs();   // its spec line changed
}

/** The active PC's monitor (an id from monitors.ts; '' while a draft has none). */
export function monitorId(): string { return monitorOf(active); }
export function setMonitor(id: string) {
  if (id === monitorId() || !findMonitor(id)) return;
  const p = active === DRAFT ? null : savedPc(active);
  if (p) store = { ...store, pcs: store.pcs.map((x) => x === p ? { ...x, monitor: id } : x) };
  else store = { ...store, draft: { ...draft(), monitor: id } };
  save();
  emit({ parts: false, monitor: true });
}

/** Called on every change of parts or monitor of the active PC. Returns an unsubscribe function. */
export function onBuildChanged(cb: (build: Build, what: BuildChange) => void): () => void {
  listeners.add(cb);
  return () => listeners.delete(cb);
}

// ---- The saved PCs ----

export function listPcs(): SavedPc[] { return store.pcs.map((p) => ({ ...p, build: copyBuild(p.build) })); }
export function findPc(id: string): SavedPc | undefined { const p = savedPc(id); return p && { ...p, build: copyBuild(p.build) }; }
/** The list or a name changed (also a saved PC's parts, for its spec line). */
export function onPcsChanged(cb: () => void): () => void { pcListeners.add(cb); return () => pcListeners.delete(cb); }

/** The name of a PC (the draft's may be ''). */
export function nameOf(key: PcKey): string { return key === DRAFT ? draft().name : savedPc(key)?.name ?? ''; }
/** Rename a PC (the draft or a saved one). A saved PC's name can't be emptied. */
export function setName(key: PcKey, name: string) {
  const n = name.replace(/\s+/g, ' ').trim().slice(0, 40);
  if (key === DRAFT) { store = { ...store, draft: { ...draft(), name: n } }; save(); return; }
  const p = savedPc(key);
  if (!p || !n || n === p.name) return;
  store = { ...store, pcs: store.pcs.map((x) => x === p ? { ...x, name: n } : x) };
  save();
  emitPcs();
}

/** What the draft still needs before it can be saved (empty = ready). */
export function draftMissing(): string[] {
  const d = draft();
  const out: string[] = [];
  if (!d.name.trim()) out.push('a name');
  if (!d.monitor) out.push('a monitor');
  if (!d.build.case) out.push('a case');
  else out.push(...validateBuild(d.build).reasons);
  return out;
}

/** Save the draft as a new PC (if it is ready) and start a fresh draft. Returns the saved PC. */
export function saveDraft(): SavedPc | null {
  if (draftMissing().length) return null;
  const d = draft();
  const pc: SavedPc = { id: d.build.buildId, name: d.name.trim(), monitor: d.monitor, build: copyBuild(d.build), savedAt: Date.now() };
  store = { pcs: [...store.pcs, pc], draft: null };
  if (active === DRAFT) active = pc.id;
  save();
  emitPcs();
  return { ...pc, build: copyBuild(pc.build) };
}

/** Delete a saved PC (its disk and NVRAM are main.ts's to erase: keys starting `${id}-`). */
export function deletePc(id: string) {
  if (!savedPc(id)) return;
  store = { ...store, pcs: store.pcs.filter((p) => p.id !== id) };
  if (active === id) active = DRAFT;
  save();
  emitPcs();
}

/** A short spec line for the switcher: "Pentium II 233 · 128 MB". */
export function specLine(build: Build): string {
  const cpu = findPart('cpu', build.cpu);
  const kb = memSizeKB(build);
  const name = cpu ? cpu.name.replace(/^Intel\s+/, '').replace(/\s*\(.*\)\s*$/, '') : 'No CPU';
  return kb ? `${name} · ${kb >= 1024 ? `${Math.round(kb / 1024)} MB` : `${kb} KB`}` : name;
}

/** The VM is being started from the current build (call at power-on); markApplied(false) when it stops. */
export function markApplied(running: boolean) { applied = running ? JSON.stringify(currentBuild()) : null; }
/** A VM is running that was started from a different build. */
export function needsRestart(): boolean { return applied !== null && applied !== JSON.stringify(currentBuild()); }

// ---- Which floppy image is in each drive (image ids from floppy-images.ts; kept apart from the Build, since a disk
// isn't a part, and shared by all the PCs). Used for the power-on config and swapped live through the VM while it runs.
const DISKS_KEY = 'pc-build:disks:v1';
let disks: [string | null, string | null] = (() => {
  try { const d = JSON.parse(localStorage.getItem(DISKS_KEY) ?? 'null'); if (Array.isArray(d) && d.length === 2) return d as [string | null, string | null]; } catch { /* none */ }
  return [null, null];
})();
const diskListeners = new Set<(drive: number, id: string | null) => void>();
export function diskInDrive(drive: number): string | null { return disks[drive] ?? null; }
export function setDiskInDrive(drive: number, id: string | null) {
  if (disks[drive] === id) return;
  disks = drive === 0 ? [id, disks[1]] : [disks[0], id];
  try { localStorage.setItem(DISKS_KEY, JSON.stringify(disks)); } catch { /* page only */ }
  for (const cb of diskListeners) cb(drive, id);
}
/** A disk was put in or taken out of a drive (from the picker, or the drive's eject button). */
export function onDiskChanged(cb: (drive: number, id: string | null) => void): () => void { diskListeners.add(cb); return () => diskListeners.delete(cb); }
