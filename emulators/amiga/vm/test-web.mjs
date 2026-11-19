// Smoke test of the UAE web host (build/websmoke/uae.js) under Node with a stub workerApi: boots an Amiga 500
// (68000, 512K chip + 512K slow, OCS, PAL) for a few seconds of wall time (paced, as in the browser) and writes
// the last frame.
//   node test-web.mjs [seconds] [out.ppm]
//   KICKSTART=/path/kick13.rom node test-web.mjs   a Kickstart file instead of the built-in AROS ROM
//   ADF=/path/disk.adf node test-web.mjs           a disk in DF0:
//   UAE_ARGS="-s warp=true" node test-web.mjs 8    unpaced speed (UAE's warp mode); any other -s option too
// Needs: build-uae-wasm.sh websmoke.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const seconds = Number(process.argv[2] ?? 8);
const out = process.argv[3] ?? path.join(here, 'build/websmoke/uae_frame.ppm');
const { default: createModule } = await import(path.join(here, 'build/websmoke/uae.js'));

// The A500. Every option is UAE's own config syntax (cfgfile.cpp), passed as -s key=value.
const config = {
  cpu_type: '68000', cpu_compatible: 'true', cycle_exact: 'false', cpu_speed: 'real',
  chipset: 'ocs', chipmem_size: '1', bogomem_size: '2', fastmem_size: '0', ntsc: 'false',
  nr_floppies: '1', floppy0type: '0', floppy1type: '-1',
  sound_output: 'exact', sound_frequency: '48000', sound_channels: 'stereo',
  kickstart_rom_file: process.env.KICKSTART ? '/kick.rom' : ':AROS',
  ...(process.env.ADF ? { floppy0: '/df0.adf' } : {}),
};
const args = [...Object.entries(config).flatMap(([k, v]) => ['-s', `${k}=${v}`]),
  ...(process.env.UAE_ARGS ?? '').split(' ').filter(Boolean)];

let M; // the module (main() runs before createModule resolves)
const t0 = performance.now();
let frame = null, width = 0, height = 0, blits = 0, speed = [], audio = 0, audioOpen = '';
const input = new Int32Array(32);
const done = () => performance.now() - t0 > seconds * 1000;
globalThis.workerApi = {
  InputBufferAddresses: { globalLockAddr: 0, mousePositionFlagAddr: 1, mouseButtonStateAddr: 4, keyEventFlagAddr: 5,
    keyCodeAddr: 6, keyStateAddr: 7, mouseDeltaXAddr: 13, mouseDeltaYAddr: 14, mouseButton2StateAddr: 16 },
  didOpenVideo(w, h) { width = w; height = h; console.log(`video_open ${w}x${h}`); },
  blit(ptr, size) { frame = M.HEAPU8.slice(ptr, ptr + size); blits++; },
  didOpenAudio(rate, bits, ch) { audioOpen = `${rate} Hz ${bits}-bit ${ch} ch`; console.log(`audio_open ${audioOpen}`); },
  audioBufferSize() { return 0; },
  enqueueAudio(ptr, size) { audio += size; },
  acquireInputLock() { return 0; },
  getInputValue(a) { return input[a]; },
  releaseInputLock() {},
  consumeReset() { return 0; },
  sleep(s) { Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, s * 1000); if (done()) finish(); },
  reportSpeed(p) { speed.push(p); if (done()) finish(); },
};

function finish() {
  console.log(`${blits} blits, speed reports ${speed.join(' ')}, audio ${audio} bytes`);
  if (frame) {
    const rgb = Buffer.alloc(width * height * 3);
    for (let i = 0; i < width * height; i++) rgb[i * 3] = frame[i * 4], rgb[i * 3 + 1] = frame[i * 4 + 1], rgb[i * 3 + 2] = frame[i * 4 + 2];
    fs.writeFileSync(out, Buffer.concat([Buffer.from(`P6 ${width} ${height} 255\n`), rgb]));
    console.log(`wrote ${out}`);
  }
  process.exit(0);
}

await createModule({
  wasmBinary: fs.readFileSync(path.join(here, 'build/websmoke/uae.wasm')),
  arguments: args,
  preRun: [(m) => {
    M = m;
    if (process.env.KICKSTART) m.FS.writeFile('/kick.rom', fs.readFileSync(process.env.KICKSTART));
    if (process.env.ADF) m.FS.writeFile('/df0.adf', fs.readFileSync(process.env.ADF));
  }],
  print: (s) => { if (process.env.VERBOSE) console.log(s); },
  printErr: (s) => console.error(s),
});
