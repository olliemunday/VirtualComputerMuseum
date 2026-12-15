// Kind and format guess for an imported file: extension, exact size, then signatures in the first 64 KB. It is a
// guess, always shown and overridable (import.ts). Pure; driven by the kinds registry (kinds.ts), names no kind.
import { KINDS, type KindDef } from './kinds';
import type { MediaKind } from './types';

export const DETECT_HEAD_BYTES = 65536;

export interface Guess { kind: MediaKind; format: string; confidence: number; reasons: string[] }
export interface Detection extends Guess { alternatives: Guess[] }

const ascii = (h: Uint8Array, at: number, s: string) => {
  if (at + s.length > h.length) return false;
  for (let i = 0; i < s.length; i++) if (h[at + i] !== s.charCodeAt(i)) return false;
  return true;
};
const be32 = (h: Uint8Array, at: number) => at + 4 <= h.length ? ((h[at] << 24) | (h[at + 1] << 16) | (h[at + 2] << 8) | h[at + 3]) >>> 0 : -1;

/** Signature id -> test, and the format it implies when the extension says nothing. */
export const SIGNATURES: Record<string, { test: (h: Uint8Array, size: number) => boolean; format?: string }> = {
  // ISO 9660 volume descriptor at sector 16: plain 2048-byte sectors, raw 2352-byte Mode 1, raw Mode 2 (XA).
  'iso9660': { test: (h) => ascii(h, 0x8001, 'CD001'), format: 'iso' },
  'iso9660-raw': { test: (h) => ascii(h, 16 * 2352 + 17, 'CD001') || ascii(h, 16 * 2352 + 25, 'CD001'), format: 'bin' },
  // Apple partition map (Mac CDs and hybrid discs): driver descriptor "ER", first partition entry "PM".
  'apm': { test: (h, size) => ascii(h, 0, 'ER') && ascii(h, 512, 'PM') && size > 4 * 1048576, format: 'iso' },
  'chd': { test: (h) => ascii(h, 0, 'MComprHD'), format: 'chd' },
  'mds': { test: (h) => ascii(h, 0, 'MEDIA DESCRIPTOR'), format: 'mds' },
  // Disk Copy 4.2: name length byte, 0x0100 at 0x52, data size at 0x40 (Mac 400K/800K, 720K/1.44M MFM).
  'dc42': { test: (h) => h.length > 0x54 && h[0] < 64 && h[0x52] === 1 && h[0x53] === 0 && [409600, 819200, 737280, 1474560].includes(be32(h, 0x40)), format: 'dc42' },
  'woz-5.25': { test: (h) => isWoz(h) && ascii(h, 12, 'INFO') && h[21] === 1, format: 'woz' },
  'woz-3.5': { test: (h) => isWoz(h) && ascii(h, 12, 'INFO') && h[21] === 2, format: 'woz' },
  'adf-dos': { test: (h, size) => ascii(h, 0, 'DOS') && (size === 901120 || size === 1802240), format: 'adf' },
  // A boot sector (0x55AA) on an image too big to be a floppy and not an ISO: a partitioned hard disk.
  'mbr-disk': { test: (h, size) => size >= 8 * 1048576 && h[510] === 0x55 && h[511] === 0xaa && !ascii(h, 0x8001, 'CD001'), format: 'img' },
  'hfe': { test: (h) => ascii(h, 0, 'HXCPICFE') || ascii(h, 0, 'HXCHFEV3'), format: 'hfe' },
  'g64': { test: (h) => ascii(h, 0, 'GCR-1541'), format: 'g64' },
  'wav': { test: (h) => ascii(h, 0, 'RIFF') && ascii(h, 8, 'WAVE'), format: 'wav' },
  'uef': { test: (h) => ascii(h, 0, 'UEF File!'), format: 'uef' },
  'tzx': { test: (h) => ascii(h, 0, 'ZXTape!\x1a'), format: 'tzx' },
  'c64-tape': { test: (h) => ascii(h, 0, 'C64-TAPE-RAW'), format: 'tap' },
  't64': { test: (h) => ascii(h, 0, 'C64S tape') || ascii(h, 0, 'C64 tape image'), format: 't64' },
};
function isWoz(h: Uint8Array) {
  return (ascii(h, 0, 'WOZ1') || ascii(h, 0, 'WOZ2')) && h[4] === 0xff && h[5] === 0x0a && h[6] === 0x0d && h[7] === 0x0a;
}

/** Lowercase extension without the dot ('' if none). */
export function extensionOf(name: string): string {
  const m = /\.([^./\\]+)$/.exec(name);
  return m ? m[1].toLowerCase() : '';
}

const W = { ext: 0.45, size: 0.35, minSize: 0.25, sig: 0.6, outOfRange: -0.3 };

/**
 * Guesses kind and format. `head` is the file's first bytes (up to DETECT_HEAD_BYTES; fewer or none is fine, then
 * signatures are skipped). Confidence 0..1; 0 means nothing matched (the caller may skip the file in a folder import).
 */
export function detect(name: string, size: number, head?: Uint8Array, kinds: KindDef[] = KINDS): Detection {
  const ext = extensionOf(name);
  const sigs = head ? Object.keys(SIGNATURES).filter((id) => SIGNATURES[id].test(head, size)) : [];
  const guesses: Guess[] = kinds.map((k) => {
    let score = 0;
    const reasons: string[] = [];
    if (ext && k.extensions.includes(ext)) { score += W.ext; reasons.push(`.${ext} file`); }
    if (k.sizes.includes(size)) { score += W.size; reasons.push(`${formatSize(size)}, a ${k.label} size`); }
    else if (k.maxSize !== undefined && size > k.maxSize) { score += W.outOfRange; reasons.push(`too big for a ${k.label} (${formatSize(size)})`); }
    else if (k.floorSize !== undefined && size < k.floorSize) { score += W.outOfRange; reasons.push(`small for a ${k.label} (${formatSize(size)})`); }
    else if (k.minSize !== undefined && size >= k.minSize) { score += W.minSize; reasons.push(`large (${formatSize(size)})`); }
    const sig = sigs.find((s) => k.signatures.includes(s));
    if (sig) { score += W.sig; reasons.push(`${sig} signature`); }
    const format = ext && k.extensions.includes(ext) ? ext : (sig && SIGNATURES[sig].format) || k.defaultFormat;
    return { kind: k.id, format, confidence: Math.max(0, Math.min(1, Math.round(score * 100) / 100)), reasons };
  });
  // Stable: ties keep registry order.
  const ranked = guesses.map((g, i) => ({ g, i })).sort((a, b) => b.g.confidence - a.g.confidence || a.i - b.i).map((x) => x.g);
  const [best, ...rest] = ranked;
  return { ...best, alternatives: rest.filter((g) => g.confidence > 0) };
}

export function formatSize(n: number): string {
  if (n >= 1073741824) return `${(n / 1073741824).toFixed(2)} GB`;
  if (n >= 4194304) return `${(n / 1048576).toFixed(n >= 104857600 ? 0 : 2).replace(/(\.\d*?)0+$/, '$1').replace(/\.$/, '')} MB`;
  if (n >= 1024) return `${Math.round(n / 1024)} KB`;
  return `${n} B`;
}
