// 86Box's floppy slots, as the worker drives them (pure: no workers, no DOM). 86Box polls
// workerApi.media.takeFloppy() once per pass of its run loop (external-sources/86Box/src/wasm/host_js.c), does the
// swap (fdd_close, then fdd_load for an insert) and answers with workerApi.media.floppyDone(drive, action, ok) in the
// same pass. One command is in flight at a time. A floppy has no lock and no tray: an insert into an occupied drive
// takes the old disk out first (reported ejected, before the new one is reported in or refused), and an eject
// always works. The drives' motor / disk-in word (host_floppy_status) becomes the slots' BUSY / PRESENT bits.
import { MediaAction, MediaStatus, type MediaActionWord } from '../vm/shared';

export interface FloppyHooks {
  /** Registers the entry's files as disks; the name (and size) of files[0], or a reason it could not. */
  mount(entry: number): { name: string; size?: number } | { error: string };
  unmount(entry: number): void;
  status(slot: number, bits: number): void;
  rejected(slot: number, entry: number, reason: string): void;
  ejected(slot: number, entry: number): void;
}

/** What 86Box is told to do: 1 insert `name` (a disk-list name), 2 eject. */
export type FloppyCommand = { action: 1 | 2; drive: number; readOnly: boolean; name: string };

export const FLOPPY_REASONS = {
  noDrive: 'This PC has no floppy drive there.',
  badImage: '86Box could not read this floppy image. It takes raw sector images (.img, .ima, .vfd, .flp, .dsk and the like) of a standard size, and .86f, .td0, .imd, .fdi, .mfm, .json images.',
  noFile: 'The floppy image could not be opened in the emulator.',
};

/** The Apple II (apple2.js does the same commands with AppleWin-rs's Disk II). */
export const APPLE2_FLOPPY_REASONS: typeof FLOPPY_REASONS = {
  noDrive: 'This Apple II has no drive there.',
  badImage: 'The Disk II could not read this image. It takes 140K Apple II disks: .dsk / .do (DOS order), .po (ProDOS order), .nib and .woz.',
  noFile: 'The disk image could not be opened in the emulator.',
};

/** 86Box's floppy loaders by extension (src/floppy/fdd.c loaders[]): any other name gets `.img` added for the FS node. */
const KNOWN_EXT = new Set(['001', '002', '003', '004', '005', '006', '007', '008', '009', '010', '12', '144', '360', '720', '86f',
  'bin', 'cq', 'cqm', 'ddi', 'dsk', 'fdi', 'fdf', 'flp', 'hdm', 'ima', 'imd', 'img', 'json', 'mfm', 'td0', 'vfd', 'xdf']);
/** The file name 86Box sees for a disk-list name: kept if 86Box knows its extension, else with `.img` added. */
export function floppyFsName(name: string): string {
  const base = name.slice(name.lastIndexOf('/') + 1);
  const dot = base.lastIndexOf('.');
  return dot > 0 && KNOWN_EXT.has(base.slice(dot + 1).toLowerCase()) ? name : `${name}.img`;
}

type Queued = { slot: number; action: number; entry: number; readOnly: boolean; name?: string; size?: number };
/** Smaller than a sector is never a floppy image (and 86Box's fdd_load stops the machine on an empty file). */
const MIN_SIZE = 512;
type Flight = { slot: number; action: number; entry: number; old: number };

export class FloppySlots {
  #hooks: FloppyHooks;
  #slots: { drive: number; accepts: number[] }[];
  #queue: Queued[] = [];
  #in: number[];          // per slot: the entry in the drive, -1 none
  #bits: number[];        // per slot: last status bits reported
  #flight: Flight | null = null;
  #reasons: typeof FLOPPY_REASONS;

  /** `slots`: per slot index (WorkerConfig.media.slots order), its drive and kind codes; null for non-floppy slots. */
  constructor(slots: ({ drive: number; accepts: number[] } | null)[], hooks: FloppyHooks, reasons = FLOPPY_REASONS) {
    this.#hooks = hooks;
    this.#reasons = reasons;
    this.#slots = slots.map((s) => s ?? { drive: -1, accepts: [] });
    this.#in = slots.map(() => -1);
    this.#bits = slots.map(() => -1);
  }

