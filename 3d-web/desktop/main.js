// Virtual Computer Museum desktop app: the same 3d-web page as the website, served by the same Rust server (on 127.0.0.1, a free
// port), in an Electron window. Machines with a native backend (first: the iPhone 4, QEMU) run as a native process
// started from here instead of being display-only; the page finds them through window.computeumNative (preload.js).
// Protocol: docs/native-app-protocol.md (NFB1 over fd 3).
'use strict';
const { app, BrowserWindow, globalShortcut, ipcMain, MessageChannelMain, nativeImage } = require('electron');
const { spawn, spawnSync, execFileSync } = require('node:child_process');
const fs = require('node:fs');
const crypto = require('node:crypto');
const net = require('node:net');
const os = require('node:os');
const path = require('node:path');
const { fetchMedia, mediaReady, deleteDownloads } = require('./fetch-media');

const WEB = path.resolve(__dirname, '..');          // 3d-web
const REPO = path.resolve(WEB, '..');
const args = process.argv.slice(1);
const flag = (name) => args.includes(name);
const option = (name) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : undefined; };
const SELFTEST = flag('--selftest');
app.setName('Computeum');   // names the userData folder (old name kept so saved data stays put)
const log = (...a) => console.log('[desktop]', ...a);

// ---- Native machines: everything about how each one is launched is here -----------------------------------
const MOCK = process.env.COMPUTEUM_NATIVE_MOCK === '1';
const NATIVE = {
  iphone4: {
    binary: process.env.COMPUTEUM_QEMU_IPHONE4 || path.join(os.homedir(), 'Developer/qemu-ios-native/build-native/qemu-system-arm'),
    // The pristine device. Never handed to QEMU itself (it writes the NAND): each run gets an APFS clone.
    device: process.env.COMPUTEUM_IPHONE4_DEVICE || path.join(REPO, 'devices/n90ap-8C148-agent-v4'),
    cloneRoot: process.env.COMPUTEUM_NATIVE_TEMP || path.join(REPO, 'temp/iphone4-native'),
    args: ({ clone: d }) => [
      '-M', `iPhone-4,kboot=${d}/kboot.bin,nand=${d}/nand,nor-rw=${d}/nor.bin,iop-core=off`,
      '-no-reboot', '-display', 'none', '-audio', 'driver=none', '-serial', 'stdio', '-monitor', 'none',
    ],
    env: { QEMU_NFB_FD: '3' },
    mock: 'mock-qemu.mjs',
  },
  // PlayStation 2: ARMSX2 (PCSX2 fork) with our NFB1 host, emulators/ps2/host (docs/native-app-protocol.md,
  // "PlayStation 2"). No device clone: the BIOS dir is read only, and the disc is a file in media/ that the page names.
  ps2: {
    binary: process.env.COMPUTEUM_PS2_BIN || path.join(REPO, 'external-sources/armsx2/build-arm64/external-frontend/computeum-ps2'),
    bios: process.env.COMPUTEUM_PS2_BIOS || path.join(app.getPath('userData'), 'ps2', 'bios'),
    data: path.join(app.getPath('userData'), 'ps2', 'data'),   // memory cards, settings, shader cache
    args: ({ disc }, def) => ['--bios', def.bios, '--disc', disc || 'none', '--data', def.data, '--nfb-fd', '3'],
    env: { COMPUTEUM_NFB_FD: '3' },
    mock: 'mock-ps2.mjs',
  },
};
/** The command for a machine: the real binary, or its protocol mock (run by Electron's own Node). */
function command(def) {
  if (MOCK) return { file: process.execPath, pre: [path.join(__dirname, def.mock)], env: { ELECTRON_RUN_AS_NODE: '1', ...def.env } };
  return { file: def.binary, pre: [], env: { ...def.env } };
}
const available = () => Object.keys(NATIVE).filter((id) => MOCK || fs.existsSync(NATIVE[id].binary));

// ---- The data folder: PC disks and media as plain files (docs/native-storage.md) -------------------------------------
// The page reaches it through the server's /native/ route, with this token (new each launch, given to the page by the preload).
const DATA = process.env.COMPUTEUM_DATA || path.join(app.getPath('userData'));
const TOKEN = crypto.randomBytes(24).toString('hex');
for (const area of ['disks', 'media', 'floppy-writes']) fs.mkdirSync(path.join(DATA, area), { recursive: true });
// The PS2's BIOS dir (the user puts their dump here) and its data dir (memory cards, settings), so both are there to find.
for (const dir of [NATIVE.ps2.bios, NATIVE.ps2.data]) { try { fs.mkdirSync(dir, { recursive: true }); } catch (e) { log('could not make', dir, e.message); } }

// ---- The web server ----------------------------------------------------------------------------------------
let server = null;
function freePort() {
  return new Promise((resolve, reject) => {
    const s = net.createServer();
    s.once('error', reject);
    s.listen(0, '127.0.0.1', () => { const { port } = s.address(); s.close(() => resolve(port)); });
  });
}
async function startServer() {
  if (flag('--rebuild') || !fs.existsSync(path.join(WEB, 'dist/index.html'))) {
    log('building the page (build.sh)');
    execFileSync(path.join(WEB, 'build.sh'), { stdio: 'inherit' });
  }
  const bin = path.join(WEB, 'server/target/release/computeum-server');
  if (!fs.existsSync(bin)) {
    log('building the server (cargo)');
    execFileSync('cargo', ['build', '--release', '-q', '--manifest-path', path.join(WEB, 'server/Cargo.toml')], { stdio: 'inherit' });
  }
  // A fixed port: the page's origin owns its IndexedDB and localStorage (the media library, saved PCs), and a new
  // random port each launch is a new, empty origin. Falls back to a random one only if this is taken.
  const want = Number(process.env.COMPUTEUM_PORT) || 47813;
  const port = await new Promise((resolve) => {
    const s = net.createServer();
    s.once('error', () => { log(`port ${want} is busy: using another, so saved PCs and the library will look empty`); freePort().then(resolve); });
    s.listen(want, '127.0.0.1', () => s.close(() => resolve(want)));
  });
  server = spawn(bin, ['--root', WEB, '--port', String(port), '--bind', '127.0.0.1', '--data', DATA, '--token', TOKEN], { stdio: ['ignore', 'inherit', 'inherit'] });
  server.on('exit', (code) => { log('server exited', code); server = null; });
  const url = `http://127.0.0.1:${port}/`;
  for (let i = 0; i < 100; i++) {
    try { const r = await fetch(url); if (r.ok) return url; } catch { /* not up yet */ }
    await new Promise((r) => setTimeout(r, 100));
  }
  throw new Error('server did not answer at ' + url);
}

