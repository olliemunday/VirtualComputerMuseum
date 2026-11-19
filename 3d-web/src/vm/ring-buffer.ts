// Single-producer, single-consumer byte queue in a SharedArrayBuffer (emulator worker -> audio worklet).
// Layout: two Int32 indices (read, write), then the data. One byte is kept free to tell full from empty.

export function createRingBuffer(capacity: number): SharedArrayBuffer {
  return new SharedArrayBuffer(8 + capacity + 1);
}

export class RingBuffer {
  #index: Int32Array;
  #data: Uint8Array;
  #size: number;

  constructor(buffer: SharedArrayBuffer) {
    this.#index = new Int32Array(buffer, 0, 2);
    this.#data = new Uint8Array(buffer, 8);
    this.#size = this.#data.length;
  }

  availableRead(): number {
    const read = Atomics.load(this.#index, 0), write = Atomics.load(this.#index, 1);
    return (write - read + this.#size) % this.#size;
  }

  availableWrite(): number {
    return this.#size - 1 - this.availableRead();
  }

  /** Writes all of `bytes`, or nothing (returns false) if they do not fit. */
  push(bytes: Uint8Array): boolean {
    const n = bytes.length;
    if (n > this.availableWrite()) return false;
    const write = Atomics.load(this.#index, 1);
    const first = Math.min(n, this.#size - write);
    this.#data.set(bytes.subarray(0, first), write);
    if (first < n) this.#data.set(bytes.subarray(first), 0);
    Atomics.store(this.#index, 1, (write + n) % this.#size);
    return true;
  }

  /** Reads up to out.length bytes into `out`; returns how many were read. */
  pop(out: Uint8Array): number {
    const n = Math.min(out.length, this.availableRead());
    const read = Atomics.load(this.#index, 0);
    const first = Math.min(n, this.#size - read);
    out.set(this.#data.subarray(read, read + first));
    if (first < n) out.set(this.#data.subarray(0, n - first), first);
    Atomics.store(this.#index, 0, (read + n) % this.#size);
    return n;
  }

  /** Drops everything queued (call from the consumer side). */
  clear() {
    Atomics.store(this.#index, 0, Atomics.load(this.#index, 1));
  }
}
