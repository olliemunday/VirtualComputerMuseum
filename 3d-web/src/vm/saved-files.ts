// Saved emulator files: files the emulator rewrites while it runs (86Box's NVRAM/CMOS and flash in
// nvr/), kept in the browser's Origin Private File System beside the disk changes (disk-overlay.ts),
// so BIOS settings survive a reload. The packaged copy (VmDefinition.files) is used only when none is
// saved. Turned off with the disk saving (?vm_no_save).
//
// All of a VM's saved files are one OPFS file, <OPFS>/vm-disks/<key>/saved-files/files.dat (key:
// VmDefinition.savedFilesKey ?? storageKey ?? id, so a generated PC keeps NVRAM per board), opened
// with a sync access handle before the emulator starts (the emulator's thread never returns to the
// event loop, so nothing async can run later). It holds a header ("IVSF", version, count), then per
// file: name length (u16), name (UTF-8), data length (u32), data; it is rewritten whole when a file
// changes (the files are a few KB to 128 KB).
import { OVERLAY_ROOT, overlayDirName } from './disk-overlay';

const MAGIC = 0x46535649;   // "IVSF", little-endian
const VERSION = 1;
/** Look for changed files at most this often (86Box itself writes its NVRAM every 2 emulated seconds). */
const CHECK_MS = 1000;
export const SAVED_FILES_DIR = 'saved-files';

type SyncHandle = {
  read(buffer: ArrayBufferView, options?: { at?: number }): number;
  write(buffer: ArrayBufferView, options?: { at?: number }): number;
  truncate(size: number): void;
  getSize(): number;
  flush(): void;
  close(): void;
};
type SyncFileHandle = FileSystemFileHandle & { createSyncAccessHandle(): Promise<SyncHandle> };

/** The parts of Emscripten's FS used here. */
export type EmscriptenFS = {
  readdir(path: string): string[];
  stat(path: string): { mode: number };
  isDir(mode: number): boolean;
  readFile(path: string): Uint8Array;
};

function decode(bytes: Uint8Array): Map<string, Uint8Array> | null {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  if (bytes.length < 12 || view.getUint32(0, true) !== MAGIC || view.getUint32(4, true) !== VERSION) return null;
  const files = new Map<string, Uint8Array>();
  let at = 12;
  for (let i = view.getUint32(8, true); i > 0; i--) {
    if (at + 2 > bytes.length) return null;
    const nameLength = view.getUint16(at, true); at += 2;
    if (at + nameLength + 4 > bytes.length) return null;
    const name = new TextDecoder().decode(bytes.subarray(at, at + nameLength)); at += nameLength;
    const length = view.getUint32(at, true); at += 4;
    if (at + length > bytes.length) return null;
    files.set(name, bytes.slice(at, at + length)); at += length;
  }
  return files;
}

function encode(files: Map<string, Uint8Array>): Uint8Array {
  const names = [...files.keys()].map((n) => new TextEncoder().encode(n));
  let size = 12;
  for (const [i, data] of [...files.values()].entries()) size += 2 + names[i].length + 4 + data.length;
  const out = new Uint8Array(size);
  const view = new DataView(out.buffer);
  view.setUint32(0, MAGIC, true);
  view.setUint32(4, VERSION, true);
  view.setUint32(8, files.size, true);
  let at = 12;
  for (const [i, data] of [...files.values()].entries()) {
    view.setUint16(at, names[i].length, true); at += 2;
    out.set(names[i], at); at += names[i].length;
    view.setUint32(at, data.length, true); at += 4;
    out.set(data, at); at += data.length;
  }
  return out;
}

const same = (a: Uint8Array, b: Uint8Array) => a.length === b.length && a.every((x, i) => x === b[i]);

export class SavedFiles {
  /** The files saved earlier (emulator file name -> contents), to use instead of the packaged ones. */
  readonly stored: Map<string, Uint8Array>;
  #handle: SyncHandle;
  #paths: string[];
  #current: Map<string, Uint8Array>;
  #lastCheck = 0;
  #failed = false;
  #onError: (message: string) => void;