// ---- Native VMs ----------------------------------------------------------------------------------------------
const MAGIC = 0x3142464e, T_FRAME = 1, T_STATUS = 2, T_AUDIO = 3;
const vms = new Map();   // key -> vm
let nextKey = 1;

/** Reads NFB1 messages from a stream of chunks. */
function parser(onMessage) {
  let head = Buffer.alloc(0), body = null, filled = 0, type = 0;
  return (chunk) => {
    let off = 0;
    while (off < chunk.length) {
      if (!body) {
        const need = 12 - head.length, take = Math.min(need, chunk.length - off);
        head = Buffer.concat([head, chunk.subarray(off, off + take)]); off += take;
        if (head.length < 12) return;
        if (head.readUInt32LE(0) !== MAGIC) throw new Error('bad NFB1 magic');
        type = head.readUInt32LE(4);
        body = Buffer.allocUnsafe(head.readUInt32LE(8)); filled = 0; head = Buffer.alloc(0);
      }
      const take = Math.min(body.length - filled, chunk.length - off);
      chunk.copy(body, filled, off, off + take); filled += take; off += take;
      if (filled === body.length) { const b = body; body = null; onMessage(type, b); }
    }
  };
}

function cloneDevice(def) {
  fs.mkdirSync(def.cloneRoot, { recursive: true });
  const dir = path.join(def.cloneRoot, `run-${Date.now()}-${process.pid}`);
  const r = spawnSync('cp', ['-c', '-R', def.device, dir], { stdio: 'inherit' });   // APFS clone: instant, copy on write
  if (r.status !== 0) throw new Error('could not clone the device');
  return dir;
}
function removeClone(def, dir) {
  if (!dir) return;
  const rel = path.relative(path.resolve(def.cloneRoot), path.resolve(dir));
  if (!rel || rel.startsWith('..') || path.isAbsolute(rel) || !rel.startsWith('run-')) return;   // only our own clones
  fs.rmSync(dir, { recursive: true, force: true });
}

/** A disc the page names (a path under the data folder's media/), as an absolute path; throws for anything else. */
function mediaPath(rel) {
  if (rel === undefined || rel === null || rel === '') return null;
  if (typeof rel !== 'string') throw new Error('bad disc path');
  const root = path.resolve(DATA, 'media'), abs = path.resolve(root, rel);
  const inside = path.relative(root, abs);
  if (!inside || inside.startsWith('..') || path.isAbsolute(inside)) throw new Error('disc must be in the media folder');
  if (!fs.statSync(abs, { throwIfNoEntry: false })?.isFile()) throw new Error('no such disc: ' + rel);
  return abs;
}

