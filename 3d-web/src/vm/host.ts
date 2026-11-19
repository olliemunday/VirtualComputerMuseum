// Runs a VM (see ../vms.ts) in a worker on this page and shows it on the model's screen.
//
// The emulator runs in src/vm/worker.ts. The page shares three buffers with it: input (mouse and
// keyboard, handed back and forth with a lock word), the screen (RGBA; the worker says which rows
// changed) and sound (a ring buffer read by src/vm/audio-worklet.ts).
import { updateScreenRows, setScreenSource, markScreenDirty, type RawFrame } from '../screen';
import type { VmDefinition, VmDisk } from '../vms';
import { ADB_KEY_CODES } from './adb-keys';
import { PC_KEY_CODES, ARCULATOR_KEY_CODES } from './pc-keys';
import { NEXT_KEY_CODES, NEXT_MODIFIERS } from './next-keys';
import { createRingBuffer } from './ring-buffer';
import {
  InputAddr, Lock, INPUT_BUFFER_WORDS, MAX_SCREEN, CdromTrayAction, FloppyAction, DEFAULT_CHUNK_SIZE,
  packFloppyAction, floppyStatusOf,
  type DiskManifest, type WorkerDisk, type WorkerConfig, type WorkerMessage, type BlitRect,
} from './shared';
import type { AudioFormat } from './audio-worklet';
import { OVERLAY_ROOT, overlayDirName } from './disk-overlay';
// Built as its own entry next to main.js (see build.sh).
const audioWorkletUrl = new URL('audio-worklet.js', import.meta.url).href;

export type VmOptions = {
  /** Extra emulator arguments (e.g. from ?vm_args=...). */
  extraArgs?: string[];
  /** Save disk changes in the browser so they survive a reload (default true; disk-overlay.ts). */
  saveDisks?: boolean;
  /** Whether a disk's changes are being saved; called at start and if saving stops. */
  onDiskStatus?: (status: DiskStatus) => void;
  /** Log the sound buffer level every 100 ms while sound is playing. */
  debugAudio?: boolean;
  onLoaded?: () => void;
  onError?: (message: string) => void;
  /** The guest shut down (the emulator exited normally); the Vm is stopped by then. */
  onExit?: () => void;
  /** The CD/DVD drive's tray opened or closed (the guest ejected a disc, or the eject button was pressed). */
  onCdromTray?: (open: boolean) => void;
  /** Files added to the emulator's working folder beside the definition's own, by name (the PlayStation's Sony BIOS). */
  extraFiles?: Record<string, ArrayBuffer>;
  /** A line of the emulator's own output the worker passed on (errors, and SwanStation's "BIOS in use: ..."). */
  onNote?: (text: string) => void;
  /** Files the emulator wrote (path in its file system, without the leading slash): the PSP's NAND, kept in IndexedDB. */
  onFiles?: (files: { path: string; data: ArrayBuffer }[]) => void;
  /**
   * Disks added at start beside the definition's own (after them, in this order), e.g. floppy images the user
   * supplied: each appears as /disks/<name> (86Box), and its writes are kept under its storageKey (say
   * `floppy-<id>`). Name a floppy image *.img: 86Box picks the image format by extension. The buffers are copied.
   */
  extraDisks?: (VmDisk & { data: ArrayBuffer })[];
  /** A floppy drive's motor (LED) or disk-in state changed (86Box only). */
  onFloppy?: (drive: number, status: FloppyStatus) => void;
};

export type FloppyStatus = { motor: boolean; present: boolean };

export type DiskStatus = { name: string; saving: boolean; note: string };

