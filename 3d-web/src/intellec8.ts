// Intel Intellec 8 (Mod 80) running the 1975 CP/M built from the PL/M sources, with a Teletype Model 33 ASR
// as its console (teletype.ts). The emulator is emulators/intellec8 (Rust -> wasm32, plain C ABI `i8_*`, 45 KB),
// small enough to run on the page in the render loop: no worker. Its system disk is vms/intellec8/cpm-1975.img
// (emulators/intellec8/vm/build-intellec8-wasm.sh web installs both).
//
// The line runs at the 33's 10 characters a second: with pacing on, every character the machine sends holds its
// TTY status at "busy" until the teletype has printed it (i8_tx_done), and the BDOS waits on that flag, as on
// the real 110 baud line. So a listing prints at teletype speed and ^C, ^S still reach it.
import wasmUrl from './vm/emulators/intellec8.wasm';
import type * as THREE from 'three';
import type { Teletype } from './teletype';
import { wake } from './render-wake';

type Exports = {
  memory: WebAssembly.Memory;
  i8_reset(): void;
  i8_run(tstates: number): number;
  i8_key(c: number): void;
  i8_tx_ptr(): number;
  i8_tx_len(): number;
  i8_tx_clear(): void;
  i8_panel(): number;
  i8_cpm(on: number): void;
  i8_pace(on: number): void;
  i8_tx_done(): void;
  i8_disk_ptr(drive: number): number;
  i8_disk_len(): number;
};

/** 2 MHz: T-states per second. */
const CLOCK = 2_000_000;
const DISK = 'vms/intellec8/cpm-1975.img';

export type Intellec8 = {
  readonly running: boolean;
  /** Load the emulator and the disk, and boot CP/M. */
  start(): Promise<void>;
  /** Pull the plug. */
  stop(): void;
  /** A key from the teletype. False while off. */
  key(code: number): boolean;
  /** The teletype has printed the machine's last character. */
  printed(): void;
  /** Run the machine for `dt` seconds and hand its output to the teletype. */
  step(dt: number): void;
  /** Front-panel lights (OUT FFh). */
  panel(): number;
};

let module: Promise<WebAssembly.Module> | null = null;

/** Lit lamp: emissive intensity (the GLB's INT8_LED_n lamps carry a red emissive colour, dark when off). */
const LAMP_ON = 3.0;

/** `model` is the Intellec 8: its INT8_LED_7..0 lamps (bottom row, left half) show the OUT FFh byte. */
export function initIntellec8(tty: Teletype, model?: THREE.Object3D): Intellec8 {
  let x: Exports | null = null;
  let generation = 0;
  // Lamp for bit n, if the model has it. Each has its own material, so setting the emissive lights only that one.
  const lamps: (THREE.MeshStandardMaterial | null)[] = [];
  for (let bit = 0; bit < 8; bit++) {
    const mesh = model?.getObjectByName(`INT8_LED_${bit}`) as THREE.Mesh | undefined;
    const mat = mesh && (Array.isArray(mesh.material) ? mesh.material[0] : mesh.material) as THREE.MeshStandardMaterial | undefined;
    lamps.push(mat?.emissive ? mat : null);
  }
  let lit = 0;
  const showLamps = (v: number) => {
    if (v === lit) return;
    lit = v;
    lamps.forEach((m, bit) => { if (m) m.emissiveIntensity = v & (1 << bit) ? LAMP_ON : 0; });
    wake();   // the page may be idle: draw the change
  };
  showLamps(0);
  /** Hand what the machine sent to the teletype. */
  const drain = () => {
    const n = x?.i8_tx_len();
    if (!x || !n) return;
    const out = new Uint8Array(x.memory.buffer, x.i8_tx_ptr(), n);
    for (const c of out) tty.print(c);
    x.i8_tx_clear();
  };
  return {
    get running() { return !!x; },
    async start() {
      const gen = ++generation;
      module ??= fetch(wasmUrl).then((r) => r.arrayBuffer()).then((b) => WebAssembly.compile(b));
      module.catch(() => { module = null; });   // try again on the next power-on
      const [mod, img] = await Promise.all([
        module,
        fetch(import.meta.env.BASE_URL + DISK).then((r) => { if (!r.ok) throw new Error(`${DISK}: ${r.status}`); return r.arrayBuffer(); }),
      ]);
      if (gen !== generation) return;   // switched off meanwhile
      // A fresh instance per power-on: a cold machine (and a fresh disk: writes are not kept).
      const inst = await WebAssembly.instantiate(mod, {});
      if (gen !== generation) return;
      const e = inst.exports as unknown as Exports;
      // The first call allocates the machine, which can grow (detach) wasm memory: take the pointer first.
      const ptr = e.i8_disk_ptr(0), len = e.i8_disk_len();
      new Uint8Array(e.memory.buffer, ptr, len).set(new Uint8Array(img).subarray(0, len));
      e.i8_cpm(1);
      e.i8_pace(1);
      x = e;
    },
    stop() { generation++; x = null; showLamps(0); },
    key(code) { if (!x) return false; x.i8_key(code); return true; },
    printed() {
      if (!x) return;
      x.i8_tx_done();
      // Run on at once until the machine sends its next character (up to 20 ms of machine time), so the printer
      // goes straight on to it within the same frame instead of waiting for the next one: at a low frame rate
      // one character a frame would be slower than the line.
      for (let t = 0; t < 0.02 * CLOCK && !x.i8_tx_len(); t += 2000) x.i8_run(2000);
      drain();
    },
    step(dt) {
      if (!x) return;
      x.i8_run(Math.round(Math.min(dt, 0.1) * CLOCK));
      drain();
      showLamps(x.i8_panel() & 0xff);
    },
    panel() { return x ? x.i8_panel() : 0; },
  };
}
