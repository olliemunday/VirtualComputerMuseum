// Memory shared between the page and the emulator worker (SharedArrayBuffers), and the messages
// the worker sends back. The emulator's JS glue reads input by these names
// (workerApi.InputBufferAddresses.*; see dingusppc/core/hostevents_js.cpp), so they must not change.

/** Index (in 32-bit words) of each field in the input buffer. */
export const InputAddr = {
  globalLockAddr: 0,
  mousePositionFlagAddr: 1,
  mousePositionXAddr: 2,
  mousePositionYAddr: 3,
  mouseButtonStateAddr: 4,
  keyEventFlagAddr: 5,
  keyCodeAddr: 6,
  keyStateAddr: 7,
  audioContextRunningFlagAddr: 10,
  /** Snow: the page sets the flag to apply `speed` (-2 accurate ... see Snow's --help), the emulator clears it on release. */
  speedFlagAddr: 11,
  speedAddr: 12,
  mouseDeltaXAddr: 13,
  mouseDeltaYAddr: 14,
  keyModifiersAddr: 15,
  mouseButton2StateAddr: 16,
  /** The middle button (mouseButton(.., 1)); only Arculator reads it, as Adjust. */
  mouseButton3StateAddr: 17,
  pausedAddr: 19,
  /** The page asks the CD/DVD drive to move its tray: 1 eject button, 2 close (worker.ts consumeCdromTrayAction). */
  cdromTrayActionAddr: 20,
  /** Snow draws a frame only when the page has asked (1); Infinite Mac uses word 20 for this, but here 20 is the tray (worker.ts consumeFrameRequest). */
  frameRequestFlagAddr: 21,
  /** The page pressed the machine's reset button (1); the emulator takes it once (worker.ts consumeReset). SwanStation only. */
  resetAddr: 22,
  /** A floppy swap the page asked for, one packed word (packFloppyAction); the emulator takes it once (worker.ts consumeFloppyAction). 86Box only. */
  floppyActionAddr: 23,
  /** The floppy drives' state, written by the emulator when it changes (see floppyStatusOf). 86Box only. */
  floppyStatusAddr: 24,
  /** A media command (packMediaAction), taken once by the emulator. Reserved for the media library (docs/media-plan.md). */
  mediaActionAddr: 26,
  /** Media slot state, 8 bits per slot (MediaStatus), words 27..28: slot i in word 27 + (i >> 2). Written by the emulator. */
  mediaStatusAddr: 27,
} as const;

/** Values of the action field of InputAddr.mediaActionAddr. */
export const MediaAction = { INSERT: 1, EJECT: 2, TRAY_OPEN: 3, TRAY_CLOSE: 4 } as const;
/** Bits of a slot's byte in the media status words. */
export const MediaStatus = { PRESENT: 1, BUSY: 2, TRAY_OPEN: 4, LOCKED: 8 } as const;
export const MEDIA_STATUS_WORDS = 2;
export const MEDIA_MAX_SLOTS = MEDIA_STATUS_WORDS * 4;

export type MediaActionWord = { action: number; slot: number; drive: number; kind: number; entry: number; readOnly: boolean };

/**
 * One word: bits 0-7 media table entry + 1 (0: none), 8-11 action, 12-15 the emulator's drive number,
 * 16-19 slot index (WorkerConfig.media.slots), 20-27 kind code (media/kinds.ts), bit 28 read-only.
 */
export function packMediaAction(a: MediaActionWord): number {
  return ((a.entry + 1) & 0xff) | ((a.action & 0xf) << 8) | ((a.drive & 0xf) << 12) | ((a.slot & 0xf) << 16) |
    ((a.kind & 0xff) << 20) | (a.readOnly ? 1 << 28 : 0);
}
export function unpackMediaAction(w: number): MediaActionWord {
  return { entry: (w & 0xff) - 1, action: (w >>> 8) & 0xf, drive: (w >>> 12) & 0xf, slot: (w >>> 16) & 0xf, kind: (w >>> 20) & 0xff, readOnly: ((w >>> 28) & 1) !== 0 };
}
/** Slot `slot`'s status bits (MediaStatus) from the input buffer. */
export function mediaStatusOf(input: Int32Array, slot: number): number {
  return (input[InputAddr.mediaStatusAddr + (slot >> 2)] >>> ((slot & 3) * 8)) & 0xff;
}
/** Sets slot `slot`'s status bits in the input buffer (emulator side). */
export function setMediaStatus(input: Int32Array, slot: number, bits: number) {
  const addr = InputAddr.mediaStatusAddr + (slot >> 2), shift = (slot & 3) * 8;
  for (;;) {
    const old = Atomics.load(input, addr);
    const next = (old & ~(0xff << shift)) | ((bits & 0xff) << shift);
    if (Atomics.compareExchange(input, addr, old, next) === old) return;
  }
}

