#!/usr/bin/env node
// Tests for the media library's pure parts (src/media/detect.ts, cue.ts, kinds.ts, the protocol packing in
// src/vm/shared.ts) and the SAB mailbox + MediaDisk across two worker_threads (both server modes: Atomics.waitAsync
// and the polling fallback; a timeout; a late answer ignored). Bundled with the esbuild binary build.sh uses.
// Run:  node scripts/test-media.mjs     (from 3d-web/)
import { execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { Worker } from 'node:worker_threads';
import assert from 'node:assert/strict';

const WEB = join(dirname(fileURLToPath(import.meta.url)), '..');
const tmp = mkdtempSync(join(tmpdir(), 'media-test-'));
const out = join(tmp, 'media.mjs');
const entry = join(tmp, 'entry.ts');
writeFileSync(entry, [
  ...['detect', 'cue', 'kinds', 'mailbox', 'media-disk', 'types', 'cd-swap', 'floppy-swap', 'pc-cd-swap', 'slot-state'].map((f) => `export * from ${JSON.stringify(join(WEB, 'src/media', f))};`),
  `export * from ${JSON.stringify(join(WEB, 'src/vm/shared'))};`,
].join('\n'));
execFileSync('esbuild', [entry, '--bundle', '--format=esm', '--platform=node', `--outfile=${out}`, '--log-level=warning'], { stdio: 'inherit' });
const m = await import(pathToFileURL(out).href);

let failed = 0, passed = 0;
async function test(name, fn) {
  try { await fn(); passed++; console.log(`ok   ${name}`); }
  catch (e) { failed++; console.log(`FAIL ${name}\n     ${e.stack?.split('\n').slice(0, 3).join('\n     ')}`); }
}

// ---- detect ------------------------------------------------------------------------------------------------------
const K = 1024;
const head = (size = 65536) => new Uint8Array(size);
const put = (h, at, s) => { for (let i = 0; i < s.length; i++) h[at + i] = s.charCodeAt(i); return h; };

await test('detect: floppy sizes', () => {
  const cases = [[160, 'floppy-5.25'], [180, 'floppy-5.25'], [320, 'floppy-5.25'], [360, 'floppy-5.25'], [1200, 'floppy-5.25'],
    [720, 'floppy-3.5'], [1440, 'floppy-3.5'], [2880, 'floppy-3.5'], [400, 'floppy-3.5'], [800, 'floppy-3.5']];
  for (const [kb, kind] of cases) {
    const d = m.detect('disk.img', kb * K);
    assert.equal(d.kind, kind, `${kb}K`);
    assert.equal(d.format, 'img');
    assert.ok(d.confidence >= 0.8, `${kb}K confidence ${d.confidence}`);
    assert.ok(d.alternatives.length > 0, 'alternatives offered');
  }
});
await test('detect: unknown name, floppy size only', () => {
  const d = m.detect('DISK1', 1474560);
  assert.equal(d.kind, 'floppy-3.5');
  assert.ok(d.confidence > 0 && d.confidence < 0.5);
});
await test('detect: ISO 9660 plain, raw Mode 1, raw Mode 2', () => {
  const plain = put(head(), 0x8001, 'CD001');
  let d = m.detect('game', 600 * 1048576, plain);
  assert.equal(d.kind, 'cd'); assert.equal(d.format, 'iso'); assert.ok(d.reasons.some((r) => r.includes('iso9660')));
  d = m.detect('track.bin', 600 * 1048576, put(head(), 16 * 2352 + 17, 'CD001'));
  assert.equal(d.kind, 'cd'); assert.equal(d.format, 'bin'); assert.equal(d.confidence, 1);
  d = m.detect('track.bin', 600 * 1048576, put(head(), 16 * 2352 + 25, 'CD001'));
  assert.equal(d.kind, 'cd');
});
await test('detect: an ISO bigger than a CD is a DVD, smaller stays a CD', () => {
  const plain = put(head(), 0x8001, 'CD001');
  let d = m.detect('Vice City.iso', 4698767360, plain);
  assert.equal(d.kind, 'dvd'); assert.equal(d.format, 'iso'); assert.equal(d.confidence, 1);
  assert.ok(d.alternatives[0].kind === 'cd' && d.alternatives[0].confidence < 1);
  d = m.detect('Office.iso', 700 * 1048576, plain);
  assert.equal(d.kind, 'cd'); assert.equal(d.confidence, 1);
  assert.equal(m.detect('game.iso', 1.5e9).kind, 'dvd');
  assert.equal(m.detect('game.iso', 650 * 1048576).kind, 'cd');
  assert.equal(m.detect('game.cue', 300).kind, 'cd');
});
await test('detect: big .img is a CD, small .img a floppy', () => {
  assert.equal(m.detect('x.img', 650 * 1048576).kind, 'cd');
  assert.equal(m.detect('x.img', 1474560).kind, 'floppy-3.5');
});
await test('detect: .dsk by size (Apple II 140K vs Mac 800K)', () => {
  assert.equal(m.detect('a.dsk', 143360).kind, 'floppy-5.25');
  assert.equal(m.detect('a.dsk', 819200).kind, 'floppy-3.5');
});
await test('detect: WOZ disk type, Disk Copy 4.2, ADF, D64, G64, HFE', () => {
  const woz = (type) => { const h = put(head(), 0, 'WOZ2'); h.set([0xff, 0x0a, 0x0d, 0x0a], 4); put(h, 12, 'INFO'); h[21] = type; return h; };
  assert.equal(m.detect('a.woz', 234567, woz(1)).kind, 'floppy-5.25');
  assert.equal(m.detect('a.woz', 834567, woz(2)).kind, 'floppy-3.5');
  const dc = head(); dc[0] = 8; dc[0x52] = 1; dc[0x40] = 0x00; dc[0x41] = 0x0c; dc[0x42] = 0x80; dc[0x43] = 0x00;   // 819200
  const d = m.detect('System', 819200 + 84, dc);
  assert.equal(d.kind, 'floppy-3.5'); assert.equal(d.format, 'dc42');
  assert.equal(m.detect('wb.adf', 901120, put(head(), 0, 'DOS')).kind, 'floppy-3.5');
  assert.equal(m.detect('game.d64', 174848).kind, 'floppy-5.25');
  assert.equal(m.detect('game', 333744, put(head(), 0, 'GCR-1541')).format, 'g64');
  assert.equal(m.detect('x', 1000000, put(head(), 0, 'HXCPICFE')).kind, 'floppy-3.5');
});
await test('detect: cassettes and CD containers', () => {
  const wav = put(put(head(), 0, 'RIFF'), 8, 'WAVE');
  assert.equal(m.detect('tape', 5_000_000, wav).kind, 'cassette');
  assert.equal(m.detect('elite.uef', 30000, put(head(), 0, 'UEF File!')).kind, 'cassette');
  assert.equal(m.detect('game.tzx', 40000).kind, 'cassette');
  assert.equal(m.detect('game.tap', 40000).kind, 'cassette');
  assert.equal(m.detect('x', 900e6, put(head(), 0, 'MComprHD')).format, 'chd');
  assert.equal(m.detect('game.cue', 300).kind, 'cd');
  assert.equal(m.detect('game.gdi', 300).kind, 'cd');
});
await test('detect: nothing known', () => {
  const d = m.detect('readme.txt', 1234);
  assert.equal(d.confidence, 0);
  assert.equal(d.alternatives.length, 0);
});
await test('detect: registry-driven (an added kind needs no detect change)', () => {
  const umd = { id: 'umd', code: 5, label: 'UMD', short: 'UMD', extensions: ['cso'], sizes: [], signatures: [], defaultFormat: 'iso', writable: false, look: {}, shape: 'disc' };
  assert.equal(m.detect('game.cso', 1e8, undefined, [...m.KINDS, umd]).kind, 'umd');
});
await test('formatSize', () => {
  assert.equal(m.formatSize(1474560), '1440 KB');
  assert.equal(m.formatSize(700 * 1048576), '700 MB');
  assert.equal(m.formatSize(5 * 1048576 + 524288), '5.5 MB');
});

// ---- kinds -------------------------------------------------------------------------------------------------------
await test('kinds: unique ids and codes, phase 1 set', () => {
  assert.deepEqual(m.KINDS.map((k) => k.id), ['floppy-3.5', 'floppy-5.25', 'cd', 'cassette', 'hdd', 'dvd']);   // (hdd, dvd: added since phase 1)
  assert.equal(new Set(m.KINDS.map((k) => k.code)).size, m.KINDS.length);
  assert.ok(m.KINDS.every((k) => k.code > 0 && k.code < 256));
  assert.equal(m.kindByCode(3).id, 'cd');
  assert.equal(m.kindByCode(6).id, 'dvd');
});

// ---- cue / gdi ---------------------------------------------------------------------------------------------------
await test('cue: quoted, unquoted, paths, duplicates', () => {
  const cue = 'FILE "Game (Track 1).bin" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\nFILE "Game (Track 2).bin" BINARY\n  TRACK 02 AUDIO\r\nfile C:\\rips\\extra track.wav WAVE\nFILE "Game (Track 2).bin" BINARY\n';
  assert.deepEqual(m.parseCue(cue), ['Game (Track 1).bin', 'Game (Track 2).bin', 'extra track.wav']);
});
await test('gdi: tracks with and without quotes', () => {
  const gdi = '3\n1 0 4 2352 track01.bin 0\n2 756 0 2352 "track 02.raw" 0\n3 45000 4 2352 track03.bin 0\n';
  assert.deepEqual(m.parseGdi(gdi), ['track01.bin', 'track 02.raw', 'track03.bin']);
});
await test('groupImport: cue+bins, missing, ccd siblings, singles', () => {
  const groups = m.groupImport([
    { name: 'disk.img' },
    { name: 'Game (Track 1).bin' },
    { name: 'game.cue', text: 'FILE "game (track 1).bin" BINARY\nFILE "Game (Track 2).bin" BINARY\n' },
    { name: 'lonely.cue', text: 'FILE "gone.bin" BINARY\n' },
    { name: 'clone.ccd' }, { name: 'clone.img' }, { name: 'clone.sub' },
  ]);
  const byMain = Object.fromEntries(groups.map((g) => [g.files[0], g]));
  assert.deepEqual(byMain['game.cue'].files, ['game.cue', 'Game (Track 1).bin']);
  assert.deepEqual(byMain['game.cue'].missing, ['Game (Track 2).bin']);
  assert.deepEqual(byMain['lonely.cue'].missing, ['gone.bin']);
  assert.deepEqual(byMain['clone.ccd'].files, ['clone.ccd', 'clone.img', 'clone.sub']);
  assert.deepEqual(byMain['disk.img'].files, ['disk.img']);
  assert.equal(groups.length, 4, 'tracks and siblings are not items of their own');
});

// ---- protocol packing --------------------------------------------------------------------------------------------
await test('shared: input words do not collide', () => {
  const words = Object.values(m.InputAddr);
  const used = [...words, m.InputAddr.mediaStatusAddr + 1];   // status spans two words
  assert.equal(new Set(used).size, used.length, 'duplicate address');
  assert.ok(Math.max(...used) < m.INPUT_BUFFER_WORDS);
  assert.equal(m.InputAddr.mediaActionAddr, 26);
  assert.equal(m.InputAddr.mediaStatusAddr, 27);
});
await test('shared: media action word round trip', () => {
  for (const a of [
    { action: m.MediaAction.INSERT, slot: 0, drive: 0, kind: 1, entry: 0, readOnly: false },
    { action: m.MediaAction.EJECT, slot: 7, drive: 15, kind: 255, entry: -1, readOnly: true },
    { action: m.MediaAction.TRAY_CLOSE, slot: 3, drive: 1, kind: 3, entry: 63, readOnly: false },
  ]) assert.deepEqual(m.unpackMediaAction(m.packMediaAction(a)), a);
  assert.notEqual(m.packMediaAction({ action: 1, slot: 0, drive: 0, kind: 1, entry: 0, readOnly: false }), 0, 'never 0 (0 = no action)');
});
await test('shared: media status bits per slot', () => {
  const input = new Int32Array(new SharedArrayBuffer(m.INPUT_BUFFER_WORDS * 4));
  m.setMediaStatus(input, 0, m.MediaStatus.PRESENT | m.MediaStatus.BUSY);
  m.setMediaStatus(input, 5, m.MediaStatus.TRAY_OPEN | m.MediaStatus.LOCKED);
  m.setMediaStatus(input, 3, 0xff);
  m.setMediaStatus(input, 3, m.MediaStatus.PRESENT);
  assert.equal(m.mediaStatusOf(input, 0), 3);
  assert.equal(m.mediaStatusOf(input, 5), 12);
  assert.equal(m.mediaStatusOf(input, 3), 1);
  assert.equal(m.mediaStatusOf(input, 1), 0);
  assert.equal(input[m.InputAddr.floppyStatusAddr], 0, 'other words untouched');
});
await test('shared: media table entries (UTF-8, 64-bit sizes, overflow)', () => {
  const table = new SharedArrayBuffer(m.MEDIA_TABLE_ENTRIES * m.MEDIA_TABLE_ENTRY_BYTES);
  assert.equal(m.readMediaEntry(table, 2), null);
  const e = { handle: 7, writable: false, kind: 3, files: [{ name: 'Spiel (Spur 1) ü.cue', size: 312 }, { name: 'big.bin', size: 5 * 2 ** 32 + 17 }] };
  m.writeMediaEntry(table, 2, e);
  assert.deepEqual(m.readMediaEntry(table, 2), e);
  assert.equal(m.readMediaEntry(table, 3), null);
  // 30 tracks with long names still fit; far more throws a clear error.
  const tracks = (n) => Array.from({ length: n }, (_, i) => ({ name: `Some Long Game Title (USA) (Track ${i + 1}).bin`, size: 1e8 }));
  m.writeMediaEntry(table, 4, { handle: 1, writable: false, kind: 3, files: tracks(30) });
  assert.equal(m.readMediaEntry(table, 4).files.length, 30);
  assert.throws(() => m.writeMediaEntry(table, 5, { handle: 1, writable: false, kind: 3, files: tracks(100) }), /too big/);
  assert.throws(() => m.writeMediaEntry(table, 64, e), /out of range/);
  // The item id rides after the files; names in the worker's disk list use it.
  const withId = { ...e, id: 'abc123' };
  m.writeMediaEntry(table, 6, withId);
  assert.deepEqual(m.readMediaEntry(table, 6), withId);
  assert.equal(m.mediaDiskName(withId, 1, 'big.bin'), 'm-abc123-1/big.bin');
  assert.equal(m.mediaDiskName(e, 0, 'x.iso'), 'm-h7-0/x.iso');
});

// ---- DingusPPC CD slot sequencer (media/cd-swap.ts) ----------------------------------------------------------------
// Simulates DingusPPC's poll: consumeCdromName, then (if a name) its insert, then consumeCdromTrayAction, as in
// core/hostevents_js.cpp + cdromdrive.cpp (insert refused while a disc is in; the button ignored while locked).
function fakeDingus() {
  const log = [];
  const drive = { disc: null, tray: false, locked: false };
  const cd = new m.CdSlot({
    mount: (entry) => entry === 99 ? { error: 'gone' } : (log.push(`mount ${entry}`), { name: `m-${entry}-0/d.iso` }),
    unmount: (entry) => log.push(`unmount ${entry}`),
    status: (bits) => { drive.bits = bits; },
    rejected: (entry, reason) => log.push(`rejected ${entry} ${reason.split(' ')[0]}`),
    ejected: (entry) => log.push(`ejected ${entry}`),
  });
  const openTray = () => { if (drive.tray) return; drive.disc = null; drive.tray = true; cd.trayChanged(true); };
  const poll = () => {
    const name = cd.poll();
    if (name) {
      if (drive.tray) { drive.tray = false; cd.trayChanged(false); }
      if (drive.disc) cd.insertError('Cannot insert CD-ROM image; eject the current media first: ' + name);
      else if (name.includes('bad')) cd.insertError('Cannot insert CD-ROM image: ' + name);
      else drive.disc = name;
    }
    const t = cd.takeTray();
    if (t === m.CdromTrayAction.EJECT_BUTTON) {
      if (drive.tray) { drive.tray = false; cd.trayChanged(false); }
      else if (!(drive.locked && drive.disc)) openTray();
    } else if (t === m.CdromTrayAction.CLOSE && drive.tray) { drive.tray = false; cd.trayChanged(false); }
  };
  const act = (action, entry = -1) => cd.push({ action, entry, slot: 0, drive: 0, kind: 3, readOnly: true });
  return { cd, drive, log, poll, act, openTray };
}
const A = m.MediaAction, S = m.MediaStatus;

await test('cd-swap: insert into an empty drive', () => {
  const d = fakeDingus();
  d.act(A.INSERT, 1); d.poll();
  assert.equal(d.drive.disc, 'm-1-0/d.iso');
  d.poll();
  assert.equal(d.drive.bits, S.PRESENT);
  assert.equal(d.cd.disc, 1);
  assert.deepEqual(d.log, ['mount 1']);
});
await test('cd-swap: swap ejects first (two polls), old item reported ejected', () => {
  const d = fakeDingus();
  d.act(A.INSERT, 1); d.poll(); d.poll();
  d.act(A.INSERT, 2); d.poll();   // button pressed: tray opens, disc 1 out
  assert.equal(d.drive.disc, null);
  assert.ok(d.log.includes('ejected 1') && d.log.includes('unmount 1'));
  d.poll();                       // the new name goes in (closing the tray)
  assert.equal(d.drive.disc, 'm-2-0/d.iso');
  assert.equal(d.drive.tray, false);
  d.poll();
  assert.equal(d.cd.disc, 2);
  assert.equal(d.drive.bits, S.PRESENT);
});
await test('cd-swap: a locked drive refuses the swap and keeps its disc', () => {
  const d = fakeDingus();
  d.act(A.INSERT, 1); d.poll(); d.poll();
  d.drive.locked = true;
  d.act(A.INSERT, 2); d.poll(); d.poll();
  assert.equal(d.drive.disc, 'm-1-0/d.iso');
  assert.ok(d.log.includes('rejected 2 The') && d.log.includes('unmount 2'), d.log.join());
  assert.equal(d.drive.bits, S.PRESENT | S.LOCKED);
  assert.equal(d.cd.disc, 1);
});
await test('cd-swap: eject (unlocked, locked) and guest eject', () => {
  const d = fakeDingus();
  d.act(A.INSERT, 1); d.poll(); d.poll();
  d.drive.locked = true;
  d.act(A.EJECT); d.poll(); d.poll();
  assert.equal(d.drive.bits, S.PRESENT | S.LOCKED, 'locked: still in');
  d.drive.locked = false;
  d.act(A.EJECT); d.poll(); d.poll();
  assert.equal(d.drive.disc, null);
  assert.ok(d.log.includes('ejected 1'));
  assert.equal(d.drive.bits, S.TRAY_OPEN);
  // A disc put in with the tray open goes straight in (no button press, which would only close it empty).
  d.act(A.INSERT, 3); d.poll(); d.poll();
  assert.equal(d.drive.disc, 'm-3-0/d.iso'); assert.equal(d.drive.tray, false);
  d.openTray();                   // the guest's Put Away
  assert.ok(d.log.includes('ejected 3'));
  assert.equal(d.cd.disc, -1);
});
await test('cd-swap: open failures, boot disc, foreign errors', () => {
  const d = fakeDingus();
  d.act(A.INSERT, 99); d.poll();
  assert.ok(d.log.includes('rejected 99 gone'));
  d.cd.boot(5, 'm-5-0/boot.iso'); d.drive.disc = 'm-5-0/boot.iso';
  assert.equal(d.drive.bits, S.PRESENT);
  d.act(A.INSERT, 6); d.poll(); d.poll(); d.poll();
  assert.ok(d.log.includes('ejected 5'));
  assert.equal(d.cd.disc, 6);
  const e = fakeDingus();
  e.cd.push({ action: A.INSERT, entry: 7, slot: 0, drive: 0, kind: 3, readOnly: true });
  const name = e.cd.poll();
  assert.ok(e.cd.insertError('Cannot insert CD-ROM image: ' + name));
  assert.ok(e.log.includes('rejected 7 DingusPPC') && e.log.includes('unmount 7'));
  assert.equal(e.cd.insertError('something else broke'), false, 'other errors stay VM errors');
  e.cd.poll();
  assert.equal(e.cd.disc, -1);
});

// ---- slot state (media/slot-state.ts) -----------------------------------------------------------------------------
await test('slot-state: set, find, clearIf (swap safe), compatible, parse', () => {
  let st = {};
  st = m.setSlot(st, 'imac-g3', 'cd0', { itemId: 'a', vmName: 'iMac G3', label: 'CD-ROM' });
  assert.equal(m.findItem(st, 'a').vmId, 'imac-g3');
  st = m.setSlot(st, 'imac-g3', 'cd0', { itemId: 'b', vmName: 'iMac G3', label: 'CD-ROM' });
  assert.deepEqual(m.clearIf(st, 'imac-g3', 'cd0', 'a'), st, 'old item ejected by a swap: the new stays');
  assert.deepEqual(m.clearIf(st, 'imac-g3', 'cd0', 'b'), {});
  const vms = [{ slots: [{ id: 'cd0', accepts: ['cd'], hot: true }] }, { slots: [{ id: 'fd0', accepts: ['floppy-3.5'], hot: true }, { id: 'cd0', accepts: ['cd'], hot: false }] }];
  assert.deepEqual(m.compatibleSlots(vms, 'cd').map((t) => t.slot.id), ['cd0']);
  assert.equal(m.compatibleSlots(vms, 'floppy-3.5').length, 1);
  assert.deepEqual(m.parseSlotState(JSON.stringify(st)), st);
  assert.deepEqual(m.parseSlotState('not json'), {});
  assert.deepEqual(m.parseSlotState('{"x":{"cd0":{"nope":1}}}'), {});
});

// ---- 86Box floppy slots (media/floppy-swap.ts) against a fake 86Box (wasm_main.c frontend_floppy) -----------------
function fake86() {
  const log = [], drives = [{ type: 1, disk: null }, { type: 0, disk: null }];
  const bits = {};
  // Slot 0: drive A: (3.5"), slot 1: a CD (not ours), slot 2: drive B: (no drive fitted in 86Box).
  const fd = new m.FloppySlots([{ drive: 0, accepts: [1] }, null, { drive: 1, accepts: [1] }], {
    mount: (entry) => entry === 99 ? { error: 'gone' } : (log.push(`mount ${entry}`), { name: `m-${entry}-0/${entry === 66 ? 'bad.img' : 'd.img'}` }),
    unmount: (entry) => log.push(`unmount ${entry}`),
    status: (slot, b) => { bits[slot] = b; },
    rejected: (slot, entry, reason) => log.push(`rejected ${slot} ${entry} ${reason.split(' ')[0]}`),
    ejected: (slot, entry) => log.push(`ejected ${slot} ${entry}`),
  });
  // One pass: take a command, do it as frontend_floppy does, answer, then report the status word.
  const pass = () => {
    const c = fd.take();
    if (c) {
      const d = drives[c.drive];
      if (!d || !d.type) fd.done(c.drive, c.action, -1);
      else {
        d.disk = null;
        if (c.action === 1) d.disk = c.name.includes('bad') ? null : c.name;   // fdd_load refuses an image it cannot read
        fd.done(c.drive, c.action, c.action === 1 ? (d.disk ? 1 : 0) : 1);
      }
    }
    fd.status(drives.reduce((w, d, i) => w | (d.disk ? 2 << (i * 2) : 0), 0));
    return c;
  };
  const act = (action, entry = -1, slot = 0) => fd.push({ action, entry, slot, drive: slot === 2 ? 1 : 0, kind: 1, readOnly: false });
  return { fd, drives, log, bits, pass, act };
}

await test('floppy-swap: fs names keep known extensions, else .img', () => {
  assert.equal(m.floppyFsName('m-a-0/DOS.IMG'), 'm-a-0/DOS.IMG');
  assert.equal(m.floppyFsName('m-a-0/disk.vfd'), 'm-a-0/disk.vfd');
  assert.equal(m.floppyFsName('m-a-0/disk.raw'), 'm-a-0/disk.raw.img');
  assert.equal(m.floppyFsName('m-a-0/noext'), 'm-a-0/noext.img');
  assert.equal(m.floppyFsName('m-a.img-0/noext'), 'm-a.img-0/noext.img', 'the folder\'s dot does not count');
});
await test('floppy-swap: insert, swap (old out first), eject', () => {
  const f = fake86();
  f.act(A.INSERT, 1); f.pass();
  assert.equal(f.drives[0].disk, 'm-1-0/d.img');
  assert.equal(f.bits[0], S.PRESENT);
  assert.equal(f.fd.entryIn(0), 1);
  f.act(A.INSERT, 2); f.pass();
  assert.equal(f.drives[0].disk, 'm-2-0/d.img');
  assert.deepEqual(f.log, ['mount 1', 'mount 2', 'unmount 1', 'ejected 0 1']);
  f.act(A.EJECT); f.pass();
  assert.equal(f.drives[0].disk, null);
  assert.equal(f.bits[0], 0);
  assert.equal(f.fd.entryIn(0), -1);
  assert.deepEqual(f.log.slice(4), ['unmount 2', 'ejected 0 2']);
  f.act(A.EJECT); assert.equal(f.pass()?.action, 2, 'an eject of an empty drive still goes to 86Box');
  assert.equal(f.log.length, 6, 'and reports nothing');
});
await test('floppy-swap: refused image, missing media, no drive, other slots', () => {
  const f = fake86();
  f.act(A.INSERT, 1); f.pass();
  f.act(A.INSERT, 66); f.pass();   // 86Box refuses: the old disk is out by then
  assert.deepEqual(f.log, ['mount 1', 'mount 66', 'unmount 1', 'ejected 0 1', 'unmount 66', 'rejected 0 66 86Box']);
  assert.equal(f.fd.entryIn(0), -1);
  f.act(A.INSERT, 99); assert.equal(f.pass(), null, 'a mount failure never reaches 86Box');
  assert.equal(f.log.at(-1), 'rejected 0 99 gone');
  f.act(A.INSERT, 3, 2); f.pass();   // drive B: is not fitted
  assert.deepEqual(f.log.slice(-2), ['unmount 3', 'rejected 2 3 This']);
  assert.equal(f.fd.has(1), false);
  f.act(A.INSERT, 4, 1); assert.equal(f.pass(), null, 'actions for other slots are ignored');
});
await test('floppy-swap: one command in flight; boot disk on the first pass; -2 keeps the old disk', () => {
  const f = fake86();
  f.fd.boot(0, 5, 'm-5-0/boot.img', true);
  f.act(A.INSERT, 6);
  const c = f.fd.take();
  assert.deepEqual(c, { action: 1, drive: 0, readOnly: true, name: 'm-5-0/boot.img' });
  assert.equal(f.fd.take(), null, 'nothing more until 86Box answers');
  f.fd.done(1, 1, 1);   // another drive's answer (the old floppyActionAddr path): ignored
  assert.equal(f.fd.take(), null);
  f.fd.done(0, 1, 1);
  assert.equal(f.fd.entryIn(0), 5);
  const c2 = f.fd.take();
  assert.equal(c2.name, 'm-6-0/d.img');
  f.fd.done(0, 1, -2);   // no /disks node could be made: nothing changed
  assert.equal(f.fd.entryIn(0), 5);
  assert.deepEqual(f.log, ['mount 6', 'unmount 6', 'rejected 0 6 The']);
});
await test('floppy-swap: an image smaller than a sector is refused before 86Box sees it', () => {
  const f = fake86();
  f.fd.boot(0, 7, 'm-7-0/empty.img', false, 0);
  assert.equal(f.pass(), null);
  assert.deepEqual(f.log, ['unmount 7', 'rejected 0 7 86Box']);
  const g = new m.FloppySlots([{ drive: 0, accepts: [1] }], {
    mount: () => ({ name: 'm-8-0/tiny.img', size: 100 }), unmount: (e) => g.log.push(`unmount ${e}`),
    status: () => {}, rejected: (s, e) => g.log.push(`rejected ${e}`), ejected: () => {},
  });
  g.log = [];
  g.push({ action: A.INSERT, entry: 8, slot: 0, drive: 0, kind: 1, readOnly: false });
  assert.equal(g.take(), null);
  assert.deepEqual(g.log, ['unmount 8', 'rejected 8']);
});
await test('floppy-swap: status bits from the drive word (motor = busy)', () => {
  const f = fake86();
  f.fd.status(0b0011);
  assert.equal(f.bits[0], S.PRESENT | S.BUSY);
  assert.equal(f.bits[2], 0);
  f.fd.status(0b1011);
  assert.equal(f.bits[2], S.PRESENT);
});

// ---- 86Box CD-ROM slot (media/pc-cd-swap.ts) against a fake 86Box (wasm_main.c frontend_cdrom) -------------------
function fakeCd(hasDrive = true) {
  const log = [], dev = { disc: null, tray: false, prevent: false, had: false };
  let bits = -1;
  const cd = new m.PcCdSlot(0, {
    mount: (entry) => entry === 99 ? { error: 'gone' } : (log.push(`mount ${entry}`),
      { name: `m-${entry}-0/${entry === 66 ? 'bad.iso' : 'd.iso'}`, size: entry === 77 ? 100 : 1 << 20, files: entry === 88 ? 3 : 1 }),
    unmount: (entry) => log.push(`unmount ${entry}`),
    status: (b) => { bits = b; },
    rejected: (entry, reason) => log.push(`rejected ${entry} ${reason.split(' ')[0]}`),
    ejected: (entry) => log.push(`ejected ${entry}`),
    tray: (open) => log.push(`tray ${open ? 'open' : 'closed'}`),
  });
  const word = () => (dev.disc ? S.PRESENT : 0) | (dev.tray ? S.TRAY_OPEN : 0) | (dev.disc && dev.prevent ? S.LOCKED : 0);
  // One pass: take a command, do it as frontend_cdrom does, answer, then report the status word.
  const pass = () => {
    const c = cd.take();
    if (c) {
      if (!hasDrive) cd.done(c.drive, c.action, -1);
      else if (c.action !== 3 && dev.disc && dev.prevent) cd.done(c.drive, c.action, -3);
      else {
        if (c.action === 1) { dev.disc = c.name.includes('bad') ? null : c.name; dev.tray = false; }
        else if (c.action === 2) { dev.disc = null; dev.tray = true; } else dev.tray = false;
        cd.done(c.drive, c.action, c.action === 1 ? (dev.disc ? 1 : 0) : 1);
      }
      dev.had = !!dev.disc;
    }
    if (dev.had && !dev.disc) dev.tray = true;   // the guest ejected it
    dev.had = !!dev.disc;
    cd.status(word());
    return c;
  };
  const act = (action, entry = -1) => cd.push({ action, entry, slot: 0, drive: 0, kind: 3, readOnly: true });
  return { cd, dev, log, pass, act, bits: () => bits };
}

await test('pc-cd-swap: insert, swap (old out first), eject opens the tray, close', () => {
  const f = fakeCd();
  f.act(A.INSERT, 1); f.pass();
  assert.equal(f.dev.disc, 'm-1-0/d.iso');
  assert.equal(f.bits(), S.PRESENT);
  assert.equal(f.cd.disc, 1);
  f.act(A.INSERT, 2); f.pass();
  assert.deepEqual(f.log, ['mount 1', 'mount 2', 'unmount 1', 'ejected 1']);
  f.act(A.EJECT); f.pass();
  assert.equal(f.bits(), S.TRAY_OPEN);
  assert.equal(f.cd.disc, -1);
  assert.deepEqual(f.log.slice(4), ['unmount 2', 'ejected 2', 'tray open']);
  f.act(A.TRAY_CLOSE); assert.equal(f.pass()?.action, 3);
  assert.equal(f.bits(), 0);
  assert.equal(f.log.at(-1), 'tray closed');
  f.act(A.TRAY_OPEN); assert.equal(f.pass()?.action, 2, 'an empty tray opens too');
  f.act(A.INSERT, 3); f.pass();
  assert.equal(f.bits(), S.PRESENT, 'an insert closes the tray on the disc');
  assert.deepEqual(f.log.slice(-3), ['tray open', 'mount 3', 'tray closed']);
});
await test('pc-cd-swap: the guest lock refuses an eject and a swap; nothing changes', () => {
  const f = fakeCd();
  f.act(A.INSERT, 1); f.pass();
  f.dev.prevent = true; f.pass();
  assert.equal(f.bits(), S.PRESENT | S.LOCKED);
  f.act(A.EJECT); f.pass();
  assert.equal(f.cd.disc, 1);
  assert.equal(f.dev.disc, 'm-1-0/d.iso');
  f.act(A.INSERT, 2); f.pass();
  assert.equal(f.cd.disc, 1);
  assert.deepEqual(f.log, ['mount 1', 'mount 2', 'unmount 2', 'rejected 2 The']);
  f.dev.prevent = false; f.act(A.EJECT); f.pass();
  assert.equal(f.cd.disc, -1);
});
await test('pc-cd-swap: a guest eject (or the eject button) is reported ejected with the tray open', () => {
  const f = fakeCd();
  f.act(A.INSERT, 1); f.pass();
  f.dev.disc = null; f.pass();   // START STOP UNIT LoEj in the guest
  assert.deepEqual(f.log, ['mount 1', 'unmount 1', 'ejected 1', 'tray open']);
  assert.equal(f.bits(), S.TRAY_OPEN);
  f.dev.tray = false; f.pass();   // the guest's load
  assert.equal(f.log.at(-1), 'tray closed');
});
await test('pc-cd-swap: refused image, missing media, multi-file, tiny file, no drive, boot disc', () => {
  const f = fakeCd();
  f.act(A.INSERT, 1); f.pass();
  f.act(A.INSERT, 66); f.pass();   // 86Box refuses: the old disc is out by then
  assert.deepEqual(f.log, ['mount 1', 'mount 66', 'unmount 1', 'ejected 1', 'unmount 66', 'rejected 66 86Box']);
  f.log.length = 0;
  f.act(A.INSERT, 99); assert.equal(f.pass(), null, 'a mount failure never reaches 86Box');
  f.act(A.INSERT, 88); assert.equal(f.pass(), null, 'a cue with its tracks never reaches 86Box');
  f.act(A.INSERT, 77); assert.equal(f.pass(), null, 'smaller than a sector');
  assert.deepEqual(f.log, ['rejected 99 gone', 'mount 88', 'unmount 88', 'rejected 88 This', 'mount 77', 'unmount 77', 'rejected 77 86Box']);
  const g = fakeCd(false);
  g.act(A.INSERT, 3); g.pass();
  assert.deepEqual(g.log, ['mount 3', 'unmount 3', 'rejected 3 This']);
  const h = fakeCd();
  h.cd.boot(5, 'm-5-0/boot.iso');
  h.act(A.INSERT, 6);
  assert.deepEqual(h.cd.take(), { action: 1, drive: 0, name: 'm-5-0/boot.iso' });
  assert.equal(h.cd.take(), null, 'nothing more until 86Box answers');
  h.cd.done(0, 1, 1);
  assert.equal(h.cd.disc, 5);
  assert.equal(h.cd.take().name, 'm-6-0/d.iso');
  h.cd.done(0, 1, -2);   // no /disks node: nothing changed
  assert.equal(h.cd.disc, 5);
});

// ---- mailbox + MediaDisk across threads ---------------------------------------------------------------------------
// The emulator side (worker thread) uses MediaDisk over MailboxClient; this thread serves a fake 3 MB image.
const workerFile = join(tmp, 'client.mjs');
writeFileSync(workerFile, `
import { workerData, parentPort } from 'node:worker_threads';
const m = await import(${JSON.stringify(pathToFileURL(out).href)});
const { sab, size, timeoutMs, script } = workerData;
const mb = new m.MailboxClient(sab, timeoutMs);
const errors = [];
const disk = new m.MediaDisk('t.img', mb, 1, 0, size, true, (e) => errors.push(e));
const res = {};
try {
  if (script === 'rw') {
    const buf = new Uint8Array(600000);
    disk.read(buf, 100000, 600000);   // spans three chunks
    res.readOk = buf.every((b, i) => b === ((100000 + i) & 0xff));
    const w = new Uint8Array(300000).fill(0xab);
    disk.write(w, 262000, 300000);    // spans chunks
    const back = new Uint8Array(300000);
    disk.read(back, 262000, 300000);
    res.writeBack = back.every((b) => b === 0xab);
    const tail = new Uint8Array(100);
    res.tailRead = disk.read(tail, size - 50, 100);   // clamped at the end
    disk.flush();
    const r = mb.call(m.MediaOp.SIZE, 1, 0, 0, 0);
    res.size = r.result;
    res.bad = mb.call(m.MediaOp.READ, 99, 0, 0, 10).status;
  } else if (script === 'timeout') {
    const t0 = Date.now();
    const r = mb.call(m.MediaOp.READ, 1, 0, 0, 16);
    res.status = r.status; res.waited = Date.now() - t0;
    const buf = new Uint8Array(16).fill(9);
    disk.read(buf, 0, 16);
    res.zeros = buf.every((b) => b === 0);
    // The server answers the abandoned requests late, then this one properly.
    parentPort.postMessage({ wake: true });
    await new Promise((r) => parentPort.once('message', r));
    const r2 = mb.call(m.MediaOp.READ, 1, 0, 1000, 4);
    res.after = [...r2.data];
  }
} catch (e) { res.error = String(e.stack || e); }
res.errors = errors;
parentPort.postMessage(res);
`);

function fakeServer(sab, size, mode, opts = {}) {
  const writes = new Map();
  let calls = 0;
  const handler = (req) => {
    calls++;
    if (req.handle !== 1) return { status: m.MediaError.BAD_HANDLE };
    if (req.op === m.MediaOp.SIZE) return { status: 0, result: size };
    if (req.op === m.MediaOp.FLUSH) return { status: 0 };
    const n = Math.max(0, Math.min(req.length, size - req.offset));
    if (req.op === m.MediaOp.WRITE) { for (let i = 0; i < n; i++) writes.set(req.offset + i, req.data[i]); return { status: n }; }
    for (let i = 0; i < n; i++) req.data[i] = writes.get(req.offset + i) ?? ((req.offset + i) & 0xff);
    return { status: n };
  };
  return { server: opts.noStart ? null : new m.MailboxServer(sab, handler, mode), handler, writes, get calls() { return calls; } };
}

const runClient = (data, onMessage) => new Promise((resolve, reject) => {
  const w = new Worker(workerFile, { workerData: data });
  w.on('message', (msg) => { if (msg.wake) onMessage?.(w); else { resolve(msg); void w.terminate(); } });
  w.on('error', reject);
});

for (const mode of ['async', 'poll']) {
  await test(`mailbox + MediaDisk: read, write-back, size, bad handle (${mode})`, async () => {
    const size = 3 * 1048576 + 12345;
    const sab = m.createMailbox();
    const s = fakeServer(sab, size, mode);
    assert.equal(s.server.mode, mode);
    const r = await runClient({ sab, size, timeoutMs: 5000, script: 'rw' });
    s.server.stop();
    assert.equal(r.error, undefined, r.error);
    assert.ok(r.readOk, 'read data');
    assert.ok(r.writeBack, 'write then read sees the write');
    assert.equal(r.tailRead, 50);
    assert.equal(r.size, size);
    assert.equal(r.bad, m.MediaError.BAD_HANDLE);
    assert.equal(s.writes.size, 300000, 'server got every written byte');
    assert.deepEqual(r.errors, []);
  });
}

await test('mailbox: timeout reads zeros; late answers are ignored', async () => {
  const sab = m.createMailbox();
  const s = fakeServer(sab, 1048576, 'poll', { noStart: true });   // nobody answers at first
  let server;
  const r = await runClient({ sab, size: 1048576, timeoutMs: 150, script: 'timeout' }, (w) => {
    server = new m.MailboxServer(sab, s.handler, 'async');
    setTimeout(() => w.postMessage('go'), 50);
  });
  server?.stop();
  assert.equal(r.error, undefined, r.error);
  assert.equal(r.status, m.MediaError.TIMEOUT);
  assert.ok(r.waited >= 140, `waited ${r.waited} ms`);
  assert.ok(r.zeros, 'timed-out read is zeros');
  assert.equal(r.errors.length, 1, 'reported once');
  assert.match(r.errors[0], /not answering/);
  assert.deepEqual(r.after, [1000 & 0xff, 1001 & 0xff, 1002 & 0xff, 1003 & 0xff]);
});

rmSync(tmp, { recursive: true, force: true });
console.log(`\n${passed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
