// The SGI Indigo2 module for 3d-web's emulator worker (src/vm/worker.ts). Not Emscripten: sgi.wasm is the IRIS
// emulator (Rust, wasm32-wasip1-threads, src/lib.rs), and this file stands in for the Emscripten glue and for a
// WASI runtime. It follows the same contract as the other modules: a default export createModule(module) that
// instantiates through module.instantiateWasm, exposes module.HEAPU8 (and a small module.FS for savedFiles),
// calls module.onRuntimeInitialized, then runs forever using the global `workerApi` the worker defines.
//
// IRIS runs one host thread per device (CPU, SCSI, graphics, timers...). Each Rust thread is a Worker on the
// module's shared memory (wasi `thread-spawn`, started through `wasi_thread_start`). Those threads cannot reach
// this worker's disks or files directly, so they call into it through a mailbox (a SharedArrayBuffer): disk reads
// and writes (the page's chunked disks, workerApi.disks) and the few WASI file calls IRIS makes for its NVRAM,
// which live in a small in-memory file system here. This worker serves the mailbox between frames and never
// returns to its event loop, so the Workers are created by a separate idle "spawner" worker (a worker that blocks
// cannot start workers or deliver their events).
//
// Mailbox layout (Int32 words at byte 0, Float64 words at byte 64, text at byte 256):
//   i32[0] client lock (0 free, 1 taken)   i32[1] state (0 idle, 1 request, 2 answered)   i32[2] op
//   i32[3] error flag, i32[4] error length (text at byte 256)   f64[0..11] arguments, f64[12] result.
const BOX_BYTES = 1024;
const ERR_AT = 256, ERR_MAX = 700;
const WASI_FS = ['path_open', 'fd_read', 'fd_pread', 'fd_write', 'fd_pwrite', 'fd_seek', 'fd_tell', 'fd_close', 'fd_sync',
  'fd_datasync', 'fd_filestat_get', 'fd_filestat_set_size', 'fd_fdstat_get', 'fd_fdstat_set_flags', 'path_filestat_get',
  'path_create_directory', 'path_rename', 'path_unlink_file', 'path_remove_directory', 'fd_prestat_get',
  'fd_prestat_dir_name', 'fd_readdir', 'fd_filestat_set_times', 'path_filestat_set_times'];
const OP_DISK_SIZE = 100, OP_DISK_READ = 101, OP_DISK_WRITE = 102, OP_DISK_FLUSH = 103;
const FRAME_MS = 16;
const GUEST_HZ = 250e6;   // the R4400 the PROM reports (hinv: 250 MHz), for the speed readout: retired instructions per second over this

// ---- Code that also runs in the other workers. These functions are written out as text for them (toString), so
// ---- they must not use anything from the rest of this file except the constants repeated in workerSource().

/** Records the first error any thread hits; the server worker reports it (workerApi.reportError). */
function setError(box, message) {
  const i32 = new Int32Array(box, 0, 8);
  if (Atomics.compareExchange(i32, 3, 0, 1) !== 0) return;
  const bytes = new TextEncoder().encode(String(message)).subarray(0, ERR_MAX);
  new Uint8Array(box, ERR_AT, ERR_MAX).set(bytes);
  Atomics.store(i32, 4, bytes.length);
  Atomics.store(i32, 3, 2);
}

/** A call into the server worker through the mailbox: one at a time, the result a number. */
function makeRpc(box) {
  const i32 = new Int32Array(box, 0, 8);
  const f64 = new Float64Array(box, 64, 16);
  return (op, args) => {
    while (Atomics.compareExchange(i32, 0, 0, 1) !== 0) Atomics.wait(i32, 0, 1);
    i32[2] = op;
    for (let i = 0; i < args.length; i++) f64[i] = Number(args[i]);
    Atomics.store(i32, 1, 1);
    Atomics.notify(i32, 1);
    while (Atomics.load(i32, 1) !== 2) Atomics.wait(i32, 1, 1);
    const result = f64[12];
    Atomics.store(i32, 1, 0);
    Atomics.store(i32, 0, 0);
    Atomics.notify(i32, 0);
    return result;
  };
}