export type Vm = {
  definition: VmDefinition;
  /** Per disk: whether its changes are being saved in the browser (empty until the worker reports). */
  disks: DiskStatus[];
  /** Size of the guest screen (0x0 until the emulator opens it). */
  size: { width: number; height: number };
  frames: number;
  /** The emulator's own speed figure, percent of real time (86Box only; undefined until reported). */
  speed?: number;
  /** The guest screen as last drawn (RGBA), or null before the emulator opens it. */
  readonly frame: RawFrame | null;
  /** Relative mouse movement in guest pixels (the emulators take deltas only). */
  mouseMove(deltaX: number, deltaY: number): void;
  mouseButton(down: boolean, button?: number): void;
  /** code is a KeyboardEvent.code such as "KeyA" (sent as an ADB key code to a Mac, a scan code to a PC). "Eject" presses the CD/DVD drive's eject button. */
  key(down: boolean, code: string): void;
  /** The CD/DVD drive's eject button: opens the tray (ejecting any disc), or closes it if open. */
  cdromEject(): void;
  /** Push the open tray in. */
  cdromCloseTray(): void;
  /**
   * Puts disk `diskName` (one of the VM's disks: the definition's or VmOptions.extraDisks, by name) in floppy drive
   * `drive` (0 = A:) while it runs, ejecting any disk in it first (86Box only). False if there is no such disk.
   * A drive the machine's config doesn't have ignores it.
   */
  floppyInsert(drive: number, diskName: string, readOnly?: boolean): boolean;
  /** Takes the disk out of floppy drive `drive` (86Box only). */
  floppyEject(drive: number): void;
  /** Floppy drive `drive`'s state as the emulator last reported it (both false until it does). */
  floppyStatus(drive: number): FloppyStatus;
  pause(paused: boolean): void;
  /** The machine's reset button: a hard reset of the guest (SwanStation only; the others ignore it). */
  reset(): void;
  /** Call from a click or key press: lets the sound output start if the browser held it back. */
  resumeAudio(): void;
  stop(): void;
  /** 'starting' until the first frame, then 'running'; 'error' after an emulator error. */
  status: 'starting' | 'running' | 'error' | 'stopped';
  error?: string;
  /** Plain-text state for troubleshooting on devices without a console. */
  diagnostics(): string;
};

type InputEvent =
  | { type: 'move'; dx: number; dy: number }
  | { type: 'button'; button: number; down: boolean }
  /** mods: Previous's modifier mask at the time (next-keys.ts); 0 for the other emulators. */
  | { type: 'key'; code: number; down: boolean; mods: number };

/**
 * Starts the VM. Call it from a click or key press: the sound output is created right away, so the
 * browser lets it play and the startup chime is not lost.
 */
/** How long the emulator may take from 'start' to its main() before the page reports it as failed. */
const STARTUP_TIMEOUT_S = 45;

