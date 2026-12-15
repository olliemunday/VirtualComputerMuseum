// A disk image stored as fixed-size, content-addressed chunks (<chunksUrl>/<hash>.chunk, listed in a
// manifest; empty chunks have no file). Chunks are fetched on first use with synchronous requests,
// which is allowed in a worker, and kept in memory. Same format as Infinite Mac's chunked disks, so
// emulators/mac/vm/rechunk.py can refresh it.
//
// With an overlay (disk-overlay.ts), chunks the guest has written are saved in the browser and read
// from there instead of the server, so changes survive a reload. Without one, writes stay in memory
// and each page load starts from the stored image.
//
// An in-memory disk (`data`: a floppy image the user supplied) reads its chunks from that buffer
// instead of the server; its writes go to the overlay the same way. A blank disk is a manifest whose
// chunks are all '' (empty space), so it reads as zeros until written.
//
// With a chunk store (the chunk worker, chunk-worker.ts, through a mailbox) and `ready` (its byte-per-chunk flags),
// chunks are fetched ahead and read from the store in well under a millisecond: ready() tells an emulator that can
// wait (DingusPPC's ATA disk stays busy) whether a range can be read without a network round trip, asking for what
// is missing; and every chunk read the slow way (a synchronous request) asks for the next READ_AHEAD ones.
import type { DiskManifest } from './shared';
import { CHUNK_READY, CHUNK_WANTED } from './chunk-shared';
import type { DiskOverlay } from './disk-overlay';
import { inflateRaw } from './inflate';

/** Chunks kept of a plain-file disk (256 KB each: 64 MB). */
const RAW_CACHE_CHUNKS = 256;
/** Chunks asked for after one the guest reads (2 MB): guest reads are mostly sequential. */
const READ_AHEAD = 8;
/** How long ready() holds the guest back before reading the slow way anyway (a stalled fetch, the page gone). */
const READY_TIMEOUT_MS = 10_000;

/** The chunk worker, for one disk: a fetched chunk's bytes as served (null if not there), and fetch requests. */
export type ChunkStore = {
  read(index: number): Uint8Array | null;
  /** Fetch these; `urgent`: the guest is waiting on the first. */
  want(chunks: number[], urgent: boolean): void;
  /** The guest read this chunk (the page keeps the order: a disk's hot list). */
  trace(index: number): void;
};

export class ChunkedDisk {
  readonly name: string;
  readonly size: number;
  #manifest: DiskManifest;
  #chunksUrl: string;
  #chunks = new Map<number, Uint8Array>();
  #onError: (message: string) => void;
  #overlay: DiskOverlay | null;
  #data: Uint8Array | null;
  #ready: Uint8Array | null;
  #store: ChunkStore | null;
  #waitingSince = 0;

  constructor(name: string, manifest: DiskManifest, chunksUrl: string, overlay: DiskOverlay | null, onError: (message: string) => void, data?: ArrayBuffer,
    ready?: SharedArrayBuffer, store?: ChunkStore) {
    this.name = name;
    this.size = manifest.totalSize;
    this.#manifest = manifest;
    this.#chunksUrl = chunksUrl.replace(/\/$/, '');
    this.#overlay = overlay;
    this.#onError = onError;
    this.#data = data ? new Uint8Array(data) : null;
    this.#ready = ready && store && !manifest.file && !data ? new Uint8Array(ready) : null;
    this.#store = this.#ready ? store! : null;
  }

