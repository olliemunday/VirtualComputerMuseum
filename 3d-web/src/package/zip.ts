// Zip reader and writer for .cpkg packages (docs/package-plan.md). No DOM, no three: runs in a page or a worker.
// The reader walks the central directory by byte ranges (a Blob, or a file on the server read with HTTP Range
// requests: urlSource), so a stored member is one byte range in place and a big package is never read whole.
// The writer stores members uncompressed (method 0) and streams to a sink.

export interface ZipEntry {
  /** '/'-separated path. */
  name: string;
  /** Compressed size (== size when stored). */
  csize: number;
  size: number;
  /** 0 = stored, 8 = deflate. */
  method: number;
  crc: number;
  /** Offset of the local header. */
  headerOffset: number;
}

export class ZipError extends Error {}

const u16 = (v: DataView, o: number) => v.getUint16(o, true);
const u32 = (v: DataView, o: number) => v.getUint32(o, true);
const u64 = (v: DataView, o: number) => Number(v.getBigUint64(o, true));

/** Bytes read by range: a Blob, or a file on the server (urlSource). */
export interface ByteSource {
  readonly size: number;
  read(start: number, end: number): Promise<Blob>;
}
export type ZipInput = Blob | ByteSource;
export const asSource = (b: ZipInput): ByteSource => (b instanceof Blob ? { size: b.size, read: async (s, e) => b.slice(s, e) } : b);

/** The last bytes fetched first: the end record, the directory and (often) small members are in them. */
const TAIL = 256 << 10;
/**
 * A file on the server read with Range requests (one request for the tail, then one per member). A server that
 * ignores Range gives the whole file, as a Blob.
 */
export async function urlSource(url: string): Promise<ByteSource | Blob> {
  const res = await fetch(url, { headers: { Range: `bytes=-${TAIL}` } });
  if (!res.ok) throw new Error(`${url}: ${res.status}`);
  const total = res.status === 206 ? /\/(\d+)\s*$/.exec(res.headers.get('Content-Range') ?? '')?.[1] : undefined;
  const tail = await res.blob();
  if (!total) return tail;   // (served whole)
  const size = Number(total), at = size - tail.size, tag = res.headers.get('ETag');
  return {
    size,
    async read(start, end) {
      if (start >= at) return tail.slice(start - at, end - at);
      if (end <= start) return new Blob([]);
      const r = await fetch(url, { headers: { Range: `bytes=${start}-${end - 1}` } });
      if (r.status !== 206) throw new Error(`${url}: range ${start}-${end - 1} answered ${r.status}`);
      // (Offsets come from the directory read first: a file replaced since then cannot be read this way.)
      const now = r.headers.get('ETag'), len = /\/(\d+)\s*$/.exec(r.headers.get('Content-Range') ?? '')?.[1];
      if ((tag && now && now !== tag) || (len && Number(len) !== size)) throw new Error(`${url} changed on the server: reload the page.`);
      return r.blob();
    },
  };
}

async function bytes(src: ByteSource, start: number, end: number): Promise<DataView> {
  const buf = await (await src.read(start, end)).arrayBuffer();
  return new DataView(buf);
}

/** Limits that keep a hostile directory from costing much. */
export const ZIP_MAX_ENTRIES = 4096;