export function startVm(definition: VmDefinition, options: VmOptions = {}): Vm {
  const t0 = performance.now();
  const dataUrl = new URL(`${import.meta.env.BASE_URL}vms/${definition.id}/`, location.href);
  const log: string[] = [];
  const note = (m: string) => { log.push(`${((performance.now() - t0) / 1000).toFixed(1)}s ${m}`); if (log.length > 20) log.shift(); };
  let mainStarted = false;

  if (!crossOriginIsolated) {
    // SharedArrayBuffer needs COOP/COEP headers (vite.config.ts) and a secure context (https or localhost).
    const vm = failedVm(definition, 'This page is not cross-origin isolated, so the emulator cannot run here ' +
      '(open it from localhost, or over https with vm/lan-proxy.mjs).');
    options.onError?.(vm.error!);
    return vm;
  }

  const inputBuffer = new SharedArrayBuffer(INPUT_BUFFER_WORDS * 4);
  const input = new Int32Array(inputBuffer);
  input[InputAddr.mouseButtonStateAddr] = -1;
  input[InputAddr.mouseButton2StateAddr] = -1;
  input[InputAddr.mouseButton3StateAddr] = -1;
  const screenBuffer = new SharedArrayBuffer(MAX_SCREEN.width * MAX_SCREEN.height * 4);
  const screenInfoBuffer = new SharedArrayBuffer(16);
  const screenBytes = new Uint8Array(screenBuffer);
  const screenInfo = new Int32Array(screenInfoBuffer);
  // 0.25 s of 16-bit stereo at 44.1 kHz; 1 s at 48 kHz for 86Box, whose mixer keeps up to ~440 ms
  // queued while the machine is behind (external-sources/86Box/src/wasm/wasm_sound.c).
  const audioBuffer = createRingBuffer(definition.emulator === '86box' ? 2 * 2 * 48000 : 2 * 2 * 44100 / 4);

  const audio = createAudio(audioBuffer, options.debugAudio ?? false, () => {
    Atomics.store(input, InputAddr.audioContextRunningFlagAddr, 1);
    note('sound output running');
  });

  const isSnow = definition.emulator === 'snow';
  if (isSnow) {
    // Snow: first frame may be drawn at once, and the speed is "accurate" (-2), applied on its first input hand-over.
    input[InputAddr.frameRequestFlagAddr] = 1;
    input[InputAddr.speedFlagAddr] = 1;
    input[InputAddr.speedAddr] = -2;
  }

  const worker = new Worker(new URL('worker.js', import.meta.url), { type: 'module' });
  // SwanStation and VICE map PC scan codes to the PlayStation pad / the C64 or PET matrix (emulators/ps1/vm/README.md, emulators/c64/vm/README.md).
  const isNext = definition.emulator === 'previous';
  const keyCodes = isNext ? NEXT_KEY_CODES : definition.emulator === '86box' || definition.emulator === 'swanstation' || definition.emulator === 'ppsspp' || definition.emulator === 'flycast' || definition.emulator === 'vice' || definition.emulator === 'xpet' || definition.emulator === 'apple2' ? PC_KEY_CODES : definition.emulator === 'arculator' ? ARCULATOR_KEY_CODES : ADB_KEY_CODES;

  // Modifier keys held down (Previous only), by KeyboardEvent.code.
  const downModifiers = new Set<string>();
  const nextModifierMask = () => { let m = 0; for (const c of downModifiers) m |= NEXT_MODIFIERS[c]; return m; };

  // --- input: queued here, written into the shared buffer whenever the emulator has handed it back.
  let queue: InputEvent[] = [];
  let flushTimer = 0;
  let pausePending = false;
  function flush(force = false) {
    flushTimer = 0;
    if (!queue.length && !pausePending && !force) return;
    if (Atomics.compareExchange(input, InputAddr.globalLockAddr, Lock.READY_FOR_PAGE, Lock.PAGE_LOCK) !== Lock.READY_FOR_PAGE) {
      flushTimer = window.setTimeout(flush, 0);   // the emulator has not taken the last batch yet
      return;
    }
    queue = writeInput(queue, input, isNext ? softenNextStep : undefined);
    if (pausePending) { input[InputAddr.pausedAddr] = 1; pausePending = false; }
    Atomics.store(input, InputAddr.globalLockAddr, Lock.READY_FOR_EMULATOR);
    Atomics.notify(input, InputAddr.globalLockAddr);   // wakes the emulator if it is idle (worker.ts sleep)
    if (queue.length) flushTimer = window.setTimeout(flush, 0);
  }
  const send = (e: InputEvent) => {
    if (vm.status === 'stopped') return;
    queue.push(e);
    if (!flushTimer) flush();
  };

  // Snow draws one frame per request: ask again every animation frame (the page is hidden: none, so it idles).
  let requestRaf = 0;
  if (isSnow) {
    const rearm = () => {
      Atomics.store(input, InputAddr.frameRequestFlagAddr, 1);
      requestRaf = requestAnimationFrame(rearm);
    };
    requestRaf = requestAnimationFrame(rearm);
  }

  // --- the drive's tray: one word the emulator takes when it next polls (worker.ts consumeCdromTrayAction).
  function trayAction(action: number) {
    if (vm.status === 'stopped' || vm.status === 'error') return;
    Atomics.store(input, InputAddr.cdromTrayActionAddr, action);
    Atomics.notify(input, InputAddr.globalLockAddr);   // wakes the emulator if it is idle
  }

  // --- floppy swaps: one word the emulator takes when it next polls (worker.ts consumeFloppyAction). Queued here
  // so an eject followed at once by an insert (or two drives) doesn't overwrite a word not yet taken.
  const diskNames = [...definition.disks, ...(options.extraDisks ?? [])].map((d) => d.name);
  const floppyQueue: number[] = [];
  let floppyTimer = 0;
  function floppyFlush() {
    floppyTimer = 0;
    if (vm.status === 'stopped' || vm.status === 'error') { floppyQueue.length = 0; return; }
    while (floppyQueue.length && Atomics.compareExchange(input, InputAddr.floppyActionAddr, 0, floppyQueue[0]) === 0) {
      floppyQueue.shift();
      Atomics.notify(input, InputAddr.globalLockAddr);   // wakes the emulator if it is idle
    }
    if (floppyQueue.length) floppyTimer = window.setTimeout(floppyFlush, 10);
  }
  function floppyAction(word: number) {
    if (vm.status === 'stopped' || vm.status === 'error') return;
    floppyQueue.push(word);
    if (!floppyTimer) floppyFlush();
  }
  let floppyWord = 0;

  // --- screen: dirty rows are collected per animation frame and uploaded to the texture together.
  let frame: RawFrame | null = null;
  let dirtyTop = Infinity, dirtyBottom = 0, raf = 0;
  function onBlit(rect?: BlitRect) {
    if (!frame) return;
    const pitch = frame.width * 4;
    const bytes = screenInfo[0];
    if (!rect && bytes !== frame.data.length && bytes > 0 && bytes % pitch === 0) {
      frame = { data: new Uint8Array(bytes), width: frame.width, height: bytes / pitch };   // height changed
      vm.size.height = frame.height;
    }
    if (vm.status === 'starting') { vm.status = 'running'; note('first frame'); }
    dirtyTop = Math.min(dirtyTop, rect ? rect.top : 0);
    dirtyBottom = Math.max(dirtyBottom, rect ? Math.min(rect.bottom, frame.height) : frame.height);
    if (!raf) raf = requestAnimationFrame(present);
  }
  function present() {
    raf = 0;
    if (!frame || dirtyBottom <= dirtyTop) return;
    const pitch = frame.width * 4;
    frame.data.set(screenBytes.subarray(dirtyTop * pitch, dirtyBottom * pitch), dirtyTop * pitch);
    updateScreenRows(frame, dirtyTop, dirtyBottom);
    dirtyTop = Infinity; dirtyBottom = 0;
    vm.frames++;   // frames drawn (none while the page is hidden)
  }

  // --- screen, GPU path (Flycast): each frame arrives as an ImageBitmap; the latest one is drawn into a canvas
  // (one GPU copy) that is the screen texture, once per animation frame.
  let picture: HTMLCanvasElement | null = null, pictureCtx: CanvasRenderingContext2D | null = null;
  let bitmap: ImageBitmap | null = null, bitmapRaf = 0;
  function onBitmap(b: ImageBitmap) {
    bitmap?.close();
    bitmap = b;
    if (vm.status === 'starting') { vm.status = 'running'; note('first frame'); }
    if (!bitmapRaf) bitmapRaf = requestAnimationFrame(presentBitmap);
  }
  function presentBitmap() {
    bitmapRaf = 0;
    const b = bitmap;
    if (!b) return;
    bitmap = null;
    if (!picture) {
      picture = document.createElement('canvas');
      pictureCtx = picture.getContext('2d', { alpha: false });
    }
    if (picture.width !== b.width || picture.height !== b.height) { picture.width = b.width; picture.height = b.height; }
    vm.size.width = b.width; vm.size.height = b.height;
    pictureCtx!.drawImage(b, 0, 0);
    b.close();
    if (screenCanvasShown !== picture) { setScreenSource(picture); screenCanvasShown = picture; } else markScreenDirty();
    vm.frames++;
  }
  let screenCanvasShown: HTMLCanvasElement | null = null;

  worker.addEventListener('message', (e: MessageEvent<WorkerMessage>) => {
    const m = e.data;
    switch (m.type) {
      case 'blit': screenCanvasShown = null; onBlit(m.rect); break;
      case 'bitmap': onBitmap(m.bitmap); break;
      case 'video_open':
        note(`screen ${m.width}x${m.height}`);
        if (!frame || frame.width !== m.width || frame.height !== m.height) {
          frame = { data: new Uint8Array(m.width * m.height * 4), width: m.width, height: m.height };
          vm.size.width = m.width; vm.size.height = m.height;
        }
        // Later blits may name only changed rows: make sure the next draw copies the whole screen.
        dirtyTop = 0; dirtyBottom = frame.height;
        break;
      case 'audio_open':
        note(`sound ${m.sampleRate} Hz, ${m.sampleSize}-bit, ${m.channels} ch`);
        audio.setFormat(m);
        break;
      case 'disk_status': {
        note(`${m.name}: ${m.note}`);
        const status = { name: m.name, saving: m.saving, note: m.note };
        const i = vm.disks.findIndex((d) => d.name === m.name);
        if (i >= 0) vm.disks[i] = status; else vm.disks.push(status);
        options.onDiskStatus?.(status);
        break;
      }
      case 'speed': vm.speed = m.percent; break;
      case 'floppy': {
        const before = floppyWord;
        floppyWord = m.status;
        for (let drive = 0; drive < 8; drive++) {
          if (((before ^ m.status) >>> (drive * 2)) & 3) options.onFloppy?.(drive, floppyStatusOf(m.status, drive));
        }
        break;
      }
      case 'cdrom_tray': note(`disc tray ${m.open ? 'open' : 'closed'}`); options.onCdromTray?.(m.open); break;
      case 'note': note(m.text); options.onNote?.(m.text); break;
      case 'files': options.onFiles?.(m.files); break;
      case 'main': mainStarted = true; note('emulator main() started'); break;
      case 'error': fail(m.error); break;
      case 'exit': note(`emulator exited (${m.status})`); vm.stop(); options.onExit?.(); break;
    }
  });
  worker.addEventListener('error', (e) => fail(`worker: ${e.message || 'failed to load'}`));

  function fail(message: string) {
    note(`error: ${message}`);
    if (vm.status === 'error') return;
    vm.status = 'error';
    vm.error = message;
    options.onError?.(message);
  }

  // Any click or key press may be what the browser needs before it starts sound.
  const onGesture = () => audio.resume();
  const gestures = ['pointerdown', 'keydown'] as const;
  for (const type of gestures) window.addEventListener(type, onGesture, { capture: true, passive: true });

  const vm: Vm = {
    definition,
    disks: [],
    size: { width: 0, height: 0 },
    frames: 0,
    get frame() { return frame; },
    mouseMove: (dx, dy) => send({ type: 'move', dx, dy }),
    mouseButton: (down, button = 0) => send({ type: 'button', button, down }),
    key(down, code) {
      // The keyboard's eject key works the drive (there is no ADB key code the guest acts on for it).
      if (code === 'Eject' || code === 'MediaEject') { if (down) vm.cdromEject(); return; }
      // Previous: modifiers travel as a mask with every key; a modifier itself is key code 0 with the new mask.
      if (isNext && code in NEXT_MODIFIERS) {
        if (down) downModifiers.add(code); else downModifiers.delete(code);
        send({ type: 'key', code: 0, down, mods: nextModifierMask() });
        return;
      }
      const key = keyCodes[code];
      if (key === undefined) { console.warn(`Unmapped key: ${code}`); return; }
      send({ type: 'key', code: key, down, mods: isNext ? nextModifierMask() : 0 });
    },
    cdromEject: () => trayAction(CdromTrayAction.EJECT_BUTTON),
    cdromCloseTray: () => trayAction(CdromTrayAction.CLOSE),
    floppyInsert(drive, diskName, readOnly = false) {
      const index = diskNames.indexOf(diskName);
      if (index < 0) return false;
      floppyAction(packFloppyAction(FloppyAction.INSERT, drive, index, readOnly));
      return true;
    },
    floppyEject: (drive) => floppyAction(packFloppyAction(FloppyAction.EJECT, drive)),
    floppyStatus: (drive) => floppyStatusOf(Atomics.load(input, InputAddr.floppyStatusAddr), drive),
    reset() {
      if (vm.status === 'stopped' || vm.status === 'error') return;
      Atomics.store(input, InputAddr.resetAddr, 1);
      Atomics.notify(input, InputAddr.globalLockAddr);   // wakes the emulator if it is waiting
    },
    pause(paused) {
      if (paused) { pausePending = true; if (!flushTimer) flush(); return; }
      pausePending = false;
      input[InputAddr.pausedAddr] = 0;
      Atomics.notify(input, InputAddr.pausedAddr);   // the paused emulator waits on this word
    },
    resumeAudio: () => audio.resume(),
    stop() {
      if (vm.status === 'stopped') return;
      vm.status = 'stopped';
      worker.terminate();
      audio.close();
      cancelAnimationFrame(raf);
      cancelAnimationFrame(requestRaf);
      clearTimeout(flushTimer);
      clearTimeout(floppyTimer);
      for (const type of gestures) window.removeEventListener(type, onGesture, { capture: true });
    },
    status: 'starting',
    diagnostics() {
      return [
        `${definition.name}: ${vm.status}, ${vm.frames} frames, ${vm.size.width}x${vm.size.height}, ${Math.round((performance.now() - t0) / 1000)} s` +
          (vm.speed !== undefined ? `, speed ${vm.speed}%` : ''),
        `page: isolated=${crossOriginIsolated} secure=${isSecureContext}`,
        `data: ${dataUrl.href}`,
        `sound: ${audio.state()}`,
        ...vm.disks.map((d) => `disk ${d.name}: ${d.note}`),
        ...(vm.error ? [`error: ${vm.error}`] : []),
        ...log,
      ].join('\n');
    },
  };

  const saveDisks = options.saveDisks ?? true;
  // Ask the browser not to clear the saved disk changes when it runs short of space (it may say no).
  if (saveDisks) void navigator.storage?.persist?.().catch(() => false);

  loadConfig(definition, dataUrl, options.extraArgs ?? [], options.extraFiles ?? {}, options.extraDisks ?? [], saveDisks, { input: inputBuffer, screen: screenBuffer, screenInfo: screenInfoBuffer, audio: audioBuffer })
    .then(({ config, transfer }) => {
      if (vm.status === 'stopped') return;
      note('files loaded, starting emulator');
      worker.postMessage({ type: 'start', config }, transfer);
      // Snow reads its speed from the first hand-over, which would otherwise wait for the first input.
      if (isSnow) flush(true);
      // Startup that never reaches main() (a thread worker that does not load, say) would otherwise
      // just sit at 'starting'.
      window.setTimeout(() => {
        if (!mainStarted && vm.status === 'starting') fail(`the emulator did not start within ${STARTUP_TIMEOUT_S} s (last step: ${log.at(-1) ?? 'none'})`);
      }, STARTUP_TIMEOUT_S * 1000);
      options.onLoaded?.();
    })
    .catch((e) => fail(e instanceof Error ? e.message : String(e)));

  return vm;
}

