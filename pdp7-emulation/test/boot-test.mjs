// Headless acceptance test: boot Unix v0, log in, run ls.  node test/boot-test.mjs
import { readFileSync } from 'node:fs';
import { PDP7 } from '../src/pdp7.js';

const dir = new URL('../disk/', import.meta.url);
const m = new PDP7();
m.loadDisk(readFileSync(new URL('image.fs', dir)));
m.loadBootTape(readFileSync(new URL('boot.rim', dir)));
let out = '';
m.onOutput = (c) => { out += String.fromCharCode(c); };
m.logUnknown = (iot, pc) => console.error(`[unknown IOT ${iot.toString(8)} at pc ${pc.toString(8)}]`);

function runUntil(pattern, limit = 200e6, start = out.length) {
  let spent = 0;
  while (spent < limit) {
    const r = m.run(100000);
    spent += 100000;
    if (r) { console.log(out); console.error('HALT:', r, m.state()); console.error(m.dumpHistory(40)); process.exit(2); }
    if (out.slice(start).replace(/\r/g, '').includes(pattern)) return;
  }
  console.log(out);
  console.error(`TIMEOUT waiting for ${JSON.stringify(pattern)}`, m.state());
  console.error(m.dumpHistory(40));
  process.exit(1);
}
function type(s) { for (const ch of s) m.keyIn(ch.charCodeAt(0)); }

const t0 = Date.now();
runUntil('login:');
type('ken\r');   runUntil('password:');
type('ken\r');   runUntil('@');
const mark = out.length;
type('ls\r');    runUntil('trysys.s\n@ ', 200e6, mark);
const ls = out.slice(mark);
console.log(out);
const need = ['dd', 'maksys.s', 's1.s', 'sys.rc', 'system'];
const missing = need.filter(n => !ls.includes(n));
console.error(missing.length ? 'FAIL missing: ' + missing : 'PASS', `(${m.icount} instr, ${Date.now() - t0} ms)`);
process.exit(missing.length ? 1 : 0);
