// The media kinds registry. Everything kind-specific (labels, extensions, sizes, signatures, defaults, look) lives
// here, so a new kind (umd, floppy-8, cartridge) is one more entry: detect.ts, the panel and the protocol read
// this table and name no kind themselves. `code` goes into the media action word and must never be reused.
import type { MediaKind, MediaLook } from './types';

export interface KindDef {
  id: MediaKind;
  /** Stable number for the protocol (packMediaAction). Never reorder or reuse. */
  code: number;
  label: string;
  /** Short label for tight places ("3.5\""). */
  short: string;
  /** Extensions (lowercase, no dot) that suggest this kind. */
  extensions: string[];
  /** Exact image sizes in bytes that suggest this kind. */
  sizes: number[];
  /** Any image at least this big suggests this kind (CDs, DVDs). */
  minSize?: number;
  /** Bigger than this counts against the kind (a CD can't hold more than ~900 MB; detect.ts). */
  maxSize?: number;
  /** Smaller than this counts against the kind (a DVD image bigger than any CD; detect.ts). */
  floorSize?: number;
  /** Signature ids (detect.ts SIGNATURES) that mean this kind. */
  signatures: string[];
  /** Format to use when the extension says nothing (a size or signature match). */
  defaultFormat: string;
  writable: boolean;
  look: MediaLook;
  /** Thumbnail and label shape (label.ts). */
  shape: 'floppy-3.5' | 'floppy-5.25' | 'disc' | 'cassette' | 'hdd';
  /** Fixed disk: not inserted into a drive slot, used as a PC's hard disk (Custom PC). */
  fixed?: boolean;
}

const K = 1024;
/** The biggest CD image (a 99-minute raw .bin is ~1 GB, but 80 minutes, ~870 MB raw, is the real limit): above it, a DVD. */
const CD_MAX = 900 * 1024 * K;

export const KINDS: KindDef[] = [
  {
    id: 'floppy-3.5', code: 1, label: '3.5" floppy', short: '3.5"',
    extensions: ['img', 'ima', 'vfd', 'flp', 'dsk', 'adf', 'st', 'msa', 'hfe', 'image', 'dc42', '86f', 'woz', 'fdi', 'imd', 'td0', '2mg'],
    // PC 720K/1.44M/2.88M, DMF 1.68M/1.72M, Mac 400K/800K, Amiga 880K/1.76M, Acorn ADFS 800K/1.6M
    sizes: [720 * K, 1440 * K, 2880 * K, 1680 * K, 1722 * K, 400 * K, 800 * K, 880 * K, 1760 * K, 1600 * K],
    signatures: ['dc42', 'woz-3.5', 'adf-dos', 'hfe'],
    defaultFormat: 'img', writable: true,
    look: { shell: '#2e2e32', label: '#f3f0e7' }, shape: 'floppy-3.5',
  },
  {
    id: 'floppy-5.25', code: 2, label: '5.25" floppy', short: '5.25"',
    extensions: ['img', 'ima', 'dsk', 'do', 'po', 'nib', 'woz', 'd64', 'g64', 'ssd', 'dsd', 'jv1', 'jv3', 'dmk', '86f', 'imd', 'td0'],
    // PC 160K/180K/320K/360K/1.2M, Apple II 140K, C64 d64 (35/40 tracks, with/without errors), BBC 100K/200K, TRS-80 jv1
    sizes: [160 * K, 180 * K, 320 * K, 360 * K, 1200 * K, 143360, 232960, 174848, 175531, 196608, 197376, 102400, 204800, 89600],
    signatures: ['woz-5.25', 'g64'],
    defaultFormat: 'img', writable: true,
    look: { shell: '#1d1d1f', label: '#f6f2e6' }, shape: 'floppy-5.25',
  },
  {
    id: 'cd', code: 3, label: 'CD', short: 'CD',
    extensions: ['iso', 'cue', 'bin', 'toast', 'cdi', 'gdi', 'chd', 'mds', 'mdf', 'ccd', 'img', 'cdr', 'dmg', 'raw'],
    sizes: [], minSize: 4 * 1024 * K, maxSize: CD_MAX,
    signatures: ['iso9660', 'iso9660-raw', 'chd', 'mds', 'apm'],
    defaultFormat: 'iso', writable: false,
    look: { label: '#ffffff', disc: 'silver' }, shape: 'disc',
  },
  {
    id: 'cassette', code: 4, label: 'Cassette', short: 'Tape',
    extensions: ['wav', 'tap', 't64', 'cas', 'uef', 'tzx', 'cdt', 'csw'],
    sizes: [],
    signatures: ['wav', 'uef', 'tzx', 'c64-tape', 't64'],
    defaultFormat: 'wav', writable: false,
    look: { shell: '#2a2a2c', label: '#f2ecdc' }, shape: 'cassette',
  },
  {
    // A user's own hard disk image (raw .img/.hdf/.vhd...). Writes go to the overlay, the file is never changed.
    id: 'hdd', code: 5, label: 'Hard disk', short: 'HDD',
    extensions: ['hdd', 'hdf', 'vhd', 'hd', 'img', 'vmdk', 'qcow2', 'vdi'],
    sizes: [],
    signatures: ['mbr-disk'],
    defaultFormat: 'img', writable: true, fixed: true,
    look: { shell: '#9a9ca3', label: '#f3f0e7' }, shape: 'hdd',
  },
  {
    // A DVD-ROM image (PS2 games, DVD software): the same files as a CD, told apart by size (bigger than any CD).
    id: 'dvd', code: 6, label: 'DVD', short: 'DVD',
    extensions: ['iso', 'bin', 'img', 'chd', 'mdf', 'mds', 'toast', 'dmg'],
    sizes: [], minSize: CD_MAX, floorSize: CD_MAX,
    signatures: ['iso9660', 'chd', 'mds'],
    defaultFormat: 'iso', writable: false,
    look: { label: '#ffffff', disc: 'silver' }, shape: 'disc',
  },
];

export function kindDef(id: MediaKind): KindDef | undefined {
  return KINDS.find((k) => k.id === id);
}
export function kindByCode(code: number): KindDef | undefined {
  return KINDS.find((k) => k.code === code);
}
export function kindLabel(id: MediaKind): string {
  return kindDef(id)?.label ?? id;
}
/** Every extension any kind accepts (the picker's filter). */
export function allExtensions(): string[] {
  return [...new Set(KINDS.flatMap((k) => k.extensions))].sort();
}
