#!/usr/bin/env node
// Golden test for src/pc-build: builds each preset (src/pc-build/presets.ts) with buildConfig() and compares it,
// section by section and key by key, with the hand-written 86box.cfg of the VM it reproduces. The only differences
// allowed are hdd_01_fn and fdd_0N_fn (a generated VM names its own disk and floppy images). Each preset must also
// pass validateBuild(), and buildFiles() must name only ROMs/NVRAM that exist in the source folders.
// The TypeScript is bundled with the same esbuild binary build.sh uses, into a temp folder, then imported.
// Run:  node scripts/test-pc-config.mjs     (from 3d-web/)
import { execFileSync } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const WEB = join(dirname(fileURLToPath(import.meta.url)), '..');
const ROOT = join(WEB, '..');
const tmp = mkdtempSync(join(tmpdir(), 'pc-config-'));
const out = join(tmp, 'pc-build.mjs');
const src = join(WEB, 'src/pc-build');
const entry = join(tmp, 'entry.ts');
writeFileSync(entry, ['config', 'compat', 'presets', 'types'].map((f) => `export * from ${JSON.stringify(join(src, f))};`).join('\n'));
execFileSync('esbuild', [entry, '--bundle', '--format=esm', '--platform=node', `--outfile=${out}`, '--log-level=warning'], { stdio: 'inherit' });
const m = await import(pathToFileURL(out).href);
rmSync(tmp, { recursive: true, force: true });

// Each preset and the hand-written configs it must match (the source in emulators/pc/ first, then the packaged copy).
const GOLDEN = {
  'pc-pvi486-win95': ['emulators/pc/vm/web/pvi486/86box.cfg', '3d-web/vms/pc-pvi486-win95/files/86box.cfg'],
  'pc-p166-win95': ['emulators/pc/vm/web/86box.cfg', '3d-web/vms/pc-p166-win95/files/86box.cfg'],
  'pc-ibm5150-basic': ['emulators/pc/vm/web/ibmpc5150/86box.cfg', '3d-web/vms/pc-ibm5150-basic/files/86box.cfg'],
  'pc-deskpro386': ['emulators/pc/vm/web/deskpro386/86box.cfg', '3d-web/vms/pc-deskpro386/files/86box.cfg'],
};
const ALLOWED = /^(hdd_01_fn|fdd_0\d_fn)$/;

function parse(text) {
  const secs = new Map(); let cur = null;
  for (const raw of text.split('\n')) {
    const line = raw.trim();
    if (!line || line.startsWith('#') || line.startsWith(';')) continue;
    const s = line.match(/^\[(.+)\]$/);
    if (s) { cur = new Map(); secs.set(s[1], cur); continue; }
    const kv = line.match(/^([^=]+?)\s*=\s*(.*)$/);
    if (kv && cur) cur.set(kv[1], kv[2]);
  }
  return secs;
}

function diff(want, got) {
  const errs = [], allowed = [];
  for (const name of new Set([...want.keys(), ...got.keys()])) {
    const a = want.get(name), b = got.get(name);
    if (!a) { errs.push(`extra section [${name}]`); continue; }
    if (!b) { errs.push(`missing section [${name}]`); continue; }
    for (const k of new Set([...a.keys(), ...b.keys()])) {
      if (a.get(k) === b.get(k)) continue;
      const msg = `[${name}] ${k}: want ${a.get(k) ?? '(none)'}, got ${b.get(k) ?? '(none)'}`;
      (ALLOWED.test(k) ? allowed : errs).push(msg);
    }
  }
  return { errs, allowed };
}

