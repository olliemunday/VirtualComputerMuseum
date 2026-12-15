// The emulator worker: runs an Emscripten-built emulator and provides the `workerApi` it calls for
// screen, sound, input, disks and sleeping. The API follows the one DingusPPC's browser build was
// written against (Infinite Mac's worker, https://github.com/mihaip/infinite-mac, Apache License 2.0);
// only the parts DingusPPC uses are implemented.
import { InputAddr, Lock, MediaStatus, type BlitRect, type WorkerConfig, type WorkerMessage } from './shared';
import { RingBuffer } from './ring-buffer';
import { ChunkedDisk, type ChunkStore } from './disk';
import { MailboxClient } from '../media/mailbox';
import { CHUNK_OP } from './chunk-shared';
import { NativeDisk } from './native-disk';
import { NativeNet } from './native-net';
import { DiskOverlay } from './disk-overlay';
import { SavedFiles, type EmscriptenFS } from './saved-files';
import { MediaPort } from './worker-media';
import type { MediaDisk } from '../media/media-disk';

const EMULATORS: Record<string, () => Promise<{ default: (module: Record<string, unknown>) => Promise<unknown> }>> = {
  dingusppc: () => import('./emulators/dingusppc.js'),
  // 86Box (PC) with its wasm JIT; built by emulators/pc/vm/build-86box-wasm.sh web. Its threads are
  // more workers (86Box.worker.js, next to it); main() runs here.
  '86box': () => import('./emulators/86Box.js'),
  // Snow (Macintosh 128K/512K/Plus/...), the same prebuilt module Infinite Mac uses; no threads.
  snow: () => import('./emulators/snow.js'),
  // Previous (NeXT computers), the same prebuilt module Infinite Mac uses; no threads. It reads /previous.cfg.
  previous: () => import('./emulators/previous.js'),
  // SwanStation (PlayStation), a libretro core with its own frontend (emulators/ps1/vm/src/swanstation_main.c);
  // built by emulators/ps1/vm/build-swanstation-wasm.sh web. No threads; main() runs here.
  swanstation: () => import('./emulators/swanstation.js'),
  // PPSSPP (PSP), the libretro core with its own frontend (emulators/psp/vm/src/ppsspp_main.c); built by
  // emulators/psp/vm/build-ppsspp-wasm.sh web. main() runs here; the software renderer draws on its threads
  // (more workers, ppsspp.worker.js next to it, as 86Box's). The rest of the core's thread work runs inline.
  ppsspp: () => import('./emulators/ppsspp.js'),
  // Its single-threaded build (build-ppsspp-wasm.sh web-st), for pages that can't run threads (host.ts).
  'ppsspp-st': () => import('./emulators/ppsspp-st.js'),
  // Flycast (Dreamcast), the libretro core with its own frontend (emulators/dreamcast/vm/src/flycast_main.cpp);
  // built by emulators/dreamcast/vm/build-flycast-wasm.sh web. No threads; main() runs here and draws with the
  // core's GLES3 renderer on a WebGL2 context of an OffscreenCanvas it creates in this worker, read back per frame.
  flycast: () => import('./emulators/flycast.js'),
  // VICE x64sc (Commodore 64), headless UI with its own frontend (emulators/c64/vm/src/vice_web.c); built by
  // emulators/c64/vm/build-vice-wasm.sh web. No threads; VICE's main() runs here and sleeps in workerApi.sleep.
  vice: () => import('./emulators/vice.js'),
  // VICE xpet (Commodore PET 2001), the same frontend (vice_web.c) and build script (build-vice-wasm.sh web pet).
  xpet: () => import('./emulators/xpet.js'),
  // Arculator (Acorn Archimedes A3010), its core with its own frontend (emulators/acorn/vm/src/arculator_web.c);
  // built by emulators/acorn/vm/build-arculator-wasm.sh web. No threads; main() runs here and sleeps in workerApi.sleep.
  arculator: () => import('./emulators/arculator.js'),
  // AppleWin-rs (Apple //e), plain wasm32-unknown-unknown Rust with its own JS module in place of Emscripten glue
  // (emulators/apple2/vm/); built by emulators/apple2/vm/build-apple2-wasm.sh. No threads; its main loop runs here
  // and sleeps in workerApi.sleep.
  apple2: () => import('./emulators/apple2.js'),
  // ContrAlto (Xerox Alto) on the .NET WebAssembly runtime (emulators/alto/vm/): alto.js loads the runtime from
  // /alto/_framework/ (public/alto/) and runs the main loop here, sleeping in workerApi.sleep.
  alto: () => import('./emulators/alto.js'),
  // jsbeeb (BBC Micro Model B), plain JavaScript with no wasm (emulators/bbc/vm/); built by emulators/bbc/vm/build-bbc-web.sh web
  // into one self-contained bbc.js. It provides its own module.HEAPU8 and module.FS, and its main loop runs here and sleeps
  // in workerApi.sleep. The Acorn ROMs are the user's (optionalFiles); it reports an error naming them when they are missing.
  bbc: () => import('./emulators/bbc.js'),
  // lkesteloot/trs80 (TRS-80 Model I), TypeScript with no wasm (emulators/trs80/vm/); built by emulators/trs80/vm/build-trs80-web.sh web
  // into one self-contained trs80.js, with the same shape as bbc.js (its own module.HEAPU8 and module.FS, a main loop that sleeps
  // in workerApi.sleep). No ROM is in it: the Level II ROM is the user's (optionalFiles roms/level2.rom); it reports an error
  // naming it when it is missing.
  trs80: () => import('./emulators/trs80.js'),
  // IRIS (SGI Indigo2), Rust built to wasm32-wasip1-threads (emulators/sgi/vm/); built by emulators/sgi/vm/build-sgi-wasm.sh web.
  // sgi.js is its own WASI runtime and thread host: one Worker per emulated device on a shared memory, an in-memory file
  // system for the NVRAM, the disks served to those workers through a mailbox, and the frame loop (it sleeps on the mailbox).
  // The PROM (prom.bin) is the user's (optionalFiles); it reports a clear error when missing.
  sgi: () => import('./emulators/sgi.js'),
  // Nestopia (NES / Famicom), its core (external-sources/nestopia/source/core) with its own frontend (emulators/nes/vm/src/nes_web.cpp);
  // built by emulators/nes/vm/build-nes-wasm.sh web. No threads; main() runs here, one frame at a time, and sleeps in workerApi.sleep.
  // The game is the user's own (optionalFiles game.nes); it reports an error naming the file when it is missing.
  nes: () => import('./emulators/nes.js'),
  // snes9x2010 (SNES / Super Famicom), the libretro core with its own minimal frontend (emulators/snes/vm/src/snes_web.c);
  // built by emulators/snes/vm/build-snes-wasm.sh web. No threads; main() runs here, one frame at a time, and sleeps in workerApi.sleep.
  // The game is the user's own (optionalFiles game.sfc); it reports an error naming the file when it is missing.
  snes: () => import('./emulators/snes.js'),
  // Genesis Plus GX (Mega Drive / Genesis, Master System, Game Gear, SG-1000 cartridges), the libretro core with its own minimal frontend
  // (emulators/genesis/vm/src/genesis_web.c); built by emulators/genesis/vm/build-genesis-wasm.sh web. No threads; main() runs here, one
  // frame at a time, and sleeps in workerApi.sleep. The game is the user's own (optionalFiles game.md / game.sms / game.gg / game.sg); it
  // reports an error naming the file when none is there.
  genesis: () => import('./emulators/genesis.js'),
};

