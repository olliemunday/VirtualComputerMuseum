// Smoke test of the web build's workerApi contract under Node, with a stub of 3d-web's WorkerApi
// (3d-web/src/vm/worker.ts). Needs the `websmoke` build (the web build, loadable by Node):
//   emulators/psp/vm/build-ppsspp-wasm.sh websmoke   (SMOKE_BUILD=build/websmoke-mt for the pthread build)
//   node emulators/psp/vm/test-web.mjs [--disk] [content.pbp|.iso|-] [frames] [out.ppm]
// The content goes into MEMFS as the page's VmDefinition.files do (or, with --disk, is served lazily
// through workerApi.disks, read with fs.readSync, so the core reaches it through the frontend's libretro
// VFS). Default content: pspautotests/demos/cube.pbp; "-" runs with none (the "no game" card).
// Presses Enter (PSP Start) for a moment to exercise the input path.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const asDisk = args[0] === '--disk' ? (args.shift(), true) : false;
const content = args[0] === '-' ? (args.shift(), null)
  : args[0] && !/^\d+$/.test(args[0]) ? args.shift()
  : path.join(here, '../../../external-sources/ppsspp/pspautotests/demos/cube.pbp');
const bin = asDisk ? content : null;
const frames = Number(args[0] ?? 300);
const ppmOut = args[1];

// InputAddr from 3d-web/src/vm/shared.ts
const A = { globalLockAddr: 0, mousePositionFlagAddr: 1, mousePositionXAddr: 2, mousePositionYAddr: 3, mouseButtonStateAddr: 4,
  keyEventFlagAddr: 5, keyCodeAddr: 6, keyStateAddr: 7, audioContextRunningFlagAddr: 10, speedFlagAddr: 11, speedAddr: 12,
  mouseDeltaXAddr: 13, mouseDeltaYAddr: 14, keyModifiersAddr: 15, mouseButton2StateAddr: 16, pausedAddr: 19,
  cdromTrayActionAddr: 20, frameRequestFlagAddr: 21 };
const input = new Int32Array(new SharedArrayBuffer(32 * 4));
input[A.audioContextRunningFlagAddr] = 1;

const stats = { videoOpen: [], blits: 0, blitRows: 0, audioBytes: 0, audioOpen: null, speeds: [], sleeps: 0, sleptMs: 0,
  locks: 0, diskReads: 0, diskBytes: 0 };
let module;
let lastFrame = null;
let width = 0, height = 0;
// Key events queued for the emulator: [scancode, down]
const keyQueue = [];

const fileBin = bin ? fs.openSync(bin, 'r') : null;
const disks = {
  names: () => (bin ? [path.basename(bin)] : []),
  open: (name) => (bin && name === path.basename(bin) ? 1 : -1),
  close: () => {},
  flush: () => {},
  size: () => fs.fstatSync(fileBin).size,
  read: (id, ptr, offset, length) => {
    stats.diskReads++;
    const n = fs.readSync(fileBin, module.HEAPU8, ptr, length, offset);
    stats.diskBytes += n;
    return n;
  },
  write: () => -1,
};

globalThis.workerApi = {
  InputBufferAddresses: A,
  disks,
  didOpenVideo(w, h) { stats.videoOpen.push(`${w}x${h}`); width = w; height = h; },
  blit(ptr, size, rect) {
    stats.blits++;
    stats.blitRows += rect ? rect.bottom - rect.top : height;
    lastFrame = module.HEAPU8.slice(ptr, ptr + size);
  },
  didOpenAudio(rate, bits, ch) { stats.audioOpen = `${rate} Hz ${bits}-bit ${ch}ch`; },
  audioBufferSize: () => 0,
  enqueueAudio(ptr, size) { stats.audioBytes += size; },
  acquireInputLock() {
    // The page side: hand over one key event per lock, as host.ts does. main() never yields to
    // Node's event loop, so the key presses are scheduled here by wall time.
    const t = performance.now() - t0;
    if (pressAt.length && t >= pressAt[0][0]) keyQueue.push(pressAt.shift()[1]);
    if (!keyQueue.length) return 0;
    const [code, down] = keyQueue.shift();
    input[A.keyEventFlagAddr] = 1; input[A.keyCodeAddr] = code; input[A.keyStateAddr] = down;
    stats.locks++;
    return 1;
  },
  releaseInputLock() { input[A.keyEventFlagAddr] = 0; },
  getInputValue: (addr) => input[addr],
  sleep(seconds) {
    stats.sleeps++;
    const t = performance.now();
    if (seconds > 0) Atomics.wait(input, A.globalLockAddr, 0, seconds * 1000);
    stats.sleptMs += performance.now() - t;
  },
  reportSpeed(p) { stats.speeds.push(p); },
};

// Press Start (Enter, scan code 0x1c) 1 s after start, release it 0.25 s later.
const pressAt = [[1000, [0x1c, 1]], [1250, [0x1c, 0]]];
const emulator = (await import(path.join(here, process.env.SMOKE_BUILD ?? 'build/websmoke', 'ppsspp.js'))).default;
const t0 = performance.now();
const argv = [`--max-frames=${frames}`];
if (content) argv.push(asDisk ? `/disk/${path.basename(content)}` : `/${path.basename(content)}`);
await emulator({
  arguments: argv,
  // module is set here: blit() and disks.read() run inside main(), before the factory's promise resolves.
  preRun: [(m) => { module = m; if (content && !asDisk) m.FS.writeFile(`/${path.basename(content)}`, fs.readFileSync(content)); }],
  print: (s) => console.log(s),
  printErr: (s) => { if (!s.startsWith('[vfs]')) console.error(s); },
  onAbort: (e) => console.error('abort', e),
});
const secs = (performance.now() - t0) / 1000;
console.log(JSON.stringify({ frames, wallSeconds: +secs.toFixed(2), ...stats, sleptMs: Math.round(stats.sleptMs) }));
if (ppmOut && lastFrame) {
  const rgb = Buffer.alloc(width * height * 3);
  for (let i = 0; i < width * height; i++) { rgb[i * 3] = lastFrame[i * 4]; rgb[i * 3 + 1] = lastFrame[i * 4 + 1]; rgb[i * 3 + 2] = lastFrame[i * 4 + 2]; }
  fs.writeFileSync(ppmOut, Buffer.concat([Buffer.from(`P6\n${width} ${height}\n255\n`), rgb]));
  console.log(`wrote ${ppmOut}`);
}
