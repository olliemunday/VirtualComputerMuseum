# PDP-7 Unix v0 in the browser (TTY only)

Runs the original Unix (built from `external-sources/pdp7-unix`) on a small
hand-written PDP-7 emulator in plain JavaScript. No WASM: the machine is 8K
words and four devices, and the same module runs in a Web Worker and in Node.

```
src/pdp7.js        emulator core (CPU + EAE, line clock, TTI/TTO, RB09 disk). No DOM/Node deps.
web/index.html     TTY page (keyboard in, printed text out)
web/worker.js      runs the machine in a Worker, paced at N MIPS
disk/              image.fs + boot.rim, copied from pdp7-unix/build
server.mjs         static server (launch.json entry `pdp7-tty`, port 8092)
test/              node test/boot-test.mjs, node test/io-test.mjs
```

Semantics are ported from open-simh `PDP18B` (`pdp18b_cpu.c`, `pdp18b_stddev.c`,
`pdp18b_rb.c`) as configured by `pdp7-unix/build/unixv0.simh` (reference clone in
`external-sources/simh-ref`).

## Run

    node emulators/pdp7/server.mjs 8092     # then open http://localhost:8092/
    node emulators/pdp7/test/boot-test.mjs  # boot, log in (ken/ken), ls
    node emulators/pdp7/test/io-test.mjs    # cat, cp (disk write), cat

Rebuild the disk after changing pdp7-unix: `make -C external-sources/pdp7-unix`,
then copy `build/image.fs` and `build/boot.rim` into `disk/`. Disk writes stay in
memory (use "Save disk" to download the image).

## Teletype interface (for wiring up real hardware later)

```js
m.keyIn(asciiCode)            // a key was struck
m.onOutput = (code7) => {}    // the machine prints this character
m.onEcho = (code7) => {}      // emulator keyboard echo (default: goes to onOutput)
m.ttoManual = true            // printer paces itself: call m.ttoComplete() when
                              // the character is done (default: auto, 1000 instr)
m.echo = false                // simh echoes typed chars (half duplex). A real
                              // teletype echoes mechanically, so turn this off.
```

Input mapping matches simh "Unix v0" mode: 7-bit char | 0200, CR→0212 (LF),
LF→0215, ESC→0375. Output is masked to 7 bits; the kernel itself sends CR after LF.
In the browser: `pdp7tty.write(code)`, `pdp7tty.onOutput = fn` (printed chars only, not echo),
`pdp7tty.manual(true)` + `pdp7tty.done()` for printer pacing, `pdp7tty.echo(false)`.

## Notes

- Unknown IOTs (Graphic-2, paper tape, ...) are no-ops that never skip; each distinct one is
  reported once via `m.logUnknown`.
- On HLT the worker reports PC/AC/L; `m.dumpHistory()` prints the last instructions.
- Speed: 1 MIPS is roughly period-accurate (60 Hz clock = 16000 instructions); boot takes
  4.2M instructions.
- Backspace sends 0x08; Unix v0's erase/kill handling has not been checked yet.
