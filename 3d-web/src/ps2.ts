// The PlayStation 2: a native emulator process of the desktop app (3d-web/desktop, src/vm/native.ts; protocol in
// docs/native-app-protocol.md, "PlayStation 2"). On the website there is no backend and the console is only shown.
//
// Picture: each FRAME (any size: the PS2 changes resolution as it goes) is drawn into a canvas that is the screen
// texture. Sound: AUDIO chunks go into a ring buffer played by the same audio worklet as the wasm VMs (vm/host.ts).
// Input: the keyboard (while the TV has it: captureGameCubeKeys) and any Gamepad API pad (standard mapping) make up
// the PAD state of port 0 (a second pad: port 1); a change is sent at once.
import { clearScreen, markScreenDirty, setScreenSource } from './screen';
import { startNative, PAD, NATIVE_RESET, NATIVE_EJECT, type NativeVm } from './vm/native';
import { createAudio, emitVmMedia, registerSlotVm, type Vm } from './vm/host';
import { createRingBuffer, RingBuffer } from './vm/ring-buffer';
import type { MediaItem, SlotSpec } from './media/types';
import { bytesId, prepareItem } from './media/prepare';

export type Ps2Status = 'stopped' | 'starting' | 'running' | 'error';
export type Ps2 = {
  readonly status: Ps2Status;
  /** Frames drawn, AUDIO chunks received and the picture size (for the self test and troubleshooting). */
  readonly stats: { frames: number; audio: number; width: number; height: number; rate: number; peak: number };
  /**
   * Start, with a disc: a library item that has a file in the app's data folder, or such a path (media/...) as is.
   * Call from the power click (unlocks sound). A promise of one is fine (the sound is set up before it is awaited).
   */
  start(disc?: MediaItem | string | null | Promise<MediaItem | string | null | undefined>): Promise<void>;
  stop(): void;
  reset(): void;
  eject(): void;
  /** Keyboard codes: arrows = D-pad, Z/X/A/S = Cross/Circle/Square/Triangle, Enter = Start, Shift = Select, Q/W/E/R = L1/R1/L2/R2, C/V = L3/R3, I/J/K/L = left stick. */
  key(down: boolean, code: string): boolean;
  releaseKeys(): void;
};

const KEYS: Record<string, number> = {
  ArrowUp: PAD.up, ArrowDown: PAD.down, ArrowLeft: PAD.left, ArrowRight: PAD.right,
  KeyZ: PAD.cross, KeyX: PAD.circle, KeyA: PAD.square, KeyS: PAD.triangle,
  Enter: PAD.start, ShiftLeft: PAD.select, ShiftRight: PAD.select,
  KeyQ: PAD.l1, KeyW: PAD.r1, KeyE: PAD.l2, KeyR: PAD.r2, KeyC: PAD.l3, KeyV: PAD.r3,
};
const STICK_KEYS: Record<string, [axis: 0 | 1, dir: -1 | 1]> = { KeyJ: [0, -1], KeyL: [0, 1], KeyI: [1, -1], KeyK: [1, 1] };
// Gamepad API standard mapping, button index -> PAD bit.
const GAMEPAD = [PAD.cross, PAD.circle, PAD.square, PAD.triangle, PAD.l1, PAD.r1, PAD.l2, PAD.r2,
  PAD.select, PAD.start, PAD.l3, PAD.r3, PAD.up, PAD.down, PAD.left, PAD.right];
const CENTRE = 0x80808080;
const axisByte = (v: number) => Math.max(0, Math.min(255, Math.round((v + 1) * 127.5)));
const packSticks = (lx: number, ly: number, rx: number, ry: number) => (lx | (ly << 8) | (rx << 16) | (ry << 24)) >>> 0;