function startVm(sender, id, opts = {}) {
  const def = NATIVE[id];
  if (!def || !available().includes(id)) throw new Error('no native backend: ' + id);
  const key = nextKey++;
  const clone = def.device ? cloneDevice(def) : null;
  const disc = mediaPath(opts?.disc);
  const cmd = command(def);
  log(`starting ${id} (${MOCK ? 'mock' : cmd.file})${clone ? ` on ${clone}` : ''}${disc ? ` with ${disc}` : ''}`);
  const child = spawn(cmd.file, [...cmd.pre, ...def.args({ clone, disc }, def)], {
    stdio: ['ignore', 'pipe', 'pipe', 'pipe'],
    env: { ...process.env, ...cmd.env },
  });
  const { port1, port2 } = new MessageChannelMain();
  const vm = { key, id, def, child, clone, port: port1, pending: null, inflight: false, latest: null, frames: 0, sender };
  vms.set(key, vm);

  const send = (frame) => {
    vm.inflight = true;
    port1.postMessage({ type: 'frame', width: frame.width, height: frame.height, seq: frame.seq, data: frame.data });
  };
  const fd = child.stdio[3];
  fd.on('data', parser((type, body) => {
    if (type === T_FRAME) {
      const frame = { width: body.readUInt32LE(0), height: body.readUInt32LE(4), seq: body.readUInt32LE(8), data: new Uint8Array(body.buffer, body.byteOffset + 12, body.length - 12) };
      vm.latest = frame; vm.frames++;
      if (vm.inflight) vm.pending = frame; else send(frame);   // the renderer is still busy: keep only the newest
    } else if (type === T_STATUS) {
      port1.postMessage({ type: 'status', ticks: body.readUInt32LE(0) });
    } else if (type === T_AUDIO && body.length > 8) {
      // Its own tight buffer (a small Buffer is a view into Node's shared pool). MessagePortMain transfers only ports,
      // so this is structured-cloned: a copy of 2-4 KB every 10-20 ms.
      const pcm = new ArrayBuffer(body.length - 8);
      new Uint8Array(pcm).set(body.subarray(8));
      port1.postMessage({ type: 'audio', sampleRate: body.readUInt32LE(0), channels: body.readUInt32LE(4), pcm });
    }
  }));
  fd.on('error', () => {});
  const logLines = (stream, what) => {
    let rest = '';
    stream.on('data', (d) => {
      const lines = (rest + d.toString()).split('\n'); rest = lines.pop();
      for (const line of lines) {
        if (SELFTEST || process.env.COMPUTEUM_NATIVE_LOG) console.log(`[${id} ${what}]`, line);
        if (what === 'err' && line.trim()) vm.lastErr = line.trim().replace(/^\[[\w-]+\]\s*(ERROR:\s*)?/, '');   // shown to the user if it exits with an error
        port1.postMessage({ type: 'log', line });
      }
    });
  };
  logLines(child.stdout, 'out'); logLines(child.stderr, 'err');

  port1.on('message', ({ data: m }) => {
    if (m.type === 'ack') { vm.inflight = false; if (vm.pending) { const f = vm.pending; vm.pending = null; send(f); } }
    else if (m.type === 'touch') writeRecord(vm, 1, m.phase, m.x, m.y);
    else if (m.type === 'button') writeRecord(vm, 2, m.id, m.down ? 1 : 0, 0);
    else if (m.type === 'pad') writeRecord(vm, 3, m.port, m.buttons, m.sticks);
    else if (m.type === 'command') writeRecord(vm, 4, m.id, 0, 0);
    else if (m.type === 'stop') stopVm(vm);
  });
  port1.start();
  child.on('exit', (code, signal) => {
    log(`${id} exited`, code ?? signal);
    vms.delete(key);
    removeClone(def, clone);
    try { port1.postMessage({ type: 'exit', code, signal, message: code ? vm.lastErr : undefined }); port1.close(); } catch { /* window gone */ }
  });
  child.on('error', (e) => { log(`${id} failed to start:`, e.message); try { port1.postMessage({ type: 'log', line: e.message }); } catch { /* */ } });
  sender.postMessage('native:port', { key, id }, [port2]);
  return key;
}
function writeRecord(vm, kind, a, b, c) {
  const rec = Buffer.alloc(16);
  rec.writeUInt32LE(kind, 0); rec.writeUInt32LE(a >>> 0, 4); rec.writeUInt32LE(b >>> 0, 8); rec.writeUInt32LE(c >>> 0, 12);
  const fd = vm.child.stdio[3];
  if (fd && !fd.destroyed) fd.write(rec);
}
function stopVm(vm, hard = false) {
  const fd = vm.child.stdio[3];
  try { fd.end(); } catch { /* */ }   // EOF: QEMU exits by itself
  if (hard) vm.child.kill('SIGKILL');
  else setTimeout(() => { if (vm.child.exitCode === null && vm.child.signalCode === null) vm.child.kill('SIGKILL'); }, 3000);
}

ipcMain.on('native:info', (e) => { e.returnValue = { native: available(), mock: MOCK, store: { root: DATA, token: TOKEN } }; });
// A PC's disk files: disks/<buildId>/. The id must be a plain name, so nothing outside disks/ can be reached.
ipcMain.handle('native:delete-disks', (e, buildId) => {
  if (typeof buildId !== 'string' || !/^[A-Za-z0-9_-]{1,80}$/.test(buildId)) throw new Error('bad build id');
  fs.rmSync(path.join(DATA, 'disks', buildId), { recursive: true, force: true });
});
// A library disk image: media/<itemId>/<name>.img, a sparse file of `bytes`. Returns its path under media/.
const MAX_HDD = 137 * 1024 ** 3;
const plainId = (s) => typeof s === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(s);
ipcMain.handle('native:create-hdd', (e, itemId, name, bytes) => {
  if (!plainId(itemId) || !plainId(name)) throw new Error('bad id');
  if (!Number.isInteger(bytes) || bytes < 512 || bytes > MAX_HDD || bytes % 512) throw new Error('bad size');
  const dir = path.join(DATA, 'media', itemId);
  fs.mkdirSync(dir, { recursive: true });
  const file = path.join(dir, `${name}.img`);
  if (fs.existsSync(file)) throw new Error('already exists');
  const fd = fs.openSync(file, 'wx');
  try { fs.ftruncateSync(fd, bytes); } finally { fs.closeSync(fd); }
  return `${itemId}/${name}.img`;
});
ipcMain.handle('native:delete-media', (e, itemId) => {
  if (!plainId(itemId)) throw new Error('bad id');
  fs.rmSync(path.join(DATA, 'media', itemId), { recursive: true, force: true });
});
// A package's remote image (Internet Archive etc.): download + unpack into media/<itemId>/ (fetch-media.js).
ipcMain.handle('native:fetch-media', (e, itemId, spec) => {
  const sender = e.sender;
  let last = 0;
  return fetchMedia(path.join(DATA, 'media'), itemId, spec, (p) => {
    const now = Date.now();
    if (now - last > 250 && !sender.isDestroyed()) { last = now; sender.send('native:fetch-progress', { itemId, name: spec.name, ...p }); }
  });
});
ipcMain.handle('native:media-ready', (e, itemId, spec) => mediaReady(path.join(DATA, 'media'), itemId, spec));
ipcMain.handle('native:delete-downloads', (e, itemIds, urls) => deleteDownloads(path.join(DATA, 'media'), itemIds, urls));
ipcMain.handle('native:start', (e, id, opts) => startVm(e.sender, id, opts));

function shutdown() {
  for (const vm of vms.values()) { stopVm(vm, true); removeClone(vm.def, vm.clone); }
  vms.clear();
  if (server) { server.kill(); server = null; }
}
app.on('before-quit', shutdown);
process.on('exit', shutdown);
for (const s of ['SIGINT', 'SIGTERM']) process.on(s, () => { shutdown(); process.exit(1); });