  private constructor(handle: SyncHandle, stored: Map<string, Uint8Array>, paths: string[], onError: (message: string) => void) {
    this.#handle = handle;
    this.stored = stored;
    this.#current = new Map(stored);
    this.#paths = paths;
    this.#onError = onError;
  }

  /**
   * Opens a VM's saved files. `paths` are the emulator file names or folders (ending in '/') to keep.
   * Never throws: on failure the VM runs with the packaged files and saves nothing.
   */
  static async open(storageKey: string, paths: string[], onError: (message: string) => void): Promise<{ saved: SavedFiles | null; note: string }> {
    let handle: SyncHandle | undefined;
    try {
      if (!navigator.storage?.getDirectory) return { saved: null, note: 'not saved: this browser has no private file storage' };
      const root = await navigator.storage.getDirectory();
      const base = await root.getDirectoryHandle(OVERLAY_ROOT, { create: true });
      const vmDir = await base.getDirectoryHandle(overlayDirName(storageKey), { create: true });
      const dir = await vmDir.getDirectoryHandle(SAVED_FILES_DIR, { create: true });
      const file = await dir.getFileHandle('files.dat', { create: true }) as SyncFileHandle;
      if (typeof file.createSyncAccessHandle !== 'function') return { saved: null, note: 'not saved: this browser cannot write files synchronously' };
      handle = await file.createSyncAccessHandle();
      const bytes = new Uint8Array(handle.getSize());
      handle.read(bytes, { at: 0 });
      const stored = (bytes.length ? decode(bytes) : null) ?? new Map<string, Uint8Array>();
      const note = stored.size ? `saved copy used (${[...stored.keys()].join(', ')})` : bytes.length ? 'saved copy unreadable, packaged copy used' : 'packaged copy used (none saved yet)';
      return { saved: new SavedFiles(handle, stored, paths, onError), note };
    } catch (e) {
      handle?.close();
      const name = e instanceof DOMException ? e.name : '';
      if (name === 'NoModificationAllowedError' || name === 'InvalidStateError') return { saved: null, note: 'not saved: this VM is open in another tab' };
      return { saved: null, note: `not saved: ${e instanceof Error ? e.message : String(e)}` };
    }
  }

  /** Saves the files that changed since the last call (at most once a second unless `force`). */
  check(fs: EmscriptenFS, force = false) {
    if (this.#failed) return;
    const now = performance.now();
    if (!force && now - this.#lastCheck < CHECK_MS) return;
    this.#lastCheck = now;
    let changed = false;
    for (const name of this.#list(fs)) {
      let data: Uint8Array;
      try { data = fs.readFile(`/${name}`); } catch { continue; }
      const old = this.#current.get(name);
      if (old && same(old, data)) continue;
      this.#current.set(name, data.slice());
      changed = true;
    }
    if (!changed) return;
    try {
      const bytes = encode(this.#current);
      this.#handle.truncate(0);
      this.#handle.write(bytes, { at: 0 });
      this.#handle.flush();
    } catch (e) {
      this.#failed = true;
      this.#onError(`Saving the VM's settings failed, later changes will not be saved: ${e instanceof Error ? e.message : String(e)}`);
    }
  }

  close() {
    try { this.#handle.close(); } catch { /* already closed */ }
  }

  /** The emulator files (without the leading '/') that `paths` name. */
  #list(fs: EmscriptenFS): string[] {
    const out: string[] = [];
    const walk = (dir: string) => {
      let entries: string[];
      try { entries = fs.readdir(`/${dir}`); } catch { return; }
      for (const e of entries) {
        if (e === '.' || e === '..') continue;
        const name = `${dir}${e}`;
        try {
          if (fs.isDir(fs.stat(`/${name}`).mode)) walk(`${name}/`); else out.push(name);
        } catch { /* gone */ }
      }
    };
    for (const p of this.#paths) {
      if (p.endsWith('/')) walk(p); else out.push(p);
    }
    return out;
  }
}
