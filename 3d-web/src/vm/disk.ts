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
import type { DiskManifest } from './shared';
import type { DiskOverlay } from './disk-overlay';

/** Chunks kept of a plain-file disk (256 KB each: 64 MB). */
const RAW_CACHE_CHUNKS = 256;

export class ChunkedDisk {
  readonly name: string;
  readonly size: number;
  #manifest: DiskManifest;
  #chunksUrl: string;
  #chunks = new Map<number, Uint8Array>();
  #onError: (message: string) => void;
  #overlay: DiskOverlay | null;
  #data: Uint8Array | null;

  constructor(name: string, manifest: DiskManifest, chunksUrl: string, overlay: DiskOverlay | null, onError: (message: string) => void, data?: ArrayBuffer) {
    this.name = name;
    this.size = manifest.totalSize;
    this.#manifest = manifest;
    this.#chunksUrl = chunksUrl.replace(/\/$/, '');
    this.#overlay = overlay;
    this.#onError = onError;
    this.#data = data ? new Uint8Array(data) : null;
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
    const url = file ? `${this.#chunksUrl}/${encodeURIComponent(file)}` : `${this.#chunksUrl}/${hash}.chunk`;
    try {
      const xhr = new XMLHttpRequest();
      xhr.responseType = 'arraybuffer';
      xhr.open('GET', url, false);
      if (file) xhr.setRequestHeader('Range', `bytes=${index * size}-${Math.min(this.size, (index + 1) * size) - 1}`);
      xhr.send();
      if (xhr.status !== (file ? 206 : 200)) throw new Error(`HTTP ${xhr.status}`);
      const data = new Uint8Array(xhr.response as ArrayBuffer);
      if (data.length === size) return data;
      const padded = new Uint8Array(size);   // the last chunk of an image may be short
      padded.set(data.subarray(0, size));
      return padded;
    } catch (e) {
      // Reported, and read as zeros: throwing here would abort the emulator mid-instruction.
      this.#onError(`Could not load disk chunk ${url}: ${e instanceof Error ? e.message : e}`);
      return new Uint8Array(size);
    }
  }
}