// ---- The window ------------------------------------------------------------------------------------------------
async function main() {
  await app.whenReady();
  const url = await startServer();
  const win = new BrowserWindow({
    width: 1400, height: 900, show: !SELFTEST, backgroundColor: '#000',
    title: 'Virtual Computer Museum',
    webPreferences: { preload: path.join(__dirname, 'preload.js'), contextIsolation: true, sandbox: true, backgroundThrottling: !SELFTEST },
  });
  win.on('closed', () => { for (const vm of vms.values()) stopVm(vm); });
  // Chromium drops the pointer lock on Esc key-down before Electron's before-input-event can stop it, so while the
  // page has the mouse captured (and this window is focused) Esc is taken as an OS-level shortcut instead: the key
  // never reaches Chromium, and is handed to the page as a plain key press for the guest.
  let captured = false;
  const escOn = () => {
    if (globalShortcut.isRegistered('Escape')) return;
    globalShortcut.register('Escape', () => {
      win.webContents.send('native:esc', true);
      setTimeout(() => { if (!win.isDestroyed()) win.webContents.send('native:esc', false); }, 60);
    });
  };
  const escOff = () => globalShortcut.unregister('Escape');
  const syncEsc = () => { if (captured && win.isFocused()) escOn(); else escOff(); };
  ipcMain.on('native:capture', (e, on) => { if (e.sender === win.webContents) { captured = !!on; syncEsc(); } });
  win.on('focus', syncEsc); win.on('blur', escOff); win.on('closed', escOff);
  // A user gesture is needed to lock the pointer again after Esc dropped it; executeJavaScript can supply one.
  ipcMain.on('native:relock', (e) => { if (e.sender === win.webContents) win.webContents.executeJavaScript('window.__computeumRelock && window.__computeumRelock()', true).catch(() => {}); });
  const page = option('--machine') ?? (SELFTEST ? 'iphone-4' : null);
  if (SELFTEST) {
    win.webContents.on('console-message', (e) => { if (e.level === 'error' || e.level === 'warning' || /native|iphone/i.test(e.message)) console.log('[page]', e.level, e.message); });
    win.showInactive();
  }
  // --query a=b&c=d: more page options (the self test boots a disc with ps2_disc=...).
  const extra = option('--query') ? `&${option('--query')}` : '';
  await win.loadURL(page ? `${url}?machine=${encodeURIComponent(page)}${extra}` : url);
  if (SELFTEST) (page === 'ps2' ? selftestPs2 : selftest)(win).catch((e) => { console.error('[selftest] FAILED', e); process.exitCode = 1; app.quit(); });
}
main().catch((e) => { console.error(e); shutdown(); app.exit(1); });
app.on('window-all-closed', () => app.quit());