async function loadConfig(def: VmDefinition, dataUrl: URL, extraArgs: string[], extraFiles: Record<string, ArrayBuffer>, extraDisks: VmDisk[], saveDisks: boolean,
  shared: Pick<WorkerConfig, 'input' | 'screen' | 'screenInfo' | 'audio'>) {
  const fetchOk = async (url: string | URL) => {
    const r = await fetch(url);
    if (!r.ok) throw new Error(`Could not load ${url} (HTTP ${r.status})`);
    return r;
  };
  const fileNames = Object.keys(def.files);
  const allDisks = [...def.disks, ...extraDisks];   // in this order: host.ts diskNames and workerApi.disks.names() match
  const optionalNames = Object.keys(def.optionalFiles ?? {});
  // An optional file that is not there is left out (null); the emulator says what is missing.
  const fetchOptional = async (url: URL) => {
    const r = await fetch(url);
    if (r.status === 404) return null;
    if (!r.ok) throw new Error(`Could not load ${url} (HTTP ${r.status})`);
    return r.arrayBuffer();
  };
  // The single-threaded twin of a threaded build (the PSP's) where threads can't run, or when asked for.
  const st = def.singleThreaded && (!crossOriginIsolated || new URLSearchParams(location.search).get('vm_st') === '1')
    ? def.singleThreaded : undefined;
  const [wasm, files, manifests, optional] = await Promise.all([
    fetchOk(st?.wasmUrl ?? def.wasmUrl).then((r) => r.arrayBuffer()),
    Promise.all(fileNames.map((n) => fetchOk(new URL(def.files[n], dataUrl)).then((r) => r.arrayBuffer()))),
    Promise.all(allDisks.map((d) => diskManifest(d, dataUrl, fetchOk))),
    Promise.all(optionalNames.map((n) => fetchOptional(new URL(def.optionalFiles![n], dataUrl)))),
  ]);
  const present = optionalNames.flatMap((n, i) => (optional[i] ? [[n, optional[i]] as [string, ArrayBuffer]] : []));
  const config: WorkerConfig = {
    emulator: st?.emulator ?? def.emulator,
    vmId: def.id,
    savedFilesKey: savedFilesKey(def),
    saveDisks,
    wasm,
    args: [...def.args, ...extraArgs],
    files: { ...Object.fromEntries(fileNames.map((n, i) => [n, files[i]])), ...Object.fromEntries(present), ...extraFiles },
    savedFiles: def.savedFiles ?? [],
    disks: allDisks.map((d, i): WorkerDisk => ({
      name: d.name,
      manifest: manifests[i],
      chunksUrl: 'chunks' in d ? new URL(d.chunks, dataUrl).href : dataUrl.href,   // a blank or in-memory disk fetches nothing
      storageKey: diskStorageKey(def, d),
      ...('data' in d ? { data: d.data } : {}),
    })),
    ...shared,
  };
  return { config, transfer: [wasm, ...files, ...present.map(([, data]) => data)] };   // extraFiles are copied, not moved: the caller may keep them
}