  /**
   * Whether bytes offset..offset+length can be read (or written) without waiting on the network. If not, asks the
   * chunk worker for the missing chunks and returns false: the caller tries again shortly. True after READY_TIMEOUT_MS, so
   * a stalled fetch only falls back to the blocking read.
   */
  ready(offset: number, length: number): boolean {
    if (!this.#ready) return true;
    const size = this.#manifest.chunkSize;
    const first = Math.floor(offset / size), last = Math.floor((offset + Math.max(length, 1) - 1) / size);
    let missing = -1;
    for (let i = first; i <= last; i++) {
      if (this.#fetched(i)) continue;
      if (missing < 0) missing = i;
      if (Atomics.load(this.#ready, i) === 0) { this.#ask(i, true); break; }
    }
    if (missing < 0) { this.#waitingSince = 0; return true; }
    const now = performance.now();
    if (!this.#waitingSince) this.#waitingSince = now;
    if (now - this.#waitingSince < READY_TIMEOUT_MS) return false;
    this.#waitingSince = 0;
    return true;
  }

  /** Whether chunk i needs no network: held, saved in the overlay, empty, past the end, or fetched by the chunk worker. */
  #fetched(i: number): boolean {
    return this.#chunks.has(i) || !this.#manifest.chunks[i] || i * this.#manifest.chunkSize >= this.size
      || !!this.#overlay?.has(i) || Atomics.load(this.#ready!, i) === CHUNK_READY;
  }

  /** Asks the store for chunk `from` and the READ_AHEAD after it that it has not been asked for. */
  #ask(from: number, urgent: boolean) {
    const chunks: number[] = [];
    for (let i = from; i < from + READ_AHEAD + 1 && i < this.#manifest.chunks.length; i++) {
      if (this.#fetched(i) || Atomics.load(this.#ready!, i) !== 0) continue;
      Atomics.store(this.#ready!, i, CHUNK_WANTED);
      chunks.push(i);
    }
    if (chunks.length) this.#store!.want(chunks, urgent && chunks[0] === from);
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
    let done = 0;
    this.#forEachChunk(offset, length, (chunk, at, n, index) => {
      chunk.set(data.subarray(done, done + n), at);
      this.#overlay?.write(index, chunk, at, n);
      done += n;
    });
    return done;
  }

  /** Makes saved changes durable (the overlay also does this by itself about once a second). */
  flush() {
    this.#overlay?.flush();
  }

  #forEachChunk(offset: number, length: number, fn: (chunk: Uint8Array, at: number, n: number, index: number) => void) {
    const size = this.#manifest.chunkSize;
    while (length > 0) {
      const index = Math.floor(offset / size);
      const at = offset - index * size;
      const n = Math.min(size - at, length);
      fn(this.#chunk(index), at, n, index);
      offset += n;
      length -= n;
    }
  }

  #chunk(index: number): Uint8Array {
    let chunk = this.#chunks.get(index);
    if (chunk && this.#manifest.file) {
      // Most recently used last (a Map keeps insertion order).
      this.#chunks.delete(index);
      this.#chunks.set(index, chunk);
    }
    if (!chunk) {
      chunk = this.#load(index);
      this.#chunks.set(index, chunk);
      // A plain-file disk (a CD image) may be far bigger than memory: keep only the last RAW_CACHE_CHUNKS.
      if (this.#manifest.file && this.#chunks.size > RAW_CACHE_CHUNKS)
        this.#chunks.delete(this.#chunks.keys().next().value as number);
    }
    return chunk;
  }

  #load(index: number): Uint8Array {
    const size = this.#manifest.chunkSize;
    if (this.#overlay?.has(index)) {
      const saved = new Uint8Array(size);
      this.#overlay.read(index, saved);
      return saved;
    }
    if (index * size >= this.size) return new Uint8Array(size);   // past the end
    if (this.#data) {
      // In memory (its manifest's chunk entries are a content digest, never fetched).
      const chunk = new Uint8Array(size);   // the last chunk may be short: zero-padded
      chunk.set(this.#data.subarray(index * size, Math.min(this.#data.length, (index + 1) * size)));
      return chunk;
    }
    const file = this.#manifest.file;
    const hash = this.#manifest.chunks[index];
    if (!file && !hash) return new Uint8Array(size);   // empty space
    if (this.#ready) {
      this.#store!.trace(index);
      if (Atomics.load(this.#ready, index) === CHUNK_READY) {
        const bytes = this.#store!.read(index);
        if (bytes) return this.#decode(bytes, size);
      } else {
        // Read the slow way (the emulator did not wait): have what follows fetched meanwhile.
        Atomics.store(this.#ready, index, CHUNK_READY);
        this.#ask(index + 1, false);
      }
    }
    const url = file ? `${this.#chunksUrl}/${encodeURIComponent(file)}` : `${this.#chunksUrl}/${hash}.chunk`;
    try {
      const xhr = new XMLHttpRequest();
      xhr.responseType = 'arraybuffer';
      xhr.open('GET', url, false);
      if (file) xhr.setRequestHeader('Range', `bytes=${index * size}-${Math.min(this.size, (index + 1) * size) - 1}`);
      xhr.send();
      if (xhr.status !== (file ? 206 : 200)) throw new Error(`HTTP ${xhr.status}`);
      return file ? this.#pad(new Uint8Array(xhr.response as ArrayBuffer), size) : this.#decode(new Uint8Array(xhr.response as ArrayBuffer), size);
    } catch (e) {
      // Reported, and read as zeros: throwing here would abort the emulator mid-instruction.
      this.#onError(`Could not load disk chunk ${url}: ${e instanceof Error ? e.message : e}`);
      return new Uint8Array(size);
    }
  }

  /** A chunk as served: raw-DEFLATE when the manifest says so (the web build), else raw. Always a fresh copy. */
  #decode(bytes: Uint8Array, size: number): Uint8Array {
    if (this.#manifest.encoding !== 'deflate-raw') return this.#pad(bytes.slice(), size);
    const chunk = new Uint8Array(size);   // a short last chunk inflates short: the rest stays zero
    inflateRaw(bytes, chunk);
    return chunk;
  }

  #pad(data: Uint8Array, size: number): Uint8Array {
    if (data.length === size) return data;
    const padded = new Uint8Array(size);   // the last chunk of an image may be short
    padded.set(data.subarray(0, size));
    return padded;
  }
}