/** The imports of one instance (the server's or a thread's). `rpc(op, args)` reaches the server's file system and disks. */
function buildImports(memory, rpc, startThread, tidCounter, onExit) {
  const dv = () => new DataView(memory.buffer);
  const u8 = () => new Uint8Array(memory.buffer);
  const sleepBox = new Int32Array(new SharedArrayBuffer(4));
  const now = () => performance.timeOrigin + performance.now();   // one origin for every worker
  const wasi = {
    random_get(ptr, len) { const b = new Uint8Array(len); crypto.getRandomValues(b); u8().set(b, ptr); return 0; },
    environ_sizes_get(c, s) { dv().setUint32(c, 0, true); dv().setUint32(s, 0, true); return 0; },
    environ_get() { return 0; },
    args_sizes_get(c, s) { dv().setUint32(c, 0, true); dv().setUint32(s, 0, true); return 0; },
    args_get() { return 0; },
    clock_res_get(_id, out) { dv().setBigUint64(out, 1000n, true); return 0; },
    clock_time_get(_id, _precision, out) { dv().setBigUint64(out, BigInt(Math.round(now() * 1e6)), true); return 0; },
    // Only sleeps (clock subscriptions): Rust's thread::sleep and wasi-libc's nanosleep.
    poll_oneoff(inp, out, nsubs, nev) {
      const v = dv();
      let best = -1, bestNs = Infinity;
      for (let i = 0; i < nsubs; i++) {
        const b = inp + i * 48;
        if (v.getUint8(b + 8) !== 0) continue;
        let ns = Number(v.getBigUint64(b + 24, true));
        if (v.getUint16(b + 40, true) & 1) ns -= now() * 1e6;
        if (ns < bestNs) { bestNs = ns; best = i; }
      }
      if (best < 0) return 28;
      if (bestNs > 0) Atomics.wait(sleepBox, 0, 0, bestNs / 1e6);
      v.setBigUint64(out, v.getBigUint64(inp + best * 48, true), true);
      v.setUint16(out + 8, 0, true);
      v.setUint8(out + 10, 0);
      v.setUint32(nev, 1, true);
      return 0;
    },
    sched_yield() { return 0; },
    proc_exit(code) { onExit(code); },
    // stdout and stderr go to the console; every other descriptor is a file in the server's memory file system.
    fd_write(fd, iovs, n, nw) {
      if (fd > 2) return rpc(WASI_FS_INDEX.fd_write, [fd, iovs, n, nw]);
      const v = dv();
      let total = 0, text = '';
      for (let i = 0; i < n; i++) {
        const p = v.getUint32(iovs + i * 8, true), l = v.getUint32(iovs + i * 8 + 4, true);
        if (l) text += new TextDecoder().decode(u8().slice(p, p + l));
        total += l;
      }
      if (text) (fd === 2 ? console.warn : console.log)(text.replace(/\n$/, ''));
      v.setUint32(nw, total, true);
      return 0;
    },
    fd_read(fd, iovs, n, nr) {
      if (fd < 3) { dv().setUint32(nr, 0, true); return 0; }
      return rpc(WASI_FS_INDEX.fd_read, [fd, iovs, n, nr]);
    },
  };
  for (const name of WASI_FS) {
    if (!wasi[name]) { const op = WASI_FS_INDEX[name]; wasi[name] = (...a) => rpc(op, a); }
  }
  return {
    env: { memory },
    wasi_snapshot_preview1: new Proxy(wasi, { get: (t, k) => t[k] ?? (() => 52 /* ENOSYS */) }),
    wasi: { 'thread-spawn': (arg) => { const tid = Atomics.add(tidCounter, 0, 1); startThread(tid, arg); return tid; } },
    iris_host: {
      disk_size: (id) => BigInt(rpc(OP_DISK_SIZE, [id])),
      disk_read: (id, off, ptr, len) => rpc(OP_DISK_READ, [id, off, ptr, len]),
      disk_write: (id, off, ptr, len) => rpc(OP_DISK_WRITE, [id, off, ptr, len]),
      disk_flush: (id) => rpc(OP_DISK_FLUSH, [id]),
    },
  };
}