/** Where a disk's changes are kept (disk-overlay.ts): its own storageKey, else the VM's, else the VM's id. */
export function diskStorageKey(def: VmDefinition, disk: VmDisk): string {
  return disk.storageKey ?? def.storageKey ?? def.id;
}

/** Where the VM's saved files (NVRAM) are kept (saved-files.ts). */
export function savedFilesKey(def: VmDefinition): string {
  return def.savedFilesKey ?? def.storageKey ?? def.id;
}

/**
 * A disk's manifest: fetched for a chunked image; made up for a blank disk (all chunks empty) and for an in-memory
 * one, whose chunk entries are a digest of its contents (never fetched; disk.ts reads `data`), so its saved changes
 * are dropped if a different image of the same size is ever stored under the same key (disk-overlay.ts fingerprint).
 */
async function diskManifest(d: VmDisk, dataUrl: URL, fetchOk: (url: string | URL) => Promise<Response>): Promise<DiskManifest> {
  if ('manifest' in d) return fetchOk(new URL(d.manifest, dataUrl)).then((r) => r.json() as Promise<DiskManifest>);
  const chunkSize = DEFAULT_CHUNK_SIZE;
  if ('blank' in d) {
    const { cylinders, heads, sectors } = d.blank;
    const totalSize = cylinders * heads * sectors * 512;
    return { name: d.name, totalSize, chunkSize, chunks: Array<string>(Math.ceil(totalSize / chunkSize)).fill('') };
  }
  const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', d.data));
  const hex = [...digest].map((b) => b.toString(16).padStart(2, '0')).join('');
  return { name: d.name, totalSize: d.data.byteLength, chunkSize, chunks: Array<string>(Math.ceil(d.data.byteLength / chunkSize)).fill(`mem:${hex}`) };
}

