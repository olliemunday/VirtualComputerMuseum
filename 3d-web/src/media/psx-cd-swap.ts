// The PlayStation's CD slot, as the worker drives it (pure: no workers, no DOM). SwanStation's frontend
// (emulators/ps1/vm/src/swanstation_main.c) polls workerApi.media.takeDisc() once per frame, and once before the first
// frame, does the command through the core's libretro disk control and answers with discDone(action, ok) in the same
// pass. One command is in flight at a time. The console's lid is the page's (hinged-lid.ts): the slot has no tray state,
// only whether a disc is in. An insert puts the new disc in (the old one is reported ejected first), an eject takes it
// out. A disc in at power on is handed over before the first frame, so the BIOS boots it; one put in later into a console
// that has had no disc since power on resets it (the frontend), so it boots too. Multi-file images (a .cue with its
// .bin tracks) are fine: the .cue is files[0] and the core finds its tracks among the disks by name.
import { MediaAction, MediaStatus, type MediaActionWord } from '../vm/shared';

export interface PsxCdHooks {
  /** Registers the entry's files as disks; the name of files[0], or a reason it could not. */
  mount(entry: number): { name: string; size?: number } | { error: string };
  unmount(entry: number): void;
  status(bits: number): void;
  rejected(entry: number, reason: string): void;
  ejected(entry: number): void;
}

/** What SwanStation is told to do: 1 insert `name` (a disk-list name), 2 take the disc out. */
export type PsxCdCommand = { action: 1 | 2; name: string };

export const PSX_CD_REASONS = {
  badImage: 'The PlayStation could not read this disc image. It takes .cue (with its .bin tracks), .chd, .bin, .img, .iso, .ecm, .mds and .pbp images.',
};

/** Smaller than a CD sector is never a disc image. */
const MIN_SIZE = 2048;
type Queued = { action: number; entry: number; name?: string };
type Flight = { action: 1 | 2; entry: number; old: number };

export class PsxCdSlot {
  #hooks: PsxCdHooks;
  #queue: Queued[] = [];
  #disc = -1;          // the entry in the drive, -1 none
  #flight: Flight | null = null;

  constructor(hooks: PsxCdHooks) { this.#hooks = hooks; }

  get disc(): number { return this.#disc; }

  /** A disc in at power on (already mounted as `name`): handed over before the first frame. */
  boot(entry: number, name: string) { this.#queue.push({ action: MediaAction.INSERT, entry, name }); }

  /** A media action taken from the input word, for this slot. */
  push(a: MediaActionWord) { this.#queue.push({ action: a.action, entry: a.entry }); }

  /** takeDisc(): the next command, or null (none waiting, or one still in flight). */
  take(): PsxCdCommand | null {
    if (this.#flight) return null;
    while (this.#queue.length) {
      const q = this.#queue.shift()!;
      if (q.action === MediaAction.EJECT || q.action === MediaAction.TRAY_OPEN) {
        if (this.#disc < 0) { this.#hooks.status(0); continue; }   // (nothing in: nothing to do)
        this.#flight = { action: 2, entry: -1, old: this.#disc };
        return { action: 2, name: '' };
      }
      if (q.action !== MediaAction.INSERT || q.entry < 0) continue;
      let name = q.name;
      if (name === undefined) {
        const m = this.#hooks.mount(q.entry);
        if ('error' in m) { this.#hooks.rejected(q.entry, m.error); continue; }
        if (m.size !== undefined && m.size < MIN_SIZE && !/\.(cue|m3u|mds|ccd)$/i.test(m.name)) {
          this.#hooks.unmount(q.entry);
          this.#hooks.rejected(q.entry, PSX_CD_REASONS.badImage);
          continue;
        }
        name = m.name;
      }
      this.#flight = { action: 1, entry: q.entry, old: this.#disc };
      return { action: 1, name };
    }
    return null;
  }

  /** discDone(action, ok): SwanStation did the command. ok 1 done (an insert: the disc is in), 0 the image was refused (the drive is empty). */
  done(action: number, ok: number) {
    const f = this.#flight;
    if (!f || f.action !== action) return;
    this.#flight = null;
    // The old disc came out (a swap or an eject; a refused image also leaves the drive empty).
    if (f.old >= 0 && this.#disc === f.old) {
      this.#disc = -1;
      this.#hooks.unmount(f.old);
      this.#hooks.ejected(f.old);
    }
    if (f.action === 1) {
      if (ok === 1) this.#disc = f.entry;
      else { this.#hooks.unmount(f.entry); this.#hooks.rejected(f.entry, PSX_CD_REASONS.badImage); }
    }
    this.#hooks.status(this.#disc >= 0 ? MediaStatus.PRESENT : 0);
  }
}