/**
 * The media table: an append-only SharedArrayBuffer of MEDIA_TABLE_ENTRIES entries. The page writes an entry, then
 * the action word naming it; entries never move. Entry (little-endian): u32 io handle + 1 (0: empty), u32 flags
 * (bit 0 writable), u32 kind code, u32 file count, then per file u32 size low, u32 size high, u16 name length,
 * UTF-8 name, padded to 4 bytes; then u16 length + UTF-8 item id (optional). files[0] is the one the emulator opens.
 */
export const MEDIA_TABLE_ENTRIES = 64;
export const MEDIA_TABLE_ENTRY_BYTES = 2048;
export type MediaTableEntry = { handle: number; writable: boolean; kind: number; files: { name: string; size: number }[]; id?: string };

/** The name a media file has in the worker's disk list: folder-like prefix (a cue's track names resolve), extension last. */
export function mediaDiskName(e: Pick<MediaTableEntry, 'id' | 'handle'>, file: number, name: string): string {
  return `m-${e.id || `h${e.handle}`}-${file}/${name}`;
}

export function writeMediaEntry(table: SharedArrayBuffer | ArrayBuffer, index: number, e: MediaTableEntry) {
  if (index < 0 || index >= MEDIA_TABLE_ENTRIES) throw new Error(`media table index ${index} out of range`);
  const bytes = new Uint8Array(MEDIA_TABLE_ENTRY_BYTES);
  const view = new DataView(bytes.buffer);
  const enc = new TextEncoder();
  view.setUint32(0, e.handle + 1, true);
  view.setUint32(4, e.writable ? 1 : 0, true);
  view.setUint32(8, e.kind, true);
  view.setUint32(12, e.files.length, true);
  let at = 16;
  for (const f of e.files) {
    const name = enc.encode(f.name);
    const need = 10 + name.length;
    if (name.length > 0xffff || at + need > MEDIA_TABLE_ENTRY_BYTES)
      throw new Error(`media table entry too big (${e.files.length} files; ${MEDIA_TABLE_ENTRY_BYTES} bytes max)`);
    view.setUint32(at, f.size % 0x100000000, true);
    view.setUint32(at + 4, Math.floor(f.size / 0x100000000), true);
    view.setUint16(at + 8, name.length, true);
    bytes.set(name, at + 10);
    at = (at + need + 3) & ~3;
  }
  const id = enc.encode(e.id ?? '');
  if (at + 2 + id.length > MEDIA_TABLE_ENTRY_BYTES) throw new Error('media table entry too big (id)');
  view.setUint16(at, id.length, true);
  bytes.set(id, at + 2);
  new Uint8Array(table, index * MEDIA_TABLE_ENTRY_BYTES, MEDIA_TABLE_ENTRY_BYTES).set(bytes);
}

