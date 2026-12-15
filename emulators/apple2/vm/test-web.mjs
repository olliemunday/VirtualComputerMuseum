// Smoke test of the web module under Node, with a stub workerApi: boots the //e, types a BASIC line through
// the same key codes the page sends, and checks the screen. Usage: node test-web.mjs [out.ppm] [disk image]
// With no disk the drive spins at power on, so RESET is pressed first (as on a real //e). With a disk image, it goes in
// drive 1 through the media calls the worker makes (takeFloppy / disks / floppyDone) and boots; nothing is typed.
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const out = process.argv[2] ?? join(here, 'build', 'frame.ppm');
const diskPath = process.argv[3];
const disk = diskPath ? readFileSync(diskPath) : null;
const wasm = readFileSync(join(here, 'build', 'apple2.wasm'));
const { default: createModule } = await import(join(here, 'build', 'apple2.js'));

// PC scan codes (3d-web/src/vm/pc-keys.ts) for the characters we type.
const SC = { P: 0x19, R: 0x13, I: 0x17, N: 0x31, T: 0x14, '2': 0x03, '+': 0x0d, Enter: 0x1c, Shift: 0x2a };
const script = [  // [frame, code, down]
  ...['P', 'R', 'I', 'N', 'T'].flatMap((k) => [[k, 1], [k, 0]]),
  ['Space', 1], ['Space', 0],
  ['2', 1], ['2', 0], ['Shift', 1], ['+', 1], ['+', 0], ['Shift', 0], ['2', 1], ['2', 0],
  ['Enter', 1], ['Enter', 0],
].map(([k, d]) => [k === 'Space' ? 0x39 : SC[k], d]);

const FRAMES = disk ? 900 : 400;
let frame = 0, audioBytes = 0, audioNonZero = 0, fb, video, queue = [...script];
let heap, resetDone = false, diskTaken = false;
const floppyWords = [];
const stop = new Error('done');
const input = {};
const workerApi = {
  InputBufferAddresses: { keyEventFlagAddr: 5, keyCodeAddr: 6, keyStateAddr: 7 },
  didOpenVideo: (w, h) => { video = { w, h }; },
  didOpenAudio: (rate, bits, ch) => { console.log(`audio ${rate} Hz ${bits}-bit ${ch} ch`); },
  blit(ptr, size) { fb = heap().slice(ptr, ptr + size); if (++frame >= FRAMES) throw stop; },
  audioBufferSize: () => 0,
  enqueueAudio(ptr, size) {
    audioBytes += size;
    const b = heap().subarray(ptr, ptr + size);
    for (let i = 0; i < size; i += 2) if (b[i] || b[i + 1]) audioNonZero++;
  },
  acquireInputLock() {
    // Hand over one key event from frame 300 on (the boot takes ~2 s of emulated time).
    const ev = frame >= 180 && !disk ? queue.shift() : undefined;
    input[5] = ev ? 1 : 0; input[6] = ev?.[0] ?? 0; input[7] = ev?.[1] ?? 0;
    return 1;
  },
  getInputValue: (a) => input[a] ?? 0,
  releaseInputLock() {},
  consumeReset: () => (!disk && frame === 100 && !resetDone ? (resetDone = true, 1) : 0),
  floppyStatus(w) { floppyWords.push(`${frame}:${w}`); },
  media: disk && {
    takeFloppy: () => (diskTaken ? null : (diskTaken = true, { action: 1, drive: 0, readOnly: false, name: `m-1-0/${diskPath.split('/').pop()}` })),
    floppyDone(drive, action, ok) { console.log(`floppyDone drive ${drive} action ${action} ok ${ok}`); },
  },
  disks: {
    open: () => 1, close() {}, size: () => disk.length,
    read(id, ptr, off, len) { heap().set(disk.subarray(off, off + len), ptr); return len; },
  },
  reportSpeed() {},
  // Real time, as in the worker: the module paces itself to 60 frames a second.
  sleep: (seconds) => Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, seconds * 1000),
};
globalThis.workerApi = workerApi;

const module = {
  instantiateWasm: (imports, done) => { WebAssembly.instantiate(wasm, imports).then((r) => done(r.instance, r.module)); return {}; },
  preRun: [],
};
heap = () => module.HEAPU8;
const t0 = performance.now();
try { await createModule(module); } catch (e) { if (e !== stop) throw e; }
const ms = performance.now() - t0;

// Text on screen: count lit pixels by 80x24 cell is overkill; just dump the frame and a coarse ASCII render.
const { w, h } = video;
let lit = 0;
for (let i = 0; i < w * h; i++) if (fb[i * 4] + fb[i * 4 + 1] + fb[i * 4 + 2] > 300) lit++;
const ppm = Buffer.concat([Buffer.from(`P6 ${w} ${h} 255\n`), Buffer.from(Array.from({ length: w * h }, (_, i) => [fb[i * 4], fb[i * 4 + 1], fb[i * 4 + 2]]).flat())]);
writeFileSync(out, ppm);
console.log(`${frame} frames in ${ms.toFixed(0)} ms (${(frame / 60 * 1000 / ms * 100).toFixed(0)}% of real time), video ${w}x${h}, lit pixels ${lit}, audio ${audioBytes} bytes (${audioNonZero} non-zero samples), frame -> ${out}`);
if (floppyWords.length) console.log(`floppy status (frame:word) ${floppyWords.join(' ')}`);
if (!lit) { console.error('FAIL: blank screen'); process.exit(1); }
