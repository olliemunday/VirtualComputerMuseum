// Smoke test of the Genesis web host (build/websmoke/genesis.js) under Node with a stub workerApi: runs a ROM for a few
// seconds of wall time (paced, as in the browser), presses buttons on the way, and checks video, sound, input,
// pacing and the battery file. With no ROM argument it uses the homebrew test ROM from make-test-rom.py and asserts
// what that ROM does; with a ROM it just runs it, presses Start and writes the last frame.
//   node test-web.mjs [rom.md|.bin|.sms|.gg] [seconds] [out.ppm]
// Needs: build-genesis-wasm.sh websmoke
// Env: MODE=md|h32|sms|gg picks the test ROM (default md; h32 = the VDP in 256-wide mode, stretched to 320);
//      ARGS="--opt genesis_plus_gx_region_detect=pal" runs the Mega Drive as a PAL console (320 x 240 at 50 Hz, the test picture letterboxed);
//      BATTERY=file preloads /battery.sav; ARGS="--full" etc. are added to the emulator's arguments.
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const mode = process.env.MODE ?? 'md';
let romPath = process.argv[2];
const own = !romPath;
if (own) {
  fs.mkdirSync(path.join(here, 'build'), { recursive: true });
  romPath = path.join(here, `build/test-${mode}.${mode === 'sms' || mode === 'gg' ? mode : 'md'}`);
  execFileSync('python3', [path.join(here, 'make-test-rom.py'), romPath, mode], { stdio: 'inherit' });
}
// The core picks the console from the file's name: the ROM goes in as game.<md | sms | gg | sg>.
const ext = path.extname(romPath).slice(1).toLowerCase();
const romName = ext === 'sms' || ext === 'gg' || ext === 'sg' ? `game.${ext}` : 'game.md';
const seconds = Number(process.argv[3] ?? 7);
const out = process.argv[4] ?? path.join(here, 'build/websmoke/frame.ppm');
const { default: createModule } = await import(path.join(here, 'build/websmoke/genesis.js'));

// PC scan codes, as 3d-web/src/vm/pc-keys.ts sends them: X (button B / 1), Z (A), Right, O (pad 2 B), Enter.
const X = 0x2d, RIGHT = 0x14d, O = 0x18, ENTER = 0x1c;
// [time ms, code, down]: the test ROM turns the pad state into the backdrop colour (see make-test-rom.py).
const script = own
  ? [[1500, X, 1], [2200, X, 0], [2700, RIGHT, 1], [3400, RIGHT, 0], [3900, O, 1], [4600, O, 0], [6000, X, 1]]
  : [[2000, ENTER, 1], [2300, ENTER, 0]];

let M, t0 = performance.now();
let slept = 0, width = 0, height = 0, frame = null, audio = 0, audioPeak = 0, audioRate = 0, speeds = [], keys = 0, started = 0;
const samples = [];   // [time ms, RGBA of the pixel at the picture's centre] per blit
const input = new Int32Array(32);
const queue = script.map((e) => [...e]);
globalThis.workerApi = {
  InputBufferAddresses: { keyEventFlagAddr: 5, keyCodeAddr: 6, keyStateAddr: 7 },
  didOpenVideo(w, h) { width = w; height = h; console.log(`video_open ${w}x${h}`); started = performance.now(); },
  blit(ptr, size) {
    frame = M.HEAPU8.slice(ptr, ptr + size);
    const c = ((height >> 1) * width + (width >> 1)) * 4;
    samples.push([performance.now() - t0, frame[c], frame[c + 1], frame[c + 2], frame[c + 3]]);
  },
  didOpenAudio(rate, bits, ch) { audioRate = rate; console.log(`audio_open ${rate} Hz ${bits}-bit ${ch} ch`); },
  audioBufferSize() { return 0; },
  enqueueAudio(ptr, size) {
    audio += size;
    const v = new DataView(M.HEAPU8.buffer, ptr, size);   // big-endian S16, stereo
    for (let i = 0; i < size; i += 2) audioPeak = Math.max(audioPeak, Math.abs(v.getInt16(i, false)));
  },
  acquireInputLock() {
    const now = performance.now() - t0;
    if (queue.length && now >= queue[0][0]) {
      const [, code, down] = queue.shift();
      input[5] = 1; input[6] = code; input[7] = down; keys++;
      return 1;
    }
    return 0;
  },
  getInputValue(a) { return input[a]; },
  releaseInputLock() { input[5] = 0; },
  consumeReset() { return 0; },
  sleep(s) { const t = performance.now(); Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, s * 1000); slept += performance.now() - t; if (performance.now() - t0 > seconds * 1000) finish(); },
  reportSpeed(p) { speeds.push(p); },
  reportError(e) { console.error(`workerApi.reportError: ${e}`); fails.push(e); finish(); },
};
const fails = [];

function colorAt(from, to) {   // the picture colour seen in [from, to] ms, as 'r,g,b' (most common)
  const seen = new Map();
  for (const [t, r, g, b] of samples) if (t >= from && t < to) seen.set(`${r},${g},${b}`, (seen.get(`${r},${g},${b}`) ?? 0) + 1);
  return [...seen.entries()].sort((a, b) => b[1] - a[1])[0]?.[0] ?? 'none';
}

