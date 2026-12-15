// The emulator worker's side of the media library (docs/media-plan.md): takes media actions from the input word,
// turns media table entries into MediaDisks in the worker's disk list, and reports slot state to the page.
// Wired: DingusPPC's CD (media/cd-swap.ts), 86Box's floppy drives (media/floppy-swap.ts) and its CD-ROM drive
// (media/pc-cd-swap.ts), Snow's floppy drive (media/snow-floppy-swap.ts), the Apple II's two Disk II drives (FloppySlots, as
// 86Box's: apple2.js takes the commands), SwanStation's CD (media/psx-cd-swap.ts); other emulators' actions stay unread.
import { MailboxClient } from '../media/mailbox';
import { MediaDisk } from '../media/media-disk';
import { CdSlot } from '../media/cd-swap';
import { FloppySlots, floppyFsName, APPLE2_FLOPPY_REASONS, type FloppyCommand } from '../media/floppy-swap';
import { SnowFloppySlot } from '../media/snow-floppy-swap';
import { PcCdSlot, PC_CD_REASONS, type PcCdCommand } from '../media/pc-cd-swap';
import { PsxCdSlot, type PsxCdCommand } from '../media/psx-cd-swap';
import { kindDef } from '../media/kinds';
import {
  InputAddr, MediaStatus, readMediaEntry, mediaDiskName, setMediaStatus, unpackMediaAction,
  type WorkerConfig, type WorkerMessage,
} from './shared';

/** What MediaPort needs of the worker's DisksApi. */
export interface MediaDiskList { add(disk: MediaDisk): void; remove(name: string): void }

const CD_KIND = kindDef('cd')!.code;
const FLOPPY_KINDS = [kindDef('floppy-3.5')!.code, kindDef('floppy-5.25')!.code];

export class MediaPort {
  #config: NonNullable<WorkerConfig['media']>;
  #input: Int32Array;
  #disks: MediaDiskList;
  #post: (m: WorkerMessage) => void;
  #mb: MailboxClient;
  #mounted = new Map<number, string[]>();   // entry -> disk names
  #cd: { slot: number; cd: CdSlot } | null = null;
  #fd: FloppySlots | null = null;
  #pcCd: { slot: number; cd: PcCdSlot } | null = null;
  #snowFd: { slot: number; fd: SnowFloppySlot } | null = null;
  #psxCd: { slot: number; cd: PsxCdSlot } | null = null;

  constructor(config: WorkerConfig, input: Int32Array, disks: MediaDiskList, post: (m: WorkerMessage) => void) {
    this.#config = config.media!;
    this.#input = input;
    this.#disks = disks;
    this.#post = post;
    this.#mb = new MailboxClient(this.#config.mailbox);
    if (config.emulator === 'dingusppc') {
      const slot = this.#config.slots.findIndex((s) => s.accepts.includes(CD_KIND));
      if (slot >= 0) this.#cd = { slot, cd: this.#cdSlot(slot) };
    }
    if (config.emulator === '86box' || config.emulator === 'apple2') {
      const fd = this.#config.slots.map((s) => (s.accepts.some((k) => FLOPPY_KINDS.includes(k)) ? { drive: s.drive, accepts: s.accepts } : null));
      if (fd.some(Boolean)) this.#fd = this.#floppySlots(fd, config.emulator === 'apple2' ? APPLE2_FLOPPY_REASONS : undefined);
      const cd = this.#config.slots.findIndex((s) => s.accepts.includes(CD_KIND));
      if (cd >= 0) this.#pcCd = { slot: cd, cd: this.#pcCdSlot(cd) };
    }
    if (config.emulator === 'snow') {
      const slot = this.#config.slots.findIndex((s) => s.accepts.some((k) => FLOPPY_KINDS.includes(k)));
      if (slot >= 0) this.#snowFd = { slot, fd: this.#snowFloppySlot(slot) };
    }
    if (config.emulator === 'swanstation') {
      const slot = this.#config.slots.findIndex((s) => s.accepts.includes(CD_KIND));
      if (slot >= 0) this.#psxCd = { slot, cd: this.#psxCdSlot(slot) };
    }
  }

