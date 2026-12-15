// Node harness for the SGI wasm module (no browser): the PROM-less benchmark, or a boot with
// the user's PROM and disk image, dumping the screen as PNGs. Implements the few WASI preview1
// calls Rust std needs and `wasi.thread-spawn` with worker_threads (each Rust thread is one
// Worker on the shared memory). The module's main work runs in a worker too, so this thread
// stays free to serve thread-spawn requests and errors.
//
//   node test-node.mjs bench sgi_web.wasm [quick]
//   node test-node.mjs boot  sgi_web.wasm --prom PROM.bin [--disk image.raw] [--cdrom image.iso]
//                            [--ram 128] [--seconds 60] [--out DIR] [--every 10]
import { Worker, isMainThread, workerData, parentPort } from "node:worker_threads";
import { readFileSync, writeSync, openSync, readSync, writeSync as fsWrite, fstatSync, mkdirSync, writeFileSync } from "node:fs";
import { performance } from "node:perf_hooks";
import { randomFillSync } from "node:crypto";
import { deflateSync } from "node:zlib";

const SLEEP = new Int32Array(new SharedArrayBuffer(4));

function crc32(buf) {
  let c, crc = ~0;
  for (let n = 0; n < buf.length; n++) {
    c = (crc ^ buf[n]) & 0xff;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    crc = (crc >>> 8) ^ c;
  }
  return ~crc >>> 0;
}
function png(w, h, rgba) {
  const raw = Buffer.alloc((w * 4 + 1) * h);
  for (let y = 0; y < h; y++) { raw[y * (w * 4 + 1)] = 0; Buffer.from(rgba.buffer, rgba.byteOffset + y * w * 4, w * 4).copy(raw, y * (w * 4 + 1) + 1); }
  const chunk = (type, data) => {
    const b = Buffer.alloc(12 + data.length);
    b.writeUInt32BE(data.length, 0); b.write(type, 4); data.copy(b, 8);
    b.writeUInt32BE(crc32(b.subarray(4, 8 + data.length)), 8 + data.length);
    return b;
  };
  const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(w, 0); ihdr.writeUInt32BE(h, 4); ihdr[8] = 8; ihdr[9] = 6;
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk("IHDR", ihdr), chunk("IDAT", deflateSync(raw, { level: 1 })), chunk("IEND", Buffer.alloc(0))]);
}

function makeImports(memory, tidCounter, spawn, disks) {
  const view = () => new DataView(memory.buffer);
  const u8 = () => new Uint8Array(memory.buffer);
  const wasi = {
    random_get(ptr, len) { const b = new Uint8Array(len); randomFillSync(b); u8().set(b, ptr); return 0; },
    environ_sizes_get(cp, sp) { view().setUint32(cp, 0, true); view().setUint32(sp, 0, true); return 0; },
    environ_get() { return 0; },
    clock_time_get(id, _prec, out) {
      const ns = id === 0 ? BigInt(Date.now()) * 1000000n : BigInt(Math.round(performance.now() * 1e6));
      view().setBigUint64(out, ns, true);
      return 0;
    },
    fd_write(fd, iovs, n, nw) {
      const v = view(); let total = 0;
      for (let i = 0; i < n; i++) {
        const p = v.getUint32(iovs + i * 8, true), l = v.getUint32(iovs + i * 8 + 4, true);
        try { writeSync(fd === 2 ? 2 : 1, Buffer.from(u8().slice(p, p + l))); } catch {}
        total += l;
      }
      v.setUint32(nw, total, true);
      return 0;
    },
    poll_oneoff(inp, out, nsubs, nev) {
      const v = view(); let best = -1, bestNs = Infinity;
      for (let i = 0; i < nsubs; i++) {
        const b = inp + i * 48;
        if (v.getUint8(b + 8) !== 0) continue;
        let ns = Number(v.getBigUint64(b + 24, true));
        if (v.getUint16(b + 40, true) & 1) ns -= Date.now() * 1e6;
        if (ns < bestNs) { bestNs = ns; best = i; }
      }
      if (best < 0) return 28;
      if (bestNs > 0) Atomics.wait(SLEEP, 0, 0, bestNs / 1e6);
      v.setBigUint64(out, v.getBigUint64(inp + best * 48, true), true); v.setUint16(out + 8, 0, true); v.setUint8(out + 10, 0);
      v.setUint32(nev, 1, true);
      return 0;
    },
    fd_prestat_get() { return 8; },
    proc_exit(code) { writeSync(2, `proc_exit ${code}\n`); if (isMainThread) process.exit(code); else { parentPort.postMessage({ exit: code }); Atomics.wait(SLEEP, 0, 0); } },
    sched_yield() { return 0; },
  };
  return {
    env: { memory },
    wasi_snapshot_preview1: new Proxy(wasi, { get: (t, k) => t[k] ?? (() => 52) }),
    wasi: { "thread-spawn": (arg) => { const tid = Atomics.add(tidCounter, 0, 1); spawn(tid, arg); return tid; } },
    iris_host: {
      disk_size: (id) => BigInt(disks[id]?.size ?? 0),
      disk_read(id, off, ptr, len) {
        try { const n = readSync(disks[id].fd, u8().subarray(ptr, ptr + len), 0, len, Number(off)); if (n < len) u8().fill(0, ptr + n, ptr + len); return 0; } catch { return 5; }
      },
      disk_write(id, off, ptr, len) {
        if (disks[id].readonly) return 5;
        try { fsWrite(disks[id].fd, u8().subarray(ptr, ptr + len), 0, len, Number(off)); return 0; } catch { return 5; }
      },
      disk_flush: () => 0,
    },
  };
}