/**
 * The storage folders (under OVERLAY_ROOT) of the VM's own disks and saved files; just its id unless it sets
 * storage keys. In-memory disks (floppy images, shared between machines) are left out.
 */
function storageKeys(def: VmDefinition): string[] {
  const keys = new Set(def.disks.filter((d) => !('data' in d)).map((d) => diskStorageKey(def, d)));
  if (def.savedFiles?.length || !keys.size) keys.add(savedFilesKey(def));
  return [...keys];
}

/**
 * Previous: NeXTStep accelerates the pointer by the size of each step it gets, steeply. Measured here (pointer
 * travel for the delta sent): steps of 3-5 pixels move it about 1:1, steps of 30 about 4.3 times as far, and the
 * page sends everything moved between two hand-overs as one step, so a quick drag of the desk mouse (or a quick
 * flick of the hand) threw the pointer across the screen. Big steps are shrunk so the acceleration nets out to
 * roughly 1:1; steps up to 6 pixels, the fine moves, pass unchanged.
 */
const NEXT_FINE_STEP = 6;
function softenNextStep(dx: number, dy: number): [number, number] {
  const len = Math.hypot(dx, dy);
  if (len <= NEXT_FINE_STEP) return [dx, dy];
  const k = (NEXT_FINE_STEP + (len - NEXT_FINE_STEP) * 0.25) / len;
  return [Math.round(dx * k), Math.round(dy * k)];
}