// ---- Self test: power the iPhone 4, wait for frames, slide to unlock, press Home, capture ------------------------
async function selftest(win) {
  const out = option('--selftest-out') || path.join(os.tmpdir(), 'computeum-selftest.png');
  const settle = Number(option('--selftest-settle') ?? (MOCK ? 1500 : 90000));
  const js = (code) => win.webContents.executeJavaScript(code, true);
  const wait = async (what, code, ms) => {
    const end = Date.now() + ms;
    for (;;) {
      const v = await js(code).catch(() => null);
      if (v) return v;
      if (Date.now() > end) throw new Error('timed out waiting for ' + what);
      await new Promise((r) => setTimeout(r, 250));
    }
  };
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  log('selftest: crossOriginIsolated =', await js('crossOriginIsolated'), ' native =', await js('JSON.stringify(window.computeumNative?.info)'));
  await wait('the iPhone 4 to be on the table', '!!window.imac?.stage?.phone', 60000);
  await js('imac.stage.phone.start()');
  await wait('the first frame', 'imac.stage.phone.frames > 0', Number(option('--selftest-boot') ?? 240000));
  log('selftest: frames arriving; settling', settle, 'ms');
  await sleep(settle);
  await capture(win, out.replace(/\.png$/, '-lock.png'));
  // Real mouse clicks through the page's raycast (not the debug hooks): a quarter in from the screen's top left.
  await click(win, 'display', 0.25, 0.25);
  await sleep(300);
  // Slide to unlock: along the slider near the bottom of the 640 x 960 screen.
  log('selftest: swipe');
  await js('imac.stage.phone.debugTouch(100, 845, true)');
  for (let i = 1; i <= 12; i++) { await sleep(30); await js(`imac.stage.phone.debugTouch(${100 + i * 40}, 845, true)`); }
  await js('imac.stage.phone.debugTouch(580, 845, false)');
  await sleep(MOCK ? 800 : 4000);
  await capture(win, out.replace(/\.png$/, '-unlocked.png'));
  log('selftest: Home');
  await js("imac.stage.phone.debugButton('home', true)"); await sleep(150); await js("imac.stage.phone.debugButton('home', false)");
  await sleep(MOCK ? 800 : 4000);
  await click(win, 'home button', 0.5, 0.5);   // and the model's own Home button, clicked
  await sleep(MOCK ? 800 : 4000);
  await capture(win, out);
  const frames = await js('imac.stage.phone.frames');
  log('selftest: OK, frames shown:', frames);
  app.quit();
}
// ---- Self test (--machine ps2): power the PS2 from its button, wait for frames, hold Cross (keyboard Z), watch the
// resolution switch and the AUDIO chunks arrive, capture before and after.
async function selftestPs2(win) {
  const out = option('--selftest-out') || path.join(os.tmpdir(), 'computeum-selftest-ps2.png');
  const js = (code) => win.webContents.executeJavaScript(code, true);
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const wait = async (what, code, ms) => {
    const end = Date.now() + ms;
    for (;;) {
      const v = await js(code).catch(() => null);
      if (v) return v;
      if (Date.now() > end) throw new Error('timed out waiting for ' + what);
      await sleep(250);
    }
  };
  const stats = () => js('JSON.stringify({ status: imac.ps2.status, ...imac.ps2.stats })');
  log('selftest: native =', await js('JSON.stringify(window.computeumNative?.info)'));
  await wait('the PS2 to be on the table', '!!window.imac?.ps2', 60000);
  await sleep(1500);
  if (flag('--selftest-ps2-package')) {
    // The Vice City test package (media[].local): on the table, its DVD (this object's own copy) into the tray as the
    // panel's "Insert into…" does (slots.insert on the PS2's slot adapter), while the console is off: power on boots it.
    const pkg = 'ps2-gta-vice-city';
    const item = await wait("the package on the table, with its own DVD", `(async () => {
      try { if (!__accessories.list().some((k) => String(k).startsWith('pkg:${pkg}'))) await __accessories.spawn('pkg:${pkg}'); } catch (e) { window.__selftestErr = String(e); return null; }
      const lib = __mediaScene.library, mine = (await lib.records()).filter((i) => i.base === 'pkg-${pkg}-dvd');
      return mine.length ? JSON.stringify(await lib.get(mine[mine.length - 1].id)) : null;
    })()`, 60000).catch(async (e) => { log('selftest: last error:', await js('window.__selftestErr ?? null'), 'on table:', await js('JSON.stringify(__accessories.list())'), 'ids:', await js('JSON.stringify(__accessories.ids().filter((i) => i.startsWith("pkg:")))')); throw e; });
    const it = JSON.parse(item);
    log('selftest: DVD', it.id, it.kind, JSON.stringify(it.files.map((f) => [f.name, f.size, f.source])));
    if (flag('--selftest-ps2-case')) await selftestPs2Case(win, it.id, pkg, out);
    const r = await js(`(async () => {
      const s = __mediaScene.slots, lib = __mediaScene.library, item = await lib.get(${JSON.stringify(it.id)});
      const at = s.where(item.id); if (at) s.eject(at.vmId, at.slot);
      const targets = s.vms().filter((v) => v.slots.some((x) => x.accepts.includes(item.kind)));
      return JSON.stringify({ targets: targets.map((v) => v.definition.id), r: await s.insert(imac.ps2Slot, 'disc0', item), where: s.where(item.id) });
    })()`);
    log('selftest: insert while off ->', r);
    if (!JSON.parse(r).r.ok) throw new Error('the PS2 refused the DVD');
    if (flag('--selftest-ps2-tray')) await selftestPs2Tray(win, it.id, pkg, out);
  }
  // The front LEDs (src/ps2-leds.ts): off = both dark; on = RESET green, EJECT blue.
  const leds = () => js(`JSON.stringify(['front_but_reset_led', 'front_but_eject_led'].map((n) => {
    const m = imac.scene.getObjectByName(n)?.material; return m ? '#' + m.emissive.getHexString() + '@' + m.emissiveIntensity : null; }))`);
  const ledsOff = await leds();
  log('selftest: LEDs before power =', ledsOff);
  if (ledsOff !== JSON.stringify(['#000000@0', '#000000@0'])) throw new Error('LEDs lit while off: ' + ledsOff);
  await capture(win, out.replace(/\.png$/, '-leds-standby.png'));
  const at = await clickCentre(win, 'front_but_reset_SURFACE_0');   // the model's own RESET cap (power), a real mouse click
  await sleep(1000);
  if (!(await js("imac.power.on || imac.ps2.status !== 'stopped'"))) {   // an error stop has switched it off again
    log('selftest: hits under the click:', await js(`(() => {
      const r = document.querySelector('canvas').getBoundingClientRect(), ray = new imac.Raycaster();
      ray.setFromCamera(new imac.Vector2((${at?.x} - r.left) / r.width * 2 - 1, -((${at?.y} - r.top) / r.height) * 2 + 1), imac.camera);
      return JSON.stringify(ray.intersectObject(imac.scene, true).slice(0, 5).map((h) => [h.object.userData?.name ?? h.object.name, +h.distance.toFixed(5)]));
    })()`));
    throw new Error('a real click on the front button did not power the PS2');
  }
  log('selftest: powered by a real click on the front button');
  const ledsOn = await leds();
  log('selftest: LEDs after power =', ledsOn);
  if (!flag('--selftest-expect-error') && ledsOn !== JSON.stringify(['#14ff30@3', '#2a6dff@3'])) throw new Error('running LEDs wrong: ' + ledsOn);
  if (flag('--selftest-expect-error')) {   // e.g. no BIOS: the emulator exits, and the page must say why
    await wait('the PS2 to stop with an error', "imac.ps2.status === 'error'", 30000);
    await sleep(800);
    log('selftest: page shows:', await js("[...document.querySelectorAll('h2, p')].filter((e) => e.offsetParent).map((e) => e.textContent).slice(-2).join(' | ')"));
    await capture(win, out.replace(/\.png$/, '-error.png'));
    log('selftest: OK (error shown)');
    app.quit();
    return;
  }
  await wait('the first frame', 'imac.ps2.stats.frames > 0', Number(option('--selftest-boot') ?? (MOCK ? 20000 : 240000)));
  await clickCentre(win, 'Power Button');   // the PVM's own power button: the TV starts off
  if (flag('--selftest-ps2-package')) {
    // The game boots from the tray (Vice City's intro by ~20 s): frames, a picture at 10 s and 25 s, then a hot swap
    // (eject while running restarts it without a disc; the DVD back in restarts it with it).
    const t0 = Date.now();
    await sleep(10000); log('selftest: +10 s', await stats()); await capture(win, out.replace(/\.png$/, '-pkg-10s.png'));
    await sleep(15000); log('selftest: +25 s', await stats()); await capture(win, out.replace(/\.png$/, '-pkg-25s.png'));
    const it = JSON.parse(await js("JSON.stringify(imac.ps2Slot.mediaIn('disc0') ?? null)"));
    if (!it) throw new Error('no disc in the tray after boot');
    log('selftest: disc in the tray:', it.name, it.kind);
    if (flag('--selftest-ps2-tray')) {
      // While it runs: EJECT (real click) brings the tray out with the disc on it (restart without it), EJECT again shuts
      // it on the disc (restart with it).
      await clickCentre(win, 'front_but_eject_SURFACE_0');
      await sleep(2500);
      log('selftest: running, EJECT ->', await js("JSON.stringify({ open: imac.drive.open, disc: imac.ps2Slot.mediaIn('disc0')?.name ?? null, where: __mediaScene.list().map((x) => x.where ?? x) })"), await stats());
      if (!(await js('imac.drive.open'))) throw new Error('EJECT while running did not open the tray');
      await capture(win, out.replace(/\.png$/, '-tray-running-open.png'));
      if (!(await clickVisible(win, 'front_but_eject'))) { log('selftest: EJECT covered by the disc: pushing the tray in'); await clickVisible(win, 'disk_drive'); }
      await sleep(2500);
      const back = JSON.parse(await js("JSON.stringify({ open: imac.drive.open, disc: imac.ps2Slot.mediaIn('disc0')?.name ?? null })"));
      log('selftest: running, EJECT again ->', JSON.stringify(back));
      if (back.open || !back.disc) throw new Error('shutting the tray did not put the disc back in');
      const before = JSON.parse(await stats()).frames;
      await sleep(20000);
      log('selftest: after the tray swap', await stats(), 'frames since', JSON.parse(await stats()).frames - before);
      await capture(win, out.replace(/\.png$/, '-tray-running-swap.png'));
      log('selftest: OK (tray)', Math.round((Date.now() - t0) / 1000), 's');
      app.quit();
      return;
    }
    await js(`__mediaScene.slots.eject('ps2', 'disc0')`);
    await sleep(1500);
    log('selftest: after eject:', await js("JSON.stringify({ disc: imac.ps2Slot.mediaIn('disc0')?.name ?? null, where: __mediaScene.slots.list() })"), await stats());
    const r = await js(`(async () => JSON.stringify(await __mediaScene.slots.insert(imac.ps2Slot, 'disc0', await __mediaScene.library.get(${JSON.stringify(it.id)}))))()`);
    const before = JSON.parse(await stats()).frames;
    await sleep(15000);
    log('selftest: re-insert while running ->', r, await stats(), 'frames since', JSON.parse(await stats()).frames - before);
    await capture(win, out.replace(/\.png$/, '-pkg-swap.png'));
    log('selftest: OK (package)', Math.round((Date.now() - t0) / 1000), 's');
    app.quit();
    return;
  }
  await sleep(Number(option('--selftest-settle') ?? (MOCK ? 1000 : 60000)));
  log('selftest:', await stats());
  await capture(win, out.replace(/\.png$/, '-a.png'));
  // Give the TV the keyboard (click the screen), then hold Cross (Z): the mock lights Cross and sends a tone.
  await clickCentre(win, 'Display');
  await sleep(200);
  const isCaptured = () => js('!!imac.capture?.active');
  log('selftest: keyboard captured =', await isCaptured());
  if (!(await isCaptured())) throw new Error('clicking the TV did not capture the keyboard');
  const audioBefore = JSON.parse(await stats()).audio;
  win.webContents.sendInputEvent({ type: 'keyDown', keyCode: 'Z' });
  await sleep(600);
  await capture(win, out.replace(/\.png$/, '-cross.png'));
  win.webContents.sendInputEvent({ type: 'keyUp', keyCode: 'Z' });
  // Ctrl+Alt+` gives the keyboard back, as on the computers (capture.ts).
  win.webContents.sendInputEvent({ type: 'keyDown', keyCode: '`', modifiers: ['control', 'alt'] });
  win.webContents.sendInputEvent({ type: 'keyUp', keyCode: '`', modifiers: ['control', 'alt'] });
  await sleep(200);
  log('selftest: captured after Ctrl+Alt+` =', await isCaptured());
  if (await isCaptured()) throw new Error('Ctrl+Alt+` did not release the keyboard');
  const first = JSON.parse(await stats());
  log('selftest: audio chunks while Cross held:', first.audio - audioBefore, 'picture', `${first.width}x${first.height}`);
  if (MOCK) await wait('a resolution switch', `imac.ps2.stats.width !== ${first.width}`, 10000);   // the mock switches every 4 s
  else await sleep(3000);
  await sleep(300);
  log('selftest:', await stats());
  await capture(win, out.replace(/\.png$/, '-b.png'));
  log('selftest: OK');
  app.quit();
}
/**
 * The PS2's disc tray by hand, console off (the package's DVD is in the tray to start with): EJECT (a real click) brings
 * the tray out with the DVD on it; the DVD goes back into its case; the case is opened and the DVD taken (real clicks);
 * a real click on the open tray puts it on (the hand's own put, as a user's click); EJECT shuts the tray, which records
 * the DVD in the slot (it boots at power on).
 */