function config(o) {
  const banks = o.ram >= 256 ? [128, 128, 0, 0] : o.ram >= 128 ? [128, 0, 0, 0] : [64, 0, 0, 0];
  let t = `headless = false\nno_audio = true\nbanks = [${banks.join(", ")}]\n[machine]\nprofile = "indigo2_ip22"\ncpu = "r4400"\n[graphics]\nboard = "newport"\n`;
  if (o.disks.some((d) => !d.cdrom)) t += `[scsi.1]\npath = "host:${o.disks.findIndex((d) => !d.cdrom)}"\ncdrom = false\n`;
  const cd = o.disks.findIndex((d) => d.cdrom);
  if (cd >= 0) t += `[scsi.4]\npath = "host:${cd}"\ncdrom = true\n`;
  return t;
}

if (!isMainThread) {
  const { module, memory, tidCounter, tid, arg, job } = workerData;
  const disks = (job?.disks ?? workerData.disks ?? []).map((d) => ({ ...d, fd: openSync(d.path, d.readonly ? "r" : "r+"), size: d.size }));
  const spawn = (t, a) => parentPort.postMessage({ spawn: [t, a] });
  const inst = new WebAssembly.Instance(module, makeImports(memory, tidCounter, spawn, disks));
  if (!job) {
    inst.exports.wasi_thread_start(tid, arg);
  } else {
    const x = inst.exports;
    x._initialize?.();
    const t = performance.now();
    if (job.mode === "bench") {
      const rc = x.sgi_bench(job.quick);
      parentPort.postMessage({ done: rc, secs: (performance.now() - t) / 1000 });
    } else {
      const put = (bytes) => { const p = x.sgi_alloc(bytes.length); new Uint8Array(memory.buffer, p, bytes.length).set(bytes); return p; };
      const prom = readFileSync(job.prom);
      x.sgi_set_prom(put(prom), prom.length);
      const cfg = Buffer.from(job.config);
      let rc = x.sgi_init(put(cfg), cfg.length);
      // The machine is built on its own thread: wait for it.
      while (rc === 0 && x.sgi_init_state() === 0) Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 20);
      if (rc === 0 && x.sgi_init_state() < 0) rc = 1;
      if (rc !== 0) {
        const e = Buffer.from(new Uint8Array(memory.buffer, x.sgi_error_ptr(), x.sgi_error_len())).toString();
        parentPort.postMessage({ done: 1, error: e });
      } else {
        parentPort.postMessage({ note: `machine up after ${((performance.now() - t) / 1000).toFixed(1)} s` });
        const t0 = performance.now(); let nextShot = 0, shots = 0, lastC = Number(x.sgi_cycles()), lastT = t0, polled = 0;
        while (performance.now() - t0 < job.seconds * 1000) {
          if (x.sgi_poll_frame()) polled++;
          if (performance.now() - t0 >= nextShot && x.sgi_frame_w()) {
            nextShot += job.every * 1000;
            const w = x.sgi_frame_w(), h = x.sgi_frame_h();
            const px = new Uint8Array(memory.buffer, x.sgi_frame_ptr(), w * h * 4).slice();
            parentPort.postMessage({ shot: { w, h, px, n: shots++, at: (performance.now() - t0) / 1000 } });
          }
          Atomics.wait(SLEEP, 0, 0, 20);
          const now = performance.now();
          if (now - lastT >= 5000) {
            const c = Number(x.sgi_cycles());
            parentPort.postMessage({ note: `t=${((now - t0) / 1000).toFixed(0)}s guest ${(((c - lastC) / ((now - lastT) / 1000)) / 1e6).toFixed(1)} Mcycles/s, ${polled} new frames` });
            lastC = c; lastT = now; polled = 0;
          }
        }
        parentPort.postMessage({ done: 0, secs: job.seconds });
      }
    }
  }
} else {
  const [mode, wasmPath, ...rest] = process.argv.slice(2);
  const opt = { ram: 128, seconds: 60, every: 10, out: ".", disks: [] };
  for (let i = 0; i < rest.length; i++) {
    const a = rest[i];
    if (a === "quick") opt.quick = 1;
    else if (a === "--prom") opt.prom = rest[++i];
    else if (a === "--disk") opt.disks.push({ path: rest[++i], cdrom: false });
    else if (a === "--cdrom") opt.disks.push({ path: rest[++i], cdrom: true, readonly: true });
    else if (a === "--ram") opt.ram = +rest[++i];
    else if (a === "--seconds") opt.seconds = +rest[++i];
    else if (a === "--every") opt.every = +rest[++i];
    else if (a === "--out") opt.out = rest[++i];
  }
  for (const d of opt.disks) d.size = fstatSync(openSync(d.path, "r")).size;
  mkdirSync(opt.out, { recursive: true });
  const module = new WebAssembly.Module(readFileSync(wasmPath));
  const memory = new WebAssembly.Memory({ initial: 1024, maximum: 24576, shared: true });
  const tidCounter = new Int32Array(new SharedArrayBuffer(4)); tidCounter[0] = 1;
  const url = new URL(import.meta.url);
  const job = mode === "bench" ? { mode, quick: opt.quick ?? 0 } : { mode, prom: opt.prom, config: config(opt), disks: opt.disks, seconds: opt.seconds, every: opt.every };
  const start = (data) => {
    const w = new Worker(url, { workerData: { module, memory, tidCounter, ...data } });
    w.on("exit", (c) => { if (c !== 0) console.error("worker exited", c); });
    w.on("error", (e) => { console.error("worker error", e); process.exit(1); });
    w.on("message", (m) => {
      if (m.spawn) start({ tid: m.spawn[0], arg: m.spawn[1], disks: opt.disks });
      if (m.note) console.log(m.note);
      if (m.shot) { const f = `${opt.out}/shot-${String(m.shot.n).padStart(3, "0")}.png`; writeFileSync(f, png(m.shot.w, m.shot.h, m.shot.px)); console.log(`screen ${m.shot.w}x${m.shot.h} at ${m.shot.at.toFixed(1)} s -> ${f}`); }
      if (m.error) console.error("error:", m.error);
      if (m.done !== undefined) { console.log("done", m.done, m.secs ? m.secs.toFixed(1) + " s" : ""); process.exit(m.done); }
      if (m.exit !== undefined) process.exit(m.exit);
    });
  };
  console.log(mode, "start");
  start({ job, disks: opt.disks });
}