/** The script of the spawner and of every thread worker. */
function workerMain() {
  self.onmessage = (e) => {
    const d = e.data;
    if (d.role === 'spawner') {
      // Idle by design: it only turns "start thread" broadcasts into Workers.
      const channel = new BroadcastChannel(d.channel);
      channel.onmessage = (m) => {
        const w = new Worker(d.url);
        w.onerror = (ev) => setError(d.box, `thread ${m.data.tid} failed to start: ${ev.message || 'load error'}`);
        w.postMessage({ role: 'thread', module: d.module, memory: d.memory, box: d.box, tidCounter: d.tidCounter,
          channel: d.channel, tid: m.data.tid, arg: m.data.arg });
      };
      self.postMessage({ ready: true });
      return;
    }
    const { module, memory, box, tidCounter, channel, tid, arg } = d;
    try {
      const out = new BroadcastChannel(channel);
      const imports = buildImports(memory, makeRpc(box), (t, a) => out.postMessage({ tid: t, arg: a }), tidCounter,
        (code) => { throw new Error(`proc_exit(${code})`); });
      new WebAssembly.Instance(module, imports).exports.wasi_thread_start(tid, arg);
    } catch (err) {
      setError(box, `thread ${tid}: ${err && err.message ? err.message : err}`);
    }
    self.close();
  };
}

const WASI_FS_INDEX = Object.fromEntries(WASI_FS.map((n, i) => [n, i + 1]));

function workerSource() {
  return [
    `const BOX_BYTES = ${BOX_BYTES}, ERR_AT = ${ERR_AT}, ERR_MAX = ${ERR_MAX};`,
    `const WASI_FS = ${JSON.stringify(WASI_FS)};`,
    'const WASI_FS_INDEX = Object.fromEntries(WASI_FS.map((n, i) => [n, i + 1]));',
    `const OP_DISK_SIZE = ${OP_DISK_SIZE}, OP_DISK_READ = ${OP_DISK_READ}, OP_DISK_WRITE = ${OP_DISK_WRITE}, OP_DISK_FLUSH = ${OP_DISK_FLUSH};`,
    setError.toString(), makeRpc.toString(), buildImports.toString(), workerMain.toString(), 'workerMain();',
  ].join('\n');
}

// ---- The in-memory file system (server worker only).