/**
 * The DVD out of its case with real input only: right-click the case, "Open the case" from its menu, click the disc;
 * the hand must then hold it. The DVD is first taken back into its case (wherever the profile left it).
 */
async function selftestPs2Case(win, id, pkg, out) {
  const js = (code) => win.webContents.executeJavaScript(code, true);
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const mouse = async (at, button = 'left') => {
    win.webContents.sendInputEvent({ type: 'mouseMove', x: at.x, y: at.y });
    await sleep(150);
    win.webContents.sendInputEvent({ type: 'mouseDown', x: at.x, y: at.y, button, clickCount: 1 });
    await sleep(120);
    win.webContents.sendInputEvent({ type: 'mouseUp', x: at.x, y: at.y, button, clickCount: 1 });
  };
  // A part of this package's own object (other jewel cases share the node names), on screen.
  const part = (name) => js(`(() => {
    const key = __accessories.list().find((k) => String(k).startsWith('pkg:${pkg}'));
    const d = __accessories.instance(key)?.root.getObjectByName(${JSON.stringify(name)});
    if (!d) return null;
    const p = new d.position.constructor(); new imac.Box3().setFromObject(d).getCenter(p); p.project(imac.camera);
    const r = document.querySelector('canvas').getBoundingClientRect();
    return { x: Math.round(r.left + (p.x + 1) / 2 * r.width), y: Math.round(r.top + (1 - p.y) / 2 * r.height) };
  })()`);
  await js(`(async () => { const s = __mediaScene.slots, at = s.where(${JSON.stringify(id)}); if (at) s.eject(at.vmId, at.slot);
    const i = __mediaScene.instance(${JSON.stringify(id)}); if (i && i.media?.where !== 'in') await i.packAway?.(); })()`);
  await sleep(2500);
  const cover = await part('JewelCase_FrontCover');
  if (!cover) {
    log('selftest: on table', await js(`JSON.stringify(__accessories.list())`), 'names', await js(`(() => {
      const key = __accessories.list().find((k) => String(k).startsWith('pkg:${pkg}')); const i = __accessories.instance(key);
      const n = []; i?.root?.traverse((o) => n.push(o.userData?.name ?? o.name)); return JSON.stringify({ key, has: !!i, keys: i ? Object.keys(i) : [], n: n.slice(0, 30) }); })()`));
    throw new Error('the Vice City case is not on the table');
  }
  await mouse(cover, 'right');
  await sleep(800);
  const item = await js(`(() => { const el = [...document.querySelectorAll('button, [role=menuitem], div, li')].reverse()
    .find((e) => e.textContent?.trim() === 'Open the case' && e.getBoundingClientRect().width > 0);
    if (!el) return null; const r = el.getBoundingClientRect(); return { x: Math.round(r.left + r.width / 2), y: Math.round(r.top + r.height / 2) }; })()`);
  if (!item) throw new Error('no "Open the case" in the case menu');
  await mouse(item);
  await sleep(2500);
  await capture(win, out.replace(/\.png$/, '-case-open.png'));
  const disc = await part('JewelCase_CD_Label');
  log('selftest: case open, clicking the DVD at', disc);
  await mouse(disc);
  await sleep(1500);
  const hand = await js('__accessories.hand()?.label ?? (__accessories.hand() ? "yes" : null)');
  log('selftest: in the hand after a click on the DVD ->', hand);
  if (!hand) throw new Error('a real click on the DVD in the open case did not take it');
  await capture(win, out.replace(/\.png$/, '-case-took.png'));
  log('selftest: OK (DVD taken from its case)');
  app.quit();
  await new Promise(() => {});   // stop here
}