export function readMediaEntry(table: SharedArrayBuffer | ArrayBuffer, index: number): MediaTableEntry | null {
  if (index < 0 || index >= MEDIA_TABLE_ENTRIES) return null;
  // Copied out first: TextDecoder refuses views of shared memory.
  const bytes = new Uint8Array(table, index * MEDIA_TABLE_ENTRY_BYTES, MEDIA_TABLE_ENTRY_BYTES).slice();
  const view = new DataView(bytes.buffer);
  const handle = view.getUint32(0, true);
  if (!handle) return null;
  const dec = new TextDecoder();
  const files: { name: string; size: number }[] = [];
  let at = 16;
  for (let i = 0, n = view.getUint32(12, true); i < n && at + 10 <= bytes.length; i++) {
    const size = view.getUint32(at, true) + view.getUint32(at + 4, true) * 0x100000000;
    const len = view.getUint16(at + 8, true);
    files.push({ name: dec.decode(bytes.subarray(at + 10, at + 10 + len)), size });
    at = (at + 10 + len + 3) & ~3;
  }
  const e: MediaTableEntry = { handle: handle - 1, writable: (view.getUint32(4, true) & 1) !== 0, kind: view.getUint32(8, true), files };
  const idLen = at + 2 <= bytes.length ? view.getUint16(at, true) : 0;
  if (idLen) e.id = dec.decode(bytes.subarray(at + 2, at + 2 + idLen));
  return e;
}

/** Values of InputAddr.cdromTrayActionAddr (the emulator reads them in core/hostevents_js.cpp). */
export const CdromTrayAction = { NONE: 0, EJECT_BUTTON: 1, CLOSE: 2 } as const;

/** Floppy actions (InputAddr.floppyActionAddr; external-sources/86Box/src/wasm/host_js.c reads them). */
export const FloppyAction = { INSERT: 1, EJECT: 2 } as const;

/**
 * One word: bits 0-15 the disk's index + 1 in the worker's disk list (0 for eject), bits 16-23 the drive
 * (0 = A:), bits 24-27 the action, bit 28 write-protected. One word, so it is taken whole with one exchange.
 */
export function packFloppyAction(action: number, drive: number, diskIndex = -1, readOnly = false): number {
  return ((diskIndex + 1) & 0xffff) | ((drive & 0xff) << 16) | ((action & 0xf) << 24) | (readOnly ? 1 << 28 : 0);
}

/** InputAddr.floppyStatusAddr: for drive i, bit 2i is the motor (its LED), bit 2i+1 a disk is in. */
export function floppyStatusOf(word: number, drive: number): { motor: boolean; present: boolean } {
  return { motor: ((word >>> (drive * 2)) & 1) !== 0, present: ((word >>> (drive * 2 + 1)) & 1) !== 0 };
}

/** Chunk size of the disks the page makes up itself (blank and in-memory), the same as the packaged disks'. */
export const DEFAULT_CHUNK_SIZE = 262144;

export const INPUT_BUFFER_WORDS = 32;

/** Who may touch the input buffer: the page writes events, then hands it to the emulator, and back. */
export const Lock = {
  READY_FOR_PAGE: 0,
  PAGE_LOCK: 1,
  READY_FOR_EMULATOR: 2,
  EMULATOR_LOCK: 3,
} as const;

/** Largest screen the shared screen buffer holds (RGBA). */
export const MAX_SCREEN = { width: 1600, height: 1200 };

/**
 * A chunked disk. With `file`, the image is one plain file next to the manifest (under the disk's chunks URL),
 * read in chunkSize pieces with HTTP Range requests: no copy of a big read-only image is needed (it can be a
 * symlink), and `chunks` is unused. Such a disk is read-only and its chunks are cached LRU, not all kept.
 * With `encoding: 'deflate-raw'`, each <hash>.chunk file is raw-DEFLATE compressed (the web build, deploy/build-site.py).
 */
export type DiskManifest = { name: string; totalSize: number; chunkSize: number; chunks: string[]; file?: string; encoding?: 'deflate-raw' };

export type WorkerDisk = {
  name: string;
  manifest: DiskManifest;
  chunksUrl: string;
  /** Names the folder of its saved changes (disk-overlay.ts): the disk's storageKey, else the VM's. */
  storageKey: string;
  /** The whole image, held in memory (a floppy image the user supplied): read from here, not from chunksUrl. */
  data?: ArrayBuffer;
  /** Kept as a file in the desktop app's data folder (native-disk.ts): the file's URL and the server's token. */
  native?: { url: string; token: string };
  /** A byte per chunk shared with the chunk worker (chunk-worker.ts): asked for / fetched. Server-chunked disks only. */
  ready?: SharedArrayBuffer;
};