/** The WASI file calls IRIS makes (NVRAM and its temporary files), on files held as {d: bytes, n: length}. */
function makeFileSystem(memory) {
  const files = new Map();
  const dirs = new Set(['']);
  const fds = new Map([[3, { path: '', dir: true }]]);
  let nextFd = 4;
  const ENOENT = 44, EBADF = 8, EEXIST = 20, EISDIR = 31, ENOTDIR = 54, EINVAL = 28, ENOTEMPTY = 55;
  const dv = () => new DataView(memory.buffer);
  const u8 = () => new Uint8Array(memory.buffer);
  const str = (p, l) => new TextDecoder().decode(u8().slice(p, p + l));
  const resolve = (dirfd, rel) => {
    const base = fds.get(dirfd);
    if (!base) return null;
    const out = [];
    for (const p of (rel.startsWith('/') ? rel : `${base.path}/${rel}`).split('/')) {
      if (!p || p === '.') continue;
      if (p === '..') out.pop(); else out.push(p);
    }
    return out.join('/');
  };
  const parentOf = (path) => path.slice(0, Math.max(0, path.lastIndexOf('/')));
  const grow = (f, need) => {
    if (need <= f.d.length) return;
    const bigger = new Uint8Array(Math.max(need, f.d.length * 2, 256));
    bigger.set(f.d.subarray(0, f.n));
    f.d = bigger;
  };
  const writeStat = (buf, isDir, size) => {
    const v = dv();
    for (let i = 0; i < 64; i += 8) v.setBigUint64(buf + i, 0n, true);
    v.setUint8(buf + 16, isDir ? 3 : 4);
    v.setBigUint64(buf + 24, 1n, true);
    v.setBigUint64(buf + 32, BigInt(size), true);
  };
  const readAt = (f, pos, iovs, n) => {
    const v = dv(), mem = u8();
    let total = 0;
    for (let i = 0; i < n; i++) {
      const p = v.getUint32(iovs + i * 8, true), l = v.getUint32(iovs + i * 8 + 4, true);
      const take = Math.max(0, Math.min(l, f.n - pos - total));
      if (take) mem.set(f.d.subarray(pos + total, pos + total + take), p);
      total += take;
      if (take < l) break;
    }
    return total;
  };
  const writeAt = (f, pos, iovs, n) => {
    const v = dv(), mem = u8();
    let total = 0;
    for (let i = 0; i < n; i++) {
      const p = v.getUint32(iovs + i * 8, true), l = v.getUint32(iovs + i * 8 + 4, true);
      grow(f, pos + total + l);
      f.d.set(mem.subarray(p, p + l), pos + total);
      total += l;
    }
    f.n = Math.max(f.n, pos + total);
    return total;
  };
  const fileOf = (fd) => { const h = fds.get(fd); return h && !h.dir ? [h, files.get(h.path)] : [h, undefined]; };
  const ops = {
    path_open(dirfd, _df, p, l, oflags, _rb, _ri, fdflags, out) {
      const path = resolve(dirfd, str(p, l));
      if (path === null) return EBADF;
      let handle;
      if (dirs.has(path)) {
        if (oflags & 1 && oflags & 4) return EEXIST;
        handle = { path, dir: true };
      } else {
        let f = files.get(path);
        if (!f) {
          if (!(oflags & 1)) return ENOENT;
          if (!dirs.has(parentOf(path))) return ENOENT;
          f = { d: new Uint8Array(0), n: 0 };
          files.set(path, f);
        } else if (oflags & 4 && oflags & 1) return EEXIST;
        if (oflags & 2) return ENOTDIR;
        if (oflags & 8) f.n = 0;
        handle = { path, dir: false, pos: 0, append: !!(fdflags & 1) };
      }
      const n = nextFd++;
      fds.set(n, handle);
      dv().setUint32(out, n, true);
      return 0;
    },
    fd_close(fd) { return fds.delete(fd) ? 0 : EBADF; },
    fd_read(fd, iovs, n, nr) {
      const [h, f] = fileOf(fd);
      if (!h) return EBADF;
      if (!f) return EISDIR;
      const got = readAt(f, h.pos, iovs, n);
      h.pos += got;
      dv().setUint32(nr, got, true);
      return 0;
    },
    fd_pread(fd, iovs, n, off, nr) {
      const [, f] = fileOf(fd);
      if (!f) return EBADF;
      dv().setUint32(nr, readAt(f, off, iovs, n), true);
      return 0;
    },
    fd_write(fd, iovs, n, nw) {
      const [h, f] = fileOf(fd);
      if (!h) return EBADF;
      if (!f) return EISDIR;
      if (h.append) h.pos = f.n;
      const put = writeAt(f, h.pos, iovs, n);
      h.pos += put;
      dv().setUint32(nw, put, true);
      return 0;
    },
    fd_pwrite(fd, iovs, n, off, nw) {
      const [, f] = fileOf(fd);
      if (!f) return EBADF;
      dv().setUint32(nw, writeAt(f, off, iovs, n), true);
      return 0;
    },
    fd_seek(fd, off, whence, out) {
      const [h, f] = fileOf(fd);
      if (!f) return EBADF;
      const at = whence === 0 ? off : whence === 1 ? h.pos + off : f.n + off;
      if (at < 0) return EINVAL;
      h.pos = at;
      dv().setBigUint64(out, BigInt(at), true);
      return 0;
    },
    fd_tell(fd, out) {
      const h = fds.get(fd);
      if (!h) return EBADF;
      dv().setBigUint64(out, BigInt(h.pos ?? 0), true);
      return 0;
    },
    fd_sync(fd) { return fds.has(fd) ? 0 : EBADF; },
    fd_datasync(fd) { return fds.has(fd) ? 0 : EBADF; },
    fd_filestat_get(fd, buf) {
      const [h, f] = fileOf(fd);
      if (!h) return EBADF;
      writeStat(buf, h.dir, f ? f.n : 0);
      return 0;
    },
    fd_filestat_set_size(fd, size) {
      const [, f] = fileOf(fd);
      if (!f) return EBADF;
      grow(f, size);
      if (size > f.n) f.d.fill(0, f.n, size);
      f.n = size;
      return 0;
    },
    fd_fdstat_get(fd, buf) {
      const h = fds.get(fd);
      if (!h) return EBADF;
      const v = dv();
      for (let i = 0; i < 24; i += 8) v.setBigUint64(buf + i, 0n, true);
      v.setUint8(buf, h.dir ? 3 : 4);
      v.setBigUint64(buf + 8, 0xffffffffffffffffn, true);
      v.setBigUint64(buf + 16, 0xffffffffffffffffn, true);
      return 0;
    },
    fd_fdstat_set_flags() { return 0; },
    fd_filestat_set_times() { return 0; },
    path_filestat_set_times() { return 0; },
    path_filestat_get(dirfd, _fl, p, l, buf) {
      const path = resolve(dirfd, str(p, l));
      if (path === null) return EBADF;
      if (dirs.has(path)) { writeStat(buf, true, 0); return 0; }
      const f = files.get(path);
      if (!f) return ENOENT;
      writeStat(buf, false, f.n);
      return 0;
    },
    path_create_directory(dirfd, p, l) {
      const path = resolve(dirfd, str(p, l));
      if (path === null) return EBADF;
      if (dirs.has(path) || files.has(path)) return EEXIST;
      if (!dirs.has(parentOf(path))) return ENOENT;
      dirs.add(path);
      return 0;
    },
    path_rename(ofd, op, ol, nfd, np, nl) {
      const from = resolve(ofd, str(op, ol)), to = resolve(nfd, str(np, nl));
      if (from === null || to === null) return EBADF;
      const f = files.get(from);
      if (!f) return ENOENT;
      if (dirs.has(to)) return EISDIR;
      if (!dirs.has(parentOf(to))) return ENOENT;
      files.delete(from);
      files.set(to, f);
      for (const h of fds.values()) if (h.path === from) h.path = to;   // open descriptors follow the file
      return 0;
    },
    path_unlink_file(dirfd, p, l) {
      const path = resolve(dirfd, str(p, l));
      if (path === null) return EBADF;
      return files.delete(path) ? 0 : dirs.has(path) ? EISDIR : ENOENT;
    },
    path_remove_directory(dirfd, p, l) {
      const path = resolve(dirfd, str(p, l));
      if (path === null || path === '') return EINVAL;
      if (!dirs.has(path)) return files.has(path) ? ENOTDIR : ENOENT;
      for (const k of [...files.keys(), ...dirs]) if (k !== path && k.startsWith(`${path}/`)) return ENOTEMPTY;
      dirs.delete(path);
      return 0;
    },
    fd_prestat_get(fd, buf) {
      if (fd !== 3) return EBADF;
      dv().setUint8(buf, 0);
      dv().setUint32(buf + 4, 1, true);
      return 0;
    },
    fd_prestat_dir_name(fd, ptr) {
      if (fd !== 3) return EBADF;
      u8()[ptr] = 0x2f;
      return 0;
    },
    fd_readdir(_fd, _buf, _len, _cookie, used) { dv().setUint32(used, 0, true); return 0; },
  };
  return {
    ops,
    /** Seed a file (the page's NVRAM). */
    put(path, data) {
      const name = path.replace(/^\/+/, '');
      const parts = name.split('/');
      for (let i = 1; i < parts.length; i++) dirs.add(parts.slice(0, i).join('/'));
      files.set(name, { d: new Uint8Array(data), n: data.byteLength });
    },
    /** The parts of Emscripten's FS that saved-files.ts reads. */
    emscripten() {
      const norm = (p) => p.replace(/^\/+|\/+$/g, '');
      return {
        readdir(p) {
          const d = norm(p), prefix = d ? `${d}/` : '', names = new Set(['.', '..']);
          for (const k of [...files.keys(), ...dirs]) if (k && k.startsWith(prefix) && k !== d) names.add(k.slice(prefix.length).split('/')[0]);
          return [...names];
        },
        stat(p) {
          const n = norm(p);
          if (dirs.has(n)) return { mode: 0x4000, size: 0, mtime: new Date(0) };
          const f = files.get(n);
          if (f) return { mode: 0x8000, size: f.n, mtime: new Date(0) };
          throw new Error(`no such file: ${p}`);
        },
        isDir: (mode) => mode === 0x4000,
        readFile(p) {
          const f = files.get(norm(p));
          if (!f) throw new Error(`no such file: ${p}`);
          return f.d.slice(0, f.n);
        },
      };
    },
  };
}

