// The Apple II module for 3d-web's emulator worker (src/vm/worker.ts). Not Emscripten: apple2.wasm is plain
// wasm32-unknown-unknown (Rust, src/lib.rs), and this file stands in for the Emscripten glue. It follows the
// same contract: a default export createModule(module) that instantiates through module.instantiateWasm,
// exposes module.HEAPU8, calls module.onRuntimeInitialized, and then runs the emulator's main loop forever
// (it sleeps in workerApi.sleep, so it never returns), using the global `workerApi` the worker defines.
const WIDTH = 560, HEIGHT = 384, SAMPLE_RATE = 48000;
const FRAME_SECONDS = 1 / 60;
const CPU_HZ = 1023000;
/** While a drive spins, extra frames run flat out within this much of each 1/60 s (AppleWin's "enhanced disk speed"). */
const DISK_BUDGET_MS = 11;
/** a2_disk_insert's format codes, by file extension (anything else: DOS order). */
const DISK_FORMATS = { po: 1, nib: 2, woz: 3 };

export default async function createModule(module) {
  let memory;
  const imports = {
    env: {
      a2_log(ptr, len) {
        console.error('apple2:', new TextDecoder().decode(new Uint8Array(memory.buffer, ptr, len)));
      },
    },
  };
  const instance = await new Promise((resolve, reject) => {
    module.instantiateWasm(imports, (inst) => resolve(inst));
  });
  const x = instance.exports;
  memory = x.memory;
  // Growing memory detaches old views: always read through the current buffer.
  let heap = new Uint8Array(memory.buffer);
  Object.defineProperty(module, 'HEAPU8', {
    get() {
      if (heap.buffer !== memory.buffer) heap = new Uint8Array(memory.buffer);
      return heap;
    },
  });
  for (const hook of module.preRun ?? []) hook();
  x.a2_init();
  module.onRuntimeInitialized?.();
  run(x, module);
}

function run(x, module) {
  const api = globalThis.workerApi;
  const addr = api.InputBufferAddresses;
  api.didOpenVideo(WIDTH, HEIGHT);
  api.didOpenAudio(SAMPLE_RATE, 16, 1);
  const fbLen = x.a2_fb_len();
  // The page hands over one key event per lock: take it whenever the lock is ours.
  const pollInput = () => {
    if (!api.acquireInputLock()) return;
    if (api.getInputValue(addr.keyEventFlagAddr)) {
      x.a2_key_event(api.getInputValue(addr.keyCodeAddr), api.getInputValue(addr.keyStateAddr));
    }
    api.releaseInputLock();
  };

  // The Disk II's two drives are library media slots (worker-media.ts FloppySlots): an insert reads the whole image
  // into the wasm, an eject just drops it. Writes are kept in the wasm only, until the disk comes out.
  const media = api.media;
  const floppy = () => {
    const c = media?.takeFloppy?.();
    if (!c) return;
    if (c.action === 2) { x.a2_disk_eject(c.drive); media.floppyDone(c.drive, 2, 1); return; }
    const id = api.disks.open(c.name);
    if (id < 0) { media.floppyDone(c.drive, 1, -2); return; }
    let ok = 0;
    try {
      const size = api.disks.size(id);
      const ptr = x.a2_disk_buf(size);
      if (api.disks.read(id, ptr, 0, size) === size) {
        const ext = c.name.slice(c.name.lastIndexOf('.') + 1).toLowerCase();
        ok = x.a2_disk_insert(c.drive, DISK_FORMATS[ext] ?? 0);
      }
    } catch (e) {
      console.warn('apple2: disk read failed', e);
    } finally {
      api.disks.close(id);
    }
    media.floppyDone(c.drive, 1, ok ? 1 : 0);
  };
  const spinningDisk = (w) => (w & 3) === 3 || (w & 12) === 12;
  let diskWord = -1;
  const diskStatus = () => {
    const w = x.a2_disk_status();
    if (w !== diskWord) { diskWord = w; api.floppyStatus?.(w); }
  };

  let deadline = performance.now();
  let statStart = deadline, statCycles = x.a2_cycles();
  for (;;) {
    const frameStart = performance.now();
    pollInput();
    if (api.consumeReset?.()) x.a2_reset();
    floppy();
    x.a2_run_frame(0);
    // A drive is spinning: run on flat out (no sound for those frames), as AppleWin does, so a DOS 3.3 boot takes
    // seconds rather than over a minute. Only a drive with a disk in it (an empty one spins at power on until RESET).
    let fast = false;
    while (spinningDisk(x.a2_disk_status()) && performance.now() - frameStart < DISK_BUDGET_MS) {
      diskStatus();
      x.a2_run_frame(0);
      fast = true;
    }
    diskStatus();
    api.blit(x.a2_fb_ptr(), fbLen);
    const audioLen = x.a2_audio_len();
    // Drop a block rather than let the page's buffer fall more than 0.25 s behind.
    if (!fast && audioLen && api.audioBufferSize() < SAMPLE_RATE * 2 / 4) api.enqueueAudio(x.a2_audio_ptr(), audioLen);

    const now = performance.now();
    if (now - statStart >= 1000) {
      const cycles = x.a2_cycles();
      api.reportSpeed?.(Math.round((cycles - statCycles) / ((now - statStart) / 1000) / CPU_HZ * 100));
      statStart = now;
      statCycles = cycles;
    }
    deadline += FRAME_SECONDS * 1000;
    if (now - deadline > 100) deadline = now;   // far behind (paused, tab hidden): don't catch up in a burst
    // sleep() returns early when the page has input waiting: take it, then sleep the rest.
    for (let left = deadline - performance.now(); left > 0.5; left = deadline - performance.now()) {
      api.sleep(left / 1000);
      pollInput();
    }
  }
}