export type WorkerConfig = {
  emulator: string;
  /** The mailbox to the chunk worker (chunk-worker.ts), when a disk has `ready` flags; its handle = the disk's index. */
  chunkMailbox?: SharedArrayBuffer;
  /** VmDefinition.id. */
  vmId: string;
  /** Names the folder of the saved files (saved-files.ts): VmDefinition.savedFilesKey ?? storageKey ?? id. */
  savedFilesKey: string;
  /** Save disk writes in the browser (true), or keep them in memory only. */
  saveDisks: boolean;
  wasm: ArrayBuffer;
  args: string[];
  /** Files written to the emulator's working directory before it starts (ROMs, NVRAM...). */
  files: Record<string, ArrayBuffer>;
  /** Files (or folders, ending in '/') the emulator rewrites that are kept in the browser (saved-files.ts). */
  savedFiles: string[];
  disks: WorkerDisk[];
  input: SharedArrayBuffer;
  /** RGBA pixels; word 0 of `screenInfo` holds the byte length of the current frame. */
  screen: SharedArrayBuffer;
  screenInfo: SharedArrayBuffer;
  audio: SharedArrayBuffer;
  /** The media library's channels (docs/media-plan.md). Absent for VMs without media slots. */
  media?: WorkerMedia;
  /** Sockets for the emulated modem, kept by the desktop app's server (native-net.ts): its /native/net URL and token. */
  net?: { url: string; token: string };
};

/** One logical media slot as the worker sees it (media/types.ts SlotSpec, with kind codes). */
export type WorkerMediaSlot = { id: string; accepts: number[]; drive: number };
export type WorkerMedia = {
  /** Mailbox to the media I/O worker (media/mailbox.ts). */
  mailbox: SharedArrayBuffer;
  /** The media table (writeMediaEntry). */
  table: SharedArrayBuffer;
  slots: WorkerMediaSlot[];
  /** Media in a slot at power on: slot id and media table entry. */
  boot?: { slot: string; entry: number }[];
};

export type BlitRect = { top: number; left: number; bottom: number; right: number };

export type WorkerMessage =
  | { type: 'video_open'; width: number; height: number }
  | { type: 'blit'; rect?: BlitRect }
  /** A whole frame drawn on the GPU in the worker (Flycast's WebGL2 canvas), transferred: no pixels pass the CPU. */
  | { type: 'bitmap'; bitmap: ImageBitmap }
  | { type: 'audio_open'; sampleRate: number; sampleSize: number; channels: number }
  /** The drive's tray opened or closed (the guest ejected, or the eject button was pressed). */
  | { type: 'cdrom_tray'; open: boolean }
  /** Whether the disk's changes are being saved, and why not (disk-overlay.ts). */
  | { type: 'disk_status'; name: string; saving: boolean; note: string }
  /** The floppy drives' state changed (86Box): the InputAddr.floppyStatusAddr word. */
  | { type: 'floppy'; status: number }
  /** Emulator speed in percent of real time (86Box, about once a second). */
  | { type: 'speed'; percent: number }
  /** A startup step or a warning worth showing in the diagnostics (the emulator's own log stays in the console). */
  | { type: 'note'; text: string }
  /** The emulator's main() is about to run (startup reached the program itself). */
  | { type: 'main' }
  /** Files under a folder of the emulator's file system that changed since it last said (the PSP's NAND, kept by the page). */
  | { type: 'files'; files: { path: string; data: ArrayBuffer }[] }
  /** A media slot's state changed (InputAddr.mediaStatusAddr bits, decoded). */
  | { type: 'media'; slot: string; present: boolean; trayOpen: boolean; locked: boolean; busy: boolean }
  /** The emulator refused media put in a slot (wrong format, no drive, a disc already in): the page pops it out. */
  | { type: 'media_rejected'; slot: string; reason: string; entry?: number }
  /** The media left the drive (the guest ejected it, the eject button, or a swap): `entry` is its media table entry. */
  | { type: 'media_ejected'; slot: string; entry?: number }
  /** The guest read chunk `index` of disk `disk` (WorkerConfig.disks index) from the server: a disk's hot list. */
  | { type: 'chunk_trace'; disk: number; index: number }
  | { type: 'error'; error: string }
  | { type: 'exit'; status: number };
