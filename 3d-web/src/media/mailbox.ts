// The SharedArrayBuffer mailbox between an emulator worker (client, blocks with Atomics.wait) and the media I/O
// worker (server, never blocks for long). One mailbox per running VM; header layout in types.ts (MB).
// A request: take LOCK, write the fields, bump REQ, notify. The server answers and sets RESP to that REQ.
// The client waits for RESP === its REQ, with a timeout; a late answer to an abandoned request carries an older
// sequence and is ignored.
import { MB, MB_HEADER_BYTES, MB_DATA_BYTES, MediaError, MediaOp } from './types';

export function createMailbox(dataBytes = MB_DATA_BYTES): SharedArrayBuffer {
  return new SharedArrayBuffer(MB_HEADER_BYTES + dataBytes);
}

export interface MailboxResult { status: number; result: number; data: Uint8Array }

export class MailboxClient {
  readonly data: Uint8Array;
  #h: Int32Array;
  #timeoutMs: number;

  constructor(sab: SharedArrayBuffer, timeoutMs = 5000) {
    this.#h = new Int32Array(sab, 0, MB_HEADER_BYTES / 4);
    this.data = new Uint8Array(sab, MB_HEADER_BYTES);
    this.#timeoutMs = timeoutMs;
  }

  /**
   * One request. For WRITE, `payload` (at most data.length bytes) is copied in first. For READ, the answer's bytes
   * are `data.subarray(0, status)`, valid until the next call. On timeout status is MediaError.TIMEOUT.
   */
  call(op: number, handle: number, file: number, offset: number, length: number, payload?: Uint8Array): MailboxResult {
    const h = this.#h;
    // Several threads of one emulator may share the mailbox: one request at a time.
    while (Atomics.compareExchange(h, MB.LOCK, 0, 1) !== 0) Atomics.wait(h, MB.LOCK, 1, 50);
    try {
      if (payload) this.data.set(payload.subarray(0, Math.min(payload.length, this.data.length)));
      h[MB.OP] = op;
      h[MB.HANDLE] = handle;
      h[MB.FILE] = file;
      h[MB.OFF_LO] = offset % 0x100000000 | 0;
      h[MB.OFF_HI] = Math.floor(offset / 0x100000000);
      h[MB.LEN] = Math.min(length, this.data.length);
      const seq = (Atomics.load(h, MB.REQ) + 1) | 0;
      Atomics.store(h, MB.REQ, seq);
      Atomics.notify(h, MB.REQ);
      const deadline = Date.now() + this.#timeoutMs;
      for (;;) {
        const resp = Atomics.load(h, MB.RESP);
        if (resp === seq) break;
        const left = deadline - Date.now();
        if (left <= 0) return { status: MediaError.TIMEOUT, result: 0, data: this.data.subarray(0, 0) };
        Atomics.wait(h, MB.RESP, resp, left);
      }
      const status = Atomics.load(h, MB.STATUS);
      const result = (h[MB.RES_LO] >>> 0) + (h[MB.RES_HI] >>> 0) * 0x100000000;
      return { status, result, data: this.data.subarray(0, Math.max(0, status)) };
    } finally {
      Atomics.store(h, MB.LOCK, 0);
      Atomics.notify(h, MB.LOCK, 1);
    }
  }
}

export interface MailboxRequest { op: number; handle: number; file: number; offset: number; length: number; data: Uint8Array }
/** Answers one request synchronously: bytes done (READ fills `data`) or a MediaError; `result` for SIZE. */
export type MailboxHandler = (req: MailboxRequest) => { status: number; result?: number };

type WaitAsync = (a: Int32Array, i: number, v: number, t?: number) => { async: boolean; value: Promise<string> | string };

export class MailboxServer {
  #h: Int32Array;
  #data: Uint8Array;
  #handler: MailboxHandler;
  #seen: number;
  #stopped = false;
  #timer: ReturnType<typeof setTimeout> | undefined;
  readonly mode: 'async' | 'poll';

  /** `mode` 'auto' uses Atomics.waitAsync where it exists, else a timer that polls with a 1 ms Atomics.wait. */
  constructor(sab: SharedArrayBuffer, handler: MailboxHandler, mode: 'auto' | 'async' | 'poll' = 'auto') {
    this.#h = new Int32Array(sab, 0, MB_HEADER_BYTES / 4);
    this.#data = new Uint8Array(sab, MB_HEADER_BYTES);
    this.#handler = handler;
    this.#seen = Atomics.load(this.#h, MB.RESP);
    const hasAsync = typeof (Atomics as unknown as { waitAsync?: WaitAsync }).waitAsync === 'function';
    this.mode = mode === 'auto' ? (hasAsync ? 'async' : 'poll') : mode;
    this.#loop();
  }

  stop() {
    this.#stopped = true;
    clearTimeout(this.#timer);
  }

  #loop = () => {
    if (this.#stopped) return;
    const h = this.#h;
    let req = Atomics.load(h, MB.REQ);
    while (req !== this.#seen) {
      this.#serve(req);
      req = Atomics.load(h, MB.REQ);
    }
    if (this.mode === 'async') {
      const r = (Atomics as unknown as { waitAsync: WaitAsync }).waitAsync(h, MB.REQ, req);
      if (r.async) void (r.value as Promise<string>).then(this.#loop);
      else queueMicrotask(this.#loop);
    } else {
      // Polling fallback: a short blocking wait (allowed in workers), then back to the event loop.
      Atomics.wait(h, MB.REQ, req, 1);
      this.#timer = setTimeout(this.#loop, 0);
    }
  };

  #serve(seq: number) {
    const h = this.#h;
    const req: MailboxRequest = {
      op: h[MB.OP], handle: h[MB.HANDLE], file: h[MB.FILE],
      offset: (h[MB.OFF_LO] >>> 0) + (h[MB.OFF_HI] >>> 0) * 0x100000000,
      length: Math.min(h[MB.LEN] >>> 0, this.#data.length), data: this.#data,
    };
    let status: number, result = 0;
    try {
      const r = this.#handler(req);
      status = r.status;
      result = r.result ?? 0;
    } catch {
      status = MediaError.IO;
    }
    h[MB.STATUS] = status;
    h[MB.RES_LO] = result % 0x100000000 | 0;
    h[MB.RES_HI] = Math.floor(result / 0x100000000);
    this.#seen = seq;
    Atomics.store(h, MB.RESP, seq);
    Atomics.notify(h, MB.RESP);
  }
}

export { MediaOp };
