// The Xerox Alto module for 3d-web's emulator worker (src/vm/worker.ts). Not Emscripten: ContrAlto runs on the .NET
// WebAssembly runtime (AltoWeb.csproj, Program.cs `AltoHost`), which loads itself from /alto/_framework/ (installed
// into 3d-web/public/alto/ by install-3d-web.sh). This file stands in for the Emscripten glue and follows the same
// contract as apple2.js: a default export createModule(module) that runs the emulator's main loop forever (it sleeps in
// workerApi.sleep, so it never returns), using the global `workerApi` the worker defines.
//
// The worker's `files` (ROMs, the boot disk) have no Emscripten FS to land in here: this file gives preRun a small FS
// stand-in that collects them, then writes each into the .NET in-memory file system (AltoHost.WriteFile).
const WIDTH = 608, HEIGHT = 808;
const ALTO_HZ = 5.88e6;                       // microcycles per second of a real Alto II
const FRAME_SECONDS = 1 / 60;
const STEPS_PER_FRAME = Math.round(ALTO_HZ * FRAME_SECONDS);
const LIT = [0xff, 0xf8, 0xe0];               // the lit phosphor: a warm white (the CRT shader tints it further)

// PC scan code (shared.ts / pc-keys.ts, with 0x100 for the E0 keys) -> AltoKey (ContraltoLib/IO/Keyboard.cs).
const ALTO_KEY_NAMES = 'None A B C D E F G H I J K L M N O P Q R S T U V W X Y Z D0 D1 D2 D3 D4 D5 D6 D7 D8 D9 Space Plus Minus Comma Period Semicolon Quote LBracket RBracket FSlash BSlash Arrow Lock LShift RShift LF BS DEL ESC TAB CTRL Return BlankTop BlankMiddle BlankBottom'.split(' ');
const K = Object.fromEntries(ALTO_KEY_NAMES.map((n, i) => [n, i]));
const PC_TO_ALTO = {
  0x1e: K.A, 0x30: K.B, 0x2e: K.C, 0x20: K.D, 0x12: K.E, 0x21: K.F, 0x22: K.G, 0x23: K.H, 0x17: K.I, 0x24: K.J,
  0x25: K.K, 0x26: K.L, 0x32: K.M, 0x31: K.N, 0x18: K.O, 0x19: K.P, 0x10: K.Q, 0x13: K.R, 0x1f: K.S, 0x14: K.T,
  0x16: K.U, 0x2f: K.V, 0x11: K.W, 0x2d: K.X, 0x15: K.Y, 0x2c: K.Z,
  0x02: K.D1, 0x03: K.D2, 0x04: K.D3, 0x05: K.D4, 0x06: K.D5, 0x07: K.D6, 0x08: K.D7, 0x09: K.D8, 0x0a: K.D9, 0x0b: K.D0,
  0x39: K.Space, 0x0d: K.Plus, 0x0c: K.Minus, 0x33: K.Comma, 0x34: K.Period, 0x27: K.Semicolon, 0x28: K.Quote,
  0x1a: K.LBracket, 0x1b: K.RBracket, 0x35: K.FSlash, 0x2b: K.BSlash, 0x56: K.BSlash,
  0x14b: K.Arrow, 0x29: K.Arrow, 0x150: K.LF, 0x0e: K.BS, 0x153: K.DEL, 0x01: K.ESC, 0x0f: K.TAB, 0x1c: K.Return, 0x11c: K.Return,
  0x2a: K.LShift, 0x36: K.RShift, 0x1d: K.CTRL, 0x11d: K.CTRL, 0x3a: K.Lock, 0x3e: K.Lock,
  0x3b: K.BlankTop, 0x3c: K.BlankMiddle, 0x3d: K.BlankBottom,
};
// The keyset (the five keys beside the keyboard): F5..F9.
const PC_TO_KEYSET = { 0x3f: 0x80, 0x40: 0x40, 0x41: 0x20, 0x42: 0x10, 0x43: 0x08 };
// Host mouse buttons (left, right, middle) -> Alto buttons (left 4, right 2, middle 1).
const BUTTONS = [4, 2, 1];

