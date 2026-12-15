// Plays the emulator's 44.1 kHz stereo samples from the shared ring buffer (layout in shared.js).
class YmirAudio extends AudioWorkletProcessor {
  constructor(options) {
    super();
    const sab = options.processorOptions.sab;
    this.pos = new Int32Array(sab, 0, 2);
    this.data = new Float32Array(sab, 8);
    this.frames = this.data.length / 2;
  }

  process(_inputs, outputs) {
    const [l, r] = outputs[0];
    const write = Atomics.load(this.pos, 0);
    let read = Atomics.load(this.pos, 1);
    for (let i = 0; i < l.length; i++) {
      if (read === write) {
        l[i] = r[i] = 0;   // underrun
        continue;
      }
      const at = (read & (this.frames - 1)) * 2;   // frames is a power of two
      l[i] = this.data[at];
      r[i] = this.data[at + 1];
      read++;
    }
    Atomics.store(this.pos, 1, read);
    return true;
  }
}
registerProcessor('ymir-audio', YmirAudio);