/** Writes queued events into the input buffer; returns the ones that must wait for the next hand-over. */
function writeInput(events: InputEvent[], b: Int32Array, shapeStep?: (dx: number, dy: number) => [number, number]): InputEvent[] {
  let dx = 0, dy = 0, moved = false, key: Extract<InputEvent, { type: 'key' }> | null = null;
  const buttons = [-1, -1, -1];   // per button (left, right, middle): -1 unchanged, 0 up, 1 down
  let rest = -1;
  for (let i = 0; i < events.length; i++) {
    const e = events[i];
    if (e.type === 'move') { dx += e.dx; dy += e.dy; moved = true; continue; }
    if (e.type === 'button') {
      // The middle button has a word of its own, which only Arculator reads (Adjust); the others never saw it.
      const slot = e.button === 2 ? 1 : e.button === 1 ? 2 : 0, state = e.down ? 1 : 0;
      // A down and an up of the same button in one batch would cancel out: send the rest later.
      if (buttons[slot] !== -1 && buttons[slot] !== state) { rest = i; break; }
      buttons[slot] = state;
      continue;
    }
    if (key) { rest = i; break; }   // one key event per hand-over
    key = e;
  }
  b[InputAddr.mousePositionFlagAddr] = moved ? 1 : 0;
  b[InputAddr.mousePositionXAddr] = 0;
  b[InputAddr.mousePositionYAddr] = 0;
  if (shapeStep) [dx, dy] = shapeStep(dx, dy);
  b[InputAddr.mouseDeltaXAddr] = dx;
  b[InputAddr.mouseDeltaYAddr] = dy;
  b[InputAddr.mouseButtonStateAddr] = buttons[0];
  b[InputAddr.mouseButton2StateAddr] = buttons[1];
  b[InputAddr.mouseButton3StateAddr] = buttons[2];
  b[InputAddr.keyEventFlagAddr] = key ? 1 : 0;
  b[InputAddr.keyCodeAddr] = key ? key.code : 0;
  b[InputAddr.keyStateAddr] = key ? (key.down ? 1 : 0) : 0;
  b[InputAddr.keyModifiersAddr] = key ? key.mods : 0;
  return rest < 0 ? [] : events.slice(rest);
}

