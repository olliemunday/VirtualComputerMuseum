// The Apple II module for 3d-web's emulator worker (src/vm/worker.ts). Not Emscripten: apple2.wasm is plain
// wasm32-unknown-unknown (Rust, src/lib.rs), and this file stands in for the Emscripten glue. It follows the
// same contract: a default export createModule(module) that instantiates through module.instantiateWasm,
// exposes module.HEAPU8, calls module.onRuntimeInitialized, and then runs the emulator's main loop forever
// (it sleeps in workerApi.sleep, so it never returns), using the global `workerApi` the worker defines.
const WIDTH = 560, HEIGHT = 384, SAMPLE_RATE = 48000;
const FRAME_SECONDS = 1 / 60;
const CPU_HZ = 1023000;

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

  let deadline = performance.now();
  let statStart = deadline, statCycles = x.a2_cycles();
  for (;;) {
    pollInput();
    if (api.consumeReset?.()) x.a2_reset();
    x.a2_run_frame(0);
    api.blit(x.a2_fb_ptr(), fbLen);
    const audioLen = x.a2_audio_len();
    // Drop a block rather than let the page's buffer fall more than 0.25 s behind.
    if (audioLen && api.audioBufferSize() < SAMPLE_RATE * 2 / 4) api.enqueueAudio(x.a2_audio_ptr(), audioLen);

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
