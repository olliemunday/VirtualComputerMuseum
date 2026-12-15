// A media file as a disk in the emulator worker: the same read/write/flush/size as ChunkedDisk (vm/disk.ts), with
// chunks fetched from the media I/O worker through the mailbox. LRU of chunks; a floppy is held whole. A request
// that times out or fails reads as zeros and is reported once, as ChunkedDisk does for HTTP errors.
import { MailboxClient } from './mailbox';
import { MEDIA_CHUNK, MediaError, MediaOp } from './types';

/** Chunks kept of a big image (256 KB each: 16 MB). */
export const MEDIA_CACHE_CHUNKS = 64;
/** Images up to this size are held whole once read. */
const WHOLE_LIMIT = 4 * 1048576;

export class MediaDisk {
  readonly name: string;
  readonly size: number;
  readonly writable: boolean;
  #mb: MailboxClient;
  #handle: number;
  #file: number;
  #chunks = new Map<number, Uint8Array>();
  #limit: number;
  #onError: (message: string) => void;
  #reported = false;

  constructor(name: string, mb: MailboxClient, handle: number, file: number, size: number, writable: boolean,
    onError: (message: string) => void, cacheChunks = MEDIA_CACHE_CHUNKS) {
    this.name = name;
    this.#mb = mb;
    this.#handle = handle;
    this.#file = file;
    this.size = size;
    this.writable = writable;
    this.#onError = onError;
    this.#limit = size <= WHOLE_LIMIT ? Infinity : cacheChunks;
  }

  read(out: Uint8Array, offset: number, length: number): number {
    let done = 0;
    this.#forEachChunk(offset, length, (chunk, at, n) => {
      out.set(chunk.subarray(at, at + n), done);
      done += n;
    });
    return done;
  }

  write(data: Uint8Array, offset: number, length: number): number {
    if (!this.writable) return 0;
    let done = 0;
    this.#forEachChunk(offset, length, (chunk, at, n, index) => {
      const piece = data.subarray(done, done + n);
      chunk.set(piece, at);   // the cached copy first, so later reads see the write
      const r = this.#mb.call(MediaOp.WRITE, this.#handle, this.#file, index * MEDIA_CHUNK + at, n, piece);
      if (r.status < 0) this.#report(`Could not save a write to ${this.name}: ${errorText(r.status)}`);
      done += n;
    });
    return done;
  }

  flush() {
    if (!this.writable) return;
    const r = this.#mb.call(MediaOp.FLUSH, this.#handle, this.#file, 0, 0);
    if (r.status < 0) this.#report(`Could not flush ${this.name}: ${errorText(r.status)}`);
  }

  #forEachChunk(offset: number, length: number, fn: (chunk: Uint8Array, at: number, n: number, index: number) => void) {
    length = Math.max(0, Math.min(length, this.size - offset));
    while (length > 0) {
      const index = Math.floor(offset / MEDIA_CHUNK);
      const at = offset - index * MEDIA_CHUNK;
      const n = Math.min(MEDIA_CHUNK - at, length);
      fn(this.#chunk(index), at, n, index);
      offset += n;
      length -= n;
    }
  }

  #chunk(index: number): Uint8Array {
    let chunk = this.#chunks.get(index);
    if (chunk) {
      this.#chunks.delete(index);   // most recently used last
      this.#chunks.set(index, chunk);
      return chunk;
    }
    chunk = new Uint8Array(MEDIA_CHUNK);
    const want = Math.min(MEDIA_CHUNK, this.size - index * MEDIA_CHUNK);
    const r = this.#mb.call(MediaOp.READ, this.#handle, this.#file, index * MEDIA_CHUNK, want);
    if (r.status >= 0) chunk.set(r.data.subarray(0, Math.min(r.status, want)));
    else {
      this.#report(r.status === MediaError.TIMEOUT ? `Media not answering (${this.name}): reading zeros` : `Could not read ${this.name}: ${errorText(r.status)}`);
      return chunk;   // not cached: a later read tries again
    }
    this.#chunks.set(index, chunk);
    if (this.#chunks.size > this.#limit) this.#chunks.delete(this.#chunks.keys().next().value as number);
    return chunk;
  }

  #report(message: string) {
    if (this.#reported) return;
    this.#reported = true;
    this.#onError(message);
  }
}

export function errorText(status: number): string {
  switch (status) {
    case MediaError.BAD_HANDLE: return 'not open';
    case MediaError.PERMISSION: return 'access to the file was not granted';
    case MediaError.READ_ONLY: return 'read-only';
    case MediaError.TIMEOUT: return 'timed out';
    case MediaError.BAD_OP: return 'bad request';
    default: return 'read error';
  }
}
