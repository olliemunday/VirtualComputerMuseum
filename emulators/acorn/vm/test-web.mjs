// Smoke test of the Arculator web host (build/websmoke/arculator.js) under Node with a stub workerApi: boots
// the A3010 (RISC OS 3.11) for some seconds of wall time (paced, as in the browser), moves the mouse and
// clicks Menu on the Task manager's icon (its menu should be open in the last frame), and writes the last
// frame as a PPM.
//   KEYS=1 node test-web.mjs [seconds]   instead types F12, "echo hi", Return (the * prompt should show "hi")
//   KEYGAP=0 KEYS=1 ...                  the same with each key released at once (a quick tap)
//   node test-web.mjs [seconds] [out.ppm]
//   WARP=1 node test-web.mjs 20     unpaced (the speed reports show how much faster than real time it can run)
//   NO_ROM=1 node test-web.mjs 3     the missing-ROM path (no files in /roms/riscos311/)
// Needs: build-arculator-wasm.sh websmoke. The files come from 3d-web/vms/a3010-riscos311/files/ (as the
// VM a3010-riscos311 in 3d-web/src/vms.ts lays them out); the ROM is files/ROM311 (not in the project's git).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const seconds = Number(process.argv[2] ?? 30);
const out = process.argv[3] ?? path.join(here, 'build/websmoke/frame.ppm');
const src = path.join(here, '../../../3d-web/vms/a3010-riscos311/files');
const noRom = !!process.env.NO_ROM;
const { default: createModule } = await import(path.join(here, 'build/websmoke/arculator.js'));

// emulator path -> file under files/ (3d-web/src/vms.ts A3010_RISCOS311)
const files = {
  'arc.cfg': 'arc.cfg',
  'configs/a3010.cfg': 'a3010.cfg',
  'roms/arcrom_ext': 'arcrom_ext',
  'cmos/a3010.riscos3_new.cmos.bin': 'cmos.bin',
  ...Object.fromEntries(fs.readdirSync(path.join(src, 'ddnoise')).map((f) => [`ddnoise/35/${f}`, `ddnoise/${f}`])),
  ...(noRom ? {} : { 'roms/riscos311/ROM311': 'ROM311' }),
};

// Input script: [time ms, event]. Push the pointer into the bottom right corner, back onto the Task
// manager's acorn icon, and press Menu (right button) there: its menu should be open in the last frame.
const T = seconds * 1000;
const script = [
  ...Array.from({ length: 20 }, (_, i) => [T - 8000 + i * 50, { dx: 60, dy: 60 }]),
  [T - 6000, { dx: -12, dy: -12 }],
  [T - 4000, { b2: 1 }],
  [T - 3900, { b2: 0 }],
];
// KEYS=1: then Escape (closes the menu), F12 (the * command line) and "echo hi", Return.
if (process.env.KEYS) {
  script.length = 0;
  const codes = [0x01, 0x58, 0x12, 0x2e, 0x23, 0x18, 0x39, 0x23, 0x17, 0x1c];
  codes.forEach((c, i) => script.push([T - 5000 + i * 300, { key: c, down: 1 }], [T - 5000 + i * 300 + Number(process.env.KEYGAP ?? 120), { key: c, down: 0 }]));
}

let M;
const t0 = performance.now();
let frame = null, width = 0, height = 0, blits = 0, speed = [], audio = 0, errors = [];
const input = new Int32Array(32);
globalThis.workerApi = {
  InputBufferAddresses: { keyEventFlagAddr: 5, keyCodeAddr: 6, keyStateAddr: 7, mousePositionFlagAddr: 1,
    mouseDeltaXAddr: 13, mouseDeltaYAddr: 14, mouseButtonStateAddr: 4, mouseButton2StateAddr: 16 },
  didOpenVideo(w, h) { width = w; height = h; console.log(`video_open ${w}x${h} at ${((performance.now() - t0) / 1000).toFixed(1)} s`); },
  blit(ptr, size) { frame = M.HEAPU8.slice(ptr, ptr + size); blits++; },
  didOpenAudio(rate, bits, ch) { console.log(`audio_open ${rate} Hz ${bits}-bit ${ch} ch`); },
  audioBufferSize() { return 0; },
  enqueueAudio(ptr, size) { audio += size; },
  acquireInputLock() {
    const now = performance.now() - t0;
    if (!script.length || now < script[0][0]) return 0;
    const e = script.shift()[1];
    input.fill(0); input[4] = -1; input[16] = -1;
    if (e.dx !== undefined) { input[1] = 1; input[13] = e.dx; input[14] = e.dy; }
    if (e.b1 !== undefined) input[4] = e.b1;
    if (e.b2 !== undefined) input[16] = e.b2;
    if (e.key !== undefined) { input[5] = 1; input[6] = e.key; input[7] = e.down; }
    return 1;
  },
  getInputValue(a) { return input[a]; },
  releaseInputLock() { input.fill(0); },
  consumeReset() { return 0; },
  sleep(s) { Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, s * 1000); if (performance.now() - t0 > seconds * 1000) finish(); },
  reportSpeed(p) { speed.push(p); if (performance.now() - t0 > seconds * 1000) finish(); },
  reportError(e) { errors.push(e); console.log(`reportError: ${e}`); },
};

function finish() {
  console.log(`${blits} blits, speed reports ${speed.join(' ')}, audio ${audio} bytes, errors ${errors.length}`);
  if (frame) {
    const rgb = Buffer.alloc(width * height * 3);
    for (let i = 0; i < width * height; i++) rgb[i * 3] = frame[i * 4], rgb[i * 3 + 1] = frame[i * 4 + 1], rgb[i * 3 + 2] = frame[i * 4 + 2];
    fs.writeFileSync(out, Buffer.concat([Buffer.from(`P6 ${width} ${height} 255\n`), rgb]));
    console.log(`wrote ${out}`);
  }
  process.exit(0);
}

await createModule({
  arguments: process.env.WARP ? ['-warp'] : [],
  wasmBinary: fs.readFileSync(path.join(here, 'build/websmoke/arculator.wasm')),
  preRun: [(m) => {
    M = m;
    for (const [name, file] of Object.entries(files)) {
      if (path.dirname(name) !== '.') m.FS.mkdirTree('/' + path.dirname(name));
      m.FS.writeFile('/' + name, fs.readFileSync(path.join(src, file)));
    }
  }],
  onAbort: (w) => console.log('onAbort', w),
  // Errors thrown out of the wasm (a trap) would otherwise end the process silently with status 1.
  quit: (status, toThrow) => { if (status) console.log('exit', status, toThrow?.stack ?? toThrow); throw toThrow; },
  print: (s) => console.log(s),
  printErr: (s) => console.error(s),
});