async function selftestPs2Tray(win, id, pkg, out) {
  const js = (code) => win.webContents.executeJavaScript(code, true);
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const state = async () => JSON.parse(await js(`JSON.stringify({ open: imac.drive.open, where: __mediaScene.slots.where(${JSON.stringify(id)}),
    disc: __mediaScene.instance(${JSON.stringify(id)})?.media.where ?? null, hand: __accessories.hand()?.label ?? (__accessories.hand() ? 'yes' : null) })`));
  const probe = (at) => js(`(() => {
    const r = document.querySelector('canvas').getBoundingClientRect(), ray = new imac.Raycaster();
    ray.setFromCamera(new imac.Vector2((${at?.x} - r.left) / r.width * 2 - 1, -((${at?.y} - r.top) / r.height) * 2 + 1), imac.camera);
    return JSON.stringify(ray.intersectObject(imac.scene, true).slice(0, 4).map((h) => h.object.userData?.name ?? h.object.name));
  })()`);
  await sleep(4000);   // (the camera settles on the console first)
  log('selftest: tray start', JSON.stringify(await state()));
  const at = await clickCentre(win, 'front_but_eject_SURFACE_0');
  await sleep(2500);
  let st = await state();
  if (!st.open) log('selftest: hits under the EJECT click:', await probe(at), 'drive:', await js('JSON.stringify({ hasDrive: !!imac.drive, open: imac.drive?.open })'));
  log('selftest: EJECT ->', JSON.stringify(st));
  if (!st.open) throw new Error('a real click on EJECT did not open the tray');
  if (st.where) throw new Error('the DVD stayed in the slot after EJECT');
  await capture(win, out.replace(/\.png$/, '-tray-ejected.png'));
  // Back into its case (its menu's "Pack away", which takes it off the open tray).
  log('selftest: pack away ->', await js(`__mediaScene.instance(${JSON.stringify(id)}).packAway()`));
  await sleep(2000);
  st = await state();
  log('selftest: DVD back in its case ->', JSON.stringify(st));
  if (!st.open) throw new Error('taking the DVD off shut the tray');
  await capture(win, out.replace(/\.png$/, '-tray-open-empty.png'));
  // Into the hand: out of its case onto the table (as the hand's own pickUp of a table disc: a user's click on it).
  await js(`(async () => { const lib = __mediaScene.library; await __mediaScene.put(await lib.get(${JSON.stringify(id)})); })()`);
  await sleep(1500);
  await js(`__mediaScene.pickUp(${JSON.stringify(id)})`);
  await sleep(1500);
  st = await state();
  log('selftest: DVD in the hand ->', JSON.stringify(st), 'targets', await js(`JSON.stringify(__mediaScene.into(${JSON.stringify(id)}))`));
  if (!st.hand) throw new Error('could not take the DVD from its case');
  await clickCentre(win, 'PS2_Tray_Body', { any: true });   // the open tray, with the DVD held: the hand puts it on
  await sleep(2000);
  st = await state();
  log('selftest: click on the open tray ->', JSON.stringify(st));
  if (st.disc !== 'out' || !st.open) throw new Error('the DVD did not go onto the open tray');
  await capture(win, out.replace(/\.png$/, '-tray-open-disc.png'));
  // From the default view (left of the console, the tray coming towards it) the disc on the open tray covers the EJECT
  // cap: then push the tray in by its front plate instead (a real click: slide-drive's push, the same close).
  if (!(await clickVisible(win, 'front_but_eject'))) { log('selftest: EJECT covered by the disc (', await probe(at), '): pushing the tray in'); await clickVisible(win, 'disk_drive'); }
  await sleep(2500);
  st = await state();
  log('selftest: EJECT (shut) ->', JSON.stringify(st));
  if (st.open || !st.where || st.where.slot !== 'disc0') throw new Error('shutting the tray did not put the DVD in the slot');
  await capture(win, out.replace(/\.png$/, '-tray-shut.png'));
}
/** Clicks a point of node `name` that is not covered by anything else (the first hit is inside it), a real mouse click. */
async function clickVisible(win, name) {
  const at = await win.webContents.executeJavaScript(`(() => {
    let d = null;
    imac.scene.traverse((o) => { if (!d && (o.userData?.name ?? o.name) === ${JSON.stringify(name)}) d = o; });
    if (!d) return null;
    const b = new imac.Box3().setFromObject(d), r = document.querySelector('canvas').getBoundingClientRect(), ray = new imac.Raycaster();
    const inside = (o) => { for (; o; o = o.parent) if (o === d) return true; return false; };
    for (let i = 1; i < 8; i++) for (let j = 1; j < 8; j++) for (let k = 1; k < 4; k++) {
      const p = b.min.clone().lerp(b.max, 0).set(b.min.x + (b.max.x - b.min.x) * i / 8, b.min.y + (b.max.y - b.min.y) * j / 8, b.min.z + (b.max.z - b.min.z) * k / 4);
      p.project(imac.camera);
      ray.setFromCamera(new imac.Vector2(p.x, p.y), imac.camera);
      const h = ray.intersectObject(imac.scene, true)[0];
      if (h && inside(h.object)) return { x: Math.round(r.left + (p.x + 1) / 2 * r.width), y: Math.round(r.top + (1 - p.y) / 2 * r.height) };
    }
    return null;
  })()`, true);
  if (!at) { log('selftest: no visible point on', name); return; }
  log('selftest: mouse click on', name, at);
  win.webContents.sendInputEvent({ type: 'mouseDown', x: at.x, y: at.y, button: 'left', clickCount: 1 });
  await new Promise((r) => setTimeout(r, 120));
  win.webContents.sendInputEvent({ type: 'mouseUp', x: at.x, y: at.y, button: 'left', clickCount: 1 });
  return at;
}
/** Clicks the middle of the model part `name` (its world bounding box) as a real mouse click. */
async function clickCentre(win, name, { any = false } = {}) {   // any: a node of any kind (a group: all its meshes)
  const at = await win.webContents.executeJavaScript(`(() => {
    let d = null;
    imac.scene.traverse((o) => { if (!d && (${any} || o.isMesh) && (o.userData?.name ?? o.name) === ${JSON.stringify(name)}) d = o; });
    if (!d) return null;
    const p = new d.position.constructor();
    new imac.Box3().setFromObject(d).getCenter(p);
    p.project(imac.camera);
    const r = document.querySelector('canvas').getBoundingClientRect();
    return { x: Math.round(r.left + (p.x + 1) / 2 * r.width), y: Math.round(r.top + (1 - p.y) / 2 * r.height) };
  })()`, true);
  if (!at) { log('selftest: no part', name); return; }
  log('selftest: mouse click on', name, at);
  win.webContents.sendInputEvent({ type: 'mouseDown', x: at.x, y: at.y, button: 'left', clickCount: 1 });
  await new Promise((r) => setTimeout(r, 120));
  win.webContents.sendInputEvent({ type: 'mouseUp', x: at.x, y: at.y, button: 'left', clickCount: 1 });
  return at;
}
/** Clicks the model part `name` at (fx, fy) across its bounding box (local x right, y up; fy from the top). */
async function click(win, name, fx, fy) {
  const at = await win.webContents.executeJavaScript(`(() => {
    let d = null;
    imac.scene.traverse((o) => { if (!d && o.isMesh && (o.userData?.name ?? o.name) === ${JSON.stringify(name)}) d = o; });
    if (!d) return null;
    d.geometry.computeBoundingBox();
    const b = d.geometry.boundingBox, p = b.min.clone();
    p.x += (b.max.x - b.min.x) * ${fx}; p.y = b.max.y - (b.max.y - b.min.y) * ${fy}; p.z = b.max.z;
    d.localToWorld(p); p.project(imac.camera);
    const r = document.querySelector('canvas').getBoundingClientRect();
    return { x: Math.round(r.left + (p.x + 1) / 2 * r.width), y: Math.round(r.top + (1 - p.y) / 2 * r.height) };
  })()`, true);
  if (!at) { log('selftest: no part', name); return; }
  log('selftest: mouse click on', name, at);
  win.webContents.sendInputEvent({ type: 'mouseDown', x: at.x, y: at.y, button: 'left', clickCount: 1 });
  await new Promise((r) => setTimeout(r, 120));
  win.webContents.sendInputEvent({ type: 'mouseUp', x: at.x, y: at.y, button: 'left', clickCount: 1 });
}
async function capture(win, file) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const img = await win.webContents.capturePage();
  fs.writeFileSync(file, img.toPNG());
  // The emulator's own latest frame too, full size (RGBA -> BGRA for nativeImage).
  const vm = [...vms.values()][0];
  if (vm?.latest) {
    const { width, height, data } = vm.latest;
    const bgra = Buffer.from(data);
    for (let i = 0; i < bgra.length; i += 4) { const r = bgra[i]; bgra[i] = bgra[i + 2]; bgra[i + 2] = r; }
    fs.writeFileSync(file.replace(/\.png$/, '-frame.png'), nativeImage.createFromBitmap(bgra, { width, height }).toPNG());
  }
  log('selftest: wrote', file);
}