// ---- The mailbox server.

function makeServer(box, fsOps, api, diskIds) {
  const i32 = new Int32Array(box, 0, 8);
  const f64 = new Float64Array(box, 64, 16);
  const call = (op, a) => {
    if (op >= OP_DISK_SIZE) {
      const id = diskIds[a[0]];
      if (id === undefined || id < 0) return 5;   // EIO
      switch (op) {
        case OP_DISK_SIZE: return api.disks.size(id);
        case OP_DISK_READ: return api.disks.read(id, a[2], a[1], a[3]) === false ? 5 : 0;   // (id, ptr, offset, length)
        case OP_DISK_WRITE: return api.disks.write(id, a[2], a[1], a[3]) === false ? 5 : 0;
        case OP_DISK_FLUSH: api.disks.flush(); return 0;
      }
      return 52;
    }
    const name = WASI_FS[op - 1];
    return name && fsOps[name] ? fsOps[name](...a) : 52;
  };
  return {
    call,
    /** Waits up to `ms` for a request from a thread and answers it; true if there was one. */
    serve(ms) {
      if (Atomics.load(i32, 1) === 0 && ms > 0) Atomics.wait(i32, 1, 0, ms);
      if (Atomics.load(i32, 1) !== 1) return false;
      let result;
      try { result = call(i32[2], Array.from(f64.subarray(0, 12))); } catch (e) { console.error(e); result = 5; }
      f64[12] = result;
      Atomics.store(i32, 1, 2);
      Atomics.notify(i32, 1);
      return true;
    },
  };
}

