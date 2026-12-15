// TCP sockets for the emulated modem (86Box), in the desktop app only: the worker cannot open sockets, so each one
// is kept by the app's server (server/src/net.rs, /native/net/) and driven here with synchronous requests, as
// native-disk.ts does for disk files. The emulator's modem code polls (connected, receive), so nothing here needs to
// call back. An empty receive is not asked again for a few milliseconds, so a polling modem costs few requests.

const EMPTY_BACKOFF_MS = 4;

type Sock = {
  id: number;                 // the server's id; 0 until connect()/listen()
  server: boolean;
  state: 'idle' | 'connecting' | 'connected' | 'failed';
  held: Uint8Array | null;    // received but not yet taken
  eof: boolean;
  lastEmpty: number;
};

export type Received = { data: Uint8Array; eof: boolean };

export class NativeNet {
  #base: string;
  #token: string;
  #socks = new Map<number, Sock>();
  #next = 1;

  constructor(base: string, token: string) {
    this.#base = base;
    this.#token = token;
  }

  #call(method: 'GET' | 'POST', op: string, query: string, body?: Uint8Array) {
    const xhr = new XMLHttpRequest();
    xhr.open(method, `${this.#base}/${op}?${query}`, false);
    xhr.responseType = 'arraybuffer';
    xhr.setRequestHeader('X-Computeum-Token', this.#token);
    xhr.send(body ?? null);
    return { status: xhr.status, body: new Uint8Array(xhr.response as ArrayBuffer), eof: xhr.getResponseHeader('X-Net-Eof') === '1' };
  }

  #text(method: 'GET' | 'POST', op: string, query: string, body?: Uint8Array): { ok: boolean; text: string } {
    try {
      const r = this.#call(method, op, query, body);
      return { ok: r.status === 200, text: new TextDecoder().decode(r.body) };
    } catch { return { ok: false, text: '' }; }
  }

  #add(sock: Partial<Sock>): number {
    const h = this.#next++;
    this.#socks.set(h, { id: 0, server: false, state: 'idle', held: null, eof: false, lastEmpty: 0, ...sock });
    return h;
  }

  /** A new, unconnected client socket. */
  create(): number { return this.#add({}); }

  /** Starts connecting in the background; 0 started, -1 refused. */
  connect(h: number, host: string, port: number): number {
    const s = this.#socks.get(h);
    if (!s) return -1;
    const r = this.#text('POST', 'connect', `host=${encodeURIComponent(host)}&port=${port}`);
    const id = Number(r.text);
    if (!r.ok || !id) { s.state = 'failed'; return -1; }
    s.id = id;
    s.state = 'connecting';
    return 0;
  }

  /** 1 connected, 0 still connecting, -1 failed. */
  connected(h: number): number {
    const s = this.#socks.get(h);
    if (!s || s.state === 'failed') return -1;
    if (s.state === 'connected') return 1;
    if (s.state === 'idle') return 0;
    const r = this.#text('GET', 'state', `id=${s.id}`);
    if (!r.ok) { s.state = 'failed'; return -1; }
    if (r.text === 'connected') { s.state = 'connected'; return 1; }
    if (r.text === 'failed') { s.state = 'failed'; return -1; }
    return 0;
  }

  /** Bytes sent, or -1 when the connection is gone. */
  send(h: number, data: Uint8Array): number {
    const s = this.#socks.get(h);
    if (!s || s.state !== 'connected') return -1;
    try {
      const r = this.#call('POST', 'send', `id=${s.id}`, data);
      return r.status === 200 ? data.length : -1;
    } catch { return -1; }
  }

  /** Up to `max` bytes; data is empty when none has arrived; eof once the peer closed and all was taken. */
  receive(h: number, max: number): Received {
    const s = this.#socks.get(h);
    if (!s) return { data: new Uint8Array(0), eof: true };
    if (!s.held && !s.eof && s.state === 'connected') {
      const now = performance.now();
      if (now - s.lastEmpty >= EMPTY_BACKOFF_MS) {
        try {
          const r = this.#call('GET', 'recv', `id=${s.id}&max=${Math.max(max, 4096)}`);
          if (r.status !== 200) s.eof = true;
          else { if (r.body.length) s.held = r.body; else s.lastEmpty = now; if (r.eof) s.eof = true; }
        } catch { s.eof = true; }
      }
    }
    if (s.held) {
      const data = s.held.subarray(0, max);
      s.held = data.length < s.held.length ? s.held.subarray(data.length) : null;
      return { data, eof: false };
    }
    return { data: new Uint8Array(0), eof: s.eof };
  }

  /** A listening socket on the loopback; -1 when the port is taken. */
  listen(port: number): number {
    const r = this.#text('POST', 'listen', `port=${port}`);
    const id = Number(r.text);
    return r.ok && id ? this.#add({ id, server: true, state: 'connected' }) : -1;
  }

  /** A waiting connection as a new socket, or -1. */
  accept(h: number): number {
    const s = this.#socks.get(h);
    if (!s || !s.server) return -1;
    const r = this.#text('GET', 'accept', `id=${s.id}`);
    const id = Number(r.text);
    return r.ok && id ? this.#add({ id, state: 'connected' }) : -1;
  }

  close(h: number) {
    const s = this.#socks.get(h);
    if (!s) return;
    this.#socks.delete(h);
    if (s.id) this.#text('POST', 'close', `id=${s.id}`);
  }
}
