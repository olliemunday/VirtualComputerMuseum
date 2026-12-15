// Intellec 8/80 web terminal. Wasm exports: see src/lib.rs (i8_*).
const term = document.getElementById('term');
const stat = document.getElementById('stat');
const leds = document.getElementById('leds');

const bytes = await (await fetch('intellec8.wasm')).arrayBuffer();
const { instance } = await WebAssembly.instantiate(bytes, {});
const x = instance.exports;
// --- CP/M mode (?cpm): load the system disk image into drive A and boot the 1975 CP/M from it
if (new URLSearchParams(location.search).has('cpm')) {
  const img = new Uint8Array(await (await fetch('cpm-1975.img')).arrayBuffer());
  // get the pointer first: the first call allocates the machine, which can grow (detach) wasm memory
  const ptr = x.i8_disk_ptr(0), len = x.i8_disk_len();
  new Uint8Array(x.memory.buffer, ptr, len).set(img.subarray(0, len));
  x.i8_cpm(1);
  document.querySelector('header span').textContent = '8080 @ 2 MHz · 1975 CP/M (PL/M build) · TTY console';
}

// --- tiny teletype: \r = column 0, \n = new line, 0x08 = backspace
let lines = [''], col = 0;
function put(c) {
  if (c === 13) col = 0;
  else if (c === 10) { lines.push(''); col = 0; if (lines.length > 500) lines.shift(); }
  else if (c === 8) col = Math.max(0, col - 1);
  else if (c >= 32 && c < 127) {
    let l = lines[lines.length - 1];
    l = l.padEnd(col, ' ');
    lines[lines.length - 1] = l.slice(0, col) + String.fromCharCode(c) + l.slice(col + 1);
    col++;
  }
}
function render() {
  term.textContent = lines.join('\n') + '█';
  term.scrollTop = term.scrollHeight;
}

function drain() {
  const n = x.i8_tx_len();
  if (!n) return false;
  const out = new Uint8Array(x.memory.buffer, x.i8_tx_ptr(), n);
  for (const c of out) put(c);
  x.i8_tx_clear();
  return true;
}

// --- input
term.addEventListener('keydown', (e) => {
  let c = null;
  if (e.ctrlKey && e.key.length === 1) c = e.key.toUpperCase().charCodeAt(0) & 0x1f;
  else if (e.key === 'Enter') c = 13;
  else if (e.key === 'Backspace') c = 0x7f; // RUBOUT
  else if (e.key === 'Escape') c = 27;
  else if (e.key.length === 1 && !e.metaKey) c = e.key.charCodeAt(0);
  if (c === null) return;
  e.preventDefault();
  x.i8_key(c);
});
term.focus();
document.addEventListener('click', () => term.focus());
document.getElementById('reset').onclick = () => { x.i8_reset(); lines = ['']; col = 0; term.focus(); };

// --- main loop: 2 MHz = 2000 T-states per ms
let last = performance.now();
function frame(now) {
  const dt = Math.min(now - last, 50);
  last = now;
  x.i8_run(Math.round(dt * 2000));
  drain();
  render();
  const p = x.i8_panel();
  leds.textContent = [...Array(8)].map((_, i) => (p >> (7 - i)) & 1 ? '●' : '○').join('');
  stat.textContent = 'PC=' + x.i8_pc().toString(16).toUpperCase().padStart(4, '0') + (x.i8_halted() ? ' HALT' : '');
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
window.i8 = x; // console access for poking memory