  /** Is slot i one of ours? */
  has(slot: number): boolean { return (this.#slots[slot]?.drive ?? -1) >= 0; }

  /** The entry in slot i's drive (-1 none). */
  entryIn(slot: number): number { return this.#in[slot] ?? -1; }

  /** Media in the drive at power on (already mounted as `name`): handed to 86Box on its first pass, before the BIOS boots. */
  boot(slot: number, entry: number, name: string, readOnly: boolean, size?: number) {
    if (this.has(slot)) this.#queue.push({ slot, action: MediaAction.INSERT, entry, readOnly, name, size });
  }

  /** A media action taken from the input word, for one of our slots. */
  push(a: MediaActionWord) {
    if (this.has(a.slot)) this.#queue.push({ slot: a.slot, action: a.action, entry: a.entry, readOnly: a.readOnly });
  }

  /** takeFloppy(): the next command for 86Box, or null (none waiting, or one still in flight). */
  take(): FloppyCommand | null {
    if (this.#flight) return null;
    while (this.#queue.length) {
      const q = this.#queue.shift()!;
      const s = this.#slots[q.slot];
      if (q.action === MediaAction.EJECT) {
        this.#flight = { slot: q.slot, action: 2, entry: -1, old: this.#in[q.slot] };
        return { action: 2, drive: s.drive, readOnly: false, name: '' };
      }
      if (q.action !== MediaAction.INSERT || q.entry < 0) continue;
      let name = q.name, size = q.size;
      if (name === undefined) {
        const m = this.#hooks.mount(q.entry);
        if ('error' in m) { this.#hooks.rejected(q.slot, q.entry, m.error); continue; }
        name = m.name;
        size = m.size;
      }
      if (size !== undefined && size < MIN_SIZE) {
        this.#hooks.unmount(q.entry);
        this.#hooks.rejected(q.slot, q.entry, this.#reasons.badImage);
        continue;
      }
      this.#flight = { slot: q.slot, action: 1, entry: q.entry, old: this.#in[q.slot] };
      return { action: 1, drive: s.drive, readOnly: q.readOnly, name };
    }
    return null;
  }

  /**
   * floppyDone(drive, action, ok): 86Box did the command. ok: 1 done (for an insert: the disk is in), 0 the image
   * was refused (the drive is empty now), -1 no such drive, -2 the disk could not be given a file (nothing changed).
   */
  done(drive: number, action: number, ok: number) {
    const f = this.#flight;
    if (!f || this.#slots[f.slot].drive !== drive || f.action !== action) return;   // (the old floppyActionAddr path)
    this.#flight = null;
    if (ok >= 0 && f.old >= 0) {
      this.#in[f.slot] = -1;
      this.#hooks.unmount(f.old);
      this.#hooks.ejected(f.slot, f.old);
    }
    if (f.action === 1) {
      if (ok === 1) this.#in[f.slot] = f.entry;
      else {
        this.#hooks.unmount(f.entry);
        this.#hooks.rejected(f.slot, f.entry, ok === -1 ? this.#reasons.noDrive : ok === -2 ? this.#reasons.noFile : this.#reasons.badImage);
      }
    }
  }

  /** 86Box's floppy status word (bit 2i motor, 2i+1 disk in, for drive i): the slots' BUSY / PRESENT bits. */
  status(word: number) {
    this.#slots.forEach((s, i) => {
      if (s.drive < 0) return;
      const d = (word >>> (s.drive * 2)) & 3;
      const bits = (d & 2 ? MediaStatus.PRESENT : 0) | (d & 1 ? MediaStatus.BUSY : 0);
      if (bits === this.#bits[i]) return;
      this.#bits[i] = bits;
      this.#hooks.status(i, bits);
    });
  }
}