type EmscriptenModule = { HEAPU8: Uint8Array; FS: EmscriptenFS & {
  createDataFile(parent: string, name: string, data: Uint8Array, read: boolean, write: boolean, own: boolean): void;
  mkdirTree(path: string): void;
} };

const post = (message: WorkerMessage) => postMessage(message);

self.addEventListener('message', (e: MessageEvent) => {
  if (e.data?.type === 'start') start(e.data.config as WorkerConfig).catch(fail);
});
self.addEventListener('unhandledrejection', (e) => fail(e.reason));
self.addEventListener('error', (e) => fail(e.error ?? e.message));

// Thread workers (86Box's and PPSSPP's pthreads) are created from this worker.
// - Some Chromium-based browsers cannot load a worker created inside a worker from an http(s) URL:
//   the Claude app's built-in browser (Electron, Chrome 156) fails every such load at once with an
//   error event that has no message, while a nested worker from a blob: URL loads, and modules it
//   imports over http(s) load too. So each thread worker starts as a one-line blob that imports the
//   real script (which resolves its own imports against its real URL).
// - Emscripten 3.1.50 only logs a thread worker's error to this worker's console and then waits for
//   that worker forever (the pool must load before main() runs), so a failure there looked like a
//   silent hang. Report them, and the pool's progress.
let threadsLoaded = 0, threadsCreated = 0;
if (typeof Worker === 'function') {
  const NativeWorker = Worker;
  const viaBlob = (url: string | URL, options?: WorkerOptions): string | URL => {
    const href = new URL(url, self.location.href).href;
    if (!/^https?:/.test(href)) return url;
    const source = options?.type === 'module' ? `import ${JSON.stringify(href)};` : `importScripts(${JSON.stringify(href)});`;
    return URL.createObjectURL(new Blob([source], { type: 'text/javascript' }));
  };
  (self as { Worker: typeof Worker }).Worker = class extends NativeWorker {
    constructor(url: string | URL, options?: WorkerOptions) {
      super(viaBlob(url, options), options);
      const n = ++threadsCreated;
      this.addEventListener('error', (e) => {
        const where = e.filename ? ` (${e.filename}:${e.lineno})` : '';
        fail(`thread worker ${n}: ${e.message || 'failed to load'}${where}`);
      });
      this.addEventListener('messageerror', () => fail(`thread worker ${n}: a message could not be received`));
      this.addEventListener('message', (e: MessageEvent) => {
        if (e.data?.cmd === 'loaded' && ++threadsLoaded === threadsCreated) post({ type: 'note', text: `${threadsLoaded} thread workers ready` });
      });
    }
  };
}

