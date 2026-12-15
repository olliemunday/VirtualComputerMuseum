// Snow's floppy slot (the Macintosh 128K), as the worker drives it (pure: no workers, no DOM). Snow polls
// workerApi.disks.consumeFloppyName() every tick (snow frontend_im/src/floppy_manager.rs): it reads the whole image
// at once (DiskHandle::read_all), puts it in the first free drive that takes its format, and waits while every drive
// is full. It never writes the image back (changes last until the Mac ejects it). It has no call for an eject either
// way, but it logs both (worker.ts printErr -> log()): "Drive N: floppy image '<name>' queued" when our disk goes into
// drive N, and "Drive N: disk ejected" when the Mac ejects it (File > Eject, dragging it to the Trash, shutting down).
// So: once Snow has the disk, only the Mac can eject it. The Mac's eject frees the slot (the disk comes out); the
// page's eject or a swap is refused then, as a guest-locked drive is (LOCKED). Before Snow has taken it, an eject or
// swap just takes it back. Snow's refusals come back as reportError ("Failed to open floppy", "Cannot load floppy
// image", "Could not insert floppy"): they turn the insert into a rejection.
import { MediaAction, MediaStatus, type MediaActionWord } from '../vm/shared';

export interface SnowFloppyHooks {
  /** Registers the entry's files as disks; the name of files[0], or a reason it could not. */
  mount(entry: number): { name: string } | { error: string };
  unmount(entry: number): void;
  status(bits: number): void;
  rejected(entry: number, reason: string): void;
  ejected(entry: number): void;
}

export const SNOW_FLOPPY_REASONS = {
  badImage: 'Snow could not read this floppy image. It takes Disk Copy 4.2 images and raw 400K / 800K Mac disks (.dsk, .img, .image), and MOOF / WOZ / A2R flux images.',
  noDrive: 'This Mac has no drive for that disk (the Macintosh 128K reads only 400K single-sided disks).',
  inUse: 'The Mac has a disk in its drive: eject it from the Mac first (File > Eject, or drag it to the Trash).',
};

export class SnowFloppySlot {
  #hooks: SnowFloppyHooks;
  #queue: MediaActionWord[] = [];
  #disk: { entry: number; name: string } | null = null;
  /** Handed to Snow and not refused yet (a refusal comes back as reportError in the same tick). */
  #pending: string[] = [];
  /** Snow's drive holding our disk (from its log), or null while Snow has not taken it. */
  #drive: number | null = null;
  /** The page asked for an eject while the Mac holds the disk. */
  #locked = false;

  constructor(hooks: SnowFloppyHooks) { this.#hooks = hooks; }

  /** A disk in the slot at power on: handed to Snow on its first poll. */
  boot(entry: number, name: string) {
    this.#disk = { entry, name };
    this.#pending.push(name);
    this.#emit();
  }

  push(a: MediaActionWord) { this.#queue.push(a); }

  /** consumeFloppyName(): the image Snow should insert now, if any. */
  poll(): string | undefined {
    while (this.#queue.length) {
      const a = this.#queue.shift()!;
      if (a.action === MediaAction.INSERT) {
        if (this.#disk && this.#drive !== null) { this.#hooks.rejected(a.entry, SNOW_FLOPPY_REASONS.inUse); this.#lock(); continue; }
        const m = this.#hooks.mount(a.entry);
        if ('error' in m) { this.#hooks.rejected(a.entry, m.error); continue; }
        this.#takeOut();
        this.#disk = { entry: a.entry, name: m.name };
        this.#pending.push(m.name);
        this.#emit();
      } else if (a.action === MediaAction.EJECT && this.#disk) {
        if (this.#drive !== null) { this.#lock(); continue; }
        this.#takeOut();
        this.#emit();
      }
    }
    return this.#pending.shift();
  }

  /** A line of Snow's log: which drive our disk went into, and the Mac's ejects. */
  log(line: string) {
    const queued = /Drive (\d+): floppy image '(.*)' queued/.exec(line);
    if (queued) {
      if (this.#disk && queued[2] === this.#disk.name) this.#drive = Number(queued[1]);
      return;
    }
    const ejected = /Drive (\d+): disk ejected/.exec(line);
    if (ejected && this.#disk && this.#drive === Number(ejected[1])) {
      this.#drive = null;
      this.#takeOut();
      this.#emit();
    }
  }

  /** Snow's own error (reportError): true if it was about a floppy (then it is not a VM error). */
  insertError(message: string): boolean {
    if (!/^(Failed to open floppy|Cannot load floppy image|Could not insert floppy|Failed to insert floppy)/.test(message)) return false;
    // Ours if it names the disk in the slot; Snow quotes the disk-list name.
    if (this.#disk && message.includes(this.#disk.name)) {
      const { entry } = this.#disk;
      this.#disk = null;
      this.#drive = null;
      this.#hooks.unmount(entry);
      this.#hooks.rejected(entry, /no compatible drive/.test(message) ? SNOW_FLOPPY_REASONS.noDrive : SNOW_FLOPPY_REASONS.badImage);
      this.#emit();
    }
    return true;
  }

  /** Takes the disk in the slot out (Snow has already read it: nothing of it is needed any more). */
  #takeOut() {
    if (!this.#disk) return;
    const { entry, name } = this.#disk;
    this.#disk = null;
    this.#drive = null;
    this.#locked = false;
    this.#pending = this.#pending.filter((n) => n !== name);
    this.#hooks.unmount(entry);
    this.#hooks.ejected(entry);
  }

  /** Refused: the Mac holds the disk. LOCKED goes out again each time, so the page says why each time. */
  #lock() {
    if (this.#locked) this.#hooks.status(MediaStatus.PRESENT);   // (a change, so the page hears it again)
    this.#locked = true;
    this.#emit();
  }

  #emit() { this.#hooks.status(this.#disk ? MediaStatus.PRESENT | (this.#locked ? MediaStatus.LOCKED : 0) : 0); }
}
