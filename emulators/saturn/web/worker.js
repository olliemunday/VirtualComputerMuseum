// Emulator worker of the standalone Ymir page. Provides the globalThis.workerApi that
// emulators/saturn/vm/src/ymir_main.cpp (web build) calls, then runs its main(), which never returns
// while the emulator runs: everything after start goes through shared memory (shared.js).
import { CTRL, AUDIO_FRAMES } from './shared.js';

const post = (msg) => postMessage(msg);
const log = (text) => post({ type: 'log', text: String(text) });

/** The file of a multi-file disc image the loader should open. */
function mainDiscFile(files) {
  const byExt = (ext) => files.find((f) => f.name.toLowerCase().endsWith(ext));
  return byExt('.cue') || byExt('.chd') || byExt('.mds') || byExt('.ccd') || byExt('.iso') || byExt('.bin') || byExt('.img') || files[0];
}

onmessage = async ({ data }) => {
  if (data.type !== 'start') return;
  const ctrl = new Int32Array(data.ctrl);
  const screen = new Uint8Array(data.screen);
  const audioPos = new Int32Array(data.audio, 0, 2);
  const audioData = new Float32Array(data.audio, 8);
  let module;

  const args = [];
  const biosBytes = data.bios ? new Uint8Array(await data.bios.arrayBuffer()) : null;
  if (biosBytes) {
    if (biosBytes.length !== 512 * 1024) log(`warning: ${data.bios.name} is ${biosBytes.length} bytes, a Saturn BIOS is 524288`);
    args.push('--bios=/bios.bin');
  } else {
    args.push('--bios=');   // the core's do-nothing IPL
  }
  const disc = data.discs.length ? mainDiscFile(data.discs) : null;
  if (disc) {
    // A .chd is read compressed from the File; other images are read into wasm memory up front
    // (WORKERFS can't be mmapped).
    if (!disc.name.toLowerCase().endsWith('.chd')) args.push('--preload');
    args.push(`/disc/${disc.name}`);
    log(`disc: ${disc.name}${data.discs.length > 1 ? ` (+${data.discs.length - 1} files)` : ''}`);
  }

  globalThis.workerApi = {
    didOpenVideo(w, h) {
      log(`video ${w}x${h}`);
    },
    blit(ptr, size, rect, pitch) {
      const w = pitch / 4, h = size / pitch;
      if (size > screen.length) return;
      const heap = module.HEAPU8;
      if (rect && pitch) screen.set(heap.subarray(ptr + rect.top * pitch, ptr + rect.bottom * pitch), rect.top * pitch);
      else screen.set(heap.subarray(ptr, ptr + size));
      ctrl[CTRL.width] = w;
      ctrl[CTRL.height] = h;
      Atomics.add(ctrl, CTRL.frame, 1);
    },
    didOpenAudio(rate, bits, channels) {
      log(`audio ${rate} Hz, ${bits}-bit, ${channels} ch`);
    },
    /** Big-endian S16 stereo frames, as 3d-web's worker takes them. */
    enqueueAudio(ptr, bytes) {
      if (!ctrl[CTRL.audioRunning]) return;
      const view = new DataView(module.HEAPU8.buffer, ptr, bytes);
      const n = bytes >> 2;
      let write = Atomics.load(audioPos, 0);
      const read = Atomics.load(audioPos, 1);
      const room = AUDIO_FRAMES - (write - read);
      const count = Math.min(n, room);
      for (let i = 0; i < count; i++, write++) {
        const at = (write & (AUDIO_FRAMES - 1)) * 2;
        audioData[at] = view.getInt16(i * 4, false) / 32768;
        audioData[at + 1] = view.getInt16(i * 4 + 2, false) / 32768;
      }
      Atomics.store(audioPos, 0, write);
    },
    getPadBits() {
      return Atomics.load(ctrl, CTRL.pad) & 0xffff;
    },
    sleep(seconds) {
      if (seconds > 0) Atomics.wait(ctrl, CTRL.wake, Atomics.load(ctrl, CTRL.wake), seconds * 1000);
    },
    consumeReset() {
      return Atomics.exchange(ctrl, CTRL.reset, 0);
    },
    reportSpeed(percent) {
      post({ type: 'speed', percent });
    },
  };

  const { default: createModule } = await import('./dist/ymir.js');
  log('emulator code loaded');
  module = {
    arguments: args,
    preRun: [() => {
      const FS = module.FS;
      if (biosBytes) FS.writeFile('/bios.bin', biosBytes);
      if (data.discs.length) {
        FS.mkdir('/disc');
        FS.mount(FS.filesystems.WORKERFS, { files: data.discs }, '/disc');
      }
    }],
    print: (...a) => log(a.join(' ')),
    printErr: (...a) => log(a.join(' ')),
    onExit: (status) => post({ type: 'exit', status }),
    onAbort: (what) => post({ type: 'exit', status: `abort: ${what}` }),
  };
  try {
    await createModule(module);
  } catch (e) {
    log(`error: ${e?.message ?? e}`);
    post({ type: 'exit', status: 'error' });
  }
};