/** Read a zip's central directory. Rejects encryption, multi-disk, and bad or unsafe paths. */
export async function readZip(input: ZipInput): Promise<ZipEntry[]> {
  const blob = asSource(input);
  const total = blob.size;
  if (total < 22) throw new ZipError('Not a zip file (too small).');
  // End of central directory: scan the last 64 KB + 22 for its signature.
  const tailLen = Math.min(total, 65535 + 22);
  const tail = await bytes(blob, total - tailLen, total);
  let eocd = -1;
  for (let i = tailLen - 22; i >= 0; i--) if (u32(tail, i) === 0x06054b50) { eocd = i; break; }
  if (eocd < 0) throw new ZipError('Not a zip file (no end record).');
  let count = u16(tail, eocd + 10);
  let cdSize = u32(tail, eocd + 12);
  let cdOffset = u32(tail, eocd + 16);
  if (u16(tail, eocd + 4) !== 0 || u16(tail, eocd + 6) !== 0) throw new ZipError('Multi-disk zips are not supported.');
  // zip64: the locator sits just before the EOCD.
  if (count === 0xffff || cdSize === 0xffffffff || cdOffset === 0xffffffff) {
    const locAt = total - tailLen + eocd - 20;
    if (locAt < 0) throw new ZipError('Broken zip64 record.');
    const loc = await bytes(blob, locAt, locAt + 20);
    if (u32(loc, 0) !== 0x07064b50) throw new ZipError('Broken zip64 locator.');
    const e64At = u64(loc, 8);
    const e64 = await bytes(blob, e64At, e64At + 56);
    if (u32(e64, 0) !== 0x06064b50) throw new ZipError('Broken zip64 end record.');
    count = u64(e64, 32);
    cdSize = u64(e64, 40);
    cdOffset = u64(e64, 48);
  }
  if (count > ZIP_MAX_ENTRIES) throw new ZipError(`Too many files (${count}, max ${ZIP_MAX_ENTRIES}).`);
  if (cdOffset + cdSize > total) throw new ZipError('Central directory is out of range.');
  const cd = await bytes(blob, cdOffset, cdOffset + cdSize);
  const dec = new TextDecoder('utf-8', { fatal: false });
  const entries: ZipEntry[] = [];
  const seen = new Set<string>();
  let p = 0;
  for (let n = 0; n < count; n++) {
    if (p + 46 > cdSize || u32(cd, p) !== 0x02014b50) throw new ZipError('Broken central directory.');
    const flags = u16(cd, p + 8);
    const method = u16(cd, p + 10);
    const crc = u32(cd, p + 16);
    let csize = u32(cd, p + 20);
    let size = u32(cd, p + 24);
    const nameLen = u16(cd, p + 28), extraLen = u16(cd, p + 30), commentLen = u16(cd, p + 32);
    let headerOffset = u32(cd, p + 42);
    if (p + 46 + nameLen + extraLen + commentLen > cdSize) throw new ZipError('Broken central directory.');
    if (flags & 1) throw new ZipError('Encrypted zips are not supported.');
    const name = dec.decode(new Uint8Array(cd.buffer, p + 46, nameLen));
    // zip64 extra field (id 0x0001): the 32-bit fields that read 0xffffffff, in order.
    if (size === 0xffffffff || csize === 0xffffffff || headerOffset === 0xffffffff) {
      let q = p + 46 + nameLen;
      const end = q + extraLen;
      while (q + 4 <= end) {
        const id = u16(cd, q), len = u16(cd, q + 2);
        if (id === 1) {
          let r = q + 4;
          if (size === 0xffffffff) { size = u64(cd, r); r += 8; }
          if (csize === 0xffffffff) { csize = u64(cd, r); r += 8; }
          if (headerOffset === 0xffffffff) { headerOffset = u64(cd, r); r += 8; }
          break;
        }
        q += 4 + len;
      }
    }
    p += 46 + nameLen + extraLen + commentLen;
    if (name.endsWith('/')) continue; // directory entry
    checkPath(name);
    if (seen.has(name)) throw new ZipError(`Duplicate file: ${name}`);
    seen.add(name);
    if (method !== 0 && method !== 8) throw new ZipError(`${name}: unsupported compression (method ${method}).`);
    if (headerOffset + 30 > total) throw new ZipError(`${name}: header is out of range.`);
    entries.push({ name, csize, size, method, crc, headerOffset });
  }
  return entries;
}

/** Paths are relative, '/'-separated, no '..', no empty or dot parts, no backslash, no control characters. */
export function checkPath(name: string): void {
  if (!name || name.length > 240) throw new ZipError(`Bad file name: ${name.slice(0, 60)}`);
  if (name.startsWith('/') || name.includes('\\') || /[\u0000-\u001f]/.test(name) || /^[A-Za-z]:/.test(name))
    throw new ZipError(`Unsafe path: ${name}`);
  for (const part of name.split('/'))
    if (!part || part === '.' || part === '..') throw new ZipError(`Unsafe path: ${name}`);
}

/** Where a member's data starts: the local header's own lengths can differ from the central directory's. */
export async function dataOffset(input: ZipInput, e: ZipEntry): Promise<number> {
  const blob = asSource(input);
  const h = await bytes(blob, e.headerOffset, e.headerOffset + 30);
  if (u32(h, 0) !== 0x04034b50) throw new ZipError(`${e.name}: bad local header.`);
  const start = e.headerOffset + 30 + u16(h, 26) + u16(h, 28);
  if (start + e.csize > blob.size) throw new ZipError(`${e.name}: data is out of range.`);
  return start;
}