// ---- The module.

/** `--ram MB`, `--scsi ID=disk` (a hard disk), `--cdrom ID=disk` from VmDefinition.args. */
function parseArgs(args) {
  const out = { ram: 256, scsi: [], cdrom: [] };
  for (let i = 0; i < args.length; i++) {
    if (args[i] === '--ram') out.ram = Number(args[++i]);
    else if (args[i] === '--scsi') out.scsi.push(args[++i]);
    else if (args[i] === '--cdrom') out.cdrom.push(args[++i]);
  }
  return out;
}

/** The IRIS config (TOML) for an Indigo2 with these disks (a disk is named by what the page serves: `host:<index>`). */
function machineConfig(opts, diskNames) {
  const banks = opts.ram >= 256 ? [128, 128, 0, 0] : opts.ram >= 128 ? [128, 0, 0, 0] : opts.ram >= 64 ? [64, 0, 0, 0] : [32, 0, 0, 0];
  let t = `headless = false\nno_audio = true\nbanks = [${banks.join(', ')}]\n`;
  t += '[machine]\nprofile = "indigo2_ip22"\ncpu = "r4400"\n[graphics]\nboard = "newport"\n';
  const attach = (spec, cdrom) => {
    const eq = String(spec).indexOf('=');
    const id = Number(String(spec).slice(0, eq)), index = diskNames.indexOf(String(spec).slice(eq + 1));
    if (!(id >= 1 && id <= 7) || index < 0) throw new Error(`bad disk "${spec}": expected SCSI-ID=name of one of the VM's disks`);
    t += `[scsi.${id}]\npath = "host:${index}"\ncdrom = ${cdrom}\n`;
  };
  for (const s of opts.scsi) attach(s, false);
  for (const s of opts.cdrom) attach(s, true);
  return t;
}

