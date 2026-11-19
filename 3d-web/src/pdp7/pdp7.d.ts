// Types for the plain-JS PDP-7 core (copied from ../emulators/pdp7/src/pdp7.js).
export class PDP7 {
  echo: boolean;
  ttoManual: boolean;
  onOutput: ((code: number) => void) | null;
  onEcho: ((code: number) => void) | null;
  logUnknown: ((iot: number, pc: number) => void) | null;
  icount: number;
  loadDisk(bytes: Uint8Array): void;
  loadBootTape(bytes: Uint8Array, addr?: number): void;
  keyIn(code: number): void;
  ttoComplete(): void;
  run(n: number): string | null | undefined;
  dumpHistory(count?: number): string;
  state(): unknown;
}