/** A stored member as a lazy slice of the package (no copy). Throws for a deflated member. */
export async function storedSlice(blob: ZipInput, e: ZipEntry): Promise<{ offset: number; size: number }> {
  if (e.method !== 0) throw new ZipError(`${e.name} must be stored (not compressed) to be used in place.`);
  return { offset: await dataOffset(blob, e), size: e.size };
}

/** A member's bytes (inflated when deflated). `max` guards against a zip bomb: the declared and the real size both count. */
export async function readEntry(input: ZipInput, e: ZipEntry, max = 64 << 20): Promise<Uint8Array> {
  if (e.size > max) throw new ZipError(`${e.name} is too large (${e.size} bytes, max ${max}).`);
  const src = asSource(input);
  const start = await dataOffset(src, e);
  const raw = await src.read(start, start + e.csize);
  if (e.method === 0) return new Uint8Array(await raw.arrayBuffer());
  const stream = raw.stream().pipeThrough(new DecompressionStream('deflate-raw'));
  const reader = stream.getReader();
  const out = new Uint8Array(e.size);
  let n = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    if (n + value.length > e.size) { await reader.cancel(); throw new ZipError(`${e.name}: larger than declared.`); }
    out.set(value, n);
    n += value.length;
  }
  if (n !== e.size) throw new ZipError(`${e.name}: smaller than declared.`);
  return out;
}

export async function readText(blob: ZipInput, e: ZipEntry, max = 1 << 20): Promise<string> {
  return new TextDecoder('utf-8').decode(await readEntry(blob, e, max));
}

// ---- Writer -----------------------------------------------------------------------------------------------------

let crcTable: Uint32Array | null = null;
/** CRC-32 (IEEE), continuing from `crc` (0 to start). */
export function crc32(data: Uint8Array, crc = 0): number {
  if (!crcTable) {
    crcTable = new Uint32Array(256);
    for (let n = 0; n < 256; n++) {
      let c = n;
      for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
      crcTable[n] = c >>> 0;
    }
  }
  let c = ~crc >>> 0;
  for (let i = 0; i < data.length; i++) c = crcTable[(c ^ data[i]) & 0xff] ^ (c >>> 8);
  return ~c >>> 0;
}

export type ZipSource = Uint8Array | Blob;

/**
 * Store files, uncompressed, into one zip. Members of any size are streamed through `write`
 * (a showSaveFilePicker writable, or a chunk collector). zip64 records are written when anything
 * passes 4 GB. Order is kept: put manifest.json first.
 */