/** The sound output: created at once (inside the user's click), fed from the ring buffer by the worklet. */
function createAudio(ring: SharedArrayBuffer, debug: boolean, onRunning: () => void) {
  let context: AudioContext | null = null;
  let node: AudioWorkletNode | null = null;
  let format: AudioFormat | null = null;
  let running = false;
  let debugTimer = 0;
  let problem = '';
  try {
    context = new AudioContext({ latencyHint: 'interactive', sampleRate: 44100 });
  } catch {
    try { context = new AudioContext({ latencyHint: 'interactive' }); } catch (e) { problem = `no AudioContext (${e})`; }
  }
  const check = () => {
    if (!running && node && context?.state === 'running') { running = true; onRunning(); }
  };
  if (context) {
    void context.resume().catch(() => {});
    context.addEventListener('statechange', check);
    context.audioWorklet.addModule(audioWorkletUrl).then(() => {
      if (!context || context.state === 'closed') return;
      node = new AudioWorkletNode(context, 'emulator-playback', {
        numberOfInputs: 0, numberOfOutputs: 1, outputChannelCount: [2],
        processorOptions: { audio: ring, debug },
      });
      if (debug) node.port.onmessage = (e) => { if (e.data?.type === 'peak') console.log(`audio played: peak ${e.data.peak.toFixed(3)}`); };
      node.connect(context.destination);
      if (format) node.port.postMessage({ type: 'format', format });
      check();
    }).catch((e) => { problem = `worklet failed (${e})`; console.error('Sound output failed:', e); });
  }
  if (debug) {
    const view = new Int32Array(ring, 0, 2), size = ring.byteLength - 8;
    debugTimer = window.setInterval(() => {
      const queued = (view[1] - view[0] + size) % size;
      if (queued) console.log(`audio buffer: ${queued} bytes (${(queued / size * 100).toFixed(0)}%)`);
    }, 100);
  }
  return {
    setFormat(f: AudioFormat) {
      format = { sampleRate: f.sampleRate, sampleSize: f.sampleSize, channels: f.channels };
      node?.port.postMessage({ type: 'format', format });
    },
    resume() {
      if (context?.state === 'suspended') void context.resume().catch(() => {});
    },
    close() {
      clearInterval(debugTimer);
      void context?.close().catch(() => {});
    },
    state: () => problem || `${context?.state ?? 'none'}${context ? ` @ ${context.sampleRate} Hz` : ''}` +
      `${node ? '' : ', worklet loading'}${format ? `, guest ${format.sampleRate} Hz` : ', guest not playing yet'}`,
  };
}

/** The VM's saved disk changes: bytes stored in the browser (0 if none). */
export async function savedDiskBytes(definition: VmDefinition): Promise<number> {
  try {
    const dir = await (await navigator.storage.getDirectory()).getDirectoryHandle(OVERLAY_ROOT);
    let total = 0;
    for (const d of definition.disks) {
      if ('data' in d) continue;   // a shared floppy image's changes are not this VM's
      try {
        const vmDir = await dir.getDirectoryHandle(overlayDirName(diskStorageKey(definition, d)));
        const disk = await vmDir.getDirectoryHandle(overlayDirName(d.name));
        total += (await (await disk.getFileHandle('overlay.dat')).getFile()).size;
      } catch { /* this disk has none */ }
    }
    return total;
  } catch {
    return 0;
  }
}

/**
 * Deletes the VM's saved disk changes, so it next starts from the stored disk. Stop the VM first:
 * its files are locked while it runs (and while another tab runs it). Rejects if they are in use.
 */
export async function eraseSavedDisk(definition: VmDefinition): Promise<void> {
  let dir: FileSystemDirectoryHandle;
  try {
    dir = await (await navigator.storage.getDirectory()).getDirectoryHandle(OVERLAY_ROOT);
  } catch {
    return;   // nothing saved
  }
  for (const key of storageKeys(definition)) {
    try {
      await dir.removeEntry(overlayDirName(key), { recursive: true });
    } catch (e) {
      if (e instanceof DOMException && e.name === 'NotFoundError') continue;
      if (e instanceof DOMException && (e.name === 'NoModificationAllowedError' || e.name === 'InvalidModificationError'))
        throw new Error('The saved disk is in use (is this Mac running in another tab?)');
      throw e;
    }
  }
}

function failedVm(definition: VmDefinition, error: string): Vm {
  const noop = () => {};
  return {
    definition, disks: [], size: { width: 0, height: 0 }, frames: 0, frame: null, status: 'error', error,
    mouseMove: noop, mouseButton: noop, key: noop, cdromEject: noop, cdromCloseTray: noop, pause: noop, resumeAudio: noop, stop: noop,
    reset: noop, floppyInsert: () => false, floppyEject: noop, floppyStatus: () => ({ motor: false, present: false }),
    diagnostics: () => `${definition.name}: error\n${error}`,
  };
}