function fail(reason: unknown) {
  console.error(reason instanceof Error && reason.stack ? reason.stack : reason);
  post({ type: 'error', error: reason instanceof Error ? reason.message : String(reason) });
}

class WorkerApi {
  InputBufferAddresses = InputAddr;
  disks: DisksApi;
  #module: EmscriptenModule;
  #input: Int32Array;
  #screen: Uint8Array;
  #screenInfo: Int32Array;
  #audio: RingBuffer;
  #abortError?: string;
  #savedFiles: SavedFiles | null;
  /** The media library's slots (absent for VMs without slots). */
  media: MediaPort | null = null;
  /** Sockets for 86Box's modem (desktop app only; the C side is src/wasm/wasm_netsocket.c in the 86Box tree). */
  net: NativeNet | null = null;

  constructor(config: WorkerConfig, module: EmscriptenModule, overlays: (DiskOverlay | null)[], savedFiles: SavedFiles | null) {
    this.#module = module;
    if (config.net) this.net = new NativeNet(config.net.url, config.net.token);
    this.#savedFiles = savedFiles;
    this.#input = new Int32Array(config.input);
    this.#screen = new Uint8Array(config.screen);
    this.#screenInfo = new Int32Array(config.screenInfo);
    this.#audio = new RingBuffer(config.audio);
    const report = (error: string) => this.reportError(error);
    const chunks = config.chunkMailbox ? new MailboxClient(config.chunkMailbox, 30_000) : null;
    this.disks = new DisksApi(config.disks.map((d, i) => d.native
      ? new NativeDisk(d.name, d.manifest.totalSize, d.native.url, d.native.token, report)
      : new ChunkedDisk(d.name, d.manifest, d.chunksUrl, overlays[i], report, d.data, d.ready, chunkStore(chunks, i))), module);
    if (config.media) {
      this.media = new MediaPort(config, this.#input, this.disks, post);
      this.disks.media = this.media;
      this.media.boot();
    }
  }

  // --- screen
  didOpenVideo(width: number, height: number) {
    post({ type: 'video_open', width, height });
  }

  /** A new frame (or, with rect and pitch, only rows rect.top..rect.bottom of it changed). */
  blit(ptr: number, size: number, rect?: BlitRect, pitch?: number) {
    if (!ptr) return;
    const frame = this.#module.HEAPU8.subarray(ptr, ptr + size);
    if (rect && pitch && this.#screenInfo[0] === size && rect.bottom * pitch <= size) {
      this.#screen.set(frame.subarray(rect.top * pitch, rect.bottom * pitch), rect.top * pitch);
      post({ type: 'blit', rect });
    } else {
      this.#screenInfo[0] = size;
      this.#screen.set(frame);
      post({ type: 'blit' });
    }
  }

  /** A frame the emulator drew with WebGL in this worker (its OffscreenCanvas), handed over without a readback. */
  presentBitmap(bitmap: ImageBitmap) {
    postMessage({ type: 'bitmap', bitmap } satisfies WorkerMessage, [bitmap]);
  }

  /** Snow draws only when the page has asked for a frame (host.ts re-arms the flag once per animation frame). */
  consumeFrameRequest(): boolean {
    return Atomics.exchange(this.#input, InputAddr.frameRequestFlagAddr, 0) !== 0;
  }

  // --- sound
  didOpenAudio(sampleRate: number, sampleSize: number, channels: number) {
    post({ type: 'audio_open', sampleRate, sampleSize, channels });
  }

  audioBufferSize(): number {
    return this.#audio.availableRead();
  }

  enqueueAudio(ptr: number, size: number) {
    // Until the page's sound output runs, the samples could only pile up (or be dropped later).
    if (!this.#input[InputAddr.audioContextRunningFlagAddr]) return;
    this.#audio.push(this.#module.HEAPU8.subarray(ptr, ptr + size));
  }

  // --- input (the page fills the buffer, then passes the lock to us; see host.ts)
  acquireInputLock(): number {
    const got = Atomics.compareExchange(this.#input, InputAddr.globalLockAddr, Lock.READY_FOR_EMULATOR, Lock.EMULATOR_LOCK);
    if (got !== Lock.READY_FOR_EMULATOR) return 0;
    this.#saveFiles();
    if (this.#input[InputAddr.pausedAddr] === 1) {
      this.disks.flush();   // the page may be closed while paused
      this.#saveFiles(true);
      Atomics.wait(this.#input, InputAddr.pausedAddr, 1);
    }
    return 1;
  }

  releaseInputLock() {
    const b = this.#input;
    b[InputAddr.mousePositionFlagAddr] = 0;
    b[InputAddr.mouseDeltaXAddr] = 0;
    b[InputAddr.mouseDeltaYAddr] = 0;
    b[InputAddr.mouseButtonStateAddr] = -1;
    b[InputAddr.mouseButton2StateAddr] = -1;
    b[InputAddr.mouseButton3StateAddr] = -1;
    b[InputAddr.keyEventFlagAddr] = 0;
    b[InputAddr.speedFlagAddr] = 0;   // one-shot (Snow); DingusPPC and 86Box never set it
    Atomics.store(b, InputAddr.globalLockAddr, Lock.READY_FOR_PAGE);
  }

  getInputValue(addr: number): number {
    return this.#input[addr];
  }

  // --- CD/DVD drive tray
  /** A tray action the page asked for (CdromTrayAction), taken once. Not under the input lock. */
  consumeCdromTrayAction(): number {
    return Atomics.exchange(this.#input, InputAddr.cdromTrayActionAddr, 0) || (this.media?.takeTray() ?? 0);
  }

  /** A media command (shared.ts packMediaAction), taken once; 0 if none. For emulators that read it themselves. */
  consumeMediaAction(): number {
    return this.media?.consumeAction() ?? Atomics.exchange(this.#input, InputAddr.mediaActionAddr, 0);
  }

  /** 1 if the page pressed the reset button since the last call (taken once). Not under the input lock. */
  consumeReset(): number {
    return Atomics.exchange(this.#input, InputAddr.resetAddr, 0);
  }

  // --- floppy drives (86Box: external-sources/86Box/src/wasm/host_js.c)
  /** A floppy swap the page asked for (shared.ts packFloppyAction), taken once; 0 if none. Not under the input lock. */
  consumeFloppyAction(): number {
    return Atomics.exchange(this.#input, InputAddr.floppyActionAddr, 0);
  }

  /** The drives' motor / disk-in bits changed (shared.ts floppyStatusOf); the emulator calls this only on a change. */
  floppyStatus(status: number) {
    Atomics.store(this.#input, InputAddr.floppyStatusAddr, status | 0);
    post({ type: 'floppy', status: status | 0 });
    this.media?.floppyStatus(status | 0);   // library slots (86Box takes their swaps from media.takeFloppy())
  }

  /**
   * 86Box's CD-ROM drives changed (host_js.c host_cdrom_status; byte i: MediaStatus bits of drive i). The library's
   * slot reports it (and the tray); without one, drive 0's tray still reaches the page.
   */
  cdromStatus(status: number) {
    if (this.media?.cdromStatus(status | 0)) return;
    const open = (status & MediaStatus.TRAY_OPEN) !== 0;
    if (open !== this.#cdromTrayOpen) { this.#cdromTrayOpen = open; post({ type: 'cdrom_tray', open }); }
  }
  #cdromTrayOpen = false;

  cdromTrayChanged(open: boolean) {
    this.media?.trayChanged(open);
    post({ type: 'cdrom_tray', open });
  }

  // --- time
  /** Called while the guest is idle; returns early when the page has input waiting. */
  sleep(seconds: number) {
    this.#saveFiles();
    if (seconds > 0) Atomics.wait(this.#input, InputAddr.globalLockAddr, Lock.READY_FOR_PAGE, seconds * 1000);
  }

  // --- Snow housekeeping
  checkForPeriodicTasks() {
    this.#saveFiles();
  }

  setClipboardText(_text: string) { /* not supported */ }

  updateEmulatorStats(_stats: unknown) { /* not shown */ }

  // --- speed
  /** The emulator's speed in percent of real time, about once a second (86Box only). */
  reportSpeed(percent: number) {
    post({ type: 'speed', percent });
  }

  // --- files the page keeps (the PSP's NAND: firmware and flash1 settings, psp-picker.ts)
  #treeSeen = new Map<string, string>();
  #preloaded = new Set<string>();
  markStored(path: string) { this.#preloaded.add(path); }
  /** Posts the files under dir that are new or changed since the last call (by size and mtime). */
  storeTree(dir: string) {
    const fs = this.#module.FS as EmscriptenFS & { stat(path: string): { mode: number; size: number; mtime: Date } };
    const files: { path: string; data: ArrayBuffer }[] = [];
    const walk = (path: string) => {
      let names: string[];
      try { names = fs.readdir(path); } catch { return; }
      for (const name of names) {
        if (name === '.' || name === '..') continue;
        const p = `${path}/${name}`;
        const st = fs.stat(p);
        if (fs.isDir(st.mode)) { walk(p); continue; }
        const stamp = `${st.size}:${+st.mtime}`;
        const before = this.#treeSeen.get(p);
        this.#treeSeen.set(p, stamp);
        if (before === stamp) continue;
        if (before === undefined && this.#preloaded.delete(p)) continue;   // as the page gave it
        files.push({ path: p.replace(/^\/+/, ''), data: fs.readFile(p).slice().buffer });
      }
    };
    walk(dir);
    if (files.length) postMessage({ type: 'files', files } satisfies WorkerMessage, { transfer: files.map((f) => f.data) });
  }

  // --- errors
  setAbortError(error: string) {
    this.#abortError = error;
  }

  reportError(error: string) {
    // DingusPPC reports a refused CD this way: that is the media's problem, not the VM's.
    if (this.media?.interceptError(error)) { console.warn(error); return; }
    console.error(error);
    post({ type: 'error', error });
  }

  /** Saves the emulator files that are kept in the browser (NVRAM) if they changed. */
  #saveFiles(force = false) {
    this.#savedFiles?.check(this.#module.FS, force);
  }

  didExit(status: number, error?: unknown) {
    this.#saveFiles(true);
    let message = error instanceof Error ? error.message : error ? String(error) : `Exit status ${status}`;
    if (this.#abortError && message.toLowerCase().includes('abort')) message = this.#abortError;
    if (status === 0 && !error) post({ type: 'exit', status });
    else post({ type: 'error', error: message });
  }

}

/** What DisksApi serves: a server disk (ChunkedDisk) or a library item's file (MediaDisk). */
/** Disk `disk`'s view of the chunk worker, through the VM's mailbox (none: no store, reads go to the server). */
function chunkStore(client: MailboxClient | null, disk: number): ChunkStore | undefined {
  if (!client) return undefined;
  return {
    read(index) {
      const r = client.call(CHUNK_OP.READ, disk, 0, index, client.data.length);
      return r.status > 0 ? r.data : null;
    },
    want(chunks, urgent) {
      const list = Uint32Array.from(chunks);
      client.call(CHUNK_OP.WANT, disk, urgent ? 1 : 0, 0, list.byteLength, new Uint8Array(list.buffer));
    },
    trace(index) { post({ type: 'chunk_trace', disk, index }); },
  };
}

type Disk = Pick<ChunkedDisk, 'name' | 'size' | 'read' | 'write' | 'flush'> & { ready?(offset: number, length: number): boolean };

class DisksApi {
  #disks: Disk[];
  #open = new Map<number, Disk>();
  #nextId = 0;
  #module: EmscriptenModule;
  media: MediaPort | null = null;

  constructor(disks: Disk[], module: EmscriptenModule) {
    this.#disks = disks;
    this.#module = module;
  }

  /** Names of the disks the page serves (86Box shows each as a file, src/wasm/host_js.c). */
  names(): string[] { return this.#disks.map((d) => d.name); }

  open(name: string): number {
    const disk = this.#disks.find((d) => d.name === name);
    if (!disk) { console.warn(`Disk not found: ${name}`); return -1; }
    const id = this.#nextId++;
    this.#open.set(id, disk);
    return id;
  }

  close(id: number) { this.#open.get(id)?.flush(); this.#open.delete(id); }

  /** A media file inserted while running (worker-media.ts), under its unique name. Replaces one of that name. */
  add(disk: MediaDisk) { this.remove(disk.name); this.#disks.push(disk); }

  /** Drops a disk from the list; ids already open keep working until closed. */
  remove(name: string) { this.#disks = this.#disks.filter((d) => d.name !== name); }

  flush() { for (const d of this.#disks) d.flush(); }

  /** By open id, or by name (Previous asks for a disk's size before it opens it). */
  size(idOrName: number | string): number {
    if (typeof idOrName === 'number') return this.#get(idOrName).size;
    const disk = this.#disks.find((d) => d.name === idOrName);
    if (!disk) throw new Error(`Disk not found: ${idOrName}`);
    return disk.size;
  }

  /**
   * Whether a range can be read or written without waiting on the network (disk.ts ready()); if not, its chunks
   * are being fetched and the caller (DingusPPC's ATA disk, which stays busy meanwhile) asks again shortly.
   */
  ready(id: number, offset: number, length: number): boolean {
    return this.#get(id).ready?.(offset, length) ?? true;
  }

  read(id: number, ptr: number, offset: number, length: number): number {
    return this.#get(id).read(this.#module.HEAPU8.subarray(ptr, ptr + length), offset, length);
  }

  write(id: number, ptr: number, offset: number, length: number): number {
    return this.#get(id).write(this.#module.HEAPU8.subarray(ptr, ptr + length), offset, length);
  }

  /** A floppy image to insert now (Snow polls this; worker-media.ts / media/snow-floppy-swap.ts). 86Box uses media.takeFloppy(). */
  consumeFloppyName(): string | undefined { return this.media?.consumeFloppyName(); }

  /** Disks inserted while running (Previous): not supported yet. */
  consumeDiskName(): string | undefined { return undefined; }

  /** A CD image to insert now (DingusPPC polls this; worker-media.ts sequences eject-then-insert). */
  consumeCdromName(): string | undefined { return this.media?.consumeCdromName(); }

  #get(id: number): Disk {
    const disk = this.#open.get(id);
    if (!disk) throw new Error(`Disk not open: ${id}`);
    return disk;
  }
}

async function start(config: WorkerConfig) {
  const load = EMULATORS[config.emulator];
  if (!load) throw new Error(`Unknown emulator: ${config.emulator}`);
  const [{ default: createModule }, overlays, savedFiles] = await Promise.all([load(), openOverlays(config), openSavedFiles(config)]);
  // Files saved earlier (NVRAM) replace the packaged ones.
  for (const [name, data] of savedFiles?.stored ?? []) config.files[name] = data.slice().buffer;
  post({ type: 'note', text: 'emulator code loaded' });

  let api: WorkerApi | undefined;
  const module: Record<string, unknown> = {
    arguments: config.args,
    // The 86Box JIT reads the program's own binary for function signatures (getBinarySync).
    wasmBinary: config.wasm,
    // The module goes along too: a threaded build (86Box) sends it to its thread workers.
    instantiateWasm(imports: WebAssembly.Imports, done: (instance: WebAssembly.Instance, module: WebAssembly.Module) => void) {
      WebAssembly.instantiate(config.wasm, imports).then((r) => {
        post({ type: 'note', text: threadsCreated ? `wasm compiled, loading ${threadsCreated} thread workers` : 'wasm compiled' });
        done(r.instance, r.module);
      }, fail);
      return {};
    },
    onRuntimeInitialized: () => post({ type: 'main' }),
    preRun: [() => {
      const fs = (module as unknown as EmscriptenModule).FS;
      // Previous exits at start-up if the folder its settings name for NFS and the printer is missing (Infinite Mac makes it too).
      if (config.emulator === 'previous') fs.mkdirTree('/Shared');
      for (const [name, data] of Object.entries(config.files)) {
        // Files the page passes back (the PSP's NAND) count as already stored: storeTree only posts later changes.
        if (name.startsWith('nand/')) api?.markStored(`/${name}`);
        // A name may contain folders (86Box: nvr/..., roms/machines/...).
        const slash = name.lastIndexOf('/');
        if (slash > 0) fs.mkdirTree(`/${name.slice(0, slash)}`);
        fs.createDataFile(slash > 0 ? `/${name.slice(0, slash)}` : '/', name.slice(slash + 1), new Uint8Array(data), true, true, true);
      }
    }],
    print: (...args: unknown[]) => console.log(...args),
    printErr: (...args: unknown[]) => {
      console.warn(...args);
      const text = args.join(' ');
      if (config.emulator === 'snow') api?.media?.emulatorLog(text);   // its floppy drives' log (media/snow-floppy-swap.ts)
      if (/error|abort|exception|BIOS|^profile/i.test(text)) post({ type: 'note', text: text.slice(0, 320) });
    },
    onExit: (status: number) => api?.didExit(status),
    onAbort: (what: unknown) => api?.didExit(1, what),
  };
  api = new WorkerApi(config, module as unknown as EmscriptenModule, overlays, savedFiles);
  (globalThis as { workerApi?: WorkerApi }).workerApi = api;
  await createModule(module);
}

/** Opens the VM's saved files (NVRAM), unless saving is off or it keeps none. */
async function openSavedFiles(config: WorkerConfig): Promise<SavedFiles | null> {
  if (!config.savedFiles?.length) return null;
  if (!config.saveDisks) { post({ type: 'note', text: 'settings (NVRAM): not saved: turned off for this page' }); return null; }
  const { saved, note } = await SavedFiles.open(config.savedFilesKey, config.savedFiles, (m) => { console.warn(m); post({ type: 'note', text: m }); });
  post({ type: 'note', text: `settings (NVRAM): ${note}` });
  return saved;
}

/** Opens the saved changes of each disk (before the emulator starts: opening them is async). */
async function openOverlays(config: WorkerConfig): Promise<(DiskOverlay | null)[]> {
  return Promise.all(config.disks.map(async (d) => {
    // A failure while running stops the saving, not the VM: reported as a status, not an error.
    const report = (note: string) => { console.warn(note); post({ type: 'disk_status', name: d.name, saving: false, note }); };
    // A disk kept as a file in the desktop app's data folder writes itself there: no overlay.
    if (d.native) { post({ type: 'disk_status', name: d.name, saving: true, note: 'kept as a file in the app folder' }); return null; }
    // A plain-file disk (a CD image read with Range requests) is read-only: nothing to save.
    if (d.manifest.file) { post({ type: 'disk_status', name: d.name, saving: false, note: 'read-only image' }); return null; }
    const { overlay, note } = config.saveDisks
      ? await DiskOverlay.open(d.storageKey, d.manifest, report)
      : { overlay: null, note: 'not saved: turned off for this page' };
    post({ type: 'disk_status', name: d.name, saving: !!overlay, note });
    return overlay;
  }));
}
