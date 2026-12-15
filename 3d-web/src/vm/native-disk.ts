// A disk kept as a plain file in the desktop app's data folder (docs/native-storage.md): read and written in place
// through the server's /native/ route with synchronous requests (allowed in a worker, as in disk.ts). The file is a
// raw image the user can see and back up. It is created sparse at the disk's size, so a big empty disk costs nothing.
//
// Reads are cached in 256 KB chunks (the last 64 MB). Writes land in the cache and are sent as ranges of dirty chunks
// at most about once a second while the guest writes, and on flush() (pause, close). If the server cannot be reached the
// disk keeps working in memory and says so once (the caller's onError), so a failure never stops the emulator mid-write.
const CHUNK = 262144;
const CACHE_CHUNKS = 256;
const FLUSH_MS = 1000;
const MAX_PUT = 4 * 1024 * 1024;
const DIRTY_FLUSH_BYTES = 16 * 1024 * 1024;

export class NativeDisk {
  readonly name: string;
  readonly size: number;
  #url: string;
  #token: string;
  #chunks = new Map<number, Uint8Array>();
  #dirty = new Set<number>();
  #lastFlush = Date.now();
  #broken = false;
  #onError: (message: string) => void;

  constructor(name: string, size: number, url: string, token: string, onError: (message: string) => void) {
    this.name = name;
    this.size = size;
    this.#url = url;
    this.#token = token;
    this.#onError = onError;
    this.#ensureFile();
  }

  read(out: Uint8Array, offset: number, length: number): number {
    let done = 0;
    this.#forEachChunk(offset, length, (chunk, at, n) => { out.set(chunk.subarray(at, at + n), done); done += n; });
    return done;
  }

  write(data: Uint8Array, offset: number, length: number): number {
    let done = 0;
    this.#forEachChunk(offset, length, (chunk, at, n, index) => {
      chunk.set(data.subarray(done, done + n), at);
      this.#dirty.add(index);
      done += n;
    });
    if (this.#dirty.size * CHUNK >= DIRTY_FLUSH_BYTES || Date.now() - this.#lastFlush >= FLUSH_MS) this.flush();
    return done;
  }

  /** Sends the written chunks to the file, adjacent ones together. */
  flush() {
    this.#lastFlush = Date.now();
    if (!this.#dirty.size) return;
    const indexes = [...this.#dirty].sort((a, b) => a - b);
    this.#dirty.clear();
    const perPut = MAX_PUT / CHUNK;
    for (let i = 0; i < indexes.length;) {
      let j = i + 1;
      while (j < indexes.length && indexes[j] === indexes[j - 1] + 1 && j - i < perPut) j++;
      const start = indexes[i] * CHUNK;
      const end = Math.min(this.size, indexes[j - 1] * CHUNK + CHUNK);
      const body = new Uint8Array(end - start);
      for (let k = i; k < j; k++) {
        const chunk = this.#chunks.get(indexes[k]);
        if (chunk) body.set(chunk.subarray(0, Math.min(CHUNK, end - indexes[k] * CHUNK)), indexes[k] * CHUNK - start);
      }
      this.#put(body, start);
      i = j;
    }
  }

  #request(method: string, headers: Record<string, string>, body?: Uint8Array, responseType?: XMLHttpRequestResponseType) {
    const xhr = new XMLHttpRequest();
    xhr.open(method, this.#url, false);
    if (responseType) xhr.responseType = responseType;
    xhr.setRequestHeader('X-Computeum-Token', this.#token);
    for (const [k, v] of Object.entries(headers)) xhr.setRequestHeader(k, v);
    xhr.send(body ?? null);
    return xhr;
  }

  #fail(what: string, e: unknown) {
    if (this.#broken) return;
    this.#broken = true;
    this.#onError(`${this.name}: ${what} (${e instanceof Error ? e.message : e}); changes now stay in memory only`);
  }

  /** The file exists at the disk's size (created sparse otherwise). */
  #ensureFile() {
    try {
      const head = this.#request('HEAD', {});
      const have = head.status === 200 ? Number(head.getResponseHeader('Content-Length')) : -1;
      if (have >= this.size) return;
      const r = this.#request('PUT', { 'X-Size': String(this.size) });
      if (r.status !== 204) throw new Error(`HTTP ${r.status}`);
    } catch (e) { this.#fail('could not open the disk file', e); }
  }

  #put(body: Uint8Array, start: number) {
    if (this.#broken) return;
    try {
      const r = this.#request('PUT', { 'Content-Range': `bytes ${start}-${start + body.length - 1}/*` }, body);
      if (r.status !== 204) throw new Error(`HTTP ${r.status}`);
    } catch (e) { this.#fail('could not write the disk file', e); }
  }

  #forEachChunk(offset: number, length: number, fn: (chunk: Uint8Array, at: number, n: number, index: number) => void) {
    while (length > 0) {
      const index = Math.floor(offset / CHUNK);
      const at = offset - index * CHUNK;
      const n = Math.min(CHUNK - at, length);
      fn(this.#chunk(index), at, n, index);
      offset += n;
      length -= n;
    }
  }

  #chunk(index: number): Uint8Array {
    let chunk = this.#chunks.get(index);
    if (chunk) { this.#chunks.delete(index); this.#chunks.set(index, chunk); return chunk; }   // most recently used last
    chunk = this.#load(index);
    this.#chunks.set(index, chunk);
    // Only clean chunks may leave: a dirty one has not been sent yet.
    for (const key of this.#chunks.keys()) {
      if (this.#chunks.size <= CACHE_CHUNKS) break;
      if (!this.#dirty.has(key) && key !== index) this.#chunks.delete(key);
    }
    return chunk;
  }

  #load(index: number): Uint8Array {
    const chunk = new Uint8Array(CHUNK);
    const start = index * CHUNK;
    if (this.#broken || start >= this.size) return chunk;
    try {
      const end = Math.min(this.size, start + CHUNK) - 1;
      const r = this.#request('GET', { Range: `bytes=${start}-${end}` }, undefined, 'arraybuffer');
      if (r.status !== 206 && r.status !== 200) throw new Error(`HTTP ${r.status}`);
      chunk.set(new Uint8Array(r.response as ArrayBuffer).subarray(0, CHUNK));
    } catch (e) { this.#fail(`could not read at ${start}`, e); }
    return chunk;
  }
}
