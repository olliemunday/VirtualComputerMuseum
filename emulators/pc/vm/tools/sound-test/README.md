# Sound output test for the 86Box embedded frontend

Checks the mixer in `external-sources/86Box/src/wasm/wasm_sound.c`, which mixes the
core's sound streams into one 48 kHz stereo int16 stream for `host_audio_frames()`.

    ./run.sh                                  # 20 s, native-headless and wasm-node
    ./run.sh 20 native-headless wasm-node wasm-node-jit
    cc -O2 -I ../../../../../external-sources/86Box/src/include -o /tmp/mixer_test mixer_test.c -lm && /tmp/mixer_test

## run.sh: the whole path, with a guest

`run.sh [seconds] [build dir ...]` boots `sndtest.img` in each build with
`HOST_AUDIO_WAV=<file>` set, so the native headless host (`src/wasm/host_native.c`,
also used by the node builds) writes everything the mixer outputs to a WAV file. That
host reports no queue (`host_audio_queued()` = -1), so the mixer drops nothing: the WAV
holds all emulated audio in emulated time, in bench (unpaced) mode too. Then
`analyze.py` checks each WAV. `SND_OUT=dir` keeps WAVs, screens and logs. Exit 1 on a
failure.

`sndtest.img` (from `sndtest.asm`, built by `build.sh` with nasm, from the
`86box-wasm-build` container if the host has none) is a real-mode boot floppy that
plays, paced by the BIOS timer, 36 ticks (1.977 s) each with 9 ticks of silence between:

| Phase | Source | Stream in the core | Expected |
|---|---|---|---|
| A | OPL3 channel 0, sine, F-num 580 block 4 | music, 49716 Hz | 439.99 Hz both channels |
| B | SB16 DSP 8-bit stereo, 44100 Hz, auto-init DMA 1 | main (sound_sample_rate) | 1000 Hz left, 1500 Hz right |
| C | PC speaker, PIT divisor 1591 | main | 749.96 Hz square |
| D | all three | | all of the above |

`analyze.py capture.wav [--seconds N]` (standard library only) finds the segments
(ignoring the POST beep), checks their lengths and gaps, prints level and spectral peaks
per channel, and looks for discontinuities: in A with a second-difference residual
(for a pure tone, `x[n+1] - 2x[n] + x[n-1] + (2 - 2cos w) x[n]` is only quantisation
noise), in B by periodicity (the held 1000/1500 Hz signal repeats every 480 samples, so
`x[n] - x[n-480]` must be 0). `--seconds` compares the duration with the emulated time.

The VM (`vm/`) is the p166-bench machine (MS-5119, SB16 at 220h/IRQ 5/DMA 1) without the
hard disk, with the floppy, sound unmuted, and the golden NVR.

Reference result (2026-11-16, native-headless and wasm-node agree): A 440.01 Hz -36.0
dBFS, nearest spur -59 dB, residual 7.8 LSB; B 999.98 / 1500.00 Hz at -14.7 dBFS,
repeat residual 0 LSB; C 749.95 Hz with odd harmonics; duration = emulated time - 1.3 ms
(the 64 frames the mixer holds back). The B spectrum also has the core's own images at
-30 to -38 dB (`|k * 44100 +- f|` folded at 48 kHz): `sb_dsp_update()` samples and holds
the DSP's output at the sound rate, so those come from the SB16 emulation, not the mixer
(which copies the 48 kHz main stream unchanged).

## mixer_test.c: the mixer alone

Compiles `wasm_sound.c` with stubs of the core and the host:

- **quality**: a sine at 100 Hz to 18 kHz on a 44100, 49716 or 55930 Hz stream; fits a
  sine to the 48 kHz output. Everything that is not the tone (noise, images, aliasing)
  is -85 to -92 dB below it (the int16 floor), gain within 0.04 dB.
- **queue**: a simulated host playing at 48000 x (1 + skew) while the machine runs at
  `speed`: the queue settles near the 80 ms target (+-0.3% clock skew: within 25 ms of
  it), at 1.6x chunks are dropped with a crossfade, at 0.7x every underrun ends with a
  fade-out and restarts with a fade-in. The largest discontinuity left in the delivered
  stream is ~220 LSB (a hard cut of the test tone would be up to ~30000).
- **cost**: 60 s of main + OPL streams, mixing only (signal generation subtracted):
  with both resampled (the browser case: the rate correction is on), 0.10% of one core
  natively and 0.52% in wasm (node, `emcc -O2 -msimd128`); with the 48 kHz main stream
  copied (no queue reported), 0.05% / 0.26%. To run it as wasm, compile it in the
  `86box-wasm-build` container with `-sALLOW_MEMORY_GROWTH=1` (each case allocates fresh
  rings) from a directory where the relative `#include` of `wasm_sound.c` resolves.