/** The disc as the app's data folder path (media/...), or null when it has no file there (a linked or stored file). */
async function discPath(item: MediaItem, note: (t: string) => void): Promise<string | null> {
  const f = item.files[0];
  if (!f) return null;
  if (f.source.type === 'native') return f.source.path;
  if (f.source.type === 'remote') {
    const ready = await prepareItem(item, note);
    if (typeof ready === 'string') throw new Error(ready);
    return `${bytesId(item)}/${f.source.name}`;
  }
  return null;
}

export function initPs2(callbacks: { onStatus?: (s: Ps2Status, detail?: string) => void } = {}): Ps2 {
  let status: Ps2Status = 'stopped';
  let vm: NativeVm | null = null;
  const stats = { frames: 0, audio: 0, width: 0, height: 0, rate: 0, peak: 0 };
  const set = (s: Ps2Status, detail?: string) => { status = s; callbacks.onStatus?.(s, detail); };

  const picture = document.createElement('canvas');
  picture.width = 640; picture.height = 448;
  const ctx = picture.getContext('2d', { alpha: false })!;
  let latest: { width: number; height: number; data: Uint8Array } | null = null, raf = 0;
  const present = () => {
    raf = 0;
    const f = latest;
    if (!f) return;
    latest = null;
    if (picture.width !== f.width || picture.height !== f.height) { picture.width = f.width; picture.height = f.height; }
    const bytes = new Uint8ClampedArray(f.data.buffer as ArrayBuffer, f.data.byteOffset, f.width * f.height * 4);
    ctx.putImageData(new ImageData(bytes, f.width, f.height), 0, 0);
    stats.width = f.width; stats.height = f.height;
    markScreenDirty();
    stats.frames++;
  };

  // --- input: keyboard and gamepads fold into one state per port; only changes go out.
  const keyBits = new Set<string>();
  const stickKeys = new Set<string>();
  const sent = [{ buttons: 0, sticks: CENTRE }, { buttons: 0, sticks: CENTRE }];
  const keyState = () => {
    let buttons = 0;
    for (const c of keyBits) buttons |= KEYS[c];
    const axis = [0, 0];
    for (const c of stickKeys) { const [a, d] = STICK_KEYS[c]; axis[a] += d; }
    return { buttons, sticks: packSticks(axisByte(axis[0]), axisByte(axis[1]), 0x80, 0x80) };
  };
  const padState = (gp: Gamepad) => {
    let buttons = 0;
    GAMEPAD.forEach((bit, i) => { if (gp.buttons[i]?.pressed) buttons |= bit; });
    const ax = (i: number) => axisByte(gp.axes[i] ?? 0);
    return { buttons, sticks: packSticks(ax(0), ax(1), ax(2), ax(3)) };
  };
  const update = () => {
    if (!vm) return;
    const pads = typeof navigator.getGamepads === 'function' ? navigator.getGamepads().filter((g): g is Gamepad => !!g?.connected) : [];
    const k = keyState();
    const states = [0, 1].map((port) => {
      const g = pads[port] ? padState(pads[port]) : null;
      if (port === 1) return g ?? { buttons: 0, sticks: CENTRE };
      // Port 0: the keyboard and the first pad together (the pad's sticks win unless keys move one).
      if (!g) return k;
      return { buttons: k.buttons | g.buttons, sticks: stickKeys.size ? k.sticks : g.sticks };
    });
    states.forEach((s, port) => {
      if (s.buttons === sent[port].buttons && s.sticks === sent[port].sticks) return;
      sent[port] = s;
      vm!.pad(port as 0 | 1, s.buttons, s.sticks);
    });
  };
  let poll = 0;
  const pollPads = () => { update(); poll = requestAnimationFrame(pollPads); };

  // --- sound: the wasm VMs' worklet, fed here (one producer: this page; one consumer: the worklet).
  let audio: ReturnType<typeof createAudio> | null = null, ring: RingBuffer | null = null, rate = 0;
  const onGesture = () => audio?.resume();

  let starts = 0;   // bumped by every start and stop: a start still waiting for its disc gives up when it changes
  async function start(given?: MediaItem | string | null | Promise<MediaItem | string | null | undefined>) {
    if (status === 'starting' || status === 'running') return;
    const gen = ++starts;
    set('starting');
    const ringBuffer = createRingBuffer(2 * 2 * 48000 / 4);   // 0.25 s of 48 kHz stereo s16
    ring = new RingBuffer(ringBuffer);
    audio = createAudio(ringBuffer, false, () => {});
    window.addEventListener('pointerdown', onGesture, { capture: true, passive: true });
    window.addEventListener('keydown', onGesture, { capture: true, passive: true });
    const disc = given instanceof Promise ? await given.catch(() => null) : given;
    if (gen !== starts) return;   // stopped (or restarted) meanwhile
    let path: string | null = null;
    if (typeof disc === 'string') path = disc;
    else if (disc) {
      try { path = await discPath(disc, (t) => callbacks.onStatus?.('starting', t)); }
      catch (e) { console.warn('PS2: disc not usable:', e instanceof Error ? e.message : e); }
      if (!path) console.warn(`PS2: "${disc.name}" has no file in the app's data folder; starting without a disc`);
      if (gen !== starts || status !== 'starting') return;   // stopped (or restarted) meanwhile
    }
    const v = vm = startNative('ps2', path ? { disc: path } : {});
    if (!v) { stop(); set('error', 'The PlayStation 2 needs the Virtual Computer Museum desktop app.'); return; }
    setScreenSource(picture);
    v.onFrame((f) => {
      if (vm !== v) return;
      if (status === 'starting') set('running');
      latest = f;
      if (!raf) raf = requestAnimationFrame(present);
    });
    v.onAudio(({ sampleRate, channels, pcm }) => {
      if (vm !== v || !ring || !audio) return;
      stats.audio++; stats.rate = sampleRate;
      { const v = new DataView(pcm); let p = 0; for (let i = 0; i + 1 < v.byteLength; i += 64) p = Math.max(p, Math.abs(v.getInt16(i, true))); stats.peak = p; }   // loudest sample (sparse), for the self test
      if (sampleRate !== rate) { rate = sampleRate; audio.setFormat({ sampleRate, sampleSize: 16, channels, littleEndian: true }); }
      ring.push(new Uint8Array(pcm));   // dropped when full: the emulator paces itself
    });
    v.onLog((line) => { if (/error|fail/i.test(line)) console.warn('PS2:', line); });
    v.onExit((e) => {
      if (vm !== v) return;
      const why = e.error ?? (e.code ? (e.message || `The emulator exited with code ${e.code}.`) : e.signal ? `The emulator was killed (${e.signal}).` : '');
      stop();
      if (why) set('error', why);
    });
    sent[0] = { buttons: 0, sticks: CENTRE }; sent[1] = { buttons: 0, sticks: CENTRE };
    v.pad(0, 0, CENTRE); v.pad(1, 0, CENTRE);
    poll = requestAnimationFrame(pollPads);
  }

  function stop() {
    starts++;
    const v = vm;
    vm = null;
    v?.stop();
    cancelAnimationFrame(poll); cancelAnimationFrame(raf); poll = raf = 0; latest = null;
    audio?.close(); audio = null; ring = null; rate = 0;
    window.removeEventListener('pointerdown', onGesture, { capture: true });
    window.removeEventListener('keydown', onGesture, { capture: true });
    keyBits.clear(); stickKeys.clear();
    if (status !== 'error') set('stopped');
    clearScreen();
  }

  return {
    get status() { return status; },
    stats,
    start,
    stop,
    reset: () => vm?.command(NATIVE_RESET),
    eject: () => vm?.command(NATIVE_EJECT),
    key(down, code) {
      if (code in KEYS) { if (down) keyBits.add(code); else keyBits.delete(code); }
      else if (code in STICK_KEYS) { if (down) stickKeys.add(code); else stickKeys.delete(code); }
      else return false;
      update();
      return true;
    },
    releaseKeys() { keyBits.clear(); stickKeys.clear(); update(); },
  };
}