export default async function createModule(module) {
  const api = globalThis.workerApi;
  const memory = new WebAssembly.Memory({ initial: 1024, maximum: 24576, shared: true });   // 64 MB, up to 1.5 GiB
  const box = new SharedArrayBuffer(BOX_BYTES);
  const tidCounter = new Int32Array(new SharedArrayBuffer(4));
  tidCounter[0] = 1;
  const fileSystem = makeFileSystem(memory);

  // Files the page gives us (module.preRun puts them through module.FS.createDataFile): the PROM, NVRAM.
  const given = new Map();
  module.FS = {
    mkdirTree() {},
    createDataFile(parent, name, data) { given.set(`${parent}/${name}`.replace(/^\/+/, ''), new Uint8Array(data)); },
    ...fileSystem.emscripten(),
  };
  for (const hook of module.preRun ?? []) hook();
  const prom = given.get('prom.bin');
  given.delete('prom.bin');
  for (const [name, data] of given) fileSystem.put(name, data);

  const diskNames = api.disks.names();
  const diskIds = diskNames.map((n) => api.disks.open(n));
  const opts = parseArgs(module.arguments ?? []);

  if (!prom) {
    api.reportError('SGI PROM not found: put the Indigo2 (IP22) PROM image at 3d-web/vms/sgi-indigo2/files/prom.bin (it is not shipped)');
    return;
  }
  if (!opts.scsi.length && !opts.cdrom.length) {
    api.reportError('SGI Indigo2: no disk attached (VmDefinition.args needs --scsi 1=<disk name>)');
    return;
  }

  // The spawner: an idle worker that creates the thread workers (this one is about to block in the frame loop).
  const channel = `sgi-spawn-${Math.random().toString(36).slice(2)}`;
  const url = URL.createObjectURL(new Blob([workerSource()], { type: 'text/javascript' }));
  const spawner = new Worker(url);
  const spawnerReady = new Promise((resolve, reject) => {
    spawner.onmessage = () => resolve();
    spawner.onerror = (e) => reject(new Error(`spawner worker: ${e.message || 'failed to load'}`));
  });
  const out = new BroadcastChannel(channel);

  const server = makeServer(box, fileSystem.ops, api, diskIds);
  const imports = buildImports(memory, (op, a) => server.call(op, a.map(Number)), (tid, arg) => out.postMessage({ tid, arg }), tidCounter,
    (code) => { throw new Error(`the emulator exited (status ${code})`); });
  let wasmModule;
  const instance = await new Promise((resolve) => {
    module.instantiateWasm(imports, (inst, mod) => { wasmModule = mod; resolve(inst); });
  });
  spawner.postMessage({ role: 'spawner', module: wasmModule, memory, box, tidCounter, channel, url });
  await spawnerReady;   // BroadcastChannel drops messages sent before the spawner listens

  const x = instance.exports;
  let heap = new Uint8Array(memory.buffer);
  Object.defineProperty(module, 'HEAPU8', {
    get() {
      if (heap.buffer !== memory.buffer) heap = new Uint8Array(memory.buffer);
      return heap;
    },
  });
  x._initialize?.();
  module.onRuntimeInitialized?.();

  const alloc = (bytes) => {
    const p = x.sgi_alloc(bytes.length);
    new Uint8Array(memory.buffer, p, bytes.length).set(bytes);
    return p;
  };
  const lastError = () => new TextDecoder().decode(new Uint8Array(memory.buffer, x.sgi_error_ptr(), x.sgi_error_len()).slice());
  const threadError = () => {
    const i32 = new Int32Array(box, 0, 8);
    if (Atomics.load(i32, 3) !== 2) return null;
    return new TextDecoder().decode(new Uint8Array(box, ERR_AT, Atomics.load(i32, 4)).slice());
  };

  x.sgi_set_prom(alloc(prom), prom.length);
  const config = new TextEncoder().encode(machineConfig(opts, diskNames));
  if (x.sgi_init(alloc(config), config.length) !== 0) throw new Error(`SGI: ${lastError()}`);
  // The machine is built on its own thread, which calls back here for files: serve it until it is up.
  let state = 0;
  while (state === 0) {
    server.serve(10);
    const err = threadError();
    if (err) throw new Error(`SGI: ${err}`);
    state = x.sgi_init_state();
  }
  if (state < 0) throw new Error(`SGI: ${lastError()}`);

  run(x, api, server, threadError);
}

