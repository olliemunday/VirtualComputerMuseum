// Shared-memory layout between the page (main.js), the emulator worker (worker.js) and the audio worklet.

/** Int32 slots of the control buffer. */
export const CTRL = {
  pad: 0,          // Saturn pad 1 buttons pressed (Button bits), written by the page
  wake: 1,         // bumped by the page on input: wakes the worker's sleep early
  reset: 2,        // 1 = reset button pressed (taken once by the worker)
  audioRunning: 3, // 1 once the page's AudioContext runs
  width: 4,        // current frame size, written by the worker
  height: 5,
  frame: 6,        // frame counter, bumped by the worker after each blit
  size: 8,
};

/** Frame buffer bytes: RGBA8888, up to 704x512 (hi-res interlaced) with room to spare. */
export const SCREEN_BYTES = 1024 * 1024 * 4;

/** Audio ring: Int32 [writePos, readPos] (in frames, free-running) + Float32 stereo frames. */
export const AUDIO_FRAMES = 16384;

/** ymir::peripheral::Button bits (libs/ymir-core/include/ymir/hw/smpc/peripheral/peripheral_state_common.hpp). */
export const Button = {
  Right: 1 << 15, Left: 1 << 14, Down: 1 << 13, Up: 1 << 12, Start: 1 << 11,
  A: 1 << 10, C: 1 << 9, B: 1 << 8, R: 1 << 7, X: 1 << 6, Y: 1 << 5, Z: 1 << 4, L: 1 << 3,
};