export async function writeZip(files: { name: string; data: ZipSource }[], write: (chunk: Uint8Array) => void | Promise<void>): Promise<void> {
  const enc = new TextEncoder();
  const central: Uint8Array[] = [];
  let offset = 0;
  const emit = async (c: Uint8Array) => { await write(c); offset += c.length; };
  const seen = new Set<string>();
  for (const f of files) {
    checkPath(f.name);
    if (seen.has(f.name)) throw new ZipError(`Duplicate file: ${f.name}`);
    seen.add(f.name);
    const name = enc.encode(f.name);
    const size = f.data instanceof Blob ? f.data.size : f.data.length;
    // CRC first (a second pass over a Blob in 1 MB pieces): a stored header then needs no data descriptor.
    let crc = 0;
    if (f.data instanceof Blob) {
      for (let at = 0; at < size; at += 1 << 20)
        crc = crc32(new Uint8Array(await f.data.slice(at, Math.min(size, at + (1 << 20))).arrayBuffer()), crc);
    } else crc = crc32(f.data);
    const big = size >= 0xffffffff || offset >= 0xffffffff;
    const headerOffset = offset;
    const lh = new DataView(new ArrayBuffer(30 + name.length + (size >= 0xffffffff ? 20 : 0)));
    lh.setUint32(0, 0x04034b50, true);
    lh.setUint16(4, size >= 0xffffffff ? 45 : 20, true);
    lh.setUint16(6, 0x0800, true); // UTF-8 names
    lh.setUint16(8, 0, true);
    lh.setUint16(10, 0, true); lh.setUint16(12, 0x21, true); // 1980-01-01
    lh.setUint32(14, crc, true);
    lh.setUint32(18, size >= 0xffffffff ? 0xffffffff : size, true);
    lh.setUint32(22, size >= 0xffffffff ? 0xffffffff : size, true);
    lh.setUint16(26, name.length, true);
    lh.setUint16(28, size >= 0xffffffff ? 20 : 0, true);
    new Uint8Array(lh.buffer).set(name, 30);
    if (size >= 0xffffffff) {
      const o = 30 + name.length;
      lh.setUint16(o, 1, true); lh.setUint16(o + 2, 16, true);
      lh.setBigUint64(o + 4, BigInt(size), true); lh.setBigUint64(o + 12, BigInt(size), true);
    }
    await emit(new Uint8Array(lh.buffer));
    if (f.data instanceof Blob) {
      for (let at = 0; at < size; at += 4 << 20)
        await emit(new Uint8Array(await f.data.slice(at, Math.min(size, at + (4 << 20))).arrayBuffer()));
    } else await emit(f.data);

    const bigSize = size >= 0xffffffff, bigOff = headerOffset >= 0xffffffff;
    const extra: number[] = [];
    if (bigSize) extra.push(size, size);
    if (bigOff) extra.push(headerOffset);
    const extraLen = extra.length ? 4 + extra.length * 8 : 0;
    void big;
    const cd = new DataView(new ArrayBuffer(46 + name.length + extraLen));
    cd.setUint32(0, 0x02014b50, true);
    cd.setUint16(4, 45, true); cd.setUint16(6, bigSize || bigOff ? 45 : 20, true);
    cd.setUint16(8, 0x0800, true); cd.setUint16(10, 0, true);
    cd.setUint16(12, 0, true); cd.setUint16(14, 0x21, true);
    cd.setUint32(16, crc, true);
    cd.setUint32(20, bigSize ? 0xffffffff : size, true);
    cd.setUint32(24, bigSize ? 0xffffffff : size, true);
    cd.setUint16(28, name.length, true); cd.setUint16(30, extraLen, true);
    cd.setUint32(42, bigOff ? 0xffffffff : headerOffset, true);
    new Uint8Array(cd.buffer).set(name, 46);
    if (extraLen) {
      let o = 46 + name.length;
      cd.setUint16(o, 1, true); cd.setUint16(o + 2, extra.length * 8, true); o += 4;
      for (const v of extra) { cd.setBigUint64(o, BigInt(v), true); o += 8; }
    }
    central.push(new Uint8Array(cd.buffer));
  }
  const cdStart = offset;
  for (const c of central) await emit(c);
  const cdSize = offset - cdStart;
  const need64 = files.length >= 0xffff || cdStart >= 0xffffffff || cdSize >= 0xffffffff;
  if (need64) {
    const z = new DataView(new ArrayBuffer(56 + 20));
    z.setUint32(0, 0x06064b50, true); z.setBigUint64(4, 44n, true);
    z.setUint16(12, 45, true); z.setUint16(14, 45, true);
    z.setBigUint64(24, BigInt(files.length), true); z.setBigUint64(32, BigInt(files.length), true);
    z.setBigUint64(40, BigInt(cdSize), true); z.setBigUint64(48, BigInt(cdStart), true);
    z.setUint32(56, 0x07064b50, true); z.setBigUint64(64, BigInt(offset), true); z.setUint32(72, 1, true);
    await emit(new Uint8Array(z.buffer));
  }
  const e = new DataView(new ArrayBuffer(22));
  e.setUint32(0, 0x06054b50, true);
  e.setUint16(8, need64 ? 0xffff : files.length, true); e.setUint16(10, need64 ? 0xffff : files.length, true);
  e.setUint32(12, need64 ? 0xffffffff : cdSize, true); e.setUint32(16, need64 ? 0xffffffff : cdStart, true);
  await emit(new Uint8Array(e.buffer));
}

/** Convenience: the whole zip as one Blob. */
export async function zipToBlob(files: { name: string; data: ZipSource }[]): Promise<Blob> {
  const parts: Uint8Array[] = [];
  await writeZip(files, (c) => { parts.push(c); });
  return new Blob(parts as BlobPart[], { type: 'application/zip' });
}
