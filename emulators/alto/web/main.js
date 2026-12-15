import { dotnet } from './_framework/dotnet.js';

const DISKS = ['bcpl', 'games', 'bravox54', 'diag', 'music', 'animation', 'nonprog', 'xmsmall'];
const ROMS = {
  AltoII: 'C0 C1 C2 C3 U52 U53 U54 U55 U60 U61 U62 U63 U64 U65 U70 U71 U72 U73 U74 U75'.split(' '),
  AltoI: [...Array(32)].map((_, i) => i.toString(8).padStart(2, '0') + '_23.BIN').concat(['C0', 'C1', 'C2', 'C3'].map(c => c + '_23.BIN')),
};
// AltoKey enum order (ContraltoLib/IO/Keyboard.cs)
const NAMES = 'None A B C D E F G H I J K L M N O P Q R S T U V W X Y Z D0 D1 D2 D3 D4 D5 D6 D7 D8 D9 Space Plus Minus Comma Period Semicolon Quote LBracket RBracket FSlash BSlash Arrow Lock LShift RShift LF BS DEL ESC TAB CTRL Return BlankTop BlankMiddle BlankBottom'.split(' ');
const K = Object.fromEntries(NAMES.map((n, i) => [n, i]));
const KEYMAP = {
  Space: K.Space, Period: K.Period, Comma: K.Comma, Quote: K.Quote, Backslash: K.BSlash, IntlBackslash: K.BSlash,
  Slash: K.FSlash, Equal: K.Plus, Minus: K.Minus, Escape: K.ESC, Delete: K.DEL, ArrowLeft: K.Arrow,
  ShiftLeft: K.LShift, ShiftRight: K.RShift, ControlLeft: K.CTRL, ControlRight: K.CTRL, Enter: K.Return,
  F1: K.BlankTop, F2: K.BlankMiddle, F3: K.BlankBottom, F4: K.Lock, Backspace: K.BS, Tab: K.TAB,
  Semicolon: K.Semicolon, BracketLeft: K.LBracket, BracketRight: K.RBracket, ArrowDown: K.LF,
};
for (let c = 65; c <= 90; c++) KEYMAP['Key' + String.fromCharCode(c)] = K[String.fromCharCode(c)];
for (let d = 0; d <= 9; d++) KEYMAP['Digit' + d] = K['D' + d];
const KEYSET = { F5: 0x80, F6: 0x40, F7: 0x20, F8: 0x10, F9: 0x08 };

const $ = id => document.getElementById(id);
const status = t => ($('status').textContent = t);
$('disk').innerHTML = DISKS.map(d => `<option>${d}</option>`).join('');

status('loading runtime…');
const { getAssemblyExports, getConfig } = await dotnet.withDiagnosticTracing(false).create();
const exports = await getAssemblyExports('AltoWeb.dll');
const H = exports.AltoHost;
await dotnet.runMain?.();

async function put(vfs, url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(url + ' ' + r.status);
  H.WriteFile(vfs, new Uint8Array(await r.arrayBuffer()));
}

status('loading ROMs…');
for (const [dir, files] of Object.entries(ROMS))
  await Promise.all(files.map(f => put(`ROM/${dir}/${f}`, `roms/${dir}/${f}`)));

await Promise.all(['ACSOURCE.NEW','ACSOURCE.OLD'].map(f => put(`ROM/${f}`, `roms/${f}`)));

const canvas = $('screen'), ctx = canvas.getContext('2d');
const img = ctx.createImageData(608, 808), px = new Uint32Array(img.data.buffer);
const LIT = 0xffe0f8ff >>> 0; // ABGR little-endian: pale blue-white
let running = false, stepsTotal = 0, t0 = 0;

function draw() {
  const bits = H.GetFrame();
  for (let i = 0, p = 0; i < bits.length; i++) {
    const b = bits[i];
    for (let m = 128; m; m >>= 1) px[p++] = (b & m) ? LIT : 0xff000000;
  }
  ctx.putImageData(img, 0, 0);
}

const ALTO_HZ = 5.88e6;
let lastT = 0, budget = 0;
function loop(now) {
  if (!running) return;
  // Pace to real Alto speed: run (elapsed time * 5.88M) microcycles, one display frame at a time.
  budget = Math.min(budget + (now - lastT) / 1000 * ALTO_HZ, ALTO_HZ / 10);
  lastT = now;
  let drew = false;
  while (budget > 0) {
    const n = H.RunFrame(Math.min(budget, 2_000_000) | 0 || 1);
    if (n < 0) { running = false; status('error: ' + H.GetLastError()); console.error(H.GetLastError()); return; }
    budget -= n; stepsTotal += n;
    if (H.FrameReady()) drew = true;
  }
  if (drew) draw();
  const dt = (performance.now() - t0) / 1000;
  if (dt > 1) { status(`running ${(stepsTotal / dt / 1e6).toFixed(2)}M steps/s (real Alto: 5.88M)`); stepsTotal = 0; t0 = performance.now(); }
  requestAnimationFrame(loop);
}

async function boot() {
  running = false;
  const d = $('disk').value;
  status('loading disk…');
  await put('/disk0.dsk', `disks/${d}.dsk`);
  const r = H.Start('/disk0.dsk', '', 'OneKRom');
  if (r !== 'ok') { status('start failed'); console.error(r); return; }
  running = true; stepsTotal = 0; budget = 0; t0 = lastT = performance.now();
  canvas.focus();
  requestAnimationFrame(loop);
}
$('boot').onclick = boot;
$('reset').onclick = () => H.Reset();
window.__alto = { H, boot };
status('ready — pick a disk and Boot');

canvas.addEventListener('keydown', e => {
  if (KEYSET[e.code]) H.KeysetDown(KEYSET[e.code]);
  else if (KEYMAP[e.code] !== undefined) H.KeyDown(KEYMAP[e.code]);
  else return;
  e.preventDefault();
});
canvas.addEventListener('keyup', e => {
  if (KEYSET[e.code]) H.KeysetUp(KEYSET[e.code]);
  else if (KEYMAP[e.code] !== undefined) H.KeyUp(KEYMAP[e.code]);
  else return;
  e.preventDefault();
});
// Mouse: Alto buttons Left=4 Middle=1 Right=2. Relative motion via pointer lock-free deltas.
canvas.addEventListener('mousemove', e => {
  const r = canvas.getBoundingClientRect();
  const x = Math.round((e.clientX - r.left) * 608 / r.width), y = Math.round((e.clientY - r.top) * 808 / r.height);
  H.MouseMoveAbs(x, y);
});
canvas.addEventListener('mousedown', e => { canvas.focus(); H.MouseDown([4, 1, 2][e.button] || 0); e.preventDefault(); });
canvas.addEventListener('mouseup', e => { H.MouseUp([4, 1, 2][e.button] || 0); e.preventDefault(); });
canvas.addEventListener('contextmenu', e => e.preventDefault());