let failed = 0;
for (const [id, files] of Object.entries(GOLDEN)) {
  const build = m.PRESETS[id];
  if (!build) { console.log(`FAIL ${id}: no preset`); failed++; continue; }
  const got = m.buildConfig(build, { hddFile: 'disks/win95.img' });
  const problems = [];
  const v = m.validateBuild(build);
  if (!v.ok) problems.push(...v.reasons.map((r) => `validateBuild: ${r}`));
  for (const [emu, path] of Object.entries(m.buildFiles(build))) {
    const src = [...m.catalog.board, ...m.catalog.gpu].flatMap((p) => [...p.roms, ...(p.defaultNvr ? [p.defaultNvr] : [])]).find((f) => f.path === emu);
    const abs = emu.startsWith('nvr/') ? join(ROOT, src.source) : join(ROOT, 'external-sources/86boxroms', src.source);
    if (!existsSync(abs)) problems.push(`buildFiles: ${emu} -> ${path}: source ${abs} missing`);
  }
  const checked = [];
  for (const f of files) {
    const abs = join(ROOT, f);
    if (!existsSync(abs)) { checked.push(`${f} (absent, skipped)`); continue; }
    const want = readFileSync(abs, 'utf8');
    const { errs, allowed } = diff(parse(want), parse(got));
    problems.push(...errs.map((e) => `${f}: ${e}`));
    const nKeys = [...parse(want).values()].reduce((n, s) => n + s.size, 0);
    checked.push(`${f} (${nKeys} keys${allowed.length ? `, allowed diffs: ${allowed.length}` : ''}${got === want ? ', byte-identical' : ''})`);
  }
  if (problems.length) { failed++; console.log(`FAIL ${id}`); problems.forEach((p) => console.log(`  ${p}`)); }
  else console.log(`ok   ${id}`);
  checked.forEach((c) => console.log(`       ${c}`));
  if (v.notes.length) v.notes.forEach((n) => console.log(`       note: ${n}`));
}

// The allowed differences really are the only ones: own disk name and a floppy inserted at power-on.
{
  const want = parse(readFileSync(join(ROOT, GOLDEN['pc-pvi486-win95'][0]), 'utf8'));
  const got = parse(m.buildConfig(m.PRESETS['pc-pvi486-win95'], { hddFile: 'disks/other.img', floppyFn: ['floppies/dos622-1.img'] }));
  const { errs, allowed } = diff(want, got);
  const ok = !errs.length && allowed.length === 2 && got.get('Floppy and CD-ROM drives').get('fdd_01_fn') === 'floppies/dos622-1.img';
  if (!ok) failed++;
  console.log(`${ok ? 'ok  ' : 'FAIL'} pvi486 with own disk + boot floppy: ${[...errs, ...allowed].join('; ')}`);
}

// A few compat cases that must be refused.
const base = m.PRESETS['pc-pvi486-win95'];
const expectBad = [
  ['TX97-XE in the Baby AT case', m.checkPart(base, 'board', 'asus-tx97xe')],
  ['486 DX-50 on the PVI-486 (50 MHz bus)', m.checkPart(base, 'cpu', 'i486-dx-50')],
  ['Pentium 166 on the PVI-486', m.checkPart(base, 'cpu', 'pentium-166')],
  ['SB16 in the IBM 5150 (8-bit slots)', m.checkPart(m.PRESETS['pc-ibm5150-basic'], 'sound', 'sb16')],
  ['hard disk on the Deskpro 386 (no IDE)', m.checkPart(m.PRESETS['pc-deskpro386'], 'hdd', 'ide-420mb')],
  ['one 8 MB SIMM on the MS-5119 (bank of 2)', m.validateBuild({ ...m.PRESETS['pc-p166-win95'], ram: ['simm72-8mb', null, null, null] })],
];
const expectGood = [
  ['486 DX2-66 on the PVI-486', m.checkPart(base, 'cpu', 'i486-dx2-66')],
  ['S3 Trio64V+ PCI on the PVI-486', m.checkPart(base, 'gpu', 's3-trio64vp-stealth64v-pci')],
  ['1.2 GB disk on the PVI-486 (LBA)', m.checkPart(base, 'hdd', 'ide-1.2gb')],
  ['8 MB SIMM in RAM slot 1 of the PVI-486', m.checkPart(base, 'ram', 'simm72-8mb', 0)],
];
console.log('\ncompat:');
for (const [name, r] of expectBad) {
  if (r.ok) { failed++; console.log(`FAIL should be refused: ${name}`); } else console.log(`ok   refused: ${name}: ${r.reasons[0]}`);
}
for (const [name, r] of expectGood) {
  if (!r.ok) { failed++; console.log(`FAIL should be allowed: ${name}: ${r.reasons.join('; ')}`); } else console.log(`ok   allowed: ${name}`);
}

console.log(failed ? `\n${failed} failure(s)` : '\nall passed');
process.exit(failed ? 1 : 0);