// ---- The disc tray as a media slot (media/slots.ts, the panel's "Insert into…") -----------------------------------
// The PS2 is not a wasm Vm: this adapter gives media/slots.ts the slot part of one (its definition, slots, insert, eject,
// what is in), registered while the console is on show (vm/host.ts registerSlotVm). It takes discs while off too: they
// are recorded in the slot state and boot at power on. v1: a disc put in or taken out while it runs restarts the
// emulator with the new disc (or none); the protocol's COMMAND 3 (a live disc swap) is reserved for later.

export const PS2_SLOTS: SlotSpec[] = [{ id: 'disc0', accepts: ['dvd', 'cd'], drive: 0, label: 'Disc tray', hot: true }];
/** What media/scene.ts and media/slots.ts need of the PS2's "VM" (its slot state is kept under this id). */
export const PS2_VM_DEF = { id: 'ps2', name: 'PlayStation 2', slots: PS2_SLOTS };

export type Ps2Slot = Vm & {
  /** The power button: boots `query` (?ps2_disc=, a path under the media folder) if given, else the disc in the tray. */
  powerOn(query?: string | null): void;
  dispose(): void;
};

export function ps2SlotVm(ps2: Ps2, bootMedia: (vmId: string) => Promise<{ slot: string; item: MediaItem }[]>): Ps2Slot {
  let disc: MediaItem | undefined;
  const on = () => ps2.status === 'starting' || ps2.status === 'running';
  const restart = () => { ps2.stop(); void ps2.start(disc ?? null); };
  const noop = () => {};
  const slot = {
    definition: { ...PS2_VM_DEF, emulator: 'ps2' },
    slots: PS2_SLOTS,
    insertWhileOff: true,
    get status() { return ps2.status; },
    disks: [], size: { width: 0, height: 0 }, frames: 0, frame: null,
    mediaIn: (id: string) => (id === 'disc0' ? disc : undefined),
    mediaStatus: (id: string) => (id === 'disc0' ? { present: !!disc, trayOpen: false, locked: false, busy: false } : undefined),
    async mediaInsert(id: string, item: MediaItem) {
      if (id !== 'disc0') return { ok: false as const, error: `The PlayStation 2 has no slot ${id}.` };
      if (!PS2_SLOTS[0].accepts.includes(item.kind)) return { ok: false as const, error: 'The PlayStation 2 takes DVDs and CDs.' };
      const before = disc;
      disc = item;
      if (before && before.id !== item.id) emitVmMedia(slot as unknown as Vm, { type: 'ejected', slot: id, item: before });
      if (on()) restart();   // (off: it boots at power on)
      return { ok: true as const };
    },
    mediaEject(id: string) {
      if (id !== 'disc0' || !disc) return;
      const item = disc;
      disc = undefined;
      emitVmMedia(slot as unknown as Vm, { type: 'ejected', slot: id, item });
      if (on()) restart();
    },
    powerOn(query?: string | null) {
      if (query) { void ps2.start(query); return; }
      void ps2.start(bootMedia(PS2_VM_DEF.id).then((list) => {
        disc = list.find((x) => x.slot === 'disc0')?.item;
        return disc ?? null;
      }));
    },
    dispose: noop,
    stop: () => ps2.stop(),
    reset: () => ps2.reset(),
    mouseMove: noop, mouseButton: noop, key: (down: boolean, code: string) => { ps2.key(down, code); },
    cdromEject: noop, cdromCloseTray: noop, floppyInsert: () => false, floppyEject: noop, floppyStatus: () => ({ motor: false, present: false }),
    pause: noop, resumeAudio: noop, diagnostics: () => `PlayStation 2: ${ps2.status}${disc ? `, disc ${disc.name}` : ''}`,
  };
  const unregister = registerSlotVm(slot as unknown as Vm);
  slot.dispose = unregister;
  return slot as unknown as Ps2Slot;
}
