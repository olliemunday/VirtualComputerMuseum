// Page side of the standalone Ymir page: file pickers, canvas, WebAudio, keyboard/gamepad -> Saturn pad 1.
// The emulator runs in worker.js; shared memory layout in shared.js.
import { CTRL, SCREEN_BYTES, AUDIO_FRAMES, Button } from './shared.js';

const $ = (id) => document.getElementById(id);
const canvas = $('screen');
const ctx2d = canvas.getContext('2d');
const statusEl = $('status');
const speedEl = $('speed');

function log(text) {
  statusEl.textContent += `${text}\n`;
  statusEl.scrollTop = statusEl.scrollHeight;
}

if (!crossOriginIsolated) log('Not cross-origin isolated: serve this page with server.mjs (COOP/COEP headers).');

let worker = null;
let ctrl, screen, audioSab, audioCtx, audioNode;
let lastFrame = -1, pixels = null;

const KEYS = {
  ArrowUp: Button.Up, ArrowDown: Button.Down, ArrowLeft: Button.Left, ArrowRight: Button.Right,
  Enter: Button.Start, NumpadEnter: Button.Start,
  KeyZ: Button.A, KeyX: Button.B, KeyC: Button.C,
  KeyA: Button.X, KeyS: Button.Y, KeyD: Button.Z,
  KeyQ: Button.L, KeyW: Button.R,
};
let keyBits = 0, padBits = 0;

function pushPad() {
  if (!ctrl) return;
  Atomics.store(ctrl, CTRL.pad, keyBits | padBits);
  Atomics.add(ctrl, CTRL.wake, 1);
  Atomics.notify(ctrl, CTRL.wake);
}

addEventListener('keydown', (e) => {
  const b = KEYS[e.code];
  if (!b || !worker || e.target instanceof HTMLInputElement) return;
  e.preventDefault();
  keyBits |= b;
  pushPad();
});
addEventListener('keyup', (e) => {
  const b = KEYS[e.code];
  if (!b) return;
  keyBits &= ~b;
  pushPad();
});

// Standard-mapping gamepad: face buttons A B C / X Y Z, shoulders L R, Start.
function pollGamepad() {
  let bits = 0;
  for (const gp of navigator.getGamepads?.() ?? []) {
    if (!gp || gp.mapping !== 'standard') continue;
    const p = (i) => gp.buttons[i]?.pressed;
    if (p(0)) bits |= Button.A;
    if (p(1)) bits |= Button.B;
    if (p(7)) bits |= Button.C;     // right trigger
    if (p(2)) bits |= Button.X;
    if (p(3)) bits |= Button.Y;
    if (p(6)) bits |= Button.Z;     // left trigger
    if (p(4)) bits |= Button.L;
    if (p(5)) bits |= Button.R;
    if (p(9)) bits |= Button.Start;
    if (p(12) || gp.axes[1] < -0.5) bits |= Button.Up;
    if (p(13) || gp.axes[1] > 0.5) bits |= Button.Down;
    if (p(14) || gp.axes[0] < -0.5) bits |= Button.Left;
    if (p(15) || gp.axes[0] > 0.5) bits |= Button.Right;
  }
  if (bits !== padBits) {
    padBits = bits;
    pushPad();
  }
}

function draw() {
  requestAnimationFrame(draw);
  pollGamepad();
  if (!ctrl) return;
  const n = Atomics.load(ctrl, CTRL.frame);
  if (n === lastFrame) return;
  lastFrame = n;
  const w = ctrl[CTRL.width], h = ctrl[CTRL.height];
  if (!w || !h) return;
  if (canvas.width !== w || canvas.height !== h) {
    canvas.width = w;
    canvas.height = h;
  }
  if (!pixels || pixels.width !== w || pixels.height !== h) pixels = new ImageData(w, h);
  pixels.data.set(screen.subarray(0, w * h * 4));   // ImageData can't wrap shared memory: copy
  ctx2d.putImageData(pixels, 0, 0);
}
requestAnimationFrame(draw);

async function startAudio() {
  if (!audioCtx) {
    audioCtx = new AudioContext({ sampleRate: 44100, latencyHint: 'interactive' });
    await audioCtx.audioWorklet.addModule('audio-worklet.js');
  }
  audioNode?.disconnect();
  audioNode = new AudioWorkletNode(audioCtx, 'ymir-audio', { outputChannelCount: [2], processorOptions: { sab: audioSab } });
  audioNode.connect(audioCtx.destination);
  await audioCtx.resume();
  if (audioCtx.sampleRate !== 44100) log(`audio: context runs at ${audioCtx.sampleRate} Hz, pitch will be off`);
}

$('start').addEventListener('click', async () => {
  const bios = $('bios').files[0] ?? null;
  const discs = [...$('disc').files];
  if (!bios) log('No BIOS picked: the core runs its do-nothing IPL, the screen stays black.');
  worker?.terminate();
  ctrl = new Int32Array(new SharedArrayBuffer(CTRL.size * 4));
  screen = new Uint8Array(new SharedArrayBuffer(SCREEN_BYTES));
  audioSab = new SharedArrayBuffer(8 + AUDIO_FRAMES * 2 * 4);
  lastFrame = -1;
  try {
    await startAudio();
    ctrl[CTRL.audioRunning] = 1;
  } catch (e) {
    log(`audio off: ${e.message}`);
  }
  worker = new Worker(new URL('worker.js', import.meta.url), { type: 'module' });
  worker.onmessage = ({ data }) => {
    if (data.type === 'log') log(data.text);
    else if (data.type === 'speed') speedEl.textContent = `speed ${data.percent}%`;
    else if (data.type === 'exit') { log(`emulator stopped (${data.status})`); $('reset').disabled = true; }
  };
  worker.onerror = (e) => log(`worker error: ${e.message}`);
  worker.postMessage({ type: 'start', bios, discs, ctrl: ctrl.buffer, screen: screen.buffer, audio: audioSab });
  $('reset').disabled = false;
  pushPad();
});

$('reset').addEventListener('click', () => {
  if (!ctrl) return;
  Atomics.store(ctrl, CTRL.reset, 1);
});
