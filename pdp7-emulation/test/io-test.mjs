// More I/O: read a file, create a file (disk write), read it back.  node test/io-test.mjs
import { readFileSync } from 'node:fs';
import { PDP7 } from '../src/pdp7.js';

const dir = new URL('../disk/', import.meta.url);
const m = new PDP7();
m.loadDisk(readFileSync(new URL('image.fs', dir)));
m.loadBootTape(readFileSync(new URL('boot.rim', dir)));
let out = '';
m.onOutput = (c) => { out += String.fromCharCode(c); };
const norm = () => out.replace(/\r/g, '');

function wait(pat, from) {
  for (let i = 0; i < 600; i++) {
    const r = m.run(100000);
    if (r) { console.log(norm()); throw new Error('halt ' + r + ' ' + m.state()); }
    if (norm().slice(from).includes(pat)) return;
  }
  console.log(norm());
  throw new Error('timeout waiting for ' + JSON.stringify(pat));
}
function cmd(s, expect) {
  const from = norm().length;
  for (const ch of s + '\r') m.keyIn(ch.charCodeAt(0));
  wait(expect, from);
  return norm().slice(from);
}

wait('login:', 0);
cmd('ken', 'password:');
cmd('ken', '@ ');
const rc = cmd('cat sys.rc', '@ ');
console.log(rc);
cmd('cp sys.rc copy.x', '@ ');
const ls = cmd('ls', '@ ');
if (!ls.includes('copy.x')) throw new Error('cp did not create copy.x:\n' + ls);
const cat = cmd('cat copy.x', '@ ');
console.log(cat);
if (!m.diskDirty) throw new Error('disk was never written');
console.log('PASS (disk written back to the in-memory image)');
