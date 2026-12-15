// DingusPPC's CD slot, as the worker drives it (pure: no workers, no DOM). DingusPPC polls
// workerApi.disks.consumeCdromName() and then consumeCdromTrayAction() once per event poll
// (external-sources/dingusppc/core/hostevents_js.cpp), and refuses a disc while one is in (MEDIA_PRESENT).
// So a swap takes two polls: press the eject button (a tray action we hand out), and on the next poll either
// the tray opened (hand out the new name) or it did not (the guest locked the drive: reject).
import { CdromTrayAction, MediaAction, MediaStatus, type MediaActionWord } from '../vm/shared';

export interface CdSlotHooks {
  /** Registers the entry's files as disks; the name of files[0], or a reason it could not. */
  mount(entry: number): { name: string } | { error: string };
  unmount(entry: number): void;
  status(bits: number): void;
  rejected(entry: number, reason: string): void;
  ejected(entry: number): void;
}

export const CD_REASONS = {
  locked: 'The Mac is using the disc in the drive: eject it from the Mac first (Put Away, or drag it to the Trash).',
  present: 'A disc is already in the drive: eject it from the Mac first.',
  noDrive: 'This machine has no CD-ROM drive.',
  openFailed: 'DingusPPC could not open the image (it reads plain 2048-byte ISO and raw Mode 1 images).',
};

type Waiting =
  | { kind: 'insert'; entry: number; name: string }
  | { kind: 'swap'; entry: number; name: string; delivered: boolean }
  | { kind: 'eject'; delivered: boolean };

export class CdSlot {
  #hooks: CdSlotHooks;
  #queue: MediaActionWord[] = [];
  #disc: { entry: number; name: string } | null = null;
  #trayOpen = false;
  #locked = false;
  #waiting: Waiting | null = null;
  #tray = 0;

  constructor(hooks: CdSlotHooks) { this.#hooks = hooks; }

  /** A disc put in at power on (--cdr_img). */
  boot(entry: number, name: string) { this.#disc = { entry, name }; this.#emit(); }

  get disc(): number { return this.#disc?.entry ?? -1; }

  /** A media action taken from the input word, for this slot. */
  push(a: MediaActionWord) { this.#queue.push(a); }

  /** consumeCdromName(): the image DingusPPC should insert now, if any. */
  poll(): string | undefined {
    const w = this.#waiting;
    if (w?.kind === 'insert') {
      // No rejection came in the poll that handed it out: it is in.
      this.#waiting = null;
      this.#disc = { entry: w.entry, name: w.name };
      this.#locked = false;
      this.#emit();
    } else if (w) {
      if (!w.delivered) return undefined;   // the eject button has not been pressed yet
      this.#waiting = null;
      if (this.#disc) {
        // The button did nothing: the guest holds the drive locked.
        this.#locked = true;
        this.#emit();
        if (w.kind === 'swap') { this.#hooks.unmount(w.entry); this.#hooks.rejected(w.entry, CD_REASONS.locked); }
      } else if (w.kind === 'swap') {
        this.#waiting = { kind: 'insert', entry: w.entry, name: w.name };
        return w.name;
      }
    }
    while (!this.#waiting && this.#queue.length) {
      const a = this.#queue.shift()!;
      if (a.action === MediaAction.INSERT) {
        const m = this.#hooks.mount(a.entry);
        if ('error' in m) { this.#hooks.rejected(a.entry, m.error); continue; }
        if (this.#disc && !this.#trayOpen) {
          this.#tray = CdromTrayAction.EJECT_BUTTON;
          this.#waiting = { kind: 'swap', entry: a.entry, name: m.name, delivered: false };
          return undefined;
        }
        // Empty, or the tray is open (insert_image closes it; the button would only close it empty).
        this.#waiting = { kind: 'insert', entry: a.entry, name: m.name };
        return m.name;
      }
      if ((a.action === MediaAction.EJECT || a.action === MediaAction.TRAY_OPEN) && this.#disc && !this.#trayOpen) {
        this.#tray = CdromTrayAction.EJECT_BUTTON;
        this.#waiting = { kind: 'eject', delivered: false };
      } else if (a.action === MediaAction.TRAY_OPEN && !this.#trayOpen) {
        this.#tray = CdromTrayAction.EJECT_BUTTON;
      } else if (a.action === MediaAction.TRAY_CLOSE && this.#trayOpen) {
        this.#tray = CdromTrayAction.CLOSE;
      }
    }
    return undefined;
  }

  /** A tray action of ours for consumeCdromTrayAction() (after the page's own), taken once; 0 if none. */
  takeTray(): number {
    const t = this.#tray;
    this.#tray = 0;
    if (t && this.#waiting && this.#waiting.kind !== 'insert') this.#waiting.delivered = true;
    return t;
  }

  /** workerApi.cdromTrayChanged: opening the tray ejects the disc (the guest, the button, or our swap). */
  trayChanged(open: boolean) {
    this.#trayOpen = open;
    if (open && this.#disc) {
      const { entry } = this.#disc;
      this.#disc = null;
      this.#locked = false;
      this.#hooks.unmount(entry);
      this.#hooks.ejected(entry);
    }
    this.#emit();
  }

  /** DingusPPC's own insertion error (reportError): true if it was about our insert (then it is not a VM error). */
  insertError(message: string): boolean {
    if (!message.startsWith('Cannot insert CD-ROM image')) return false;
    const w = this.#waiting;
    if (w?.kind === 'insert') {
      this.#waiting = null;
      this.#hooks.unmount(w.entry);
      const reason = /eject the current media/.test(message) ? CD_REASONS.present
        : /no CD-ROM drive/.test(message) ? CD_REASONS.noDrive : CD_REASONS.openFailed;
      this.#hooks.rejected(w.entry, reason);
    }
    return true;
  }

  #emit() {
    this.#hooks.status((this.#disc ? MediaStatus.PRESENT : 0) | (this.#trayOpen ? MediaStatus.TRAY_OPEN : 0) |
      (this.#locked && this.#disc ? MediaStatus.LOCKED : 0));
  }
}