export default async function createModule(module) {
  const api = globalThis.workerApi;
  const files = [];
  // What worker.ts preRun calls on Module.FS: collect the files, write them once the runtime is up.
  module.FS = {
    mkdirTree() {},
    createDataFile(dir, name, data) { files.push([`${dir === '/' ? '' : dir}/${name}`, data]); },
  };
  for (const hook of module.preRun ?? []) hook();

  // The page's frame buffer is read through module.HEAPU8 (workerApi.blit): this one holds the RGBA frame.
  const PAD = 16;
  const frame = new Uint8Array(PAD + WIDTH * HEIGHT * 4);
  Object.defineProperty(module, 'HEAPU8', { get: () => frame });

  const url = `${self.location.origin}/alto/_framework/dotnet.js`;
  const { dotnet } = await import(/* @vite-ignore */ url);
  const { getAssemblyExports } = await dotnet.withDiagnosticTracing(false).create();
  const H = (await getAssemblyExports('AltoWeb.dll')).AltoHost;
  await dotnet.runMain?.();

  for (const [path, data] of files) H.WriteFile(path.startsWith('/ROM/') ? path.slice(1) : path, new Uint8Array(data));
  const started = H.Start('/disk0.dsk', '', 'OneKRom');
  if (started !== 'ok') throw new Error(`Alto: start failed: ${started} ${H.GetLastError()}`);
  module.onRuntimeInitialized?.();
  run(H, module);
}

function expand(bits, out) {
  // 1 bit per pixel, most significant bit first, rows of 76 bytes -> RGBA.
  let p = 16;
  for (let i = 0; i < bits.length; i++) {
    const b = bits[i];
    for (let m = 128; m; m >>= 1) {
      if (b & m) { out[p] = LIT[0]; out[p + 1] = LIT[1]; out[p + 2] = LIT[2]; } else { out[p] = out[p + 1] = out[p + 2] = 0; }
      out[p + 3] = 255;
      p += 4;
    }
  }
}

function run(H, module) {
  const api = globalThis.workerApi;
  const addr = api.InputBufferAddresses;
  const frame = module.HEAPU8;
  api.didOpenVideo(WIDTH, HEIGHT);
  const fbLen = WIDTH * HEIGHT * 4;
  const held = new Set();                     // PC codes of the keys held down
  const pollInput = () => {
    if (!api.acquireInputLock()) return;
    const dx = api.getInputValue(addr.mouseDeltaXAddr), dy = api.getInputValue(addr.mouseDeltaYAddr);
    if (api.getInputValue(addr.mousePositionFlagAddr) && (dx || dy)) H.MouseMove(dx, dy);
    [addr.mouseButtonStateAddr, addr.mouseButton2StateAddr, addr.mouseButton3StateAddr].forEach((a, slot) => {
      const s = api.getInputValue(a);
      if (s === 1) H.MouseDown(BUTTONS[slot]); else if (s === 0) H.MouseUp(BUTTONS[slot]);
    });
    if (api.getInputValue(addr.keyEventFlagAddr)) {
      const code = api.getInputValue(addr.keyCodeAddr), down = api.getInputValue(addr.keyStateAddr);
      if (PC_TO_KEYSET[code] !== undefined) (down ? H.KeysetDown : H.KeysetUp)(PC_TO_KEYSET[code]);
      else if (PC_TO_ALTO[code] !== undefined) {
        if (down) { if (!held.has(code)) { held.add(code); H.KeyDown(PC_TO_ALTO[code]); } }
        else { held.delete(code); H.KeyUp(PC_TO_ALTO[code]); }
      }
    }
    api.releaseInputLock();
  };
  let deadline = performance.now();
  let statStart = deadline, statSteps = 0;
  for (;;) {
    pollInput();
    if (api.consumeReset?.()) H.Reset();
    // RunFrame returns at every display frame (~51k steps, fewer than STEPS_PER_FRAME): keep going until this tick's steps are used up.
    let n = 0, drew = false;
    while (n < STEPS_PER_FRAME) {
      const r = H.RunFrame(STEPS_PER_FRAME - n);
      if (r < 0) throw new Error(`Alto: ${H.GetLastError()}`);
      n += r || 1;
      if (H.FrameReady()) drew = true;
    }
    statSteps += n;
    if (drew) {
      expand(H.GetFrame(), frame);
      api.blit(16, fbLen);
    }
    const now = performance.now();
    if (now - statStart >= 1000) {
      api.reportSpeed?.(Math.round(statSteps / ((now - statStart) / 1000) / ALTO_HZ * 100));
      statStart = now;
      statSteps = 0;
    }
    deadline += FRAME_SECONDS * 1000;
    if (now - deadline > 100) deadline = now;   // far behind (paused, tab hidden): don't catch up in a burst
    for (let left = deadline - performance.now(); left > 0.5; left = deadline - performance.now()) {
      api.sleep(left / 1000);
      pollInput();
    }
  }
}