  /** Media in the slots at power on: registers their disks (before the emulator opens them by name). */
  boot() {
    for (const b of this.#config.boot ?? []) {
      const slot = this.#config.slots.findIndex((s) => s.id === b.slot);
      const m = this.mount(b.entry);
      if ('error' in m) { this.#post({ type: 'media_rejected', slot: b.slot, reason: m.error, entry: b.entry }); continue; }
      if (this.#cd && this.#cd.slot === slot) this.#cd.cd.boot(b.entry, m.name);
      if (this.#snowFd && this.#snowFd.slot === slot) this.#snowFd.fd.boot(b.entry, m.name);
      if (this.#psxCd && this.#psxCd.slot === slot) this.#psxCd.cd.boot(b.entry, m.name);
      if (this.#pcCd && this.#pcCd.slot === slot) {
        if (m.files > 1) { this.unmount(b.entry); this.#post({ type: 'media_rejected', slot: b.slot, reason: PC_CD_REASONS.multiFile, entry: b.entry }); }
        else this.#pcCd.cd.boot(b.entry, m.name);
      }
      if (this.#fd?.has(slot)) {
        const e = readMediaEntry(this.#config.table, b.entry);
        this.#fd.boot(slot, b.entry, m.name, !e?.writable, e?.files[0]?.size);
      }
    }
  }

  /** The raw action word, taken once (for emulators that read it themselves). */
  consumeAction(): number { return Atomics.exchange(this.#input, InputAddr.mediaActionAddr, 0); }

  /** DingusPPC: workerApi.disks.consumeCdromName(). */
  consumeCdromName(): string | undefined {
    if (!this.#cd) return undefined;
    this.#drain();
    return this.#cd.cd.poll();
  }

  /** Snow: workerApi.disks.consumeFloppyName(). */
  consumeFloppyName(): string | undefined {
    if (!this.#snowFd) return undefined;
    this.#drain();
    return this.#snowFd.fd.poll();
  }

  /** Snow: a line of its log (worker.ts printErr), for the Mac's floppy ejects. */
  emulatorLog(line: string) { this.#snowFd?.fd.log(line); }

  /** DingusPPC: our own tray action (an eject button press for a swap or eject), after the page's. */
  takeTray(): number { return this.#cd?.cd.takeTray() ?? 0; }

  trayChanged(open: boolean) { this.#cd?.cd.trayChanged(open); }

  /** True if the emulator's error was a media refusal (reported as media_rejected, not as a VM error). */
  interceptError(message: string): boolean {
    return (this.#cd?.cd.insertError(message) ?? false) || (this.#snowFd?.fd.insertError(message) ?? false);
  }

  /**
   * 86Box (host_js.c, every pass): the next floppy command, with the disk-list name and the file name 86Box opens
   * (`/disks/<path>`; `.img` added when 86Box would not know the extension). Null when there is none.
   */
  takeFloppy(): (FloppyCommand & { path: string }) | null {
    if (!this.#fd) return null;
    this.#drain();
    const c = this.#fd.take();
    return c && { ...c, path: c.name ? floppyFsName(c.name) : '' };
  }

  /** 86Box did the floppy command: ok 1 done (disk in, for an insert), 0 image refused, -1 no such drive. */
  floppyDone(drive: number, action: number, ok: number) { this.#fd?.done(drive, action, ok); }

  /** 86Box's floppy status word changed (worker.ts floppyStatus). */
  floppyStatus(word: number) { this.#fd?.status(word); }

  /**
   * 86Box (host_js.c, every pass, after the page's tray word): the next CD-ROM command (1 insert, 2 open the tray,
   * 3 close it), with the disk-list name and the file name 86Box opens (`/disks/<path>`). Null when there is none.
   */
  takeCdrom(): (PcCdCommand & { path: string }) | null {
    if (!this.#pcCd) return null;
    this.#drain();
    const c = this.#pcCd.cd.take();
    return c && { ...c, path: c.name };
  }

  /** SwanStation (every frame, and before the first): the next CD command (1 insert, 2 take the disc out), or null. */
  takeDisc(): PsxCdCommand | null {
    if (!this.#psxCd) return null;
    this.#drain();
    return this.#psxCd.cd.take();
  }

  /** SwanStation did the CD command: ok 1 done, 0 the image could not be opened. */
  discDone(action: number, ok: number) { this.#psxCd?.cd.done(action, ok); }

  /** 86Box did the CD-ROM command: ok 1 done, 0 image refused, -1 no such drive, -2 no file, -3 the guest locked it. */
  cdromDone(drive: number, action: number, ok: number) { this.#pcCd?.cd.done(drive, action, ok); }

  /** 86Box's CD-ROM status word changed (worker.ts cdromStatus); false if no slot of ours takes it. */
  cdromStatus(word: number): boolean {
    if (!this.#pcCd) return false;
    this.#pcCd.cd.status(word);
    return true;
  }

  mount(entry: number): { name: string; size: number; files: number } | { error: string } {
    const e = readMediaEntry(this.#config.table, entry);
    if (!e || !e.files.length) return { error: 'The media went missing before it reached the drive.' };
    this.unmount(entry);
    const names = e.files.map((f, i) => {
      const name = mediaDiskName(e, i, f.name);
      this.#disks.add(new MediaDisk(name, this.#mb, e.handle, i, f.size, e.writable, (msg) => {
        console.warn(msg);
        this.#post({ type: 'note', text: msg });
      }));
      return name;
    });
    this.#mounted.set(entry, names);
    return { name: names[0], size: e.files[0].size, files: names.length };
  }

  unmount(entry: number) {
    for (const name of this.#mounted.get(entry) ?? []) this.#disks.remove(name);
    this.#mounted.delete(entry);
  }

  /** Moves a waiting action for a slot we drive into its queue (others stay in the word for their emulator). */
  #drain() {
    const w = Atomics.load(this.#input, InputAddr.mediaActionAddr);
    if (!w) return;
    const a = unpackMediaAction(w);
    const cd = !!this.#cd && a.slot === this.#cd.slot, fd = !!this.#fd?.has(a.slot), pcCd = !!this.#pcCd && a.slot === this.#pcCd.slot;
    const snowFd = !!this.#snowFd && a.slot === this.#snowFd.slot, psxCd = !!this.#psxCd && a.slot === this.#psxCd.slot;
    if (!cd && !fd && !pcCd && !snowFd && !psxCd) return;
    if (Atomics.compareExchange(this.#input, InputAddr.mediaActionAddr, w, 0) !== w) return;
    if (cd) this.#cd!.cd.push(a); else if (pcCd) this.#pcCd!.cd.push(a); else if (snowFd) this.#snowFd!.fd.push(a);
    else if (psxCd) this.#psxCd!.cd.push(a); else this.#fd!.push(a);
  }

  #postStatus(slot: number, bits: number) {
    setMediaStatus(this.#input, slot, bits);
    this.#post({
      type: 'media', slot: this.#config.slots[slot].id, present: !!(bits & MediaStatus.PRESENT), trayOpen: !!(bits & MediaStatus.TRAY_OPEN),
      locked: !!(bits & MediaStatus.LOCKED), busy: !!(bits & MediaStatus.BUSY),
    });
  }

  #floppySlots(slots: ({ drive: number; accepts: number[] } | null)[], reasons?: typeof APPLE2_FLOPPY_REASONS): FloppySlots {
    const id = (slot: number) => this.#config.slots[slot].id;
    return new FloppySlots(slots, {
      mount: (entry) => this.mount(entry),
      unmount: (entry) => this.unmount(entry),
      rejected: (slot, entry, reason) => this.#post({ type: 'media_rejected', slot: id(slot), reason, entry }),
      ejected: (slot, entry) => this.#post({ type: 'media_ejected', slot: id(slot), entry }),
      status: (slot, bits) => this.#postStatus(slot, bits),
    }, reasons);
  }

  #pcCdSlot(slot: number): PcCdSlot {
    const id = this.#config.slots[slot].id;
    return new PcCdSlot(this.#config.slots[slot].drive, {
      mount: (entry) => this.mount(entry),
      unmount: (entry) => this.unmount(entry),
      rejected: (entry, reason) => this.#post({ type: 'media_rejected', slot: id, reason, entry }),
      ejected: (entry) => this.#post({ type: 'media_ejected', slot: id, entry }),
      status: (bits) => this.#postStatus(slot, bits),
      tray: (open) => this.#post({ type: 'cdrom_tray', open }),
    });
  }

  #snowFloppySlot(slot: number): SnowFloppySlot {
    const id = this.#config.slots[slot].id;
    return new SnowFloppySlot({
      mount: (entry) => this.mount(entry),
      unmount: (entry) => this.unmount(entry),
      rejected: (entry, reason) => this.#post({ type: 'media_rejected', slot: id, reason, entry }),
      ejected: (entry) => this.#post({ type: 'media_ejected', slot: id, entry }),
      status: (bits) => this.#postStatus(slot, bits),
    });
  }

  #psxCdSlot(slot: number): PsxCdSlot {
    const id = this.#config.slots[slot].id;
    return new PsxCdSlot({
      mount: (entry) => this.mount(entry),
      unmount: (entry) => this.unmount(entry),
      rejected: (entry, reason) => this.#post({ type: 'media_rejected', slot: id, reason, entry }),
      ejected: (entry) => this.#post({ type: 'media_ejected', slot: id, entry }),
      status: (bits) => this.#postStatus(slot, bits),
    });
  }

  #cdSlot(slot: number): CdSlot {
    const id = this.#config.slots[slot].id;
    return new CdSlot({
      mount: (entry) => this.mount(entry),
      unmount: (entry) => this.unmount(entry),
      rejected: (entry, reason) => this.#post({ type: 'media_rejected', slot: id, reason, entry }),
      ejected: (entry) => this.#post({ type: 'media_ejected', slot: id, entry }),
      status: (bits) => this.#postStatus(slot, bits),
    });
  }
}