// The frame loop: blocks on the mailbox between frames, so a request from a thread is answered at once.
function run(x, api, server, threadError) {
  const addr = api.InputBufferAddresses;
  let width = 0, height = 0;
  let lastCycles = 0, lastStat = performance.now();
  let buttons = 0;
  for (let deadline = performance.now(); ; ) {
    for (let t = performance.now(); t < deadline; t = performance.now()) server.serve(Math.min(4, deadline - t));
    deadline = Math.max(deadline + FRAME_MS, performance.now());

    const err = threadError();
    if (err) { api.reportError(`SGI: ${err}`); for (;;) server.serve(100); }

    if (api.acquireInputLock()) {
      if (api.getInputValue(addr.keyEventFlagAddr)) x.sgi_key(api.getInputValue(addr.keyCodeAddr), api.getInputValue(addr.keyStateAddr) === 1 ? 1 : 0);
      const moved = api.getInputValue(addr.mousePositionFlagAddr);
      const dx = moved ? api.getInputValue(addr.mouseDeltaXAddr) : 0, dy = moved ? api.getInputValue(addr.mouseDeltaYAddr) : 0;
      const b = [api.getInputValue(addr.mouseButtonStateAddr), api.getInputValue(addr.mouseButton2StateAddr),
        api.getInputValue(addr.mouseButton3StateAddr)];
      api.releaseInputLock();
      let next = buttons;
      b.forEach((v, i) => { if (v === 0) next &= ~(1 << i); else if (v === 1) next |= 1 << i; });   // -1: unchanged
      if (dx || dy || next !== buttons) { buttons = next; x.sgi_mouse(dx, dy, buttons, 0); }
    }
    // The page's reset button is ignored: IRIS's Machine::reset stops and joins every device thread, which cannot be done from
    // this worker while those threads wait on its mailbox (calling sgi_reset trapped with `unreachable`).
    api.consumeReset?.();

    if (x.sgi_poll_frame()) {
      const w = x.sgi_frame_w(), h = x.sgi_frame_h();
      if (w !== width || h !== height) { width = w; height = h; api.didOpenVideo(w, h); }
      api.blit(x.sgi_frame_ptr(), w * h * 4);
    }

    const now = performance.now();
    if (now - lastStat >= 1000) {
      const cycles = Number(x.sgi_cycles());
      api.reportSpeed?.(Math.round(((cycles - lastCycles) / ((now - lastStat) / 1000) / GUEST_HZ) * 100));
      lastCycles = cycles;
      lastStat = now;
    }
  }
}
