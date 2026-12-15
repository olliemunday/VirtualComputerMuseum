// Runs the PDP-7 (Unix v0) in a Web Worker for the PDP-7 machine (src/pdp7-machine.ts).
// The Teletype on the page paces the printer: the worker posts each character the machine prints
// and the page answers {type:'ttoDone'} when the 33 has finished printing it (10 chars/s).
// Echo is off: a real 33 prints what you type itself (local copy on the page).
//   page -> worker: {type:'key', code}  {type:'ttoDone'}  {type:'start'}  {type:'mips', mips}
//   worker -> page: {type:'out', codes:number[]}  {type:'status', text, halted?}
import { PDP7 } from './pdp7.js';

const DISK = '/vms/pdp7-unix/';
let m: PDP7 | null = null;
let mips = 1;          // ~period speed (the line clock is 16000 instructions per tick)
let timer: ReturnType<typeof setTimeout> | null = null;
let out: number[] = [];

async function boot() {
  const [img, rim] = await Promise.all(['image.fs', 'boot.rim'].map(async (f) => {
    const r = await fetch(DISK + f);
    if (!r.ok) throw new Error(`${f}: HTTP ${r.status}`);
    return new Uint8Array(await r.arrayBuffer());
  }));
  m = new PDP7();
  m.echo = false;
  m.ttoManual = true;
  m.loadDisk(img);
  m.loadBootTape(rim);
  m.onOutput = (c) => { out.push(c); };
  postMessage({ type: 'status', text: 'running' });
  schedule();
}

function flush() { if (out.length) { postMessage({ type: 'out', codes: out }); out = []; } }

function slice() {
  timer = null;
  if (!m) return;
  const t0 = performance.now();
  const reason = m.run(Math.round(mips * 1e6 * 0.016));
  flush();
  if (reason) { postMessage({ type: 'status', text: 'halted: ' + reason, halted: true }); return; }
  timer = setTimeout(slice, Math.max(0, 16 - (performance.now() - t0)));
}
function burst() {
  if (!m) return;
  const reason = m.run(Math.round(mips * 1e6 * 0.002));
  flush();
  if (reason) postMessage({ type: 'status', text: 'halted: ' + reason, halted: true });
}
function schedule() { if (!timer) timer = setTimeout(slice, 0); }

onmessage = (e: MessageEvent) => {
  const d = e.data;
  switch (d.type) {
    case 'start': if (!m) boot().catch((err) => postMessage({ type: 'status', text: 'error: ' + err.message, halted: true })); break;
    case 'key': if (m) { m.keyIn(d.code); schedule(); } break;
    // The printer finished a character: let the machine see the flag now rather than at the next
    // slice, so the line runs at the 33's speed instead of losing a slice's latency per character.
    case 'ttoDone': if (m) { m.ttoComplete(); burst(); schedule(); } break;
    case 'mips': mips = d.mips; break;
    case 'debug': { const x = m as unknown as Record<string, unknown>; postMessage({ type: 'debug', state: m?.state(), ttoBusy: x?.ttoBusy, intFlags: x?.intFlags, ion: x?.ion, icount: x?.icount, inq: x?.inq, timer: !!timer }); break; }
  }
};
