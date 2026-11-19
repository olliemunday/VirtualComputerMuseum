// The custom tower's state, kept in localStorage ('pc-build:v1'): whether the tower runs Stock (pc-tower-3.glb and
// its hand-written VM) or Custom (the assembled build), and the Build itself. The 3D tower (assemble.ts), the
// picker (picker.ts) and the VM boot path all read it from here and listen for changes.
//
// Hook for the VM wiring: currentBuild() / buildMode() at power-on; onBuildChanged(cb) for later changes;
// needsRestart() is true while the running VM was started from an older build (call markApplied() when booting).

import type { Build } from './types';
import { findPart } from './types';
import { defaultBuild } from './presets';

export type BuildMode = 'stock' | 'custom';
type Saved = { mode: BuildMode; build: Build };

const KEY = 'pc-build:v1';

function load(): Saved {
  try {
    const raw = localStorage.getItem(KEY);
    if (raw) {
      const s = JSON.parse(raw) as Saved;
      if (s && s.build && findPart('board', s.build.board) && (s.mode === 'stock' || s.mode === 'custom')) return s;
    }
  } catch { /* storage unavailable or corrupt: start afresh */ }
  return { mode: 'stock', build: defaultBuild() };
}

let state = load();
let applied: string | null = null;   // JSON of the build the running VM was started from, or null when none runs
const listeners = new Set<(build: Build, mode: BuildMode, what: { mode: boolean; parts: boolean }) => void>();

function save() {
  try { localStorage.setItem(KEY, JSON.stringify(state)); } catch { /* private window: kept for this page only */ }
}
function emit(what: { mode: boolean; parts: boolean }) {
  for (const cb of listeners) { try { cb(state.build, state.mode, what); } catch (e) { console.error(e); } }
}

export const copyBuild = (b: Build): Build => ({ ...b, ram: [...b.ram], fdd: [b.fdd[0], b.fdd[1]] });

/** The current custom build (a copy). */
export function currentBuild(): Build { return copyBuild(state.build); }
export function buildMode(): BuildMode { return state.mode; }

/** Replace the whole build (keeps its buildId unless the new one has another). */
export function setBuild(build: Build) {
  state = { ...state, build: copyBuild(build) };
  save();
  emit({ mode: false, parts: true });
}
export function setMode(mode: BuildMode) {
  if (mode === state.mode) return;
  state = { ...state, mode };
  save();
  emit({ mode: true, parts: false });
}

/** Called on every change of mode or parts. Returns an unsubscribe function. */
export function onBuildChanged(cb: (build: Build, mode: BuildMode, what: { mode: boolean; parts: boolean }) => void): () => void {
  listeners.add(cb);
  return () => listeners.delete(cb);
}

/** The VM is being started from the current build (call at power-on); markApplied(null) when it stops. */
export function markApplied(running: boolean) { applied = running ? JSON.stringify({ m: state.mode, b: state.build }) : null; }
/** A VM is running that was started from a different build or mode. */
export function needsRestart(): boolean { return applied !== null && applied !== JSON.stringify({ m: state.mode, b: state.build }); }

// ---- Which floppy image is in each drive (image ids from floppy-images.ts; kept apart from the Build, since a disk
// isn't a part). Used for the power-on config and swapped live through the VM while it runs.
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
