// Saved disk changes: a copy-on-write layer over a chunked disk, kept in the browser's Origin Private
// File System (OPFS) so the guest's writes survive a page reload or a restart of the VM.
//
// Per disk, in <OPFS>/vm-disks/<storage key>/<disk name>/ (the storage key is the disk's own storageKey,
// else the VM's storageKey, else its id; see host.ts loadConfig):
//   overlay.dat  the chunks the guest has written, one after another (slot n at n * chunkSize)
//   overlay.idx  a 64-byte header, then one uint32 per chunk of the disk: 0 = use the stored chunk,
//                n = slot n - 1 of overlay.dat
//
// The emulator reads and writes the disk synchronously, so the files are used through sync access
// handles (dedicated workers only). Opening them is async and happens before the emulator starts.
// A chunk's first write copies the whole chunk into a new slot and flushes it before the index entry
// is written, so a tab closed mid-write never leaves the index pointing at a half-written slot.
//
// The header holds a fingerprint of the disk's manifest: when the stored disk is rebuilt
// (emulators/mac/vm/rechunk.py), the saved changes no longer fit it and are discarded.
//
// A sync access handle is exclusive, so a second tab running the same VM cannot open the files; it
// runs with in-memory writes as before.
import type { DiskManifest } from './shared';

const MAGIC = 0x4c564f49;   // "IOVL", little-endian
const VERSION = 1;
const HEADER = 64;
/** Flush overlay.dat at most this often while the guest keeps writing to chunks it has written before. */
const FLUSH_MS = 1000;

export const OVERLAY_ROOT = 'vm-disks';

/** The parts of FileSystemSyncAccessHandle used here (not in TypeScript's DOM library). */
type SyncHandle = {
  read(buffer: ArrayBufferView, options?: { at?: number }): number;
  write(buffer: ArrayBufferView, options?: { at?: number }): number;
  truncate(size: number): void;
  getSize(): number;
  flush(): void;
  close(): void;
};
type SyncFileHandle = FileSystemFileHandle & { createSyncAccessHandle(): Promise<SyncHandle> };

export type OverlayOpen =
  | { overlay: DiskOverlay; note: string }
  | { overlay: null; note: string };

/** OPFS entry names may not contain '/' or be '.'/'..'. */
export function overlayDirName(name: string): string {
  return name.replace(/[\\/:*?"<>|\x00-\x1f]/g, '_').replace(/^\.+$/, '_');
}

async function fingerprint(m: DiskManifest): Promise<Uint8Array> {
  const text = `${m.totalSize}\n${m.chunkSize}\n${m.chunks.join('\n')}`;
  return new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text)));
}

export class DiskOverlay {
  readonly chunkSize: number;
  #dat: SyncHandle;
  #idx: SyncHandle;
  #slots: Uint32Array;   // chunk index -> slot + 1 (0: not written)
  #nextSlot: number;
  #lastFlush = 0;
  #dirty = false;
  #failed = false;
  #onError: (message: string) => void;

  private constructor(chunkSize: number, dat: SyncHandle, idx: SyncHandle, slots: Uint32Array, nextSlot: number, onError: (message: string) => void) {
    this.chunkSize = chunkSize;
    this.#dat = dat;
    this.#idx = idx;
    this.#slots = slots;
    this.#nextSlot = nextSlot;
    this.#onError = onError;
  }

  /** Opens (or creates) the saved changes of one disk. Never throws: on failure the disk runs without them. */
  static open(storageKey: string, manifest: DiskManifest, onError: (message: string) => void): Promise<OverlayOpen> {
    return DiskOverlay.openAt([OVERLAY_ROOT, overlayDirName(storageKey), overlayDirName(manifest.name)], manifest, onError);
  }

