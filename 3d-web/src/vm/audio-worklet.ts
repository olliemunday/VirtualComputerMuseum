// Plays the emulator's sound: reads samples from the shared ring buffer the worker fills and
// resamples them (linear) to the AudioContext's rate. The context is created before the guest opens
// its sound output (see host.ts), so the source rate is only known later, from setFormat.
import { RingBuffer } from './ring-buffer';

declare const sampleRate: number;
declare function registerProcessor(name: string, processor: unknown): void;
declare class AudioWorkletProcessor {
  readonly port: MessagePort;
}

/** 16-bit samples are big-endian unless `littleEndian` (the native PS2's s16le). */
export type AudioFormat = { sampleRate: number; sampleSize: number; channels: number; littleEndian?: boolean };

// Read in small pieces, so that a filling buffer holds the emulator back (it stops feeding at 4 blocks).
const READ_BYTES = 384 * 2 * 2;

class EmulatorPlayback extends AudioWorkletProcessor {
  #ring: RingBuffer;
  #format: AudioFormat | null = null;
  #bytes = new Uint8Array(READ_BYTES);
  #view = new DataView(this.#bytes.buffer);
  #have = 0;
  #at = 0;
  #step = 1;
  #frac = 0;
  #prev = [0, 0];
  #next = [0, 0];
  #debug: boolean;
  #peak = 0;
  #peakFrames = 0;

  constructor(options: { processorOptions: { audio: SharedArrayBuffer; debug: boolean } }) {
    super();
    this.#ring = new RingBuffer(options.processorOptions.audio);
    this.#debug = options.processorOptions.debug;
    this.port.onmessage = (e: MessageEvent) => {
      if (e.data?.type === 'format') {
        this.#format = e.data.format as AudioFormat;
        this.#step = this.#format.sampleRate / sampleRate;
        this.#have = this.#at = 0;
      }
    };
  }

  /** One source frame (left, right) in -1..1, or silence when nothing is queued. */
  #readFrame(out: number[]) {
    const f = this.#format;
    if (!f) { out[0] = out[1] = 0; return; }
    const bytesPerSample = f.sampleSize >> 3;
    const frameBytes = bytesPerSample * f.channels;
    if (this.#have - this.#at < frameBytes) {
      this.#have = this.#ring.pop(this.#bytes.subarray(0, READ_BYTES - (READ_BYTES % frameBytes)));
      this.#at = 0;
      if (this.#have < frameBytes) { out[0] = out[1] = 0; return; }
    }
    for (let c = 0; c < 2; c++) {
      const i = this.#at + Math.min(c, f.channels - 1) * bytesPerSample;
      // Snow sends 32-bit little-endian floats (22.05 kHz stereo); DingusPPC sends big-endian signed ints.
      out[c] = f.sampleSize === 32 ? Math.max(-1, Math.min(1, this.#view.getFloat32(i, true)))
        : f.sampleSize === 16 ? this.#view.getInt16(i, !!f.littleEndian) / 0x8000 : this.#view.getInt8(i) / 0x80;
    }
    this.#at += frameBytes;
  }

  process(_inputs: Float32Array[][], outputs: Float32Array[][]): boolean {
    const out = outputs[0];
    const left = out[0], right = out[1] ?? out[0];
    for (let i = 0; i < left.length; i++) {
      while (this.#frac >= 1) {
        [this.#prev, this.#next] = [this.#next, this.#prev];
        this.#readFrame(this.#next);
        this.#frac -= 1;
      }
      const t = this.#frac;
      left[i] = this.#prev[0] + (this.#next[0] - this.#prev[0]) * t;
      right[i] = this.#prev[1] + (this.#next[1] - this.#prev[1]) * t;
      this.#frac += this.#step;
    }
    if (this.#debug) {
      // Loudest sample played in each 0.1 s, for ?vm_debug_audio.
      for (let i = 0; i < left.length; i++) this.#peak = Math.max(this.#peak, Math.abs(left[i]), Math.abs(right[i]));
      this.#peakFrames += left.length;
      if (this.#peakFrames >= sampleRate / 10) {
        if (this.#peak > 0) this.port.postMessage({ type: 'peak', peak: this.#peak });
        this.#peak = 0; this.#peakFrames = 0;
      }
    }
    return true;
  }
}

registerProcessor('emulator-playback', EmulatorPlayback);
