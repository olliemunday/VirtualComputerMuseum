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
} as const;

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
 */
export type DiskManifest = { name: string; totalSize: number; chunkSize: number; chunks: string[]; file?: string };

export type WorkerDisk = {
  name: string;
  manifest: DiskManifest;
  chunksUrl: string;
  /** Names the folder of its saved changes (disk-overlay.ts): the disk's storageKey, else the VM's. */
  storageKey: string;
  /** The whole image, held in memory (a floppy image the user supplied): read from here, not from chunksUrl. */
  data?: ArrayBuffer;
};

export type WorkerConfig = {
  emulator: string;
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
  | { type: 'error'; error: string }
  | { type: 'exit'; status: number };
