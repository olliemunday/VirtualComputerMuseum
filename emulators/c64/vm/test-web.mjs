// Smoke test of the VICE web host (build/websmoke/vice.js or xpet.js) under Node with a stub workerApi: runs
// x64sc (or xpet with MACHINE=pet) for a few seconds of wall time (paced, as in the browser), types a line, and
// writes the last frame.
//   node test-web.mjs [seconds] [out.ppm] [text to type]
//   MACHINE=pet node test-web.mjs [seconds] [out.ppm] [text to type]
// Needs: build-vice-wasm.sh websmoke [c64|pet]. The ROMs come from external-sources/vice-3.10/data/{C64,PET}.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const seconds = Number(process.argv[2] ?? 4);
const pet = process.env.MACHINE === 'pet';
const out = process.argv[3] ?? path.join(here, `build/websmoke/${pet ? 'pet_' : 'web_'}frame.ppm`);
const text = process.argv[4] ?? 'PRINT 2+2\n';
const dir = pet ? 'PET' : 'C64';
const roms = path.join(here, '../../../external-sources/vice-3.10/data', dir);
const name = pet ? 'xpet' : 'vice';
const { default: createModule } = await import(path.join(here, `build/websmoke/${name}.js`));
// The machine's files (as 3d-web/src/vms.ts C64_BASIC / PET_2001_BASIC) and arguments.
const files = pet
  ? ['kernal-1.901439-04-07.bin', 'basic-1.901439-09-05-02-06.bin', 'edit-1-n.901439-03.bin', 'characters-1.901447-08.bin', 'white.vpl']
  : ['kernal-901227-03.bin', 'basic-901226-01.bin', 'chargen-901225-01.bin'];
const args = pet
  ? ['-default', '-config', '/nonexistent/vicerc', '-directory', '/', '-model', '2001', '-CRTCpalette', 'white', '-sounddev', 'web',
    '-soundrate', '48000', '-drive8type', '0', '-CRTCfilter', '0', '+CRTCdsize']
  : ['-default', '-config', '/nonexistent/vicerc', '-directory', '/', '-kernal', 'kernal-901227-03.bin',
    '-basic', 'basic-901226-01.bin', '-chargen', 'chargen-901225-01.bin', '-sounddev', 'web', '-soundrate', '48000',
    '-drive8type', '0', '-VICIIfilter', '0', '+VICIIdsize'];

// PC scan codes for the characters typed (as 3d-web/src/vm/pc-keys.ts sends them).
// '+' is Shift+= on a PC (the PET maps by character); the C64 has + where the PC has - (by position).
const SC = { ' ': 0x39, '\n': 0x1c, '2': 0x03, '4': 0x05, P: 0x19, R: 0x13, I: 0x17, N: 0x31, T: 0x14 };
const events = [];
for (const ch of text) {
  if (ch === '+' && pet) events.push([0x2a, 1], [0x0d, 1], [0x0d, 0], [0x2a, 0]);
  else if (ch === '+') events.push([0x0c, 1], [0x0c, 0]);
  else { const c = SC[ch]; if (c) events.push([c, 1], [c, 0]); }
}

let M; // the module (main() runs before createModule resolves)
const t0 = performance.now();
let frame = null, width = 0, height = 0, blits = 0, speed = [], audio = 0, keysTaken = 0, nextKeyAt = 3500;
const input = new Int32Array(32);
globalThis.workerApi = {
  InputBufferAddresses: { keyEventFlagAddr: 5, keyCodeAddr: 6, keyStateAddr: 7 },
  didOpenVideo(w, h) { width = w; height = h; console.log(`video_open ${w}x${h}`); },
  blit(ptr, size) { frame = M.HEAPU8.slice(ptr, ptr + size); blits++; },
  didOpenAudio(rate, bits, ch) { console.log(`audio_open ${rate} Hz ${bits}-bit ${ch} ch`); },
  audioBufferSize() { return 0; },
  enqueueAudio(ptr, size) { audio += size; },
  acquireInputLock() {
    const now = performance.now() - t0;
    if (events.length && now > nextKeyAt) {
      const [code, down] = events.shift();
      input[5] = 1; input[6] = code; input[7] = down; keysTaken++; nextKeyAt = now + 60;
      return 1;
    }
    return 0;
  },
  getInputValue(a) { return input[a]; },
  releaseInputLock() { input[5] = 0; },
  consumeReset() { return 0; },
  sleep(s) { Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, s * 1000); if (performance.now() - t0 > seconds * 1000) finish(); },
  reportSpeed(p) { speed.push(p); if (performance.now() - t0 > seconds * 1000) finish(); },
};

function finish() {
  console.log(`${blits} blits, speed reports ${speed.join(' ')}, audio ${audio} bytes, ${keysTaken} key events`);
  if (frame) {
    const rgb = Buffer.alloc(width * height * 3);
    for (let i = 0; i < width * height; i++) rgb[i * 3] = frame[i * 4], rgb[i * 3 + 1] = frame[i * 4 + 1], rgb[i * 3 + 2] = frame[i * 4 + 2];
    fs.writeFileSync(out, Buffer.concat([Buffer.from(`P6 ${width} ${height} 255\n`), rgb]));
    console.log(`wrote ${out}`);
  }
  process.exit(0);
}

const mod = await createModule({
  wasmBinary: fs.readFileSync(path.join(here, `build/websmoke/${name}.wasm`)),
  arguments: [...args, ...(process.env.VICE_ARGS ?? '').split(' ').filter(Boolean)],
  preRun: [(m) => {
    M = m;
    m.FS.mkdir(`/${dir}`);
    for (const f of files) m.FS.writeFile(`/${dir}/${f}`, fs.readFileSync(path.join(roms, f)));
  }],
  print: (s) => console.log(s),
  printErr: (s) => console.error(s),
});
