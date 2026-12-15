// Synchronous raw-DEFLATE decoder (RFC 1951) for disk chunks: deploy/build-site.py stores them compressed for the
// web, and the emulators read disks synchronously, so DecompressionStream (async) cannot be used. Table-driven:
// each Huffman code resolves with one lookup of up to 15 bits.

const LBASE = [3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258];
const LEXT = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0];
const DBASE = [1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097,
  6145, 8193, 12289, 16385, 24577];
const DEXT = [0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13];
const CLORDER = [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15];

/** A lookup table indexed by the next `bits` input bits (LSB first): entry = symbol << 4 | code length (0 = invalid). */
type Table = { t: Uint32Array; bits: number };

function build(lens: Uint8Array, n: number): Table {
  let max = 1;
  const count = new Uint16Array(16);
  for (let i = 0; i < n; i++) { count[lens[i]]++; if (lens[i] > max) max = lens[i]; }
  count[0] = 0;
  const next = new Uint16Array(16);
  for (let len = 1, code = 0; len < 16; len++) { code = (code + count[len - 1]) << 1; next[len] = code; }
  const t = new Uint32Array(1 << max);
  for (let sym = 0; sym < n; sym++) {
    const len = lens[sym];
    if (!len) continue;
    let code = next[len]++, rev = 0;
    for (let i = 0; i < len; i++) { rev = (rev << 1) | (code & 1); code >>= 1; }
    for (let i = rev; i < t.length; i += 1 << len) t[i] = (sym << 4) | len;
  }
  return { t, bits: max };
}

let fixed: [Table, Table] | null = null;
function fixedTables(): [Table, Table] {
  if (!fixed) {
    const l = new Uint8Array(288);
    l.fill(8, 0, 144); l.fill(9, 144, 256); l.fill(7, 256, 280); l.fill(8, 280, 288);
    fixed = [build(l, 288), build(new Uint8Array(30).fill(5), 30)];
  }
  return fixed;
}

/** Decode raw DEFLATE `src` into `out`; returns the number of bytes written. Throws on bad or overlong data. */
export function inflateRaw(src: Uint8Array, out: Uint8Array): number {
  let pos = 0, bb = 0, bc = 0, o = 0;
  const fill = (n: number) => {
    while (bc < n) {
      if (pos < src.length) bb |= src[pos] << bc;
      else if (pos > src.length + 4) throw new Error('inflate: input ended');
      pos++; bc += 8;
    }
  };
  const bits = (n: number) => { fill(n); const v = bb & ((1 << n) - 1); bb >>>= n; bc -= n; return v; };
  const sym = (tab: Table) => {
    fill(tab.bits);
    const e = tab.t[bb & ((1 << tab.bits) - 1)], len = e & 15;
    if (!len) throw new Error('inflate: bad code');
    bb >>>= len; bc -= len;
    return e >>> 4;
  };
  let last = 0;
  while (!last) {
    last = bits(1);
    const type = bits(2);
    if (type === 0) {
      pos -= bc >> 3; bb = 0; bc = 0;   // back to the byte boundary
      const len = src[pos] | (src[pos + 1] << 8);
      pos += 4;
      if (pos + len > src.length || o + len > out.length) throw new Error('inflate: bad stored block');
      out.set(src.subarray(pos, pos + len), o);
      pos += len; o += len;
      continue;
    }
    let lt: Table, dt: Table;
    if (type === 1) [lt, dt] = fixedTables();
    else if (type === 2) {
      const hlit = bits(5) + 257, hdist = bits(5) + 1, hclen = bits(4) + 4;
      const cl = new Uint8Array(19);
      for (let i = 0; i < hclen; i++) cl[CLORDER[i]] = bits(3);
      const ct = build(cl, 19);
      const lens = new Uint8Array(hlit + hdist);
      for (let i = 0; i < hlit + hdist;) {
        const s = sym(ct);
        if (s < 16) lens[i++] = s;
        else {
          const [prev, rep] = s === 16 ? [i ? lens[i - 1] : -1, 3 + bits(2)] : s === 17 ? [0, 3 + bits(3)] : [0, 11 + bits(7)];
          if (prev < 0 || i + rep > lens.length) throw new Error('inflate: bad code lengths');
          lens.fill(prev, i, i + rep); i += rep;
        }
      }
      lt = build(lens.subarray(0, hlit), hlit);
      dt = build(lens.subarray(hlit), hdist);
    } else throw new Error('inflate: bad block type');
    for (;;) {
      const s = sym(lt);
      if (s < 256) {
        if (o >= out.length) throw new Error('inflate: output too long');
        out[o++] = s;
      } else if (s === 256) break;
      else {
        const li = s - 257;
        if (li >= 29) throw new Error('inflate: bad length');
        const len = LBASE[li] + bits(LEXT[li]);
        const di = sym(dt);
        if (di >= 30) throw new Error('inflate: bad distance');
        const dist = DBASE[di] + bits(DEXT[di]);
        if (dist > o || o + len > out.length) throw new Error('inflate: bad match');
        if (dist >= len) { out.copyWithin(o, o - dist, o - dist + len); o += len; }
        else for (let k = 0; k < len; k++, o++) out[o] = out[o - dist];
      }
    }
  }
  return o;
}
