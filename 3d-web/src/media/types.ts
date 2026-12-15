// Media library types and the mailbox protocol constants (docs/media-plan.md). No DOM, no three.

/** A key of the kinds registry (kinds.ts): 'floppy-3.5', 'floppy-5.25', 'cd', 'dvd', 'cassette', 'hdd' today. */
export type MediaKind = string;

/** Where a file's bytes are. Linked files are the user's own (File System Access handle), never written. */
export type MediaSource =
  | { type: 'handle'; handle: FileSystemFileHandle }
  /** Bytes kept in IndexedDB (floppies migrated from the old computeum-floppies library). */
  | { type: 'blob'; blob: Blob }
  /** A raw file the desktop app keeps under its data folder's media/ (path relative to media/); written in place by a PC. */
  | { type: 'native'; path: string }
  /** A stored member of a .cpkg: bytes [offset, offset+size) of the package file, read in place (src/package). */
  | { type: 'package'; handle: FileSystemFileHandle; offset: number; size: number; packageId: string }
  /** Desktop app only: downloaded on first use (Internet Archive etc.), unzipped/un7zipped if needed, kept as media/<itemId>/<name>. */
  | { type: 'remote'; url: string; size: number; hash?: string; member?: string; name: string }
  /** Runtime only, never stored: a file the app's server serves (made from 'remote' once it is on disk); the token goes in X-Computeum-Token. */
  | { type: 'fetch'; url: string; token: string };

export interface MediaFile {
  /** Original file name, extension kept ("Game (Track 2).bin"): loaders pick by extension, cues name tracks. */
  name: string;
  size: number;
  /** The file's lastModified at import; the overlay fingerprint uses it. */
  lastModified?: number;
  source: MediaSource;
}

export interface MediaLook {
  shell?: string;
  label?: string;
  labelText?: string;
  disc?: 'silver' | 'gold' | 'black';
}

export interface MediaItem {
  /** Random, stable forever: scene items, slot state and overlays point at it. */
  id: string;
  /** For dedupe only (not filled in phase 1). */
  contentHash?: string;
  name: string;
  kind: MediaKind;
  /** The main file's format: 'img', 'iso', 'cue', 'gdi', 'woz', 'wav'... */
  format: string;
  /** files[0] is the one the emulator is told to open (the .cue, the .img). */
  files: MediaFile[];
  writable: boolean;
  look: MediaLook;
  added: number;
  version: 1;
  /** Name of the package this item came from (src/package), shown as a tag in the library. */
  from?: string;
  /**
   * One object's own copy of a package disk (src/package/media.ts): the id of the package's template item, whose files
   * it reads (bytes are never copied; `files` is filled in from the template by library.get/list and never stored).
   * Its saved changes, name and look are its own.
   */
  base?: string;
  /** Migrated floppy: its changes stay in the old overlay, vm-disks/floppy-<id>/fd-<id>.img/. */
  legacyOverlay?: boolean;
  /** Hard disk made by the app: its CHS geometry (86Box needs it; size = C*H*S*512 exactly). */
  geometry?: { cylinders: number; heads: number; sectors: number };
}

/** Logical slot, on the VM side (VmDefinition.slots, or generated for the custom PC). */
export interface SlotSpec {
  id: string;
  accepts: MediaKind[];
  drive: number;
  label: string;
  /** Insert while running works for this emulator (else only at power on). */
  hot: boolean;
}

/** Per-item access to its linked files: 'stored' when nothing is linked. */
export type MediaPermission = 'granted' | 'prompt' | 'denied' | 'stored' | 'missing';

// ---- Mailbox (emulator worker <-> media I/O worker), see mailbox.ts ---------------------------------------------

/** Int32 word indices of the mailbox header. */
export const MB = {
  LOCK: 0,
  /** Request sequence: the client bumps it to post a request (the server waits on it). */
  REQ: 1,
  OP: 2,
  HANDLE: 3,
  FILE: 4,
  OFF_LO: 5,
  OFF_HI: 6,
  LEN: 7,
  /** Bytes done (>= 0) or a MediaError. */
  STATUS: 8,
  /** Sequence of the request answered: the client waits until it equals its own. */
  RESP: 9,
  /** 64-bit result (SIZE). */
  RES_LO: 10,
  RES_HI: 11,
} as const;
export const MB_HEADER_BYTES = 64;
export const MB_DATA_BYTES = 1 << 20;

export const MediaOp = { READ: 1, WRITE: 2, FLUSH: 3, SIZE: 4 } as const;
export const MediaError = { BAD_HANDLE: -1, IO: -2, PERMISSION: -3, READ_ONLY: -4, TIMEOUT: -5, BAD_OP: -6 } as const;

/** Chunk size of media reads (the same as ChunkedDisk's DEFAULT_CHUNK_SIZE). */
export const MEDIA_CHUNK = 262144;