  /** The same, in the OPFS folder `path` (each part already a valid entry name). The media I/O worker uses this. */
  static async openAt(path: string[], manifest: DiskManifest, onError: (message: string) => void): Promise<OverlayOpen> {
    let dat: SyncHandle | undefined, idx: SyncHandle | undefined;
    try {
      if (!navigator.storage?.getDirectory) return { overlay: null, note: 'not saved: this browser has no private file storage' };
      let dir = await navigator.storage.getDirectory();
      for (const part of path) dir = await dir.getDirectoryHandle(part, { create: true });
      const datFile = await dir.getFileHandle('overlay.dat', { create: true }) as SyncFileHandle;
      const idxFile = await dir.getFileHandle('overlay.idx', { create: true }) as SyncFileHandle;
      if (typeof datFile.createSyncAccessHandle !== 'function') return { overlay: null, note: 'not saved: this browser cannot write files synchronously' };
      dat = await datFile.createSyncAccessHandle();
      idx = await idxFile.createSyncAccessHandle();

      const chunkCount = Math.ceil(manifest.totalSize / manifest.chunkSize);
      const fp = await fingerprint(manifest);
      const header = new Uint8Array(HEADER);
      const view = new DataView(header.buffer);
      const fresh = () => {
        view.setUint32(0, MAGIC, true);
        view.setUint32(4, VERSION, true);
        view.setUint32(8, manifest.chunkSize, true);
        view.setUint32(12, chunkCount, true);
        header.set(fp, 16);
        dat!.truncate(0);
        idx!.truncate(0);
        idx!.write(header, { at: 0 });
        idx!.truncate(HEADER + chunkCount * 4);   // the entries read as zeros
        idx!.flush();
        dat!.flush();
      };

      let note: string;
      const size = idx.getSize();
      const n = size >= HEADER ? idx.read(header, { at: 0 }) : 0;
      const matches = n === HEADER && view.getUint32(0, true) === MAGIC && view.getUint32(4, true) === VERSION &&
        view.getUint32(8, true) === manifest.chunkSize && view.getUint32(12, true) === chunkCount &&
        fp.every((b, i) => header[16 + i] === b) && size === HEADER + chunkCount * 4;
      if (!matches) {
        const had = size > 0;
        fresh();
        note = had ? 'saved changes discarded: the stored disk has changed' : 'saving changes (new)';
      } else {
        note = 'saving changes';
      }

      const slots = new Uint32Array(chunkCount);
      idx.read(slots, { at: HEADER });
      // Drop entries past the end of overlay.dat (cannot normally happen: data is flushed first).
      const datSlots = Math.floor(dat.getSize() / manifest.chunkSize);
      let next = 0, used = 0, dropped = 0;
      for (let i = 0; i < chunkCount; i++) {
        const s = slots[i];
        if (!s) continue;
        if (s > datSlots) { slots[i] = 0; dropped++; continue; }
        used++;
        if (s > next) next = s;
      }
      if (dropped) { idx.write(slots, { at: HEADER }); idx.flush(); }
      if (matches && used) note = `saving changes (${used} chunks, ${(used * manifest.chunkSize / 1048576).toFixed(0)} MB saved)`;
      return { overlay: new DiskOverlay(manifest.chunkSize, dat, idx, slots, next, onError), note };
    } catch (e) {
      dat?.close();
      idx?.close();
      const name = e instanceof DOMException ? e.name : '';
      if (name === 'NoModificationAllowedError' || name === 'InvalidStateError')
        return { overlay: null, note: 'not saved: this VM is open in another tab' };
      return { overlay: null, note: `not saved: ${e instanceof Error ? e.message : String(e)}` };
    }
  }

  /** True when chunk `index` has saved changes. */
  has(index: number): boolean {
    return this.#slots[index] !== 0;
  }

  /** Reads the saved copy of chunk `index` into `out` (chunkSize bytes). */
  read(index: number, out: Uint8Array): boolean {
    if (!this.has(index)) return false;
    try {
      const at = (this.#slots[index] - 1) * this.chunkSize;
      const n = this.#dat.read(out, { at });
      if (n < out.length) out.fill(0, n);
    } catch (e) {
      // Reported, and read as zeros, like a chunk that fails to download (see disk.ts).
      this.#onError(`Could not read saved disk chunk ${index}: ${e instanceof Error ? e.message : String(e)}`);
      out.fill(0);
    }
    return true;
  }

  /**
   * Saves `length` bytes of chunk `index`, starting at `at`. `chunk` is the whole chunk with the
   * write already applied; it is copied whole the first time the chunk is written.
   */
  write(index: number, chunk: Uint8Array, at: number, length: number) {
    if (this.#failed) return;
    try {
      let slot = this.#slots[index];
      if (!slot) {
        slot = this.#nextSlot + 1;
        this.#dat.write(chunk, { at: (slot - 1) * this.chunkSize });
        this.#dat.flush();
        this.#idx.write(new Uint32Array([slot]), { at: HEADER + index * 4 });
        this.#idx.flush();
        this.#slots[index] = slot;
        this.#nextSlot = slot;
        return;
      }
      this.#dat.write(chunk.subarray(at, at + length), { at: (slot - 1) * this.chunkSize + at });
      this.#dirty = true;
      const now = performance.now();
      if (now - this.#lastFlush >= FLUSH_MS) this.flush(now);
    } catch (e) {
      this.#fail(e);
    }
  }

  flush(now = performance.now()) {
    if (!this.#dirty || this.#failed) return;
    this.#lastFlush = now;
    this.#dirty = false;
    try { this.#dat.flush(); } catch (e) { this.#fail(e); }
  }

  /** Chunks with saved changes. */
  get usedChunks(): number {
    return this.#nextSlot;
  }

  close() {
    this.flush();
    try { this.#dat.close(); this.#idx.close(); } catch { /* already closed */ }
  }

  #fail(e: unknown) {
    // Stop saving rather than abort the emulator: the guest keeps running on the in-memory copy, and
    // chunks saved earlier are still read from here.
    this.#failed = true;
    const quota = e instanceof DOMException && e.name === 'QuotaExceededError';
    this.#onError(quota
      ? 'Out of browser storage: disk changes from now on will not be saved.'
      : `Saving disk changes failed, later changes will not be saved: ${e instanceof Error ? e.message : String(e)}`);
  }
}
