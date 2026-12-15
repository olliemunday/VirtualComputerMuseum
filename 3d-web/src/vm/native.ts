// Native emulator backends, present only inside the desktop app (3d-web/desktop): its preload puts
// window.computeumNative on the page. A machine that has a native backend runs it there; on the website the same
// code finds no bridge and the machine falls back to its wasm VM, or is only shown. Protocol between the app and
// the native process: docs/native-app-protocol.md.

export type NativeFrame = { width: number; height: number; seq: number; data: Uint8Array };
export type NativeVm = {
  onFrame(cb: (frame: NativeFrame) => void): void;
  /** `message`: the process's last stderr line, when it exited with an error code. */
  onExit(cb: (exit: { code: number | null; signal?: string | null; error?: string; message?: string }) => void): void;
  onLog(cb: (line: string) => void): void;
  /** phase 0 begin, 1 move, 2 end; x, y 0..32767 across the panel. */
  touch(phase: 0 | 1 | 2, x: number, y: number): void;
  /** A button by the emulator's own number, down or up. */
  button(id: number, down: boolean): void;
  /** PS2: a pad's whole state. `buttons` DualShock 2 bits, 1 = pressed (PAD_* below); `sticks` LX | LY << 8 | RX << 16 | RY << 24, 0x80 centre. */
  pad(port: 0 | 1, buttons: number, sticks: number): void;
  /** PS2: NATIVE_RESET or NATIVE_EJECT. */
  command(id: number): void;
  /** PS2: sound, interleaved signed 16-bit little-endian PCM. */
  onAudio(cb: (chunk: { sampleRate: number; channels: number; pcm: ArrayBuffer }) => void): void;
  stop(): void;
};
/** PAD button bits (docs/native-app-protocol.md, DualShock 2 order). */
export const PAD = {
  select: 1 << 0, l3: 1 << 1, r3: 1 << 2, start: 1 << 3, up: 1 << 4, right: 1 << 5, down: 1 << 6, left: 1 << 7,
  l2: 1 << 8, r2: 1 << 9, l1: 1 << 10, r1: 1 << 11, triangle: 1 << 12, circle: 1 << 13, cross: 1 << 14, square: 1 << 15,
} as const;
export const NATIVE_RESET = 1, NATIVE_EJECT = 2;
type Bridge = {
  /** Erases a PC's disk files in the app's data folder (disks/<buildId>/). */
  deleteDisks(buildId: string): Promise<void>;
  /** Makes a sparse disk image media/<itemId>/<name>.img; resolves to its path under media/. */
  createHdd(itemId: string, name: string, bytes: number): Promise<string>;
  /** Erases media/<itemId>/ (a library item's files made by the app). */
  deleteMedia(itemId: string): Promise<void>;
  /** Downloads (and unpacks) a remote image into media/<itemId>/<name>; resolves to its path under media/. Progress is bytes of `total`, phase 'download' or 'unpack'. */
  fetchMedia(itemId: string, spec: { url: string; size: number; hash?: string; member?: string; name: string; unpackedSize?: number }, onProgress?: (p: { phase: 'download' | 'unpack'; done: number; total: number }) => void): Promise<string>;
  /** Whether a remote image is already on disk. */
  mediaReady(itemId: string, spec: { name: string; size: number; member?: string; unpackedSize?: number }): Promise<boolean>;
  /** Deletes downloaded images (media/<itemId>/ each) and the shared archives of `urls`. */
  deleteDownloads(itemIds: string[], urls: string[]): Promise<void>;
  info: { platform: string; arch: string; electron: string; native: string[]; mock: boolean; store: { root: string; token: string } };
  startVm(id: string, opts?: Record<string, unknown>): NativeVm;
};
declare global {
  interface Window { computeumNative?: Bridge }
}

const bridge = (): Bridge | undefined => (typeof window !== 'undefined' ? window.computeumNative : undefined);

/** True inside the desktop app when it can run the native backend `id` (its binary is installed). */
export function hasNative(id: string): boolean {
  return !!bridge()?.info.native.includes(id);
}

/** Starts the native backend `id`; null where there is none (the website). */
export function startNative(id: string, opts?: Record<string, unknown>): NativeVm | null {
  const b = bridge();
  return b && b.info.native.includes(id) ? b.startVm(id, opts) : null;
}
/** The desktop app's data folder (PC disks, media; docs/native-storage.md): its path and the token for the server's /native/ route. */
export function nativeStore(): { root: string; token: string } | null {
  return bridge()?.info.store ?? null;
}
/** Creates a blank disk image in the app's media folder; null on the website. */
export async function createNativeHdd(itemId: string, name: string, bytes: number): Promise<string | null> {
  return (await bridge()?.createHdd(itemId, name, bytes)) ?? null;
}
export async function deleteNativeMedia(itemId: string): Promise<void> {
  await bridge()?.deleteMedia(itemId);
}
/** Downloads a package's remote image in the desktop app; null on the website. */
export async function fetchNativeMedia(...args: Parameters<Bridge['fetchMedia']>): Promise<string | null> {
  return (await bridge()?.fetchMedia(...args)) ?? null;
}
/** True when the remote image is on disk already; false on the website. */
export async function nativeMediaReady(...args: Parameters<Bridge['mediaReady']>): Promise<boolean> {
  return (await bridge()?.mediaReady(...args)) ?? false;
}
export async function deleteNativeDownloads(itemIds: string[], urls: string[]): Promise<void> {
  await bridge()?.deleteDownloads(itemIds, urls);
}
/** Erases the disk files of one PC (its buildId) from the app's data folder. Does nothing on the website. */
export async function deleteNativeDisks(buildId: string): Promise<void> {
  await bridge()?.deleteDisks(buildId);
}
