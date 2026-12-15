// 86Box's CD-ROM slot, as the worker drives it (pure: no workers, no DOM). 86Box polls
// workerApi.media.takeCdrom() once per pass of its run loop (external-sources/86Box/src/wasm/host_js.c), does the
// command (wasm_main.c frontend_cdrom) and answers with workerApi.media.cdromDone(drive, action, ok) in the same pass.
// One command is in flight at a time. The drive has a tray: an insert closes it on the new disc (the old one is
// reported ejected first), an eject opens it (the disc comes out), a close closes it empty. While the guest holds the
// disc in (PREVENT MEDIUM REMOVAL) an eject or a swap is refused and nothing changes. 86Box's status word
// (host_cdrom_status: the MediaStatus bits per drive) becomes the slot's bits; the disc going out without a command of
// ours is the guest's eject (or the page's eject button through the tray word): reported ejected, as for the Mac.
import { MediaAction, MediaStatus, type MediaActionWord } from '../vm/shared';

export interface PcCdHooks {
  /** Registers the entry's files as disks; the name of files[0] and the file count, or a reason it could not. */
  mount(entry: number): { name: string; size?: number; files?: number } | { error: string };
  unmount(entry: number): void;
  status(bits: number): void;
  rejected(entry: number, reason: string): void;
  ejected(entry: number): void;
  /** The tray opened or closed (whoever moved it): the page's drive animates. */
  tray(open: boolean): void;
}

/** What 86Box is told to do: 1 insert `name` (a disk-list name), 2 open the tray, 3 close it. */
export type PcCdCommand = { action: 1 | 2 | 3; drive: number; name: string };

export const PC_CD_REASONS = {
  locked: 'The PC is using the disc in the drive (a program locked it): eject it from inside the PC first.',
  noDrive: 'This PC has no CD-ROM drive.',
  badImage: '86Box could not read this disc image. It takes .iso and raw .bin (2048 or 2352-byte sectors) images, and single-file .chd, .aaruf.',
  multiFile: 'This disc image has more than one file (a .cue with its tracks): the PC takes a single-file image (.iso, .bin, .chd).',
  noFile: 'The disc image could not be opened in the emulator.',
};

/** Smaller than a CD sector is never a disc image. */
const MIN_SIZE = 2048;
type Queued = { action: number; entry: number; name?: string };
type Flight = { action: number; entry: number; old: number };

export class PcCdSlot {
  #hooks: PcCdHooks;
  #drive: number;
  #queue: Queued[] = [];
  #disc = -1;          // the entry in the drive, -1 none
  #bits = -1;          // last status bits reported
  #flight: Flight | null = null;

  constructor(drive: number, hooks: PcCdHooks) {
    this.#drive = drive;
    this.#hooks = hooks;
  }

  get disc(): number { return this.#disc; }

  /** A disc in the drive at power on (already mounted as `name`): handed to 86Box on its first pass, before the BIOS boots. */
  boot(entry: number, name: string) { this.#queue.push({ action: MediaAction.INSERT, entry, name }); }

  /** A media action taken from the input word, for this slot. */
  push(a: MediaActionWord) { this.#queue.push({ action: a.action, entry: a.entry }); }

  /** takeCdrom(): the next command for 86Box, or null (none waiting, or one still in flight). */
  take(): PcCdCommand | null {
    if (this.#flight) return null;
    while (this.#queue.length) {
      const q = this.#queue.shift()!;
      if (q.action === MediaAction.EJECT || q.action === MediaAction.TRAY_OPEN || q.action === MediaAction.TRAY_CLOSE) {
        const action = q.action === MediaAction.TRAY_CLOSE ? 3 : 2;
        this.#flight = { action, entry: -1, old: this.#disc };
        return { action, drive: this.#drive, name: '' };
      }
      if (q.action !== MediaAction.INSERT || q.entry < 0) continue;
      let name = q.name;
      if (name === undefined) {
        const m = this.#hooks.mount(q.entry);
        if ('error' in m) { this.#hooks.rejected(q.entry, m.error); continue; }
        const reason = (m.files ?? 1) > 1 ? PC_CD_REASONS.multiFile : m.size !== undefined && m.size < MIN_SIZE ? PC_CD_REASONS.badImage : null;
        if (reason) { this.#hooks.unmount(q.entry); this.#hooks.rejected(q.entry, reason); continue; }
        name = m.name;
      }
      this.#flight = { action: 1, entry: q.entry, old: this.#disc };
      return { action: 1, drive: this.#drive, name };
    }
    return null;
  }

  /**
   * cdromDone(drive, action, ok): 86Box did the command. ok: 1 done (for an insert: the disc is in), 0 the image was
   * refused (the drive is empty now), -1 no such drive, -2 the disc could not be given a file, -3 the guest holds the
   * disc in (nothing changed).
   */
  done(drive: number, action: number, ok: number) {
    const f = this.#flight;
    if (!f || drive !== this.#drive || f.action !== action) return;
    this.#flight = null;
    // The old disc came out (a swap, an eject; a refused image also leaves the drive empty).
    if ((ok === 1 || ok === 0) && f.old >= 0 && this.#disc === f.old) {
      this.#disc = -1;
      this.#hooks.unmount(f.old);
      this.#hooks.ejected(f.old);
    }
    if (f.action !== 1) return;
    if (ok === 1) { this.#disc = f.entry; return; }
    this.#hooks.unmount(f.entry);
    this.#hooks.rejected(f.entry, ok === -3 ? PC_CD_REASONS.locked : ok === -1 ? PC_CD_REASONS.noDrive
      : ok === -2 ? PC_CD_REASONS.noFile : PC_CD_REASONS.badImage);
  }

  /** 86Box's CD-ROM status word (byte i: MediaStatus bits of drive i). */
  status(word: number) {
    const bits = (word >>> (this.#drive * 8)) & 0xff;
    if (bits === this.#bits) return;
    const before = this.#bits;
    this.#bits = bits;
    // Out without a command of ours: the guest ejected it (or the eject button, through the tray word).
    if (!(bits & MediaStatus.PRESENT) && this.#disc >= 0 && !this.#flight) {
      const entry = this.#disc;
      this.#disc = -1;
      this.#hooks.unmount(entry);
      this.#hooks.ejected(entry);
    }
    this.#hooks.status(bits);
    if (before < 0 ? !!(bits & MediaStatus.TRAY_OPEN) : !!((before ^ bits) & MediaStatus.TRAY_OPEN)) this.#hooks.tray(!!(bits & MediaStatus.TRAY_OPEN));
  }
}
