// Runs the PDP-7 in a Web Worker.  Protocol:
//   page -> worker: {type:'key', code}  {type:'speed', mips}  {type:'echo', on}
//                   {type:'ttoManual', on}  {type:'ttoDone'}  {type:'reset'}  {type:'exportDisk'}
//   worker -> page: {type:'out', text, printed}  {type:'status', text, ...}  {type:'disk', bytes}
import { PDP7 } from '../src/pdp7.js';

const DISK = new URL('../disk/', import.meta.url);
let m = null;
let mips = 4;                       // millions of PDP-7 instructions per second
let outBuf = '';          // everything to display (printer + echo), in order
let printedBuf = '';      // only characters the machine printed (for a teletype bridge)
let manual = false;
let echo = true;
let timer = null;

async function boot() {
  const [img, rim] = await Promise.all(
    ['image.fs', 'boot.rim'].map(async (f) => {
      const r = await fetch(new URL(f, DISK));
      if (!r.ok) throw new Error(`${f}: HTTP ${r.status}`);
      return new Uint8Array(await r.arrayBuffer());
    }));
  m = new PDP7();
  m.echo = echo;
  m.loadDisk(img);
  m.loadBootTape(rim);
  m.ttoManual = manual;
  m.onOutput = (c) => {
    const ch = String.fromCharCode(c);
    outBuf += ch; printedBuf += ch;
    if (manual) flush();               // host paces the printer: deliver at once
  };
  m.onEcho = (c) => { outBuf += String.fromCharCode(c); };
  postMessage({ type: 'status', text: 'booted' });
  schedule();
}

function flush() {
  if (outBuf) { postMessage({ type: 'out', text: outBuf, printed: printedBuf }); outBuf = ''; printedBuf = ''; }
}

function slice() {
  timer = null;
  if (!m) return;
  const t0 = performance.now();
  const reason = m.run(Math.round(mips * 1e6 * 0.016));   // ~16 ms of machine time
  flush();
  if (reason) {
    postMessage({ type: 'status', text: 'halted: ' + reason, state: m.state(), history: m.dumpHistory(24), halted: true });
    return;
  }
  const spent = performance.now() - t0;
  timer = setTimeout(slice, Math.max(0, 16 - spent));
}
function schedule() { if (!timer) timer = setTimeout(slice, 0); }

onmessage = (e) => {
  const d = e.data;
  switch (d.type) {
    case 'key': if (m) { m.keyIn(d.code); schedule(); } break;
    case 'speed': mips = d.mips; break;
    case 'ttoManual': manual = d.on; if (m) m.ttoManual = manual; break;
    case 'ttoDone': if (m) { m.ttoComplete(); schedule(); } break;
    case 'echo': echo = d.on; if (m) m.echo = echo; break;
    case 'reset': if (timer) clearTimeout(timer); timer = null; m = null; outBuf = ''; printedBuf = ''; boot(); break;
    case 'exportDisk': if (m) postMessage({ type: 'disk', bytes: m.exportDisk() }); break;
  }
};

boot().catch((err) => postMessage({ type: 'status', text: 'error: ' + err.message, halted: true }));