function finish() {
  const run = (performance.now() - started) / 1000;
  const fps = samples.length / run;
  console.log(`busy ${(100 * (1 - slept / (performance.now() - started))).toFixed(1)}% of wall time (the rest is sleeping)`);
  console.log(`${samples.length} blits in ${run.toFixed(1)} s = ${fps.toFixed(2)} fps, speed reports ${speeds.join(' ')}%, audio ${audio} bytes (peak ${audioPeak}), ${keys} key events`);
  if (frame) {
    const rgb = Buffer.alloc(width * height * 3);
    for (let i = 0; i < width * height; i++) rgb[i * 3] = frame[i * 4], rgb[i * 3 + 1] = frame[i * 4 + 1], rgb[i * 3 + 2] = frame[i * 4 + 2];
    fs.mkdirSync(path.dirname(out), { recursive: true });
    fs.writeFileSync(out, Buffer.concat([Buffer.from(`P6 ${width} ${height} 255\n`), rgb]));
    console.log(`wrote ${out}`);
  }
  let bad = fails.length;
  const check = (ok, what) => { console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}`); if (!ok) bad++; };
  try {
    const sav = M.FS.readFile('/battery.sav');
    console.log(`battery.sav: ${sav.length} bytes, bytes ${[...sav.slice(0, 4)].join(' ')}`);
    fs.writeFileSync(path.join(path.dirname(out), 'battery.sav'), sav);
    if (own && mode.includes('md') || own && mode === 'h32') check(sav[1] >= 1 && sav[3] === 0x53, `battery RAM written (power-on count ${sav[1]}${process.env.BATTERY ? ', preloaded' : ''})`);
  } catch { console.log('no /battery.sav'); if (own && (mode === 'md' || mode === 'h32')) check(false, 'battery RAM written'); }
  if (frame) {
    check(frame[3] === 255 && frame[(width * height - 1) * 4 + 3] === 255, 'pixels are opaque');
    if (own) {
      const want = mode === 'sms' ? [256, process.env.ARGS?.includes('--full') ? 224 : 192] : mode === 'gg' ? [160, 144] : [320, process.env.ARGS?.includes('--full') || process.env.ARGS?.includes('=pal') ? 240 : 224];
      check(width === want[0] && height === want[1], `video ${width}x${height} (expected ${want.join('x')})`);
    }
  } else check(false, 'a frame arrived');
  // The console's own rate: 59.92 Hz NTSC Mega Drive, 60 Hz Master System / Game Gear.
  check(fps > 58 && fps < 62 || process.env.ARGS?.includes('=pal') && fps > 48 && fps < 52, `paced at about 60 frames/s (${fps.toFixed(2)})`);
  // The core's rate (44100 Hz, stereo S16 = 4 bytes a frame) times the run's length, within 10 %.
  const expect = audioRate * 4 * run;
  check(audioRate === 44100 && audio > expect * 0.9 && audio < expect * 1.1, `sound cadence ${audio} bytes vs ${Math.round(expect)} expected (${audioRate} Hz stereo)`);
  if (own) check(audioPeak > 0, `sound is not silent (the test ROM plays a PSG tone; peak ${audioPeak})`);
  else check(audioPeak > 0, 'sound is not silent');
  if (own) {
    const idle = colorAt(900, 1400), a = colorAt(1800, 2100), right = colorAt(3000, 3300), pad2 = colorAt(4200, 4500), after = colorAt(5000, 5800);
    console.log(`colours: idle ${idle}, X ${a}, Right ${right}, pad 2 O ${pad2}, released ${after}`);
    check(a !== idle && a !== 'none', 'X (button B / 1) changes the picture');
    check(right !== idle && right !== a, 'D-pad Right (arrow key) changes it differently');
    if (mode === 'sms' || mode === 'gg') console.log('(pad 2 is not wired in the 8-bit test ROMs)');
    else check(pad2 !== idle && pad2 !== a && pad2 !== right, 'pad 2 B (O key) changes it differently');
    check(after === idle, 'releasing the keys restores it');
    // X is held again from 6 s on, so the backdrop is not black in the last frame: --full letterboxes the 224-line
    // Mega Drive picture with 8 black lines on top and 8 below (the Master System one: 16 and 16).
    const full = (process.env.ARGS ?? '').includes('--full') || (process.env.ARGS ?? '').includes('=pal');
    const rowDark = (y) => { const c = (y * width + (width >> 1)) * 4; return frame[c] + frame[c + 1] + frame[c + 2] === 0; };
    check(!rowDark(height >> 1), 'the held button colours the picture');
    if (full && mode !== 'gg') {
      const bar = mode === 'sms' ? 16 : 8;
      check(rowDark(0) && rowDark(bar - 1) && !rowDark(bar) && !rowDark(height - bar - 1) && rowDark(height - bar) && rowDark(height - 1), `--full: black bars of ${bar} lines around the picture`);
    } else {
      check(!rowDark(0) && !rowDark(height - 1), 'the picture fills the output');
    }
  }
  console.log(bad ? `${bad} FAILED` : 'all passed');
  process.exit(bad ? 1 : 0);
}

const args = [...(process.env.ARGS ?? '').split(' ').filter(Boolean)];
await createModule({
  wasmBinary: fs.readFileSync(path.join(here, 'build/websmoke/genesis.wasm')),
  arguments: args,
  preRun: [(m) => {
    M = m;
    m.FS.writeFile(`/${romName}`, fs.readFileSync(romPath));
    if (process.env.BATTERY) m.FS.writeFile('/battery.sav', fs.readFileSync(process.env.BATTERY));
  }],
  print: (s) => console.log(s),
  printErr: (s) => console.error(s),
});
