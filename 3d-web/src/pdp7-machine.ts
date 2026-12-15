// DEC PDP-7 running the original PDP-7 Unix (1969), with a Teletype Model 33 ASR as its console (teletype.ts).
// The machine is the plain-JS emulator from emulators/pdp7 (copied to src/pdp7/pdp7.js) in a worker
// (src/pdp7/pdp7-worker.ts); same shape as Intellec8 so main.ts drives both teletype machines the same way.
//
// Case: a 33 has no lower case. Its keys send upper case and Unix v0 folds A-Z to lower case on input
// (sys/s3.s rttyi), so `ken`/`ls` work as typed. Erase and kill are # and @ (cmd/init.s rline); Backspace
// types #. The worker has echo off: the 33 prints what is typed itself (PDP7_LOCAL_COPY).
import type * as THREE from 'three';

export type Pdp7 = {
  readonly running: boolean;
  start(): Promise<void>;
  stop(): void;
  key(code: number): boolean;
  printed(): void;
  step(dt: number): void;
};

/**
 * The 33's local copy of a typed key, as the line carries it: Unix v0 console mode turns RETURN into LF and
 * LINE FEED into CR (the kernel answers a typed newline with a CR). ESC (ALT MODE) and RUBOUT print nothing.
 */
export const PDP7_LOCAL_COPY = (code: number) => code === 27 || code === 127 ? null : code === 13 ? 10 : code === 10 ? 13 : code;

/** Run Unix v0 in a worker; what it prints goes to `print`. `model` is the PDP-7, whose console lamps light while it runs. */
export function initPdp7(print: (c: number) => void, model: THREE.Object3D): Pdp7 {
  let worker: Worker | null = null;
  // The console lamps: PDP7_lamp_on / PDP7_lamp_off materials, swapped with the power.
  let lampOn: THREE.Material | null = null, lampOff: THREE.Material | null = null;
  const lampMeshes: THREE.Mesh[] = [];
  model.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh) return;
    for (const m of ([] as THREE.Material[]).concat(mesh.material)) {
      if (m.name === 'PDP7_lamp_on') { lampOn = m; if (!lampMeshes.includes(mesh)) lampMeshes.push(mesh); }
      if (m.name === 'PDP7_lamp_off') lampOff = m;
    }
  });
  const setLamps = (on: boolean) => {
    if (!lampOn || !lampOff) return;
    const [from, to] = on ? [lampOff, lampOn] : [lampOn, lampOff];
    for (const m of lampMeshes) m.material = Array.isArray(m.material) ? m.material.map((x) => (x === from ? to : x)) : to;
  };
  setLamps(false);
  return {
    get running() { return !!worker; },
    async start() {
      if (worker) return;
      worker = new Worker(new URL('pdp7-worker.js', import.meta.url), { type: 'module' });
      worker.onmessage = (e) => {
        const d = e.data;
        if (d.type === 'out') for (const c of d.codes as number[]) print(c);
        else if (d.type === 'status' && d.halted) console.warn('PDP-7', d.text);
      };
      worker.postMessage({ type: 'mips', mips: 1 });
      worker.postMessage({ type: 'start' });
      setLamps(true);
    },
    stop() { worker?.terminate(); worker = null; setLamps(false); },
    key(code) { if (!worker) return false; worker.postMessage({ type: 'key', code }); return true; },
    printed() { worker?.postMessage({ type: 'ttoDone' }); },
    step() { /* runs in its worker */ },
  };
}
